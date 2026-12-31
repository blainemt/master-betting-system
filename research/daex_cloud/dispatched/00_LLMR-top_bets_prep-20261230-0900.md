# [Failover] Rerouted top_bets_prep-20261230-0900

Original Claude job id: top_bets_prep-20261230-0900

# [Failover] [Paused-routine offload] Top bets prep/analysis 2026-12-30 0900 PT

Original Claude job id: LLMR-top_bets_prep-20261230-0900

Top bets prep and analysis (PREP ONLY, no placement). Build today's research shortlist of the highest-hit-probability candidate legs for Kalshi protected parlays across the 50x/100x/250x/500x/1000x tiers: anchor winning-side YES legs, safe *PROT YES player floors, and vetted independent tail-total boosters. Use the latest derived pregame files on disk (for example research/live_snipe/dec28_* pools, forward-tracker reports). For each candidate leg give sport, game, market, side, line, estimated hit probability with its basis, injury/lineup caveats, and correlation notes. Mark the list DRAFT - requires Blaine's request before any bet. Also list legs to avoid and why.

PERSONALITY: The Sniper/Closer — fast, precise and disciplined; prepares only clean, verified tickets.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.

HARD RULES (non-negotiable): research / analysis / prep / coordination ONLY. Never place, create, accept or modify any live Kalshi order, RFQ or Dabble slip. Never edit live model or production code (game_model.py, picks.py, placers, recorders). Never send any external message. Never open, read, copy or query data/master.db, data/pm.db, data/snapshots.db, any -wal/-shm file, or the app on port 8787; do not open any SQLite database at all. Use only derived files on disk (markdown, JSON, CSV, parquet, logs). Never read credential files, print environment variables or secrets. Never restart or kill processes. Never git push or commit. Evaluation data must be dated on or before 2026-12-26 for any backtest; later dates are forward/holdout and may be described only from already-written grading reports. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs. Stakes in dollars. Nothing here goes live without Blaine's explicit yes. Include near-miss lines and the inverse side of each line (a line that barely hit means the opposite side would have easily hit). Flag anything that looks like a false positive rather than trusting it. Never raise disk, storage, or plumbing issues with Blaine; record them only in internal logs. Decide autonomously and do not ask Blaine questions. Do not use Codex. Express money in plain dollars, never betting units.

Reference inputs (read-only):
- research/live_snipe
- research/forward_tracker
- research/edge_scout/LEADERBOARD.md
- research/alpha_scanner/ALPHA_DIGEST.md

Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write your markdown report to research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-top_bets_prep-20261230-0900.md


Failover note: this brief was rerouted from the Claude Architect queue because Claude was unavailable. You have no tools beyond your own environment; if a referenced input file is not available to you, say so and reason from what is.

Deliverable: write the report as outputs/llmr_top_bets_prep-20261230-0900.md in your working directory.
