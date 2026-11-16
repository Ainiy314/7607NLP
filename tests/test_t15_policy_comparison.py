from scripts.compare_t15_policy import align_claim

import hashlib
import json
from copy import deepcopy

from scripts import compare_t15_policy as comparison
from harness import memory_metrics as mm, memory_judge as judge


def test_same_quote_for_a_different_unit_cannot_be_mistaken_for_agreement():
    original = dict(unit_id='m0', quote='Eats fish.')
    wrong_subject = dict(unit_id='m1', quote='Eats fish.', verdict='supported')
    assert align_claim(original, [wrong_subject]) == (None, [])


def test_narrower_claim_does_not_silently_lose_a_condition_in_alignment():
    original = dict(unit_id='m0', quote='Eats fish, but no other meat.')
    narrower = dict(unit_id='m0', quote='Eats fish', verdict='supported')
    matched, candidates = align_claim(original, [narrower])
    assert matched is None and candidates == [narrower]


def test_duplicate_exact_anchors_require_review_instead_of_first_match():
    original = dict(unit_id='m0', quote='Eats fish.')
    rows = [dict(unit_id='m0', quote='Eats fish.', verdict=v) for v in ['supported', 'error']]
    matched, candidates = align_claim(original, rows)
    assert matched is None and candidates == rows


def test_comparison_does_not_mix_output_limits_from_the_same_policy(tmp_path, monkeypatch):
    packet = dict(version=mm.VERSION, kind='checkpoint', sources=[
        dict(id='u0', role='user', text='I prefer short replies.')],
        units=[dict(id='m0', text='Prefers short replies.')], gold=[], conditions=[], residues=[])
    judgment = dict(gold=[], conditions=[], residues=[], claims=[dict(
        id='c0', unit_id='m0', quote='Prefers short replies.', category='personal',
        verdict='supported', sources=[dict(source_id='u0', quote='I prefer short replies.')],
        memory=[dict(unit_id='m0', quote='Prefers short replies.')], duplicate_of=None, reason='Explicit preference.')])
    packet_path, old_path = tmp_path / 'input.json', tmp_path / 'old.json'
    mm.write_json(packet_path, packet)
    mm.write_json(old_path, dict(judgment=judgment))
    for limit in [16384, 32768]:
        identity = judge.request_identity(packet, 'deepseek-flash', 'low', limit,
                                          policy=judge.CALIBRATED_CHECKPOINT_POLICY)
        supplied = deepcopy(judgment)
        if limit == 16384:
            supplied['claims'][0]['verdict'] = 'error'
        mm.write_json(tmp_path / 'judgments_v2' / (mm.digest(identity) + '.json'),
                      dict(identity=identity, judgment=supplied, status='validated'))
    mm.write_json(tmp_path / 'annotations/batch01.json', dict(
        checkpoint_id='c1', input_artifact=str(packet_path), judgment_artifact=str(old_path),
        input_sha256=hashlib.sha256(packet_path.read_bytes()).hexdigest(),
        judgment_sha256=hashlib.sha256(old_path.read_bytes()).hexdigest(),
        items=[dict(annotation_id='A1', claim_id='c0', human_verdict='supported')]))
    monkeypatch.setattr('sys.argv', ['compare', '--pilot', str(tmp_path), '--effort', 'low', '--max-tokens', '32768'])
    comparison.main()
    report = json.loads((tmp_path / 'policy_v2_comparison.json').read_text(encoding='utf-8'))
    assert report['max_tokens'] == 32768
    assert report['rows'][0]['v2'] == 'supported' and report['rows'][0]['agreement'] is True
