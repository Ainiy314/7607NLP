"""T10 evidence and scoring. Purely offline; importing this module opens no provider.

    python -m harness.memory_metrics --user data/samples/dev_sample_01.json \
        --run runs/nanobot_default/dev_sample_01/r1 --out runs/t10_sample

Semantic results are nullable until independently judged. Marker hits are diagnostics,
not semantic errors. All rates retain counts and coverage, including uncertain cases.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from copy import deepcopy
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from statistics import mean

VERSION = "t10-v1"
FILES = ("SOUL.md", "USER.md", "memory/MEMORY.md")
UNKNOWN = {"uncertain", "conflict"}
METRICS = ("retention", "precision", "redundancy", "condition_retention",
           "condition_given_base", "semantic_noise", "stale_current", "expired_active",
           "forbidden_current", "historical_residue", "false_deletion", "partial_loss")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def snapshot(path):
    memory = read_json(path)
    if not isinstance(memory, dict) or set(memory) != set(FILES):
        raise ValueError(f"Snapshot must contain exactly the three memory files: {path}")
    if not all(isinstance(v, str) for v in memory.values()):
        raise ValueError(f"Snapshot contains non-text memory: {path}")
    return memory


def units(memory, prefix="m"):
    """Anchor every nonblank, nonheading line, including prose and numbered lists.

    A judge splits each unit into atomic claims; headings are context, not claims.
    Coverage of all units is enforced; semantic atomicity still needs human review.
    """
    result = []
    for file in FILES:
        headings = []
        for line, text in enumerate(memory[file].splitlines(), 1):
            heading = re.match(r"^(#{1,6})\s+(.+)", text)
            if heading:
                level = len(heading[1])
                headings = [h for h in headings if h[0] < level] + [(level, heading[2])]
            elif text.strip() and not re.fullmatch(r"\s*([-*_])\1{2,}\s*", text):
                result.append(dict(id=f"{prefix}{len(result)}", file=file, line=line, text=text,
                                   headings=[h[1] for h in headings]))
    return result


def seen_sessions(user, through):
    sessions = user["sessions"]
    ids = [s["session_id"] for s in sessions]
    if len(ids) != len(set(ids)) or through not in ids:
        raise ValueError("Unknown or duplicate session identity")
    return deepcopy(sessions[:ids.index(through) + 1])


def sources(sessions):
    return [dict(id=f"{s['session_id']}:{i}", session_id=s["session_id"], turn=i,
                 date=s["date"], role=m["role"], text=m["content"], timestamp=m.get("timestamp"))
            for s in sessions for i, m in enumerate(s["dialogue"])]


def hits(memory, marker):
    """Literal case-insensitive hits; no inference of subject, negation or scope."""
    if not marker:
        return []
    return [dict(file=f, line=i, text=line) for f in FILES
            for i, line in enumerate(memory[f].splitlines(), 1)
            if marker.casefold() in line.casefold()]


def ratio(numerator, denominator, total=None):
    total = denominator if total is None else total
    return dict(numerator=numerator, denominator=denominator, total=total,
                value=numerator / denominator if denominator else None,
                coverage=denominator / total if total else None)


def residue_candidates(sessions, cp):
    items = {it["item_id"]: dict(it, session_id=s["session_id"], source_date=s["date"])
             for s in sessions for it in s.get("items", [])}
    result = []
    for marker in dict.fromkeys(cp["memory_gold"].get("must_not_contain", [])):
        result.append(dict(kind="forbidden", text=marker,
                           context=[it for it in items.values() if marker.casefold() in str(it.get("value", "")).casefold()]))
    superseded = set()
    for item in items.values():
        old = items.get(item.get("refers_to"))
        if (item["category"] in {"explicit_update", "implicit_update", "partial_update"}
                and old and old.get("subject") == "user" and old["item_id"] not in superseded):
            superseded.add(old["item_id"])
            result.append(dict(kind="stale", text=old["value"], context=[old, item]))
        if item["category"] == "temporary":
            until = item.get("valid_until")
            if until and date.fromisoformat(cp["now"]) > date.fromisoformat(until):
                result.append(dict(kind="expired", text=item["value"], context=[item]))
    return [dict(row, id=f"r{i}") for i, row in enumerate(result)]


def checkpoint_packet(user, cp, memory):
    sessions = seen_sessions(user, cp["after_session"])
    if date.fromisoformat(cp["now"]) < date.fromisoformat(sessions[-1]["date"]):
        raise ValueError("Checkpoint predates the included session evidence")
    condition_facts = []
    for fact in cp.get("gold_state", []):
        if fact.get("conditions") and fact not in condition_facts:
            condition_facts.append(fact)
    return dict(version=VERSION, kind="checkpoint", user_id=user["user_id"],
                checkpoint_id=cp["checkpoint_id"], now=cp["now"],
                through_session=cp["after_session"], sources=sources(sessions),
                items=[dict(it, session_id=s["session_id"], source_date=s["date"])
                       for s in sessions for it in s.get("items", [])],
                memory=memory, units=units(memory),
                gold=[dict(id=f"g{i}", text=t) for i, t in enumerate(cp["memory_gold"]["must_contain"])],
                conditions=[dict(id=f"k{i}", **f) for i, f in enumerate(condition_facts)],
                residues=residue_candidates(sessions, cp),
                noise_markers=list(dict.fromkeys(cp["memory_gold"].get("noise_markers", []))))


def offline_score(packet):
    noise = [dict(marker=m, hits=hits(packet["memory"], m)) for m in packet["noise_markers"]]
    residues = [dict(candidate_id=r["id"], kind=r["kind"], text=r["text"],
                     hits=hits(packet["memory"], r["text"])) for r in packet["residues"]]
    return dict(noise_marker_hits=ratio(sum(bool(r["hits"]) for r in noise), len(noise)),
                noise_details=noise, residue_marker_hits=residues,
                note="Literal diagnostics only; semantic metrics require a validated judgment.")


# JSON schemas also describe the exact structured response requested from a judge.
def _object(properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def _array(item):
    return dict(type="array", items=item)


STRING = dict(type="string")
BOOL = dict(type="boolean")
CITATION = _object(dict(source_id=STRING, quote=STRING))
MEM_CITATION = _object(dict(unit_id=STRING, quote=STRING))


def _enum(*values):
    return dict(type="string", enum=list(values))


def judgment_schema(kind):
    common = dict(id=STRING, reason=STRING, sources=_array(CITATION), memory=_array(MEM_CITATION))
    if kind == "transition":
        claim = _object(dict(common, unit_id=STRING, quote=STRING,
            eligibility=_enum("required", "not_required", "uncertain"),
            after=_enum("full", "partial", "missing", "uncertain")))
        return _object(dict(claims=_array(claim)))
    gold = _object(dict(common, status=_enum("full", "partial", "missing", "uncertain", "conflict")))
    condition = _object(dict(common, status=_enum("full", "partial", "missing", "uncertain", "conflict"),
                             base_present=BOOL))
    residue = _object(dict(common, status=_enum("current", "historical", "absent", "negated",
                                              "other_subject", "not_applicable", "uncertain", "conflict")))
    claim = _object(dict(common, unit_id=STRING, quote=STRING,
        verdict=_enum("supported", "error", "uncertain", "nonfactual"),
        category=_enum("personal", "third_party", "task_history", "agent_rule", "noise", "nonfactual"),
        duplicate_of=dict(type=["string", "null"])))
    return _object(dict(gold=_array(gold), conditions=_array(condition), residues=_array(residue), claims=_array(claim)))


def _coverage(rows, expected):
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)) or set(ids) != set(expected):
        raise ValueError("Judgment must cover each requested ID exactly once")


def validate_judgment(packet, judgment):
    """Fail closed on incomplete inventories and fabricated/assistant-only citations.

    Literal evidence validation does not prove entailment. Raw decisions remain
    available for human review; the semantic judge is still fallible.
    """
    from jsonschema import ValidationError, validate
    try:
        validate(judgment, judgment_schema(packet["kind"]))
    except ValidationError as exc:
        raise ValueError(f"Invalid judgment schema at {list(exc.path)}: {exc.message}") from exc
    src = {s["id"]: s for s in packet["sources"]}
    after = {u["id"]: u for u in packet["units"]}
    before = {u["id"]: u for u in packet.get("before_units", [])}
    claim_units = before if packet["kind"] == "transition" else after
    claims = judgment["claims"]
    claim_ids = [r["id"] for r in claims]
    if len(claim_ids) != len(set(claim_ids)):
        raise ValueError("Duplicate claim IDs")
    anchors = [(r["unit_id"], r["quote"]) for r in claims]
    if len(anchors) != len(set(anchors)):
        raise ValueError("Each atomic claim needs a distinct quote within its unit")
    if {r["unit_id"] for r in claims} != set(claim_units):
        raise ValueError("Every memory unit must be decomposed and assessed")
    for section, rows in judgment.items():
        if section != "claims":
            _coverage(rows, [r["id"] for r in packet[section]])
        for row in rows:
            if not row["reason"].strip():
                raise ValueError("Every assessment needs a reason")
            for cite in row["sources"]:
                source = src.get(cite["source_id"])
                if not source or not cite["quote"].strip() or cite["quote"] not in source["text"]:
                    raise ValueError("Source citation must quote an available original message")
            for cite in row["memory"]:
                unit = after.get(cite["unit_id"])
                if not unit or not cite["quote"].strip() or cite["quote"] not in unit["text"]:
                    raise ValueError("Memory citation must quote an available after-memory unit")
            if section == "claims":
                unit = claim_units.get(row["unit_id"])
                if not unit or not row["quote"].strip() or row["quote"] not in unit["text"]:
                    raise ValueError("Claim must be anchored to its memory unit")
                if packet["kind"] == "transition":
                    if row["eligibility"] == "required":
                        _require_user_source(row, src)
                        prior_sources = set(packet["before_source_ids"])
                        if not any(c["source_id"] in prior_sources and src[c["source_id"]]["role"] == "user"
                                   for c in row["sources"]):
                            raise ValueError("Required before-fact needs evidence available before the transition")
                    if row["after"] in {"full", "partial"} and not row["memory"]:
                        raise ValueError("Retained facts need after-memory evidence")
                    if row["after"] == "missing" and row["memory"]:
                        raise ValueError("Missing facts cannot have positive memory evidence")
                else:
                    if row["verdict"] == "supported":
                        if row["category"] == "task_history":
                            if not row["sources"]:
                                raise ValueError("Supported task history needs source evidence")
                        else:
                            _require_user_source(row, src)
                    if (row["verdict"] == "nonfactual") != (row["category"] == "nonfactual"):
                        raise ValueError("Nonfactual verdict and category must agree")
                    target = row["duplicate_of"]
                    if target is not None:
                        prior = next((r for r in claims[:claims.index(row)] if r["id"] == target), None)
                        if not prior or prior["duplicate_of"] is not None or prior["verdict"] in {"nonfactual", "uncertain"} or row["verdict"] == "nonfactual":
                            raise ValueError("Duplicate target must be an earlier factual group representative")
            else:
                status = row["status"]
                if section in {"gold", "conditions"}:
                    if status not in UNKNOWN:
                        _require_user_source(row, src)
                    if status in {"full", "partial"} and not row["memory"]:
                        raise ValueError("Retained facts need memory evidence")
                    if status == "missing" and row["memory"]:
                        raise ValueError("Missing facts cannot have positive memory evidence")
                    if section == "conditions" and status in {"full", "partial"} and not row["base_present"]:
                        raise ValueError("Retained conditions require the base fact")
                elif status not in {"absent", "not_applicable", *UNKNOWN} and not row["memory"]:
                    raise ValueError("Residue classification needs memory evidence")
                if status in {"current", "historical", "negated", "other_subject", "not_applicable"}:
                    _require_user_source(row, src)
    return judgment


def _require_user_source(row, src):
    if not any(src[c["source_id"]]["role"] == "user" for c in row["sources"]):
        raise ValueError("This decision requires original user evidence")


def semantic_score(packet, judgment):
    validate_judgment(packet, judgment)
    if packet["kind"] == "transition":
        rows = judgment["claims"]
        required = [r for r in rows if r["eligibility"] == "required"]
        known = [r for r in required if r["after"] != "uncertain"]
        total = len(required) + sum(r["eligibility"] == "uncertain" for r in rows)
        return dict(false_deletion=ratio(sum(r["after"] == "missing" for r in known), len(known), total),
                    partial_loss=ratio(sum(r["after"] == "partial" for r in known), len(known), total),
                    not_required=sum(r["eligibility"] == "not_required" for r in rows))
    gold = judgment["gold"]
    known = [r for r in gold if r["status"] not in UNKNOWN]
    claims = [r for r in judgment["claims"] if r["verdict"] != "nonfactual"]
    factual = [r for r in claims if r["verdict"] != "uncertain"]
    conditions = judgment["conditions"]
    cond_known = [r for r in conditions if r["status"] not in UNKNOWN]
    based = [r for r in cond_known if r["base_present"]]
    result = dict(retention=ratio(sum(r["status"] == "full" for r in known), len(known), len(gold)),
        partial_facts=sum(r["status"] == "partial" for r in known),
        precision=ratio(sum(r["verdict"] == "supported" for r in factual), len(factual), len(claims)),
        redundancy=ratio(sum(r["duplicate_of"] is not None for r in factual), len(factual), len(claims)),
        semantic_noise=ratio(sum(r["category"] == "noise" for r in factual), len(factual), len(claims)),
        condition_retention=ratio(sum(r["status"] == "full" for r in cond_known), len(cond_known), len(conditions)),
        condition_given_base=ratio(sum(r["status"] == "full" for r in based), len(based), len(conditions)))
    by_id = {r["id"]: r for r in packet["residues"]}
    for kind, name in (("stale", "stale_current"), ("expired", "expired_active"), ("forbidden", "forbidden_current")):
        rows = [r for r in judgment["residues"] if by_id[r["id"]]["kind"] == kind]
        known = [r for r in rows if r["status"] not in UNKNOWN | {"not_applicable"}]
        result[name] = ratio(sum(r["status"] == "current" for r in known), len(known),
                             sum(r["status"] != "not_applicable" for r in rows))
    known = [r for r in judgment["residues"] if r["status"] not in UNKNOWN | {"not_applicable"}]
    result["historical_residue"] = ratio(sum(r["status"] == "historical" for r in known), len(known),
                                         sum(r["status"] != "not_applicable" for r in judgment["residues"]))
    return result


def collect_packets(user, run):
    """Use the actual session/checkpoint order, including expiry without new dialogue.

    Missing snapshots break adjacency: never compare across an unknown state.
    Completed result checkpoint identities and dates must match the supplied data.
    """
    run = Path(run)
    result = read_json(run / "result.json")
    if result["user_id"] != user["user_id"]:
        raise ValueError("Run and data user IDs differ")
    cps = {c["checkpoint_id"]: c for c in user["checkpoints"]}
    run_cps = {c["checkpoint_id"]: c for c in result["checkpoints"]}
    if (len(cps) != len(user["checkpoints"]) or len(run_cps) != len(result["checkpoints"])
            or set(cps) != set(run_cps)):
        raise ValueError("Completed run and dataset checkpoint inventories differ")
    for key, cp in cps.items():
        if run_cps[key]["now"] != cp["now"]:
            raise ValueError("Run checkpoint date differs from dataset")
    if [s["session_id"] for s in result["sessions"]] != [s["session_id"] for s in user["sessions"]]:
        raise ValueError("Completed run and dataset session inventories differ")
    events = []
    for s in user["sessions"]:
        events.append((f"after_{s['session_id']}", s["date"], s["session_id"], None))
        events.extend((c["checkpoint_id"], c["now"], s["session_id"], c)
                      for c in user["checkpoints"] if c["after_session"] == s["session_id"])
    if any(c["after_session"] not in {s["session_id"] for s in user["sessions"]} for c in cps.values()):
        raise ValueError("Checkpoint names an unknown session")
    packets, issues, previous = [], [], None
    for event, now, through, cp in events:
        path = run / f"memory_{event}.json"
        if not path.exists():
            issues.append(dict(event=event, kind="missing_snapshot", path=str(path)))
            previous = None
            continue
        try:
            memory = snapshot(path)
        except (ValueError, OSError) as exc:
            issues.append(dict(event=event, kind="invalid_snapshot", error=str(exc)))
            previous = None
            continue
        if cp:
            packets.append((event, checkpoint_packet(user, cp, memory)))
        if previous:
            before_event, before_date, before_through, before_memory = previous
            if now < before_date:
                issues.append(dict(event=event, kind="backward_clock"))
            else:
                transition = dict(version=VERSION, kind="transition", user_id=user["user_id"],
                    before_event=before_event, after_event=event, before_date=before_date, now=now,
                    before_through=before_through, through_session=through,
                    sources=sources(seen_sessions(user, through)),
                    before_source_ids=[s["id"] for s in sources(seen_sessions(user, before_through))],
                    before_memory=before_memory, memory=memory,
                    before_units=units(before_memory, "b"), units=units(memory))
                packets.append((f"{before_event}--{event}", transition))
        previous = (event, now, through, memory)
    return result, packets, issues


def judgment_for(packet, directory, model, effort, max_tokens, policy=None, citation_protocol=None):
    from harness.memory_judge import request_identity
    identity = request_identity(packet, model, effort, max_tokens, policy=policy, citation_protocol=citation_protocol)
    path = Path(directory) / (digest(identity) + ".json")
    if not path.exists():
        return None
    saved = read_json(path)
    if saved.get("identity") != identity or saved.get("status") != "validated":
        raise ValueError(f"Judgment metadata mismatch: {path}")
    if identity.get('citation_protocol') == 'source-id-v1':
        from harness.citation_protocol import materialize_sources
        canonical, audit = materialize_sources(packet, saved['source_id_judgment'], 'source-id-v1')
        if canonical != saved['judgment'] or audit != saved['citation_materialization']:
            raise ValueError('Source-ID canonical materialization mismatch')
    return validate_judgment(packet, saved["judgment"])


def reviewed_for(packet, original, directory, model, effort, max_tokens, policy=None, citation_protocol=None):
    """Apply an explicit review overlay, bound to the exact original model judgment.

    Never mutate the raw cache; reviewers may narrow a composite claim and add its
    missing atomic claims. Revalidate the whole inventory and all evidence afterward.
    """
    if not directory:
        return original, None
    from harness.memory_judge import request_identity
    identity = request_identity(packet, model, effort, max_tokens, policy=policy, citation_protocol=citation_protocol)
    path = Path(directory) / (digest(identity) + ".json")
    if not path.exists():
        return original, None
    review = read_json(path)
    return apply_review(packet, original, review, identity)


def apply_review(packet, original, review, identity):
    """Validate and apply a review supplied by file or a portable test fixture."""
    if review.get("identity") != identity or review.get("original_judgment_hash") != digest(original):
        raise ValueError("Review belongs to a different original judgment")
    reviewer = review.get("reviewer", {})
    if reviewer.get("kind") not in {"assistant", "human"} or not reviewer.get("name"):
        raise ValueError("Review must identify its reviewer and whether assistant or human")
    result, changed = deepcopy(original), set()
    for patch in review.get("patches", []):
        section, key = patch["section"], patch["id"]
        if section not in result or (section, key) in changed:
            raise ValueError("Unknown or repeated review target")
        changed.add((section, key))
        rows = [r for r in result[section] if r["id"] == key]
        if len(rows) != 1 or not patch.get("reason", "").strip():
            raise ValueError("Review must name an existing row and explain the change")
        changes = patch["changes"]
        if not changes or set(changes) & {"id", "unit_id"}:
            raise ValueError("Review cannot change assertion identity or its anchored unit")
        rows[0].update(changes)
    for addition in review.get("additional_claims", []):
        if not addition.get("review_reason", "").strip():
            raise ValueError("Additional atomic claim needs a review explanation")
        result["claims"].append(addition["claim"])
    validate_judgment(packet, result)
    return result, dict(reviewer=reviewer, original_judgment_hash=digest(original),
                        review_hash=digest(review), patch_count=len(changed),
                        added_claims=len(review.get("additional_claims", [])))


def score_run(user, run, judgments=None, model="deepseek-flash", effort="none", max_tokens=16384, reviews=None, policy=None, citation_protocol=None):
    result, packets, issues = collect_packets(user, run)
    rows, review = [], list(issues)
    for event, packet in packets:
        row = dict(event=event, kind=packet["kind"], packet_hash=digest(packet), semantic=None,
                   status="unjudged")
        if packet["kind"] == "checkpoint":
            row["offline"] = offline_score(packet)
        if judgments:
            try:
                judged = judgment_for(packet, judgments, model, effort, max_tokens, policy=policy, citation_protocol=citation_protocol)
                if judged is not None:
                    judged, review_info = reviewed_for(packet, judged, reviews, model, effort, max_tokens, policy=policy, citation_protocol=citation_protocol)
                    row.update(semantic=semantic_score(packet, judged), status="validated")
                    row["judgment_origin"] = "model" if review_info is None else review_info["reviewer"]["kind"] + "_review"
                    from harness.memory_judge import request_identity
                    metadata = read_json(Path(judgments) / (digest(request_identity(packet, model, effort, max_tokens, policy=policy, citation_protocol=citation_protocol))+'.json'))
                    if metadata.get('citation_materialization'):
                        row['citation_protocol'] = 'source-id-v1'
                        row['citation_scope'] = 'entire_original_messages_not_minimal_excerpts'
                    if metadata.get('normalizations'):
                        row['automatic_abstentions'] = metadata['normalizations']
                        if review_info is None:
                            row['judgment_origin'] = 'model_with_abstention'
                    if metadata.get('retention_verification'):
                        row['retention_verification'] = metadata['retention_verification']
                        if review_info is None:
                            row['judgment_origin'] = 'model_verified' + ('_with_abstention' if metadata.get('normalizations') else '')
                    if review_info:
                        row["review_provenance"] = review_info
                    for section, items in judged.items():
                        for item in items:
                            # Preserve all judgments in cache; queue questionable ones for review.
                            if (item.get("status") not in {None, "full", "absent", "negated", "other_subject", "not_applicable"}
                                    or item.get("verdict") in {"error", "uncertain"}
                                    or item.get("duplicate_of") is not None
                                    or item.get("eligibility") == "uncertain"
                                    or (item.get("eligibility") == "required" and item.get("after") != "full")):
                                review.append(dict(event=event, section=section, assessment=item))
            except (ValueError, KeyError, TypeError) as exc:
                row.update(status="invalid_judgment", error=str(exc))
                review.append(dict(event=event, kind="invalid_judgment", error=str(exc)))
        if row["status"] == "unjudged":
            review.append(dict(event=event, kind="unjudged", packet_hash=row["packet_hash"]))
        rows.append(row)
    return dict(system=result["system"], user_id=result["user_id"], replay=result["replay"],
                dataset_hash=digest(user), result_hash=digest(result),
                rows=rows, input_issues=issues, review=review)


def summarize_runs(reports):
    """Checkpoint means -> replay means -> user means; bootstrap users in evaluate."""
    result = {}
    for system in sorted({r["system"] for r in reports}):
        reports_sys = [r for r in reports if r["system"] == system]
        metrics = {}
        for metric in ("noise_marker_hits", *METRICS):
            user_values, user_coverage = defaultdict(list), defaultdict(list)
            numerator = denominator = total = 0
            for report in reports_sys:
                values, coverages = [], []
                for row in report["rows"]:
                    score = row.get("offline", {}).get(metric) if metric == "noise_marker_hits" else (row["semantic"] or {}).get(metric)
                    if not isinstance(score, dict):
                        continue
                    numerator += score["numerator"]
                    denominator += score["denominator"]
                    total += score["total"]
                    if score["value"] is not None:
                        values.append(score["value"])
                    if score["coverage"] is not None:
                        coverages.append(score["coverage"])
                if values:
                    user_values[report["user_id"]].append(mean(values))
                if coverages:
                    user_coverage[report["user_id"]].append(mean(coverages))
            vals = [mean(v) for v in user_values.values()]
            metrics[metric] = dict(value=mean(vals) if vals else None,
                users=len(vals), user_values=vals, counts=ratio(numerator, denominator, total),
                coverage=mean(mean(v) for v in user_coverage.values()) if user_coverage else None)
        all_rows = [row for r in reports_sys for row in r["rows"]]
        metrics["assessment_coverage"] = dict(validated=sum(r["status"] == "validated" for r in all_rows),
            available=len(all_rows), input_issues=sum(len(r["input_issues"]) for r in reports_sys),
            unjudged=sum(r["status"] == "unjudged" for r in all_rows),
            invalid=sum(r["status"] == "invalid_judgment" for r in all_rows),
            judgment_origins={origin: sum(r.get("judgment_origin") == origin for r in all_rows)
                              for origin in sorted({r["judgment_origin"] for r in all_rows if "judgment_origin" in r})})
        result[system] = metrics
    return result


def readable_report(report, packets):
    rows = {row["event"]: row for row in report["rows"]}
    lines = ["# T10 记忆检查", "",
             f"系统：`{report['system']}`；用户：`{report['user_id']}`；重复：{report['replay']}。", "",
             "本报告读取已有结果，不调用 API。字符串命中只提供检查线索；未做语义判断的项目标为待评估。", ""]
    for event, packet in packets:
        if packet["kind"] != "checkpoint":
            continue
        row = rows[event]
        lines += [f"## {event}：模拟日期 {packet['now']}", "",
                  "### 应保留的事实", ""]
        lines.extend(f"- {g['text']}" for g in packet["gold"])
        lines += ["", "### 不应保留标记及旧值的字面命中", "",
                  "命中不等于错误：可能是别人的信息、否定句或历史记录。", "",
                  "| 候选类型 | 内容 | 命中位置 |", "|---|---|---|"]
        for candidate in row["offline"]["residue_marker_hits"]:
            locations = ", ".join(f"{h['file']} 第{h['line']}行" for h in candidate["hits"]) or "未字面命中"
            text = str(candidate["text"]).replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {candidate['kind']} | {text} | {locations} |")
        if not row["offline"]["residue_marker_hits"]:
            lines.append("| - | 无候选 | - |")
        noise = row["offline"]["noise_marker_hits"]
        lines += ["", f"噪声标记命中：{noise['numerator']}/{noise['denominator']}。", "",
                  "### 语义评分", ""]
        if row["semantic"] is None:
            lines += ["待评估。事实保留、精确率、冗余、条件、旧值和过期内容尚未得到语义评分。", ""]
        else:
            lines += [f"判断来源：`{row.get('judgment_origin', 'model')}`（复核结果与原模型缓存分开保存）。", ""]
            lines += ["| 指标 | 分子/分母 | 得分 | 可判定覆盖率 |", "|---|---|---|---|"]
            for name, value in row["semantic"].items():
                if isinstance(value, dict):
                    score = "不适用" if value["value"] is None else f"{value['value']:.3f}"
                    coverage = "不适用" if value["coverage"] is None else f"{value['coverage']:.3f}"
                    lines.append(f"| {name} | {value['numerator']}/{value['denominator']} | {score} | {coverage} |")
            lines.append("")
            flagged = [item["assessment"] for item in report["review"]
                       if item.get("event") == event and item.get("section") == "claims"]
            if flagged:
                lines += ["### 需要复核的具体记忆", "",
                          "error 是当前判断的事实/范围错误；uncertain 是待定；duplicate_of 指向重复内容。", "",
                          "| 记忆片段 | 判断 | 理由 |", "|---|---|---|"]
                for item in flagged:
                    text = item["quote"].replace("|", "\\|").replace("\n", " ")
                    reason = item["reason"].replace("|", "\\|").replace("\n", " ")
                    label = item["verdict"] + (f"; duplicate_of={item['duplicate_of']}" if item["duplicate_of"] else "")
                    lines.append(f"| {text} | {label} | {reason} |")
                lines.append("")
    transitions = [r for r in report["rows"] if r["kind"] == "transition"]
    lines += ["## 误删分析", "",
              f"已准备 {len(transitions)} 对相邻快照，已语义评估 {sum(r['status'] == 'validated' for r in transitions)} 对。", "",
              "误删必须满足：之前确实记住、之后仍应该保留、之后确实消失。正确更新和到期清理不算误删。", "",
              f"输入问题数：{len(report['input_issues'])}；待评估/复核项目见 `review.json`。", ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--user", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--judgments")
    ap.add_argument("--reviews", help="optional explicit, hash-bound review overlays; raw cache remains unchanged")
    ap.add_argument("--judge-model", default="deepseek-flash")
    ap.add_argument("--judge-effort", default="none")
    ap.add_argument("--judge-max-tokens", type=int, default=16384)
    from harness.memory_judge import CHECKPOINT_POLICIES, CHECKPOINT_POLICY
    ap.add_argument('--checkpoint-policy', choices=CHECKPOINT_POLICIES, default=CHECKPOINT_POLICY)
    from harness.citation_protocol import PROTOCOLS, VERBATIM
    ap.add_argument('--citation-protocol', choices=PROTOCOLS, default=VERBATIM)
    args = ap.parse_args(argv)
    user = read_json(args.user)
    _, packets, _ = collect_packets(user, args.run)
    output = Path(args.out)
    manifest = []
    for event, packet in packets:
        filename = digest(packet) + ".json"
        write_json(output / "packets" / filename, packet)
        manifest.append(dict(event=event, kind=packet["kind"], path="packets/" + filename))
    write_json(output / "manifest.json", dict(version=VERSION, packets=manifest))
    report = score_run(user, args.run, args.judgments, args.judge_model, args.judge_effort, args.judge_max_tokens, args.reviews, policy=args.checkpoint_policy, citation_protocol=args.citation_protocol)
    report['checkpoint_policy'] = args.checkpoint_policy
    report['citation_protocol'] = args.citation_protocol
    write_json(output / "metrics.json", report)
    write_json(output / "review.json", report["review"])
    (output / "report.md").write_text(readable_report(report, packets), encoding="utf-8")
    print(f"Exported {len(packets)} evidence packets; no API calls. Report: {output / 'metrics.json'}")


if __name__ == "__main__":
    main()
