# T14 消融实现与验收

2026-11-12：两项消融实现完成，可通过现有单用户和批量入口运行。本轮仅做本地功能验证，没有新增 DeepSeek 调用、测试集运行或效果实验。正式模型效果与费用对比属于 T15，不能从本轮测试推断消融效果。

| 系统名 | 比较对象 | 唯一改变的政策 |
|---|---|---|
| `revise_merge_overwrite` | `revise_merge` | 使用相同词法检索，取消模型关系分类；有匹配时固定 supersede 最高排名的一条，无匹配则新增 |
| `curate_mem_no_selection` | `curate_mem` | 取消未来有用性挑选，要求提取全部用户陈述及显式请求，包括偶发细节、一次性任务和临时事实 |

覆盖消融保留原始 Consolidator、检索、Dream 文件权限、语义保护、失败回滚、重试上限及 cursor 规则。它不会将整个 top-k 都删除，也不会调用分类器。审计 `memory/revise_merge_plans.jsonl` 记录 `policy=always_overwrite`、空分类调用 attempts 和实际计划。独立语义保护可能拒绝覆盖；因此实验应同时报告拒绝/未推进情况，不能将其描述成无条件成功覆盖。

去挑选消融保留必要的结构化适配器，使旁路索引仍获得主体、属性、条件、有效期和逐字来源；没有改为把普通摘要强行塞进候选字段。它取消的是有用性筛选，不是来源保护。助手建议和猜测仍排除，任务请求仍保留其具体作用域；关系处理、日期刷新、发布和校验与 CurateMem 相同。恢复提取也使用去挑选提示，避免恢复时悄悄回到完整方法。提示政策变更不修改 SOURCE 原文。

这种消融检验的是“显式有用性挑选指令”的贡献，并非完全没有模型提取、后续整理或隐式选择。原设计“去掉 3.1”在需要结构化来源索引的当前实现中采用上述适配，报告时必须说明。

## 本地证据

- 完整 `tests/`：95 passed；之后新增覆盖维护的提交/拒绝两个场景，`tests/test_ablations.py` 五项全部通过。
- 注册名可通过 `make_system` 创建，沿用 `harness.run_user`、`harness.run_batch`，不用独立实验管线。
- 使用真实 MemoryStore 的检索和计划边界，验证最高匹配覆盖、无匹配新增，禁止分类器调用。
- 覆盖维护实际进入原 `run_dream`：验证接受后推进 cursor，拒绝后最多两次、恢复原记忆且不推进。
- archive hook 与恢复路径验证去挑选指令、候选/普通 history 分离、上下文复位，以及伪造引文拒绝。
- CurateMem 实际维护编排测试同时覆盖完整方法与去挑选消融，确认用户来源到达 guard，提交后两个 cursor 一致。

## 后续运行入口

以下命令会使用 API，仅供 T15 执行，不是本轮已经运行的证据。每次使用尚不存在的 replay 目录，避免覆盖历史产物；比较时统一模型、推理配置、维护频率和用户/随机种子，分别统计维护与答题成本。

```powershell
.\.venv\Scripts\python.exe -m harness.run_batch --users data/dev/dev_001.json --systems revise_merge revise_merge_overwrite curate_mem curate_mem_no_selection --replays 201 --workers 1
```

不能复用完整 CurateMem 已筛选的候选归档来评估去挑选消融，否则被移除的选择政策已在缓存中执行，比较无效。本轮未做这样的替代实验。已有 T13 的质量缺陷和数据冲突见 [T13_REVIEW.md](T13_REVIEW.md)，本任务未修改开发集金标准，也不解决那些问题。
