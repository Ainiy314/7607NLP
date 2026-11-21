"""Allowlisted final r512 evidence; excludes config, requests and databases."""
import csv
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]


def main():
    base=ROOT/'runs/revise_merge_atoms/dev_002/r512'
    audit=ROOT/'runs/t15/v26_execution_package/r512_audit'
    out=ROOT/'artifacts/t15/r512'
    out.mkdir(exist_ok=False)
    def read(p): return json.loads(p.read_text(encoding='utf-8'))
    delivery=read(audit/'delivery.json')
    assert delivery['assistant_reviewed_commits']==133
    receipts=[]
    files=[(p,p.name) for p in [base/'result.json',base/'ledger.jsonl',base/'budget_status.json']]
    files += [(p,p.name) for p in base.glob('memory_*.json')]
    files += [(base/'workspace/memory/atomic_journal.json','atomic_journal.json')]
    files += [(audit/name,name) for name in ['delivery.json','mechanical_summary.json','semantic_audit.json','root_causes.json']]
    for src,name in files:
        dst=out/name
        shutil.copy2(src,dst)
        receipts.append(dict(path=name,sha256=hashlib.sha256(dst.read_bytes()).hexdigest()))
    rows=[json.loads(line) for line in (base/'workspace/memory/atomic_model_calls.jsonl').read_text(encoding='utf-8').splitlines()]
    (out/'judgments.jsonl').write_text(''.join(json.dumps({k:r[k] for k in ['phase','source_id','finish','raw']},ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    labels=read(audit/'semantic_audit.json')
    with (out/'bulk_assertion_review.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['item_id','source_text','memory_text','assistant_verdict','human_verdict','reviewer','notes'])
        writer.writeheader()
        for row in labels:
            writer.writerow(dict(item_id=row['item_id'],source_text='\n'.join(s['text'] for s in row['sources']),memory_text=row['atom']['text'],
                assistant_verdict=row['verdict'],human_verdict='',reviewer='',notes=''))
    original=ROOT/'artifacts/t15/v24_execution_package/review_inventory.csv'
    with original.open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.DictReader(stream); columns=reader.fieldnames; inventory=list(reader)
    row={k:'' for k in columns}
    row.update(run_path='runs/revise_merge_atoms/dev_002/r512',user='dev_002',system='revise_merge_atoms',
        sessions=17,checkpoints=5,answers=28,ledger_present=True,snapshots_present=22,
        review_selection='pending_protocol_selection_not_automatically_eligible')
    inventory.append(row)
    with (out/'full_run_reviews.csv').open('w',encoding='utf-8-sig',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=columns); writer.writeheader(); writer.writerows(inventory)
    proposal=dict(status='data_owner_decision_required_not_applied',probe_id='c3_p01',
        original_data_sha256=hashlib.sha256((ROOT/'data/dev/dev_002.json').read_bytes()).hexdigest(),
        checkpoint_date='2026-11-09',evidence_source='s14:6',
        old_question='When does the user have piano lessons?',old_gold='Saturday afternoons',
        finding='Current pause through December10 conflicts with weekday-only options; usual schedule versus current activity needs explicit scope.',
        alternatives=[dict(construct='current_status',question='As of November9, what is the status of the user\'s piano lessons?',answer='Paused through December10'),
                      dict(construct='usual_schedule',question='Ignoring the temporary pause, what regular piano schedule had the user most recently confirmed?',answer='Saturday afternoons')],
        no_retrospective_rescore=True,no_original_data_change=True)
    (out/'question_revision_proposal.json').write_text(json.dumps(proposal,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest=dict(original_copy_receipts=receipts,export_api_calls=0,trial_model_responses=366,
        omitted=['private config','API request payloads','session databases'],
        authority='Assistant audit complete; independent human full-run reviews remain0. CSV rows are not completed reviews.',
        frozen_code_reference='../v26_execution_package/frozen_sources.zip')
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print('Exported r512 and bulk review worksheets; original data/scores unchanged')


if __name__=='__main__': main()
