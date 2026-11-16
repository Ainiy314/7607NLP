"""Offline protocol/evidence checks; mocked decisions do not prove LLM semantics."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness import memory_judge as judge, memory_metrics as mm

V2 = judge.CALIBRATED_CHECKPOINT_POLICY


@pytest.mark.parametrize('policy', ['', 'untracked'])
def test_explicit_unknown_policy_cannot_silently_select_the_default(policy):
    with pytest.raises(ValueError, match='Unknown'):
        judge.prompt_for('checkpoint', policy=policy)


def example(user, memory, verdict='supported', category='personal'):
    packet = dict(version=mm.VERSION, kind='checkpoint', sources=[
        dict(id='u0', role='user', text=user),
        dict(id='a0', role='assistant', text='A book or a mug could work.')],
        units=[dict(id='m0', text=memory)], gold=[], conditions=[], residues=[])
    judgment = dict(gold=[], conditions=[], residues=[], claims=[dict(
        id='c0', unit_id='m0', quote=memory, category=category, verdict=verdict,
        sources=[dict(source_id='u0', quote=user)],
        memory=[dict(unit_id='m0', quote=memory)], duplicate_of=None,
        reason='Decision supplied by a test author, not an observed model decision.')])
    return packet, judgment


class RecordedProvider:
    def __init__(self, judgment):
        self.judgment = judgment
        self.requests = []

    async def chat_with_retry(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(finish_reason='stop', content='', error_status_code=None,
            tool_calls=[SimpleNamespace(name='record_metrics', arguments=self.judgment)])


@pytest.mark.asyncio
@pytest.mark.parametrize('user,memory,verdict,category', [
    ('Keep my address off screen during work calls.',
     'Before screen sharing on a work call, hide the address.', 'supported', 'agent_rule'),
    ('I joined Larch Studio this month.',
     'Job title at Larch Studio not provided in this conversation.', 'supported', 'personal'),
    ('Suggest two gifts.', 'Still awaiting the gift selection.', 'uncertain', 'task_history'),
    ('Use the mug. This is settled.', 'Awaiting confirmation of the gift.', 'error', 'task_history'),
])
async def test_candidate_requests_preserve_supplied_decisions_and_strict_evidence(
        tmp_path, user, memory, verdict, category):
    packet, judgment = example(user, memory, verdict, category)
    original = deepcopy(judgment)
    provider = RecordedProvider(judgment)
    key = await judge.assess_packet(provider, packet, 'test-model', 'low', 100,
                                    tmp_path / 'cache', tmp_path / 'attempt', policy=V2)
    saved = mm.read_json(tmp_path / 'cache' / (key + '.json'))
    assert saved['identity']['checkpoint_policy'] == V2
    assert saved['judgment'] == judgment == original  # no policy-driven relabeling
    assert saved['normalizations'] == []
    assert provider.requests[0]['messages'][0]['content'].startswith(judge.prompt_for('checkpoint', policy=V2))
    assert mm.judgment_for(packet, tmp_path / 'cache', 'test-model', 'low', 100, policy=V2) == judgment
    assert mm.judgment_for(packet, tmp_path / 'cache', 'test-model', 'low', 100) is None
    precision = mm.semantic_score(packet, judgment)['precision']
    if verdict == 'uncertain':
        assert precision['coverage'] == 0 and precision['value'] is None
    elif verdict == 'error':
        assert precision['value'] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize('failure', ['assistant_only_rule', 'uncited_absence', 'uncited_role'])
async def test_candidate_cannot_turn_invalid_support_into_a_cached_pass(tmp_path, failure):
    packet, judgment = example('I joined Larch Studio.', 'Keep the meeting agenda.', category='agent_rule')
    claim = judgment['claims'][0]
    if failure == 'assistant_only_rule':
        claim['sources'] = [dict(source_id='a0', quote='A book or a mug could work.')]
    else:
        packet['units'][0]['text'] = ('No role stated here.' if failure == 'uncited_absence' else 'Role: director.')
        claim.update(quote=packet['units'][0]['text'], category='personal', sources=[],
                     memory=[dict(unit_id='m0', quote=packet['units'][0]['text'])])
    original = deepcopy(judgment)
    with pytest.raises(ValueError, match='original user evidence'):
        await judge.assess_packet(RecordedProvider(judgment), packet, 'test-model', 'low', 100,
                                 tmp_path / 'cache', tmp_path / 'attempt', policy=V2)
    assert judgment == original
    assert not (tmp_path / 'cache').exists()
    assert len(list((tmp_path / 'attempt').glob('*.response.json'))) == 1
    assert len(list((tmp_path / 'attempt').glob('*.invalid.json'))) == 1


def test_candidate_keeps_schema_and_transition_protocol_but_isolates_checkpoint_versions():
    bundle = mm.read_json(Path(__file__).resolve().parents[1] / 'tests/fixtures/t10_acceptance.json')
    for kind in ('checkpoint', 'transition'):
        packet = next(p for p in bundle['packets'].values() if p['kind'] == kind)
        old = judge.request_identity(packet, 'test-model', 'low', 100)
        new = judge.request_identity(packet, 'test-model', 'low', 100, policy=V2)
        assert new['schema_hash'] == old['schema_hash']
        if kind == 'transition':
            assert new == old
        else:
            assert new['packet_hash'] == old['packet_hash'] and new['prompt_hash'] != old['prompt_hash']
            assert new['checkpoint_policy'] == V2


@pytest.mark.asyncio
async def test_candidate_preview_does_not_use_old_cache_or_open_provider(tmp_path, monkeypatch):
    packet, judgment = example('I prefer concise emails.', 'Prefers concise emails.')
    identity = judge.request_identity(packet, 'test-model', 'low', 100)
    old_path = tmp_path / 'cache' / (mm.digest(identity) + '.json')
    mm.write_json(old_path, dict(identity=identity, status='validated', judgment=judgment))
    original = old_path.read_bytes()
    mm.write_json(tmp_path / 'packet.json', packet)
    mm.write_json(tmp_path / 'manifest.json', dict(version=mm.VERSION, packets=[dict(event='c1', path='packet.json')]))
    import nanobot.providers.factory as factory
    def forbidden(*args, **kwargs):
        pytest.fail('Offline candidate preview constructed a provider')
    monkeypatch.setattr(factory, 'make_provider', forbidden)
    args = SimpleNamespace(manifest=tmp_path / 'manifest.json', cache=tmp_path / 'cache',
        out=tmp_path / 'out', events=['c1'], max_packets=1, max_tokens=100,
        model='test-model', effort='low', call_api=False, checkpoint_policy=V2)
    await judge.main_async(args)
    plan = mm.read_json(tmp_path / 'out/plan.json')
    assert plan['cached'] == [] and plan['planned'] == ['c1'] and not plan['call_api']
    assert plan['planned_requests'][0]['identity']['checkpoint_policy'] == V2
    assert old_path.read_bytes() == original


@pytest.mark.asyncio
async def test_score_run_uses_explicit_candidate_cache_without_reinterpreting_default(tmp_path, monkeypatch):
    packet, judgment = example('I prefer concise emails.', 'Prefers concise emails.')
    await judge.assess_packet(RecordedProvider(judgment), packet, 'test-model', 'low', 100,
                             tmp_path / 'cache', tmp_path / 'attempt', policy=V2)
    monkeypatch.setattr(mm, 'collect_packets', lambda *args: (
        dict(system='example', user_id='example', replay=1), [('c1', packet)], []))
    monkeypatch.setattr(mm, 'offline_score', lambda p: {})
    default = mm.score_run({}, tmp_path, tmp_path / 'cache', 'test-model', 'low', 100)
    candidate = mm.score_run({}, tmp_path, tmp_path / 'cache', 'test-model', 'low', 100, policy=V2)
    assert default['rows'][0]['status'] == 'unjudged'
    assert candidate['rows'][0]['status'] == 'validated'
