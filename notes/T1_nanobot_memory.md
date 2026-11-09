# T1：nanobot 记忆模块说明

- 代码版本：`HKUDS/nanobot` commit `5c72ced`（2026-11-09 切换；原为 `44d567e`，两者之间记忆模块与提示词无改动），本地路径 `D:\7607NLP\nanobot`
- 以下结论都来自直接阅读源码。标注"未验证"的是还没实际运行过的部分。
- 文中 `path:行号` 均指这个 commit（`loop.py` 的工具替换行已从 1267 更新为 1274）。

## 1. 记忆分几层，存在哪

工作区（workspace）的默认路径是 `~/.nanobot/workspace/`，可以用 `--workspace` 或 SDK 参数改。

| 文件 | 内容 | 谁写 |
|---|---|---|
| 会话消息（sqlite） | 当前对话 | Agent 主循环 |
| `memory/history.jsonl` | 压缩后的对话摘要，每行带 `cursor` 和 `timestamp` | Consolidator |
| `USER.md` | 用户画像和偏好 | Dream |
| `memory/MEMORY.md` | 项目事实和决策 | Dream |
| `SOUL.md` | Agent 的风格和行为规则 | Dream |
| `memory/.dream_cursor` | Dream 处理到第几条 history | Dream |
| `.git/` | 长期记忆文件的版本历史 | Dream 运行后自动提交 |

**注入方式**：
- `SOUL.md` 和 `USER.md` 作为 bootstrap 文件，每轮都放进 system prompt（`nanobot/agent/context.py:77`）。
- `MEMORY.md` 通过 `MemoryStore.get_memory_context()` 注入（`nanobot/agent/memory.py:241`）。

## 2. 两阶段流程

### 第一阶段：Consolidator（把对话压成带标签的事实）
- 入口：`Consolidator.compact_idle_session()`（`memory.py:1187`），它调用 `MemoryArchiver.archive()`（`memory.py:783`）。
- 提示词：`nanobot/templates/agent/consolidator_archive.md`。每条事实打一个标签：`[permanent]`、`[durable]`、`[ephemeral]` 或 `[correction]`。
- 结果通过 `append_history()` 追加到 `history.jsonl`（`memory.py:955`）。
- 触发条件：会话超出 token 预算、会话空闲，或用户手动 `/compact`。
- **这一步没有工作区级别的提示词覆盖**，要改它的提示词只能改源码。

### 第二阶段：Dream（编辑长期记忆文件）
- 构造输入：`MemoryStore.build_dream_prompt(max_entries=20)`（`memory.py:506`）。读取 cursor 之后**最多 20 条**未处理的 history，每条截断到 1000 字符，拼在 Dream 提示词后面。
- 提示词：`nanobot/templates/agent/dream.md`。其中规定 `[correction]` 原地替换旧事实，`[permanent]` 除非被明确纠正否则一直保留。
- **可以不改源码替换提示词**：在工作区放 `prompts/dream.md`，就会替代默认提示词（`memory.py:474-504`）。
- 工具：`build_dream_tools()`（`memory.py:538`）只给读文件、编辑文件、打补丁、写文件四个工具，而且只允许写 `USER.md`、`MEMORY.md`、`SOUL.md` 和 `skills/`。
- 运行方式：`loop.process_direct(prompt, session_key=dream_session_key(), ephemeral=True, tools=..., runtime=loop.dream_runtime())`。正常结束时推进 cursor，然后自动 git 提交。具体代码见：
  - 手动 `/dream`：`nanobot/command/builtin.py:386`
  - 定时 Dream：`nanobot/cli/gateway_runtime.py:649`，默认每 2 小时一次（`config/schema.py:63`）

## 3. 批量实验怎么驱动（关键结论）

SDK 文档专门提到"评测和基准测试"这个用途（`docs/python-sdk.md:347`）。

| 步骤 | 调用 | 要不要调模型 |
|---|---|---|
| 新建隔离工作区 | `Nanobot.from_config(config_path, workspace=临时目录)` | 否 |
| 导入一段脚本对话 | `await bot.sessions.ingest(key, messages)` | **否**，不调模型，也不自动压缩 |
| 第一阶段 | `await bot.runtime.compact_session(key)` | 是，1 次 |
| 第二阶段 | **SDK 没有接口**，要照 `cmd_dream` 的逻辑自己写约 15 行：`store = bot._loop.context.memory` → `build_dream_prompt()` → `bot._loop.process_direct(...)` → 检查完成后 `set_last_dream_cursor()`；未处理条目超过 20 条时循环调用 | 是，多次 |
| 提问 | `await bot.run(question, session_key=新的key)`。新 key 不带对话历史，只能靠长期记忆回答 | 是，1 次 |
| 检查记忆状态 | 直接读 `workspace/USER.md`、`memory/MEMORY.md` | 否 |

补充说明：
- 文档明确写了 SDK 不会启动定时 Dream，`bot.run("/dream")` 也只返回一句确认、不等它跑完（`docs/python-sdk.md:385-396`）。所以第二阶段必须自己调用。
- 第二阶段用到了私有属性 `bot._loop`。它只是没有公开，可以正常访问，但版本升级时可能改名。这也是要固定 commit 的原因之一。

## 4. 有没有插件机制（严格确认）

**有插件机制，但没有一个能接入记忆流程。** 所以 proposal 里写 "patch" 是准确的。

| 机制 | 位置 | 能不能影响记忆 |
|---|---|---|
| 工具插件：Python entry point，组名 `nanobot.tools` | `agent/tools/loader.py:71` | **不能**。插件工具注册到主 Agent 和子 Agent；Dream 运行时传入自己的工具集，直接替换主 Agent 的工具（`agent/loop.py:1274`） |
| Agent Plugins v1：`<workspace>/plugins/` 下的包，内容是 skills 和 MCP 服务器 | `agent/plugins.py` | **不能**。只提供 skills 和 MCP 工具 |
| 渠道插件：`ChannelPlugin` | `docs/channel-package-guide.md` | 不能，只管消息渠道（如 Telegram、飞书） |
| SDK Hooks：`AgentHook` | `agent/hook.py:67` | 只能观察和后处理单次运行，文档定位是日志、指标、追踪；不能改写记忆更新逻辑 |
| 工作区提示词覆盖：`prompts/dream.md` | `memory.py:474` | **能**，但只能替换 Dream 的提示词，不能加检索步骤 |

`docs/architecture.md:219-226` 列出了官方扩展点：Provider、Channel、Tool、Agent Plugin、MCP、Skill、CLI App。其中没有记忆。

**对我们的影响**：
- 方法里"按关系类型修改记忆"的规则，可以通过 `prompts/dream.md` 实现，零源码改动。
- "检索冲突的旧记忆"和"判断新旧事实关系"需要写代码，有两种做法：
  - **A（推荐）**：在 fork 里改 `build_dream_prompt()`，把检索出的候选冲突附在提示词后面。改动约几十行，最干净。
  - **B（不改源码）**：在我们自己的实验脚本里，Dream 运行前先做冲突分析，再把结果写进当次的 `prompts/dream.md`。能跑，但不够优雅，报告里要说明。

## 5. 需要实际运行确认的事项（未验证）

1. 用 SDK 导入对话再 `compact_session`，是否稳定产出带标签的 `history.jsonl` 条目。需要 API key。
2. 照搬 `cmd_dream` 的逻辑能否在 SDK 脚本里跑完，并正确推进 cursor。
3. 一个模拟用户跑完 8 到 10 个会话，大约要调多少次模型、用多少 token，据此估算总费用。
4. Consolidator 在压缩时是否能看到已有的 `USER.md`。如果看不到，就更难识别隐含的更新。Issue #4212 和未合并的 PR #4621 讨论过相关问题。
5. ~~本地单测能否通过~~ → 已确认：`test_dream.py`、`test_consolidator.py`、`test_memory_store.py` 共 160 个测试全部通过（2026-11-08 于 44d567e、2026-11-09 于 5c72ced，Python 3.14）。

## 6. 本地环境

- 虚拟环境：`D:\7607NLP\.venv`（Python 3.14），已用 `pip install -e ./nanobot` 安装 nanobot。
- 运行测试：`D:\7607NLP\.venv\Scripts\python -m pytest tests/agent/test_dream.py -q`（在 `nanobot/` 目录下执行）。
- 结果见 TASKS.md 中 T1 的状态。

## 7. 模拟时钟能否实现（2026-11-09，基于 5c72ced 读代码，未运行验证）

nanobot 有三处用到时间，三处都能在 harness 里控制，不用改源码：

| 位置 | 现状 | harness 里怎么控制 |
|---|---|---|
| 回答阶段的"当前时间" | 默认**不注入**提示词：`identity.md` 只有 `{{ runtime }}`，内容是操作系统和 Python 版本（`context.py:148`） | 用 SDK 公开接口 `bot.runtime.add_context_provider(provider)`（`sdk/clients.py:135`）注入 `Current date: <checkpoint.now>` |
| Consolidator 看到的消息时间 | 取每条消息的 `timestamp` 字段（`memory.py:621-624`） | `sessions.ingest()` 会保留消息里的全部字段（`sdk/clients.py:36-38`），所以导入时直接带上模拟时间戳 |
| `history.jsonl` 的时间戳，也就是 Dream 看到的 `[时间]`（`memory.py:521`） | `datetime.now()`（`memory.py:300`） | harness 里替换 `nanobot.agent.memory.datetime`（该模块用的是 `from datetime import datetime`，`memory.py:14`），让 `now()` 返回模拟时间 |

需要运行验证的点：注册的 provider 在 `bot.run()` 时是否生效；替换 `datetime` 会不会影响其他用到 `datetime` 的地方（比如 `memory.py:679` 的 Dream 会话 key，这一处无害）。

## 8. 第一次端到端运行（2026-11-09，dev_sample_01，nanobot 原版，HKU 网关 DeepSeek-V3.2）

脚本 `scripts/pipeline_once.py`，结果在 `runs/t1_try1/`（`report.json` 和两个检查点的记忆快照）。

**已验证**（第 5 节的第 1–3 条和第 7 节）：SDK 导入 → `compact_session` → 照搬 `cmd_dream` 的 Dream → 提问，整条链路能跑通，cursor 正常推进；`history.jsonl` 的时间戳是模拟时间。时钟注入有间接证据：c1 在出差期间问"现在在哪"，答对了 Shanghai。

**选择题**：c1 2/2，c2 5/6。答错的是上课日（答成过期的 Tuesday）。

**直接看记忆文件，问题比准确率显示的多**：
- 上课日这个关键事实在最终记忆里**整个丢了**（误删），答题时只能靠猜。
- 隐含更新没处理：USER.md 仍写 "Data analyst at Northwind Analytics"，新公司只以"事件"形式出现在 MEMORY.md。答题时模型自己推断出了新公司，但两个文件互相矛盾。
- 噪声：4 个标记里有 2 个（Thistlewick、Brindlecove）被写进了 MEMORY.md。
- 冗余：饮食、过敏、姐姐吃纯素这几条在 USER.md 和 MEMORY.md 里**各写了一遍**。
- 做对了：部分更新（pescatarian）、互补条件、干扰项归属、临时出差到期后的处理。
- 压缩阶段把 "no meat or fish" 压成了 "vegetarian"，后面又被 partial update 覆盖了。

**token（剔除 429 失败的调用）**：

| 阶段 | 成功调用 | 输入 token | 输出 token |
|---|---|---|---|
| 压缩 | 11 | 76,115 | 1,257 |
| Dream | 59 | 226,602 | 8,945 |
| 提问（8 题） | 8 | 10,181 | 16 |
| 合计 | 78 | 312,898 | 10,218 |

Dream 占了约 72% 的输入 token。提问阶段不带工具，每题约 1.3k token；作为对比，带工具的普通对话一次约 6.1k。

**限流是主要瓶颈**：121 次请求中有 43 次返回 429（"rate limit is exceeded"），每个会话约 2–3 分钟，一个用户总共约 20 分钟，大部分时间花在等待重试上。

**harness 待修（T3）**：①工作区没有 git，`dream_content_diff()` 总是为空，所以日志里的 "no changes" 不可信，要改成自己对比文件；②账本要单独标出 429 失败的调用（目前只在事后分析时剔除）。

## 9. 换成 DeepSeek 官方 deepseek-flash 后重跑（2026-11-10）

配置：DeepSeek 官方 API，`deepseek-flash`（V4.1-Flash），reasoningEffort=low。结果在 `runs/t1_try2_flash/` 和 `runs/t1_try2_flash_s2/`。

| | HKU 网关 V3.2（第 8 节） | deepseek-flash 样例 1 | deepseek-flash 样例 2 |
|---|---|---|---|
| 选择题 | 7/8 | 8/8 | 全对（c2 6/6） |
| 每个用户耗时 | 约 20 分钟（43 次 429） | 约 1.7 分钟，没有报错 | 约 2 分钟 |
| 输入 / 输出 token | 31.3 万 / 1.0 万 | 18.3 万 / 0.8 万 | 16.8 万 / 0.9 万 |

**记忆质量**：
- 样例 1 的记忆很干净：隐含换工作已更新，上课日是周三，没有噪声，没有跨文件重复，MEMORY.md 基本是空的。
- 样例 2 回答全对，但**记忆不够精简**：
  - MEMORY.md 里有大量工作状态细节（"Current Sprint"、"Next action"）；
  - 旧值还留着，比如 "moved from November 30"、"Superseded Daniel Wong"，违反了 `must_not_contain`；
  - 请假已到期（检查点时间是 10-20），记忆里仍写着 "On leave until October 12"。这是因为请假之后没有新对话，Dream 不会再运行。答题时模型根据注入的日期自己推理出请假已结束，这也说明时钟注入确实生效了。

**结论**：换成更强的模型后，nanobot 原版在简单样例上的准确率接近满分。仍有改进空间的地方主要在精简：过期内容的残留、到期没清理、工作细节的堆积。

**其他**：退出时出现 `async generator already executing` 的警告，是程序关闭时异步流的清理问题，不影响结果，T3 时再看。
