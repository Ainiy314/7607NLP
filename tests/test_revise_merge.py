from types import SimpleNamespace

import pytest

from harness.revise_merge import retrieve, validate_plan
from harness.systems import run_dream, snapshot_memory, write_memory
from harness.revise_merge import MemoryEditTools
from harness.revise_merge import request_plan
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.agent.tools.filesystem import WriteFileTool


def test_alias_retrieval_separates_subjects():
    found = retrieve("User workplace changed", {
        "USER.md": "- Sister's employer: Other\n- Employer: Acme"})
    assert found[0]["id"] == "USER.md:2"


def test_plan_cannot_target_unretrieved_entry():
    candidates = [{"candidate_id": "1:0", "related": [{"id": "USER.md:1"}]}]
    with pytest.raises(ValueError, match="unknown target"):
        validate_plan([{"candidate_id": "1:0", "relation": "supersede",
                        "targets": ["USER.md:99"], "instruction": "replace"}], candidates)


@pytest.mark.asyncio
async def test_write_allowlist_blocks_soul_skills_and_traversal(tmp_path):
    source = ToolRegistry()
    source.register(WriteFileTool(workspace=tmp_path, allowed_dir=tmp_path))
    tools = MemoryEditTools(tmp_path, source)
    for path in ["SOUL.md", "skills/new/SKILL.md", "../USER.md", "memory/history.jsonl"]:
        result = await tools.execute("write_file", {"path": path, "content": "bad"})
        assert result.is_error
    assert not (tmp_path / "SOUL.md").exists()
    assert not tools.has("apply_patch")
    result = await tools.execute("write_file", {"path": "USER.md", "content": "- User fact"})
    assert not getattr(result, "is_error", False)
    assert (tmp_path / "USER.md").read_text() == "- User fact"


@pytest.mark.asyncio
@pytest.mark.parametrize("finish,raw", [("stop", "invalid JSON"), ("length", "[")])
async def test_plan_repairs_invalid_or_truncated_output_once(finish, raw):
    candidates = [{"candidate_id": "1:0", "related": []}]
    good = '[{"candidate_id":"1:0","relation":"unrelated","targets":[],"instruction":"Add fact"}]'
    calls = []

    async def chat(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(finish_reason=finish if len(calls) == 1 else "stop",
                               content=raw if len(calls) == 1 else good)

    loop = SimpleNamespace(provider=SimpleNamespace(chat_with_retry=chat), model="test")
    plan, attempts, error = await request_plan(loop, candidates, "Classify")
    assert error is None and plan[0]["relation"] == "unrelated"
    assert len(attempts) == len(calls) == 2
    assert attempts[0]["raw"] == raw
    assert calls[0]["reasoning_effort"] == "low"


@pytest.mark.asyncio
async def test_plan_repair_is_bounded():
    async def chat(**kwargs):
        return SimpleNamespace(finish_reason="stop", content="invalid")
    loop = SimpleNamespace(provider=SimpleNamespace(chat_with_retry=chat), model="test")
    plan, attempts, error = await request_plan(loop, [], "Classify")
    assert plan is None and error and len(attempts) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("accept_second", [False, True])
async def test_rejected_edit_restores_memory_and_bounds_retry(tmp_path, accept_second):
    original = {"USER.md": "- Allergy: peanuts\n", "SOUL.md": "", "memory/MEMORY.md": ""}
    write_memory(tmp_path, original)
    state = {"cursor": 0, "attempts": 0, "compacted": False}

    def build():
        return ("Dream", 1) if state["cursor"] == 0 else None

    store = SimpleNamespace(
        build_dream_prompt=build, build_dream_tools=lambda: None,
        set_last_dream_cursor=lambda c: state.update(cursor=c),
        compact_history=lambda: state.update(compacted=True))

    async def process(*args, **kwargs):
        # Each retry must start from the valid pre-edit snapshot.
        assert snapshot_memory(tmp_path) == original
        state["attempts"] += 1
        write_memory(tmp_path, {"USER.md": "- No allergy\n"})
        return SimpleNamespace(metadata={"_stop_reason": "completed"})

    async def guard(*args):
        return accept_second and state["attempts"] == 2, "lost negation"

    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=SimpleNamespace(
        context=SimpleNamespace(memory=store), process_direct=process, dream_runtime=lambda: None)))
    await run_dream(ctx, validator=guard)
    assert state["attempts"] == 2
    assert state["cursor"] == int(accept_second)
    assert state["compacted"] == accept_second
    if not accept_second:
        assert snapshot_memory(tmp_path) == original
