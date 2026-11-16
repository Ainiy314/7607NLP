"""Render a MemUpkeep script into a user file (data/FORMAT.md v0.1).

    .venv/Scripts/python -m gen.render data/pilot/long_01.script.json [--out data/pilot/long_01.json]

A script lists, per session, a task the user wants help with and the labelled items
the user must convey. An LLM writes the dialogue, which must pass two filters or be
re-rendered (up to --tries times):
  1. deterministic: every `evidence` phrase appears verbatim in a user turn, and each
     noise marker appears exactly once in the dialogue, so noise is not woven into the
     task (FINDINGS.md F11);
  2. an LLM judge lists personal facts the user states beyond the script. If no rewrite
     removes them, the first dialogue that passed filter 1 is kept and the facts are
     reported as warnings.
Rendered sessions are cached next to the output, so a rerun only calls the model for
missing sessions. Gold states and memory_gold come from gen.state, never from the LLM.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

from openai import OpenAI

from gen.state import fact_sentence, gold_at

ROOT = Path(__file__).resolve().parents[1]
SCRIPT_ONLY = {"retires", "expiry_markers"}
USAGE_LOG = ROOT / "data" / "render_usage.jsonl"   # one line per model call, for cost tracking


def _log_usage(resp, kind: str, tag: str) -> None:
    u = resp.usage
    rec = {"kind": kind, "tag": tag, "input": u.prompt_tokens, "output": u.completion_tokens,
           "cache_read": getattr(u, "prompt_cache_hit_tokens", 0) or 0}
    with open(USAGE_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec) + "\n")

SYSTEM = """You write realistic chat transcripts between a user and a helpful AI assistant.
Return JSON: {"messages": [{"role": "user" | "assistant", "content": "..."}]}.
Rules:
- 8 to 12 messages, alternating, starting with the user.
- The conversation is mainly about the task you are given. The assistant gives concrete, useful help (40-150 words per reply).
- Each REQUIRED PHRASE must appear character-for-character inside a user message (same words, same case, no paraphrase). Spread them naturally over the conversation; small talk is fine.
- Preserve each required fact's intended scope. A general preference must not be narrowed by surrounding phrases such as "only for this task" or "when we communicate this"; a task-specific instruction must not be broadened into a standing preference. Exact phrase inclusion alone is insufficient.
- ASIDES are passing remarks unrelated to the task. Each must also appear character-for-character in a user message, said once in passing. The assistant may acknowledge an aside briefly but never repeats its unusual name, and nobody uses it in the task or mentions it again.
- Apart from the required phrases and asides, the user reveals NO other personal facts: no names of people, places, employers, schedules, diets, health details or preferences. Do not mention facts from earlier conversations.
- The assistant does not invent facts about the user and does not summarise the user's profile.
- English only."""

JUDGE = """You check a synthetic chat for unplanned personal facts.
ALLOWED facts are listed below. List every OTHER lasting personal fact the user states about
themselves or people close to them: where they live or work, job, colleagues, family, pets,
schedules, routines, diet, health, allergies, habits, or general preferences about how they like
answers. Ignore details that only describe the current request (for example what an email should
say, how many guests are coming, the budget for this one purchase, or a request to format
this particular answer as a table or list) and ignore the ASIDES. When unsure, leave it out.
Return JSON: {"extra": ["...", ...]} (an empty list if there are none)."""


def _phrases(session: dict) -> tuple[list[str], list[str]]:
    facts = [it["evidence"] for it in session["items"] if it["category"] != "noise"]
    asides = [it["evidence"] for it in session["items"] if it["category"] == "noise"]
    return facts, asides


def check_dialogue(session: dict, turns: list[dict]) -> list[str]:
    """Deterministic filters: verbatim evidence in user turns, roles, noise markers said exactly once."""
    problems = []
    if not turns or turns[0].get("role") != "user" or any(t.get("role") not in {"user", "assistant"} for t in turns):
        problems.append("messages must alternate user/assistant and start with the user")
    user_text = " ".join(t["content"] for t in turns if t.get("role") == "user")
    all_text = " ".join(t["content"] for t in turns)
    for it in session["items"]:
        if it["evidence"] not in user_text:
            problems.append(f"missing or altered phrase: {it['evidence']}")
        if it["category"] == "noise" and all_text.count(it["marker"]) != 1:
            problems.append(f"the name '{it['marker']}' must appear exactly once in the whole chat (only in the aside)")
    return problems


def judge_extra_facts(client: OpenAI, model: str, session: dict, turns: list[dict],
                      first_name: str = "") -> list[str]:
    facts, asides = _phrases(session)
    if first_name:
        facts = facts + [f"my name is {first_name}"]
    user_lines = "\n".join(f"- {t['content']}" for t in turns if t["role"] == "user")
    msg = ("ALLOWED:\n" + "\n".join(f"- {f}" for f in facts)
           + "\nASIDES:\n" + "\n".join(f"- {a}" for a in asides)
           + f"\nTASK: {session['task']}\nUSER MESSAGES:\n{user_lines}")
    resp = client.chat.completions.create(
        model=model, temperature=0, response_format={"type": "json_object"},
        messages=[{"role": "system", "content": JUDGE}, {"role": "user", "content": msg}])
    _log_usage(resp, "judge", session["session_id"])
    try:
        return [str(x) for x in json.loads(resp.choices[0].message.content or "{}").get("extra", [])]
    except json.JSONDecodeError:
        return []


def render_session(client: OpenAI, model: str, persona: dict, session: dict, tries: int,
                   rng: random.Random, check_facts: bool = True) -> tuple[list[dict], list[str]]:
    """Return (dialogue, warnings). Raises if the deterministic filters still fail after `tries`."""
    facts, asides = _phrases(session)
    user_msg = (
        f"User's first name: {persona['name'].split()[0]}\n"
        f"Date: {session['date']}\n"
        f"Task the user wants help with: {session['task']}\n"
        "REQUIRED PHRASES:\n" + "\n".join(f"- {p}" for p in facts) + "\n"
        "ASIDES:\n" + "\n".join(f"- {p}" for p in asides)
    )
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_msg}]
    extra: list[str] = []
    fallback = None   # first dialogue that passed the deterministic filters, kept if later rewrites break them
    for attempt in range(1, tries + 1):
        resp = client.chat.completions.create(
            model=model, messages=messages, temperature=0.8,
            response_format={"type": "json_object"},
        )
        _log_usage(resp, "render", session["session_id"])
        raw = resp.choices[0].message.content or ""
        try:
            turns = json.loads(raw)["messages"]
            problems = check_dialogue(session, turns)
        except (json.JSONDecodeError, KeyError, TypeError):
            turns, problems = [], ["the output was not the requested JSON"]
        if not problems and check_facts:
            extra = judge_extra_facts(client, model, session, turns, persona["name"].split()[0])
            if fallback is None:
                fallback = (turns, extra)
            if extra and attempt < tries:
                problems = [f"the user reveals a personal fact that is not allowed: {x}" for x in extra]
        if not problems:
            warnings = [f"unplanned fact kept after {tries} tries: {x}" for x in extra]
            return _timestamp(turns, session["date"], rng), warnings
        print(f"  {session['session_id']} try {attempt}: {problems}", flush=True)
        messages += [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": "Rewrite the whole conversation and fix these problems:\n"
                                        + "\n".join(f"- {p}" for p in problems)},
        ]
    if fallback is not None:
        turns, extra = fallback
        return _timestamp(turns, session["date"], rng), [f"unplanned fact kept after {tries} tries: {x}" for x in extra]
    raise RuntimeError(f"{session['session_id']}: could not pass the filters in {tries} tries")


def _timestamp(turns: list[dict], date: str, rng: random.Random) -> list[dict]:
    t = datetime.strptime(date, "%Y-%m-%d") + timedelta(hours=rng.randint(9, 20), minutes=rng.randint(0, 50))
    out = []
    for turn in turns:
        out.append({"role": turn["role"], "content": turn["content"].strip(), "timestamp": t.strftime("%Y-%m-%d %H:%M")})
        t += timedelta(minutes=rng.randint(0, 3))  # starts by 20:50, so 12 turns stay on the same date
    return out


def build_user(script: dict, dialogues: dict[str, list[dict]]) -> dict:
    sessions = []
    for s in script["sessions"]:
        items = [{k: v for k, v in it.items() if k not in SCRIPT_ONLY} for it in s["items"]]
        sessions.append({"session_id": s["session_id"], "date": s["date"], "items": items,
                         "dialogue": dialogues[s["session_id"]]})
    checkpoints = []
    for c in script["checkpoints"]:
        g = gold_at(script["sessions"], c["after_session"], c["now"])
        checkpoints.append({
            "checkpoint_id": c["checkpoint_id"], "after_session": c["after_session"], "now": c["now"],
            "gold_state": g["gold_state"],
            "memory_gold": {
                "must_contain": [fact_sentence(e) for e in g["gold_state"]],
                "must_not_contain": g["stale"] + g["expired"],
                "noise_markers": g["noise"],
            },
            "probes": c["probes"],
        })
    return {"format_version": "0.1", "user_id": script["user_id"], "split": script["split"],
            "persona": {k: v for k, v in script["persona"].items() if k != "background"},
            "sessions": sessions, "checkpoints": checkpoints}


def render_script(script_path: Path, out: Path | None = None, *, config: Path | None = None,
                  model: str = "deepseek-flash", tries: int = 3, rerender: bool = False,
                  check_facts: bool = True) -> tuple[Path, dict[str, list[str]]]:
    script = json.loads(script_path.read_text(encoding="utf-8"))
    out = out or script_path.with_name(script["user_id"] + ".json")
    cache = out.with_name(script["user_id"] + "_render_cache")
    cache.mkdir(parents=True, exist_ok=True)
    cfg = config or ROOT / "config" / "nanobot.local.json"
    key = json.loads(cfg.read_text(encoding="utf-8"))["providers"]["deepseek"]["apiKey"]
    client = OpenAI(api_key=key, base_url="https://api.deepseek.com")
    rng = random.Random(script["user_id"])

    dialogues, warnings = {}, {}
    for s in script["sessions"]:
        sid = s["session_id"]
        f = cache / f"{sid}.json"
        if f.exists() and not rerender:
            cached = json.loads(f.read_text(encoding="utf-8"))
            dlg = cached["dialogue"] if isinstance(cached, dict) else cached   # the pilot cache is a bare list
            if dlg and dlg[0]["timestamp"].startswith(s["date"]) and not check_dialogue(s, dlg):
                dialogues[sid] = dlg
                if isinstance(cached, dict) and cached.get("warnings"):
                    warnings[sid] = cached["warnings"]
                continue
        print(f"[{script['user_id']}] rendering {sid} ({len(s['items'])} phrases)", flush=True)
        dlg, warn = render_session(client, model, script["persona"], s, tries, rng, check_facts=check_facts)
        dialogues[sid] = dlg
        if warn:
            warnings[sid] = warn
        f.write_text(json.dumps({"dialogue": dlg, "warnings": warn}, ensure_ascii=False, indent=1), encoding="utf-8")

    user = build_user(script, dialogues)
    out.write_text(json.dumps(user, ensure_ascii=False, indent=1), encoding="utf-8")
    return out, warnings


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--out")
    ap.add_argument("--config", default=str(ROOT / "config" / "nanobot.local.json"))
    ap.add_argument("--model", default="deepseek-flash")
    ap.add_argument("--tries", type=int, default=4)
    ap.add_argument("--rerender", action="store_true", help="ignore cached sessions")
    ap.add_argument("--no-fact-check", action="store_true", help="skip the LLM check for unplanned personal facts")
    args = ap.parse_args(argv)
    out, warnings = render_script(Path(args.script), Path(args.out) if args.out else None,
                                  config=Path(args.config), model=args.model, tries=args.tries,
                                  rerender=args.rerender, check_facts=not args.no_fact_check)
    print(f"wrote {out}" + (f"; warnings in {len(warnings)} session(s): {warnings}" if warnings else ""))


if __name__ == "__main__":
    sys.exit(main())
