"""Offline word-grid inspection and cut planning."""
import hashlib
import json
import math
from pathlib import Path
import sys

from . import snu_flex
from .subtitles import Cue

SCHEMA = 'word-plan-v1'
RUBRIC = 'standalone-transition-v1'


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate JSON key')
    return obj


def _fields(obj, *names):
    if not isinstance(obj, dict) or obj.keys() != set(names):
        raise ValueError('unexpected or missing fields')


def _interval(row, lower, upper):
    start, end = row['start'], row['end']
    if (any(type(x) not in (int, float) or not math.isfinite(x) for x in (start, end))
            or not lower <= float(start) < float(end) <= upper):
        raise ValueError('invalid timing')
    return float(start) or 0.0, float(end)


def _normalize(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError('expected segments')
    segments = []
    last = 0
    for row in rows:
        _fields(row, 'start', 'end', 'text', 'words')
        start, end = _interval(row, last, math.inf)
        if not isinstance(row['text'], str) or not isinstance(row['words'], list):
            raise ValueError('invalid text or words')
        tokens = row['text'].split()
        if not tokens or len(tokens) != len(row['words']):
            raise ValueError('unaligned words')
        words = []
        cursor = start
        for token, word in zip(tokens, row['words']):
            _fields(word, 'start', 'end', 'text')
            if word['text'] != token:
                raise ValueError('unaligned token')
            left, cursor = _interval(word, cursor, end)
            words.append(dict(start=left, end=cursor, text=token))
        segments.append(dict(start=start, end=end, text=' '.join(tokens), words=words))
        last = end
    return segments


def _scores(rows, width):
    # Reject aliases and duplicates before select checks exact coverage and values.
    if not isinstance(rows, list):
        raise ValueError('expected score array')
    scores = {}
    for row in rows:
        if (not isinstance(row, list) or len(row) != width
                or any(type(i) is not int for i in row[:-1])):
            raise ValueError('invalid score row')
        key = row[0] if width == 2 else tuple(row[:-1])
        if key in scores:
            raise ValueError('duplicate score')
        scores[key] = row[-1]
    return scores


def plan(request):
    if not isinstance(request, dict) or request.get('schema') != SCHEMA:
        raise ValueError('invalid schema')
    if request.keys() - {'schema', 'segments', 'scores'}:
        raise ValueError('unexpected request fields')
    segments = _normalize(request.get('segments'))
    cues = [Cue(s['start'], s['end'], s['text']) for s in segments]
    grid, nodes = snu_flex.candidates(cues, [s['words'] for s in segments])
    graph = dict(edges=snu_flex.graph(grid, nodes), nodes=nodes,
                 grid=[[c.start, c.end, c.text] for c in grid])
    binding = dict(schema=SCHEMA, rubric=RUBRIC, segments=segments, graph=graph)
    payload = json.dumps(binding, sort_keys=True, separators=(',', ':'), allow_nan=False)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    if 'scores' not in request:
        return dict(grid_sha256=digest, **graph)

    scores = request['scores']
    _fields(scores, 'grid_sha256', 'spans', 'joins')
    if scores['grid_sha256'] != digest:
        raise ValueError('grid mismatch')
    spans = _scores(scores['spans'], 3)
    joins = _scores(scores['joins'], 2)
    path = snu_flex.select(grid, nodes, spans, joins)
    # Refinement preserves each segment start and splits only at later words.
    positions = {}
    for i, segment in enumerate(segments):
        positions[segment['start']] = (i, 0)
        for k, word in enumerate(segment['words'][1:], 1):
            positions[word['start']] = (i, k)
    cuts = []
    for node in path[1:-1]:
        time = grid[node].start
        segment, offset = positions[time]
        cuts.append(dict(segment=segment, offset=offset, time=float(time)))
    return dict(schema=SCHEMA, grid_sha256=digest, cuts=cuts)


def main():
    if len(sys.argv) != 2:
        sys.exit('usage: python -m jevclip.word_plan REQUEST')
    return run(sys.argv[1])


def run(path):
    try:
        raw = Path(path).read_text(encoding='utf-8')
        result = plan(json.loads(raw, object_pairs_hook=_unique))
        output = json.dumps(result, allow_nan=False)
    except (OSError, ValueError, OverflowError, RecursionError) as exc:
        sys.exit(f'word_plan: {exc}')
    print(output)


if __name__ == '__main__':
    main()
