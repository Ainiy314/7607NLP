import json
from types import SimpleNamespace

import pytest

from harness.revise_merge import validate_edit
from harness import runtime


@pytest.mark.asyncio
@pytest.mark.parametrize("decision", [True, False, "incomplete"])
async def test_rejected_edit_uses_bounded_independent_adjudication(tmp_path, monkeypatch, decision):
    monkeypatch.setenv("CURATE_GUARD_ADJUDICATOR", "judge-model")
    monkeypatch.setattr(runtime, "_FATAL_PROVIDER_ERROR", None)
    (tmp_path / "memory").mkdir()
    requests = []
    async def chat(**kwargs):
        requests.append(kwargs)
        if len(requests) == 1:
            return SimpleNamespace(finish_reason="stop", content=json.dumps(dict(valid=False, reason="first rejection")))
        arguments = dict(after_checks=[], before_changes=[],
                         missing_durable=[] if decision is True else ["independent missing requirement"])
        return SimpleNamespace(finish_reason="stop", content=None, tool_calls=[] if decision == "incomplete" else [
            SimpleNamespace(name="adjudicate_memory_edit", arguments=arguments)])
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(model="primary-model",
        provider=SimpleNamespace(chat_with_retry=chat), context=SimpleNamespace(memory=SimpleNamespace(
            get_last_dream_cursor=lambda: 0, read_unprocessed_history=lambda **kw: [])))))
    accepted, _ = await validate_edit(ctx, {}, {}, 1)
    assert accepted is (decision is True)
    assert len(requests) == 2
    assert requests[1]["model"] == "judge-model"
    assert requests[1]["reasoning_effort"] == "none"
    # The independent reviewer sees original evidence, not a leading first verdict.
    assert requests[1]["messages"][0] == requests[0]["messages"][0]
    assert "first rejection" not in " ".join(m["content"] for m in requests[1]["messages"])
    log = json.loads((tmp_path / "memory/revise_merge_validation.jsonl").read_text())
    assert log["primary_valid"] is False
    assert log["valid"] is accepted


@pytest.mark.asyncio
@pytest.mark.parametrize("first_status", ["valid", "payment"])
async def test_adjudication_does_not_add_calls_after_acceptance_or_payment_failure(tmp_path, monkeypatch, first_status):
    monkeypatch.setenv("CURATE_GUARD_ADJUDICATOR", "judge-model")
    monkeypatch.setattr(runtime, "_FATAL_PROVIDER_ERROR", None)
    (tmp_path / "memory").mkdir()
    requests = []
    async def chat(**kwargs):
        requests.append(kwargs)
        if first_status == "payment":
            runtime._FATAL_PROVIDER_ERROR = "HTTP 402"
            return SimpleNamespace(finish_reason="error", content="payment required")
        return SimpleNamespace(finish_reason="stop", content=json.dumps(dict(valid=True, reason="supported")))
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(model="primary-model",
        provider=SimpleNamespace(chat_with_retry=chat), context=SimpleNamespace(memory=SimpleNamespace(
            get_last_dream_cursor=lambda: 0, read_unprocessed_history=lambda **kw: [])))))
    if first_status == "payment":
        with pytest.raises(RuntimeError, match="402"):
            await validate_edit(ctx, {}, {}, 1)
    else:
        assert (await validate_edit(ctx, {}, {}, 1))[0] is True
    assert len(requests) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("coverage", ["complete", "omit", "duplicate", "unknown", "string_bool"])
async def test_adjudicator_requires_exact_inventory_coverage(tmp_path, monkeypatch, coverage):
    monkeypatch.setenv("CURATE_GUARD_ADJUDICATOR", "judge-model")
    monkeypatch.setattr(runtime, "_FATAL_PROVIDER_ERROR", None)
    (tmp_path / "memory").mkdir()
    count = 0
    async def chat(**kwargs):
        nonlocal count
        count += 1
        if count == 1:
            return SimpleNamespace(finish_reason="stop", content='{"valid":false,"reason":"primary rejection"}')
        inventory = json.loads(kwargs["messages"][1]["content"].split("INVENTORY:\n")[1])
        assert inventory["changed_or_removed_before"] == []
        rows = [dict(id=f"a{i}", valid=True, reason="supported") for i in range(2)]
        if coverage == "omit":
            rows.pop()
        elif coverage == "duplicate":
            rows[1]["id"] = "a0"
        elif coverage == "unknown":
            rows[1]["id"] = "unknown"
        elif coverage == "string_bool":
            rows[1]["valid"] = "true"
        return SimpleNamespace(finish_reason="stop", content=None, tool_calls=[SimpleNamespace(
            name="adjudicate_memory_edit", arguments=dict(after_checks=rows, before_changes=[], missing_durable=[]))])
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(model="primary",
        provider=SimpleNamespace(chat_with_retry=chat), context=SimpleNamespace(memory=SimpleNamespace(
            get_last_dream_cursor=lambda: 0, read_unprocessed_history=lambda **kw: [])))))
    accepted, _ = await validate_edit(ctx, {"USER.md": "- A"}, {"memory/MEMORY.md": "- A\n- B"}, 1)
    assert accepted is (coverage == "complete")
