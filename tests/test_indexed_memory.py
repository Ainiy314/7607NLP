import pytest

from harness.fact_updates import apply_update
from harness.indexed_memory import IndexedMemory
from test_fact_index import fact


def test_existing_memory_import_preserves_text_and_file_provenance(tmp_path):
    (tmp_path / "USER.md").write_text("# Profile\nWorks as an analyst\n", encoding="utf-8")
    memory = IndexedMemory(tmp_path)
    state = memory.initialize_existing("2026-11-11", 4)
    assert state["cursor"] == 4
    assert [e["value"] for e in state["entries"]] == ["# Profile", "Works as an analyst"]
    assert all(e["sources"][0]["provenance"] == "legacy_file" for e in state["entries"])
    assert all(e["subject"] == "legacy memory (unverified attribution)" for e in state["entries"])
    assert memory.initialize_existing("2026-11-12", 8) == state
    assert "Works as an analyst" in (tmp_path / "USER.md").read_text()


def test_explicit_legacy_fields_remain_retrievable_for_correction(tmp_path):
    from harness.curate_mem import related_entries
    text = "- user / employer: Northwind Analytics\n"
    (tmp_path / "USER.md").write_text(text, encoding="utf-8")
    state = IndexedMemory(tmp_path).initialize_existing("2026-11-11")
    entry = state["entries"][0]
    assert entry["subject"] == "user" and entry["attribute"] == "employer"
    assert entry["sources"][0]["evidence"] == text.strip()
    assert entry["sources"][0]["provenance"] == "legacy_file"
    assert related_entries(dict(subject="user", attribute="employer", value="Harbour Robotics"),
                           state["entries"])[0]["id"] == entry["id"]


def test_canonical_legacy_import_retains_bounds_and_conditions(tmp_path):
    from harness.fact_index import render
    files, _ = render([fact("visit", value="sister visiting", conditions=["weekend"],
                             valid_from="2026-11-14", valid_until="2026-11-15")], "2026-11-11")
    for name, text in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    memory = IndexedMemory(tmp_path)
    state = memory.initialize_existing("2026-11-11")
    entry = next(e for e in state["entries"] if e["attribute"] == "residence")
    assert entry["value"] == "sister visiting"
    assert entry["conditions"] == ["weekend"]
    assert entry["valid_until"] == "2026-11-15"
    memory.before_prompt("2026-11-16")
    assert "sister visiting" not in (tmp_path / "USER.md").read_text()


def test_upcoming_event_can_be_planned_then_expires(tmp_path):
    memory = IndexedMemory(tmp_path)
    memory.index.commit([fact("visit", value="sister visits", valid_from="2026-11-14",
                              valid_until="2026-11-15")], "2026-11-11", 1)
    assert "upcoming" in (tmp_path / "USER.md").read_text()
    memory.before_prompt("2026-11-14")
    assert "upcoming" not in (tmp_path / "USER.md").read_text()
    assert "sister visits" in (tmp_path / "USER.md").read_text()
    memory.before_prompt("2026-11-16")
    assert "sister visits" not in (tmp_path / "USER.md").read_text()


@pytest.mark.asyncio
async def test_restart_recovers_partial_dream_then_resynchronizes_cursor(tmp_path):
    from harness.fact_index import atomic_json, FILES
    from harness.curate_mem import sync_cursor
    from types import SimpleNamespace

    memory = IndexedMemory(tmp_path)
    memory.index.commit([fact("visit", valid_until="2026-11-11")], "2026-11-11", 2)
    undo = {name: (tmp_path / name).read_text(encoding="utf-8")
            for name in (*FILES, "memory/fact_index.json")}
    atomic_json(memory.index.journal, undo)
    memory.index._replace_text("USER.md", "interrupted Dream output")
    reopened = IndexedMemory(tmp_path)
    cursor = {"value": 1}
    store = SimpleNamespace(get_last_dream_cursor=lambda: cursor["value"],
                            set_last_dream_cursor=lambda c: cursor.update(value=c))
    sync_cursor(reopened.index.load()["cursor"], store)
    assert cursor["value"] == 2

    async def answer():
        assert "Hong Kong" not in (tmp_path / "USER.md").read_text()
        assert "interrupted" not in (tmp_path / "USER.md").read_text()
        return "expired"

    assert await reopened.answer("2026-11-12", answer) == "expired"
    assert reopened.index.load()["cursor"] == 2


def test_update_keeps_subject_and_unrelated_facts():
    old = [fact(), fact("diet", attribute="diet", value="no meat")]
    new = fact("new", value="Kowloon")
    updated = apply_update(old, new, "supersede", ["home"], replacement=new)
    assert {e["id"] for e in updated} == {"new", "diet"}
    assert len(apply_update(old, new, "scope", ["home"])) == 3
    assert len(apply_update(old, new, "duplicate", ["home"])) == 2
    with pytest.raises(ValueError, match="cross-subject"):
        apply_update(old, fact("sister", subject="sister"), "supersede", ["home"], new)


@pytest.mark.parametrize("relation", ["complement", "refine", "supersede"])
def test_replacement_retains_provenance(relation):
    old = fact()
    new = fact("new", sources=[dict(session_key="s02", source_turn=2, evidence="I moved to Kowloon")])
    result = apply_update([old], new, relation, ["home"], new)
    assert len(result) == 1
    assert len(result[0]["sources"]) == 2
    with pytest.raises(ValueError, match="replacement"):
        apply_update([old], new, relation, ["home"])


@pytest.mark.asyncio
@pytest.mark.parametrize("valid", [True, False])
async def test_dream_semantic_guard_controls_index_and_cursor(tmp_path, valid):
    memory = IndexedMemory(tmp_path)
    memory.initialize_empty("2026-11-11")

    async def dream(files):
        for name, text in files.items():
            memory.index._replace_text(name, text)
        return True

    async def validate(before, after):
        return valid

    assert await memory.publish([fact()], "2026-11-11", 1, dream, validate) == valid
    assert memory.index.load()["cursor"] == int(valid)


@pytest.mark.asyncio
async def test_prompt_refresh_expires_without_new_conversation(tmp_path):
    memory = IndexedMemory(tmp_path)
    memory.index.commit([fact("trip", valid_until="2026-11-11")], "2026-11-11", 1)

    async def answer():
        assert "Hong Kong" not in (tmp_path / "USER.md").read_text()
        return "answer"

    assert await memory.answer("2026-11-12", answer) == "answer"
    assert memory.index.load()["cursor"] == 1


@pytest.mark.asyncio
async def test_publication_drift_is_auditable_and_rolls_back(tmp_path):
    memory = IndexedMemory(tmp_path)
    memory.initialize_empty("2026-11-11")

    async def dream(files):
        memory.index._replace_text("USER.md", "incorrect output")
        return True

    async def validate(before, after):
        raise AssertionError("drift must be rejected before semantic validation")

    assert not await memory.publish([fact()], "2026-11-11", 1, dream, validate)
    assert memory.last_publication["completed"]
    assert memory.last_publication["differing_files"] == ["USER.md"]
    assert memory.last_publication["actual"]["USER.md"] == "incorrect output"
    assert "Hong Kong" in memory.last_publication["expected"]["USER.md"]
    assert memory.index.load()["cursor"] == 0
    assert "incorrect output" not in (tmp_path / "USER.md").read_text()


@pytest.mark.asyncio
async def test_dream_exception_restores_index_files_and_cursor(tmp_path):
    memory = IndexedMemory(tmp_path)
    memory.initialize_empty("2026-11-11")

    async def dream(files):
        memory.index._replace_text("USER.md", "partial edit")
        raise RuntimeError("interrupted")

    async def validate(before, after):
        raise AssertionError("must not be called")

    with pytest.raises(RuntimeError, match="interrupted"):
        await memory.publish([fact()], "2026-11-11", 1, dream, validate)
    assert memory.index.load()["cursor"] == 0
