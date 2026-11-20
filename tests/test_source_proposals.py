"""Original r513 failure traces plus safety counterexamples; zero API calls."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_memory import AtomicMemory,validate_atom
from harness.atomic_system import process_source
from harness.source_proposals import propose_source_atoms

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r513/atomic_journal.json').read_text(encoding='utf-8'))


def atom(item_id):return deepcopy(J['items'][item_id]['atom'])
def record(item_id):return dict(item_id=item_id,atom=atom(item_id))


def test_real_bundled_deadline_preserves_task_and_raw_draft():
    original=[atom('s06:2#0'),atom('s06:2#1')]
    proposed,notes=propose_source_atoms(J['sources']['s06:2'],original,[])
    assert proposed[0]['text']=='Project due October 22.'
    assert proposed[1]==original[1]
    assert original[0]==J['items']['s06:2#0']['atom']
    assert notes[0]==dict(index=0,kind='explicit_due_date_property_only')
    assert len([a for a in proposed if a['slot']=='task_input'])==5
    validate_atom(proposed[0],J['sources'])


def test_real_friday_update_is_separate_from_complaint_task():
    original=[atom('s09:0#0')]
    proposed,notes=propose_source_atoms(J['sources']['s09:0'],original,[record('s06:6#0')])
    assert proposed[0]==original[0] and len(proposed)==2
    assert proposed[1]['slot']=='schedule' and proposed[1]['entity']=='piano'
    assert proposed[1]['supersedes']==['s06:6#0']
    assert 'Friday evenings' in proposed[1]['text']
    validate_atom(proposed[1],J['sources'])


@pytest.mark.parametrize('unsafe',['assistant','ambiguous','wrong_old_day','already_present'])
def test_no_schedule_guess_or_duplicate(unsafe):
    source=deepcopy(J['sources']['s09:0']);records=[record('s06:6#0')];atoms=[atom('s09:0#0')]
    if unsafe=='assistant':source['role']='assistant'
    if unsafe=='ambiguous':records.append(record('s06:6#0'))
    if unsafe=='wrong_old_day':records[0]['atom']['text']='Piano lessons are on Tuesday evenings.'
    if unsafe=='already_present':atoms.append(atom('s11:4#0'))
    proposed,notes=propose_source_atoms(source,atoms,records)
    assert proposed==atoms and not notes


def test_future_move_never_replaces_current_tai_po(tmp_path):
    old=atom('s07:2#1');old['supersedes']=[]
    future=atom('s16:0#0')
    with pytest.raises(ValueError,match='future moving plan'):validate_atom(future,J['sources'])
    proposed,notes=propose_source_atoms(J['sources']['s16:0'],[future],[record('s07:2#1')])
    assert proposed[0]['slot']=='planned_event' and proposed[0]['scope']=='event:s16'
    assert proposed[0]['since'] is None and proposed[0]['until'] is None and proposed[0]['supersedes']==[]
    j=AtomicMemory(tmp_path,'2026-11-20')
    for sid in ['s07:2','s16:0']:j.register(J['sources'][sid])
    j.split('s07:2',[old],True,'Controlled prior fact');j.review('s07:2#0','supported','Original location')
    j.split('s16:0',proposed,True,'Controlled proposal');j.review('s16:0#0','supported','Explicit planned move only')
    assert 'Tai Po' in (tmp_path/'USER.md').read_text(encoding='utf-8')
    assert 'Planned move' not in (tmp_path/'USER.md').read_text(encoding='utf-8')
    assert 'Planned move' in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')


def test_new_project_deadline_cites_project_identity_without_replacing_it():
    original=[atom('s15:4#0')]
    proposed,_=propose_source_atoms(J['sources']['s15:4'],original,[record('s15:2#0')])
    assert proposed[0]['slot']=='deadline' and proposed[0]['text']=='Project due January 3.'
    assert proposed[0]['source_ids']==['s15:4','s15:2']
    assert proposed[0]['supersedes']==[]
    validate_atom(proposed[0],J['sources'])


def test_normalization_does_not_drop_foreign_supersedes_or_pick_multiple_dates():
    original=[dict(atom('s06:2#0'),supersedes=['foreign'])]
    proposed,notes=propose_source_atoms(J['sources']['s06:2'],original,[])
    assert proposed==original and not notes
    source=dict(J['sources']['s06:2'],text='My project is due on October 22. My project is due on November 1.')
    original=[atom('s06:2#0')]
    assert propose_source_atoms(source,original,[])==(original,[])


def test_historical_from_day_does_not_match_current_schedule():
    source=dict(J['sources']['s09:0'],text='My piano lessons moved from Friday evenings to Sunday evenings.')
    assert propose_source_atoms(source,[],[record('s11:4#0')])==([],[])


@pytest.mark.asyncio
async def test_original_failure_sources_form_continuous_correct_state_after_reviews(tmp_path,monkeypatch):
    from harness import atomic_system as system
    selected=['s03:0','s03:2','s06:2','s06:6','s07:2','s08:0','s09:0','s16:0']
    j=AtomicMemory(tmp_path,'2026-11-20')
    for sid in selected:j.register(J['sources'][sid])
    phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract':
            sid=data['source']['id']
            return dict(atoms=[deepcopy(v['atom']) for i,v in J['items'].items() if i.split('#')[0]==sid],complete=True,reason='Replay exact original r513 extraction inventory')
        if phase in {'review','deadline_link_review'}:return dict(verdict='supported',reason='Controlled source-supported fixture; not real model validation')
        if phase=='coverage':return dict(complete=False,reason='This fixture tests continuous state, not whole-source coverage',units=[dict(id=u['id'],status='uncertain',atom_indices=[],reason='Controlled incomplete coverage') for u in data['source_units']])
        if phase=='supplement':return dict(additions=[],reason='No controlled task additions')
        pytest.fail('Unexpected '+phase)
    monkeypatch.setattr(system,'call',fake)
    for sid in selected:await process_source(None,j,sid)
    facts=[r['atom'] for r in j.state['facts'].values()]
    dates=[a for a in facts if a['slot']=='deadline']
    assert len(dates)==1 and 'November 1' in dates[0]['text'] and dates[0]['scope']=='task:s06'
    assert 'Friday evenings' in next(a['text'] for a in facts if a['slot']=='schedule')
    assert 'Tai Po' in next(a['text'] for a in facts if a['slot']=='residence')
    assert any(a['slot']=='allergy' for a in facts)
    assert any(a['slot']=='planned_event' for a in facts)
    assert phases.count('deadline_link_review')==1
    assert j.state['groups']['s06:2']['status']=='pending'  # Still no blanket coverage pass.


def test_quoted_notes_are_scoped_input_not_personal_completion():
    proposed,_=propose_source_atoms(J['sources']['s06:2'],[atom('s06:2#1')],[])
    inputs=[a for a in proposed if a['slot']=='task_input']
    assert len(inputs)==5
    assert any('budget not finalized' in a['text'] for a in inputs)
    assert all(a['scope']=='task:s06' and a['source_ids']==['s06:2'] and a['since'] is None for a in inputs)
    for a in inputs:validate_atom(a,J['sources'])
    with pytest.raises(ValueError):validate_atom(dict(inputs[0],scope='personal'),J['sources'])
    assert propose_source_atoms(J['sources']['s06:2'],proposed,[])[0]==proposed


def test_ambiguous_note_owner_does_not_guess_a_project():
    atoms=[atom('s06:2#1'),dict(atom('s06:2#1'),entity='different_task')]
    proposed,_=propose_source_atoms(J['sources']['s06:2'],atoms,[])
    assert proposed==atoms


def test_permission_is_not_rewritten_as_a_required_action():
    original=[atom('s05:2#1')]
    proposed,_=propose_source_atoms(J['sources']['s05:2'],original,[])
    assert proposed[0]['text']=='The update may reference dashboard progress.'
    assert original[0]['text'].startswith('Wants')


def test_allergy_reference_keeps_actual_prior_user_source():
    original=[atom('s10:2#0')]
    proposed,_=propose_source_atoms(J['sources']['s10:2'],original,[record('s03:2#0')])
    assert proposed[0]['source_ids']==['s10:2','s03:2']
    assert propose_source_atoms(J['sources']['s10:2'],original,[])[0]==original
    assert propose_source_atoms(J['sources']['s10:2'],original,[record('s03:2#0'),record('s03:2#0')])[0]==original


@pytest.mark.asyncio
async def test_nominated_state_change_still_needs_review(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-10-11')
    for sid in ['s06:6','s09:0']:j.register(J['sources'][sid])
    j.split('s06:6',[atom('s06:6#0')],True,'Prior course');j.review('s06:6#0','supported','Original source')
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':return dict(atoms=[atom('s09:0#0')],complete=True,reason='Exact recorded missed schedule')
        if phase=='review':return dict(verdict='unsupported' if data['atom']['slot']=='schedule' else 'supported',reason='Controlled independent review')
        if phase=='coverage':return dict(complete=False,reason='Refused state update not covered',units=[dict(id=u['id'],status='uncertain',atom_indices=[],reason='Controlled incomplete trace') for u in data['source_units']])
        if phase=='supplement':return dict(additions=[],reason='Controlled fixture')
        pytest.fail('Unexpected call')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s09:0')
    assert j.state['items']['s09:0#1']['status']=='pending'
    assert 'Monday evenings' in (tmp_path/'USER.md').read_text(encoding='utf-8')
    assert 'Friday evenings' not in (tmp_path/'USER.md').read_text(encoding='utf-8')
