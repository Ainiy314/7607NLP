import nanobot.agent.context as context
import asyncio
import pytest

from harness import prompt_accounting as pa, runtime
from harness.evaluate import prompt_component_summary


def test_actual_system_prompt_is_unchanged_and_only_loaded_memory_is_counted(tmp_path, monkeypatch):
    monkeypatch.setattr(context, 'record_source', context.record_source)
    monkeypatch.setattr(context.ContextBuilder, 'build_system_prompt', context.ContextBuilder.build_system_prompt)
    (tmp_path/'USER.md').write_text('User likes concise answers.', encoding='utf-8')
    (tmp_path/'SOUL.md').write_text('Custom persona instructions.', encoding='utf-8')
    (tmp_path/'memory').mkdir()
    (tmp_path/'memory/MEMORY.md').write_text('Current employer is Example.', encoding='utf-8')
    builder = context.ContextBuilder(tmp_path)
    baseline = pa._build(builder)
    pa.install()
    with runtime.stage('probe', 'p1'):
        built = builder.build_system_prompt()
        components = pa.current_components()
        assert built == baseline
        assert components['memory_marginal_proxy_tokens'] > 0
        assert components['system_proxy_tokens'] == (components['system_without_memory_proxy_tokens']
            + components['memory_marginal_proxy_tokens'])
    with runtime.stage('probe', 'p2'):
        assert pa.current_components() is None  # no prior probe leakage
    assert pa.current_components() is None


def test_repeated_bodies_are_counted_per_actual_injection_and_missing_body_abstains():
    c = pa.decompose('same body / same body / fixed', ['same body', 'same body'])
    assert c['system_without_memory_proxy_tokens'] == pa.count_tokens(' /  / fixed')
    assert pa.decompose('unrelated', ['missing']) is None


def test_historical_or_partial_components_are_not_extrapolated():
    c = dict(system_proxy_tokens=10, system_without_memory_proxy_tokens=6, memory_marginal_proxy_tokens=4)
    result = prompt_component_summary([dict(stage='probe', prompt_components=c), dict(stage='probe')])
    assert result['coverage'] == .5 and result['memory_marginal_proxy_tokens_mean'] is None
    full = prompt_component_summary([dict(stage='probe', prompt_components=c)])
    assert full['memory_marginal_proxy_tokens_mean'] == 4


@pytest.mark.asyncio
async def test_actual_prompt_worker_returns_accounting_to_provider_context(tmp_path, monkeypatch):
    from nanobot.agent.runner import AgentRunner
    monkeypatch.setattr(context, 'record_source', context.record_source)
    monkeypatch.setattr(context.ContextBuilder, 'build_system_prompt', context.ContextBuilder.build_system_prompt)
    (tmp_path / 'USER.md').write_text('User prefers concise answers.\n', encoding='utf-8')
    builder = context.ContextBuilder(tmp_path)
    baseline = pa._build(builder)
    pa.install()
    with runtime.stage('probe', 'threaded-probe'):
        built = await AgentRunner().prepare_prompt(builder.build_system_prompt)
        assert built == baseline
        assert pa.current_components()['memory_marginal_proxy_tokens'] > 0
    assert pa.current_components() is None


@pytest.mark.asyncio
async def test_parallel_prompt_workers_keep_probe_accounting_isolated(tmp_path, monkeypatch):
    from nanobot.agent.runner import AgentRunner
    monkeypatch.setattr(context, 'record_source', context.record_source)
    monkeypatch.setattr(context.ContextBuilder, 'build_system_prompt', context.ContextBuilder.build_system_prompt)
    pa.install()

    async def probe(tag, text):
        workspace = tmp_path / tag
        workspace.mkdir()
        (workspace / 'USER.md').write_text(text, encoding='utf-8')
        builder = context.ContextBuilder(workspace)
        with runtime.stage('probe', tag):
            await AgentRunner().prepare_prompt(builder.build_system_prompt)
            first = dict(pa.current_components())
            await asyncio.sleep(0)
            assert pa.current_components() == first
            return first

    short, long = await asyncio.gather(probe('short', 'Concise.'), probe('long', 'A long user preference. ' * 100))
    assert long['memory_marginal_proxy_tokens'] > short['memory_marginal_proxy_tokens']
    assert pa.current_components() is None
