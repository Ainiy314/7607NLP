"""T17 error analysis: for every wrongly answered probe, find the stage where the information was lost.

    .venv/Scripts/python scripts/error_analysis.py --user data/dev/dev_001.json [--user ...]
        [--runs runs] [--systems nanobot_default,...] [--replay 1] [--out runs/_errors/report.md]

With no --systems, every system directory under --runs that has a run for the user is used.

For each wrong probe the script compares the distinctive words of the correct option (words that do
not occur in the other options; dates also as "Nov 13" and "2026-11-13") with three sources:
  1. history.jsonl entries written up to the checkpoint date (the Consolidator's output),
  2. the memory files at the checkpoint (memory_<cp>.json: SOUL.md, USER.md, MEMORY.md),
  3. the same files for the option the model picked.
and assigns one automatic label:
  not_extracted   the correct value never reached history.jsonl                  -> Consolidator (selection)
  as_task_only    it is in history only inside [ephemeral] lines, i.e. recorded as
                  part of the current task rather than as a user fact (F13)      -> Consolidator (selection)
  not_applied     it is in history as a fact but not in the memory files         -> Dream (update)
  not_in_memory   systems without history.jsonl (truncation, summarization ...):
                  the value is not in the context the system kept                -> compression
  conflict        memory has the correct value and also the picked wrong value   -> stale value kept
  answer          memory has the correct value and not the picked value          -> answering
  unclear         the correct option has no distinctive word to search for (e.g. "No running for now")
A value counts as present when at least half of its search keys occur (case-insensitive substring, so
"moved from Excel" counts as Excel being present).
The labels are a first pass for manual review; the report prints the matching lines for each error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STOP = set("""a an the in on at of to and or for with no not is are was be by from as
his her their user users home now still only any kind more less every each some""".split())
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December"]
STAGE = {"not_extracted": "Consolidator", "as_task_only": "Consolidator", "not_applied": "Dream",
         "not_in_memory": "compression", "conflict": "memory", "answer": "answering", "unclear": "?"}
TAG = re.compile(r"\[(permanent|durable|ephemeral|correction|skip)\]")


def words(text: str) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Za-z][A-Za-z'&-]+|\d+", text) if w.lower() not in STOP}


def date_forms(text: str) -> list[str]:
    """'November 13' -> ['November 13', 'Nov 13', '2026-11-13'] (year not known here, so also '-11-13')."""
    out = []
    for m in re.finditer(r"(" + "|".join(MONTHS) + r") (\d{1,2})", text):
        mon, day = MONTHS.index(m.group(1)) + 1, int(m.group(2))
        out += [m.group(0), f"{m.group(1)[:3]} {day}", f"-{mon:02d}-{day:02d}"]
    return out


def keys(option: str, others: list[str]) -> list[str]:
    """Search strings for an option: its dates, else its words that no other option has."""
    d = date_forms(option)
    if d:
        return d
    other = set().union(*(words(o) for o in others)) if others else set()
    return sorted(words(option) - other, key=len, reverse=True)


def hits(ks: list[str], text: str) -> list[str]:
    low = text.lower()
    return [k for k in ks if k.lower() in low]


def present(ks: list[str], text: str) -> bool:
    """Date keys are alternative spellings of one date (any one suffices); word keys need a half majority."""
    found = hits(ks, text)
    if ks and ks[-1].startswith("-"):
        return bool(found)
    return bool(ks) and len(found) * 2 >= len(ks)


def lines_with(ks: list[str], text: str, limit: int = 4) -> list[str]:
    out = [ln.strip()[:220] for ln in text.splitlines() if ks and any(k.lower() in ln.lower() for k in ks)]
    return out[:limit]


def load_history(run: Path, until: str) -> str | None:
    f = run / "workspace" / "memory" / "history.jsonl"
    if not f.exists():
        return None
    out = []
    for ln in f.read_text(encoding="utf-8").splitlines():
        rec = json.loads(ln)
        if rec.get("timestamp", "")[:10] <= until:
            out.append(rec.get("content", ""))
    return "\n".join(out)


def analyse_run(user: dict, run: Path) -> list[dict]:
    res = json.loads((run / "result.json").read_text(encoding="utf-8"))
    probes = {p["probe_id"]: (c, p) for c in user["checkpoints"] for p in c["probes"]}
    errors = []
    for cp in res["checkpoints"]:
        mem_file = run / f"memory_{cp['checkpoint_id']}.json"
        memory = "\n".join(json.loads(mem_file.read_text(encoding="utf-8")).values()) if mem_file.exists() else ""
        history = load_history(run, cp["now"])
        for a in cp["answers"]:
            if a["correct"]:
                continue
            c, p = probes[a["probe_id"]]
            opts, roles = p["options"], p["option_roles"]
            cur = next(t for k, t in opts.items() if roles[k] == "current")
            picked = opts.get(a["picked"]) if a.get("picked") in opts else None
            others = [t for t in opts.values() if t != cur]
            k_cur = keys(cur, others)
            k_pick = keys(picked, [t for t in opts.values() if t != picked]) if picked else []
            in_mem, pick_in_mem = hits(k_cur, memory), hits(k_pick, memory)
            in_hist = hits(k_cur, history) if history is not None else None
            hist_lines = [ln for ln in (history or "").splitlines() if present(k_cur, ln)]
            fact_lines = [ln for ln in hist_lines if (TAG.search(ln) or [None, None])[1] != "ephemeral"]
            if not k_cur:
                label = "unclear"
            elif history is None:
                label = "not_in_memory" if not present(k_cur, memory) else (
                    "conflict" if present(k_pick, memory) else "answer")
            elif not hist_lines and not present(k_cur, memory):
                label = "not_extracted"
            elif hist_lines and not fact_lines:
                label = "as_task_only"
            elif not present(k_cur, memory):
                label = "not_applied"
            elif present(k_pick, memory):
                label = "conflict"
            else:
                label = "answer"
            errors.append({
                "system": run.parents[1].name, "user": user["user_id"], "checkpoint": cp["checkpoint_id"],
                "now": cp["now"], "probe": a["probe_id"], "attribute": p["attribute"], "question": p["question"],
                "current": cur, "picked": picked, "picked_role": a.get("role"), "label": label,
                "keys": k_cur, "in_history": in_hist, "in_memory": in_mem, "picked_in_memory": pick_in_mem,
                "memory_lines": lines_with(k_cur + k_pick, memory),
                "history_lines": lines_with(k_cur, history or ""),
            })
    return errors


def report(errors: list[dict], n_runs: int) -> str:
    out = ["# Error analysis (T17)", "",
           f"{len(errors)} wrong probes over {n_runs} run(s). Labels are automatic; check them against the lines below.", ""]
    by_sys = defaultdict(Counter)
    for e in errors:
        by_sys[e["system"]][e["label"]] += 1
    labels = list(STAGE)
    out += ["| system | " + " | ".join(f"{l} ({STAGE[l]})" for l in labels) + " | total |",
            "|---|" + "---|" * (len(labels) + 1)]
    for s, cnt in sorted(by_sys.items()):
        out.append(f"| {s} | " + " | ".join(str(cnt[l]) for l in labels) + f" | {sum(cnt.values())} |")
    out += ["", "## Errors", ""]
    for e in errors:
        out += [f"### {e['system']} · {e['user']} · {e['probe']} ({e['now']}) — **{e['label']}**",
                f"- Q: {e['question']}  correct: **{e['current']}**; picked: {e['picked']} ({e['picked_role']})",
                f"- search keys: {e['keys']}; in history: {e['in_history']}; in memory: {e['in_memory']}; "
                f"picked value in memory: {e['picked_in_memory']}"]
        out += [f"  - memory: {ln}" for ln in e["memory_lines"]]
        out += [f"  - history: {ln}" for ln in e["history_lines"]]
        out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--user", action="append", required=True)
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--systems", help="comma-separated; default: every system with a run for the user")
    ap.add_argument("--replay", type=int, default=1)
    ap.add_argument("--out", default=str(ROOT / "runs" / "_errors" / "report.md"))
    args = ap.parse_args(argv)

    errors, n_runs = [], 0
    for uf in args.user:
        user = json.loads(Path(uf).read_text(encoding="utf-8"))
        systems = args.systems.split(",") if args.systems else [
            d.name for d in sorted(Path(args.runs).iterdir()) if (d / user["user_id"]).is_dir()]
        for s in systems:
            run = Path(args.runs) / s / user["user_id"] / f"r{args.replay}"
            if (run / "result.json").exists():
                n_runs += 1
                errors += analyse_run(user, run)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report(errors, n_runs), encoding="utf-8")
    (out.with_suffix(".json")).write_text(json.dumps(errors, ensure_ascii=False, indent=1), encoding="utf-8")
    cnt = Counter(e["label"] for e in errors)
    print(f"{len(errors)} wrong probes in {n_runs} run(s): {dict(cnt)} -> {out}")


if __name__ == "__main__":
    sys.exit(main())
