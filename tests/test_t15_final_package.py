"""The completion package has a finite envelope and cannot invent audit pass."""
from copy import deepcopy

import pytest

from scripts import run_t15_final_package as package


@pytest.mark.parametrize('change',['none','cost','calls','prior'])
def test_package_bounds_and_historical_usage(change):
    plan=dict(prior_usage=deepcopy(package.prior_usage()),total_max_usd=5,total_max_responses=1800,
              phases=[dict(budget_usd=c,max_responses=n) for c,n in package.CAPS.values()])
    if change=='cost':plan['phases'][-1]['budget_usd']=5
    if change=='calls':plan['phases'][-1]['max_responses']=1000
    if change=='prior':plan['prior_usage']['responses']=0
    if change=='none':package.check_envelope(plan)
    else:
        with pytest.raises(ValueError):package.check_envelope(plan)


def test_no_audit_receipt_cannot_unlock_full_replay(tmp_path,monkeypatch):
    monkeypatch.setattr(package,'WORK',tmp_path)
    assert package.diagnostic_passed('diagnostic1') is False
