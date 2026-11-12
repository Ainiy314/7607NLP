import json
from types import SimpleNamespace

import pytest

from harness import run_batch


def arguments(tmp_path, systems):
    users = []
    for uid in ("u1", "u2"):
        path = tmp_path / (uid + ".json")
        path.write_text(json.dumps({"user_id": uid}))
        users.append(str(path))
    return SimpleNamespace(users=users, systems=systems, replays=[301, 302], workers=1,
        dream_every=1, rerun=False, dry_run=True, plan_out=str(tmp_path / "plan.json"))


def test_queue_rotates_system_order_and_skips_existing(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, "ROOT", tmp_path)
    args = arguments(tmp_path, ["revise_merge", "curate_mem"])
    jobs = run_batch.build_jobs(args)
    assert [j["system"] for j in jobs[:4]] == ["revise_merge", "curate_mem", "curate_mem", "revise_merge"]
    assert len({(j["system"], j["user_id"], j["replay"]) for j in jobs}) == 8
    done = tmp_path / "runs/revise_merge/u1/r301/result.json"
    done.parent.mkdir(parents=True)
    done.write_text("{}")
    assert len(run_batch.build_jobs(args)) == 7
    args.rerun = True
    assert len(run_batch.build_jobs(args)) == 8


@pytest.mark.asyncio
async def test_dry_run_never_executes_jobs_and_orders_dependencies(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, "ROOT", tmp_path)
    args = arguments(tmp_path, ["truncation:tokens=500", "nanobot_default", "curate_mem"])

    async def forbidden(*a):
        pytest.fail("dry-run launched a job")

    monkeypatch.setattr(run_batch, "run_job", forbidden)
    assert await run_batch.main_async(args) == 0
    plan = json.loads((tmp_path / "plan.json").read_text())
    assert len(plan["jobs"]) == 12
    assert all(j["system"] != "truncation:tokens=500" for j in plan["jobs"][:8])
    args.systems = ["truncation:tokens=500"]
    with pytest.raises(ValueError, match="requires matching"):
        run_batch.build_jobs(args)


def test_invalid_queue_fails_before_execution(tmp_path, monkeypatch):
    monkeypatch.setattr(run_batch, "ROOT", tmp_path)
    args = arguments(tmp_path, ["curate_mem"])
    args.users = [str(tmp_path / "missing.json")]
    with pytest.raises(ValueError, match="No user"):
        run_batch.build_jobs(args)
    args = arguments(tmp_path, ["misspelled_system"])
    with pytest.raises(SystemExit, match="unknown system"):
        run_batch.build_jobs(args)
