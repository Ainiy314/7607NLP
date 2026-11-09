# 交接 Prompt（新会话开头直接粘贴或让 Claude 读此文件）

> 请先完整阅读本文件，再读 `TASKS.md`（尤其是"已发现的问题和风险"一节）、`notes/T1_nanobot_memory.md`（第 7–9 节是最新的运行结果）和 `proposal.txt`，然后用三五句话复述当前进度和下一步，等我确认后再动手。

最后更新：2026-11-10

## 1. 背景

- 港大 COMP7607A（NLP，黄超老师，HKUDS 实验室）期末项目，三人小组：Ruixin Gu、Zihan Miao、Jinyan Shen。用户是**第 1 棒、成员三（评测与成本）**；谁对应哪个名字还没确认。
- 课程只要求和 Agent 相关，评分看 work 是否有效和新颖。**不追求高分，要好做、风险低。**
- 用户用中文交流；proposal 用英文写，粘贴到 Overleaf，语气自然、学术，不要口语化，不要满篇加粗和短句列表。
- 截止日期**未知**。课件里的 "27 Nov" 是虚构示例。
- 所有关于 nanobot 的说法都要有出处（`文件:行号`、commit 或 issue），没验证过的标"未验证"。以前犯过转述不准确的错误，转述前先核对原文。

## 2. 选题（以 `proposal.txt` 为准）

- **题目**：*Efficient Agent Memory Curation: Selecting, Compressing, and Updating Long-Term Memory in nanobot*
- **研究对象**：nanobot 的两阶段记忆。Consolidator 用 `consolidator_archive.md` 把对话压成带标签的事实，写入 `history.jsonl`；Dream 是一次带 4 个文件工具的 Agent 运行，按 `dream.md` 的规则编辑 `USER.md` 和 `MEMORY.md`。Dream 没有专门的合并或更新代码，全靠提示词，详见 T1 笔记。
- **方法 CurateMem**：以 ReviseMerge 为核心（检索相关旧条目 + 六类关系分类 + 按关系修改），再加上三部分：压缩阶段输出可解析的候选、旁路事实索引（记录来源和有效期）、到期时由程序清理、改写后检查。
- **测试集 MemUpkeep**：程序生成，9 类条目，标签在生成时确定。
- **8 个系统**：全量上下文、只追加、nanobot 原版、prompt-only、通用摘要、截断、ReviseMerge、CurateMem。
- **规模**：10 开发 + 30 测试用户 × 2 次重复；2 个消融。其余内容是拓展项。
- **prompt-only 基线不能砍**：它回答"把 `dream.md` 写好是不是就够了"。

## 3. 当前进度（详见 `TASKS.md`）

- ✅ **T1**：完整流程已跑通。
- ✅ **T2**：数据格式 v0.1 和两个样例。
- ✅ **T3**：harness。
- ✅ **T4**：简单基线（只追加、全量上下文、截断、通用摘要）。
- ✅ **T5**：判分与成本（`harness/evaluate.py`）。
- ✅ **T6**：proposal 定稿。
- **第 1 棒（T1–T6）已全部完成。** 下一步交给队友：成员一做 T7–T10（生成器和记忆文件指标），成员二做 T11–T14（prompt-only、ReviseMerge、CurateMem、消融）。用户这边可以做的是：把 `TASKS.md` 里的"已发现的问题和风险"拿给队友讨论（尤其是第 8 条：数据必须做长），以及确认角色分工。
- 评测命令：`python -m harness.evaluate`。比较费用时按无缓存价格计算，因为是否命中缓存取决于跑的先后顺序（见问题第 10 条）。
- **待全组讨论**：TASKS.md 末尾的"已发现的问题和风险"。要点是：强模型下原版准确率已接近满分，改进空间主要在精简；记忆只占每题提示词的约 1/4；**短历史下全量上下文又准又便宜，所以 T7 必须生成长得多的历史**；Dream 也会改 SOUL.md。

## 4. 环境和关键事实

- **仓库**：https://github.com/Ainiy314/7607NLP （私有），main 分支。提交作者是本仓库内设置的 `Ainiy314`。提交信息末尾要加 Co-Authored-By 行。
- **nanobot**：克隆在 `nanobot/`，固定在 `5c72ced`（不提交）。`.venv/` 用 Python 3.14。Windows 智能应用控制会拦截 jiter 0.19.0，**必须用 jiter==0.17.0**。
- **模型**：DeepSeek 官方 API，`deepseek-flash`（V4.1-Flash），reasoningEffort=low。key 在 `config/nanobot.local.json`（被忽略，不提交）。官方已经没有 `deepseek-chat`。
  - 港大网关的 key 也能用（`https://api.hku.hk/foundry/student/models`，key 放在 `api-key` 请求头，模型 `DeepSeek-V3.2`），但限流严重，只适合做"较弱模型"的小规模对比。
- **harness 用法**：
  - `python -m harness.run_batch --users "data/samples/*.json" --systems nanobot_default --replays 1 --workers 2`
  - 结果在 `runs/<系统>/<用户>/r<重复>/`
  - 新系统写在 `harness/systems.py` 里，继承 `System` 并注册到 `SYSTEMS`。
- **harness 依赖的关键事实**：
  - 模拟时钟：替换 `nanobot.agent.memory.datetime`，再用 `bot.runtime.add_context_provider` 注入当前日期。
  - token 记账：包装 `LLMProvider._observe_llm_call`。
  - 会话数据库在"config 所在目录/sessions"，所以每次运行都复制一份 config 到运行目录。
  - 提问时传入空的 `ToolRegistry()`，防止模型翻看原始对话。
  - Dream 是照着 `cmd_dream`（`command/builtin.py:386`）写的。
  - 以上都要求每个 (用户, 系统, 重复) 单独一个进程。
- **本机限制**：没有 LaTeX，没有 gh（GitHub 查询用 curl + node）。`python` 命令是 Windows Store 的占位程序，要用 `.venv/Scripts/python`。
- **测试命令**：在 `nanobot/` 目录下运行 `../.venv/Scripts/python -m pytest tests/agent/test_dream.py tests/agent/test_consolidator.py tests/agent/test_memory_store.py -q -p no:cacheprovider`，结果是 160 个全部通过。

## 5. 待用户决定

- 截止日期（请查 Moodle）。
- 三个角色分别对应谁。
- "已发现的问题和风险"第 4 条的建议是否采纳：数据做得更难、加较弱模型的对比、成本分开报告。
- `data/FORMAT.md` 请队友过目。
