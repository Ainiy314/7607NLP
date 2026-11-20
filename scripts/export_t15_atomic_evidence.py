"""Read-only allowlisted export of a complete atomic run; no semantic verdicts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.audit_t15_atomic_run import audit


def export(base, out):
    base, out = Path(base), Path(out)
    summary, queue = audit(base, ROOT / 'data/dev/dev_002.json', ROOT / 'config/prices.json')
    if not summary['technical_pass']:
        raise ValueError('Complete structurally valid run required')
    out.mkdir(parents=True, exist_ok=False)
    files = [base / 'result.json', base / 'ledger.jsonl', base / 'budget_status.json',
             base / 'workspace/memory/atomic_journal.json', *base.glob('memory_*.json')]
    for path in files:
        shutil.copy2(path, out / path.name)
    def write(name, value):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    write('mechanical_summary.json', summary)
    write('semantic_review_queue.json', queue)
    calls = [json.loads(line) for line in (base / 'workspace/memory/atomic_model_calls.jsonl').read_text(encoding='utf-8').splitlines()]
    (out / 'judgments.jsonl').write_text(''.join(json.dumps({k: row[k] for k in ['phase', 'source_id', 'finish', 'raw']}, ensure_ascii=False) + '\n' for row in calls), encoding='utf-8')
    write('manifest.json', dict(status='structural_export_semantic_audit_required',
        source_run=base.relative_to(ROOT).as_posix(), api_calls_for_export=0,
        original_run_unchanged=True, derived_date_views=False,
        excluded=['private config', 'API request payloads', 'session databases'],
        receipts=[dict(path=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(out.iterdir())]))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    result = export(args.run.resolve(), args.out.resolve())
    print(json.dumps({k: result[k] for k in ['technical_pass', 'sessions', 'answers', 'correct', 'usage']}))
