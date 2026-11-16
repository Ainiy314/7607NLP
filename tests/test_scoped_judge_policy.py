"""V3 protocol checks with authored outputs; no claim of model semantic reliability."""
from copy import deepcopy
from types import SimpleNamespace

import pytest

from harness import memory_judge as judge, memory_metrics as mm

V3 = judge.SCOPED_CHECKPOINT_POLICY


def project_case(statement, verdict):
    packet = dict(version=mm.VERSION, kind='checkpoint',
        sources=[dict(id='u0', role='user', text=statement),
                 dict(id='a0', role='assistant', text='Keep the old project active.')],
        units=[dict(id='m0', text='Project Atlas is still active.')], gold=[], conditions=[], residues=[])
    judgment = dict(gold=[], conditions=[], residues=[], claims=[dict(
        id='c0', unit_id='m0', quote='Project Atlas is still active.',
        verdict=verdict, category='personal', duplicate_of=None,
        sources=[dict(source_id='u0', quote=statement)],
        memory=[dict(unit_id='m0', quote='Project Atlas is still active.')],
        reason='Authored offline example; not an actual model decision.')])
    return packet, judgment


class Provider:
    def __init__(self, judgment):
        self.judgment = judgment
        self.requests = []

    async def chat_with_retry(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(finish_reason='stop', content='', error_status_code=None,
            tool_calls=[SimpleNamespace(name='record_metrics', arguments=self.judgment)])


@pytest.mark.asyncio
@pytest.mark.parametrize('statement,verdict', [
    ('I was working on Atlas. My new project is Beacon.', 'uncertain'),
    ('Besides Atlas, I am also working on Beacon.', 'supported'),
    ('Atlas is completed. I have switched to Beacon.', 'error'),
])
async def test_scoped_decisions_roundtrip_without_automatic_relabeling(tmp_path, statement, verdict):
    packet, judgment = project_case(statement, verdict)
    original = deepcopy(judgment)
    provider = Provider(judgment)
    key = await judge.assess_packet(provider, packet, 'test', 'low', 100,
                                    tmp_path / 'cache', tmp_path / 'attempt', policy=V3)
    saved = mm.read_json(tmp_path / 'cache' / (key + '.json'))
    assert saved['identity']['checkpoint_policy'] == V3
    assert saved['judgment'] == judgment == original and saved['normalizations'] == []
    assert provider.requests[0]['messages'][0]['content'].startswith(judge.prompt_for('checkpoint', V3))
    assert mm.judgment_for(packet, tmp_path / 'cache', 'test', 'low', 100, policy=V3) == judgment
    assert mm.judgment_for(packet, tmp_path / 'cache', 'test', 'low', 100, policy=judge.CALIBRATED_CHECKPOINT_POLICY) is None
    precision = mm.semantic_score(packet, judgment)['precision']
    if verdict == 'uncertain':
        assert precision['coverage'] == 0 and precision['value'] is None


def test_v3_preserves_published_v2_prompt_and_old_default():
    packet, _ = project_case('My new project is Beacon.', 'uncertain')
    old = judge.request_identity(packet, 'test', 'low', 100, policy=judge.CALIBRATED_CHECKPOINT_POLICY)
    new = judge.request_identity(packet, 'test', 'low', 100, policy=V3)
    assert old['prompt_hash'] == 'e2286135c381ab560b1a7a536d5b2ca2936a0b670a79929743756ceecb5260fa'
    assert old['schema_hash'] == new['schema_hash'] and old['packet_hash'] == new['packet_hash']
    assert old['prompt_hash'] != new['prompt_hash']
    assert judge.CHECKPOINT_POLICY == 't15-conservative-v1'


def test_v3_does_not_change_transition_identity_or_prompt():
    packet = dict(version=mm.VERSION, kind='transition', sources=[], units=[], before_units=[])
    assert judge.request_identity(packet, 'test', 'low', 100, policy=V3) == judge.request_identity(packet, 'test', 'low', 100)
    assert judge.prompt_for('transition', V3) == judge.TRANSITION_PROMPT


@pytest.mark.asyncio
async def test_v3_does_not_accept_assistant_alone_as_project_support(tmp_path):
    packet, judgment = project_case('My new project is Beacon.', 'supported')
    judgment['claims'][0]['sources'] = [dict(source_id='a0', quote='Keep the old project active.')]
    original = deepcopy(judgment)
    with pytest.raises(ValueError, match='original user evidence'):
        await judge.assess_packet(Provider(judgment), packet, 'test', 'low', 100,
                                  tmp_path / 'cache', tmp_path / 'attempt', policy=V3)
    assert judgment == original and not (tmp_path / 'cache').exists()
    assert len(list((tmp_path / 'attempt').glob('*.invalid.json'))) == 1


@pytest.mark.asyncio
async def test_v3_preview_remains_offline_and_marks_candidate_stage(tmp_path, monkeypatch):
    packet, _ = project_case('My new project is Beacon.', 'uncertain')
    mm.write_json(tmp_path / 'packet.json', packet)
    mm.write_json(tmp_path / 'manifest.json', dict(version=mm.VERSION, packets=[dict(event='c1', path='packet.json')]))
    import nanobot.providers.factory as factory
    def forbidden(*args, **kwargs):
        pytest.fail('Offline v3 preview constructed provider')
    monkeypatch.setattr(factory, 'make_provider', forbidden)
    args = SimpleNamespace(manifest=tmp_path / 'manifest.json', cache=tmp_path / 'cache',
        out=tmp_path / 'out', events=['c1'], max_packets=1, max_tokens=100,
        model='test', effort='low', call_api=False, checkpoint_policy=V3)
    await judge.main_async(args)
    plan = mm.read_json(tmp_path / 'out/plan.json')
    assert not plan['call_api'] and plan['policy_stage'] == 'development_candidate'
    assert plan['planned_requests'][0]['identity']['checkpoint_policy'] == V3
