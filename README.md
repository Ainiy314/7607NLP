# 7607NLP — Efficient Agent Memory Curation in nanobot

COMP7607A 课程项目（HKU）。研究个人 Agent nanobot 的长期记忆维护：选择、压缩、更新。

- **当前交接入口**：[项目收尾状态](docs/REMAINING_WORK.md)
- 任务和进度：`TASKS.md`；工作记录、发现和问题：`FINDINGS.md`
- 方法设计：[方法文档](docs/METHOD.md)。最终汇报材料：[报告 PDF](docs/REPORT_FINAL.pdf) · [Overleaf 上传包](docs/CurateMem_Overleaf.zip) · [报告源稿](docs/REPORT_DRAFT.md) · [团队 PPT](docs/demo/T20_TEAM_FINAL.pptx) · [逐页讲稿](docs/demo/T20_RECORDING_SCRIPT.md)
- proposal（Overleaf 源码，pdfLaTeX）：`proposal.txt`
- nanobot 记忆模块笔记：`notes/T1_nanobot_memory.md`
- 数据格式：`data/FORMAT.md`；样例用户：`data/samples/`；正式数据：`data/dev/`（10 人）、`data/test/`（30 人），生成器在 `gen/`

## 环境搭建（Windows）

```bash
# 1. 在项目根目录克隆 nanobot，并固定到我们研究的 commit
git clone https://github.com/HKUDS/nanobot.git
cd nanobot && git checkout 5c72ced2feb3b4569cfea1e36c5159114ebadb50 && cd ..

# 2. 建虚拟环境并安装（需要 Python 3.14；"python" 命令如果是 Windows Store 占位程序，就用 "py"）
py -3.14 -m venv .venv
.venv/Scripts/python -m pip install -e ./nanobot pytest pytest-asyncio

# 3. Windows 智能应用控制会拦截 jiter 0.19.0 的 DLL，降到 0.17.0
.venv/Scripts/python -m pip install jiter==0.17.0

# 4. 配置 API key：复制示例文件，填上自己的 DeepSeek key（这个文件不会被提交）
cp config/nanobot.example.json config/nanobot.local.json
```

## 常用命令

本机连接排查（2026-11-11）：若模型调用反复报 Connection error，可先在 PowerShell 当前终端设置仅 DeepSeek 域名绕过环境代理（不会修改系统代理）；本机公共端点测试中默认路径两次连接重置，绕过后均正常返回 HTTP 响应：

```powershell
$env:NO_PROXY = (@($env:NO_PROXY, 'api.deepseek.com') | Where-Object { $_ }) -join ','
$env:TIKTOKEN_CACHE_DIR = Join-Path $env:TEMP 'data-gym-cache'
```

分词缓存需预先准备。本机已下载并核验 cl100k_base；缓存不存在时仍需要网络下载。上述 NO_PROXY 设置仅适用于允许直连 DeepSeek 的网络，其他机器应先诊断再使用。

```bash
.venv/Scripts/python scripts/smoke_test.py                          # 测一次模型调用
.venv/Scripts/python tools/validate_user.py data/samples/*.json     # 校验数据文件

# 实验 harness（T3）：并行跑多个（用户, 系统, 重复）；已完成的会跳过，中断后可以接着跑
.venv/Scripts/python -m harness.run_batch --users "data/samples/*.json" \
    --systems nanobot_default append_only full_context truncation:chars=8000 truncation:ratio=0.5 summarization:ratio=0.5 \
    --replays 1 --workers 4
# 只跑一个
.venv/Scripts/python -m harness.run_user --user data/samples/dev_sample_01.json --system nanobot_default --overwrite

# 汇总评测（T5）：写到 runs/_eval/report.md、summary.json、per_category.csv
.venv/Scripts/python -m harness.evaluate
```

- **结果目录**：`runs/<系统>/<用户>/r<重复>/`（不提交）。`result.json` 是答案、记忆大小和 token；`ledger.jsonl` 记录每次模型调用；`memory_<检查点>.json` 是记忆快照。
- **已有系统**：`nanobot_default`、`prompt_only`、`append_only`、`full_context`、`truncation:chars=N|tokens=N|ratio=R`、`summarization:ratio=R|tokens=N`。截断和摘要读取原版的记忆快照，`run_batch` 会自动先跑原版。
- **费用**：价格在 `config/prices.json`。比较系统时按无缓存价格计算，因为是否命中缓存取决于跑的先后顺序；实际花费另列一栏。
- **新增系统**：在 `harness/systems.py` 里继承 `System`，实现 `after_session`（必要时再实现 `before_checkpoint` 和 `answer`），然后注册到 `SYSTEMS`。

数据生成（T7/T8，需要 API，30 个用户约 $3）：`.venv/Scripts/python -m gen.generate --split dev --n 10`；已有的剧本和渲染缓存会复用。
分析：`scripts/pilot_growth.py`（逐会话看记忆变化）、`scripts/error_analysis.py`（错题归因）。

T10记忆质量评测已完成实现与短样例技术验收，统一说明见 [docs/T10.md](docs/T10.md)。136项测试通过，11个证据包及3组对照可用 `python scripts/check_t10_acceptance.py` 零API复验。进度记在TASKS，发现记在FINDINGS；T15开发集可靠性及20次运行人工校准仍待完成。

T11提示词基线：`prompt_only`只改两阶段提示，用来比较“加强提示”与“显式程序维护”的贡献。147项项目测试通过，一个真实短样例8/8；相对较早原版，最终记忆约少20.2%、每题回答输入约少5.1%，但累计输入及调用更多，不构成整体优势结论。交付内容、缺陷、费用、复验和T15待办统一见 [docs/T11.md](docs/T11.md)。

T15准备与修复集中在[docs/T15.md](docs/T15.md)：逐模型计费、两道开发城市题、裁判政策分版及脱敏设置检查。run_user/run_batch/memory_judge可用`--budget-usd`和`--max-calls`限制后续请求；带限制的batch要求workers=1、新replay及独立plan-out目录。费用阈值按配置无缓存peak价，当前响应可能越过阈值，不是实际扣费硬上限。新probe分报系统提示中的记忆边际token代理，旧记录缺项显示n/a。237项本地测试通过，尚未开展新的付费试跑或冻结正式协议。

`scripts/pipeline_once.py` 是 T1 的一次性原型，已被 harness 取代，只保留作记录。

2026-11-13最新交付：两个开发用户的原版/prompt-only配对已补齐，T19 [静态演示](docs/demo/T19_DEMO.md)及可分享证据包已完成，`python scripts/build_t19_demo.py`可零API重建；241项测试通过。含旧中断、Demo和裁判的无缓存费用估算$1.6971594，非实际账单。T15仍待20次人工校准、方法长会话/消融验证及协议冻结；正式测试未运行。运行汇总见`runs/t15/authorized_20261113/report.md`，状态见`docs/T15.md`。

## CurateMem（T13）

当前实现为 `harness/curate_mem.py`，使用独立工作区和来源索引。
验收进度及限制见 [docs/T13_ACCEPTANCE.md](docs/T13_ACCEPTANCE.md)。

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q -o asyncio_default_fixture_loop_scope=function
# 使用尚不存在的 replay 目录，避免覆盖旧证据
.\.venv\Scripts\python.exe -m harness.run_user --user data/samples/dev_sample_01.json --system curate_mem --replay 20
.\.venv\Scripts\python.exe scripts/audit_curate_run.py runs/curate_mem/dev_sample_01/r20
```

候选与重提取审计位于 `workspace/memory/candidate_archive.jsonl`；
关系、拒绝及发布差异位于 `curate_mem_updates.jsonl`。
`fact_index.json` 保留来源、有效期及 Markdown 位置，完整索引不进入回答提示。
未来事件提前显示为 upcoming；截止日当天仍有效，次日起从活跃记忆移除。
所有已返回的模型调用逐条写入 `ledger.jsonl`，包括恢复与失败调用。
审计脚本按项目配置价格报告成本估计，不代表账户实际扣款。
已有记忆无模型导入，保留原文与旧文件来源；仅恢复显式主体字段，不猜测普通文本的用户归属。



T13 delivered (2026-11-12): implementation and development functional regression complete; latest local suite 91 passed. All 19/17 sessions completed; probes 26/28 and 28/28; source/index audits errors=[]. Known semantic defects and a dataset inconsistency remain disclosed in docs/T13_REVIEW.md. See docs/T13_ACCEPTANCE.md. No additional paid calls; T14 and formal test-set experiments not started.

T14（2026-11-12）实现完成：新增 `revise_merge_overwrite`（检索后固定覆盖最高匹配，不分类）与 `curate_mem_no_selection`（不按未来有用性筛选用户陈述/请求）。两者使用现有运行入口，保留各自父系统的发布及失败保护。没有新增付费验证，尚无正式消融效果结论。定义、测试与运行命令见 [T14_ACCEPTANCE.md](docs/T14_ACCEPTANCE.md)。


## C evaluation handoff and consolidated progress

- [Task outcomes and group discussion](docs/C_WORK_SUMMARY.md)
- [Consolidated T15 report](docs/T15.md)
- [Current handoff](docs/C_HANDOFF.md)
- [Remaining work and ownership](docs/REMAINING_WORK.md)
- Archived personal materials from Zihan's T20 work ([slides](docs/archive/demo/T20_C_SLIDES.pptx), [speaker notes](docs/archive/demo/T20_C_PRESENTATION.md))

T20 slides can be opened directly. To rebuild them offline, install the optional presentation dependency with `.venv/Scripts/python -m pip install python-pptx`, then run `.venv/Scripts/python scripts/build_t20_presentation.py`. This does not call an API; `python-pptx` is not required for the experiment runner.

T15 开发评测交付已于 2026-11-21 签收，运行与审核记录见 [T15 验收](docs/T15.md)。T16 已完成约定的两人十设置配对。原五人方案取得 34/50 个完整运行。T17 的 30 道抽样错题已由 Ruixin Gu 复核，原评分保留。实际覆盖、配对结果和局限见 [英文报告](docs/REPORT_FINAL.pdf)，可随仓库分享的结果见 [T16 证据](artifacts/t16/README.md)。
