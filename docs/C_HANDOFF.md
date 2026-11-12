# 交给 C：当前入口（2026-11-12）

这份说明优先于旧 `HANDOVER.md`、报告作者表和历史 RESUME 中的旧分工/待办。Jinyan 已交付 T13/T14 实现，补上不依赖指标的批量预览与交错排序，以及英文方法初稿。本轮没有新增 API 调用或正式测试集实验。请勿按旧恢复记录重新启动付费回归。

## 交付范围与边界

| 项目 | 实际状态 | 证据/后续 |
|---|---|---|
| T12 ReviseMerge | 代码与短样例回归完成；长会话独立验收未完成 | `docs/T12_IMPLEMENTATION.md`；`runs/revise_merge/dev_sample_01/r4`，8/8；并入 T15 验证，不能用 CurateMem 结果替代 |
| T13 CurateMem | 实现及开发功能回归交付；有质量缺陷 | `docs/T13_ACCEPTANCE.md`、`docs/T13_REVIEW.md` |
| T14 两项消融 | 实现与本地集成验证完成；没有模型效果结论 | `docs/T14_ACCEPTANCE.md` |
| T15 不依赖项 | 批量 dry-run、保存计划、系统轮换提交和依赖检查完成 | `harness/run_batch.py`；尚未冻结实验协议或全面试跑 |
| T20 方法初稿 | 英文实现描述完成 | `docs/REPORT_DRAFT.md` 第4节；结果仍留空 |

Zihan 接下来负责 T10 记忆指标、T11 prompt-only、T19 Demo，并参与 T15；Jinyan 后续仍负责 T15 牵头、T16 实验、T18 图表和自己的报告内容。交接代码不等于这些任务全部完成。

## 环境和零费用检查

交接前最终本地验证：完整 `tests/` 为 **100 passed**。下方 dry-run 已实际执行并保存8个任务的计划至 `runs/handoff/dev_method_plan.json`，没有执行付费任务。

环境搭建见 README；Python 3.14，nanobot 固定 `5c72ced2feb3b4569cfea1e36c5159114ebadb50`。ZIP 不包含 `.venv`、nanobot 克隆、真实 API 配置、会话数据库或 Git 元数据。复制 `config/nanobot.example.json` 后使用自己的配置，示例工作区路径需按新机器调整。不要把 ZIP 直接覆盖到有未提交更改的工作区，先解压到新目录。

```powershell
# 本地检查，不调用 API；离线机器需先备好依赖。
.\.venv\Scripts\python.exe -m pytest tests -q --basetemp runs/pytest_zihan -o asyncio_default_fixture_loop_scope=function

# 预览8个开发任务，不启动子进程或模型。
.\.venv\Scripts\python.exe -m harness.run_batch --users data/dev/dev_001.json data/dev/dev_002.json --systems revise_merge revise_merge_overwrite curate_mem curate_mem_no_selection --replays 301 --workers 1 --dry-run --plan-out runs/handoff/dev_method_plan.json
```

正式执行需要去掉 `--dry-run`，会花 API 费用；本交接没有执行它。默认跳过已有 result.json；`--rerun` 会重新计算，旧中断目录目前仍沿用原入口的覆盖重跑行为。请为新实验使用新 replay，保留旧证据。系统顺序按用户和重复轮换；workers=1 时才严格顺序执行。截断/摘要仍在原版阶段之后，缺同用户同 replay 的原版结果或计划时提前拒绝。

## Zihan 接口

- T10：读取 `result.json`、`memory_c*.json` 与数据检查点。不要只用旧值字符串命中判断错误；区分当前值、历史范围、否定和日期。旧金标准不是用户原文的无误替代。
- T11：继承 `harness.systems.System`，注册 `SYSTEMS`，沿用 run_user/batch。只改提示、不引入 CurateMem 索引或关系计划。archive 模板 hook 可参考 `candidate_archive.py`，避免串到别的系统。
- T19：优先从已有短样例和快照做静态对照，注明示例与失败，不必先再跑 API。
- 运行输出：`ledger.jsonl` 为逐响应记录；`result.json` 汇总阶段 token；`memory_after_s*.json` 用于增长曲线，`memory_c*.json` 用于指标。

## T15 前必须处理，不能跳过

1. 先核对 dev001 c3_p04 的数据冲突：用户原文说东京到11月4日，11月2日的选项却没有东京且gold为家中；模型实际选过时大阪。详见 T13_REVIEW，不应归因成正确记忆也不能改得分来掩盖。先确定一致的数据修订规则，记录版本；不要先看正式测试效果再改。
2. T13 仍有无依据的金鱼“每天两次”、旧项目 current 标签、重复记忆。指标要如实暴露，不能把来源子串通过称为语义通过。T12 单独长会话验证也没有完成。
3. 当前 `harness/evaluate.py` 用结果中的主模型价格给阶段汇总计费。若启用 `CURATE_GUARD_ADJUDICATOR=deepseek-v4-pro`，这是混合模型，不能直接用该汇总作正式成本；须按 ledger 每行 model 计价。`scripts/audit_curate_run.py` 已按逐行模型计价，可参考。配置价格只是历史快照，不是实际账单。
4. T10/T11 合入后，固定模型/推理设置/裁决开关，冻结准确率“不劣于”标准、三个 token 预算、数据版本、用户子集、重复次数与总费用上限。没有在本轮单方面冻结这些研究决策。
5. 先小规模配对试跑，连同 T12 与两项消融一起验证；估算包含提取、维护、拒绝/修复、裁决和答题的费用。去挑选消融不能使用完整方法已筛选的候选缓存。正式测试集只在协议冻结后运行。

## 应信任哪些产物

- CurateMem 最终功能结果：`runs/replay_curate_mem/dev_001/r109`、`runs/replay_curate_mem/dev_002/r108`，26/28和28/28；所有会话维护完成，索引/来源审计 errors=[]。这是复用真实原始提取的功能重放，**不是全新端到端 benchmark**。原提取源 r107/r105 一并打包。
- 外部模型逐项审计仅覆盖 dev001 c1 与 dev002 c1–c5；其他核对的范围、引文告警人工解释和发现的缺陷见 T13_REVIEW。没有“所有检查点语义零错”的结论。
- 402/旧拒绝运行不用于质量验收；ZIP 只选相关完成证据，不包含全部历史尝试。原目录仍保留全部历史。
- ZIP 内 `ARCHIVE_MANIFEST.json` 逐文件给出 SHA256；ZIP 外还有整体 `.sha256`。未 commit/push，也没有代发给任何人。

## 2026-11-13 评测交付补充

T10指标实现与短样例技术验收已完成：136项测试、11/11证据包和删除/保留/改写/到期对照。统一入口为[T10说明](T10.md)，状态见TASKS，过程发现见FINDINGS F28–F32。验收数据合并到tests/fixtures/t10_acceptance.json，运行 `python scripts/check_t10_acceptance.py` 可零API复验；无需找历史分散文档或本机runs。

T15仍需开发集可靠性与20次运行人工校准、统一推断/冗余规则及混合模型计费修正。用户8项核对与分歧保留，没有当作20次运行；正式测试集未运行。T11和T19仍待后续完成。

### T11交付复核（2026-11-13）

`prompt_only`开发及单样例端到端验证完成：只改两阶段提示，保留原版维护/工具/回答，不引入索引/关系计划/程序到期清理。11项新增测试、完整项目147 passed；真实8会话维护完成、8/8、52次调用无失败。提示hash随运行保存；单一证据tests/fixtures/t11_smoke.json可用 `python scripts/check_t11_smoke.py` 零API复验。统一说明见[T11](T11.md)，发现记录F33–F35。

相对较早原版，最终记忆321→256token、回答输入约少5.1%，但调用47→52、累计输入更多。一个样例、非同批重跑，不作整体优势结论。周三菜单仍被归档为待确认；c1语义评分有效，c2因元信息引用不足拒绝，不能冒充完整自动评分。含评测配置估算$0.024–0.048。T15继续完成多用户配对、裁判政策与20次运行人工核对，T19仍待完成。
