"""T5: score probe answers and account for memory size and cost.

    .venv/Scripts/python -m harness.evaluate [--runs runs] [--data "data/**/*.json"]
        [--reference nanobot_default] [--tier peak] [--out runs/_eval]

Reads every runs/<system>/<user>/r<replay>/result.json and reports, per system:
  * accuracy (mean of per-user accuracy, 95% bootstrap CI over users), and how wrong
    answers distribute over option roles (stale, distractor, overcorrected, ...);
  * accuracy per item category (a probe counts once for each category it tests);
  * memory size (cl100k tokens over all memory files) and the ratio to the reference
    system at the same user, replay and checkpoint;
  * actual prompt tokens per probe (from the API), maintenance tokens and cost per user,
    cost per query, and when the system is cheaper than the reference (break-even Q*).
    Comparison costs ignore cache hits (they depend on run order); billed cost is shown too.

Systems derived from nanobot_default (truncation, summarization) are charged the
default run's maintenance cost as well, because they need that memory to exist.
Writes summary.json, per_category.csv and report.md to --out.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import random
import re
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
ROLES = ["current", "stale", "distractor", "overcorrected", "condition_lost", "tool_attempt", "unparsed"]
DERIVED = {"truncation", "summarization"}
PROBE_STAGES = {"probe"}


# ------------------------------------------------------------------ loading
def load_runs(runs_dir: Path) -> list[dict]:
    out = []
    for f in sorted(runs_dir.glob("*/*/r*/result.json")):
        if not re.fullmatch(r"r\d+", f.parent.name):
            continue
        r = json.loads(f.read_text(encoding="utf-8"))
        r["_dir"] = f.parent
        out.append(r)
    return out


def load_item_categories(patterns: list[str]) -> dict[str, dict[str, str]]:
    """user_id -> {item_id: category}"""
    cats: dict[str, dict[str, str]] = {}
    for pattern in patterns:
        for f in glob.glob(pattern, recursive=True):
            try:
                d = json.loads(Path(f).read_text(encoding="utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            if not isinstance(d, dict) or "sessions" not in d:
                continue
            cats[d["user_id"]] = {it["item_id"]: it["category"]
                                  for s in d["sessions"] for it in s["items"]}
    return cats


# ------------------------------------------------------------------ cost
def price_of(prices: dict, model: str, tier: str) -> dict | None:
    m = prices["models"].get(model)
    return m[tier] if m else None


def cost(tokens: dict, p: dict | None, use_cache: bool = False) -> float | None:
    """USD for one token bucket {input, cache_read, output}.

    use_cache=False prices every input token as a cache miss. Comparisons between systems
    use this, because cross-run cache hits depend on the order in which runs were executed
    (e.g. derived baselines run after nanobot_default and reuse its cached prefix).
    use_cache=True gives what was actually billed, for budgeting.
    """
    if p is None:
        return None
    hit = tokens["cache_read"] if use_cache else 0
    return ((tokens["input"] - hit) * p["input_cache_miss"] + hit * p["input_cache_hit"]
            + tokens["output"] * p["output"]) / 1e6


def add(a: dict, b: dict) -> dict:
    return {k: a.get(k, 0) + b.get(k, 0) for k in ("input", "cache_read", "output", "calls")}


def split_tokens(run: dict) -> tuple[dict, dict]:
    """(maintenance, query) token buckets of one run."""
    maint = {"input": 0, "cache_read": 0, "output": 0, "calls": 0}
    query = dict(maint)
    for stage, t in run["tokens"].items():
        bucket = query if stage in PROBE_STAGES else maint
        for k in ("input", "cache_read", "output"):
            bucket[k] += t[k]
        bucket["calls"] += t["calls"]
    return maint, query


def crossover(m_sys: float, q_sys: float, m_ref: float, q_ref: float) -> tuple[str, float]:
    """Compare C(Q) = M + Q*q for a system and the reference.

    Returns (kind, Q*): 'always' / 'never' cheaper, 'after' Q* queries (more upkeep,
    cheaper queries) or 'until' Q* queries (less upkeep, dearer queries).
    """
    dm, dq = m_sys - m_ref, q_ref - q_sys  # extra upkeep, saving per query
    if abs(dm) <= 0.01 * max(m_ref, 1e-12) and abs(dq) <= 0.01 * max(q_ref, 1e-12):
        return ("tie", 0.0)  # within 1% on both counts
    if dm <= 0 and dq >= 0:
        return ("always", 0.0)
    if dm >= 0 and dq <= 0:
        return ("never", math.inf)
    q = dm / dq  # positive in both remaining cases
    return ("after", math.ceil(q)) if dm > 0 else ("until", math.floor(q))


# ------------------------------------------------------------------ stats
def bootstrap_ci(values: list[float], n: int = 2000, seed: int = 0) -> tuple[float, float]:
    if len(values) < 2:
        return (math.nan, math.nan)
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(values, k=len(values))) for _ in range(n))
    return means[int(0.025 * n)], means[int(0.975 * n) - 1]


def summarize_crossover(items: list[tuple[str, float]]) -> str | None:
    """Most common kind across users, with the median Q* for that kind."""
    if not items:
        return None
    kinds = defaultdict(list)
    for kind, q in items:
        kinds[kind].append(q)
    kind, qs = max(kinds.items(), key=lambda kv: len(kv[1]))
    label = kind if kind in ("always", "never", "tie") else f"{kind} {int(median(qs))}"
    return label + (f" ({len(qs)}/{len(items)} users)" if len(qs) < len(items) else "")


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.{nd}f}" if isinstance(x, float) else str(x)


# ------------------------------------------------------------------ main analysis
def analyse(runs: list[dict], cats: dict, prices: dict, tier: str, reference: str) -> dict:
    by_key = {(r["system"], r["user_id"], r["replay"]): r for r in runs}
    systems = sorted({r["system"] for r in runs})
    summary: dict = {}
    per_category: list[dict] = []

    for sys_name in systems:
        sys_runs = [r for r in runs if r["system"] == sys_name]
        base = sys_name.partition(":")[0]
        user_acc: dict[str, list[float]] = defaultdict(list)
        roles = defaultdict(int)
        cat_hits: dict[str, list[int]] = defaultdict(list)
        mem_tokens, mem_ratio, probe_prompt = [], [], []
        maint_cost, query_cost, maint_in, qstar, billed = [], [], [], [], []
        n_probes = 0

        for r in sys_runs:
            p = price_of(prices, r["model"], tier)
            answers = [a for c in r["checkpoints"] for a in c["answers"]]
            n_probes += len(answers)
            user_acc[r["user_id"]].append(mean(a["correct"] for a in answers) if answers else math.nan)
            for a in answers:
                roles[a["role"]] += 1
                probe_prompt.append(a["prompt_tokens"])
                for item in a.get("tests_items", []):
                    cat = cats.get(r["user_id"], {}).get(item)
                    if cat:
                        cat_hits[cat].append(int(a["correct"]))

            ref = by_key.get((reference, r["user_id"], r["replay"]))
            for c in r["checkpoints"]:
                tok = sum(c["memory_tokens_cl100k"].values())
                mem_tokens.append(tok)
                if ref:
                    rc = next((x for x in ref["checkpoints"] if x["checkpoint_id"] == c["checkpoint_id"]), None)
                    rt = sum(rc["memory_tokens_cl100k"].values()) if rc else 0
                    if rt:
                        mem_ratio.append(tok / rt)

            maint, query = split_tokens(r)
            if base in DERIVED and ref:  # needs the default memory to exist
                maint = add(maint, split_tokens(ref)[0])
            maint_in.append(maint["input"])
            if p:
                billed.append(cost(add(*split_tokens(r)), p, use_cache=True))
            mc = cost(maint, p)
            qc = cost(query, p) / max(1, len(answers)) if p else None
            maint_cost.append(mc)
            query_cost.append(qc)

            if ref and sys_name != reference and p:
                rm, rq = split_tokens(ref)
                rqc = cost(rq, p) / max(1, sum(len(c["answers"]) for c in ref["checkpoints"]))
                qstar.append(crossover(mc, qc, cost(rm, p), rqc))

        accs = [mean(v) for v in user_acc.values()]
        wrong = n_probes - roles["current"]
        lo, hi = bootstrap_ci(accs)
        known = [x for x in maint_cost if x is not None]
        summary[sys_name] = {
            "runs": len(sys_runs), "users": len(user_acc), "probes": n_probes,
            "accuracy": float(mean(accs)) if accs else math.nan, "accuracy_ci95": [lo, hi],
            "stale_rate": roles["stale"] / n_probes if n_probes else math.nan,
            "roles": {k: roles[k] for k in ROLES if roles[k]},
            "wrong": wrong,
            "memory_tokens_mean": mean(mem_tokens) if mem_tokens else math.nan,
            "memory_ratio_to_reference": mean(mem_ratio) if mem_ratio else math.nan,
            "probe_prompt_tokens_mean": mean(probe_prompt) if probe_prompt else math.nan,
            "maintenance_input_tokens_per_user": mean(maint_in) if maint_in else math.nan,
            "maintenance_cost_usd_per_user": mean(known) if known else None,
            "query_cost_usd": mean([x for x in query_cost if x is not None]) if any(query_cost) else None,
            "billed_cost_usd_per_user": mean(billed) if billed else None,
            "break_even": summarize_crossover(qstar),
        }
        for cat, hits in sorted(cat_hits.items()):
            per_category.append({"system": sys_name, "category": cat, "n": len(hits),
                                 "accuracy": round(mean(hits), 4)})
    return {"summary": summary, "per_category": per_category}


def to_markdown(res: dict, reference: str, tier: str) -> str:
    s = res["summary"]
    lines = [f"## Systems (reference for ratios and Q*: `{reference}`; prices: {tier})", "",
             "| system | users | probes | accuracy [95% CI] | stale | wrong answers by role | memory tok | ratio | prompt tok/probe | maint. input tok/user | maint. $/user | $/query | cheaper than ref. | billed $/user |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, v in s.items():
        lo, hi = v["accuracy_ci95"]
        wrong_roles = ", ".join(f"{k}={n}" for k, n in v["roles"].items() if k != "current") or "-"
        q = "-" if name == reference else (v["break_even"] or "n/a")
        lines.append(
            f"| {name} | {v['users']} | {v['probes']} | {fmt(v['accuracy'])} [{fmt(lo, 2)}, {fmt(hi, 2)}] "
            f"| {fmt(v['stale_rate'])} | {wrong_roles} | {fmt(v['memory_tokens_mean'], 0)} "
            f"| {fmt(v['memory_ratio_to_reference'], 2)} | {fmt(v['probe_prompt_tokens_mean'], 0)} "
            f"| {fmt(v['maintenance_input_tokens_per_user'], 0)} | {fmt(v['maintenance_cost_usd_per_user'], 5)} "
            f"| {fmt(v['query_cost_usd'], 6)} | {q} | {fmt(v['billed_cost_usd_per_user'], 5)} |")
    lines += ["", "## Accuracy by item category", "",
              "| system | " + " | ".join(sorted({r["category"] for r in res["per_category"]})) + " |"]
    cats = sorted({r["category"] for r in res["per_category"]})
    lines.append("|---|" + "---|" * len(cats))
    table = defaultdict(dict)
    for r in res["per_category"]:
        table[r["system"]][r["category"]] = f"{r['accuracy']:.2f} ({r['n']})"
    for name in s:
        lines.append(f"| {name} | " + " | ".join(table[name].get(c, "-") for c in cats) + " |")
    lines += ["", "Notes: accuracy is the mean of per-user accuracy; the CI resamples users "
              "(n/a with fewer than two users). Memory tokens use cl100k over SOUL.md, USER.md "
              "and MEMORY.md; prompt tokens are reported by the API. Q* is the median over users "
              "Costs in the comparison columns price all input as cache misses, because cross-run "
              "cache hits depend on execution order; 'billed' is what was actually charged. "
              "'cheaper than ref.': always / never, 'after Q' (more upkeep, cheaper queries: "
              "cheaper once more than Q queries are answered), 'until Q' (less upkeep, dearer "
              "queries: cheaper for up to Q queries) or tie (within 1% on both); median over users "
              "of the most common case. Maintenance of derived systems (truncation, summarization) "
              "includes the default run they build on; 'billed' covers only the run itself."]
    if "memory_quality" in res:
        lines += ["", "## Memory quality (T10)", "",
                  "All metrics are offline summaries. No judge calls are made by evaluate. "
                  "n/a means unjudged, inapplicable, or unavailable; it does not mean zero errors. "
                  "Marker hits are literal diagnostics. Rates use checkpoint means within replay, "
                  "then replay means within user, then user means. CI resamples users. "
                  "Counts and decision coverage are retained in memory_quality.json; "
                  "missing/invalid inputs are in memory_review.json.", "",
                  "| system | metric | value [95% CI] | users | decision coverage |",
                  "|---|---|---|---|---|"]
        for name, metrics in res["memory_quality"].items():
            coverage = metrics["assessment_coverage"]
            lines += [f"| {name} | validated packets | {coverage['validated']}/{coverage['available']} "
                      f"| - | input issues: {coverage['input_issues']}; origins: {coverage['judgment_origins']} |"]
            for metric, row in metrics.items():
                if metric == "assessment_coverage":
                    continue
                lo, hi = row["ci95"]
                lines.append(f"| {name} | {metric} | {fmt(row['value'])} [{fmt(lo)}, {fmt(hi)}] "
                             f"| {row['users']} | {fmt(row['coverage'])} |")
    return "\n".join(lines)


def analyse_memory(runs, patterns, judgments=None, model="deepseek-flash", effort="none", max_tokens=16384, reviews=None):
    from harness.memory_metrics import read_json, score_run, summarize_runs
    wanted = {r["user_id"] for r in runs}
    users = {}
    for pattern in patterns:
        for filename in glob.glob(pattern, recursive=True):
            path = Path(filename)
            # Render caches and scripts have different basenames; only load run inputs.
            if path.stem not in wanted:
                continue
            data = read_json(path)
            if data.get("format_version") != "0.1" or not all("dialogue" in s for s in data.get("sessions", [])):
                continue
            uid = data.get("user_id")
            if uid in users and users[uid] != data:
                raise ValueError(f"Conflicting dataset versions for {uid}")
            users[uid] = data
    reports, review = [], []
    for run in runs:
        identity = {k: run[k] for k in ("system", "user_id", "replay")}
        if run["user_id"] not in users:
            review.append(dict(identity, kind="missing_user_data"))
            continue
        try:
            report = score_run(users[run["user_id"]], run["_dir"], judgments, model, effort, max_tokens, reviews)
        except (ValueError, KeyError, OSError) as exc:
            review.append(dict(identity, kind="invalid_run_inputs", error=str(exc)))
            continue
        reports.append(report)
        review.extend(dict(identity, **row) for row in report["review"])
    summary = summarize_runs(reports)
    for metrics in summary.values():
        for key, row in metrics.items():
            if key != "assessment_coverage":
                ci = bootstrap_ci(row.pop("user_values"))
                row["ci95"] = [None if math.isnan(v) else v for v in ci]
    return summary, reports, review


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default=str(ROOT / "runs"))
    ap.add_argument("--data", nargs="+", default=[str(ROOT / "data" / "**" / "*.json")])
    ap.add_argument("--reference", default="nanobot_default")
    ap.add_argument("--prices", default=str(ROOT / "config" / "prices.json"))
    ap.add_argument("--tier", default=None, help="peak or off_peak (default from prices.json)")
    ap.add_argument("--out", default=str(ROOT / "runs" / "_eval"))
    ap.add_argument("--memory-judgments", help="validated T10 cache; omitted means literal diagnostics only")
    ap.add_argument("--memory-reviews", help="optional explicit review overlays; reviewer provenance retained in details")
    ap.add_argument("--judge-model", default="deepseek-flash")
    ap.add_argument("--judge-effort", default="none")
    ap.add_argument("--judge-max-tokens", type=int, default=16384)
    args = ap.parse_args(argv)

    prices = json.loads(Path(args.prices).read_text(encoding="utf-8"))
    tier = args.tier or prices.get("default_tier", "peak")
    runs = load_runs(Path(args.runs))
    if not runs:
        raise SystemExit(f"no result.json under {args.runs}")
    res = analyse(runs, load_item_categories(args.data), prices, tier, args.reference)
    memory, memory_rows, review = analyse_memory(runs, args.data, args.memory_judgments,
        args.judge_model, args.judge_effort, args.judge_max_tokens, args.memory_reviews)
    res["memory_quality"] = memory
    for name, metrics in memory.items():
        res["summary"][name]["memory_quality"] = metrics
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    from harness.memory_metrics import write_json
    write_json(out / "memory_quality.json", memory)
    write_json(out / "memory_details.json", memory_rows)
    write_json(out / "memory_review.json", review)
    with (out / "memory_metrics.csv").open("w", encoding="utf-8", newline="") as handle:
        fields = ["system", "user_id", "replay", "event", "kind", "status", "metric",
                  "numerator", "denominator", "total", "value", "coverage"]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        from harness.memory_metrics import METRICS
        for report in memory_rows:
            for row in report["rows"]:
                identity = {k: report[k] for k in ("system", "user_id", "replay")}
                identity.update({k: row[k] for k in ("event", "kind", "status")})
                scores = dict(row.get("semantic") or {})
                if "offline" in row:
                    scores["noise_marker_hits"] = row["offline"]["noise_marker_hits"]
                relevant = ("false_deletion", "partial_loss") if row["kind"] == "transition" else (
                    "noise_marker_hits", *(m for m in METRICS if m not in {"false_deletion", "partial_loss"}))
                for metric in relevant:
                    value = scores.get(metric)
                    writer.writerow(dict(identity, metric=metric, **(value if isinstance(value, dict) else {})))
    (out / "summary.json").write_text(json.dumps(res["summary"], indent=2, default=str), encoding="utf-8")
    with open(out / "per_category.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["system", "category", "n", "accuracy"])
        w.writeheader()
        w.writerows(res["per_category"])
    md = to_markdown(res, args.reference, tier)
    (out / "report.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
