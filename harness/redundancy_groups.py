"""Validate explicit redundancy groups for the opt-in staged checkpoint judge."""
from copy import deepcopy

from harness.memory_metrics import validate_judgment


def prepare_review(packet, facts):
    if packet['kind'] != 'checkpoint':
        raise ValueError('Prototype is checkpoint-only')
    validate_judgment(packet, facts)
    if any(c['duplicate_of'] is not None for c in facts['claims']):
        raise ValueError('Facts phase requires null duplicate links; old graphs are not repaired')
    eligible = [c for c in facts['claims'] if c['verdict'] in {'supported', 'error'}]
    return dict(stage='facts_checked_redundancy_pending', complete=False, metrics=None,
        eligible_claims=deepcopy(eligible),
        group_schema=dict(type='array', items=dict(type='array', minItems=2, uniqueItems=True,
            items=dict(type='string', enum=[c['id'] for c in eligible]))))


def finalize_groups(packet, facts, groups):
    """Serialize explicit groups, never repair invalid pointer-based old responses."""
    from jsonschema import validate, ValidationError
    review = prepare_review(packet, facts)
    try:
        validate(groups, review['group_schema'])
    except ValidationError as exc:
        raise ValueError('Invalid redundancy groups: ' + exc.message) from exc
    memberships = [member for group in groups for member in group]
    if len(memberships) != len(set(memberships)):
        raise ValueError('A claim cannot belong to multiple groups')
    result = deepcopy(facts)
    rows = {c['id']: c for c in result['claims']}
    order = {c['id']: i for i, c in enumerate(result['claims'])}
    for group in groups:
        ordered = sorted(group, key=order.__getitem__)
        for member in ordered[1:]:
            rows[member]['duplicate_of'] = ordered[0]
    validate_judgment(packet, result)
    return result
