"""D4 source replay with controlled model stubs; never invokes a provider."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_memory import AtomicMemory
from harness.atomic_system import process_source

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/atomic_d4/live/workspace/memory/atomic_journal.json').read_text(encoding='utf-8'))
SID='s13:6'
BASE=[J['items'][i]['atom'] for i in ['s13:6#0','s13:6#1']]
ADDITION=dict(BASE[1],text='Wants guidance on irregular expenses such as car repairs or annual bills.')


def accounting(data,recovered):
    return dict(complete=recovered,reason='Controlled original-source coverage',units=[
        dict(id=0,status='covered',atom_indices=[0,1],reason='Manager and quick-review request'),
        dict(id=1,status='covered' if recovered else 'uncertain',atom_indices=[2] if recovered else [],
             reason='Expense question represented' if recovered else 'Expense question omitted')])


def journal(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-02')
    j.register(J['sources'][SID])
    return j


def install(monkeypatch,reply=None,verdict='supported',recheck_error=None,supplement_error=None):
    from harness import atomic_system as system
    calls=[]
    originals=deepcopy(BASE)
    async def fake(ctx,phase,data,prompt,limit):
        calls.append((phase,deepcopy(data)))
        if phase=='extract':
            return dict(atoms=deepcopy(BASE),complete=False,reason='Controlled D4 missing request')
        if phase=='coverage': return accounting(data,False)
        if phase=='supplement':
            assert data['existing_atoms']==originals
            assert [u['id'] for u in data['uncovered_units']]==[1]
            assert data['uncovered_units'][0]['text']==J['sources'][SID]['text'].split('. ',1)[1]
            if supplement_error: raise supplement_error
            return deepcopy(reply if reply is not None else dict(additions=[dict(unit_id=1,atom=ADDITION)],reason='Recover original request only'))
        if phase=='coverage_recheck':
            assert data['atoms'][:2]==originals
            if recheck_error: raise recheck_error
            return accounting(data,True)
        if phase=='review':
            return dict(verdict=verdict if data['atom']['text']==ADDITION['text'] else 'supported',
                        reason='Controlled source review')
        raise AssertionError('Unexpected/unbounded phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    return calls


@pytest.mark.asyncio
async def test_d4_request_recovered_once_without_editing_existing_atoms(tmp_path,monkeypatch):
    j=journal(tmp_path)
    calls=install(monkeypatch)
    await process_source(None,j,SID)
    assert [p for p,_ in calls]==['extract','review','review','coverage','supplement','review','coverage_recheck']
    assert [j.state['items'][SID+'#'+str(i)]['atom'] for i in range(2)]==BASE
    assert all(v['status']=='committed' for v in j.state['items'].values())
    assert j.state['groups'][SID]['status']=='split'
    text=(tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert ADDITION['text'] in text and 'budget review to be quick' in text
    before=deepcopy(j.state)
    await process_source(None,j,SID)
    assert j.state==before and len(calls)==7
    assert any(a['stage']=='supplement_validated' for a in j.state['groups'][SID]['extraction_attempts'])


@pytest.mark.asyncio
@pytest.mark.parametrize('mutation',['wrong_unit','boolean_unit','replace','wrong_scope','wrong_slot','wrong_source','unrelated','dates','edit_existing'])
async def test_unsafe_additions_do_not_change_clear_independent_items(tmp_path,monkeypatch,mutation):
    j=journal(tmp_path)
    entry=dict(unit_id=1,atom=deepcopy(ADDITION))
    if mutation=='wrong_unit': entry['unit_id']=0
    elif mutation=='boolean_unit': entry['unit_id']=True
    elif mutation=='replace': entry['atom']['supersedes']=[SID+'#0']
    elif mutation=='wrong_scope': entry['atom']['scope']='task:s99'
    elif mutation=='wrong_slot': entry['atom']['slot']='manager'
    elif mutation=='wrong_source': entry['atom']['source_ids']=['s17:0']
    elif mutation=='unrelated': entry['atom']['text']='Wants a completely different holiday plan.'
    elif mutation=='dates': entry['atom']['since']='2026-11-03'
    else: entry['atom']=deepcopy(BASE[1])
    calls=install(monkeypatch,reply=dict(additions=[entry],reason='Controlled unsafe response'))
    await process_source(None,j,SID)
    assert j.state['groups'][SID]['status']=='pending'
    assert [v['atom'] for v in j.state['items'].values()]==BASE
    assert all(v['status']=='committed' for v in j.state['items'].values())
    assert not any(p=='coverage_recheck' for p,_ in calls)


@pytest.mark.asyncio
@pytest.mark.parametrize('reply',[dict(additions=[],reason='Cannot recover'),
    dict(additions=[],reason=''),dict(atoms=[ADDITION]),
    dict(additions=[dict(unit_id=1,atom=ADDITION)]*9,reason='Unbounded inventory')])
async def test_empty_or_malformed_supplement_remains_pending_without_retry(tmp_path,monkeypatch,reply):
    j=journal(tmp_path)
    calls=install(monkeypatch,reply=reply)
    await process_source(None,j,SID)
    assert j.state['groups'][SID]['status']=='pending'
    assert len(j.state['facts'])==2
    await process_source(None,j,SID)
    assert sum(p=='supplement' for p,_ in calls)==1


@pytest.mark.asyncio
@pytest.mark.parametrize('verdict',['unsupported','uncertain'])
async def test_coverage_cannot_authorize_unsupported_supplement(tmp_path,monkeypatch,verdict):
    j=journal(tmp_path)
    install(monkeypatch,verdict=verdict)
    await process_source(None,j,SID)
    assert j.state['items'][SID+'#2']['status']=='pending'
    assert ADDITION['text'] not in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert len(j.state['facts'])==2
    # Coverage can be complete at inventory level while semantic resolution is not.
    assert j.unresolved()['items']>0


@pytest.mark.asyncio
async def test_truncated_recheck_preserves_reviewed_addition_but_not_complete_claim(tmp_path,monkeypatch):
    j=journal(tmp_path)
    calls=install(monkeypatch,recheck_error=ValueError('Atomic response truncated'))
    await process_source(None,j,SID)
    assert j.state['groups'][SID]['status']=='pending'
    assert len(j.state['facts'])==3
    assert sum(p=='supplement' for p,_ in calls)==1


@pytest.mark.asyncio
async def test_provider_or_budget_error_propagates_without_inventing_completion(tmp_path,monkeypatch):
    from harness.budget import BudgetStop
    j=journal(tmp_path)
    install(monkeypatch,supplement_error=BudgetStop('Controlled budget stop'))
    with pytest.raises(BudgetStop): await process_source(None,j,SID)
    assert len(j.state['facts'])==2
    assert j.state['groups'][SID]['status']=='pending'
    assert ADDITION['text'] not in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')


@pytest.mark.asyncio
async def test_already_pending_d4_group_is_not_reopened(tmp_path,monkeypatch):
    j=journal(tmp_path)
    j.split(SID,deepcopy(BASE),False,'Old run pending; no silent recovery')
    before=deepcopy(j.state)
    async def fail(*_,**__): pytest.fail('Stored pending groups must not trigger calls')
    from harness import atomic_system as system
    monkeypatch.setattr(system,'call',fail)
    await process_source(None,j,SID)
    assert j.state==before


def test_v23_journal_is_not_silently_migrated(tmp_path):
    p=tmp_path/'memory/atomic_journal.json'
    p.parent.mkdir()
    p.write_text(json.dumps(dict(version='atomic-memory-v2.3')),encoding='utf-8')
    with pytest.raises(ValueError,match='Wrong atomic journal version'):
        AtomicMemory(tmp_path,'2026-11-02')


@pytest.mark.asyncio
async def test_no_supplement_when_original_coverage_is_complete(tmp_path,monkeypatch):
    j=journal(tmp_path)
    calls=[]
    from harness import atomic_system as system
    async def fake(ctx,phase,data,prompt,limit):
        calls.append(phase)
        if phase=='extract':
            return dict(atoms=deepcopy(BASE+[ADDITION]),complete=True,reason='All original requests included')
        if phase=='coverage': return accounting(data,True)
        if phase=='review': return dict(verdict='supported',reason='Controlled source review')
        pytest.fail('Complete source must not invoke supplement/recheck')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,SID)
    assert calls==['extract','review','review','review','coverage']
    assert len(j.state['facts'])==3


@pytest.mark.asyncio
async def test_valid_addition_survives_independent_bad_supplement_sibling(tmp_path,monkeypatch):
    j=journal(tmp_path)
    reply=dict(additions=[dict(unit_id=0,atom=deepcopy(BASE[0])),
                          dict(unit_id=1,atom=ADDITION)],reason='One unsafe sibling and one clear request')
    install(monkeypatch,reply=reply)
    await process_source(None,j,SID)
    assert len(j.state['facts'])==3
    assert j.state['groups'][SID]['status']=='split'
    log=j.state['groups'][SID]['extraction_attempts']
    validated=next(r for r in log if r['stage']=='supplement_validated')
    assert len(validated['errors']['rejected'])==1


@pytest.mark.asyncio
async def test_supplement_does_not_edit_previously_accepted_fact(tmp_path,monkeypatch):
    j=journal(tmp_path)
    old=deepcopy(J['items']['s02:0#0']['atom'])
    j.register(J['sources']['s02:0'])
    j.split('s02:0',[old],True,'Earlier employer source')
    j.review('s02:0#0','supported','Controlled source-supported employer')
    before=deepcopy(j.state['facts'])
    install(monkeypatch)
    await process_source(None,j,SID)
    assert all(j.state['facts'][key]==value for key,value in before.items())
    assert j.state['items']['s02:0#0']['atom']==old


@pytest.mark.asyncio
async def test_truncated_supplement_keeps_original_manager_and_review_request(tmp_path,monkeypatch):
    j=journal(tmp_path)
    calls=install(monkeypatch,supplement_error=ValueError('Atomic response truncated'))
    await process_source(None,j,SID)
    assert len(j.state['facts'])==2
    assert j.state['groups'][SID]['status']=='pending'
    assert sum(p=='supplement' for p,_ in calls)==1


def test_invalid_linked_atom_cannot_crash_request_guard():
    from harness.atomic_coverage import request_matches
    assert not request_matches('How should I handle irregular expenses?',[None])
    assert not request_matches('How should I handle irregular expenses?',[dict(text=None)])
