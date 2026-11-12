"""Full checkpoint regression using cached real Consolidator outputs, not benchmark gold.

Every maintenance/probe call is real and freshly executed. This is a functional
archive-replay regression, not a fresh end-to-end benchmark or latency comparison.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loguru import logger
from harness.curate_mem import CurateMem
from harness import run_user, systems
from harness.facts import START, END, parse_candidates


def load_archive(source):
    memory = source / "workspace/memory"
    history = [json.loads(line) for line in (memory / "history.jsonl").read_text(encoding="utf-8").splitlines()]
    originals = {}
    for line in (memory / "candidate_archive.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        if record.get("persist") and record.get("history_cursor") and not record.get("recovered"):
            originals.setdefault(record["history_cursor"], record)
    if [h["cursor"] for h in history] != list(range(1, len(history) + 1)):
        raise ValueError("Source archive cursors must be contiguous")
    grouped = {}
    for entry in history:
        record = originals[entry["cursor"]]
        if record["session_key"] != entry["session_key"]:
            raise ValueError("Archive/history session mismatch")
        if record.get("status") == "parsed":
            parse_candidates(START + json.dumps(record["candidates"]) + END, record.get("source_messages", []))
        grouped.setdefault(entry["session_key"], []).append((entry, record))
    return grouped


def validate_archive_user(grouped, user):
    expected = {f"cli:{user['user_id']}:{s['session_id']}": {
        m["content"] for m in s["dialogue"] if m["role"] == "user"} for s in user["sessions"]}
    if not set(grouped) <= set(expected):
        raise ValueError("Source archive does not belong to this user/session set")
    for key, pairs in grouped.items():
        for _, record in pairs:
            for message in record.get("source_messages", []):
                if message.get("role") == "user" and message.get("content") not in expected[key]:
                    raise ValueError("Cached user evidence differs from the original input transcript")


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("user")
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if not (args.source / "result.json").exists():
        raise ValueError("Replay requires a completed source run")
    grouped = load_archive(args.source)
    user = json.loads(Path(args.user).read_text(encoding="utf-8"))
    validate_archive_user(grouped, user)
    manifest = dict(mode="real_archive_replay_functional_regression", archive_source=str(args.source),
        archive_sha256=hashlib.sha256((args.source / "workspace/memory/candidate_archive.jsonl").read_bytes()).hexdigest(),
        user_sha256=hashlib.sha256(Path(args.user).read_bytes()).hexdigest(),
        curate_economy=os.environ.get("CURATE_ECONOMY") == "1",
        guard_adjudicator=os.environ.get("CURATE_GUARD_ADJUDICATOR"),
        code_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted((Path(__file__).resolve().parents[1] / "harness").glob("*.py"))},
        note="Fresh maintenance/probes; cached original extraction. Not a fresh benchmark. No gold used for maintenance.")

    class Replay(CurateMem):
        async def setup(self, ctx):
            (ctx.workspace.parent / "replay_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            await super().setup(ctx)
            async def no_op(*a, **kw):
                return None
            ctx.bot.sessions.ingest = no_op
            ctx.bot.runtime.compact_session = no_op

        async def after_session(self, ctx, session):
            store = ctx.bot._loop.context.memory
            path = ctx.workspace / "memory/candidate_archive.jsonl"
            for entry, record in grouped.get(ctx.session_key(session["session_id"]), []):
                cursor = store.append_history(entry["content"], session_key=entry["session_key"])
                if cursor != record["history_cursor"]:
                    raise ValueError("Replay cursor differs from original archive")
                with path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            return await super().after_session(ctx, session)

    original_factory = systems.make_system
    systems.make_system = lambda name: Replay() if name == "curate_mem" else original_factory(name)
    options = argparse.Namespace(user=args.user, system="curate_mem", replay=107,
        out=str(args.output), config=str(run_user.DEFAULT_CONFIG), dream_every=1, overwrite=False)
    output = await run_user.run(options)
    (output / "replay_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    result_path = output / "result.json"
    result = json.loads(result_path.read_text(encoding="utf-8"))
    result["execution"] = manifest
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    asyncio.run(main())
