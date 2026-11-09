# 7607NLP — Efficient Agent Memory Curation in nanobot

COMP7607A 课程项目（HKU）。研究个人 Agent nanobot 的长期记忆维护：选择、压缩、更新。

- 任务和进度：`TASKS.md`
- 交接说明（给 Claude 和新加入的人）：`HANDOFF.md`
- proposal（Overleaf 源码，pdfLaTeX）：`proposal.txt`
- nanobot 记忆模块笔记：`notes/T1_nanobot_memory.md`
- 数据格式：`data/FORMAT.md`；样例用户：`data/samples/`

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
.venv/Scripts/python scripts/smoke_test.py                                  # 测一次模型调用
.venv/Scripts/python tools/validate_user.py data/samples/*.json             # 校验数据文件
.venv/Scripts/python scripts/pipeline_once.py data/samples/dev_sample_01.json   # 用 nanobot 原版跑一个用户
```

运行结果写在 `runs/`，不提交。
