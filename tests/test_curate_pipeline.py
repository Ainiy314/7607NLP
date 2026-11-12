"""Exercise actual CurateMem orchestration with bounded provider/Dream substitutes."""
import json
from types import SimpleNamespace

import pytest
from nanobot.agent.memory import MemoryStore

from harness import runtime
from harness.curate_mem import CurateMem
from harness.indexed_memory import IndexedMemory


@pytest.mark.asyncio
@pytest.mark.parametrize("no_selection", [False, True])
async def test_full_user_evidence_reaches_guard_and_commit_advances_both_cursors(tmp_path, monkeypatch, no_selection):
    runtime.set_clock("2026-11-11")
    from harness.ablations import CurateMemNoSelection
    system = CurateMemNoSelection() if no_selection else CurateMem()
    system.memory = IndexedMemory(tmp_path)
    system.memory.initialize_existing("2026-11-11")
    from test_fact_index import fact
    existing = fact("home")
    existing["sources"][0]["timestamp"] = "2026-11-01 10:00"
    system.memory.index.commit([existing], "2026-11-11", 0)
    store = MemoryStore(tmp_path)
    store.append_history("User prefers concise replies", session_key="s01")
    source = [dict(role="user", content="Keep it concise", timestamp="2026-11-11 10:00"),
              dict(role="assistant", content="Use three beats", timestamp="2026-11-11 10:01"),
              dict(role="user", content="I want every step when I ask for a derivation", timestamp="2026-11-11 10:02")]
    candidate = dict(subject="user", attribute="style", value="concise replies", conditions=[],
                     source_turn=0, evidence="Keep it concise", valid_from=None, valid_until=None)
    record = dict(session_key="s01", persist=True, history_cursor=1, status="parsed",
                  candidates=[candidate], source_messages=source)
    (tmp_path / "memory/candidate_archive.jsonl").write_text(json.dumps(record), encoding="utf-8")
    observed = []

    async def chat(**kwargs):
        content = kwargs["messages"][0]["content"]
        if runtime.STAGE.get() == "curate_relation":
            packet = json.loads(content.split("DATA:\n", 1)[1])
            value = [dict(candidate_id=packet[0]["candidate_id"], relation="unrelated", targets=[], instruction="Store")]
        else:
            assert runtime.STAGE.get() == "revise_validate"
            data = json.loads(content[content.index('{"before":'):])
            observed.extend(data["source_evidence"])
            assert data["prior_evidence"][0]["sources"] == existing["sources"]
            value = dict(valid=True, reason="supported")
        return SimpleNamespace(content=json.dumps(value), finish_reason="stop")

    async def dream(prompt, **kwargs):
        for name, text in json.loads(prompt.split("FILES:\n", 1)[1]).items():
            system.memory.index._replace_text(name, text)
        return SimpleNamespace(metadata={"_stop_reason": "completed"})

    async def compact(key):
        return None

    monkeypatch.setattr("harness.curate_mem.dream_tools", lambda ctx, store: None)
    loop = SimpleNamespace(context=SimpleNamespace(memory=store), provider=SimpleNamespace(chat_with_retry=chat),
                           model="test", process_direct=dream, dream_runtime=lambda: None)
    ctx = SimpleNamespace(workspace=tmp_path, bot=SimpleNamespace(_loop=loop,
                          runtime=SimpleNamespace(compact_session=compact)), session_key=lambda sid: sid)
    assert await system.after_session(ctx, {"session_id": "s01"}) == {"dream": ["completed"]}
    assert [s["evidence"] for s in observed] == [source[0]["content"], source[2]["content"]]
    assert all("timestamp" in s for s in observed)
    assert store.get_last_dream_cursor() == system.memory.index.load()["cursor"] == 1
