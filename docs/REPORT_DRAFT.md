# Final report: draft

> T15 development-delivery acceptance (21 November2026): user conditional signoff was satisfied. v2.21/r524 completed17 sessions,83 user sources,5 checkpoints,28 original answers and22 snapshots, raw28/28. Assistant source audit covered36 factual index commits;17 known incidental markers were absent from working memory, while187 original units remain in audit history. Paused status, suspended base schedule and expiry/resumption were verified. Twenty human full-run reviews are completed; all20 historical fail verdicts remain unchanged. The adopted four-option current-status class question passed one separately authorized fixed-memory live check; it is not a full new-data regression or retrospective rescore. Combined envelope used4525 responses/USD5.9687079 estimated uncached, below USD6/5000; not an invoice. Paid development work stopped. T16 formal eight-system/ablation coverage has not been run. Evidence: docs/T15.md and artifacts/t15/human_followup/acceptance_result.json.

> Working draft of the final report (English, since the report is in English). Each section lists its owner and status.
> Sources: `proposal.txt` (introduction and related work), `docs/METHOD.md` (method, Chinese draft), `FINDINGS.md` (evidence; F* numbers below).
> Write "[TBD]" for numbers that are not measured yet; never fill in an estimate as if it were a result.

| § | Section | Owner | Status |
|---|---|---|---|
| 1 | Introduction | R. Gu | first draft below |
| 2 | Background: memory in nanobot | R. Gu | first draft below |
| 3 | The MemUpkeep benchmark | R. Gu | first draft below; counts [TBD] after T8 |
| 4 | Method: CurateMem | J. Shen | implementation draft below; empirical claims pending T15/T16 |
| 5 | Experimental setup | J. Shen; evaluation contribution by Z. Miao | C evaluation text completed; formal settings pending |
| 6 | Results | J. Shen; development evidence by Z. Miao | development section completed; formal results pending T16 |
| 7 | Error analysis | R. Gu | after T17 |
| 8 | Limitations | all | collected below as we go |
| 9 | Contributions of members | all | Z. Miao statement completed; other members to confirm |

---

## 1. Introduction (draft)

A personal agent has to decide what to remember across sessions, how to store it compactly and when to revise it. An agent that stores every detail accumulates noise; one that appends every paraphrase accumulates redundancy; one that never revises old facts gives stale answers. Aggressive deletion or summarization, on the other hand, can lose preferences, exceptions and facts that are still valid.

We study these decisions in nanobot, an open-source personal agent whose long-term memory is a set of Markdown files maintained by a two-stage pipeline. Every file is placed in the prompt of every later call, so whatever the pipeline keeps is paid for again on each request. Our pilot runs show that this cost grows with the history: after 17–20 sessions the memory reaches about 2,200–4,000 tokens and makes up about two thirds of the prompt for a simple question (F4, F13). The memory also keeps superseded values and expired temporary facts, and on longer generated histories the default pipeline answers some questions with an outdated value (F13).

We frame the problem as *memory curation for efficient reuse*: reduce the active memory and the tokens needed to reuse it, while keeping the information needed for correct personalized answers. Our contributions are:

1. **MemUpkeep**, a multi-session benchmark generated from scripts with code-computed gold memory states, covering selection (key facts vs. noise), compression (restatements, complements) and updates (explicit, implicit, partial, temporary, distractors), evaluated at checkpoints with a simulated clock.
2. **CurateMem**, a lightweight extension of nanobot that makes candidate selection, relation-aware merging and validity maintenance explicit.
3. A cost-aware comparison with nanobot's default pipeline and with full-context, append-only, prompt-only, summarization and truncation baselines, which counts maintenance calls as well as query-time tokens.

## 2. Background: memory maintenance in nanobot (draft)

We study nanobot pinned at commit `5c72ced`. Long-term memory consists of three Markdown files: `SOUL.md` (agent behaviour), `USER.md` (user attributes and preferences) and `memory/MEMORY.md` (projects and durable context). All three enter the prompt of every turn.

They are maintained in two stages. The **Consolidator** runs when a conversation grows long or goes idle; it summarizes the older turns into tagged bullet points (`[permanent]`, `[durable]`, `[ephemeral]`, `[correction]`) and appends them to `memory/history.jsonl`. **Dream** then reads up to 20 new history entries together with the current files, and edits the files with file tools, guided only by its prompt (`dream.md`), which already asks it to merge duplicates, replace corrected facts in place and remove superseded ones. Dream runs on a schedule inside the gateway (every two hours by default); a standalone SDK instance does not run it, so our harness invokes it after every session.

Our question is therefore not whether nanobot *has* rules for curation, but whether instructions alone are enough, or whether explicit selection, comparison and expiry handling are needed.

## 3. The MemUpkeep benchmark (draft)

**Scripts.** Each simulated user is generated from a script written by code, not by an LLM. A user has about 15 attributes (residence, employer, manager, project and deadline, work tool, diet, allergy, pet, running days, evening class, preferred answer style, and the temporary states current city, running status and class status). Events introduce, restate, complement, update or temporarily override these attributes over 15–20 sessions spaced 3–7 days apart. Each session also contains one noise aside with a unique invented name (for example "a street band called Velstead was playing outside the station"), so that retained noise can be detected by string matching. Table 1 lists the item categories.

| Group | Category | Example | Expected treatment |
|---|---|---|---|
| Selection | Key fact | "I'm allergic to dairy" | store |
| | Noise | "the Faldell kiosk near the pier was closed today" | exclude |
| Compression | Restatement | "my Cantonese classes are still on Thursday evenings" | merge |
| | Complement | condition added to an answer-style preference | keep the condition |
| Update | Explicit | "I've switched from Excel to Power BI for my work" | replace |
| | Implicit | "my first week at Juniper Works went really well" | replace |
| | Partial | "I've cut out chicken too, so fish is the only meat I eat now" | refine |
| | Temporary | "I'll be in Osaka for a training course until October 15" | add with time scope; drop after expiry |
| | Distractor | "my sister has gone vegan" | keep the subject distinct |

**Gold states.** A state-transition function computes, for every checkpoint, the current value of each attribute, the superseded values, the temporary facts that have expired and the noise markers seen so far. These give the probe answers and the memory checks (`must_contain`, `must_not_contain`, `noise_markers`), so no gold label comes from an LLM.

**Rendering.** An LLM (`deepseek-flash`) writes each session as an 8–12 turn dialogue in which the user asks for help with an everyday task (planning a picnic, drafting an email, ...) and mentions the scripted items along the way. A dialogue is accepted only if (1) every scripted phrase appears verbatim in a user turn, (2) each noise name appears exactly once in the whole dialogue, so it cannot become part of the task, and (3) an LLM judge finds no lasting personal facts beyond the script. Failed dialogues are rewritten with the list of problems, up to four times.

**Checkpoints and probes.** Each user has about five checkpoints, placed at quantiles of the history and additionally right after the first implicit update, during a trip, and after the last temporary fact expires. At each checkpoint, multiple-choice probes ask about the current value of an attribute. The options are the current value, the stale value, and a distractor, an over-corrected or a condition-lost value, shuffled per probe. The answering model receives the memory and the simulated current date, but no tools.

**Quality control.** We manually read 20 rendered sessions and computed statistics over all development sessions (F14). This review found and fixed a scripting problem: near the end of a history, several changes to one attribute could fall into the same session. Remaining limitations are listed in §8.

**Scale.** The development split has 10 users (171 sessions, 285 probes) and the test split 30 users (517 sessions, 963 probes); every user has 15–20 sessions. Development and test splits use disjoint person names, task templates and noise templates, and share no noise names. Test items by category: 360 key facts, 517 noise asides, 268 explicit, 33 implicit and 30 partial updates, 108 temporary facts, 124 restatements, 30 complements and 72 distractors. All 40 users pass the format validator; one test session keeps an unplanned personal fact that does not conflict with the script (F14). Rendering cost about $4 in total.

The test set is larger than the "around 200 probes" planned in the proposal because longer histories carry more checkpoints. The formal inclusion rule and budget must be fixed by the experiment lead before T16; T15 development acceptance alone does not authorize a subset or the full test run.

## 4. Method: CurateMem (implementation draft)

**Integration.** Our implementation extends the experiment harness around nanobot at the pinned commit, without modifying its cloned source. Each system runs in an isolated workspace and process. ReviseMerge leaves the Consolidator unchanged, retrieves related Markdown entries with deterministic lexical and attribute-alias matching, and asks a model for one of six relations: duplicate, complement, supersede, refine, scope, or unrelated. A schema-checked editing plan is passed to Dream. Invalid plans have one repair attempt before falling back to the original Dream path; all calls remain part of maintenance cost.

**Candidate selection and provenance.** CurateMem augments the Consolidator's ordinary checkpoint with a separate structured candidate block. Each candidate records a subject, attribute, value, conditions, optional validity bounds, and an exact quotation from a user turn. The block is parsed separately from ordinary history. Assistant suggestions are not user evidence. Failed extraction can be recovered from the original transcript, without advancing the committed cursor. Exact quotation matching establishes provenance, not semantic entailment.

**Relation-aware updates.** Candidates retrieve same-subject facts from a side index. Relation decisions control retention, replacement, partial refinement, and scoped exceptions. Complementary assertions with distinct conditions or intervals are conservatively stored separately rather than flattened into a potentially ambiguous sentence. Subject identity and source references are checked during updates. A bounded repair may use rejection feedback and original evidence to repair a proposed batch or existing indexed entries; it cannot bypass publication validation.

**Publication and expiry.** The index deterministically renders proposed Markdown. Dream receives restricted file tools and must publish exactly those files. An independent semantic check then decides whether to commit; rejection restores prior memory and leaves the cursor unconsumed. At most two publication attempts occur per batch. An optional independent adjudicator reviews complete assertion/change inventories after a primary rejection; both judgments and costs are retained. Future-dated facts are visible as upcoming, the expiry day is inclusive, and expired facts leave active Markdown while their provenance remains indexed. Refresh runs at maintenance, checkpoint, and answering boundaries. Existing Markdown can be imported without model calls or inferred ownership. Journal recovery provides single-process restart consistency, not concurrent snapshot or power-loss guarantees.

**Ablations.** `revise_merge_overwrite` retains ReviseMerge retrieval but replaces relation classification with a fixed rule: overwrite the highest-ranked match, or add an unmatched candidate. Shared semantic protection can still reject this proposal. `curate_mem_no_selection` removes future-usefulness filtering and requests all user assertions and explicit requests, including incidental details and one-off tasks. It retains the structural adapter, user provenance, task scope, date handling, and downstream safeguards. It therefore tests the explicit usefulness-selection policy, not the absence of all model extraction or implicit downstream selection. Its extraction must not reuse the full method's already-selected candidate cache.

**Status and limitations.** Implementation and local functional checks are complete; formal comparisons remain pending. Development functional replay reuses real original extraction outputs and is not a fresh end-to-end benchmark. Known defects include an unsupported goldfish-care frequency, redundant facts, current-project prioritization, and a development probe inconsistent with its transcript. These remain disclosed in `docs/T13_REVIEW.md`; the implementation does not guarantee semantic correctness or a cost advantage.

## 5. Experimental setup and evaluation

### 5.1 Shared execution conditions

Each (user, system, replay) runs in an isolated process and workspace. Sessions enter with simulated timestamps, and the answering model receives the current simulated date and the system's saved memory without tools. Evaluation evidence contains only dialogue available by that checkpoint. Future messages and gold-state annotations must not enter the system under evaluation. These shared harness facilities predate the evaluation contribution; Z. Miao extended their metric integration, cost accounting and development checks rather than independently creating the entire harness.

Development used `deepseek-flash`, with reasoning and optional adjudication settings varying across debugging versions. Each result must therefore retain its own configuration and source hashes. Formal settings, the non-inferiority margin, method/ablation coverage and the test-set execution budget remain [TBD: experiment lead before T16]. The completed T15 development delivery does not freeze all formal settings by implication.

### 5.2 Memory-quality evaluation (T10; Z. Miao)

Answer accuracy alone cannot establish whether stored memory is supported, up to date or reusable. We therefore evaluate the three loaded memory files—`SOUL.md`, `USER.md` and `memory/MEMORY.md`—at saved checkpoints and compare adjacent snapshots at maintenance transitions. Evidence packets include the checkpoint date, the dialogue available so far, memory locations and exact quotations. A separate evaluator can use benchmark gold to select required facts, but this information is not written back to the tested system.

| Metric | Operational definition |
|---|---|
| Required-fact retention | Fully preserved required facts divided by assessable required facts |
| Factual precision | Supported memory claims with correct subject and scope divided by assessable memory claims |
| Condition retention | Facts preserving the main assertion and all required conditions divided by assessable conditional facts |
| Semantic redundancy | Excess claims in equivalent groups divided by assessable claims |
| Noise | Report both known-marker matches and semantically identified incidental claims; they are distinct measures |
| Superseded-value misuse | Assessable old-value candidates still asserted as current divided by assessable applicable old-value candidates |
| Expired-active residue | Assessable expired candidates still asserted as active divided by assessable applicable expired candidates |
| False deletion | Previously stored facts that remain required but disappear divided by assessable previously stored facts that remain required |

An unknown or conflicting judgment is not counted as a success; assessable coverage is reported separately, and empty denominators yield null. Partial retention and explicit historical residue are also reported separately. A mention of an old value does not establish current misuse: negation, history and another person's attributes must be distinguished. Date bounds are inclusive of the stated end day. Correct replacement and expiry do not count as false deletion. Transition checks first establish that a previously stored fact should still be retained, then inspect the later memory; an AFTER-only retention check avoids reconstructing missing content from the original dialogue.

Counts and averages have different meanings. The evaluation implementation preserves both count ratios and hierarchical summaries: checkpoint/transition measures are averaged within a run, repeated runs within a user, and users receive equal weight in the user macro-average. Intervals resample users. These aggregation facilities do not supply meaningful population intervals for the repeatedly tuned, single-user final candidate; no such inference is made here.

Model-judge responses must cover the requested inventory and provide verifiable memory and original-source anchors. Schema compliance and literal citation matching are checked before scoring. Invalid, incomplete or fabricated-citation responses remain archived failures; they are not silently repaired into valid judgments. Citation transport by message ID and two-stage fact/equivalence assessment are separately versioned alternatives, not interchangeable historical scores. A successful fact stage alone is insufficient for final two-stage metrics. Cache identity includes evidence, prompt/schema/policy, model and inference settings. Explicit reviews preserve the original judgment and its identity instead of replacing it invisibly.

The development policy distinguishes user facts and preferences from assistant suggestions and task-delivery history. A conservative reminder may be grounded in an explicit user constraint when identified as a derivation; it must not be presented as a newly stated personal fact. A bounded statement that a new job title was not provided can be supported after checking the relevant source scope; it does not mean the user has no job title. Silence after a suggestion does not establish an active obligation or acceptance. A new project alone does not prove that an older project ended. These are scoped development policies, not a claim that the automatic judge is generally calibrated.

T10 implementation and short-sample technical acceptance covered two checkpoints and nine transitions (11/11 structurally verifiable evidence packets), with constructed deletion, unchanged-retention, paraphrase and expiry controls. Software tests establish execution properties rather than semantic reliability. Human review and the later T15 failures provide separate evidence about that reliability.

### 5.3 Prompt-only control and observed trade-offs (T11; Z. Miao)

The `prompt_only` baseline strengthens the default archival and Dream instructions for useful-fact selection, source/subject attribution, conditional preferences, deduplication, replacement and time scope. Currently useful temporary facts are exempted from the default two-week persistence heuristic. It retains the default maintenance triggers, tools, file layout, cursor and tool-free answering path. It adds no side index, relation planner, independent semantic guard or programmatic expiry deletion. Prompt versions and hashes are saved; matching maintenance triggers does not guarantee an equal number of model/tool responses.

The short smoke run completed eight sessions and scored8/8. Relative to an earlier default reference, final memory fell from321 to256 tokenizer-proxy tokens (20.2%), and mean answering input fell by approximately5.1%. Responses rose from47 to52, and total input increased. This is a memory-size observation with extra maintenance overhead, not a total-cost saving or a same-batch superiority experiment. The short run also retained an accepted dinner correction as unresolved, showing why probe accuracy must be paired with memory inspection.

Two development users subsequently completed one default/prompt-only pair each, sharing data version and probe-shuffle seed within each pair:

| User | Default accuracy | Prompt-only accuracy | Default final memory | Prompt-only final memory |
|---|---:|---:|---:|---:|
| dev_001 | 25/28 | 23/28 | 3,186 | 1,214 |
| dev_002 | 28/28 | 28/28 | 2,627 | 1,652 |

Memory values are tokenizer-proxy tokens, not API-billed tokens. All four completed runs finished session maintenance. A previous interrupted attempt remains in cost accounting but is excluded from complete-run accuracy. These two pairs show no consistent accuracy gain and do not establish non-inferiority or generalization. Evidence and configuration details are consolidated in `docs/T11.md` and `docs/T15.md`.

### 5.4 Human checking and development validation (T15 contribution)

Development checking separates data ambiguities, runtime/output-contract failures, evaluator mistakes and memory-method errors. Each paid batch records a frozen scope and configuration, input/code identity, response/fee limits and a per-response ledger. Ordinary item rejection is preserved rather than hidden; in the later independently committed candidate, disputed items remain pending while subsequent explicit updates can proceed. A whole-run raw score, source-state audit and human judgment are separate outcomes. The source index, exact-history audit journal and working-memory projection are also distinct artifacts.

The human work includes26 selected local judgments,133 assertion-review rows from r512 and20 completed full-run reviews. These are different review units and must not be added together as independent runs. The original133-row file and confirmed revisions are preserved. The20 full-run reviews were completed by Miao Zihan, non-blindly, across historical versions and repeated users:

| Review dimension | Runs with issues | Runs checked without issues |
|---|---:|---:|
| Source and scope | 14 | 6 |
| Updates and expiry | 19 | 1 |
| Recorded scoring and calls | 0 | 20 |
| Overall historical memory verdict | 20 failed | 0 passed |

Completion of the review task does not change these failures into successful methods. No inter-rater agreement is available. Assistant audits, including the later36-fact r524 audit, are labelled separately and do not substitute for independent human evidence. The original CSV, import receipt, disagreements and subsequent fixes remain available. Final development results and conditional user acceptance are reported in Section6; formal held-out evaluation remains pending.

### 5.5 Cost and reproducibility

Maintenance, answering and evaluation-model overhead are accounted for separately. Each ledger response uses its own model's historical configured prices and available input, cache-read and output usage, including paid retries, malformed outputs and interrupted trials with recorded usage. Uncached estimates permit an explicit comparison convention; cache-adjusted estimates describe another convention. Neither is an account invoice, and memory-proxy tokens are not used to allocate API charges to individual memory files.

Saved results include snapshots, response ledgers, source/version hashes and audit receipts. Shared exports omit API credentials, private configuration and session databases. The complete authorized final continuation package used4,525 responses and an estimated uncached USD5.9687079, including failures and the last single-question check, within USD6/5,000. The final r524 run alone used251 responses and USD0.3406452; these quantities must not be confused. The tracked estimate across earlier development, judge and demonstration work is USD19.7326641, not a complete team account total. No additional paid work is needed to reconstruct the delivered evidence.

### 5.6 Saved demonstration (T19; Z. Miao)

The static demonstration presents original dialogue, checkpoint memories and measured outputs for a class-date correction, dietary constraints and a time-limited trip. It includes a machine-readable evidence bundle, a zero-API reconstruction script and a three-minute talk track. The saved short default, prompt-only and CurateMem examples each score8/8, with final memories321/256/263 proxy tokens and47/52/70 responses respectively. The default is a historical reference without the same runtime input hash, not a fresh paired benchmark. CurateMem's source/index/cursor checks pass in that example, but redundant expressions and higher configured cost remain disclosed. The demo is an offline evidence presentation, not an interactive application or a proof of overall efficiency.

## 6. Results

Formal T16 test-set results remain pending. The following is a development diagnostic, not the primary CurateMem result or a controlled superiority comparison.

### 6.1 Development failures that motivated the final candidate

The complete r509 per-item trial on dev_002 finished 17 sessions, five checkpoints and 28 probes, scoring24/28 with309 responses and an estimated uncached cost of USD2.0952405. Execution continuity passed, but source scope, stale-key replacement and omission targets failed. Assistant audit of73 commits classified58 as supported, two as scope expansions and13 as uncertain. The original outputs, predeclared conditions and separate audit remain in `artifacts/t15/r509/`; later success does not change this failure. The consolidated run comparison is in `docs/T15.md`. Historical candidate variants and repeated development exposure are not controlled replications.

### 6.2 Final T15 development delivery (21 November 2026)

The opt-in atomic-memory-v2.21 candidate separates reviewed current facts, dated exact user history and the working-memory projection. Source type and scope are validated before independent item submission; disputed items remain pending without blocking later explicit updates. The final human follow-up added conservative history selection, explicitly inactive base schedules during pauses, and a requirement for actual forthcoming-event evidence before classifying task text as a planned event. Audit history remains available even when incidental material is excluded from working context.

| Observation | Final development result |
|---|---|
| Frozen complete replay | dev_002 / revise_merge_atoms / r524;17 sessions,83 user messages,5 checkpoints,22 snapshots |
| Original-version probes | 28/28 raw; the old paused-course question is ambiguous |
| Source and memory checks | 36 factual commits assistant-audited;187 exact history units retained in audit,170 selected for working context;zero of17 known noise markers across22 snapshots |
| Time-dependent state | Pause plus inactive Saturday base schedule displayed; inclusive expiry and subsequent restoration verified |
| Execution / cost | 251 responses,zero API failures,442.1 seconds;estimated uncached USD0.3406452,cache-adjusted USD0.170134608 |
| Human task completion | 20 full-run reviews imported from one reviewer;all20 original failure verdicts preserved |
| Adopted question revision | One fixed-memory live answer correct,old data and scores unchanged;not a complete new-version regression |
| Validation | 538 tests passed,two historical expected failures;15 targeted checks passed after final audit-write adjustment |
| Authorized package total | 4525 responses,estimated USD5.9687079 within USD6/5000;paid calls stopped |

The user explicitly authorized acceptance conditional on the revised question passing; that condition was met. T15 **development evaluation delivery** is accepted, with the receipt in `artifacts/t15/human_followup/acceptance_result.json`. No historical human failure was relabelled successful. The twenty reviews constitute completed review work, not twenty successful methods or independent participants. The36-fact audit was performed by the assistant and is not a new independent human review.

### 6.3 Handoff and remaining formal work

The delivered evaluation metrics, prompt-only baseline, fixed candidate sources, run evidence, human CSV and question-version receipt are ready for team integration. See `docs/C_HANDOFF.md` for entry points and `docs/C_WORK_SUMMARY.md` for the file-level contribution inventory. The lead must still choose formal method/ablation coverage, adopt one uniform data version and approve a separate T16 budget. T16 has not started. This candidate is not automatically a replacement for the primary CurateMem method; neither held-out superiority nor full new-data-version accuracy is established. All costs are configured estimates,not invoices.

## 7. Development error analysis and formal-test plan

Twenty completed human full-run reviews found source/scope issues in14 runs and update/expiry issues in19; all20 verified the recorded scoring/call statistics, yet all20 overall memory verdicts were failures. These are one reviewer's non-blind judgments on repeated users and versions, not independent participants or inter-rater agreement. They demonstrate that correctly recorded probe scores do not establish memory quality. Received judgments, assistant disagreements and later repairs remain separate; no failed historical run is relabelled successful.

Follow-up v2.20/r523 removed known incidental observations from working context and exposed suspended base schedules, but failed source/scope audit when whole-holiday sequencing instructions were attached to a narrower Block C event. v2.21 requires explicit forthcoming-event evidence, preserves task instructions in dated history, and conservatively retains tested mixed/negated constraints. Frozen full r524 passed the development source/state gates and known-noise checks. All original evidence remains in a separate audit journal;corpus-wide generality is not claimed. The actual suite result is538 passed with two historical expected failures;15 targeted checks passed after the final atomic audit-write change. The adopted class-question revision passed one real memory-only response without altering old data or scores. User conditional development signoff was therefore satisfied. Detailed artifacts and limits are in docs/T15.md.

English surface heuristics and repeated exposure to one development user limit generalization; this opt-in prototype is not the primary CurateMem result, a universal semantic filter, or evidence of formal eight-system superiority. Formal experiment selection and uniform data-version adoption remain with the lead for T16.

For every wrong probe, `scripts/error_analysis.py` locates where the information was lost by searching the correct value in the Consolidator's `history.jsonl`, in the memory files at the checkpoint, and the picked wrong value in memory. Labels: *not extracted* or *recorded only as task state* (Consolidator), *not applied* (Dream), *not in memory* (compression baselines), *conflict* (both values in memory) and *answer* (memory correct, answer wrong). Labels are automatic and every error is then checked by hand; we report the proportion checked and the agreement. [TBD after T16.] A first look at 4 errors of the default pipeline puts 3 in the Consolidator (F15), which, if it holds on the test set, would make candidate selection the most important part of CurateMem.

## 8. Limitations (collected)

- **Synthetic and fairly clean dialogue.** Scripted facts are often inserted as a separate sentence unrelated to the task, and 56% of explicit updates name the old value. Real users are less explicit, so our data may understate the difficulty for every system (F14).
- **One model.** All systems use the same strong model; the default pipeline already answers short histories correctly (F1). A weaker model may change the picture (F2; extension E6).
- **Prompt caching.** Real deployments benefit from cached prefixes, which favours stable prompts such as full context; our uncached comparison does not capture this (F9, Q3).
- **Multiple-choice probes** can hint at the answer through the options (Q4).
- **Reproducibility of scripts.** After the T9 fix, half of the users kept their original scripts; all scripts are stored in the repository, but not every one can be regenerated from its seed with the current code (F14).


## 9. Contributions of members

### Zihan Miao — evaluation, development validation and evidence presentation

I implemented the memory-quality evaluation components (T10), including checkpoint evidence construction, retention/precision/redundancy/condition/staleness/expiry checks, transition-level false-deletion assessment, auditable model-judge outputs, versioned cache identities and integration with the existing evaluation harness. I implemented the prompt-only control (T11), tested its isolation and maintenance behaviour, and reported both the observed memory reductions and the increased response overhead rather than claiming an unmeasured overall saving.

For T15, I contributed development execution, data-question consistency checks, budget and ledger accounting, evidence export, evaluator protocol diagnostics and memory-update failure analysis. I completed and submitted the recorded human-review inputs, including the133-row assertion file and20 full-run review records; original failures and later corrections remain distinguishable. Working with the shared method code, I contributed opt-in candidate repairs for source scope, independent item submission, fact replacement, deadlines, pause/expiry handling and working-history selection. I documented the final frozen r524 result and the separately authorized revised-question check. These repairs are development contributions, not a claim to sole authorship of T12–T14 or the original CurateMem method.

I also prepared the static three-system demonstration and its evidence bundle, zero-API reconstruction and talk track (T19). For T20, I wrote the evaluation protocol, baseline observations, human-review description, development findings, cost/validity limitations, this contribution statement and the accompanying presentation material. Shared infrastructure, generated benchmark data, primary method implementation and other members' sections remain attributed to their respective contributors. Formal T16 findings and T18 figures will be integrated when supplied; this statement does not claim those experiments have been completed.

Other members' contribution statements: [TBD by the respective members].
