"""Small real-model regression for event-specific intent, using development evidence."""
import asyncio
import json
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nanobot import Nanobot
from harness import runtime
from harness.curate_mem import CurateMem
from harness.revise_merge import validate_edit


async def main():
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    (workspace / "memory").mkdir(parents=True)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_ledger(output / "ledger.jsonl")
    runtime.set_clock("2026-10-24")
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    user = json.loads(Path("data/dev/dev_002.json").read_text(encoding="utf-8"))
    evidence = [dict(evidence=m["content"], timestamp=s["date"], session_key=s["session_id"])
                for s in user["sessions"] if s["session_id"] in {"s06", "s09", "s11"}
                for m in s["dialogue"] if m["role"] == "user"]
    base = dict(id="lesson", subject="user", attribute="piano lessons",
                value="Friday evenings; wants to object politely to the move from Monday to Friday",
                conditions=["follow-up meetings after lessons"], valid_from=None, valid_until=None,
                sources=[], file="USER.md")
    incoming = dict(base, id="new", value="Saturday afternoons")
    record = dict(history_cursor=1, source_messages=[dict(role="user", content=e["evidence"])
                                                    for e in evidence])
    ctx = SimpleNamespace(workspace=workspace, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=bot._loop.provider, model=bot._loop.model,
        context=SimpleNamespace(memory=SimpleNamespace(get_last_dream_cursor=lambda: 0,
            read_unprocessed_history=lambda **kw: [])))))
    rewritten = await CurateMem().rewrite(ctx, incoming, [base],
        dict(relation="supersede", instruction="Update recurring schedule, retain intent with original event scope"),
        record, "", base=base)
    before = {"USER.md": json.dumps(base, ensure_ascii=False)}
    after = {"USER.md": json.dumps(rewritten, ensure_ascii=False)}
    good = await validate_edit(ctx, before, after, 1, source_evidence=evidence)
    bad = await validate_edit(ctx, before, {"USER.md": "Piano lessons Saturday afternoons; wants to object to the move to Saturday."},
                              1, source_evidence=evidence)
    result = dict(rewritten=rewritten, scoped_edit=good, transferred_intent=bad)
    (output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=True))
    if not good[0] or bad[0]:
        raise SystemExit("Event scope regression failed")


if __name__ == "__main__":
    asyncio.run(main())
