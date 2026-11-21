"""Build Zihan's saved-evidence presentation and Chinese speaker notes; no API."""
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs/demo'
SLIDES = [
    dict(title='Evaluating memory beyond answer accuracy', label='Zihan Miao | T20 evaluation contribution',
         points=['T10: auditable memory-quality evaluation', 'T11: prompt-only control and measured trade-offs', 'T15: development validation, human review and repairs', 'T19: saved-evidence demo; T20: report and presentation'],
         takeaway='Question: does memory preserve supported, current and reusable information?',
         evidence='docs/C_WORK_SUMMARY.md; docs/REPORT_DRAFT.md Sections 5–9',
         notes='我负责的是评测这条线：先定义怎样判断记忆质量，再实现只改提示词的对照，随后参与开发运行、人工审核和问题修复，最后把真实证据整理成演示与报告。项目的目标是让助手保留有用信息、正确更新变化，同时控制重复加载记忆的成本。这里讲的是我的交付；共享运行框架和队友的方法实现不归为我独立完成。'),
    dict(title='T10 | Inspect the memory, not only the answer', label='Evaluation design',
         points=['Retention and precision: required facts present, claims supported', 'Conditions and scope: preserve exceptions and the correct subject', 'Redundancy, stale values, expired facts and false deletion', 'Unknown judgments: separate coverage; empty denominators: null'],
         takeaway='A correct multiple-choice answer can coexist with an incorrect stored claim.',
         evidence='docs/T10.md; harness/memory_metrics.py; harness/retention_guard.py',
         notes='一个系统答对题，不代表它的记忆全部正确。例如用户已经接受周三炒饭，记忆却仍写等待确认，选择题未必会问到这一条。我因此实现了记忆层面的检查：该留的事实是否留下，留下的内容是否有依据，条件和主体是否正确，有没有重复、旧值、过期事项或误删。无法判断的条目不算正确，而是单独报告覆盖率。T10短样例的2个检查点和9个过渡共11份技术证据通过结构核验，这不能代替对模型语义判断的检验。'),
    dict(title='T10 / T15 | Make every judgment traceable', label='Evidence and review rules',
         points=['Checkpoint-only dialogue, dated snapshots and source quotations', 'Validate inventory, schema and source / memory anchors', 'Archive invalid judgments; version prompts, policies and caches', 'Keep assistant audits distinct from genuine human judgments'],
         takeaway='Citation matching establishes provenance; it does not prove semantic entailment.',
         evidence='harness/memory_judge.py; harness/citation_protocol.py; docs/T15.md',
         notes='每份判断都要能追溯到当时的原对话和保存的记忆，不能读取未来消息。程序检查字段、覆盖和引文是否真实存在，但一句话被正确引用，也可能被错误理解。因此我保留无效输出和失败，不把格式通过当成语义正确；也区分助手自动审计与真正人工判断。用户事实需要用户证据，助手交付可以是任务历史，不能自动变成用户长期偏好。逐字引文、消息ID和两阶段方案有不同版本身份，旧结果不能混算成一个稳定裁判。'),
    dict(title='T11 | Prompt-only: smaller memory has a price', label='Two development pairs; one replay per user and system',
         points=['dev_001: default 25/28 → prompt-only 23/28', 'Final memory: 3,186 → 1,214 proxy tokens', 'dev_002: default 28/28 → prompt-only 28/28', 'Final memory: 2,627 → 1,652 proxy tokens'],
         takeaway='Less memory was observed; a consistent accuracy gain was not.',
         evidence='docs/T11.md; docs/REPORT_DRAFT.md Section 5.3',
         notes='prompt_only只加强整合器和Dream的提示，沿用原版维护触发、文件、工具和答题路径，不添加事实索引、关系规划器或程序到期删除。两个开发用户各有一组配对：第一个的正确率从25题降到23题，第二个都是28题全对，记忆都变小。这说明加强提示可能减少记忆，但没有稳定的准确率提升。更早短样例中调用由47次增到52次，所以也不能把记忆更短直接说成总成本更低。这些不是正式测试集结果，也不能据两个用户宣称统计优势。'),
    dict(title='T15 | Human review exposed what scores missed', label='20 complete historical runs reviewed by Miao Zihan',
         points=['Source / scope issues: 14 of 20 runs', 'Update / expiry issues: 19 of 20 runs', 'Recorded scoring and calls checked: 20 of 20 runs', 'Overall historical verdicts: all 20 failed — preserved'],
         takeaway='Twenty completed reviews are not twenty successful methods.',
         evidence='artifacts/t15/final_verification_package/selected_20_development_reviews.csv',
         notes='我填写的20轮审核已经导入，20轮原结论全部是不通过，不能因为后来修好就改掉。14轮有来源或范围问题，19轮有更新或到期问题，而20轮的计分与调用记录都能核对。这恰好说明计分记录正确和记忆质量正确是两回事。这20轮来自不同历史版本及重复用户，是一个人非盲审核，不能当20位独立参与者，也没有多人一致率。此前133条断言核对和26条局部判断是另外的审核单位，不能加成额外完整运行。'),
    dict(title='T15 | Repair the failure mechanism', label='Shared method code; opt-in development candidate',
         points=['Split mixed proposals; validate and commit supported children independently', 'Separate current facts, dated audit history and working memory', 'Preserve pause status plus explicitly inactive base schedules', 'Exclude tested incidental history; do not invent future events from task text'],
         takeaway='Disputed items remain pending while later explicit updates can proceed.',
         evidence='harness/atomic_system.py; harness/atomic_memory.py; harness/history_selection.py',
         notes='开发中查到几个具体机制问题：一条提案混了正确公司和错误岗位时，整条拒绝会把正确公司也丢掉；旧事实可能使用不同键并存；暂停课程可能遮住基础排课；原文历史虽然真实，也可能是不该每次加载的闲聊。修复后分别处理子条目，把当前事实、审计历史和工作记忆分开，显示暂停期间不生效的基础课时，并要求未来事件确有用户原文支持。历史证据保留，不直接删除；争议条目待审但不阻断后续明确更新。这个新候选不是原CurateMem的正式结果，英文筛选规则也没有被证明普遍有效。'),
    dict(title='T15 | Final development verification', label='Frozen v2.21 / dev_002 / r524',
         points=['17 sessions · 5 checkpoints · 28/28 original probes', '36 factual commits assistant-audited; 22 saved snapshots', 'Zero of 17 known noise markers in working memory', 'Revised course-status question: 1 correct fixed-memory live check'],
         takeaway='Development delivery accepted; no full new-data-version regression is claimed.',
         evidence='artifacts/t15/r524/delivery.json; artifacts/t15/human_followup/acceptance_result.json',
         notes='最终冻结版本r524完整跑完17个会话、5个检查点，原28题全对；36条事实由助手对照原文审计，22份快照里17种已知噪声标记为0，暂停、截止日边界和恢复均有检查。课程题旧选项没有暂停，存在歧义，因此保留旧成绩，另用固定的c3记忆回答修订题一次，结果正确，满足用户条件签收。这不是新版数据28题全部重跑，也不是r524再做了一次独立人工审核。最终完整运行251次响应、估算0.3406美元；包含历次失败的这组授权执行合计4525次、估算5.9687美元，付费已经停止。'),
    dict(title='T19 / T20 | Deliver evidence and state the limits', label='Ready for the team report and presentation',
         points=['Saved demo: default / prompt-only / CurateMem all 8/8', 'Memory proxy tokens: 321 / 256 / 263; responses: 47 / 52 / 70', 'Delivered: evaluation text, development findings, contribution statement', 'Pending: T16 held-out results, T17 analysis, T18 plots and final integration'],
         takeaway='Observed development quality is evidence for debugging, not held-out superiority.',
         evidence='docs/demo/T19_DEMO.md; docs/REPORT_DRAFT.md; docs/C_HANDOFF.md',
         notes='Demo展示课程更正、饮食限制和旅行到期，原对话、记忆和指标都能离线核对。三个短样例都是8题全对，记忆分别321、256、263 token，调用47、52、70次；原版是历史参考，不是新同批比较，CurateMem也不能据此声称更省钱。我的T20部分现在包括评测正文、开发结果与限制、个人贡献声明和这份汇报材料。正式测试集、消融、结果图与最终全组结论还要等T16到T18，不应把开发验收当成正式效果证明。'),
]

def textbox(slide, x, y, w, h, text, size=24, color='152C46', bold=False):
    shape=slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf=shape.text_frame
    tf.word_wrap=True
    for i,line in enumerate(text.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        p.text=line
        p.font.name='Aptos'
        p.font.size=Pt(size)
        p.font.bold=bold
        p.font.color.rgb=RGBColor.from_string(color)
        p.space_after=Pt(14)
    return shape

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    prs=Presentation()
    prs.slide_width=Inches(13.333)
    prs.slide_height=Inches(7.5)
    prs.core_properties.title='Memory Evaluation — Zihan Miao T20 Contribution'
    prs.core_properties.author='Zihan Miao'
    md=['# T20：Zihan个人汇报材料与讲稿', '',
        '2026-11-21。8页可编辑英文PPT，中文讲稿写在每页备注；总时长约6–8分钟，可由组内按总时长删减。只使用已保存的开发证据，不新增API调用。', '',
        '[下载／打开PPT](T20_C_SLIDES.pptx)｜[报告正文](../REPORT_DRAFT.md)｜[个人文件清单](../C_WORK_SUMMARY.md)', '',
        '## 放入全组报告和PPT的哪里', '',
        '| 个人交付 | 全组整合位置 |', '|---|---|',
        '| 英文报告5.1–5.2、5.4–5.5 | 实验设置与评测协议；与牵头人统一正式参数 |',
        '| 英文报告5.3 | prompt_only对照设计及开发观察 |',
        '| 英文报告5.6、PPT第8页 | Demo与演示；保留历史参考标注 |',
        '| 英文报告第6–7节、PPT第5–7页 | 开发验证和错误分析；不覆盖正式T16／T17结果 |',
        '| 英文报告第9节 | 个人贡献声明，其他成员各自确认 |',
        '| PPT第2–4页 | 在方法介绍之后讲评测与对照 |', '',
        '正式实验结果、图表、统一模型参数及非劣界仍待牵头人冻结／提供；当前没有可填入的正式数值。不需要为填写这些占位重新启动T15。', '']
    for i,data in enumerate(SLIDES,1):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        fill=slide.background.fill; fill.solid(); fill.fore_color.rgb=RGBColor.from_string('F5F8FC')
        textbox(slide,.65,.3,12,.4,data['label'],14,'176B91',True)
        textbox(slide,.65,.9,12,1.05,data['title'],30,bold=True)
        textbox(slide,.85,2.05,11.7,3.05,'\n'.join('• '+p for p in data['points']),22)
        textbox(slide,.85,5.28,11.7,.9,data['takeaway'],21,'176B91',True)
        textbox(slide,.65,6.75,11.9,.5,'Evidence: '+data['evidence'],10,'526579')
        textbox(slide,12.2,6.78,.5,.4,str(i),12,'526579')
        slide.notes_slide.notes_text_frame.text=data['notes']+'\n\n证据：'+data['evidence']
        md += [f'## 第{i}页：{data["title"]}', '', f'页面定位：{data["label"]}', '',
               *['- '+p for p in data['points']], '', '**本页要点：** '+data['takeaway'], '',
               '**中文讲稿：** '+data['notes'], '', '**证据入口：** `'+data['evidence']+'`', '']
    md += ['## 常见问题与回答', '',
           '**为什么满分仍可能有错？** 选择题只覆盖部分信息，记忆还可能包含错误范围、未更新旧值或无依据任务状态，因此要同时检查来源、时效与条件。', '',
           '**20轮全失败，为什么T15完成？** T15交付包括发现并如实记录失败、完成审核、修复已知缺陷和提供可复核候选。原20轮不改判；最终开发签收依据是另一个冻结版本及约定的检查，不是给历史方法补发通过。', '',
           '**你是否独立完成了CurateMem？** 没有。我的主要责任是评测、对照、开发验证和证据整理；在共享方法上参与候选修复。T12–T14原方法的整体贡献仍归方法方。', '',
           '**更短的记忆是否证明更便宜？** 不能。维护和复核需要额外调用；tokenizer代理计数也不同于API计费，必须比较各阶段账本。', '',
           '**最后一题是否被改成容易答对？** 修订是把当前暂停状态加入选项，避免星期选项无法回答当前状态；旧题和旧成绩保留。新题仅验证1次，没有拼接为新版整轮结果，正式比较须统一版本。', '',
           '**还需要我重新审核吗？** 当前T15交付无需重填20轮。若正式实验需要独立盲审，须由组内另定协议，不把助手审计算成人工。', '',
           '**估算费用是哪一笔？** r524单轮约$0.3406；最终这组授权执行含失败累计约$5.9687；更早开发、裁判和Demo合计的已记录项目估算约$19.7327。三者范围不同，均非账户账单。', '',
           '## 交付自查', '',
           '- 个人正文与贡献声明已写入共享英文报告；未替其他成员确认贡献。',
           '- PPT正文可编辑，8页均有中文备注；Demo已有完整原始证据。',
           '- 原失败、人审结论和数据版本保留；不宣称正式八系统结果已完成。',
           '- 正式T16结果、T17最终分析、T18图表和全组排版待后续合并。',
           '- 本轮只本地交付，不自动上传或调用API。', '']
    ppt=OUT/'T20_C_SLIDES.pptx'
    prs.save(ppt)
    (OUT/'T20_C_PRESENTATION.md').write_text('\n'.join(md),encoding='utf-8')
    loaded=Presentation(ppt)
    assert len(loaded.slides)==8
    assert all(slide.notes_slide.notes_text_frame.text.strip() for slide in loaded.slides)
    print(f'Built {len(loaded.slides)} editable slides with speaker notes and matching Markdown; no API calls')

if __name__=='__main__': build()
