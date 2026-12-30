# [Failover] Rerouted nightly_instruction_review-20261229-0300

Original Claude job id: nightly_instruction_review-20261229-0300

# [Failover] [Paused-routine offload] Nightly instruction review 2026-12-29 0300 PT

Original Claude job id: LLMR-nightly_instruction_review-20261229-0300

Nightly instruction review. Compare Blaine's standing orders and runbook against what the research fleet actually did in the last 24 hours (logs, STATUS files, reports, open items). List contradictions, stale or duplicated instructions, instructions that caused stalls, and missing guardrails. For each, quote the instruction, cite the evidence file, and propose exact replacement wording. Output is a proposal list only; do not edit any instruction file.

HARD RULES (non-negotiable): research / analysis / prep / coordination ONLY. Never place, create, accept or modify any live Kalshi order, RFQ or Dabble slip. Never edit live model or production code (game_model.py, picks.py, placers, recorders). Never send any external message. Never open, read, copy or query data/master.db, data/pm.db, data/snapshots.db, any -wal/-shm file, or the app on port 8787; do not open any SQLite database at all. Use only derived files on disk (markdown, JSON, CSV, parquet, logs). Never read credential files, print environment variables or secrets. Never restart or kill processes. Never git push or commit. Evaluation data must be dated on or before 2026-12-26 for any backtest; later dates are forward/holdout and may be described only from already-written grading reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs. Stakes in dollars. Nothing here goes live without Blaine's explicit yes. Include near-miss lines and the inverse side of each line (a line that barely hit means the opposite side would have easily hit). Flag anything that looks like a false positive rather than trusting it.

Reference inputs (read-only):
- BLAINE_STANDING_ORDERS.md
- CLAUDE_TWIN_RUNBOOK.md
- research/chief_of_staff/OPEN_ITEMS.md
- research/ops/INSTRUCTION_AUDIT_2026-11-25.md
- research/dreamer/BLAINE_CLONE_LOG.md

Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write your markdown report to research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-nightly_instruction_review-20261229-0300.md


Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write the report as outputs/llmr_nightly_instruction_review-20261229-0300.md in your working directory.
