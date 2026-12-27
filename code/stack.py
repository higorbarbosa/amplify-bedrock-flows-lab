"""Render a small CloudFormation template from the contract, flow and handler."""
import json
from pathlib import Path
from flow import definition

base = Path(__file__).parent


def ref(key):
    return {'Ref': key}


def attr(key):
    return {'Fn::GetAtt': key.split('.')}


def sub(value):
    return {'Fn::Sub': value}


def resource(kind, **props):
    return {'Type': 'AWS::' + kind, 'Properties': props}


def role(service, grants):
    return resource('IAM::Role', AssumeRolePolicyDocument={
        'Version': '2012-10-17', 'Statement': [{'Effect': 'Allow', 'Principal': {
            'Service': service + '.amazonaws.com'}, 'Action': 'sts:AssumeRole'}]},
        Policies=[dict(PolicyName='DeskAccess', PolicyDocument={
            'Version': '2012-10-17', 'Statement': [
                dict(Effect='Allow', Action=action, Resource=sub(arn)) for action, arn in grants]})])


def template(version):
    if version not in (1, 2, 3):
        raise ValueError("Choose experiment 1, 2 or 3")
    # Step three intentionally reuses the exact same model snapshot.
    checked = version == 3
    version = min(version, 2)
    handler = (base/'handler.py').read_text()
    if checked:
        handler += '\n' + (base/'review.py').read_text()

    site = 'https://main.${Site.DefaultDomain}'
    api = json.loads((base / 'api.json').read_text())
    api['x-amazon-apigateway-gateway-responses'] = {
        kind: {'responseParameters': {'gatewayresponse.header.Access-Control-Allow-Origin': "'" + site + "'"}}
        for kind in ['DEFAULT_4XX', 'DEFAULT_5XX']}
    api['info']['title'] = '${AWS::StackName}'
    # Resolve placeholders on individual values so CloudFormation preserves JSON types.
    def resolve(obj):
        if isinstance(obj, dict):
            return {k: resolve(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [resolve(v) for v in obj]
        return sub(obj) if isinstance(obj, str) and '${' in obj else obj

    def properties(value):
        """CloudFormation Flow.Definition expects PascalCase node properties."""
        if isinstance(value, dict):
            return {k[0].upper()+k[1:]: properties(v) for k,v in value.items()}
        if isinstance(value, list):
            return [properties(v) for v in value]
        return value

    version_id = 'Snapshot' + str(version)
    resources = {
        'Site': resource('Amplify::App', Name=ref('AWS::StackName'), Platform='WEB'),
        'Main': resource('Amplify::Branch', AppId=attr('Site.AppId'), BranchName='main',
                         EnableAutoBuild=False, Stage='DEVELOPMENT'),
        'Pool': resource('Cognito::UserPool', UserPoolName=ref('AWS::StackName'),
                         AdminCreateUserConfig={'AllowAdminCreateUserOnly': True}),
        'Browser': resource('Cognito::UserPoolClient', UserPoolId=ref('Pool'),
                            GenerateSecret=False, ClientName='desk',
                            ExplicitAuthFlows=['ALLOW_USER_SRP_AUTH', 'ALLOW_REFRESH_TOKEN_AUTH',
                                               'ALLOW_USER_PASSWORD_AUTH']),
        'ModelRole': role('bedrock', [('bedrock:InvokeModel',
            'arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-micro-v1:0')]),
        'Workflow': resource('Bedrock::Flow', Name=ref('AWS::StackName'),
                             ExecutionRoleArn=attr('ModelRole.Arn'),
                             Definition=properties(definition(version))),
        version_id: resource('Bedrock::FlowVersion', FlowArn=attr('Workflow.Arn'),
                             Description='Intake rule ' + str(version)),
        'Live': resource('Bedrock::FlowAlias', Name='live', FlowArn=attr('Workflow.Arn'),
                         RoutingConfiguration=[{'FlowVersion': attr(version_id+'.Version')}]),
        'Logs': resource('Logs::LogGroup', LogGroupName=sub('/aws/lambda/${AWS::StackName}'),
                         RetentionInDays=1),
        'ApiRole': role('lambda', [('bedrock:InvokeFlow', '${Workflow.Arn}/alias/*'),
                       (['logs:CreateLogStream', 'logs:PutLogEvents'],
                        'arn:aws:logs:us-east-1:${AWS::AccountId}:log-group:/aws/lambda/${AWS::StackName}:*')]),
        'Worker': resource('Lambda::Function', FunctionName=ref('AWS::StackName'),
                           Timeout=27, MemorySize=256, Runtime='python3.12', Handler='index.handler',
                           Role=attr('ApiRole.Arn'), Code={'ZipFile': handler},
                           Environment={'Variables': {'FLOW': attr('Workflow.Id'),
                               'ALIAS': attr('Live.Id'), 'ORIGIN': sub(site)}}),
        'Gateway': resource('ApiGateway::RestApi', Body=resolve(api), EndpointConfiguration={'Types':['REGIONAL']}),
        'Permission': resource('Lambda::Permission', FunctionName=ref('Worker'), Action='lambda:InvokeFunction',
                               Principal='apigateway.amazonaws.com',
                               SourceArn=sub('arn:aws:execute-api:us-east-1:${AWS::AccountId}:${Gateway}/lab/POST/tickets')),
        'Release': resource('ApiGateway::Deployment', RestApiId=ref('Gateway')),
        'Lab': resource('ApiGateway::Stage', StageName='lab', DeploymentId=ref('Release'),
                        RestApiId=ref('Gateway'), MethodSettings=[{'ResourcePath':'/*','HttpMethod':'*',
                            'ThrottlingBurstLimit':3,'ThrottlingRateLimit':1}])
    }
    if version == 2:
        # Keep the original snapshot available for inspection during the upgrade.
        resources['Snapshot1'] = resource('Bedrock::FlowVersion', FlowArn=attr('Workflow.Arn'),
                                          Description='Intake rule 1')
    if checked:
        resources['Worker']['Properties']['Environment']['Variables']['REVIEW'] = 'yes'
    resources['Worker']['DependsOn'] = 'Logs'
    values = dict(Website=sub(site), App=attr('Site.AppId'), PoolId=ref('Pool'), Client=ref('Browser'),
                  Api=sub('https://${Gateway}.execute-api.us-east-1.amazonaws.com/lab/tickets'),
                  Flow=attr('Workflow.Id'), Alias=attr('Live.Id'), Version=attr(version_id+'.Version'))
    return {'Resources': resources, 'Outputs': {k:{'Value':v} for k,v in values.items()}}


if __name__ == '__main__':
    import sys
    print(json.dumps(template(int(sys.argv[1])), indent=2))
