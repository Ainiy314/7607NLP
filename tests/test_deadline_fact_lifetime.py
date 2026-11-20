"""Deterministic fix for metadata risk seen in paid D8; zero model calls."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_memory import AtomicMemory,canonical_deadline_bounds,validate_atom
from harness.atomic_system import process_source

ROOT=Path(__file__).resolve().parents[1]
D8=json.loads((ROOT/'artifacts/t15/atomic_d8/live/workspace/memory/atomic_journal.json').read_text(encoding='utf-8'))
R512=json.loads((ROOT/'artifacts/t15/r512/atomic_journal.json').read_text(encoding='utf-8'))


def test_paid_due_date_does_not_become_fact_expiry():
    original=deepcopy(D8['items']['s06:2#0']['atom'])
    draft=canonical_deadline_bounds([original])[0]
    assert original['until']=='2026-10-22' and draft['until'] is None
    assert all(draft[k]==original[k] for k in original if k!='until')
    with pytest.raises(ValueError,match='not deadline-fact expiry'):validate_atom(original,D8['sources'])
    validate_atom(draft,D8['sources'])


@pytest.mark.asyncio
async def test_pipeline_retains_deadline_after_due_date_without_inventing_completion(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-09-25');j.register(D8['sources']['s06:2'])
    original=deepcopy(D8['items']['s06:2#0']['atom'])
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':return dict(atoms=[deepcopy(original)],complete=True,reason='Replay exact D8 expiry field')
        if phase=='review':
            assert data['atom']['until'] is None
            return dict(verdict='supported',reason='Controlled original-source review')
        if phase=='coverage':return dict(complete=False,reason='Fixture omits unrelated summary requirements',
            units=[dict(id=u['id'],status='uncertain',atom_indices=[],reason='Incomplete controlled fixture') for u in data['source_units']])
        pytest.fail('Unexpected phase')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s06:2')
    traces=j.state['groups']['s06:2']['extraction_attempts']
    assert next(r for r in traces if r['stage']=='deadline_bounds_raw')['atoms'][0]['until']=='2026-10-22'
    AtomicMemory(tmp_path,'2026-11-24')
    assert 'October 22' in (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert original==D8['items']['s06:2#0']['atom']


def test_work_activity_is_not_a_title_or_assumed_current_job():
    role=deepcopy(R512['items']['s04:2#1']['atom'])
    with pytest.raises(ValueError,match='explicit user-stated job title'):validate_atom(role,R512['sources'])
    activity=dict(role,slot='work_activity')
    validate_atom(activity,R512['sources'])
    with pytest.raises(ValueError,match='as-reported'):validate_atom(dict(activity,scope='personal'),R512['sources'])
    with pytest.raises(ValueError,match='job titles use role'):
        validate_atom(dict(activity,text='Works as a data analyst at a new company.'),R512['sources'])


def test_canonicalization_keeps_explicit_pause_expiry_and_original_input():
    pause=deepcopy(R512['items']['s14:6#0']['atom'])
    before=deepcopy(pause)
    assert canonical_deadline_bounds([pause])==[pause]
    assert pause==before and pause['until']=='2026-12-10'


@pytest.mark.parametrize('text',['Should I flag strong scents around pets?',
    'Anyway, should I bring a rain jacket or a compact umbrella?',
    'Last thing — what should I double-check on moving day?',
    'Back to the budget: how many spending categories should I use?'])
def test_real_followup_question_forms_are_recognized(text):
    from harness.atomic_coverage import is_request
    assert is_request(text)


def test_generic_referent_question_is_not_false_missing_but_concrete_detail_still_needed():
    from harness.atomic_coverage import request_matches
    summary=dict(slot='task_requirement',text='Wants a short summary from rough notes.')
    assert request_matches('Can you help me shape them?',[summary])
    assert not request_matches('Can you help me shape them?',[dict(slot='residence',text='Lives in Tai Po.')])
    assert not request_matches('How should I handle irregular expenses?',[summary])
    assert not request_matches('Can you help me shape them?',[])
