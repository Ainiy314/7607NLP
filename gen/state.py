"""Gold state for MemUpkeep scripts (data/FORMAT.md v0.1).

The state transition function walks the labelled items in session order and
returns, for a checkpoint time `now`, the user's active facts plus the strings
that should no longer appear in memory.

Script-only fields (not part of FORMAT v0.1, dropped from the rendered user file):
    retires          on an update: strings naming the superseded value, e.g. ["Wei Chen"]
    expiry_markers   on a temporary item: strings that are stale once valid_until has passed
"""
from __future__ import annotations

UPDATES = {"explicit_update", "implicit_update", "partial_update"}


def _iter_items(sessions: list[dict], upto_session: str):
    for s in sessions:
        for it in s["items"]:
            yield s, it
        if s["session_id"] == upto_session:
            return


def gold_at(sessions: list[dict], upto_session: str, now: str) -> dict:
    """Return gold_state, stale markers, expired markers and noise markers at a checkpoint."""
    facts: dict[str, dict] = {}          # attribute -> {value, conditions, valid_until?}
    temporaries: list[dict] = []         # every temporary item, in order
    stale: list[str] = []
    expired: list[str] = []
    noise: list[str] = []
    by_id: dict[str, dict] = {}

    for _s, it in _iter_items(sessions, upto_session):
        by_id[it["item_id"]] = it
        cat = it["category"]
        if cat == "noise":
            noise.append(it["marker"])
            continue
        if it.get("subject", "user") != "user" or cat in {"distractor", "restatement"}:
            continue
        attr = it["attribute"]
        if cat == "key_fact":
            facts[attr] = {"value": it["value"], "conditions": list(it.get("conditions", []))}
        elif cat == "complement":
            target = by_id[it["refers_to"]]["attribute"]
            facts.setdefault(target, {"value": it["value"], "conditions": []})
            facts[target]["conditions"] += it.get("conditions", [])
        elif cat in UPDATES:
            old = facts.get(attr, {})
            conds = it.get("conditions")
            if conds is None:  # a partial update keeps old conditions unless it states new ones; a full replacement drops them
                conds = old.get("conditions", []) if cat == "partial_update" else []
            facts[attr] = {"value": it["value"], "conditions": list(conds)}
            stale += it.get("retires", [])
        elif cat == "temporary":
            temporaries.append(it)
        else:
            raise ValueError(f"unknown category {cat}")

    state = []
    for attr, f in facts.items():
        entry = {"attribute": attr, "value": f["value"]}
        if f["conditions"]:
            entry["conditions"] = f["conditions"]
        state.append(entry)
    active: dict[str, dict] = {}
    for it in temporaries:
        if it.get("valid_from", "0000") <= now <= it["valid_until"]:
            active[it["attribute"]] = it  # a later temporary on the same attribute wins
        elif now > it["valid_until"]:
            expired += it.get("expiry_markers", [])
    for attr, it in active.items():
        state.append({"attribute": attr, "value": it["value"], "valid_until": it["valid_until"]})
    return {"gold_state": state, "stale": stale, "expired": expired, "noise": noise}


def fact_sentence(entry: dict) -> str:
    """Plain-language atomic fact for memory_gold.must_contain (matched semantically by T10)."""
    text = f"The user's {entry['attribute'].replace('_', ' ')}: {entry['value']}"
    if entry.get("conditions"):
        text += " (" + "; ".join(entry["conditions"]) + ")"
    if entry.get("valid_until"):
        text += f" (until {entry['valid_until']})"
    return text + "."
