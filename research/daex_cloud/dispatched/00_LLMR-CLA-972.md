# [Failover] Rerouted CLA-972

Original Claude job id: CLA-972

# [Failover] Walk-Forward Validation: Follow-through on report: CLA-943 — Walk-Forward Validation: the GB-145 "Findings" (pass 4): forward price test on the Dec 27–30 fills (pass 4)

Original Claude job id: CLA-972

Follow-up pass 4: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-943 — Walk-Forward Validation: the GB-145 "Findings" (pass 4): forward price test on the Dec 27–30 fills. Run a chronological walk-forward validation of this topic using files on disk (parquet/CSV/JSON/markdown only). Measure whether it improves realized hit rate and calibration of 90%+ legs, protected floors, NO ceilings and tail-total boosters. Report bucket tables, sample sizes and a promote/reject verdict. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria. Heavy-compute routing (Dec 29 2026, 11:23 PM PT): Runpod first until its usage/credit is exhausted, then Agent37 only. Current provider: agent37. Use bash /workspace/master-betting/research/model_researcher/cos108_offload.sh submit for heavy compute only where this brief's existing permissions allow it; never run heavy compute locally.

Reference inputs (read-only):
- research/claude_architect/reports/cla-943_walk_forward_validation_findings.md

Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

Deliverable: write your markdown report to research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-972.md


Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write the report as outputs/llmr_cla-972.md in your working directory.
