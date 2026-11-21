"""Read-only missing checks and credential-safe explicit evidence packaging."""
import hashlib
import json

import pytest

from scripts.export_t13_handoff import inventory,export


def source_tree(tmp_path):
    root=tmp_path/'repo';runs=root/'runs'
    _,missing=inventory(runs)
    for name in missing:
        path=runs/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('{}',encoding='utf-8')
    for user,replay in [('dev_001','r109'),('dev_002','r108')]:
        data=root/'data/dev'/f'{user}.json';data.parent.mkdir(parents=True,exist_ok=True);data.write_text(json.dumps({'user_id':user}),encoding='utf-8')
        result=runs/'replay_curate_mem'/user/replay/'result.json'
        result.write_text(json.dumps({'input_sha256':hashlib.sha256(data.read_bytes()).hexdigest()}),encoding='utf-8')
    return root,runs


def test_missing_raw_inputs_do_not_publish_a_fake_complete_package(tmp_path):
    out=tmp_path/'out'
    with pytest.raises(ValueError,match='incomplete'):export(tmp_path/'runs',out,root=tmp_path)
    assert not out.exists()


def test_export_is_allowlisted_and_old_data_hash_is_verified(tmp_path):
    root,runs=source_tree(tmp_path)
    private=runs/'replay_curate_mem/dev_001/r109/config.json';private.write_text('private config not included',encoding='utf-8')
    out=tmp_path/'out';result=export(runs,out,root=root)
    assert not (out/'runs/replay_curate_mem/dev_001/r109/config.json').exists()
    assert len(result['files'])==66
    assert all(r['current_data_hash_matches'] for r in result['input_checks'])
    assert all(hashlib.sha256((out/r['path']).read_bytes()).hexdigest()==r['sha256'] for r in result['files'])


def test_configured_credential_blocks_export_before_writes(tmp_path):
    root,runs=source_tree(tmp_path)
    secret='synthetic_test_credential_not_a_real_key'
    config=root/'config/nanobot.local.json';config.parent.mkdir();config.write_text(json.dumps({'api_key':secret}),encoding='utf-8')
    (runs/'replay_curate_mem/dev_001/r109/ledger.jsonl').write_text(secret,encoding='utf-8')
    out=tmp_path/'out'
    with pytest.raises(ValueError,match='credential'):export(runs,out,root=root)
    assert not out.exists()


def test_revised_data_is_not_falsely_labelled_as_frozen_input(tmp_path):
    root,runs=source_tree(tmp_path)
    (root/'data/dev/dev_002.json').write_text('revised data',encoding='utf-8')
    out=tmp_path/'out';result=export(runs,out,root=root)
    assert not result['input_checks'][1]['current_data_hash_matches']
    assert not (out/'frozen_inputs/dev_002.json').exists()
