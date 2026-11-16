"""Offline development-only checks; not a complete semantic audit of dialogue."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gen.state import fact_sentence, gold_at
from tools.validate_user import validate


def audit_dev(root=ROOT):
    checks = dict(users=0, checkpoints=0, probes=0)
    issues, hashes = [], {}
    for path in sorted((root / 'data/dev').glob('*.json')):
        user = json.loads(path.read_text(encoding='utf-8'))
        script_path = root / 'data/dev/scripts' / f'{path.stem}.script.json'
        script = json.loads(script_path.read_text(encoding='utf-8'))
        checks['users'] += 1
        for p in (path, script_path):
            hashes[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
        for error in validate(path):
            issues.append(dict(user=user['user_id'], kind='format', detail=error))
        for c in user['checkpoints']:
            checks['checkpoints'] += 1
            identity = dict(user=user['user_id'], checkpoint=c['checkpoint_id'])
            g = gold_at(script['sessions'], c['after_session'], c['now'])
            expected_memory = dict(must_contain=[fact_sentence(e) for e in g['gold_state']],
                must_not_contain=g['stale'] + g['expired'], noise_markers=g['noise'])
            sc = next(x for x in script['checkpoints'] if x['checkpoint_id'] == c['checkpoint_id'])
            for kind, expected, actual in [('gold_state', g['gold_state'], c['gold_state']),
                    ('memory_gold', expected_memory, c['memory_gold']),
                    ('script_probes', sc['probes'], c['probes'])]:
                if actual != expected:
                    issues.append(dict(identity, kind=kind))
            active = {}
            for session in user['sessions']:
                for it in session['items']:
                    if (it['category'] == 'temporary' and it.get('subject', 'user') == 'user'
                            and it.get('valid_from', session['date']) <= c['now'] <= it['valid_until']):
                        active[it['attribute']] = it
                if session['session_id'] == c['after_session']:
                    break
            for p in c['probes']:
                checks['probes'] += 1
                attr = p['attribute']
                if attr not in active:
                    continue
                it = active[attr]
                answer = p['options'][p['answer']]
                if attr == 'current_city':
                    bad = answer != 'In ' + it['value'].split(' (')[0]
                elif attr in ('running_status', 'class_status'):
                    bad = answer.lower().startswith('yes')
                else:
                    continue
                if bad:
                    issues.append(dict(identity, kind='active_temporary_answer',
                        probe_id=p['probe_id'], now=c['now'], expected_item=it,
                        recorded_answer=answer))
    return dict(api_calls=0, formal_test_set_read=False, checks=checks,
                issues=issues, sha256=hashes,
                scope='Format, generated gold/probe consistency, and active temporary answers; '
                      'not full dialogue entailment or independent human review.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'runs/t15/dev_consistency.json')
    args = parser.parse_args()
    report = audit_dev()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'sha256'}, ensure_ascii=False, indent=2))
    return int(bool(report['issues']))


if __name__ == '__main__':
    raise SystemExit(main())
