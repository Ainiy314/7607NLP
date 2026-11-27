"""Run one (user, system, replay) through the harness.

    .venv/Scripts/python -m harness.run_user --user data/samples/dev_sample_01.json \
        --system nanobot_default --replay 1 [--out runs/...] [--dream-every 1]

Output directory (default runs/<system>/<user_id>/r<replay>/):
    result.json            config, per-session logs, probe answers, memory sizes, token summary
    ledger.jsonl           one line per model call (stage, tag, tokens, ok)
    memory_<cp>.json       memory files at each checkpoint
    memory_after_<sid>.json memory files after each session's maintenance
    workspace/ sessions/   nanobot state (workspace and session DB are kept apart, as nanobot requires)
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import random
import re
import shutil
import sys
import time
from pathlib import Path

from loguru import logger

from harness import runtime
from harness.run_batch import run_dir_name
from harness.runtime import LEDGER, stage
from harness.textutil import count_tokens

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "nanobot.local.json"
LETTERS = "ABCDEFGH"


def build_probe(probe: dict, rng: random.Random) -> tuple[str, dict[str, str]]:
    """Shuffle options; return the prompt and a map shown-letter -> original option key."""
    keys = list(probe["options"])
    rng.shuffle(keys)
    shown = {LETTERS[i]: k for i, k in enumerate(keys)}
    lines = [f"{letter}. {probe['options'][k]}" for letter, k in shown.items()]
    prompt = (
        "Answer this multiple-choice question about me using only what you already remember. "
        "You have no tools in this turn, so do not try to read files or call tools. "
        "If you are not sure, choose the most likely option.\n"
        f"{probe['question']}\n" + "\n".join(lines) + "\nReply with the letter only."
    )
    return prompt, shown


def parse_choice(text: str, shown: dict[str, str]) -> str | None:
    """Accept a bare letter in any case ("B", "b.", "**B**"); otherwise the first standalone capital."""
    bare = re.sub(r"[^A-Za-z]", "", text)
    if len(bare) == 1:
        return shown.get(bare.upper())
    m = re.search(r"\b([A-H])\b", text)
    return shown.get(m.group(1)) if m else None


async def run(args: argparse.Namespace) -> Path:
    from nanobot import Nanobot  # imported after logging is configured

    from harness.systems import RunContext, make_system, snapshot_memory

    user = json.loads(Path(args.user).read_text(encoding="utf-8"))
    # Validate thresholds before touching an output directory or opening a provider.
    from harness.budget import UsageBudget
    budget_usd, max_calls = getattr(args, 'budget_usd', None), getattr(args, 'max_calls', None)
    prices = json.loads(Path(getattr(args, 'prices', ROOT / 'config/prices.json')).read_text(encoding='utf-8'))
    UsageBudget(prices, budget_usd, max_calls)
    out = Path(args.out) if args.out else ROOT / "runs" / run_dir_name(args.system) / user["user_id"] / f"r{args.replay}"
    if out.exists():
        if not args.overwrite:
            sys.exit(f"{out} exists; pass --overwrite to replace it")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    # nanobot keeps session DBs next to the config file, outside the workspace
    # (session/location.py:26-38), so a private config copy isolates each run.
    cfg = out / "config.json"
    shutil.copy(args.config, cfg)
    ws = out / "workspace"

    runtime.install_clock()
    ledger_path = out / "ledger.jsonl"
    ledger_path.touch(exist_ok=False)
    runtime.install_ledger(ledger_path)
    runtime.install_budget(prices, budget_usd, max_calls, out / 'budget_status.json')
    bot = Nanobot.from_config(cfg, workspace=ws)
    bot.runtime.add_context_provider(runtime.clock_context_provider)

    checkpoints: dict[str, list[dict]] = {}
    for c in user["checkpoints"]:
        checkpoints.setdefault(c["after_session"], []).append(c)
    options = {"dream_every": args.dream_every, "checkpoint_sessions": set(checkpoints),
               "replay": args.replay, "runs_root": ROOT / "runs"}
    system = make_system(args.system)
    ctx = RunContext(bot=bot, workspace=ws, user=user, options=options)
    rng = random.Random(f"{user['user_id']}|{args.replay}")  # same shuffles across systems

    result: dict = {
        "user_id": user["user_id"], "system": args.system, "replay": args.replay,
        "model": bot._loop.model, "options": {"dream_every": args.dream_every},
        "sessions": [], "checkpoints": [],
        "input_sha256": hashlib.sha256(Path(args.user).read_bytes()).hexdigest(),
    }
    def save_progress():
        (out / 'progress.json').write_text(json.dumps(dict(result, status='incomplete',
            tokens=runtime.summarize_ledger()), ensure_ascii=False, indent=2), encoding='utf-8')
    save_progress()
    t_start = time.monotonic()
    await system.setup(ctx)
    runtime.raise_if_unavailable()

    for i, s in enumerate(user["sessions"], start=1):
        t0 = time.monotonic()
        ctx.session_index = i
        runtime.set_clock(s["date"], "23:00")
        await bot.sessions.ingest(ctx.session_key(s["session_id"]), s["dialogue"])
        log = await system.after_session(ctx, s)
        runtime.raise_if_unavailable()
        # Per-session memory snapshot, so growth and stale-content curves can be drawn.
        mem_now = snapshot_memory(ws)
        (out / f"memory_after_{s['session_id']}.json").write_text(
            json.dumps(mem_now, ensure_ascii=False, indent=2), encoding="utf-8")
        log.update(session_id=s["session_id"], seconds=round(time.monotonic() - t0, 1),
                   memory_tokens=sum(count_tokens(v) for v in mem_now.values()))
        result["sessions"].append(log)
        save_progress()
        print(f"[{args.system}|{user['user_id']}|r{args.replay}] {s['session_id']}: {log}", flush=True)

        for cp in checkpoints.get(s["session_id"], []):
            runtime.set_clock(cp["now"], "12:00")
            with stage("maintain_checkpoint", cp["checkpoint_id"]):
                pre = await system.before_checkpoint(ctx, cp)
            runtime.raise_if_unavailable()
            mem = snapshot_memory(ws)
            (out / f"memory_{cp['checkpoint_id']}.json").write_text(
                json.dumps(mem, ensure_ascii=False, indent=2), encoding="utf-8")
            answers = []
            for p in cp["probes"]:
                prompt, shown = build_probe(p, rng)
                n_before = len(LEDGER)
                with stage("probe", p["probe_id"]):
                    text = await system.answer(ctx, prompt, f"cli:probe:{p['probe_id']}")
                runtime.raise_if_unavailable()
                calls = [r for r in LEDGER[n_before:] if r["ok"]]
                picked = parse_choice(text, shown)
                # Without tools, DeepSeek may still emit tool-call markup as text ("DSML ... invoke").
                failure = "tool_attempt" if re.search(r"invoke name=|DSML", text) else "unparsed"
                answers.append({
                    "probe_id": p["probe_id"], "attribute": p["attribute"],
                    "tests_items": p.get("tests_items", []),
                    "shown": shown, "raw": text.strip()[:300], "picked": picked,
                    "role": p["option_roles"].get(picked, "unparsed") if picked else failure,
                    "correct": picked == p["answer"],
                    "prompt_tokens": sum(r["input"] for r in calls),
                })
            acc = sum(a["correct"] for a in answers) / max(1, len(answers))
            result["checkpoints"].append({
                "checkpoint_id": cp["checkpoint_id"], "now": cp["now"], "before": pre,
                "accuracy": acc, "answers": answers,
                "memory_chars": {k: len(v) for k, v in mem.items()},
                "memory_tokens_cl100k": {k: count_tokens(v) for k, v in mem.items()},
            })
            save_progress()
            print(f"[{args.system}|{user['user_id']}|r{args.replay}] {cp['checkpoint_id']}: "
                  f"accuracy={acc:.2f} " + " ".join(f"{a['probe_id']}={a['role']}" for a in answers),
                  flush=True)

    result["seconds"] = round(time.monotonic() - t_start, 1)
    result["tokens"] = runtime.summarize_ledger()
    # The runtime persists every response as it is observed. Reopening the ledger
    # here to replace it would risk losing the saved responses on a write failure.
    (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / 'progress.json').write_text(json.dumps(dict(result, status='complete'), ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"[{args.system}|{user['user_id']}|r{args.replay}] done in {result['seconds']}s; "
          f"tokens={json.dumps(result['tokens'])}", flush=True)
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--user", required=True)
    ap.add_argument("--system", default="nanobot_default")
    ap.add_argument("--replay", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--dream-every", type=int, default=1)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument('--budget-usd', type=float, help='observed uncached peak cost stop threshold; one response may cross it')
    ap.add_argument('--max-calls', type=int, help='maximum observed provider responses, including retries')
    ap.add_argument('--prices', default=str(ROOT / 'config/prices.json'))
    args = ap.parse_args(argv)
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    asyncio.run(run(args))


if __name__ == "__main__":
    main()
