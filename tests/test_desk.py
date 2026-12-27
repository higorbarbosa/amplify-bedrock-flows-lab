"""Run with python3 -m unittest discover -s tests. No AWS credentials needed."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'code'))
from stack import template
from review import review

raw = 'Freezer 3 started beeping again. Yesterday it stopped on its own.'
fake = dict(store='999', equipment='Freezer 3', summary=raw, question='Are you sure?')


class Checks(unittest.TestCase):
    def test_decision_table(self):
        for text, store, question in [
            (raw, '', 'Which store is this? Is the alarm still active?'),
            (raw+' Store 12.', 'Store 12', 'Is the alarm still active?'),
            (raw+' The alarm is off.', '', 'Which store is this?'),
            (raw+' Store 12. The alarm is still active.', 'Store 12', ''),
            ('Store 8. Broken hinge.', 'Store 8', '')
        ]:
            with self.subTest(text=text):
                self.assertEqual(review(text, fake), dict(fake, store=store, question=question))

    def test_versions(self):
        first, second, checked = [template(i)['Resources'] for i in (1,2,3)]
        self.assertNotEqual(first['Live'],second['Live'])
        self.assertEqual([k for k in second if second[k]!=checked[k]],['Worker'])
        self.assertEqual(first['Site'],checked['Site'])
        self.assertEqual(first['Gateway'],checked['Gateway'])
        self.assertNotIn('Snapshot3',checked)

    def setUp(self):
        self.runtime = Mock()
        code = template(3)['Resources']['Worker']['Properties']['Code']['ZipFile']
        with patch.dict(sys.modules, {'boto3':Mock(client=Mock(return_value=self.runtime))}):
            env = {}
            exec(compile(code,'index.py','exec'),env)
        self.handler = env['handler']
        self.env = patch.dict('os.environ', FLOW='abc', ALIAS='live', REVIEW='yes', ORIGIN='https://example.org')
        self.env.start()
        self.addCleanup(self.env.stop)

    def request(self, obj):
        return self.handler({'body':json.dumps(obj)}, None)

    def test_no_inference_for_bad_input(self):
        for data in [{}, {'report':'  '}, {'report':None}, {'report':'x'*601}, {'report':'a','extra':1}]:
            self.assertEqual(self.request(data)['statusCode'],400)
        self.runtime.invoke_flow.assert_not_called()

    def test_contract(self):
        for sample, reason, status in [(fake,'SUCCESS',200), (fake,'INPUT_REQUIRED',502),
                ({**fake,'unexpected':1},'SUCCESS',502), ({**fake,'summary':[]},'SUCCESS',502),
                ({**fake,'summary':''},'SUCCESS',502)]:
            stream = [{'flowOutputEvent':{'content':{'document':json.dumps(sample)}}},
                      {'flowCompletionEvent':{'completionReason':reason}}]
            self.runtime.invoke_flow.return_value = {'responseStream':iter(stream)}
            reply = self.request({'report':raw})
            self.assertEqual(reply['statusCode'],status)
            if status == 200:
                self.assertEqual(json.loads(reply['body']),review(raw,fake))
