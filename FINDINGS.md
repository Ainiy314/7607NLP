# 项目记录：已完成的工作、发现和已知问题

这份文档是写报告的素材库，全组共同维护。`TASKS.md` 管"谁做什么、做到哪"，这里管"做了什么、发现了什么、还有什么问题"。

报告相关的文档：
- `FINDINGS.md`（本文）：工作记录、发现和问题，是报告"实验和分析"部分的素材；
- `docs/METHOD.md`：报告"方法"一章的草稿，讲清楚我们在 nanobot 上改了什么；
- `docs/REPORT_DRAFT.md`：报告正文草稿（英文），列出每节的负责人和进度，已写引言、背景、数据集和部分实验设置；
- `proposal.txt`：已提交的英文 proposal，报告的引言和相关工作可以从这里改写。

**维护规则**
- 有新发现就加一条，编号不复用（F1、F2……）。被推翻的发现不要删，标"已推翻"并写原因。
- 每条都写：日期、证据（文件、运行目录或 commit）、数据规模。只跑了 1 个用户的结论要写明，不能当成定论。
- 关于 nanobot 的说法要有出处（`文件:行号`，基于 commit `5c72ced`），没核实过的标"未验证"。
- `runs/` 不进 git，所以引用运行结果时写清楚怎么复现（命令或脚本）。

最后更新：2026-11-11

---

## 1. 已完成的工作

| 日期 | 任务 | 内容 | 位置 |
|---|---|---|---|
| 2026-11-09 | T1 | 读懂 nanobot 的两阶段记忆（Consolidator + Dream），跑通完整流程；确认模拟时钟和 token 记账可以不改源码实现 | `notes/T1_nanobot_memory.md` |
| 2026-11-09 | T2 | 数据格式 v0.1，2 个手写样例（6 和 8 个会话），校验脚本 | `data/FORMAT.md`、`data/samples/`、`tools/validate_user.py` |
| 2026-11-10 | T3 | 实验 harness：每个（用户, 系统, 重复）一个独立进程和工作区，按会话记录 token，保存记忆快照 | `harness/run_user.py`、`run_batch.py`、`systems.py` |
| 2026-11-10 | T4 | 简单基线：只追加、全量上下文、截断、通用摘要 | `harness/systems.py` |
| 2026-11-10 | T5 | 判分与成本：准确率（按用户 bootstrap 置信区间）、旧值率、错答角色、记忆 token、每题提示词、维护成本、回本点 | `harness/evaluate.py`、`config/prices.json` |
| 2026-11-10 | T6 | proposal 定稿，并按 F1–F5 修改 | `proposal.txt` |
| 2026-11-10 | 分工 | 剩余工作三人平分 | `TASKS.md` |
| 2026-11-10 | T7 试点 | 生成器雏形（金标准计算 + LLM 渲染）；1 个 20 会话的长历史用户；5 个系统各跑 1 次；逐会话分析脚本 | `gen/`、`data/pilot/`、`scripts/pilot_growth.py` |
| 2026-11-11 | T7 | 生成器完成：剧本由代码生成（金标准不经过 LLM），对话由 LLM 渲染并过滤；批量生成和校验；生成 2 个开发用户，并用原版跑了 dev_002 | `gen/`、`data/dev/`、`gen/generate.py` |
| 2026-11-11 | T8 | 生成开发集 10 个用户（171 个会话、285 道题）、测试集 30 个用户（517 个会话、963 道题），每人 15–20 个会话，全部通过校验；修复闲聊名字用完导致的死循环。渲染共约 $4.2（含被丢弃的旧版本） | `data/dev/`、`data/test/` |
| 2026-11-11 | T9 | 人工抽查 20 个会话 + 全开发集自动统计；修复同一会话里同一属性出现多次的问题，重新生成受影响的 20 个用户 | F14 |
| 2026-11-11 | T17 准备 | 错误分析脚本：对每道错题判断信息在哪个阶段丢失（整合器 / Dream / 压缩 / 回答），并列出相关的历史和记忆行供人工核对；用已有的 6 次运行验证 | `scripts/error_analysis.py`、F15 |

---

## 2. 发现

### F27 语义反馈重建生效，发现属性检索与校验依据缺口（2026-11-11，1 个样例 replay 2）

- 更新拒绝后的重试为基于原索引和校验原因重新生成整批更新，最多两次。真实短样例 replay 2 完整结束、零失败调用，5/8 正确；s05–s08 被保护机制拒绝，cursor 停在 4。证据 `runs/curate_mem/dev_sample_01/r2/`。
- 检索缺口：occupation 与 employer 的不同表述使新旧公司无法匹配，旧值未被替换；已加入 employment 别名归一化。本次候选原文有“new team is great”，但摘要缺失使校验误报无来源；现传入验证过的用户来源引文，仍保留语义检查。
- 最新追加修复仅有本地验证，尚未模型重跑；全套 43 项测试通过。不是方法效果结论。详见 `docs/T13_IMPLEMENTATION.md` 第七步。

### F26 多会话测试暴露互补合并丢失信息（2026-11-11，短样例部分运行）

- 候选失败恢复现可基于保存的原始用户轮次重新提取，成功不重写原 history；项目路由加入有限关键词规则。本地恢复、路由测试通过，模型恢复路径尚未实测。
- `runs/curate_mem/dev_sample_01/r1/` 多会话运行 s01/s02 完成，s03 条件丢失被拒绝，后续重做成功；s04 合并遗漏课堂时间，至 s06 仍反复拒绝，主动中止，无完整结果/probes，不报告准确率或方法优劣。
- 已将 complement 改为保守保留旧/新值及条件并去重，有效期不同时拒绝；不再调用模型缩写互补项。这会影响压缩/成本，必须报告。39 项本地测试通过；修复尚未模型回归，refine/supersede 语义拒绝后的 replacement 再生成仍待处理。详见 T13 实现记录。

### F25 CurateMem 注册与首次真实链路检查（2026-11-11，1 个会话，无 probes）

- 新增 `harness/curate_mem.py`，以 curate_mem 注册，接入候选、同主体检索、关系规划、替换生成、Dream 精确发布与语义校验、索引提交/cursor 同步及回答前到期刷新。索引为已提交版本的恢复依据；不宣称并发或断电级原子性。
- 35 项本地测试通过。模型首会话使用 `runs/curate_smoke_input.json`，命令 `python -m harness.run_user --user runs/curate_smoke_input.json --system curate_mem --replay 1`（使用项目 .venv 和 README 网络/分词设置）。证据 `runs/curate_mem/curate_smoke_01/r1/`。
- 25.6 秒完成，5 条来源候选、5 次关系调用、Dream 与语义检查通过，零失败调用；索引 cursor=1、5 个活跃事实，79 cl100k token。无答题，无正式对照，不能证明方法优势。会话维护前刷新的最后一行改动晚于此进程启动，已有本地测试，完整模型回归仍待执行。
- T13 未完成：完整多会话/到期与故障回归、解析 fallback 恢复、旧记忆初始化和项目路由仍待实现。详细限制见 `docs/T13_IMPLEMENTATION.md`。

### F24 T13 关系更新和索引连接层验证（2026-11-11，无模型实验）

- 新增 `harness/fact_updates.py` 六类操作边界和来源保留，跨主体替换拒绝，合并/细化/替代要求显式 replacement。
- 新增 `harness/indexed_memory.py`，用恢复日志保护 Dream 临时改写，语义校验和精确渲染匹配后才发布索引；回答回调之前刷新日期。33 项本地测试通过，包括拒绝/异常回滚和无新会话到期。
- 这只是回调连接层，未装入真实 nanobot 完整流程，尚未注册 CurateMem；index cursor 与 nanobot cursor 恢复同步仍待实现，没有付费模型调用。详见 `docs/T13_IMPLEMENTATION.md` 第四步。

### F23 T13 索引与到期刷新模块的本地验证（2026-11-11，无模型实验）

- 新增 `harness/fact_index.py`，持久保存来源、条件、有效期及活跃 Markdown 位置；截止日包含当天、未来事实不激活、无截止日不自动删除。过期事实只从活跃 Markdown 排除，sidecar 保留来源。
- undo journal 支持写入失败回滚和中断后重新打开恢复；加载检查索引/Markdown 一致性；外部改动与未索引的非空旧记忆均拒绝覆盖。单进程恢复语义，未与 nanobot cursor 联动，不宣称流水线或并发访问原子性。
- 7 项新测试覆盖日期边界、条件保留、写入失败、恢复和非法状态；全套 25 passed。没有付费模型调用，模块尚未接入 CurateMem 候选更新/回答流程，不能作为效果结论。复现与限制见 `docs/T13_IMPLEMENTATION.md`。

### F22 T13 整合器候选块接入与隔离验证（2026-11-11，1 个会话）

- 新增 `harness/candidate_archive.py`：当前调用上下文附加候选提示，解析后分离候选 JSON 与普通检查点；原 archiver 先不持久化，普通检查点只归档一次。解析失败保留普通检查点并记 fallback，无普通检查点则调用一次原 archiver 恢复。persist=False 不写 history。
- 新增四种合法/非法候选与持久化组合测试，共 18 项通过。模型验证 `scripts/check_candidate_archive.py data/samples/dev_sample_01.json runs/_t13_archive_smoke` 只跑首个会话的真实 Consolidator：parsed 5 条候选，原文引用指向用户轮次，普通 history 无候选 JSON，闲聊标记未进入候选。
- 此轮未运行 Dream 或 probes，也没有完整 CurateMem；不能证明语义提取全面正确。持久索引、到期刷新和事务一致性仍待实现。细节、复现与限制见 `docs/T13_IMPLEMENTATION.md`。

### F21 生产计划回归通过，启动 T13 候选边界（2026-11-11，1 个样例、replay 4）

- 同样短样例生产运行 `--system revise_merge --replay 4`，326.1 秒，8/8 正确，所有 Dream 最终完成，零失败调用。8 次计划首次通过结构校验，无修复无回退。44 条决定包含全部六类，不能代替分类正确率评价。
- s05 删除仍有效职位的改写被拒绝，恢复后重试成功。最终 369 cl100k token，仍保留过期旅行历史注释；未据此宣称压缩、清洁度或成本优势。证据 `runs/revise_merge/dev_sample_01/r4/`，详细记录 `docs/T12_IMPLEMENTATION.md`。
- T13 新增 `harness/facts.py`，验证候选 JSON 结构、用户原文来源和日期范围；尚未接入整合器/索引/到期清理，语义蕴含尚未验证。新增 6 项测试，与 T12 共 14 passed。见 `docs/T13_IMPLEMENTATION.md`。

### F20 计划失败诊断与一次修复机制（2026-11-11，3 条历史失败输入）

- r3 的一次计划响应 finish=length，另外两次 unknown target；旧日志缺少原响应，具体错误引用无法追溯。新实现保存每次原响应并最多修复一次，显式传递 low reasoning / temperature 0 / 8192 输出预算。此轮辅助请求参数与旧实现有差别，应在报告中记录。
- 8 项本地测试通过。诊断脚本 `scripts/check_revise_plan.py` 对三个旧输入重放：两条首次通过，一条首次未知目标、第二次成功。4 次模型调用无 provider 错误，输入 4629、输出 22003 token，证据 `runs/_t12_plan_repair_check/`。
- 此次使用简化诊断提示，只验证结构解析和修复路径，未执行 Dream、未跑新 probes，也不能证明语义分类正确或成本更低。生产全流程及开发集验证仍待完成；详见 `docs/T12_IMPLEMENTATION.md`。

### F19 DeepSeek 连接路径与 ReviseMerge 权限修复（2026-11-11，1 个样例、replay 3）

- 无 key 公共端点诊断：默认 httpx 环境路径两次连接重置，trust_env=False 两次返回 401，NO_PROXY 仅指定 api.deepseek.com 后也返回 401。没有模型费用，未修改系统代理。README 记录了当前终端设置方法，其他机器需先诊断。
- ReviseMerge Dream 工具改为只允许精确路径 USER.md / memory/MEMORY.md 写入，不暴露 apply_patch；增加条件保留、建议与偏好区分的编辑约束。5 项自动测试通过。
- 在上述进程设置下跑 `--user data/samples/dev_sample_01.json --system revise_merge --replay 3`，393.4 秒完成，8/8 正确、所有 Dream 完成、ledger failed_calls 均为零。证据：`runs/revise_merge/dev_sample_01/r3/`。
- 计划成功仅 5/8：2 次非法目标，1 次输出未完成，已按设计回退。8 次改写后模型校验均接受，但最终快照仍有已结束旅行的历史注释。该结果验证运行和权限修复，不证明新方法更小、更干净或更省；T12 仍需修复计划失败并扩大验证。详细记录见 `docs/T12_IMPLEMENTATION.md`。

### F18 ReviseMerge replay 2 完整结束但未通过干净验证（2026-11-11，1 个样例、1 次重试）

- 命令与 F17 相同，增加 `--replay 2`，输出 `runs/revise_merge/dev_sample_01/r2/`，耗时 765.2 秒。c1 为 0/2（旧值 1、连接失败 1），c2 为 6/6，总计 6/8。
- 8 次计划调用中 3 次产生有效计划，5 次失败回退；ledger 记录 63 条失败调用。s04 Dream 连接失败，s07 两次编辑被拒绝并恢复记忆（SOUL.md 改写、语义校验判定条件丢失/建议变偏好），两次会话均保留 cursor；s08 完成。语义校验判定仍需人工复核。
- 最终三个文件合计 300 cl100k token。汇总 `runs/_eval_retry2/report.md` 包含不同 replay 的旧原版调试运行，不可当公平比较，也不能据此证明节省或质量改善。完整重试记录与限制见 `docs/T12_IMPLEMENTATION.md`。本轮没有修改实验代码。

### F17 ReviseMerge 检索与改写保护的本地验证（2026-11-11，1 个样例，未完成运行）

- 代码：`harness/revise_merge.py` 增加主体/属性别名辅助检索和独立模型语义校验；`harness/systems.py` 在校验拒绝时恢复本批前的三个 Markdown，最多重试一次，仍不接受则不推进 cursor。校验不是语义正确性保证，未覆盖 skills 等其他副作用。
- 验证：`tests/test_revise_merge.py` 4 项通过，覆盖检索主体区分、未知目标拒绝、失败回滚与重试成功时的 cursor 行为；Python 编译及 diff 检查通过。
- 分词表经直接 HTTPS 下载，SHA256 校验通过，缓存后 cl100k_base 可用；API 网络连接仍不稳定。
- 模型验证命令：设置 `TIKTOKEN_CACHE_DIR` 为临时目录下 `data-gym-cache` 后，运行 `.venv/Scripts/python -m harness.run_user --user data/samples/dev_sample_01.json --system revise_merge`。证据为 `runs/revise_merge/dev_sample_01/r1/`，s01/s02 完成，s03 Dream 因网络失败后恢复并保留 cursor。后续持续重试，主动中止，未产生完整 result.json，不能报告完整准确率、费用或与原版比较。
- 此次只验证部分端到端路径，不能认定 T12 已完成。详细限制及下一步见 `docs/T12_IMPLEMENTATION.md`；未调用测试集。

### F16 Jinyan 本机环境与首次样例验证（2026-11-11，1 个用户、1 次运行）

- 本机原先只有 Python 3.13，缺少项目虚拟环境和 nanobot。现已在项目内安装 Python 3.14.10、创建 `.venv`，以 editable 方式安装固定 commit `5c72ced2feb3b4569cfea1e36c5159114ebadb50` 的 nanobot、pytest、pytest-asyncio，并固定 `jiter==0.17.0`。`pip check`、nanobot 与 harness 导入、初始化和 `harness.run_user --help` 均通过。
- 从示例创建了本地配置 `config/nanobot.local.json`，用户自行填入 key 后，`scripts/smoke_test.py` 实际返回 `pong`。不记录或提交 key。IDE 配置检查时仍指向 Python 3.13，应选择 `D:\7607NLP\.venv\Scripts\python.exe`；尚未核实 IDE 切换结果。
- 数据格式复核：samples 2 人 / 15 题，dev 10 人 / 285 题，test 30 人 / 963 题全部通过 `tools.validate_user.validate`；仅验证测试集格式，没有跑测试集模型实验。18 个项目 Python 源文件语法检查通过。
- 复现命令：`.venv/Scripts/python -m harness.run_user --user data/samples/dev_sample_01.json --system nanobot_default`；输出 `runs/nanobot_default/dev_sample_01/r1/`。8 个会话、2 个检查点、8 道题，耗时 425.9 秒，答案 8/8 正确。
- **本次运行不可作为正式基线**：s02 和 s08 的 Dream 返回 `incomplete (stop_reason: error); cursor kept`。ledger 中失败调用数为 compact 5、dream 33、probe 4。分词表下载也因连接重置失败，报告中的 memory token 417 是回退估算，不是已验证的 cl100k 计数。上述问题尚未解决；不能将残留的上海出差信息直接归因于方法。
- 汇总命令：`.venv/Scripts/python -m harness.evaluate --data data/samples/dev_sample_01.json`；报告 `runs/_eval/report.md`，本地备注 `runs/SAMPLE_CHECK.md`。价格按配置估算，并非账单核验。以上 `runs/` 文件不进 git。
- 文件更新：`.gitignore` 增加 `.bootstrap/`、`.python/`、`.uv-cache/`，避免提交本机工具和缓存。未修改实验代码、方法实现或任务分工；`TASKS.md` 的分工交换是用户原有未提交改动。
- 下一步：排查代理/网络连接、准备分词缓存，再干净重跑样例；T12–T14 尚未开始实现。

### F1 强模型下，原版在短历史上几乎全对（2026-11-10）
- **结论**：用 `deepseek-flash`，nanobot 原版在 2 个手写样例上答对全部 15 题；全量上下文、只追加、截断 50%、摘要 50% 也全对。
- **证据**：`runs/_eval/report.md`（`python -m harness.evaluate`）；T1 笔记第 9 节。
- **影响**：只看选择题准确率区分不了系统。准确率改作"不劣于原版"的约束，主要指标转向记忆大小、残留和成本（proposal 已改）。

### F2 较弱模型下，原版有明显错误（2026-11-09）
- **结论**：用港大网关 DeepSeek-V3.2 跑样例 1，答错 1/8；记忆里有误删（上课日整条丢失）、隐含更新没处理、4 个噪声标记中混入 2 个、跨文件重复。
- **证据**：T1 笔记第 8 节，`runs/t1_try1/`。只有 1 个用户、1 次运行。
- **影响**：支持拓展项 E6（较弱模型对比）：显式整理在模型较弱时可能更有用。

### F3 短历史下，全量上下文又准又便宜（2026-11-10）
- **结论**：样例的完整对话只有 600–860 token。原版要花 12–16 万输入 token 维护记忆，每题只省约 400 token，粗算要提问 300–400 次才能回本。
- **证据**：`runs/_eval/report.md`。
- **影响**：数据必须做长（proposal Scale 改为 15–20 个会话）。

### F4 长历史下记忆会膨胀，并占提示词的大头（2026-11-10，1 个用户）
- **结论**：20 个会话的试点用户，原版记忆从 290 token 涨到约 2,200 token，中间 Dream 清理过两次（s13、s16）。全量对话约 1.4 万 token，是记忆的约 6 倍。每题提示词约 3,200 token，记忆约占 2/3；短样例里只占约 1/4。
- **证据**：`scripts/pilot_growth.py --script data/pilot/long_01.script.json`，输出在 `runs/_pilot/`。
- **影响**：长历史下，"精简记忆能省 token"是成立的。

### F5 长历史下，截断和摘要开始出错，但原版仍全对（2026-11-10，1 个用户）
- **结论**：24 题中，原版、全量上下文、只追加全对；摘要 50% 错 1 题（丢了"脚踝扭伤、12 月 20 日前不跑步"的条件），截断 50% 错 1 题（选成干扰项）。
- **影响**：数据变难就开始有区分度，但还不够难。T7 要增加对条件、例外和多次变化的考察。

### F6 记忆不干净，但答案仍然正确（2026-11-10，1 个用户）
这是一个确实存在的问题，但目前还**没有观察到它直接导致答错**。在试点用户的逐会话快照里，看到四种情况：
1. **旧值以"历史注释"形式保留**：比如 "Harbor Labs (previously Lumen Studio)"、"Penpot (moved from Figma)"、"Pescatarian (updated from strict vegetarian)"，到 s20 共 5 处。这些标明了是过去的事，不算错，但每次调用都要为它们付 token。
2. **有一段时间旧值被当成当前值**：s12 用户说"在 Harbor Labs 的第一周很顺利"（隐含换工作），Dream 没有直接更新，而是记成 "Unresolved: Harbor Labs conflicts with Lumen Studio as employer — confirm..."，USER.md 仍写在 Lumen Studio 工作。直到 s13 用户提到"我在 Harbor Labs 的新经理"，才改过来。我们的检查点恰好没有落在这个时间窗口里。
3. **Agent 自己的建议被记成用户的事实**：s09 助手建议"每周中间加一次轻松跑"，Dream 记成了用户的习惯 "plus one easy midweek run (currently Thursday)"。用户从没说过。这和 nanobot Issue #4212 报告的现象一致（推断出的事实被当真）。另外，换工作后仍保留 "Junior"，但用户在新公司没说过自己是初级职位。
4. **过期内容要等 Dream 碰巧清理**：东京出差过期后，相关条目又留了 7 个会话；样例 2 的请假过期后一直没清，因为之后没有新对话，Dream 不会运行（T1 笔记第 9 节）。

**为什么答对了**：注释写明了"以前"；回答时注入了当前日期，模型能自己推断过期；选择题的选项本身给了提示。也就是说，正确性依赖回答模型的推理能力，而不是记忆本身干净。

**为什么仍然算问题**：
- 成本：冗余内容每次调用都要付费；
- 脆弱：较弱模型（F2）、开放式任务（比如写个人简介时可能带出旧公司，MEMORY.md 里确实还留着 "Drafts name Lumen Studio"）、检查点落在情况 2 的窗口里，都可能答错；
- 情况 3 是没有来源的错误事实，会一直留在记忆里。

**影响**：
- T10 不能只做字符串匹配，要区分"当作当前值的旧值"（有害）、"标为历史的旧值"（冗余）和"没有来源的推断"（错误）；
- T7 要把检查点放在隐含更新之后紧接着的位置，并考虑加开放式题目；
- 这三类正好对应 CurateMem 的设计：改写后检查、旁路索引记录来源、到期由程序清理。

### F7 Dream 也会把用户偏好写进 SOUL.md（2026-11-10）
- **结论**：比如"推导时给出完整步骤"这个例外条件，只存在于 SOUL.md。
- **决定**：原版不限制权限；记忆大小按三个文件合计；CurateMem 不写 SOUL.md，偏好写进 USER.md。

### F8 维护成本是大头，而且波动很大（2026-11-10，1 个用户）
- **结论**：试点用户上，原版维护共约 101 万输入 token、5.2 万输出 token，按无缓存高峰价约 $0.37，耗时约 8 分钟；单个会话的 Dream 从 1 万到 13.5 万输入 token 不等（s12、s13 分别跑了 10 次和 7 次调用）。每次压缩调用约 7–9k 输入 token，大部分是固定提示词。
- **影响**：
  - 按 c5 检查点时的每题提示词粗算，原版要比全量上下文多回答约 100 题才回本（无缓存价）。
  - 省 token 最大的空间可能在维护阶段，而不是提问阶段。这是一个**未验证**的想法，可以交给方法组试：没有值得长期保存的候选事实时跳过 Dream。

### F9 缓存会让费用对比失真（2026-11-10）
- **结论**：DeepSeek 会缓存相同的提示词前缀，后跑的系统更容易命中。
- **决定**：比较时一律按无缓存价格计算，实际花费另列一栏；正式实验交错运行。
- **未解决**：全量上下文的前缀很稳定，真实使用时缓存命中率高，算上缓存后可能比原版便宜得多。报告里要单独讨论（见第 3 节）。

### F10 提问时模型会尝试调用工具（2026-11-10）
- **结论**：记忆里找不到答案时，DeepSeek 会把 `read_file` 的工具调用标记当成文字输出。
- **处理**：提问里写明"这一轮没有工具"，这类输出单独标为 `tool_attempt`。

### F11 LLM 渲染对话时的两个问题（2026-11-10）
- **噪声被织进任务**：比如"先去 Tamberlyn 礼品店看看"，噪声变成了和任务有关的信息。原版保留的 4/20 个噪声标记都是这种情况，所以这个"噪声保留率"不可信。
- **渲染时多出了剧本里没有的用户事实**：比如 s04 用户说"早上不要排会"，剧本里没有这一条，因此金标准里也没有。
- **影响**：T7 要加约束和过滤：噪声标记在对话里只能出现一次，助手不能提到它；用 LLM 检查用户有没有说出剧本以外的个人事实。

### F12 实际花费和预算估算（2026-11-10）
- **试点实际扣费**（按 ledger 里的缓存命中计算，高峰价）：原版 $0.156，只追加 $0.034，摘要 $0.022，全量上下文 $0.009，截断 $0.004，合计约 $0.23。如果按无缓存价，原版是 $0.387。
- **渲染费用当时没有记录**；从 2026-11-10 起，每次调用都记在 `data/render_usage.jsonl`（不进 git）。
- **正式实验粗估**（实际扣费，高峰价，未验证）：每个"自己维护记忆"的系统，每个 20 会话的用户约 $0.16。正式实验 6 个这样的系统（原版、prompt-only、ReviseMerge、CurateMem、2 个消融）× 30 用户 × 2 次重复，约 $58；其余基线约 $4；开发集试跑约 $10；生成 40 个用户约 $3–8。合计约 $75，误差可能有 ±50%。CurateMem 的调用次数还不知道。
- **省钱办法**：在非高峰时段跑，价格减半（高峰是 UTC 01:00–04:00 和 06:00–10:00 的工作日，也就是香港时间 9–12 点和 14–18 点）；重复从 2 次减到 1 次；测试用户从 30 减到 20。

### F13 生成的数据能拉开差距：原版在 dev_002 上答错 4/29（2026-11-11，1 个用户、1 次运行）
- **结论**：17 个会话、29 道题，原版准确率在 5 个检查点上为 0.80 / 1.00 / 0.67 / 1.00 / 0.80。4 道错题中 3 道选了旧值、1 道选了干扰项。手写样例和试点用户上原版都是全对（F1、F5）。
- **错因是记忆本身错了，不是数据问题**（c3 的记忆快照）：
  1. **显式更新被当成任务**：s11 用户说 "I've switched from Excel to Tableau for my work"，Dream 记成了 "Draft for the Excel→Tableau switch"（帮用户写通知的任务），USER.md 仍写 "Works in Excel"；
  2. **隐含更新没处理**：s14 用户说 "my first week at Bluepeak Systems"，USER.md 仍是 Kestrel Games（和 F6 情况 2 相同，这次检查点正好落在窗口里）。
- **两个错误出在不同阶段**（查 `history.jsonl`）：
  - Tableau：整合器把它写成 `[ephemeral] Active objective: draft ... email reflecting the Excel→Tableau switch`，当成了当次任务的一部分，没有作为用户事实提出来。**错在第一阶段（挑选）**；
  - Bluepeak：整合器正确标成了 `[correction] Quinn's workplace is now Bluepeak Systems ... superseding the Kestrel Games role`，但后面加了 "confirm before overwriting profile"，Dream 就没有改 USER.md。**错在第二阶段（更新）**。
  - 注意：nanobot 的提示词里已经有 `[correction]` 标签和"原地替换"的规则（`consolidator_archive.md`、`dream.md:21`），但这两处仍然失败。
- **其他观察**：记忆从 203 涨到约 4,000 token（17 个会话后），是全量对话的约 1/3；到最后记忆里有 8 个旧值标记、1 个过期标记（Kuala Lumpur）；噪声 0/17 被保留，说明新的渲染约束（F11）起作用了，Dream 对真正的闲聊过滤得很好。
- **花费**：这一次运行实际约 $0.14（维护约 97 万输入 token，其中 72 万命中缓存）。
- **证据**：`scripts/pilot_growth.py --script data/dev/scripts/dev_002.script.json --system nanobot_default`；`runs/nanobot_default/dev_002/r1/`。**注意**：这次用的是旧版 dev_002（commit `39c6b70`）。T9 修了剧本生成的问题后，dev_002 已经重新生成（F14），现在的 dev_002 和这里的不是同一份数据。
- **影响**：
  - 准确率不再是摆设，可以作为主要指标之一，而不只是"不劣于"的约束。这要等 T15 在 10 个开发用户上确认，1 个用户不能下结论；
  - 错误类型正好是 CurateMem 要处理的：取代关系没识别出来；
  - 噪声保留率可能整体接近 0，这一项可能区分不了系统。

### F14 人工抽查（T9）：对话质量可以接受，剧本生成有一个问题已修复（2026-11-11）
- **范围**：从 10 个开发用户里每人随机抽 2 个会话，共 20 个，逐条读用户发言；另外对全部 171 个会话做自动统计。抽样脚本见本条末尾。
- **合格的方面**：
  - 剧本要求的原话都在用户发言里，任务占对话的主体，闲聊只说一次，助手不重复闲聊里的名字；
  - 判官没有发现剧本以外的用户事实（171 个会话里 0 个警告）；
  - 平均每个会话 10 轮、约 560 词。
- **发现并已修复：同一会话里同一属性出现多次**。剧本靠后时，可用的会话不够，几次变化被挤进同一个会话。例如同一次对话里先说"钢琴课从周四改到周三"、又说"从周三改到周二"；或者刚说完"我搬到荃湾了"，接着说"你知道的，我住在荃湾"。40 个用户中有 20 个受影响（5 个开发、15 个测试）。
  - 修复（`gen/script_gen.py` 的 `place()`）：每个会话里每个属性最多出现一次；复述最后安排；放不下的变化或复述直接去掉。
  - 修复后 40 个用户 0 处冲突；各类条目的数量和修复前基本一样。
  - 只重新生成受影响的 20 个用户，其余 20 个保留原剧本和已渲染的对话（它们没有这个问题），省了一半渲染费用。代价是这 20 个用户的剧本在新代码下不能从种子完全复现，但剧本文件都在 git 里。
- **重新生成时引入的小问题（已修代码，数据不重做）**：`generate.py` 部分重新生成时没有把同一划分里保留下来的剧本算进"已用名字"，结果 155 个闲聊名字在同一划分的两个用户之间重复。没有跨开发/测试的重复，也没有同一用户内的重复；每个用户在独立的工作区里运行，所以不影响任何指标。代码已修，数据不重做（要再花约 $1.8）。
- **另有 1 个测试会话保留了剧本以外的事实**（test_022 s07："和室友合住"），4 次改写都没去掉，已记为警告。它和剧本里的属性不冲突。
- **发现但没有修，作为局限写进报告**：
  1. **事实插入得比较生硬**：常见 "Also, I'm allergic to dairy." 这种和任务无关的一句话。真实用户很少这样说，这可能让记忆系统更容易发现事实，**数据可能比真实情况简单**；
  2. **显式更新大多带旧值**："moved from X to Y" 这类说法占更新的 56%（63/113）。隐含更新只有约 12%，所以"没说旧值"的情况考得不多；
  3. **16/512 条原话在句首是小写**（例如 "my project is due on November 10."），因为要求一字不差。不影响内容；
  4. **7 个会话超过 12 轮**（最多 20 轮），超过提示词里的要求，不影响使用；
  5. **任务和事实偶尔撞题**：例如在"帮我列搬家清单"的会话里说"我刚从大埔搬到红磡"。
- **影响**：数据格式正确、没有多余事实，可以用于实验；第 1、2 条说明我们的数据偏"干净"，原版在真实使用中的问题可能比我们测到的更多。
- **复现**：`runs/_t9_sample.txt` 是抽样输出（不进 git）。抽样方法：`random.Random(9)`，每个开发用户抽 2 个会话。

### F15 错误分析工具，以及已有运行里 6 道错题的归因（2026-11-11，2 个用户，初步）
- **工具**：`scripts/error_analysis.py --user <用户文件>`。对每道错题，在三个地方搜正确选项的关键词（日期认多种写法，其他词要命中一半以上）：截至检查点的 `history.jsonl`、检查点的记忆文件、以及模型选的错误选项在不在记忆里。自动标签：

  | 标签 | 含义 | 阶段 |
  |---|---|---|
  | not_extracted | 正确值没进 history | 整合器（挑选） |
  | as_task_only | 进了 history，但只在 `[ephemeral]` 行里，被当成当次任务的一部分 | 整合器（挑选） |
  | not_applied | history 里作为事实记下了，但记忆文件里没有 | Dream（更新） |
  | not_in_memory | 没有 history 的系统（截断、摘要等）保留的内容里没有 | 压缩 |
  | conflict | 记忆里同时有正确值和选错的值 | 记忆里新旧并存 |
  | answer | 记忆里有正确值、没有错误值，仍然答错 | 回答 |

- **在已有运行上的结果**（试点用户的 5 个系统 + 旧版 dev_002 的原版；6 道错题，自动标签和人工阅读一致）：
  - 原版 4 道：not_extracted 1（项目从没进 history）、as_task_only 2（Tableau，两个检查点各一次）、not_applied 1（Bluepeak）；
  - 截断 1 道：not_in_memory（出差地点被截掉）；
  - 摘要 1 道：conflict（记忆里同时有"周六早上跑步"和"12 月 20 日前不跑"，模型选了前者）。
- **初步结论**：原版的错误**3/4 出在整合器**，不在 Dream。这和我们原先"主要改 Dream"的直觉不同，说明 CurateMem 的第 1 步（整合器显式挑选候选事实）可能比第 2 步更关键。**只有 2 个用户、4 道题，不能下结论**，要等 T16。
- **局限**：关键词匹配会被"moved from Excel"这类历史注释骗到；as_task_only 只看标签，不看语义。自动标签只用来排序，正式分析时仍要人工核对每道题（报告里写明人工核对的比例）。
- **复现**：旧版 dev_002 用 `git show 39c6b70:data/dev/dev_002.json` 取出。

---

## 3. 已知问题（尚未解决）

| # | 问题 | 状态 / 负责 |
|---|---|---|
| Q1 | 开启思考时温度设置是否生效 | 未核实；T15 看两次重复之间的差异 |
| Q2 | 截断基线比原版每题多 5 个 token，原因未查明 | 不影响准确率 |
| Q3 | 算上缓存后，全量上下文和原版的成本对比 | 未细算；Jinyan Shen（T15/T18） |
| Q4 | 选择题偏容易：选项本身提示了答案 | 考虑在 T7 加开放式题目 |
| Q5 | F6 中的三类残留如何自动区分 | T10（Jinyan Shen） |
| Q6 | 退出时 `async generator already executing` 警告 | 不影响结果 |
| Q7 | 截止日期未知 | 查 Moodle |
| Q8 | ~~渲染器的过滤偏严~~。已解决（2026-11-11）：判官不再把"这次回答用表格"这类请求、以及用户自己的名字算作额外事实；重试改为 4 次；如果改写反而丢了原话，就退回第一次通过硬性检查的版本，额外事实记为警告 | 已解决 |

---

## 4. 已做的决定

| 日期 | 决定 | 原因 |
|---|---|---|
| 2026-11-09 | 固定 nanobot commit `5c72ced` | 可复现 |
| 2026-11-10 | 模型改用 DeepSeek 官方 `deepseek-flash`，思考强度 low | 港大网关限流严重；官方已无 `deepseek-chat` |
| 2026-11-10 | 准确率作为"不劣于原版"的约束，标准在开发集上事先定好 | F1 |
| 2026-11-10 | 每个用户 15–20 个会话 | F3、F4 |
| 2026-11-10 | 比较费用按无缓存价，系统交错运行 | F9 |
| 2026-11-10 | 原版不限制文件权限，三个记忆文件合计 | F7 |
| 2026-11-10 | 拓展项 E6 由"更强模型"改为"较弱模型" | F1、F2 |
| 2026-11-10 | 分工：Ruixin Gu 负责数据，Zihan Miao 负责方法，Jinyan Shen 负责评测 | 第 1 棒不计工作量，剩余工作平分 |



T13 delivered (2026-11-12): implementation and development functional regression complete; latest local suite 91 passed. All 19/17 sessions completed; probes 26/28 and 28/28; source/index audits errors=[]. Known semantic defects and a dataset inconsistency remain disclosed in docs/T13_REVIEW.md. See docs/T13_ACCEPTANCE.md. No additional paid calls; T14 and formal test-set experiments not started.

### T14 实现交付（2026-11-12）

两项消融已注册并完成本地集成验证；定义及证据见 `docs/T14_ACCEPTANCE.md`。没有新增 DeepSeek 调用，也没有可报告的消融效果或成本优势。完整方法的筛选后候选缓存不能用作“去掉挑选”的实验输入；固定覆盖仍可能被共用语义保护拒绝，正式实验必须报告拒绝和 cursor 未推进情况。

### 交给 Zihan 前的独立准备（2026-11-12）

新增 batch 零调用预览、JSON计划、按用户/重复轮换系统提交顺序；派生基线保留原版前置依赖并提前检查。方法英文稿已写入 REPORT_DRAFT 第4节。当前实现和限制见 docs/T13_ACCEPTANCE.md、docs/T13_REVIEW.md、docs/T14_ACCEPTANCE.md；本地打包工具不属于项目运行依赖。

离线代码检查发现正式计费风险：evaluate.py 使用主模型价格给汇总 token 计费，而可选 pro 裁决为混合模型；正式对比前必须改为逐 ledger 行按 model 计费。此项交给评测联调，不把现有汇总称作正确的混合模型成本。没有新增 API 调用；T12 独立长会话验证、T15 标准/预算冻结及正式实验均仍未完成。

### F28 T10指标与离线链路实现（2026-11-12，1个既有短样例）

实现证据包、静态/误删指标、可选裁判及evaluate汇总；初始122项测试通过。只读取检查点以前的对话，未知不填成零，标记命中不直接当语义错误。修复r*误匹配测试临时目录run的问题。此阶段尚无真实语义评分，后续由F29–F31补验。

### F29 T10首次真实裁判校准（2026-11-12，样例c2）

修复思考模式tool_choice不兼容，low输出16384截断后改none；历史残留误报修正。原判与Codex补丁分存，引用真实不代表蕴含正确。c2必需事实7/7、条件1/1；Codex复核精确率22/26（33条、覆盖78.8%），单点校准非正式效果。4次调用含失败，配置估算含缓存$0.01922331–0.03844662，非实际账单；当时126项测试通过。

### F30 T10过渡验收暴露漏检及首份用户核对（2026-11-12，1个样例）

过渡独立提示、重复锚点拒绝、资格缺此前用户证据时显式弃权已接入，129项测试通过。到期/改写目标检查通过，但删除过敏句被误判full且引用定位错误，校验拒绝评分，未当作0误删。5次调用含无效响应，配置估算$0.01601349–0.03202698；此阶段未通过完整技术验收，后由F31修复。

用户提交H1–H8：岗位/默认时区判正确，旧周末来访错误，菜单/入职月/重复性不确定，options prepared解释为提供选项，到期删除正确。原回答及与Codex分歧保留在tests/fixtures/t10_acceptance.json的human_review中；1次运行8项，不是20次运行，盲审独立性未建立。

### F31 T10漏检修复与短样例技术验收完成（第三轮，1个样例）

增加AFTER-only核查，不读原对话、初判after结论或预期标签；整条记忆、文件与标题均未变时用直接保留证据，避免模型漏读原样内容，完全未变不额外调用核查。删除明确过敏句判missing、保留/改写判full、已结束出差not_required；历史失败保留，构造对照不算原系统结果。

136项项目测试通过；2检查点+9对实际过渡共11/11已评分，输入问题0，零API复验可重算引用、补丁和指标。11/11是链路覆盖，不表示与人工100%一致。第三轮19次响应含连接错误/重试和无效JSON，配置估算$0.02817033–0.05634066；三轮T10合计约$0.0634–0.1268，非实际账单，不含最初原版样例费用。T10实现与短样例技术验收完成；T15仍需开发集扩大校准、统一政策、20次运行人工核对和正式协议冻结。没有进入测试集或宣称方法优于基线。

### F32 T10交付文档整理（2026-11-13）

沿用TASKS记进度、FINDINGS记发现、C_HANDOFF记交接。T10统一入口为docs/T10.md；6份过程文档及51份分散JSON先在本地runs/t10_cleanup归档，再从docs清理。最终可复验输入/原判/补丁/用户核对合并为单一tests/fixtures/t10_acceptance.json，复验脚本可导出缓存。不提交API配置、runs、环境或第三方源码。无新增API调用。

### F33 T11 prompt-only实现与本地验收（2026-11-13，未新增模型运行）

注册prompt_only，继承NanobotDefault，只增加实例作用域的Consolidator提示增量及工作区Dream覆盖。提示覆盖事实挑选、条件/主体、直接更新、去重及时效，并明确当前有用临时事实可越过原SNIP两周阈值；不提供gold或候选索引，不添加程序检索/关系计划/到期删除/语义guard。原版维护频率、工具、cursor/失败处理和无工具回答保持原路径。

11项新增测试验证真实MemoryStore覆盖、并发及候选hook隔离、异常恢复、持久化语义、维护阶段/频率等；完整项目147 passed。T10离线归档11个证据包、3组对照仍通过。已用run_batch dry-run预览原版和prompt_only在短样例replay11的2个任务，没有发起API或测试集实验，因此没有准确率、记忆质量或成本优势结论。提示hash保存在各运行workspace/prompts/prompt_only_manifest.json。交付说明仅新增docs/T11.md；真实配对效果和人工校准留T15。

### F34 T11真实端到端短样例及语义核查（2026-11-13，1个用户）

用户授权API测试。prompt_only/dev_sample_01/r1的8会话Dream完成、8题全对，52次调用无失败、108.2秒；输入221943、输出11638、缓存146304，最终记忆256token。较早原版r1为8/8、47次调用、最终321token，仅作开发参照，不是同批随机配对。新运行记忆较小但累计token/调用更多，不宣称成本优势。

s04归档把明确的周三快手晚餐更正写成待用户确认，Dream延续；另有助手花生油建议变持续指令、零食选择长期待办等问题。雇主/饮食/过敏/课程/回答例外保留，上海到期移除，姐姐饮食主体未串。没有手改记忆或挑选重跑结果。

额外T10两次真实裁判：c1有效；c2把job title not stated判supported无用户引文，严格校验拒绝，无c2自动精确率。Codex逐条原文核对c2必需事实7/7，属于assistant复核，不当独立人工标注。裁判元信息来源边界留T15，未放宽规则凑通过。运行配置估算含缓存$0.01877–0.03754，评测$0.00523–0.01046，合计$0.02400–0.04799（非实际账单）。

147项本地测试与原T10复验仍通过；单一可分享证据tests/fixtures/t11_smoke.json、离线复验scripts/check_t11_smoke.py，用法及问题集中docs/T11.md。没有正式测试集实验；T15多用户比较和评分政策校准仍待完成。

### F35 T11交付复核与文档统一（2026-11-13，无新增API调用）

重新对照实现、真实测试记录和费用，统一docs/T11.md为“交付内容—提示设计—观察变化—已知缺陷—复验—T15边界”入口，同步README、TASKS、C_HANDOFF、METHOD及英文报告的基线说明。未修改提示资产或为了凑评分改动记忆/裁判规则。

单样例相对较早原版：最终记忆321→256（约少20.2%），平均回答输入1270.4→1205.1（约少5.1%）；准确率同为8/8，调用47→52（约多10.6%），累计输入174847→221943（约多26.9%）。这些是历史参照观察，不是同批随机比较，不能写成整体效果或总成本提升。保留菜单待确认、任务残留及c2评分拒绝等限制；T11开发/端到端链路已完成，T15正式校准与T19 Demo尚待后续。

### F36 T15首次离线准备：格式通过，数据/计费/证据缺项仍在（2026-11-13）

开发集10用户、171会话、285题格式校验无错，逐文件hash及待执行队列写入runs/t15/readiness.json；脚本scripts/check_t15_readiness.py不打开API配置、不读取正式测试集、不调用模型。replay401为两个开发用户生成4个原版/prompt-only任务和8个方法/消融任务，仅预览，无新效果或成本结论。

dev001 c3_p04仍把11月2日gold设为家中且无东京选项，用户原文却明确在东京到11月4日；未修改gold掩盖冲突。evaluate仍按主模型价格给汇总token计费，不足以用于混合模型正式比较。交接引用的T12_IMPLEMENTATION、T13_ACCEPTANCE、T13_REVIEW、T14_ACCEPTANCE在当前docs及Git清单缺失，相关方法历史运行也不在本机；既不能认证历史效果，也不能据此认定实现失败。统一待办和分批方案见docs/T15.md，T15保持进行中；没有冻结参数、费用上限或完成20次人工核对。

### F37 T15逐模型计费修复与离线回归（2026-11-13，无API调用）

evaluate由主模型汇总价改为逐ledger响应model计价，包括失败/重试已报告用量；截断/摘要从同用户/replay的nanobot_default继承维护，报告reference不改变依赖来源或价格。对缺失/损坏账本、缺价、非法token和stage用量/调用次数不一致显式记问题，对应费用不可用，避免主模型回退及只平均有效子集。自身与含依赖维护的缓存估算分列，保留兼容字段billed_cost_usd_per_user但明确它是历史配置估算，非账单。cost_details.json提供模型/响应/失败次数和缺测原因。

新增16项独立合成计费测试；完整项目163 passed。两份现存单模型短样例ledger离线汇总均无问题：原版缓存估算$0.0324633，prompt_only $0.037535124，与此前记录相符。本机产物runs/t15/cost_regression/，无模型重跑；混合模型行为由合成价格测试验证，未冒充真实混合模型实验。T15仍待开发数据/评分政策、记忆与固定提示分报、预算及协议冻结；没有进入正式测试集。

### F38 连续旅行导致的开发题冲突：两题修订与生成器修复（2026-11-13，无API调用）

规则扫描开发集10用户、51检查点、285题发现dev001/c3_p04及dev007/c3_p02把旧旅行结束后的“在家”作为新旅行进行中答案；前者11月2日应在东京，后者10月22日按原有截止日含当天规则应在新加坡。用户要求继续修改后，已同步修订渲染数据和剧本的两题选项、答案角色及tests_items；原文、时间、其余题目/状态均保留。未虚构逐题人工标注或改旧运行的分数。

gen/script_gen.py版本0.2先按属性选择有效临时事件，避免随机候选竞争使旧到期题压过新行程；已开始且已知的多个有效事件按后出现者优先，无有效事件只用最近结束事件。修订清单data/dev/revisions/20261113_temporal_probes.json保存完整旧/新题、原始字节及跨换行符的规范JSON哈希。免费脚本scripts/check_dev_consistency.py检查生成状态/记忆金标准/剧本题一致性及有效临时状态答案，readiness已接入。检查前重现2错，修订后0规则问题；不等于完整语义零错。

新增45项回归（含40个纯代码开发剧本种子、截止日/连续及重叠旅行/未来事件、修订前错误重放），项目208 passed，T10/T11离线证据仍通过。未读取/修改正式测试数据、未重新渲染对话或启动新付费运行。评分政策、记忆/固定提示分报、配置及预算冻结仍待T15继续完成。

### F39 检查点裁判政策分版及脱敏设置核对（2026-11-13，零API）

新增t15-conservative-v1：缺明确用户证据的“岗位未说明”属未证实元信息，用uncertain保留分母/覆盖率；用户明确说未提供信息时可引用该范围，具体虚构岗位仍error。不将无效响应自动改为unknown或supported，严格引用校验和指标公式保持不变。政策含月份/时区推断、重复范围及助手提案边界；7项合成/缓存/拒绝回归验证实现约束，不代表模型已遵守语义政策。

新checkpoint请求identity含政策名和提示hash，旧缓存不直接复用；transition协议未改变。T10脚本显式legacy-v1复验历史11包/3对照，不将旧评分冒充新政策结果；T11历史c2仍拒绝。新政策下c1/c2预览为2待评，无新裁判调用，旧fixture保持不变。

readiness增加可选--config白名单检查，仅存公开模型参数/凭据设置存在性，拒绝输出provider配置、密钥/密钥hash及未知裁决环境原值。当前deepseek-flash/low/temperature0/Asia/Hong_Kong，无economy及独立裁决，无配置缺价问题；非余额/网络/实际运行验证，阶段可覆盖effort。2项脱敏测试通过；项目共217 passed，数据规则和T10/T11历史证据通过。预算、开销分报、新政策真实响应及20次人工核对尚未完成，不启动正式实验。

### F40 小批次停止阈值及系统提示构成观测（2026-11-13，零API）

run_user/run_batch/memory_judge支持budget-usd及max-calls。在base provider物理请求前检查，含重试/流式；进程内带限制时串行，batch仅workers=1、无rerun，传递剩余额度并按批冻结公开价格。未知价格提前阻止，子失败/账本无法核实即停止后续任务；拒绝覆盖旧中断目录，保留ledger、budget_status及run_user progress，未完成无result。费用是配置peak无缓存的已观测响应阈值，一次在途响应可越过，供应商未报告用量不能重建，不宣称账户硬上限。新增运行保存输入SHA256；未改旧运行分数。

观测ContextBuilder实际装入的三类记忆正文，不改提示或保存正文；报告完整系统提示/去掉记忆正文/边际差值的cl100k或回退分词代理。其余提示不全固定、也不含题目/运行时消息/历史，不能按比例冒充API美元拆分。历史缺项n/a、部分覆盖不外推，API费用独立。既有两份账本离线汇总成功且新分项n/a符合预期；报告runs/t15/accounting_regression。

新增20项测试，含真实provider重试预算隔离、并发/流式共享、批次跨任务额度及失败停止、非法阈值/预览/旧目录保护、真实系统提示不变和统计缺测；项目237 passed，T10/T11历史证据及开发数据规则通过。已预览c1/c2新裁判$0.10/4响应及4次基线配对$2/400响应，两者是未冻结建议、非费用预测，未调用API。实际供应商行为、新政策语义校准、20次人工核对及实验协议仍待验证。

### F41 预算内真实裁判与基线试跑（2026-11-13）

用户批准裁判$0.10/4响应、基线$2/400响应。首批裁判4次连接失败，沙箱外无密钥端点检查HTTP401证明可达；用户另批准最多4次追加尝试，费用阈值累计不变。仅为DeepSeek绕过代理后，收到一次缺少claims[26].memory的真实输出，严格拒绝且保留原文。明确checkpoint字段要求后c1/c2各一次通过，不改schema/来源约束或旧响应，新提示hash隔离缓存。共7次尝试、无缓存估算$0.0470895；不是语义零错或人工校准完成。

基线replay401按用户轮换系统。dev001原版25/28、最终记忆3186token、136响应、无缓存估算$0.3342459；prompt_only23/28、1214token、136响应、$0.3145947。两者19会话维护完成、账本失败响应0及费用核对问题0；分别3/4条异步流清理警告保留。小记忆/较低输入不能代表准确率不劣于。dev002 prompt_only用完剩余128响应，保存17会话/4检查点后在答题中断，无result；dev002原版未启动。整批2/4完成、恰好400响应，基线估算$0.9554688、含裁判$1.0025583，非供应商账单；未自动追加调用或覆盖重跑。

真实账本提示构成全部缺测，定位为AgentRunner.prepare_prompt在后台线程构建提示，ContextVar内赋值未回传。改为每probe独立共享槽并在退出重置，新增实际后台worker与并发隔离测试，项目239 passed；提示、请求与费用记录不变。已启动进程的缺项仍n/a，不补造历史统计。T10/T11历史复验通过。

scripts/report_t15_pilot.py生成逐模型费用/维护完整性/输入hash核对及原文/逐条裁判人工工作表至runs/t15/authorized_20261113，自身不调用API。T19草稿仍缺CurateMem同样例证据；已补报告评测段落。20次独立人工核对、新的完整开发配对、方法长会话验收及协议冻结仍待完成，未运行正式测试集。细节见docs/T15.md。

### F42 开发配对补齐与T19真实演示交付（2026-11-13）

用户继续下一步后，沿用原$2开发运行费用额度剩余部分并追加最多400响应。dev002/r402先prompt_only再原版，均28/28、17会话维护完成，130/128响应，费用估算$0.2908614/$0.3007203；真实提示构成分项均28/28，验证跨线程修复。原版最终记忆2627token、prompt_only1652token。两份账本失败响应和费用问题均0，清理警告分别保留2/1条。dev001继续采用r401同批25/28与23/28，四个完整运行已齐；不拼接旧中断、不把两用户外推总体。

本轮余款及次数内运行CurateMem dev_sample_01/r403：8会话维护、8/8、70响应、零失败；cursor=archive=8、14索引/11活跃事实、来源/索引审计errors=[]；最终263token、无缓存估算$0.1030194。短样例非方法长会话验收，未新增独立语义裁判；快餐要求仍分散重复表达。原版历史参考321token、47调用，CurateMem70调用且输出更多，估算费用更高，不作总成本降低结论。

T19静态演示及公开JSON证据包已完成，含原版/prompt_only/CurateMem指标、真实快照、逐题结果、到期前后和失败边界。生成器核对输入hash、覆盖、维护状态、账本及审计；原版无运行时输入hash的限制明确标注，不是同批benchmark。新增2项保护测试确保hash错误或维护未完成不能覆盖演示稿；241 passed，T10/T11历史证据通过，可不依赖runs或密钥零API重建。

本轮新增328/400响应；开发运行含旧中断及Demo累计$1.6500699，裁判另计$0.0470895，总估算$1.6971594，非账单。汇总脚本自动选择新配对并保留全部批次成本，生成人工核对工作表，未冒充20次人工标注。更新任务表、交接及英文报告。T19完成；T15仍待方法长会话/消融开发验收、20次人工校准与协议冻结，正式测试未运行。

### F43 人工局部标注与裁判离线候选（2026-11-13）

已收到同一短样例两个检查点的12条局部标注，含8条claim、2条gold、2条残留/人物归属；最终分歧A1/A3/A4/A12。A6在补充相邻偏好/例外条目后由用户明确修订，A9在澄清旧时间线及星期缩写后明确修订。原始选项、理由、修订历史和绑定输入/裁判hash均保留；中文回复转码问题已从UTF-8源恢复，旧副本/hash留档。未把选择性局部标签当作裁判总体性能、12次运行或完整检查点验收，完整运行人工验收仍0。

用户明确回复“采用三条草案，先做离线验证”。显式候选t15-calibrated-v2允许有用户约束支持的保守执行提醒、范围清楚且核对完整来源的缺失信息概括；无后续回复的一次性建议，其持续待办状态为uncertain；明确完成后仍待确认则error。默认仍是旧v1，旧分数/缓存不变。checkpoint独立prompt hash/身份，schema及transition协议不变；judge、metrics和evaluate可显式选择政策。无自动补字段、重写无效响应或把助手单方引文当支持性用户规则。

独立于原例的模拟输出测试验证协议、来源约束、unknown覆盖、缓存隔离、实际请求传递与报告读取；不是模型语义结果。真实旧缓存预览v1命中2份、候选待评2份；候选metrics的11个证据包均unjudged。T10/T11历史复验通过，所有原始裁判hash核对不变。详情及最终测试数见docs/T15.md#technical-details。本轮无新API，费用仍$1.6971594历史配置估算；跨用户真实输出、20次人工核对与研究协议冻结仍未完成。

### F44 v2真实输出、配置隔离及其他用户人工片段（2026-11-13）

首轮最多2响应及原裁判余款内：low/16384 c1输出16384token、finish=length，工具JSON截断，拒绝且不缓存，费用估算$0.0221589；none/16384 c1有效、$0.0065229，但漏看用户Perfect而将已接受晚餐判错。配置差异不混为政策效果。用户明确追加新批次$0.10/2响应，保持提示、low/32768完成c1/c2，估算$0.0436929，均通过结构/引文校验。

新low/32768与人工原标注严格对齐9项，A1/A2被合并、A12被拆分，3项仍待边界核对；不把合并判断复制成多条一致。A4及已接受晚餐等与已核对项相符，A3仍uncertain/用户supported，类似任务状态在两检查点也有差异。格式校验不证明语义/原子性正确，候选不切换默认。

scripts/compare_t15_policy.py按packet、policy、模型、effort、max_tokens及原子引文隔离，不强行按claim序号或子串匹配；新增3项错误对齐防护和1项配置隔离测试。报告生成器不再覆盖已有人工工作表，写独立.generated.md副本，新增1项保护测试；项目258 passed。原缓存与人工标注hash不变。

其他开发用户首次人工片段B1确认项目段落未保留截止日；B2旧项目是否继续活跃为uncertain，不据此改gold/断言旧项目结束；B3到期旅行移除非误删，仅限到期判断。原文、完整快照及hash绑定在annotations/holdout_batch01.json。累计15条局部标注，不是15次运行，完整运行人工验收仍0；新片段没有v2评分。

本阶段4次响应估算$0.0723747；裁判累计$0.1194642，全部运行含旧中断/Demo累计$1.7695341，非账单。授权响应均已用完，停止继续付费。下一步仍需跨用户语义校准、20次完整运行核对、方法长会话/消融及协议冻结。


### F45 对齐审查与v3离线候选（2026-11-13）

assistant审查A12仅对应pending子项，A1/A2是一个复合判断，不复制为两条独立一致。原输出、人工标签和严格对照未改，审查绑定输入/输出hash，不新增人工标签。

用户确认B2边界先离线验证，新增显式t15-scoped-v3：新项目不自动证明旧项目结束或并行；明确并行/结束按原文范围判断，唯一当前项目的歧义只登记不改gold。沿用已确认的推导提醒原则，澄清核查约束与扩大禁止，要求独立状态拆分。默认v1、原v2提示hash、schema及transition保留。

新增7项技术测试，完整项目265 passed，T10/T11历史复验通过。短样例预览待评，dev001导出28包全unjudged，c1/c4计划未执行，不能称模型语义已通过。B2已用于v3规则开发，不可作其独立验证。标签仍15，完整运行验收0，无新增API，累计仍$1.7695341估算；新例真实验证、方法长会话/消融、20次核对及协议冻结待做。


### F46 消息ID引用传输候选（2026-11-14）

v3首次新证据真评因2处引文不逐字匹配被严格拒绝，差异为data/Data及弯/直撇号，数据本身无U+FFFD损坏。按约定无效即停，第二份未发，1响应估算$0.0442638。裁判累计$0.163728，所有运行$1.8137979，非账单。

用户明确同意先实现并离线验证source-id-v1：checkpoint模型只给消息ID，程序生成完整原文审计引用；原始ID响应与canonical分开保存，缓存读取重验生成结果。默认逐字协议、旧失败、记忆锚点、用户角色/覆盖校验和transition身份保留。新协议独立prompt/schema/hash，不自动修复旧输出，不证明语义蕴含或最小证据定位。

新增7项测试，完整项目274 passed；T10/T11历史复验通过。两份新证据仅作source-id零API预览，均待评分。今日没有新增调用，人工标签仍15、完整运行验收0。详情见docs/T15.md#technical-details及runs/t15/authorized_20261113/source_id_delivery.json。


### F47 source-id首次真实请求与重复关系拒绝（2026-11-14）

沿用上一批剩余1响应及$0.0557362阈值试跑原版dev002/c1。119处消息ID引用成功生成原文审计形式，但随后因至少两条重复关系c21→c10、c85→c23指向uncertain代表项而拒绝，未缓存有效评分；不将canonical生成当作整体通过。实际1响应估算$0.0424452，调用停止。

保留原始响应/canonical/invalid/账本，不自动置空重复边、不改uncertain为supported。补充已有重复代表规则的输出指令，新增拒绝与原文不改测试，项目275 passed；该新指令仅离线修改，未再调用模型。人工标签仍15、完整运行验收0；裁判累计估算$0.2061732，所有运行$1.8562431，非账单。此前批次两次响应合计已用完，不继续自动调用。


### F48 分阶段重复分组离线原型（2026-11-14）

完成未接入生产流程的原型：已通过现有校验且duplicate_of均null的事实判断，先仅提供eligible claim和待完成状态、不提供最终指标；分组只允许supported/error成员，程序按原顺序生成规范代表指针。未知成员、组间重叠或旧错误图拒绝，不修改原判断/unknown状态。新增7项测试覆盖空eligible等边界；完整接入尚待用户确认。

方案见docs/T15.md#technical-details。原型不调用API、不写正式评分缓存、不重写旧失败；两阶段完整协议尚未实现，不能称评测已稳定。人工标签仍15、完整运行验收0，费用仍$1.8562431估算。


### F49 分阶段候选完成离线接入（2026-11-14）

用户明确同意继续离线接入分阶段协议。独立入口harness.staged_memory_judge已实现：事实阶段要求duplicate_of均null，单独记录身份/原始响应/待完成事实，不发布最终指标；分组阶段绑定完整事实hash，仅接受合法显式组，两阶段通过才写独立validated缓存与最终指标。第二阶段失败可保留进度，显式恢复须重验身份、原始来源生成与hash，只请求分组。读取完整缓存重建判断并校验。

完整项目287 passed；两个真实证据检查点仅生成call_api=false计划。测试使用模拟输出，不证明模型的事实或分组语义正确。默认评测不变，旧失败不转有效，旧人工标签/数据/gold/transition不改；原评测器不会自动读取新协议缓存。人工局部标注仍15、完整运行验收0，无新增调用或费用，累计仍$1.8562431历史配置估算。下一步需有界真实试跑及语义核对；本轮授权仅离线。记录见runs/t15/authorized_20261113/two_stage_delivery.json及docs/T15.md#technical-details。


### F50 分阶段首次真评在事实来源校验处停止（2026-11-14）

用户明确授权dev002原版c1、最多2响应/费用停止阈值$0.10、无效即停。实际1响应，费用估算$0.032148，101处消息ID生成原文引用；77条claim中c28作为supported/agent_rule仅引用助手s03:7，没有用户来源，事实阶段拒绝。相关用户乳制品过敏约束为s03:2，仅作问题定位，没有补进旧响应。无facts.pending、未调用分组、无最终指标或有效新缓存。其他潜在错误尚未排除。

已停止本批，剩余1响应不自动重试或转给新提示。原始响应、invalid和诊断canonical保留。下一版事实指令明确推导提醒也须引用用户约束；不改变已有校验或判词，仅做零API预览。报告汇总补计staged批次并保护原人工工作表；新增来源拒绝和费用汇总测试，完整项目289 passed。标签仍15、完整运行验收0；裁判累计$0.2383212，全部运行累计$1.8883911历史配置估算，非账单。详见runs/t15/authorized_20261113/staged_live_delivery.json。


### 2026-11-14: staged source-role guard live validation

The revised facts prompt completed both stages for dev_002/default/c1: two responses, estimated USD 0.0491466. Cache reconstruction validation passed; six explicit equivalence groups were serialized. This is structural/evidence validity, not completed semantic human review. C1/C2 group questions are pending; existing human labels remain 15 and complete-run reviews remain 0. Default evaluator and previous invalid outputs are unchanged. No further calls: the two-response batch is exhausted. Cumulative configured estimate: USD 1.9375377 (judge USD 0.2874678). See runs/t15/authorized_20261113/staged_source_guard_delivery.json and staged_source_guard_human_review.md.


## ReviseMerge first long-history batch: stopped at response limit

Authorized USD 1 / 200 observed responses; dev_001/revise_merge/r501 only. Process exited 1 at the 200-response limit, estimated USD 0.8765982. Saved 17 sessions, 3 checkpoints and 17 answers; no result.json and no completed-run accuracy. Current input hash matches. One observed error row has no reported tokens; provider billing is not reconstructed. s12 has two rejected edits followed by validation failed/cursor kept; other rejected edits and rollbacks are retained in progress.json. API success is not maintenance or semantic acceptance.

No rerun or extra calls authorized. Cumulative development/judge/demo estimate including this interrupted run: USD 2.8141359, historical configured prices, not an invoice. Evidence: runs/t15/handoff_next/first_method_batch_delivery.json; original ledger/progress/workspace and log retained. Next: inspect the s12 expiry/scope failures and safe recovery options offline before proposing more paid work. T15 remains incomplete; 26 local human labels and zero complete-run reviews unchanged.


## ReviseMerge r502 completed pipeline, quality acceptance pending

New replay r502 completed 19 sessions and 5 checkpoints: 27/28 probes, 229 responses, no API error rows. Input hash and answer inventory/mapping verified; ledger-cost issues empty. Configured uncached estimate USD 1.0651656 (maintenance 1.0286928, query 0.0364728); cache-adjusted estimate USD 0.483337248, neither is an invoice. Final memory: 4649 proxy tokens.

s12 and s15 ended in validation failed/cursor kept; other rejected edits and recoveries are retained. Full pipeline completion does not imply all maintenance succeeded or semantic acceptance. The older r501 remains incomplete and is not combined into r502 accuracy. Replay/seed differs from baseline r401; no matched-pair superiority claim. Wrong-probe packet and maintenance details: runs/t15/handoff_next/revise_merge_r502/.

All observed development/judge/demo estimates including interrupted r501 now total USD 3.8793015. No other system started. Next work is offline diagnosis of expiry, default-preference scope and employer/role/manager scoping failures, not automatic additional paid runs. Human local labels remain 26, complete-run reviews 0.


## 2026-11-15: revised ReviseMerge r503 live result

Completed 19 sessions/5 checkpoints; 26/28 probes; 234 responses, API failures 0, configured uncached USD 1.005753 (cache-adjusted USD 0.46780356). Ledger issues empty; input, code hashes and answer mapping checked. Final memory 4336 proxy tokens. s12 completed; snapshot keeps general short-paragraph default with scoped checklist exception and contains no Osaka travel line. This is an assistant snapshot check, not independent semantic acceptance. s15 still failed after role/employer and manager-scope rejections; the old-employer probe remains wrong.

An additional wrong probe c2_p02 answered home instead of Osaka. The c2 snapshot contains no Osaka/trip-until-October-15 line even though the checkpoint is October 9, before expiry. This is evidence of missing travel in that snapshot; attribution to planner, editing or the new prompt requires further audit. The result is not a global improvement (r502 was 27/28), and different replay seeds prevent a controlled superiority claim. Do not claim expiry correctness merely from the later absence of a travel line.

No more paid runs started. Next work: trace missing c2 travel and s15 planner/editor history offline; do not loosen validators or rewrite old results. All development/judge/demo estimates including interrupted runs now USD 4.8850545, not an invoice. Full human-run acceptance remains 0. Delivery: runs/t15/handoff_next/revise_merge_r503/delivery.json.


## 2026-11-15: s15 isolated replay passed

s15 completed on the first edit, cursor advanced to 15. New employer Juniper Works is separate with role/manager unconfirmed; marketing-specialist role and Daniel Wong manager are explicitly historical at Lumen Studio. Source hashes reverified unchanged. Seven responses, no API failures, configured uncached USD 0.0287385; cache-adjusted USD 0.011352516, not invoices. Evidence: runs/t15/handoff_next/scoped_replay_live/s15_v1/delivery.json.

Both targeted stage diagnostics now pass program validation and assistant snapshot checks (s10 required one repair). They share development evidence used for prompt changes, so are not independent validation and do not replace full-history regression or human review. Original r501/r502/r503 results remain unchanged. No other runs started. Cumulative configured estimate USD 4.9893561. Next prepare a frozen-code full-regression proposal and independent development checks before accepting the method; do not claim T15 complete.


### r504 full development regression completed

See [T15合并报告](docs/T15.md). dev001: 28/28, 19 sessions, all maintenance complete. dev002: 26/28, 17 sessions, s07/s11 maintenance failed after rejection and rollback. Both pipelines finished; 429 responses, zero API failures, input/code hashes and ledger checks passed. Batch estimate USD1.8982926; cumulative USD6.8876487, historical configured prices, not invoice. No further tasks started; T15 remains incomplete. Next inspect dev002 identity/schedule failures offline; batch human review only.


### F51 逐项候选完整开发结果与共享交付（2026-11-17整理）

2026-11-16按预先冻结条件执行dev002/revise_merge_items/r509，授权$25／1200响应；17会话／5检查点／28题完整，24/28，309响应、API失败0、2471.8秒，无缓存估算$2.0952405。148归档条目中73提交、54待审、21忽略；cursor0保持但后续明确更新仍可提交，避免了r507整份记忆冻结。

目标质量未通过：周六课程两次截断未提交，旧公司／跑步跨键残留，54待审含36次截断。助手离线复核73提交：58有据、2范围扩大、13不确定，非独立人审。不得把24/28当作CurateMem正式结果、把与旧9/28的差值当受控提升，或把助手审计计入20次人工运行审核。T15当前累计历史配置估算$13.5639255，含失败／中断，非账单。

最新条件、验收和团队讨论集中docs/T15.md，英文正文docs/REPORT_DRAFT.md第6.1节；白名单共享证据artifacts/t15/r509/不含私密配置、API请求或会话数据库。当时将旧批次报告／交接归档；2026-11-21已合并删除重复正文，旧文字见Git历史，原始运行及人工标签仍保留。本轮不追加模型调用。建议组内先决定候选收尾或继续，再讨论原子事实、稳定键和状态替换；同时明确T15审核分工与正式准入。


### F52 T15开发交付最终签收（2026-11-21）

v2.21/r524完整17会话／5检查点／原28题，原始分数28/28；36条事实完成助手原文审计，22份工作记忆中17种已知噪声为0。暂停、基础排课及到期恢复已验证。20/20轮真实人审完成，原20条不通过不变；修订课程题以固定c3记忆单独调用1次并正确，满足用户条件签收。T15开发交付已验收，T16正式方法／消融尚未运行。本包累计4525响应／估算$5.9687079，付费停止。当前报告看docs/T15.md；旧F51及此前记录为历史发现，不再作为当前阻塞状态。
