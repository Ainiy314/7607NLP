"""Preserved D5 failures, exercised offline without adapting the paid result."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.atomic_memory import AtomicMemory, validate_atom
from harness.atomic_system import atom_error, process_source

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/atomic_d5/live/workspace/memory/atomic_journal.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('item_id',['s01:4#1','s01:4#2','s11:2#1'])
def test_structurally_repaired_meat_fish_duplicates_cannot_commit(item_id):
    atom=deepcopy(J['items'][item_id]['atom'])
    with pytest.raises(ValueError,match='Whole meat/fish'):
        validate_atom(atom,J['sources'])
    atom['entity']='alternate_identity'
    with pytest.raises(ValueError,match='Whole meat/fish'):
        validate_atom(atom,J['sources'])


def test_d5_global_dairy_claim_is_not_promoted_from_context_request():
    with pytest.raises(ValueError,match='Global food requirement'):
        validate_atom(J['items']['s03:2#1']['atom'],J['sources'])
    validate_atom(J['items']['s03:2#0']['atom'],J['sources'])


def test_actual_cross_identity_plan_is_detected_before_semantic_review():
    # Read-only legacy state exercises rejection of the exact paid D5 plan;
    # this is not a migration or adoption of its invalid old facts.
    state=deepcopy(J)
    original=deepcopy(state)
    error=atom_error(J['items']['s11:2#0']['atom'],SimpleNamespace(state=state),'s11:2')
    assert 'Cross-identity' in error
    assert state==original


@pytest.mark.asyncio
async def test_one_preflight_repair_preserves_diet_update_and_independent_allergy(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-10-24')
    for sid,item_id in [('s01:4','s01:4#0'),('s03:2','s03:2#0')]:
        j.register(J['sources'][sid])
        j.split(sid,[deepcopy(J['items'][item_id]['atom'])],True,'Controlled initial canonical fact')
        j.review(sid+'#0','supported','Original source')
    j.register(J['sources']['s11:2'])
    wrong=deepcopy(J['items']['s11:2#0']['atom'])
    corrected=dict(wrong,supersedes=['s01:4#0'])
    phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract': return dict(atoms=[wrong],complete=True,reason='Exact D5 invalid replacement references')
        if phase=='repair':
            assert 'Predecessor' in data['invalid'][0]['error']
            return dict(repairs=[dict(index=0,atoms=[corrected])],reason='Only accepted same-identity predecessor')
        if phase=='coverage':
            return dict(complete=False,reason='Unrelated snack request remains outside this controlled fixture',
                units=[dict(id=u['id'],status='uncertain',atom_indices=[],reason='Fixture only tests diet update') for u in data['source_units']])
        if phase=='review': return dict(verdict='supported',reason='Original fish update source')
        pytest.fail('Unexpected supplementary call')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s11:2')
    text=(tmp_path/'USER.md').read_text(encoding='utf-8')
    assert 'started eating fish' in text and 'vegetarian' not in text
    assert 'allergic to dairy' in text
    assert phases==['extract','repair','coverage','review']


def test_foreign_allergy_cannot_be_deleted_even_after_supported_verdict(tmp_path):
    j=AtomicMemory(tmp_path,'2026-10-24')
    j.register(J['sources']['s03:2'])
    j.split('s03:2',[deepcopy(J['items']['s03:2#0']['atom'])],True,'Controlled allergy')
    j.review('s03:2#0','supported','Original allergy source')
    j.register(J['sources']['s11:2'])
    wrong=dict(J['items']['s11:2#0']['atom'],supersedes=['s03:2#0'])
    j.split('s11:2',[wrong],True,'Controlled cross-slot deletion')
    before=deepcopy(j.state)
    with pytest.raises(ValueError,match='Cross-identity'):
        j.review('s11:2#0','supported','Forced wrong reviewer')
    assert j.state==before


def test_v24_paid_journal_not_adopted(tmp_path):
    path=tmp_path/'memory/atomic_journal.json'
    path.parent.mkdir()
    path.write_text(json.dumps(dict(version='atomic-memory-v2.4')),encoding='utf-8')
    with pytest.raises(ValueError,match='Wrong atomic journal version'):
        AtomicMemory(tmp_path,'2026-10-24')


@pytest.mark.asyncio
async def test_explicit_structure_request_not_collapsed_into_generic_writing(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-10-11')
    j.register(J['sources']['s06:6'])
    j.split('s06:6',[deepcopy(J['items']['s06:6#0']['atom'])],True,'Earlier piano source')
    j.review('s06:6#0','supported','Original user statement')
    j.register(J['sources']['s09:0'])
    atoms=[deepcopy(J['items'][i]['atom']) for i in ['s09:0#0','s09:0#1']]
    raw=[json.loads(line) for line in (ROOT/'artifacts/t15/atomic_d5/judgments.jsonl').read_text(encoding='utf-8').splitlines()]
    old_coverage=json.loads(next(r['raw'] for r in raw if r['phase']=='coverage' and r['source_id']=='s09:0'))
    addition=dict(atoms[1],text='User asks for help with the structure of this complaint email.')
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract': return dict(atoms=deepcopy(atoms),complete=True,reason='Replay D5 generic writing atom')
        if phase=='coverage': return deepcopy(old_coverage)
        if phase=='supplement':
            assert data['uncovered_units'][0]['id']==2
            assert 'generic writing help' in prompt
            return dict(additions=[dict(unit_id=2,atom=addition)],reason='Retain specifically requested structure')
        if phase=='coverage_recheck':
            return dict(complete=True,reason='Specific structure request now explicit',units=[
                dict(id=0,status='covered',atom_indices=[1],reason='Complaint request'),
                dict(id=1,status='covered',atom_indices=[0,1],reason='Class change and objection'),
                dict(id=2,status='covered',atom_indices=[2],reason='Explicit structure request')])
        if phase=='review': return dict(verdict='supported',reason='Controlled original-source review')
        pytest.fail('Unexpected phase')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s09:0')
    assert j.state['groups']['s09:0']['status']=='split'
    assert all(j.state['items']['s09:0#'+str(i)]['status']=='committed' for i in range(3))
    assert [j.state['items']['s09:0#'+str(i)]['atom'] for i in range(2)]==atoms
