import unittest
from jevclip.subtitles import Cue
from jevclip.snu_whole import graph, select


class Whole(unittest.TestCase):
    def test_global_not_greedy(self):
        layers = ((0,), (1, 2), (3, 4), (5,))
        cues = [Cue(i*70, (i+1)*70, str(i)) for i in range(5)]
        edges = graph(cues, layers)
        scores = {e: .2 for e in edges}
        scores.update({(0, 1): .99, (0, 2): .7, (2, 4): .7, (4, 5): .7})
        self.assertEqual(select(cues, layers, scores), (0, 2, 4, 5))

    def test_strict_graph_and_scores(self):
        c = [Cue(i*60, (i+1)*60, 'x') for i in range(7)]
        layers = ((0,), (1, 2, 5), (7,))
        edges = graph(c, layers)
        self.assertEqual(edges, [(0, 2), (0, 5), (2, 7), (5, 7)])
        scores = dict.fromkeys(edges, .8)
        self.assertEqual(select(c, layers, scores), (0, 2, 7))
        for bad in [True, float('nan'), 1.1, -.1, None]:
            with self.assertRaises(ValueError):
                select(c, layers, {**scores, (0, 2): bad})
        with self.assertRaises(ValueError):
            select(c, layers, {})
        with self.assertRaises(ValueError):
            graph(c, ((0,), (7,)))

    def test_candidates_include_replay(self):
        from jevclip.snu_whole import alternatives
        c = [Cue(i*20, (i+1)*20, 'Ende.') for i in range(35)]
        baseline, layers = alternatives(c)
        self.assertGreater(len(layers), 3)
        self.assertTrue(all(len(x) > 1 for x in layers[1:-1]))
        self.assertTrue(set(zip(baseline, baseline[1:])) <= set(graph(c, layers)))
