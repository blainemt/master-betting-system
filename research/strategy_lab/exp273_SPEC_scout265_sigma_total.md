# Exp 273 — Scout #265 (CBB total sigma vs total level) on Kalshi ladders — exploratory spec (NOT a formal prereg)
Claimed via claim_exp.py (owner routine-2026-12-09-1753). PAPER, read-only; public Kalshi GETs only for settlement.

Claim (scout-2026-12-09-265): CBB total residual sd does not reliably scale with the closing total (2024-25 rose 15.3->17.4 by quintile; 2026+ flat).
Kalshi implication tested: IF the Kalshi CBB total ladder prices a wider sd in high-total games while the realized sd is flat, then far NO rungs in
high-T games are underpriced (NO wins more), so far-NO e(high-T tercile) - e(low-T tercile) > 0. If Kalshi already prices flat sd, expect ~0.

Data: research/strategy_lab/exp267_data/ladders.json (Exp 267 build: latest recorder run 0-3h before tip, fit_total normal fit T, sd), events with a
'total' fit, tip date 2026-12-01..2026-12-08 (Dec 9 excluded: unsettled). No SBR tag restriction (all fitted games).
Legs: NO side of every rung with |X - T| >= 8 (both tails). ask_no = 1 - yes_bid. e = y_no - ask_no - 0.07*ask_no*(1-ask_no). y from Kalshi
settlement only (settle_status load_known + public GET via settle_status.settle_status, no 400 cap); unsettled/unfinalized/scalar legs EXCLUDED and
counted, never void.
Terciles: T_fit terciles over the analysis games (games with >= 1 settled far leg). LOW = bottom, HIGH = top.

Cells (m = 6):
 P1 PRIMARY: far-NO e HIGH minus LOW, all legs, game-cluster bootstrap 4000 (seed 20261209), 95% CI.
 P2: same, one leg per game (rung with smallest |X-T| >= 8, ties -> above).
 P3: above-T tail only HIGH-LOW.  P4: below-T tail only HIGH-LOW.
 D1: Kalshi fitted sd OLS slope on T_fit (per game), bootstrap CI (does Kalshi scale sigma with T?).
 D2: realized |final - T_fit| -> realized sd HIGH minus LOW tercile (final scores from data/cbb/games.parquet via game_id), bootstrap CI.
 B1 (book replication, newest season): data/cbb/closing_lines.parquet season 2027 explicit_close, one book per game (priority min, then DraftKings),
    residual = final total - close total; residual sd top quintile minus bottom quintile of close total, bootstrap CI. (Reported as descriptive alongside;
    counted in m.)
Decision (one look, n_days < 14 -> at best a LEAD, never a winner):
 KILL iff P1 point <= 0. LEAD iff P1 CI lower > 0 AND P2 same sign. Otherwise INCONCLUSIVE. No forward ledger unless LEAD and a V-308a spec curve passes.
Strongest counterargument (before running): 8 dates of Dec data, ~300 games; terciles of T in CBB are confounded with pace/tempo and early-season
uncertainty; Kalshi fitted sd may be noisy (few rungs). Expect wide CIs.
