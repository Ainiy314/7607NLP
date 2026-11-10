"""Generate MemUpkeep users: scripts (code) -> dialogue (LLM) -> validated user files.

    .venv/Scripts/python -m gen.generate --split dev --n 10 [--start 1] [--workers 4] [--scripts-only]

Writes data/<split>/scripts/<user>.script.json, data/<split>/<user>.json and a render
cache per user. Noise markers are unique across everything already under data/, so dev
and test never share one. Reruns reuse existing scripts and cached sessions.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from gen.render import render_script
from gen.script_gen import generate_script

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from validate_user import validate  # noqa: E402


def existing_markers(data_dir: Path, skip: set[Path]) -> set[str]:
    out = set()
    for f in data_dir.glob("**/*.script.json"):
        if f in skip:
            continue
        for s in json.loads(f.read_text(encoding="utf-8"))["sessions"]:
            out |= {it["marker"] for it in s["items"] if it["category"] == "noise"}
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", choices=["dev", "test"], required=True)
    ap.add_argument("--n", type=int, required=True)
    ap.add_argument("--start", type=int, default=1, help="first user number")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--data", default=str(ROOT / "data"))
    ap.add_argument("--scripts-only", action="store_true", help="write scripts without calling the model")
    ap.add_argument("--tries", type=int, default=4)
    args = ap.parse_args(argv)

    base = Path(args.data) / args.split
    (base / "scripts").mkdir(parents=True, exist_ok=True)
    ids = [f"{args.split}_{i:03d}" for i in range(args.start, args.start + args.n)]
    paths = [base / "scripts" / f"{uid}.script.json" for uid in ids]
    # every script already on disk counts, including the ones in this range that are reused; skipping
    # them let regenerated users reuse names of kept users in the same split (FINDINGS F14)
    used = existing_markers(Path(args.data), set())
    for uid, p in zip(ids, paths):
        if p.exists():
            continue
        script = generate_script(uid, args.split, seed=int(uid.split("_")[1]), used_markers=used)
        p.write_text(json.dumps(script, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"script {p}: {len(script['sessions'])} sessions, "
              f"{sum(len(c['probes']) for c in script['checkpoints'])} probes")
    if args.scripts_only:
        return

    def job(p: Path):
        uid = p.name.removesuffix(".script.json")
        return render_script(p, base / f"{uid}.json", tries=args.tries)

    failed = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(job, p): p for p in paths}
        for fut in as_completed(futs):
            p = futs[fut]
            try:
                out, warnings = fut.result()
            except Exception as e:  # keep the other users going
                failed.append(p.name)
                print(f"FAILED {p.name}: {e}", flush=True)
                continue
            errs = validate(out)
            print(f"{out}: {'OK' if not errs else errs}"
                  + (f"; unplanned facts kept in {sorted(warnings)}" if warnings else ""), flush=True)
    if failed:
        sys.exit(f"{len(failed)} user(s) failed: {failed}")


if __name__ == "__main__":
    main()
