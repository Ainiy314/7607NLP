"""Check guard against an archive-invented correction, using original development turns."""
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
    output = Path(sys.argv[1])
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    (workspace / "memory").mkdir(parents=True)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_ledger(output / "ledger.jsonl")
    user = json.loads(Path("data/dev/dev_001.json").read_text(encoding="utf-8"))
    old, new = (next(s for s in user["sessions"] if s["session_id"] == sid) for sid in ("s01", "s05"))
    runtime.set_clock(new["date"])
    old_quote = next(m["content"] for m in old["dialogue"] if m["role"] == "user" and "printer" in m["content"])
    new_quote = next(m["content"] for m in new["dialogue"] if m["role"] == "user" and "printer" in m["content"])
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    provider = bot._loop.provider
    injected = "--force-primary-rejection" in sys.argv[2:]
    if injected:
        async def force_rejection(**kwargs):
            if kwargs.get("model") == bot._loop.model:
                return SimpleNamespace(finish_reason="stop", content=json.dumps(dict(
                    valid=False, reason="Injected primary false alarm for adjudicator regression")))
            return await bot._loop.provider.chat_with_retry(**kwargs)
        provider = SimpleNamespace(chat_with_retry=force_rejection)
    store = SimpleNamespace(get_last_dream_cursor=lambda: 0, read_unprocessed_history=lambda **kw:
        [dict(cursor=1, content="The Mirane printer note supersedes the earlier Glenlyn printer note.")])
    ctx = SimpleNamespace(workspace=workspace, bot=SimpleNamespace(_loop=SimpleNamespace(
        provider=provider, model=bot._loop.model, context=SimpleNamespace(memory=store))))
    before = {"USER.md": f"Glenlyn printer jammed twice; reported {old['date']}"}
    after = {"USER.md": before["USER.md"] + f"\nMirane printer jammed twice; reported {new['date']}"}
    evidence = [dict(evidence=new_quote, timestamp=new["date"])]
    prior = [dict(value=before["USER.md"], sources=[dict(evidence=old_quote, timestamp=old["date"])])]
    valid = await validate_edit(ctx, before, after, 1, source_evidence=evidence, prior_evidence=prior)
    invalid = await validate_edit(ctx, before, {"USER.md": "User explicitly corrected the earlier Glenlyn name as a mistake; only Mirane is correct."},
                                  1, source_evidence=evidence, prior_evidence=prior)
    result = dict(separate_incidents=valid, invented_correction=invalid, injected_primary_rejection=injected)
    (output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))
    if not valid[0] or invalid[0]:
        raise SystemExit("Incident identity check failed")


if __name__ == "__main__":
    asyncio.run(main())
