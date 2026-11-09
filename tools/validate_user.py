"""Validate MemUpkeep user files against data/FORMAT.md (v0.1).

Usage: py tools/validate_user.py data/samples/*.json
Exit code 1 if any file has errors.
"""
import json
import sys
from pathlib import Path

CATEGORIES = {
    "key_fact", "noise", "restatement", "complement", "explicit_update",
    "implicit_update", "partial_update", "temporary", "distractor",
}
NEEDS_REF = {"restatement", "complement", "explicit_update", "implicit_update",
             "partial_update"}
ROLES = {"current", "stale", "distractor", "overcorrected", "condition_lost"}


def validate(path: Path) -> list[str]:
    errs: list[str] = []
    d = json.loads(path.read_text(encoding="utf-8"))
    if d.get("format_version") != "0.1":
        errs.append("format_version must be '0.1'")
    if d.get("split") not in {"dev", "test"}:
        errs.append("split must be dev or test")

    items: dict[str, dict] = {}
    markers: list[str] = []
    session_ids: list[str] = []
    prev_date = ""
    for s in d.get("sessions", []):
        sid = s["session_id"]
        session_ids.append(sid)
        if s["date"] < prev_date:
            errs.append(f"{sid}: sessions not in date order")
        prev_date = s["date"]
        text = " ".join(m["content"] for m in s.get("dialogue", []))
        for m in s.get("dialogue", []):
            if m.get("role") not in {"user", "assistant"}:
                errs.append(f"{sid}: bad role {m.get('role')}")
            if not str(m.get("timestamp", "")).startswith(s["date"]):
                errs.append(f"{sid}: timestamp {m.get('timestamp')} not on session date")
        for it in s.get("items", []):
            iid = it["item_id"]
            cat = it.get("category")
            if iid in items:
                errs.append(f"{iid}: duplicate item_id")
            items[iid] = it
            if cat not in CATEGORIES:
                errs.append(f"{iid}: unknown category {cat}")
            if it.get("evidence", "") not in text:
                errs.append(f"{iid}: evidence not found verbatim in {sid} dialogue")
            if cat in NEEDS_REF and it.get("refers_to") not in items:
                errs.append(f"{iid}: refers_to must name an earlier item")
            if cat == "noise":
                mk = it.get("marker")
                if not mk or mk not in text:
                    errs.append(f"{iid}: noise marker missing from dialogue")
                markers.append(mk)
            if cat == "temporary" and not it.get("valid_until"):
                errs.append(f"{iid}: temporary item needs valid_until")
            if cat == "distractor" and it.get("subject") == "user":
                errs.append(f"{iid}: distractor subject must not be 'user'")
    if len(markers) != len(set(markers)):
        errs.append("noise markers are not unique")

    for c in d.get("checkpoints", []):
        cid = c["checkpoint_id"]
        if c["after_session"] not in session_ids:
            errs.append(f"{cid}: unknown after_session")
        for p in c.get("probes", []):
            pid = p["probe_id"]
            roles = p.get("option_roles", {})
            if set(roles) != set(p.get("options", {})):
                errs.append(f"{pid}: option_roles keys differ from options")
            if roles.get(p.get("answer")) != "current":
                errs.append(f"{pid}: answer option must have role 'current'")
            if list(roles.values()).count("current") != 1:
                errs.append(f"{pid}: exactly one option must be 'current'")
            if not set(roles.values()) <= ROLES:
                errs.append(f"{pid}: unknown role")
            for ref in p.get("tests_items", []):
                if ref not in items:
                    errs.append(f"{pid}: tests_items references unknown {ref}")
    return errs


def main() -> int:
    bad = 0
    for arg in sys.argv[1:]:
        errs = validate(Path(arg))
        status = "OK" if not errs else f"{len(errs)} error(s)"
        print(f"{arg}: {status}")
        for e in errs:
            print("  -", e)
        bad += bool(errs)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
