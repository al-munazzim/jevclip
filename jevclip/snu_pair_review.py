"""Offline review queue. Never produce or modify a cut verdict."""


def _validate(key):
    grid, start, cut, stop = key
    if not (isinstance(grid, str) and grid.strip()
            and all(type(i) is int for i in (start, cut, stop))
            and 0 <= start < cut < stop):
        raise ValueError('invalid grid or pair boundaries')


def review(key, verdict):
    """Use a boundary_scores record from the same frozen source grid."""
    _validate(key)
    if verdict.get('status') != 'ok' or type(verdict.get('cut')) is not bool:
        return 'unjudged'
    for field, expected in zip(('current_snu_start', 'cue_index'), key[1:3]):
        if type(verdict.get(field)) is not int or verdict[field] != expected:
            raise ValueError('stale boundary verdict')
    if verdict['cut']:
        return 'existing'
    if (verdict.get('cut') is False and verdict.get('direction') == 'cut_here'
            and verdict.get('relation') == 'strong_boundary'):
        return 'review'
    return 'skip'


def consensus(key, rows):
    """Two independent (reviewer, key, left/right/transition) assessments."""
    _validate(key)
    votes = {}
    for reviewer, assessed, values in rows:
        _validate(assessed)
        if assessed != key or not isinstance(reviewer, str) or not reviewer.strip():
            raise ValueError('wrong pair or missing reviewer')
        if reviewer.strip() in votes or not (isinstance(values, str) and len(values) == 3
                                            and set(values) <= set('YNU')):
            raise ValueError('duplicate reviewer or invalid assessment')
        votes[reviewer.strip()] = values
    if len(votes) != 2:
        raise ValueError('expected two reviews')
    return 'supported' if all(v == 'YYY' for v in votes.values()) else 'unconfirmed'
