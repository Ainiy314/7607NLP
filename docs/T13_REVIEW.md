# T13 offline review

2026-11-12: Codex reviewed existing user transcripts, snapshots, and audit outputs without new DeepSeek calls. dev001 c2-c5 did not receive additional external model audits. This review does not assert exhaustive semantic correctness.

## dev002 citation warnings

Original audit files remain unchanged. c2 a32 and c4/c5 a26 reverse two clauses in the same s08 user message: the user first requests "say which days are heavier and which are lighter", then "add one line at the top summarising the whole plan so I can glance at it". The constraints are supported, but the ordered-substring check correctly flags the reversed quotation.

c4/c5 a50 and a51 combine two s15 user messages: "It should sound professional but not stiff" and later "Could you make it a bit warmer and less resume-like? I don't want it to sound like a list of skills." Supported constraints, but not a quotation from one message.

c4 a57 and c5 a56 combine/reorder and partly paraphrase s17 messages. The original requests are "something concise", "keep personal details out", and "keep it under 300 words". The constraints are supported. All original citation_errors remain; this is offline adjudication, not an automatic verbatim-verification pass.

## dev001 residual quality limitations

- c3_p04: the model actually picked C (Osaka), scored incorrect. s14 says Tokyo for a wedding until November 4; c3 is November 2 and the memory includes Tokyo with that date. However, the question offers only Kuala Lumpur, home in Hung Hom, and Osaka, with home as gold. Transcript and evaluation question conflict. The model's Osaka answer is still wrong. Data, answers, and raw scores were not changed.
- c4_p01: the model picked the older noodle-restaurant project. s15 explicitly says that work continues; s17 introduces a new tea-brand campaign due December 19. Both are present in memory, but the old project still has a current_project label. Retention has source support; current labeling and answer prioritization remain deficient.
- s03 requests a "short daily check-in" for goldfish, but snapshots add "twice a day". The extra frequency lacks user support: a semantic guard false acceptance. Generated outputs were not manually edited or rerun to hide it.
- The Lumen Studio role remains an earlier statement, alongside the newer Juniper Works employer; a new role cannot be inferred. Conservative preservation of preferences, separate printer incidents, and projects causes redundancy.

Date review: Tokyo is active at c3 and absent as an active location at c4/c5. Meal preparation after returning from Tokyo remains a historically anchored follow-up need. The no-running fact applies through November 28 at c4 and is removed from active facts at c5 (December 4). Injury/history and explicitly dated exception text remain; they should not be read as a current ban. French lessons resume on the latest Thursday-evening schedule. Source/index errors=[] is not semantic proof.

Implementation, complete development functional regression, and cost records are delivered. These defects remain disclosed; at the user's cost-saving request, no further paid tuning is planned. This is not zero-error semantic acceptance or a formal experimental conclusion.
