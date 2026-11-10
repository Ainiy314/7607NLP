# 7607NLP — Efficient Agent Memory Curation in nanobot

COMP7607A 课程项目（HKU）。研究个人 Agent nanobot 的长期记忆维护：选择、压缩、更新。

- **新组员先看**：`docs/HANDOVER.md`（交接说明）
- 任务和进度：`TASKS.md`；工作记录、发现和问题：`FINDINGS.md`
- 方法设计：`docs/METHOD.md`；报告草稿：`docs/REPORT_DRAFT.md`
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
- **已有系统**：`nanobot_default`、`append_only`、`full_context`、`truncation:chars=N|tokens=N|ratio=R`、`summarization:ratio=R|tokens=N`。截断和摘要读取原版的记忆快照，`run_batch` 会自动先跑原版。
- **费用**：价格在 `config/prices.json`。比较系统时按无缓存价格计算，因为是否命中缓存取决于跑的先后顺序；实际花费另列一栏。
- **新增系统**：在 `harness/systems.py` 里继承 `System`，实现 `after_session`（必要时再实现 `before_checkpoint` 和 `answer`），然后注册到 `SYSTEMS`。

数据生成（T7/T8，需要 API，30 个用户约 $3）：`.venv/Scripts/python -m gen.generate --split dev --n 10`；已有的剧本和渲染缓存会复用。
分析：`scripts/pilot_growth.py`（逐会话看记忆变化）、`scripts/error_analysis.py`（错题归因）。

`scripts/pipeline_once.py` 是 T1 的一次性原型，已被 harness 取代，只保留作记录。
