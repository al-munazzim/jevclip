import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from jevclip import jev, snu, word_plan


class AutomaticPlan(unittest.TestCase):
    def setUp(self):
        def token(start, end, text):
            return dict(start=start, end=end, text=text)
        self.request: dict = dict(schema='word-plan-v1', segments=[
            dict(token(0, 90, 'Ein Ende. Weiter'), words=[
                token(0, 20, 'Ein'), token(20, 68, 'Ende.'), token(70, 90, 'Weiter')]),
            dict(token(90, 180, 'Hier.'), words=[token(90, 180, 'Hier.')]),
            dict(token(180, 270, 'Dort'), words=[token(181, 270, 'Dort')]),
        ])
        self.calls = []

    def send(self, body, headers, timeout):
        payload = json.loads(body)
        state = json.loads(payload['state'])
        self.calls.append(state)
        if 'snu' in state:
            self.assertEqual(payload['questions'], snu.snu_questions())
            value = int(state['snu']['text'] in ('Ein Ende.', 'Weiter Hier.', 'Dort'))
            answers = dict(kind=dict(type='choice', choice=next(iter(snu.SNU_KINDS))),
                           standalone=dict(type='noul', noul=value))
        else:
            answers = dict(syntax=dict(type='noul', noul=1), thought=dict(type='noul', noul=.8))
        return 200, json.dumps(dict(answers=answers)).encode()

    def invoke(self, *args, send=None):
        from jevclip import word_auto
        out, err = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'request.json'
            path.write_text(json.dumps(self.request), encoding='utf-8')
            with patch.dict('os.environ', TYPESAFE_API_KEY='test'), \
                    patch.object(jev.JevClient, '_send', side_effect=send or self.send), \
                    contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                status = word_auto.main([str(path), *args])
        return status, out.getvalue(), err.getvalue()

    def test_dry_run_and_budget_preflight(self):
        status, out, err = self.invoke()
        self.assertEqual(status, 0, err)
        self.assertEqual(json.loads(out)['requests'], 8)
        for args in [(), ('--max-requests', '7')]:
            status, out, err = self.invoke('--live', *args)
            self.assertEqual((status, out), (1, ''))
            self.assertIn('--max-requests', err)
        self.assertFalse(self.calls)

    def test_timeout_does_not_spend_a_retry(self):
        def timeout(*args):
            self.calls.append(1)
            raise jev.JudgeError('timeout')
        status, out, err = self.invoke('--live', '--max-requests', '8', send=timeout)
        self.assertEqual((status, out, len(self.calls)), (1, '', 1))

    def test_bad_reply_stops_without_partial_result(self):
        for body in [b'null', b'{}', b'{"answers":null}', b'{"answers":{}}']:
            with self.subTest(body=body):
                status, out, err = self.invoke('--live', '--max-requests', '8',
                                               send=lambda *args: (200, body))
                self.assertEqual((status, out), (1, ''))
                self.assertIn('bad_answer', err)

    def test_invalid_component_cannot_hide_in_mean(self):
        def invalid(*args):
            status, body = self.send(*args)
            if len(self.calls) == 7:
                body = body.replace(b'"noul": 1', b'"noul": 1.0000001')
            return status, body
        status, out, err = self.invoke('--live', '--max-requests', '8', send=invalid)
        self.assertEqual((status, out, len(self.calls)), (1, '', 7))

    def test_oversized_late_state_rejected_before_first_send(self):
        last = self.request['segments'][-1]
        last['text'] = last['words'][0]['text'] = 'x' * 100000
        status, out, err = self.invoke('--live', '--max-requests', '8')
        self.assertEqual((status, out), (1, ''))
        self.assertFalse(self.calls)

    def test_live_replays_in_original_coordinates(self):
        status, out, err = self.invoke('--live', '--max-requests', '8')
        self.assertEqual(status, 0, err)
        result = json.loads(out)
        scores = result['scores']
        self.assertEqual(scores['joins'], [[1, .9], [3, .9]])
        self.assertEqual(len(self.calls), 8)
        self.assertEqual(self.calls[6], dict(left='Ein Ende.', right='Weiter Hier. Dort'))
        self.assertEqual(result['plan'], word_plan.plan(dict(self.request, scores=scores)))
        self.assertEqual(result['plan']['cuts'], [dict(segment=0, offset=2, time=70),
                                                  dict(segment=2, offset=0, time=180)])
