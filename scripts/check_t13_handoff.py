"""Read-only intake inventory for teammate replay bundles; never calls providers."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runs-root',type=Path,default=ROOT/'runs')
    p.add_argument('--out',type=Path,default=ROOT/'runs/t15/offline_atomic_20261117/intake.json')
    args=p.parse_args()
    rows=[]
    for rel,n in [('replay_curate_mem/dev_001/r109',19),('replay_curate_mem/dev_002/r108',17)]:
        folder=args.runs_root/rel
        required=['result.json','ledger.jsonl','replay_manifest.json','audit.json',
                  'workspace/memory/fact_index.json','workspace/memory/history.jsonl']
        required += [f'memory_after_s{i:02d}.json' for i in range(1,n+1)]
        required += [f'memory_c{i}.json' for i in range(1,6)]
        missing=[name for name in required if not (folder/name).is_file()]
        rows.append(dict(path=rel,status='missing_or_partial' if missing else 'inventory_present_not_yet_semantically_verified',missing=missing))
    for rel in ['curate_mem/dev_001/r107','curate_mem/dev_002/r105']:
        rows.append(dict(path=rel,original_extraction_inputs={name:(args.runs_root/rel/name).is_file()
          for name in ['result.json','workspace/memory/history.jsonl','workspace/memory/candidate_archive.jsonl']}))
    report=dict(api_calls=0,read_only_inventory=True,runs=rows,
        handoff='Provide listed files in original relative paths; exclude config.json, credentials, API request logs and session databases.',
        next_checks=['Match replay manifests to original archive hashes and original user data version.',
                     'Use original frozen user JSON when current revised data hash differs; do not relabel old results.',
                     'Verify sources, dates, cursors, ledger and semantic-audit coverage independently.'],
        status='awaiting_original_files' if any(r.get('missing') for r in rows) else 'requires_full_provenance_check')
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(dict(status=report['status'],api_calls=0,report=str(args.out))))


if __name__=='__main__':
    main()
