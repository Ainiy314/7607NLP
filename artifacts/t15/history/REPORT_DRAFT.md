# Final report: draft

> Working draft of the final report (English, since the report is in English). Each section lists its owner and status.
> Sources: `proposal.txt` (introduction and related work), `docs/METHOD.md` (method, Chinese draft), `FINDINGS.md` (evidence; F* numbers below).
> Write "[TBD]" for numbers that are not measured yet; never fill in an estimate as if it were a result.

| § | Section | Owner | Status |
|---|---|---|---|
| 1 | Introduction | R. Gu | first draft below |
| 2 | Background: memory in nanobot | R. Gu | first draft below |
| 3 | The MemUpkeep benchmark | R. Gu | first draft below; counts [TBD] after T8 |
| 4 | Method: CurateMem | J. Shen | implementation draft below; empirical claims pending T15/T16 |
| 5 | Experimental setup | J. Shen | partial draft below |
| 6 | Results | J. Shen | after T16 |
| 7 | Error analysis | R. Gu | after T17 |
| 8 | Limitations | all | collected below as we go |
| 9 | Contributions of members | all | |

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

The test set is larger than the "around 200 probes" planned in the proposal, because longer histories carry more checkpoints; the main experiment can use a subset if the budget requires it. [Decide in T15.]

## 4. Method: CurateMem (implementation draft)

**Integration.** Our implementation extends the experiment harness around nanobot at the pinned commit, without modifying its cloned source. Each system runs in an isolated workspace and process. ReviseMerge leaves the Consolidator unchanged, retrieves related Markdown entries with deterministic lexical and attribute-alias matching, and asks a model for one of six relations: duplicate, complement, supersede, refine, scope, or unrelated. A schema-checked editing plan is passed to Dream. Invalid plans have one repair attempt before falling back to the original Dream path; all calls remain part of maintenance cost.

**Candidate selection and provenance.** CurateMem augments the Consolidator's ordinary checkpoint with a separate structured candidate block. Each candidate records a subject, attribute, value, conditions, optional validity bounds, and an exact quotation from a user turn. The block is parsed separately from ordinary history. Assistant suggestions are not user evidence. Failed extraction can be recovered from the original transcript, without advancing the committed cursor. Exact quotation matching establishes provenance, not semantic entailment.

**Relation-aware updates.** Candidates retrieve same-subject facts from a side index. Relation decisions control retention, replacement, partial refinement, and scoped exceptions. Complementary assertions with distinct conditions or intervals are conservatively stored separately rather than flattened into a potentially ambiguous sentence. Subject identity and source references are checked during updates. A bounded repair may use rejection feedback and original evidence to repair a proposed batch or existing indexed entries; it cannot bypass publication validation.

**Publication and expiry.** The index deterministically renders proposed Markdown. Dream receives restricted file tools and must publish exactly those files. An independent semantic check then decides whether to commit; rejection restores prior memory and leaves the cursor unconsumed. At most two publication attempts occur per batch. An optional independent adjudicator reviews complete assertion/change inventories after a primary rejection; both judgments and costs are retained. Future-dated facts are visible as upcoming, the expiry day is inclusive, and expired facts leave active Markdown while their provenance remains indexed. Refresh runs at maintenance, checkpoint, and answering boundaries. Existing Markdown can be imported without model calls or inferred ownership. Journal recovery provides single-process restart consistency, not concurrent snapshot or power-loss guarantees.

**Ablations.** `revise_merge_overwrite` retains ReviseMerge retrieval but replaces relation classification with a fixed rule: overwrite the highest-ranked match, or add an unmatched candidate. Shared semantic protection can still reject this proposal. `curate_mem_no_selection` removes future-usefulness filtering and requests all user assertions and explicit requests, including incidental details and one-off tasks. It retains the structural adapter, user provenance, task scope, date handling, and downstream safeguards. It therefore tests the explicit usefulness-selection policy, not the absence of all model extraction or implicit downstream selection. Its extraction must not reuse the full method's already-selected candidate cache.

**Status and limitations.** Implementation and local functional checks are complete; formal comparisons remain pending. Development functional replay reuses real original extraction outputs and is not a fresh end-to-end benchmark. Known defects include an unsupported goldfish-care frequency, redundant facts, current-project prioritization, and a development probe inconsistent with its transcript. These remain disclosed in `docs/T13_REVIEW.md`; the implementation does not guarantee semantic correctness or a cost advantage.

## 5. Experimental setup (partial draft)

- **Model.** Development used `deepseek-flash`; economy and optional `deepseek-v4-pro` adjudication settings varied during debugging. Formal model, reasoning, and adjudication settings are [TBD: freeze in T15], and must be recorded for every system. Mixed-model costs require per-response ledger pricing rather than charging all stages at the main model's rate.
- **Harness.** One isolated process and workspace per (user, system, replay). Sessions are ingested with their simulated timestamps; a simulated clock replaces the time nanobot uses for history entries, and the current date is injected into the answering prompt.
- **Prompt-only baseline.** `prompt_only` augments the Consolidator and Dream instructions for selection, attribution, conditional retention, replacement and expiry. Currently useful temporary facts are exempted from the original two-week persistence heuristic. It inherits the default maintenance cadence, tools, cursor handling and tool-free answering path, without a side index, relation planner, semantic guard or programmatic expiry cleanup. Prompt versions and hashes are saved per run. The model's internal tool-call count may vary. Implementation and a short smoke test are complete; formal paired quality and cost comparisons remain pending in T15/T16. See `docs/T11.md` for implementation boundaries and disclosed smoke-test defects.
- **Cost accounting.** Every model call is recorded with its stage (compaction, Dream, curation, probe) and its input, cached and output tokens. Systems are compared at the uncached price because DeepSeek's prompt cache depends on run order (F9); the amount actually billed is reported separately.
- **Accuracy.** Probe accuracy and stale-answer rate, with bootstrap confidence intervals over users. A non-inferiority margin relative to the default pipeline is fixed on the development set before the test runs.
- **Memory.** Tokens of `SOUL.md` + `USER.md` + `MEMORY.md` at each checkpoint (all three, since the default Dream also writes preferences to `SOUL.md`, F7), and residue of stale values, expired facts and noise.

### Memory-quality evaluation and the prompt-only control (Z. Miao, implementation draft)

We evaluate saved checkpoint memories against the original dialogue at the simulated checkpoint date. The evaluator decomposes each memory unit into atomic claims and records exact source and memory quotations. It measures required-fact retention, factual precision, condition retention, semantic redundancy, noise, and the active assertion of superseded or expired facts. Unknown or conflicting judgments are reported with coverage rather than silently treated as correct. A string match alone cannot distinguish a current value from a historical statement, negation, or another person's attribute. Transition evaluation separately considers whether a fact present before maintenance remains useful and supported afterward; correct expiry and replacement are not false deletion.

Model judgments undergo schema, inventory and quotation checks. These checks establish output completeness and literal provenance, not semantic entailment. Invalid responses are preserved and excluded from validated scores. The development checkpoint policy treats unsupported statements about missing information, such as an unstated job title, as uncertain; unsupported concrete personal assertions remain errors. Cache identities include the policy prompt hash. Historical validation under the earlier policy is kept separate from current-policy results. Twenty independently reviewed development runs and final policy calibration remain pending.

The prompt-only control inherits the default system's maintenance triggers, tools, file layout and answering path. It adds selection, attribution, update and temporal instructions to both archival and Dream prompts without introducing a fact index, relation planner or programmatic expiry deletion. Prompt versions and hashes are saved per run. Its historical short smoke test completed eight sessions and answered eight of eight probes correctly, while exposing an unresolved dinner-plan update and an invalid checkpoint judgment. These are functional observations rather than evidence of comparative superiority; same-batch development comparisons are reported separately when complete.

Maintenance and answering costs are priced per ledger response using the response's own model, including reported tokens on failed or retried calls. Evaluation-model costs are separate. Uncached configured prices support system comparisons; cache-adjusted estimates are shown separately and are not claimed as account invoices. We also record a tokenizer proxy for the marginal contribution of loaded memory bodies to the system prompt. The remaining system prompt includes dynamic content, and these proxy counts are not used to divide API charges into memory and fixed-prompt dollars. Final non-inferiority margins, token budgets and the test protocol remain [TBD].

### Development checks (not formal test results)

Fifteen selected item-level human judgments have been collected across development examples; these are not fifteen reviewed runs. Twelve initial judgments informed an opt-in policy candidate, and a subsequent ambiguous project-continuation example informed a scoped revision. Examples used for policy development are not independent validation of that policy. The candidate distinguishes conservative reminders grounded in user constraints from unsupported advice, bounded summaries of missing information from invented negative facts, and unresolved suggestions from explicitly pending or completed tasks. Original judgments and human revision histories are retained. The required twenty complete-run human reviews have not started.

Live development judging exposed separate evidence and output-structure failures. A source-ID transport generated original-message citations but the joint response failed duplicate-reference validation. An independent two-stage candidate therefore assesses facts before requesting semantic-equivalence groups; facts alone cannot produce final metrics. Its first live facts response materialized 101 citations across the judgment but was rejected because one supported agent-rule claim cited only an assistant message rather than the user's constraint. Grouping was not requested. The invalid response remains invalid; a revised source-role instruction subsequently completed both stages on one development checkpoint. This establishes pipeline completion only; semantic human review remains pending. Earlier v2 outputs and the latest failed v3 candidates must not be pooled as one validated evaluator. Passing software tests does not establish semantic reliability or freeze the formal evaluation protocol.

Two development users completed one default/prompt-only pair each, sharing the data version and probe-shuffle seed within each user. For dev_001 (replay401), the default and prompt-only systems scored 25/28 and 23/28, with final memories of 3,186 and 1,214 proxy tokens. For dev_002, both scored 28/28 (replay402), with 2,627 and 1,652 tokens. All four runs completed session maintenance. The replacement dev_002 pair was started in fresh directories after the earlier batch exhausted its response allowance; the interrupted run is excluded from complete-run accuracy but remains in cumulative cost. These two users do not establish non-inferiority or an overall advantage.

A separate short demonstration of CurateMem completed eight sessions and eight probes, with 263 final-memory tokens and 70 model responses. Its source/index/cursor audit passed, but the audit does not prove semantic correctness. The default comparison is an earlier reference, not a fresh paired run, and has no runtime input hash. The demonstration reports higher configured uncached cost than that reference and retains limitations rather than claiming a cost advantage. As of 14 November 2026, development running costs including the interrupted run and demonstration are estimated at $1.6500699, with a separate $0.2874678 for judge attempts (including invalid outputs and observed connection failures), totaling $1.9375377 under historical configured prices rather than an account invoice. Full test results and twenty-run human calibration remain pending.

## 6. Results

[After T16. Preliminary single-user observations, not results: F4, F5, F13.]

## 7. Error analysis (plan)

For every wrong probe, `scripts/error_analysis.py` locates where the information was lost by searching the correct value in the Consolidator's `history.jsonl`, in the memory files at the checkpoint, and the picked wrong value in memory. Labels: *not extracted* or *recorded only as task state* (Consolidator), *not applied* (Dream), *not in memory* (compression baselines), *conflict* (both values in memory) and *answer* (memory correct, answer wrong). Labels are automatic and every error is then checked by hand; we report the proportion checked and the agreement. [TBD after T16.] A first look at 4 errors of the default pipeline puts 3 in the Consolidator (F15), which, if it holds on the test set, would make candidate selection the most important part of CurateMem.

## 8. Limitations (collected)

- **Synthetic and fairly clean dialogue.** Scripted facts are often inserted as a separate sentence unrelated to the task, and 56% of explicit updates name the old value. Real users are less explicit, so our data may understate the difficulty for every system (F14).
- **One model.** All systems use the same strong model; the default pipeline already answers short histories correctly (F1). A weaker model may change the picture (F2; extension E6).
- **Prompt caching.** Real deployments benefit from cached prefixes, which favours stable prompts such as full context; our uncached comparison does not capture this (F9, Q3).
- **Multiple-choice probes** can hint at the answer through the options (Q4).
- **Reproducibility of scripts.** After the T9 fix, half of the users kept their original scripts; all scripts are stored in the repository, but not every one can be regenerated from its seed with the current code (F14).


## ReviseMerge r502 completed pipeline, quality acceptance pending

New replay r502 completed 19 sessions and 5 checkpoints: 27/28 probes, 229 responses, no API error rows. Input hash and answer inventory/mapping verified; ledger-cost issues empty. Configured uncached estimate USD 1.0651656 (maintenance 1.0286928, query 0.0364728); cache-adjusted estimate USD 0.483337248, neither is an invoice. Final memory: 4649 proxy tokens.

s12 and s15 ended in validation failed/cursor kept; other rejected edits and recoveries are retained. Full pipeline completion does not imply all maintenance succeeded or semantic acceptance. The older r501 remains incomplete and is not combined into r502 accuracy. Replay/seed differs from baseline r401; no matched-pair superiority claim. Wrong-probe packet and maintenance details: runs/t15/handoff_next/revise_merge_r502/.

All observed development/judge/demo estimates including interrupted r501 now total USD 3.8793015. No other system started. Next work is offline diagnosis of expiry, default-preference scope and employer/role/manager scoping failures, not automatic additional paid runs. Human local labels remain 26, complete-run reviews 0.


## 2026-11-15: revised ReviseMerge r503 live result

Completed 19 sessions/5 checkpoints; 26/28 probes; 234 responses, API failures 0, configured uncached USD 1.005753 (cache-adjusted USD 0.46780356). Ledger issues empty; input, code hashes and answer mapping checked. Final memory 4336 proxy tokens. s12 completed; snapshot keeps general short-paragraph default with scoped checklist exception and contains no Osaka travel line. This is an assistant snapshot check, not independent semantic acceptance. s15 still failed after role/employer and manager-scope rejections; the old-employer probe remains wrong.

An additional wrong probe c2_p02 answered home instead of Osaka. The c2 snapshot contains no Osaka/trip-until-October-15 line even though the checkpoint is October 9, before expiry. This is evidence of missing travel in that snapshot; attribution to planner, editing or the new prompt requires further audit. The result is not a global improvement (r502 was 27/28), and different replay seeds prevent a controlled superiority claim. Do not claim expiry correctness merely from the later absence of a travel line.

No more paid runs started. Next work: trace missing c2 travel and s15 planner/editor history offline; do not loosen validators or rewrite old results. All development/judge/demo estimates including interrupted runs now USD 4.8850545, not an invoice. Full human-run acceptance remains 0. Delivery: runs/t15/handoff_next/revise_merge_r503/delivery.json.


### Additional ReviseMerge development regression

A fixed-code r504 batch completed both development dialogues: 28/28 probes on dev_001 and 26/28 on dev_002, with 215 and 214 responses respectively. All 19 dev_001 session maintenance steps completed; dev_002 had two final maintenance rejections (s07 and s11) despite completing the 17-session harness. The latter exposed unresolved project-identity and schedule-scope checks; its first checkpoint missed the email-format exception and retained an old residence. The two users were previously exposed to development work, with dev_001 used to revise the prompts. These observations do not establish general superiority, independent validation or non-inferiority. Configured uncached batch cost was USD1.8982926; all observed development/judge/demo costs including prior interrupted runs total USD6.8876487, not an invoice. Formal protocol and complete-run human review remain pending.


### Complete original-evidence candidate run (negative development result)

A separate opt-in candidate added user-original evidence to planning/editing/validation. After an externally interrupted r506 (cause unconfirmed), a fresh r507 retained the same code/data and acceptance goals and completed all 17 sessions and 28 probes: 9/28 correct, 286 responses, configured uncached cost USD2.0748501. Fourteen session-maintenance attempts ended in rejection; the last committed cursor remained 4, and every post-s04 snapshot equaled s04. The run therefore passed execution completeness but failed target regression. Guard conflicts about whether assistant-delivered plans were durable user facts, combined with whole-batch rollback, prevented later updates. Successful isolated stage diagnostics had not predicted full-history behavior. R506 and r507 jointly consumed USD2.7063399/410 observed responses within the USD4/700 authorization. All tracked development/judge/demo estimates now total USD11.4060024, not an invoice. This candidate is not established as a replacement method; no independent semantic or formal-test acceptance is claimed.
