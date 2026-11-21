"""Aggregate budgets, independent audits and explicit authorization remain required."""
import json

import pytest

from scripts import run_t15_continuation as package


def test_remaining_budget_uses_complete_paid_history():
    prior=package.actual_prior()
    assert prior['responses']==1546
    assert prior['estimated_usd']==pytest.approx(1.5702996)
    cost,calls=package.remaining(prior,dict(total_max_usd=5,total_max_responses=5000))
    assert cost==pytest.approx(3.4297004) and calls==3454


@pytest.mark.parametrize('usage',[dict(responses=5000,estimated_usd=1),dict(responses=1,estimated_usd=5)])
def test_no_call_after_either_aggregate_ceiling(usage):
    with pytest.raises(ValueError):package.remaining(usage,dict(total_max_usd=5,total_max_responses=5000))


def test_success_stops_further_paid_iterations(tmp_path,monkeypatch):
    monkeypatch.setattr(package,'OUT',tmp_path);trial=tmp_path/'r515';trial.mkdir()
    for name,data in [('started.json',{}),('finished.json',{}),('delivery.json',dict(technical_pass=True,candidate_quality_pass=True))]:
        (trial/name).write_text(json.dumps(data))
    with pytest.raises(ValueError,match='already passed'):package.check_previous()
