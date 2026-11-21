from copy import deepcopy
from types import SimpleNamespace

import pytest

from harness import staged_memory_judge as staged, memory_judge as joint
from harness.memory_metrics import read_json, write_json, VERSION
from harness.citation_protocol import SOURCE_ID


def case():
    packet = dict(version=VERSION, kind='checkpoint', sources=[dict(id='u0', role='user', text='I prefer short emails.')],
        units=[dict(id='m0', text='Prefers short emails.'), dict(id='m1', text='Likes short emails.')],
        gold=[], conditions=[], residues=[])
    raw = dict(gold=[], conditions=[], residues=[], claims=[dict(id=f'c{i}', unit_id=u['id'],
        quote=u['text'], verdict='supported', category='personal', duplicate_of=None,
        reason='Authored offline example.', sources=[dict(source_id='u0')],
        memory=[dict(unit_id=u['id'], quote=u['text'])]) for i,u in enumerate(packet['units'])])
    return packet, raw


class Provider:
    def __init__(self, facts, groups):
        self.facts, self.groups, self.calls = facts, groups, []
    async def chat_with_retry(self, **kwargs):
        name = kwargs['tools'][0]['function']['name']
        self.calls.append(name)
        arguments = self.facts if name == 'record_facts' else dict(groups=self.groups)
        return SimpleNamespace(finish_reason='stop', content='',
            tool_calls=[SimpleNamespace(name=name, arguments=deepcopy(arguments))])


async def assess(provider, packet, tmp_path, resume=None):
    return await staged.assess_checkpoint(provider, packet, 'test', 'low', 100,
        joint.SCOPED_CHECKPOINT_POLICY, SOURCE_ID, tmp_path/'cache', tmp_path/'attempt', resume)


@pytest.mark.asyncio
async def test_only_both_completed_stages_publish_final_score_and_cache(tmp_path):
    packet, raw = case()
    original = deepcopy(raw)
    provider = Provider(raw, [['c1', 'c0']])
    key = await assess(provider, packet, tmp_path)
    assert provider.calls == ['record_facts', 'record_groups']
    pending = read_json(tmp_path/'attempt/facts.pending.json')
    assert pending['metrics'] is None and pending['complete'] is False
    assert pending['facts_identity']['stage'] == 'facts'
    saved = read_json(tmp_path/'cache'/(key+'.json'))
    assert saved['judgment']['claims'][1]['duplicate_of'] == 'c0'
    assert raw == original
    assert read_json(tmp_path/'attempt/metrics.json')['complete'] is True
    staged.validate_cache(packet, saved, saved['identity'])
    # No new provider requests for an identical complete cache.
    await assess(provider, packet, tmp_path)
    assert len(provider.calls) == 2
    saved['grouping_identity']['facts_hash'] = 'different'
    with pytest.raises(ValueError, match='different facts'):
        staged.validate_cache(packet, saved, saved['identity'])


@pytest.mark.asyncio
async def test_failed_grouping_preserves_pending_without_whole_score_and_can_resume(tmp_path):
    packet, raw = case()
    provider = Provider(raw, [['c0', 'missing']])
    with pytest.raises(ValueError):
        await assess(provider, packet, tmp_path)
    pending = tmp_path/'attempt/facts.pending.json'
    assert pending.exists() and not (tmp_path/'attempt/metrics.json').exists()
    assert not list((tmp_path/'cache').glob('*.json'))
    resumed = Provider(None, [['c0', 'c1']])
    await staged.assess_checkpoint(resumed, packet, 'test', 'low', 100,
        joint.SCOPED_CHECKPOINT_POLICY, SOURCE_ID, tmp_path/'cache', tmp_path/'resume', pending)
    assert resumed.calls == ['record_groups']


@pytest.mark.asyncio
async def test_changed_pending_or_old_pointer_response_cannot_be_repaired(tmp_path):
    packet, raw = case()
    raw['claims'][1]['duplicate_of'] = 'c0'
    with pytest.raises(ValueError, match='schema'):
        await assess(Provider(raw, []), packet, tmp_path)
    assert not (tmp_path/'attempt/facts.pending.json').exists()
    assert not list((tmp_path/'cache').glob('*.json'))


@pytest.mark.asyncio
async def test_resume_validates_request_identity_before_any_provider_call(tmp_path):
    packet, raw = case()
    with pytest.raises(ValueError):
        await assess(Provider(raw, [['unknown','c0']]), packet, tmp_path)
    pending = read_json(tmp_path/'attempt/facts.pending.json')
    pending['identity']['max_tokens'] = 101
    path = tmp_path/'tampered.json'
    write_json(path, pending)
    provider = Provider(None, [])
    with pytest.raises(ValueError, match='another request'):
        await staged.assess_checkpoint(provider, packet, 'test', 'low', 100,
            joint.SCOPED_CHECKPOINT_POLICY, SOURCE_ID, tmp_path/'cache', tmp_path/'resume', path)
    assert provider.calls == []


@pytest.mark.asyncio
async def test_supported_reminder_with_assistant_only_source_stops_before_grouping(tmp_path):
    packet, raw = case()
    packet['sources'].append(dict(id='a0', role='assistant', text='I suggest short emails.'))
    raw['claims'][0]['sources'] = [dict(source_id='a0')]
    provider = Provider(raw, [])
    with pytest.raises(ValueError, match='original user evidence'):
        await assess(provider, packet, tmp_path)
    assert provider.calls == ['record_facts']
    assert not (tmp_path/'attempt/facts.pending.json').exists()
    assert not (tmp_path/'attempt/metrics.json').exists()
    assert not list((tmp_path/'cache').glob('*.json'))


@pytest.mark.asyncio
async def test_preview_never_opens_provider(tmp_path, monkeypatch):
    packet, _ = case()
    write_json(tmp_path/'packet.json', packet)
    write_json(tmp_path/'manifest.json', dict(version=VERSION, packets=[dict(event='c1',path='packet.json')]))
    import nanobot.providers.factory as factory
    def forbidden(*args, **kwargs):
        pytest.fail('Preview opened provider')
    monkeypatch.setattr(factory, 'make_provider', forbidden)
    args = SimpleNamespace(manifest=tmp_path/'manifest.json', cache=tmp_path/'cache', out=tmp_path/'out',
        events=['c1'], max_packets=1, model='test', effort='low', max_tokens=100,
        policy=joint.SCOPED_CHECKPOINT_POLICY, citation_protocol=SOURCE_ID, resume_facts=None,
        call_api=False, budget_usd=None, max_calls=None)
    await staged.main_async(args)
    assert read_json(tmp_path/'out/plan.json')['call_api'] is False
