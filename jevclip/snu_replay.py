"""Offline, whole-cue planning experiment. Never emits production verdicts."""
import argparse
import json
import math
from pathlib import Path
from types import SimpleNamespace

from . import snu_partition, subtitles


def plan(cues, verdicts, minimum, maximum) -> dict:
    if not (cues and math.isfinite(maximum) and maximum > 0 and 0 <= minimum <= maximum):
        raise ValueError('invalid cues or duration policy')
    for i, cue in enumerate(cues):
        if not (0 <= cue.start < cue.end and math.isfinite(cue.end)):
            raise ValueError('expected timed cues')
        if i and cue.start < cues[i - 1].end:
            raise ValueError('overlapping or unordered cues')

    positives = {(v['current_snu_start'], v['cue_index']) for v in verdicts
                 if v['status'] == 'ok' and v['cut'] is True}
    hints = {end for _, end in positives}
    n = len(cues)
    costs = {0: (0, 0, 0, 0, 0.0)}
    previous = {}
    for end in range(1, n + 1):
        left = cues[end - 1]
        interior = end < n
        natural = interior and (left.text.rstrip().endswith(subtitles.SENTENCE_END)
                                or cues[end].start - left.end >= subtitles.PAUSE)
        for start in range(end - 1, -1, -1):
            duration = left.end - cues[start].start
            if duration > maximum + 1e-12:  # Match snu_partition.validate.
                break
            if start not in costs:
                continue
            short, missing, changed, weak, spread = costs[start]
            cost = (short + (duration < minimum - 1e-12),
                    missing + (interior and end not in hints),
                    changed + (interior and end in hints and (start, end) not in positives),
                    weak + (interior and end not in hints and not natural),
                    spread + (duration / maximum) ** 2)
            if end not in costs or cost < costs[end]:
                costs[end], previous[end] = cost, start
    if n not in costs:
        raise ValueError('no whole-cue partition within cap')

    spans = []
    end = n
    while end:
        start = previous[end]
        spans.append((start, end))
        end = start
    units, cuts = [], []
    for start, end in reversed(spans):
        last = cues[end - 1]
        units.append(dict(start=cues[start].start, end=last.end,
                          source_start=[start, 0], source_stop=[end - 1, len(last.text)],
                          text='\n'.join(c.text for c in cues[start:end]) + '\n'))
        if end < n:
            evidence = 'no_positive'
            if end in hints:
                evidence = 'same_start' if (start, end) in positives else 'changed_start'
            cuts.append(dict(position=[end, 0], time=cues[end].start, evidence=evidence))
    snu_partition.validate(SimpleNamespace(cues=cues), units, cuts, maximum)
    return dict(mode='offline_hypothesis', minimum=minimum, maximum=maximum,
                short_units=costs[n][0], without_positive=costs[n][1],
                changed_start=costs[n][2], cuts=cuts,
                durations=[u['end'] - u['start'] for u in units])


def replay(cues, data, minimum, maximum) -> dict:
    if data['strategy'] != 'snu-partition':
        raise ValueError('expected a partition artifact')
    units = data['snus']
    for unit in units:
        start, a = unit['source_start']
        last, b = unit['source_stop']
        if (unit['timing_basis'] != 'source_cue' or not 0 <= start <= last < len(cues)
                or a or b != len(cues[last].text) or unit['start'] != cues[start].start
                or unit['end'] != cues[last].end):
            raise ValueError('expected matching whole timed cues')
    snu_partition.validate(SimpleNamespace(cues=cues), units, data['cuts'],
                           data['policy']['max_snu_seconds'])
    return plan(cues, data['boundary_scores'], minimum, maximum)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('subtitles')
    parser.add_argument('artifact', type=Path)
    parser.add_argument('--minimum', type=float, required=True)
    parser.add_argument('--maximum', type=float, required=True)
    args = parser.parse_args()
    print(json.dumps(replay(subtitles.parse(args.subtitles),
                            json.loads(args.artifact.read_text(encoding='utf-8')),
                            args.minimum, args.maximum)))
