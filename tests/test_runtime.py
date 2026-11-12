import json
from types import SimpleNamespace

from harness import runtime
import pytest


def test_ledger_persists_success_and_failure_before_run_finishes(tmp_path, monkeypatch):
    path = tmp_path / "ledger.jsonl"
    monkeypatch.setattr(runtime, "_LEDGER_PATH", path)
    monkeypatch.setattr(runtime, "LEDGER", [])
    monkeypatch.setattr(runtime, "_orig_observe", lambda *args, **kwargs: None)
    for finish in ("stop", "error"):
        response = SimpleNamespace(usage=SimpleNamespace(input_tokens=7, output_tokens=2),
                                   finish_reason=finish, error_status_code=None)
        with runtime.stage("candidate_recover", "2"):
            runtime._observe(None, response, {"model": "test"})
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        assert len(rows) == len(runtime.LEDGER)
    assert [r["ok"] for r in rows] == [True, False]
    assert all(r["stage"] == "candidate_recover" and r["tag"] == "2" for r in rows)


def test_payment_failure_is_recorded_and_stops_at_run_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "_LEDGER_PATH", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(runtime, "LEDGER", [])
    monkeypatch.setattr(runtime, "_FATAL_PROVIDER_ERROR", None)
    monkeypatch.setattr(runtime, "_orig_observe", lambda *args, **kwargs: None)
    response = SimpleNamespace(usage=None, finish_reason="error", error_status_code=402)
    runtime._observe(None, response, {"model": "test"})
    assert json.loads((tmp_path / "provider_error.json").read_text())["status"] == 402
    assert len((tmp_path / "ledger.jsonl").read_text().splitlines()) == 1
    with pytest.raises(RuntimeError, match="402"):
        runtime.raise_if_unavailable()


@pytest.mark.asyncio
async def test_relation_plan_does_not_semantically_retry_payment_failure(monkeypatch):
    from harness.revise_merge import request_plan
    monkeypatch.setattr(runtime, "_FATAL_PROVIDER_ERROR", None)
    calls = []

    async def chat(**kwargs):
        calls.append(kwargs)
        runtime._FATAL_PROVIDER_ERROR = "HTTP 402 payment required"
        return SimpleNamespace(finish_reason="error", content="Insufficient Balance")

    loop = SimpleNamespace(provider=SimpleNamespace(chat_with_retry=chat), model="test")
    with pytest.raises(RuntimeError, match="402"):
        await request_plan(loop, [], "Classify")
    assert len(calls) == 1

@pytest.mark.asyncio
async def test_economy_only_changes_curate_relation_effort(monkeypatch):
    from harness.revise_merge import request_plan
    monkeypatch.setenv('CURATE_ECONOMY', '1')
    monkeypatch.setattr(runtime, '_FATAL_PROVIDER_ERROR', None)
    efforts = []
    async def chat(**kwargs):
        efforts.append(kwargs['reasoning_effort'])
        return SimpleNamespace(finish_reason='stop', content='[]')
    loop = SimpleNamespace(provider=SimpleNamespace(chat_with_retry=chat), model='test')
    with runtime.stage('curate_relation', '1'):
        await request_plan(loop, [], '')
    with runtime.stage('revise_plan', '1'):
        await request_plan(loop, [], '')
    assert efforts == ['none', 'low']
