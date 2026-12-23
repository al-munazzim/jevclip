# Global SNU replay (A, experimental)

[Tracking issue and handoff](https://github.com/al-munazzim/jevclip/issues/5).
Start from a source checkout. No credentials, cache, database, video or network required.

```sh
python -m unittest discover -s tests -p test_snu_replay.py
python -m jevclip.snu_replay original.srt path/to/snus.json --minimum 60 --maximum 300
```

The first command reproduces an early rejected candidate that forces an extra
cut (8 × 50 s, 250 s cap), then verifies a 200 + 200 s alternative. For the
second command use an existing matching, trusted, timed whole-cue partition
and its original captions. The validator checks normalized text, span endpoints
and coverage, not identity of interior timestamps: verify input hashes privately.
Untimed, overlapping, within-cue or oversized inputs are outside this experiment.

Every whole cue boundary is eligible. For each end, inspect earlier starts
within the cap and retain the best prefix. Minimize lexicographically:
short units, cuts without a recorded positive, positives with a changed start,
nonpositive cuts lacking a sentence end or pause, then sum of squared relative
durations (a balance heuristic, not a cut-count minimum). Exact ties retain
the latest start. Time O(n × cues in cap), linear storage. Output includes
zero-based right cue positions; no text or publishable semantic labels.
`same_start` matches a recorded start and position only. `changed_start`
needs a new judgment. Neither is proof of semantic quality. `without_positive`
is a planning diagnostic, not the number of confirmed bad cuts.

Compare the same pairs at 60–360 and 60–300 separately. Keep the unmodified
individual scores and log version, policy, source count, cuts, changed starts,
missing positives and short units. For B, freeze candidate positions first;
compare on the same windows before changing the planner. Review adjacent clips
blind, not just totals. Never substitute this report for `snus.json`.
