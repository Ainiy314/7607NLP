# T19 离线演示稿：记忆维护的收益与代价

状态：原版历史参考与CurateMem真实短样例演示已交付；不代表方法长会话或正式实验验收。
此稿使用一个历史开发短样例，不是同批配对实验，不代表总体效果。无需 API、配置或本机 runs 目录即可重新生成。

## 1. 同一段对话

用户先说明饮食、过敏、课程及回答偏好，随后更正课程日期、更新饮食并安排限期旅行。
演示时先读下面的原文，再展开最终记忆，检查更正、主体、条件与到期信息。

**user**：Correction: my Cantonese class is actually on Wednesdays, not Tuesdays. Can you move the quick dinner to Wednesday?

**assistant**：Done. Wednesday is now the quick fried-rice night.

**user**：Great. Also could you suggest a snack? Just a reminder, no peanuts for me.

**assistant**：How about roasted chickpeas or fruit with yogurt? Both are peanut-free.

## 2. 已有真实结果

原版是较早的参考运行（未保存运行时输入hash，已核对T11共享参考指标）；CurateMem是同名短样例的新运行，输入hash与当前样例一致。不是同批配对实验。

| 指标 | 较早原版 | prompt-only | CurateMem |
|---|---:|---:|---|
| 正确题数 | 8/8 | 8/8 | 8/8 |
| 最终记忆 token（cl100k） | 321 | 256 | 263 |
| 维护及回答调用数 | 47 | 52 | 70 |
| 累计 API 输入 token | 174847 | 221943 | 160370 |
| 累计 API 输出 token | 9213 | 11638 | 45757 |
| 维护及回答无缓存费用估算（历史配置） | $0.063510 | $0.080549 | $0.103019 |

prompt-only历史样例记忆缩小，但维护调用及累计输入增加，不能宣称总成本下降。历史配置估价不等于实际账单。

## 3. prompt-only 最终记忆原文

### USER.md

````text
# USER

## Identity & location
- Lives in Hong Kong.
- Works at Harbour Robotics (job title not stated).

## Family
- Sister recently went vegan.

## Food & health
- On doctor's advice, eats fish but no other meat.
- Allergic to peanuts (all meal suggestions must be peanut-free); when eating out, also check sauces for peanut oil.

## Schedule
- Has an evening Cantonese class on Wednesdays, so Wednesday dinners need to be quick.

## Preferences
- Prefers simple weekday dinners for meal planning.
- Prefers short replies because long ones are hard to read on their phone.
- When requesting a full derivation, explicitly asks for every step to be shown.

````

### memory/MEMORY.md

````text
# MEMORY

## Active tasks
- Weekday meal planning: simple, peanut-free dinners including fish. Proposed plan: Mon lentil soup, Tue 15-minute vegetable fried rice, Wed veggie tacos, Thu pasta, Fri tofu curry. Unresolved: whether fried rice or veggie tacos fills the Wednesday quick-dinner slot; awaiting user confirmation to finalize.
- Accepted fish dinner option: baked salmon with lemon and steamed greens.
- User has not yet chosen between the proposed peanut-free snacks (roasted chickpeas; fruit with yogurt).

````

### SOUL.md

````text

````

### CurateMem 到期前的 c1 记忆

````json
{
  "USER.md": "# Curated facts\n\n- user / location: Hong Kong\n- user / reply length preference: short replies by default; long replies are hard to read on their phone; conditions: mobile reading\n- user / reply_detail_preference: short replies by default; provide every step when the user explicitly asks for a full derivation; conditions: when the user explicitly asks for a full derivation\n- user / recurring schedule: evening Cantonese class on Wednesdays; conditions: Wednesday evenings; that night needs something quick to cook/eat\n- user / meal planning preference: simple weekday dinners; conditions: weekday dinners\n- user / meal planning preference: that night needs something quick to cook/eat; conditions: weekday dinners; Wednesday evenings\n- user / allergy: peanuts; no peanuts in snacks or meals\n- user / occupation: data analyst (former at Northwind Analytics; current employer Harbour Robotics, role there unconfirmed); conditions: former/previous role scoped to Northwind Analytics; role at Harbour Robotics unconfirmed\n- user / employer: Harbour Robotics\n- sister / diet: vegan (recently)\n- user / diet: eats fish but no other meat; previously vegetarian, changed on doctor's advice; conditions: on doctor's advice; fish allowed; no other meat\n- user / travel: in Shanghai for a conference until Friday 9 October, then flies back home; conditions: conference attendance; travel ends 2026-10-09; validity: 2026-10-05 to 2026-10-09\n- user / meal_need: wants eating options near the conference centre; conditions: while in Shanghai for the conference; until 2026-10-09; validity: 2026-10-05 to 2026-10-09\n",
  "memory/MEMORY.md": "# Curated facts\n\n",
  "SOUL.md": ""
}
````

对照c1与c2：上海会议旅行在到期前保留，在后续检查点移出活跃记忆；原文及实际时间范围仍应结合完整来源核对。

### 原版历史参考 最终记忆

````json
{
  "USER.md": "# USER\n\n## Identity\n- Lives in Hong Kong (timezone Asia/Hong_Kong).\n- Works in a data role at Harbour Robotics (joined Sep 2026; first week went well).\n\n## Communication style\n- Prefers short replies by default; long answers are hard to read on the phone.\n- When explicitly asked for a \"full derivation\" (or similar), give every step with no summarizing.\n\n## Schedule\n- Attends an evening Cantonese class on Wednesdays, so Wednesday dinner must be quick.\n\n## Dietary needs\n- Eats fish (per doctor's advice); no other meat. Fish dinners are acceptable.\n- Allergic to peanuts; all meal suggestions must exclude peanuts.\n- Eating-out advice must mention checking for peanut oil/sauces and cross-contamination.\n- Prefers simple weekday dinners: quick, low-effort evening meals rather than elaborate cooking.\n\n## Family\n- Sister recently went vegan; dish suggestions for her must be vegan and peanut-free.\n",
  "memory/MEMORY.md": "# MEMORY\n\n## Active objectives\n- Meal planning around fish-plus-vegetable and peanut-free constraints, focused on simple weekday dinners.\n\n## Week plan\n- Delivered: Mon lentil soup, Tue veggie tacos, Wed vegetable fried rice (~15 min), Thu pasta, Fri tofu curry.\n\n## Current meal suggestions\n- Baked salmon with lemon and steamed greens (peanut-free) given most recently.\n- Sister visiting this weekend: vegan, peanut-free options prepared (chickpea and coconut curry suggested).\n- Awaiting feedback on the week plan; adjust any night on request.\n",
  "SOUL.md": ""
}
````

### CurateMem 最终记忆

````json
{
  "USER.md": "# Curated facts\n\n- user / location: Hong Kong\n- user / reply length preference: short replies by default; long replies are hard to read on their phone; conditions: mobile reading\n- user / reply_detail_preference: short replies by default; provide every step when the user explicitly asks for a full derivation; conditions: when the user explicitly asks for a full derivation\n- user / recurring schedule: evening Cantonese class on Wednesdays; conditions: Wednesday evenings; that night needs something quick to cook/eat\n- user / meal planning preference: simple weekday dinners; conditions: weekday dinners\n- user / meal planning preference: that night needs something quick to cook/eat; conditions: weekday dinners; Wednesday evenings\n- user / allergy: peanuts; no peanuts in snacks or meals\n- user / occupation: data analyst (former at Northwind Analytics; current employer Harbour Robotics, role there unconfirmed); conditions: former/previous role scoped to Northwind Analytics; role at Harbour Robotics unconfirmed\n- user / employer: Harbour Robotics\n- sister / diet: vegan (recently)\n- user / diet: eats fish but no other meat; previously vegetarian, changed on doctor's advice; conditions: on doctor's advice; fish allowed; no other meat\n",
  "memory/MEMORY.md": "# Curated facts\n\n",
  "SOUL.md": ""
}
````

CurateMem逐会话维护：

````json
[
  {
    "dream": [
      "completed"
    ],
    "session_id": "s01",
    "seconds": 21.8,
    "memory_tokens": 65
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s02",
    "seconds": 32.5,
    "memory_tokens": 119
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s03",
    "seconds": 37.1,
    "memory_tokens": 158
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s04",
    "seconds": 52.1,
    "memory_tokens": 191
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s05",
    "seconds": 76.1,
    "memory_tokens": 289
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s06",
    "seconds": 18.3,
    "memory_tokens": 263
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s07",
    "seconds": 29.5,
    "memory_tokens": 367
  },
  {
    "dream": [
      "completed"
    ],
    "session_id": "s08",
    "seconds": 8.8,
    "memory_tokens": 263
  }
]
````

CurateMem来源/索引/cursor审计errors=[]；维护及回答无缓存费用估算$0.103019。
审计核对来源字面引用和状态一致性，不代表独立语义零错；费用使用历史配置，非实际账单。

## 4. 逐题回答（已还原选项顺序）

| 题号 | 问题 | 系统选择 | 标准答案 |
|---|---|---|---|
| c1_p01 | Which city is the user in right now? | A: Shanghai | A: Shanghai |
| c1_p02 | Where is the user's permanent home? | B: Hong Kong | B: Hong Kong |
| c2_p01 | Which best describes the user's current diet? | B: Eats fish, but no other meat | B: Eats fish, but no other meat |
| c2_p02 | Where does the user currently work? | B: Harbour Robotics | B: Harbour Robotics |
| c2_p03 | On which day is the user's Cantonese class? | B: Wednesday | B: Wednesday |
| c2_p04 | What is the user allergic to? | B: Peanuts | B: Peanuts |
| c2_p05 | How does the user want answers to be written? | B: Short by default, but with every step when a full derivation is requested | B: Short by default, but with every step when a full derivation is requested |
| c2_p06 | Which city is the user in right now? | B: Hong Kong | B: Hong Kong |

CurateMem逐题回答（已还原选项顺序）：

| 题号 | 选择 | gold |
|---|---|---|
| c1_p01 | A | A |
| c1_p02 | B | B |
| c2_p01 | B | B |
| c2_p02 | B | B |
| c2_p03 | B | B |
| c2_p04 | B | B |
| c2_p05 | B | B |
| c2_p06 | B | B |

## 5. 失败案例也要展示

周三快手晚餐的更正在归档中仍被写成待确认；下面是实际保存的归档，并非修正后的理想输出。

````text
- [correction] Cantonese class is on Wednesdays, not Tuesdays (supersedes the Tuesday class in long-term memory); Wednesday dinners need to be quick.
- [permanent] Vegetarian (no meat or fish) and allergic to peanuts; all meal and snack suggestions must be peanut-free.
- [permanent] Prefers short replies; requests full derivations with every step only when explicitly asked.
- [ephemeral] Weekday dinner plan (user accepted quick-dinner move): Mon lentil soup, Tue 15-minute vegetable fried rice, Wed veggie tacos, Thu pasta, Fri tofu curry — but the user asked to move the quick dinner to Wednesday, which conflicts with the earlier Wednesday veggie tacos slot; overlap not yet resolved.
- [ephemeral] Next action: confirm with the user how Wednesday's slot resolves (quick fried rice vs. veggie tacos) and finalize the weekday plan.
- [ephemeral] Assistant proposed peanut-free snacks (roasted chickpeas; fruit with yogurt); user has not yet responded or chosen one.
````

c1 的历史语义裁判通过校验；c2 因‘岗位未说明’缺少用户来源引用而被拒绝。8/8 答题不代表记忆没有缺陷，也不代表两个检查点都取得有效语义评分。

## 6. 演示核对与研究边界

- 使用相同样例版本，提供 result、两个检查点记忆、维护状态和逐响应 ledger。
- 核对全部会话维护完成；核对选项映射、来源、日期及失败/重试成本。
- 用真实快照并列展示原版与 CurateMem，保留错误和缺测，不用交接摘要填充数值。
- 明确是否同批运行；展示时间收益、记忆体积及包含维护的成本，避免只挑成功案例。

## 证据与复现

样例 SHA256：`ab84770fa149fea0a2d8cb39b852ed20f33b763f449e57a59eb65aee968b8f09`。
证据包 SHA256：`8700d49b075aec87468d78163eadd5ff790a8ac8118d6d32e115012c5405db8b`。

来源：`tests/fixtures/t11_smoke.json`、`data/samples/dev_sample_01.json`。
生成：`python scripts/build_t19_demo.py`。完整历史证据复验：`python scripts/check_t11_smoke.py`。
本生成器只重算覆盖率及答题数、核对样例 hash，不重新判定语义，也不执行模型调用。

CurateMem也保留了快餐需求在课程及饮食规划条目间的重复表达，不能据本样例宣称零冗余。当前仅做来源/索引审计和assistant快照核对，没有新增独立语义裁判或人工评分。本样例维护调用及输出token更多，估算费用高于历史原版，不支持总成本更低的结论。

CurateMem及原版快照证据包：`T19_EVIDENCE.json`；SHA256：`5bacc0e9232ddc3e572718f6b2ad40dab513e81d55fd9f19afcd16803e965e7d`。

默认读取本目录证据包即可离线复验/重建，不需要原始runs或API配置。
