"""Create and verify a secret-excluding local progress snapshot."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output = ROOT / "runs/checkpoints" / f"progress_{stamp}.zip"
output.parent.mkdir(parents=True, exist_ok=True)
files = set()
for folder in ("harness", "tests", "scripts", "docs", "notes", "tools", "gen", "data"):
    files.update(p for p in (ROOT / folder).rglob("*") if p.is_file())
for name in ("README.md", "TASKS.md", "FINDINGS.md", "proposal.txt", "7607NLP.pdf", ".gitignore", "config/prices.json"):
    if (ROOT / name).is_file():
        files.add(ROOT / name)
for path in (ROOT / "runs").iterdir():
    if path.is_dir() and (path.name in {"curate_mem", "revise_merge", "_logs"}
                          or path.name.startswith(("semantic_", "recover", "employment_"))):
        files.update(p for p in path.rglob("*") if p.is_file())


def allowed(path):
    rel = path.relative_to(ROOT)
    return (not set(rel.parts) & {"__pycache__", "sessions", ".git", ".venv"}
            and path.name not in {"config.json", "nanobot.local.json", ".env"}
            and path.suffix.lower() in {".py", ".md", ".txt", ".json", ".jsonl", ".csv", ".log", ".pdf"}
            or rel.as_posix() == ".gitignore")


manifest = []
with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(filter(allowed, files)):
        content = path.read_bytes()
        if re.search(rb"\bsk-[A-Za-z0-9_-]{20,}\b", content):
            raise RuntimeError(f"Possible credential pattern in {path.relative_to(ROOT)}; archive not approved")
        name = path.relative_to(ROOT).as_posix()
        archive.writestr(name, content)
        manifest.append(dict(path=name, bytes=len(content), sha256=hashlib.sha256(content).hexdigest()))
    archive.writestr("ARCHIVE_MANIFEST.json", json.dumps(dict(created=stamp, files=manifest,
        note="Source and readable artifacts only; API config, databases, dependencies and git excluded"), indent=2))
with zipfile.ZipFile(output) as archive:
    if archive.testzip() is not None:
        raise RuntimeError("Archive integrity failed")
    for item in manifest:
        if hashlib.sha256(archive.read(item["path"])).hexdigest() != item["sha256"]:
            raise RuntimeError("Manifest mismatch")
digest = hashlib.sha256(output.read_bytes()).hexdigest()
output.with_suffix(".zip.sha256").write_text(f"{digest}  {output.name}\n", encoding="ascii")
print(json.dumps(dict(path=str(output), files=len(manifest), bytes=output.stat().st_size, sha256=digest)))
