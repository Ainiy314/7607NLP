"""Compare validated v2 outputs with bound human labels; never guess claim alignment."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.memory_judge import CALIBRATED_CHECKPOINT_POLICY, request_identity
from harness.memory_metrics import digest, validate_judgment


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def resolve(path):
    path = Path(path)
    return path if path.is_absolute() else ROOT / path


def align_claim(original, candidates):
    same_unit = [r for r in candidates if r['unit_id'] == original['unit_id']]
    exact = [r for r in same_unit if r['quote'] == original['quote']]
    if len(exact) == 1:
        return exact[0], []
    # A broader or narrower quote can change scope. Queue it; do not count agreement.
    nearby = [r for r in same_unit if original['quote'] in r['quote'] or r['quote'] in original['quote']]
    return None, nearby


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pilot', type=Path, default=ROOT / 'runs/t15/authorized_20261113')
    parser.add_argument('--effort', default='none')
    parser.add_argument('--model', default='deepseek-flash')
    parser.add_argument('--max-tokens', type=int, default=16384)
    parser.add_argument('--cache', type=Path)
    parser.add_argument('--output-name', default='policy_v2_comparison')
    args = parser.parse_args()
    pilot = args.pilot
    if Path(args.output_name).name != args.output_name:
        raise ValueError('output-name must be a base filename')
    cache = args.cache or pilot / 'judgments_v2'
    available = {}
    for path in cache.glob('*.json'):
        saved = read(path)
        identity = saved['identity']
        if (identity.get('checkpoint_policy') == CALIBRATED_CHECKPOINT_POLICY
                and identity['reasoning_effort'] == args.effort
                and identity['model'] == args.model and identity['max_tokens'] == args.max_tokens):
            key = identity['packet_hash']
            if key in available:
                raise ValueError('Ambiguous v2 outputs; select a single request configuration')
            available[key] = (path, saved)
    rows = []
    for batch_path in sorted((pilot / 'annotations').glob('batch*.json')):
        batch = read(batch_path)
        packet_path, old_path = resolve(batch['input_artifact']), resolve(batch['judgment_artifact'])
        if (hashlib.sha256(packet_path.read_bytes()).hexdigest() != batch['input_sha256']
                or hashlib.sha256(old_path.read_bytes()).hexdigest() != batch['judgment_sha256']):
            raise ValueError('Human label source/hash changed')
        packet, old = read(packet_path), read(old_path)['judgment']
        entry = available.get(digest(packet))
        new = None
        if entry:
            path, saved = entry
            identity = saved['identity']
            expected = request_identity(packet, identity['model'], identity['reasoning_effort'], identity['max_tokens'], policy=CALIBRATED_CHECKPOINT_POLICY)
            if saved.get('status') != 'validated' or identity != expected or path.stem != digest(expected):
                raise ValueError('V2 cache metadata mismatch')
            new = validate_judgment(packet, saved['judgment'])
        for item in batch['items']:
            section = item.get('section', 'claims')
            target = item.get('target_id', item.get('claim_id'))
            original = next(r for r in old[section] if r['id'] == target)
            field = 'verdict' if section == 'claims' else 'status'
            row = dict(annotation=item['annotation_id'], checkpoint=batch['checkpoint_id'],
                       section=section, original_target=original, human=item['human_verdict'],
                       v1=original[field], v2=None, agreement=None, alignment='v2_unavailable')
            if new:
                if section == 'claims':
                    matched, nearby = align_claim(original, new['claims'])
                else:
                    matched = next((r for r in new[section] if r['id'] == target), None)
                    nearby = []
                row['alignment'] = 'exact' if matched else 'needs_alignment_review'
                if matched:
                    row.update(v2=matched[field], v2_target=matched,
                               agreement=matched[field] == item['human_verdict'])
                else:
                    row['alignment_candidates'] = nearby
            rows.append(row)
    report = dict(policy=CALIBRATED_CHECKPOINT_POLICY, effort=args.effort, model=args.model,
                  max_tokens=args.max_tokens, rows=rows,
                  api_calls=0, completed_run_reviews=0,
                  note='Same development examples used to refine the prompt; not independent validation. '
                       'V1 used low effort. Exact anchor matches only; unmatched rows are not scored.')
    (pilot / (args.output_name + '.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# v2真实输出与人工标注的局部对照', '',
             f'政策：{CALIBRATED_CHECKPOINT_POLICY}；本表只读取model={args.model}、effort={args.effort}、max_tokens={args.max_tokens}的有效新缓存。',
             '旧v1为low设置；同一批开发例子已用于修改提示，不能作为独立或跨用户验证。',
             '只比较相同输入包下的同一指标，claim还须unit及引文完全匹配。未对齐、无有效输出均不算一致或错误。', '',
             '| 标注 | 检查点 | 人工 | v1 | v2 | 对齐状态 |', '|---|---|---|---|---|---|']
    for row in rows:
        lines.append(f"| {row['annotation']} | {row['checkpoint']} | {row['human']} | {row['v1']} | {row['v2'] or '未评分'} | {row['alignment']} |")
    lines += ['', f'逐条原始引文、新判断及待核对对齐候选见{args.output_name}.json。',
              '本脚本不改人工标签、旧评分或原始缓存。完整运行人工验收数仍为0。', '']
    (pilot / (args.output_name + '.md')).write_text('\n'.join(lines), encoding='utf-8')
    print(json.dumps(dict(items=len(rows), exact=sum(r['alignment'] == 'exact' for r in rows),
                         needs_alignment=sum(r['alignment'] == 'needs_alignment_review' for r in rows),
                         unavailable=sum(r['alignment'] == 'v2_unavailable' for r in rows), api_calls=0)))


if __name__ == '__main__':
    main()
