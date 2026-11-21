"""Cost expectations are independently calculated from synthetic model rates."""
import json

import pytest

from harness.evaluate import analyse, ledger_costs, to_markdown


PRICES = {'models': {model: {'peak': dict(input_cache_miss=miss,
    input_cache_hit=hit, output=out)} for model, miss, hit, out in
    [('cheap', 1, .1, 2), ('expensive', 10, 1, 20)]}}


def response(model='cheap', stage='dream', n=100, hit=40, out=10, ok=True):
    return dict(model=model, stage=stage, input=n, cache_read=hit, output=out, ok=ok)


def run(tmp_path, system, rows, user='u', replay=1):
    directory = tmp_path / system.replace(':', '_') / user / str(replay)
    directory.mkdir(parents=True)
    (directory / 'ledger.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows))
    tokens = {}
    for row in rows:
        b = tokens.setdefault(row['stage'], dict(input=0, output=0, cache_read=0,
                                                calls=0, failed_calls=0))
        for k in ('input', 'output', 'cache_read'):
            b[k] += row[k]
        b['calls' if row['ok'] else 'failed_calls'] += 1
    return dict(system=system, user_id=user, replay=replay, model='cheap',
        _dir=directory, tokens=tokens, checkpoints=[dict(checkpoint_id='c1',
        memory_tokens_cl100k={'USER.md': 10}, answers=[dict(correct=True,
        role='current', prompt_tokens=50)])])


def analyse_runs(*runs, reference='nanobot_default'):
    return analyse(list(runs), {}, PRICES, 'peak', reference)


def test_mixed_models_failed_response_and_cache(tmp_path):
    r = run(tmp_path, 'curate_mem', [response(), response('expensive', ok=False),
        response('expensive', 'probe', n=50, hit=20, out=5)])
    a = ledger_costs(r, PRICES, 'peak')
    assert a['maintenance'] == pytest.approx(1320 / 1e6)
    assert a['query'] == pytest.approx(600 / 1e6)
    assert a['cache_adjusted'] == pytest.approx((84 + 840 + 420) / 1e6)
    assert a['calls'] == 3 and a['failed_calls'] == 1
    assert a['models'] == ['cheap', 'expensive'] and not a['issues']


@pytest.mark.parametrize('system', ['truncation:ratio=0.5', 'summarization:tokens=100'])
def test_derived_inherits_source_model_and_not_source_answers(tmp_path, system):
    source = run(tmp_path, 'nanobot_default', [response('expensive'), response('expensive', 'probe')])
    derived = run(tmp_path, system, [response(), response(stage='probe')])
    s = analyse_runs(source, derived)['summary'][system]
    assert s['maintenance_cost_usd_per_user'] == pytest.approx(1320 / 1e6)
    assert s['query_cost_usd'] == pytest.approx(120 / 1e6)
    assert s['billed_cost_usd_per_user'] == pytest.approx(168 / 1e6)
    assert s['effective_cache_adjusted_cost_usd_per_user'] == pytest.approx(1008 / 1e6)
    assert s['maintenance_input_tokens_per_user'] == 200
    assert s['cost_valid_runs'] == 1


def test_reference_cost_uses_reference_model_even_with_custom_reference(tmp_path):
    baseline = run(tmp_path, 'nanobot_default', [response('expensive'), response('expensive', 'probe')])
    other = run(tmp_path, 'prompt_only', [response(), response(stage='probe')])
    derived = run(tmp_path, 'truncation:ratio=0.5', [response(stage='probe')])
    s = analyse_runs(baseline, other, derived, reference='prompt_only')['summary']
    assert s['nanobot_default']['break_even'] == 'never'
    assert s[derived['system']]['maintenance_cost_usd_per_user'] == pytest.approx(.0012)
    assert s[derived['system']]['break_even'] == 'never'


def test_derived_reference_includes_source_maintenance(tmp_path):
    baseline = run(tmp_path, 'nanobot_default', [response('expensive'), response('expensive', 'probe')])
    derived = run(tmp_path, 'truncation:ratio=0.5', [response(stage='probe')])
    other = run(tmp_path, 'prompt_only', [response(), response(stage='probe')])
    s = analyse_runs(baseline, derived, other, reference=derived['system'])['summary']
    assert s['prompt_only']['break_even'] == 'always'


@pytest.mark.parametrize('fault', ['missing', 'corrupt', 'unknown_model', 'missing_tier',
                                   'mismatch', 'negative', 'cache_overflow', 'empty'])
def test_invalid_evidence_is_visible_without_primary_model_fallback(tmp_path, fault):
    r = run(tmp_path, 'prompt_only', [response(stage='probe')])
    path = r['_dir'] / 'ledger.jsonl'
    prices = PRICES
    if fault == 'missing':
        path.unlink()
    elif fault == 'corrupt':
        path.write_text('{')
    elif fault == 'empty':
        path.write_text('')
    elif fault == 'missing_tier':
        prices = {'models': {'cheap': {}}}
    elif fault == 'mismatch':
        r['tokens']['probe']['input'] += 1
    else:
        row = response(stage='probe')
        if fault == 'unknown_model':
            row['model'] = 'unpriced'
        elif fault == 'negative':
            row['input'] = -1
        else:
            row['cache_read'] = 101
        path.write_text(json.dumps(row))
    a = ledger_costs(r, prices, 'peak')
    assert a['issues'] and a['maintenance'] is None and a['query'] is None
    assert a['cache_adjusted'] is None


def test_one_missing_run_does_not_disappear_from_cost_average(tmp_path):
    good = run(tmp_path, 'prompt_only', [response(stage='probe')], user='a')
    bad = run(tmp_path, 'prompt_only', [response(stage='probe')], user='b')
    (bad['_dir'] / 'ledger.jsonl').unlink()
    result = analyse_runs(good, bad)
    s = result['summary']['prompt_only']
    assert s['cost_valid_runs'] == 1 and s['runs'] == 2
    assert s['maintenance_cost_usd_per_user'] is None
    assert s['query_cost_usd'] is None and s['billed_cost_usd_per_user'] is None
    assert s['cost_issues'][0]['user_id'] == 'b'
    assert 'Ledger unavailable' in to_markdown(result, 'nanobot_default', 'peak')


def test_missing_derived_source_and_invalid_source_are_not_free(tmp_path):
    derived = run(tmp_path, 'summarization:tokens=100', [response(stage='probe')])
    s = analyse_runs(derived)['summary'][derived['system']]
    assert s['maintenance_cost_usd_per_user'] is None
    assert s['maintenance_input_tokens_per_user'] is None
    assert s['effective_cache_adjusted_cost_usd_per_user'] is None
    source = run(tmp_path, 'nanobot_default', [response(), response(stage='probe')])
    (source['_dir'] / 'ledger.jsonl').unlink()
    s = analyse_runs(source, derived)['summary'][derived['system']]
    assert s['maintenance_cost_usd_per_user'] is None and s['cost_valid_runs'] == 0


def test_zero_cost_is_a_valid_price_and_probe_is_not_maintenance(tmp_path):
    r = run(tmp_path, 'full_context', [response(stage='probe', n=0, hit=0, out=0)])
    s = analyse_runs(r)['summary']['full_context']
    assert s['query_cost_usd'] == 0 and s['maintenance_cost_usd_per_user'] == 0
    assert s['billed_cost_usd_per_user'] == 0 and s['cost_valid_runs'] == 1
