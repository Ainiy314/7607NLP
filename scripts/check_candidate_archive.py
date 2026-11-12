"""One development session through the augmented real Consolidator; no Dream/probes."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nanobot import Nanobot
from harness import runtime
from harness.candidate_archive import attach_candidate_archive


async def main():
    user = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    output = Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=False)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_clock()
    runtime.install_ledger()
    workspace = output / "workspace"
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    session = user["sessions"][0]
    runtime.set_clock(session["date"])
    attach_candidate_archive(SimpleNamespace(bot=bot, workspace=workspace))
    key = "cli:candidate-smoke"
    await bot.sessions.ingest(key, session["dialogue"])
    with runtime.stage("compact", session["session_id"]):
        await bot.runtime.compact_session(key)
    (output / "ledger.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in runtime.LEDGER), encoding="utf-8")
    audit_path = workspace / "memory/candidate_archive.jsonl"
    if not audit_path.exists():
        raise RuntimeError("candidate archive hook not invoked")
    records = [json.loads(s) for s in audit_path.read_text(encoding="utf-8").splitlines()]
    print([(r["status"], len(r["candidates"]), r.get("error")) for r in records])
    history = (workspace / "memory/history.jsonl").read_text(encoding="utf-8")
    assert "<memory_candidates>" not in history
    if any(r["status"] != "parsed" for r in records):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
