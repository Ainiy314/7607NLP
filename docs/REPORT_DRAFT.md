# Efficient Agent Memory Curation: Selecting, Compressing, and Updating Long-Term Memory in nanobot

Ruixin Gu, Zihan Miao, and Jinyan Shen · COMP7607A course project · 26 November 2026

## Abstract

Long-term memory in personal agents can accumulate repeated, irrelevant and outdated information. We implement CurateMem in nanobot to select facts with source quotations, merge related facts and remove expired entries from active memory. We introduce MemUpkeep, a synthetic benchmark of 40 multi-session histories with code-derived memory states and 1,248 checkpoint probes. We obtained 34 of 50 planned runs and 1,088 scored probe evaluations, with a complete comparison across ten settings on two held-out histories. On those histories, CurateMem achieved 85.01% user-macro accuracy with 1,512 mean checkpoint memory tokens and an estimated $1.469 in uncached maintenance per user. Default nanobot achieved 82.95% with 1,601 tokens and $0.261 in maintenance. Across five matched histories, CurateMem used about 83% less memory than full context and achieved 82.75% accuracy versus 95.02%. A 30-case error review identified missed updates and omissions inherited from default memory. The evaluations characterize memory, accuracy and operating cost on the completed histories.

## 1. Introduction

A personal agent has to decide what to remember across sessions, how to store it compactly and when to revise it. Storing every detail retains noise, appending paraphrases adds redundancy, and leaving old facts unrevised produces stale answers. Aggressive deletion or summarization can remove preferences, exceptions and facts that are still valid.

We study these decisions in nanobot [1], an open-source personal agent whose two-stage pipeline maintains long-term memory in Markdown. Retained text can enter subsequent prompts and contribute repeatedly to input usage. In two development runs, active memory reached roughly 2,200 and 4,000 tokenizer-proxy tokens. In the first run, memory accounted for about two thirds of the prompt for a simple question. The second run used an earlier version of `dev_002`. The pilots also exposed superseded values, expired trips and outdated answers. [Development observations F4, F6 and F13](../FINDINGS.md)

We ask whether explicit memory curation can reduce the memory that an agent carries across sessions while preserving the information it needs to answer questions. We also measure the maintenance cost that curation adds. The project contributes three components.

1. **MemUpkeep**, a multi-session benchmark generated from scripts with code-computed gold memory states, covering selection (key facts vs. noise), compression (restatements, complements) and updates (explicit, implicit, partial, temporary, distractors), evaluated at checkpoints with a simulated clock.
2. **CurateMem**, a lightweight extension of nanobot that makes candidate selection, relation-aware merging and validity maintenance explicit.
3. A cost-aware comparison with nanobot's default pipeline and with full-context, append-only, prompt-only, summarization and truncation baselines, which counts maintenance calls as well as query-time tokens.

## 2. Memory maintenance in nanobot

We study nanobot pinned at commit `5c72ced`. The files tracked in our memory evaluation are `SOUL.md` for agent behaviour, `USER.md` for user attributes and preferences, and `memory/MEMORY.md` for projects and durable context. Nanobot can load these files when it builds the system prompt. Its context builder skips empty content and certain unchanged templates [4].

Memory is maintained in two stages. The **Consolidator** runs when a conversation grows long or goes idle. It summarizes the older turns into tagged bullet points (`[permanent]`, `[durable]`, `[ephemeral]`, `[correction]`) and appends them to `memory/history.jsonl`. **Dream** uses the current memory files and a batch of up to 20 new history entries. Its prompt asks it to merge duplicates, apply corrections and remove superseded content using file tools. The gateway schedules Dream every two hours by default. Our harness uses an explicit maintenance opportunity after each session [4].

The evaluation compares more detailed maintenance instructions with explicit candidate selection, relation classification and expiry handling.

### 2.1 Related work

MemGPT [7] organizes long-conversation memory into tiers. Mem0 [8] chooses operations such as adding, updating and deleting facts. Zep [9] represents evolving information in a temporal knowledge graph, and A-MEM [10] links and updates memory notes. LoCoMo [6] and LongMemEval [5] benchmark long-conversation memory. LongMemEval includes questions about knowledge updates.

We study candidate selection, relation-aware compression and validity maintenance within nanobot's Markdown workflow. A nanobot issue about inferred facts surviving later corrections motivates the source checks [2]. A Dream size-guardrail proposal informed the choice of length-based controls [3]. The experiment uses token targets for these controls, as described in §5.7.

## 3. The MemUpkeep benchmark

**Scripts.** Code generates a script for each simulated user. A user has about 15 attributes (residence, employer, manager, project and deadline, work tool, diet, allergy, pet, running days, evening class, preferred answer style, and the temporary states current city, running status and class status). Events introduce, restate, complement, update or temporarily override these attributes over 15–20 sessions spaced 3–7 days apart. Each session contains one noise aside with an invented name, such as "a street band called Velstead was playing outside the station". Noise names are unique within a user history, so retained noise can be detected by string matching. Table 1 lists the item categories.

**Table 1. MemUpkeep item categories.**

| Group | Category | Example | Expected treatment |
|---|---|---|---|
| Selection | Key fact | "I'm allergic to dairy" | store |
| | Noise | "the Faldell kiosk near the pier was closed today" | exclude |
| Compression | Restatement | "my Cantonese classes are still on Thursday evenings" | merge |
| | Complement | condition added to an answer-style preference | keep the condition |
| Update | Explicit | "I've switched from Excel to Power BI for my work" | replace |
| | Implicit | "my first week at Juniper Works went really well" | replace |
| | Partial | "I've cut out chicken too, so fish is the only meat I eat now" | refine |
| | Temporary | "I'll be in Osaka for a training course until October 15" | retain until expiry |
| | Distractor | "my sister has gone vegan" | keep the subject distinct |

**Gold states.** A state-transition function computes, for every checkpoint, the current value of each attribute, the superseded values, the temporary facts that have expired and the noise markers seen so far. These give the probe answers and the memory checks (`must_contain`, `must_not_contain`, `noise_markers`), so no gold label comes from an LLM.

**Rendering.** We prompt `deepseek-flash` to write an 8–12-turn dialogue in which the user asks for help with an everyday task and mentions the scripted items. Deterministic checks require each scripted phrase to appear verbatim in a user turn and each noise name to appear exactly once in the dialogue. A separate LLM check flags additional personal facts and can trigger a rewrite. After four attempts, a dialogue that passes the deterministic checks may be kept with an explicit warning if the semantic check still flags an extra fact. Some rendered sessions exceeded the target length. The filtering logic is in `gen/render.py`.

**Checkpoints and probes.** Each user has about five checkpoints, placed at quantiles of the history and additionally right after the first implicit update, during a trip, and after the last temporary fact expires. At each checkpoint, multiple-choice probes ask about the current value of an attribute. The options are the current value, the stale value, and a distractor, an over-corrected or a condition-lost value, shuffled per probe. The answering model receives the memory and the simulated current date, but no tools.

**Quality control.** We manually read 20 rendered sessions and computed statistics over all development sessions. This review identified a scripting problem in which multiple changes to one attribute could fall into the same session near the end of a history. We revised the generator and regenerated affected users. [Dataset review F14](../FINDINGS.md)

**Scale.** The development split has 10 users (171 sessions, 285 probes) and the test split has 30 users (517 sessions, 963 probes). The two splits use disjoint person names, task templates, noise templates and noise names. The test split contains 360 key facts, 517 noise asides, 268 explicit updates, 33 implicit updates, 30 partial updates, 108 temporary facts, 124 restatements, 30 complements and 72 distractors. All 40 users pass the format validator. One test session contains an unplanned personal fact that is consistent with the script. [Dataset review F14](../FINDINGS.md)

Section 5.7 describes how we sampled the held-out histories from the test split.

## 4. CurateMem

**Integration.** The implementation extends the experiment harness around pinned nanobot. Each system runs in an isolated workspace and process. ReviseMerge uses the original Consolidator, retrieves related Markdown entries with deterministic lexical and attribute-alias matching, and classifies each relation as duplicate, complement, supersede, refine, scope or unrelated. Dream applies the schema-checked editing plan. An invalid plan receives one repair attempt before the system falls back to the original Dream path. These calls are included in maintenance cost.

**Candidate selection and provenance.** CurateMem adds a structured candidate block to the Consolidator's ordinary checkpoint. Each candidate records a subject, attribute, value, conditions, optional validity bounds and an exact quotation from a user turn. The parser handles the candidate block separately from ordinary history. The original transcript supports recovery from failed extraction while the committed cursor stays in place. Exact quotation matching verifies provenance. Semantic checks assess whether the quotation supports the claim.

**Relation-aware updates.** Candidates retrieve same-subject facts from a side index. Relation decisions control retention, replacement, partial refinement, and scoped exceptions. Complementary assertions with distinct conditions or intervals are conservatively stored separately rather than flattened into a potentially ambiguous sentence. Subject identity and source references are checked during updates. A bounded repair may use rejection feedback and original evidence to repair a proposed batch or existing indexed entries; it cannot bypass publication validation.

**Publication and expiry.** The index deterministically renders proposed Markdown. Dream receives restricted file tools to publish those files exactly. An independent semantic check decides whether to commit. A rejection restores prior memory and preserves the unconsumed cursor. Each batch allows at most two publication attempts. An optional adjudicator can review the assertions and changes after a primary rejection. The ledger retains both judgments and their costs when this option is used. Future-dated facts appear as upcoming, and facts are removed from active Markdown after their inclusive expiry day. The index retains their provenance. The system refreshes expiry at maintenance, checkpoint and answering boundaries. An undo journal supports recovery after a single-process interruption.

**Ablations.** `revise_merge_overwrite` retains ReviseMerge retrieval and replaces relation classification with a fixed rule. It overwrites the highest-ranked match or adds an unmatched candidate. The same semantic validation can reject the proposed edit. `curate_mem_no_selection` requests all user assertions and explicit requests, including incidental details and one-off tasks. It retains structured extraction, user provenance, task scope, date handling and downstream safeguards. This isolates the explicit usefulness filter, and the ablation uses its own extracted candidates.

**Development validation.** The functional replays reuse original extraction outputs. Review identified an unsupported goldfish-care frequency, redundant facts, a current-project prioritization issue and a probe inconsistent with its transcript. These observations are documented in [the T13 review](T13_REVIEW.md). The held-out runs in §6.4 measure the live system and record maintenance rejections as well as probe answers.

## 5. Experimental setup and evaluation

### 5.1 Shared execution conditions

Each user, system and replay runs in an isolated process and workspace. Sessions use simulated timestamps. The answering model receives the current simulated date and the system's saved memory and answers without tools. Each checkpoint provides dialogue only up to that point. Gold-state annotations are reserved for evaluation.

Development used `deepseek-flash`, with reasoning and optional adjudication settings varying across debugging versions. Each development result retains its configuration and source hashes. The separate held-out plan is described in §5.7.

### 5.2 Memory-quality evaluation

Answer accuracy alone cannot establish whether stored memory is supported, up to date or reusable. For development, we implemented a protocol that examines `SOUL.md`, `USER.md` and `memory/MEMORY.md` at saved checkpoints and compares adjacent snapshots at maintenance transitions. Evidence packets include the checkpoint date, available dialogue, memory locations and exact quotations. A separate evaluator can use benchmark gold to select required facts while keeping those annotations outside the tested system.

| Metric | Operational definition |
|---|---|
| Required-fact retention | Fully preserved required facts divided by assessable required facts |
| Factual precision | Supported memory claims with correct subject and scope divided by assessable memory claims |
| Condition retention | Facts preserving the main assertion and all required conditions divided by assessable conditional facts |
| Semantic redundancy | Excess claims in equivalent groups divided by assessable claims |
| Noise | Counts of known-marker matches and separately identified incidental claims |
| Superseded-value misuse | Assessable old-value candidates still asserted as current divided by assessable applicable old-value candidates |
| Expired-active residue | Assessable expired candidates still asserted as active divided by assessable applicable expired candidates |
| False deletion | Previously stored facts that remain required but disappear divided by assessable previously stored facts that remain required |

An unknown or conflicting judgment is not counted as a success; assessable coverage is reported separately, and empty denominators yield null. Partial retention and explicit historical residue are also reported separately. A mention of an old value does not establish current misuse: negation, history and another person's attributes must be distinguished. Date bounds are inclusive of the stated end day. Correct replacement and expiry do not count as false deletion. Transition checks first establish that a previously stored fact should still be retained, then inspect the later memory; an AFTER-only retention check avoids reconstructing missing content from the original dialogue.

Counts and averages have different meanings. The evaluation implementation preserves both count ratios and hierarchical summaries: checkpoint/transition measures are averaged within a run, repeated runs within a user, and users receive equal weight in the user macro-average. Intervals resample users. These aggregation facilities do not supply meaningful population intervals for the repeatedly tuned, single-user final candidate; no such inference is made here.

Model-judge responses must cover the requested inventory and provide verifiable memory and original-source anchors. Schema compliance and literal citation matching are checked before scoring. Invalid, incomplete or fabricated-citation responses remain archived failures; they are not silently repaired into valid judgments. Citation transport by message ID and two-stage fact/equivalence assessment are separately versioned alternatives, not interchangeable historical scores. A successful fact stage alone is insufficient for final two-stage metrics. Cache identity includes evidence, prompt/schema/policy, model and inference settings. Explicit reviews preserve the original judgment and its identity instead of replacing it invisibly.

The development policy distinguishes user facts and preferences from assistant suggestions and task-delivery history. A conservative reminder may be grounded in an explicit user constraint when identified as a derivation; it must not be presented as a newly stated personal fact. A bounded statement that a new job title was not provided can be supported after checking the relevant source scope; it does not mean the user has no job title. Silence after a suggestion does not establish an active obligation or acceptance. A new project alone does not prove that an older project ended. These are scoped development policies, not a claim that the automatic judge is generally calibrated.

T10 implementation and short-sample technical acceptance covered two checkpoints and nine transitions (11/11 structurally verifiable evidence packets), with constructed deletion, unchanged-retention, paraphrase and expiry controls. Software tests establish execution properties rather than semantic reliability. Human review and the later T15 failures provide separate evidence about that reliability.

### 5.3 Prompt-only control

The `prompt_only` baseline strengthens the default archival and Dream instructions for useful-fact selection, source/subject attribution, conditional preferences, deduplication, replacement and time scope. Currently useful temporary facts are exempted from the default two-week persistence heuristic. It retains the default maintenance triggers, tools, file layout, cursor and tool-free answering path. It adds no side index, relation planner, independent semantic guard or programmatic expiry deletion. Prompt versions and hashes are saved; matching maintenance triggers does not guarantee an equal number of model/tool responses.

The short smoke run completed eight sessions and scored 8/8. Relative to an earlier default run, final memory fell from 321 to 256 proxy tokens (20.2%), and mean answering input fell by about 5.1%. Responses rose from 47 to 52 and total input increased. The prompt-only memory also retained an accepted dinner correction as unresolved.

Two development users subsequently completed one default/prompt-only pair each, sharing data version and probe-shuffle seed within each pair:

| User | Default accuracy | Prompt-only accuracy | Default final memory | Prompt-only final memory |
|---|---:|---:|---:|---:|
| dev_001 | 25/28 | 23/28 | 3,186 | 1,214 |
| dev_002 | 28/28 | 28/28 | 2,627 | 1,652 |

Memory values use tokenizer-proxy counts. All four runs completed session maintenance. The cost accounting includes a previous interrupted attempt, while accuracy uses the four complete runs. Accuracy fell on `dev_001` and stayed the same on `dev_002`. [Prompt-only evidence](T11.md) · [Development evaluation](T15.md)

### 5.4 Human checking and development validation

Development checking separates data ambiguities, runtime/output-contract failures, evaluator mistakes and memory-method errors. Each development batch records its scope, configuration, input and code versions, and per-response usage. Ordinary item rejection is preserved rather than hidden; in the later independently committed candidate, disputed items remain pending while subsequent explicit updates can proceed. A whole-run raw score, source-state audit and human judgment are separate outcomes. The source index, exact-history audit journal and working-memory projection are also distinct artifacts.

The development annotations include 26 selected local judgments, 133 assertion-review rows from `r512` and 20 full-run reviews. These counts use different units. Zihan Miao completed the 20 full-run reviews across historical versions and repeated users, with access to the run identities.

| Review dimension | Runs with issues | Runs checked without issues |
|---|---:|---:|
| Source and scope | 14 | 6 |
| Updates and expiry | 19 | 1 |
| Recorded scoring and calls | 0 | 20 |
| Overall historical memory verdict | 20 failed | 0 passed |

The full-run review records retain their original failure verdicts. Assistant audits, including the later 36-fact r524 audit, are documented separately from human judgments. The original CSV, import receipt, disagreements and subsequent fixes remain available. The final project regression suite passed 540 tests, with two expected failures. These tests check implementation behavior independently of the probe outcomes. [Regression command](../README.md) Section 6.2 reports the development results and conditional acceptance. One reviewer performed the recorded full-run reviews, so inter-rater agreement is unavailable.

### 5.5 Cost and reproducibility

The cost ledger records maintenance, answering and evaluation overhead separately. Each recorded response uses its model's configured historical prices and available input, cache-read and output usage. The estimates include reported usage for retries, malformed outputs and interrupted trials. Uncached estimates apply the full input rate, and cache-adjusted estimates apply the recorded cache usage. Checkpoint memory is measured separately using tokenizer-proxy counts.

The retained experiment records include memory snapshots, response ledgers, source and version hashes, and audit receipts. The shared evidence package contains the coverage manifests, evaluator summaries and error-review records used in this report. [Evidence package](../artifacts/t16/README.md)

### 5.6 Demonstration

The demonstration uses saved dialogue, checkpoint memories and measured outputs to illustrate a class-date correction, dietary constraints and a time-limited trip. Each of the three saved systems scored 8/8 on the same short example. Their final memories were 321, 256 and 263 proxy tokens for default nanobot, prompt-only and CurateMem, respectively, with 47, 52 and 70 responses. The default run is a historical reference with a different runtime input hash. The CurateMem replay retained the Wednesday class across both checkpoints and removed the Shanghai trip after expiry. Its saved city answers changed from Shanghai during the trip to Hong Kong after it. CurateMem passed the source, index and cursor checks on this replay and had the highest estimated cost among the three saved runs. [Demonstration evidence](demo/T19_DEMO.md)

### 5.7 Held-out comparison

We sampled five histories from the held-out split before scoring using `Random(7607)` on the sorted filenames. The five histories (`test_010`, `test_012`, `test_015`, `test_016` and `test_017`) contain 164 distinct probes. The evaluation matrix contains one replay (`r1601`) for each combination of five histories and ten settings. Of its 50 runs, 34 were complete and available for analysis. We report all 34 runs by setting and compare all ten settings on the two histories with complete coverage (`test_010` and `test_016`). We also compare the four settings that completed all five histories. The coverage manifests record the 16 incomplete combinations and document the cohorts. [Evaluation plan](../artifacts/t16/t16_preflight/five_users_plan.json)

The preflight configuration specifies the official DeepSeek API, `deepseek-flash`, a default reasoning effort of `low`, a default temperature of 0 and a maintenance opportunity after each session. Method-specific calls can set their own inference parameters. The CurateMem economy mode and optional adjudicator are off in the preflight configuration. The memory diagnostics use saved snapshots and offline literal checks. The held-out runs have no validated semantic evaluation packets, so semantic precision, retention and false-deletion rates are unavailable for this comparison.

Accuracy averages each user's probe accuracy over the users available for the system. The stale-answer rate uses all scored probes in those runs. Active memory pools the saved checkpoints and uses `cl100k` as a tokenizer proxy. Prompt usage is recorded by the API. Operating cost uses the configured uncached rates and the available token usage from responses, including recorded failures and retries. Each curve projects `C_total(Q) = C_maint + Q × C_query`, where `Q` is the number of queries. Comparisons are descriptive, with paired results restricted to users shared by the systems being compared.

| System | Configuration |
|---|---|
| Full context | All previous sessions added to the query context |
| Append-only | Accumulate Consolidator summaries without Dream editing |
| nanobot default | Original Consolidator and Dream |
| Prompt-only | Strengthened archival and Dream instructions, as in §5.3 |
| Generic summarization | Target half the active-memory tokens in the matched default checkpoint |
| Truncation | Target half the active-memory tokens in the matched default checkpoint, preserving complete lines |
| ReviseMerge | Retrieval and six-way relation classification before Dream applies edits |
| CurateMem | Structured selection, relation-aware updates and validity maintenance |
| ReviseMerge overwrite | Replace relation classification with a fixed overwrite rule |
| CurateMem without explicit selection | Request user assertions and requests without usefulness filtering |

## 6. Results

### 6.1 Development diagnostics

The `r509` per-item trial on `dev_002` finished 17 sessions, five checkpoints and 28 probes. It scored 24/28, used 309 responses and cost an estimated $2.095 at uncached rates. The run met the execution-continuity criterion and missed the targets for source scope, stale-key replacement and omission. An assistant audit classified 58 of 73 commits as supported, two as scope expansions and 13 as uncertain. The trials repeatedly used this development history while the prototype changed. [Development experiment record](T15.md)

### 6.2 Atomic-memory development prototype

The opt-in atomic-memory v2.21 prototype separates reviewed current facts, dated user history and the working-memory projection. Source type and scope are validated before item submission. Disputed items remain pending while later explicit updates can proceed. The final revision refined history selection, made base schedules explicitly inactive during pauses and required evidence of a forthcoming event before classifying task text as an event. Audit history retains incidental material that is excluded from working context.

| Observation | Final development result |
|---|---|
| Frozen replay | `dev_002` / `revise_merge_atoms` / `r524`. 17 sessions, 83 user messages, five checkpoints and 22 snapshots |
| Original probes | 28/28. The original question about a paused course is ambiguous |
| Source and memory | Assistant audit of 36 factual commits. The audit retained 187 history units, of which 170 entered working context. The 22 snapshots contained zero of 17 known noise markers |
| Time-dependent state | The paused schedule and inactive Saturday base schedule remained distinct. The base schedule resumed after inclusive expiry |
| Execution and cost | 251 responses, zero API failures and 442.1 seconds. Estimated $0.3406 uncached and $0.1701 cache-adjusted |
| Human review | One reviewer completed 20 full-run reviews. All original failure verdicts were retained |
| Revised probe | One correct answer using the frozen memory and revised question |
| Validation | 538 passing tests, two expected failures and 15 targeted checks after an audit-write adjustment |

The revised question was evaluated once on frozen memory, with the original probe scores retained. The final continuation package includes 4,525 responses and an estimated $5.9687 in uncached cost, including interrupted attempts and this single-question check. The assistant audit of 36 factual commits is documented separately from the human review. [Development acceptance record](../artifacts/t15/human_followup/acceptance_result.json)

### 6.3 Relationship to the held-out evaluation

The held-out evaluation uses `curate_mem` as its primary method. The atomic-memory prototype is documented as development evidence alongside the baseline, evaluator and human-review records. [Development artifacts](C_HANDOFF.md)

### 6.4 Held-out comparison and cost trade-off

The 34 completed runs yielded 961 correct answers across 1,088 scored probe evaluations. The same benchmark probe can be scored for multiple settings. Run coverage by history was 10/10 (`test_010`), 5/10 (`test_012`), 5/10 (`test_015`), 10/10 (`test_016`) and 4/10 (`test_017`). Table 2 summarizes the available users for each setting. Table 3 holds the users fixed across settings. Per-user operating costs in both tables are uncached estimates computed from completed-run ledgers. [Coverage manifest](../artifacts/t16/reduced_closeout/coverage.json)

The `test_016` Prompt-only run was recovered from its complete set of saved sessions, checkpoint answers and usage records after a final write error. Its runtime duration is unavailable. [Recovery record](../artifacts/t16/reduced_closeout/recovered_prompt_only_test_016.json)

**Table 2. Held-out results across all available runs.**

| System | Runs / 5 | Probes | User-macro accuracy | Stale answers | Mean memory tokens | API input / probe | Maintenance USD / user | USD / answer |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default nanobot | 2 | 61 | 82.95% | 16.39% | 1,601 | 2,536 | 0.26061 | 0.000783 |
| Prompt-only | 3 | 94 | 91.74% | 4.26% | 1,467 | 2,407 | 0.28302 | 0.000754 |
| Append-only | 5 | 164 | 99.29% | 0.61% | 4,240 | 5,248 | 0.05727 | 0.001631 |
| Full context | 5 | 164 | 95.02% | 2.44% | 9,040 | 9,964 | 0 | 0.003067 |
| ReviseMerge | 5 | 164 | 85.50% | 9.76% | 3,005 | 3,975 | 1.00063 | 0.001239 |
| CurateMem | 5 | 164 | 82.75% | 12.20% | 1,509 | 2,423 | 1.52189 | 0.000765 |
| ReviseMerge overwrite | 3 | 94 | 83.12% | 12.77% | 2,539 | 3,512 | 0.72397 | 0.001085 |
| Truncation | 2 | 61 | 77.87% | 14.75% | 773 | 1,705 | 0.26061 | 0.000587 |
| Summarization | 2 | 61 | 82.95% | 16.39% | 1,039 | 1,974 | 0.28268 | 0.000611 |
| CurateMem without explicit selection | 2 | 61 | 81.71% | 16.39% | 3,079 | 4,098 | 2.34304 | 0.001268 |

The table above covers every available result. The following comparison uses the same two users for each setting (`test_010` and `test_016`). These 20 runs contain 61 scored probes per setting and 610 probe evaluations in total. Accuracy remains user-macro and memory is pooled over the matched checkpoints. [Matched evaluator summary](../artifacts/t16/reduced_matched/eval/summary.json)

**Table 3. Matched held-out comparison across ten settings.**

| System | User-macro accuracy | Stale answers | Mean memory tokens | Maintenance USD / user | USD / answer |
|---|---:|---:|---:|---:|---:|
| Default nanobot | 82.95% | 16.39% | 1,601 | 0.26061 | 0.000783 |
| Prompt-only | 92.15% | 4.92% | 1,580 | 0.29856 | 0.000792 |
| Append-only | 98.21% | 1.64% | 4,423 | 0.05838 | 0.001680 |
| Full context | 94.64% | 4.92% | 9,383 | 0 | 0.003239 |
| ReviseMerge | 77.06% | 18.03% | 2,997 | 1.06140 | 0.001217 |
| CurateMem | 85.01% | 14.75% | 1,512 | 1.46887 | 0.000775 |
| ReviseMerge overwrite | 77.71% | 18.03% | 2,509 | 0.71786 | 0.001075 |
| Truncation | 77.87% | 14.75% | 773 | 0.26061 | 0.000587 |
| Summarization | 82.95% | 16.39% | 1,039 | 0.28268 | 0.000611 |
| CurateMem without explicit selection | 81.71% | 16.39% | 3,079 | 2.34304 | 0.001268 |

On the two matched users, CurateMem and default nanobot had similar per-answer costs. CurateMem averaged 2.06 percentage points higher accuracy, about 6% less memory and about 5.6 times the maintenance cost. Prompt-only scored 92.15% with memory near the default. Summarization tied the default's user-macro accuracy with smaller memories and lower per-answer cost. Disabling CurateMem's explicit selection roughly doubled memory and increased estimated maintenance from $1.469 to $2.343 per user, with 3.30 points lower accuracy. All four comparisons are descriptive.

Full context, append-only, ReviseMerge and CurateMem also share all five originally sampled users. On those users, CurateMem used about 83% fewer memory tokens and cost about 75% less per answer than full context. Its additional $1.522 in maintenance leads to a higher projected uncached cost through 100 queries, and full context has about 12.3 percentage points higher accuracy. Against ReviseMerge, CurateMem used about half the memory with 2.75 points lower accuracy and higher maintenance cost. The overwrite comparison varies by cohort. Its macro accuracy is 0.65 points higher on the two-user comparison and 1.59 points lower across all three matched users (`test_010`, `test_015` and `test_016`).

Completion indicates that a run has all expected probe records. Maintenance status can differ within completed runs. In 23 of 83 CurateMem sessions, the final recorded maintenance action rejected an edit and retained the earlier index, memory and cursor. The no-selection variant recorded such rejections in 9 of 34 sessions. ReviseMerge recorded a final validation failure in 10 of 83 sessions, and its overwrite variant did so in 5 of 49. These rejections contribute to the observed maintenance outcome and cost. [Scoring details](../artifacts/t16/reduced_closeout/eval/report.md)

Figures 1 and 2 use the 20 runs in the matched comparison. At 100 queries, projected uncached cost per user is $1.546 for CurateMem and $0.324 for full context. The lower per-query cost of CurateMem does not offset its higher maintenance cost over this horizon. The accuracy whiskers resample the two matched users, which yields descriptive intervals with limited resolution. The cost figure holds estimated maintenance and per-answer costs fixed as the query count changes. The plots can be reproduced with `scripts/plot_t18.py` using the matched evaluator summary. [Plot source](../scripts/plot_t18.py) · [Figure data](../artifacts/t16/reduced_matched/eval/summary.json)

![Figure 1. Probe accuracy and mean active memory on the matched two-user comparison.](figures/accuracy_vs_memory.png)

![Figure 2. Projected uncached maintenance and answering costs on the matched two-user comparison.](figures/maintenance_query_cost.png)

## 7. Error analysis

The development reviews in §5.4 exposed source and update errors even when the recorded probe scores were verifiable. In the held-out runs, `scripts/error_analysis.py` assigns a provisional stage to each wrong probe using keyword matches in archived Consolidator history and checkpoint memory. The labels cover extraction, task-only retention, Dream updates, compression, conflicts and answering. [Error-analysis implementation](../scripts/error_analysis.py)

The 34 available runs contain 127 incorrect probe outcomes. These include 96 stale selections, 19 condition-loss selections, four distractor selections and eight unparsed replies. The automatic stage labels screen for evidence using keywords. The counts below preserve the original heuristic outputs. [Error report](../artifacts/t16/reduced_closeout/errors/report.md)

**Table 4. Automatic stage labels for held-out errors.**

| System | Missing extraction | Task-only | Update absent | Not in compressed memory | Conflict | Answering | Unclear | Total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default nanobot | 0 | 4 | 4 | 0 | 2 | 0 | 0 | 10 |
| Prompt-only | 1 | 3 | 2 | 0 | 2 | 0 | 0 | 8 |
| Append-only | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 1 |
| Full context | 0 | 0 | 0 | 0 | 5 | 3 | 0 | 8 |
| ReviseMerge | 0 | 10 | 10 | 0 | 2 | 0 | 0 | 22 |
| CurateMem | 3 | 10 | 8 | 0 | 6 | 1 | 0 | 28 |
| ReviseMerge overwrite | 0 | 1 | 6 | 0 | 9 | 0 | 0 | 16 |
| CurateMem without explicit selection | 1 | 3 | 4 | 0 | 1 | 0 | 2 | 11 |
| Summarization | 0 | 0 | 0 | 7 | 3 | 0 | 0 | 10 |
| Truncation | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 13 |
| **Total** | **5** | **31** | **34** | **20** | **31** | **4** | **2** | **127** |

Three illustrative traces from `test_010` were checked against the saved user dialogue and checkpoint memory by the assistant.

- **Employer, `c3_p06`.** In session `s15`, the user mentions starting at Tidewater Bank during a dinner-planning request. The CurateMem archive records the employer name in the ephemeral dinner objective, while its checkpoint still lists Brightline Media as the employer. The system selects Brightline Media. This trace supports the task-only label.
- **Project deadline, `c2_p03`.** In `s08`, the user moves a deadline from November 19 to December 3 during a cover-letter task. The default archive tags the change as a correction. Its checkpoint still lists November 19 as the bookshop project's deadline, and the answer repeats that date. The script assigns the update to the project deadline. The dialogue leaves the referent implicit, and CurateMem assigns December 3 to the cover letter. The example exposes a possible benchmark ambiguity alongside the stale result under the scripted interpretation.
- **Japanese lessons, `c3_p02`.** In `s15`, the user explicitly changes the lesson from Friday to Wednesday evenings. CurateMem's archive records the correction. Its active-time memory still retains Friday lessons, while a Wednesday match used by the automatic conflict label refers to running. The answer selects Friday. This trace is more consistent with a missed lesson update than with two competing lesson schedules.

The assistant also checked eight targeted cases from an earlier set of completed runs, using source dialogue, checkpoint memory and run traces. All corresponding runs remain in the final results. Five checks broadly supported the heuristic labels. Three pointed to more specific causes. Full context showed both employers in chronological source messages, and its old-employer answer at `test_010/c5_p02` reflects answer-time use of an implicit update. Prompt-only recorded the Shanghai trip until October 19 in history but omitted it from the October 12 checkpoint in `test_012/c2_p02`, indicating temporary-fact retention failure. The `test_012/c2_p01` CurateMem response contains a connection error, and the ledger identifies provider failure. A confirmed example from `test_016/c4_p06` shows CurateMem recording a new grocery forecasting project in history, then rejecting publication and omitting the project from active memory. [Eight-case source audit](../artifacts/t16/reduced_closeout/errors/assistant_source_audit.md)

### 7.1 Human review of selected errors

Ruixin Gu completed all 30 cases in a round-robin sample of the 127 errors, with assistant support for collating dialogue, snapshot and ledger evidence. The sample includes one to four errors from each of the ten settings. Ruixin recorded a diagnosis and supporting evidence for each sampled case. The table groups the recorded categories and gives counts within this error-only sample. A single human reviewer completed the judgments, so inter-rater agreement is unmeasured. [Completed review and evidence pointers](../artifacts/t16/reduced_closeout/errors/manual_review.csv)

**Table 5. Grouped human diagnoses for the 30 reviewed errors.**

| Reviewed cause | Cases |
|---|---:|
| Update absent from active memory, including one address update | 10 |
| Omission inherited from the default memory snapshot | 6 |
| Ambiguous scope or implicit update | 4 |
| Conflicting active memory | 3 |
| Information retained only as task context | 2 |
| Provider connection failure | 2 |
| Temporary fact omitted or its exception removed | 2 |
| Recency error at answering time | 1 |
| **Total** | **30** |

The review distinguishes failures inherited from a source snapshot from failures caused by compression. In six selected summarization or truncation errors, the required fact was already missing from default memory. The review also distinguishes scoring from diagnosis. The full-context answer on the employer question in `test_010/c5_p02` remains scored as stale. The earlier assistant audit diagnosed recency at answer time, while Ruixin recorded ambiguity in the dialogue's implicit employer update. The original probe scores, heuristic counts and assistant audit are retained alongside the human review. [User history](../data/test/test_010.json)

## 8. Limitations

- **Synthetic dialogue.** Scripted facts sometimes appear in sentences unrelated to the user's task. In the development audit, 63 of 113 update items explicitly named the old value. These regularities may make extraction and updating easier than in natural conversations. [Dataset audit F14](../FINDINGS.md)
- **Model and run coverage.** We use one backbone model and one replay per cell. The ten-setting comparison covers the two histories with complete coverage. Four settings have matched results across five histories. The ten-setting cohort was identified from run availability after a provider interruption. The small coverage-based cohort limits generalization, and the single replay gives no estimate of within-user run variability.
- **Memory diagnostics.** The held-out analysis uses literal diagnostics, a targeted assistant source audit and one human reviewer's diagnoses for a 30-case error sample. These provide case-level evidence. Automatic probe scores include both content errors and failed replies from the provider.
- **Prompt caching.** Cache hits depend on provider behaviour, request order and prompt reuse. Deployments with different cache patterns can have a different cost ordering. [Cost observations F9 and Q3](../FINDINGS.md)
- **Multiple-choice probes.** The answer options can cue the model. [Probe limitation Q4](../FINDINGS.md)
- **Data reproduction.** After the generator was fixed, we retained the original scripts for half of the users and regenerated the rest. Exact reproduction uses the archived scripts because the current generator can produce different scripts from some of the original seeds. [Dataset audit F14](../FINDINGS.md)

## 9. Contributions of members

All three authors contributed equally to this project.

### Ruixin Gu — benchmark, shared infrastructure and error analysis

Ruixin built the shared experiment infrastructure and led MemUpkeep development. This included the scripted histories, gold-state computation, dialogue renderer and validation, generation of both data splits, and manual inspection of rendered sessions. Ruixin implemented the tool that traces wrong answers through archived dialogue and active memory, completed the 30-case held-out error review with assistant support for evidence collation, and coordinated the held-out evaluation and integration of the team report and presentation.

### Jinyan Shen — memory methods, experiments and figures

Jinyan led the implementation of ReviseMerge and CurateMem in the nanobot harness. This included related-fact retrieval, relationship-based editing, the provenance index, expiry handling, and both method ablations. Jinyan ran and documented the development functional replays and their limitations, contributed to the design and execution of the main held-out comparison, and prepared the figures comparing accuracy, active memory size, and projected operating cost.

### Zihan Miao — evaluation, prompt baseline and demonstration

Zihan implemented the memory-quality evaluation protocol and checkpoint evidence, with checks for source support, conditions, redundancy, stale or expired facts, and false deletion. Zihan implemented and tested the prompt-only baseline, contributed to development replays, usage accounting, and memory-update diagnostics, and completed 20 historical full-run reviews. Zihan prepared the three-system demonstration and its evidence bundle and contributed the evaluation, baseline, and development findings to the report and presentation.

## 10. Conclusion

MemUpkeep and the experiment harness make agent memory traceable across sessions. CurateMem implements source-grounded candidate selection, relation-aware updates and expiry in nanobot. On two matched held-out users, the full method used less memory and incurred less maintenance cost than its selection ablation. Against default nanobot, CurateMem's memory size and per-answer cost were similar and its maintenance cost was higher. Across five matched users, full context achieved higher accuracy and had lower projected total cost through 100 queries despite larger checkpoints and higher per-answer costs. The review of 30 selected errors traced ten missed updates and six omissions inherited from default memory. These diagnoses identify where curation and evaluation can be improved and delimit the trade-offs observed in this evaluation.

## References

1. HKUDS. *nanobot: Your lightweight open-source personal agent*. 2026. Inspected snapshot `5c72ced2feb3b4569cfea1e36c5159114ebadb50`, 9 November 2026. [Repository](https://github.com/HKUDS/nanobot/tree/5c72ced2feb3b4569cfea1e36c5159114ebadb50)
2. HKUDS/nanobot. *Prevent re-injected history from reinforcing unconfirmed inferences as broad facts (and outliving corrections)*. 2026. [Issue #4212](https://github.com/HKUDS/nanobot/issues/4212)
3. HKUDS/nanobot. *fix(agent): add size guardrails to Dream memory files and requests*. 2026. The proposal recorded the pull request as open and unmerged on 9 November 2026. [Pull request #5630](https://github.com/HKUDS/nanobot/pull/5630)
4. HKUDS. *AI Agent Memory in nanobot* and associated implementation and prompt templates. 2026. [Pinned memory documentation](https://github.com/HKUDS/nanobot/blob/5c72ced2feb3b4569cfea1e36c5159114ebadb50/docs/memory.md) · [Pinned context builder](https://github.com/HKUDS/nanobot/blob/5c72ced2feb3b4569cfea1e36c5159114ebadb50/nanobot/agent/context.py#L86-L118)
5. D. Wu, H. Wang, W. Yu, Y. Zhang, K.-W. Chang, and D. Yu. *LongMemEval: Benchmarking chat assistants on long-term interactive memory*. 2024. [arXiv:2410.10813](https://arxiv.org/abs/2410.10813)
6. A. Maharana, D.-H. Lee, S. Tulyakov, M. Bansal, F. Barbieri, and Y. Fang. *Evaluating very long-term conversational memory of LLM agents*. ACL 2024, pp. 13851–13870. [ACL Anthology](https://aclanthology.org/2024.acl-long.747/)
7. C. Packer, S. Wooders, K. Lin, V. Fang, S. G. Patil, I. Stoica, and J. E. Gonzalez. *MemGPT: Towards LLMs as operating systems*. 2023. [arXiv:2310.08560](https://arxiv.org/abs/2310.08560)
8. P. Chhikara, D. Khant, S. Aryan, T. Singh, and D. Yadav. *Mem0: Building production-ready AI agents with scalable long-term memory*. 2025. [arXiv:2504.19413](https://arxiv.org/abs/2504.19413)
9. P. Rasmussen, P. Paliychuk, T. Beauvais, J. Ryan, and D. Chalef. *Zep: A temporal knowledge graph architecture for agent memory*. 2025. [arXiv:2501.13956](https://arxiv.org/abs/2501.13956)
10. W. Xu, Z. Liang, K. Mei, H. Gao, J. Tan, and Y. Zhang. *A-MEM: Agentic memory for LLM agents*. 2025. [arXiv:2502.12110](https://arxiv.org/abs/2502.12110)
