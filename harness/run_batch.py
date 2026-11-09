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
    users = sorted({p for pattern in args.users for p in glob.glob(pattern)})
    jobs = []
    for u in users:
        uid = json.loads(Path(u).read_text(encoding="utf-8"))["user_id"]
        for s in args.systems:
            for r in args.replays:
                done = ROOT / "runs" / run_dir_name(s) / uid / f"r{r}" / "result.json"
                if done.exists() and not args.rerun:
                    continue
                jobs.append({"user": u, "user_id": uid, "system": s, "replay": r})
    print(f"{len(jobs)} job(s) to run with {args.workers} worker(s)", flush=True)
    extra = ["--dream-every", str(args.dream_every)]
    sem = asyncio.Semaphore(args.workers)
    results = []
    for phase in (False, True):
        batch = [j for j in jobs if (j["system"].partition(":")[0] in DERIVED) == phase]
        results += await asyncio.gather(*(run_job(sem, j, extra) for j in batch))
    failed = [j for j, code in results if code != 0]
    print(f"finished: {len(results) - len(failed)} ok, {len(failed)} failed", flush=True)
    return 1 if failed else 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--users", nargs="+", required=True, help="glob patterns of user JSON files")
    ap.add_argument("--systems", nargs="+", default=["nanobot_default"])
    ap.add_argument("--replays", nargs="+", type=int, default=[1])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dream-every", type=int, default=1)
    ap.add_argument("--rerun", action="store_true", help="rerun jobs that already have result.json")
    sys.exit(asyncio.run(main_async(ap.parse_args())))


if __name__ == "__main__":
    main()
