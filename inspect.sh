#!/usr/bin/env bash
# Read only. Constrain every lookup to outputs of the specified lab stack.
set -euo pipefail
: "${STACK:?Set STACK to the name of your own stack}"
[[ "$STACK" =~ ^desk-flow-[0-9]+(-v)?$ ]] || exit 2
export AWS_REGION=us-east-1 AWS_DEFAULT_REGION=us-east-1 AWS_PAGER=""
cfg() {
  aws cloudformation describe-stacks --stack-name "$STACK" --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}
case "${1:-}" in
 region)
    echo "$AWS_REGION"
    node --version
    python3 --version
    aws --version
    aws bedrock list-foundation-models --by-provider Amazon --query "modelSummaries[?modelId=='amazon.nova-micro-v1:0'].modelId" --output text ;;
 resources)
    aws cloudformation list-stack-resources --stack-name "$STACK" --query 'StackResourceSummaries[].[LogicalResourceId,ResourceType,ResourceStatus]' --output table ;;
 user)
    POOL=$(cfg PoolId)
    aws cognito-idp describe-user-pool --user-pool-id "$POOL" --query 'UserPool.{Pool:Name,SelfSignUpDisabled:AdminCreateUserConfig.AllowAdminCreateUserOnly,Users:EstimatedNumberOfUsers}' --output table
    aws cognito-idp list-users --user-pool-id "$POOL" --query 'Users[].[Username,Enabled,UserStatus]' --output table ;;
 api)
    GATE=$(cfg Api | cut -d/ -f3 | cut -d. -f1)
    aws apigateway get-resources --rest-api-id "$GATE" --embed methods --query "items[?path=='/tickets'].resourceMethods.POST.{Auth:authorizationType,Validator:requestValidatorId,Schema:requestModels,Integration:methodIntegration.type}"
    aws apigateway get-request-validators --rest-api-id "$GATE" --query 'items[].[name,id,validateRequestBody]' --output table ;;
 cors)
    curl -sS -i -X OPTIONS "$(cfg Api)" -H "Origin: $(cfg Website)" -H 'Access-Control-Request-Method: POST' -H 'Access-Control-Request-Headers: authorization,content-type' | grep -Ei '^HTTP|^access-control-' ;;
 versions|release|host)
    if [[ "$1" != host ]]; then
        FLOW=$(cfg Flow)
    ALIAS=$(cfg Alias)
    aws bedrock-agent get-flow-alias --flow-identifier "$FLOW" --alias-identifier "$ALIAS" --query '{Name:name,Routing:routingConfiguration}'
    if [[ "$1" == versions ]]; then
        aws bedrock-agent list-flow-versions --flow-identifier "$FLOW" --query 'flowVersionSummaries[].[version,status]' --output table
        exit 0
    fi
    fi
    aws amplify list-jobs --app-id "$(cfg App)" --branch-name main --query 'jobSummaries[].[jobId,status,startTime,endTime]' --output table
    python3 desk.py show ;;
 cleanup)
    aws cloudformation list-stacks --stack-status-filter DELETE_COMPLETE --query "StackSummaries[?StackName=='$STACK'].[StackName,StackStatus]" --output table
    aws logs describe-log-groups --log-group-name-prefix "/aws/lambda/$STACK" --query 'length(logGroups)' --output text
    aws amplify list-apps --query "length(apps[?name=='$STACK'])" --output text ;;
 *) echo 'Choose region, resources, user, api, cors, versions, release, host or cleanup.'; exit 2 ;;
esac
