# T12 ReviseMerge 实现记录（2026-11-11）

状态：原型已接入，尚未完成 T12 验收，不可用于正式比较。

## 生产回归 Replay 4（2026-11-11）

使用生产 planner 提示与修复逻辑，运行同样短样例 `--replay 4`，保留旧记录。输出 `runs/revise_merge/dev_sample_01/r4/`：326.1 秒，8/8 正确，8 个会话最终 Dream 均完成，全部 ledger 阶段零失败调用。8 批计划均第一次通过结构校验、零修复、零回退。

44 条决定分布：unrelated 17、duplicate 11、complement 6、scope 4、supersede 4、refine 2。出现全部关系不等于分类准确率已被验证；当前人工局部检查确认重复过敏/饮食、推导例外与公司更新的指令符合目标，未完成全部 44 条盲审。

s05 第一次改写删除 data analyst 职位，校验拒绝并恢复，第二次成功；9 次校验调用均记入维护成本。最终 369 cl100k token，SOUL.md 为空。人工查看最终快照保留饮食限制、过敏、推导例外和亲属主体，但仍有已结束上海旅行的历史注释和多条任务建议，未证明清洁度或压缩优势。

验收结论：短样例生产回归通过，开发集泛化、完整语义核查与公平成本比较尚待完成。T12 仍为进行中，不能宣称完整研究验收通过。T13 开始候选事实来源解析，见 `docs/T13_IMPLEMENTATION.md`。

## 计划输出与诊断修复（2026-11-11）

- r3 的日志确认 cursor 6 finish=length；cursor 3/7 为 unknown target。旧日志没有保存原响应，因此无法倒推出具体错误 ID，不能声称原因已经完全确定。
- `request_plan` 统一处理解析、schema 验证及最多一次语义修复：逐候选目标白名单写入错误反馈，错误或取消响应不再额外语义重试；输出截断/非法 JSON/无效目标可修复一次，仍失败回退。原始 content、finish、错误及每次尝试写入审计。所有调用仍在 revise_plan 阶段记账。
- 请求显式设置 max_tokens=8192、reasoning_effort=low、temperature=0；校验调用也显式 low/0。此前辅助调用没有显式传递这两个设置，不能认为它们自动继承了主 Agent 的配置。提高预算是可观测的资源取舍，不是已证明的省钱措施。
- 新增三项测试覆盖非法 JSON/截断修复、修复次数上限，合计 8 passed。
- 新脚本 `scripts/check_revise_plan.py` 重放 r3 三个失败输入，仅调用 planner，不运行 Dream 或 probes；使用独立的简化诊断提示，不能代替生产提示下的完整回归。
- 命令：设置 NO_PROXY 与 TIKTOKEN_CACHE_DIR 后，`.venv/Scripts/python scripts/check_revise_plan.py runs/revise_merge/dev_sample_01/r3/workspace/memory/revise_merge_plans.jsonl runs/_t12_plan_repair_check`。cursor 3/7 首次通过，cursor 6 首次引用了不属于该候选的目标，第二次修复成功。共 4 次调用、零 provider 错误，输入 4629 / 输出 22003 token；输出包含提供方计入的推理开销，未据此宣称更省。
- 三条诊断均得到结构合法计划，不代表六类语义分类正确。后续仍需生产提示下的完整回归与开发集人工核对，T12 继续进行中。

## 连接与权限修复、Replay 3（2026-11-11）

- 连接诊断不带 key、不调用模型：对 `https://api.deepseek.com/models`，httpx 默认环境路径两次均 WinError 10054；`trust_env=False` 两次分别约 0.23/0.45 秒返回 401。仅设置 `NO_PROXY=api.deepseek.com` 后默认 httpx 也约 0.23 秒返回 401。证据指向环境代理/网络路径，不能推断所有机器都需要绕过代理。没有修改系统代理。
- 新增 `MemoryEditTools`：只提供 read_file、edit_file、write_file；每次写入前验证解析后的精确路径，只允许 USER.md 和 memory/MEMORY.md。SOUL.md、skills、history、越界路径均拒绝，apply_patch 不暴露。默认系统的 Dream 工具不变。
- 即使 planner 回退，也附加明确的编辑约束：保留亲属事实与条件，建议不得变成偏好，优先局部编辑。语义校验与回滚仍保留。
- 新增权限测试后共 5 passed：`.venv/Scripts/python -m pytest tests/test_revise_merge.py -q --basetemp runs/pytest_t12_permissions -o asyncio_default_fixture_loop_scope=function`。差异检查通过。
- 当前进程设置 NO_PROXY 和分词缓存后，运行同样短样例 `--replay 3`，输出 `runs/revise_merge/dev_sample_01/r3/`。393.4 秒结束，8 个会话 Dream 均 completed，两个检查点分别 2/2、6/6，所有 ledger 阶段 failed_calls=0。
- **仍有计划失败**：8 次计划只有 5 次通过 schema 校验，2 次 unknown target、1 次 planner did not complete。不能将无网络失败等同于八次计划成功。8 次改写后模型校验均接受；最终记忆 404 cl100k token，SOUL.md 为空。
- 人工查看最终快照：保留过敏、饮食、完整推导例外和姐姐的 vegan 信息；仍保留已结束上海旅行的历史注释，说明 8/8 不能替代记忆清洁度评价。此处仅检查最终快照，不构成完整事实精确率/召回率审计。
- 待办：保留失败计划原始响应并修正目标 ID 约束/输出完成问题，再验证六类关系及开发集；T12 尚未标记完成。没有以 r3 与旧原版调试结果作公平性能比较。

## Replay 2 重试结果（2026-11-11）

用户要求再次尝试，使用相同短样例与 `--replay 2`，保留 r1。输出 `runs/revise_merge/dev_sample_01/r2/`，本次完整结束，耗时 765.2 秒，8 题答对 6 题：c1 为 0/2（一个旧值，一个 API 连接失败），c2 为 6/6。

- 8 次计划生成中仅 3 次有有效计划，5 次未完成而回退；全 ledger 共 63 条失败调用记录，不能解释为 63 个独立用户请求。
- s04 Dream 因连接错误失败并保留 cursor；s07 首次改写因 SOUL.md 变化拒绝，重试后语义校验认为遗漏姐姐来访的饮食条件并把建议当偏好，故再次拒绝、恢复旧记忆并保留 cursor。s08 完成。
- 最终记忆 300 cl100k token（USER.md 162、MEMORY.md 138）；汇总器显示的 285 是检查点聚合值，不是最终快照大小。
- 生成报告 `runs/_eval_retry2/report.md`。此报告包含旧原版调试运行，后者采用过分词回退且自身维护失败，重复编号也不同；表中的并列数值不构成公平比较。费用按配置估算，不是账单核验。
- 结论：完整文件输出路径已验证，网络和改写问题均存在，T12 验收仍未通过。下一步应定位连接问题，并修改 Dream 的工具权限与改写约束；不应盲目追加付费重跑。

## 第二轮更新（2026-11-11）

- 已加入英语主体/属性别名检索键，区分 user 与 sister/brother 等显式第三方；仍是启发式，不是通用语义解析器。
- 新增改写后的独立模型校验，检查主体、否定、取值、条件、有效期及无关事实删除；SOUL.md 变更直接拒绝。校验失败恢复本批之前三个 Markdown 文件，最多再尝试一次；仍失败不推进 history cursor。该机制只保护三个 Markdown，不保证 skills 等其他副作用回滚。
- 校验调用记入 `revise_validate`，计划调用记入 `revise_plan`；评估器把非 probe 阶段计入维护成本。校验日志为工作区 `memory/revise_merge_validation.jsonl`。
- 分词表通过直接 HTTPS 下载并核验 SHA256，已缓存；`tiktoken.get_encoding('cl100k_base')` 可用。运行时可将 `TIKTOKEN_CACHE_DIR` 指向 `$env:TEMP/data-gym-cache`。网络 API 连接仍会重试，尚未宣称解决。
- 新增 `tests/test_revise_merge.py`：主体检索排序、非法目标拒绝、两次拒绝后的回滚与 cursor 保留、首次拒绝后第二次接受并推进 cursor。命令 `.venv/Scripts/python -m pytest tests/test_revise_merge.py -q --basetemp runs/pytest_t12_validation -o asyncio_default_fixture_loop_scope=function`，4 passed。最初默认临时目录触发权限清理错误，改用项目 runs 下的临时目录后通过。
- 端到端验证已因持续连接失败主动中止：`runs/revise_merge/dev_sample_01/r1/` 中 s01、s02 完成，s03 Dream 失败后恢复原记忆并保留 cursor；随后仍有连续网络错误。保留已有快照和审计日志，没有完整 result.json，不报告准确率或总费用，也未跑测试集。重跑应换 replay（例如 `--replay 2`），避免覆盖此次调试证据。

以下“验收前还需完成”是第一版的历史缺口；主体/属性启发式和改写后保护现已有实现，仍需模型端验证及人工检查，不能解释为语义正确性保证。

## 当前实现

- `harness/revise_merge.py` 提供 `revise_merge` 系统，原 Consolidator 不改。
- `harness/systems.py` 的 `run_dream` 新增可选异步 planner；原系统不传 planner，流程保持原样。
- 候选来自尚未消费的 Consolidator history 行，不读取 gold、items、probes 或 memory_gold。
- 对当前三个 Markdown 文件建立临时行索引，按规范化词汇的 Jaccard 相似度取最多 5 行；行号是本批编辑前的位置，不是跨批稳定 ID。
- 一次模型调用输出六类关系与编辑指令，记录在 ledger 的 `revise_plan` 阶段。计划附加给原 Dream，通过既有工具执行；原有完成判断与 cursor 推进规则保留。
- 检查候选数量、候选 ID、关系类别、目标是否属于检索集及非空编辑指令。无效 JSON、无效目标或未完成响应回退到原 Dream，并记录原因。
- 审计数据保存在工作区 `memory/revise_merge_plans.jsonl`，不作为回答上下文注入。

## 验证

系统注册、词法检索、越界目标拒绝、Python 编译和 `git diff --check` 已通过。未新增模型运行，尚不能证明模型计划正确或实际改写保留事实。

## 验收前还需完成

1. 主体/属性规范化键：当前只有词法检索；同义改写可能检索不到。
2. 改写后的主体、否定、值和条件检查，以及失败保留原条目的保护；当前只有提示词要求，未实现程序校验。
3. 网络与分词缓存问题仍未解决；修复后在 samples 和 dev 上验证六类关系、失败回退及端到端行为。
4. 复核计划大小、长 history 的处理、维护成本及同等运行参数；冻结前不得跑正式测试集。

暂用命令（原型调试）：

```powershell
.\.venv\Scripts\python.exe -m harness.run_user --user data/samples/dev_sample_01.json --system revise_merge
```

T13 的整合器候选事实块、持久 sidecar 和确定性到期清理尚未实现。
