"""Memory systems under comparison.

A system decides (1) how memory is maintained after each scripted session and
(2) how a probe question is answered. T3 provides the interface and nanobot's
default pipeline; T4/T11-T14 add the other systems by subclassing.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from nanobot import Nanobot
from nanobot.agent.memory import MemoryStore
from nanobot.agent.tools.registry import ToolRegistry

from harness.runtime import stage
from harness.textutil import count_tokens

MEMORY_FILES = ("USER.md", "memory/MEMORY.md", "SOUL.md")


@dataclass
class RunContext:
    bot: Nanobot
    workspace: Path
    user: dict
    options: dict = field(default_factory=dict)
    session_index: int = 0  # 1-based index of the session just ingested

    def session_key(self, session_id: str) -> str:
        return f"cli:{self.user['user_id']}:{session_id}"


def snapshot_memory(ws: Path) -> dict[str, str]:
    out = {}
    for rel in MEMORY_FILES:
        p = ws / rel
        out[rel] = p.read_text(encoding="utf-8") if p.exists() else ""
    return out


class System:
    name = "base"

    async def setup(self, ctx: RunContext) -> None:
        """Called once before the first session (e.g. install prompt overrides)."""

    async def after_session(self, ctx: RunContext, session: dict) -> dict:
        """Maintain memory after one ingested session. Returns a log entry."""
        raise NotImplementedError

    async def before_checkpoint(self, ctx: RunContext, checkpoint: dict) -> dict:
        """Hook for time-based maintenance (e.g. expiry) before probes. Returns a log entry."""
        return {}

    async def answer(self, ctx: RunContext, prompt: str, key: str) -> str:
        """Answer a probe in a fresh session without tools, so memory is the only source."""
        resp = await ctx.bot._loop.process_direct(
            prompt, session_key=key, ephemeral=True, tools=ToolRegistry(),
        )
        return (resp.content if resp else "") or ""


async def run_dream(ctx: RunContext, planner=None, validator=None, tools_factory=None) -> list[str]:
    """Mirror of cmd_dream (command/builtin.py:386) without the message bus.

    Loops until all unprocessed history is consumed (build_dream_prompt takes <=20 entries).
    Change detection compares file snapshots because harness workspaces have no git,
    which makes MemoryStore.dream_content_diff() always empty.
    """
    loop = ctx.bot._loop
    store = loop.context.memory
    notes: list[str] = []
    while True:
        built = store.build_dream_prompt()
        if built is None:
            break
        prompt, last_cursor = built
        if planner is not None:
            prompt += await planner(ctx, last_cursor)
        before = snapshot_memory(ctx.workspace)
        if validator is not None:
            prompt += ("\n\n## Required edit constraints\nOnly USER.md and memory/MEMORY.md may be edited. "
                       "SOUL.md and skills are read-only. Preserve every still-valid user/project fact, "
                       "including facts about relatives and conditional restrictions. Apply new corrections "
                       "without deleting unrelated facts. Assistant recommendations are not user preferences. "
                       "Read current files before editing; prefer targeted edit_file changes to whole-file rewrites.")
        accepted = False
        for attempt in range(2 if validator is not None else 1):
            resp = await loop.process_direct(
                prompt,
                session_key=MemoryStore.dream_session_key(),
                ephemeral=True,
                tools=tools_factory(ctx, store) if tools_factory else store.build_dream_tools(),
                runtime=loop.dream_runtime(),
            )
            if validator is None:
                accepted = True
                break
            if not MemoryStore.dream_run_completed(resp):
                write_memory(ctx.workspace, before)
                break
            try:
                accepted, reason = await validator(ctx, before, snapshot_memory(ctx.workspace), last_cursor)
            except Exception:
                write_memory(ctx.workspace, before)
                raise
            if accepted:
                break
            write_memory(ctx.workspace, before)
            notes.append(f"edit rejected; restored previous memory: {reason}")
            prompt += "\nPrevious edit rejected and rolled back. Correct this problem: " + reason
        if validator is not None and not accepted:
            notes.append("validation failed; cursor kept")
            break
        changed = snapshot_memory(ctx.workspace) != before
        if MemoryStore.dream_run_completed(resp):
            store.set_last_dream_cursor(last_cursor)
            notes.append("completed" + ("" if changed else ", no changes"))
        else:
            notes.append(f"incomplete ({MemoryStore.dream_incompletion_reason(resp)}); cursor kept")
            break
        store.compact_history()
    return notes


class NanobotDefault(System):
    """Unmodified Consolidator + Dream. Dream runs every `dream_every` sessions (default 1)."""

    name = "nanobot_default"

    async def after_session(self, ctx: RunContext, session: dict) -> dict:
        sid = session["session_id"]
        with stage("compact", sid):
            await ctx.bot.runtime.compact_session(ctx.session_key(sid))
        every = int(ctx.options.get("dream_every", 1))
        is_last = ctx.session_index == len(ctx.user["sessions"])
        if ctx.session_index % every == 0 or is_last or sid in ctx.options.get("checkpoint_sessions", ()):
            with stage("dream", sid):
                return {"dream": await run_dream(ctx)}
        return {"dream": ["skipped (cadence)"]}


class PromptOnly(NanobotDefault):
    """Original maintenance/answering; only archive and Dream instructions change."""

    name = "prompt_only"

    async def setup(self, ctx: RunContext) -> None:
        from harness.prompt_only import setup_prompts
        setup_prompts(ctx)


# ---------------------------------------------------------------------------- T4 baselines
#
# All baselines expose their memory through the same channel as nanobot: USER.md is a
# bootstrap file and MEMORY.md is appended to the system prompt (context.py:86-118).
# Empty files are skipped by nanobot (context.py:201), so clearing a file removes it.


# The order in which nanobot places memory files in the system prompt: SOUL.md and
# USER.md are bootstrap files (context.py:77), MEMORY.md follows (context.py:112).
# Dream also writes user preferences into SOUL.md, so all three count as memory.
PROMPT_ORDER = ("SOUL.md", "USER.md", "memory/MEMORY.md")


def write_memory(ws: Path, files: dict[str, str]) -> None:
    """Write every memory file (missing keys become empty). newline='' keeps LF on Windows."""
    for rel in PROMPT_ORDER:
        path = ws / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(files.get(rel, ""), encoding="utf-8", newline="")


def joined(files: dict[str, str]) -> str:
    return "\n\n".join(files[r] for r in PROMPT_ORDER if files.get(r, "").strip())


class AppendOnly(System):
    """Consolidator summaries accumulate in history.jsonl; Dream never runs.

    At each checkpoint the full archive is written to MEMORY.md, so the answering
    model sees every summary that has been produced so far.
    """

    name = "append_only"

    async def after_session(self, ctx: RunContext, session: dict) -> dict:
        sid = session["session_id"]
        with stage("compact", sid):
            await ctx.bot.runtime.compact_session(ctx.session_key(sid))
        return {}

    async def before_checkpoint(self, ctx: RunContext, checkpoint: dict) -> dict:
        store = ctx.bot._loop.context.memory
        entries = store.read_unprocessed_history(since_cursor=0)
        text = "# Conversation archive\n\n" + "\n\n".join(
            f"[{e['timestamp']}]\n{e['content']}" for e in entries)
        write_memory(ctx.workspace, {"memory/MEMORY.md": text})
        return {"archive_entries": len(entries)}


class FullContext(System):
    """No memory system: every dialogue up to the checkpoint is placed in the prompt."""

    name = "full_context"

    async def after_session(self, ctx: RunContext, session: dict) -> dict:
        return {}

    async def before_checkpoint(self, ctx: RunContext, checkpoint: dict) -> dict:
        parts = ["# Previous conversations with the user"]
        for s in ctx.user["sessions"][: ctx.session_index]:
            lines = [f"## Session {s['session_id']} ({s['date']})"]
            lines += [f"{m['role'].capitalize()}: {m['content']}" for m in s["dialogue"]]
            parts.append("\n".join(lines))
        write_memory(ctx.workspace, {"memory/MEMORY.md": "\n\n".join(parts)})
        return {"sessions_included": ctx.session_index}


class DerivedFromDefault(System):
    """Baselines that post-process nanobot_default's memory instead of maintaining their own.

    They read memory_<checkpoint>.json from the default run with the same user and
    replay, so they add no Consolidator or Dream cost and differ from the default
    only in the transformation applied before probing.
    """

    source_system = "nanobot_default"

    def __init__(self, **params: str):
        self.params = params

    async def after_session(self, ctx: RunContext, session: dict) -> dict:
        return {}

    def source_memory(self, ctx: RunContext, checkpoint: dict) -> dict[str, str]:
        src = (Path(ctx.options["runs_root"]) / self.source_system / ctx.user["user_id"]
               / f"r{ctx.options['replay']}" / f"memory_{checkpoint['checkpoint_id']}.json")
        if not src.exists():
            raise FileNotFoundError(f"{self.name} needs the default run first: {src}")
        return json.loads(src.read_text(encoding="utf-8"))

    def budget(self, source: dict[str, str]) -> tuple[str, int]:
        """Return (unit, limit). Params: chars=N | tokens=N | ratio=R (of source tokens)."""
        if "chars" in self.params:
            return "chars", int(self.params["chars"])
        if "tokens" in self.params:
            return "tokens", int(self.params["tokens"])
        ratio = float(self.params.get("ratio", 0.5))
        return "tokens", max(1, int(ratio * count_tokens(joined(source))))


def _measure(unit: str, text: str) -> int:
    return len(text) if unit == "chars" else count_tokens(text)


class Truncation(DerivedFromDefault):
    """Cut nanobot_default's memory to a budget.

    Ordering rule: files are kept in the order nanobot places them in the system prompt
    (SOUL.md, USER.md, memory/MEMORY.md); lines are kept from the top while the running
    total fits, so entries are never cut mid-line. Headings left without content at the
    end of a file are dropped.
    """

    name = "truncation"

    async def before_checkpoint(self, ctx: RunContext, checkpoint: dict) -> dict:
        src = self.source_memory(ctx, checkpoint)
        unit, limit = self.budget(src)
        used, kept, full = 0, {}, True
        for rel in PROMPT_ORDER:
            out: list[str] = []
            for line in src.get(rel, "").splitlines(keepends=True):
                size = _measure(unit, line)
                if not full or used + size > limit:
                    full = False
                    break
                out.append(line)
                used += size
            while out and (out[-1].lstrip().startswith("#") or not out[-1].strip()):
                out.pop()
            kept[rel] = "".join(out)
        write_memory(ctx.workspace, kept)
        return {"unit": unit, "limit": limit,
                "source_size": _measure(unit, "".join(src.get(r, "") for r in PROMPT_ORDER)),
                "kept_size": _measure(unit, "".join(kept.values())),
                "truncated": not full}


SUMMARY_PROMPT = """Below is an assistant's long-term memory about a user.
Rewrite it as a concise summary of at most {limit} tokens. Keep the information most
useful for helping this user in future conversations. Output only the summary.

{memory}"""


class Summarization(DerivedFromDefault):
    """Condense nanobot_default's memory with one generic, length-targeted LLM call.

    No relation classification or validity metadata: this tests whether ordinary
    summarization achieves the same size reduction as explicit curation.
    """

    name = "summarization"

    async def before_checkpoint(self, ctx: RunContext, checkpoint: dict) -> dict:
        src = self.source_memory(ctx, checkpoint)
        unit, limit = self.budget(src)
        if unit == "chars":
            limit = max(1, limit // 4)  # the prompt asks for tokens
        source = joined(src)
        loop = ctx.bot._loop
        with stage("summarize", checkpoint["checkpoint_id"]):
            resp = await loop.provider.chat_with_retry(
                messages=[{"role": "user", "content": SUMMARY_PROMPT.format(limit=limit, memory=source)}],
                model=loop.model,
            )
        summary = (resp.content or "").strip()
        write_memory(ctx.workspace, {"memory/MEMORY.md": summary})  # replaces all three files
        return {"limit_tokens": limit, "source_tokens": count_tokens(source),
                "summary_tokens": count_tokens(summary), "finish": resp.finish_reason}


from harness.revise_merge import ReviseMerge
from harness.curate_mem import CurateMem
from harness.revise_evidence import ReviseMergeEvidence
from harness.incremental_memory import IncrementalMemory
from harness.atomic_system import AtomicMemorySystem
from harness.ablations import ReviseMergeOverwrite, CurateMemNoSelection


SYSTEMS: dict[str, type[System]] = {
    cls.name: cls for cls in (NanobotDefault, PromptOnly, AppendOnly, FullContext, Truncation, Summarization,
                            ReviseMerge, ReviseMergeEvidence, IncrementalMemory, AtomicMemorySystem, CurateMem, ReviseMergeOverwrite, CurateMemNoSelection)
}


def make_system(spec: str) -> System:
    """'truncation:ratio=0.5' -> Truncation(ratio='0.5'); 'nanobot_default' -> NanobotDefault()."""
    name, _, arg = spec.partition(":")
    if name not in SYSTEMS:
        raise SystemExit(f"unknown system {name!r}; choose from {sorted(SYSTEMS)}")
    params = dict(kv.split("=", 1) for kv in arg.split(",") if kv)
    cls = SYSTEMS[name]
    system = cls(**params) if issubclass(cls, DerivedFromDefault) else cls()
    system.name = spec
    return system
