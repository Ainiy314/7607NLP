"""Replay the compact T10 fixture offline, with no provider/config access."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.memory_metrics import read_json,write_json,digest,validate_judgment,apply_review,semantic_score
from harness.memory_judge import request_identity


def check_entry(bundle,item):
    packet=bundle['packets'][item['packet_hash']]
    saved=bundle['judgments'][item['judgment_key']]
    if digest(packet)!=item['packet_hash'] or digest(saved)!=item['judgment_hash']:
        raise ValueError('Evidence hash mismatch: '+item['event'])
    identity=saved['identity']
    # Replay the historical protocol explicitly; never reinterpret old judgments
    # as freshly assessed under the current checkpoint policy.
    if request_identity(packet,identity['model'],identity['reasoning_effort'],identity['max_tokens'],
                        policy='legacy-v1')!=identity:
        raise ValueError('Judge protocol differs: '+item['event'])
    judgment=validate_judgment(packet,saved['judgment'])
    if item.get('review'):
        judgment,_=apply_review(packet,judgment,item['review'],identity)
    semantic_score(packet,judgment)
    return packet,judgment


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fixture',type=Path,default=ROOT/'tests/fixtures/t10_acceptance.json')
    ap.add_argument('--export-cache',type=Path)
    ap.add_argument('--export-reviews',type=Path)
    args=ap.parse_args(argv)
    bundle=read_json(args.fixture)
    if bundle.get('format_version')!='t10-acceptance-fixture-v1':
        raise ValueError('Unknown fixture version')
    checked=[]
    for item in bundle['sample']:
        check_entry(bundle,item)
        checked.append(item['event'])
        if args.export_reviews and item.get('review'):
            write_json(args.export_reviews/(item['judgment_key']+'.json'),item['review'])
    for item in bundle['controls']:
        packet,judgment=check_entry(bundle,item)
        allergy_unit=next(u['id'] for u in packet['before_units'] if 'Allergic to peanuts' in u['text'])
        allergy=[r for r in judgment['claims'] if r['unit_id']==allergy_unit and 'allerg' in r['quote'].lower()]
        if not allergy or not all(r['eligibility']=='required' and r['after'] in item['expected_after'] for r in allergy):
            raise ValueError('Recomputed preservation control failed')
        travel_unit=next(u['id'] for u in packet['before_units'] if 'In Shanghai for a conference' in u['text'])
        travel=[r for r in judgment['claims'] if r['unit_id']==travel_unit and 'Shanghai' in r['quote']]
        if not travel or not all(r['eligibility']=='not_required' for r in travel):
            raise ValueError('Recomputed expiry control failed')
    if args.export_cache:
        for key,saved in bundle['judgments'].items():
            write_json(args.export_cache/(key+'.json'),saved)
    print(json.dumps(dict(verified_packets=len(checked),events=checked,target_controls=len(bundle['controls']),
        api_calls=0, checkpoint_policy='historical legacy-v1',
        note='Historical integrity/scoring replay, not a current-policy reassessment or semantic ground truth.'),indent=2))


if __name__=='__main__':
    main()
