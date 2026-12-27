"""Short-lived workshop utilities. Use the same us-east-1 shell for every step."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request
import urllib.error
import zipfile

import boto3

region = 'us-east-1'
cfn = boto3.client('cloudformation', region_name=region)
auth = boto3.client('cognito-idp', region_name=region)
hosting = boto3.client('amplify', region_name=region)
web = Path(__file__).resolve().parent / 'web'
username = 'operator'
sample = 'Freezer 3 started beeping again. The display has read −8 °C since 2 pm. It happened yesterday too, then stopped on its own.'


def provision(cfg):
    # Only run against a fresh, empty, lab-only pool.
    if auth.list_users(UserPoolId=cfg['PoolId'], Limit=1)['Users']:
        raise SystemExit('User exists. Use the password you chose or reset it in Cognito.')
    password = getpass.getpass('Choose a new lab-only password (12+ including upper, lower, digit, symbol): ')
    if len(password) < 12 or not all(re.search(p,password) for p in ['[a-z]', '[A-Z]', '[0-9]', '[^a-zA-Z0-9]']):
        raise SystemExit('Password does not meet the lab rules.')
    args = dict(UserPoolId=cfg['PoolId'], Username=username)
    auth.admin_create_user(**args, MessageAction='SUPPRESS')
    auth.admin_set_user_password(**args, Password=password, Permanent=True)
    print('operator is ready. Sign-up is disabled.')


def deploy(cfg):
    subprocess.run(['npm', 'ci', '--no-audit', '--no-fund'], cwd=web, check=True)
    subprocess.run(['npm','run','build'], cwd=web, check=True)
    dist = web/'dist'
    config = dict(pool=cfg['PoolId'], client=cfg['Client'], api=cfg['Api'].rsplit('/',1)[0])
    with tempfile.TemporaryDirectory() as folder:
        bundle = Path(folder)/'site.zip'
        with zipfile.ZipFile(bundle, 'w', zipfile.ZIP_DEFLATED) as archive:
            archive.writestr('config.json', json.dumps(config))
            for path in sorted(dist.rglob('*')):
                if path.is_file():
                    archive.write(path, path.relative_to(dist))
        target = dict(appId=cfg['App'], branchName='main')
        job = hosting.create_deployment(**target)
        upload = urllib.request.Request(job['zipUploadUrl'], data=bundle.read_bytes(),
                                        method='PUT', headers={'Content-Type':'application/zip'})
        try:
            with urllib.request.urlopen(upload, timeout=60) as result:
                print('Uploaded static assets:', result.status)
        except Exception:
            raise SystemExit('Upload failed. Check the branch and retry.') from None
        target['jobId'] = job['jobId']
        hosting.start_deployment(**target)
        for _ in range(60):
            status = hosting.get_job(**target)['job']['summary']['status']
            print('Amplify job', target['jobId'], status, flush=True)
            if status == 'SUCCEED':
                print('Open',cfg['Website'])
                return
            if status in ('FAILED','CANCELLED'):
                break
            time.sleep(5)
        raise SystemExit('Inspect the deployment in Amplify Hosting.')


def check(cfg, compare=False):
    result = auth.initiate_auth(ClientId=cfg['Client'], AuthFlow='USER_PASSWORD_AUTH',
        AuthParameters={'USERNAME':username,'PASSWORD':getpass.getpass('Lab password: ')})
    token = result['AuthenticationResult']['IdToken']
    probes = [
        ('No token', {'report':sample}, False, 401), ('Missing report', {}, True, 400),
        ('Whitespace', {'report':'   '}, True, 400), ('Valid report', {'report':sample}, True, 200)]
    if compare:
        probes = [(title, {'report':sample + suffix}, True, 200) for title, suffix in [
            ('No store', ''), ('Known store', ' Store 12.'),
            ('Both known', ' Store 12. The alarm is still active.')]]
    for label, payload, signed, expected in probes:
        headers = {'Content-Type':'application/json'}
        if signed:
            headers['Authorization'] = token
        request = urllib.request.Request(cfg['Api'], data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=33) as r:
                status, body = r.status, json.load(r)
        except urllib.error.HTTPError as e:
            status, body = e.code, json.load(e)
        if compare and status == 200:
            print(label, '→ HTTP', status)
            print('  Store:',body['store'] or '(missing)', ' | Equipment:',body['equipment'])
            print('  Follow-up:',body['question'] or '(empty)')
        else:
            print(label, '→ HTTP', status, json.dumps(body,ensure_ascii=False))
        if status != expected:
            raise SystemExit(f'Expected {expected}. Check the troubleshooting table.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['user','host','check','compare','show'])
    args = parser.parse_args()
    stack = os.environ['STACK']
    if not re.fullmatch('desk-flow-[0-9]+(-v)?', stack):
        raise SystemExit('Use the unique desk-flow stack name in the README.')
    obj = cfn.describe_stacks(StackName=stack)['Stacks'][0]
    cfg = {item['OutputKey']:item['OutputValue'] for item in obj['Outputs']}
    if args.action == 'show':
        for key in ['Website','Api','Flow','Alias','Version']:
            print(key,cfg[key])
    else:
        {'user':provision, 'host':deploy, 'check':check, 'compare':lambda c:check(c, True)}[args.action](cfg)


if __name__ == '__main__':
    main()
