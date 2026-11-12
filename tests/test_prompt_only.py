import asyncio
import hashlib
import json
from types import SimpleNamespace

import pytest
import nanobot.agent.memory as memory

from harness import prompt_only, runtime, systems
from harness.candidate_archive import install_template_hook, _EXTRA


@pytest.mark.asyncio
async def test_setup_builds_real_dream_override_and_preserves_checkpoint_processing(tmp_path):
    store=memory.MemoryStore(tmp_path)
    async def archive(messages, **kwargs):
        return 'ordinary checkpoint'
    ctx=SimpleNamespace(workspace=tmp_path, user={'gold_state':'HIDDEN_GOLD'},
        bot=SimpleNamespace(_loop=SimpleNamespace(context=SimpleNamespace(memory=store),
            consolidator=SimpleNamespace(archiver=SimpleNamespace(archive=archive)))))
    system=systems.make_system('prompt_only')
    await system.setup(ctx)
    cursor=store.append_history('- [permanent] User prefers concise replies.',session_key='s1')
    dream,last=store.build_dream_prompt()
    policy=(prompt_only.PROMPTS/'prompt_only_dream.md').read_text(encoding='utf-8')
    assert policy in dream and 'User prefers concise replies.' in dream and last==cursor
    assert store.get_last_dream_cursor()==0  # Setup/building instructions does not consume work.
    assert 'HIDDEN_GOLD' not in dream
    manifest=json.loads((tmp_path/'prompts/prompt_only_manifest.json').read_text())
    actual=(tmp_path/'prompts/dream.md').read_text(encoding='utf-8')
    assert manifest['effective_dream_sha256']==hashlib.sha256(actual.encode()).hexdigest()
    # Default stores in other workspaces retain the original template.
    other=memory.MemoryStore(tmp_path/'other')
    assert other._dream_template()==memory.MemoryStore.default_dream_prompt()
    with pytest.raises(ValueError,match='already'):
        await system.setup(ctx)


@pytest.mark.asyncio
@pytest.mark.parametrize('candidate_first',[True,False])
async def test_concurrent_bots_and_candidate_hook_remain_isolated(monkeypatch,candidate_first):
    monkeypatch.setattr(memory,'render_template',lambda name,**kwargs:'BASE '+name)
    if candidate_first:
        install_template_hook()
    async def archive(messages,**kwargs):
        await asyncio.sleep(0)
        return memory.render_template('agent/consolidator_archive.md')
    first=SimpleNamespace(archive=archive)
    prompt_only.attach_archive_policy(first,'POLICY_A')
    if not candidate_first:
        install_template_hook()
    second=SimpleNamespace(archive=archive)
    prompt_only.attach_archive_policy(second,'POLICY_B')

    async def candidate():
        token=_EXTRA.set(' CANDIDATE_POLICY')
        try:
            return await archive([])
        finally:
            _EXTRA.reset(token)

    a,b,normal,c=await asyncio.gather(first.archive([]),second.archive([]),archive([]),candidate())
    assert a.count('POLICY_A')==1 and 'POLICY_B' not in a and 'CANDIDATE_POLICY' not in a
    assert b.count('POLICY_B')==1 and 'POLICY_A' not in b
    assert normal=='BASE agent/consolidator_archive.md'
    assert c=='BASE agent/consolidator_archive.md CANDIDATE_POLICY'
    assert prompt_only._ARCHIVE_POLICY.get()==''
    assert memory.render_template('agent/dream.md')=='BASE agent/dream.md'


@pytest.mark.asyncio
@pytest.mark.parametrize('persist',[True,False])
async def test_archive_wrapper_preserves_input_persistence_and_return(monkeypatch,persist):
    monkeypatch.setattr(memory,'render_template',lambda name,**kwargs:'BASE')
    source=[dict(role='user',content='Keep this fact')]
    marker=object()
    seen=[]
    async def archive(messages,**kwargs):
        assert messages is source
        seen.append(kwargs)
        assert memory.render_template('agent/consolidator_archive.md')=='BASE\n\nPOLICY'
        return marker
    archiver=SimpleNamespace(archive=archive)
    prompt_only.attach_archive_policy(archiver,'POLICY')
    kwargs=dict(persist=persist,session_key='s1',previous_summary='old checkpoint')
    assert await archiver.archive(source,**kwargs) is marker
    assert seen==[kwargs]


@pytest.mark.asyncio
async def test_archive_exception_resets_override(monkeypatch):
    monkeypatch.setattr(memory,'render_template',lambda name,**kwargs:'BASE')
    async def archive(messages,**kwargs):
        assert 'POLICY' in memory.render_template('agent/consolidator_archive.md')
        raise RuntimeError('provider failure')
    archiver=SimpleNamespace(archive=archive)
    prompt_only.attach_archive_policy(archiver,'POLICY')
    with pytest.raises(RuntimeError,match='provider failure'):
        await archiver.archive([])
    assert memory.render_template('agent/consolidator_archive.md')=='BASE'


def test_cannot_mix_candidate_and_prompt_only_policies_on_same_archiver():
    archiver=SimpleNamespace(_candidate_attached=True)
    with pytest.raises(ValueError,match='already'):
        prompt_only.attach_archive_policy(archiver,'POLICY')


@pytest.mark.asyncio
@pytest.mark.parametrize('checkpoint',[False,True])
async def test_original_maintenance_cadence_and_stages_are_used(tmp_path,monkeypatch,checkpoint):
    calls=[]
    async def compact(key):
        calls.append(('compact',key,runtime.STAGE.get()))
    async def dream(ctx,**kwargs):
        assert kwargs=={}  # No planner, independent validator or alternate tool factory.
        calls.append(('dream',ctx.session_index,runtime.STAGE.get()))
        return ['completed']
    monkeypatch.setattr(systems,'run_dream',dream)
    ctx=systems.RunContext(bot=SimpleNamespace(runtime=SimpleNamespace(compact_session=compact)),
        workspace=tmp_path,user=dict(user_id='u',sessions=[{}, {}, {}]),
        options=dict(dream_every=2,checkpoint_sessions={'s1'} if checkpoint else set()))
    system=systems.make_system('prompt_only')
    outputs=[]
    for i in (1,2,3):
        ctx.session_index=i
        outputs.append(await system.after_session(ctx,dict(session_id=f's{i}')))
    assert len([c for c in calls if c[0]=='compact'])==3
    assert [c[1] for c in calls if c[0]=='dream']==([1,2,3] if checkpoint else [2,3])
    assert all(c[0]==c[2] for c in calls)
    assert outputs[0]['dream']==(['completed'] if checkpoint else ['skipped (cadence)'])


@pytest.mark.asyncio
async def test_checkpoint_does_not_perform_programmatic_expiry(tmp_path):
    path=tmp_path/'USER.md'
    path.write_text('- Temporary visit until 2026-01-01.\n',encoding='utf-8')
    before=path.read_bytes()
    ctx=SimpleNamespace(workspace=tmp_path)
    assert await systems.make_system('prompt_only').before_checkpoint(ctx,dict(now='2026-11-13'))=={}
    assert path.read_bytes()==before


@pytest.mark.asyncio
async def test_answers_use_original_tool_free_ephemeral_path():
    seen=[]
    async def answer(prompt,**kwargs):
        seen.append((prompt,kwargs))
        return SimpleNamespace(content='B')
    ctx=SimpleNamespace(bot=SimpleNamespace(_loop=SimpleNamespace(process_direct=answer)))
    assert await systems.make_system('prompt_only').answer(ctx,'question','probe1')=='B'
    assert seen[0][1]['ephemeral'] is True and seen[0][1]['session_key']=='probe1'
    assert seen[0][1]['tools'].get_definitions()==[]
