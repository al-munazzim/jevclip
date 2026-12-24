"""Experimental whole-SNU ranking. No network or production cut decisions."""
import math
from . import snu_candidates, snu_replay


def graph(cues, layers):
    """Feasible exact spans, pruned to complete fixed-count paths."""
    if not cues or not layers or list(layers[0]) != [0] or list(layers[-1]) != [len(cues)]:
        raise ValueError('missing source endpoints')
    last = 0
    for cue in cues:
        if not (last <= cue.start < cue.end and math.isfinite(cue.end)):
            raise ValueError('invalid cue times')
        last = cue.end
    for layer in layers:
        if not layer or any(type(i) is not int or not 0 <= i <= len(cues) for i in layer):
            raise ValueError('invalid candidate layer')
    reachable = {0}
    forward = []
    for layer in layers[1:]:
        edges = {(a, b) for a in reachable for b in layer if a < b
                 and 60 - 1e-12 <= cues[b-1].end - cues[a].start <= 300 + 1e-12}
        forward.append(edges)
        reachable = {b for a, b in edges}
    if not reachable:
        raise ValueError('no complete partition')
    needed = set()
    for edges in reversed(forward):
        live = {(a, b) for a, b in edges if b in reachable}
        needed.update(live)
        reachable = {a for a, b in live}
    return sorted(needed)


def select(cues, layers, scores):
    """Maximize sorted scores, weakest first; earlier cuts win exact ties."""
    edges = graph(cues, layers)
    if set(scores) != set(edges) or any(type(x) not in (int, float) or not 0 <= x <= 1
                                        for x in scores.values()):
        raise ValueError('expected complete finite standalone scores')
    best = {0: ((), (0,))}
    for layer in layers[1:]:
        current = {}
        for b in layer:
            options = [(tuple(sorted(values + (-scores[a, b],), reverse=True)), path + (b,))
                       for a, (values, path) in best.items() if (a, b) in scores]
            if options:
                current[b] = min(options)
        best = current
    return best[len(cues)][1]


def alternatives(cues):
    """Use replay as a fixed-count baseline and vary all internal boundaries."""
    plan = snu_replay.plan(cues, [], 60, 300)
    if plan['short_units']:
        raise ValueError('baseline outside duration policy')
    base = (0, *(cut['position'][0] for cut in plan['cuts']), len(cues))
    layers = [(0,)]
    for a, b, c in zip(base, base[1:], base[2:]):
        options = snu_candidates.propose(cues, a, b, c)
        others = [p.cue for p in options if p.cue != b]
        layers.append((b, *others[:2]))
    return base, (*layers, (len(cues),))
