"""T13 durable fact storage and deterministic date-based Markdown rendering.

This module does not decide semantic merges. Its caller supplies validated entries.
An undo journal makes interrupted multi-file publication recoverable on next open.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import uuid

FILES = ("USER.md", "memory/MEMORY.md")


def atomic_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def validate_entries(entries):
    ids = set()
    for entry in entries:
        for key in ("id", "subject", "attribute", "value"):
            if not isinstance(entry.get(key), str) or not entry[key].strip() or "\n" in entry[key] or "\r" in entry[key]:
                raise ValueError(f"invalid {key}")
        if entry["id"] in ids:
            raise ValueError("duplicate fact ID")
        ids.add(entry["id"])
        if entry.get("file") not in FILES:
            raise ValueError("invalid destination file")
        conditions = entry.get("conditions")
        if not isinstance(conditions, list) or any(not isinstance(c, str) or not c.strip()
                                                   or "\n" in c or "\r" in c for c in conditions):
            raise ValueError("invalid conditions")
        sources = entry.get("sources")
        if not isinstance(sources, list) or not sources:
            raise ValueError("provenance required")
        for source in sources:
            if (not isinstance(source, dict) or not isinstance(source.get("session_key"), str)
                    or not source["session_key"] or type(source.get("source_turn")) is not int
                    or source["source_turn"] < 0 or not isinstance(source.get("evidence"), str)
                    or not source["evidence"].strip()):
                raise ValueError("invalid provenance")
        for key in ("valid_from", "valid_until"):
            value = entry.get(key)
            if value is not None:
                if not isinstance(value, str) or len(value) != 10:
                    raise ValueError("invalid date")
                date.fromisoformat(value)
        if entry.get("valid_from") and entry.get("valid_until") and entry["valid_from"] > entry["valid_until"]:
            raise ValueError("reversed interval")


def render(entries, now: str):
    """Inclusive valid_until; no explicit bound means never age-expire."""
    if not isinstance(now, str) or len(now) != 10:
        raise ValueError("now must be an ISO date")
    date.fromisoformat(now)
    validate_entries(entries)
    lines = {name: [] for name in FILES}
    locations = {}
    for entry in entries:
        if entry.get("valid_until") and now > entry["valid_until"]:
            continue
        text = f"- {entry['subject']} / {entry['attribute']}: {entry['value']}"
        if entry.get("valid_from") and now < entry["valid_from"]:
            text += "; status: upcoming (not yet in effect)"
        if entry["conditions"]:
            text += "; conditions: " + "; ".join(entry["conditions"])
        if entry.get("valid_from") or entry.get("valid_until"):
            text += f"; validity: {entry.get('valid_from') or '*'} to {entry.get('valid_until') or '*'}"
        file = entry["file"]
        lines[file].append(text)
        locations[entry["id"]] = {"file": file, "line": len(lines[file]) + 2}
    files = {name: "# Curated facts\n\n" + "\n".join(rows) + ("\n" if rows else "")
             for name, rows in lines.items()}
    return files, locations


class FactIndex:
    """Exclusive owner of two Markdown files; caller must initialize existing facts first.

    Single process only. Recovery occurs before reads; this is not concurrent-reader
    atomicity, nor a substitute for a database under concurrent writers.
    """

    def __init__(self, workspace):
        self.root = Path(workspace)
        self.path = self.root / "memory/fact_index.json"
        self.journal = self.root / "memory/fact_index.pending.json"
        if self.journal.exists():
            self._restore(json.loads(self.journal.read_text(encoding="utf-8")))

    def _replace_text(self, name, value):
        path = self.root / name
        if value is None:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
        try:
            temp.write_text(value, encoding="utf-8", newline="")
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)

    def _restore(self, undo):
        expected = {*FILES, "memory/fact_index.json"}
        if set(undo) != expected or any(v is not None and not isinstance(v, str) for v in undo.values()):
            raise ValueError("invalid recovery journal")
        for name, text in undo.items():
            self._replace_text(name, text)
        self.journal.unlink()

    def load(self):
        if self.journal.exists():
            self._restore(json.loads(self.journal.read_text(encoding="utf-8")))
        if not self.path.exists():
            return None
        state = json.loads(self.path.read_text(encoding="utf-8"))
        if state.get("version") != 1:
            raise ValueError("unsupported index version")
        files, locations = render(state["entries"], state["rendered_at"])
        if locations != state["locations"] or any(
                not (self.root / name).exists() or (self.root / name).read_text(encoding="utf-8") != text
                for name, text in files.items()):
            raise ValueError("index/Markdown mismatch")
        return state

    def commit(self, entries, now, cursor, *, initial_files=None):
        old = self.load()
        if type(cursor) is not int or cursor < 0 or (old and cursor < old["cursor"]):
            raise ValueError("invalid cursor")
        if old is None and any((self.root / name).exists() and (self.root / name).read_text(encoding="utf-8").strip()
                               for name in FILES):
            actual = {name: (self.root / name).read_text(encoding="utf-8")
                      if (self.root / name).exists() else "" for name in FILES}
            if initial_files != actual:
                raise ValueError("existing memory must be indexed before initialization")
        entries = deepcopy(entries)
        files, locations = render(entries, now)
        state = dict(version=1, cursor=cursor, rendered_at=now, entries=entries, locations=locations)
        undo = {name: (self.root / name).read_text(encoding="utf-8") if (self.root / name).exists() else None
                for name in (*FILES, "memory/fact_index.json")}
        atomic_json(self.journal, undo)
        try:
            for name, text in files.items():
                self._replace_text(name, text)
            atomic_json(self.path, state)
            self.load_without_recovery_check(state)
        except Exception:
            self._restore(undo)
            raise
        self.journal.unlink()
        return state

    def load_without_recovery_check(self, state):
        files, _ = render(state["entries"], state["rendered_at"])
        persisted = json.loads(self.path.read_text(encoding="utf-8"))
        if persisted != state or any((self.root / name).read_text(encoding="utf-8") != text
                                     for name, text in files.items()):
            raise ValueError("publication verification failed")

    def refresh(self, now):
        state = self.load()
        if state is None:
            raise ValueError("index is not initialized")
        if now < state["rendered_at"]:
            raise ValueError("clock moved backwards")
        return self.commit(state["entries"], now, state["cursor"])
