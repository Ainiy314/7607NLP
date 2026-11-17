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
