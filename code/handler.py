"""Authenticated API boundary. Never log tokens, reports or generated text."""
import base64
import json
import os

import boto3

runtime = boto3.client('bedrock-agent-runtime')
fields = {'store', 'equipment', 'summary', 'question'}


def response(status, value):
    return {'statusCode': status, 'headers': {
        'Content-Type': 'application/json', 'Cache-Control': 'no-store',
        'Access-Control-Allow-Origin': os.environ['ORIGIN']
    }, 'body': json.dumps(value, ensure_ascii=False)}


def parse(events):
    document = None
    complete = False
    for event in events:
        if 'flowOutputEvent' in event:
            document = event['flowOutputEvent']['content']['document']
        elif 'flowCompletionEvent' in event:
            complete = event['flowCompletionEvent']['completionReason'] == 'SUCCESS'
        elif any(key.endswith('Exception') for key in event):
            raise ValueError('flow failed')
    if not complete or not isinstance(document, str):
        raise ValueError('no completed output')
    result = json.loads(document.strip().removeprefix('```json').removesuffix('```'))
    if not isinstance(result, dict) or set(result) != fields:
        raise ValueError('incorrect fields')
    if any(not isinstance(v, str) or len(v) > 500 for v in result.values()):
        raise ValueError('incorrect types')
    if not result['summary'].strip():
        raise ValueError('empty summary')
    return result


def handler(event, context):
    try:
        data = event['body']
        if event.get('isBase64Encoded'):
            data = base64.b64decode(data).decode()
        body = json.loads(data)
        report = body['report']
        if set(body) != {'report'} or not isinstance(report, str) or not 1 <= len(report.strip()) <= 600:
            raise ValueError()
    except (ValueError, TypeError, KeyError):
        return response(400, {'error': 'Enter a report of 1 to 600 characters.'})
    try:
        run = runtime.invoke_flow(
            flowIdentifier=os.environ['FLOW'], flowAliasIdentifier=os.environ['ALIAS'],
            inputs=[{'nodeName': 'FlowInputNode', 'nodeOutputName': 'document',
                     'content': {'document': report.strip()}}])
        draft = parse(run['responseStream'])
        if os.getenv('REVIEW') == 'yes':
            draft = review(report, draft)  # bundled by stack.py for experiment 3
        return response(200, draft)
    except Exception as error:
        print('Flow failure:', type(error).__name__)
        return response(502, {'error': 'No usable draft. Your report is still available.'})
