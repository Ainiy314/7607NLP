import copy
from datetime import date
import hashlib
import json
from pathlib import Path

import pytest

from gen.script_gen import generate_script, temporaries_at
from gen.state import gold_at
from scripts.check_dev_consistency import audit_dev

ROOT = Path(__file__).resolve().parents[1]


def trip(i, session, start, end, city='Tokyo'):
    return dict(session=session, until=date.fromisoformat(end), kind='trip', city=city,
                item=dict(item_id=i, attribute='current_city', valid_from=start, valid_until=end))


def test_active_trip_excludes_expired_trip_candidate():
    old = trip('old', 1, '2026-10-01', '2026-10-08', 'Osaka')
    new = trip('new', 4, '2026-10-28', '2026-11-04')
    assert temporaries_at([old, new], 5, date(2026, 11, 2)) == [new]


def test_inclusive_end_day_then_only_latest_expired_event():
    old = trip('old', 1, '2026-10-01', '2026-10-08', 'Osaka')
    new = trip('new', 4, '2026-10-18', '2026-10-22', 'Singapore')
    assert temporaries_at([old, new], 5, date(2026, 10, 22)) == [new]
    assert temporaries_at([old, new], 5, date(2026, 10, 23)) == [new]
    assert temporaries_at([old, new], 3, date(2026, 10, 22)) == [old]


def test_later_active_event_wins_and_future_start_cannot_override():
    a = trip('a', 1, '2026-10-01', '2026-10-30')
    b = trip('b', 2, '2026-10-15', '2026-10-25', 'Singapore')
    future = trip('future', 3, '2026-10-27', '2026-11-01', 'Osaka')
    assert temporaries_at([a, b, future], 4, date(2026, 10, 22)) == [b]


def test_temporary_attributes_are_selected_independently():
    travel = trip('travel', 1, '2026-10-01', '2026-10-20')
    injury = copy.deepcopy(travel)
    injury['item']['attribute'] = 'running_status'
    injury['kind'] = 'injury'
    assert temporaries_at([travel, injury], 2, date(2026, 10, 10)) == [travel, injury]


@pytest.mark.parametrize('seed', range(1, 41))
def test_generated_development_city_answers_agree_with_state(seed):
    # Synthetic development scripts only: no dialogue rendering or formal test data.
    script = generate_script(f'regression_{seed:03}', 'dev', seed, set())
    for cp in script['checkpoints']:
        state = gold_at(script['sessions'], cp['after_session'], cp['now'])['gold_state']
        active = next((it for it in state if it['attribute'] == 'current_city'), None)
        for probe in cp['probes']:
            if probe['attribute'] != 'current_city':
                continue
            answer = probe['options'][probe['answer']]
            if active:
                assert answer == 'In ' + active['value'].split(' (')[0]
            else:
                assert answer.startswith('At home in ')


def test_repaired_data_manifest_and_replay_of_original_conflicts(tmp_path):
    manifest = json.loads((ROOT / 'data/dev/revisions/20261113_temporal_probes.json').read_text(encoding='utf-8'))
    assert len(manifest['changes']) == 4
    for change in manifest['changes']:
        source = ROOT / change['path']
        data = json.loads(source.read_text(encoding='utf-8'))
        assert hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
            separators=(',', ':')).encode('utf-8')).hexdigest() == change['after_canonical_sha256']
        probe = next(p for c in data['checkpoints'] for p in c['probes'] if p['probe_id'] == change['probe_id'])
        assert probe == change['after']
        # In a temporary directory, restore old probes to verify the checker
        # detects the actual historical defects, not just corrected fixtures.
        for cp in data['checkpoints']:
            cp['probes'] = [change['before'] if p['probe_id'] == change['probe_id'] else p for p in cp['probes']]
        assert hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
            separators=(',', ':')).encode('utf-8')).hexdigest() == change['before_canonical_sha256']
        target = tmp_path / change['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data), encoding='utf-8')
    old = audit_dev(tmp_path)
    assert len(old['issues']) == 2
    assert {x['kind'] for x in old['issues']} == {'active_temporary_answer'}
    fixed = audit_dev(ROOT)
    assert fixed['issues'] == []
    assert fixed['checks'] == dict(users=10, checkpoints=51, probes=285)
