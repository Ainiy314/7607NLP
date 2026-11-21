from scripts.report_t15_pilot import save_review_template, judge_usage_records


def test_regenerating_report_does_not_erase_user_annotation(tmp_path):
    path = tmp_path / 'human_review.md'
    save_review_template(path, 'Initial template')
    assert path.read_text(encoding='utf-8') == 'Initial template'
    path.write_text('Human judgment with explanation.', encoding='utf-8')
    save_review_template(path, 'Updated machine template')
    assert path.read_text(encoding='utf-8') == 'Human judgment with explanation.'
    assert (tmp_path / 'human_review.generated.md').read_text(encoding='utf-8') == 'Updated machine template'


def test_staged_usage_is_counted_once_without_including_preview_or_double_counting_stages(tmp_path):
    import json
    for name, calls, cost in [('policy_v3/attempt_1', 1, 0.04), ('staged_live/attempt_2', 2, 0.06)]:
        directory = tmp_path / name
        directory.mkdir(parents=True)
        (directory / 'usage.json').write_text(json.dumps(dict(calls=calls, uncached_estimate_usd=cost)))
    (tmp_path / 'staged_preview').mkdir()
    (tmp_path / 'staged_preview/plan.json').write_text('{}')
    rows = judge_usage_records(tmp_path)
    assert len(rows) == 2 and sum(row['calls'] for row in rows) == 3
    assert abs(sum(row['uncached_estimate_usd'] for row in rows) - 0.10) < 1e-9
