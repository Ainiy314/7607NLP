"""Offline allowlist export for a completed atomic diagnostic (never API requests)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('case')
    p.add_argument('--name',required=True)
    args=p.parse_args()
    if not re.fullmatch(r'[a-z0-9_]+',args.case) or not re.fullmatch(r'[a-z0-9_]+',args.name):
        raise ValueError('Simple case identifiers required')
    base=ROOT/'runs/t15'/args.case
    out=ROOT/'artifacts/t15'/args.name
    if not (base/'delivery.json').is_file():
        raise ValueError('Completed, audited delivery required')
    out.mkdir(parents=True,exist_ok=True)
    paths=['plan.json','delivery.json','frozen_sources.zip','semantic_audit.json','run.py',
           'live/usage.json','live/result.json','live/budget_status.json','live/ledger.jsonl',
           'live/incomplete.json','live/progress.json',
           'live/workspace/memory/atomic_journal.json']
    paths += ['live/'+f.name for f in (base/'live').glob('*.json') if f.name.startswith(('after_','date_'))]
    receipts=[]
    for name in paths:
        src=base/name
        if not src.is_file():
            continue
        dst=out/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
        receipts.append(dict(path=name,sha256=hashlib.sha256(dst.read_bytes()).hexdigest()))
    rows=[json.loads(l) for l in (base/'live/workspace/memory/atomic_model_calls.jsonl').read_text(encoding='utf-8').splitlines()]
    (out/'judgments.jsonl').write_text(''.join(json.dumps({k:r[k] for k in ['phase','source_id','finish','raw']},ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    (out/'manifest.json').write_text(json.dumps(dict(original_copy_receipts=receipts,
        omitted=['private config','API request payloads','session databases'],api_calls=0,
        review='Assistant audit, not independent human gold'),indent=2),encoding='utf-8')
    print(f'Exported completed {args.case} diagnostic without request data')


if __name__=='__main__':
    main()
