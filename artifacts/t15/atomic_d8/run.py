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

IDS=['s03:2','s06:2','s08:0']


def plan():
    user=read_json(ROOT/'data/dev/dev_002.json')
    sources=bounded_sources(SimpleNamespace(user=user,session_index=17))
    assert all(sources[i]['role']=='user' for i in IDS)
    paths=[ROOT/p for p in ['harness/atomic_memory.py','harness/atomic_system.py','harness/systems.py',
        'harness/runtime.py','harness/budget.py','harness/atomic_coverage.py','harness/deadline_links.py','harness/incremental_memory.py','harness/memory_metrics.py','harness/memory_judge.py','data/dev/dev_002.json','config/prices.json','tests/test_atomic_memory_v2.py','tests/test_atomic_coverage.py','tests/test_atomic_supplement.py','tests/test_atomic_d5_failures.py','tests/test_atomic_d6_failures.py','tests/test_deadline_links.py','tests/test_deadline_link_pipeline.py','scripts/run_t15_v26_package.py']]
    paths.append(Path(__file__))
    return dict(status='prepared_not_authorized',system='revise_merge_atoms',sources=[sources[i] for i in IDS],
        source_ids=IDS,max_responses=30,budget_usd=0.10,reasoning=dict(deadline_link_review='none',extract='none',coverage='none',review='none',repair='low',supplement='none',coverage_recheck='none'),temperature=0,
        hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
        schema='atomic-memory-v2.7',model='deepseek-flash',workers=1,
        output_limits=dict(deadline_link_review=1024,extract=4096,coverage=2048,review=1024,repair=8192,supplement=4096,coverage_recheck=2048),
        budget_estimate=dict(expected_responses=[10,20],estimated_uncached_usd=[0.005,0.03],
            basis='D4 85 responses USD0.061221; allow bounded supplement, coverage recheck and new atom reviews; historical configured prices, not an invoice or completion guarantee'),
        fixed_scope='Only3 original user turns: dairy allergy, original deadline, explicit deadline correction. No probes, no full replay, no retrospective scoring.',
        gates=['Process all3 selected messages; original sources unchanged; no future citations.',
            'Allergy remains independently present; source6 project deadline initially22October.',
            'Source8 correction follows supported deadline-link review AND independent atom review.',
            'After source8 exactly one current deadline on the original project identity, now1November; no current holiday-project deadline invented.',
            'No unknown linkage, unsupported/uncertain committed atom or unreviewed atom may be called a pass; pending is reported separately.',
            'No new model calls after completion or failure; no automatic full regression.'],
        no_auto_rerun=True,formal_acceptance=False,prior_package_usage=dict(responses=634,uncached_estimate_usd=0.5708493),
        original_total_caps=dict(responses=1400,usd=5),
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
            selected_sources=len(trace),trace=trace,formal_acceptance=False,prior_package_usage=dict(responses=634,uncached_estimate_usd=0.5708493),
        original_total_caps=dict(responses=1400,usd=5),no_full_run=True,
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
        print('Prepared v2.7 minimal3-source deadline case; proposed USD0.10/30 responses. No API calls.')
