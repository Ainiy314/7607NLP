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
