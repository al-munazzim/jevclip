# Word plan

## Automatic scoring (optional)

Save the unscored example below as `request.json`. From the checkout:

```sh
python -m jevclip.word_auto request.json  # offline: digest and request count (4 here)
# Only with authorization to send transcript text and incur charges;
# set TYPESAFE_API_KEY in the environment first.
python -m jevclip.word_auto request.json --live --max-requests 4 > result.json &&
  jq '.scores' result.json > evidence.json &&
  jq '.plan' result.json > word-plan.json
```

Use a fresh output location. The live command prints one JSON bundle only on
success, including requested model and usage. `scores` is exactly the evidence
object for step 2; `plan` is the same result as offline selection with that
evidence. Keep the original request for replay. No transcript is included in
the bundle. Never rebind evidence to a different source.

The cap counts HTTP attempts, not dollars. The whole job must fit before any
send. One sequential request per viable edge uses the SNU standalone judge;
one per distinct internal start averages syntax and thought scores for the
German ASR join (up to 60 words either side). States over 32 KiB UTF-8 fail
preflight. No retries or fallback. Invalid answers or transport failures stop
with nonzero status and no partial bundle; earlier calls may still be billed.

## Offline word plan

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
