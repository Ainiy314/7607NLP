# C评测交接：T15开发交付已签收

更新：2026-11-21。详细报告只看[T15](T15.md)。

项目后续工作、负责人及交付标准见[剩余工作清单](REMAINING_WORK.md)。

**T15开发评测验收完成，用户条件签收已满足；付费已停止。** T16正式八系统实验未启动，不能把开发签收写成正式实验完成。

- v2.21／r524：完整17会话、5检查点、原28题28/28，36条事实索引助手审计；17种已知噪声在工作记忆中为0，原文审计日志保留。
- 暂停状态与非当前有效的周六基础课同时显示，到期恢复通过。538测试通过、2预期失败；审计写入修改后15针对性检查通过。
- 人审20/20已导入，原20轮均不通过，不回改；旧133条断言保留。原标签、分歧与新候选修复分别记录。
- 新课程题版本由用户采用，c3固定记忆真实单题检查通过；不覆盖原数据，不重评分，不宣称新版完整回归。
- 本包累计4525响应／估算$5.9687079，低于$6／5000上限；所有失败费用计入。

签收依据：[验收结果](../artifacts/t15/human_followup/acceptance_result.json)。原人审：[填写表](../artifacts/t15/final_verification_package/selected_20_development_reviews.csv)。审核页已载入填写内容，不用重做20轮。当前候选仍是英文规则加模型的开发原型，未证明跨用户优势。

交接给牵头人：决定T16正式方法／消融覆盖、统一数据版本和新预算；不要自动重跑，不把本候选当原CurateMem正式结果。个人交付见[C工作总结](C_WORK_SUMMARY.md)，英文报告见[REPORT_DRAFT](REPORT_DRAFT.md)。

## 给接手组员的文件与复用说明

| 需要什么 | 从哪里读取 |
|---|---|
| 可直接写入报告的结果与限制 | [英文报告第6节](REPORT_DRAFT.md#6-results)、[T15合并报告](T15.md) |
| 最终可审计运行 | `artifacts/t15/r524/result.json`、`delivery.json`、`semantic_audit.json`、`working_memory_audit.json` |
| 运行时版本、冻结源代码与费用 | `artifacts/t15/human_followup/r524/`、`human_followup/cost_summary.json` |
| 用户签收与课程题验证 | `human_followup/acceptance_result.json`、`pause_probe/result.json`、`question_candidate/adoption.json` |
| 真实人工审核 | `final_verification_package/selected_20_development_reviews.csv`，原文件及导入凭据在`human_reviews/` |
| 个人实现及共享修改范围 | [整个项目的文件清单](C_WORK_SUMMARY.md#整个项目中你这部分涉及哪些文件) |

以上相对材料路径均位于`artifacts/t15/`。无需重填20轮审核，也不要修改旧分数。复用T10指标和T11基线时保留协议／模型／输入身份；复用r524只用于开发诊断和方法问题说明。若正式比较采用新课程题，所有系统统一新版本，不能把旧整轮28/28与单题结果拼成新版整轮成绩。后续不自动执行任何付费任务。

重复中间报告已从工作区移除，旧文字保留于Git历史；原始失败、账本、冻结材料和人工记录仍在。

## T20个人写作与汇报交付

Zihan的英文正文见[REPORT_DRAFT第5节](REPORT_DRAFT.md#5-experimental-setup-and-evaluation)（评测、基线、人审、费用、Demo），第6–7节（开发结果与限制）及第9节（贡献声明）。[8页可编辑PPT](archive/demo/T20_C_SLIDES.pptx)含中文逐页备注，[讲稿](archive/demo/T20_C_PRESENTATION.md)含组内合并位置、问答和未完成项。正式结果与图表尚未测得，后续由T16–T18提供后整合；不覆盖队友的方法贡献，不把开发结果写成正式测试结论。
