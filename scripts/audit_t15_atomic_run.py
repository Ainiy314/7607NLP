"""Offline structural audit and full semantic-review queue, never a semantic judge.

Does not call APIs, modify the run, assign human labels, or rescore questions.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))

from harness.incremental_memory import bounded_sources
from harness.memory_judge import evaluation_usage

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def audit(base, user_path, prices_path):
    base=Path(base);user_path=Path(user_path)
    user=read(user_path);result=read(base/'result.json')
    journal_path=base/'workspace/memory/atomic_journal.json'
    if not journal_path.exists():
        journal_path=base/'atomic_journal.json'
    journal=read(journal_path)
    ledger=[json.loads(line) for line in (base/'ledger.jsonl').read_text(encoding='utf-8').splitlines() if line.strip()]
    expected_sources=bounded_sources(SimpleNamespace(user=user,session_index=len(user['sessions'])))
    answers=[a for cp in result['checkpoints'] for a in cp['answers']]
    expected_probes={p['probe_id'] for cp in user['checkpoints'] for p in cp['probes']}
    source_errors=[]
    groups={sid:g for sid,g in journal['groups'].items() if journal['sources'][sid]['role']=='user'}
    expected_user_ids={sid for sid,s in expected_sources.items() if s['role']=='user'}
    committed={i:v for i,v in journal['items'].items() if v['status']=='committed'}
    active_ids={v['item_id'] for v in journal['facts'].values()}
    queue=[]
    for item_id,item in committed.items():
        atom=item['atom'];owner=item_id.split('#')[0]
        refs=atom['source_ids']
        if owner not in refs or owner not in journal['sources']:
            source_errors.append(dict(item_id=item_id,error='Missing owning source'))
        elif any(s not in journal['sources'] or journal['sources'][s]['order']>journal['sources'][owner]['order'] for s in refs):
            source_errors.append(dict(item_id=item_id,error='Unknown or future evidence'))
        roles={journal['sources'][s]['role'] for s in refs if s in journal['sources']}
        required={'user'} if atom['kind']=='user_fact' else {'assistant'} if atom['kind']=='assistant_history' else {'user','assistant'}
        if not required<=roles:
            source_errors.append(dict(item_id=item_id,error='Wrong evidence role'))
        if item_id in active_ids and any(old in active_ids for old in atom['supersedes']):
            source_errors.append(dict(item_id=item_id,error='Predecessor still active'))
        queue.append(dict(item_id=item_id,atom=atom,currently_in_fact_map=item_id in active_ids,
                          sources=[journal['sources'][s] for s in refs if s in journal['sources']],
                          model_reason=item.get('reason'),verdict='unreviewed',reviewer='unassigned'))
    snapshots=list(base.glob('memory_after_*.json'))+list(base.glob('memory_c*.json'))
    expected_snapshots={'memory_after_'+s['session_id']+'.json' for s in user['sessions']} | {
        'memory_'+c['checkpoint_id']+'.json' for c in user['checkpoints']}
    probes=[a['probe_id'] for a in answers]
    checks=dict(input_hash_matches=result.get('input_sha256')==hashlib.sha256(user_path.read_bytes()).hexdigest(),
                exact_source_inventory=journal['sources']==expected_sources,
                exact_user_groups=set(groups)==expected_user_ids,
                all_sessions=[s['session_id'] for s in result['sessions']]==[s['session_id'] for s in user['sessions']],
                all_checkpoints=[c['checkpoint_id'] for c in result['checkpoints']]==[c['checkpoint_id'] for c in user['checkpoints']],
                all_probes=len(probes)==len(set(probes)) and set(probes)==expected_probes,
                exact_snapshots={s.name for s in snapshots}==expected_snapshots,
                no_evidence_errors=not source_errors)
    summary=dict(status='structural_audit_only_semantic_review_required',technical_checks=checks,
                 technical_pass=all(checks.values()),sessions=len(result['sessions']),checkpoints=len(result['checkpoints']),
                 answers=len(answers),correct=sum(a['correct'] for a in answers),snapshots=len(snapshots),
                 user_groups=len(groups),group_counts=dict(Counter(g['status'] for g in groups.values())),
                 item_counts=dict(Counter(i['status'] for i in journal['items'].values())),
                 pending_groups=[dict(source_id=s,source=journal['sources'][s],**g) for s,g in groups.items() if g['status']!='split'],
                 pending_items=[dict(item_id=i,**v) for i,v in journal['items'].items() if v['status']!='committed'],
                 evidence_errors=source_errors,wrong_answers=[a for a in answers if not a['correct']],
                 usage=evaluation_usage(ledger,read(prices_path),'peak'),
                 phase_counts=dict(Counter(r['stage'] for r in ledger)),api_errors=sum(not r['ok'] for r in ledger),
                 semantic_queue_count=len(queue),semantic_audit_complete=False,candidate_quality_pass=False,
                 human_full_run_signoff=False,formal_acceptance=False,
                 caveat='Technical completion is not semantic correctness. Pending, omission, replacement and expiry targets require original-source audit.')
    return summary,queue


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--user',type=Path,default=ROOT/'data/dev/dev_002.json')
    parser.add_argument('--prices',type=Path,default=ROOT/'config/prices.json')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    summary,queue=audit(args.run,args.user,args.prices)
    args.out.mkdir(parents=True,exist_ok=False)
    for name,value in [('mechanical_summary.json',summary),('semantic_review_queue.json',queue)]:
        (args.out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:summary[k] for k in ['technical_pass','sessions','answers','correct','semantic_queue_count','formal_acceptance']}))
