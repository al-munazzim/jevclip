"""Offline source-level integration against real L6jTzx0obw4 timed cues.

The directed verdicts below are *not* a replay of the missing private 52-answer
cache: they reproduce its two observed cut positions without an API call.
"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from jevclip import snu
from jevclip.jev import JevClient
from jevclip.snu import BoundaryVerdict, cue_segments
from jevclip.snu_partition import validate
from jevclip.store import Store

FIXTURE = Path(__file__).parent / 'fixtures' / 'L6jTzx0obw4.json'


def directed(_store, _client, transcript, **_kwargs):
    segments = cue_segments(transcript)
    positions = [i for i, cue in enumerate(transcript.cues)
                 if any(abs(cue.start - t) < .001 for t in (187.14, 372.72))]
    assert len(positions) == 2, positions
    verdicts = [BoundaryVerdict('B%d' % i, segments[i - 1], segments[i], 'ok',
                                cut=True, cue_index=i, good_boundary=.9)
                for i in positions]
    for verdict in verdicts:
        verdict.relation = 'strong_boundary'
        verdict.relation_confidence = .9
        verdict.before_complete = .9
        verdict.after_starts_new_unit = .9
    return verdicts


class L6jOfflineRegression(unittest.TestCase):
    def run_partition(self, maximum, minimum, judge=directed):
        with tempfile.TemporaryDirectory() as out, Store(':memory:') as store:
            # Transport must never run; not even an accidental paid call.
            client = JevClient(transport=lambda *_: self.fail('network transport invoked'))
            with mock.patch.object(snu, 'judge_boundaries', side_effect=judge):
                result = snu.process(store, client, None, str(FIXTURE), out,
                                     classify=False, ensure_partition=True,
                                     max_snu_seconds=maximum, min_snu_seconds=minimum)
            data = json.loads((Path(result['folder']) / 'snus.json').read_text())
            transcript = store.ingest(str(FIXTURE), None, precision=None)
            validate(transcript, data['snus'], data['cuts'], maximum)
            self.assertEqual(data['usage']['requests'], 0)
            self.assertEqual(data['partition']['status'], 'valid')
            self.assertEqual(data['snus'][-1]['end'], 405.12)
            return data, transcript

    def test_60s_minimum_suppresses_32s_tail_and_discloses_quality(self):
        data, _ = self.run_partition(360, 60)
        self.assertEqual([round(x['end'], 2) for x in data['snus']], [187.14, 405.12])
        self.assertEqual(data['partition']['short_tails'], 0)
        self.assertEqual(data['partition']['short_tail_merges'], 1)
        self.assertTrue(data['snus'][-1]['short_tail_merged'])
        self.assertNotEqual(data['snus'][-1]['quality_status'], 'semantic')
        self.assertEqual(data['boundary_scores'][-1]['suppression_reason'], 'short_tail_merge')
        self.assertFalse(data['boundary_scores'][-1]['applied_cut'])

    def test_12s_minimum_preserves_32s_tail_and_directed_cuts(self):
        data, _ = self.run_partition(360, 12)
        self.assertEqual([round(x['end'], 2) for x in data['snus']],
                         [187.14, 372.72, 405.12])
        self.assertEqual(data['partition']['short_tail_merges'], 0)
        self.assertEqual(data['partition']['short_tails'], 0)
        self.assertTrue(data['boundary_scores'][-1]['applied_cut'])

    def test_12s_cap_preserves_exact_source_coverage_and_flags_fallback_cuts(self):
        data, transcript = self.run_partition(12, 12, judge=lambda *_a, **_kw: [])
        units, cuts = data['snus'], data['cuts']
        self.assertGreater(len(cuts), 2)
        self.assertTrue(all(u['end'] - u['start'] <= 12 + 1e-12 for u in units))
        self.assertEqual(units[0]['source_start'], [0, 0])
        self.assertEqual(units[-1]['source_stop'], [len(transcript.cues) - 1,
                                                    len(transcript.cues[-1].text)])
        self.assertEqual(data['partition']['fallback_cuts'], len(cuts))
        self.assertTrue(all(u['quality_status'] != 'semantic' for u in units))
        self.assertTrue(all(c['provenance'].startswith('best_effort_') for c in cuts))
        # At a cue boundary without punctuation, a fallback cut is a possible
        # sentence fracture; quality flags must not certify it as semantic.
        fractures = [i for i, cut in enumerate(cuts) if
                     cut['position'][1] == 0 and
                     not transcript.cues[cut['position'][0] - 1].text.rstrip().endswith(('.', '!', '?', '。'))]
        self.assertTrue(fractures, 'fixture should exercise unpunctuated sentence breaks')
        self.assertTrue(all(units[i]['quality_status'] != 'semantic' and
                            units[i + 1]['quality_status'] != 'semantic' for i in fractures))


@unittest.skipUnless(os.environ.get('JEVCLIP_RELEASE_BINARY'),
                     'set JEVCLIP_RELEASE_BINARY to test a real release executable')
class ReleaseBinaryOfflineRegression(unittest.TestCase):
    def test_real_executable_covers_fixture_with_12s_cap_and_no_api(self):
        binary = Path(os.environ['JEVCLIP_RELEASE_BINARY']).resolve()
        with tempfile.TemporaryDirectory() as out:
            env = dict(os.environ)
            env.pop('TYPESAFE_API_KEY', None)
            env['HOME'] = out
            env['JEVCLIP_DB'] = str(Path(out) / 'cache.db')
            env['HTTPS_PROXY'] = 'http://127.0.0.1:1'
            env['HTTP_PROXY'] = 'http://127.0.0.1:1'
            result = subprocess.run([str(binary), '--db', env['JEVCLIP_DB'], 'snu',
                                     str(FIXTURE), '--out', str(Path(out) / 'results'),
                                     '--no-classify', '--ensure-partition',
                                     '--max-snu-seconds', '12', '--min-snu-seconds', '12'],
                                    env=env, capture_output=True, text=True, timeout=90)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            files = list((Path(out) / 'results').glob('*-partition/snus.json'))
            self.assertEqual(len(files), 1)
            data = json.loads(files[0].read_text())
            with Store(':memory:') as store:
                transcript = store.ingest(str(FIXTURE), None, precision=None)
                validate(transcript, data['snus'], data['cuts'], 12)
            self.assertEqual(data['usage']['requests'], 0)
            self.assertEqual(data['partition']['status'], 'valid')
            self.assertEqual(data['snus'][-1]['end'], 405.12)
            self.assertGreater(data['partition']['fallback_cuts'], 0)
            self.assertTrue(all(u['quality_status'] != 'semantic' for u in data['snus']))


if __name__ == '__main__':
    unittest.main()
