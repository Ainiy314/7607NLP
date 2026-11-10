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

最后更新：2026-11-11（T7–T9 完成，数据集在 `data/dev/`、`data/test/`；T17 工具就绪）

---

## 分工

第 1 棒（T1–T6）已由 Ruixin Gu 完成，**不计入工作量**。剩下的 T7–T19 三人平分，T20 报告和 PPT 三人共同完成，每人写自己负责的部分。

| 角色 | 成员 | 任务 | 约 |
|---|---|---|---|
| A：数据 | Ruixin Gu | T7 生成器、T8 生成数据集、T9 人工抽查、T17 错误分析 | 6.5 天（T7 要把历史做长，比原计划重） |
| B：方法 | Zihan Miao | T12 ReviseMerge、T13 CurateMem、T14 消融、T19 Demo | 6.5 天 |
| C：评测 | Jinyan Shen | T10 记忆文件指标、T11 prompt-only、T15 试跑（牵头）、T16 正式实验、T18 画图 | 7 天（T16 大部分时间在等程序跑） |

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

## 第 2 棒 B：方法（Zihan Miao，与 A、C 并行）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T12 | ReviseMerge | 2.5 天 | T3 | ⬜ | 候选检索（规范化的主体/属性键 + 词法匹配）+ 六类关系分类 + 按关系修改；在 fork 里改 `build_dream_prompt()`；Consolidator 不改 |
| T13 | CurateMem 新增部分 | 2.5 天 | T12 | ⬜ | ①Consolidator 额外输出可解析的候选块，解析失败就回退，并记录失败次数；②旁路事实索引，记录来源和有效期；③构造提示词前检查到期，刷新 Markdown；④改写后检查主体、否定词、取值和条件，不通过就保留原条目，最多重试一次 |
| T14 | 消融 | 0.5 天 | T13 | ⬜ | 保留 2 个：总是覆盖；去掉显式选择 |

调试用 `data/samples/`（短）和 `data/dev/`（T8 已完成），不要用测试集。CurateMem 不写 SOUL.md，偏好要写进 USER.md；记忆大小按三个文件合计（`FINDINGS.md` F7）。

## 第 2 棒 C：评测（Jinyan Shen，与 A、B 并行）

| # | 任务 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|
| T10 | 记忆文件指标 | 2 天 | T2 | ⬜ | 原子事实的保留率、精确率、误删率（用 LLM 判断语义是否匹配）；冗余率；噪声率（标记匹配 + 语义判断）；条件保留率；**旧值和过期内容的残留率**。原版准确率接近满分，这些指标是主要区分手段。写进 `harness/evaluate.py` |
| T11 | prompt-only 基线 | 0.5 天 | T3 | ⬜ | 只改提示词，要求完成同样的选择、合并和时效处理，不用索引。在 `harness/systems.py` 里继承 `System` |

## 第 3 棒：实验与收尾（全员，约 1.5 周）

| # | 任务 | 负责 | 预计 | 依赖 | 状态 | 产出 / 备注 |
|---|---|---|---|---|---|---|
| T15 | 开发集试跑：修 bug，冻结参数，估算费用；人工核对 20 次运行，检验自动指标 | Jinyan Shen 牵头，Zihan Miao | 2 天 | T4–T14 | ⬜ | 还要：①在开发集上**定好准确率的"不劣于"标准**，测试集跑之前定，不能看完结果再定；②按开发集的实际记忆大小定 3 个 token 预算点；③`evaluate.py` 把记忆 token 和系统提示词的固定开销分开报告；④`run_batch` 改成不同系统交错着跑；⑤按长历史重新估算时间和费用 |
| T16 | 正式实验：8 个系统 × 30 个测试用户 × 2 次重复，外加消融 | Jinyan Shen | 2 天 | T15 | ⬜ | |
| T17 | 错误分析：判断错误出在压缩、Dream 还是回答阶段 | Ruixin Gu | 2 天 | T16 | 🟡 | 工具已写好：`scripts/error_analysis.py`，在已有运行上验证过（`FINDINGS.md` F15）；等 T16 结果后跑全部系统，并人工核对 |
| T18 | 画图：准确率–记忆大小权衡图、成本曲线 | Jinyan Shen | 0.5 天 | T16 | ⬜ | |
| T19 | Demo：同一段对话，对比原版和 CurateMem 的结果 | Zihan Miao | 1 天 | T13 | ⬜ | |
| T20 | 写报告，做 PPT | 全员 | 3 天 | T16–T18 | ⬜ | 每人写自己负责的部分 |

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

| # | 任务 | 负责 | 预计 | 说明 |
|---|---|---|---|---|
| E1 | 向量检索基线 | Jinyan Shen | 1 天 | |
| E2 | 另外两个 ReviseMerge 消融：去掉 duplicate/complement；去掉时效标注 | Zihan Miao | 0.5 天 | |
| E3 | 个性化任务评测，比如推荐餐食、遵循写作偏好 | Ruixin Gu | 1.5 天 | |
| E4 | 高/低冗余和噪声对照数据 | Ruixin Gu | 1 天 | |
| E5 | LongMemEval knowledge-update 子集 | Ruixin Gu | 2 天 | 代码仓库是 MIT 许可（GitHub API，2026-11-09）；数据集许可和题数未核实，proposal 里写成"subject to the dataset's licence" |
| E6 | 换一个**较弱**的模型（港大网关 DeepSeek-V3.2）做小规模对比 | Jinyan Shen | 1 天 | 原计划是更强的模型。强模型已接近满分，换更强的意义不大；较弱模型能看出显式操作是否更有用。港大网关限流严重，只适合小规模 |
| E7 | 新增一类事件"Agent 推断"：Agent 猜的事实被当真，之后用户纠正 | Ruixin Gu | 1 天 | 对应 Issue #4212 |

---

## 待确认问题

- [ ] 截止日期（请查 Moodle）
- [x] 用哪个模型和 API：DeepSeek 官方 `deepseek-flash`（2026-11-10）
- [ ] 谁出 key、预算多少（正式实验粗估约 $75，非高峰时段减半，见 `FINDINGS.md` F12）
- [ ] 测试集用全部 30 人还是一部分（T15 按实测费用决定）
- [x] 三个角色分别由谁担任（2026-11-10，见"分工"）
- [ ] 队友是否同意上面的精简和分工
- [x] 参考文献核对：6 篇论文已按 arXiv 核对无误；Issue #4212 和 PR #5630（仍 open、未合并）已核对（2026-11-09）。LoCoMo 已在 ACL Anthology 确认：ACL 2024 长文，2024.acl-long.747，第 13851–13870 页（2026-11-10）
