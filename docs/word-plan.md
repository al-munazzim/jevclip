# Offline word plan

Run `python -m jevclip.word_plan request.json` with a UTF-8 file. This is a
standalone experiment; it does not fetch scores or change other commands.
Success prints one JSON object. Failure exits nonzero with a diagnostic on
stderr and no stdout. Cuts are proposals, not verdicts or acoustic measurements.

## 1. Inspect the graph

```json
{"schema":"word-plan-v1","segments":[
  {"start":0,"end":90,"text":"Hier.","words":[{"start":0,"end":90,"text":"Hier."}]},
  {"start":90,"end":180,"text":"Weiter.","words":[{"start":90,"end":180,"text":"Weiter."}]}
]}
```

Use nonempty ordered, nonoverlapping intervals in finite nonnegative seconds.
Each segment needs one contained word per whitespace token, matching exactly.
Times normalize to floats and segment whitespace to single spaces. Keys are
exact; duplicate keys are invalid.

The result has `grid_sha256`, `grid` (rows `[start,end,text]`), `nodes`
(candidate grid boundaries including endpoints), and `edges` (half-open
`[a,b]` grid spans on complete 60–300 second paths). A sparse candidate grid
may have no path, which is an error. The digest binds the schema, normalized
segments including every word interval, grid, nodes, edges and rubric version
`standalone-transition-v1`. It checks correspondence, not score authenticity.

## 2. Supply scores

Add this top-level field to the example request, replacing the placeholder
with the returned digest, then run the same command:

```json
"scores":{"grid_sha256":"COPY_DIGEST_HERE","spans":[[0,1,1],[0,2,0],[1,2,1]],"joins":[[1,1]]}
```

Provide one `[a,b,standalone]` per edge and one `[a,transition]` per distinct
nonzero edge start (not every proposed node). Order is immaterial. Indices
must be integers, values finite numbers in [0,1]. Missing, extra, duplicate
or stale evidence fails rather than falling back to unscored planning.
See [the selection objective](snu-flex.md) for scoring and tie breaks.

The result has `schema`, `grid_sha256` and ordered `cuts`. The example gives
`[{"segment":1,"offset":0,"time":90.0}]`. Both indices are zero-based in the
original source. Offset counts words before the first word on the right, not
characters. Time is the right grid start: the segment start for offset zero,
otherwise the indicated word start. Endpoints are omitted; `[]` means one span.
