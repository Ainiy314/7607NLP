# COMP7607A 期末项目任务列表

**题目**：Efficient Agent Memory Curation: Selecting, Compressing, and Updating Long-Term Memory in nanobot

**一句话目标**：在不损失有用信息和回答质量的前提下，减少 Agent 的活跃记忆体积和每次调用的 token，并把记忆维护的额外开销算进总成本。

**名字**：测试集 MemUpkeep；方法 CurateMem，它的核心更新模块叫 ReviseMerge。

**相关文件**：
- proposal：`proposal.txt`（Overleaf 源码）
- nanobot 说明：`notes/T1_nanobot_memory.md`
- 代码基线：`nanobot/`，固定在 commit `5c72ced`（2026-11-09 从 `44d567e` 切换，记忆模块无改动，160 个单测通过）

**刚接手请先看 [`docs/HANDOVER.md`](docs/HANDOVER.md)**：先读什么、已经有什么、各自从哪里开始、怎么花钱。

**状态**：⬜ 未开始 · 🟡 进行中 · ✅ 完成 · ⛔ 受阻

当前状态见 [项目收尾清单](docs/REMAINING_WORK.md)。下方按日期保留开发过程。

本机接手记录（2026-11-11）：Jinyan 的 Python 3.14.10 / `.venv` / 固定版本 nanobot 已配置，API smoke test 返回 `pong`；首次原版样例 8/8 正确，但网络错误造成两次 Dream 未完成，分词计数采用回退估算，须修复后重跑，不计为 T15 完成。详细证据与改动见 `FINDINGS.md` F16。T12–T14 尚未实现。

方法进展（2026-11-11）：T12 已开始，`revise_merge` 原型注册到 harness；词法检索、六类计划与解析失败回退已接入。尚缺主体/属性键、改写后语义保护及端到端验证，不标记完成。实现与检查记录见 `docs/T12_IMPLEMENTATION.md`。T13/T14 未实现；此前 F16 的“尚未开始”描述对应原型接入之前。

T12 第二轮（2026-11-11）：已补主体/属性别名键、改写后独立模型校验、拒绝后恢复 Markdown 和最多一次重试；4 项自动测试通过。分词表已校验并缓存。模型样例 s01/s02 完成，s03 网络失败后保留 cursor；后续持续连接错误，已中止运行，不计正式结果。T12 仍待干净端到端验证，T13/T14 未开始。

T12 重试（2026-11-11）：replay 2 完整结束，6/8 正确，但计划 5/8 回退，s04/s07 维护未完成；仍未通过干净验证。详见 F18 和 `docs/T12_IMPLEMENTATION.md`。先定位连接及改写问题，再继续付费试跑。

T12 修复验证（2026-11-11）：对 DeepSeek 域名绕过环境代理，工具层限制精确写入路径；5 项测试通过。replay 3 为 8/8、全部 Dream 完成、零网络失败，但计划仅 5/8 有效（另外 3 次回退），仍不标记 T12 完成；详见 F19。

T12 计划修复（2026-11-11）：保存原响应、明确目标白名单反馈、最多一次结构修复、显式辅助调用参数；8 项测试通过，三条旧失败输入的简化提示诊断全部得到合法计划（其中一条用到修复）。尚需生产提示完整回归及语义检查，不标记完成；详见 F20。

最新进展（2026-11-11）：T12 replay 4 生产回归为 8/8，8 次计划首次合法、零回退、零网络失败；开发集验证与完整语义审计仍待完成。T13 已开始候选块结构/来源/日期解析，尚未接入整合器；两部分共 14 项测试通过。详见 F21 和 `docs/T13_IMPLEMENTATION.md`。T14 未开始。

T13 接入进展（2026-11-11）：已实现单 bot 整合器候选 hook、解析失败回退、候选 JSON/history 隔离，共 18 项测试通过；真实首会话提取 5 条候选，普通 history 验证通过。索引、有效期刷新及完整 CurateMem 注册仍未完成；详见 F22。

T13 存储进展（2026-11-11）：独立事实索引、日期过滤、Markdown 一致性检查、undo journal 恢复已实现，本地共 25 项测试通过；尚未接入候选关系更新、Dream/cursor 和回答前刷新，完整 CurateMem 仍未完成。详见 F23。

T13 连接层（2026-11-11）：六类关系更新边界、Dream 临时改写与索引发布回调、回答前日期刷新已实现，本地 33 项测试通过；真实模型回调、cursor 同步及完整系统注册仍待完成。详见 F24。

T13 真实集成（2026-11-11）：curate_mem 已注册，真实模型回调与 cursor 恢复同步已接入，35 项测试通过；首会话真实链路提取/提交 5 个事实，零调用失败。尚缺多会话/到期/故障验证及 fallback 恢复、旧记忆初始化，不标记完成。详见 F25。

T13 多会话检查（2026-11-11）：加入候选失败重新提取与有限项目路由。真实样例因互补合并遗漏课堂时间而反复拒绝，至 s06 中止；已改保守合并，39 项本地测试通过，尚未模型回归。仍需替换生成的语义重试、完整样例/到期验证；T13 不标记完成。详见 F26。

T13 语义重建（2026-11-11）：拒绝后重建已实现，replay 2 完整运行为 5/8，暴露 occupation/employer 检索缺口及摘要导致校验依据不全；已追加属性别名与来源引文传递，43 项测试通过，新追加修复尚未模型回归。T13 继续进行中，详见 F27。

---

## 分工

第 1 棒（T1–T6）已由 Ruixin Gu 完成，**不计入工作量**。剩下的 T7–T19 三人平分，T20 报告和 PPT 三人共同完成，每人写自己负责的部分。

| 角色 | 成员          | 任务 | 贡献 |
|---|-------------|---|---|
| A：数据 | Ruixin Gu   | T7 生成器、T8 生成数据集、T9 人工抽查、T17 错误分析 | 与 B、C 贡献相当 |
| B：方法 | Jinyan Shen | T12 ReviseMerge、T13 CurateMem、T14 消融、T15 试跑（牵头）、T16 正式实验、T18 画图 | 与 A、C 贡献相当 |
| C：评测 | Zihan Miao  | T10 记忆文件指标、T11 prompt-only、T15 开发验证、T19 Demo | 与 A、B 贡献相当 |

和最初计划相比有两处调整：
- **T11 prompt-only 由 C 负责，不由方法作者负责**。它要回答"只把 `dream.md` 写好是不是就够了"，由不写 CurateMem 的人来做，可以避免这个基线被有意无意做弱。
- **T10 记忆文件指标由 C 负责**。指标属于评测，和 `harness/evaluate.py` 放在一起写。

proposal 里的 Member 1/2/3 已经换成具体姓名（Work Plan 一节）。

---

## 第 1 棒：地基（Ruixin Gu，已完成，不计工作量）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T1 | 跑通 nanobot 记忆流程 | 1 天 | 选定模型 | ✅ | 2026-11-09 用港大网关 V3.2 跑通（限流严重，一个用户约 20 分钟）；2026-11-10 换成 DeepSeek 官方 `deepseek-flash`：一个用户约 2 分钟，约 18 万输入 token。结果见 T1 笔记第 8、9 节 |
| T2 | 定数据格式 | 1 天 | — | ✅ | 格式 v0.1：`data/FORMAT.md`；样例：`data/samples/dev_sample_01.json`（生活类，写进 USER.md）和 `dev_sample_02.json`（工作类，写进 MEMORY.md；有两个检查点在同一会话之后，用来测到期）；校验脚本 `tools/validate_user.py`，两个样例都已通过（2026-11-09）。格式还要请队友过目 |
| T3 | 写 harness | 1.5 天 | T1 | ✅ | 2026-11-10：`harness/`。`run_user.py` 跑一个（用户, 系统, 重复）；`run_batch.py` 多进程并行，可断点续跑；`systems.py` 定义系统接口，已实现 nanobot 原版，T4 和方法组只需要继承 `System`。每次运行独立的工作区和会话库；输出 `result.json`（答案、记忆大小、每题提示词 token）、`ledger.jsonl`（每次调用的 token，失败调用单独标出）和各检查点的记忆快照。两个样例并行跑通，约 2 分钟 |
| T4 | 简单基线 | 1.5 天 | T3 | ✅ | 2026-11-10：`harness/systems.py` 里新增 `append_only`、`full_context`、`truncation:chars=N|tokens=N|ratio=R`、`summarization:ratio=R|tokens=N`。截断和摘要读取同一用户、同一次重复的原版记忆快照，不重跑 Dream；`run_batch` 会先跑原版、再跑这两个。截断规则：按 nanobot 放进提示词的顺序（SOUL.md → USER.md → MEMORY.md），整行保留。两个样例全部跑通，结果见 `FINDINGS.md` F5、F7 |
| T5 | 判分与成本 | 1 天 | T2 | ✅ | 2026-11-10：`harness/evaluate.py`，输出到 `runs/_eval/`（`report.md`、`summary.json`、`per_category.csv`）。内容：准确率（先按用户求平均，再对用户做 bootstrap 95% 置信区间）、旧值率、错答按选项角色分布、按条目类别的准确率、记忆 token 及其与原版的比值、每题实际提示词 token、每个用户的维护 token 和费用、每题费用、和原版比的回本点（after / until / always / never / tie）。价格见 `config/prices.json`（DeepSeek 官方定价页，2026-11-10，默认高峰价）。用构造的数据测过回本点、计费和错答统计 |
| T6 | proposal 定稿 | 0.5 天 | T1 | ✅ | 2026-11-09 定稿；2026-11-10 模型改为 DeepSeek-V4.1-Flash（官方 API）；同日按初步发现修改（见 `FINDINGS.md` 第 4 节），所有 `\todo` 已清除 |

## 第 2 棒 A：数据（Ruixin Gu，与 B、C 并行）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T7 | 写生成器 | 3.5 天 | T2 | ✅ | 按 T2 格式生成脚本，用状态转移函数算出每个检查点的金标准；用 LLM 渲染成对话；过滤器检查取值、主体、否定词和日期；噪声条目加独特标记。**先做长历史试点**：生成 1–2 个 15–20 会话的用户，跑原版，看记忆 token 随会话数怎么变、旧值和过期内容是否累积，再决定生成参数。2026-11-10 试点已完成，见 `FINDINGS.md` F4–F6、F8、F11；雏形在 `gen/`（`state.py` 金标准、`render.py` 渲染），剧本 `data/pilot/long_01.script.json`，分析 `scripts/pilot_growth.py`。2026-11-11 完成：`python -m gen.generate --split dev --n 10`；dev_002 上原版答错 4/29，见 `FINDINGS.md` F13 |
| T8 | 生成数据集 | 0.5 天 | T7 | ✅ | 开发集 10 个用户，测试集 30 个用户，两者的模板和身份互不重叠；**每人 15–20 个会话**，同一属性多次变化，噪声更隐蔽（见 `FINDINGS.md` F3、F4）。2026-11-11 完成：开发集 10 人 / 285 题，测试集 30 人 / 963 题，见 `FINDINGS.md` 第 1 节和 F14 |
| T9 | 人工抽查 | 0.5 天 | T8 | ✅ | 抽查 20 个会话，修改生成提示词。2026-11-11 完成，见 `FINDINGS.md` F14 |

## 第 2 棒 B：方法（Jinyan Shen，与 A、C 并行）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T12 | ReviseMerge | 2.5 天 | T3 | ✅ | 已交付 harness 实现并完成 T16 的 5 个测试用户运行。校验回滚和记忆保留问题已写入报告。见 `docs/T12_IMPLEMENTATION.md` 和 `docs/REPORT_DRAFT.md`。 |
| T13 | CurateMem implementation | 2.5 days | T12 | DONE | Implementation and functional regression complete; 91 tests; 26/28 and 28/28; limitations: docs/T13_ACCEPTANCE.md |
| T14 | 消融 | 0.5 天 | T13 | ✅ | 已注册 revise_merge_overwrite 与 curate_mem_no_selection；本地集成验证通过，无新增付费调用；正式效果比较留 T15。见 docs/T14_ACCEPTANCE.md |

调试用 `data/samples/`（短）和 `data/dev/`（T8 已完成），不要用测试集。CurateMem 不写 SOUL.md，偏好要写进 USER.md；记忆大小按三个文件合计（`FINDINGS.md` F7）。

## 第 2 棒 C：评测（Zihan Miao，与 A、B 并行）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T10 | 记忆文件指标 | 2 天 | T2 | ✅ | 指标实现与短样例技术验收完成：136项测试；2检查点+9过渡共11/11；删除/保留/等义改写/到期对照目标通过。已修复相关背景被当作完整事实的漏检，用户8项核对与分歧保留。开发集可靠性、统一政策及20次运行人工核对属于T15，未宣称完成。见 `docs/T10.md`。 |
| T11 | prompt-only 基线 | 0.5 天 | T3 | ✅ | 2026-11-13复核：开发及单样例端到端验证完成；147项项目测试，8会话维护完成、8/8、52次调用无失败。样例最终记忆321→256token，回答输入约少5.1%，累计维护/回答输入更多，不能称整体更省钱。c2自动评分因引用不足拒绝，缺陷与费用集中 `docs/T11.md`；正式多用户比较留T15。 |

## 第 3 棒：实验与收尾（全员，约 1.5 周）

| # | 任务 | 负责 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|---|
| T15 | 开发集试跑：修 bug，冻结参数，估算费用；人工核对 20 次运行，检验自动指标 | Jinyan Shen 牵头，Zihan Miao | 2 天 | T4–T14 | ✅ | 2026-11-21：开发评测交付获用户条件签收；v2.21/r524完整17会话/5检查点/原28题28对，事实审计与工作记忆去噪、暂停恢复通过；20/20人审已完成，旧不通过结论不改；修订课程题单题实测通过。538测试通过、2预期失败，本包4525响应/估算USD5.9687079。T16正式覆盖及预算另由牵头安排，未宣称正式八系统实验完成。见docs/T15.md。 |
| T16 | 正式实验：8 个系统和 2 项消融 | Jinyan Shen | 2 天 | T15 | ✅ | 约定的缩减范围完成。`test_010` 和 `test_016` 共 20/20 个配对运行。原五人方案有 34/50 个完整结果，其余 16 项留在扩展范围。见 `docs/REPORT_DRAFT.md` 第 5.7、6.4 节。 |
| T17 | 错误分析：判断错误出在压缩、Dream 还是回答阶段 | Ruixin Gu | 2 天 | T16 | ✅ | 127 道错题已自动归因，Ruixin Gu 完成 30/30 道抽样复核，助手协助整理证据。复核记录和原评分均已保留。见 `docs/REPORT_DRAFT.md` 第 7 节。 |
| T18 | 画图：准确率–记忆大小权衡图、成本曲线 | Jinyan Shen | 0.5 天 | T16 | ✅ | `docs/figures/` 已生成两人十设置配对的两张主图。 |
| T19 | Demo：同一段对话，对比原版和 CurateMem 的结果 | Zihan Miao | 1 天 | T13 | ✅ | 静态演示及可分享证据包：docs/demo/T19_DEMO.md、T19_EVIDENCE.json；CurateMem真实8会话/8题全对、来源及cursor审计通过。原版为历史参考，非同批benchmark；展示调用/费用代价及失败边界，零API可重建。 |
| T20 | 写报告，做 PPT | 全员 | 3 天 | T16–T18 | ✅ | 英文报告 PDF、Overleaf 上传包、团队 PPT 和逐页讲稿已完成。报告第 9 节记录三人贡献相当及各自分工。视频录制和课程提交待组内完成。 |

**关键路径**：T1 → T3 → T12 → T13 → T15 → T16 → T20

**8 个系统**：全量上下文、只追加、nanobot 原版、prompt-only、通用摘要、截断、ReviseMerge、CurateMem。

---

## 相对队友新版 proposal 精简了什么

总量从 40 人天以上降到约 28 人天。被降为可选的内容放在下面的"拓展项"里，时间够再做。

| 项目 | proposal 原写法 | 任务表 | 理由 |
|---|---|---|---|
| 规模 | 20 开发 + 50 测试用户 × 3 次重复 | 10 开发 + 30 测试 × 2 次 | 模型调用量约减少 60%。用户数仍足够算置信区间 |
| 向量检索基线 | 核心 | 拓展 | 要额外接 embedding，和核心问题关系最远 |
| 消融 | 4 个 | 2 个 | 保留最能说明问题的两个 |
| token 预算 | 曲线 | 3 个预算点 + 8000 字符上限 | 够画权衡图 |
| 个性化任务 | 次要评测 | 拓展 | 判分规则要单独设计 |
| 高/低冗余对照 | 核心 | 拓展 | 需要额外生成两组数据 |
| LongMemEval | 计划内 | 拓展 | 对话历史很长，跑完整个记忆流程很贵 |

**proposal 已同步**（2026-11-09）：Scale、Systems、Ablations、Metrics、Work Plan 已按此表修改；拓展项写进 Optional extensions。

---

## 发现和已知问题

已移到 [`FINDINGS.md`](FINDINGS.md)（2026-11-10）。那里记录已完成的工作、发现（F1–F15）、未解决的问题和已做的决定，写报告时直接从那里取材。原第 1–11 条对应关系：1→F1、F2；2、3→F4、F6；4→第 4 节"已做的决定"；5→Q1；6→F7；7→F10；8→F3；9→F5、Q2；10→F9；11→F4、F5、F6、F8、F11。

---

## 拓展项（时间够再做）

| # | 任务 | 负责          | 预计 | 说明 |
|---|---|-------------|---|---|
| E1 | 向量检索基线 | Zihan Miao  | 1 天 | |
| E2 | 另外两个 ReviseMerge 消融：去掉 duplicate/complement；去掉时效标注 | Jinyan Shen | 0.5 天 | |
| E3 | 个性化任务评测，比如推荐餐食、遵循写作偏好 | Ruixin Gu   | 1.5 天 | |
| E4 | 高/低冗余和噪声对照数据 | Ruixin Gu   | 1 天 | |
| E5 | LongMemEval knowledge-update 子集 | Ruixin Gu   | 2 天 | 代码仓库是 MIT 许可（GitHub API，2026-11-09）；数据集许可和题数未核实，proposal 里写成"subject to the dataset's licence" |
| E6 | 换一个**较弱**的模型（港大网关 DeepSeek-V3.2）做小规模对比 | Zihan Miao  | 1 天 | 原计划是更强的模型。强模型已接近满分，换更强的意义不大；较弱模型能看出显式操作是否更有用。港大网关限流严重，只适合小规模 |
| E7 | 新增一类事件"Agent 推断"：Agent 猜的事实被当真，之后用户纠正 | Ruixin Gu   | 1 天 | 对应 Issue #4212 |

---

## 待确认问题

- [ ] 截止日期（请查 Moodle）
- [x] 用哪个模型和 API：DeepSeek 官方 `deepseek-flash`（2026-11-10）
- [ ] 谁出 key、预算多少（正式实验粗估约 $75，非高峰时段减半，见 `FINDINGS.md` F12）
- [ ] 测试集用全部 30 人还是一部分（T15 按实测费用决定）
- [x] 三个角色分别由谁担任（2026-11-10，见"分工"）
- [ ] 队友是否同意上面的精简和分工
- [x] 参考文献核对：6 篇论文已按 arXiv 核对
- 无误；Issue #4212 和 PR #5630（仍 open、未合并）已核对（2026-11-09）。LoCoMo 已在 ACL Anthology 确认：ACL 2024 长文，2024.acl-long.747，第 13851–13870 页（2026-11-10）

T13 最新状态（2026-11-12）：DeepSeek 已恢复可用；62项本地测试通过，生活r9独立语义审计通过。开发集隔离恢复已分别推进到cursor11与13，完整回归仍有维护拒绝，尚未完成验收。详见 docs/T13_ACCEPTANCE.md。


T13 当前外部阻塞：2026-11-12 14:32 DeepSeek再次HTTP402，r104两名均中断，完整验收未完成；64项本地测试通过。等待充值后继续，见RESUME最新入口。


T13 delivered (2026-11-12): implementation and development functional regression complete; latest local suite 91 passed. All 19/17 sessions completed; probes 26/28 and 28/28; source/index audits errors=[]. Known semantic defects and a dataset inconsistency remain disclosed in docs/T13_REVIEW.md. See docs/T13_ACCEPTANCE.md. No additional paid calls; T14 and formal test-set experiments not started.
