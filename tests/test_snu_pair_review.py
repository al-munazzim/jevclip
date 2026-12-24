import unittest

from jevclip.snu_pair_review import review


class PairReview(unittest.TestCase):
    def setUp(self):
        self.key = ('grid-a', 0, 3, 6)
        self.v = dict(status='ok', direction='cut_here', relation='strong_boundary',
                      cut=False, current_snu_start=0, cue_index=3)

    def test_strong_is_not_approval(self):
        self.assertEqual(review(self.key, self.v), 'review')
        self.assertFalse(self.v['cut'])

    def test_bad_evidence(self):
        for change, expected in [({'status': 'error'}, 'unjudged'),
                                 ({'cut': None}, 'unjudged'),
                                 ({'cut': True}, 'existing'),
                                 ({'direction': 'move_later'}, 'skip'),
                                 ({'relation': 'same_unit'}, 'skip'),
                                 ({'relation': 'soft_transition'}, 'skip')]:
            self.assertEqual(review(self.key, dict(self.v, **change)), expected)

    def test_stale_context(self):
        for name in ('current_snu_start', 'cue_index'):
            with self.assertRaises(ValueError):
                review(self.key, dict(self.v, **{name: 1}))

    def test_blind_consensus(self):
        from jevclip.snu_pair_review import consensus
        rows = [('A', self.key, 'YYY'), ('B', self.key, 'YYY')]
        self.assertEqual(consensus(self.key, rows), 'supported')
        for value in ('YUY', 'YNY', 'YYN', 'NYY'):
            self.assertEqual(consensus(self.key, [rows[0], ('B', self.key, value)]),
                             'unconfirmed')
        for bad in [rows[:1], rows * 2, rows[:1] * 2,
                    [rows[0], ('B', self.key, 'YYX')]]:
            with self.assertRaises(ValueError):
                consensus(self.key, bad)
        for stale in [('other', 0, 3, 6), ('grid-a', 0, 3, 7)]:
            with self.assertRaises(ValueError):
                consensus(stale, rows)
