"""Build a local Zihan handoff with source, selected evidence, hashes, and no API config."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = (
    "runs/revise_merge/dev_sample_01/r4",
    "runs/replay_curate_mem/dev_001/r109", "runs/replay_curate_mem/dev_002/r108",
    "runs/curate_mem/dev_001/r107", "runs/curate_mem/dev_002/r105",
    "runs/semantic_replay_dev001_r109_c1_01",
    "runs/semantic_replay_dev002_r108_c1c2_01", "runs/semantic_replay_dev002_r108_c3c4c5_01",
    "runs/event_scope_01", "runs/incident_adjudication_02",
)


def allowed(path):
    rel = path.relative_to(ROOT)
    return (not set(rel.parts) & {"__pycache__", "sessions", ".git", ".venv", "private"}
            and path.name not in {"config.json", "nanobot.local.json", ".env", "HANDOFF.md"}
            and (path.suffix.lower() in {".py", ".md", ".txt", ".json", ".jsonl", ".csv", ".pdf"}
                 or rel.as_posix() == ".gitignore"))


def main():
    files = set()
    for folder in ("harness", "tests", "scripts", "tools", "docs", "notes", "gen", "data"):
        files.update(p for p in (ROOT / folder).rglob("*") if p.is_file() and allowed(p))
    for name in ("README.md", "TASKS.md", "FINDINGS.md", "proposal.txt", "7607NLP.pdf",
                 ".gitignore", "config/prices.json", "config/nanobot.example.json"):
        if (ROOT / name).is_file():
            files.add(ROOT / name)
    for folder in EVIDENCE:
        base = ROOT / folder
        if not (base / "result.json").exists() and not (base / "audit.json").exists():
            raise ValueError("Missing handoff evidence: " + folder)
        files.update(p for p in base.rglob("*") if p.is_file() and allowed(p))
    files.update(p for p in (ROOT / "runs/handoff").glob("*.json") if allowed(p))
    # Check all inputs before creating the ZIP. The only allowed key-shaped
    # string is the repository's documented example placeholder.
    for path in sorted(files):
        data = path.read_bytes().replace(b"sk-PASTE_YOUR_DEEPSEEK_KEY_HERE", b"PLACEHOLDER")
        if re.search(rb"\bsk-[A-Za-z0-9_-]{20,}\b", data):
            raise ValueError("Credential-shaped content in " + str(path.relative_to(ROOT)))
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output = ROOT / "runs/handoff" / f"zihan_handoff_{stamp}.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = []
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            content = path.read_bytes()
            rel = path.relative_to(ROOT).as_posix()
            archive.writestr(rel, content)
            manifest.append(dict(path=rel, bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
        archive.writestr("ARCHIVE_MANIFEST.json", json.dumps(dict(files=manifest,
            note="Read docs/ZIHAN_HANDOFF.md first. No API configs, databases, dependencies, or git metadata. "
                 "Contains selected evidence, not all historical runs. Test data included for transfer only; "
                 "no new test-set experiments were executed."), indent=2))
    with zipfile.ZipFile(output) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP integrity failure")
        for item in manifest:
            if hashlib.sha256(archive.read(item["path"])).hexdigest() != item["sha256"]:
                raise ValueError("Manifest mismatch")
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
    print(json.dumps(dict(path=str(output), files=len(files), bytes=output.stat().st_size,
                          sha256=digest), indent=2))


if __name__ == "__main__":
    main()
