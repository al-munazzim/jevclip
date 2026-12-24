import unittest
from types import SimpleNamespace

from jevclip import snu_partition, subtitles


def sample():
    return [subtitles.Cue(i * 50, (i + 1) * 50, 'phrase') for i in range(8)]


class GlobalReplay(unittest.TestCase):
    def test_skip_early_rejection_that_strands_remainder(self):
        cues = sample()
        rejected = SimpleNamespace(cue_index=1, cut=False, status='ok',
                                   good_boundary=.69, reasons=[], error_code=None, cut_id='B1')
        doc = SimpleNamespace(cues=cues, timed=True)
        old = snu_partition.partition(doc, [rejected], 250, min_snu_seconds=60)
        self.assertEqual(len(old[1]), 2)
        from jevclip.snu_replay import plan
        self.assertEqual(plan(cues, [], 60, 250)['durations'], [200, 200])

    def test_context_and_minimum(self):
        from jevclip.snu_replay import plan
        votes = [dict(current_snu_start=0, cue_index=i, status='ok', cut=True)
                 for i in [1, 4, 6]]
        result = plan(sample(), votes, 60, 200)
        self.assertEqual(result['short_units'], 0)
        self.assertEqual([x['evidence'] for x in result['cuts']], ['same_start'])
        result = plan(sample() + [subtitles.Cue(400, 450, 'last')], votes[:1] + votes[2:], 60, 200)
        self.assertEqual(result['changed_start'], 1)
        self.assertEqual(result['without_positive'], 1)

    def test_prefer_sentence_or_pause_to_arbitrary_cue(self):
        from jevclip.snu_replay import plan
        cues = sample()
        cues[2] = subtitles.Cue(100, 150, 'Done.')
        self.assertEqual(plan(cues, [], 60, 250)['durations'], [150, 250])
        cues[2] = subtitles.Cue(100, 148, 'done')
        self.assertEqual(plan(cues, [], 60, 250)['durations'], [148, 250])

    def test_short_source_and_impossible_policy(self):
        from jevclip.snu_replay import plan
        self.assertEqual(plan(sample()[:1], [], 60, 300)['short_units'], 1)
        for cap in [0, 40, float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                plan(sample(), [], 0, cap)

    def test_pairing(self):
        from jevclip.snu_replay import replay
        cues = sample()
        units, cuts = snu_partition.partition(SimpleNamespace(cues=cues, timed=True), [], 250)[:2]
        data = dict(strategy='snu-partition', snus=units, cuts=cuts,
                    boundary_scores=[], policy={'max_snu_seconds': 250})
        self.assertEqual(replay(cues, data, 60, 250)['durations'], [200, 200])
        with self.assertRaises(ValueError):
            replay(cues[:-1] + [subtitles.Cue(350, 400, 'wrong')], data, 60, 250)

    def test_fractional_policy_edges(self):
        from jevclip.snu_replay import plan
        for start, end in [(4.1, 64.1), (4.4, 64.4)]:
            with self.subTest(start=start):
                result = plan([subtitles.Cue(start, end, 'exact')], [], 60, 60)
                self.assertEqual(result['short_units'], 0)
        with self.assertRaises(ValueError):
            plan([subtitles.Cue(4.4, 64.401, 'over')], [], 60, 60)

    def test_overlap_and_failed_judgment(self):
        from jevclip.snu_replay import plan
        with self.assertRaises(ValueError):
            plan(sample() + [subtitles.Cue(390, 410, 'overlap')], [], 60, 250)
        failed = dict(current_snu_start=0, cue_index=4, status='failed', cut=True)
        self.assertEqual(plan(sample(), [failed], 60, 250)['without_positive'], 1)
