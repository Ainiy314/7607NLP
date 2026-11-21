"""Prepare a bounded, explicitly authorized repair/verification continuation.

Same dev user, original data and frozen quality gates. Each candidate is frozen
before one full replay. No midrun edits, no hidden retries, no human signoff.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'artifacts/t15/continuation'
read=lambda p:json.loads(p.read_text(encoding='utf-8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def actual_prior():return read(ROOT/'artifacts/t15/r514/delivery.json')['authorized_package_total']


def observed_usage():
    from harness.memory_judge import evaluation_usage
    plan=read(OUT/'plan.json');prior=actual_prior()
    if prior!=plan['prior_usage']:raise ValueError('Preserved historical usage changed')
    calls=prior['responses'];cost=prior['estimated_usd'];receipts=[]
    for started in sorted(OUT.glob('r*/started.json')):
        replay=int(started.parent.name[1:]);ledger=ROOT/f'runs/revise_merge_atoms/dev_002/r{replay}/ledger.jsonl'
        rows=[json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()] if ledger.exists() else []
        usage=evaluation_usage(rows,read(ROOT/'config/prices.json'),'peak')
        calls+=usage['calls'];cost+=usage['uncached_estimate_usd'];receipts.append(dict(replay=replay,usage=usage))
    return dict(responses=calls,estimated_usd=cost,trial_receipts=receipts)


def remaining(usage,plan):
    calls=plan['total_max_responses']-usage['responses'];cost=plan['total_max_usd']-usage['estimated_usd']
    if calls<=0 or cost<=0:raise ValueError('Authorized aggregate envelope exhausted')
    return cost,calls


def fixed_inputs(plan):
    for p,h in plan['fixed_inputs'].items():
        if sha(ROOT/p)!=h:raise ValueError('Frozen data or prices changed')
    if sha(OUT/'plan.json')!=read(OUT/'budget_identity.json')['plan_sha256']:
        raise ValueError('Frozen continuation criteria/envelope changed')


def check_previous():
    for started in OUT.glob('r*/started.json'):
        if not (started.parent/'finished.json').exists():raise ValueError('A prior trial is unfinished; no overlapping new trial')
        delivery=started.parent/'delivery.json'
        if not delivery.exists():raise ValueError('Prior trial requires complete audit before continuing')
        result=read(delivery)
        if result.get('technical_pass') is True and result.get('candidate_quality_pass') is True:
            raise ValueError('Candidate already passed; stop paid work and complete human review')


def freeze(replay):
    from harness.atomic_memory import VERSION
    plan=read(OUT/'plan.json');fixed_inputs(plan);remaining(observed_usage(),plan);check_previous()
    directory=OUT/f'r{replay}'
    if directory.exists() or (ROOT/f'runs/revise_merge_atoms/dev_002/r{replay}').exists():raise ValueError('Fresh replay required')
    files=sorted(set(ROOT.glob('harness/*.py'))|set((ROOT/'nanobot/nanobot').rglob('*.py'))|
        set(ROOT.glob('tests/test_*atomic*.py'))|set(ROOT.glob('tests/test_*source*.py'))|set(ROOT.glob('tests/test_deadline*.py'))|
        {Path(__file__),ROOT/'tests/test_t15_continuation.py',ROOT/'data/dev/dev_002.json',ROOT/'config/prices.json'})
    secrets=[]
    def collect(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if isinstance(item,str) and any(t in key.lower().replace('_','') for t in ['apikey','secret','token','password']) and len(item)>=16 and not item.startswith('${'):
                    secrets.append(item.encode())
                else:collect(item)
        elif isinstance(value,list):
            for item in value:collect(item)
    collect(read(ROOT/'config/nanobot.local.json'))
    if any(secret in p.read_bytes() for p in files for secret in secrets):raise ValueError('Credential export blocked')
    directory.mkdir()
    write(directory/'freeze.json',dict(replay=replay,version=VERSION,plan_sha256=sha(OUT/'plan.json'),
          hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files}))
    with zipfile.ZipFile(directory/'frozen_sources.zip','x',zipfile.ZIP_DEFLATED) as archive:
        for p in files:archive.write(p,p.relative_to(ROOT).as_posix())


def prepare():
    if OUT.exists():raise ValueError('Never overwrite continuation package')
    OUT.mkdir(parents=True)
    old=read(ROOT/'artifacts/t15/v28_verification/plan.json')
    plan=dict(status='prepared_awaiting_continuation_authorization',initial_version='atomic-memory-v2.13',
        user='dev_002',system='revise_merge_atoms',workers=1,initial_replay=515,
        scope='Offline repair, separately frozen full development replays until technical+quality pass or aggregate ceiling. No automatic per-version scope expansion.',
        total_max_usd=5,total_max_responses=5000,prior_usage=actual_prior(),
        fixed_inputs={p:sha(ROOT/p) for p in ['data/dev/dev_002.json','config/prices.json']},
        quality_gates=old['quality_gates'],technical_gates=old['technical_gates'],
        initial_fix='Exact dated source-note rescue for omitted non-question facts; preserve qualifiers rather than invent precise dates or free-calendar status.',
        initial_full_scope=dict(sessions=17,user_sources=83,checkpoints=5,questions=28,snapshots=22),
        expected_first_full=dict(responses=[370,500],uncached_estimate_usd=[.5,.9],not_guaranteed=True),
        stop='Stop paid work at candidate technical+quality pass, totalUSD5/5000 responses, unrecoverable service/program error or user stop. Ordinary item failures continue to end of run.',
        iteration='After a failed complete audit, offline repair and a new frozen candidate may be run within the SAME envelope without another version-specific approval, only if user explicitly authorizes this continuation.',
        no_midrun_changes=True,no_data_or_gold_revision=True,no_official_test_set=True,no_other_users=True,
        no_human_signoff_substitution=True,human_full_run_reviews_remain=20,
        formal_acceptance='Technical pass does not waive20 human full-run reviews or final protocol coverage. No more paid iterations just because human signatures are missing.')
    write(OUT/'plan.json',plan);write(OUT/'budget_identity.json',dict(plan_sha256=sha(OUT/'plan.json')));freeze(515)
    print('Prepared only: USD5 total unchanged; proposed total response ceiling5000; no API calls')


def execute(replay):
    plan=read(OUT/'plan.json');fixed_inputs(plan)
    consent=OUT/'authorization.json'
    if not consent.exists() or read(consent).get('status')!='explicitly_authorized':raise ValueError('Continuation has not been authorized')
    if read(consent).get('total_max_usd')!=plan['total_max_usd'] or read(consent).get('total_max_responses')!=plan['total_max_responses']:
        raise ValueError('Authorization envelope mismatch')
    check_previous();directory=OUT/f'r{replay}';receipt=read(directory/'freeze.json')
    if receipt['plan_sha256']!=sha(OUT/'plan.json') or any(not (ROOT/p).is_file() or sha(ROOT/p)!=h for p,h in receipt['hashes'].items()):
        raise ValueError('Frozen candidate changed')
    if (directory/'started.json').exists():raise ValueError('Never rerun an existing replay')
    if read(ROOT/'config/nanobot.local.json').get('agents',{}).get('defaults',{}).get('model')!='deepseek-flash':raise ValueError('Model changed')
    cost,calls=remaining(observed_usage(),plan)
    target=ROOT/f'runs/revise_merge_atoms/dev_002/r{replay}'
    if target.exists():raise ValueError('Run already exists')
    command=[sys.executable,'-m','harness.run_user','--user','data/dev/dev_002.json','--system','revise_merge_atoms','--replay',str(replay),'--out',str(target),'--dream-every','1','--budget-usd',str(cost),'--max-calls',str(calls)]
    write(directory/'started.json',dict(command=command,remaining_usd=cost,remaining_responses=calls,freeze_sha256=sha(directory/'freeze.json')))
    result=subprocess.run(command,cwd=ROOT,check=False)
    changed=[p for p,h in receipt['hashes'].items() if sha(ROOT/p)!=h]
    write(directory/'finished.json',dict(returncode=result.returncode,frozen_hashes_unchanged=not changed,changed=changed,aggregate=observed_usage()))
    if changed:raise ValueError('Midrun code change detected; do not certify trial')
    raise SystemExit(result.returncode)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare',action='store_true');group.add_argument('--freeze',type=int);group.add_argument('--execute',type=int)
    args=parser.parse_args()
    if args.prepare:prepare()
    elif args.freeze is not None:freeze(args.freeze)
    else:execute(args.execute)
