"""Real r515 false rejections and malformed-coverage recovery; no model calls."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_memory import AtomicMemory
from harness.atomic_system import process_source
from harness.source_notes import prove_source_note

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r515/atomic_journal.json').read_text(encoding='utf-8'))


@pytest.mark.parametrize('item_id',['s08:2#3','s14:2#1'])
def test_program_quotations_rejected_as_extraction_are_independently_provable(item_id):
    record=deepcopy(J['items'][item_id]);sid=item_id.split('#')[0]
    assert record['status']=='pending'
    proof=prove_source_note(record['atom'],J['sources'][sid])
    assert proof['asserts_current_world_state'] is False and proof['allows_replacement'] is False
    assert record==J['items'][item_id]  # New verifier never changes old verdicts.


def test_literal_proof_cannot_certify_a_personal_fact():
    with pytest.raises(ValueError):prove_source_note(J['items']['s03:0#0']['atom'],J['sources']['s03:0'])


@pytest.mark.asyncio
async def test_actual_bad_coverage_links_do_not_discard_weekday_constraint(tmp_path,monkeypatch):
    from harness import atomic_system as system
    sid='s16:2';j=AtomicMemory(tmp_path,'2026-11-20');j.register(J['sources'][sid])
    raw=[deepcopy(J['items'][sid+'#'+str(n)]['atom']) for n in range(3)]
    original=deepcopy(raw);phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract':return dict(atoms=deepcopy(raw),complete=True,reason='Original r515 draft')
        if phase=='review':
            assert data['atom']['slot']!='source_note'  # Proof is independent and makes no model call.
            return dict(verdict='unsupported' if data['atom']['slot']=='task_input' else 'supported',reason='Controlled original review')
        if phase=='coverage':
            assert 'session_messages' not in data
            return dict(complete=False,reason='Replay malformed links',units=[dict(id=0,status='uncertain',atom_indices=[0],reason='Invalid uncovered links')])
        if phase=='coverage_recheck':
            assert 'session_messages' not in data
            covered=[]
            for unit in data['source_units']:
                index=next(i for i,a in enumerate(data['atoms']) if a['slot']=='source_note' and a['text'].endswith(unit['text']))
                covered.append(dict(id=unit['id'],status='covered',atom_indices=[index],reason='Exact original unit preserved'))
            return dict(complete=True,reason='Current source only; all original units present',units=covered)
        pytest.fail('Unexpected stage '+phase)
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,sid,allow_source_notes=True)
    assert j.state['groups'][sid]['status']=='split'
    assert j.state['items'][sid+'#2']['status']=='pending'
    assert all(j.state['items'][sid+'#'+str(n)]['atom']==original[n] for n in range(3))
    text=(tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8')
    assert "getting a weekday off for the move isn't realistic" in text
    assert phases==['extract','review','review','review','coverage','coverage_recheck']
