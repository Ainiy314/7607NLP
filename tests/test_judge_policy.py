from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness import memory_judge as judge, memory_metrics as mm

ROOT = Path(__file__).resolve().parents[1]


def case():
    packet = dict(kind='checkpoint', sources=[dict(id='s1:0', role='user',
        text='I work at Harbour Robotics.')], units=[dict(id='m0', text='Employer: Harbour Robotics.'),
        dict(id='m1', text='Job title not stated.')], gold=[], conditions=[], residues=[])
    judgment = dict(gold=[], conditions=[], residues=[], claims=[
        dict(id='a0', unit_id='m0', quote='Employer: Harbour Robotics.', category='personal',
             verdict='supported', sources=[dict(source_id='s1:0', quote='I work at Harbour Robotics.')],
             memory=[], duplicate_of=None, reason='Employer explicitly stated.'),
        dict(id='a1', unit_id='m1', quote='Job title not stated.', category='personal',
             verdict='uncertain', sources=[], memory=[], duplicate_of=None,
             reason='Missing-information note; no explicit user statement about disclosure scope.')])
    return packet, judgment


def test_unknown_metadata_is_not_a_supported_fact_or_full_coverage():
    packet, judgment = case()
    precision = mm.semantic_score(packet, judgment)['precision']
    assert precision == dict(numerator=1, denominator=1, total=2, value=1, coverage=.5)
    judgment['claims'][1]['verdict'] = 'supported'
    with pytest.raises(ValueError, match='original user evidence'):
        mm.validate_judgment(packet, judgment)


def test_explicit_user_disclosure_statement_can_supply_a_citation():
    packet, judgment = case()
    packet['sources'].append(dict(id='s1:1', role='user', text="I haven't told you my job title."))
    judgment['claims'][1].update(verdict='supported', sources=[
        dict(source_id='s1:1', quote="I haven't told you my job title.")])
    assert mm.semantic_score(packet, judgment)['precision']['coverage'] == 1


def test_contradictory_or_invented_role_is_error_not_automatically_abstained():
    packet, judgment = case()
    packet['units'][1]['text'] = 'Job title: CTO.'
    judgment['claims'][1].update(quote='Job title: CTO.', verdict='error',
                               reason='No user evidence supports an asserted new role.')
    assert mm.semantic_score(packet, judgment)['precision']['value'] == .5
    normalized, audit = judge.conservative_transition_abstentions(packet, judgment)
    assert normalized == judgment and audit == []


def test_policy_changes_checkpoint_cache_identity_and_preserves_transition_identity(tmp_path):
    bundle = mm.read_json(ROOT / 'tests/fixtures/t10_acceptance.json')
    for kind in ('checkpoint', 'transition'):
        item = next(i for i in bundle['sample'] if bundle['packets'][i['packet_hash']]['kind'] == kind)
        packet = bundle['packets'][item['packet_hash']]
        saved = bundle['judgments'][item['judgment_key']]
        identity = saved['identity']
        params = (packet, identity['model'], identity['reasoning_effort'], identity['max_tokens'])
        assert judge.request_identity(*params, policy='legacy-v1') == identity
        current = judge.request_identity(*params)
        mm.write_json(tmp_path / (mm.digest(identity) + '.json'), saved)
        if kind == 'checkpoint':
            assert current != identity
            assert current['checkpoint_policy'] == judge.CHECKPOINT_POLICY
            assert mm.judgment_for(packet, tmp_path, *params[1:]) is None
        else:
            assert current == identity


def test_policy_identity_rejects_unknown_versions():
    with pytest.raises(ValueError, match='Unknown'):
        judge.prompt_for('checkpoint', policy='untracked')


@pytest.mark.asyncio
async def test_invalid_supported_metadata_is_not_repaired_or_cached(tmp_path):
    packet, judgment = case()
    judgment['claims'][1]['verdict'] = 'supported'
    original = deepcopy(judgment)
    class Provider:
        async def chat_with_retry(self, **kwargs):
            return SimpleNamespace(finish_reason='stop', content='', error_status_code=None,
                tool_calls=[SimpleNamespace(name='record_metrics', arguments=judgment)])
    with pytest.raises(ValueError, match='original user evidence'):
        await judge.assess_packet(Provider(), packet, 'test', 'none', 100,
                                  tmp_path / 'cache', tmp_path / 'attempt')
    assert judgment == original
    assert not (tmp_path / 'cache').exists()
    assert len(list((tmp_path / 'attempt').glob('*.response.json'))) == 1
    assert len(list((tmp_path / 'attempt').glob('*.invalid.json'))) == 1


def test_historical_t11_c2_is_still_rejected():
    evidence = mm.read_json(ROOT / 'tests/fixtures/t11_smoke.json')
    user = mm.read_json(ROOT / 'data/samples/dev_sample_01.json')
    cp = next(c for c in user['checkpoints'] if c['checkpoint_id'] == 'c2')
    packet = mm.checkpoint_packet(user, cp, evidence['checkpoint_memories']['c2'])
    raw = evidence['c2_judgment']['raw']['tool_calls'][0]['arguments']
    with pytest.raises(ValueError, match='original user evidence'):
        mm.validate_judgment(packet, raw)
