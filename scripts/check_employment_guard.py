"""Paired semantic-guard check using saved development-run evidence."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nanobot import Nanobot
from harness import runtime
from harness.revise_merge import validate_edit


async def main():
    run, output = Path(sys.argv[1]), Path(sys.argv[2])
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    (workspace / "memory").mkdir(parents=True)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_ledger(output / "ledger.jsonl")
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    memory = run / "workspace/memory"
    updates = [json.loads(s) for s in (memory / "curate_mem_updates.jsonl").read_text(encoding="utf-8").splitlines()]
    after = next(r["publication"]["expected"] for r in updates
                 if r.get("publication") and "data analyst at Harbour Robotics" in r["publication"]["expected"]["USER.md"])
    after = dict(after, **{"USER.md": after["USER.md"].replace("data analyst at Harbour Robotics",
                 "Harbour Robotics; last stated role: data analyst at Northwind Analytics "
                 "(historical employer; current role not reconfirmed)")})
    before = json.loads((run / "memory_after_s04.json").read_text(encoding="utf-8"))
    history = [json.loads(s) for s in (memory / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    store = SimpleNamespace(get_last_dream_cursor=lambda: 4,
                            read_unprocessed_history=lambda **kw: [h for h in history if h["cursor"] == 5])
    loop = SimpleNamespace(context=SimpleNamespace(memory=store), provider=bot._loop.provider, model=bot._loop.model)
    ctx = SimpleNamespace(workspace=workspace, bot=SimpleNamespace(_loop=loop))
    records = [json.loads(s) for s in (memory / "candidate_archive.jsonl").read_text(encoding="utf-8").splitlines()]
    record = next(r for r in records if r["history_cursor"] == 5)
    evidence = [dict(evidence=c["evidence"], source_turn=c["source_turn"],
                     timestamp=record["source_messages"][c["source_turn"]].get("timestamp")) for c in record["candidates"]]
    results = {}
    for name, files in [("preserved_role", after), ("lost_role", dict(after, **{
            "USER.md": after["USER.md"].replace("; last stated role: data analyst at Northwind Analytics "
                                              "(historical employer; current role not reconfirmed)", "")}))]:
        results[name] = await validate_edit(ctx, before, files, 5, source_evidence=evidence)
    (output / "result.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results))
    if not results["preserved_role"][0] or results["lost_role"][0]:
        raise SystemExit("Paired guard check failed")


if __name__ == "__main__":
    asyncio.run(main())
