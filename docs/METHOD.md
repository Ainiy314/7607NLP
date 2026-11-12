# 方法：在 nanobot 上做了哪些改动

> 报告"方法"一章的草稿。这里写**设计**，实现由 T12、T13 完成（Zihan Miao）。实现和设计不一致时，以代码为准，并回来更新这里。
> 文中 nanobot 的行号都对应固定版本 `5c72ced`；出处见 `notes/T1_nanobot_memory.md`。实验证据编号（F*）见 `FINDINGS.md`。
> 最后的报告用英文写，这份是中文草稿，方便组内讨论。

---

## 1. nanobot 原有的记忆流程

nanobot 的长期记忆是三个 Markdown 文件，每次调用模型都会放进提示里：

| 文件 | 内容 | 怎么进入提示 |
|---|---|---|
| `SOUL.md` | Agent 的行为方式 | bootstrap 文件，每轮放进 system prompt（`context.py:77`） |
| `USER.md` | 用户的个人信息、习惯、偏好 | 同上 |
| `memory/MEMORY.md` | 项目、目标、决定 | `MemoryStore.get_memory_context()`（`memory.py:241`） |

这三个文件由两个阶段维护。

**第一阶段：整合器（Consolidator）**
- 对话变长或空闲时触发（`Consolidator.compact_idle_session()`，`memory.py:1187`）。
- 用提示词 `templates/agent/consolidator_archive.md` 把旧对话压成要点，每条打一个标签：`[permanent]`、`[durable]`、`[ephemeral]`、`[correction]`。
- 结果追加到 `memory/history.jsonl`（`append_history()`，`memory.py:955`）。这是原材料，不是最终记忆。

**第二阶段：Dream**
- 读 cursor 之后最多 20 条新的 history（`build_dream_prompt()`，`memory.py:506`），加上三个文件的当前内容。
- 它是一个带文件工具的 Agent，只能读写这三个文件和 `skills/`（`build_dream_tools()`，`memory.py:538`）。按提示词 `templates/agent/dream.md` 修改文件，例如 `[correction]` 要原地替换旧事实（`dream.md:21`）。
- 只在 gateway 里按定时任务运行，默认 2 小时一次（`gateway_runtime.py:649`、`schema.py:63`）。SDK 不会自动运行它，所以实验里由 harness 在每个会话后手动调用。

## 2. 原版的问题

用强模型 `deepseek-flash`、15–20 个会话的用户测试后，看到以下问题。

| 问题 | 出在哪个阶段 | 例子 | 证据 |
|---|---|---|---|
| 用户事实被当成当次任务，没有作为事实提出来 | 整合器（挑选） | 用户说"我从 Excel 换成 Tableau 了"，被记成"帮用户写一封关于换工具的邮件"，USER.md 一直写着用 Excel | F13 |
| 已标出的更新没有执行 | Dream（更新） | 整合器标了 `[correction]` 换工作，但附了"覆盖前先确认"，Dream 就没改 | F13、F6 |
| 旧值以"历史注释"形式长期保留 | Dream（压缩） | "Harbor Labs (previously Lumen Studio)"，每次调用都要为它付 token | F6 |
| Agent 自己的建议被记成用户的事实 | 整合器 / Dream | 助手建议"周中加一次轻松跑"，被记成用户习惯 | F6 |
| 过期的临时信息还留着 | Dream 的运行时机 | 出差结束后，相关条目又留了 7 个会话；没有新对话时 Dream 不运行，就一直不清理 | F6、F13 |
| 记忆持续变大 | 两阶段共同 | 17 个会话后约 4,000 token，约占每题提示的 2/3 | F4、F13 |

nanobot 的提示词里**已经有**"合并重复"、"用最新的更正"、"去掉过时事实"这些要求（`dream.md:5,21,28`），但上面的问题仍然存在。所以我们认为，只靠提示词要求不够，需要由程序显式地做选择、比较和到期判断。这个判断要由 prompt-only 对照组来检验（第 5 节）。

## 3. CurateMem 的改动

总体思路：不在 Dream 之后再加一层压缩，而是让两个阶段**写进去的内容本身就对、就简洁**。另外增加一个只给程序用的结构化索引，用来判断"新旧事实是什么关系"和"什么时候过期"。

```
对话 ──► 整合器 ──► history.jsonl（原有摘要）
           │
           └──► 候选事实块 ──► 解析、校验 ──► 旁路索引（新增，不进提示）
                                                    │
                       检索相关旧条目、分类关系 ◄───┘
                                │
                                ▼
                     Dream（带上编辑计划）──► SOUL.md / USER.md / MEMORY.md
                                                    ▲
                     构建提示前检查到期（新增）─────┘
```

### 3.1 整合器：显式挑选候选事实

| | 原版 | CurateMem |
|---|---|---|
| 输出 | 带标签的要点 | 原有要点 **+ 一个可解析的候选事实块** |
| 每条记录 | 一句自然语言 | 主体、属性、值、条件、来源轮次、有效期（如果有） |
| 收什么 | 由提示词判断 | 用户亲口说的偏好、目标和以后用得上的事实；更正和**当前有用**的临时事实也收 |
| 不收什么 | 提示词要求去掉闲聊 | 闲聊；**Agent 自己的猜测和建议**（针对 F6 情况 3） |
| 出错时 | 无 | 解析器检查格式和来源；失败就只用原有摘要，并计数 |

针对的问题：把用户事实和"当次任务"分开（Tableau 的例子），以及不把 Agent 的建议当成用户事实。

### 3.2 Dream 写入之前：检索、分类、合并（ReviseMerge）

对每个新候选事实：

1. **检索**：用规范化的"主体/属性"键加词法匹配，从索引里找出最多 k 条相关旧条目，向量检索可选。
2. **分类**：判断新旧关系，六类之一：

   | 关系 | 处理 | 例子 |
   |---|---|---|
   | 重复 duplicate | 丢掉新的 | 用户又说了一次住在沙田 |
   | 互补 complement | 合并成一句 | "素食" + "可以吃蛋" |
   | 取代 supersede | 替换旧值，**不留历史注释** | Excel → Tableau |
   | 细化 refine | 只改变化的部分 | 跑步从"周二"变成"周二和周四" |
   | 限定范围 scope | 和永久事实分开存，标有效期 | "住香港"保留，"下周去上海出差"单列 |
   | 无关 unrelated | 正常新增 | |

3. **压缩并检查**：每个事实只在一个地方写一次，写短。改写后检查主体、否定词、数值、例外和条件有没有丢，丢了就保留原来那句。最多重试一次，重试的费用也计入成本。
4. **交给 Dream 执行**：把编辑计划附在 Dream 的提示里，Dream 仍用原有的文件工具改文件。和原版不同的是，"取代"类的更新**直接执行**，不再"先确认"（Bluepeak 的例子）；真正有歧义的冲突才保留并注明来源。

### 3.3 有效期：由程序清理过期内容

- 临时事实（出差、受伤、课程暂停）在索引里记录起止日期。
- **每次构建提示之前**，用确定性代码检查是否过期，过期就从 Markdown 里删掉。这一步不调用模型，也不依赖 Dream 是否运行。
- 不会因为"时间久了"就删掉稳定的偏好，只删有明确截止日期的条目。

### 3.4 旁路索引（sidecar index）

- 一个结构化文件，每条事实记录值、来源、有效期和对应的 Markdown 位置。
- **只给程序用，不放进模型的提示**，所以不占每次调用的 token。它的大小单独报告。
- 索引和 Markdown 一起校验。失败就保留上一个有效版本，并且不推进 history 的 cursor。
- 开始时把已有记忆整理并建一次索引，这部分费用计入维护成本。

### 3.5 不改的部分

- 三个 Markdown 文件仍然是 Agent 实际读的记忆，格式不变。
- 回答问题的流程、所用模型和提示构建方式不变。
- 不自动生成 skills，也**不写 `SOUL.md`**：用户偏好统一写进 `USER.md`。但原版的 Dream 会往 `SOUL.md` 里写偏好（F7），所以比较记忆大小时，所有系统都按三个文件合计。

## 4. 改了 nanobot 的哪些地方

| 位置 | 改动 | 任务 |
|---|---|---|
| `templates/agent/consolidator_archive.md` | 增加候选事实块的输出要求 | T13 |
| `memory.py` 整合器部分 | 解析候选块，失败就回退，并计数 | T13 |
| `memory.py` 的 `build_dream_prompt()`（`:506`） | 检索相关旧条目、分类关系，把编辑计划附进提示 | T12 |
| `templates/agent/dream.md` | 按编辑计划执行；"取代"不再先确认 | T12 |
| 新文件：旁路索引的读写 | 记录来源和有效期 | T13 |
| 构建提示之前（上下文构建处） | 到期检查和刷新 Markdown | T13 |

实现方式：一个小的 nanobot fork，改动集中在 `memory.py` 和两个提示词。另一种做法是不改源码，只通过工作区的 `prompts/dream.md` 覆盖提示词（`memory.py:474`），但这样加不了检索步骤（T1 笔记第 4 节）。最终用哪种由 T12 决定，并在这里注明。

## 5. 对照组：怎么证明改动有用

| 系统 | 和原版的区别 | 回答的问题 |
|---|---|---|
| 全量上下文 | 不维护记忆，所有对话直接放进提示 | 准确率和成本的参照 |
| 只追加 | 只保留整合器摘要，不运行 Dream | Dream 的整理有没有用 |
| 原版 nanobot | 不改 | 基准 |
| 截断 / 摘要 | 原版记忆按固定预算截断或做通用摘要 | 单纯变短行不行 |
| **Prompt-only** | 已注册 `prompt_only`，仅加强两阶段提示，没有索引和编辑计划 | **只改提示词够不够**；由评测方独立实现，当前交付见 `docs/T11.md` |
| ReviseMerge | 只有 3.2，整合器不改 | 检索和分类本身的贡献 |
| CurateMem | 3.1–3.4 全部 | 完整方法 |
| 消融 1 | ReviseMerge 但不分类，总是覆盖 | 区分关系类型有没有用 |
| 消融 2 | CurateMem 去掉 3.1 显式挑选 | 挑选这一步的贡献 |

评价指标：
- 准确率和选旧值的比例，在开发集上先定"不劣于原版"的范围；
- 记忆是否干净：旧值、过期内容、无来源的推断（T10）；
- 记忆 token 数；
- 总成本：维护加回答，按无缓存价比较。

## 6. 待定

2026-11-11 多会话修复：CurateMem 的 complement 暂改为保守保留旧、新表述和条件，不调用模型缩写；有效期不一致时拒绝。原因是模型缩写在样例中丢掉课堂时间，语义保护连续拒绝。该变更尚未模型回归，不能宣称压缩有效；解析失败采用来源轮次重新提取恢复，区别于原设计的原 Dream 回退，详见 F26。

2026-11-11 T13 实现更新：实验系统 `curate_mem` 已在 harness 注册，通过单 bot archive hook 扩展整合器提示，旁路索引保存来源/有效期。当前采用确定性渲染作为拟议 Markdown，Dream 仍用受限文件工具写入，精确匹配及独立语义校验后才提交索引；与最初设计中 Dream 自由改写有区别。上下文前到期刷新接在 harness checkpoint/answer/维护边界，未改通用 SDK。首会话链路通过，但存在解析 fallback 恢复、已有记忆初始化及项目路由缺口，详见 `docs/T13_IMPLEMENTATION.md`，不能将设计章节全部视为已实现。

2026-11-11 实现进展：Jinyan 已接入 T12 harness 原型（`harness/revise_merge.py`），通过 `run_dream` 的可选 planner 将检索及分类计划附加到原 Dream 提示，未修改克隆的 nanobot 源码。原型当前仅含词法检索与计划 schema 校验，未达到完整方法要求；具体缺口和验收记录见 `docs/T12_IMPLEMENTATION.md`。新 PDF 第 8 页的分工优先于本文旧姓名标注。

- 实现方式：fork，或者只覆盖提示词（T12）。
- 检索数量 k、压缩的目标长度，在开发集上定（T15）。
- 维护成本能不能降：例如没有新候选事实时跳过 Dream（F8，未验证）。

## 2026-11-12 当前 T13 实现（覆盖上述历史待定描述）

CurateMem 在 harness 注册；通过单 bot archive hook 增加严格候选块，普通 checkpoint 与候选审计隔离。候选来源限定实际用户轮次，原文子串校验后保留来源时间。语义校验另接收该会话全部用户发言，避免摘要或短引文遗漏证据；仍不把助手建议当作用户事实。

同主体属性/条件检索最多5条，六类关系经受约束更新；不同属性、条件、有效期的 complement 保守分开存为 scope，避免扁平条件改变默认与例外范围。经理关系显式归到拥有者 user，经理的个人偏好仍以该人为主体。项目、里程碑、交付物、截止日期、beta及release字段路由 MEMORY，其余默认 USER；这是有限启发式。

索引确定性渲染拟议 Markdown，由受限 Dream 工具精确发布，再经独立语义校验提交。失败回滚且不推进cursor，每轮最多重建一次，携带拒绝反馈；来源重提取失败不消费checkpoint，额外调用记成本。同cursor跨会话重试保留最后失败反馈。索引领先nanobot时同步恢复，nanobot领先则拒绝继续。

已有记忆逐行无损导入，来源标legacy_file；已知canonical字段可恢复主体、属性、条件和日期，一般自然语言保留未验证归属，不假造用户引文。初始化无模型费用。未来事件提前进入上下文并标明尚未生效，截止日包含当天；过期事实移出Markdown但保留来源。到期刷新位于harness维护/checkpoint/answer入口，未修改通用SDK。

undo journal提供单进程重启恢复一致性，不承诺并发快照或断电持久性。逐响应ledger包含重试/恢复；在途请求及旧中止运行成本可能不完整。语义校验有误拒/漏检，不能以来源匹配或答题正确率代替语义审计。验收结果以docs/T13_ACCEPTANCE.md为准；不宣称成本/准确率已优于基线。

2026-11-12 追加实现：scope关系先对旧默认事实执行受校验的限定改写，再独立保存例外，保留暂停结束后的默认；相关检索除前五条外补入同主体条件命中的依赖条目，成本可能增加。逐target改写保留整组目标及真实原文上下文；语义校验接收模拟渲染日期，以区分已到期事实与遗漏。以上修复仍需以T13_ACCEPTANCE最终回归为准。

2026-11-12 追加恢复：全局语义拒绝后可按诊断及旧事实原文来源，提出有界的旧条目修复（含遗漏的有效期）。条目身份/主体/文件不能改变，新引用只允许当前真实user轮次；完整Dream及语义guard仍决定是否提交。最多两次publication，反馈累积避免下一次重建遗忘先前问题。验证使用真实Consolidator原始归档缓存重放以节约重复提取费用；该功能回归与全新端到端benchmark须分别报告。



Final implementation (2026-11-12): optional independent adjudication covers every after-fact and each modified/deleted before-fact; incomplete coverage rejects. Both judgments and costs are retained. Economy mode reduces first relation-pass reasoning; repair uses low. Final development checks reuse real original candidate archives, so they are not fresh end-to-end benchmarks. Delivery evidence: T13_ACCEPTANCE.md; disclosed semantic defects and dataset conflict: T13_REVIEW.md.

T14 最终实现（2026-11-12）：`revise_merge_overwrite` 沿用 ReviseMerge 检索，将最高匹配固定视为 supersede，无匹配新增，取消关系模型调用；其余保护保持不变，保护拒绝也须计入实验结果。`curate_mem_no_selection` 取消有用性筛选，提取全部用户陈述及显式请求；保留结构化来源/日期适配、排除助手推测及任务作用域规则，恢复路径同样去挑选。它检验显式挑选政策，不是取消全部提取或后续隐式选择。不得用完整方法已筛选的候选缓存代替此消融的独立提取。实现和本地证据见 T14_ACCEPTANCE.md；效果实验留 T15。

## T11当前实现（2026-11-13）

prompt_only继承NanobotDefault，仅通过单bot作用域的Consolidator模板增量和工作区Dream覆盖加强选择、来源/主体、条件、去重、更新及时效要求；当前有用临时事实明确豁免原SNIP两周阈值。原始对话输入、checkpoint格式、维护触发、Dream工具/cursor/失败处理、无工具回答沿用原版。不增加候选块、索引、关系计划、程序到期刷新或模型语义guard。触发频率相同不等于内部工具轮数相同，提示hash随运行记录。

已完成147项项目测试和一个短样例真实链路（8/8、维护完整）。记忆体积较早原版更小，但调用和累计输入更多，且Consolidator仍会制造不必要的确认任务。该观察仅用于开发核查；正式效果、成本优势及评分一致性留T15/T16，不能由单样例下结论。细节集中docs/T11.md。
