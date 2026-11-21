"""Offline v2.7 relationship review; does not rerun or rescore r512."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from harness.atomic_memory import AtomicMemory
from harness.atomic_system import process_source

ROOT=Path(__file__).resolve().parents[1]
J=json.loads((ROOT/'artifacts/t15/r512/atomic_journal.json').read_text(encoding='utf-8'))


def setup(tmp_path):
    j=AtomicMemory(tmp_path,'2026-10-05')
    for sid in ['s06:2','s03:2','s08:0']:j.register(J['sources'][sid])
    for sid,i in [('s06:2','s06:2#0'),('s03:2','s03:2#0')]:
        j.split(sid,[deepcopy(J['items'][i]['atom'])],True,'Earlier source')
        j.review(sid+'#0','supported','Controlled original-source review')
    return j


def fake_provider(monkeypatch,link='supported',atom_verdict='supported'):
    from harness import atomic_system as system
    phases=[]
    async def fake(ctx,phase,data,prompt,limit):
        phases.append(phase)
        if phase=='extract':return dict(atoms=[deepcopy(J['items']['s08:0#0']['atom'])],complete=True,reason='Replay misbound deadline')
        if phase=='deadline_link_review':
            assert data['prior_source']['id']=='s06:2'
            if link=='truncated':raise ValueError('Atomic response truncated')
            if link=='malformed':return dict(complete=True)
            return dict(verdict=link,reason='Controlled relationship review')
        if phase=='review':return dict(verdict=atom_verdict,reason='Separate controlled atom review')
        if phase=='coverage':return dict(complete=False,reason='This fixture does not supply holiday request',units=[
            dict(id=u['id'],status='uncertain',atom_indices=[],reason='Controlled incomplete fixture') for u in data['source_units']])
        if phase=='supplement':return dict(additions=[],reason='Fixture tests deadline identity only')
        pytest.fail('Unexpected phase '+phase)
    monkeypatch.setattr(system,'call',fake)
    return phases


@pytest.mark.asyncio
async def test_link_review_then_atom_review_replaces_correct_old_property(tmp_path,monkeypatch):
    j=setup(tmp_path); phases=fake_provider(monkeypatch)
    await process_source(None,j,'s08:0')
    deadline=[r for r in j.state['facts'].values() if r['atom']['slot']=='deadline']
    assert len(deadline)==1 and deadline[0]['item_id']=='s08:0#0'
    assert deadline[0]['atom']['entity']=='meeting_notes_summary'
    assert deadline[0]['atom']['scope']=='task:s06'
    assert 'November 1' in deadline[0]['atom']['text']
    assert any(r['atom']['slot']=='allergy' for r in j.state['facts'].values())
    assert phases.index('deadline_link_review')<phases.index('review')<phases.index('coverage')
    before=deepcopy(j.state)
    await process_source(None,j,'s08:0')
    assert j.state==before and phases.count('deadline_link_review')==1


@pytest.mark.asyncio
@pytest.mark.parametrize('link',['uncertain','unsupported','malformed','truncated'])
async def test_unapproved_links_leave_old_fact_and_pending_draft(tmp_path,monkeypatch,link):
    j=setup(tmp_path);phases=fake_provider(monkeypatch,link=link)
    await process_source(None,j,'s08:0')
    assert any(r['item_id']=='s06:2#0' for r in j.state['facts'].values())
    assert j.state['items']['s08:0#0']['status']=='pending'
    assert 'review' not in phases


@pytest.mark.asyncio
async def test_link_approval_does_not_bypass_atom_rejection(tmp_path,monkeypatch):
    j=setup(tmp_path);fake_provider(monkeypatch,atom_verdict='unsupported')
    await process_source(None,j,'s08:0')
    assert j.state['items']['s08:0#0']['status']=='pending'
    assert any(r['item_id']=='s06:2#0' for r in j.state['facts'].values())


@pytest.mark.asyncio
async def test_ambiguous_old_sources_do_not_trigger_a_guessed_link(tmp_path,monkeypatch):
    j=setup(tmp_path)
    j.register(dict(J['sources']['s06:2'],id='s06:99',order=53))
    phases=fake_provider(monkeypatch)
    await process_source(None,j,'s08:0')
    assert 'deadline_link_review' not in phases
    assert j.state['items']['s08:0#0']['status']=='pending'
    assert any(r['item_id']=='s06:2#0' for r in j.state['facts'].values())
