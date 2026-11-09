"""Memory systems under comparison.

A system decides (1) how memory is maintained after each scripted session and
(2) how a probe question is answered. T3 provides the interface and nanobot's
default pipeline; T4/T11-T14 add the other systems by subclassing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from nanobot import Nanobot
from nanobot.agent.memory import MemoryStore
from nanobot.agent.tools.registry import ToolRegistry

from harness.runtime import stage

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


async def run_dream(ctx: RunContext) -> list[str]:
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
        before = snapshot_memory(ctx.workspace)
        resp = await loop.process_direct(
            prompt,
            session_key=MemoryStore.dream_session_key(),
            ephemeral=True,
            tools=store.build_dream_tools(),
            runtime=loop.dream_runtime(),
        )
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


SYSTEMS: dict[str, type[System]] = {
    NanobotDefault.name: NanobotDefault,
}
