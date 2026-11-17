"""A paid regression must not start from a failed or partial diagnostic audit."""
import json
from pathlib import Path

import pytest

from scripts import run_t15_v24_package as package


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value),encoding='utf-8')


def fixture(tmp_path,monkeypatch):
    monkeypatch.setattr(package,'CASE',tmp_path)
    delivery=dict(diagnostic_pass=True,hashes_unchanged=True,completed_sources=20,date_snapshots=4,
        coverage_gaps=[],uncertain_commits=0,confirmed_unsupported_commits=0)
    write(tmp_path/'delivery.json',delivery)
    write(tmp_path/'semantic_audit.json',[dict(item_id='source#0',verdict='supported_at_commit')])
    write(tmp_path/'live/result.json',dict(selected_sources=20))
    write(tmp_path/'live/workspace/memory/atomic_journal.json',dict(items={'source#0':dict(status='committed')}))
    for date in ['2026-11-24','2026-12-05','2026-12-10','2026-12-11']:
        write(tmp_path/('live/date_'+date+'.json'),{})
    return delivery


def test_complete_diagnostic_can_unlock_regression(tmp_path,monkeypatch):
    fixture(tmp_path,monkeypatch)
    package.regression_allowed()


@pytest.mark.parametrize('failure',['coverage','uncertain','unsupported','partial','hash','false_pass','missing_snapshot','unaudited','duplicate_audit'])
def test_regression_blocked_without_all_diagnostic_evidence(tmp_path,monkeypatch,failure):
    delivery=fixture(tmp_path,monkeypatch)
    if failure=='coverage': delivery['coverage_gaps']=['missing request']
    elif failure=='uncertain': delivery['uncertain_commits']=1
    elif failure=='unsupported': delivery['confirmed_unsupported_commits']=1
    elif failure=='partial': delivery['completed_sources']=19
    elif failure=='hash': delivery['hashes_unchanged']=False
    elif failure=='false_pass': delivery['diagnostic_pass']=False
    elif failure=='missing_snapshot': (tmp_path/'live/date_2026-12-11.json').unlink()
    elif failure=='unaudited':
        write(tmp_path/'live/workspace/memory/atomic_journal.json',dict(items={
            'source#0':dict(status='committed'),'source#1':dict(status='committed')}))
    else:
        write(tmp_path/'semantic_audit.json',[dict(item_id='source#0',verdict='supported_at_commit')]*2)
    write(tmp_path/'delivery.json',delivery)
    with pytest.raises(ValueError,match='regression blocked'): package.regression_allowed()


@pytest.mark.parametrize('change',['none','cost','calls','prior_cost','prior_calls'])
def test_reallocation_includes_paid_d5_in_original_total(change):
    from scripts import run_t15_v25_package as revised
    plan=dict(prior_usage=dict(responses=94,uncached_estimate_usd=0.0661539),
        phases=[dict(budget_usd=0.5,max_responses=160),dict(budget_usd=4.4,max_responses=1146)],
        max_total_responses=1400,total_stop_threshold_usd=5)
    if change=='cost': plan['phases'][1]['budget_usd']=4.5
    elif change=='calls': plan['phases'][1]['max_responses']=1147
    elif change=='prior_cost': plan['prior_usage']['uncached_estimate_usd']=0
    elif change=='prior_calls': plan['prior_usage']['responses']=0
    if change=='none': revised.check_allocation(plan)
    else:
        with pytest.raises(ValueError): revised.check_allocation(plan)


@pytest.mark.parametrize('change',['none','cost','calls','omit_d6'])
def test_second_reallocation_cannot_ignore_d6_usage(change):
    from scripts import run_t15_v26_package as revised
    plan=dict(prior_usage=dict(responses=182,uncached_estimate_usd=0.1186245),
        phases=[dict(budget_usd=0.5,max_responses=200),dict(budget_usd=4.3,max_responses=1018)],
        max_total_responses=1400,total_stop_threshold_usd=5)
    if change=='cost': plan['phases'][1]['budget_usd']=4.5
    elif change=='calls': plan['phases'][1]['max_responses']=1019
    elif change=='omit_d6': plan['prior_usage']=dict(responses=94,uncached_estimate_usd=0.0661539)
    if change=='none': revised.check_allocation(plan)
    else:
        with pytest.raises(ValueError): revised.check_allocation(plan)
