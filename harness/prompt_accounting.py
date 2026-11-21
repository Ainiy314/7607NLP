"""Observe injected memory bodies without altering prompts or storing their text.

Only system-prompt proxy tokens are decomposed. API input/output remain separate;
there is no exact allocation of API billing tokens to substrings.
"""
from contextvars import ContextVar
from pathlib import Path

import nanobot.agent.context as context
from harness.textutil import count_tokens

_SOURCES = ContextVar('prompt_accounting_sources', default=None)
_COMPONENTS = ContextVar('prompt_accounting_components', default=None)
_record = context.record_source
_build = context.ContextBuilder.build_system_prompt


def decompose(text, bodies):
    remainder = text
    for body in bodies:
        if body:
            if body not in remainder:
                return None
            remainder = remainder.replace(body, '', 1)
    full, without = count_tokens(text), count_tokens(remainder)
    return dict(system_proxy_tokens=full, system_without_memory_proxy_tokens=without,
        memory_marginal_proxy_tokens=full - without,
        method='count_tokens(full system) minus count_tokens(system with loaded memory bodies removed); '
               'cl100k or textutil fallback, headers retained; not API billing tokens')


def _record_source(path, content, *args, **kwargs):
    sources = _SOURCES.get()
    if sources is not None and kwargs.get('loaded', True) and content:
        p = Path(path)
        if p.name in ('USER.md', 'SOUL.md') or p.as_posix().endswith('/memory/MEMORY.md'):
            sources[str(p)] = content
    return _record(path, content, *args, **kwargs)


def _build_system(self, *args, **kwargs):
    from harness.runtime import STAGE, TAG
    if STAGE.get() != 'probe':
        return _build(self, *args, **kwargs)
    bodies = {}
    token = _SOURCES.set(bodies)
    try:
        text = _build(self, *args, **kwargs)
        slot = _COMPONENTS.get()
        if slot is not None and slot['tag'] == TAG.get():
            slot['components'] = decompose(text, list(bodies.values()))
        return text
    finally:
        _SOURCES.reset(token)


def current_components():
    from harness.runtime import STAGE, TAG
    current = _COMPONENTS.get()
    return current['components'] if STAGE.get() == 'probe' and current and current['tag'] == TAG.get() else None


def begin_probe(tag):
    # Contexts copied to the prompt worker share this per-probe holder. Setting a
    # ContextVar inside the worker would not propagate back to the provider task.
    return _COMPONENTS.set(dict(tag=tag, components=None))


def end_probe(token):
    _COMPONENTS.reset(token)


def install():
    context.record_source = _record_source
    context.ContextBuilder.build_system_prompt = _build_system
