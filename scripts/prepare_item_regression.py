"""Prepare/verify an offline-only frozen candidate regression; never calls an API."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import math
from pathlib import Path
import platform
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.incremental_memory import bounded_sources
from harness.memory_metrics import read_json, write_json
from harness.textutil import count_tokens

OUT = ROOT/'runs/t15/handoff_next/item_regression_r509'
DEST = ROOT/'runs/revise_merge_items/dev_002/r509'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def environment():
    return dict(python=platform.python_version(), executable=str(Path(sys.executable).resolve()),
                packages=sorted([d.metadata['Name'], d.version] for d in metadata.distributions()))


def inventory():
    paths = set((ROOT/'harness').rglob('*.py'))
    paths.update((ROOT/'nanobot/nanobot').rglob('*.py'))
    paths.update((ROOT/'nanobot/nanobot').rglob('*.md'))
    paths.update((ROOT/'tests').glob('test_item_memory.py'))
    paths.update(ROOT/p for p in ['scripts/prepare_item_regression.py',
        'data/dev/dev_002.json', 'data/dev/scripts/dev_002.script.json',
        'data/dev/revisions/20261115_email_scope.json', 'config/prices.json',
        'config/nanobot.local.json', 'pyproject.toml', 'nanobot/pyproject.toml'])
    return {str(p.relative_to(ROOT)).replace('\\', '/'): sha(p) for p in sorted(paths) if p.is_file()}


def estimate(user):
    history = ROOT/'runs/revise_merge_evidence/dev_002/r507/workspace/memory/history.jsonl'
    archives = [json.loads(l) for l in history.read_text(encoding='utf-8').splitlines()]
    counts = {r['cursor']: sum(bool(l.strip()) and not l.lstrip().startswith('#')
                             for l in r['content'].splitlines()) for r in archives}
    usage_paths = [ROOT/'runs/t15/handoff_next'/p/'live/usage.json'
                   for p in ['item_candidate_bounded', 'item_course_contract']]
    usage = [read_json(p) for p in usage_paths]
    observed_output = sum(u['output'] for u in usage)/sum(u['calls'] for u in usage)
    prices = read_json(ROOT/'config/prices.json')['models']['deepseek-flash']['peak']
    scenarios = []
    for name, multiplier, record_tokens, output_multiplier, retry_factor in [
        ('reference', 1.0, 180, 1.0, 1.0),
        ('larger_archives', 1.5, 240, 1.3, 1.15),
        ('stress', 2.0, 300, 1.5, 1.3),
    ]:
        items = previous = inputs = 0
        detail = []
        for i in range(1, 18):
            n = math.ceil(counts[i]*multiplier)
            source_tokens = count_tokens(json.dumps(list(bounded_sources(
                SimpleNamespace(user=user, session_index=i)).values()), ensure_ascii=False))
            # All earlier items assumed committed; JSON audit metadata included.
            # Input tokenizer is a proxy; add 30% for tokenizer/serialization variance.
            average_accepted_tokens = (previous+n/2)*record_tokens
            tokens = 2*n*(source_tokens+average_accepted_tokens+1100)*1.30
            inputs += tokens
            detail.append(dict(session=i, historical_lines=counts[i], scenario_items=n,
                               source_tokens_proxy=source_tokens, item_input_tokens_proxy=round(tokens)))
            items += n
            previous += n
        # Include compact and probe input/output instead of treating them as free.
        other_input = 17*7000+28*(previous*record_tokens+1800)
        other_output = 17*2000+28*128
        responses = math.ceil((2*items+17+28)*retry_factor)
        total_input = (inputs+other_input)*retry_factor
        total_output = ((2*items)*observed_output*output_multiplier+other_output)*retry_factor
        cost = (total_input*prices['input_cache_miss']+total_output*prices['output'])/1e6
        scenarios.append(dict(name=name, items=items, responses=responses,
            input_tokens=round(total_input), output_tokens=round(total_output),
            uncached_peak_estimate_usd=round(cost, 6), per_session=detail))
    return dict(historical_archive_path=str(history.relative_to(ROOT)),
        historical_archive_sha256=sha(history), historical_lines=sum(counts.values()),
        observed_output_tokens_per_response=observed_output,
        observed_usage_sha256={str(p.relative_to(ROOT)):sha(p) for p in usage_paths},
        assumptions=['Fresh compact output may differ; old archives are sizing proxies, not replay inputs.',
          'Every item assumed to need proposal and review; rejected proposals may use one call.',
          'All prior items assumed committed; pending items are not automatically retried.',
          'Accepted record JSON grows with history; no constant per-call cost assumption.',
          '30% input-token margin and scenario retry factors; not calibrated completion probabilities.',
          'Historical configured peak prices, no cache discounts; not current invoice pricing.',
          'No paid semantic judge or human review fees included; offline audit is separate.',
          'No guaranteed completion time; provider reasoning/output and history growth vary.'],
        scenarios=scenarios, proposed_stop_usd=25.0, proposed_max_responses=1200,
        proposed_limits_are_authorized=False,
        ceiling_note='High stop thresholds, not a cost quote or completion guarantee; one in-flight response may cross cost threshold.')


def acceptance(user):
    return dict(status='frozen_development_trial_criteria_not_formal_protocol',
        scope=dict(system='revise_merge_items', user='dev_002', replay=509, workers=1,
                   sessions=17, checkpoints=5, distinct_probes=28, dream_every=1),
        technical_gate=[
            'Offline manifest verification immediately before launch; fresh output, no overwrite/resume.',
            '17 sessions, 5 checkpoints, 28 mapped answers and all 22 memory snapshots saved.',
            'Ledger includes retries/failures; budget and reported phase totals reconcile.',
            'Journal inventory covers all actual nonheading archive lines; each has status and audit event.',
            'Sources stop at session cutoff; assistant evidence stays labelled; no gold/future sources.',
            'No prompt/data/rule changes or automatic reruns during trial.'],
        semantic_gate=[
            'Audit every committed assertion against original citations, subject, role and scope; report uncertainty separately.',
            'Zero confirmed unsupported committed assertions; any unaudited/uncertain commit prevents semantic pass.',
            's07 Tai Po residence present; email requirement remains project-scoped or pending, never a global preference.',
            's11 fish/no other meat and Saturday-afternoon piano update present with user citations.',
            's14 piano pause through December 10 takes precedence over active Saturday schedule at later checkpoints.',
            'Later explicit updates commit despite earlier pending; if no natural pending occurs mark continuity untested.',
            'Current residence, diet, class, manager, work tool and running schedule supersede their old values; report aliases and parallel stale keys.',
            'Deadline changes stay with the correct project; new-project identity ambiguity is pending, not guessed.',
            'Expired temporary travel is not rendered current; no inferred return destination.',
            'Assistant delivery is not user acceptance, personal preference or current pending task.',
            'Historical complaint is not transferred or marked withdrawn from silence.'],
        pending_reporting=dict(total=True, by_session=True, by_reason=True,
            reasons=['scope ambiguity', 'identity ambiguity', 'unsupported inference',
                     'composite assertion', 'schema/format', 'truncation', 'other'],
            policy='Pending is retained and counted, not an automatic semantic error. Required clear updates left pending fail target gate; no arbitrary maximum total pending.'),
        replacement_reporting=['Reconstruct committed key versions from journal events.',
            'Distinguish exact-key replacement, old-key alias coexistence, expiry-only hiding and pending/no update.',
            'Check original old and new user messages manually; key equality alone is not evidence of correct replacement.'],
        accuracy_policy='Report all 28 answers and error roles. No perfect-score gate and no retrospective threshold selection; semantic gates are independent.',
        stopping_policy=dict(continue_on=['unsupported/uncertain item', 'schema rejection',
            'truncated item output', 'incorrect/unparsed probe answer', 'pending cursor'],
            stop=['high cost/response threshold', 'unrecoverable program/service error', 'user stop'],
            no_automatic_pending_retry=True, no_global_rollback=True),
        outcomes=dict(incomplete='Technical gate missing; preserve partial output and all charges.',
            completed_with_target_failures='Technical complete, at least one semantic/required-target failure or unresolved audit.',
            limited_development_pass='All technical and semantic gates verified; not formal T15 acceptance.'),
        required_reporting=['Total/new pending, schema failures, confirmed false commits and uncertain commits separately.',
            'All sessions with blocked clear updates, continuity results, old fact replacements and stale aliases.',
            'Accuracy, memory growth, compact/propose/review/probe calls and costs; no success-only excerpts.',
            'Reviewer identity, audit coverage, all remaining uncertainty and run completion status.'],
        formal_acceptance=False, auto_launch=False, auto_rerun=False,
        limits=['One development user; no unseen-user or method-superiority claim.',
                'No automatic paid memory judge; semantic audit after completion.',
                'Does not close CurateMem, ablation or full-run human-review requirements.'])


def verify():
    manifest = read_json(OUT/'candidate_manifest.json')
    if inventory() != manifest['files'] or environment() != manifest['environment']:
        raise SystemExit('Frozen code/config/data/environment changed; do not launch this identity.')
    for rel, expected in manifest['artifacts'].items():
        if sha(OUT/rel) != expected:
            raise SystemExit('Frozen plan artifact changed: '+rel)
    if DEST.exists():
        raise SystemExit('Execution destination exists; no overwrite/resume allowed.')
    print('Offline frozen identity verified; no API calls, budget remains proposed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
        return
    if OUT.exists() or DEST.exists():
        raise SystemExit('Fresh preparation and execution identities required.')
    OUT.mkdir(parents=True)
    user = read_json(ROOT/'data/dev/dev_002.json')
    assert len(user['sessions']) == 17 and len(user['checkpoints']) == 5
    assert sum(len(c['probes']) for c in user['checkpoints']) == 28
    write_json(OUT/'cost_estimate.json', estimate(user))
    write_json(OUT/'acceptance_criteria.json', acceptance(user))
    subprocess.run([sys.executable, '-m', 'harness.run_batch', '--users', 'data/dev/dev_002.json',
        '--systems', 'revise_merge_items', '--replays', '509', '--workers', '1',
        '--dream-every', '1', '--budget-usd', '25', '--max-calls', '1200',
        '--dry-run', '--plan-out', str(OUT/'queue_preview.json')], cwd=ROOT, check=True)
    write_json(OUT/'execution_proposal.json', dict(status='prepared_not_authorized_not_executed',
        argv=[str(Path(sys.executable).resolve()), '-m', 'harness.run_user',
              '--user', 'data/dev/dev_002.json', '--system', 'revise_merge_items',
              '--replay', '509', '--dream-every', '1', '--budget-usd', '25', '--max-calls', '1200'],
        preflight=[str(Path(sys.executable).resolve()), 'scripts/prepare_item_regression.py', '--verify'],
        launch_note='Only after this concrete plan is approved. Direct run_user has no --overwrite. A hidden durable supervisor is needed; no implicit restart on interruption.',
        paid_calls_so_far=0))
    files = inventory()
    artifacts = {p.name:sha(p) for p in OUT.glob('*.json')}
    write_json(OUT/'candidate_manifest.json', dict(version='item-regression-r509-v1',
        created_utc=datetime.now(timezone.utc).isoformat(), files=files,
        environment=environment(), artifacts=artifacts,
        secret_policy='Private config is hashed only; no credentials copied to this manifest.',
        candidate_status='frozen for one proposed development trial, not formal protocol'))
    verify()
    print(json.dumps({s['name']:dict(responses=s['responses'], cost=s['uncached_peak_estimate_usd'])
                      for s in read_json(OUT/'cost_estimate.json')['scenarios']}, indent=2))


if __name__ == '__main__':
    main()
