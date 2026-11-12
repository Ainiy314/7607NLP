"""Audit committed index, provenance, cursors and costs of a completed CurateMem run."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nanobot.agent.memory import MemoryStore
from harness.fact_index import FactIndex


def audit(run):
    workspace = run / "workspace"
    state = FactIndex(workspace).load()
    result = json.loads((run / "result.json").read_text(encoding="utf-8"))
    records = [json.loads(s) for s in (workspace / "memory/candidate_archive.jsonl").read_text(encoding="utf-8").splitlines()]
    by_session = {r["session_key"]: r.get("source_messages", []) for r in records}
    errors = []
    for entry in state["entries"]:
        for source in entry["sources"]:
            if source.get("provenance") == "legacy_file":
                continue
            messages = by_session.get(source["session_key"], [])
            turn = source["source_turn"]
            if (turn >= len(messages) or messages[turn].get("role") != "user"
                    or source["evidence"] not in messages[turn].get("content", "")):
                errors.append(f"Unverified source: {entry['id']}")
    cursor = MemoryStore(workspace).get_last_dream_cursor()
    archived = max((r.get("history_cursor") or 0 for r in records), default=0)
    if cursor != state["cursor"] or cursor != archived:
        errors.append("Index/Dream/archive cursors differ")
    ledger = [json.loads(s) for s in (run / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    if any(row.get("error_status") == 402 for row in ledger):
        errors.append("Payment/balance failure: run is ineligible for acceptance or quality conclusions")
    prices = json.loads((Path(__file__).resolve().parents[1] / "config/prices.json").read_text(encoding="utf-8"))
    uncached, cached = 0.0, 0.0
    for row in ledger:
        rates = prices["models"].get(row["model"], {}).get("peak")
        if rates is None:
            errors.append(f"Missing configured price for {row['model']}")
            continue
        uncached += (row["input"] * rates["input_cache_miss"] + row["output"] * rates["output"]) / 1e6
        cached += ((row["input"] - row["cache_read"]) * rates["input_cache_miss"]
                   + row["cache_read"] * rates["input_cache_hit"] + row["output"] * rates["output"]) / 1e6
    updates = [json.loads(s) for s in (workspace / "memory/curate_mem_updates.jsonl").read_text(encoding="utf-8").splitlines()]
    report = dict(run=str(run), cursor=cursor, archived=archived, entries=len(state["entries"]),
                  active=len(state["locations"]), calls=len(ledger), failed_calls=sum(not r["ok"] for r in ledger),
                  recovered_batches=sum(bool(r.get("recovered")) for r in records),
                  rejected_attempts=sum("publication_attempt" in r for r in updates),
                  configured_peak_uncached_cost=round(uncached, 6),
                  configured_peak_cache_adjusted_cost=round(cached, 6),
                  seconds=result["seconds"], errors=errors)
    (run / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    reports = [audit(Path(p)) for p in sys.argv[1:]]
    print(json.dumps(reports, indent=2))
    raise SystemExit(int(any(r["errors"] for r in reports)))
