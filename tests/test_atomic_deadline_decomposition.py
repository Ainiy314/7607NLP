"""Actual second diagnostic: retain both date and requested presentation."""
import json
from pathlib import Path

from harness.atomic_memory import validate_atom
from harness.source_proposals import propose_source_atoms

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/final_verification_package/diagnostic2/atomic_journal.json').read_text(encoding='utf-8'))


def test_real_raw_bundle_becomes_work_project_date_and_summary_requirement():
    group=J['groups']['s06:2']
    raw=next(a['atoms'] for a in group['extraction_attempts'] if a['stage']=='source_proposals_raw')
    proposed,notes=propose_source_atoms(J['sources']['s06:2'],raw,[])
    deadline=next(a for a in proposed if a['slot']=='deadline')
    assert deadline['entity']=='project' and deadline['scope']=='task:s06'
    assert deadline['text']=='Project due October 22.'
    requirements=[a for a in proposed if a['slot']=='task_requirement']
    assert len(requirements)==1 and requirements[0]['entity']=='meeting_notes_summary'
    assert 'summary to flag the project deadline of October 22' in requirements[0]['text']
    assert all('deadline' not in a['text'].casefold() for a in proposed if a['slot']=='task_input')
    for a in proposed:validate_atom(a,J['sources'])
    assert propose_source_atoms(J['sources']['s06:2'],proposed,[])[0]==proposed


def test_whole_scoped_input_is_not_duplicated_by_mechanical_clauses():
    raw=next(a['atoms'] for a in J['groups']['s06:2']['extraction_attempts'] if a['stage']=='source_proposals_raw')
    proposed,_=propose_source_atoms(J['sources']['s06:2'],raw,[])
    assert len([a for a in proposed if a['slot']=='task_input'])==1
