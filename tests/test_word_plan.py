import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


def timed(start, end, text):
    return dict(start=start, end=end, text=text)


def source() -> dict:
    return dict(schema='word-plan-v1', segments=[
        dict(timed(0, 90, 'Ein Ende. Weiter'), words=[
            timed(0, 20, 'Ein'), timed(20, 68, 'Ende.'), timed(70, 90, 'Weiter')]),
        dict(timed(90, 180, 'Hier.'), words=[timed(90, 180, 'Hier.')]),
        dict(timed(180, 270, 'Dort'), words=[timed(181, 270, 'Dort')]),
    ])


class WordPlan(unittest.TestCase):
    def invoke(self, request):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'request.json'
            path.write_text(json.dumps(request) if isinstance(request, dict) else request,
                            encoding='utf-8')
            return subprocess.run([sys.executable, '-m', 'jevclip.word_plan', str(path)],
                                  capture_output=True, text=True)

    def success(self, request):
        result = self.invoke(request)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_graph(self):
        graph = self.success(source())
        self.assertRegex(graph.pop('grid_sha256'), r'^[0-9a-f]{64}$')
        self.assertEqual(graph, dict(
            grid=[[0, 68, 'Ein Ende.'], [70, 90, 'Weiter'], [90, 180, 'Hier.'],
                  [180, 270, 'Dort']], nodes=[0, 1, 3, 4],
            edges=[[0, 1], [0, 3], [0, 4], [1, 3], [1, 4], [3, 4]]))

    def scored(self) -> dict:
        graph = self.success(source())
        return dict(source(), scores=dict(
            grid_sha256=graph['grid_sha256'],
            spans=[[a, b, 0 if (a, b) in {(0, 3), (1, 4)} else 1] for a, b in graph['edges']], joins=[[3, 1], [1, 1]]))

    def test_selected_original_coordinates(self):
        request = self.scored()
        expected = dict(schema=request['schema'], grid_sha256=request['scores']['grid_sha256'],
                        cuts=[dict(segment=0, offset=2, time=70.0),
                              dict(segment=2, offset=0, time=180.0)])
        self.assertEqual(self.success(request), expected)
        request['scores']['joins'] = [[1, 0], [3, 0]]
        self.assertEqual(self.success(request), dict(expected, cuts=[]))

    def rejected(self, request):
        result = self.invoke(request)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('Traceback', result.stderr)

    def test_digest_normalization_and_stale_words(self):
        request = self.scored()
        segment = request['segments'][0]
        segment.update(start=0.0, text=' Ein  Ende. Weiter ')
        self.assertEqual(self.success(dict(source(), segments=request['segments'])),
                         self.success(source()))
        segment['words'][0]['end'] = 19
        self.rejected(request)

    def test_bad_evidence(self):
        request = self.scored()
        scores = request['scores']
        spans = scores['spans']
        for change in [dict(grid_sha256='0' * 64), dict(extra=1),
                       dict(spans=spans + spans[:1]), dict(spans=spans[1:]),
                       dict(spans=[[False, 1, 1]] + spans[1:]),
                       dict(spans=spans + [[1, 2, 1]]), dict(joins=[]),
                       dict(joins=[[1, 1], [1, 1], [3, 1]]),
                       dict(joins=[[1.0, 1], [3, 1]]), dict(joins=[[1, True], [3, 1]]),
                       dict(joins=[[1, 1.1], [3, 1]]), dict(joins=[[1, float('nan')], [3, 1]])]:
            with self.subTest(change=change):
                self.rejected(dict(request, scores=dict(scores, **change)))
        self.rejected(dict(request, scores=None))

    def test_invalid_source(self):
        self.rejected(json.dumps(source()).replace('{', '{"schema":"old",', 1))
        self.rejected(dict(source(), schema='other'))
        self.rejected(dict(source(), extra=1))
        self.rejected(dict(source(), segments=[]))
        self.rejected(dict(source(), segments=[dict(timed(0, 59, 'A'), words=[timed(0, 59, 'A')])]))
        for change in [dict(text='wrong'), dict(start=False), dict(start=19),
                       dict(end=91), dict(end=float('inf')), dict(extra=True)]:
            request = source()
            request['segments'][0]['words'][1].update(change)
            self.rejected(request)
