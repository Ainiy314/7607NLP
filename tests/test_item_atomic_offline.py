"""Controlled proposals from real dev002 sources, not automatic extraction validation."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.incremental_memory import bounded_sources
from harness.item_memory import ItemMemory

ROOT = Path(__file__).resolve().parents[1]
USER = json.loads((ROOT/'data/dev/dev_002.json').read_text(encoding='utf-8'))


def sources(cutoff):
    return bounded_sources(SimpleNamespace(user=USER, session_index=cutoff))


def proposal(attribute, text, source, quote, kind='user_fact', scope='personal', until=None):
    return dict(action='upsert',kind=kind,subject='user',attribute=attribute,
                scope=scope,text=text,sources=[dict(id=source,quote=quote)],valid_until=until)


def add(journal, cursor, p, cutoff):
    journal.register([dict(cursor=cursor, content=p['text'])])
    return journal.apply(f'{cursor}:0',p,'supported','Controlled offline source-reviewed proposal',sources(cutoff))


def test_split_real_mixed_diet_line_preserves_user_fact_and_assistant_attribution(tmp_path):
    saved=json.loads((ROOT/'artifacts/t15/r509/run/item_journal.json').read_text(encoding='utf-8'))
    assert saved['items']['1:1']['status']=='pending'  # Original result remains unchanged.
    j=ItemMemory(tmp_path,'2026-09-07')
    diet=proposal('diet','User is vegetarian: no meat or fish.','s01:4',"I'm vegetarian, so no meat or fish")
    advice=proposal('training advice','Assistant advised avoiding new foods in race week.',
        's01:5','race week is not the time for new foods.',kind='assistant_history',scope='four-week 10k plan')
    assert add(j,1,diet,1)=='committed'
    assert add(j,2,advice,1)=='committed'
    assert 'no meat or fish' in (tmp_path/'USER.md').read_text()
    assert 'new foods' not in (tmp_path/'USER.md').read_text()
    assert 'new foods' in (tmp_path/'memory/MEMORY.md').read_text()


def test_invalid_sibling_cannot_block_split_diet_or_later_real_fish_update(tmp_path):
    j=ItemMemory(tmp_path,'2026-10-24')
    j.register([dict(cursor=1,content='Uncertain assistant advice applicability')])
    j.apply('1:0',None,'uncertain','No user acceptance of assistant advice',sources(1))
    assert add(j,2,proposal('diet','User is vegetarian: no meat or fish.','s01:4',
                            "I'm vegetarian, so no meat or fish"),1)=='committed'
    assert add(j,3,proposal('diet','User eats fish but still no other meat.','s11:2',
                            "I've started eating fish, but still no other meat"),11)=='committed'
    text=(tmp_path/'USER.md').read_text()
    assert 'eats fish' in text and 'vegetarian' not in text
    assert j.contiguous_cursor()==0
    assert any('vegetarian' in (e.get('proposal') or {}).get('text','') for e in j.state['events'])
    assert ItemMemory(tmp_path,'2026-10-24').state==j.state


def test_atomic_employer_replacement_does_not_transfer_old_job_title(tmp_path):
    j=ItemMemory(tmp_path,'2026-10-30')
    add(j,1,proposal('employer','Current employer is Northwind Analytics.','s02:0',
                    'I work as a data analyst at Northwind Analytics'),2)
    add(j,2,proposal('last_stated_role','Last stated role at Northwind Analytics: data analyst.',
                    's02:0','I work as a data analyst at Northwind Analytics',scope='Northwind Analytics history'),2)
    add(j,3,proposal('employer','Current employer is Saltmarsh Digital.','s12:2',
                    'my first week at Saltmarsh Digital went really well'),12)
    text=(tmp_path/'USER.md').read_text()
    assert 'Current employer is Northwind' not in text
    assert 'Current employer is Saltmarsh' in text
    assert 'Last stated role at Northwind Analytics' in text
    assert 'data analyst at Saltmarsh' not in text


@pytest.mark.xfail(strict=True,reason='Known r509 defect: freely named composite keys do not supersede each other')
def test_real_running_update_should_remove_old_parallel_composite_key(tmp_path):
    saved=json.loads((ROOT/'artifacts/t15/r509/run/item_journal.json').read_text(encoding='utf-8'))
    j=ItemMemory(tmp_path,'2026-11-09')
    add(j,1,saved['items']['5:1']['proposal'],5)
    add(j,2,saved['items']['14:1']['proposal'],14)
    assert 'Tuesday and Saturday mornings' not in (tmp_path/'USER.md').read_text()


def seed_piano(j):
    add(j,1,proposal('piano_schedule','Piano lessons are on Saturday afternoons.','s11:4',
                    'my piano lessons moved from Friday evenings to Saturday afternoons'),11)
    add(j,2,proposal('piano_pause','Piano lessons are paused through December 10.','s14:6',
                    "I'm pausing my piano lessons until December 10",until='2026-12-10'),14)


@pytest.mark.xfail(strict=True,reason='Known limitation: publication does not suppress a base schedule under a pause override')
def test_pause_should_suppress_unqualified_active_schedule_until_resume(tmp_path):
    j=ItemMemory(tmp_path,'2026-12-10')
    seed_piano(j)
    text=(tmp_path/'USER.md').read_text()
    assert 'paused through December 10' in text
    assert 'Piano lessons are on Saturday afternoons.' not in text


def test_real_pause_inclusive_expiry_retains_base_schedule_and_audit(tmp_path):
    j=ItemMemory(tmp_path,'2026-12-10')
    seed_piano(j)
    assert 'paused through December 10' in (tmp_path/'USER.md').read_text()
    restored=ItemMemory(tmp_path,'2026-12-11')
    text=(tmp_path/'USER.md').read_text()
    assert 'paused through December 10' not in text
    assert 'Saturday afternoons' in text
    assert len(restored.state['facts'])==2
