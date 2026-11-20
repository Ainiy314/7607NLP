"""Actual r514 omission and qualifier drift; all checks are offline."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_coverage import source_units
from harness.atomic_memory import AtomicMemory,validate_atom
from harness.atomic_system import process_source
from harness.source_notes import source_note,prove_source_note
from harness.source_proposals import propose_source_atoms

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r514/atomic_journal.json').read_text(encoding='utf-8'))


def test_relative_availability_is_exact_dated_history_not_invented_dates():
    source=J['sources']['s08:2'];unit=source_units(source['text'])[0]
    note=source_note(source,unit)
    validate_atom(note,J['sources'])
    assert 'roughly two weeks free after the deadline' in note['text']
    assert source['timestamp'] in note['text']
    assert note['scope']=='history:s08:2' and note['since'] is None and note['until'] is None
    assert prove_source_note(note,source)['asserts_current_world_state'] is False


@pytest.mark.parametrize('change',['paraphrase','date','personal','replacement','assistant'])
def test_source_notes_cannot_bypass_evidence_or_mutate_state(change):
    source=deepcopy(J['sources']['s08:2']);note=source_note(source,source_units(source['text'])[0]);sources={source['id']:source}
    if change=='paraphrase':note['text']=note['text'].replace('roughly two weeks','exactly14 days')
    if change=='date':note['until']='2026-11-15'
    if change=='personal':note['scope']='personal'
    if change=='replacement':note['supersedes']=['old_residence']
    if change=='assistant':source['role']='assistant'
    with pytest.raises(ValueError):validate_atom(note,sources)
    with pytest.raises(ValueError):prove_source_note(note,source)


def test_qualifiers_are_preserved_before_publication():
    pref=J['items']['s08:2#0']['atom']
    fixed,_=propose_source_atoms(J['sources']['s08:2'],[pref],[])
    assert 'demanding stuff' in fixed[0]['text'] and 'demanding work' not in fixed[0]['text']
    saturday=J['items']['s14:2#1']['atom']
    fixed,_=propose_source_atoms(J['sources']['s14:2'],[saturday],[])
    assert fixed[0]['slot']=='source_note' and 'Saturday can stay open' in fixed[0]['text']
    assert fixed[0]['scope'].startswith('history:') and fixed[0]['supersedes']==[]


@pytest.mark.asyncio
@pytest.mark.parametrize('review',['supported','unsupported'])
async def test_true_r514_omission_recovered_append_only_after_separate_review(tmp_path,monkeypatch,review):
    from harness import atomic_system as system
    sid='s08:2';j=AtomicMemory(tmp_path,'2026-10-05');j.register(J['sources'][sid])
    initial=[deepcopy(J['items'][i]['atom']) for i in ['s08:2#0','s08:2#1']]
    phases=[]
    if review=='unsupported':
        def invalid_proof(atom,source):raise ValueError('Controlled independent proof failure')
        monkeypatch.setattr(system,'prove_source_note',invalid_proof)
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract':return dict(atoms=deepcopy(initial),complete=False,reason='Exact r514 inventory omits rough availability')
        if phase=='review':return dict(verdict=review if data['atom']['slot']=='source_note' else 'supported',reason='Controlled original-source review')
        if phase in {'coverage','coverage_recheck'}:
            has_note=any(a['slot']=='source_note' for a in data['atoms'])
            return dict(complete=has_note,reason='Only source statement checked, not unrelated context',units=[
                dict(id=0,status='covered' if has_note else 'uncertain',atom_indices=[2] if has_note else [],reason='Relative availability'),
                dict(id=1,status='covered',atom_indices=[0],reason='Preference'),
                dict(id=2,status='covered',atom_indices=[1],reason='Flatmate')])
        pytest.fail('Unexpected phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,sid,allow_source_notes=True)
    assert phases==['extract','review','review','coverage','coverage_recheck']
    assert len(j.state['groups'][sid]['children'])==3
    assert j.state['items'][sid+'#1']['atom']==initial[1]
    assert j.state['items'][sid+'#2']['status']==('committed' if review=='supported' else 'pending')
    assert j.state['groups'][sid]['status']==('split' if review=='supported' else 'pending')
    assert initial==[J['items'][i]['atom'] for i in ['s08:2#0','s08:2#1']]


def test_oversized_quote_is_not_truncated_or_accepted():
    source=dict(id='s1:0',role='user',text='x'*600,timestamp='2026-01-01',order=0)
    with pytest.raises(ValueError,match='never truncate'):source_note(source,source_units(source['text'])[0])


@pytest.mark.asyncio
async def test_preserve_all_mode_keeps_duration_even_when_extraction_and_coverage_miss_it(tmp_path,monkeypatch):
    from harness import atomic_system as system
    sid='s11:2';j=AtomicMemory(tmp_path,'2026-10-24');j.register(J['sources'][sid])
    initial=[deepcopy(J['items'][sid+'#0']['atom']),deepcopy(J['items'][sid+'#2']['atom'])]
    initial[0]['supersedes']=[]
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':return dict(atoms=deepcopy(initial),complete=True,reason='Incorrectly believes duration unnecessary')
        if phase=='review':return dict(verdict='supported',reason='Controlled independent fact review')
        if phase=='coverage':return dict(complete=True,reason='All source spans are present as exact history plus state index',units=[
            dict(id=u['id'],status='covered',atom_indices=[next(i for i,a in enumerate(data['atoms']) if a['slot']=='source_note' and a['text'].endswith(u['text']))],reason='Exact original unit') for u in data['source_units']])
        pytest.fail('Unexpected stage '+phase)
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,sid,allow_source_notes=True,preserve_all_sources=True)
    assert 'two or three days' in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert j.state['items'][sid+'#0']['atom']==initial[0]
    assert j.state['groups'][sid]['status']=='split'
