"""Original r512 correction and counterexamples; no model calls."""
from copy import deepcopy
import json
from pathlib import Path

from harness.deadline_links import propose_deadline_correction, build_reviewed_deadline_atom
from harness.atomic_memory import AtomicMemory
import pytest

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


def test_reviewed_correction_replaces_old_identity_and_preserves_other_facts(tmp_path):
    source=J['sources']['s08:0']
    old=deepcopy(J['items']['s06:2#0']['atom'])
    proposal=propose_deadline_correction(source,J['sources'].values())
    draft=build_reviewed_deadline_atom(proposal,source,'s06:2#0',old,'supported')
    assert all(draft[k]==old[k] for k in ['kind','subject','slot','entity','scope'])
    assert draft['supersedes']==['s06:2#0']
    assert '2026' not in draft['text']  # no inferred-year assertion added
    j=AtomicMemory(tmp_path,'2026-10-05')
    for sid in ['s06:2','s03:2','s08:0']:j.register(J['sources'][sid])
    j.split('s06:2',[old],True,'Original project deadline')
    j.review('s06:2#0','supported','Controlled original evidence review')
    allergy=deepcopy(J['items']['s03:2#0']['atom'])
    j.split('s03:2',[allergy],True,'Independent allergy')
    j.review('s03:2#0','supported','Controlled original evidence review')
    j.split('s08:0',[draft],True,'Reviewed relationship draft only')
    j.review('s08:0#0','supported','Controlled semantic review, not a model call')
    deadlines=[r for r in j.state['facts'].values() if r['atom']['slot']=='deadline']
    assert len(deadlines)==1 and deadlines[0]['item_id']=='s08:0#0'
    assert 'November 1' in deadlines[0]['atom']['text']
    assert any(r['atom']==allergy for r in j.state['facts'].values())
    assert J['items']['s06:2#0']['atom']==old


@pytest.mark.parametrize('verdict',['uncertain','unsupported'])
def test_no_patch_without_supported_link_review(verdict):
    source=J['sources']['s08:0'];old=J['items']['s06:2#0']['atom']
    proposal=propose_deadline_correction(source,J['sources'].values())
    with pytest.raises(ValueError):build_reviewed_deadline_atom(proposal,source,'s06:2#0',old,verdict)


def test_ambiguous_links_cannot_produce_a_patch():
    source=J['sources']['s08:0'];prior=J['sources']['s06:2']
    proposal=propose_deadline_correction(source,[prior,dict(prior,id='other')])
    with pytest.raises(ValueError):build_reviewed_deadline_atom(proposal,source,'s06:2#0',J['items']['s06:2#0']['atom'],'supported')
