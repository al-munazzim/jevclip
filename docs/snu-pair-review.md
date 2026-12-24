# Full-pair review (offline only)

A clean phrase boundary need not yield two retrievable units. Use this experiment to prioritize a second look, not to change `cut`, thresholds, or replay evidence.

```python
from jevclip.snu_pair_review import review, consensus

key = ('source-grid-version', 0, 3, 6)
v = dict(status='ok', direction='cut_here', relation='strong_boundary',
         cut=False, current_snu_start=0, cue_index=3)
assert review(key, v) == 'review'
assert consensus(key, [('a', key, 'YYY'), ('b', key, 'YNY')]) == 'unconfirmed'
assert not v['cut']
```

Use a unique frozen source+grid identifier and ordered cue indices (start, candidate, exclusive stop). The caller must ensure grid identity, bounds, coverage, duration and two independent reviewers; `boundary_scores` itself does not identify a grid. Never attach a verdict from a different grid. Rejudge after moving the start. Re-review both complete texts after changing any edge.

- `review`: rejected but both direction and relation support further investigation. `existing`: already accepted, not a guarantee of pair quality. `skip`: outside this shortlist. `unjudged`: no usable decision.
- Shuffle candidates with positive and negative controls. Present the complete left and right texts without scores or source labels. Assess left standalone, right standalone without left, then coherent transition (Y/N/U). `supported` requires two YYY votes and is **not** a semantic approval. Keep the two original triples for diagnosis.
- Run `python -m unittest discover -s tests -p test_snu_pair_review.py`. No service calls. See issue #5 for selection bias, holdout and aggregate results. The rule is exploratory: test on unseen strong candidates before considering integration.
