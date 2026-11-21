"""Offline T15 inventory; optional config inspection exports only whitelisted settings."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.run_batch import build_jobs
from tools.validate_user import validate
from scripts.check_dev_consistency import audit_dev


def settings_snapshot(path, prices):
    """Never serialize provider configuration, credentials, or a hash of a secret."""
    config = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    defaults = config.get('agents', {}).get('defaults', {})
    public = {k: defaults.get(k) for k in ('provider', 'model', 'reasoningEffort', 'temperature', 'timezone')}
    provider = config.get('providers', {}).get(defaults.get('provider'), {})
    key = provider.get('apiKey', '')
    configured = isinstance(key, str) and bool(key.strip()) and 'PASTE_' not in key
    adjudicator = os.environ.get('CURATE_GUARD_ADJUDICATOR', '')
    known = prices.get('models', {})
    issues = []
    if public['model'] not in known:
        issues.append('Primary model has no configured historical price')
    if adjudicator and adjudicator not in known:
        issues.append('Adjudicator setting has no configured historical price; value redacted')
    if not configured:
        issues.append('Provider API key configuration appears absent/placeholder')
    return dict(defaults=public, credential_setting_present=configured,
        curate_economy=os.environ.get('CURATE_ECONOMY') == '1',
        guard_adjudicator=adjudicator if adjudicator in known else ('unrecognized (redacted)' if adjudicator else None),
        issues=issues, api_calls=0,
        note='Raw configured defaults, not a runtime provider test. Environment references, '
             'network, balance and actual billing are not verified; method stages can override effort.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'runs/t15/readiness.json')
    parser.add_argument('--replay', type=int, default=401)
    parser.add_argument('--config', type=Path, help='optional local config; export whitelisted settings only')
    args = parser.parse_args()
    files = sorted((ROOT / 'data/dev').glob('*.json'))
    users = [json.loads(p.read_text(encoding='utf-8')) for p in files]
    inventory = [dict(path=p.relative_to(ROOT).as_posix(),
                      sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                      errors=validate(p)) for p in files]
    missing = [p for p in ['docs/T12_IMPLEMENTATION.md', 'docs/T13_ACCEPTANCE.md',
                          'docs/T13_REVIEW.md', 'docs/T14_ACCEPTANCE.md']
               if not (ROOT / p).exists()]
    plans = {}
    for name, systems in {
        'baseline_pair': ['nanobot_default', 'prompt_only'],
        'method_acceptance': ['revise_merge', 'curate_mem',
                              'revise_merge_overwrite', 'curate_mem_no_selection'],
    }.items():
        inputs = [ROOT / f'data/dev/dev_{i:03}.json' for i in (1, 2)]
        for path in inputs:
            for system in systems:
                dest = ROOT / 'runs' / system / path.stem / f'r{args.replay}'
                if dest.exists():
                    raise ValueError(f'Replay directory already exists: {dest}; choose a new replay')
        jobs = build_jobs(SimpleNamespace(workers=1, dream_every=1, systems=systems,
                          users=[str(p) for p in inputs], replays=[args.replay], rerun=False))
        plans[name] = dict(dry_run=True, workers=1, dream_every=1, jobs=jobs,
                           execution_allowed=False,
                           note='Preview only; configuration, scoring policy and protocol gates remain open.')
    consistency = audit_dev()
    settings = settings_snapshot(args.config, json.loads((ROOT / 'config/prices.json').read_text(encoding='utf-8'))) if args.config else None
    report = dict(api_calls=0, formal_test_set_read=False, replay=args.replay,
                  dev_users=len(users), dev_sessions=sum(len(u['sessions']) for u in users),
                  dev_probes=sum(len(c['probes']) for u in users for c in u['checkpoints']),
                  data=inventory, missing_handover_documents=missing,
                  data_consistency=consistency,
                  settings=settings,
                  plans=plans,
                  ready_for_formal_experiment=False,
                  note='These checks are not full semantic gold validation; no policies frozen.')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(dict(report=str(args.out), api_calls=0, dev_users=len(users),
        dev_sessions=report['dev_sessions'], dev_probes=report['dev_probes'],
        invalid_dev_files=sum(bool(x['errors']) for x in inventory),
        missing_handover_documents=missing,
        preview_jobs={k: len(v['jobs']) for k, v in plans.items()},
        consistency_issues=len(consistency['issues']),
        settings=settings,
        ready_for_formal_experiment=False), ensure_ascii=False, indent=2))
    return int(any(x['errors'] for x in inventory) or bool(consistency['issues']) or bool(settings and settings['issues']))


if __name__ == '__main__':
    raise SystemExit(main())
