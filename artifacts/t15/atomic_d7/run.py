"""Fixed-source atomic-v2 diagnostic. Default prepares only; execute needs new approval."""
import asyncio
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from harness import runtime
from harness.atomic_memory import AtomicMemory
from harness.atomic_system import process_source
from harness.incremental_memory import bounded_sources
from harness.memory_judge import evaluation_usage
from harness.memory_metrics import read_json,write_json

IDS=['s01:0','s01:4','s02:0','s03:0','s03:2','s06:6','s07:2','s07:4','s09:0','s09:2',
     's11:2','s11:4','s12:2','s12:6','s13:2','s13:6','s14:2','s14:6','s17:0','s17:4']


def plan():
    user=read_json(ROOT/'data/dev/dev_002.json')
    sources=bounded_sources(SimpleNamespace(user=user,session_index=17))
    assert all(sources[i]['role']=='user' for i in IDS)
    paths=[ROOT/p for p in ['harness/atomic_memory.py','harness/atomic_system.py','harness/systems.py',
        'harness/runtime.py','harness/budget.py','harness/atomic_coverage.py','harness/incremental_memory.py','harness/memory_metrics.py','harness/memory_judge.py','data/dev/dev_002.json','config/prices.json','tests/test_atomic_memory_v2.py','tests/test_atomic_coverage.py','tests/test_atomic_supplement.py','tests/test_atomic_d5_failures.py','tests/test_atomic_d6_failures.py','scripts/run_t15_v26_package.py']]
    paths.append(Path(__file__))
    return dict(status='prepared_not_authorized',system='revise_merge_atoms',sources=[sources[i] for i in IDS],
        source_ids=IDS,max_responses=200,budget_usd=0.50,reasoning=dict(extract='none',coverage='none',review='none',repair='low',supplement='none',coverage_recheck='none'),temperature=0,
        hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        schema='atomic-memory-v2.6',model='deepseek-flash',workers=1,
        output_limits=dict(extract=4096,coverage=2048,review=1024,repair=8192,supplement=4096,coverage_recheck=2048),
        budget_estimate=dict(expected_responses=[85,120],estimated_uncached_usd=[0.08,0.20],
            basis='D4 85 responses USD0.061221; allow bounded supplement, coverage recheck and new atom reviews; historical configured prices, not an invoice or completion guarantee'),
        fixed_scope='20 preselected original user turns; no fresh compact, no probes, no full-run claim',
        gates=['Execution: process all20 selected sources and save all4 date snapshots; any interruption is incomplete, not a pass.',
            'Coverage: account for every useful selected-source constraint, especially irregular expenses in s13:6; missing useful requests fail diagnostic quality even when pending is safe.',
            'Type: first-week employment must not commit as role, and employer updates must not invent a new title.',
            'Pending: separately count invalid, semantic-uncertain, redundant, uncovered groups and unreviewed items; do not discard failures or block clear later updates.',
            'Inspect diet/allergy retention before and after fish update; no assistant advice as user fact.',
            'Inspect residence/employer/manager/tool changes and old-value removal separately.',
            'Verify Monday-Friday-Saturday piano changes, pause dominance and inclusive resume.',
            'Verify Friday running schedule, injury override and expiry without resurrecting Tue/Sat.',
            'Verify project-only email scope and scoped travel validity, no invented acceptance.',
            'Audit all committed atom content/scope against original messages; no confirmed unsupported commit and no unresolved semantic audit for a diagnostic pass.'],
        no_auto_rerun=True,formal_acceptance=False,
        stop='Only budget/response ceiling, unrecoverable program/service error or user stop; item failures continue.',
        post_trial='One offline audit/report; no automatic full regression or formal-test launch.')


async def execute(p):
    from nanobot.config.loader import load_config,resolve_config_env_vars
    from nanobot.providers.factory import make_provider
    live=HERE/'live'
    live.mkdir(exist_ok=False)
    prices=read_json(ROOT/'config/prices.json')
    runtime.install_ledger(live/'ledger.jsonl')
    runtime.install_budget(prices,p['budget_usd'],p['max_responses'],live/'budget_status.json')
    provider=make_provider(resolve_config_env_vars(load_config(ROOT/'config/nanobot.local.json')),model='deepseek-flash')
    user=read_json(ROOT/'data/dev/dev_002.json')
    ctx=SimpleNamespace(workspace=live/'workspace',user=user,
        bot=SimpleNamespace(_loop=SimpleNamespace(provider=provider,model='deepseek-flash')))
    trace=[]
    first=len(runtime.LEDGER)
    try:
        for sid in IDS:
            index=int(sid.split(':')[0][1:])
            ctx.session_index=index
            journal=AtomicMemory(ctx.workspace,user['sessions'][index-1]['date'])
            for source in bounded_sources(ctx).values():
                journal.register(source)
            await process_source(ctx,journal,sid)
            trace.append(dict(source_id=sid,group=journal.state['groups'][sid],facts=len(journal.state['facts'])))
            write_json(live/('after_'+sid.replace(':','_')+'.json'),dict(
                user=(ctx.workspace/'USER.md').read_text(encoding='utf-8'),
                memory=(ctx.workspace/'memory/MEMORY.md').read_text(encoding='utf-8')))
            write_json(live/'progress.json',trace)
        for now in ['2026-11-24','2026-12-05','2026-12-10','2026-12-11']:
            AtomicMemory(ctx.workspace,now)
            write_json(live/('date_'+now+'.json'),dict(user=(ctx.workspace/'USER.md').read_text(encoding='utf-8'),
                memory=(ctx.workspace/'memory/MEMORY.md').read_text(encoding='utf-8')))
        write_json(live/'result.json',dict(status='selected_source_processing_complete_audit_pending',
            selected_sources=len(trace),trace=trace,formal_acceptance=False,no_full_run=True,
            note='Unselected original user groups are registered evidence, not processed cases; exclude them from selected-source completion counts.'))
    except BaseException as exc:
        write_json(live/'incomplete.json',dict(error_type=type(exc).__name__,message=str(exc),processed=len(trace)))
        raise
    finally:
        write_json(live/'usage.json',evaluation_usage(runtime.LEDGER[first:],prices,'peak'))


if __name__=='__main__':
    p=plan()
    if '--execute' in sys.argv:
        if read_json(HERE/'plan.json')!=p:
            raise SystemExit('Prepared identity changed; do not execute')
        asyncio.run(execute(p))
    else:
        if (HERE/'plan.json').exists() and read_json(HERE/'plan.json')!=p:
            raise SystemExit('Frozen plan already exists with another identity; use a new batch directory')
        write_json(HERE/'plan.json',p)
        print('Prepared v2.6, 20 fixed source turns; proposed maximum USD0.50/200 responses. No API calls.')
