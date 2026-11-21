"""Offline counterexamples from D3; mocked outputs are not live-model results."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_coverage import source_units, check_coverage
from harness.atomic_memory import AtomicMemory, validate_atom
from harness.atomic_system import process_source

ROOT=Path(__file__).resolve().parents[1]
D3=ROOT/'artifacts/t15/atomic_d3'
J=json.loads((D3/'live/workspace/memory/atomic_journal.json').read_text(encoding='utf-8'))


def rows(units,links):
    return dict(complete=True,reason='Controlled accounting',units=[dict(id=u['id'],
        status='covered',atom_indices=links[u['id']],reason='Controlled link') for u in units])


def test_d3_first_week_is_not_a_job_role_even_if_model_says_supported(tmp_path):
    bad=deepcopy(J['items']['s12:2#1']['atom'])
    j=AtomicMemory(tmp_path,'2026-10-30')
    j.register(J['sources']['s12:2'])
    j.split('s12:2',[bad,J['items']['s12:2#0']['atom']],True,'Replay D3 drafts only')
    assert j.state['items']['s12:2#0']['status']=='pending'
    j.review('s12:2#1','supported','Controlled employer review')
    assert 'Saltmarsh Digital' in (tmp_path/'USER.md').read_text(encoding='utf-8')
    assert not any(r['atom']['slot']=='role' for r in j.state['facts'].values())


def test_explicit_old_employer_role_survives_but_cannot_invent_new_title():
    old=deepcopy(J['items']['s02:0#1']['atom'])
    validate_atom(old,J['sources'])
    bad=dict(old,text='Data analyst at Saltmarsh Digital.',source_ids=['s12:2'],scope='event:s12:2')
    with pytest.raises(ValueError,match='explicit user-stated job title'):
        validate_atom(bad,J['sources'])


def test_each_unit_is_an_exact_original_span_including_final_question():
    text=J['sources']['s13:6']['text']
    units=source_units(text)
    assert len(units)==2
    assert all(text[u['start']:u['end']]==u['text'] for u in units)
    assert 'irregular expenses' in units[-1]['text']


def test_d3_false_complete_and_unrelated_links_cannot_hide_expense_request():
    units=source_units(J['sources']['s13:6']['text'])
    atoms=[J['items'][i]['atom'] for i in ['s13:6#0','s13:6#1']]
    # Old bare complete=true and omission of the last unit both fail closed.
    with pytest.raises(ValueError,match='source-unit'):
        check_coverage(dict(complete=True,reason='Two facts captured'),units,atoms)
    missing=rows(units,{0:[0,1],1:[0,1]})
    missing['units'].pop()
    with pytest.raises(ValueError,match='omitted'):
        check_coverage(missing,units,atoms)
    assert not check_coverage(rows(units,{0:[0,1],1:[0,1]}),units,atoms)
    good=deepcopy(atoms[1])
    good['text']='Wants guidance on irregular expenses such as car repairs or annual bills.'
    assert check_coverage(rows(units,{0:[0,1],1:[2]}),units,atoms+[good])


@pytest.mark.parametrize('mutation',['duplicate','bad_index','bool_index','ignore_request','uncertain'])
def test_coverage_contract_rejects_unsafe_accounting(mutation):
    units=source_units('What columns should the budget template have?')
    atoms=[dict(text='Budget template columns.')]
    result=rows(units,{0:[0]})
    row=result['units'][0]
    if mutation=='duplicate': result['units'].append(deepcopy(row))
    elif mutation=='bad_index': row['atom_indices']=[1]
    elif mutation=='bool_index': row['atom_indices']=[True]
    elif mutation=='ignore_request': row.update(status='irrelevant',atom_indices=[])
    else: row.update(status='uncertain',atom_indices=[])
    if mutation in {'ignore_request','uncertain'}:
        assert not check_coverage(result,units,atoms)
    else:
        with pytest.raises(ValueError): check_coverage(result,units,atoms)


@pytest.mark.asyncio
async def test_real_missing_request_stays_pending_while_manager_and_later_residence_commit(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-11-02')
    for sid in ['s13:6','s07:2']:
        j.register(J['sources'][sid])
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':
            ids=['s13:6#0','s13:6#1'] if data['source']['id']=='s13:6' else ['s07:2#1']
            return dict(atoms=[deepcopy(J['items'][i]['atom']) for i in ids],complete=True,reason='Replay D3 omissions')
        if phase=='coverage':
            # Deliberate false positive: map the missing expense question to
            # unrelated manager/quick-review atoms, as the old check permitted.
            return rows(data['source_units'],{u['id']:list(range(len(data['atoms']))) for u in data['source_units']})
        return dict(verdict='supported',reason='Controlled supported independent atom')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s13:6')
    assert j.state['groups']['s13:6']['status']=='pending'
    assert 'coverage guard marked incomplete' in j.state['groups']['s13:6']['reason']
    assert all(j.state['items'][i]['status']=='committed' for i in ['s13:6#0','s13:6#1'])
    await process_source(None,j,'s07:2')
    assert j.state['items']['s07:2#0']['status']=='committed'
    assert 'Tai Po' in (tmp_path/'USER.md').read_text(encoding='utf-8')


def test_v22_journal_is_not_silently_adopted(tmp_path):
    p=tmp_path/'memory/atomic_journal.json'
    p.parent.mkdir()
    p.write_text(json.dumps(dict(version='atomic-memory-v2.2')),encoding='utf-8')
    with pytest.raises(ValueError,match='Wrong atomic journal version'):
        AtomicMemory(tmp_path,'2026-11-02')
