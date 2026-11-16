# Current delivery status (2026-11-12)

交接入口已更新为 [ZIHAN_HANDOFF.md](C_HANDOFF)。交接前已补批量 dry-run/交错排序、方法英文初稿和本地打包工具。本轮不再调用 API；T12 长会话验收与 T15 完整试跑仍待与 Zihan 的 T10/T11 联调，不标记完成。请先读新入口，勿按历史句柄重启付费任务。

T14 最新状态：两项消融实现和本地验证完成，见 [T14_ACCEPTANCE.md](T14_ACCEPTANCE.md)。系统名为 revise_merge_overwrite、curate_mem_no_selection；无新增付费调用。正式模型效果比较留 T15，未启动。下方 T13 交付时的“T14未开始”仅为历史状态。

T13 delivered (2026-11-12): implementation and development functional regression complete; latest local suite 91 passed. All 19/17 sessions completed; probes 26/28 and 28/28; source/index audits errors=[]. Known semantic defects and a dataset inconsistency remain disclosed in docs/T13_REVIEW.md. See docs/T13_ACCEPTANCE.md. No additional paid calls; T14 and formal test-set experiments not started.

The following is historical. Old statuses, process handles, and pending instructions are superseded. Do not rerun account checks or paid audits for T13.

---

﻿# 最新续接入口：2026-11-12 存档，用户要求明天充值后继续

- T13未完成；目前60项本地测试通过，compileall通过。用户要求今天存档并停止，明天给DeepSeek账户充值后继续。
- 当前无活跃模型进程。HTTP402余额不足阻塞真实验收；不要自动重跑，不要把失败开发集结果计为方法质量。
- 明天先读本入口及docs/T13_ACCEPTANCE.md，确认充值后用一次小调用验证账户，然后用新输出目录复验。
- 优先顺序：生活r9独立语义审计→隔离恢复（跨属性逐target改写、snake_case检索/路由）→修复后完整开发集回归与全部检查点语义/来源/日期审计→更新TASKS/FINDINGS及验收结论。全部通过后才能标记T13完成；不进入测试集/T14。
- 关键证据：生活runs/curate_mem/dev_sample_01/r9（8/8，来源审计正常，独立语义审计被402中断）；工作dev_sample_02/r4（7/7，独立语义审计无问题）；开发dev_001/dev_002 r102均不合格，含402；runs/recover_dev002_01尚未恢复成功。
- 关键脚本：scripts/check_saved_curate_recovery.py、audit_curate_semantics.py、audit_curate_run.py。隔离恢复不改原运行，不替代原始benchmark结果。
- 最新代码已实现：旧记忆字段/日期导入、未来事件提前可见、完整user证据校验、跨会话失败反馈、不同条件保守scope、经理归属、snake_case分词、跨属性逐target改写、逐调用账本和402即时停止。最新版跨属性及snake_case修复仍缺真实模型验收。
- 项目D:\7607NLP，解释器.venv\Scripts\python.exe；网络设置见README。API配置仍在本机原位置，禁止打印或提交key。
- 本次ZIP包含代码/文档/数据和可读验收产物，排除API配置、会话数据库、虚拟环境、nanobot克隆、Git元数据。是工作快照，不是独立恢复全部环境的磁盘备份。保留原目录和所有旧存档，不commit/push，不变更原已暂存PDF。

---
# 明天接着做：2026-11-11 进度存档

## 当前状态

- 用户：Jinyan Shen。以 `7607NLP.pdf` 第 8 页最新分工为准：负责方法 T12/T13、消融 T14、主实验和画图；Zihan 负责指标、prompt-only 和 Demo。
- 工作根目录 `D:\7607NLP`，解释器 `.venv\Scripts\python.exe`（Python 3.14.10），nanobot 固定 `5c72ced2feb3b4569cfea1e36c5159114ebadb50`。
- T12 ReviseMerge 短样例生产回归通过，仍缺开发集与完整语义审计。T13 curate_mem 已注册，但多会话验收尚未通过。T14 未开始，不能进入正式测试集实验。
- 最新本地测试：43 passed。最新两项修复（employment 属性归一化、语义校验传入已验证用户引文）尚未模型回归。
- 最新代码、实验日志和文档均在本地；未提交 Git commit。用户原有 TASKS 分工修改与已暂存 PDF 均保留，不自动覆盖或重新暂存。

## 明天第一件事

先阅读本文件和 `docs/T13_IMPLEMENTATION.md` 第七步，然后验证当前代码，不要重做环境或旧修复。

```powershell
cd D:\7607NLP
$env:NO_PROXY = (@($env:NO_PROXY, 'api.deepseek.com') | Where-Object { $_ }) -join ','
$env:TIKTOKEN_CACHE_DIR = Join-Path $env:TEMP 'data-gym-cache'
.\.venv\Scripts\python.exe -m pytest tests -q --basetemp runs/pytest_resume_check -o asyncio_default_fixture_loop_scope=function
# 需付费模型调用；确认 replay 3 目录尚不存在后执行，不使用 --overwrite
.\.venv\Scripts\python.exe -m harness.run_user --user data/samples/dev_sample_01.json --system curate_mem --replay 3
```

检查所有会话是否维护完成、索引/nanobot cursor 是否到最后、候选 fallback 与重建次数、两检查点答案、最终来源及日期。所有调用与重试都要计成本。失败时保留证据，先定位，不靠放宽校验让结果通过。

## 最新证据与已知问题

- `runs/curate_mem/dev_sample_01/r2/`：360.4 秒，5/8 正确，无网络失败，s01–s04 完成，s05–s08 拒绝，cursor 停在 4。
- 原因之一：occupation 与 employer 不共享词，旧公司没被检索。最新 `attribute_key` 已归一为 employment，新增测试。
- 原因之二：候选引文中的 “new team is great” 确实来自用户，但 archive 摘要没保留，judge 误报无来源。最新 `validate_edit` 可接收 verified source_evidence，CurateMem 已传入；不代表任何候选推断都正确。
- 互补合并已改为保守保留旧/新值与条件。语义拒绝后最多一次重建，携带拒绝原因，从已提交状态重做，不能重复写相同坏 replacement。
- 已有记忆初始化仍不支持（拒绝覆盖非空未索引记忆）；项目路由与主体匹配为有限规则；日期是否由证据支持仍需核对；真实到期/恢复组合尚未充分验证。候选 fallback 恢复有本地测试，未完整模型验证。
- FactIndex 的 journal 仅提供单进程恢复一致性，不承诺并发原子性或断电持久性。

## 关键文件

- 生产集成：`harness/curate_mem.py`；T12：`harness/revise_merge.py`。
- 候选：`harness/candidate_archive.py`、`harness/facts.py`。
- 索引/事务：`harness/fact_index.py`、`harness/indexed_memory.py`；关系应用：`harness/fact_updates.py`。
- 测试：`tests/`；工作记录：FINDINGS F16–F27、`docs/T12_IMPLEMENTATION.md`、`docs/T13_IMPLEMENTATION.md`。
- 较早 ReviseMerge r4 为 8/8、零计划回退，不可与 CurateMem 不同版本/replay 直接比较。

## 存档说明

本次保存代码/文档快照及可读实验产物到 `runs/checkpoints/` 下 ZIP。排除 API 配置、会话数据库、虚拟环境、nanobot 克隆和 Git 元数据。ZIP 不是可独立恢复依赖的完整磁盘备份；本地原目录保持原样。不记录 key、不推送远端。本存档之后停止实验，等待用户明天继续。

## 续接验证（2026-11-11）
- 本地测试再次通过：43 passed。
- 沙箱 replay 3 连续连接失败，已中止并保留产物；不作为效果结果。
- 沙箱外 replay 4 完整结束：320.5 秒，s01–s08 全部 Dream completed，两个检查点共 8/8 正确，各 ledger 阶段 failed_calls=0，索引 cursor=8。证据：runs/curate_mem/dev_sample_01/r4/。
- 尚不能标记 T13 完成：最终 USER.md 同时保留 vegetarian 的 meal planning need 与新 pescatarian dietary preference，姐姐 visiting this weekend 未显示有效期，需要继续审计来源、日期及跨属性过时条件。短样例正确率不代表记忆语义全部正确。
- 下一步：审计 r4 候选/索引来源与日期、重建原因及 nanobot cursor，修复跨属性过时条件，再做到期/恢复场景和开发集验证；不进入正式测试集。

## 条件检索与语义审计修复（2026-11-11）
- r4 审计发现 cursor 5/6 各有一次语义拒绝后重建；最终索引 cursor=8。cursor 6 重建虽清理两个旧饮食事实，仍漏掉 meal planning need 的 vegetarian 条件，校验误接受。因此 8/8 不能作为完整语义验收。
- related_entries 现将条件纳入检索；关系提示要求跨属性检查所有检索到的过时约束并保留独立需求；语义校验要求审计未改动条目中的过时条件。新增跨属性条件检索与主体隔离测试，44 passed。新提示尚未模型回归。
- 姐姐 visiting this weekend 的索引有效期为 null，来源引文未包含日期；现有提取提示未传入时间上下文，不能可靠解析相对日期。下一步应提供真实来源时间上下文并验证日期蕴含，不能从 benchmark items/gold 推出有效期。
- 尚待：新修复模型回归、相对日期上下文与校验、nanobot cursor 核对、到期/恢复场景和开发集验证。T13 仍未完成。

## replay 5 回归结果（2026-11-11）
- 45 项本地测试通过。时间上下文已接入真实来源，未使用金标准计算日期。
- r5 s01–s03 完成；s04 两次发布未通过，s05 再处理 cursor4 仍未通过，cursor 停在3。为避免对相同失败继续付费，已中止，保留全部产物，不报告准确率。
- 审计 feedback 包括 Dream canonical files 不一致/未完成，以及 complement has differing validity; use scope；未到语义校验，不可归因于 judge 拒绝。尚未验证 s05 来访到期和 s06 饮食修复。
- 下一步先诊断 canonical Dream 写入失败以及永久事实 valid_from 不同引发的 complement 冲突；新失败不应通过放宽一致性检查处理。需补充第二次失败原因持久化，当前 publish_with_repair 只在下一次 build 记录上一轮反馈。

## 发布失败与日期冲突诊断改进（2026-11-11）
- r5 后续日志确认一次语义拒绝：模型将课堂更正消息时间推断为 valid_from，另有花生规则范围扩大；此前“未到语义校验”的描述仅适用于更早尝试，不适用于整次运行。
- 候选提取及 replacement 提示明确：长期事实/更正不以消息时间自动设生效日；只有用户给出的日期或明确短期区间可设边界。关系提示明确有效期不同用 scope，保留 complement 的拒绝边界。
- 发布失败现在记录 completed、differing_files、expected/actual 完整文件；每次失败（包括第二次）记录反馈，Dream 响应也单独保存。不放宽精确文件一致性检查，不把尚未观察到的文件差异归因于换行。
- 新增发布漂移回滚测试，覆盖差异证据、跳过语义校验及 cursor/文件恢复。46 passed。新提示尚未模型回归；下一步用新 replay 验证 s04，并根据具体文件差异诊断发布失败，随后继续来访有效期和饮食条件回归。

## replay 6：候选缺失阻塞（2026-11-11）
- r6 s01 完成，s02 两次语义拒绝，cursor仍为1。新诊断确认 completed=true、differing_files=[]，文件发布一致；拒绝原因是候选遗漏周二晚餐需快速准备。随后中止，未完成结果，不报告准确率。
- 原有重建重复使用遗漏候选，无法补回来源事实。现反馈重建在有 source_messages 时增加一次带拒绝理由的候选重提取，仍验证真实用户引文/schema，失败保留cursor；recovered审计追加、不改history。额外调用计candidate_recover。
- 候选提示强调同轮独立条件/日程后果不得遗漏；恢复测试检查原始来源及反馈均传入。46 passed，新改动尚未模型回归。
- r6 中断同样暴露 ledger 仅正常退出写入的问题，既有中止运行成本不能宣称完整；逐调用持久化仍待修复。下一步先验证重提取与第二次重建端到端，再重新做多会话回归。

## 候选恢复真实检查与费用持久化（2026-11-11）
- 新增 scripts/check_candidate_recovery.py，读取 r6 cursor2 已保存真实 source_messages，带拒绝反馈调用 recover_candidates，不读取 items/gold。runs/recovery_check_01/recovered.json 显示4条合法候选，包括独立 Tuesday evening dinner requirement=needs something quick，引用原句 so that night needs something quick；长期事实日期均null。
- 此检查只证明带反馈的真实重提取能补回遗漏，不证明整次 publish_with_repair、多会话及到期链路已通过。完整回归仍待完成。
- runtime.install_ledger 可接输出路径，run_user 每次观察到模型响应即追加 ledger.jsonl，正常结束仍输出汇总。已观察调用在中断前保留；未返回的在途调用仍可能无法记账，不承诺断电持久性。无法追补旧中断运行丢失的账本。
- 新增成功/失败调用逐条落盘测试；47 passed。下一步跑新的短样例 replay 验证整次拒绝后恢复、cursor同步、来访到期与旧饮食条件清理。

## replay 7 完整回归（2026-11-11）
- 完整运行376.5秒，两个检查点8/8正确，各阶段failed_calls=0；索引cursor=8。s05两次发布失败（有效期冲突、雇主/职位字段语义拒绝），s06恢复cursor5并完成cursor6，最终维护追平。
- candidate_recover调用1次，逐调用ledger已持久化；所有重试/恢复调用包含于账本。证据runs/curate_mem/dev_sample_01/r7/。
- 最终无vegetarian旧约束，姐姐来访及相关临时餐食均记录2026-09-26至27并在最终活跃记忆移除；姐姐vegan偏好保留。会议出差valid_until=2026-10-09。
- 仍发现语义缺陷：最终data analyst职位丢失，校验曾错误拒绝data analyst at Harbour Robotics的组合表达，随后接受仅Harbour Robotics；属性标签是自由文本，不能为规范字段而删除支持的角色。已加强校验提示明确雇主变化不撤销职位、合法组合表达可保留，新提示未模型回归。
- 因职位丢失，本轮不能作为T13完整语义验收通过。另需检查未来事件valid_from导致事件前无法检索，以及真实恢复/开发集验证。47项本地测试通过。

## 雇主/职位配对模型检查（2026-11-11）
- 新增 scripts/check_employment_guard.py，使用r7真实cursor5候选来源、history和s04记忆，以及保存的失败publication作为基础构造仅职位保留/删除不同的配对检查，不读items/gold。
- runs/employment_guard_01/result.json：preserved_role=true，lost_role=false；新校验接受data analyst at Harbour Robotics组合表达，拒绝仅Harbour Robotics丢失旧角色。两次调用ledger完整保存。只证明本对照有效，不是多会话验收。
- 本地47项测试通过。仍待新完整回归、未来事件在发生前的检索策略、恢复/开发集验收。T13不标记完成。

## 持续完成T13（2026-11-12，进行中）
- 用户已授权持续工作直至T13完成，当前goal保持active；不能把已有测试通过等同完整验收。
- 新增initialize_existing逐行保留旧记忆，明确legacy_file来源与未验证主体；空/旧索引初始化cursor使用nanobot已有cursor。未来事实在开始前显示upcoming/not yet in effect，截止后删除；新增初始化与未来事件生命周期测试。
- 生活样例r8完整369.9秒，8/8正确、职位保留、饮食更新与来访过期正常。audit_curate_run.py来源逐条校验及index/Dream/archive三个cursor一致，79calls/0failed、2次候选恢复、2次拒绝尝试均计账。证据runs/curate_mem/dev_sample_01/r8/audit.json。
- 工作样例r1与开发集r100暴露不同条件的complement扁平拼接破坏默认/例外；已停止旧版本运行并保留逐调用ledger，不能报告其准确率。现对complement不同attribute/conditions/validity强制保守scope，记录applied_relation，不放宽语义检查。新增默认Python/统计图R作用域测试，50passed。
- validate_edit增加8192输出预算和原始响应/finish审计，便于区分截断与语义拒绝。此改动不在早启动r8/r1/r100进程中。
- 正在跑工作样例r2；随后/并行用dev_001/dev_002 r101验证新版本。旧版本r100已停止（批处理报告两个进程退出），不复用/覆盖旧目录。
- 待完成：新版本工作样例与开发集语义审计、组合恢复验收、初始化策略和已知限制写入METHOD/README/TASKS及最终验收报告。不得进入测试集或T14。

## 最新验收与运行状态（2026-11-12）
- 当前goal active，用户要求一直工作至T13完成。不能仅完成局部回归就结束。
- 52项测试通过。新增组合恢复测试：中断Dream journal→重启恢复→同步nanobot cursor→回答前到期刷新；新增经理关系归一测试，旧Daniel主体relationship与新user主体manager现统一owner=user，第三方个人偏好不改主体。
- 工作样例r2前3会话通过；cursor4旧Daniel Wong关系主体不同导致检索不到，连续拒绝，至s05后中止。已新增经理关系索引归一及提取提示，过滤已完成的一次性任务提示；新工作样例r3正在运行。
- dev_001/dev_002 r101仍运行（批处理session16720），截至最近均到s04，尚未生成最终结果。这两轮包含scope保守分开修复，但不含刚新增经理归一/过滤完成任务提示。需保留版本区别。
- 生活样例r8已通过来源/cursor自动审计，8/8，最终职位正确；源码audit脚本scripts/audit_curate_run.py可对完成运行检查并写audit.json。
- 后续：等待r3与r101，审计记忆语义、来源日期/路由与成本，必要时针对失败修复后复验；整理METHOD/README/TASKS及T13验收报告，再实际完成goal。不要将未结束进程或旧版本结果宣称通过。

## 全部用户证据修复与继续工作（2026-11-12）
- goal仍active，T13未完成。用户要求持续推进，无需再询问是否继续。
- r101 dev001 cursor5拒绝声称十分钟/three-beat无来源，但原始user turn2和turn6明确支持；原candidate quote截短导致judge依据不全。现validate传入source_messages中全部真实user轮次（旧日志无完整source时回退候选引文），保留timestamp与轮次，不传金标准。候选恢复max_tokens提升16384，因两次finish不完整。
- 这些最新修复未在正在跑的旧进程生效。当前工作样例r3进程session55414；dev_001/dev_002 r101批处理session16720（检查runs/_logs/curate_mem__dev_001__r101.log等）。r3包含经理归一/过滤完成任务，不含全部用户证据修复。r101不含经理归一/全部用户证据修复。
- 最新本地52passed。下一步首先检查这些进程进度和最新错误，不要覆盖运行目录；针对dev001 cursor5做配对/真实语义重验或新版本回归，最终必须完成工作样例及开发集语义、来源/日期、成本审计。不能只凭8/8标记完成。
- docs/T13_ACCEPTANCE.md已建验收矩阵，尚在进行中。METHOD/README/TASKS最终状态尚未更新。目标达成后才update_goal complete。

## 工作样例完整通过与剩余长会话（2026-11-12）
- dev_sample_02 r4完整261.6秒，7/7正确，6会话维护完成，cursor=6，57calls/0failed，1次候选恢复/1次拒绝均记账，自动来源审计errors=[]。经理Priya替换Daniel、默认Python/统计图R例外、休假到期正常。候选仍保留无关食物偏好与历史截止日期描述，不能宣称零噪声/最佳压缩。
- 路由审计发现TramTrack beta deadline仍在USER；已将deadline/beta/release加入MEMORY规则，新增断言。53passed。此路由及跨会话persisted failure新修复不在r4/r102现有进程中。
- dev001 r102进程session30444仍运行，包含完整user证据、经理归一和默认/例外语义规则；dev002 r101旧进程在批处理session16720仍运行，cursor8反复丢失deadline summary偏好，旧候选恢复输出不完整。
- 新增previous_failure从audit读取同cursor最后拒绝原因，后续会话不再清空反馈，publish_with_repair接受initial_feedback；测试覆盖不同cursor隔离及从已提交状态成功继续。新修复需模型回归。
- 当前完整通过证据：生活r8(8/8)、工作r4(7/7)，本地53项。T13仍需长会话开发集完成和语义审计、最终文档更新，goal保持active。

## 当前运行句柄（2026-11-12）
- dev001 r102仍活跃：session30444，目前s04 completed；下一步先poll，不可因超时认定终止。该运行早于persisted failure和deadline路由改动。
- dev002 r101已停止；新dev002 r102进程session78313，包含当前最新修复（完整user证据、16384候选恢复预算、经理归一、默认/例外语义、persisted failure、deadline路由）。
- 工作r4及生活r8均已完整结束并通过来源审计。工作r3/r2旧运行已停止。下一轮先等r102具体进展并检查失败，不要重复启动同目录。
- 仍未完成最终验收，不能update_goal complete；需长会话结果/审计与README/METHOD/TASKS更新。用户无需手动继续，goal自动持续。

## 初始化完整性与独立语义审计（2026-11-12）
- 上一goal turn为progress：补齐旧记忆canonical字段解析（主体/属性/条件/有效期），旧雇主可检索更正，已有临时事实导入后仍按期过期；未结构化文本仍不猜归属。新增测试，当前56passed。
- 新增test_curate_pipeline实际调用CurateMem.after_session，替身provider/Dream验证完整user证据（不含assistant）传入guard、提交和两个cursor同步。先前测试失败是测试解析提示JSON位置错误，已修复，生产流程不受此测试错误影响。
- README和METHOD已补当前实现、使用/审计命令与限制。audit_curate_run.py增加按config/prices.json峰值配置计算的总成本估计（非实际扣款）：生活r8无缓存0.114467、含缓存0.090608；工作r4无缓存0.082573、含缓存0.067558。
- 新增scripts/audit_curate_semantics.py独立对照全部checkpoint原始对话，输入不含items/gold/probes，单独ledger不混入实验成本。工作r4审计runs/semantic_work_01/audit.json两个checkpoint均issues=[]。生活r8审计runs/semantic_life_01正在运行。
- dev001 r102(session30444)到s07completed、c1 5/5；dev002 r102(session78313)到s05completed。两个仍活跃，不要因观察超时重启。
- T13仍待两名长会话结束和语义/来源/日期审计，最终更新T13_ACCEPTANCE/TASKS/FINDINGS；goal保持active，不可仅凭样例完成。
- 生活语义审计进程session39512已启动；输出runs/semantic_life_01。下一轮先poll该句柄及dev001session30444/dev002session78313。docs/T13_ACCEPTANCE.md已更新工作r4及56项测试，仍明确进行中。

## 生活语义审计问题与职位范围修复（2026-11-12）
- runs/semantic_life_01/audit.json对r8两个checkpoint均标记同一问题：旧公司职位不能直接绑定到新公司。虽然旧role必须保留，新雇主消息并未确认该公司岗位。此前配对模型检查接受该组合，独立审计提供了更严格的证据边界；不能将r8称为完整语义无问题。
- 新replacement/guard提示保留last-stated role及原公司历史范围，新公司岗位未确认，不丢旧职位，也不声称新公司同岗位。check_employment_guard配对脚本改用历史职位范围表示；先前employment_guard_01是旧语义，不能作为新规则验收。
- 当前56项本地通过，新生活完整r9进程session39639正在运行。dev001r102(session30444)仍到s09，dev002r102(session78313)到s06；这两进程不含刚修改的职位范围提示，需按实际是否涉及该规则记录版本影响。
- 下一步待r9后跑独立语义审计，同时继续两名开发集；不要以答题全对替代全语义验收。

## snake_case检索缺口（2026-11-12）
- dev002r102 cursor7搬家更新再次拒绝，已定位真正根因：words用\\w+，home_location是单token，无法匹配旧location；同理project_deadline未路由MEMORY。现CurateMem本地words先将下划线变空格，避免影响T12原逻辑，新增检索/路由测试。57passed。
- 此修复不在运行中的r102/r9进程生效。需要针对已有真实archive做恢复验收或最新版本回归，不能把旧失败当成修复已验证。
- 当前仍运行：dev001r102 session30444、dev002r102 session78313、生活r9 session39639。不要覆盖目录。生活旧r8独立审计指出角色绑定新公司不支持，r9包含last-stated历史角色提示，审计需重跑。

## 下轮需要处理的结构问题（2026-11-12）
- dev001r102 cursor10校验拒绝：更正跑步日时删除了短途旅行带跑步装备的独立需求，未将旧Tue/Sat条件更新为Mon/Wed。当前refine/supersede把多个target压成单个incoming属性的replacement，可能丢失不同属性的独立事实；只加提示/重跑不足以解决。
- 建议下一步从当前源码核对：对于不同属性target，逐target改写并保留其属性/主体/独立内容，再单独加入incoming；同属性真正supersede才替换原主事实。所有改写仍受来源/全局语义校验保护，不硬拼旧值造成过时冲突。需要有针对性的多属性条件更新测试及模型复验。
- 当前仍活跃3任务：dev001r102 session30444到s10拒绝/c2 4/6，dev002r102 session78313到s08拒绝，生活r9 session39639到s04completed。不要对超时进程重复启动。尚未完成T13。

## API余额阻塞与最终离线检查（2026-11-12）
- 本goal turn为progress：完成跨属性逐target改写，保留不同target的attribute/id/独立内容及来源，再处理同属性主更新；新增跑步日/旅行packing条件测试，避免将多个独立事实压成一条而丢失需求。
- 新增scripts/check_saved_curate_recovery.py，在停止运行的隔离副本重放未处理archive，不重新ingest，不覆盖原始失败结果。runs/recover_dev002_01 before=7 after=7 archived=11，调用在rewrite/candidate_recover遇HTTP402，未通过恢复验收。
- 真实外部阻塞已确认：runs/semantic_life_02/response.json为finish=error，raw=Insufficient Balance，ledger.error_status=402。已通过async question通知用户需充值；不要显示或要求粘贴key。
- dev001r102(session30444)和dev002r102(session78313)均已正常结束（余额失败前尚有程序拒绝，余额失败后产生无效unparsed probes），不再有活跃进程。dev001 indexcursor9/archive19，dev002 indexcursor6/archive17。自动audit.json明确不符合验收，不能报告这两轮准确率作为方法质量。
- 生活r9完整487.8秒8/8，cursor7/archive7（s08没有新归档，不需强制等于8）；101calls/0failed，4recover/4rejected，来源审计errors=[]，最终旧职位明确last-stated at Northwind/new role not reconfirmed。独立语义审计runs/semantic_life_02被402拒绝，尚未通过。
- runtime现在记录provider_error.json并在run_user setup/维护/checkpoint/answer边界raise_if_unavailable停止402运行；新test_runtime覆盖。audit_curate_run拒绝含402结果。最新全套59passed，compileall通过。
- docs/T13_ACCEPTANCE.md更新为未完成/余额阻塞；TASKS仍不得标记完成。goal保持active（这是余额阻塞首次goal turn，不可提前blocked）。充值后需验证最新逐target重写、snake_case修复、生活独立审计、开发集完整回归与语义审计；避免无意义重复付费重跑，优先恢复隔离副本定位。

## 余额阻塞第二个goal turn（2026-11-12）
- 上一turn为progress。当前外部阻塞仍是DeepSeek402余额不足，尚无用户充值通知；没有再次发起付费请求。
- 本turn补齐内部调用边界：CurateMem候选恢复/改写/compact/Dream、共享request_plan及validate_edit在402后立即raise_if_unavailable，避免在维护内部进入语义重试。IndexedMemory的BaseException回滚仍生效。
- 新测试确认request_plan余额失败只调用一次、不做语义repair。60passed，compileall通过。真实模型剩余验收仍不能离线替代。
- 所有先前运行均终止；r102开发集audit明确不合格，生活r9语义审计和隔离恢复被402中断。待用户充值后再继续，goal尚active（第二个连续余额阻塞turn，未达到blocked三turn阈值）。

## 2026-11-12 外部阻塞确认

连续三个goal turn的同一阻塞为DeepSeek HTTP402 Insufficient Balance，尚无账户充值完成通知；所有模型进程已结束，离线60项测试和compileall通过。剩余必需项包括：跨属性重写/snake_case修复的真实恢复验证、生活r9独立语义审计、开发集完整回归及语义审计。需要账户资金状态改变才能继续，不将T13标记完成。

恢复时先确认账户可调用，再使用新的输出目录运行生活r9语义审计和隔离恢复检查；保留旧402证据和无效开发结果，禁止覆盖。当前无活跃模型任务。验收矩阵见docs/T13_ACCEPTANCE.md，代码与文档已在本地保存，未提交或推送。


## 2026-11-12 恢复工作
DeepSeek联网smoke已返回pong，余额阻塞已解除。60项本地测试通过。runs/semantic_life_03/audit.json 两检查点issues均为空。recover_dev001_02的跑步及packing修复获校验确认，但另有候选遗漏，cursor保持9，恢复未通过。继续恢复runs/recover_dev001_03（session49943）；dev002恢复runs/recover_dev002_02（session81972）；完整开发回归dev001/r103（session30727）仍在运行。不得标记T13完成。


## 2026-11-12 持续T13最新进度
用户再次明确一直工作至完成，已create_goal active。61项测试通过。新修复：candidate_instruction避免把单次draft edits泛化；validate_edit明确不强制保存已完成单次措辞请求；employment检索组不同属性不得flat complement（新增测试）。运行中的r103及旧恢复进程不含新修复。当前进程dev001r103=30727、dev002r103=98800、recover_dev001_04=60353、recover_dev002_03=17423。恢复前源分别recover_dev001_03及recover_dev002_02。dev001 r103 c1全对，c2因维护拒绝4/6。dev002r103卡cursor2（low-clutter gift flag遗漏与建议转事实相互拒绝），需读原source定位。recover001_04 cursor10出现summary condition串到running attribute，待修；recover002_03最新状态待收。生活semantic_life_03已通过。仍不得标记完成，继续修复/真实验证/最终审计。


## 2026-11-12 批次反馈与原文修复
本轮为progress：候选提示新增比较标准保留/询问不转事实；rewrite/relation明确批次feedback只作用于相关事实，禁止summary条件串入running；rewrite现在携带record原文source_messages以区分候选误提取与真实修正。61 tests与compileall通过。新恢复recover_dev001_05 session29458在运行（源recover_dev001_04），recover_dev002_03 session17423仍运行且cursor12雇主/岗位范围拒绝；dev001r103 session30727到s11拒绝，dev002r103 session98800到s06卡cursor2，不含最新修复。必须继续读真实结果修复，不能标完成。


## 2026-11-12 别名更正入库修复
本轮progress：发现refine/supersede无literal primary时仅改写旧target、原样添加incoming；现incoming也经rewrite并读真实source，避免职业/雇主候选误提取直接发布。新增test_alias_correction_checks_incoming_as_well_as_old_target验证旧岗位范围和独立新雇主，62passed。运行17423(recover002_03)、29458(recover001_05)、30727(dev001r103)、98800(dev002r103)均刚poll确认仍活跃；不包含本轮新改动，不得当新修复已通过。待收齐后用新目录最新恢复验证，禁止重启仍活跃源。验收顶端已移除失效的当前余额阻塞描述。


## 2026-11-12 恢复实际推进
本轮verified wait并取得新证据：recover_dev001_05 index cursor=10，已处理原阻塞running/packing后进入cursor11；cursor11新拒绝为dog/Bao条件助手建议混入（水源条件遗漏），仍在重试。recover_dev002_03 index cursor=12，语义校验明确通过Saltmarsh新雇主与Northwind历史职位范围，继续后续批次。四进程17423/29458/30727/98800均poll活跃，未重启未覆盖。后续先收终态，再按最新源码新目录恢复/完整回归；不将部分恢复当验收完成。


## 2026-11-12 恢复后续批次
本轮取得新模型证据：recover_dev001_05 cursor11语义通过（picnic/Bao/park范围），recover_dev002_03 cursor13通过（新经理、Tableau替换及Power BI历史范围）。四进程17423/29458/30727/98800仍活跃，已poll未重启；尚无完整终态。TASKS当前余额阻塞描述已更新为真实进行中。下轮收进程、检查最终cursor与来源，再对最新代码做完整回归及独立审计，不能用隔离恢复替代benchmark结果。


## 2026-11-12 恢复终态与误拒核查
recover_dev001_05已终止exit1：before9/after11/archive19，cursor12最终拒绝声称大量删除，但拟发布expected仍包含study/current_project/portfolio等被称缺失的条目，存在校验误拒证据；已补guard逐条核对before/after并引用具体冲突要求。最新恢复recover_dev001_06 session12725已启动（最新源码含原文/别名incoming重写，未含刚补的guard措辞），不得覆盖。17423/30727/98800仍活跃。上一轮不是阻塞：恢复已前进到11及13，继续验收。


## 2026-11-12 条件依赖检索
本轮progress：recover_dev002_03终止exit1，before11/after13/archive17；cursor14未更新邮件跑步日条件及暂停钢琴课依赖。related_entries此前固定top5，现保留top5并额外包含同主体与query有非泛词重叠的conditions条目，避免依赖条件低排名而不可见；新增测试跨top5及主体隔离，63passed。最新真实恢复recover_dev002_04 session70152已运行，包含当前guard/原文/别名incoming/条件检索修复。recover_dev001_06 session12725及dev001r103=30727、dev002r103=98800仍待收齐。17423已结束不可再poll。不标记完成。


## 2026-11-12 饮食搬家通过与校验截断
本轮progress：recover_dev001_06 cursor12 guard已通过，明确旧鸡肉条件纠正、Hung Hom搬家及其他旧事实保留。revise_merge_validation.jsonl证实前次invalid response为finish=length/raw空，非结构解析误报；validate_edit max_tokens8192→16384，仍拒绝length/非法输出，63passed+compileall。最新四进程12725/70152/30727/98800经50秒poll均活跃，尚未终态。不得将旧r103运行当最新代码验收；等待恢复后进行干净最新完整回归及独立审计。


## 2026-11-12 在途验证
本轮verified wait，12725/70152/30727/98800均经50秒poll确认活跃；dev001r103 s14连续提交三批，dev002r103到s10仍有拒绝。recover002_04第二次关系计划已同时target旧running及status email timing依赖，等待最终语义判断。未启动重复任务，未改验收标准。


## 2026-11-12 新终态与岗位依赖
recover001_07已结束before12/after14/archive19；打印机等两批通过，cursor15新雇主与未限定旧job_title组合遭拒。relation提示补充更换雇主同时检索/target独立岗位字段并保留旧公司范围。dev001r103已结束，audit.json cursor15/archive19错误，不符合验收；469calls/0provider failures，配置非缓存估算1.354887，不能称效果通过。30727/41112已terminal。当前recover002_05 session52859及dev002r103=98800仍活跃。下一步最新恢复dev001从recover001_07新目录，收dev002结果；最终必须新版本完整回归+所有检查点独立审计。


## 2026-11-12 改写上下文修复
本轮progress：逐target rewrite原来只给[old]，缺少同组独立字段（如岗位的旧雇主）；现在传完整targets但保留base身份，只apply当前old，避免跨属性丢失证据。测试新增packing改写获得schedule与packing全组断言，63passed+compileall。recover_dev001_08 session27010已启动但不含本轮完整targets改动；dev002r103 session98800仍运行。recover_dev002_05 session52859已terminal exit1，需读取最新reason再定位，不再poll52859。下一步最新代码隔离恢复dev002，并收dev001_08终态。


## 2026-11-12 scope指令遗漏修复
本轮progress：cursor14课程暂停计划明确要求限定旧Saturday安排，但scope实现只append incoming，丢弃旧target限定指令。现scope先逐target rewrite保留独立默认内容并按例外限定，再添加独立exception，仍走全局guard；complement转scope也使用此路径。新增scope integration test确保默认时间不丢、默认valid_until不被截断、独立pause保持截止日且原输入不改，64passed。最新恢复recover_dev002_06 session39802已启动（源recover002_05）。dev001恢复27010、旧dev002完整98800待poll。必须真实scope验收后最新完整回归/独立审计，不标完成。


## 2026-11-12 暂停语义
本轮progress：recover001_08 cursor15岗位历史范围通过，cursor16法语课pause遗漏而终止exit1；最新recover001_09 session24302已启动，含scope target限定接入及通用暂停规则。rewrite提示明确默认课表仅在active时适用、暂停期间排除依赖、暂停到期不删除永久默认。64passed+compileall。recover002_06 session39802及旧dev002r103 session98800经50秒poll仍活跃；27010已terminal。不能将部分模型通过等同验收完成。


## 2026-11-12 校验时钟缺口
本轮progress：recover002_06 cursor14已语义通过Friday跑步/status timing及钢琴pause期间inactive条件。recover001_09 cursor16拒绝missing French pause，但原候选明确valid_until2026-11-22，恢复render日期2026-12-04，pause按设计已过期所以不在Markdown；旧guard未接收now导致误拒。validate_edit现在DATA.now=sim_now日期，明确过期临时事实不要求活跃、暂停后默认恢复；集成测试断言now传递，64passed。24302/39802/98800上一poll均活跃，包含旧guard，不重启在途源。下一步收终态后新目录用含now最新版恢复并最终完整回归/所有cp审计。


## 2026-11-12 最新完整回归启动
本轮progress：dev001_09 cursor16新经理/French pause通过，dev002_06 cursor14暂停与邮件依赖已通过。最新源码（包含scope、完整targets、now、16384guard等）干净dev001/r104启动，session84629；不覆盖旧r103。METHOD补充scope/依赖检索成本影响与校验时钟，ACCEPTANCE本地测试/余额旧描述局部更新，仍未完成。当前24302/39802/98800均poll活跃，勿重复恢复。下一步收恢复终态、dev002r103终态后启动dev002r104；dev001r104完成后全部cp独立语义审计及来源cursor审计。


## 2026-11-12 两名最新完整回归
本轮progress：旧dev002r103正常结束（98800 terminal），audit最终cursor13/archive17，不符合验收，577calls/0provider failures，配置非缓存估算1.602306。最新dev002r104 session40944已启动；最新dev001r104 session84629仍在运行。两轮均包含当前源码，后续修改需说明版本影响。恢复24302(dev001_09)与39802(dev002_06)上次poll仍活跃，勿重复。ACCEPTANCE长会话与生活独立审计两行更新到真实状态。剩余必须全部cp来源日期语义审计与最终文档，不标完成。


## 2026-11-12 在途验收等待
本轮verified wait：24302/39802/84629/40944均经50秒poll确认仍运行，未重启未覆盖。recover002_06 cursor15项目事实及2027-01-03跨年日期校验通过；dev002r104连续s01-s04全部completed，dev001r104至s03。代码未改，维持r104版本一致。剩余原目标完整不变，等待恢复终态和两名全回归，再执行全部cp独立语义/来源/日期审计与最终文档。


## 2026-11-12 审计输入边界
本轮progress及verified wait：恢复001 cursor17新旧项目/专注块保留通过，恢复002 cursor16搬家/晚间packing通过。r104两名至s04，002至s05均completed，四进程24302/39802/84629/40944经50秒poll活跃。独立audit脚本改为逐cp调用，仅发送截至该cp对话，避免未来会话数据混入；逐cp输入/原响应分别存档，校验返回恰好匹配cp及issues数组，最终聚合audit.json，独立ledger不混入方法成本。compileall通过。此审计脚本变更不影响在跑系统版本；待r104完成调用新脚本。


## 2026-11-12 第二次余额阻塞（当前入口）
本轮progress：四进程24302/39802/84629/40944已确认terminal exit1，均HTTP402，当前无在途任务。最新r104未完成，dev001 index4、dev002 index7（s01-s07均completed，c1回答时402）；恢复001_09 index17/archive19、002_06 index16/archive17。成本/402汇总runs/t13_balance_stop_1112.json，配置uncached估算分别0.297053/0.420650/0.175675/0.150273，非账户实际扣费。64passed及compileall通过。已async通知用户充值，不要求key；这是新余额阻塞第一个goal turn，不能立即blocked。充值后先验证可调用，再用新输出目录从恢复001_09、002_06继续（最新版包含now，旧002_06最后拒绝过期no-running至Nov29，恢复日期Dec5属于旧guard缺now误拒），再最新完整回归/所有cp独立审计，r104旧目录不得覆盖。仍未完成T13，不进T14/测试集。


## 2026-11-12 第二次余额阻塞：连续第2个goal turn
已重读r104两个provider_error.json，分别curate_rewrite及probe均status402；四进程上一turn已terminal，无活跃等待任务，无充值完成通知。本turn未重新调用模型。离线可用检查已完成64passed/compileall；所有剩余必需项为真实恢复、干净完整回归及独立cp语义审计，不能离线替代。当前目标保持active，尚不达到blocked三turn阈值。


## 2026-11-12 第二次余额阻塞确认
连续第三个goal turn为同一DeepSeek HTTP402阻塞，尚无账户恢复通知；已核对四运行余额证据与验收矩阵。无在途任务，离线64测试/编译已通过；真实恢复、完整回归及逐cp独立审计仍必须联网账户资金可用。目标标blocked而非complete。充值后按本文件当前入口继续，保留所有旧目录，不进入T14或测试集。


## 2026-11-12 充值后省钱续跑（最新入口）
用户已充值并明确要求省钱继续。新增可选CURATE_ECONOMY=1，仅curate_relation request_plan关闭thinking(reasoning_effort=none)，其他改写/候选恢复/独立语义guard保持low及原保护。runtime ledger记录实际reasoning_effort与economy标记，不与旧版混报。64passed。先只跑dev001剩余两批：runs/recover_dev001_09→runs/recover_dev001_economy_01，session38671；用必要恢复调用验证账户，不另发smoke，不重跑已提交批次，暂不同时启动全回归。下一步收此恢复结果和调用token对比，再dev002剩余一批及必要最终回归审计。原T13完整目标不变，省钱模式效果未验证，不宣称已省费用或完成。


## 2026-11-12 省钱恢复实测
用户再次要求一直至完成。dev002_economy_01已exit0：before16/after17/archive17，完整积压恢复通过；4个relation调用仅280输出token，guard保持low。dev001_economy_01已exit1，before17/after17/archive19，第二次拒绝manager升级丢right contact条件。根因之一：互补转scope只需保守分开，却误走真正scope的逐target限定改写，导致22次不必要rewrite；现转换分支直接apply scope保持旧条目，不运行旧target改写，真正scope仍保留限定路径。65passed。最新dev001_economy_02 session77129运行，包含此修复。独立审计/最终完整回归仍必需，不标完成。goal工具get仍返回blocked（旧余额状态），用户已明确恢复授权，继续实际工作。


## 2026-11-12 用户查询并继续
T13未完成。dev002省钱完整r105 session9614已启动，最新源码在启动后仅测试变化及下面repair stage行为调整；不覆盖任何旧目录。dev001_economy_02已terminal exit1，cursor17/19，仍旧课程依赖与manager条件拒绝。经济分类首次none，校验反馈后现在stage=curate_relation_repair使用原low思考，防止重复低成本漏关联；ledger单列repair成本。新增独立complement不改旧manager条件测试，66passed。下一步新目录从dev001_economy_02恢复，收dev002r105最终结果后审计；不用局部成功冒充完整验收。


最新在途：dev001_economy_03 session90811（含repair分类low），dev002r105 session9614。旧77129已结束。继续poll这两个，不重复启动。

## 2026-11-12 独立事件误拒
本轮progress：dev001_economy_03已终止cursor17/19，最后拒绝Ardorn vs Pimmarsh，但原文仅另一个命名打印机本晨卡纸，没有同一对象或显式纠正。guard补充不同命名对象/不同日期事件可并存，共享类别不足以推断替换，仍要求支持和身份。66passed。新隔离恢复dev001_economy_04 session49272（含guard补充）；旧90811已terminal。dev002r105 session9614到s14/c3全对，仍运行，不含刚改guard，需按是否影响记录。ACCEPTANCE顶端余额阻塞已更新为充值后进行中。下一步收恢复终态和dev002完整结果，全部cp独立审计；dev001仍需最终完整回归，不标完成。


补充终态：dev002r105已exit0，audit.json errors=[]、cursor17/archive17、306calls/0failed，uncached配置估算0.629266/cache-adjusted0.513962；独立全部cp语义审计runs/semantic_dev002_r105_01 session23637正在运行。9614已terminal勿再poll。dev001恢复49272待收齐。

## 2026-11-12 审计截断与干净回归
独立semantic_dev002_r105_01在c1 finish=length/raw=null，16384全输出耗尽，未完成，不能当通过。新增SEMANTIC_AUDIT_EFFORT可选环境变量，默认low保留；本次none不输出思考、提示/证据/校验要求不改，ledger可追踪。新审计semantic_dev002_r105_02 session59729运行。dev001旧恢复链多轮拒绝包括早期日期字段/约束，停止无效重复付费；最新省钱干净dev001/r105 session72665已启动，用实际各会话日期验证，而非累积旧版状态替代最终验收。49272/23637已terminal。dev002r105来源audit errors=[]，仍待独立语义结论。

## 2026-11-12 审计质量核查
semantic_dev002_r105_02 session59729输出多个No issue伪issue及不存在的旧vegetarian/Power BI陈述，不能直接当验收结论；已人工核对c3实际仅pescatarian/Tableau，没有被声称的旧值。prompt补充只列真实错误、stale memory_quote须逐字存在、支持的task scoped detail不是unsupported、不要推断项目结束、reason<50words；需对已存audit结果逐项来源核查并保留全部原响应，不能自动删issue后宣称通过。最新dev001干净r105 session72665仍待poll。旧恢复链停止反复付费。

## 2026-11-12 审计及摘要纠正幻觉
本轮progress：dev002审计02已terminal，结果包含大量冗余/错误No issue记录，local verbatim_review_queue仅辅助复核不是验收通过。新严格audit03 c1 malformed JSON，保留响应，不可判通过。发现dev001r105 cursor5 guard引用archive声称printer supersedes，但原source不同命名事件未必显式纠正；guard补充archive supersedes不是用户证据，需以原用户话验证纠正，防止摘要伪纠正驱动改写。66passed。dev001r105 session72665仍活跃，不含此guard新措辞；下一轮读终态，不重启活跃run。T13未完成，待完成独立审计和dev001完整回归。

## 2026-11-12 离线语义复核确认问题
逐字核对dev002原user s06/s09/s11/s13/s14及c5全部记忆，确认真实scope缺陷：s09异议是Monday→Friday调整，后续rewrite将wants to object串到Saturday当前安排。已补rewrite与guard通用event-bound intention规则：旧事件投诉/同意不能重绑新事件，可保留显式历史范围或省略已完成单次请求。66passed，尚未模型验证，不宣称修复已过。其他审计错误例：旧vegetarian/PowerBI在c3不存在，January3跨年2027实际正确，不能接受模型原audit全部issues。dev001r105 session72665仍活跃，s05有printer摘要虚构纠正拒绝，不含后补guard原文优先规则。后续需要定点event scope真实验证与修复后完整审计，再更新最终验收；T13未完成。

## 2026-11-12 真实事件意图验证通过
新增scripts/check_event_scope.py用真实dev002 s06/s09/s11用户证据，执行生产rewrite+guard配对；runs/event_scope_01/result.json：正确历史异议范围accepted=true、转移到Saturday错误意图accepted=false，仍保留follow-up after lessons条件。66测试+脚本编译通过。旧dev001r105 session72665运行旧guard，s05起重复旧printer摘要伪纠正拒绝，已定位父子PID11960/13856并申请/执行Stop-Process节省后续无效付费，保留全部已有落盘数据，非新成功回归。下一步先核对停机journal恢复，再在当前代码验证剩余来源日期/事件问题；最终dev001干净完整回归与全部cp审计仍欠缺，T13不得标完成。

## 2026-11-12 用户确认无需额外操作，最终回归
用户授权继续完成，当前无需用户提供材料。66passed+compileall。当前版本省钱模式最终两名完整r106已启动：dev001 session42007（s01/s02 completed）、dev002 session96925。包含archive伪纠正核验、事件意图历史scope、低成本初次分类及拒绝后low修复，代码暂时冻结；不覆盖旧证据。下一步等待完整终态并audit_curate_run，再逐cp核对真正语义/来源/日期问题；旧dev002r105仅来源audit通过，原语义audit误报与真实意图scope缺陷均保留，不当最终验收。所有其他旧回归/审计进程均terminal。T13未完成，不能进入T14或测试集。

## 2026-11-12 prior原始证据连接
validate_edit新增prior_evidence，CurateMem从publish前state缓存传旧事实sources原文及timestamp，避免只凭Markdown猜名字纠正。不能在validate内index.load（journal会恢复）；已改用state缓存，集成测试确认旧引文/时间传递，66passed。新增scripts/check_incident_identity.py真实s01/s05原文+伪supersedes摘要配对，runs/incident_identity_01/result.json保存结果，session14981待确认终态。r106两个旧进程42007/96925仍活跃，未加载本轮prior证据修改；不得当新版结果。用户要求完成前不停，继续验证后收全回归和审计。

## 2026-11-12 有界旧事实修复与缓存全回归
新增repair_existing：只在有拒绝诊断时提议修复旧已提交条目，保留identity/subject/file/sources，限相关top12；日期必须原来源支持，新增来源只能真实user turn；全部仍经Dream精确匹配+全局guard提交，失败回滚。publication反馈累积以免第二次重建遗忘首个错误。6项新增测试验证expiry/不变性/未知target/重复ID/assistant来源/身份篡改/非法日期等拒绝，当前78passed（含后续审计/重放测试）。独立逐条audit c1dev00237条全支持且引用已验证；c1dev00135条全支持引用已验证；c2dev00247条含2模型误报，adjudication.json用s06/s09原话记录裁定，原响应不覆盖。审计工具structured required，逐条coverage及citation门禁，排版损坏引文仅做标点归一后定位完整原user消息，保留原引用。
新增replay_curate_archive.py缓存真实原始Consolidator输出（不采用旧feedback recovered版本），调用同run_user维护/到期/probe全流程，明确manifest功能回归非全新benchmark、排除旧compact重复费用、不读gold做维护。最新dev002全重放runs/replay_curate_mem/dev_002/r107 session24715。旧dev002r106已定位PID20044/32088并停止，避免旧缺陷重复付费；旧96925待确认terminal不再当在途。dev001r107 session43534仍运行（不含新repair_existing，核心此前已通过所有到s16，若后续过期旧条件拒绝需用最终原归档重放，禁止再反复全新抽取）。

## 2026-11-12 当前在途最终回归（不要停目标）
用户要求T13完成前不停。dev001真实r107已正常结束，早期c1/c2满分但s17起旧Tokyo期限元数据无法修复，cursor滞后，不能当完成；19份原始归档均已本地重验schema和原user输入。最新全维护回归改复用原Consolidator缓存：dev001 runs/replay_curate_mem/dev_001/r108 session92747（source真实r107）；dev002 runs/replay_curate_mem/dev_002/r107 session24715（source真实r105），截至s07/c1满分。二者包含新repair_existing，不重做抽取，标注功能归档重放，不能冒充全新benchmark/完整方法费用；所有会话/checkpoint/probe仍实际执行，无gold进入维护。当前80passed。旧43534已terminal，旧96925已停止，不再poll。下一步等待两个replay终态和所有cp逐条审计；已有旧版本cp审计不能当新版本未运行的cp通过。审计schema/citation门禁与manual裁定证据已保留。

## 2026-11-12 冻结逐条独立裁定版本（当前入口）
单层flash校验对同一printer先要求删除后又禁止删除，造成无效重复；新增可选CURATE_GUARD_ADJUDICATOR，仅首次拒绝/无效输出后调用一次独立较强模型（原证据，不提供原判断）。程序生成after断言及实际改写/删除b清单，复核必须逐ID全覆盖，空/重复/未知ID/非bool/不完整/402均不放行；有真问题仍拒绝修复，两层判断全存档、账本计所有费用。首次二元pro复核也误报删除，保留incident_adjudication_01失败；改为逐条清单后incident_adjudication_02真实正反例通过（模拟primary误拒，不冒充真实primary成本），valid保留两独立事件/invalid虚构纠正，已日志证明。90passed+compileall（新增覆盖/付款/只拒绝时调用等门禁）。rewrite补充保留被替换同属性old的独立条件，防止pescatarian更新丢fueling style；不同属性仍不互相复制条件。
旧单层两轮已核实PID并停止：dev002旧24715(PID5392/1588)、dev001旧92747(PID13652/1984)，保留所有产物，不再poll。最新冻结全流程缓存重放：dev001 runs/replay_curate_mem/dev_001/r109 session77091；dev002 runs/replay_curate_mem/dev_002/r108启动结果待下一工具返回。均CURATE_ECONOMY=1和GUARD_ADJUDICATOR=deepseek-v4-pro，manifest含代码hash/输入归档hash/用户输入hash/模型开关。最终需要这两轮终态及所有cp新审计，旧cp通过仅历史证据。用户明确T13完成前不停，不进入T14/测试集。
