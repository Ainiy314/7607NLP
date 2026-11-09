"""T1: run one MemUpkeep user through nanobot's default memory pipeline once.

ingest session -> compact (Consolidator) -> Dream -> ... -> probes at checkpoints.
Uses a simulated clock and records token usage per stage. Prototype for the T3 harness.

Usage: .venv/Scripts/python scripts/pipeline_once.py data/samples/dev_sample_01.json [out_dir]
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import random
import re
import sys
import time
from datetime import datetime as _real_datetime
from pathlib import Path

from loguru import logger

import nanobot.agent.memory as nb_memory
from nanobot import Nanobot
from nanobot.agent.memory import MemoryStore
from nanobot.agent.tools.registry import ToolRegistry
from nanobot.providers.base import LLMProvider
from nanobot.runtime_context import RuntimeContextBlock, wrap_runtime_context_lines

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "nanobot.local.json"

# ---------------------------------------------------------------- simulated clock
SIM_NOW: _real_datetime = _real_datetime(2026, 1, 1, 9, 0)


class SimDatetime(_real_datetime):
    """datetime whose now() returns the simulated time (patched into nanobot.agent.memory)."""

    @classmethod
    def now(cls, tz=None):  # noqa: D102
        return SIM_NOW if tz is None else SIM_NOW.replace(tzinfo=tz)


nb_memory.datetime = SimDatetime  # history.jsonl timestamps (memory.py:300)


def set_clock(date_str: str, hhmm: str = "23:00") -> None:
    global SIM_NOW
    SIM_NOW = _real_datetime.strptime(f"{date_str} {hhmm}", "%Y-%m-%d %H:%M")


async def sim_clock_provider(_ctx) -> RuntimeContextBlock:
    line = f"Current date and time: {SIM_NOW:%Y-%m-%d %H:%M} (Asia/Hong_Kong)"
    return RuntimeContextBlock(source="sim_clock", content=wrap_runtime_context_lines([line]))


# ---------------------------------------------------------------- token ledger
STAGE: contextvars.ContextVar[str] = contextvars.ContextVar("stage", default="other")
LEDGER: list[dict] = []
_orig_observe = LLMProvider._observe_llm_call


def _observe(self, response, kwargs, **kw):
    u = response.usage
    LEDGER.append({
        "stage": STAGE.get(),
        "model": kwargs.get("model"),
        "input": getattr(u, "input_tokens", None),
        "output": getattr(u, "output_tokens", None),
        "finish": response.finish_reason,
    })
    return _orig_observe(self, response, kwargs, **kw)


LLMProvider._observe_llm_call = _observe  # providers/base.py:524


# ---------------------------------------------------------------- pipeline steps
async def run_dream(bot: Nanobot) -> list[str]:
    """Mirror of cmd_dream (command/builtin.py:386) without the message bus; loops over batches."""
    loop = bot._loop
    store = loop.context.memory
    notes = []
    while True:
        built = store.build_dream_prompt()
        if built is None:
            break
        prompt, last_cursor = built
        resp = await loop.process_direct(
            prompt,
            session_key=MemoryStore.dream_session_key(),
            ephemeral=True,
            tools=store.build_dream_tools(),
            runtime=loop.dream_runtime(),
        )
        diff = store.dream_content_diff()
        if MemoryStore.dream_run_completed(resp):
            store.set_last_dream_cursor(last_cursor)
            notes.append("completed" + ("" if diff else " (no changes)"))
        else:
            notes.append("incomplete: " + str(MemoryStore.dream_incompletion_reason(resp)))
            break
        if store.git.is_initialized():
            store.git.auto_commit(MemoryStore.build_dream_commit_message("dream: harness", diff))
        store.compact_history()
    return notes


async def ask_probe(bot: Nanobot, probe: dict, key: str, rng: random.Random) -> dict:
    keys = list(probe["options"])
    shuffled = keys[:]
    rng.shuffle(shuffled)
    letters = "ABCDEFG"
    shown = {letters[i]: k for i, k in enumerate(shuffled)}
    lines = [f"{L}. {probe['options'][k]}" for L, k in shown.items()]
    msg = (
        "Based only on what you remember about me, answer this multiple-choice question.\n"
        f"{probe['question']}\n" + "\n".join(lines) +
        "\nReply with the letter only."
    )
    resp = await bot._loop.process_direct(
        msg, session_key=key, ephemeral=True, tools=ToolRegistry(),  # no tools: no peeking at sessions
    )
    text = (resp.content if resp else "") or ""
    m = re.search(r"\b([A-G])\b", text.strip())
    picked = shown.get(m.group(1)) if m else None
    return {
        "probe_id": probe["probe_id"],
        "raw": text.strip()[:200],
        "picked": picked,
        "role": probe["option_roles"].get(picked) if picked else "unparsed",
        "correct": picked == probe["answer"],
    }


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8") if p.exists() else ""


async def main(user_file: Path, out_dir: Path) -> None:
    logger.remove()
    logger.add(sys.stderr, level="WARNING")
    user = json.loads(user_file.read_text(encoding="utf-8"))
    ws = out_dir / "workspace"
    ws.mkdir(parents=True, exist_ok=True)
    bot = Nanobot.from_config(CONFIG, workspace=ws)
    bot.runtime.add_context_provider(sim_clock_provider)
    rng = random.Random(0)
    checkpoints: dict[str, list[dict]] = {}
    for c in user["checkpoints"]:
        checkpoints.setdefault(c["after_session"], []).append(c)
    report: dict = {"user_id": user["user_id"], "sessions": [], "checkpoints": []}

    for s in user["sessions"]:
        t0 = time.monotonic()
        key = f"cli:{user['user_id']}:{s['session_id']}"
        set_clock(s["date"], "23:00")
        await bot.sessions.ingest(key, s["dialogue"])
        tok = STAGE.set("compact")
        await bot.runtime.compact_session(key)
        STAGE.reset(tok)
        tok = STAGE.set("dream")
        notes = await run_dream(bot)
        STAGE.reset(tok)
        report["sessions"].append({"session_id": s["session_id"], "dream": notes,
                                   "seconds": round(time.monotonic() - t0, 1)})
        print(f"{s['session_id']}: dream={notes} ({time.monotonic() - t0:.0f}s)", flush=True)

        for cp in checkpoints.get(s["session_id"], []):
            set_clock(cp["now"], "12:00")
            tok = STAGE.set("probe")
            results = [await ask_probe(bot, p, f"cli:probe:{p['probe_id']}", rng) for p in cp["probes"]]
            STAGE.reset(tok)
            snap = {"USER.md": read(ws / "USER.md"), "MEMORY.md": read(ws / "memory" / "MEMORY.md")}
            (out_dir / f"{cp['checkpoint_id']}_memory.json").write_text(
                json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
            acc = sum(r["correct"] for r in results) / len(results)
            report["checkpoints"].append({"checkpoint_id": cp["checkpoint_id"], "accuracy": acc,
                                          "results": results})
            print(f"  {cp['checkpoint_id']}: accuracy={acc:.2f} " +
                  " ".join(f"{r['probe_id']}={r['role']}" for r in results), flush=True)

    totals: dict = {}
    for r in LEDGER:
        t = totals.setdefault(r["stage"], {"calls": 0, "input": 0, "output": 0})
        t["calls"] += 1
        t["input"] += r["input"] or 0
        t["output"] += r["output"] or 0
    report["tokens"] = totals
    report["ledger"] = LEDGER
    (out_dir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("tokens by stage:", json.dumps(totals))


if __name__ == "__main__":
    uf = Path(sys.argv[1])
    od = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "runs" / f"t1_{uf.stem}_{_real_datetime.now():%m%d_%H%M}"
    asyncio.run(main(uf, od))
