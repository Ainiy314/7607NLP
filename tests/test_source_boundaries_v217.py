"""Actual full-run counterexamples plus different weekdays/ingredients, offline."""
from copy import deepcopy
import json
from pathlib import Path
import pytest
from harness.atomic_memory import AtomicMemory, validate_atom
from harness.source_proposals import propose_source_atoms
from harness.source_notes import source_note
from harness.atomic_coverage import source_units

J=json.loads((Path(__file__).resolve().parents[1]/'artifacts/t15/r519/atomic_journal.json').read_text(encoding='utf-8'))


def test_picnic_arrangements_cannot_become_a_personal_ingredient_rule():
    bad=J['items']['s10:2#1']['atom']
    with pytest.raises(ValueError,match='Other-diner/menu'):validate_atom(bad,J['sources'])
    scoped=dict(bad,slot='task_input',scope='task:s10')
    validate_atom(scoped,J['sources'])
    validate_atom(dict(bad,text='Avoids dairy.'),J['sources'])


@pytest.mark.parametrize('day',['Saturday','Wednesday'])
def test_merged_schedule_keeps_activity_but_drops_unsupported_free_calendar(day):
    source=deepcopy(J['sources']['s14:2']);source['text']=source['text'].replace('Saturday',day)
    bad=deepcopy(J['items']['s14:2#0']['atom']);bad['text']=bad['text'].replace('Saturday',day)
    sources={source['id']:source}
    with pytest.raises(ValueError,match='Possible calendar'):validate_atom(bad,sources)
    proposed,notes=propose_source_atoms(source,[bad],[])
    assert proposed[0]['text']=='Runs on Friday mornings instead of Tuesday and '+day+' mornings.'
    assert proposed[0]['supersedes']==bad['supersedes']
    assert 'now open' in bad['text']
    validate_atom(proposed[0],sources)
    assert any(n['kind']=='remove_unsupported_empty_calendar_tail' for n in notes)


def test_explicitly_free_calendar_is_not_silently_changed():
    source=deepcopy(J['sources']['s14:2']);source['text']='I run on Friday mornings. Saturday is now open.'
    bad=deepcopy(J['items']['s14:2#0']['atom'])
    assert propose_source_atoms(source,[bad],[])[0]==[bad]


def test_allergy_reference_with_self_identity_gets_original_diagnosis():
    old=J['items']['s03:2#0']['atom'];new=J['items']['s10:2#0']['atom']
    fixed,_=propose_source_atoms(J['sources']['s10:2'],[new],[dict(item_id='s03:2#0',atom=old)])
    assert fixed[0]['source_ids']==['s10:2','s03:2']
    other=deepcopy(J['sources']['s10:2']);other['text']='No peanuts for me.'
    assert propose_source_atoms(other,[new],[dict(item_id='s03:2#0',atom=old)])[0]==[new]


@pytest.mark.asyncio
async def test_exact_history_stays_published_without_polluting_state_identity_prompt(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-09-07')
    old=J['sources']['s01:0'];new=J['sources']['s01:8']
    for source in [old,new]:j.register(source)
    note=source_note(old,source_units(old['text'])[0]);j.split(old['id'],[note],True,'Controlled quotation')
    j.review(old['id']+'#0','supported','Exact user history')
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':
            assert all(a['slot']!='source_note' for a in data['known_identities'])
            return dict(atoms=[],complete=False,reason='Controlled no profile extraction')
        if phase=='coverage':return dict(complete=False,reason='Controlled incomplete',units=[dict(id=0,status='uncertain',atom_indices=[],reason='Request requires checking')])
        if phase=='supplement':return dict(additions=[],reason='Controlled no model additions')
        pytest.fail('Unexpected phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    await system.process_source(None,j,new['id'])
    assert note['text'] in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
