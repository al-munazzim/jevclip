import unittest
from jevclip.subtitles import Cue
from jevclip.snu_flex import graph, select


class Flex(unittest.TestCase):
    def test_quality_can_change_count(self):
        c = [Cue(i*60, (i+1)*60, 'x') for i in range(9)]
        nodes = [0, 3, 4, 6, 9]
        spans = dict.fromkeys(graph(c, nodes), .75)
        transitions = {3: .75, 4: .75, 6: .75}
        self.assertEqual(select(c, nodes, spans, transitions), (0, 3, 6, 9))
        transitions.update({3: 0, 4: 1, 6: 0})
        self.assertEqual(select(c, nodes, spans, transitions), (0, 4, 9))

    def test_strict_inputs(self):
        c = [Cue(4.4, 64.4, 'x'), Cue(64.4, 304.4, 'y')]
        self.assertEqual(graph(c, [0, 1, 2]), [(0, 1), (0, 2), (1, 2)])
        for bad in ([0, True, 2], [0, 1, 1, 2], [1, 2], []):
            with self.assertRaises(ValueError):
                graph(c, bad)
        for bad in (None, True, -1, 1.1, float('nan')):
            with self.assertRaises(ValueError):
                select(c, [0, 2], {(0, 2): bad}, {})
        with self.assertRaises(ValueError):
            graph([Cue(0, 300.001, 'x')], [0, 1])
        with self.assertRaises(ValueError):
            select(c, [0, 1, 2], dict.fromkeys(graph(c, [0, 1, 2]), .6), {})

    def test_candidates(self):
        from jevclip.snu_flex import candidates
        c = [Cue(i*10, (i+1)*10, 'Ende.') for i in range(72)]
        grid, nodes = candidates(c)
        self.assertEqual(grid, c)
        self.assertIn((0, 18), graph(grid, nodes))

    def test_exact_search(self):
        import itertools
        import random
        rng = random.Random(24)
        cues = [Cue(i*45, (i+1)*45, 'x') for i in range(10)]
        nodes = list(range(11))
        paths = []
        for flags in itertools.product((0, 1), repeat=9):
            p = (0, *(i for i in range(1, 10) if flags[i-1]), 10)
            if all(60 <= 45*(b-a) <= 300 for a, b in zip(p, p[1:])):
                paths.append(p)
        edges = sorted({e for p in paths for e in zip(p, p[1:])})
        self.assertEqual(graph(cues, nodes), edges)
        for _ in range(10):
            spans = {e: rng.random() for e in edges}
            cuts = {a: rng.random() for a, _ in edges if a}

            def loss(p):
                return (sum((1-spans[a, b])*(b-a)/4 + ((45*(b-a)-180)/120)**2
                            for a, b in zip(p, p[1:]))
                        + sum(1-2*cuts[i] for i in p[1:-1]))

            self.assertEqual(select(cues, nodes, spans, cuts), min(paths, key=loss))
