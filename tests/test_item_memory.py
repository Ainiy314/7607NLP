from copy import deepcopy
from types import SimpleNamespace

import pytest

from harness.item_memory import ItemMemory, verify_proposal
from harness.incremental_memory import process_items, bounded_sources
from harness.memory_metrics import read_json
from harness.systems import make_system


def sources():
    return {'u1':dict(role='user',text='I live in Old Town.',order=0),
            'a1':dict(role='assistant',text='Here is the six-week plan.',order=1),
            'u2':dict(role='user',text='I moved to New Town. My class is on Friday.',order=2),
            'u3':dict(role='user',text='I accept this plan.',order=3)}


def proposal(text='Lives in New Town',attribute='home',kind='user_fact',refs=None):
    return dict(action='upsert',kind=kind,subject='user',attribute=attribute,scope='current',
        text=text,sources=refs or [dict(id='u2',quote='I moved to New Town.')],valid_until=None)


def entry(cursor,text):
    return dict(cursor=cursor,content=text)


def test_pending_does_not_block_later_updates_but_cursor_never_skips_it(tmp_path):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Project identity disputed')])
    journal.apply('1:0',None,'uncertain','Unknown project identity',sources())
    journal.register([entry(1,'Project identity disputed'),entry(2,'Moved house\nClass correction')])
    journal.apply('2:0',proposal(),'supported','Explicit move',sources())
    journal.apply('2:1',proposal('Class on Friday','class',refs=[dict(id='u2',quote='My class is on Friday.')]),
                  'supported','Explicit date',sources())
    assert 'Lives in New Town' in (tmp_path/'USER.md').read_text()
    assert 'Class on Friday' in (tmp_path/'USER.md').read_text()
    assert journal.contiguous_cursor() == 0
    assert journal.state['items']['1:0']['status'] == 'pending'
    # A restart retains both accepted updates and unresolved evidence.
    restored = ItemMemory(tmp_path,'2026-01-01')
    assert restored.state == journal.state
    assert restored.contiguous_cursor() == 0


def test_closing_pending_item_advances_cursor_only_after_all_items_terminal(tmp_path):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Disputed'),entry(2,'Moved')])
    journal.apply('1:0',None,'uncertain','Unclear',sources())
    journal.apply('2:0',proposal(),'supported','Explicit',sources())
    ignored = proposal('Not a durable fact')
    ignored['action'] = 'ignore'
    journal.apply('1:0',ignored,'supported','Resolved as one-off content',sources())
    assert journal.contiguous_cursor() == 2


@pytest.mark.parametrize('kind,refs,valid', [
    ('user_fact',[dict(id='a1',quote='Here is the six-week plan.')],False),
    ('assistant_history',[dict(id='a1',quote='Here is the six-week plan.')],True),
    ('accepted_plan',[dict(id='a1',quote='Here is the six-week plan.')],False),
    ('accepted_plan',[dict(id='a1',quote='Here is the six-week plan.'),dict(id='u3',quote='I accept this plan.')],True),
])
def test_fact_type_evidence_boundary(kind,refs,valid):
    p = proposal('Assistant delivered a plan',kind=kind,refs=refs)
    if valid:
        verify_proposal(p,sources())
    else:
        with pytest.raises(ValueError):
            verify_proposal(p,sources())


def test_fabricated_citations_and_multiline_injection_rejected(tmp_path):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Moved')])
    original = deepcopy(journal.state)
    for p in [proposal(refs=[dict(id='u2',quote='Unsaid fact')]),proposal('Fact\n# injected heading')]:
        with pytest.raises(ValueError):
            journal.apply('1:0',p,'supported','Looks okay',sources())
    assert journal.state == original


@pytest.mark.parametrize('field', ['subject', 'attribute', 'scope', 'text'])
@pytest.mark.parametrize('invalid', [None, '   '])
@pytest.mark.asyncio
async def test_invalid_required_field_stays_pending_without_review_or_default(
        tmp_path, monkeypatch, field, invalid):
    from harness import incremental_memory as incremental
    journal = ItemMemory(tmp_path, '2026-01-01')
    journal.register([entry(1, 'Class correction')])
    calls = []

    async def model(ctx, phase, instruction, data, limit):
        calls.append(phase)
        p = proposal('Class on Friday', 'class',
                     refs=[dict(id='u2', quote='My class is on Friday.')])
        p[field] = invalid
        return p

    monkeypatch.setattr(incremental, 'ask', model)
    await process_items(None, journal, sources())
    assert calls == ['propose']
    assert journal.state['items']['1:0']['status'] == 'pending'
    assert journal.state['items']['1:0']['reason'] == 'Empty fact field'
    assert journal.state['facts'] == {}
    assert journal.contiguous_cursor() == 0


def test_late_retry_of_old_pending_assertion_cannot_overwrite_newer_fact(tmp_path):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Old home'),entry(2,'New home')])
    journal.apply('1:0',None,'uncertain','Unclear initially',sources())
    journal.apply('2:0',proposal(),'supported','New move',sources())
    old = proposal('Lives in Old Town',refs=[dict(id='u1',quote='I live in Old Town.')])
    journal.apply('1:0',old,'supported','Old source',sources())
    assert journal.state['items']['1:0']['status']=='pending'
    assert 'Lives in New Town' in (tmp_path/'USER.md').read_text()
    assert 'Lives in Old Town' not in (tmp_path/'USER.md').read_text()


def test_render_recovery_and_inclusive_expiry(tmp_path,monkeypatch):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Travel')])
    p = proposal('Temporary visit',attribute='travel')
    p['valid_until']='2026-01-01'
    def interrupted():
        raise OSError('simulated interrupted publication')
    monkeypatch.setattr(journal,'publish',interrupted)
    with pytest.raises(OSError):
        journal.apply('1:0',p,'supported','Explicit',sources())
    restored = ItemMemory(tmp_path,'2026-01-01')
    assert 'Temporary visit' in (tmp_path/'USER.md').read_text()
    assert restored.contiguous_cursor()==1
    tomorrow = ItemMemory(tmp_path,'2026-01-02')
    assert 'Temporary visit' not in (tmp_path/'USER.md').read_text()
    assert tomorrow.state['facts']  # Expiry only changes active publication, not audit history.


def test_changed_archive_rejected_and_terminal_commit_not_duplicated(tmp_path):
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Moved')])
    journal.apply('1:0',proposal(),'supported','Explicit',sources())
    n = len(journal.state['events'])
    journal.apply('1:0',proposal(),'supported','Repeated',sources())
    assert len(journal.state['events'])==n
    with pytest.raises(ValueError,match='identity'):
        journal.register([entry(1,'Different source')])


@pytest.mark.asyncio
async def test_model_uncertainty_stays_local_and_pending_not_automatically_retried(tmp_path,monkeypatch):
    from harness import incremental_memory as incremental
    journal = ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Disputed\nMoved')])
    calls=[]
    async def model(ctx,phase,instruction,data,limit):
        calls.append((phase,data['candidate']))
        if phase=='propose': return proposal()
        return dict(verdict='uncertain' if data['candidate']=='Disputed' else 'supported',reason='Evidence checked')
    monkeypatch.setattr(incremental,'ask',model)
    await process_items(None,journal,sources())
    assert journal.state['items']['1:0']['status']=='pending'
    assert journal.state['items']['1:1']['status']=='committed'
    n=len(calls)
    await process_items(None,journal,sources())
    assert len(calls)==n
    assert 'Lives in New Town' in (tmp_path/'USER.md').read_text()


@pytest.mark.asyncio
async def test_two_real_archive_sessions_continue_after_earlier_dispute(tmp_path,monkeypatch):
    from nanobot.agent.memory import MemoryStore
    from harness import incremental_memory as incremental
    store=MemoryStore(tmp_path)
    store.append_history('Disputed project',session_key='s01')
    async def compact(key):
        return None
    async def model(ctx,phase,instruction,data,limit):
        if phase=='propose': return proposal()
        return dict(verdict='uncertain' if data['candidate']=='Disputed project' else 'supported',reason='Checked')
    monkeypatch.setattr(incremental,'ask',model)
    ctx=SimpleNamespace(workspace=tmp_path,session_index=1,user=dict(user_id='test',sessions=[
        dict(session_id='s01',date='2026-01-01',dialogue=[dict(role='user',content='I live in Old Town.')]),
        dict(session_id='s02',date='2026-01-02',dialogue=[dict(role='user',content='I moved to New Town.')])]),
        session_key=lambda sid:sid,bot=SimpleNamespace(runtime=SimpleNamespace(compact_session=compact),
            _loop=SimpleNamespace(context=SimpleNamespace(memory=store))))
    system=incremental.IncrementalMemory()
    # Use source IDs produced by the real bounded-source adapter.
    def new_proposal():
        return proposal(refs=[dict(id='s02:0',quote='I moved to New Town.')])
    async def model(ctx,phase,instruction,data,limit):
        if phase=='propose':
            return (proposal(refs=[dict(id='s01:0',quote='I live in Old Town.')])
                    if data['candidate']=='Disputed project' else new_proposal())
        return dict(verdict='uncertain' if data['candidate']=='Disputed project' else 'supported',reason='Checked')
    monkeypatch.setattr(incremental,'ask',model)
    first=await system.after_session(ctx,dict(session_id='s01'))
    assert first['item_pending']==1 and store.get_last_dream_cursor()==0
    assert not first['dream'][-1].startswith('completed')
    store.append_history('Moved house',session_key='s02')
    ctx.session_index=2
    second=await system.after_session(ctx,dict(session_id='s02'))
    assert second['item_pending']==1 and store.get_last_dream_cursor()==0
    assert 'Lives in New Town' in (tmp_path/'USER.md').read_text()
    assert read_json(tmp_path/'memory/item_journal.json')['items']['2:0']['status']=='committed'


def test_reusing_source_id_with_changed_text_is_rejected(tmp_path):
    journal=ItemMemory(tmp_path,'2026-01-01')
    journal.register([entry(1,'Moved'),entry(2,'Correction')])
    journal.apply('1:0',proposal(),'supported','Explicit',sources())
    modified=sources()
    modified['u2']['text']='I moved to New Town. Another source changed.'
    before=deepcopy(journal.state)
    with pytest.raises(ValueError,match='Source identity'):
        journal.apply('2:0',proposal(),'supported','Explicit',modified)
    assert journal.state==before


def test_sources_exclude_future_and_gold_but_retain_assistant_history():
    ctx=SimpleNamespace(session_index=1,user=dict(gold='SECRET_GOLD',sessions=[
        dict(session_id='s01',date='2026-01-01',dialogue=[dict(role='user',content='Request'),dict(role='assistant',content='Delivered')]),
        dict(session_id='s02',date='2026-01-02',dialogue=[dict(role='user',content='SECRET_FUTURE')])]))
    rows=bounded_sources(ctx)
    assert set(rows)=={'s01:0','s01:1'}
    assert rows['s01:1']['role']=='assistant'
    assert 'SECRET' not in str(rows)
    assert make_system('revise_merge_items').name=='revise_merge_items'
    assert make_system('revise_merge').name=='revise_merge'
