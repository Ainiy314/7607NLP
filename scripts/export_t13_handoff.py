"""Package teammate raw runs by allowlist. No API/config/request/DB export.

Run on the machine containing T13 runs:
  python scripts/export_t13_handoff.py --export --out artifacts/t13_handoff
Default is read-only inventory. Missing required raw evidence blocks export.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]


def inventory(runs):
    files=[];missing=[]
    for rel,n in [('replay_curate_mem/dev_001/r109',19),('replay_curate_mem/dev_002/r108',17)]:
        names=['result.json','ledger.jsonl','replay_manifest.json','audit.json',
               'workspace/memory/fact_index.json','workspace/memory/history.jsonl']
        names += [f'memory_after_s{i:02d}.json' for i in range(1,n+1)]
        names += [f'memory_c{i}.json' for i in range(1,6)]
        for name in names:
            (files if (runs/rel/name).is_file() else missing).append(rel+'/'+name)
    for rel in ['curate_mem/dev_001/r107','curate_mem/dev_002/r105']:
        for name in ['result.json','workspace/memory/history.jsonl','workspace/memory/candidate_archive.jsonl']:
            (files if (runs/rel/name).is_file() else missing).append(rel+'/'+name)
    return files,missing


def export(runs,out,root=ROOT):
    files,missing=inventory(runs)
    if missing:raise ValueError('Raw T13 package incomplete; run read-only inventory to see missing paths')
    if out.exists():raise ValueError('Use a fresh export folder; never overwrite earlier evidence')
    # Read and scan before publishing any file. Only known credential values
    # are used in-memory; neither config nor secret values enter the receipt.
    secrets=[]
    config=root/'config/nanobot.local.json'
    def collect(v):
        if isinstance(v,dict):
            for k,x in v.items():
                if isinstance(x,str) and len(x)>=16 and any(t in k.lower().replace('_','') for t in ['apikey','token','password','secret']):secrets.append(x.encode())
                else:collect(x)
        elif isinstance(v,list):
            for x in v:collect(x)
    if config.is_file():collect(json.loads(config.read_text(encoding='utf-8')))
    if any(s in (runs/name).read_bytes() for name in files for s in secrets):
        raise ValueError('Configured credential found in allowlisted evidence; export blocked')
    out.mkdir(parents=True)
    receipts=[]
    for name in files:
        src=runs/name;dst=out/'runs'/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
        receipts.append(dict(path=dst.relative_to(out).as_posix(),sha256=hashlib.sha256(dst.read_bytes()).hexdigest()))
    # Never relabel current revised data as an old frozen input.
    inputs=[]
    for user in ['dev_001','dev_002']:
        result_path=runs/'replay_curate_mem'/user/('r109' if user=='dev_001' else 'r108')/'result.json'
        result=json.loads(result_path.read_text(encoding='utf-8'))
        expected=result.get('input_sha256')
        candidate=root/'data/dev'/f'{user}.json'
        matched=bool(expected and candidate.is_file() and hashlib.sha256(candidate.read_bytes()).hexdigest()==expected)
        if matched:
            target=out/'frozen_inputs'/f'{user}.json';target.parent.mkdir(exist_ok=True);shutil.copy2(candidate,target)
            receipts.append(dict(path=target.relative_to(out).as_posix(),sha256=expected))
        inputs.append(dict(user=user,expected_sha256=expected,current_data_hash_matches=matched,
            action='matching_input_copied' if matched else 'Provide original user JSON matching run hash; do not substitute revised current data'))
    manifest=dict(status='raw_inventory_exported_provenance_and_semantics_not_yet_verified',api_calls=0,
        excluded=['config','API request logs','credentials','session databases'],files=receipts,input_checks=inputs)
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runs-root',type=Path,default=ROOT/'runs')
    p.add_argument('--out',type=Path,default=ROOT/'artifacts/t13_handoff');p.add_argument('--export',action='store_true')
    args=p.parse_args();files,missing=inventory(args.runs_root)
    if args.export:
        result=export(args.runs_root,args.out)
        print(json.dumps(dict(status=result['status'],file_count=len(result['files']),out=str(args.out))))
    else:print(json.dumps(dict(api_calls=0,present=len(files),missing=missing),indent=2))


if __name__=='__main__':main()
