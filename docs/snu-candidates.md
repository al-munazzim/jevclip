# German boundary search (offline experiment, stacked on #7)

`python -m unittest discover -s tests -p test_snu_candidates.py` exercises the full synthetic path.

1. Start with normalized, nonempty, ordered, non-overlapping timed cues. For consecutive boundaries from `snu_replay.plan`, call `propose(cues, start, anchor, stop, words)` (exclusive stop). Supply one list of `{text, start, end}` per cue, seconds, aligned by source time. Use [] for missing rows. Token mismatches and invalid intervals disable that row. Stored timestamps may themselves be distributed estimates; do not treat them as acoustic ground truth.
2. Rank sentence punctuation, German transitions across lines, open phrases and gaps in ±90 seconds, requiring both neighboring units in 60–300 seconds. Prefer 4 seconds spacing, fill to three if possible. These are heuristics, not sentence parsing or acceptance.
3. Freeze all proposals per source. `grid, idx = refine(cues, points)` splits only selected word positions, preserving ordered tokens, not original whitespace. Check token equality. For each proposal use `idx[start, 0]` and `idx[p.cue, p.offset]` with `snu.boundary_state` on this grid; validate answers and apply `snu.assess_boundaries` unchanged. No network calls here.
4. Pass only verdicts from that same grid to `snu_replay.plan(grid, verdicts, 60, 300)`. Do not reuse original indices or old approvals. The planner may also choose unjudged boundaries. Report changed starts separately; rejudge before promotion. Validate both durations again after joint planning. No production output or new dependency.
