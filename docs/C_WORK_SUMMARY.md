# Zihan（C：评测）工作与成果总览

更新：2026-11-21。供组内讨论、分工确认及报告写作使用。这里的“成果”是已交付和实际观测，不表示统计显著性或总体方法优势。

## 先看结论

**T10记忆指标、T11提示词基线、T19静态Demo已经交付；T15开发评测交付已获用户签收，正式T16实验尚未启动；T20个人评测正文、贡献声明及8页汇报PPT／讲稿已完成，正式结果待T16后补齐。**

按当前handoff，T15由Jinyan牵头、Zihan参与；T16正式实验和T18图表由Jinyan负责，T17错误分析由Ruixin负责，T20全员各写自己的部分。T12–T14是方法方交付，C在T15中参与运行、定位和候选修订，不应把它们写成C独立完成的全部方法工作。TASKS早期概览与详细分工有差异，讨论时以此明确并由组内确认。

## T10：让“记忆好不好”变得可测、可追溯

**做了什么：**从对话原文、检查点记忆和相邻快照构造证据包；实现事实保留、精确性、冗余、条件保留、旧值／过期残留、误删等指标。模型判词必须提供可核对的原文和记忆锚点；不确定单列覆盖率，不能算成功。缓存区分输入、提示、模型和协议身份，费用单独记录。

**明确成果：**不仅检查答题是否正确，也能暴露“题答对但记忆仍写错”的情况；引文缺失、伪造或覆盖不完整时拒绝评分，保留失败证据。短样例2个检查点＋9个过渡的11份技术证据复验通过；T10另有早期8项用户核对及分歧记录。

**完成边界：**指标代码与短样例技术验收完成，模型语义可靠性不能由软件测试证明，跨用户校准留T15。不能把“指标已实现”写成“自动裁判已经可靠”。

入口：[T10交付说明](T10.md)。核心代码：`harness/memory_metrics.py`、`memory_judge.py`、`retention_guard.py`、`evaluate.py`。

## T11：提供公平的“只改提示词”对照

**做了什么：**实现prompt_only，沿用原版的维护触发、文件、工具和答题路径，只加强来源、更新、条件、去重及时效提示；不引入CurateMem索引、关系规划或程序删除。

**明确成果：**有一个能复现的对照，用于判断显式维护结构是否比写好提示词有额外价值。短样例8会话维护完成、8/8；历史参考记忆321→256 token（约减少20.2%），平均答题输入约减少5.1%。但调用47→52，维护开销增加，不能宣称总成本降低。

**T15中补充的真实配对：**dev_001原版25/28、prompt_only23/28；dev_002两者28/28。说明不是只展示有利案例，提示词基线也没有稳定显示准确率优势。每用户各一次配对，不能外推总体结论。

**完成边界：**实现、隔离验证和短样例端到端交付完成；正式多用户比较仍待T16。

入口：[T11交付说明](T11.md)。

## T19：可直接拿来讲的真实证据演示

**做了什么：**将课程日期更正、饮食约束、旅行有效期等对话，与原版、prompt_only、CurateMem的实际记忆和答题放在一起；包含错误案例、调用与费用。

**明确成果：**静态演示稿、可分享JSON证据包、零API重建脚本、3分钟讲稿。三个短样例均8/8；最终记忆分别321／256／263 token，调用47／52／70。CurateMem的来源／索引／cursor审计通过，但仍有重复表达，估算费用也高于历史原版。

**完成边界：**这是已交付的静态证据演示，不是交互应用或视频。原版为历史参考，非新同批benchmark；不能据Demo证明CurateMem整体更好或更省钱。

入口：[演示稿](demo/T19_DEMO.md)、[3分钟讲稿](demo/T19_TALK_TRACK.md)、`docs/demo/T19_EVIDENCE.json`。

## T15：已经把什么问题查清了

详见合并后的唯一主报告：[T15开发验证与验收讨论报告](T15.md)。组员不必逐份阅读历史调试文档。

1. **实验可复核：**开发数据检查、两处题目冲突修订、输入／代码hash、费用账本、失败保留、次数／费用停止阈值、全新replay隔离。
2. **基线有实测：**两个用户四次完整原版／prompt_only运行，有准确率、记忆量及费用。
3. **裁判问题有证据：**逐字引用、重复关系格式、语义误判分开定位；程序合法评分不能证明语义可靠。26条局部人工判断、r512的133条断言核对及20/20轮完整人审均已保存；20轮原结论均不通过，更新／到期19轮发现问题，不能用高答题分数代替记忆质量结论。
4. **方法问题可定位：**ReviseMerge暴露“丢弃有效临时事实”“公司更新带入旧岗位／经理”等问题；离线修订后两个隔离阶段通过。固定代码r504完整回归：dev_001为28/28且维护全完成；dev_002为26/28，仍有s07、s11最终维护失败。
5. **成本有边界：**本包累计4525响应／估算$5.9687079，含全部失败与中断，低于已授权$6／5000上限；不是账户账单。开发验收完成后停止付费。
6. **完整检验新机制：**v2.21/r524完整开发回归及36条事实助手审计通过，工作记忆已知噪声为0，暂停与基础排课展示及恢复通过。20/20真实人审已完成，原失败标签不回改；修订课程题单题实测通过，用户条件签收满足。538测试通过、2预期失败。正式八系统实验留T16，本候选不冒充原CurateMem正式效果。

这些工作把数据错误、执行故障、裁判误判和方法局限分开，使问题可以按证据定位。开发评测交付已签收；跨用户可靠性及正式效果仍留后续实验验证。

## T20：个人部分已交付

- [英文报告](REPORT_DRAFT.md)：第5节写明评测指标、判读规则、prompt_only、人工审核、费用和Demo；第6–7节包含开发结果与局限；第9节为Zihan个人贡献声明。
- [8页汇报PPT](archive/demo/T20_C_SLIDES.pptx)：可编辑英文内容，中文讲稿放在每页备注；供全组PPT合并。
- [逐页讲稿与对接说明](archive/demo/T20_C_PRESENTATION.md)：解释每页讲什么、数据从哪里来、可能被问什么，以及哪些正式结果还不能填写。

这部分已经可以交给组员整合，不需要再开展T15付费验证。全组最终报告、正式结果图及最终PPT合并仍依赖T16–T18，不能把个人部分完成写成T20全员完成。

## 最终交付与组内接手事项

T15开发交付已于2026-11-21签收，不再安排无目的的整轮重跑。对接时请先看[C交付说明](C_HANDOFF.md)，细节统一看[T15报告](T15.md)，英文正文使用[REPORT_DRAFT第6节](REPORT_DRAFT.md#6-results)。

| 接手事项 | 已交付 | 后续负责人需要决定 |
|---|---|---|
| 评测与基线 | T10指标、裁判审计；T11 prompt_only；两个开发用户的配对记录 | 正式采用哪些指标、裁判协议与基线 |
| T15候选 | 冻结v2.21/r524、完整运行、逐条审计、课程题单题验证 | 是否进入正式方法比较；不可自动冒充原CurateMem |
| 人工审核 | 20/20完整运行记录，原20条不通过保留；旧133条断言保留 | 无需重填；如需独立盲审，另行制定方案 |
| 数据版本 | 新课程题独立修订记录，旧数据和旧分数未覆盖 | 正式比较统一数据版本；新版全量成绩仍未测 |
| 费用与执行 | 本执行包4525响应、估算$5.9687079，已停止付费 | T16正式方法／消融覆盖、数据与新预算由牵头人安排 |

## 整个项目中你这部分涉及哪些文件

下面按Git中作者为Zihan的提交记录与当前存在的文件整理，表示“你的工作分支新增或修改过”，不表示每行都是你独立原创。共享运行器、数据、方法文件包含队友已有工作；T12–T14的整体实现不能据此归为个人独立成果。实验JSON、HTML和ZIP由程序生成，人工审核CSV由你实际填写，二者分开归类。

最主要的个人交付：T10评测、T11提示词对照、T15开发验证／审计／修复、T19静态Demo，以及T20报告中的评测与开发结果部分。

### 评测、候选与运行集成代码（28个文件）

实现指标、协议、候选维护或接入运行器。

| 文件 | Git记录中的参与方式 |
|---|---|
| [harness/atomic_coverage.py](../harness/atomic_coverage.py) | 新增；后续可能含共同修改 |
| [harness/atomic_memory.py](../harness/atomic_memory.py) | 新增；后续可能含共同修改 |
| [harness/atomic_system.py](../harness/atomic_system.py) | 新增；后续可能含共同修改 |
| [harness/budget.py](../harness/budget.py) | 新增；后续可能含共同修改 |
| [harness/citation_protocol.py](../harness/citation_protocol.py) | 新增；后续可能含共同修改 |
| [harness/deadline_links.py](../harness/deadline_links.py) | 新增；后续可能含共同修改 |
| [harness/evaluate.py](../harness/evaluate.py) | 修改已有共享文件 |
| [harness/history_selection.py](../harness/history_selection.py) | 新增；后续可能含共同修改 |
| [harness/incremental_memory.py](../harness/incremental_memory.py) | 新增；后续可能含共同修改 |
| [harness/item_memory.py](../harness/item_memory.py) | 新增；后续可能含共同修改 |
| [harness/memory_judge.py](../harness/memory_judge.py) | 新增；后续可能含共同修改 |
| [harness/memory_metrics.py](../harness/memory_metrics.py) | 新增；后续可能含共同修改 |
| [harness/prompt_accounting.py](../harness/prompt_accounting.py) | 新增；后续可能含共同修改 |
| [harness/prompt_only.py](../harness/prompt_only.py) | 新增；后续可能含共同修改 |
| [harness/prompts/prompt_only_archive.md](../harness/prompts/prompt_only_archive.md) | 新增；后续可能含共同修改 |
| [harness/prompts/prompt_only_dream.md](../harness/prompts/prompt_only_dream.md) | 新增；后续可能含共同修改 |
| [harness/redundancy_groups.py](../harness/redundancy_groups.py) | 新增；后续可能含共同修改 |
| [harness/retention_guard.py](../harness/retention_guard.py) | 新增；后续可能含共同修改 |
| [harness/revise_evidence.py](../harness/revise_evidence.py) | 新增；后续可能含共同修改 |
| [harness/revise_merge.py](../harness/revise_merge.py) | 修改已有共享文件 |
| [harness/revise_replay.py](../harness/revise_replay.py) | 新增；后续可能含共同修改 |
| [harness/run_batch.py](../harness/run_batch.py) | 修改已有共享文件 |
| [harness/run_user.py](../harness/run_user.py) | 修改已有共享文件 |
| [harness/runtime.py](../harness/runtime.py) | 修改已有共享文件 |
| [harness/source_notes.py](../harness/source_notes.py) | 新增；后续可能含共同修改 |
| [harness/source_proposals.py](../harness/source_proposals.py) | 新增；后续可能含共同修改 |
| [harness/staged_memory_judge.py](../harness/staged_memory_judge.py) | 新增；后续可能含共同修改 |
| [harness/systems.py](../harness/systems.py) | 修改已有共享文件 |

### 复验、审计、证据导出与执行脚本（32个文件）

离线校验、证据生成或有预算约束的执行入口；旧版本脚本保留用于复现，不继续调用。

| 文件 | Git记录中的参与方式 |
|---|---|
| [scripts/audit_judge_citations.py](../scripts/audit_judge_citations.py) | 新增；后续可能含共同修改 |
| [scripts/audit_t15_atomic_run.py](../scripts/audit_t15_atomic_run.py) | 新增；后续可能含共同修改 |
| [scripts/build_t15_bulk_review.py](../scripts/build_t15_bulk_review.py) | 新增；后续可能含共同修改 |
| [scripts/build_t15_review_inventory.py](../scripts/build_t15_review_inventory.py) | 新增；后续可能含共同修改 |
| [scripts/build_t19_demo.py](../scripts/build_t19_demo.py) | 新增；后续可能含共同修改 |
| [scripts/build_t20_presentation.py](../scripts/build_t20_presentation.py) | 本轮新增；零API生成个人PPT及讲稿 |
| [scripts/check_dev_consistency.py](../scripts/check_dev_consistency.py) | 新增；后续可能含共同修改 |
| [scripts/check_t10_acceptance.py](../scripts/check_t10_acceptance.py) | 新增；后续可能含共同修改 |
| [scripts/check_t11_smoke.py](../scripts/check_t11_smoke.py) | 新增；后续可能含共同修改 |
| [scripts/check_t13_handoff.py](../scripts/check_t13_handoff.py) | 新增；后续可能含共同修改 |
| [scripts/check_t15_atomic_targets.py](../scripts/check_t15_atomic_targets.py) | 新增；后续可能含共同修改 |
| [scripts/check_t15_readiness.py](../scripts/check_t15_readiness.py) | 新增；后续可能含共同修改 |
| [scripts/compare_t15_policy.py](../scripts/compare_t15_policy.py) | 新增；后续可能含共同修改 |
| [scripts/export_atomic_diagnostic.py](../scripts/export_atomic_diagnostic.py) | 新增；后续可能含共同修改 |
| [scripts/export_t13_handoff.py](../scripts/export_t13_handoff.py) | 新增；后续可能含共同修改 |
| [scripts/export_t15_atomic_evidence.py](../scripts/export_t15_atomic_evidence.py) | 新增；后续可能含共同修改 |
| [scripts/export_t15_r512.py](../scripts/export_t15_r512.py) | 新增；后续可能含共同修改 |
| [scripts/export_t15_trial.py](../scripts/export_t15_trial.py) | 新增；后续可能含共同修改 |
| [scripts/prepare_item_regression.py](../scripts/prepare_item_regression.py) | 新增；后续可能含共同修改 |
| [scripts/prepare_revise_replay.py](../scripts/prepare_revise_replay.py) | 新增；后续可能含共同修改 |
| [scripts/report_t15_pilot.py](../scripts/report_t15_pilot.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_continuation.py](../scripts/run_t15_continuation.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_deadline_completion.py](../scripts/run_t15_deadline_completion.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_final_continuation.py](../scripts/run_t15_final_continuation.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_final_package.py](../scripts/run_t15_final_package.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_human_followup.py](../scripts/run_t15_human_followup.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_pause_probe.py](../scripts/run_t15_pause_probe.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_v24_package.py](../scripts/run_t15_v24_package.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_v25_package.py](../scripts/run_t15_v25_package.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_v26_package.py](../scripts/run_t15_v26_package.py) | 新增；后续可能含共同修改 |
| [scripts/run_t15_v28_verification.py](../scripts/run_t15_v28_verification.py) | 新增；后续可能含共同修改 |
| [scripts/validate_item_candidate.py](../scripts/validate_item_candidate.py) | 新增；后续可能含共同修改 |

### 测试与固定样例（49个文件）

验证来源、范围、替换、时效、失败处理及评测行为。

| 文件 | Git记录中的参与方式 |
|---|---|
| [tests/fixtures/t10_acceptance.json](../tests/fixtures/t10_acceptance.json) | 新增；后续可能含共同修改 |
| [tests/fixtures/t11_smoke.json](../tests/fixtures/t11_smoke.json) | 新增；后续可能含共同修改 |
| [tests/test_atomic_coverage.py](../tests/test_atomic_coverage.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_d5_failures.py](../tests/test_atomic_d5_failures.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_d6_failures.py](../tests/test_atomic_d6_failures.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_deadline_decomposition.py](../tests/test_atomic_deadline_decomposition.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_memory_v2.py](../tests/test_atomic_memory_v2.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_metadata_recovery.py](../tests/test_atomic_metadata_recovery.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_source_note_proof.py](../tests/test_atomic_source_note_proof.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_source_notes.py](../tests/test_atomic_source_notes.py) | 新增；后续可能含共同修改 |
| [tests/test_atomic_supplement.py](../tests/test_atomic_supplement.py) | 新增；后续可能含共同修改 |
| [tests/test_budget.py](../tests/test_budget.py) | 新增；后续可能含共同修改 |
| [tests/test_calibrated_judge_policy.py](../tests/test_calibrated_judge_policy.py) | 新增；后续可能含共同修改 |
| [tests/test_deadline_fact_lifetime.py](../tests/test_deadline_fact_lifetime.py) | 新增；后续可能含共同修改 |
| [tests/test_deadline_link_pipeline.py](../tests/test_deadline_link_pipeline.py) | 新增；后续可能含共同修改 |
| [tests/test_deadline_links.py](../tests/test_deadline_links.py) | 新增；后续可能含共同修改 |
| [tests/test_dev_temporal_probes.py](../tests/test_dev_temporal_probes.py) | 新增；后续可能含共同修改 |
| [tests/test_evaluate_costs.py](../tests/test_evaluate_costs.py) | 新增；后续可能含共同修改 |
| [tests/test_history_selection.py](../tests/test_history_selection.py) | 新增；后续可能含共同修改 |
| [tests/test_item_atomic_offline.py](../tests/test_item_atomic_offline.py) | 新增；后续可能含共同修改 |
| [tests/test_item_memory.py](../tests/test_item_memory.py) | 新增；后续可能含共同修改 |
| [tests/test_judge_citation_audit.py](../tests/test_judge_citation_audit.py) | 新增；后续可能含共同修改 |
| [tests/test_judge_policy.py](../tests/test_judge_policy.py) | 新增；后续可能含共同修改 |
| [tests/test_memory_metrics.py](../tests/test_memory_metrics.py) | 新增；后续可能含共同修改 |
| [tests/test_prompt_accounting.py](../tests/test_prompt_accounting.py) | 新增；后续可能含共同修改 |
| [tests/test_prompt_only.py](../tests/test_prompt_only.py) | 新增；后续可能含共同修改 |
| [tests/test_redundancy_groups.py](../tests/test_redundancy_groups.py) | 新增；后续可能含共同修改 |
| [tests/test_retention_guard.py](../tests/test_retention_guard.py) | 新增；后续可能含共同修改 |
| [tests/test_revise_evidence.py](../tests/test_revise_evidence.py) | 新增；后续可能含共同修改 |
| [tests/test_revise_execution_scope.py](../tests/test_revise_execution_scope.py) | 新增；后续可能含共同修改 |
| [tests/test_revise_replay.py](../tests/test_revise_replay.py) | 新增；后续可能含共同修改 |
| [tests/test_scoped_judge_policy.py](../tests/test_scoped_judge_policy.py) | 新增；后续可能含共同修改 |
| [tests/test_source_boundaries_v217.py](../tests/test_source_boundaries_v217.py) | 新增；后续可能含共同修改 |
| [tests/test_source_id_protocol.py](../tests/test_source_id_protocol.py) | 新增；后续可能含共同修改 |
| [tests/test_source_partial_repair.py](../tests/test_source_partial_repair.py) | 新增；后续可能含共同修改 |
| [tests/test_source_planned_events.py](../tests/test_source_planned_events.py) | 新增；后续可能含共同修改 |
| [tests/test_source_proposals.py](../tests/test_source_proposals.py) | 新增；后续可能含共同修改 |
| [tests/test_source_state_index.py](../tests/test_source_state_index.py) | 新增；后续可能含共同修改 |
| [tests/test_staged_memory_judge.py](../tests/test_staged_memory_judge.py) | 新增；后续可能含共同修改 |
| [tests/test_t13_handoff_export.py](../tests/test_t13_handoff_export.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_continuation.py](../tests/test_t15_continuation.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_deadline_completion.py](../tests/test_t15_deadline_completion.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_final_package.py](../tests/test_t15_final_package.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_package_gate.py](../tests/test_t15_package_gate.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_policy_comparison.py](../tests/test_t15_policy_comparison.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_review_preservation.py](../tests/test_t15_review_preservation.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_settings.py](../tests/test_t15_settings.py) | 新增；后续可能含共同修改 |
| [tests/test_t15_v28_verification.py](../tests/test_t15_v28_verification.py) | 新增；后续可能含共同修改 |
| [tests/test_t19_demo.py](../tests/test_t19_demo.py) | 新增；后续可能含共同修改 |

### 报告、交接与Demo（12个文件）

最终说明、共享正文修改或演示材料。

| 文件 | Git记录中的参与方式 |
|---|---|
| [docs/C_HANDOFF.md](../docs/C_HANDOFF.md) | 修改已有共享文件 |
| [docs/C_WORK_SUMMARY.md](../docs/C_WORK_SUMMARY.md) | 新增；后续可能含共同修改 |
| [docs/METHOD.md](../docs/METHOD.md) | 修改已有共享文件 |
| [docs/REPORT_DRAFT.md](../docs/REPORT_DRAFT.md) | 修改已有共享文件 |
| [docs/T10.md](../docs/T10.md) | 新增；后续可能含共同修改 |
| [docs/T11.md](../docs/T11.md) | 新增；后续可能含共同修改 |
| [docs/T15.md](../docs/T15.md) | 新增；后续可能含共同修改 |
| [docs/demo/T19_DEMO.md](../docs/demo/T19_DEMO.md) | 新增；后续可能含共同修改 |
| [docs/demo/T19_EVIDENCE.json](../docs/demo/T19_EVIDENCE.json) | 新增；后续可能含共同修改 |
| [docs/demo/T19_TALK_TRACK.md](../docs/demo/T19_TALK_TRACK.md) | 新增；后续可能含共同修改 |
| [docs/archive/demo/T20_C_PRESENTATION.md](../docs/archive/demo/T20_C_PRESENTATION.md) | 本轮新增；个人逐页讲稿及问答 |
| [docs/archive/demo/T20_C_SLIDES.pptx](../docs/archive/demo/T20_C_SLIDES.pptx) | 本轮新增；由构建脚本生成的可编辑个人PPT |

### 开发数据与修订凭据（9个文件）

针对题目／时间／范围的局部修订；不是独立生成整套数据。

| 文件 | Git记录中的参与方式 |
|---|---|
| [data/dev/dev_001.json](../data/dev/dev_001.json) | 修改已有共享文件 |
| [data/dev/dev_002.json](../data/dev/dev_002.json) | 修改已有共享文件 |
| [data/dev/dev_007.json](../data/dev/dev_007.json) | 修改已有共享文件 |
| [data/dev/revisions/20261113_temporal_probes.json](../data/dev/revisions/20261113_temporal_probes.json) | 新增；后续可能含共同修改 |
| [data/dev/revisions/20261115_email_scope.json](../data/dev/revisions/20261115_email_scope.json) | 新增；后续可能含共同修改 |
| [data/dev/revisions/20261121_pause_status_candidate.json](../data/dev/revisions/20261121_pause_status_candidate.json) | 新增；后续可能含共同修改 |
| [data/dev/scripts/dev_001.script.json](../data/dev/scripts/dev_001.script.json) | 修改已有共享文件 |
| [data/dev/scripts/dev_002.script.json](../data/dev/scripts/dev_002.script.json) | 修改已有共享文件 |
| [data/dev/scripts/dev_007.script.json](../data/dev/scripts/dev_007.script.json) | 修改已有共享文件 |

### 其他共享配置、项目入口与生成器（6个文件）

以下也出现在你的Git提交修改记录中，属于对已有项目的集成或局部修订，不能写成独立完成数据生成器。

| 文件 | 参与范围 |
|---|---|
| [.gitattributes](../.gitattributes) | 共享证据文件的Git字节保存规则 |
| [README.md](../README.md) | 个人交付与最新T15入口 |
| [TASKS.md](../TASKS.md) | 任务进度、交付及验收边界 |
| [FINDINGS.md](../FINDINGS.md) | 开发发现、失败与最终结果记录 |
| [gen/render.py](../gen/render.py) | 共享生成流程的局部修改 |
| [gen/script_gen.py](../gen/script_gen.py) | 共享剧本生成流程的局部修改 |

以上合计136个当前存在的实现、脚本、测试、文档、数据或项目配置文件（原133个加本轮3个T20文件），均为“新增或参与修改”的范围；不是136个独立原创或手写文件。PPT为脚本生成的交付文件，下面的批量实验材料另列。

### 实验材料与人工输入（不计作手写代码）

| 入口 | 内容 |
|---|---|
| [artifacts/t15/r524](../artifacts/t15/r524) | 最终完整开发运行、快照、调用账本、36条事实审计及工作记忆检查 |
| [artifacts/t15/human_followup](../artifacts/t15/human_followup) | 冻结／授权、最终签收、费用及修订题真实验证 |
| [20轮已填写CSV](../artifacts/t15/final_verification_package/selected_20_development_reviews.csv) | 你的实际人工审核，保留全部原结论 |
| [human_reviews](../artifacts/t15/final_verification_package/human_reviews) | 原填写文件、导入凭据、分歧分析 |
| [bulk_review.html](../artifacts/t15/final_verification_package/bulk_review.html) | 已载入填写结果的审核页；程序生成 |
| [完整审核材料ZIP](../artifacts/t15/final_verification_package/T15_20轮完整审核材料.zip) | 20轮原文、记忆和运行材料；程序导出 |
| [artifacts/t15](../artifacts/t15) | 较早失败及诊断、数据hash、费用与审计证据，不因最终交付删除 |

### 本次文档清理

删除`artifacts/t15/history/`中四份过时正文（T15、REPORT_DRAFT、C_HANDOFF、RESUME）及对应归档manifest。当前结论已合并到现有交付文档；需要追溯旧文字时查Git提交7a85b98及更早版本。未删除实验原始结果、失败、冻结方案、代码快照、人工标签或费用账本。

现有文档分工固定：`T15.md`讲验收证据；`C_HANDOFF.md`讲如何接手；本文件讲个人成果和文件清单；`REPORT_DRAFT.md`提供英文报告正文。后续不再逐轮新增报告。
