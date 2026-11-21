"""Replay the actual r521 split-repair failure; keep invalid siblings pending."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from harness.atomic_memory import AtomicMemory

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r521/atomic_journal.json').read_text(encoding='utf-8'))
CALLS=[json.loads(line) for line in (ROOT/'artifacts/t15/r521/judgments.jsonl').read_text(encoding='utf-8').splitlines()]


@pytest.mark.asyncio
@pytest.mark.parametrize('bad_sibling',['actual_personal_role','null_text'])
async def test_valid_employer_survives_invalid_child_from_same_repair(tmp_path,monkeypatch,bad_sibling):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-09-14');j.register(J['sources']['s02:0'])
    replies={phase:next(json.loads(r['raw']) for r in CALLS if r['source_id']=='s02:0' and r['phase']==phase) for phase in ['extract','repair']}
    if bad_sibling=='null_text':replies['repair']['repairs'][0]['atoms'][1]['text']=None
    reviews=[]
    async def fake(ctx,phase,data,prompt,limit):
        if phase in replies:return deepcopy(replies[phase])
        if phase=='review':
            assert data['atom']['slot'] in {'employer','pet'}
            reviews.append(data['atom']['slot'])
            return dict(verdict='supported',reason='Controlled original-source review of separate valid facts')
        if phase=='coverage':
            assert data['state_index_only'] is True
            return dict(complete=True,reason='History and independently accepted state accounted separately',units=[
                dict(id=u['id'],status='covered',atom_indices=[next(i for i,a in enumerate(data['atoms']) if a['slot']=='source_note' and a['text'].endswith(u['text']))],reason='Exact source retained') for u in data['source_units']])
        pytest.fail('Unexpected phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    await system.process_source(None,j,'s02:0',allow_source_notes=True,preserve_all_sources=True,state_index_only=True)
    accepted=[v['atom'] for v in j.state['facts'].values()]
    pending=[v for v in j.state['items'].values() if v['status']=='pending']
    assert any(a['slot']=='employer' and a['text']=='Employer is Northwind Analytics.' for a in accepted)
    assert any(a['slot']=='pet' for a in accepted)
    assert len(pending)==1 and pending[0]['atom']['slot']=='role'
    assert pending[0]['atom']['text']==replies['repair']['repairs'][0]['atoms'][1]['text']
    assert sorted(reviews)==['employer','pet']
    assert 'Data analyst' not in (tmp_path/'USER.md').read_text(encoding='utf-8')
    assert 'data analyst at Northwind Analytics' in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
