from copy import deepcopy

import pytest

from harness.redundancy_groups import prepare_review, finalize_groups


def case():
    packet = dict(kind='checkpoint', sources=[dict(id='u0', role='user', text='I prefer concise emails.')],
        units=[dict(id='m0', text='Prefers concise emails.'), dict(id='m1', text='Likes concise emails.'),
               dict(id='m2', text='Job title unknown.')], gold=[], conditions=[], residues=[])
    claims = []
    for index, unit in enumerate(packet['units']):
        claims.append(dict(id=f'c{index}', unit_id=unit['id'], quote=unit['text'],
            reason='Authored test decision.', verdict='supported' if index < 2 else 'uncertain',
            category='personal', duplicate_of=None,
            sources=[dict(source_id='u0', quote='I prefer concise emails.')] if index < 2 else [],
            memory=[dict(unit_id=unit['id'], quote=unit['text'])]))
    return packet, dict(gold=[], conditions=[], residues=[], claims=claims)


def test_facts_phase_exposes_no_final_metrics():
    packet, facts = case()
    review = prepare_review(packet, facts)
    assert review['complete'] is False and review['metrics'] is None
    assert [r['id'] for r in review['eligible_claims']] == ['c0', 'c1']


def test_group_order_cannot_create_forward_reference_and_input_is_preserved():
    packet, facts = case()
    original = deepcopy(facts)
    final = finalize_groups(packet, facts, [['c1', 'c0']])
    assert final['claims'][1]['duplicate_of'] == 'c0'
    assert final['claims'][2]['verdict'] == 'uncertain' and facts == original


@pytest.mark.parametrize('groups', [[['c0', 'c2']], [['c0', 'missing']], [['c0', 'c1'], ['c1', 'c0']]])
def test_invalid_groups_are_rejected(groups):
    packet, facts = case()
    with pytest.raises(ValueError):
        finalize_groups(packet, facts, groups)


def test_old_invalid_graph_cannot_be_salvaged_by_group_serializer():
    packet, facts = case()
    facts['claims'][0]['duplicate_of'] = 'c2'
    original = deepcopy(facts)
    with pytest.raises(ValueError):
        finalize_groups(packet, facts, [])
    assert facts == original


def test_all_uncertain_inventory_stays_uncertain_with_no_groups():
    packet, facts = case()
    for row in facts['claims']:
        row.update(verdict='uncertain', sources=[])
    final = finalize_groups(packet, facts, [])
    assert all(r['verdict'] == 'uncertain' and r['duplicate_of'] is None for r in final['claims'])
