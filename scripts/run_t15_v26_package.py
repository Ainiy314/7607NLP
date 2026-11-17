"""Frozen two-stage DEVELOPMENT package. Preparation never calls an API.

Execution requires a separately authorized package; regression additionally
requires the completed diagnostic's explicit offline audit pass.
"""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
CASE=ROOT/'runs/t15/atomic_v26_diagnostic_d7'
OUT=ROOT/'artifacts/t15/v26_execution_package'
REGRESSION=ROOT/'runs/revise_merge_atoms/dev_002/r512'


def read(path): return json.loads(path.read_text(encoding='utf-8'))
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    if OUT.exists() or CASE.exists():
        raise ValueError('Fresh package and diagnostic directories required')
    text=(ROOT/'runs/t15/atomic_v23_diagnostic_d4/run.py').read_text(encoding='utf-8')
    text=text.replace('max_responses=140','max_responses=200').replace("schema='atomic-memory-v2.3'","schema='atomic-memory-v2.6'")
    text=text.replace("review='none',repair='low'","review='none',repair='low',supplement='none',coverage_recheck='none'")
    text=text.replace('repair=8192)','repair=8192,supplement=4096,coverage_recheck=2048)')
    text=text.replace("'tests/test_atomic_coverage.py']","'tests/test_atomic_coverage.py','tests/test_atomic_supplement.py','tests/test_atomic_d5_failures.py','tests/test_atomic_d6_failures.py','scripts/run_t15_v26_package.py']")
    text=text.replace('expected_responses=[80,110],estimated_uncached_usd=[0.08,0.15]',
        'expected_responses=[85,120],estimated_uncached_usd=[0.08,0.20]')
    text=text.replace("basis='D2 76 responses USD0.0416355; interrupted D3 76 responses for16 completed turns USD0.0511779, scaled to20 with extra source-unit output and bounded repair; not a completion or invoice guarantee'",
        "basis='D4 85 responses USD0.061221; allow bounded supplement, coverage recheck and new atom reviews; historical configured prices, not an invoice or completion guarantee'")
    text=text.replace('Prepared v2.3','Prepared v2.6').replace('USD0.50/140','USD0.50/200')
    CASE.mkdir(parents=True)
    runner=CASE/'run.py'
    runner.write_text(text,encoding='utf-8')
    diagnostic=runpy.run_path(str(runner),run_name='prepare_only')['plan']()
    (CASE/'plan.json').write_text(json.dumps(diagnostic,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    files=sorted(set(ROOT.glob('harness/*.py')) | set((ROOT/'nanobot/nanobot').rglob('*.py')) |
        {ROOT/p for p in ['config/prices.json','data/dev/dev_002.json','tests/test_atomic_supplement.py',
                         'tests/test_atomic_coverage.py','tests/test_atomic_memory_v2.py','tests/test_t15_package_gate.py','tests/test_atomic_d5_failures.py','tests/test_atomic_d6_failures.py']} |
        {Path(__file__),runner,CASE/'plan.json',ROOT/'artifacts/t15/atomic_d5/live/usage.json',ROOT/'artifacts/t15/atomic_d6/live/usage.json'})
    plan=dict(status='frozen_awaiting_new_package_authorization',schema='atomic-memory-v2.6',
        purpose='Development diagnostic then one conditional full dev_002 regression; NOT formal T15 acceptance',
        total_stop_threshold_usd=5,max_total_responses=1400,workers=1,
        phases=[dict(id='diagnostic',budget_usd=0.5,max_responses=200,selected_original_messages=20,date_snapshots=4,
                     expected_responses=[85,120],estimated_uncached_usd=[0.08,0.20]),
                dict(id='regression',budget_usd=4.3,max_responses=1018,system='revise_merge_atoms',user='dev_002',
                     replay=512,sessions=17,checkpoints=5,probes=28,original_user_messages=83,
                     estimated_uncached_usd=[0.5,2.5],
                     basis='D4 20-turn USD0.061221 extrapolated to83 user messages; compact/probes, harder sources and bounded supplements add uncertainty. Conservative range, not guaranteed completion.')],
        carryover='NEW EXPLICIT REALLOCATION APPROVAL REQUIRED: reuse unspent scope from ended v2.4 package, never automatic. D5+D6 actual182 responses/USD0.1186245 plus new phase caps USD4.8/1218 sum to USD4.9186245/1400, within original USD5/1400 total.',
        prior_usage=dict(cases=['atomic_v24_diagnostic_d5','atomic_v25_diagnostic_d6'],responses=182,uncached_estimate_usd=0.1186245),
        gate='Only launch regression after D7 technical completion and explicit offline audit passes every frozen diagnostic target and useful-request coverage. If D7 fails, preserve result and stop paid package.',
        diagnostic_gates=diagnostic['gates'],
        regression_gates=dict(technical=['17 sessions,5 checkpoints,28 mapped answers,22 snapshots','Complete per-source inventory and reconciled ledger including retries/failures','No future evidence or gold labels in memory maintenance'],
            quality=['Audit every committed atom; zero confirmed unsupported or unaudited/uncertain commits',
                     'Required residence/diet/course/manager/tool/running updates are retained with correct scope and old-value replacement',
                     'Pauses, expiry, project identity and assistant versus user evidence are preserved',
                     'Useful selected-source requests covered; clear updates left pending fail targets',
                     'Disputed or redundant drafts do not block later clear updates; report pending by reason and session'],
            accuracy='Report all28 answers; no retrospective perfect-score threshold',
            authority='Assistant development audit only; not the original20 independent full-run human reviews'),
        stopping='Ordinary item, schema, truncation, pending and probe failures are recorded and execution continues. Stop only at phase caps, unrecoverable program/service error or user stop. No code/data/rule changes in a phase.',
        no_auto_rerun=True,no_other_users=True,no_formal_test_set=True,
        formal_blockers=['Original TASKS T15 requires human verification of20 full runs; completed0, local labels26 are not substitutes',
                         'Teammate T13 raw replay/extraction packages remain missing; documentation alone cannot establish raw provenance',
                         'Development method/ablation coverage and final protocol must be agreed and verified before formal T16'],
        hashes={p.relative_to(ROOT).as_posix():digest(p) for p in files})
    check_allocation(plan)
    secrets=[]
    def collect(value):
        if isinstance(value,dict):
            for key,item in value.items():
                if isinstance(item,str) and any(word in key.lower().replace('_','') for word in ['apikey','token','secret','password']) and len(item)>=16 and not item.startswith('${'):
                    secrets.append(item.encode('utf-8'))
                else: collect(item)
        elif isinstance(value,list):
            for item in value: collect(item)
    collect(read(ROOT/'config/nanobot.local.json'))
    if any(secret in path.read_bytes() for path in files for secret in secrets):
        raise ValueError('Configured credential found in source selection; export blocked')
    OUT.mkdir(parents=True)
    (OUT/'plan.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with zipfile.ZipFile(OUT/'frozen_sources.zip','x',zipfile.ZIP_DEFLATED) as z:
        for path in files: z.write(path,path.relative_to(ROOT).as_posix())
    print('Prepared reallocation proposal within prior USD5/1400 total; zero API calls')


def verify(plan):
    changed=[p for p,h in plan['hashes'].items() if not (ROOT/p).is_file() or digest(ROOT/p)!=h]
    if changed: raise ValueError('Frozen identity changed: '+', '.join(changed))
    check_allocation(plan)


def check_allocation(plan):
    receipts=[read(ROOT/('artifacts/t15/'+case+'/live/usage.json')) for case in ['atomic_d5','atomic_d6']]
    actual=dict(calls=sum(r['calls'] for r in receipts),uncached_estimate_usd=sum(r['uncached_estimate_usd'] for r in receipts))
    prior=plan['prior_usage']
    if actual['calls']!=prior['responses'] or abs(actual['uncached_estimate_usd']-prior['uncached_estimate_usd'])>1e-9:
        raise ValueError('Prior package usage does not match preserved D5+D6 receipts')
    if prior['responses']+sum(p['max_responses'] for p in plan['phases'])>plan['max_total_responses'] or prior['uncached_estimate_usd']+sum(p['budget_usd'] for p in plan['phases'])>plan['total_stop_threshold_usd']:
        raise ValueError('Proposed reallocation exceeds original total cap')


def regression_allowed():
    delivery=read(CASE/'delivery.json')
    audit=read(CASE/'semantic_audit.json')
    result=read(CASE/'live/result.json')
    journal=read(CASE/'live/workspace/memory/atomic_journal.json')
    committed={i for i,item in journal['items'].items() if item['status']=='committed'}
    audited=[a.get('item_id') for a in audit]
    if not (delivery.get('diagnostic_pass') is True and delivery.get('hashes_unchanged') is True
            and delivery.get('completed_sources')==20 and delivery.get('date_snapshots')==4
            and delivery.get('coverage_gaps')==[] and delivery.get('uncertain_commits')==0
            and delivery.get('confirmed_unsupported_commits')==0 and len(audit)>0
            and len(audited)==len(set(audited)) and set(audited)==committed
            and all(a.get('verdict')=='supported_at_commit' for a in audit)
            and all((CASE/('live/date_'+date+'.json')).is_file() for date in ['2026-11-24','2026-12-05','2026-12-10','2026-12-11'])
            and result.get('selected_sources')==20):
        raise ValueError('D7 has not passed the complete offline diagnostic audit; regression blocked')


def execute(stage):
    plan=read(OUT/'plan.json')
    verify(plan)
    if stage=='diagnostic':
        if (CASE/'live').exists(): raise ValueError('Diagnostic already started; no automatic resume')
        command=[sys.executable,str(CASE/'run.py'),'--execute']
    else:
        regression_allowed()
        if read(ROOT/'config/nanobot.local.json').get('agents',{}).get('defaults',{}).get('model')!='deepseek-flash':
            raise ValueError('Full regression requires frozen deepseek-flash model')
        if REGRESSION.exists(): raise ValueError('Regression already started; no automatic resume')
        command=[sys.executable,'-m','harness.run_user','--user','data/dev/dev_002.json',
                 '--system','revise_merge_atoms','--replay','512','--out',str(REGRESSION),
                 '--dream-every','1','--budget-usd','4.3','--max-calls','1018']
    record=ROOT/'runs/t15/v26_execution_package'/stage
    record.mkdir(parents=True,exist_ok=False)
    (record/'started.json').write_text(json.dumps(dict(stage=stage,package_plan_sha256=digest(OUT/'plan.json'),command=command),indent=2),encoding='utf-8')
    result=subprocess.run(command,cwd=ROOT,check=False)
    (record/'finished.json').write_text(json.dumps(dict(returncode=result.returncode)),encoding='utf-8')
    raise SystemExit(result.returncode)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare',action='store_true')
    parser.add_argument('--stage',choices=['diagnostic','regression'])
    args=parser.parse_args()
    if args.prepare and not args.stage: prepare()
    elif args.stage and not args.prepare: execute(args.stage)
    else: parser.error('Choose offline --prepare or an authorized --stage')
