"""Summarize one authorized T15 pilot from public artifacts, without API calls."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from harness.memory_metrics import semantic_score
from harness.evaluate import ledger_costs


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_review_template(path, content):
    """Refresh the machine copy while preserving a worksheet the user may fill."""
    generated = path.with_name(path.stem + '.generated' + path.suffix)
    generated.write_text(content, encoding='utf-8')
    if not path.exists():
        path.write_text(content, encoding='utf-8')


def judge_usage_records(pilot):
    paths = {p for pattern in ('policy*/attempt_*/usage.json', 'staged*/attempt_*/usage.json')
             for p in pilot.glob(pattern)}
    return [dict(path=str(p.relative_to(pilot)), **read(p)) for p in sorted(paths)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", type=Path, default=ROOT / "runs/t15/authorized_20261113")
    parser.add_argument("--replay", type=int, default=401)
    parser.add_argument("--dev002-replay", type=int, help="replacement paired replay for dev_002; preserves prior batch costs")
    args = parser.parse_args()
    pilot = args.pilot
    completion_plan = pilot / 'dev002_completion/plan.json'
    if args.dev002_replay is None and completion_plan.exists():
        jobs = read(completion_plan)['jobs']
        replays = {j['replay'] for j in jobs}
        if ({j['user_id'] for j in jobs} != {'dev_002'} or len(replays) != 1
                or {j['system'] for j in jobs} != {'nanobot_default', 'prompt_only'}):
            raise ValueError('Unexpected development completion plan')
        args.dev002_replay = replays.pop()
    usages = judge_usage_records(pilot)
    scores, review = [], ["# T15 裁判人工校准工作表", "",
                         "这是待填写的核对表；生成不等于完成人工校准。两检查点也不等于20次独立运行。", ""]
    for cache in sorted((pilot / "judgments").glob("*.json")):
        entry = read(cache)
        inputs = list(pilot.glob(f"policy*/attempt_*/{cache.stem}.input.json"))
        if not inputs or entry.get("status") != "validated":
            raise ValueError("Validated cache has no saved input")
        packet = read(inputs[-1])
        scores.append(dict(checkpoint=packet['checkpoint_id'], cache=cache.name, identity=entry["identity"], scores=semantic_score(packet, entry["judgment"])))
        review += [f"## {packet['checkpoint_id']} 证据包 {cache.stem}", "", "### 用户及助手原文", "", "````json",
                   json.dumps(packet["sources"], ensure_ascii=False, indent=2), "````", "",
                   "### 实际记忆", "", "````json", json.dumps(packet["units"], ensure_ascii=False, indent=2), "````", ""]
        for section, rows in entry["judgment"].items():
            review += [f"### {section}", ""]
            for row in rows:
                review += ["````json", json.dumps(row, ensure_ascii=False, indent=2), "````", "",
                           "人工判断：待填写；同意/不同意/不确定：____；原文依据及理由：____", ""]
    prices_path = pilot / "baseline/batch_prices.json"
    prices = read(prices_path if prices_path.exists() else ROOT / "config/prices.json")
    runs = []
    baseline_review = ["# 开发配对核对工作表", "",
                       "自动整理，未完成人工标注。每个完整运行列全部错题及每检查点第一题作为固定正确/错误对照；"
                       "不挑选最好案例，也不将四次运行计作20次。引用是相关脚本条目的原文片段，不能替代完整上下文。", ""]
    for uid in ("dev_001", "dev_002"):
        user_path = ROOT / f"data/dev/{uid}.json"
        user = read(user_path)
        gold = {p["probe_id"]: p for c in user["checkpoints"] for p in c["probes"]}
        for system in ("nanobot_default", "prompt_only"):
            replay = args.dev002_replay if uid == 'dev_002' and args.dev002_replay is not None else args.replay
            directory = ROOT / "runs" / system / uid / f"r{replay}"
            item = dict(user=uid, system=system, replay=replay, complete=False, directory=str(directory.relative_to(ROOT)))
            log = ROOT / "runs/_logs" / f"{system}__{uid}__r{replay}.log"
            if log.exists():
                log_text = log.read_text(encoding="utf-8")
                item["ignored_async_cleanup_warnings"] = log_text.count("Exception ignored while closing generator")
            if (directory / "result.json").exists():
                run = read(directory / "result.json")
                if run.get("input_sha256") != hashlib.sha256(user_path.read_bytes()).hexdigest():
                    raise ValueError("Pilot input hash differs from current development data")
                answers = [a for c in run["checkpoints"] for a in c["answers"]]
                if len(answers) != len(gold) or {a["probe_id"] for a in answers} != set(gold):
                    raise ValueError("Incomplete pilot probe inventory")
                costs = ledger_costs(dict(run, _dir=str(directory)), prices, "peak")
                item.update(complete=True, correct=sum(a["picked"] == gold[a["probe_id"]]["answer"] for a in answers),
                            probes=len(answers), sessions=run["sessions"], seconds=run["seconds"], costs=costs,
                            answer_input_tokens=sum(a['prompt_tokens'] for a in answers),
                            checkpoint_memory_tokens={c["checkpoint_id"]: sum(c["memory_tokens_cl100k"].values()) for c in run["checkpoints"]})
                item["all_session_maintenance_completed"] = (len(run["sessions"]) == len(user["sessions"])
                    and all(s.get("dream") and all(note.startswith("completed") for note in s["dream"])
                            for s in run["sessions"]))
                source_items = {i['item_id']: (s, i) for s in user['sessions'] for i in s.get('items', [])}
                baseline_review += [f"## {uid} / {system} / r{replay}", "",
                                    f"维护全部完成：{item['all_session_maintenance_completed']}；"
                                    f"账本问题：{costs['issues']}；原始数据：data/dev/{uid}.json。", ""]
                for cp in run['checkpoints']:
                    selected = [a for index, a in enumerate(cp['answers']) if index == 0 or not a['correct']]
                    baseline_review += [f"### {cp['checkpoint_id']} / {cp['now']}", ""]
                    for answer in selected:
                        p = gold[answer['probe_id']]
                        baseline_review += [f"**{p['probe_id']}** {p['question']}", "",
                                            f"选项：{json.dumps(p['options'], ensure_ascii=False)}", "",
                                            f"还原后的选择：{answer['picked']}；gold：{p['answer']}；"
                                            f"是否一致：{answer['correct']}。", ""]
                        for item_id in p.get('tests_items', []):
                            session, source = source_items[item_id]
                            evidence = source.get('evidence', '')
                            quotes = [m['content'] for m in session['dialogue']
                                      if m['role'] == 'user' and evidence and evidence in m['content']]
                            baseline_review += [f"原文 {session['session_id']} / {session['date']} / {item_id}：", "",
                                                "````text", '\n'.join(quotes) if quotes else '未定位完整用户引文；需打开原始数据核对。', "````", ""]
                        baseline_review += ["人工：gold是否成立____；记忆是否正确____；错因/分歧及原文依据____；核对者____。", ""]
                    baseline_review += ["该检查点真实记忆：", "", "````json",
                                        json.dumps(read(directory / f"memory_{cp['checkpoint_id']}.json"), ensure_ascii=False, indent=2),
                                        "````", ""]
            elif (directory / "progress.json").exists():
                item["progress"] = read(directory / "progress.json")
            runs.append(item)
    report = dict(api_calls_by_reporter=0, judge_attempts=usages,
                  judge_observed_responses=sum(u["calls"] for u in usages),
                  judge_uncached_estimate_usd=sum(u["uncached_estimate_usd"] for u in usages),
                  valid_checkpoints=scores, baseline_runs=runs,
                  human_calibration_completed=False, formal_protocol_frozen=False,
                  note="Current-policy format/source validation, not independent semantic gold. Historical configured prices, not invoice.")
    batch_status = pilot / "baseline/batch_budget_status.json"
    if batch_status.exists():
        report['baseline_batch_status'] = read(batch_status)
        completion_status = pilot / 'dev002_completion/batch_budget_status.json'
        report['baseline_batches'] = [dict(directory='baseline', **read(batch_status))]
        if completion_status.exists():
            completion = read(completion_status)
            if read(pilot / 'dev002_completion/batch_prices.json') != prices:
                raise ValueError('Completion batch prices differ from original batch')
            report['baseline_batches'].append(dict(directory='dev002_completion', **completion))
        report['baseline_cumulative_uncached_estimate_usd'] = sum(b['observed_uncached_estimate_usd'] for b in report['baseline_batches'])
        report['combined_uncached_estimate_usd'] = (report['judge_uncached_estimate_usd']
            + report['baseline_cumulative_uncached_estimate_usd'])
        demo_status = pilot / 'demo/batch_budget_status.json'
        if demo_status.exists():
            report['demo_batch_status'] = read(demo_status)
            report['development_cumulative_uncached_estimate_usd'] = (report['baseline_cumulative_uncached_estimate_usd']
                + report['demo_batch_status']['observed_uncached_estimate_usd'])
            report['combined_uncached_estimate_usd'] = (report['judge_uncached_estimate_usd']
                + report['development_cumulative_uncached_estimate_usd'])
    pilot.mkdir(parents=True, exist_ok=True)
    (pilot / "pilot_summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    save_review_template(pilot / 'human_review.md', '\n'.join(review))
    save_review_template(pilot / 'baseline_review.md', '\n'.join(baseline_review))
    lines = ["# T15 小批次真实试跑", "",
             "开发集试跑；不是正式测试集结果，尚未完成20次运行人工校准或冻结研究协议。", "",
             f"裁判尝试共 {report['judge_observed_responses']} 次（含连接失败）；原v1检查点有效缓存 {len(scores)} 份。",
             f"裁判费用按历史配置无缓存价估算 ${report['judge_uncached_estimate_usd']:.6f}，不是实际账单。", "",
             "| 用户 | 系统 | replay | 状态 | 答题 | 维护+回答估算费用 |", "|---|---|---|---|---|---|"]
    for run in runs:
        cost = run.get("costs", {})
        total = (cost["maintenance"] + cost["query"]
                 if cost.get("maintenance") is not None and cost.get("query") is not None else None)
        lines.append(f"| {run['user']} | {run['system']} | {run['replay']} | {'完成' if run['complete'] else '未完成/未启动'} | "
                     f"{str(run['correct']) + '/' + str(run['probes']) if run['complete'] else '不计入完整运行'} | "
                     f"{'$' + format(total, '.6f') if total is not None else 'n/a'} |")
    if batch_status.exists():
        status = read(batch_status)
        lines += ["", f"基线批次累计 {status['observed_responses']} 次响应，无缓存费用估算 ${status['observed_uncached_estimate_usd']:.6f}（包含未完成运行）。",
                  f"所有基线批次含中断用量累计估算 ${report['baseline_cumulative_uncached_estimate_usd']:.6f}。",
                  f"含裁判及已汇总Demo合计估算 ${report['combined_uncached_estimate_usd']:.6f}。",
                  f"历史首批停止原因：{status.get('stop_reason') or '未记录停止；请结合进程状态判断是否仍在运行'}。",
                  "批次状态在子运行结束后汇总；在途请求的用量见各运行 budget_status.json。"]
        for batch in report['baseline_batches'][1:]:
            lines += [f"补齐批次 {batch['directory']}：已汇总 {batch['observed_responses']} 次响应，"
                      f"估算 ${batch['observed_uncached_estimate_usd']:.6f}；停止原因：{batch.get('stop_reason') or '无记录'}。"]
    if args.dev002_replay is not None and args.dev002_replay != args.replay:
        lines += [f"dev_002 使用新的同批配对 replay{args.dev002_replay}；旧 replay{args.replay} 的中断结果保留，"
                  "费用仍计入累计，未把它与新 replay 拼接成完整运行。"]
    if report.get('demo_batch_status'):
        demo = report['demo_batch_status']
        lines += [f"CurateMem短样例Demo：已汇总 {demo['observed_responses']} 次响应，估算 "
                  f"${demo['observed_uncached_estimate_usd']:.6f}；停止原因：{demo.get('stop_reason') or '无记录'}。",
                  f"所有开发运行含旧中断及Demo累计 ${report['development_cumulative_uncached_estimate_usd']:.6f}，"
                  "裁判单独计费；均非实际账单。"]
    lines += ["", "## 已完成配对的观测", "",
              "| 用户 | 系统 | 最后检查点记忆token | 平均每题API输入token | 调用数 | 提示构成分报覆盖 |",
              "|---|---|---:|---:|---:|---|"]
    for run in runs:
        if run['complete']:
            components = run['costs']['prompt_components']
            lines += [f"| {run['user']} | {run['system']} | {list(run['checkpoint_memory_tokens'].values())[-1]} | "
                      f"{run['answer_input_tokens'] / run['probes']:.1f} | {run['costs']['calls']} | "
                      f"{components['accounted_responses']}/{components['observed_probe_responses']} |"]
    lines += ["", "用户数很少且每人只有一次系统配对，不作总体优势、统计显著性或准确率不劣于结论。",
              "历史与本批若提示构成字段覆盖不同，仅报告实际观测，不回填缺项，也不按分项比例拆API美元。"]
    for run in runs:
        status_path = ROOT / run['directory'] / 'budget_status.json'
        if status_path.exists() and read(status_path).get('stop_reason'):
            lines += [f"{run['user']} / {run['system']} 的具体停止原因：{read(status_path)['stop_reason']}。"]
        if run.get('ignored_async_cleanup_warnings'):
            lines += [f"{run['user']} / {run['system']} 的日志有 {run['ignored_async_cleanup_warnings']} 条异步流清理警告；保留原日志，与账本失败响应单独核对。"]
    lines += ["", "原文、记忆及逐条裁判的待填核对表：[human_review.md](human_review.md)。",
              "开发配对错题及固定对照的待填核对表：[baseline_review.md](baseline_review.md)。",
              "已有工作表保留；最新机器生成副本见human_review.generated.md及baseline_review.generated.md，不覆盖人工填写。",
              "逐运行维护状态、记忆token、账本核对与提示构成分报：[pilot_summary.json](pilot_summary.json)。",
              "无效裁判和网络失败原始记录保留在 policy* 目录，没有改写为通过。",
              "生成器不调用API，也不把工作表生成当成人工核对完成。", ""]
    if (pilot / 'policy_v2_comparison.md').exists():
        lines += ['新政策真实输出与人工标注的局部对照：[policy_v2_comparison.md](policy_v2_comparison.md)。',
                  'v2截断响应严格拒绝；effort=none的有效输出单列，与旧v1/low配置区分，不能视作独立验证。', '']
    if (pilot / 'policy_v2_low32768_comparison.md').exists():
        lines += ['最新v2/low/32768对照：[policy_v2_low32768_comparison.md](policy_v2_low32768_comparison.md)。',
                  '两个检查点均取得有效结构输出；语义分歧与待对齐项目仍保留，不切换默认政策。', '']
    (pilot / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(dict(valid_checkpoints=len(scores), judge_observed_responses=report["judge_observed_responses"],
                         judge_uncached_estimate_usd=report["judge_uncached_estimate_usd"],
                         complete_baseline_runs=sum(r["complete"] for r in runs), api_calls_by_reporter=0), indent=2))


if __name__ == "__main__":
    main()
