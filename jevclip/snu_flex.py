"""Offline variable-count SNU experiment. No production verdicts."""
import math


def _validate(cues):
    last = 0
    for cue in cues:
        if not (last <= cue.start < cue.end and math.isfinite(cue.end)):
            raise ValueError('invalid cue times')
        last = cue.end


def graph(cues, nodes):
    """Return only spans on a complete 60–300 second path."""
    nodes = tuple(nodes)
    if (not cues or not nodes or nodes[0] != 0 or nodes[-1] != len(cues)
            or any(type(i) is not int for i in nodes)
            or any(a >= b for a, b in zip(nodes, nodes[1:]))):
        raise ValueError('invalid source or nodes')
    _validate(cues)
    reached = {0}
    forward = []
    for i, a in enumerate(nodes[:-1]):
        if a not in reached:
            continue
        for k in range(i + 1, len(nodes)):
            b = nodes[k]
            duration = cues[b-1].end - cues[a].start
            if duration > 300 + 1e-12:
                break
            if duration >= 60 - 1e-12:
                reached.add(b)
                forward.append((a, b))
    if len(cues) not in reached:
        raise ValueError('no complete path on proposed grid')
    needed = {len(cues)}
    live = []
    for a, b in reversed(forward):
        if b in needed:
            needed.add(a)
            live.append((a, b))
    return live[::-1]


def select(cues, nodes, spans, transitions):
    """Minimize additive cost; exact ties favor fewer clips then earlier cuts."""
    edges = graph(cues, nodes)
    for scores, keys in ((spans, set(edges)), (transitions, {a for a, _ in edges if a})):
        if set(scores) != keys or any(type(x) not in (int, float) or not 0 <= x <= 1
                                      for x in scores.values()):
            raise ValueError('expected complete scores on the same grid')
    best: dict[int, tuple[float, int, tuple[int, ...]]] = {0: (0.0, 0, (0,))}
    for a, b in edges:
        cost, count, path = best[a]
        duration = cues[b-1].end - cues[a].start
        loss = (1 - spans[a, b]) * duration / 180 + ((duration - 180) / 120) ** 2
        if a:
            loss += 2 * (.5 - transitions[a])
        candidate = (cost + loss, count + 1, path + (b,))
        if b not in best or candidate < best[b]:
            best[b] = candidate
    return best[len(cues)][2]


def candidates(cues, words=None):
    """One German proposal per ~90s, using optional aligned word intervals."""
    from bisect import bisect_left
    from .snu_candidates import propose, refine

    if not cues or (words is not None and len(words) != len(cues)):
        raise ValueError('invalid source or word alignment')
    _validate(cues)
    starts = [c.start for c in cues]
    points = []
    targets = {starts[0] + 90 * round((s - starts[0]) / 90) for s in starts}
    for target in sorted(targets):
        if target <= starts[0] or target > cues[-1].end - 60:
            continue
        anchor = bisect_left(starts, target)
        lo = bisect_left(starts, target - 150)
        hi = bisect_left(starts, target + 150)
        if lo < anchor < hi:
            options = propose(cues, lo, anchor, hi, words, radius=42)
            if options:
                points.append(options[0])
    grid, index = refine(cues, points)
    nodes = sorted({0, len(grid)} | {index[p.cue, p.offset] for p in points})
    return grid, nodes
