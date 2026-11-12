import json

import pytest

from harness.fact_index import FactIndex, FILES, render, atomic_json


def fact(id="home", **changes):
    result = dict(id=id, subject="user", attribute="residence", value="Hong Kong", conditions=[],
                  valid_from=None, valid_until=None, file="USER.md",
                  sources=[dict(session_key="s01", source_turn=0, evidence="I live in Hong Kong")])
    result.update(changes)
    return result


def test_expiry_is_inclusive_and_preserves_permanent_fact(tmp_path):
    index = FactIndex(tmp_path)
    entries = [fact(), fact("trip", attribute="trip", value="Shanghai", valid_until="2026-11-11")]
    index.commit(entries, "2026-11-11", 1)
    assert "Shanghai" in (tmp_path / "USER.md").read_text()
    state = index.refresh("2026-11-12")
    assert "Shanghai" not in (tmp_path / "USER.md").read_text()
    assert "Hong Kong" in (tmp_path / "USER.md").read_text()
    assert len(state["entries"]) == 2  # provenance retained outside active context
    assert state["cursor"] == 1
    assert "trip" not in state["locations"]


def test_future_fact_is_explicitly_upcoming_and_conditions_retained():
    files, locations = render([fact(conditions=["no other meat"]),
                              fact("future", valid_from="2026-12-01")], "2026-11-11")
    assert "no other meat" in files["USER.md"]
    assert "future" in locations
    assert "upcoming (not yet in effect)" in files["USER.md"]


def test_mismatch_rejected_before_refresh(tmp_path):
    index = FactIndex(tmp_path)
    index.commit([fact()], "2026-11-11", 1)
    (tmp_path / "USER.md").write_text("External change")
    with pytest.raises(ValueError, match="mismatch"):
        index.refresh("2026-11-12")
    assert (tmp_path / "USER.md").read_text() == "External change"


def test_failed_publication_restores_files_index_and_cursor(tmp_path, monkeypatch):
    index = FactIndex(tmp_path)
    index.commit([fact()], "2026-11-11", 1)
    before = index.load()
    replace = index._replace_text
    calls = 0

    def fail_second(name, text):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise OSError("injected disk failure")
        replace(name, text)

    monkeypatch.setattr(index, "_replace_text", fail_second)
    with pytest.raises(OSError, match="disk failure"):
        index.commit([fact(value="Shanghai")], "2026-11-12", 2)
    assert index.load() == before
    assert not index.journal.exists()


def test_reopen_recovers_interrupted_transaction(tmp_path):
    index = FactIndex(tmp_path)
    index.commit([fact()], "2026-11-11", 1)
    before = index.load()
    undo = {name: (tmp_path / name).read_text() for name in (*FILES, "memory/fact_index.json")}
    atomic_json(index.journal, undo)
    (tmp_path / "USER.md").write_text("half-written new memory")
    assert FactIndex(tmp_path).load() == before


def test_existing_memory_and_invalid_records_are_not_overwritten(tmp_path):
    (tmp_path / "USER.md").write_text("Existing fact")
    with pytest.raises(ValueError, match="indexed"):
        FactIndex(tmp_path).commit([], "2026-11-11", 0)
    with pytest.raises(ValueError, match="destination"):
        render([fact(file="../USER.md")], "2026-11-11")
    with pytest.raises(ValueError, match="duplicate"):
        render([fact(), fact()], "2026-11-11")


def test_refresh_rejects_backwards_clock(tmp_path):
    index = FactIndex(tmp_path)
    index.commit([fact()], "2026-11-11", 1)
    with pytest.raises(ValueError, match="backwards"):
        index.refresh("2026-11-10")
