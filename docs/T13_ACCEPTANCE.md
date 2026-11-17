# T13 final delivery

2026-11-12: Implementation and development functional regression complete. Further paid validation stopped at the user's request. This is not a claim of error-free semantics, formal quality acceptance, or superiority to a baseline.

| Check | Evidence | Result |
|---|---|---|
| Candidates, provenance, relations, dates, legacy import, rollback/restart, cost ledger | tests/ | Latest run: 91 passed |
| dev001: all 19 sessions and five checkpoints | runs/replay_curate_mem/dev_001/r109/result.json | All maintenance completed; 26/28 probes |
| dev002: all 17 sessions and five checkpoints | runs/replay_curate_mem/dev_002/r108/result.json | All maintenance completed; 28/28 probes |
| Source/index/cursor checks | audit.json in both final run directories | errors=[]; cursors 19/17 match archives; zero provider failures |
| External per-assertion semantic reviews | runs/semantic_replay_dev001_r109_c1_01; runs/semantic_replay_dev002_r108_c1c2_01; runs/semantic_replay_dev002_r108_c3c4c5_01 | dev001 c1 and dev002 c1-c5: issues=[]; citation warnings reviewed offline below |
| Offline transcript review and residual defects | [T13_REVIEW.md](T13_REVIEW.md) | Known semantic and answering limitations retained |
| Event scope and incident identity | runs/event_scope_01/result.json; runs/incident_adjudication_02/result.json | Correct cases accepted; incorrect rebinding/correction rejected; latter primary rejection was fault injection |

The final runs reuse real original Consolidator outputs from runs/curate_mem/dev_001/r107 and runs/curate_mem/dev_002/r105. Replay checks session/user/source correspondence and actually executes maintenance, date refresh, and answers. These are functional regressions, not fresh end-to-end benchmarks. Manifests retain source and code hashes. A subsequent narrow exception-path patch preserves accumulated semantic feedback; local tests cover it, without another paid rerun.

Implementation uses the harness single-bot archive hook without modifying cloned nanobot. The source index renders deterministic Markdown, published exactly through restricted Dream tools before semantic validation and commit. Different conditions are conservatively retained. Failure does not consume the cursor; publication is bounded to two attempts per batch. Legacy memory imports without model calls or inferred ownership. Future facts appear as upcoming; deadlines include the stated day; expired records retain provenance. Recovery provides single-process restart consistency, not concurrent atomic snapshots or power-loss durability.

CURATE_ECONOMY=1 reduces first-pass relation reasoning. Optional CURATE_GUARD_ADJUDICATOR=deepseek-v4-pro performs one independent, complete per-assertion review only after primary rejection; malformed/incomplete coverage fails closed. Both judgments and costs are retained. This configuration does not guarantee lower total cost.

Configured-price estimates for the final two runs combined: USD 1.054230 cache-adjusted, USD 1.265050 uncached. These exclude prior iterations, cached extraction, and independent audits, and are not actual account charges. In-flight request costs may be incomplete.

Known limitations include semantic guard false acceptance/rejection, redundant memory, current-project prioritization, and an unsupported goldfish-care frequency. See the review. T14, formal test-set runs, and main experiments were not started. Historical failed/402 evidence is retained; historical incomplete statuses do not override this delivery record.
