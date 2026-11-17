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
