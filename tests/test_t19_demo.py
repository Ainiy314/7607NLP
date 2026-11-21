"""A mismatched or incomplete model run must not become a successful demo."""
import json

import pytest

from scripts import build_t19_demo as demo


@pytest.mark.parametrize('failure', ['input_hash', 'maintenance'])
def test_invalid_saved_run_cannot_overwrite_reviewable_demo(tmp_path, monkeypatch, failure):
    bundle = json.loads((demo.ROOT / 'docs/demo/T19_EVIDENCE.json').read_text(encoding='utf-8'))
    if failure == 'input_hash':
        bundle['curate']['input_sha256'] = '0' * 64
    else:
        bundle['curate']['sessions'][0]['dream'] = ['edit rejected; previous index/memory/cursor retained']
    evidence = tmp_path / 'invalid.json'
    evidence.write_text(json.dumps(bundle), encoding='utf-8')
    target = tmp_path / 'reviewed.md'
    target.write_text('Previously reviewed demo.', encoding='utf-8')
    monkeypatch.setattr('sys.argv', ['build_t19_demo', '--evidence', str(evidence), '--out', str(target)])
    with pytest.raises(ValueError, match='identity/hash|maintenance incomplete'):
        demo.main()
    assert target.read_text(encoding='utf-8') == 'Previously reviewed demo.'
