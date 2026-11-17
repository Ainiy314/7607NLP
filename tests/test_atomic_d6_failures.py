"""Exact paid D6 counterexamples, with source-scoped controlled proposals."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_coverage import request_matches
from harness.atomic_memory import AtomicMemory
from harness.atomic_system import process_source

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'artifacts/t15/atomic_d6'
J=json.loads((BASE/'live/workspace/memory/atomic_journal.json').read_text(encoding='utf-8'))
CALLS=[json.loads(line) for line in (BASE/'judgments.jsonl').read_text(encoding='utf-8').splitlines()]


def test_exact_structure_structuring_proposal_is_not_false_rejected():
    proposal=json.loads(next(r['raw'] for r in CALLS if r['phase']=='supplement' and r['source_id']=='s09:0'))
    atom=proposal['additions'][0]['atom']
    assert request_matches('Can you help me structure it?',[atom])
    assert not request_matches('How should I handle irregular expenses?', [atom])


@pytest.mark.parametrize('source,text',[
    ('Can you help me structure it?','Help structuring the email.'),
    ('What columns should this template have?','Provide template columns.'),
    ('Can you help me write it?','Help writing this email.')])
def test_english_inflections_are_only_a_correspondence_signal(source,text):
    assert request_matches(source,[dict(text=text)])


@pytest.mark.asyncio
async def test_rejected_d6_template_draft_cannot_hide_missing_columns_request(tmp_path,monkeypatch):
    from harness import atomic_system as system
    sid='s13:2'
    j=AtomicMemory(tmp_path,'2026-11-02')
    j.register(J['sources'][sid])
    initial=[deepcopy(J['items'][i]['atom']) for i in ['s13:2#0','s13:2#1']]
    correct=dict(initial[1],text='User asks what columns the budget template should have.')
    phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract': return dict(atoms=deepcopy(initial),complete=True,reason='Replay exact D6 draft')
        if phase=='review':
            return dict(verdict='unsupported' if data['atom']==initial[1] else 'supported',reason='Controlled original-source review')
        if phase=='coverage':
            assert data['atoms']==[initial[0]]  # Rejected claim is excluded.
            return dict(complete=False,reason='Columns question missing after rejection',units=[
                dict(id=0,status='covered',atom_indices=[0],reason='Tool update'),
                dict(id=1,status='uncertain',atom_indices=[],reason='Columns not saved')])
        if phase=='supplement':
            assert data['existing_atoms']==[initial[0]]
            return dict(additions=[dict(unit_id=1,atom=correct)],reason='Recover actual current request only')
        if phase=='coverage_recheck':
            assert data['atoms']==[initial[0],correct]
            return dict(complete=True,reason='Committed-only coverage',units=[
                dict(id=0,status='covered',atom_indices=[0],reason='Tool update'),
                dict(id=1,status='covered',atom_indices=[1],reason='Columns request')])
        pytest.fail('Unexpected or unbounded stage')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,sid)
    assert phases==['extract','review','review','coverage','supplement','review','coverage_recheck']
    assert j.state['items'][sid+'#1']['atom']==initial[1]
    assert j.state['items'][sid+'#1']['status']=='pending'
    assert j.state['items'][sid+'#2']['status']=='committed'
    assert j.state['groups'][sid]['status']=='split'
    text=(tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert correct['text'] in text and initial[1]['text'] not in text
    before=deepcopy(j.state)
    await process_source(None,j,sid)
    assert j.state==before and len(phases)==7


def test_supplement_inventory_is_append_only_once(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-02')
    sid='s13:2'
    j.register(J['sources'][sid])
    original=deepcopy(J['items'][sid+'#0']['atom'])
    j.split(sid,[original],False,'Initial source')
    before=deepcopy(j.state['items'][sid+'#0'])
    addition=dict(original,slot='task_requirement',scope='task:s13',text='Asked for columns.')
    ids=j.append_supplement(sid,[addition],'Controlled append')
    assert ids==[sid+'#1'] and j.state['items'][sid+'#0']==before
    saved=deepcopy(j.state)
    with pytest.raises(ValueError,match='once'): j.append_supplement(sid,[addition],'Cannot append twice')
    assert j.state==saved
