import pytest

from scripts.audit_curate_semantics import normalize_assessments
from scripts.audit_curate_semantics import verify_assessment_sources


def row(id, verdict="supported"):
    return dict(assertion_id=id, verdict=verdict, kind="scope", source_quote="source",
                session_id="s01", reason="explanation")


def test_audit_requires_complete_unique_assertion_coverage():
    checkpoint = dict(id="c1", memory={"USER.md": "# Facts\n\n- A\n- B\n"})
    for rows in ([row("a0")], [row("a0"), row("a0")], [row("a0"), row("other")]):
        with pytest.raises(ValueError, match="exactly once"):
            normalize_assessments(checkpoint, dict(assessments=rows))


def test_audit_keeps_errors_uncertainty_and_missing_facts():
    checkpoint = dict(id="c1", memory={"USER.md": "- A\n- B\n- C\n"})
    missing = dict(kind="missing_durable", memory_quote="", source_quote="missing")
    result = normalize_assessments(checkpoint, dict(
        assessments=[row("a0"), row("a1", "error"), row("a2", "uncertain")], missing_durable=[missing]))
    assert result["assessed_count"] == 3
    assert result["issues"][0] == missing
    assert result["issues"][1]["memory_quote"] == "- B"
    assert result["issues"][2]["uncertain"] is True


def test_source_verification_requires_ordered_user_evidence():
    packet = dict(sessions=[dict(session_id="s01", dialogue=[
        dict(role="user", content="I prefer short replies, except full email drafts."),
        dict(role="assistant", content="Use a table.")])])
    rows = [dict(row("a0"), source_quote="short replies...full email drafts"),
            dict(row("a1"), source_quote="Use a table."),
            dict(row("a2"), source_quote="full email drafts...short replies")]
    assert verify_assessment_sources(dict(assessments=rows), packet) == ["a1", "a2"]
    assert rows[0]["verified_source_quotes"] == [packet["sessions"][0]["dialogue"][0]["content"]]
