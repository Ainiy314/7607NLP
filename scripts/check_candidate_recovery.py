"""Re-extract a rejected archive from its saved real source, without benchmark labels."""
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


async def main():
    source_path, cursor, output = Path(sys.argv[1]), int(sys.argv[2]), Path(sys.argv[3])
    records = [json.loads(line) for line in source_path.read_text(encoding="utf-8").splitlines()]
    record = next(r for r in records if r["history_cursor"] == cursor)
    output.mkdir(parents=True, exist_ok=False)
    workspace = output / "workspace"
    (workspace / "memory").mkdir(parents=True)
    config = output / "config.json"
    shutil.copy("config/nanobot.local.json", config)
    runtime.install_ledger(output / "ledger.jsonl")
    bot = Nanobot.from_config(config.resolve(), workspace=workspace.resolve())
    ctx = SimpleNamespace(bot=bot, workspace=workspace)
    feedback = "The candidate batch omitted the durable quick-dinner constraint attached to the evening class."
    repaired = await CurateMem().recover_candidates(ctx, record, feedback)
    if repaired is None:
        raise RuntimeError("Re-extraction failed; preserved source and audit")
    (output / "recovered.json").write_text(json.dumps(repaired, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(repaired["candidates"], ensure_ascii=True))


if __name__ == "__main__":
    asyncio.run(main())
