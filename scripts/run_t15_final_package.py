"""Bounded T15 completion package: at most two diagnostics and one full replay.

Prepare is offline. Each paid phase requires the user's package authorization.
No code/data/criteria mutation inside a phase. A second diagnostic may use one
offline correction, frozen independently, only within the authorized package.
"""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'artifacts/t15/final_verification_package'
WORK=ROOT/'runs/t15/final_verification_package'
FULL=ROOT/'runs/revise_merge_atoms/dev_002/r514'
IDS=['s01:4','s03:0','s03:2','s05:0','s05:2','s06:0','s06:2','s06:6','s07:2',
     's08:0','s09:0','s10:2','s11:4','s14:6','s15:2','s15:4','s16:0']
CAPS={'diagnostic1':(.2,110),'diagnostic2':(.2,110),'full':(3.5,560)}


def read(p):return json.loads(p.read_text(encoding='utf-8'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def prior_usage():
    return read(ROOT/'artifacts/t15/r513/delivery.json')['original_package_total']


def check_envelope(plan):
    if plan['prior_usage']!=prior_usage():raise ValueError('Historical usage receipt changed')
    if plan['prior_usage']['responses']+sum(p['max_responses'] for p in plan['phases'])>plan['total_max_responses']:
        raise ValueError('Response allocation exceeds envelope')
    if plan['prior_usage']['estimated_usd']+sum(p['budget_usd'] for p in plan['phases'])>plan['total_max_usd']:
        raise ValueError('Cost allocation exceeds envelope')


def freeze(phase):
    from harness.atomic_memory import VERSION
    directory=OUT/phase
    if directory.exists():raise ValueError('Never overwrite a frozen phase')
    files=sorted(set(ROOT.glob('harness/*.py'))|set((ROOT/'nanobot/nanobot').rglob('*.py'))|
                 set(ROOT.glob('tests/test_*atomic*.py'))|set(ROOT.glob('tests/test_*source_proposals*.py'))|
                 set(ROOT.glob('tests/test_deadline*.py'))|
                 {Path(__file__),ROOT/'tests/test_t15_final_package.py',ROOT/'data/dev/dev_002.json',ROOT/'config/prices.json'})
    secrets=[]
    def collect(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if isinstance(item,str) and any(s in key.lower().replace('_','') for s in ['apikey','secret','token','password']) and len(item)>=16 and not item.startswith('${'):
                    secrets.append(item.encode())
                else:collect(item)
        elif isinstance(value,list):
            for item in value:collect(item)
    collect(read(ROOT/'config/nanobot.local.json'))
    if any(secret in p.read_bytes() for p in files for secret in secrets):raise ValueError('Credential export blocked')
    directory.mkdir(parents=True)
    receipt=dict(phase=phase,version=VERSION,budget_usd=CAPS[phase][0],max_responses=CAPS[phase][1],
                 package_plan_sha256=sha(OUT/'plan.json'),
                 hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files})
    write(directory/'freeze.json',receipt)
    with zipfile.ZipFile(directory/'frozen_sources.zip','x',zipfile.ZIP_DEFLATED) as archive:
        for p in files:archive.write(p,p.relative_to(ROOT).as_posix())


def verify(phase):
    plan=read(OUT/'plan.json');check_envelope(plan)
    receipt=read(OUT/phase/'freeze.json')
    if receipt['package_plan_sha256']!=sha(OUT/'plan.json'):
        raise ValueError('Frozen package criteria changed')
    changed=[p for p,h in receipt['hashes'].items() if not (ROOT/p).is_file() or sha(ROOT/p)!=h]
    if changed:raise ValueError('Frozen phase changed: '+','.join(changed))
    return receipt


def prepare():
    if OUT.exists() or WORK.exists() or FULL.exists():raise ValueError('Fresh package required')
    OUT.mkdir(parents=True)
    plan=dict(status='prepared_awaiting_package_authorization',initial_version='atomic-memory-v2.10',
        scope='Only dev_002 development evidence; at most two17-source diagnostics and one17-session full replay',
        original_message_ids=IDS,workers=1,model='deepseek-flash',
        prior_usage=prior_usage(),total_max_usd=5,total_max_responses=1800,
        phases=[dict(id=k,budget_usd=v[0],max_responses=v[1]) for k,v in CAPS.items()],
        combined_allocated_max=dict(usd=4.884642,responses=1786),
        estimated_new_actual=dict(usd=[.5,1.2],responses=[450,650],not_a_completion_guarantee=True),
        diagnostic_gates=['Process all17 selected original messages; preserve all raw drafts, usage and final inventory',
                          'All commits original-source supported with correct subject, scope, state field and citations; no confirmed incorrect or uncertain commit',
                          'Old project date22October corrected to1November on same identity; independent allergy and diet preserved',
                          'Monday to Friday to Saturday course changes each update canonical schedule; pause throughDec10 and restoreDec11',
                          'Planned move never replaces TaiPo current residence',
                          'Quoted meeting notes and useful task requests accounted for; no required clear update missing or pending',
                          'Permission not upgraded to requirement; prior allergy and project reference evidence retained'],
        full_gates=read(ROOT/'artifacts/t15/v28_verification/plan.json')['quality_gates'],
        full_scope=dict(sessions=17,checkpoints=5,questions=28,user_messages=83,snapshots=22,replay=514),
        phase_policy='First diagnostic frozen now. On quality failure, at most one offline correction and separately frozen second diagnostic are allowed. Full replay only after complete original-source audit passes. Freeze full identity before starting. No further retry or full rerun.',
        stopping='Ordinary item failures recorded and continue. Stop active phase at its cap, unrecoverable program/service error or user stop. No phase code/data/criteria changes.',
        original_data_sha256=sha(ROOT/'data/dev/dev_002.json'),criteria_no_midpackage_change=True,
        no_gold_or_answer_options_in_maintenance=True,no_formal_test_set=True,no_other_users=True,
        no_score_revision=True,no_human_signoff_substitution=True,
        remaining_formal_requirements='20 full-run human checks and final method coverage remain separate; T13 not prerequisite for candidate verification')
    check_envelope(plan);write(OUT/'plan.json',plan);freeze('diagnostic1')
    print('Offline package frozen: original totalUSD5 unchanged; proposed response ceiling1800; no API calls')


def diagnostic_passed(phase):
    path=WORK/phase/'audit.json'
    if not path.is_file():return False
    audit=read(path)
    live=WORK/phase/'live'
    if not (live/'result.json').is_file():return False
    result=read(live/'result.json')
    if result.get('selected_sources')!=len(IDS) or result.get('source_ids')!=IDS:return False
    if audit.get('journal_sha256')!=sha(live/'workspace/memory/atomic_journal.json') or audit.get('phase_freeze_sha256')!=sha(OUT/phase/'freeze.json'):
        return False
    if not (audit.get('pass') is True and audit.get('completed_sources')==len(IDS) and
            audit.get('incorrect_commits')==0 and audit.get('uncertain_commits')==0 and
            audit.get('missing_required_targets')==[] and audit.get('all_commits_audited') is True):
        return False
    journal=read(WORK/phase/'live/workspace/memory/atomic_journal.json')
    committed={i for i,v in journal['items'].items() if v['status']=='committed'}
    rows=audit.get('item_audit',[])
    return len(rows)==len(committed) and {r.get('item_id') for r in rows}==committed and all(r.get('verdict')=='supported_at_commit' for r in rows)


async def run_diagnostic(phase,receipt):
    from harness import runtime
    from harness.atomic_memory import AtomicMemory
    from harness.atomic_system import process_source
    from harness.incremental_memory import bounded_sources
    from harness.memory_judge import evaluation_usage
    from nanobot.config.loader import load_config,resolve_config_env_vars
    from nanobot.providers.factory import make_provider
    live=WORK/phase/'live';live.mkdir(parents=True,exist_ok=False)
    prices=read(ROOT/'config/prices.json');runtime.install_ledger(live/'ledger.jsonl')
    runtime.install_budget(prices,receipt['budget_usd'],receipt['max_responses'],live/'budget_status.json')
    provider=make_provider(resolve_config_env_vars(load_config(ROOT/'config/nanobot.local.json')),model='deepseek-flash')
    user=read(ROOT/'data/dev/dev_002.json')
    ctx=SimpleNamespace(workspace=live/'workspace',user=user,bot=SimpleNamespace(_loop=SimpleNamespace(provider=provider,model='deepseek-flash')))
    trace=[]
    try:
        for sid in IDS:
            ctx.session_index=int(sid.split(':')[0][1:])
            journal=AtomicMemory(ctx.workspace,user['sessions'][ctx.session_index-1]['date'])
            for source in bounded_sources(ctx).values():journal.register(source)
            await process_source(ctx,journal,sid)
            trace.append(dict(source_id=sid,group=journal.state['groups'][sid]))
            write(live/('after_'+sid.replace(':','_')+'.json'),dict(user=(ctx.workspace/'USER.md').read_text(encoding='utf-8'),memory=(ctx.workspace/'memory/MEMORY.md').read_text(encoding='utf-8')))
            write(live/'progress.json',trace)
        for date in ['2026-12-10','2026-12-11']:
            AtomicMemory(ctx.workspace,date)
            write(live/('date_'+date+'.json'),dict(user=(ctx.workspace/'USER.md').read_text(encoding='utf-8'),memory=(ctx.workspace/'memory/MEMORY.md').read_text(encoding='utf-8')))
        write(live/'result.json',dict(status='completed_audit_pending',selected_sources=len(trace),source_ids=IDS,formal_acceptance=False))
    except BaseException as exc:
        write(live/'incomplete.json',dict(type=type(exc).__name__,message=str(exc),completed=len(trace)));raise
    finally:write(live/'usage.json',evaluation_usage(runtime.LEDGER,prices,'peak'))


def execute(phase):
    receipt=verify(phase)
    if (WORK/phase).exists():raise ValueError('Phase already started; no implicit rerun')
    if phase=='diagnostic2' and (not (WORK/'diagnostic1/live/result.json').exists() or diagnostic_passed('diagnostic1')):
        raise ValueError('Second diagnostic only follows completed failed first diagnostic')
    if phase=='full' and not any(diagnostic_passed(p) and read(OUT/p/'freeze.json')['hashes']==receipt['hashes'] for p in ['diagnostic1','diagnostic2']):
        raise ValueError('Full replay requires complete audited diagnostic pass')
    if read(ROOT/'config/nanobot.local.json').get('agents',{}).get('defaults',{}).get('model')!='deepseek-flash':
        raise ValueError('Configured model differs from frozen model')
    (WORK/phase).mkdir(parents=True)
    write(WORK/phase/'started.json',dict(phase=phase,freeze_sha256=sha(OUT/phase/'freeze.json')))
    if phase.startswith('diagnostic'):
        asyncio.run(run_diagnostic(phase,receipt));verify(phase)
        write(WORK/phase/'finished.json',dict(returncode=0,frozen_hashes_unchanged=True))
    else:
        if FULL.exists():raise ValueError('Full replay already exists')
        command=[sys.executable,'-m','harness.run_user','--user','data/dev/dev_002.json','--system','revise_merge_atoms','--replay','514','--out',str(FULL),'--dream-every','1','--budget-usd',str(receipt['budget_usd']),'--max-calls',str(receipt['max_responses'])]
        result=subprocess.run(command,cwd=ROOT,check=False)
        verify(phase);write(WORK/phase/'finished.json',dict(returncode=result.returncode,frozen_hashes_unchanged=True))
        raise SystemExit(result.returncode)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--prepare',action='store_true')
    group.add_argument('--freeze',choices=['diagnostic2','full'])
    group.add_argument('--execute',choices=list(CAPS))
    args=parser.parse_args()
    if args.prepare:prepare()
    elif args.freeze:freeze(args.freeze)
    else:execute(args.execute)
