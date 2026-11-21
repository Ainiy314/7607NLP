# 交接说明：数据部分已完成，方法和评测从这里接手

> 当前交付状态（2026-11-21）：本文保留最初交接与环境说明；C评测已完成T10、T11、T19及T15开发交付，最新对接请看[C_HANDOFF](C_HANDOFF.md)和[个人文件清单](C_WORK_SUMMARY.md)。T16正式实验未启动；早期人名分工以当前TASKS及组内确认为准。

> 写给 Zihan Miao（方法，T12–T14、T19）和 Jinyan Shen（评测，T10、T11、T15、T16、T18）。
> 2026-11-11，Ruixin Gu。看完这份大约 20 分钟，就能开始各自的任务。

## 1. 先读什么（按顺序）

| 顺序 | 文件 | 看什么 | 时间 |
|---|---|---|---|
| 1 | 本文 | 全部 | 10 分钟 |
| 2 | `docs/METHOD.md` | nanobot 的两阶段记忆、我们观察到的问题、CurateMem 要改什么、对照组 | 10 分钟 |
| 3 | `TASKS.md` | 自己那几行任务的"产出 / 备注" | 5 分钟 |
| 4 | `FINDINGS.md` | F4（记忆膨胀）、F6（记忆不干净但答对）、F13（原版在长数据上会答错）、F15（错误多出在整合器）；第 3 节未解决的问题 | 10 分钟 |
| 5 | `data/FORMAT.md` | 用户文件的字段 | 5 分钟 |
| 按需 | `notes/T1_nanobot_memory.md` | nanobot 源码细节，都带行号 | |
| 按需 | `proposal.txt` | 已提交的英文 proposal | |

## 2. 环境

按 `README.md` 的"环境搭建"做：克隆 nanobot 并切到 `5c72ced`，建 `.venv`，装 `jiter==0.17.0`，复制 `config/nanobot.example.json` 为 `config/nanobot.local.json` 并填上自己的 DeepSeek key。

**Windows 上的坑**：
- 命令行里的 `python` 可能是 Windows Store 的占位程序，运行时什么都不做，也不报错。**一律用 `.venv/Scripts/python`**。
- 没装 LaTeX 也没关系，proposal 和报告在 Overleaf 上编译。

装好后先跑：

```bash
.venv/Scripts/python scripts/smoke_test.py
```

能返回一句话，说明 key 和网络都没问题。

## 3. 已经有什么

| 目录 / 文件 | 内容 | 谁写的 |
|---|---|---|
| `harness/run_user.py`、`run_batch.py` | 跑实验：每个（用户, 系统, 重复）一个独立进程和工作区；模拟时钟；记录每次模型调用的 token | T3 |
| `harness/systems.py` | 系统接口 `System` 和已有系统：`nanobot_default`、`append_only`、`full_context`、`truncation:...`、`summarization:...` | T3、T4 |
| `harness/evaluate.py` | 汇总：准确率（按用户 bootstrap 置信区间）、旧值率、记忆 token、每题提示 token、维护费用、回本点 | T5 |
| `gen/` | 数据生成器：剧本 → 金标准 → LLM 渲染对话 → 校验 | T7 |
| `data/dev/`（10 人，285 题）、`data/test/`（30 人，963 题） | 正式数据，每人 15–20 个会话，全部通过校验 | T8 |
| `data/samples/` | 2 个手写的短样例（6 和 8 个会话），适合快速调试 | T2 |
| `scripts/pilot_growth.py` | 逐会话看记忆大小、旧值、过期内容、闲聊残留 | T7 |
| `scripts/error_analysis.py` | 每道错题的信息在哪个阶段丢了 | T17 |
| `tools/validate_user.py` | 校验用户文件格式 | T2 |

**数据怎么用**：
- 用户文件 `data/<split>/<user>.json` 是 harness 的输入。`data/<split>/scripts/` 是生成用的剧本，`*_render_cache/` 是渲染缓存，**实验里都不用**。
- **调参、调提示词只能用开发集**。测试集只在 T16 正式实验时跑，不能看测试集结果再回头改方法。
- 每个检查点有：
  - `probes`：选择题，选项角色是 current / stale / distractor / overcorrected / condition_lost；
  - `memory_gold`：
    - `must_contain`：应该在记忆里的事实，一句话一条；
    - `must_not_contain`：旧值和过期内容的字符串；
    - `noise_markers`：闲聊里的虚构名字。

  T10 的记忆指标主要用 `memory_gold`。

## 4. 常用命令

```bash
# 跑一个用户、一个系统（约 6 分钟，原版约 $0.15，见第 6 节）
.venv/Scripts/python -m harness.run_user --user data/dev/dev_001.json --system nanobot_default

# 批量跑，已完成的会跳过，中断后可以接着跑
.venv/Scripts/python -m harness.run_batch --users "data/dev/*.json" --systems nanobot_default full_context --replays 1 --workers 4

# 汇总，输出到 runs/_eval/report.md
.venv/Scripts/python -m harness.evaluate --data "data/dev/*.json"

# 逐会话看记忆怎么变化
.venv/Scripts/python scripts/pilot_growth.py --script data/dev/scripts/dev_001.script.json --system nanobot_default

# 错题归因
.venv/Scripts/python scripts/error_analysis.py --user data/dev/dev_001.json
```

结果目录是 `runs/<系统>/<用户>/r<重复>/`，不进 git。里面有：
- `result.json`：答案、记忆大小、token；
- `ledger.jsonl`：每次模型调用；
- `memory_<检查点>.json`、`memory_after_<会话>.json`：记忆快照；
- `workspace/memory/history.jsonl`：整合器的输出。

## 5. 各自从哪里开始

### Zihan：T12 ReviseMerge → T13 CurateMem → T14 消融 → T19 Demo

1. 先在 `data/samples/dev_sample_01.json` 上跑一次 `nanobot_default`。打开 `memory_after_*.json` 和 `history.jsonl`，看整合器和 Dream 分别写了什么。
2. **加新系统的方法**：在 `harness/systems.py` 里继承 `System`，实现：
   - `after_session(ctx, session)`：每个会话结束后维护记忆；
   - 需要的话再实现 `before_checkpoint`（例如到期清理）。

   然后注册到 `SYSTEMS`。`NanobotDefault.after_session` 演示了怎么调用整合器和 Dream，可以照着改。
3. **改 nanobot 的两种做法**（`docs/METHOD.md` 第 4 节）：
   - 改我们克隆的 `nanobot/` 源码，在 fork 里改 `build_dream_prompt()`（`memory.py:506`）。要把改动记成 patch 文件提交，因为 `nanobot/` 不进 git；
   - 或者在 harness 的系统类里先做检索和分类，再把编辑计划写进工作区的 `prompts/dream.md`。Dream 的提示词支持从工作区覆盖（`memory.py:474-494`）。

   选哪种由你决定，写进 `docs/METHOD.md` 第 6 节。
4. **F15 的初步结果值得先看**：原版的 4 道错题里，3 道是整合器根本没把用户事实记下来。例如用户说"我从 Excel 换成 Tableau 了"，整合器记成了"帮用户写邮件"这项任务的一部分。也就是说，只改 Dream 可能解决不了大部分错误，T13 的第 1 步"整合器输出候选事实"可能更重要。
5. 调试用 `data/samples/`（短、便宜）和 `data/dev/`，不要用测试集。

### Jinyan：T10 指标 + T11 prompt-only → T15 试跑 → T16 正式实验 → T18 画图

1. **T10**：在 `harness/evaluate.py` 里加记忆文件指标，用每个检查点的 `memory_gold` 和 `memory_<cp>.json`。
   - `must_not_contain` 和 `noise_markers` 可以直接做字符串匹配。但要区分三种情况（F6）："当作当前值的旧值"有害，"标为历史的旧值"如 "Tableau (previously Excel)" 只是冗余，"没有来源的推断"是错误。
   - `must_contain` 需要用 LLM 判断语义是否匹配。
   - 注意：dev/test 数据里**闲聊几乎从不进记忆**（F13：dev_002 是 0/17），所以噪声率可能区分不了系统。
2. **T11 prompt-only**：只改提示词，提出和 CurateMem 同样的要求（挑选、合并、有效期），不用索引和程序。
   - Dream 的提示词可以通过工作区 `prompts/dream.md` 覆盖（`memory.py:474-494`）。
   - **整合器的提示词不能覆盖**：它直接读模板 `agent/consolidator_archive.md`（`memory.py:814`）。要改它，只能在 harness 进程里替换模板，或者改源码。
3. **T15** 的清单在 `TASKS.md` 的 T15 一行。另外两件事：
   - 测试集 963 题，比 proposal 写的约 200 题多。要按实测的单用户费用决定用全部 30 人还是一部分；
   - 准确率的"不劣于"标准要在跑测试集**之前**定好。
4. 比较费用时一律按无缓存价格计算，实际扣费另列一栏，各系统交错着跑（F9）。

## 6. 花钱

- 用的是 DeepSeek 官方 `deepseek-flash`。价格在 `config/prices.json`：缓存未命中 $0.30 / 百万 token，命中 $0.006，输出 $1.20。高峰时段是 UTC 01:00–04:00 和 06:00–10:00 的工作日，即香港时间 9–12 点和 14–18 点；**非高峰时段价格减半**。
- 实测：原版 nanobot 跑一个 17 个会话的用户，实际扣费约 $0.14，按无缓存价约 $0.35，耗时约 6 分钟，其中维护占大头（F8、F13）。截断、摘要、全量上下文便宜得多。
- 正式实验原先粗估约 $75（高峰价，误差 ±50%，F12）。CurateMem 每个用户要多少调用还不知道，T15 要实测后重新估算。
- **跑大批量之前在群里说一声预计花费。** 谁出钱、预算多少，组里还没定。

## 7. 约定

- **有新发现就写进 `FINDINGS.md`**，规则在它的开头：编号不复用；写日期、证据、数据规模；1 个用户的结论要写明。写报告时直接从那里取材。
- 更新 `TASKS.md` 里自己任务的状态。
- 报告草稿在 `docs/REPORT_DRAFT.md`，开头有一张表列出每节的负责人。
- 关于 nanobot 的说法要带出处（`文件:行号`，基于 `5c72ced`），没核实过的标"未验证"。
- 不提交：`config/nanobot.local.json`（key）、`runs/`、`nanobot/`。这些 `.gitignore` 已经处理了。

## 8. 已知问题（详见 `FINDINGS.md` 第 3 节）

| 问题 | 影响谁 |
|---|---|
| 选择题的选项本身可能提示了答案（Q4） | T10、报告 |
| 算上缓存后，全量上下文可能比原版便宜得多，要单独讨论（Q3、F9） | T15、T18 |
| 退出时会打印 `async generator already executing`，不影响结果（Q6） | 所有人 |
| 截止日期未知（Q7） | 所有人 |
| 数据偏"干净"：事实常以一句和任务无关的话插入，56% 的更新会说出旧值（F14） | 报告的局限一节 |
| `runs/` 里如果有 2026-11-11 之前跑的 dev 结果，可能对应旧版数据（F14），要重跑 | T15 |
