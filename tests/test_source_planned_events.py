import json
from pathlib import Path
import pytest
from harness.atomic_memory import validate_atom
J=json.loads((Path(__file__).resolve().parents[1]/'artifacts/t15/r523/atomic_journal.json').read_text(encoding='utf-8'))

def test_task_sequencing_cannot_be_promoted_to_a_factual_event():
    with pytest.raises(ValueError,match='forthcoming-event'):
        validate_atom(J['items']['s08:6#0']['atom'],J['sources'])

def test_explicit_upcoming_move_retains_its_event_representation():
    validate_atom(J['items']['s16:0#0']['atom'],J['sources'])
