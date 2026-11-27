import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from harness import runtime, run_batch
from harness.budget import BudgetStop, UsageBudget
from nanobot.providers.base import LLMProvider, LLMResponse

PRICES = {'models': {'test': {'peak': {'input_cache_miss': 1, 'output': 2}}}}


@pytest.fixture(autouse=True)
def isolate(monkeypatch):
    for name, value in [('_BUDGET', None), ('_BUDGET_LOCK', None), ('LEDGER', []),
                         ('_LEDGER_PATH', None), ('_FATAL_PROVIDER_ERROR', None)]:
        monkeypatch.setattr(runtime, name, value)
    for name in ('_safe_chat', '_safe_chat_stream', '_observe_llm_call'):
        monkeypatch.setattr(LLMProvider, name, getattr(LLMProvider, name))


@pytest.mark.parametrize('limit', [0, -1, float('inf'), float('nan')])
def test_invalid_dollar_threshold_rejected(limit):
    with pytest.raises(ValueError):
        UsageBudget(PRICES, limit)


@pytest.mark.parametrize('count', [0, -1, 1.5, True])
def test_invalid_response_limit_rejected(count):
    with pytest.raises(ValueError):
        UsageBudget(PRICES, max_calls=count)


def test_threshold_crossing_stops_next_call_and_retains_record(tmp_path):
    path = tmp_path / 'budget.json'
    budget = UsageBudget(PRICES, .0001, path=path)
    budget.before('test')
    budget.observe(dict(model='test', input=200, output=10))
    assert budget.spent == pytest.approx(.00022)
    with pytest.raises(BudgetStop):
        budget.before('test')
    saved = json.loads(path.read_text())
    assert saved['observed_responses'] == 1 and saved['stop_reason']


def test_budget_status_replaces_the_file_without_opening_it_for_writing(tmp_path, monkeypatch):
    path = tmp_path / 'budget.json'
    budget = UsageBudget(PRICES, max_calls=5, path=path)
    budget.save()
    original_open = Path.open

    def avoid_direct_overwrite(self, mode='r', *args, **kwargs):
        if self == path and 'w' in mode:
            raise OSError(22, 'Invalid argument')
        return original_open(self, mode, *args, **kwargs)

    monkeypatch.setattr(Path, 'open', avoid_direct_overwrite)
    budget.observe(dict(model='test', input=200, output=10))
    assert json.loads(path.read_text())['observed_responses'] == 1


def test_budget_status_retries_a_transient_windows_replace_error(tmp_path, monkeypatch):
    path = tmp_path / 'budget.json'
    budget = UsageBudget(PRICES, max_calls=5, path=path)
    original_replace = Path.replace
    attempted = []

    def replace_with_one_lock(self, target):
        attempted.append(target)
        if len(attempted) == 1:
            error = PermissionError('simulated Windows file lock')
            error.winerror = 5
            raise error
        return original_replace(self, target)

    monkeypatch.setattr(Path, 'replace', replace_with_one_lock)
    budget.save()
    assert attempted == [path, path]
    assert json.loads(path.read_text())['max_calls'] == 5


def test_unknown_price_blocks_before_any_usage():
    budget = UsageBudget(PRICES, max_calls=5)
    with pytest.raises(BudgetStop, match='price'):
        budget.before('unpriced')
    assert budget.calls == 0


class FakeProvider(LLMProvider):
    def __init__(self, error=False):
        super().__init__(provider_name='fake')
        self.attempts = 0
        self.error = error

    def get_default_model(self):
        return 'test'

    async def chat(self, **kwargs):
        self.attempts += 1
        return LLMResponse(content='test', finish_reason='error' if self.error else 'stop',
            error_kind='connection' if self.error else None,
            usage=SimpleNamespace(input_tokens=100, output_tokens=10, cache_read_tokens=0))


@pytest.mark.asyncio
async def test_real_provider_retry_path_cannot_bypass_response_limit(tmp_path, monkeypatch):
    runtime.install_ledger(tmp_path / 'ledger.jsonl')
    runtime.install_budget(PRICES, max_calls=1, path=tmp_path / 'budget.json')
    provider = FakeProvider(error=True)
    async def no_sleep(*args, **kwargs):
        pass
    monkeypatch.setattr(provider, '_sleep_with_heartbeat', no_sleep)
    with pytest.raises(BudgetStop):
        await provider.chat_with_retry(messages=[{'role': 'user', 'content': 'test'}], model='test')
    assert provider.attempts == 1
    assert len(runtime.LEDGER) == 1 and runtime.LEDGER[0]['ok'] is False
    assert runtime._BUDGET.spent == pytest.approx(.00012)


@pytest.mark.asyncio
async def test_concurrent_attempts_and_stream_share_the_same_allowance(tmp_path, monkeypatch):
    runtime.install_ledger(tmp_path / 'ledger.jsonl')
    async def fake_stream(provider, **kwargs):
        return await runtime._orig_safe_chat(provider, **kwargs)
    monkeypatch.setattr(runtime, '_orig_safe_stream', fake_stream)
    runtime.install_budget(PRICES, max_calls=1)
    provider = FakeProvider()
    result = await asyncio.gather(provider._safe_chat(model='test'),
        provider._safe_chat_stream(model='test'), return_exceptions=True)
    assert provider.attempts == 1
    assert sum(isinstance(r, BudgetStop) for r in result) == 1


@pytest.mark.asyncio
async def test_disabled_budget_preserves_provider_results():
    runtime.install_budget()
    provider = FakeProvider()
    response = await provider._safe_chat(model='test')
    assert response.content == 'test' and provider.attempts == 1


@pytest.mark.asyncio
async def test_batch_passes_remaining_allowance_and_stops_later_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, 'ROOT', tmp_path)
    seen = []
    async def fake_job(sem, job, extra):
        seen.append(extra)
        p = tmp_path / 'runs' / job['system'] / job['user_id'] / 'r1/ledger.jsonl'
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps(dict(model='test', input=60, output=0)))
        return job, 0
    monkeypatch.setattr(run_batch, 'run_job', fake_job)
    args = SimpleNamespace(budget_usd=.0001, max_calls=10, dream_every=1, plan_out=str(tmp_path/'plan.json'))
    jobs = [dict(system='nanobot_default', user_id=f'u{i}', replay=1) for i in range(3)]
    assert await run_batch.run_budgeted(jobs, args, PRICES, tmp_path/'prices.json') == 1
    assert len(seen) == 2  # second completed response crosses the threshold
    assert float(seen[1][seen[1].index('--budget-usd')+1]) == pytest.approx(.00004)
    report = json.loads((tmp_path/'batch_budget_status.json').read_text())
    assert report['observed_responses'] == 2 and report['stop_reason']


@pytest.mark.asyncio
async def test_batch_child_failure_stops_without_starting_next_job(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, 'ROOT', tmp_path)
    seen = []
    async def fake_job(sem, job, extra):
        seen.append(job)
        return job, 3
    monkeypatch.setattr(run_batch, 'run_job', fake_job)
    args = SimpleNamespace(budget_usd=1, max_calls=None, dream_every=1, plan_out=str(tmp_path/'plan.json'))
    jobs = [dict(system='nanobot_default', user_id='u', replay=1)] * 2
    assert await run_batch.run_budgeted(jobs, args, PRICES, tmp_path/'prices.json') == 1
    assert len(seen) == 1


@pytest.mark.asyncio
async def test_guarded_preview_never_launches_jobs(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, 'ROOT', tmp_path)
    user = tmp_path/'u.json'
    user.write_text(json.dumps({'user_id': 'u'}))
    prices = tmp_path/'prices.json'
    prices.write_text(json.dumps(PRICES))
    args = SimpleNamespace(users=[str(user)], systems=['nanobot_default'], replays=[1], workers=1,
        dream_every=1, rerun=False, dry_run=True, plan_out=str(tmp_path/'plan.json'),
        budget_usd=1, max_calls=10, prices=str(prices))
    async def forbidden(*args):
        pytest.fail('Budgeted dry-run launched a child')
    monkeypatch.setattr(run_batch, 'run_job', forbidden)
    assert await run_batch.main_async(args) == 0
    args.workers = 2
    with pytest.raises(ValueError, match='workers=1'):
        await run_batch.main_async(args)


def test_guarded_batch_refuses_existing_partial_replay(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, 'ROOT', tmp_path)
    user = tmp_path/'u.json'
    user.write_text(json.dumps({'user_id': 'u'}))
    existing = tmp_path/'runs/nanobot_default/u/r1'
    existing.mkdir(parents=True)
    marker = existing/'ledger.jsonl'
    marker.write_text('previous paid evidence')
    args = SimpleNamespace(users=[str(user)], systems=['nanobot_default'], replays=[1], workers=1,
        dream_every=1, rerun=False, budget_usd=1)
    with pytest.raises(ValueError, match='fresh replay'):
        run_batch.build_jobs(args)
    assert marker.read_text() == 'previous paid evidence'
