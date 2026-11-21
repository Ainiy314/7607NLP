"""Build a shareable Markdown demo from saved evidence, without API access."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.evaluate import ledger_costs


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/demo/T19_DEMO.md")
    parser.add_argument("--curate-run", type=Path, help="export a real completed CurateMem run after audit")
    parser.add_argument("--evidence", type=Path, default=ROOT / "docs/demo/T19_EVIDENCE.json")
    args = parser.parse_args()
    fixture_path = ROOT / "tests/fixtures/t11_smoke.json"
    fixture = read(fixture_path)
    sample_path = ROOT / "data/samples/dev_sample_01.json"
    sample = read(sample_path)
    digest = hashlib.sha256(sample_path.read_bytes()).hexdigest()
    if digest != fixture["summary"]["observed_input_sha256"]:
        raise ValueError("Sample differs from saved run; do not mix evidence versions")
    result = fixture["result"]
    answers = {a["probe_id"]: a for c in result["checkpoints"] for a in c["answers"]}
    probes = [p for c in sample["checkpoints"] for p in c["probes"]]
    if set(answers) != {p["probe_id"] for p in probes}:
        raise ValueError("Saved probe coverage differs from sample")
    correct = sum(answers[p["probe_id"]]["picked"] == p["answer"] for p in probes)
    if correct != fixture["summary"]["correct"]:
        raise ValueError("Saved accuracy cannot be reproduced")
    bundle = None
    if args.curate_run:
        curate = read(args.curate_run / 'result.json')
        audit = read(args.curate_run / 'audit.json')
        base_dir = ROOT / 'runs/nanobot_default/dev_sample_01/r1'
        base = read(base_dir / 'result.json')
        if base['user_id'] != sample['user_id'] or base['system'] != 'nanobot_default':
            raise ValueError('Historical baseline identity differs')
        for key, field in [('calls', 'calls'), ('input_tokens', 'input'), ('output_tokens', 'output')]:
            if sum(t[field] for t in base['tokens'].values()) != fixture['comparison'][0][key]:
                raise ValueError('Historical baseline differs from shared T11 reference')
        prices = read(ROOT / 'runs/t15/authorized_20261113/baseline/batch_prices.json')
        costs = ledger_costs(dict(curate, _dir=str(args.curate_run)), prices, 'peak')
        bundle = dict(version='t19-evidence-v1', baseline=base, curate=curate, audit=audit, curate_costs=costs,
                      baseline_costs=ledger_costs(dict(base, _dir=str(base_dir)), prices, 'peak'),
                      baseline_memories={c['checkpoint_id']: read(base_dir / f"memory_{c['checkpoint_id']}.json") for c in base['checkpoints']},
                      curate_memories={c['checkpoint_id']: read(args.curate_run / f"memory_{c['checkpoint_id']}.json") for c in curate['checkpoints']},
                      curate_run=str(args.curate_run), sample_sha256=digest,
                      provenance='Historical baseline lacks runtime input hash; checked against shared T11 reference. CurateMem has observed input hash. Not a fresh paired benchmark.')
    elif args.evidence.exists():
        bundle = read(args.evidence)
    curate_values, curate_answers = {}, {}
    if bundle:
        if bundle.get('version') != 't19-evidence-v1':
            raise ValueError('Unknown demo evidence version')
        curate = bundle['curate']
        if (bundle['sample_sha256'] != digest or curate.get('input_sha256') != digest
                or curate['user_id'] != sample['user_id'] or curate['system'] != 'curate_mem'):
            raise ValueError('CurateMem input identity/hash differs from demo sample')
        if bundle['audit']['errors'] or bundle['curate_costs']['issues']:
            raise ValueError('CurateMem provenance/cursor or ledger audit failed')
        if len(curate['sessions']) != len(sample['sessions']) or any(
                not s.get('dream') or any(not n.startswith('completed') for n in s['dream']) for s in curate['sessions']):
            raise ValueError('CurateMem maintenance incomplete; do not present as accepted demo')
        curate_answers = {a['probe_id']: a for c in curate['checkpoints'] for a in c['answers']}
        if set(curate_answers) != {p['probe_id'] for p in probes}:
            raise ValueError('CurateMem probe inventory differs')
        for c in curate['checkpoints']:
            if {k: len(v) for k, v in bundle['curate_memories'][c['checkpoint_id']].items()} != c['memory_chars']:
                raise ValueError('CurateMem snapshot differs from result')
        curate_values = dict(correct=sum(curate_answers[p['probe_id']]['picked'] == p['answer'] for p in probes),
                             c2_memory_tokens=sum(curate['checkpoints'][-1]['memory_tokens_cl100k'].values()),
                             calls=bundle['curate_costs']['calls'],
                             input_tokens=sum(t['input'] for t in curate['tokens'].values()),
                             output_tokens=sum(t['output'] for t in curate['tokens'].values()))
        if args.curate_run:
            args.evidence.parent.mkdir(parents=True, exist_ok=True)
            args.evidence.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = [
        "# T19 离线演示稿：记忆维护的收益与代价", "",
        ("状态：原版历史参考与CurateMem真实短样例演示已交付；不代表方法长会话或正式实验验收。" if bundle else
         "状态：演示准备完成；原版与 CurateMem 的最终对照待补真实运行证据，T19 尚未验收。"),
        "此稿使用一个历史开发短样例，不是同批配对实验，不代表总体效果。无需 API、配置或本机 runs 目录即可重新生成。", "",
        "## 1. 同一段对话", "",
        "用户先说明饮食、过敏、课程及回答偏好，随后更正课程日期、更新饮食并安排限期旅行。",
        "演示时先读下面的原文，再展开最终记忆，检查更正、主体、条件与到期信息。", "",
    ]
    for message in fixture["correction_source"]["dialogue"]:
        lines.extend([f"**{message['role']}**：{message['content']}", ""])
    lines += ["## 2. 已有真实结果", "",
              ("原版是较早的参考运行（未保存运行时输入hash，已核对T11共享参考指标）；CurateMem是同名短样例的新运行，输入hash与当前样例一致。不是同批配对实验。" if bundle else
               "原版是较早的参考运行，prompt-only 只加强提示。CurateMem 尚无本机可复验的同样例证据，不能用 prompt-only 替代。"), "",
              "| 指标 | 较早原版 | prompt-only | CurateMem |",
              "|---|---:|---:|---|" ]
    baseline, prompt = fixture["comparison"]
    for label, key in [("正确题数", "correct"), ("最终记忆 token（cl100k）", "c2_memory_tokens"),
                       ("维护及回答调用数", "calls"), ("累计 API 输入 token", "input_tokens"),
                       ("累计 API 输出 token", "output_tokens")]:
        values = [baseline[key], prompt[key], curate_values.get(key, '待补证据')]
        if key == 'correct':
            values = [f'{v}/{len(probes)}' if isinstance(v, int) else v for v in values]
        lines.append(f"| {label} | {values[0]} | {values[1]} | {values[2]} |")
    if bundle:
        base_cost = bundle['baseline_costs']
        new_cost = bundle['curate_costs']
        lines += [f"| 维护及回答无缓存费用估算（历史配置） | ${base_cost['maintenance'] + base_cost['query']:.6f} | "
                  f"${fixture['summary']['configured_peak']['uncached_estimate_usd']:.6f} | "
                  f"${new_cost['maintenance'] + new_cost['query']:.6f} |"]
    lines += ["", "prompt-only历史样例记忆缩小，但维护调用及累计输入增加，不能宣称总成本下降。历史配置估价不等于实际账单。", "",
              "## 3. prompt-only 最终记忆原文", ""]
    for name, content in fixture["checkpoint_memories"]["c2"].items():
        lines += [f"### {name}", "", "````text", content, "````", ""]
    if bundle:
        lines += ["### CurateMem 到期前的 c1 记忆", "", "````json",
                  json.dumps(bundle['curate_memories']['c1'], ensure_ascii=False, indent=2), "````", "",
                  "对照c1与c2：上海会议旅行在到期前保留，在后续检查点移出活跃记忆；"
                  "原文及实际时间范围仍应结合完整来源核对。", ""]
        for label, memories in [('原版历史参考', bundle['baseline_memories']), ('CurateMem', bundle['curate_memories'])]:
            lines += [f"### {label} 最终记忆", "", "````json", json.dumps(memories['c2'], ensure_ascii=False, indent=2), "````", ""]
        lines += ["CurateMem逐会话维护：", "", "````json", json.dumps(bundle['curate']['sessions'], ensure_ascii=False, indent=2), "````", "",
                  f"CurateMem来源/索引/cursor审计errors={bundle['audit']['errors']}；"
                  f"维护及回答无缓存费用估算${bundle['curate_costs']['maintenance'] + bundle['curate_costs']['query']:.6f}。",
                  "审计核对来源字面引用和状态一致性，不代表独立语义零错；费用使用历史配置，非实际账单。", ""]
    lines += ["## 4. 逐题回答（已还原选项顺序）", "",
              "| 题号 | 问题 | 系统选择 | 标准答案 |", "|---|---|---|---|"]
    def cell(value):
        return str(value).replace("|", "\\|").replace("\n", " ")
    for p in probes:
        picked = answers[p["probe_id"]]["picked"]
        lines.append("| " + " | ".join(map(cell, [p["probe_id"], p["question"],
                     f"{picked}: {p['options'][picked]}", f"{p['answer']}: {p['options'][p['answer']]}"])) + " |")
    if bundle:
        lines += ["", "CurateMem逐题回答（已还原选项顺序）：", "", "| 题号 | 选择 | gold |", "|---|---|---|"]
        for p in probes:
            lines += [f"| {p['probe_id']} | {curate_answers[p['probe_id']]['picked']} | {p['answer']} |"]
    lines += ["", "## 5. 失败案例也要展示", "",
              "周三快手晚餐的更正在归档中仍被写成待确认；下面是实际保存的归档，并非修正后的理想输出。", "",
              "````text", fixture["correction_archive"]["content"], "````", "",
              "c1 的历史语义裁判通过校验；c2 因‘岗位未说明’缺少用户来源引用而被拒绝。8/8 答题不代表记忆没有缺陷，也不代表两个检查点都取得有效语义评分。", "",
              "## 6. 演示核对与研究边界" if bundle else "## 6. 补齐 CurateMem 后的验收清单", "",
              "- 使用相同样例版本，提供 result、两个检查点记忆、维护状态和逐响应 ledger。",
              "- 核对全部会话维护完成；核对选项映射、来源、日期及失败/重试成本。",
              "- 用真实快照并列展示原版与 CurateMem，保留错误和缺测，不用交接摘要填充数值。",
              "- 明确是否同批运行；展示时间收益、记忆体积及包含维护的成本，避免只挑成功案例。", "",
              "## 证据与复现", "",
              f"样例 SHA256：`{digest}`。",
              f"证据包 SHA256：`{hashlib.sha256(fixture_path.read_bytes()).hexdigest()}`。", "",
              "来源：`tests/fixtures/t11_smoke.json`、`data/samples/dev_sample_01.json`。",
              "生成：`python scripts/build_t19_demo.py`。完整历史证据复验：`python scripts/check_t11_smoke.py`。",
              "本生成器只重算覆盖率及答题数、核对样例 hash，不重新判定语义，也不执行模型调用。", ""]
    if bundle:
        lines += ["CurateMem也保留了快餐需求在课程及饮食规划条目间的重复表达，不能据本样例宣称零冗余。"
                  "当前仅做来源/索引审计和assistant快照核对，没有新增独立语义裁判或人工评分。"
                  "本样例维护调用及输出token更多，估算费用高于历史原版，不支持总成本更低的结论。", ""]
        lines += [f"CurateMem及原版快照证据包：`{args.evidence.name}`；SHA256："
                  f"`{hashlib.sha256(args.evidence.read_bytes()).hexdigest()}`。", "",
                  "默认读取本目录证据包即可离线复验/重建，不需要原始runs或API配置。", ""]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({"out": str(args.out), "correct": correct, "probes": len(probes),
                      "api_calls": 0, "t19_complete": bool(bundle)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
