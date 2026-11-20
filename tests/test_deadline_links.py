"""Original r512 correction and counterexamples; no model calls."""
from copy import deepcopy
import json
from pathlib import Path

from harness.deadline_links import propose_deadline_correction

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r512/atomic_journal.json').read_text(encoding='utf-8'))


def test_real_correction_links_prior_project_source_not_holiday_task():
    sources=deepcopy(J['sources'])
    result=propose_deadline_correction(sources['s08:0'],sources.values())
    assert result['status']=='unique_candidate_requires_semantic_review'
    assert [r['source_id'] for r in result['candidates']]==['s06:2']
    assert result['new_month_day']==['november',1] and not result['auto_commit']
    assert sources==J['sources']


def test_two_possible_projects_never_auto_merge():
    prior=deepcopy(J['sources']['s06:2'])
    other=dict(prior,id='other',text='My project is due on October 22.')
    result=propose_deadline_correction(J['sources']['s08:0'],[prior,other])
    assert result['status']=='ambiguous_or_missing_owner' and len(result['candidates'])==2
    assert not result['auto_commit']


def test_new_project_alone_does_not_replace_old_project():
    result=propose_deadline_correction(J['sources']['s15:2'],J['sources'].values())
    assert result['status']=='no_explicit_date_correction' and not result['auto_commit']


def test_assistant_and_future_evidence_are_not_owner_candidates():
    prior=J['sources']['s06:2']; source=J['sources']['s08:0']
    result=propose_deadline_correction(source,[dict(prior,role='assistant'),dict(prior,order=source['order']+1)])
    assert not result['candidates'] and not result['auto_commit']


def test_third_party_and_negated_deadline_not_accepted_as_my_project():
    source=J['sources']['s08:0']; prior=J['sources']['s06:2']
    result=propose_deadline_correction(source,[dict(prior,text="My sister's project is due on October 22.")])
    assert not result['candidates']
    result=propose_deadline_correction(dict(source,text='My deadline has not moved from October 22 to November 1.'),[prior])
    assert result['status']=='no_explicit_date_correction'
