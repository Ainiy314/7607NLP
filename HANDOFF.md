# 交接 Prompt（新会话开头直接粘贴或让 Claude 读此文件）

> 请先完整阅读本文件，再读 `TASKS.md`、`notes/T1_nanobot_memory.md` 和 `proposal.txt`，然后用三五句话复述当前进度和下一步，等我确认后再动手。

## 1. 背景

- 我是港大 COMP7607A（NLP，黄超老师，HKUDS 实验室）的学生，三人小组做期末项目。
- 课程只要求和 Agent 相关，评分看 work 是否有效和新颖。我们**不追求高分，要好做、风险低**。
- 我用中文交流；proposal 用英文写，粘贴到 Overleaf 给组员协作，语气要自然、学术，不要口语化，不要满篇加粗和短句列表。
- 截止日期**未知**。课件里出现的 "27 Nov" 是 RAG 那一讲的虚构示例，不能当真。

## 1.5 2026-11-09 更新（优先于下文的旧描述）

- 队友重写了 proposal：题目改为 *Efficient Agent Memory Curation: Selecting, Compressing, and Updating Long-Term Memory in nanobot*；方法改名为 **CurateMem**，原 ReviseMerge 作为它的核心模块保留。新版还会改 Consolidator（选择候选），加旁路事实索引和到期检查。对照组增加了 prompt-only 和通用摘要。
- 我已核实新版中的事实性说法，全部无误（nanobot 提示词描述、Issue #4212、PR #5630、6 篇论文的 arXiv 信息），并修改了写作问题：去掉"original"之类修改记录式的措辞，恢复 PR #5630 引用，统一摘要中的对照组，把隐含更新的例句改回去。已加入成员姓名和 UID。
- nanobot 固定 commit 改为 **`5c72ced`**：本地已 checkout，160 个单测通过；记忆模块与 `44d567e` 相同。
- `TASKS.md` 已按接力分工重写，并适度精简：8 个系统，10 开发 + 30 测试用户 × 2 次重复，2 个消融。精简后的内容**还没同步到 proposal**，要等队友同意。
- 用户（第 1 棒，成员三：评测与成本）先做 T1–T5，下一步仍然是选模型。
- 精简后的内容已同步进 proposal（2026-11-09）。T2 已开始：`data/FORMAT.md`（v0.1）、`data/samples/dev_sample_01.json`、`tools/validate_user.py`。模拟时钟读代码判断可行，见 T1 笔记第 7 节。

## 2. 已定选题（2026-11-08 定稿，当天按组员意见扩展过一次；已被 1.5 节部分取代）

**题目**：Keeping Agent Memory Accurate and Compact: Revising Stale Facts and Merging Redundant Entries in a Personal Agent

- **研究对象**：老师组的开源个人 Agent nanobot 的记忆维护。它分两个阶段：Consolidator 把对话压成带标签的事实，写入 `history.jsonl`；Dream 再去编辑 `USER.md`、`MEMORY.md`、`SOUL.md`。
- **三个维度**：
  - 该记什么（提取）：**只测，不改**，沿用 nanobot 的 SNIP 标准。
  - 怎么精简地记（去重）：**改**。
  - 何时更新（过期与冲突）：**改**，这是核心。
- **测试集 MemUpkeep**：程序生成，标签在生成时确定，不需要人工标注。内容共 9 类：
  - 关键事实、噪声（带独特标记，可用字符串匹配检测）、重复、互补；
  - 5 类变化：显式、隐含、部分、临时、干扰。
  - 另外用 LongMemEval 的 knowledge-update 子集做外部验证。
- **方法 ReviseMerge**：在 Dream 修改记忆之前加一步。先检索相关的旧记忆，再做六类关系分类，最后按关系修改。六类是 duplicate、complement、supersede、refine、scope、unrelated。用同一个机制同时处理去重和过期。
- **对照组**：全量上下文、只追加、向量检索、nanobot 默认、截断（参照 PR #5630 的 8000 字符上限）、ReviseMerge。
- **指标**：准确率、旧事实率、关键事实保留率、误删率、噪声率、冗余率、互补条件保留率、文件大小、token 成本。核心结果是一张"准确率–记忆大小"权衡图。
- **为什么不三个模块都改**：nanobot 对三者都已有提示词规则，而 Mem0 本身就是"抽取 + 增删改"的设计。三个都改会显得在重做 Mem0，新颖性反而下降。
- **被否决的方案**：组员最初的"合同审查反证 Agent"（`first_draft.txt`）。否决理由是 NDA 合同很短，整份放进上下文的基线大概率最强，而且新意不足。今年已有同学做 LoopGuard（Agent 循环检测，github.com/jay-waves/comp7607a），这个方向避开。

## 3. 已核实的事实（基于 nanobot commit `44d567e`，2026-11-08）

所有关于 nanobot 的说法都必须有出处（`文件:行号`、commit 或 issue 编号）。详见 `notes/T1_nanobot_memory.md`。

- **插件机制**：有工具插件（entry point `nanobot.tools`）、Agent Plugins、ChannelPlugin、AgentHook，但**都接不进记忆流程**。原因是 Dream 运行时传入自己的工具集，替换掉主 Agent 的工具（`agent/loop.py:1267`）。唯一能用的是工作区 `prompts/dream.md`，它可以覆盖 Dream 的提示词。所以方法以 **fork 小 patch** 的形式交付，不叫插件。
- **批量实验驱动**：
  - `bot.sessions.ingest()` 导入对话，不调模型；
  - `bot.runtime.compact_session()` 跑压缩阶段；
  - Dream 没有 SDK 接口，要照 `command/builtin.py:386` 的 `cmd_dream` 自己写；
  - `build_dream_prompt()` 每批最多处理 20 条 history。
- **动机证据**：
  - Issue #4212（open）：Agent 推断的事实即使被用户纠正，也不能可靠删除。
  - PR #5630（open，未合并）：记忆文件没有大小上限，每轮都注入提示词。我已确认 `agent/context.py` 里没有截断逻辑。
- **我犯过的错误**：曾把 `docs/memory.md` 里一句关于手动编辑记忆文件的提示，误转述成"文档提醒用户检查旧冲突"，后来已更正。以后转述前先核对原文。

## 4. 本地环境

- 项目目录：`D:\7607NLP`
  - `proposal.txt`：Overleaf LaTeX 源码，pdfLaTeX 编译
  - `TASKS.md`：任务列表，**每次推进后都要更新状态**
  - `notes/T1_nanobot_memory.md`：nanobot 记忆模块说明
  - `nanobot/`：git 克隆，固定在 `44d567e`
  - `.venv/`：Python 3.14，nanobot 已用 `pip install -e` 安装，另装了 pytest 和 pytest-asyncio
  - 课件 PDF 和 `first_draft.txt`
- 测试命令：在 `nanobot/` 目录下运行 `../.venv/Scripts/python -m pytest tests/agent/test_dream.py tests/agent/test_consolidator.py tests/agent/test_memory_store.py -q -p no:cacheprovider`。2026-11-08 结果：160 个全部通过。
- 本机**没有 LaTeX**，无法编译 proposal；**没有 gh**，GitHub 查询用 `curl` 调 api.github.com，JSON 用 `node` 解析。`python` 命令是 Windows Store 的占位程序，不能用，要用 `py` 或 `.venv` 里的 python。
- 我的记忆目录：`C:\Users\ainiy\.claude\projects\D--7607NLP\memory\`，里面有项目现状、用户背景和"严格核实"这条反馈。

## 5. 当前进度和下一步

- ✅ 课件通读，选题确定，proposal 第二版（扩展方案）完成
- ✅ T1 源码阅读、插件机制核实、本地单测通过
- 🟡 **T1 剩余**：用户选定模型和 API、配好 `~/.nanobot/config.json` 之后，我来写约十几行的驱动脚本，跑通一次"导入对话 → 压缩 → Dream → 提问"，并估算单个模拟用户的 token 消耗。`nanobot onboard` 是交互式的，需要用户自己用 `! nanobot onboard` 运行，或者告诉我 provider 和模型名，我帮忙写 config，key 由用户自己填。
- 🟡 T3：proposal 里的 `\todo` 待补：姓名、模型、LongMemEval 子集的题数和许可、参考文献逐条核对（作者和 arXiv 编号是我凭记忆写的，**未核实**）
- ⬜ 之后按 `TASKS.md` 推进：T2 LongMemEval；T4–T5 生成器；T7 harness 等

## 6. 待用户决定

- 用哪个模型和 API，谁出 key（我倾向 DeepSeek 或 Qwen 这类便宜的模型）
- MemUpkeep / ReviseMerge 这两个名字是否保留
- 拓展项 E1（结构化事实库）、E3、E4、E5 做不做
- 截止日期（请用户去 Moodle 确认）
