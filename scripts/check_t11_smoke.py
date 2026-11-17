"""Replay the saved T11 smoke evidence offline; never loads API credentials."""
from pathlib import Path
import hashlib
import json
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from harness.memory_metrics import read_json,checkpoint_packet,validate_judgment,semantic_score


def main():
    evidence=read_json(ROOT/'tests/fixtures/t11_smoke.json')
    source_path=ROOT/'data/samples/dev_sample_01.json'
    user=read_json(source_path)
    summary=evidence['summary']
    if hashlib.sha256(source_path.read_bytes()).hexdigest()!=summary['observed_input_sha256']:
        raise ValueError('Sample data differs from smoke-test input')
    for filename,field in [('prompt_only_archive.md','archive_policy_sha256'),('prompt_only_dream.md','dream_policy_sha256')]:
        policy=(ROOT/'harness/prompts'/filename).read_text(encoding='utf-8')
        if hashlib.sha256(policy.encode()).hexdigest()!=summary['prompt_manifest'][field]:
            raise ValueError('Prompt policy differs from the tested version')
    result=evidence['result']
    if len(result['sessions'])!=len(user['sessions']) or any(s['dream']!=['completed'] for s in result['sessions']):
        raise ValueError('Incomplete maintenance evidence')
    gold={p['probe_id']:p for c in user['checkpoints'] for p in c['probes']}
    answers=[a for c in result['checkpoints'] for a in c['answers']]
    if {a['probe_id'] for a in answers}!=set(gold):
        raise ValueError('Incomplete probe evidence')
    correct=sum(a['picked']==gold[a['probe_id']]['answer'] for a in answers)
    for c in result['checkpoints']:
        memory=evidence['checkpoint_memories'][c['checkpoint_id']]
        if {k:len(v) for k,v in memory.items()}!=c['memory_chars']:
            raise ValueError('Snapshot and run summary differ')
    c1=next(c for c in user['checkpoints'] if c['checkpoint_id']=='c1')
    packet=checkpoint_packet(user,c1,evidence['checkpoint_memories']['c1'])
    semantic_score(packet,evidence['c1_judgment']['judgment'])
    c2=next(c for c in user['checkpoints'] if c['checkpoint_id']=='c2')
    packet=checkpoint_packet(user,c2,evidence['checkpoint_memories']['c2'])
    rejected=evidence['c2_judgment']['raw']['tool_calls'][0]['arguments']
    try:
        validate_judgment(packet,rejected)
    except ValueError as exc:
        if 'original user evidence' not in str(exc):
            raise
    else:
        raise ValueError('Historical invalid c2 grade was unexpectedly accepted')
    print(json.dumps(dict(sessions=len(result['sessions']),correct=correct,probes=len(answers),
        runtime_calls=summary['calls'],runtime_failures=summary['failed'],c1_grade='validated',
        c2_grade='rejected and preserved',api_calls=0,
        note='Historical one-user smoke evidence, not independent semantic ground truth.'),indent=2))


if __name__=='__main__':
    main()
