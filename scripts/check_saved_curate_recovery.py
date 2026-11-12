"""Recover pending archived batches in an isolated copy of a stopped run.

No dialogue is ingested again. The original run and its failed probe results stay intact.
This verifies maintenance recovery, not a replacement benchmark result.
"""
import asyncio
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nanobot import Nanobot
from harness import runtime
from harness.curate_mem import CurateMem
from harness.systems import RunContext, snapshot_memory


async def main():
    user_path, source, output = map(Path, sys.argv[1:4])
    user = json.loads(user_path.read_text(encoding="utf-8"))
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    for name in ("USER.md", "memory/MEMORY.md", "memory/fact_index.json", "memory/fact_index.pending.json",
                 "memory/history.jsonl", "memory/.dream_cursor",
                 "memory/candidate_archive.jsonl", "memory/curate_mem_updates.jsonl"):
        path = source / "workspace" / name
        if path.exists():
            target = workspace / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_clock()
    runtime.install_ledger(output / "ledger.jsonl")
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    ctx = RunContext(bot=bot, workspace=workspace, user=user)
    system = CurateMem()
    await system.setup(ctx)
    state = system.memory.index.load()
    store = bot._loop.context.memory
    history = store.read_unprocessed_history(since_cursor=state["cursor"])
    if not history:
        raise ValueError("No pending archived batches to recover")
    latest = max(state["rendered_at"], max(h["timestamp"][:10] for h in history))
    runtime.set_clock(latest)
    before = state["cursor"]

    async def no_new_archive(key):
        return None

    bot.runtime.compact_session = no_new_archive
    report = await system.after_session(ctx, user["sessions"][-1])
    after = system.memory.index.load()["cursor"]
    report.update(before_cursor=before, after_cursor=after, archived_cursor=history[-1]["cursor"],
                  memory=snapshot_memory(workspace), tokens=runtime.summarize_ledger(),
                  note="Isolated recovery only; does not replace original benchmark results")
    (output / "recovery.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "memory"}, ensure_ascii=True))
    if after != history[-1]["cursor"]:
        raise SystemExit("Recovery did not consume all archived batches")


if __name__ == "__main__":
    asyncio.run(main())
