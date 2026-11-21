"""Process-wide instrumentation for one harness run: simulated clock and token ledger.

Both patch nanobot globals, so each (user, system, replay) run must live in its own
process. run_batch.py takes care of that.
"""
from __future__ import annotations

import contextvars
import asyncio
import json
import os
from pathlib import Path
from datetime import datetime as _real_datetime

import nanobot.agent.memory as nb_memory
from nanobot.providers.base import LLMProvider
from nanobot.runtime_context import RuntimeContextBlock, wrap_runtime_context_lines

# ------------------------------------------------------------------ simulated clock
_SIM_NOW: _real_datetime = _real_datetime(2026, 1, 1, 9, 0)


class _SimDatetime(_real_datetime):
    @classmethod
    def now(cls, tz=None):
        return _SIM_NOW if tz is None else _SIM_NOW.replace(tzinfo=tz)


def install_clock() -> None:
    """history.jsonl timestamps come from datetime.now() in nanobot.agent.memory (memory.py:300)."""
    nb_memory.datetime = _SimDatetime


def set_clock(date_str: str, hhmm: str = "23:00") -> None:
    global _SIM_NOW
    _SIM_NOW = _real_datetime.strptime(f"{date_str} {hhmm}", "%Y-%m-%d %H:%M")


def sim_now() -> _real_datetime:
    return _SIM_NOW


async def clock_context_provider(_ctx) -> RuntimeContextBlock:
    """nanobot does not put the date in prompts by default; inject the simulated one."""
    line = f"Current date and time: {_SIM_NOW:%Y-%m-%d %H:%M} (Asia/Hong_Kong)"
    return RuntimeContextBlock(source="sim_clock", content=wrap_runtime_context_lines([line]))


# ------------------------------------------------------------------ token ledger
STAGE: contextvars.ContextVar[str] = contextvars.ContextVar("stage", default="other")
TAG: contextvars.ContextVar[str] = contextvars.ContextVar("tag", default="")
LEDGER: list[dict] = []
_LEDGER_PATH = None
_FATAL_PROVIDER_ERROR = None
_orig_observe = LLMProvider._observe_llm_call
_orig_safe_chat = LLMProvider._safe_chat
_orig_safe_stream = LLMProvider._safe_chat_stream
_BUDGET = None
_BUDGET_LOCK = None


async def _budgeted_chat(self, **kwargs):
    return await _budgeted_call(_orig_safe_chat, self, kwargs)


async def _budgeted_stream(self, **kwargs):
    return await _budgeted_call(_orig_safe_stream, self, kwargs)


async def _budgeted_call(original, provider, kwargs):
    if _BUDGET is None:
        return await original(provider, **kwargs)
    # Serialize physical attempts, including provider retries, under a budget.
    async with _BUDGET_LOCK:
        _BUDGET.before(kwargs.get('model') or provider.get_default_model())
        return await original(provider, **kwargs)


def install_budget(prices=None, limit=None, max_calls=None, path=None):
    global _BUDGET, _BUDGET_LOCK
    from harness.budget import UsageBudget
    _BUDGET = UsageBudget(prices, limit, max_calls, path) if limit is not None or max_calls is not None else None
    _BUDGET_LOCK = asyncio.Lock() if _BUDGET else None
    LLMProvider._safe_chat = _budgeted_chat
    LLMProvider._safe_chat_stream = _budgeted_stream
    if _BUDGET:
        _BUDGET.save()


def _observe(self, response, kwargs, **kw):
    global _FATAL_PROVIDER_ERROR
    u = response.usage
    LEDGER.append({
        "stage": STAGE.get(),
        "tag": TAG.get(),
        "model": kwargs.get("model") or self.get_default_model(),
        "reasoning_effort": kwargs.get("reasoning_effort"),
        "curate_economy": os.environ.get("CURATE_ECONOMY") == "1",
        "ok": response.finish_reason not in {"error", "cancelled"},
        "finish": response.finish_reason,
        "error_status": response.error_status_code,
        "input": getattr(u, "input_tokens", 0) or 0,
        "output": getattr(u, "output_tokens", 0) or 0,
        "cache_read": getattr(u, "cache_read_tokens", 0) or 0,
    })
    if STAGE.get() == 'probe':
        from harness.prompt_accounting import current_components
        LEDGER[-1]['prompt_components'] = current_components()
    if _LEDGER_PATH is not None:
        with _LEDGER_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(LEDGER[-1]) + "\n")
    if _BUDGET is not None:
        _BUDGET.observe(LEDGER[-1])
    if response.error_status_code == 402:
        _FATAL_PROVIDER_ERROR = "Provider returned HTTP 402: account balance/payment required"
        if _LEDGER_PATH is not None:
            (_LEDGER_PATH.parent / "provider_error.json").write_text(json.dumps(dict(
                status=402, stage=STAGE.get(), tag=TAG.get(), message=_FATAL_PROVIDER_ERROR)), encoding="utf-8")
    return _orig_observe(self, response, kwargs, **kw)


def install_ledger(path=None) -> None:
    """Every provider call passes through LLMProvider._observe_llm_call (providers/base.py:524)."""
    global _LEDGER_PATH, _FATAL_PROVIDER_ERROR
    _FATAL_PROVIDER_ERROR = None
    _LEDGER_PATH = Path(path) if path is not None else None
    LLMProvider._observe_llm_call = _observe
    from harness.prompt_accounting import install
    install()


def raise_if_unavailable():
    if _FATAL_PROVIDER_ERROR:
        raise RuntimeError(_FATAL_PROVIDER_ERROR)
    if _BUDGET is not None:
        _BUDGET.check()


class stage:
    """with stage("dream", tag="s03"): ... labels all model calls inside the block."""

    def __init__(self, name: str, tag: str = ""):
        self.name, self.tag = name, tag

    def __enter__(self):
        self._t1 = STAGE.set(self.name)
        self._t2 = TAG.set(self.tag)
        if self.name == 'probe':
            from harness.prompt_accounting import begin_probe
            self._prompt_token = begin_probe(self.tag)

    def __exit__(self, *exc):
        if self.name == 'probe':
            from harness.prompt_accounting import end_probe
            end_probe(self._prompt_token)
        STAGE.reset(self._t1)
        TAG.reset(self._t2)


def summarize_ledger() -> dict:
    out: dict = {}
    for r in LEDGER:
        key = r["stage"]
        t = out.setdefault(key, {"calls": 0, "failed_calls": 0, "input": 0,
                                 "output": 0, "cache_read": 0})
        if r["ok"]:
            t["calls"] += 1
        else:
            t["failed_calls"] += 1
        t["input"] += r["input"]
        t["output"] += r["output"]
        t["cache_read"] += r["cache_read"]
    return out
