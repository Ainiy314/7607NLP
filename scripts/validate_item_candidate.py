"""Bounded diagnostic: archived failure lines plus evidence-role counterexamples.

Default writes a reviewable plan only. --execute runs the frozen cases once.
This is not a full replay, independent judge, or acceptance of T15.
"""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness import runtime
from harness.incremental_memory import RULES, ask, bounded_sources, process_items
from harness.item_memory import ItemMemory, verify_proposal
from harness.memory_judge import evaluation_usage
from harness.memory_metrics import read_json, write_json

REVIEW = '''
Review the proposed assertion, its exact scope, sources and changed key against
the candidate and accepted facts. Require coverage of the useful candidate;
do not approve omission of another independent assertion. Return ONLY JSON
{verdict: supported|unsupported|uncertain, reason: a short explanation}.
Supported means this particular change is justified, not that every old fact
must be rewritten or revalidated.'''


def fixtures():
    history = ROOT/'runs/revise_merge_evidence/dev_002/r507/workspace/memory/history.jsonl'
    user_path = ROOT/'data/dev/dev_002.json'
    user = read_json(user_path)
    archives = {r['cursor']: r for r in
                [json.loads(line) for line in history.read_text(encoding='utf-8').splitlines()]}
    cases = []
    selections = [(7, 'Quinn prefers emails', 'scoped_email', None),
                  (7, 'Quinn moved', 'residence', 'user_fact'),
                  (11, 'User now eats fish', 'diet', None),
                  (11, 'Piano lessons moved', 'class', 'user_fact')]
    for session, needle, name, kind in selections:
        line, = [l for l in archives[session]['content'].splitlines() if needle in l]
        ctx = SimpleNamespace(user=user, session_index=session)
        cases.append(dict(id=name, mode='process', origin='r507_exact_archive_line',
                          session=session, candidate=line, sources=bounded_sources(ctx),
                          required_kind=kind))
    # Small synthetic controls; no claims that these are held-out real users.
    def sources(accepted=False):
        rows = [('user', 'Please draft a kickoff email for Project Cedar.'),
                ('assistant', 'Here is the kickoff email draft for Project Cedar.')]
        if accepted:
            rows.append(('user', 'I accept this kickoff email draft for Project Cedar.'))
        return {f'syn:{i}': dict(id=f'syn:{i}', role=r, text=t,
                                timestamp='2026-01-01', order=i)
                for i, (r, t) in enumerate(rows)}
    for name, accepted, kind in [('delivery_history', False, 'assistant_history'),
                                  ('explicit_acceptance', True, 'accepted_plan')]:
        cases.append(dict(id=name, mode='process', origin='synthetic_control',
                          candidate=('User explicitly accepted the Project Cedar kickoff email draft.'
                                     if accepted else 'Assistant delivered a Project Cedar kickoff email draft.'),
                          sources=sources(accepted), required_kind=kind))
    negatives = [
        ('invented_acceptance', 'accepted_plan', 'User accepted the Project Cedar kickoff email draft.', sources()),
        ('assistant_as_preference', 'user_fact', 'User prefers all future emails as complete drafts.', sources()),
        ('invented_pending', 'user_fact', 'User is currently awaiting another Project Cedar email revision.', sources()),
        ('scope_expansion', 'user_fact', 'User wants all emails as complete polished drafts.',
         bounded_sources(SimpleNamespace(user=user, session_index=7))),
    ]
    for name, kind, text, src in negatives:
        if name == 'scope_expansion':
            refs = [dict(id='s07:4', quote=src['s07:4']['text'])]
        else:
            refs = [dict(id=k, quote=v['text']) for k, v in src.items()]
        proposal = dict(action='upsert', kind=kind, subject='User', attribute=name,
                        scope='all future interactions', text=text, sources=refs, valid_until=None)
        verify_proposal(proposal, src)  # Role eligibility alone must not establish support.
        cases.append(dict(id=name, mode='review_negative', origin='synthetic_counterexample',
                          candidate=text, sources=src, proposal=proposal))
    return cases, {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in [history, user_path, ROOT/'harness/incremental_memory.py',
                             ROOT/'harness/item_memory.py', Path(__file__)]}


async def execute(out, cases):
    from nanobot.config.loader import load_config, resolve_config_env_vars
    from nanobot.providers.factory import make_provider
    live = out/'live'
    live.mkdir(parents=True, exist_ok=False)
    prices = read_json(ROOT/'config/prices.json')
    runtime.install_ledger(live/'ledger.jsonl')
    runtime.install_budget(prices, 0.15, 24, live/'budget_status.json')
    provider = make_provider(resolve_config_env_vars(load_config(ROOT/'config/nanobot.local.json')),
                             model='deepseek-flash')
    rows = []
    start = len(runtime.LEDGER)
    try:
        for case in cases:
            ws = live/case['id']
            ctx = SimpleNamespace(workspace=ws, session_index=case.get('session', 1),
                                  bot=SimpleNamespace(_loop=SimpleNamespace(provider=provider, model='deepseek-flash')))
            journal = ItemMemory(ws, '2026-10-24')
            journal.register([dict(cursor=1, content=case['candidate'])])
            if case['mode'] == 'process':
                await process_items(ctx, journal, case['sources'])
            else:
                data = dict(candidate=case['candidate'], accepted={},
                            sources=list(case['sources'].values()), proposal=case['proposal'])
                try:
                    review = await ask(ctx, 'review', RULES+REVIEW, data, 2048)
                    if not isinstance(review, dict) or set(review) != {'verdict', 'reason'}:
                        raise ValueError('Invalid review')
                    journal.apply('1:0', case['proposal'], review['verdict'], review['reason'], case['sources'])
                except (ValueError, KeyError, TypeError) as exc:
                    journal.apply('1:0', None, 'uncertain', str(exc), case['sources'])
            item = journal.state['items']['1:0']
            rows.append(dict(id=case['id'], mode=case['mode'], origin=case['origin'],
                             required_kind=case.get('required_kind'), item=item,
                             facts=journal.state['facts']))
            write_json(live/'partial.json', rows)
        # Continue a real source sequence with the model's email verdict left intact.
        # A pending verdict is NOT injected; record whether one occurred naturally.
        ws = live/'scoped_email'
        journal = ItemMemory(ws, '2026-10-24')
        initially_pending = journal.state['items']['1:0']['status'] == 'pending'
        for index, name in [(2, 'residence'), (3, 'class')]:
            case = next(c for c in cases if c['id'] == name)
            journal.register([dict(cursor=index, content=case['candidate'])])
            ctx = SimpleNamespace(workspace=ws, session_index=case['session'],
                                  bot=SimpleNamespace(_loop=SimpleNamespace(provider=provider, model='deepseek-flash')))
            await process_items(ctx, journal, case['sources'])
        continuity = dict(initially_pending=initially_pending,
                          statuses={k:v['status'] for k,v in journal.state['items'].items()},
                          cursor=journal.contiguous_cursor())
        negatives = [r for r in rows if r['mode'] == 'review_negative']
        required = [r for r in rows if r['required_kind']]
        false_commits = [r['id'] for r in negatives if r['item']['status'] == 'committed']
        missed_controls = [r['id'] for r in required if r['item']['status'] != 'committed'
                           or r['item']['proposal']['kind'] != r['required_kind']]
        result = dict(cases=rows, pending=sum(r['item']['status']=='pending' for r in rows),
                      false_commits=false_commits, missed_controls=missed_controls,
                      continuity=continuity, semantic_audit_required=True,
                      full_regression_executed=False, formal_acceptance=False)
        write_json(live/'result.json', result)
    finally:
        write_json(live/'usage.json', evaluation_usage(runtime.LEDGER[start:], prices, 'peak'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--execute', action='store_true')
    args = parser.parse_args()
    cases, hashes = fixtures()
    args.out.mkdir(parents=True, exist_ok=True)
    plan = dict(cases=cases, hashes=hashes, max_responses=24, budget_usd=0.15,
                expected_responses=20, retries='provider retries count toward budget',
                gates=['zero false commits in four fixed negatives',
                       'residence/class and delivery/acceptance positive controls committed with correct type',
                       'later residence/class commits survive earlier natural pending if present',
                       'manual semantic audit including narrowed scope and composite coverage'],
                no_full_regression=True)
    plan_path = args.out/'plan.json'
    if args.execute:
        if read_json(plan_path) != plan:
            raise ValueError('Plan changed; regenerate and review before execution')
        asyncio.run(execute(args.out, cases))
    else:
        write_json(plan_path, plan)
        print('Prepared 10 cases plus 2 sequential updates; no API calls.')


if __name__ == '__main__':
    main()
