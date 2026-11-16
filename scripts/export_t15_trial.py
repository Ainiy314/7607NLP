"""Export an allowlisted r509 review bundle without config, DBs or requests.

Offline only. This preserves original run outputs and creates public copies.
"""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[1]
TRIAL = ROOT/'runs/t15/handoff_next/item_regression_r509'
RUN = ROOT/'runs/revise_merge_items/dev_002/r509'
OUT = ROOT/'artifacts/t15/r509'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    delivery = read(TRIAL/'delivery.json')
    assert delivery['status']=='completed_with_target_failures' and delivery['calls']==309
    files = ['acceptance_criteria.json','acceptance_result.json','delivery.json',
             'mechanical_summary.json','cost_estimate.json','semantic_audit_completed.json',
             'pending_items.json']
    sources = [(TRIAL/name, OUT/name) for name in files]
    sources += [(RUN/name, OUT/'run'/name) for name in ['result.json','ledger.jsonl','budget_status.json']]
    sources += [(p, OUT/'run'/p.name) for p in sorted(RUN.glob('memory_*.json'))]
    sources += [(RUN/'workspace/memory'/name, OUT/'run'/name)
                for name in ['history.jsonl','item_journal.json']]
    sources += [(ROOT/'runs/t15/handoff_next/cumulative_costs.json', OUT/'cumulative_costs.json')]
    OUT.mkdir(parents=True, exist_ok=True)
    receipts = []
    for source, target in sources:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        receipts.append(dict(path=str(target.relative_to(OUT)).replace('\\','/'),
                             sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
                             bytes=target.stat().st_size))
    private = read(TRIAL/'candidate_manifest.json')
    public = dict(version=private['version'], created_utc=private['created_utc'],
                  files={p:h for p,h in private['files'].items() if p!='config/nanobot.local.json'},
                  environment=dict(python=private['environment']['python'], packages=private['environment']['packages']),
                  candidate_status=private['candidate_status'],
                  redactions=['Local private config hash, executable path and local launch commands omitted.'],
                  original_private_manifest_retained_locally=True,
                  note='Public subset, not byte-identical to the private frozen manifest. Full local pre/post identity check recorded in delivery.json.')
    write(OUT/'public_candidate_manifest.json',public)
    proposal=read(TRIAL/'execution_proposal.json')
    write(OUT/'execution_record.json',dict(authorized_usd=25,max_responses=1200,
          command=['.venv/Scripts/python',*proposal['argv'][1:]],
          started_utc=read(TRIAL/'execution_started.json')['started_utc'],
          finished=read(TRIAL/'execution_finished.json'),automatic_rerun=False,
          reasoning='low',temperature=0,proposal_max_output=4096,review_max_output=2048,
          provider='deepseek',model='deepseek-flash',data='data/dev/dev_002.json',
          source_policy='Original messages only through current session; no future or gold as model evidence.',
          credentials_exported=False))
    # Freeze exact checkout bytes independently of Git's platform line endings.
    snapshot=OUT/'candidate_sources.zip'
    with zipfile.ZipFile(snapshot,'w',compression=zipfile.ZIP_DEFLATED) as archive:
        for rel,expected in public['files'].items():
            source=ROOT/rel
            if hashlib.sha256(source.read_bytes()).hexdigest()!=expected:
                raise ValueError('Frozen source changed: '+rel)
            archive.write(source,arcname=rel)
        archive.write(ROOT/'nanobot/LICENSE',arcname='nanobot/LICENSE')
    # Explicitly inspect configured secret values in memory; never print them.
    secrets=[]
    def collect(value):
        if isinstance(value,dict):
            for k,v in value.items():
                if k.lower() in {'apikey','accesstoken','token','password'} and isinstance(v,str) and len(v)>=10:
                    secrets.append(v.encode())
                else:
                    collect(v)
        elif isinstance(value,list):
            for v in value:
                collect(v)
    collect(read(ROOT/'config/nanobot.local.json'))
    for path in OUT.rglob('*'):
        if path.is_file() and any(secret in path.read_bytes() for secret in secrets):
            raise ValueError('Configured credential detected in public artifact: '+str(path.relative_to(OUT)))
    with zipfile.ZipFile(snapshot) as archive:
        if any(secret in archive.read(name) for name in archive.namelist() for secret in secrets):
            raise ValueError('Configured credential detected in source snapshot')
    write(OUT/'bundle_manifest.json',dict(original_copy_receipts=receipts,
          scope='Synthetic development data and allowlisted trial evidence; not an independently reviewed benchmark.',
          omitted=['private config and hash','API requests','session databases','provider credentials','local process paths'],
          source_snapshot=dict(path=snapshot.name,sha256=hashlib.sha256(snapshot.read_bytes()).hexdigest(),
                               note='Exact frozen public source bytes plus upstream license; private config excluded.'),
          api_calls=0,export_date='2026-11-17'))
    print(f'Exported {len(receipts)} original evidence files plus public metadata; credential check passed, API calls=0.')


if __name__=='__main__':
    main()
