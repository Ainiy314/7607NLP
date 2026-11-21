"""Offline inventory of complete local development runs, NOT completed reviews."""
import csv
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'artifacts/t15/v24_execution_package/review_inventory.csv'
    rows=[]
    for path in sorted((ROOT/'runs').glob('*/*/r*/result.json')):
        try:
            result=json.loads(path.read_text(encoding='utf-8'))
            user=result.get('user_id')
            expected={'dev_001':19,'dev_002':17}.get(user)
            checkpoints=result.get('checkpoints',[])
            if expected is None or len(result.get('sessions',[]))!=expected or len(checkpoints)!=5 or sum(len(c.get('answers',[])) for c in checkpoints)!=28:
                continue
            rows.append(dict(run_path=path.parent.relative_to(ROOT).as_posix(),
                user=user,system=result.get('system',path.parent.parent.parent.name),
                sessions=expected,checkpoints=5,answers=28,
                ledger_present=(path.parent/'ledger.jsonl').is_file(),
                snapshots_present=len(list(path.parent.glob('memory_*.json'))),
                review_selection='pending_protocol_selection_not_automatically_eligible',
                reviewer='',full_run_reviewed='',evidence_and_scope='',updates_and_expiry='',
                automatic_metric_check='',verdict='',notes=''))
        except (ValueError,TypeError,OSError):
            continue
    columns=list(rows[0]) if rows else ['run_path','reviewer','verdict','notes']
    with out.open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps(dict(local_complete_run_candidates=len(rows),independent_reviews_completed=0,
        original_full_run_review_requirement=20,
        note='Historical variants may not satisfy final protocol selection. CSV is a batch worksheet, not review evidence.')))


if __name__=='__main__': main()
