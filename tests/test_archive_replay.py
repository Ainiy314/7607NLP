import json

import pytest

from scripts.replay_curate_archive import load_archive
from scripts.replay_curate_archive import validate_archive_user


def write_source(tmp_path, history, records):
    memory = tmp_path / "workspace/memory"
    memory.mkdir(parents=True)
    for name, rows in [("history.jsonl", history), ("candidate_archive.jsonl", records)]:
        (memory / name).write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


def test_replay_uses_original_checkpoint_not_later_feedback_reextraction(tmp_path):
    history = [dict(cursor=1, session_key="s01", content="checkpoint")]
    original = dict(persist=True, history_cursor=1, session_key="s01", status="fallback")
    recovered = dict(original, recovered=True, status="parsed", candidates=["changed by old feedback"])
    write_source(tmp_path, history, [original, recovered])
    assert load_archive(tmp_path) == {"s01": [(history[0], original)]}


@pytest.mark.parametrize("history", [
    [dict(cursor=2, session_key="s01", content="gap")],
    [dict(cursor=1, session_key="different", content="mismatch")],
])
def test_replay_rejects_cursor_gaps_and_wrong_session(tmp_path, history):
    write_source(tmp_path, history, [dict(persist=True, history_cursor=1, session_key="s01")])
    with pytest.raises(ValueError):
        load_archive(tmp_path)


def test_replay_rejects_cached_user_evidence_from_a_different_input():
    user = dict(user_id="u", sessions=[dict(session_id="s01", dialogue=[dict(role="user", content="original")])])
    pairs = [(dict(), dict(source_messages=[dict(role="user", content="original")]))]
    validate_archive_user({"cli:u:s01": pairs}, user)
    pairs[0][1]["source_messages"][0]["content"] = "injected fact"
    with pytest.raises(ValueError, match="differs"):
        validate_archive_user({"cli:u:s01": pairs}, user)


def test_replay_revalidates_candidate_schema_and_user_quote(tmp_path):
    candidate = dict(subject="user", attribute="home", value="HK", conditions=[],
                     valid_from=None, valid_until=None, source_turn=0, evidence="not in transcript")
    record = dict(persist=True, history_cursor=1, session_key="s01", status="parsed",
                  candidates=[candidate], source_messages=[dict(role="user", content="original")])
    write_source(tmp_path, [dict(cursor=1, session_key="s01", content="checkpoint")], [record])
    with pytest.raises(ValueError, match="verbatim"):
        load_archive(tmp_path)
