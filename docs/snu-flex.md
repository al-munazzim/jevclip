# Variable-count SNU experiment

`python -m unittest discover -s tests -p test_snu_flex.py`

```python
from jevclip.snu_flex import candidates, graph, select
from jevclip.subtitles import Cue

cues = [Cue(i * 10, (i + 1) * 10, 'Example.') for i in range(72)]
grid, nodes = candidates(cues)
edges = graph(grid, nodes)
spans = dict.fromkeys(edges, 1.0)
joins = {a: 0.5 for a, _ in edges if a}
control = select(grid, nodes, spans, joins)  # duration only
```

Use normalized timed cues. `candidates` uses the German heuristics from `snu_candidates` near 90s targets, optional aligned word rows as in `docs/snu-candidates.md`. Word positions can be estimates. Supply explicit nodes to use other proposals. A sparse grid can fail even when other partitions exist. `graph` keeps only spans participating in complete paths with 60–300 second cue durations. End indices are exclusive.

Freeze the source, grid and rubric before scoring. Replace the control values with isolated standalone scores for each exact span (as in `docs/snu-whole.md`) and one local transition score per internal node. Pilot: mean of two Jev noul judgments on up to 60 words per side: sentence completion without a phrase break, and distinct thought or phase on the right. No text generation. These context-local scores are not start-conditioned cut approvals. Callers must bind scores to this exact grid, validate reconstructed coverage and downstream timing support, and enforce budgets. No network calls or production wiring in this module.

Minimize the sum of `(1-standalone)*seconds/180 + ((seconds-180)/120)**2` per span plus `2*(0.5-transition)` per internal cut. The duration term discourages both tiny and near-cap spans; good transitions can justify extra cuts. The additive objective permits one best prefix per endpoint. Weights are experimental, not calibrated acceptance thresholds. Compare against duration-only on the identical graph; changes vs earlier planners may also reflect different candidate sets.
