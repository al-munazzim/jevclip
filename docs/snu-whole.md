# Whole-SNU search (experiment)

`python -m unittest discover -s tests -p test_snu_whole.py`

```python
from jevclip.snu_whole import alternatives, graph, select
from jevclip.subtitles import Cue

cues = [Cue(i*30, (i+1)*30, 'Example.') for i in range(24)]
base, layers = alternatives(cues)
spans = graph(cues, layers)
scores = dict.fromkeys(spans, 0.5)  # synthetic tie, not evidence
path = select(cues, layers, scores)
```

For one immutable normalized source at a time, replay without evidence fixes the number of clips. Each internal layer retains its baseline point and up to two nearby whole-cue alternatives. `graph` keeps only spans on complete 60–300 second paths. All indices are zero-based, end exclusive. These are cue durations, not measured playback lengths. No solution or incomplete scoring raises ValueError.

For a real experiment, freeze layers and a source hash before requests. For each distinct `(a,b)` join all cue texts in `cues[a:b]` with spaces. Use `snu.snu_state` with empty title, constant S1 ID, relative times 0 to duration and no segment IDs. Ask `snu.snu_questions()` and validate answers with `snu.check_answers`. Supply the numeric standalone score, never a boundary verdict. Do not mix grids, sources, model versions or prompts. The caller owns transport budgets and answer provenance. The module makes no requests.

The dynamic program compares sorted standalone scores weakest first, then earlier indices. At a shared layer and endpoint, inserting the same suffix scores preserves lexicographic order, so only one prefix is needed. This is optimal over the frozen graph, not over arbitrary word splits. The minimum may improve while individual units worsen. Neither high standalone scores nor changing a cut establishes an approved transition. Validate full paths and review both versions blind before drawing quality conclusions. No production integration.
