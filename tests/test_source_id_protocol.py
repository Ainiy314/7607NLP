from copy import deepcopy
from types import SimpleNamespace

import pytest

from harness import memory_judge as judge, memory_metrics as mm
from harness.citation_protocol import SOURCE_ID, materialize_sources, transport_schema


def case():
    packet = dict(kind='checkpoint', version=mm.VERSION, sources=[
        dict(id='u0', role='user', text="I am a data analyst. Friday\u2019s meeting is cancelled."),
        dict(id='a0', role='assistant', text='Perhaps you are a director.')],
        units=[dict(id='m0', text='Role: data analyst.')], gold=[], conditions=[], residues=[])
    raw = dict(gold=[], conditions=[], residues=[], claims=[dict(id='c0', unit_id='m0',
        quote='Role: data analyst.', verdict='supported', category='personal', duplicate_of=None,
        reason='Explicit role.', sources=[dict(source_id='u0')],
        memory=[dict(unit_id='m0', quote='Role: data analyst.')])])
    return packet, raw


class Provider:
    def __init__(self, raw):
        self.raw = raw
    async def chat_with_retry(self, **kwargs):
        return SimpleNamespace(finish_reason='stop', content='', error_status_code=None,
            tool_calls=[SimpleNamespace(name='record_metrics', arguments=self.raw)])


@pytest.mark.asyncio
async def test_full_original_message_is_materialized_with_raw_and_cache_isolated(tmp_path):
    packet, raw = case()
    original = deepcopy(raw)
    key = await judge.assess_packet(Provider(raw), packet, 'test', 'low', 100,
        tmp_path/'cache', tmp_path/'attempt', policy=judge.SCOPED_CHECKPOINT_POLICY, citation_protocol=SOURCE_ID)
    saved = mm.read_json(tmp_path/'cache'/(key+'.json'))
    assert raw == original == saved['source_id_judgment']
    assert saved['judgment']['claims'][0]['sources'][0]['quote'] == packet['sources'][0]['text']
    assert saved['citation_materialization'][0]['scope'] == 'entire_original_message'
    assert mm.judgment_for(packet, tmp_path/'cache', 'test', 'low', 100,
        policy=judge.SCOPED_CHECKPOINT_POLICY, citation_protocol=SOURCE_ID) == saved['judgment']
    assert mm.judgment_for(packet, tmp_path/'cache', 'test', 'low', 100, policy=judge.SCOPED_CHECKPOINT_POLICY) is None
    assert mm.read_json(tmp_path/'attempt'/(key+'.response.json'))['tool_calls'][0]['arguments'] == original
    saved['judgment']['claims'][0]['reason'] = 'Changed canonical decision'
    mm.write_json(tmp_path/'cache'/(key+'.json'), saved)
    with pytest.raises(ValueError, match='materialization mismatch'):
        mm.judgment_for(packet, tmp_path/'cache', 'test', 'low', 100,
            policy=judge.SCOPED_CHECKPOINT_POLICY, citation_protocol=SOURCE_ID)


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['unknown_id', 'assistant_only', 'old_quote_field', 'bad_memory_quote'])
async def test_bad_evidence_still_rejected_without_repair_or_cache(tmp_path, failure):
    packet, raw = case()
    row = raw['claims'][0]
    if failure == 'unknown_id':
        row['sources'] = [dict(source_id='missing')]
    elif failure == 'assistant_only':
        row['sources'] = [dict(source_id='a0')]
    elif failure == 'old_quote_field':
        row['sources'][0]['quote'] = 'Data analyst'
    else:
        row['memory'][0]['quote'] = 'Role: director.'
    original = deepcopy(raw)
    with pytest.raises(ValueError):
        await judge.assess_packet(Provider(raw), packet, 'test', 'low', 100,
            tmp_path/'cache', tmp_path/'attempt', citation_protocol=SOURCE_ID)
    assert raw == original and not (tmp_path/'cache').exists()
    assert len(list((tmp_path/'attempt').glob('*.invalid.json'))) == 1


def test_identity_schema_and_transition_compatibility():
    packet, _ = case()
    old = judge.request_identity(packet, 'test', 'low', 100)
    new = judge.request_identity(packet, 'test', 'low', 100, citation_protocol=SOURCE_ID)
    assert old['prompt_hash'] != new['prompt_hash'] and old['schema_hash'] != new['schema_hash']
    assert new['canonical_schema_hash'] == old['schema_hash']
    assert 'quote' in mm.judgment_schema('checkpoint')['properties']['claims']['items']['properties']['sources']['items']['required']
    assert 'quote' not in transport_schema('checkpoint', SOURCE_ID)['properties']['claims']['items']['properties']['sources']['items']['properties']
    packet['kind'] = 'transition'
    assert judge.request_identity(packet, 'test', 'low', 100, citation_protocol=SOURCE_ID) == judge.request_identity(packet, 'test', 'low', 100)


def test_ambiguous_input_ids_are_not_silently_resolved():
    packet, raw = case()
    packet['sources'].append(dict(id='u0', role='assistant', text='Conflicting source.'))
    with pytest.raises(ValueError, match='duplicate source IDs'):
        materialize_sources(packet, raw, SOURCE_ID)


@pytest.mark.asyncio
async def test_uncertain_duplicate_representative_is_rejected_without_relabeling(tmp_path):
    packet, raw = case()
    packet['units'].append(dict(id='m1', text='Role still unknown.'))
    first = raw['claims'][0]
    first.update(verdict='uncertain', sources=[])
    second = deepcopy(first)
    second.update(id='c1', unit_id='m1', quote='Role still unknown.', duplicate_of='c0',
                  memory=[dict(unit_id='m1', quote='Role still unknown.')])
    raw['claims'].append(second)
    original = deepcopy(raw)
    with pytest.raises(ValueError, match='Duplicate target'):
        await judge.assess_packet(Provider(raw), packet, 'test', 'low', 100,
            tmp_path/'cache', tmp_path/'attempt', citation_protocol=SOURCE_ID)
    assert raw == original and not (tmp_path/'cache').exists()
    assert len(list((tmp_path/'attempt').glob('*.canonical.json'))) == 1
