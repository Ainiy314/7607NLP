from types import SimpleNamespace
import pytest
from harness import revise_evidence as evidence
from harness.systems import make_system


def context():
    return SimpleNamespace(session_index=1, user={'gold':'GOLD_SENTINEL', 'sessions':[
        dict(session_id='s01',date='2026-01-01',dialogue=[dict(role='user',content='Original project'),
            dict(role='assistant',content='ASSISTANT_SENTINEL')]),
        dict(session_id='s02',date='2026-01-02',dialogue=[dict(role='user',content='FUTURE_SENTINEL')])]})


def test_original_user_evidence_excludes_assistants_future_and_gold():
    ctx = context()
    rows = evidence.collect_user_evidence(ctx)
    assert rows == [dict(source_id='s01:0',role='user',timestamp='2026-01-01',quote='Original project')]
    assert 'SENTINEL' not in evidence.evidence_instruction(rows)
    ctx.session_index = 0
    with pytest.raises(ValueError):
        evidence.collect_user_evidence(ctx)


@pytest.mark.asyncio
async def test_candidate_wires_same_original_sources_into_plan_and_guard(monkeypatch):
    seen = []
    async def planner(ctx, cursor, **kwargs):
        seen.append(kwargs['source_evidence'])
        return 'plan'
    async def guard(ctx, before, after, cursor, **kwargs):
        seen.append(kwargs['source_evidence'])
        return False, 'identity uncertain'
    monkeypatch.setattr(evidence, 'plan_batch', planner)
    monkeypatch.setattr(evidence, 'validate_edit', guard)
    system = make_system('revise_merge_evidence')
    assert make_system('revise_merge').name == 'revise_merge'
    ctx = context()
    assert await system.plan(ctx,1) == 'plan'
    assert await system.validate(ctx,{}, {},1) == (False,'identity uncertain')
    assert seen[0] == seen[1] == evidence.collect_user_evidence(ctx)


@pytest.mark.asyncio
async def test_original_sources_reach_real_planner_and_validator_requests(tmp_path):
    import json
    from nanobot.agent.memory import MemoryStore
    from harness.systems import write_memory
    ctx = context()
    write_memory(tmp_path, {'USER.md':'- Old fact', 'SOUL.md':'', 'memory/MEMORY.md':''})
    store = MemoryStore(tmp_path)
    store.append_history('New project summary', session_key='s01')
    calls = []
    async def chat(**kwargs):
        calls.append(kwargs)
        body = kwargs['messages'][0]['content']
        if len(calls) == 1:
            candidates = json.loads(body.split('DATA:\n')[-1])
            answer = [dict(candidate_id=c['candidate_id'],relation='unrelated',targets=[],
                           instruction='Keep the project scoped to source s01:0') for c in candidates]
        else:
            answer = dict(valid=False,reason='Project identity unconfirmed')
        return SimpleNamespace(content=json.dumps(answer), finish_reason='stop')
    ctx.workspace = tmp_path
    ctx.bot = SimpleNamespace(_loop=SimpleNamespace(context=SimpleNamespace(memory=store),
        model='fake',provider=SimpleNamespace(chat_with_retry=chat)))
    candidate = evidence.ReviseMergeEvidence()
    editor_text = await candidate.plan(ctx,1)
    assert 'Original project' in editor_text
    assert await candidate.validate(ctx, {'SOUL.md':''}, {'SOUL.md':''},1) == (False,'Project identity unconfirmed')
    assert len(calls) == 2
    for call in calls:
        body = call['messages'][0]['content']
        assert 'Original project' in body and 's01:0' in body
        assert 'SENTINEL' not in body
        assert 'complaint was withdrawn' in body


@pytest.mark.asyncio
async def test_evidence_survives_invalid_classifier_fallback(tmp_path, monkeypatch):
    from nanobot.agent.memory import MemoryStore
    from harness import revise_merge
    from harness.systems import write_memory
    write_memory(tmp_path, {'USER.md':'', 'SOUL.md':'', 'memory/MEMORY.md':''})
    store = MemoryStore(tmp_path)
    store.append_history('New project summary', session_key='s01')
    ctx = context()
    ctx.workspace = tmp_path
    ctx.bot = SimpleNamespace(_loop=SimpleNamespace(context=SimpleNamespace(memory=store)))
    async def failed(*args):
        return None, [], 'invalid classifier'
    monkeypatch.setattr(revise_merge, 'request_plan', failed)
    text = await evidence.ReviseMergeEvidence().plan(ctx,1)
    assert 'Original project' in text and 's01:0' in text
    assert 'SENTINEL' not in text
