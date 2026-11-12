from types import SimpleNamespace

import pytest

from harness.curate_mem import CurateMem, sync_cursor, incoming_fact, related_entries, destination, complement_fact
from harness.systems import make_system
from harness.curate_mem import publish_with_repair
from harness.curate_mem import complement_requires_scope
from harness.indexed_memory import IndexedMemory
from test_fact_index import fact


def test_registered_system_and_cursor_recovery():
    assert make_system("curate_mem").name == "curate_mem"
    state = {"cursor": 1}
    store = SimpleNamespace(get_last_dream_cursor=lambda: state["cursor"],
                            set_last_dream_cursor=lambda c: state.update(cursor=c))
    sync_cursor(2, store)
    assert state["cursor"] == 2
    with pytest.raises(ValueError, match="ahead"):
        sync_cursor(1, store)


def test_candidate_conversion_and_subject_retrieval():
    candidate = dict(subject="user", attribute="diet", value="fish allowed", conditions=["no other meat"],
                     source_turn=0, evidence="I eat fish now", valid_from=None, valid_until=None)
    record = dict(session_key="s01", history_cursor=1)
    incoming = incoming_fact(candidate, record, 0)
    assert incoming["sources"][0]["evidence"] == candidate["evidence"]
    assert incoming["id"] == incoming_fact(candidate, record, 0)["id"]
    sister = dict(incoming, id="sister", subject="sister", value="vegan")
    assert [r["id"] for r in related_entries(incoming, [sister, incoming])] == [incoming["id"]]


def test_manager_relationship_is_indexed_under_owner_without_moving_preferences():
    candidate = dict(subject="Daniel Wong", attribute="relationship to user", value="user's manager",
                     conditions=[], source_turn=0, evidence="my manager Daniel Wong",
                     valid_from=None, valid_until=None)
    record = dict(session_key="s01", history_cursor=1)
    old = incoming_fact(candidate, record, 0)
    new = dict(subject="user", attribute="manager", value="Priya Nair")
    assert old["subject"] == "user" and old["attribute"] == "manager"
    assert "Daniel Wong" in old["value"]
    assert related_entries(new, [old])[0]["id"] == old["id"]
    preference = incoming_fact(dict(candidate, attribute="demo cadence", value="weekly demos"), record, 1)
    assert preference["subject"] == "Daniel Wong"


def test_dated_candidate_keeps_source_time_and_expires_independently(tmp_path):
    from harness.candidate_archive import candidate_instruction, split_archive
    import json
    from harness.facts import START, END

    source = [{"role": "user", "content": "My sister is visiting this weekend",
               "timestamp": "2026-09-22 20:07"}]
    assert source[0]["timestamp"] in candidate_instruction(source)
    candidate = dict(subject="sister", attribute="visit", value="visiting this weekend",
                     conditions=[], source_turn=0, evidence=source[0]["content"],
                     valid_from="2026-09-26", valid_until="2026-09-27")
    _, candidates = split_archive("Visit\n" + START + json.dumps([candidate]) + END, source)
    entry = incoming_fact(candidates[0], dict(session_key="s05", history_cursor=5,
                                             source_messages=source), 0)
    assert entry["sources"][0]["timestamp"] == source[0]["timestamp"]
    memory = IndexedMemory(tmp_path)
    permanent = fact(id="preference", subject="sister", value="vegan")
    memory.index.commit([entry, permanent], "2026-09-27", 5)
    memory.before_prompt("2026-09-28")
    state = memory.index.load()
    assert entry["id"] not in state["locations"]
    assert "preference" in state["locations"]
    assert state["entries"][0]["sources"] == entry["sources"]


def test_project_routing_does_not_move_personal_preferences():
    assert destination(dict(subject="user", attribute="project deadline")) == "memory/MEMORY.md"
    assert destination(dict(subject="user", attribute="meal preference")) == "USER.md"
    assert destination(dict(subject="user", attribute="TramTrack beta deadline")) == "memory/MEMORY.md"
    assert destination(dict(subject="user", attribute="project_deadline")) == "memory/MEMORY.md"


def test_complement_cannot_flatten_default_and_exception_scopes():
    default = fact(attribute="language", value="Python", conditions=[])
    exception = fact("plots", attribute="language", value="R with ggplot2", conditions=["statistical plots"])
    assert complement_requires_scope(exception, [default])
    assert complement_requires_scope(dict(default, valid_until="2026-12-01"), [default])
    assert complement_requires_scope(dict(default, attribute="answer style"), [default])
    assert not complement_requires_scope(dict(default, value="Python for scripts"), [default])


def test_employer_retrieves_occupation_without_shared_value_words():
    old = dict(id="old-job", subject="user", attribute="occupation", value="data analyst at Northwind Analytics")
    new = dict(subject="user", attribute="employer", value="Harbour Robotics")
    assert related_entries(new, [old])[0]["id"] == "old-job"


def test_snake_case_attributes_retrieve_existing_location():
    old = dict(id="home", subject="user", attribute="location", value="Sheung Wan", conditions=[])
    new = dict(subject="user", attribute="home_location", value="Tai Po", conditions=[])
    assert related_entries(new, [old])[0]["id"] == "home"


def test_correction_retrieves_constraints_in_other_attributes():
    old = dict(id="dinners", subject="user", attribute="meal planning need",
               value="simple weekday dinners", conditions=["vegetarian", "peanut-free"])
    new = dict(subject="user", attribute="dietary preference", value="fish now allowed",
               conditions=["previously vegetarian"])
    sister = dict(old, id="sister", subject="sister")
    assert [r["id"] for r in related_entries(new, [sister, old])] == ["dinners"]


@pytest.mark.asyncio
async def test_validator_receives_verified_source_quotes(tmp_path):
    import json
    from harness.revise_merge import validate_edit
    evidence = [dict(source_turn=0, evidence="The new team is great.", session_key="s05")]

    async def chat(**kwargs):
        assert '"source_evidence"' in kwargs["messages"][0]["content"]
        assert "The new team is great." in kwargs["messages"][0]["content"]
        content = kwargs["messages"][0]["content"]
        packet = json.loads(content[content.index('{"before":'):])
        from harness.runtime import sim_now
        assert packet["now"] == sim_now().date().isoformat()
        return SimpleNamespace(finish_reason="stop", content=json.dumps(dict(valid=True, reason="supported")))

    (tmp_path / "memory").mkdir()
    store = SimpleNamespace(get_last_dream_cursor=lambda: 0,
                            read_unprocessed_history=lambda **kwargs: [])
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        context=SimpleNamespace(memory=store), provider=SimpleNamespace(chat_with_retry=chat), model="test")))
    assert await validate_edit(ctx, {}, {}, 1, source_evidence=evidence) == (True, "supported")


def test_complement_retains_class_schedule_and_phone_condition():
    old = dict(value="Cantonese class Wednesday evening", conditions=["phone reading"],
               valid_from=None, valid_until=None)
    new = dict(value="Wednesday dinner must be quick", conditions=["15 minutes"],
               valid_from=None, valid_until=None)
    result = complement_fact(new, [old])
    assert "Cantonese class Wednesday evening" in result["value"]
    assert "Wednesday dinner must be quick" in result["value"]
    assert result["conditions"] == ["phone reading", "15 minutes"]
    with pytest.raises(ValueError, match="validity"):
        complement_fact(dict(new, valid_until="2026-11-11"), [old])


@pytest.mark.asyncio
async def test_recovery_keeps_history_and_records_valid_candidate_association(tmp_path):
    import json
    from harness.facts import START, END
    source = [{"role": "user", "content": "I live in Hong Kong"}]
    candidate = dict(subject="user", attribute="residence", value="Hong Kong", conditions=[],
                     source_turn=0, evidence="I live in Hong Kong", valid_from=None, valid_until=None)

    async def chat(**kwargs):
        prompt = kwargs["messages"][0]["content"]
        assert "Preserve the missing residence" in prompt
        assert "I live in Hong Kong" in prompt
        return SimpleNamespace(finish_reason="stop", content="Checkpoint\n" + START + json.dumps([candidate]) + END)

    (tmp_path / "memory").mkdir()
    history = tmp_path / "memory/history.jsonl"
    history.write_text("original checkpoint")
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=SimpleNamespace(chat_with_retry=chat), model="test")))
    record = dict(session_key="s01", history_cursor=1, persist=True, status="fallback", source_messages=source)
    result = await CurateMem().recover_candidates(ctx, record, "Preserve the missing residence")
    assert result["status"] == "parsed" and result["recovered"]
    assert result["candidates"] == [candidate]
    assert history.read_text() == "original checkpoint"


@pytest.mark.asyncio
async def test_recovery_failure_does_not_create_parsed_audit(tmp_path):
    async def chat(**kwargs):
        return SimpleNamespace(finish_reason="length", content="incomplete")
    (tmp_path / "memory").mkdir()
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=SimpleNamespace(chat_with_retry=chat), model="test")))
    record = dict(history_cursor=1, source_messages=[{"role": "user", "content": "fact"}])
    assert await CurateMem().recover_candidates(ctx, record) is None
    assert not (tmp_path / "memory/candidate_archive.jsonl").exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("second_valid", [True, False])
async def test_semantic_retry_rebuilds_from_committed_state_with_feedback(tmp_path, second_valid):
    memory = IndexedMemory(tmp_path)
    memory.index.commit([fact()], "2026-11-11", 1)
    calls = []

    async def build(entries, feedback):
        assert entries == [fact()]  # rejected replacement must not contaminate retry
        calls.append(feedback)
        return [fact(value="bad replacement" if not feedback else "repaired replacement")]

    async def dream(files):
        for name, text in files.items():
            memory.index._replace_text(name, text)
        return True

    async def judge(before, after):
        return second_valid and len(calls) == 2, "Preserve the old phone-reading condition"

    accepted = await publish_with_repair(memory, "2026-11-11", 2, build, dream, judge)
    assert accepted == second_valid
    assert calls == ["", "Preserve the old phone-reading condition"]
    assert memory.index.load()["cursor"] == (2 if second_valid else 1)


@pytest.mark.asyncio
async def test_later_session_reuses_persisted_failure_without_consuming_cursor(tmp_path):
    ctx = SimpleNamespace(workspace=tmp_path)
    (tmp_path / "memory").mkdir()
    system = CurateMem()
    system.log(ctx, dict(cursor=2, publication_attempt=2, failure="Preserve deadline summary preference"))
    system.log(ctx, dict(cursor=3, publication_attempt=1, failure="Other cursor"))
    memory = IndexedMemory(tmp_path)
    memory.index.commit([fact()], "2026-11-11", 1)
    seen = []

    async def build(entries, feedback):
        seen.append(feedback)
        return entries

    async def dream(files):
        for name, text in files.items():
            memory.index._replace_text(name, text)
        return True

    async def judge(before, after):
        return True, "supported"

    assert await publish_with_repair(memory, "2026-11-11", 2, build, dream, judge,
                                     initial_feedback=system.previous_failure(ctx, 2))
    assert seen == ["Preserve deadline summary preference"]
    assert memory.index.load()["cursor"] == 2


@pytest.mark.asyncio
async def test_schedule_update_preserves_independent_packing_fact(tmp_path, monkeypatch):
    import json
    (tmp_path / "memory").mkdir()
    old = [fact("schedule", attribute="running schedule", value="Tuesday and Saturday"),
           fact("packing", attribute="short trip packing need", value="running shoes and clothes",
                conditions=["trip includes Tuesday or Saturday"]),
           fact("other", attribute="diet", value="vegetarian")]
    candidate = dict(subject="user", attribute="running schedule", value="Monday and Wednesday",
                     conditions=[], valid_from=None, valid_until=None,
                     source_turn=0, evidence="My runs are Monday and Wednesday now")
    seen = []

    async def plan(loop, packet, instruction):
        return [dict(candidate_id=packet[0]["candidate_id"], relation="supersede",
                     targets=["schedule", "packing"], instruction="Correct run days, retain packing need")], [], None

    async def chat(**kwargs):
        data = json.loads(kwargs["messages"][0]["content"].split("DATA:\n", 1)[1])
        base = data["base"]
        seen.append(base["attribute"])
        if base["id"] == "packing":
            assert {entry["id"] for entry in data["old"]} == {"schedule", "packing"}
        value = base["value"] if base["id"] == "packing" else "Monday and Wednesday"
        fields = dict(value=value, conditions=["trip includes Monday or Wednesday"] if base["id"] == "packing" else [],
                      valid_from=None, valid_until=None)
        return SimpleNamespace(finish_reason="stop", content=json.dumps(fields))

    monkeypatch.setattr("harness.curate_mem.request_plan", plan)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=SimpleNamespace(chat_with_retry=chat), model="test")))
    updated = await CurateMem().update(ctx, old, candidate, dict(session_key="s02", history_cursor=2), 0)
    packing = next(e for e in updated if e["id"] == "packing")
    assert packing["value"] == "running shoes and clothes"
    assert packing["attribute"] == "short trip packing need"
    assert packing["conditions"] == ["trip includes Monday or Wednesday"]
    assert len(packing["sources"]) == 2
    assert old[1]["conditions"] == ["trip includes Tuesday or Saturday"]
    assert next(e for e in updated if e["id"] == "other") == old[2]
    assert seen == ["short trip packing need", "running schedule"]

def test_employment_retrieval_group_does_not_allow_flat_complement():
    from harness.curate_mem import complement_requires_scope
    role = dict(attribute='occupation', value='analyst at OldCo', conditions=[], valid_from=None, valid_until=None)
    employer = dict(attribute='employer', value='NewCo', conditions=[], valid_from=None, valid_until=None)
    assert complement_requires_scope(employer, [role])
    assert not complement_requires_scope(employer, [dict(employer, value='NewCo division')])

@pytest.mark.asyncio
async def test_alias_correction_checks_incoming_as_well_as_old_target(tmp_path, monkeypatch):
    (tmp_path / 'memory').mkdir()
    old = fact('old', attribute='occupation', value='analyst at OldCo')
    candidate = dict(subject='user', attribute='employer', value='analyst at NewCo',
                     conditions=[], valid_from=None, valid_until=None,
                     source_turn=0, evidence='I started at NewCo')
    async def plan(loop, packet, instruction):
        return [dict(candidate_id=packet[0]['candidate_id'], relation='supersede',
                     targets=['old'], instruction='Correct employer only')], [], None
    seen = []
    async def rewrite(ctx, incoming, targets, decision, record, feedback, base=None):
        seen.append(base['id'] if base else 'incoming')
        return dict(base or incoming, value='last-stated analyst at OldCo' if base else 'NewCo')
    monkeypatch.setattr('harness.curate_mem.request_plan', plan)
    system = CurateMem()
    monkeypatch.setattr(system, 'rewrite', rewrite)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=None))
    updated = await system.update(ctx, [old], candidate, dict(session_key='s02', history_cursor=2), 0)
    assert seen == ['old', 'incoming']
    assert {e['value'] for e in updated} == {'last-stated analyst at OldCo', 'NewCo'}

def test_related_condition_dependencies_survive_top_five_limit():
    incoming = dict(subject='user', attribute='running schedule', value='Friday mornings', conditions=[])
    direct = [fact(str(i), attribute='running schedule', value='Friday mornings') for i in range(6)]
    dependent = fact('dependent', attribute='email timing', value='after exercise', conditions=['running mornings'])
    other_person = dict(dependent, id='other', subject='sister')
    ids = {r['id'] for r in related_entries(incoming, [*direct, dependent, other_person])}
    assert 'dependent' in ids
    assert 'other' not in ids


@pytest.mark.asyncio
async def test_format_failure_keeps_original_semantic_repair_requirement(tmp_path):
    memory = IndexedMemory(tmp_path)
    memory.initialize_existing("2026-11-11")
    seen = []
    async def build(entries, feedback):
        seen.append(feedback)
        if len(seen) == 1:
            raise ValueError("invalid model repair JSON")
        assert "preserve phone-reading condition" in feedback
        assert "invalid model repair JSON" in feedback
        return entries
    async def dream(files):
        for name, text in files.items():
            memory.index._replace_text(name, text)
        return True
    async def judge(before, after):
        return True, "supported"
    assert await publish_with_repair(memory, "2026-11-11", 1, build, dream, judge,
                                     initial_feedback="preserve phone-reading condition")
    assert len(seen) == 2

@pytest.mark.asyncio
async def test_scope_applies_qualification_without_replacing_default(tmp_path, monkeypatch):
    (tmp_path / 'memory').mkdir()
    old = fact('lesson', attribute='lesson schedule', value='Saturday afternoons')
    candidate = dict(subject='user', attribute='lesson pause', value='paused',
                     conditions=[], valid_from=None, valid_until='2026-12-10',
                     source_turn=0, evidence='Lessons paused until December 10')
    async def plan(loop, packet, instruction):
        return [dict(candidate_id=packet[0]['candidate_id'], relation='scope',
                     targets=['lesson'], instruction='Qualify default during pause; keep both')], [], None
    async def rewrite(ctx, incoming, targets, decision, record, feedback, base=None):
        assert base['id'] == 'lesson'
        return dict(base, conditions=['when lessons are active; paused through 2026-12-10'])
    monkeypatch.setattr('harness.curate_mem.request_plan', plan)
    system = CurateMem()
    monkeypatch.setattr(system, 'rewrite', rewrite)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=None))
    result = await system.update(ctx, [old], candidate, dict(session_key='s02', history_cursor=2), 0)
    default = next(e for e in result if e['id'] == 'lesson')
    assert default['value'] == 'Saturday afternoons'
    assert 'paused through' in default['conditions'][0]
    assert default['valid_until'] is None
    assert any(e['value'] == 'paused' and e['valid_until'] == '2026-12-10' for e in result)
    assert old['conditions'] == []

@pytest.mark.asyncio
async def test_independent_complement_keeps_old_conditions_without_rewrite(tmp_path, monkeypatch):
    (tmp_path / 'memory').mkdir()
    old = fact('manager', attribute='manager', value='Grace Lin', conditions=['right contact for escalations'])
    candidate = dict(subject='user', attribute='meeting preference', value='short agendas',
                     conditions=['team meetings'], source_turn=0, evidence='Keep team agendas short',
                     valid_from=None, valid_until=None)
    async def plan(loop, packet, instruction):
        return [dict(candidate_id=packet[0]['candidate_id'], relation='complement',
                     targets=['manager'], instruction='Keep separate independent facts')], [], None
    async def no_rewrite(*args, **kwargs):
        raise AssertionError('Independent complement must not rewrite the manager')
    monkeypatch.setattr('harness.curate_mem.request_plan', plan)
    system = CurateMem()
    monkeypatch.setattr(system, 'rewrite', no_rewrite)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=None))
    result = await system.update(ctx, [old], candidate, dict(session_key='s02', history_cursor=2), 0)
    assert result[0] == old
    assert len(result) == 2
