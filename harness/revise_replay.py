"""Isolated diagnostic Dream replay. Offline preview unless --call-api is explicit."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import shutil

from nanobot.agent.memory import MemoryStore
from harness import runtime
from harness.memory_metrics import read_json, write_json, digest
from harness.systems import RunContext, write_memory, snapshot_memory, run_dream
from harness.revise_merge import plan_batch, validate_edit, dream_tools


def prepare(packet_path, out):
    packet = read_json(packet_path)
    if not packet.get('evidence_only') or packet.get('complete_runtime_restore') is not False:
        raise ValueError('Expected an evidence-only diagnostic packet')
    for path, sha in packet['source_hashes'].items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != sha:
            raise ValueError('Source evidence changed')
    target = int(packet['session_id'][1:])
    history = packet['archived_history']
    if [h['cursor'] for h in history] != list(range(1, target+1)):
        raise ValueError('History must end exactly at the target')
    if packet['pending_history'] != [history[-1]]:
        raise ValueError('Expected exactly one pending archive entry')
    if set(packet['before_memory']) != {'USER.md', 'SOUL.md', 'memory/MEMORY.md'}:
        raise ValueError('Unexpected memory files')
    if out.exists():
        raise ValueError('Replay requires a fresh output directory')
    ws = out/'workspace'
    out.mkdir(parents=True)
    write_memory(ws, packet['before_memory'])
    store = MemoryStore(ws)
    mem = ws/'memory'
    (mem/'history.jsonl').write_text(''.join(json.dumps(h, ensure_ascii=False)+'\n' for h in history), encoding='utf-8')
    (mem/'.cursor').write_text(str(target), encoding='utf-8')
    store.set_last_dream_cursor(target-1)
    # Old plans and original dialogue deliberately never enter the runtime input.
    write_json(out/'identity.json', dict(packet_hash=digest(packet), target=target,
        mode='isolated-stage-diagnostic', full_runtime_restore=False,
        code_sha256=hashlib.sha256(Path('harness/revise_merge.py').read_bytes()).hexdigest()))
    return packet, ws


async def execute(ctx, out):
    before = snapshot_memory(ctx.workspace)
    planner, validator = plan_batch, validate_edit
    if getattr(ctx, 'options', {}).get('evidence_backed'):
        from harness.revise_evidence import ReviseMergeEvidence
        candidate = ReviseMergeEvidence()
        planner, validator = candidate.plan, candidate.validate
    try:
        with runtime.stage('dream', 'isolated_replay'):
            notes = await run_dream(ctx, planner=planner, validator=validator, tools_factory=dream_tools)
    except Exception:
        write_memory(ctx.workspace, before)
        write_json(out/'invalid.json', dict(status='exception_rolled_back', complete=False))
        raise
    write_json(out/'stage_result.json', dict(notes=notes, after_memory=snapshot_memory(ctx.workspace),
        cursor=ctx.bot._loop.context.memory.get_last_dream_cursor(), formal_acceptance=False,
        status='completed' if notes and notes[-1].startswith('completed') else 'rejected_or_incomplete'))


async def main_async(args):
    if args.call_api and (args.budget_usd is None or args.max_calls is None):
        raise ValueError('Live replay requires explicit cost and response thresholds')
    from harness.budget import UsageBudget
    UsageBudget({}, args.budget_usd, args.max_calls)
    packet, ws = prepare(args.packet, args.out)
    evidence_backed = getattr(args, 'evidence_backed', False)
    target = int(packet['session_id'][1:])
    if evidence_backed:
        sessions = packet['original_dialogue']
        if (len(sessions) != target or [s['session_id'] for s in sessions] !=
                [f's{i:02}' for i in range(1, target+1)] or sessions[-1]['date'] != packet['now']):
            raise ValueError('Evidence dialogue must end exactly at the replay target')
        identity = read_json(args.out/'identity.json')
        identity.update(evidence_policy='revise-user-evidence-v1',
            evidence_code_sha256=hashlib.sha256(Path('harness/revise_evidence.py').read_bytes()).hexdigest())
        write_json(args.out/'identity.json', identity)
    write_json(args.out/'plan.json', dict(call_api=args.call_api, session_id=packet['session_id'],
        budget_usd=args.budget_usd, max_calls=args.max_calls, evidence_backed=evidence_backed,
        input_scope='archive and pre-session memory; opt-in user-only evidence through target'))
    if not args.call_api:
        return
    from nanobot import Nanobot
    from harness.memory_judge import evaluation_usage
    prices = read_json(args.prices)
    cfg = args.out/'config.json'
    shutil.copy(args.config, cfg)
    runtime.install_clock()
    runtime.set_clock(packet['now'], '23:00')
    runtime.install_ledger(args.out/'ledger.jsonl')
    runtime.install_budget(prices, args.budget_usd, args.max_calls, args.out/'budget_status.json')
    bot = Nanobot.from_config(cfg, workspace=ws)
    bot.runtime.add_context_provider(runtime.clock_context_provider)
    ctx = RunContext(bot=bot, workspace=ws,
        user={'user_id':'isolated_diagnostic', 'sessions':packet['original_dialogue'] if evidence_backed else []},
        session_index=target, options={'evidence_backed':evidence_backed})
    start = len(runtime.LEDGER)
    try:
        await execute(ctx, args.out)
    finally:
        write_json(args.out/'usage.json', evaluation_usage(runtime.LEDGER[start:], prices, 'peak'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--call-api', action='store_true')
    parser.add_argument('--evidence-backed', action='store_true')
    parser.add_argument('--budget-usd', type=float)
    parser.add_argument('--max-calls', type=int)
    parser.add_argument('--config', type=Path, default=Path('config/nanobot.local.json'))
    parser.add_argument('--prices', type=Path, default=Path('config/prices.json'))
    asyncio.run(main_async(parser.parse_args()))


if __name__ == '__main__':
    main()
