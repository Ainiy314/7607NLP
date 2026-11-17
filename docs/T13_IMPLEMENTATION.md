# Current delivery status (2026-11-12)

T13 delivered (2026-11-12): implementation and development functional regression complete; latest local suite 91 passed. All 19/17 sessions completed; probes 26/28 and 28/28; source/index audits errors=[]. Known semantic defects and a dataset inconsistency remain disclosed in docs/T13_REVIEW.md. See docs/T13_ACCEPTANCE.md. No additional paid calls; T14 and formal test-set experiments not started.

The following is historical. Old statuses, process handles, and pending instructions are superseded. Do not rerun account checks or paid audits for T13.

---

# T13 CurateMem 实现记录（2026-11-11）

状态：curate_mem 已注册，候选/索引/Dream 链路已接入；正在进行多会话回归，T13 尚未完成。下方按阶段保留实现历史，旧阶段的待办不代表最新状态。

## 第七步：语义重建与 Replay 2 缺陷定位（2026-11-11）

- `publish_with_repair` 在语义拒绝后把原因传回关系规划及 replacement 生成，从最后提交的索引重新构造整批候选，最多两次；不再只是重写相同内容。拒绝两次仍保留原索引与 cursor。两项本地测试覆盖成功修复及拒绝上限。
- 模型运行同样短样例 `--system curate_mem --replay 2`，360.4 秒完整结束，无失败调用，但 5/8 正确（c1 1/2、c2 4/6）。s01–s04 最终完成，s04 的重建带有校验反馈；s05–s08 仍拒绝并停在 cursor 4。证据 `runs/curate_mem/dev_sample_01/r2/`，不是正式质量结论。
- 定位到真实检索缺口：旧事实 attribute=occupation/value=data analyst at Northwind Analytics，新事实 attribute=employer/value=Harbour Robotics，没有共享词，导致旧公司条目无法检索；现已增加 employment 属性别名归一化，并有回归测试。
- 定位到校验依据缺口：候选引用的用户原文明确说了“The new team is great”，摘要没有保留，校验却称该细节无来源。现给 CurateMem 校验传入通过用户轮次/原文匹配验证的 source_evidence，明确摘要可能不完整；仍要求检查主体和语义，引用不是所有推断的许可证。
- 此两项追加修复尚未模型回归。全套 43 项本地测试通过，含校验请求携带来源引文检查。T13 仍未完成；下一步验证最新修复及过期事件场景，不应将旧 5/8 归因于模型总体能力。

## 第六步：恢复、路由与多会话缺陷修复（2026-11-11）

- 新的解析 fallback 审计保留 source_messages。CurateMem 可从这些真实来源轮次发起一次 candidate_recover 调用，仍按原文证据/schema 解析；成功只追加修复后的候选关联，不重写已归档检查点，失败仍不消费 cursor。旧日志没有 source_messages 时不伪造来源，仍暂停。此恢复是保留 checkpoint 后重新提取，不是原版 Dream 自由写入回退，属于实现与 proposal 的差异。
- 项目路由新增有限启发式：subject/attribute 出现 project、milestone、deliverable 时写 MEMORY.md，其余写 USER.md。不声称通用项目分类器；真实路由效果尚未验证。
- 真实完整短样例命令 `python -m harness.run_user --user data/samples/dev_sample_01.json --system curate_mem --replay 1`（项目 .venv、NO_PROXY/分词设置），证据 `runs/curate_mem/dev_sample_01/r1/`。s01/s02 完成，s03 拒绝后保留原状态，后续重新处理 s03 成功；但 s04 合并丢掉课堂时间，在 s04–s06 反复拒绝，故主动中止。未生成完整 result.json、未完成 probes，不报告准确率或总费用。
- 实际日志暴露两个问题：互补 replacement 只保留新增信息，且拒绝后再次发布相同 replacement 无法修复语义。已修正 complement 为保守拼接去重后的旧/新值与条件，不再调用模型做互补缩写；有效期不同则拒绝，避免扩大期限。该选择牺牲部分压缩，后续必须测量大小与成本。
- 新增课堂时间与晚餐条件保留的回归测试，并覆盖恢复成功不改 history、恢复失败不产生 parsed 审计、项目路由。全套 39 passed。真实中止运行发生在 complement 修复前，新修复尚未做模型回归。
- 下一步优先验证修复后的多会话场景；另需在 refine/supersede 语义拒绝时重新生成 replacement，而非盲目重写同一内容。此前完整 T13 验收仍不通过。

## 第五步：真实系统集成与首会话检查（2026-11-11）

新增 `harness/curate_mem.py` 并以 `curate_mem` 注册到 harness。当前系统为实验实现，尚未完成 T13 验收。

- setup 安装候选 hook，初始化空工作区索引；索引 cursor 落后于 nanobot 时拒绝继续，nanobot 落后时以已提交索引 cursor 恢复，避免索引提交后进程中断导致重复消费。
- 读取 audit 中按 history_cursor 对应的候选批次，为事实分配稳定 ID 并保存来源；同主体的属性/词法检索后调用真实六类关系规划。需要 replacement 时另调模型，只允许改写值、条件和有效期，随后应用受约束的关系更新。
- Dream 通过受限工具发布确定性 Markdown；要求其输出与索引渲染精确相同，再经语义校验，最多尝试两次。提交后同步 nanobot cursor。每个辅助调用都有 ledger 阶段，另有 `curate_mem_updates.jsonl` 审计。
- checkpoint、answer 回调及会话维护前调用日期刷新；这是 harness 边界集成，未修改 nanobot 通用 SDK 的所有调用入口。
- 本地增加注册、cursor 方向恢复、来源转换与同主体检索测试，共 35 passed。最新代码还在会话维护前增加日期刷新，本地全套再次通过；下述首会话模型进程启动时尚未加载这一行，它对首日场景没有预期行为差异，仍需后续完整回归覆盖。
- 单会话输入是从手写样例复制首个会话、移除全部 checkpoints 的本地文件 `runs/curate_smoke_input.json`（user_id=curate_smoke_01），没有测试集数据。设置 NO_PROXY/TIKTOKEN_CACHE_DIR 后，执行 `.venv/Scripts/python -m harness.run_user --user runs/curate_smoke_input.json --system curate_mem --replay 1`。
- 输出 `runs/curate_mem/curate_smoke_01/r1/`，25.6 秒完成，5 条候选/5 次关系调用，Dream completed、语义校验接受、各阶段 failed_calls=0。FactIndex.load 校验通过，cursor=1，5 个活跃位置，记忆 79 cl100k token。没有 probes，不能声称准确率或效果优势。

仍有明确限制：非空已有记忆初始化暂不支持（安全拒绝）；候选解析 fallback 时普通 checkpoint 保留但系统暂停消费该 cursor，尚未实现受索引保护的原 Dream 回退；一批多个候选更新同一目标时可能需进一步去重；destination 当前统一 USER.md，项目事实路由尚未实现。需要完整短样例、多会话关系与到期集成、故障恢复及开发集验证后再考虑完成 T13。

## 第四步：关系更新与 Dream/索引连接层（2026-11-11）

- `harness/fact_updates.py` 实现六类操作边界：duplicate 保留旧表述并累积来源；scope/unrelated 新增而不隐式覆盖；complement/refine/supersede 必须由调用者提供经语义校验的 replacement。替换保留旧、新事实全部来源，拒绝跨主体覆盖、非法目标和 ID 冲突。该层不判断关系分类或替换文本是否语义正确。
- `harness/indexed_memory.py` 的 publish 接收 Dream 与语义校验回调：在 Dream 前建立恢复日志，要求其输出精确匹配拟议索引的确定性渲染，并经过语义校验后，恢复临时改写再事务提交新索引和 Markdown。异常、输出漂移、校验拒绝均保留旧版本。索引 cursor 只在提交后推进。
- before_prompt / answer 在真正回答回调之前刷新日期，不需要新的对话或模型调用。此层只接到注入回调，尚未装入真实 nanobot 上下文构建流程。
- 本地替身 Dream 验证新增来源保留、跨主体拒绝、成功/拒绝控制提交、Dream 异常回滚、无新会话时到期刷新。全套 33 项测试通过。本轮没有 API 调用。
- 仍未完成：从候选 audit 批次构造 index entry、真实关系分类与 replacement 生成、真实 Dream 回调及语义校验调用、nanobot history cursor 与 index cursor 的恢复同步、现有记忆初始化、完整 CurateMem 系统注册与端到端验证。不得将此连接层描述为完整 CurateMem 已跑通。

## 第三步：索引、日期刷新和恢复（2026-11-11）

新增独立模块 `harness/fact_index.py`，当前尚未接入完整 CurateMem 系统：

- 事实索引包含稳定 ID、主体/属性/值、条件、来源会话及原文轮次、有效期、目标 Markdown 文件，活跃事实另存 file/line 位置。元数据只在 sidecar，不整体进入 Markdown。
- 确定性渲染保留事实值及条件，明确 valid_until 为包含当天的截止日；到次日才从活跃 Markdown 排除。未来事实暂不激活，无显式截止日期的事实不会自动过期。已过期事实仍在 sidecar 保留来源，位置映射不再包含它。
- 存储独占 USER.md / memory/MEMORY.md，SOUL.md 不改。未建索引的非空旧记忆拒绝覆盖，未来必须先完成初始化索引。
- 提交前验证结构、来源字段、日期及目标文件；使用 undo journal 和逐文件 replace 发布。异常回滚原 Markdown、索引及索引内 cursor；重新打开时若有未完成 journal，先恢复旧版本。加载时核对渲染结果与文件位置，不匹配则拒绝刷新，避免覆盖外部改动。
- 这是单进程、恢复后的一致性，不是多读者同时读取时的原子快照，也不承诺断电级 fsync 持久性。索引内 cursor 尚未与 nanobot Dream cursor 联动，不能据此宣称整个流水线已有事务保护。
- 新增 7 项本地测试：截止日边界/永久事实、未来事实/条件、外部改动拒绝、注入写入失败回滚、重启恢复、已有记忆/非法目标/重复 ID、时钟倒退。命令 `.venv/Scripts/python -m pytest tests -q --basetemp runs/pytest_t13_index -o asyncio_default_fixture_loop_scope=function`，共 25 passed。没有模型调用。

下一步：候选转索引记录、六类关系更新、Dream 编辑后与索引的绑定和校验，并把到期刷新接在回答上下文构建前；这些均尚未接通。确定性渲染是当前独立存储模块的实现，如何与 Dream 保持一致需要在接入时验证并更新方法说明。

## 第二步：整合器接入（2026-11-11）

`harness/candidate_archive.py` 已实现可附加到单个 bot archiver 的 hook：保留原 archive 提示，额外要求输出候选块；原 archive 暂以 persist=False 运行，解析后只将普通检查点归档一次，候选数据写入工作区 `memory/candidate_archive.jsonl`。通过 ContextVar 将模板附加内容限定在当前 archive 调用上下文，并在 finally 中复原；原 nanobot 源码没有修改。候选块来源只使用实际 source_messages，不读取样例 items、金标准或 probes。

解析失败保留块之前的普通检查点、丢弃全部候选并记录 fallback。若普通检查点也缺失或标记反向，则在不附加候选提示的情况下调用一次原 archiver 恢复普通检查点，额外调用必须计入维护成本。异常时不伪造成功记录。持久化参数沿用调用者，persist=False 不写 history。

新增四种本地组合测试：合法/非法候选 × persist 真/假。合计 18 passed：`.venv/Scripts/python -m pytest tests -q --basetemp runs/pytest_t13_archive -o asyncio_default_fixture_loop_scope=function`。

真实验证：设置 README 中的 NO_PROXY 与分词缓存后，运行 `.venv/Scripts/python scripts/check_candidate_archive.py data/samples/dev_sample_01.json runs/_t13_archive_smoke`。仅运行首个会话的 Consolidator，没有 Dream/probes。输出一个 parsed 记录、5 条候选，history_cursor=1，普通 history 不含候选标记/JSON。人工查看候选对应用户居住地、工作、饮食、过敏与简单工作日晚餐需求，均引用用户原文，闲聊 Quillbrook 未进入候选。证据为输出目录的 candidate_archive.jsonl、history.jsonl 与 ledger.jsonl。此结果仅覆盖 1 个会话，未测试真实模型解析失败或所有类别。

下一步：将候选批次接入 CurateMem 的索引、关系更新和 Markdown 刷新，增加有效期处理及一致性保护；当前 hook 仅为接入模块，尚未注册完整 CurateMem 系统。文首及下方待办描述是第一步的历史状态，整合器 hook 和本地解析失败回退现已有实现。

`harness/facts.py` 的 `parse_candidates` 解析 `<memory_candidates>` JSON 块，严格验证主体、属性、值、条件、来源轮次、原文证据与 ISO 有效期。来源只能是用户轮次，证据必须是原文子串，拒绝布尔型轮次、反向有效期、缺块、多块及未知字段。任意一条失败则抛出 ValueError，由未来调用者执行整块回退并计数，不偷偷吞掉错误。

解析器只验证结构及来源引用，**不验证值/条件是否由引文语义蕴含、日期是否能从原文推出**，这些仍需后续语义检查。没有读取测试金标准。

新增 6 项测试，与 T12 共 14 passed：`.venv/Scripts/python -m pytest tests -q --basetemp runs/pytest_t13_boundary -o asyncio_default_fixture_loop_scope=function`。

待完成：扩展整合器输出并把实际用户轮次传入解析器、解析失败回退与计数、候选块不污染普通 history、持久事实索引、来源与有效期维护、确定性到期刷新、索引与 Markdown 一致性及失败恢复、CurateMem 注册与端到端验证。

## 条件检索与语义审计修复（2026-11-11）
- r4 审计发现 cursor 5/6 各有一次语义拒绝后重建；最终索引 cursor=8。cursor 6 重建虽清理两个旧饮食事实，仍漏掉 meal planning need 的 vegetarian 条件，校验误接受。因此 8/8 不能作为完整语义验收。
- related_entries 现将条件纳入检索；关系提示要求跨属性检查所有检索到的过时约束并保留独立需求；语义校验要求审计未改动条目中的过时条件。新增跨属性条件检索与主体隔离测试，44 passed。新提示尚未模型回归。
- 姐姐 visiting this weekend 的索引有效期为 null，来源引文未包含日期；现有提取提示未传入时间上下文，不能可靠解析相对日期。下一步应提供真实来源时间上下文并验证日期蕴含，不能从 benchmark items/gold 推出有效期。
- 尚待：新修复模型回归、相对日期上下文与校验、nanobot cursor 核对、到期/恢复场景和开发集验证。T13 仍未完成。

## 来源时间上下文（2026-11-11）
- candidate_instruction 传入实际 source timestamp；parsed/fallback 审计均保存 source_messages，incoming_fact 来源保留该轮时间，语义校验收到同一来源时间。未读取 benchmark items/gold 计算日期。
- 相对日期采用来源时间；this weekend 明确约定为来源 ISO 周的周六/周日，valid_until 包含周日。歧义或缺时间不猜测。长期偏好与短期来访分开。
- 新增真实候选解析/转换/到期刷新组合测试：来访在周日仍活跃、周一移除、长期 vegan 偏好与来源保留。45 passed。
- 完整模型回归 runs/curate_mem/dev_sample_01/r5 正在运行，新提示与前轮条件检索修复均包含；结果尚待审计。

## replay 5 回归结果（2026-11-11）
- 45 项本地测试通过。时间上下文已接入真实来源，未使用金标准计算日期。
- r5 s01–s03 完成；s04 两次发布未通过，s05 再处理 cursor4 仍未通过，cursor 停在3。为避免对相同失败继续付费，已中止，保留全部产物，不报告准确率。
- 审计 feedback 包括 Dream canonical files 不一致/未完成，以及 complement has differing validity; use scope；未到语义校验，不可归因于 judge 拒绝。尚未验证 s05 来访到期和 s06 饮食修复。
- 下一步先诊断 canonical Dream 写入失败以及永久事实 valid_from 不同引发的 complement 冲突；新失败不应通过放宽一致性检查处理。需补充第二次失败原因持久化，当前 publish_with_repair 只在下一次 build 记录上一轮反馈。

## 发布失败与日期冲突诊断改进（2026-11-11）
- r5 后续日志确认一次语义拒绝：模型将课堂更正消息时间推断为 valid_from，另有花生规则范围扩大；此前“未到语义校验”的描述仅适用于更早尝试，不适用于整次运行。
- 候选提取及 replacement 提示明确：长期事实/更正不以消息时间自动设生效日；只有用户给出的日期或明确短期区间可设边界。关系提示明确有效期不同用 scope，保留 complement 的拒绝边界。
- 发布失败现在记录 completed、differing_files、expected/actual 完整文件；每次失败（包括第二次）记录反馈，Dream 响应也单独保存。不放宽精确文件一致性检查，不把尚未观察到的文件差异归因于换行。
- 新增发布漂移回滚测试，覆盖差异证据、跳过语义校验及 cursor/文件恢复。46 passed。新提示尚未模型回归；下一步用新 replay 验证 s04，并根据具体文件差异诊断发布失败，随后继续来访有效期和饮食条件回归。

## replay 6：候选缺失阻塞（2026-11-11）
- r6 s01 完成，s02 两次语义拒绝，cursor仍为1。新诊断确认 completed=true、differing_files=[]，文件发布一致；拒绝原因是候选遗漏周二晚餐需快速准备。随后中止，未完成结果，不报告准确率。
- 原有重建重复使用遗漏候选，无法补回来源事实。现反馈重建在有 source_messages 时增加一次带拒绝理由的候选重提取，仍验证真实用户引文/schema，失败保留cursor；recovered审计追加、不改history。额外调用计candidate_recover。
- 候选提示强调同轮独立条件/日程后果不得遗漏；恢复测试检查原始来源及反馈均传入。46 passed，新改动尚未模型回归。
- r6 中断同样暴露 ledger 仅正常退出写入的问题，既有中止运行成本不能宣称完整；逐调用持久化仍待修复。下一步先验证重提取与第二次重建端到端，再重新做多会话回归。

## 候选恢复真实检查与费用持久化（2026-11-11）
- 新增 scripts/check_candidate_recovery.py，读取 r6 cursor2 已保存真实 source_messages，带拒绝反馈调用 recover_candidates，不读取 items/gold。runs/recovery_check_01/recovered.json 显示4条合法候选，包括独立 Tuesday evening dinner requirement=needs something quick，引用原句 so that night needs something quick；长期事实日期均null。
- 此检查只证明带反馈的真实重提取能补回遗漏，不证明整次 publish_with_repair、多会话及到期链路已通过。完整回归仍待完成。
- runtime.install_ledger 可接输出路径，run_user 每次观察到模型响应即追加 ledger.jsonl，正常结束仍输出汇总。已观察调用在中断前保留；未返回的在途调用仍可能无法记账，不承诺断电持久性。无法追补旧中断运行丢失的账本。
- 新增成功/失败调用逐条落盘测试；47 passed。下一步跑新的短样例 replay 验证整次拒绝后恢复、cursor同步、来访到期与旧饮食条件清理。

## replay 7 完整回归（2026-11-11）
- 完整运行376.5秒，两个检查点8/8正确，各阶段failed_calls=0；索引cursor=8。s05两次发布失败（有效期冲突、雇主/职位字段语义拒绝），s06恢复cursor5并完成cursor6，最终维护追平。
- candidate_recover调用1次，逐调用ledger已持久化；所有重试/恢复调用包含于账本。证据runs/curate_mem/dev_sample_01/r7/。
- 最终无vegetarian旧约束，姐姐来访及相关临时餐食均记录2026-09-26至27并在最终活跃记忆移除；姐姐vegan偏好保留。会议出差valid_until=2026-10-09。
- 仍发现语义缺陷：最终data analyst职位丢失，校验曾错误拒绝data analyst at Harbour Robotics的组合表达，随后接受仅Harbour Robotics；属性标签是自由文本，不能为规范字段而删除支持的角色。已加强校验提示明确雇主变化不撤销职位、合法组合表达可保留，新提示未模型回归。
- 因职位丢失，本轮不能作为T13完整语义验收通过。另需检查未来事件valid_from导致事件前无法检索，以及真实恢复/开发集验证。47项本地测试通过。

## 雇主/职位配对模型检查（2026-11-11）
- 新增 scripts/check_employment_guard.py，使用r7真实cursor5候选来源、history和s04记忆，以及保存的失败publication作为基础构造仅职位保留/删除不同的配对检查，不读items/gold。
- runs/employment_guard_01/result.json：preserved_role=true，lost_role=false；新校验接受data analyst at Harbour Robotics组合表达，拒绝仅Harbour Robotics丢失旧角色。两次调用ledger完整保存。只证明本对照有效，不是多会话验收。
- 本地47项测试通过。仍待新完整回归、未来事件在发生前的检索策略、恢复/开发集验收。T13不标记完成。

## 持续完成T13（2026-11-12，进行中）
- 用户已授权持续工作直至T13完成，当前goal保持active；不能把已有测试通过等同完整验收。
- 新增initialize_existing逐行保留旧记忆，明确legacy_file来源与未验证主体；空/旧索引初始化cursor使用nanobot已有cursor。未来事实在开始前显示upcoming/not yet in effect，截止后删除；新增初始化与未来事件生命周期测试。
- 生活样例r8完整369.9秒，8/8正确、职位保留、饮食更新与来访过期正常。audit_curate_run.py来源逐条校验及index/Dream/archive三个cursor一致，79calls/0failed、2次候选恢复、2次拒绝尝试均计账。证据runs/curate_mem/dev_sample_01/r8/audit.json。
- 工作样例r1与开发集r100暴露不同条件的complement扁平拼接破坏默认/例外；已停止旧版本运行并保留逐调用ledger，不能报告其准确率。现对complement不同attribute/conditions/validity强制保守scope，记录applied_relation，不放宽语义检查。新增默认Python/统计图R作用域测试，50passed。
- validate_edit增加8192输出预算和原始响应/finish审计，便于区分截断与语义拒绝。此改动不在早启动r8/r1/r100进程中。
- 正在跑工作样例r2；随后/并行用dev_001/dev_002 r101验证新版本。旧版本r100已停止（批处理报告两个进程退出），不复用/覆盖旧目录。
- 待完成：新版本工作样例与开发集语义审计、组合恢复验收、初始化策略和已知限制写入METHOD/README/TASKS及最终验收报告。不得进入测试集或T14。

## 最新验收与运行状态（2026-11-12）
- 当前goal active，用户要求一直工作至T13完成。不能仅完成局部回归就结束。
- 52项测试通过。新增组合恢复测试：中断Dream journal→重启恢复→同步nanobot cursor→回答前到期刷新；新增经理关系归一测试，旧Daniel主体relationship与新user主体manager现统一owner=user，第三方个人偏好不改主体。
- 工作样例r2前3会话通过；cursor4旧Daniel Wong关系主体不同导致检索不到，连续拒绝，至s05后中止。已新增经理关系索引归一及提取提示，过滤已完成的一次性任务提示；新工作样例r3正在运行。
- dev_001/dev_002 r101仍运行（批处理session16720），截至最近均到s04，尚未生成最终结果。这两轮包含scope保守分开修复，但不含刚新增经理归一/过滤完成任务提示。需保留版本区别。
- 生活样例r8已通过来源/cursor自动审计，8/8，最终职位正确；源码audit脚本scripts/audit_curate_run.py可对完成运行检查并写audit.json。
- 后续：等待r3与r101，审计记忆语义、来源日期/路由与成本，必要时针对失败修复后复验；整理METHOD/README/TASKS及T13验收报告，再实际完成goal。不要将未结束进程或旧版本结果宣称通过。

## 全部用户证据修复与继续工作（2026-11-12）
- goal仍active，T13未完成。用户要求持续推进，无需再询问是否继续。
- r101 dev001 cursor5拒绝声称十分钟/three-beat无来源，但原始user turn2和turn6明确支持；原candidate quote截短导致judge依据不全。现validate传入source_messages中全部真实user轮次（旧日志无完整source时回退候选引文），保留timestamp与轮次，不传金标准。候选恢复max_tokens提升16384，因两次finish不完整。
- 这些最新修复未在正在跑的旧进程生效。当前工作样例r3进程session55414；dev_001/dev_002 r101批处理session16720（检查runs/_logs/curate_mem__dev_001__r101.log等）。r3包含经理归一/过滤完成任务，不含全部用户证据修复。r101不含经理归一/全部用户证据修复。
- 最新本地52passed。下一步首先检查这些进程进度和最新错误，不要覆盖运行目录；针对dev001 cursor5做配对/真实语义重验或新版本回归，最终必须完成工作样例及开发集语义、来源/日期、成本审计。不能只凭8/8标记完成。
- docs/T13_ACCEPTANCE.md已建验收矩阵，尚在进行中。METHOD/README/TASKS最终状态尚未更新。目标达成后才update_goal complete。

## 工作样例完整通过与剩余长会话（2026-11-12）
- dev_sample_02 r4完整261.6秒，7/7正确，6会话维护完成，cursor=6，57calls/0failed，1次候选恢复/1次拒绝均记账，自动来源审计errors=[]。经理Priya替换Daniel、默认Python/统计图R例外、休假到期正常。候选仍保留无关食物偏好与历史截止日期描述，不能宣称零噪声/最佳压缩。
- 路由审计发现TramTrack beta deadline仍在USER；已将deadline/beta/release加入MEMORY规则，新增断言。53passed。此路由及跨会话persisted failure新修复不在r4/r102现有进程中。
- dev001 r102进程session30444仍运行，包含完整user证据、经理归一和默认/例外语义规则；dev002 r101旧进程在批处理session16720仍运行，cursor8反复丢失deadline summary偏好，旧候选恢复输出不完整。
- 新增previous_failure从audit读取同cursor最后拒绝原因，后续会话不再清空反馈，publish_with_repair接受initial_feedback；测试覆盖不同cursor隔离及从已提交状态成功继续。新修复需模型回归。
- 当前完整通过证据：生活r8(8/8)、工作r4(7/7)，本地53项。T13仍需长会话开发集完成和语义审计、最终文档更新，goal保持active。

## 初始化完整性与独立语义审计（2026-11-12）
- 上一goal turn为progress：补齐旧记忆canonical字段解析（主体/属性/条件/有效期），旧雇主可检索更正，已有临时事实导入后仍按期过期；未结构化文本仍不猜归属。新增测试，当前56passed。
- 新增test_curate_pipeline实际调用CurateMem.after_session，替身provider/Dream验证完整user证据（不含assistant）传入guard、提交和两个cursor同步。先前测试失败是测试解析提示JSON位置错误，已修复，生产流程不受此测试错误影响。
- README和METHOD已补当前实现、使用/审计命令与限制。audit_curate_run.py增加按config/prices.json峰值配置计算的总成本估计（非实际扣款）：生活r8无缓存0.114467、含缓存0.090608；工作r4无缓存0.082573、含缓存0.067558。
- 新增scripts/audit_curate_semantics.py独立对照全部checkpoint原始对话，输入不含items/gold/probes，单独ledger不混入实验成本。工作r4审计runs/semantic_work_01/audit.json两个checkpoint均issues=[]。生活r8审计runs/semantic_life_01正在运行。
- dev001 r102(session30444)到s07completed、c1 5/5；dev002 r102(session78313)到s05completed。两个仍活跃，不要因观察超时重启。
- T13仍待两名长会话结束和语义/来源/日期审计，最终更新T13_ACCEPTANCE/TASKS/FINDINGS；goal保持active，不可仅凭样例完成。

## 生活语义审计问题与职位范围修复（2026-11-12）
- runs/semantic_life_01/audit.json对r8两个checkpoint均标记同一问题：旧公司职位不能直接绑定到新公司。虽然旧role必须保留，新雇主消息并未确认该公司岗位。此前配对模型检查接受该组合，独立审计提供了更严格的证据边界；不能将r8称为完整语义无问题。
- 新replacement/guard提示保留last-stated role及原公司历史范围，新公司岗位未确认，不丢旧职位，也不声称新公司同岗位。check_employment_guard配对脚本改用历史职位范围表示；先前employment_guard_01是旧语义，不能作为新规则验收。
- 当前56项本地通过，新生活完整r9进程session39639正在运行。dev001r102(session30444)仍到s09，dev002r102(session78313)到s06；这两进程不含刚修改的职位范围提示，需按实际是否涉及该规则记录版本影响。
- 下一步待r9后跑独立语义审计，同时继续两名开发集；不要以答题全对替代全语义验收。

## snake_case检索缺口（2026-11-12）
- dev002r102 cursor7搬家更新再次拒绝，已定位真正根因：words用\\w+，home_location是单token，无法匹配旧location；同理project_deadline未路由MEMORY。现CurateMem本地words先将下划线变空格，避免影响T12原逻辑，新增检索/路由测试。57passed。
- 此修复不在运行中的r102/r9进程生效。需要针对已有真实archive做恢复验收或最新版本回归，不能把旧失败当成修复已验证。
- 当前仍运行：dev001r102 session30444、dev002r102 session78313、生活r9 session39639。不要覆盖目录。生活旧r8独立审计指出角色绑定新公司不支持，r9包含last-stated历史角色提示，审计需重跑。

## API余额阻塞与最终离线检查（2026-11-12）
- 本goal turn为progress：完成跨属性逐target改写，保留不同target的attribute/id/独立内容及来源，再处理同属性主更新；新增跑步日/旅行packing条件测试，避免将多个独立事实压成一条而丢失需求。
- 新增scripts/check_saved_curate_recovery.py，在停止运行的隔离副本重放未处理archive，不重新ingest，不覆盖原始失败结果。runs/recover_dev002_01 before=7 after=7 archived=11，调用在rewrite/candidate_recover遇HTTP402，未通过恢复验收。
- 真实外部阻塞已确认：runs/semantic_life_02/response.json为finish=error，raw=Insufficient Balance，ledger.error_status=402。已通过async question通知用户需充值；不要显示或要求粘贴key。
- dev001r102(session30444)和dev002r102(session78313)均已正常结束（余额失败前尚有程序拒绝，余额失败后产生无效unparsed probes），不再有活跃进程。dev001 indexcursor9/archive19，dev002 indexcursor6/archive17。自动audit.json明确不符合验收，不能报告这两轮准确率作为方法质量。
- 生活r9完整487.8秒8/8，cursor7/archive7（s08没有新归档，不需强制等于8）；101calls/0failed，4recover/4rejected，来源审计errors=[]，最终旧职位明确last-stated at Northwind/new role not reconfirmed。独立语义审计runs/semantic_life_02被402拒绝，尚未通过。
- runtime现在记录provider_error.json并在run_user setup/维护/checkpoint/answer边界raise_if_unavailable停止402运行；新test_runtime覆盖。audit_curate_run拒绝含402结果。最新全套59passed，compileall通过。
- docs/T13_ACCEPTANCE.md更新为未完成/余额阻塞；TASKS仍不得标记完成。goal保持active（这是余额阻塞首次goal turn，不可提前blocked）。充值后需验证最新逐target重写、snake_case修复、生活独立审计、开发集完整回归与语义审计；避免无意义重复付费重跑，优先恢复隔离副本定位。

## 余额阻塞第二个goal turn（2026-11-12）
- 上一turn为progress。当前外部阻塞仍是DeepSeek402余额不足，尚无用户充值通知；没有再次发起付费请求。
- 本turn补齐内部调用边界：CurateMem候选恢复/改写/compact/Dream、共享request_plan及validate_edit在402后立即raise_if_unavailable，避免在维护内部进入语义重试。IndexedMemory的BaseException回滚仍生效。
- 新测试确认request_plan余额失败只调用一次、不做语义repair。60passed，compileall通过。真实模型剩余验收仍不能离线替代。
- 所有先前运行均终止；r102开发集audit明确不合格，生活r9语义审计和隔离恢复被402中断。待用户充值后再继续，goal尚active（第二个连续余额阻塞turn，未达到blocked三turn阈值）。

## 2026-11-12 外部阻塞确认

连续三个goal turn的同一阻塞为DeepSeek HTTP402 Insufficient Balance，尚无账户充值完成通知；所有模型进程已结束，离线60项测试和compileall通过。剩余必需项包括：跨属性重写/snake_case修复的真实恢复验证、生活r9独立语义审计、开发集完整回归及语义审计。需要账户资金状态改变才能继续，不将T13标记完成。

恢复时先确认账户可调用，再使用新的输出目录运行生活r9语义审计和隔离恢复检查；保留旧402证据和无效开发结果，禁止覆盖。当前无活跃模型任务。验收矩阵见docs/T13_ACCEPTANCE.md，代码与文档已在本地保存，未提交或推送。

## 2026-11-12 持续T13最新进度
用户再次明确一直工作至完成，已create_goal active。61项测试通过。新修复：candidate_instruction避免把单次draft edits泛化；validate_edit明确不强制保存已完成单次措辞请求；employment检索组不同属性不得flat complement（新增测试）。运行中的r103及旧恢复进程不含新修复。当前进程dev001r103=30727、dev002r103=98800、recover_dev001_04=60353、recover_dev002_03=17423。恢复前源分别recover_dev001_03及recover_dev002_02。dev001 r103 c1全对，c2因维护拒绝4/6。dev002r103卡cursor2（low-clutter gift flag遗漏与建议转事实相互拒绝），需读原source定位。recover001_04 cursor10出现summary condition串到running attribute，待修；recover002_03最新状态待收。生活semantic_life_03已通过。仍不得标记完成，继续修复/真实验证/最终审计。


## 2026-11-12 批次反馈与原文修复
本轮为progress：候选提示新增比较标准保留/询问不转事实；rewrite/relation明确批次feedback只作用于相关事实，禁止summary条件串入running；rewrite现在携带record原文source_messages以区分候选误提取与真实修正。61 tests与compileall通过。新恢复recover_dev001_05 session29458在运行（源recover_dev001_04），recover_dev002_03 session17423仍运行且cursor12雇主/岗位范围拒绝；dev001r103 session30727到s11拒绝，dev002r103 session98800到s06卡cursor2，不含最新修复。必须继续读真实结果修复，不能标完成。


## 2026-11-12 别名更正入库修复
本轮progress：发现refine/supersede无literal primary时仅改写旧target、原样添加incoming；现incoming也经rewrite并读真实source，避免职业/雇主候选误提取直接发布。新增test_alias_correction_checks_incoming_as_well_as_old_target验证旧岗位范围和独立新雇主，62passed。运行17423(recover002_03)、29458(recover001_05)、30727(dev001r103)、98800(dev002r103)均刚poll确认仍活跃；不包含本轮新改动，不得当新修复已通过。待收齐后用新目录最新恢复验证，禁止重启仍活跃源。验收顶端已移除失效的当前余额阻塞描述。


## 2026-11-12 恢复实际推进
本轮verified wait并取得新证据：recover_dev001_05 index cursor=10，已处理原阻塞running/packing后进入cursor11；cursor11新拒绝为dog/Bao条件助手建议混入（水源条件遗漏），仍在重试。recover_dev002_03 index cursor=12，语义校验明确通过Saltmarsh新雇主与Northwind历史职位范围，继续后续批次。四进程17423/29458/30727/98800均poll活跃，未重启未覆盖。后续先收终态，再按最新源码新目录恢复/完整回归；不将部分恢复当验收完成。


## 2026-11-12 条件依赖检索
本轮progress：recover_dev002_03终止exit1，before11/after13/archive17；cursor14未更新邮件跑步日条件及暂停钢琴课依赖。related_entries此前固定top5，现保留top5并额外包含同主体与query有非泛词重叠的conditions条目，避免依赖条件低排名而不可见；新增测试跨top5及主体隔离，63passed。最新真实恢复recover_dev002_04 session70152已运行，包含当前guard/原文/别名incoming/条件检索修复。recover_dev001_06 session12725及dev001r103=30727、dev002r103=98800仍待收齐。17423已结束不可再poll。不标记完成。


## 2026-11-12 饮食搬家通过与校验截断
本轮progress：recover_dev001_06 cursor12 guard已通过，明确旧鸡肉条件纠正、Hung Hom搬家及其他旧事实保留。revise_merge_validation.jsonl证实前次invalid response为finish=length/raw空，非结构解析误报；validate_edit max_tokens8192→16384，仍拒绝length/非法输出，63passed+compileall。最新四进程12725/70152/30727/98800经50秒poll均活跃，尚未终态。不得将旧r103运行当最新代码验收；等待恢复后进行干净最新完整回归及独立审计。


## 2026-11-12 改写上下文修复
本轮progress：逐target rewrite原来只给[old]，缺少同组独立字段（如岗位的旧雇主）；现在传完整targets但保留base身份，只apply当前old，避免跨属性丢失证据。测试新增packing改写获得schedule与packing全组断言，63passed+compileall。recover_dev001_08 session27010已启动但不含本轮完整targets改动；dev002r103 session98800仍运行。recover_dev002_05 session52859已terminal exit1，需读取最新reason再定位，不再poll52859。下一步最新代码隔离恢复dev002，并收dev001_08终态。


## 2026-11-12 scope指令遗漏修复
本轮progress：cursor14课程暂停计划明确要求限定旧Saturday安排，但scope实现只append incoming，丢弃旧target限定指令。现scope先逐target rewrite保留独立默认内容并按例外限定，再添加独立exception，仍走全局guard；complement转scope也使用此路径。新增scope integration test确保默认时间不丢、默认valid_until不被截断、独立pause保持截止日且原输入不改，64passed。最新恢复recover_dev002_06 session39802已启动（源recover002_05）。dev001恢复27010、旧dev002完整98800待poll。必须真实scope验收后最新完整回归/独立审计，不标完成。


## 2026-11-12 暂停语义
本轮progress：recover001_08 cursor15岗位历史范围通过，cursor16法语课pause遗漏而终止exit1；最新recover001_09 session24302已启动，含scope target限定接入及通用暂停规则。rewrite提示明确默认课表仅在active时适用、暂停期间排除依赖、暂停到期不删除永久默认。64passed+compileall。recover002_06 session39802及旧dev002r103 session98800经50秒poll仍活跃；27010已terminal。不能将部分模型通过等同验收完成。


## 2026-11-12 校验时钟缺口
本轮progress：recover002_06 cursor14已语义通过Friday跑步/status timing及钢琴pause期间inactive条件。recover001_09 cursor16拒绝missing French pause，但原候选明确valid_until2026-11-22，恢复render日期2026-12-04，pause按设计已过期所以不在Markdown；旧guard未接收now导致误拒。validate_edit现在DATA.now=sim_now日期，明确过期临时事实不要求活跃、暂停后默认恢复；集成测试断言now传递，64passed。24302/39802/98800上一poll均活跃，包含旧guard，不重启在途源。下一步收终态后新目录用含now最新版恢复并最终完整回归/所有cp审计。


## 2026-11-12 第二次余额阻塞（当前入口）
本轮progress：四进程24302/39802/84629/40944已确认terminal exit1，均HTTP402，当前无在途任务。最新r104未完成，dev001 index4、dev002 index7（s01-s07均completed，c1回答时402）；恢复001_09 index17/archive19、002_06 index16/archive17。成本/402汇总runs/t13_balance_stop_1112.json，配置uncached估算分别0.297053/0.420650/0.175675/0.150273，非账户实际扣费。64passed及compileall通过。已async通知用户充值，不要求key；这是新余额阻塞第一个goal turn，不能立即blocked。充值后先验证可调用，再用新输出目录从恢复001_09、002_06继续（最新版包含now，旧002_06最后拒绝过期no-running至Nov29，恢复日期Dec5属于旧guard缺now误拒），再最新完整回归/所有cp独立审计，r104旧目录不得覆盖。仍未完成T13，不进T14/测试集。


## 2026-11-12 离线语义复核确认问题
逐字核对dev002原user s06/s09/s11/s13/s14及c5全部记忆，确认真实scope缺陷：s09异议是Monday→Friday调整，后续rewrite将wants to object串到Saturday当前安排。已补rewrite与guard通用event-bound intention规则：旧事件投诉/同意不能重绑新事件，可保留显式历史范围或省略已完成单次请求。66passed，尚未模型验证，不宣称修复已过。其他审计错误例：旧vegetarian/PowerBI在c3不存在，January3跨年2027实际正确，不能接受模型原audit全部issues。dev001r105 session72665仍活跃，s05有printer摘要虚构纠正拒绝，不含后补guard原文优先规则。后续需要定点event scope真实验证与修复后完整审计，再更新最终验收；T13未完成。
