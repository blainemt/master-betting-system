# [Failover] Rerouted CLA-833

Original Claude job id: CLA-833

# [Rerouted from Claude] CLA-833: Failure-Mode and Post-Mortem Review: Follow-through on report: CLA-801 — Implementation prototype: follow-through on CLA-774 (live and sharp-market integration on the CLA-729 v3 le (pass 3)

Original Claude job id: CLA-833

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-801 — Implementation prototype: follow-through on CLA-774 (live and sharp-market integration on the CLA-729 v3 leg rules), pass 3. Review settled tickets and graded legs in JSONL/CSV postmortem files for failures connected to this topic. Build two-sided counterfactuals (missed legs and passed winners) and identify fixes that would have raised ticket hit rates. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-801_implementation_prototype_follow_through_on_report_cla_774_li.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.


Deliverable: write your complete markdown report to research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-CLA-833.md (the original Claude target was research/claude_architect/reports/cla-833_failure_mode_and_post_mortem_review_follow_through_on_report.md; do not write there).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.


Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write the report as outputs/llmr_cla-833.md in your working directory.
