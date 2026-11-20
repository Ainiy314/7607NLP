# C评测交接：统一入口

更新：2026-11-15。当前状态以两份报告为准：

1. [个人任务与成果总览](C_WORK_SUMMARY.md)：T10、T11、T19交付，T15进展，T20初稿及组内讨论事项。
2. [T15开发验证与验收报告](T15.md)：合并数据、基线、裁判、人工核对、方法回归、成本及未解决问题。

## 分工与状态

- Zihan：T10指标、T11 prompt_only、T19静态Demo已交付；参与T15；T20评测材料及讲稿已有初稿。
- Jinyan：T15牵头，T16正式实验、T18图表及自己的报告内容。
- Ruixin：T17错误分析及自己的报告内容。
- T12–T14是方法方交付，C在T15中参与运行、定位和候选修订。

## 当前事实

- 最近完整项目321项测试通过，不等于语义裁判可靠。
- 两用户四次基线运行完成。ReviseMerge r504：dev001为28/28且维护全部完成；dev002为26/28，s07、s11最终维护失败。
- CurateMem有8会话短Demo，长会话和两项消融真实效果证据未补齐。
- T15局部人工判断26条，完整运行审核0次；已有批量表，抽查替代20次要求尚未批准。
- 分阶段候选已产生一份程序合法评分，但仍有人工语义分歧；默认和旧失败结果未改写。
- T15已跟踪批次累计估算$13.5639255，含中断和失败，非账单。
- 正式协议未冻结，T15整体未验收。不自动启动正式测试或新的付费批次。

## 下一步

先与T15牵头人讨论验收边界、人工审核分工和最小方法／消融覆盖，再只补必要证据。开发满分不是结束条件；方法失败可报告，实现故障和证据缺失需单独处理。

原handoff引用的4份T12–T14实现／验收文档在本工作区缺失，不能由摘要冒写原作者验收结论。代码／运行核查见技术附件。

[历史完整handoff](../runs/t15/consolidation/removed_docs/C_HANDOFF_PROGRESS_20261115.md)供追溯，旧“最新”不代表当前状态。原始runs、人工标签、代码和评分未修改。


> dev002 s07/s11 isolated rechecks were accepted, but project-identity merging and abandoned-complaint inference remain semantic caveats. Original r504 scores/failures unchanged; no probe reruns. Current explanation and handoff checklist are consolidated in T15.md section 11.


> Root-cause review is consolidated in T15.md section 12: original user evidence is not wired into the default ReviseMerge guard; binary model validation and whole-batch rollback amplify ambiguity. Proposed next step is versioned evidence wiring with boundary tests, not another paid full run. No architecture changes implemented.


> Email scope audit completed: dev002 c1_p01 asks about a generic client email, while s07:4 scopes the draft request to this project. i20 and all five style-gold checkpoints are broader than the rendered source. T15.md section 15 contains a scoped-question revision proposal; no data/gold/scores changed.


> Data version update: dev002 email scope corrected in the probe, i20/script and five checkpoint style golds; dialogue unchanged. Revision: data/dev/revisions/20261115_email_scope.json. Old runs remain bound to old hashes and scores; do not bypass hash checks to reuse them. See T15.md section 16. Consistency checks pass; suite 299 passed; no API calls.


> Revised c1_p01 diagnostic passed using the saved evidence-v1 s07 memory only: one response, A, USD0.0008676 estimate. Source/data hashes checked; no old-score edits, no full rerun. See T15.md section 17.


> Minimal revised-data evidence regression prepared: one dev002/revise_merge_evidence/r505 task, 17 sessions/5 checkpoints/28 probes. Fixed technical/target gates and no-auto-rerun rule, proposed USD1.50/350 responses. Preview only, no API calls. T15.md section 18 and evidence_regression_r505/acceptance_criteria.json are the execution review basis, not formal protocol freeze.


> r505 single trial ended at the predeclared cost threshold: 14/17 sessions, 3/5 checkpoints, 17/28 answers saved; USD1.5034488 estimate, 222 responses, no result.json. Classification: incomplete. s07/s11 target snapshots improved; five final maintenance failures and two guard length truncations retained. No automatic rerun. Current analysis and cost breakdown are in T15.md section 19.


> Latest complete run: r507, same code/data/acceptance goals, 9/28; 17 sessions fully executed. Fourteen maintenance failures, memory frozen at s04/cursor4; target gate failed. R506 interruption and r507 together used USD2.7063399/410 responses within the original USD4/700 authorization. No new runs. T15.md section 20 has the complete negative result and architecture diagnosis.


> New opt-in candidate revise_merge_items implemented: source-typed assertions, per-item pending/commit journal, conservative contiguous cursor and deterministic publication. 313 tests pass. A synthetic smoke with an explicitly seeded pending item committed later residence/class updates (4 responses, USD0.0016431); not full acceptance. No full run launched. T15.md section 21 has current scope and limitations.

> Bounded archive/evidence validation completed: 10 cases plus 2 planned sequential updates, 19 responses, USD0.0515382. Zero false commits in 4 fixed negatives; natural email pending did not block later residence/class. Standalone class failed schema (scope=null), so gates NOT all passed. Do not launch full regression; next isolate the proposal field contract. Details: T15.md section 22.

> Proposal field contract clarified only; null/blank validation preserved. 321 tests pass. Original class case passed in a fresh workspace, 2 responses, USD0.0095013; scope remained personal and s11:4 was cited. Prior failed case unchanged, no full regression. T15.md section 23.

> r509 offline proposal frozen for dev002/revise_merge_items only: 17 sessions/5 checkpoints/28 probes. Estimated scenarios USD3.20/8.53/17.81; proposed stop USD25/1200 responses is NOT authorized. Zero paid calls; runtime output absent. Manifest verification required before any launch. T15.md section 24 and item_regression_r509/ are current plan.

> User approved USD25/1200 responses. r509 launched once after frozen preflight; hidden durable supervisor, no automatic restart. Currently running; final acceptance and costs pending. T15.md section 25 supersedes section 24 preparation status, frozen proposal left unchanged.

> r509 completed: 17 sessions/5 checkpoints/28 answers, 24 correct, 309 responses, no API failures, USD2.0952405. Technical gate passed; semantic/target gates failed (Saturday lesson omitted twice, stale parallel keys, 54 pending including 36 truncations). Assistant audited all 73 commits: 58 supported-at-commit, 2 scope expansions, 13 uncertain; not independent human review. No new calls/reruns. T15.md section 25 is current; cumulative USD13.5639255.


## Archived before r514


## 最新验证结论（2026-11-21）

**T15候选仍未通过；已按授权跑完v2.8整轮，而非中途失败退出。** 仅dev_002，17会话／83条用户消息／5检查点／28题／22快照；494.7秒，357次响应，API失败0；未计缓存估算$0.4021647，缓存调整估算$0.278016732，非账单。成绩**24/28**（上一完整r512为26/28），普通条目失败只记录继续，代码、数据、题目和验收标准全程不变。依据见[r513完整交付](../artifacts/t15/r513/delivery.json)、[逐项审计](../artifacts/t15/r513/semantic_audit.json)和[根因](../artifacts/t15/r513/root_causes.json)。

| 检查 | 真实结果及原因 |
|---|---|
| 完整执行、费用、来源清单 | 通过；原授权包累计1006次响应／$0.984642，未触及$5／1400次；项目累计估算$14.7485982 |
| 争议不阻断后续更新 | 通过；待审从第6段开始保留，后续公司、经理、工具、饮食及跑步更新继续完成 |
| 原项目截止日 | 未通过；初始日期与“摘要标出日期”的要求混写，被复核拒绝；没有后续语义修复，导致更正时找不到已提交的旧日期身份 |
| 课程更新 | 未通过；周五变更只保存在投诉邮件任务里，覆盖检查误称完整，当前课程字段仍是周一；c2_p03因此答错 |
| 当前住处 | 未通过；“几周后准备搬家”误写进当前住处字段，覆盖大埔；c5_p05答错 |
| 课程暂停、跑步伤情、旅行到期 | 通过目标检查；另用完成日志的副本离线验证12月10日仍暂停、11日恢复周六基础课程，无新增调用 |
| c3_p01旧课程题 | 原题只有星期选项，无法表达暂停；维持原成绩，不删除题目、不重评分。用户选定的“当前状态／暂停至12月10日”仍只是修订草案 |
| 提交质量 | 137条提交经助手逐项核对：133有依据、1当前状态字段错误、3模态／引用／类型待核；另4条提案、2个来源组待审。不能宣称零错误 |

**结论：拦住部分错误已经有效，但“拒绝后补出正确事实”及“将文字中的更新投影到正确字段”仍不可靠。** 答题成绩不是唯一门槛：即使某题碰巧从任务文字答对，当前字段未更新也不能算该更新目标通过。待审数量下降也不代表误提交为零。

**后续真实诊断与离线修订（2026-11-21）**：用户批准原金额总上限$5不变、响应总上限改为1800的连续执行包。第一轮v2.10处理17条原文，79响应／$0.0581433，41提交均经助手核对有据；漏填必填元数据和泛指请求词面误拦导致未通过。按授权离线修订后，第二轮v2.11完成17条，71响应／$0.0565734，33提交核对有据；课程、住处、过敏引用和权限措辞目标保持正确，但日期被复核误判为摘要指令，日期事实与“标出日期”的要求又没有完整分开，截止日目标和来源覆盖未通过。两轮失败均保留，[证据与结论](../artifacts/t15/final_verification_package/delivery.json)可查；完整回归没有启动。

审计工具也纠正了一处误拦：原检查只接受task_requirement下的may wording，却错拒task_input下同义的can wording；原判断已存档，按既定“不能把允许扩大为要求”的标准修正检查，未改模型输出或整体失败结论。

**v2.12仅完成离线修订与冻结**：日期用独立项目身份，拆分时保留“摘要标出日期”的原要求；保留已有正确任务输入，避免机械重复。必填元数据遗漏最多补问模型一次，不能由程序猜true或补空值，原条目不重写；所有提案仍独立内容复核。493项测试通过、2项旧版预期失败，新版本尚无真实调用，不宣称验收通过。已冻结[4条原文的最小截止日验证＋通过后完整回归方案](../artifacts/t15/v212_completion/plan.json)：拟从余额重分配最多$3.60／640响应，计入历史最多$4.6993587／1796响应，不增加$5／1800总上限。原包明确不允许第三轮，因此范围调整待用户确认，不自动调用。当前累计已用1156响应／$1.0993587；项目累计估算$14.8633149，非账单。

用户已完成r512的133条断言审核：132有依据、1错误，5条年份经明确确认由上下文补足；原始填写文件保留，不要求重填。这不是新r513的人审，也不自动替代20次完整运行审核；完整运行签字仍0／20，最终方法覆盖仍需确认。**T13包不是本次候选验证的前置条件**；仅复用队友实验或统一比较时需要其原始证据。本轮授权已执行结束，不自动追加付费试验。

