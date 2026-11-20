"""Bound one full trial and ensure structural checks never invent semantic pass."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from scripts import run_t15_v28_verification as package
from scripts.audit_t15_atomic_run import audit

ROOT=Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('change',['none','cost','calls','prior'])
def test_v28_envelope_reconciles_actual_paid_history(change):
    plan=dict(prior_usage=json.loads((ROOT/'artifacts/t15/atomic_d8/delivery.json').read_text())['original_package_total'],
              budget_usd=3,max_responses=700)
    if change=='cost':plan['budget_usd']=5
    if change=='calls':plan['max_responses']=800
    if change=='prior':plan['prior_usage']['responses']=0
    if change=='none':package.allocation(plan)
    else:
        with pytest.raises(ValueError):package.allocation(plan)


def test_frozen_identity_change_prevents_start(tmp_path,monkeypatch):
    monkeypatch.setattr(package,'ROOT',tmp_path)
    monkeypatch.setattr(package,'allocation',lambda plan:None)
    (tmp_path/'source.py').write_text('changed')
    with pytest.raises(ValueError,match='Frozen identity changed'):
        package.verify(dict(hashes={'source.py':'old hash'}))


def test_actual_r512_structure_does_not_certify_semantics():
    summary,queue=audit(ROOT/'artifacts/t15/r512',ROOT/'data/dev/dev_002.json',ROOT/'config/prices.json')
    assert summary['technical_pass']
    assert summary['answers']==28 and summary['correct']==26
    assert len(queue)==133
    assert summary['candidate_quality_pass'] is False and summary['formal_acceptance'] is False
    assert all(q['verdict']=='unreviewed' for q in queue)
