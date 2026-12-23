# Issue #5 · Variant B: comparative boundary nomination

Run from the checkout root with Python 3. No installation, credentials, media,
or generative model are needed.

```sh
python3 -B -m unittest discover -s tests -p test_jev_choice.py
python3 -B -m experiments.jev_choice 1 2 5
```

The six-cue cooking demo uses the real `JevClient.ask` with a deterministic
transport. It always returns B at confidence 0.8, so the example nominates
cue 2 with `accepted: false`. This verifies mapping, not judge quality.

## Contract and handoff

Call `experiments.jev_choice.nominate(cues, indices, client)` with ordered
`jevclip.subtitles.Cue` objects and an injected client. For offline use pass
`JevClient(api_key="offline", transport=offline_response)` from the demo.
A boundary is **before** zero-based cue i. Supply 2–5 distinct integers from
1 through `len(cues)-1`; caller order assigns A through E. Invalid inputs
raise `ValueError` before a request. No candidates are generated.

One `boundary` choice question compares all windows plus `none`. The JSON
state string includes at most two cues per side per candidate, keeping the
last 160 characters of each preceding cue and first 160 of each following
cue. Longer-range dependencies can be missed. `answers.boundary` must have
type `choice`, an offered label and numeric confidence in [0,1]. `none`
means `abstained`; invalid answers mean `malformed`. Neither nominates a cue.
Client `JudgeError` failures propagate separately.

A nomination is only a suggestion for separate boundary verification. Never
turn confidence into an automatic cut. The normal CLI, partitioner and store
are unchanged. For evaluation, compare against independently reviewed cuts,
repeat with reversed candidate order, and report abstentions and malformed
responses separately from correct and incorrect nominations.

## Optional live check (not part of reproduction)

Only with explicit authorization and `TYPESAFE_API_KEY` already configured,
`python3 -B -m experiments.jev_choice --live 1 2 5` sends demo windows to
Jev and may incur charges. Without `--live` even a configured key is ignored.
Tests replace the live POST with a mock; live results are unverified.
