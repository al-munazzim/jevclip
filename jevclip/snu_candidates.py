"""Experimental German boundary proposals; no model calls or verdicts."""
import math
import re
from typing import NamedTuple

from .subtitles import Cue


class Point(NamedTuple):
    cue: int
    offset: int
    time: float
    left_end: float


_MARKER = re.compile(
    r'^(?:(?:und|aber) )?(?:(?:jetzt|nun) (?:kommen|schauen|gehen|gucken|stellt|ist|haben)|'
    r'die frage ist|kommen wir|schauen wir|was bedeutet|was passiert|das heißt|'
    r'ich glaube|ich denke|das ist|das war|wie gesagt|auf jeden fall|'
    r'auf der anderen seite|vielen dank|in diesem sinne|als nächstes)\b')
_OPEN = set('der die das den dem des ein eine einen einem einer zu für von mit auf und oder '
            'dass wenn weil im in am an aber auch noch jetzt nun so wie nicht ist sind wird'.split())


def _internal(i, cue, words):
    if not words:
        return
    tokens = list(re.finditer(r'\S+', cue.text))
    if [t.group() for t in tokens] != [w['text'] for w in words]:
        return
    last = cue.start
    for w in words:
        if not (last <= w['start'] < w['end'] <= cue.end):
            return
        last = w['end']
    for k in range(1, len(tokens)):
        yield Point(i, tokens[k].start(), words[k]['start'], words[k-1]['end'])


def propose(cues, start, anchor, stop, words=None, radius=90):
    """Return up to three feasible boundaries. Indices use normalized source cues."""
    if not (0 <= start < anchor < stop <= len(cues) and 0 <= radius < math.inf):
        raise ValueError('bad window')
    if words is not None and len(words) != len(cues):
        raise ValueError('unaligned word rows')
    options = []
    for i in range(start, stop):
        cue = cues[i]
        points = list(_internal(i, cue, words[i])) if words is not None else []
        if i > start:
            points.append(Point(i, 0, cue.start, cues[i-1].end))
        for p in points:
            distance = abs(p.time - cues[anchor].start)
            if distance > radius or not all(60-1e-12 <= d <= 300+1e-12 for d in (
                    p.left_end - cues[start].start, cues[stop-1].end - p.time)):
                continue
            left = (cue.text[:p.offset] if p.offset else cues[i-1].text).strip().lower()
            right = ' '.join([cue.text[p.offset:], *(c.text for c in cues[i+1:min(i+5, stop)])])
            right = ' '.join(right.lower().split())
            terminal = left.endswith(('.', '!', '?'))
            closed = left.split()[-1] not in _OPEN
            marker = bool(_MARKER.match(right))
            gap = round(p.time - p.left_end, 3)
            rank = (terminal, closed and marker, gap >= .4, closed, marker,
                    gap, not p.offset, -distance)
            options.append((rank, p))
    ranked = [p for _, p in sorted(options, reverse=True)]
    chosen = []
    for spacing in (4, 0):
        for p in ranked:
            if p not in chosen and all(abs(p.time-q.time) >= spacing for q in chosen):
                chosen.append(p)
                if len(chosen) == 3:
                    return chosen
    return chosen


def refine(cues, points):
    """Split selected points only; return new cues and source-coordinate index map."""
    by_cue = {}
    for p in set(points):
        if not 0 <= p.cue < len(cues):
            raise ValueError('unknown source cue')
        if p.offset:
            by_cue.setdefault(p.cue, []).append(p)
    grid, index = [], {}
    for i, cue in enumerate(cues):
        offset, start = 0, cue.start
        for p in sorted(by_cue.get(i, [])):
            if not (offset < p.offset < len(cue.text) and cue.text[p.offset-1].isspace()
                    and not cue.text[p.offset].isspace() and start < p.left_end <= p.time < cue.end):
                raise ValueError('invalid internal point')
            index[i, offset] = len(grid)
            grid.append(Cue(start, p.left_end, cue.text[offset:p.offset].rstrip()))
            offset, start = p.offset, p.time
        index[i, offset] = len(grid)
        grid.append(Cue(start, cue.end, cue.text[offset:]))
    index[len(cues), 0] = len(grid)
    return grid, index
