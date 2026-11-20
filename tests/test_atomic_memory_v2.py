"""V2 fixes verified on original-source controlled atoms and orchestration failures."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness.atomic_memory import AtomicMemory, validate_atom
from harness.atomic_system import process_source
from harness.incremental_memory import bounded_sources
from harness.systems import make_system

USER=json.loads((Path(__file__).resolve().parents[1]/'data/dev/dev_002.json').read_text(encoding='utf-8'))
SOURCES=bounded_sources(SimpleNamespace(user=USER,session_index=17))


def coverage_fixture(data,complete=True,reason='Controlled coverage, not semantic proof'):
    return dict(complete=complete,reason=reason,units=[dict(id=u['id'],
        status='covered' if data['atoms'] else 'irrelevant',
        atom_indices=list(range(len(data['atoms']))),reason=reason) for u in data['source_units']])


def test_transient_windows_publish_lock_retries_without_changing_journal(tmp_path,monkeypatch):
    import harness.atomic_memory as module
    j=AtomicMemory(tmp_path,'2026-09-07')
    original=module.os.replace
    failures=[]
    def locked(source,target):
        if Path(target).name=='MEMORY.md' and len(failures)<2:
            failures.append(target)
            exc=PermissionError('simulated Windows lock')
            exc.winerror=5
            raise exc
        original(source,target)
    monkeypatch.setattr(module.os,'replace',locked)
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    j.register(SOURCES['s01:0'])
    assert len(failures)==2
    reopened=AtomicMemory(tmp_path,'2026-09-07')
    assert reopened.state==j.state
    assert (tmp_path/'memory/MEMORY.md').read_text(encoding='utf-8').startswith('# Scoped')


def test_persistent_windows_publish_lock_is_bounded_and_recoverable(tmp_path,monkeypatch):
    import harness.atomic_memory as module
    j=AtomicMemory(tmp_path,'2026-09-07')
    original=module.os.replace
    calls=[]
    def locked(source,target):
        if Path(target).name=='MEMORY.md':
            calls.append(target)
            exc=PermissionError('simulated persistent Windows lock')
            exc.winerror=32
            raise exc
        original(source,target)
    monkeypatch.setattr(module.os,'replace',locked)
    monkeypatch.setattr(module.time,'sleep',lambda _:None)
    with pytest.raises(PermissionError):
        j.register(SOURCES['s01:0'])
    assert len(calls)==6
    saved=json.loads(j.path.read_text(encoding='utf-8'))
    assert 's01:0' in saved['sources']
    monkeypatch.setattr(module.os,'replace',original)
    reopened=AtomicMemory(tmp_path,'2026-09-07')
    assert reopened.state==saved


def test_non_windows_permission_error_is_not_retried(tmp_path,monkeypatch):
    import harness.atomic_memory as module
    def fail(*_): raise PermissionError('not a transient Windows error')
    def sleep(*_): pytest.fail('must not retry unrelated permission errors')
    monkeypatch.setattr(module.os,'replace',fail)
    monkeypatch.setattr(module.time,'sleep',sleep)
    with pytest.raises(PermissionError):
        module.replace_with_retry(tmp_path/'a',tmp_path/'b')


def atom(slot,text,sid,entity='self',scope='personal',kind='user_fact',until=None,since=None):
    return dict(kind=kind,subject='user',slot=slot,entity=entity,scope=scope,text=text,
                source_ids=[sid],since=since,until=until,supersedes=[])


def commit(j,a):
    for sid in a['source_ids']:
        j.register(SOURCES[sid])
    sid=a['source_ids'][0]
    j.split(sid,[a],True,'Source-reviewed controlled fixture')
    key=j.state['groups'][sid]['children'][0]
    j.review(key,'supported','Each assertion checked against original source')
    return key


def test_real_diet_split_and_update_survive_disputed_sibling_and_restart(tmp_path):
    j=AtomicMemory(tmp_path,'2026-10-24')
    user=atom('diet','Vegetarian: no meat or fish.','s01:4')
    j.register(SOURCES['s01:4'])
    bad=deepcopy(user)
    bad['source_ids']=['unknown']
    j.split('s01:4',[bad,user],False,'Advice applicability remains ambiguous')
    assert j.state['items']['s01:4#0']['status']=='pending'
    j.review('s01:4#1','supported','User diet explicit')
    assert 'Vegetarian' in (tmp_path/'USER.md').read_text()
    commit(j,atom('diet','Eats fish but no other meat.','s11:2'))
    assert 'Vegetarian' not in (tmp_path/'USER.md').read_text()
    assert 'Eats fish' in (tmp_path/'USER.md').read_text()
    assert j.state['groups']['s01:4']['status']=='pending'
    assert AtomicMemory(tmp_path,'2026-10-24').state==j.state


def test_employer_replacement_does_not_create_new_company_job_title(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-09')
    commit(j,atom('employer','Works at Northwind Analytics.','s02:0'))
    commit(j,atom('employer','Works at Saltmarsh Digital.','s12:2'))
    text=(tmp_path/'USER.md').read_text()
    assert 'Northwind' not in text and 'Saltmarsh' in text
    assert 'data analyst' not in text
    assert any('Northwind' in e['atom']['text'] for e in j.state['events'])


def test_real_running_schedule_replaces_old_without_deleting_email_task(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-09')
    j.register(SOURCES['s05:4'])
    schedule=atom('schedule','Runs Tuesday and Saturday mornings.','s05:4',entity='running')
    timing=atom('task_requirement','Send this stakeholder email after one of those runs.','s05:4',entity='email',scope='task:s05')
    j.split('s05:4',[schedule,timing],True,'Separate routine and task timing')
    for key in j.state['groups']['s05:4']['children']:
        j.review(key,'supported','Source supports independent scoped atom')
    commit(j,atom('schedule','Runs Friday mornings.','s14:2',entity='running'))
    assert 'Tuesday and Saturday' not in (tmp_path/'USER.md').read_text()
    assert 'Friday mornings' in (tmp_path/'USER.md').read_text()
    assert 'this stakeholder email' in (tmp_path/'memory/MEMORY.md').read_text()


def test_piano_monday_friday_saturday_pause_and_inclusive_resume(tmp_path):
    j=AtomicMemory(tmp_path,'2026-12-10')
    for sid,text in [('s06:6','Piano Monday evenings.'),('s09:0','Piano Friday evenings.'),('s11:4','Piano Saturday afternoons.')]:
        commit(j,atom('schedule',text,sid,entity='piano'))
    commit(j,atom('status','Piano paused through December 10.','s14:6',entity='piano',until='2026-12-10'))
    text=(tmp_path/'USER.md').read_text()
    assert 'Piano paused' in text and 'Saturday' not in text and 'Friday' not in text
    AtomicMemory(tmp_path,'2026-12-11')
    text=(tmp_path/'USER.md').read_text()
    assert 'Piano paused' not in text and 'Saturday' in text and 'Friday' not in text


def test_future_override_is_upcoming_and_does_not_suppress_current_schedule(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-09')
    commit(j,atom('schedule','Piano Saturday afternoons.','s11:4',entity='piano'))
    # Synthetic date variant tests renderer only, not source semantic acceptance.
    commit(j,atom('status','Piano paused.','s14:6',entity='piano',since='2026-12-01',until='2026-12-10'))
    text=(tmp_path/'USER.md').read_text()
    assert 'Saturday' in text and 'upcoming' in text
    AtomicMemory(tmp_path,'2026-12-01')
    assert 'Saturday' not in (tmp_path/'USER.md').read_text()


def test_future_permanent_successor_retains_current_until_effective_date(tmp_path):
    j=AtomicMemory(tmp_path,'2026-10-01')
    commit(j,atom('employer','Works at Northwind.','s02:0'))
    # Synthetic explicit future boundary; no claim the real source states this date.
    commit(j,atom('employer','Works at Saltmarsh.','s12:2',since='2026-11-01'))
    text=(tmp_path/'USER.md').read_text()
    assert 'Northwind' in text and 'upcoming' in text
    AtomicMemory(tmp_path,'2026-11-01')
    assert 'Northwind' not in (tmp_path/'USER.md').read_text()


@pytest.mark.parametrize('field,value', [('slot','running schedule and email timing'),('entity','quinn'),('subject','quinn'),('scope','all future emails'),('text',None)])
def test_free_names_and_missing_fields_cannot_bypass_canonical_contract(field,value):
    a=atom('employer','Works at Saltmarsh.','s12:2')
    a[field]=value
    with pytest.raises(ValueError):
        validate_atom(a,SOURCES)


def test_old_replay_cannot_replace_new_atom_and_sources_are_immutable(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-23')
    commit(j,atom('manager','Manager Wei Chen.','s13:6'))
    key=commit(j,atom('manager','Manager Grace Lin.','s04:4'))
    assert j.state['items'][key]['status']=='pending'
    assert 'Grace' not in (tmp_path/'USER.md').read_text()
    changed=dict(SOURCES['s13:6'],text='different')
    with pytest.raises(ValueError,match='changed'):
        j.register(changed)


def test_task_preference_cannot_be_published_as_personal_default(tmp_path):
    j=AtomicMemory(tmp_path,'2026-09-29')
    commit(j,atom('task_requirement','For this six-week project, use complete polished email drafts.',
                  's07:4',entity='email',scope='task:s07'))
    assert 'email' not in (tmp_path/'USER.md').read_text()
    assert 'scope=task:s07' in (tmp_path/'memory/MEMORY.md').read_text()
    with pytest.raises(ValueError,match='scoped'):
        validate_atom(atom('task_requirement','All emails polished.','s07:4'),SOURCES)


@pytest.mark.asyncio
async def test_orchestration_handles_invalid_sibling_and_uncertain_coverage_locally(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-10-24')
    j.register(SOURCES['s01:4'])
    p=atom('diet','Vegetarian: no meat or fish.','s01:4')
    bad=dict(p,source_ids=['s99:0'])
    calls=[]
    async def fake(ctx,phase,data,prompt,limit):
        calls.append(phase)
        if phase=='extract':
            assert 'gold' not in data and len(data['session_messages'])==0
            return dict(atoms=[p,bad],complete=True,reason='Two assertions')
        if phase=='coverage':
            return coverage_fixture(data,False,'Some independent condition unresolved')
        return dict(verdict='supported',reason='Diet is directly user-stated')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s01:4')
    assert calls==['extract','repair','review','coverage']
    assert j.state['groups']['s01:4']['status']=='pending'
    assert j.state['items']['s01:4#0']['status']=='committed'
    assert j.state['items']['s01:4#1']['status']=='pending'
    assert 'Vegetarian' in (tmp_path/'USER.md').read_text()
    await process_source(None,j,'s01:4')
    assert len(calls)==4


@pytest.mark.asyncio
async def test_truncated_coverage_retains_good_atom_but_truncated_extraction_stays_pending(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-11-09')
    j.register(SOURCES['s11:4'])
    j.register(SOURCES['s13:6'])
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':
            if data['source']['id']=='s13:6':
                raise ValueError('Atomic response truncated')
            return dict(atoms=[atom('schedule','Piano Saturday afternoons.','s11:4',entity='piano')],complete=True,reason='Explicit')
        if phase=='coverage':
            raise ValueError('Atomic response truncated')
        return dict(verdict='supported',reason='Explicit')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s11:4')
    await process_source(None,j,'s13:6')
    assert 'Saturday' in (tmp_path/'USER.md').read_text()
    assert j.unresolved()['groups']==2


def test_new_system_registered_without_changing_v1():
    assert make_system('revise_merge_atoms').name=='revise_merge_atoms'
    assert make_system('revise_merge_items').name=='revise_merge_items'


def test_legacy_journal_cannot_be_silently_migrated(tmp_path):
    (tmp_path/'memory').mkdir()
    (tmp_path/'memory/item_journal.json').write_text('{}')
    with pytest.raises(ValueError,match='migration'):
        AtomicMemory(tmp_path,'2026-01-01')


def test_other_person_update_does_not_overwrite_user_pet(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-09')
    commit(j,atom('pet','Has a cat named Tofu.','s02:0',entity='tofu'))
    other=atom('pet','Brother has two goldfish.','s10:4',entity='goldfish')
    other['subject']='person_brother'
    commit(j,other)
    text=(tmp_path/'USER.md').read_text()
    assert 'user/pet/tofu' in text and 'person_brother/pet/goldfish' in text


@pytest.mark.asyncio
async def test_real_memory_store_continues_two_sessions_with_pending_cursor(tmp_path,monkeypatch):
    from nanobot.agent.memory import MemoryStore
    from harness import atomic_system as system
    store=MemoryStore(tmp_path)
    store.append_history('Original first-session archive',session_key='cli:offline:s01')
    async def compact(key):
        pass
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract':
            sid=data['source']['id']
            if sid=='s01:0':
                return dict(atoms=[],complete=False,reason='Controlled unresolved earlier source')
            known={'s01:4':atom('diet','Vegetarian: no meat or fish.','s01:4'),
                   's11:2':atom('diet','Eats fish but no other meat.','s11:2'),
                   's11:4':atom('schedule','Piano Saturday afternoons.','s11:4',entity='piano')}
            return dict(atoms=[known[sid]] if sid in known else [],complete=True,reason='Controlled extraction for orchestration test')
        if phase=='coverage':
            return coverage_fixture(data)
        return dict(verdict='supported',reason='Controlled known atom')
    monkeypatch.setattr(system,'call',fake)
    ctx=SimpleNamespace(workspace=tmp_path,session_index=1,
        user=dict(sessions=[USER['sessions'][0],USER['sessions'][10]]),
        session_key=lambda sid:'cli:offline:'+sid,
        bot=SimpleNamespace(runtime=SimpleNamespace(compact_session=compact),
                            _loop=SimpleNamespace(context=SimpleNamespace(memory=store))))
    candidate=system.AtomicMemorySystem()
    first=await candidate.after_session(ctx,USER['sessions'][0])
    assert not first['all_items_resolved'] and first['item_cursor']==0
    j=AtomicMemory(tmp_path,'2026-11-09')
    assert 's11:4' not in j.state['sources']
    store.append_history('Original later-session archive',session_key='cli:offline:s11')
    ctx.session_index=2
    second=await candidate.after_session(ctx,USER['sessions'][10])
    assert second['item_cursor']==0 and not second['all_items_resolved']
    assert store.get_last_dream_cursor()==0
    text=(tmp_path/'USER.md').read_text()
    assert 'Eats fish' in text and 'Vegetarian' not in text and 'Saturday' in text
    # Exact historical quotes now cover the omitted requests. The deliberately
    # unresolved first source still prevents the cursor advancing; later clear
    # state changes and source preservation must nevertheless continue.
    assert second['atomic_unresolved']['groups']>=1
    assert 'source_note' in (tmp_path/'memory/MEMORY.md').read_text()
    state=AtomicMemory(tmp_path,'2026-11-09').state
    assert state['groups']['s01:0']['status']=='pending'
    assert state['groups']['s11:0']['status']=='split'
    assert any(r['atom']['slot']=='source_note' and 's11:0' in r['atom']['source_ids']
               for r in state['facts'].values())


@pytest.mark.parametrize('sid,text', [('s02:0','Prefers structured comparison tables.'),
                                    ('s07:4','For emails give complete polished drafts.')])
def test_real_scope_errors_from_d1_cannot_overwrite_default_style(tmp_path,sid,text):
    j=AtomicMemory(tmp_path,'2026-11-09')
    commit(j,atom('answer_style','Prefers short bullet answers.','s01:0'))
    j.register(SOURCES[sid])
    j.split(sid,[atom('answer_style',text,sid)],True,'Controlled previously false-positive atom')
    assert j.state['items'][sid+'#0']['status']=='pending'
    assert 'Prefers short bullet answers.' in (tmp_path/'USER.md').read_text()


def test_real_dairy_allergy_cannot_replace_overall_vegetarian_pattern(tmp_path):
    j=AtomicMemory(tmp_path,'2026-10-01')
    commit(j,atom('diet','Vegetarian: no meat or fish.','s01:4'))
    j.register(SOURCES['s03:2'])
    j.split('s03:2',[atom('diet','All meals dairy-free.','s03:2'),
                     atom('allergy','Allergic to dairy.','s03:2',entity='dairy')],True,'Separate allergy from dietary pattern')
    assert j.state['items']['s03:2#0']['status']=='pending'
    j.review('s03:2#1','supported','Explicit allergy')
    text=(tmp_path/'USER.md').read_text()
    assert 'Vegetarian' in text and 'Allergic to dairy' in text


def test_distinct_requirements_in_same_source_scope_accumulate(tmp_path):
    j=AtomicMemory(tmp_path,'2026-09-29')
    j.register(SOURCES['s07:4'])
    atoms=[atom('task_requirement','Add dependency column.','s07:4',entity='project',scope='task:s07'),
           atom('task_requirement','Flag critical path.','s07:4',entity='project',scope='task:s07'),
           atom('task_requirement','Use polished email drafts for this project.','s07:4',entity='project',scope='task:s07')]
    j.split('s07:4',atoms,True,'Independent task requirements')
    for key in j.state['groups']['s07:4']['children']:
        j.review(key,'supported','Independent supported property')
    text=(tmp_path/'memory/MEMORY.md').read_text()
    assert all(a['text'] in text for a in atoms)
    assert len(j.state['facts'])==3


def test_scoped_requirement_replacement_needs_explicit_same_identity_target(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-09')
    old=commit(j,atom('task_requirement','Keep bio short.','s15:0',entity='bio_length',scope='task:s15'))
    tone=commit(j,atom('task_requirement','Make bio warmer.','s15:6',entity='bio_tone',scope='task:s15'))
    correction=atom('task_requirement','Keep bio about 80 words.','s15:8',entity='bio_length',scope='task:s15')
    correction['supersedes']=[old]
    commit(j,correction)
    text=(tmp_path/'memory/MEMORY.md').read_text()
    assert 'Keep bio short.' not in text and 'about 80 words' in text and 'warmer' in text
    # A later assertion cannot delete an unrelated tone property.
    wrong=atom('task_requirement','Other length.','s17:0',entity='bio_length',scope='task:s15')
    wrong['supersedes']=[tone]
    j.register(SOURCES['s17:0'])
    j.split('s17:0',[wrong],True,'Controlled invalid cross-property target')
    before=deepcopy(j.state)
    with pytest.raises(ValueError,match='Cross-identity'):
        j.review('s17:0#0','supported','Forced incorrect review for guard test')
    assert j.state==before


def test_owner_cannot_borrow_later_source_even_with_own_id(tmp_path):
    j=AtomicMemory(tmp_path,'2026-09-07')
    j.register(SOURCES['s01:0'])
    j.register(SOURCES['s01:4'])
    wrong=atom('diet','Vegetarian.','s01:0')
    wrong['source_ids'].append('s01:4')
    j.split('s01:0',[wrong],True,'Controlled cross-message borrowing')
    assert j.state['items']['s01:0#0']['status']=='pending'


def test_date_scope_from_source_identifier_is_valid_and_expires(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-05')
    commit(j,atom('temporary_location','Shanghai wedding through November 5.','s12:6',
                  scope='event:s12:6',until='2026-11-05'))
    assert 'Shanghai' in (tmp_path/'memory/MEMORY.md').read_text()
    AtomicMemory(tmp_path,'2026-11-06')
    assert 'Shanghai' not in (tmp_path/'memory/MEMORY.md').read_text()


def test_future_scoped_replacement_does_not_remove_present_requirement_early(tmp_path):
    j=AtomicMemory(tmp_path,'2026-11-20')
    old=commit(j,atom('task_requirement','Keep bio short.','s15:0',entity='bio_length',scope='task:s15'))
    new=atom('task_requirement','Keep bio about 80 words.','s15:8',entity='bio_length',scope='task:s15',since='2026-12-01')
    new['supersedes']=[old]
    # Synthetic effective date exercises publication only, not real-source date entailment.
    commit(j,new)
    text=(tmp_path/'memory/MEMORY.md').read_text()
    assert 'Keep bio short.' in text and 'upcoming' in text
    AtomicMemory(tmp_path,'2026-12-01')
    assert 'Keep bio short.' not in (tmp_path/'memory/MEMORY.md').read_text()


@pytest.mark.asyncio
async def test_one_repair_corrects_residence_classification_preserving_valid_sibling(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-09-29')
    j.register(SOURCES['s07:2'])
    good=atom('task_requirement','Six-week project with weekly deliverables.','s07:2',entity='self',scope='task:s07')
    wrong=atom('temporary_location','New flat in Tai Po.','s07:2',scope='event:s07')
    corrected=atom('residence','Has a new flat in Tai Po.','s07:2')
    calls=[]
    async def fake(ctx,phase,data,prompt,limit):
        calls.append(phase)
        if phase=='extract':
            return dict(atoms=[good,wrong],complete=True,reason='Controlled raw D2 classification failure')
        if phase=='repair':
            assert data['invalid'][0]['index']==1
            assert data['accepted_independent_atoms']==[good]
            return dict(repairs=[dict(index=1,atoms=[corrected])],reason='Permanent home, not dated travel')
        if phase=='coverage':
            return coverage_fixture(data)
        return dict(verdict='supported',reason='Controlled original-source check')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s07:2')
    assert calls==['extract','repair','review','review','coverage']
    assert 'Tai Po' in (tmp_path/'USER.md').read_text()
    assert 'Six-week project' in (tmp_path/'memory/MEMORY.md').read_text()
    attempts=j.state['groups']['s07:2']['extraction_attempts']
    assert attempts[0]['atoms'][1]==wrong and attempts[0]['errors']
    assert attempts[1]['atoms'][1]==corrected and not attempts[1]['errors']
    await process_source(None,j,'s07:2')
    assert len(calls)==5


def test_mixed_personal_food_and_employment_properties_are_rejected():
    with pytest.raises(ValueError,match='ingredient identity'):
        validate_atom(atom('food_constraint','No meat or fish; keep fueling notes simple.','s01:4'),SOURCES)
    with pytest.raises(ValueError,match='job title'):
        validate_atom(atom('employer','Works as a data analyst at Northwind Analytics.','s02:0'),SOURCES)


@pytest.mark.asyncio
async def test_repair_cannot_remove_valid_siblings_or_target_valid_index(tmp_path,monkeypatch):
    from harness import atomic_system as system
    j=AtomicMemory(tmp_path,'2026-09-29')
    j.register(SOURCES['s07:2'])
    good=atom('task_requirement','Six-week project.','s07:2',entity='self',scope='task:s07')
    bad=atom('temporary_location','New flat in Tai Po.','s07:2',scope='event:s07')
    async def fake(ctx,phase,data,prompt,limit):
        if phase=='extract': return dict(atoms=[good,bad],complete=True,reason='Explicit')
        if phase=='repair': return dict(repairs=[dict(index=0,atoms=[])],reason='Incorrectly target valid sibling')
        if phase=='coverage': return coverage_fixture(data,False,'Unresolved location classification')
        return dict(verdict='supported',reason='Controlled support')
    monkeypatch.setattr(system,'call',fake)
    await process_source(None,j,'s07:2')
    assert j.state['items']['s07:2#0']['status']=='committed'
    assert j.state['items']['s07:2#1']['status']=='pending'
    assert j.state['groups']['s07:2']['status']=='pending'
    assert j.state['groups']['s07:2']['extraction_attempts'][1]['stage']=='repair_failed'
