"""One separately authorized question-version check, never a rescore/full replay."""
import argparse,asyncio,json,hashlib,random,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from harness.memory_metrics import read_json,write_json,digest
from harness.run_user import build_probe,parse_choice
from harness.systems import System,RunContext,write_memory,snapshot_memory
from harness import runtime
from harness.memory_judge import evaluation_usage
from scripts import run_t15_human_followup as followup
from scripts import run_t15_continuation as engine
OUT=ROOT/'artifacts/t15/human_followup/pause_probe'
SOURCE=ROOT/'artifacts/t15/r524/memory_c3.json'
DATA=ROOT/'artifacts/t15/human_followup/question_candidate/dev_002_pause_status_candidate.json'

def prepare():
    OUT.mkdir(exist_ok=False)
    write_json(OUT/'plan.json',dict(status='prepared_awaiting_question_scope_and_development_signoff',
        max_usd=.01,max_responses=1,combined_ceiling_usd=6,combined_ceiling_responses=5000,
        hashes={p.relative_to(ROOT).as_posix():engine.sha(p) for p in [Path(__file__),SOURCE,DATA,ROOT/'config/prices.json']},
        frozen_runtime_receipt='artifacts/t15/human_followup/r524/freeze.json',
        memory_source='r524 c3 checkpoint, not final memory; no future user evidence',
        question='As of2026-11-09, current piano status; four options including paused through December10',
        scope='One fresh memory-only answer. New question version; original data, original28/28 and human verdicts unchanged. No full replay or automatic retries.',
        not_a_full_new_dataset_regression=True))
    print('Prepared only; no API')

async def execute():
    from nanobot import Nanobot
    plan=read_json(OUT/'plan.json')
    if not (OUT/'authorization.json').exists():raise ValueError('Question-version change not yet authorized')
    assert all(engine.sha(ROOT/p)==h for p,h in plan['hashes'].items())
    runtime_receipt=read_json(ROOT/plan['frozen_runtime_receipt'])
    assert all(engine.sha(ROOT/p)==h for p,h in runtime_receipt['hashes'].items())
    followup.setup();baseline=engine.observed_usage()
    if baseline['estimated_usd']>=6 or baseline['responses']>=5000:raise ValueError('Combined envelope exhausted')
    memory=read_json(SOURCE);u=read_json(DATA);cp=next(c for c in u['checkpoints'] if c['checkpoint_id']=='c3');probe=next(p for p in cp['probes'] if p['probe_id']=='c3_p01')
    work=ROOT/'runs/t15/pause_question_final';work.mkdir(parents=True,exist_ok=False)
    write_json(OUT/'started.json',dict(baseline=baseline,memory_sha256=engine.sha(SOURCE),probe=probe))
    prompt,shown=build_probe(probe,random.Random('dev002_pause_final_v1'))
    cfg=work/'config.json';shutil.copy2(ROOT/'config/nanobot.local.json',cfg)
    assert read_json(cfg)['agents']['defaults']['model']=='deepseek-flash'
    ws=work/'workspace';write_memory(ws,memory)
    prices=read_json(ROOT/'config/prices.json');runtime.install_clock();runtime.set_clock(cp['now'],'12:00')
    runtime.install_ledger(work/'ledger.jsonl');runtime.install_budget(prices,min(.01,6-baseline['estimated_usd']),1,work/'budget_status.json')
    bot=Nanobot.from_config(cfg,workspace=ws);bot.runtime.add_context_provider(runtime.clock_context_provider)
    assert snapshot_memory(ws)==memory
    ctx=RunContext(bot=bot,workspace=ws,user={'user_id':'isolated_pause_probe'})
    try:
        with runtime.stage('probe','c3_p01_current_status_candidate'):
            raw=await System().answer(ctx,prompt,'cli:isolated_pause_probe')
        picked=parse_choice(raw,shown)
        write_json(OUT/'result.json',dict(status='single_question_diagnostic',raw=raw,picked=picked,shown=shown,
            correct=picked==probe['answer'],memory_unchanged=snapshot_memory(ws)==memory,
            old_scores_changed=False,full_new_dataset_regression=False))
    finally:
        usage=evaluation_usage(runtime.LEDGER,prices,'peak');write_json(OUT/'usage.json',usage)
        write_json(OUT/'aggregate.json',dict(responses=baseline['responses']+usage['calls'],estimated_usd=baseline['estimated_usd']+usage['uncached_estimate_usd']))
        if (work/'ledger.jsonl').exists():shutil.copy2(work/'ledger.jsonl',OUT/'ledger.jsonl')
    print(json.dumps(read_json(OUT/'result.json')))

if __name__=='__main__':
    parser=argparse.ArgumentParser();g=parser.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    if args.prepare:prepare()
    else:asyncio.run(execute())
