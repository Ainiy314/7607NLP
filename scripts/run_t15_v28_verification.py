"""Freeze one full development verification. Preparation performs no API calls.

Execution needs authorization for this concrete package, not an old trial's cap.
No dependence on teammate T13 packages; no formal test set or automatic rerun.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / 'artifacts/t15/v28_verification'
RUN = ROOT / 'runs/revise_merge_atoms/dev_002/r513'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def allocation(plan):
    prior = read(ROOT / 'artifacts/t15/atomic_d8/delivery.json')['original_package_total']
    if plan['prior_usage'] != prior:
        raise ValueError('Prior usage must match preserved D8 cumulative receipt')
    if prior['responses'] + plan['max_responses'] > 1400 or prior['estimated_usd'] + plan['budget_usd'] > 5:
        raise ValueError('Reallocation exceeds original envelope')


def prepare():
    if PACKAGE.exists() or RUN.exists():
        raise ValueError('Fresh package and run required')
    files = sorted(set(ROOT.glob('harness/*.py')) |
                   set((ROOT / 'nanobot/nanobot').rglob('*.py')) |
                   set(ROOT.glob('tests/test_*atomic*.py')) |
                   set(ROOT.glob('tests/test_deadline*.py')) |
                   {Path(__file__), ROOT / 'config/prices.json', ROOT / 'data/dev/dev_002.json',
                    ROOT / 'artifacts/t15/atomic_d8/delivery.json',
                    ROOT / 'scripts/audit_t15_atomic_run.py',
                    ROOT / 'tests/test_t15_v28_verification.py'})
    plan = dict(status='frozen_awaiting_version_reallocation_authorization',
        schema='atomic-memory-v2.8', purpose='One full T15 candidate development verification, not formal T15 signoff',
        system='revise_merge_atoms', user='dev_002', replay=513, workers=1,
        sessions=17, checkpoints=5, probes=28, user_messages=83, snapshots=22,
        budget_usd=3, max_responses=700,
        prior_usage=read(ROOT / 'artifacts/t15/atomic_d8/delivery.json')['original_package_total'],
        combined_max=dict(usd=3.5824773, responses=1349),
        expected=dict(responses=[350, 500], uncached_estimate_usd=[0.4, 0.9],
                      basis='r512:366 responses/USD0.4019997; allow new identity review, bounded repairs and changed extraction. Not a completion guarantee.'),
        model='deepseek-flash', reasoning='atomic stages none; structural repair low; other harness stages unchanged',
        output_limits=dict(extract=4096, review=1024, coverage=2048, repair=8192,
                           supplement=4096, coverage_recheck=2048, deadline_link_review=1024),
        technical_gates=['All17 sessions,5 checkpoints,28 answers,22 snapshots,83 user-source groups accounted for',
                         'Exact original input and frozen code hashes; full ledger reconciliation; no future/gold evidence'],
        quality_gates=['Audit every committed atom: zero confirmed unsupported and zero unaudited/uncertain commits',
                       'Residence, employer, manager, tool, diet, course and running updates retained; old-value replacement checked separately',
                       'Original-project deadline replaced without deleting independent allergy',
                       'Pause/expiry override base schedule correctly; due date does not imply project completion',
                       'Useful user requests represented; clear required updates not left pending; pending drafts do not block later updates'],
        scope_audit='Reference resolution may use cited prior context only to interpret the current request; do not extract independent prior statements as new current assertions.',
        accuracy='Report all28 official answers unchanged; no retrospective perfect-score gate. Known course-item ambiguity is reported separately, not rescored.',
        semantic_authority='Assistant development audit is not independent human full-run review',
        separate_formal_requirements=['20 complete-run human checks remain unsigned',
                                      'Final method/ablation coverage must be agreed; T13 package is not a blocker for this candidate verification'],
        stopping='Ordinary item/schema/coverage/probe failures are recorded and execution continues. Stop only at caps, unrecoverable program/service error or user stop.',
        no_other_users=True, no_formal_test_set=True, no_auto_rerun=True, no_midrun_changes=True,
        no_data_revision=True, no_retrospective_rescore=True,
        hashes={p.relative_to(ROOT).as_posix(): digest(p) for p in files})
    allocation(plan)
    # Export only source files; reject accidental configured credential leakage.
    secrets=[]
    def collect(value):
        if isinstance(value, dict):
            for key,item in value.items():
                if isinstance(item,str) and any(t in key.lower().replace('_','') for t in ['apikey','secret','token','password']) and len(item)>=16 and not item.startswith('${'):
                    secrets.append(item.encode())
                else:
                    collect(item)
        elif isinstance(value,list):
            for item in value:
                collect(item)
    collect(read(ROOT / 'config/nanobot.local.json'))
    if any(secret in p.read_bytes() for p in files for secret in secrets):
        raise ValueError('Credential found in selected source files')
    PACKAGE.mkdir(parents=True)
    write(PACKAGE / 'plan.json', plan)
    with zipfile.ZipFile(PACKAGE / 'frozen_sources.zip', 'x', zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, path.relative_to(ROOT).as_posix())
    print('Frozen one17-session regression; API calls0; proposed USD3/700 responses within original USD5/1400 envelope.')


def verify(plan):
    allocation(plan)
    changed=[p for p,h in plan['hashes'].items() if not (ROOT/p).is_file() or digest(ROOT/p)!=h]
    if changed:
        raise ValueError('Frozen identity changed: '+', '.join(changed))


def execute():
    plan=read(PACKAGE/'plan.json');verify(plan)
    if RUN.exists() or (PACKAGE/'started.json').exists():
        raise ValueError('Already started; no automatic rerun/resume')
    if read(ROOT/'config/nanobot.local.json').get('agents',{}).get('defaults',{}).get('model')!=plan['model']:
        raise ValueError('Configured model differs from frozen model')
    command=[sys.executable,'-m','harness.run_user','--user','data/dev/dev_002.json',
             '--system',plan['system'],'--replay',str(plan['replay']),'--out',str(RUN),
             '--dream-every','1','--budget-usd',str(plan['budget_usd']),'--max-calls',str(plan['max_responses'])]
    write(PACKAGE/'started.json',dict(plan_sha256=digest(PACKAGE/'plan.json'),command=command,
                                    authorization='User-approved v2.8 package reallocation required before executing this command'))
    result=subprocess.run(command,cwd=ROOT,check=False)
    write(PACKAGE/'finished.json',dict(returncode=result.returncode))
    raise SystemExit(result.returncode)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare',action='store_true')
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if args.prepare and not args.execute:
        prepare()
    elif args.execute and not args.prepare:
        execute()
    else:
        parser.error('Choose --prepare or separately authorized --execute')
