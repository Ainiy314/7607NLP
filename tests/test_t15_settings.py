import json

from scripts.check_t15_readiness import settings_snapshot


def test_settings_export_excludes_credentials_and_unknown_environment(tmp_path, monkeypatch):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(dict(agents=dict(defaults=dict(provider='deepseek', model='test',
        reasoningEffort='low', temperature=0, timezone='Asia/Hong_Kong',
        unexpected_secret='not-for-report')), providers=dict(deepseek=dict(apiKey='secret-do-not-export',
        apiBase='private-address-not-for-report')))))
    monkeypatch.setenv('CURATE_GUARD_ADJUDICATOR', 'secret-accidental-environment-value')
    monkeypatch.setenv('CURATE_ECONOMY', '1')
    result = settings_snapshot(path, {'models': {'test': {}}})
    serialized = json.dumps(result)
    for secret in ('secret-do-not-export', 'not-for-report', 'private-address',
                   'secret-accidental-environment-value'):
        assert secret not in serialized
    assert result['credential_setting_present'] and result['curate_economy']
    assert result['guard_adjudicator'] == 'unrecognized (redacted)'
    assert len(result['issues']) == 1


def test_placeholder_and_unpriced_model_are_not_ready(tmp_path, monkeypatch):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(dict(agents=dict(defaults=dict(provider='deepseek', model='unpriced')),
        providers=dict(deepseek=dict(apiKey='sk-PASTE_YOUR_KEY')))))
    monkeypatch.delenv('CURATE_GUARD_ADJUDICATOR', raising=False)
    result = settings_snapshot(path, {'models': {}})
    assert not result['credential_setting_present']
    assert len(result['issues']) == 2 and result['api_calls'] == 0
