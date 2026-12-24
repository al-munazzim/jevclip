import unittest
from jevclip.subtitles import Cue


class Search(unittest.TestCase):
    def test_internal_transition_with_supplied_times_only(self):
        from jevclip.snu_candidates import propose
        cues = [Cue(0, 100, 'damit sind wir fertig jetzt kommen'),
                Cue(100, 200, 'wir zum zweiten thema')]
        words = [[dict(text=t, start=a, end=b) for t, a, b in zip(
            cues[0].text.split(), [0, 10, 20, 40, 75, 90], [10, 20, 40, 75, 90, 100])], []]
        self.assertEqual(propose(cues, 0, 1, 2)[0].time, 100)
        best = propose(cues, 0, 1, 2, words)[0]
        self.assertEqual((best.time, best.offset, best.cue), (75, 22, 0))

    def test_bad_words_no_guessing(self):
        from jevclip.snu_candidates import propose
        cues = [Cue(0, 100, 'A B'), Cue(100, 200, 'C')]
        for token, start in [('X', 80), ('B', 70)]:
            words = [[dict(text='A', start=0, end=80),
                      dict(text=token, start=start, end=100)], []]
            self.assertEqual([p.time for p in propose(cues, 0, 1, 2, words)], [100])

    def test_radius_and_both_neighbors(self):
        from jevclip.snu_candidates import propose
        cues = [Cue(i, i+30, 'Ende.') for i in range(0, 360, 30)]
        self.assertEqual([p.time for p in propose(cues, 0, 2, 12)], [60, 90, 120])
        self.assertEqual([p.time for p in propose(cues, 0, 10, 12, radius=30)], [300, 270])

    def test_replan_uses_refined_coordinates(self):
        from jevclip.snu_candidates import refine, Point
        from jevclip.snu_replay import plan
        c = [Cue(0, 180, 'A B C'), Cue(180, 320, 'D')]
        grid, index = refine(c, [Point(0, 4, 120, 120), Point(0, 2, 60, 60)])
        self.assertEqual([x.text for x in grid], list('ABCD'))
        self.assertEqual(index[1, 0], 3)
        verdict = dict(status='ok', current_snu_start=0, cue_index=index[0, 4], cut=True)
        result = plan(grid, [verdict], 60, 300)
        self.assertEqual(result['durations'], [120, 200])
        self.assertEqual(result['cuts'][0]['evidence'], 'same_start')
        with self.assertRaises(ValueError):
            refine(c, [Point(0, 1, 60, 60)])
