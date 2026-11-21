"""Run many (user, system, replay) jobs in parallel, one process per job.

    .venv/Scripts/python -m harness.run_batch --users data/samples/*.json \
        --systems nanobot_default --replays 1 2 --workers 4

Each job runs harness.run_user in its own process because the simulated clock and the
token ledger patch process-wide state. Jobs whose result.json already exists are skipped,
so an interrupted batch can simply be restarted. Logs go to runs/_logs/.
"""
from __future__ import annotations

import argparse
import asyncio
import glob
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# These post-process nanobot_default runs, so they go in a second phase.
DERIVED = {"truncation", "summarization"}


def run_dir_name(spec: str) -> str:
    return spec.replace(":", "__").replace(",", "_")


async def run_job(sem: asyncio.Semaphore, job: dict, extra: list[str]) -> tuple[dict, int]:
    async with sem:
        log_dir = ROOT / "runs" / "_logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log = log_dir / f"{run_dir_name(job['system'])}__{job['user_id']}__r{job['replay']}.log"
        cmd = [sys.executable, "-m", "harness.run_user", "--user", job["user"],
               "--system", job["system"], "--replay", str(job["replay"]), "--overwrite", *extra]
        t0 = time.monotonic()
        with open(log, "w", encoding="utf-8") as fh:
            proc = await asyncio.create_subprocess_exec(*cmd, cwd=ROOT, stdout=fh, stderr=fh)
            code = await proc.wait()
        status = "ok" if code == 0 else f"FAILED (exit {code}, see {log})"
        print(f"{job['system']} {job['user_id']} r{job['replay']}: {status} "
              f"[{time.monotonic() - t0:.0f}s]", flush=True)
        return job, code


async def main_async(args: argparse.Namespace) -> int:
    budget_usd, max_calls = getattr(args, 'budget_usd', None), getattr(args, 'max_calls', None)
    guarded = budget_usd is not None or max_calls is not None
    prices_path = Path(getattr(args, 'prices', ROOT / 'config/prices.json'))
    if guarded:
        from harness.budget import UsageBudget
        prices = json.loads(prices_path.read_text(encoding='utf-8'))
        UsageBudget(prices, budget_usd, max_calls)
        if args.workers != 1 or args.rerun:
            raise ValueError('Budgeted batches require workers=1 and no --rerun')
    jobs = build_jobs(args)
    phases = [[j for j in jobs if (j["system"].partition(":")[0] in DERIVED) == phase]
              for phase in (False, True)]
    plan = {"dry_run": args.dry_run, "workers": args.workers,
            "dream_every": args.dream_every, "jobs": [j for batch in phases for j in batch],
            "budget_usd": budget_usd, "max_calls": max_calls,
            "budget_note": 'Observed uncached peak stop threshold, not invoice hard cap; one response may cross it.',
            "note": "Submission order interleaves systems; derived baselines follow their source phase. "
                    "Use workers=1 for strictly sequential execution. No cost estimate implied."}
    if args.plan_out:
        destination = Path(args.plan_out)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.dry_run:
        print(json.dumps(plan, ensure_ascii=False, indent=2))
        return 0
    if guarded:
        return await run_budgeted(plan['jobs'], args, prices, prices_path)
    print(f"{len(jobs)} job(s) to run with {args.workers} worker(s)", flush=True)
    extra = ["--dream-every", str(args.dream_every)]
    sem = asyncio.Semaphore(args.workers)
    results = []
    for batch in phases:
        results += await asyncio.gather(*(run_job(sem, j, extra) for j in batch))
    failed = [j for j, code in results if code != 0]
    print(f"finished: {len(results) - len(failed)} ok, {len(failed)} failed", flush=True)
    return 1 if failed else 0


async def run_budgeted(jobs, args, prices, prices_path):
    from harness.budget import UsageBudget, BudgetStop
    destination = Path(args.plan_out).parent if args.plan_out else ROOT / 'runs/_logs'
    destination.mkdir(parents=True, exist_ok=True)
    frozen_prices = destination / 'batch_prices.json'
    status_path = destination / 'batch_budget_status.json'
    if frozen_prices.exists() or status_path.exists():
        raise ValueError('Budget output directory already used; choose a fresh --plan-out directory')
    with frozen_prices.open('x', encoding='utf-8') as handle:
        json.dump(prices, handle, indent=2)
    budget = UsageBudget(prices, getattr(args, 'budget_usd', None), getattr(args, 'max_calls', None),
                         status_path)
    budget.save()
    sem = asyncio.Semaphore(1)
    completed = 0
    for job in jobs:
        try:
            budget.check()
        except BudgetStop:
            break
        extra = ['--dream-every', str(args.dream_every), '--prices', str(frozen_prices.resolve())]
        if budget.limit is not None:
            extra += ['--budget-usd', str(budget.limit - budget.spent)]
        if budget.max_calls is not None:
            extra += ['--max-calls', str(budget.max_calls - budget.calls)]
        _, code = await run_job(sem, job, extra)
        ledger = ROOT / 'runs' / run_dir_name(job['system']) / job['user_id'] / f"r{job['replay']}" / 'ledger.jsonl'
        try:
            rows = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines() if line.strip()]
            if not rows:
                raise ValueError('Empty child ledger')
            for row in rows:
                budget.observe(row)
        except (OSError, ValueError, TypeError):
            budget.reason = 'Child ledger unavailable/invalid; batch stopped'
        if code or budget.reason:
            budget.reason = budget.reason or f'Child failed with exit {code}; batch stopped'
            break
        completed += 1
    budget.save()
    print(f'Budgeted batch: {completed}/{len(jobs)} completed; observed estimate=${budget.spent:.6f}; '
          f'stop={budget.reason or "none"}', flush=True)
    return 0 if completed == len(jobs) else 1


def build_jobs(args: argparse.Namespace) -> list[dict]:
    """Validate and preview the exact queue without opening a provider or running jobs."""
    from harness.systems import make_system

    if args.workers < 1 or args.dream_every < 1:
        raise ValueError("workers and dream-every must be positive")
    for spec in args.systems:
        make_system(spec)  # Reject misspelled names before any paid job starts.
    users = sorted({p for pattern in args.users for p in glob.glob(pattern)})
    if not users:
        raise ValueError("No user files matched")
    identities = [(u, json.loads(Path(u).read_text(encoding="utf-8"))["user_id"]) for u in users]
    if len({uid for _, uid in identities}) != len(identities):
        raise ValueError("User IDs must be unique across input files")
    jobs = []
    systems = list(dict.fromkeys(args.systems))
    for ri, r in enumerate(dict.fromkeys(args.replays)):
        for ui, (u, uid) in enumerate(identities):
            offset = (ri + ui) % len(systems)
            for s in systems[offset:] + systems[:offset]:
                done = ROOT / "runs" / run_dir_name(s) / uid / f"r{r}" / "result.json"
                if done.exists() and not args.rerun:
                    continue
                if (getattr(args, 'budget_usd', None) is not None or getattr(args, 'max_calls', None) is not None) and done.parent.exists():
                    raise ValueError('Budgeted batch requires a fresh replay; existing directory: ' + str(done.parent))
                jobs.append({"user": u, "user_id": uid, "system": s, "replay": r})
    scheduled = {(j["system"], j["user_id"], j["replay"]) for j in jobs}
    for j in jobs:
        if j["system"].partition(":")[0] not in DERIVED:
            continue
        source = ROOT / "runs/nanobot_default" / j["user_id"] / f"r{j['replay']}" / "result.json"
        if (("nanobot_default", j["user_id"], j["replay"]) not in scheduled
                and not source.exists()):
            raise ValueError("Derived baseline requires matching nanobot_default: " + str(source))
    return jobs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--users", nargs="+", required=True, help="glob patterns of user JSON files")
    ap.add_argument("--systems", nargs="+", default=["nanobot_default"])
    ap.add_argument("--replays", nargs="+", type=int, default=[1])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dream-every", type=int, default=1)
    ap.add_argument("--rerun", action="store_true", help="rerun jobs that already have result.json")
    ap.add_argument("--dry-run", action="store_true", help="print the queue without model calls")
    ap.add_argument("--plan-out", help="save the queue as JSON (also works with --dry-run)")
    ap.add_argument('--budget-usd', type=float, help='batch observed uncached peak stop threshold; workers=1 only')
    ap.add_argument('--max-calls', type=int, help='batch maximum observed responses, including retries')
    ap.add_argument('--prices', default=str(ROOT / 'config/prices.json'))
    sys.exit(asyncio.run(main_async(ap.parse_args())))


if __name__ == "__main__":
    main()
