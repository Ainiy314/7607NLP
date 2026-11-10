"""Long-history pilot: how does nanobot's memory evolve session by session?

    .venv/Scripts/python scripts/pilot_growth.py --script data/pilot/long_01.script.json \
        [--runs runs] [--system nanobot_default] [--replay 1] [--out runs/_pilot]

Per session it reports the memory size after maintenance (cl100k over SOUL.md, USER.md,
MEMORY.md), the size of the full dialogue so far (what the full-context baseline puts in
the prompt), which superseded values, expired temporary facts and noise markers are still
in memory (case-insensitive substring match against the script's markers, so a hit can be
a legitimate mention such as "moved from X"; read the snapshot before drawing
conclusions), and the maintenance tokens spent on that session.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from gen.state import gold_at  # noqa: E402
from harness.textutil import count_tokens  # noqa: E402

FILES = ("SOUL.md", "USER.md", "memory/MEMORY.md")


def hits(markers: list[str], text: str) -> list[str]:
    low = text.lower()
    return sorted({m for m in markers if m.lower() in low})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--script", required=True)
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--system", default="nanobot_default")
    ap.add_argument("--replay", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "runs" / "_pilot"))
    args = ap.parse_args()

    script = json.loads(Path(args.script).read_text(encoding="utf-8"))
    uid = script["user_id"]
    sp = Path(args.script)   # the user file sits next to the script (pilot) or one level up (data/<split>/scripts)
    uf = next(f for f in (sp.with_name(uid + ".json"), sp.parent.parent / (uid + ".json")) if f.exists())
    user = json.loads(uf.read_text(encoding="utf-8"))
    run = Path(args.runs) / args.system / uid / f"r{args.replay}"
    ledger = [json.loads(l) for l in (run / "ledger.jsonl").read_text(encoding="utf-8").splitlines() if l]
    maint = defaultdict(lambda: {"compact": 0, "dream": 0, "dream_calls": 0})
    for r in ledger:
        if r["ok"] and r["stage"] in ("compact", "dream"):
            maint[r["tag"]][r["stage"]] += r["input"]
            maint[r["tag"]]["dream_calls"] += r["stage"] == "dream"

    rows, dialogue_total = [], 0
    for s in user["sessions"]:
        sid = s["session_id"]
        dialogue_total += sum(count_tokens(m["content"]) for m in s["dialogue"])
        mem = json.loads((run / f"memory_after_{sid}.json").read_text(encoding="utf-8"))
        text = "\n".join(mem.get(f, "") for f in FILES)
        g = gold_at(script["sessions"], sid, s["date"])
        rows.append({
            "session": sid, "date": s["date"],
            **{f"tok_{f.split('/')[-1]}": count_tokens(mem.get(f, "")) for f in FILES},
            "memory_tokens": count_tokens(text),
            "dialogue_tokens_so_far": dialogue_total,
            "stale_in_memory": hits(g["stale"], text),
            "expired_in_memory": hits(g["expired"], text),
            "noise_in_memory": hits(g["noise"], text),
            "noise_so_far": len(g["noise"]),
            "compact_input": maint[sid]["compact"], "dream_input": maint[sid]["dream"],
            "dream_calls": maint[sid]["dream_calls"],
        })

    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{uid}_{args.system}_r{args.replay}.json").write_text(
        json.dumps({"rows": rows, "checkpoints": [
            {k: c[k] for k in ("checkpoint_id", "now", "accuracy", "memory_tokens_cl100k")}
            | {"wrong": [(a["probe_id"], a["role"]) for a in c["answers"] if not a["correct"]]}
            for c in result["checkpoints"]]}, indent=1), encoding="utf-8")

    lines = [f"# Long-history pilot: {uid}, {args.system}, r{args.replay}", "",
             "| session | date | SOUL | USER | MEMORY | memory tok | full dialogue tok | stale in memory | expired in memory | noise kept | compact in | dream in (calls) |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(
            f"| {r['session']} | {r['date']} | {r['tok_SOUL.md']} | {r['tok_USER.md']} | {r['tok_MEMORY.md']} | "
            f"{r['memory_tokens']} | {r['dialogue_tokens_so_far']} | {', '.join(r['stale_in_memory']) or '-'} | "
            f"{', '.join(r['expired_in_memory']) or '-'} | {len(r['noise_in_memory'])}/{r['noise_so_far']} | "
            f"{r['compact_input']} | {r['dream_input']} ({r['dream_calls']}) |")
    lines += ["", "| checkpoint | now | accuracy | wrong (probe, role) |", "|---|---|---|---|"]
    for c in result["checkpoints"]:
        wrong = [f"{a['probe_id']}={a['role']}" for a in c["answers"] if not a["correct"]]
        lines.append(f"| {c['checkpoint_id']} | {c['now']} | {c['accuracy']:.2f} | {', '.join(wrong) or '-'} |")
    md = "\n".join(lines) + "\n"
    (out / f"{uid}_{args.system}_r{args.replay}.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
