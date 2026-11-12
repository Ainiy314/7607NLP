"""T13 candidate boundary: validate model output against user-turn evidence.

No benchmark labels are accepted here. A whole malformed block is rejected so
the caller can retain the original Consolidator checkpoint and count fallback.
"""
from __future__ import annotations

from datetime import date
import json

START = "<memory_candidates>"
END = "</memory_candidates>"


def parse_candidates(archive: str, dialogue: list[dict]) -> list[dict]:
    if archive.count(START) != 1 or archive.count(END) != 1:
        raise ValueError("exactly one candidate block required")
    start = archive.index(START) + len(START)
    end = archive.index(END)
    if end < start:
        raise ValueError("candidate markers reversed")
    payload = json.loads(archive[start:end])
    if not isinstance(payload, list):
        raise ValueError("candidate array required")
    clean = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError("candidate object required")
        required = {"subject", "attribute", "value", "conditions", "source_turn", "evidence",
                    "valid_from", "valid_until"}
        if set(item) != required:
            raise ValueError("candidate fields differ from schema")
        for key in ("subject", "attribute", "value", "evidence"):
            if not isinstance(item[key], str) or not item[key].strip():
                raise ValueError(f"nonempty {key} required")
        turn = item["source_turn"]
        if type(turn) is not int or not 0 <= turn < len(dialogue):
            raise ValueError("invalid zero-based source turn")
        source = dialogue[turn]
        if source.get("role") != "user":
            raise ValueError("candidate source must be a user turn")
        if item["evidence"] not in source.get("content", ""):
            raise ValueError("evidence must be a verbatim substring of the source")
        if not isinstance(item["conditions"], list) or any(
                not isinstance(c, str) or not c.strip() for c in item["conditions"]):
            raise ValueError("conditions must be nonempty strings")
        bounds = []
        for key in ("valid_from", "valid_until"):
            value = item[key]
            if value is not None:
                if not isinstance(value, str) or len(value) != 10:
                    raise ValueError("validity must be an ISO date or null")
                date.fromisoformat(value)
            bounds.append(value)
        if all(bounds) and bounds[0] > bounds[1]:
            raise ValueError("validity interval reversed")
        clean.append(dict(item, conditions=list(item["conditions"])))
    return clean
