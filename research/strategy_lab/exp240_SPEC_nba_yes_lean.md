# Exp 240 SPEC (number claimed 10:01 AM PT Dec 9 2026 via claim_exp.py; hash-locked in exp240_SHA256.txt BEFORE scoring): IDEA-310 NBA YES lean split-sample holdout + V-310a NHL low-rung YES
Paper only, read-only. Script exp240_nba_yes_lean.py (`extract_nhl`, `prewarm`, `score`). Outputs exp240_nba_yes_lean_results.json/.md. Data files written by this experiment stay untracked (size > 5 MB rule) with sha256 recorded in exp240_SHA256.txt.
## Data
NBA: exp239_data/neartip6h_nba.json (Exp 239 extract: last snapshot per ticker with 0 < lead <= 6h, series KXNBA3PT/PTS/REB/AST, Oct 21-Dec 1 starts, read-only). NHL (V-310a): same query shape on data/snapshots.db (mode=ro) for league nhl, series KXNHLPTS and KXNHLSOG, same window; if a series has no rows in the window it is reported as no data (the SOG ladder is not in kalshi_ladder_snapshot in Oct 21-Dec 1 per the Exp 239 series census; confirmed by the extract).
Settlement: exp229/exp230 caches + shared pools/results_public_cache.jsonl. Missing results are fetched by `prewarm` (public GETs, high cap; the 400-GET cap in the settle helper means unsettled legs are NOT void). Only Kalshi 'scalar' results are dropped (counted).
## Hypothesis, stated before any result is computed
YES legs on NBA rebounds, assists, points and threes over-hit the mid: hit minus mid > 0. (It came from pooled Exp 239 data, which makes pooled numbers in-sample; the halves below are the check.)
## Definitions
Unit leg = (ticker, side=yes); 0 < yes bid < yes ask < 1; mid = (ask+bid)/2 in [.80,.99); stat in {points, rebounds, assists, threes}. Date = PT date of tip. H1 = Oct 21-Nov 10, H2 = Nov 11-Dec 1. Rung = last dash field of the ticker (an integer). Position: LOWEST = leg rung equals the minimum rung over all tickers in the extract for that (series, event, player code) (any price); HIGHER = others. hit minus mid (pp) and e at the ask after fees = y - a - .07a(1-a) (cents), game- and date-clustered bootstrap 95% CIs (2000 draws, seed 20261209). Every row prints date_min/date_max/n_days/n; n_days < 14 = TOO SHORT.
## Cells (all counted in m)
NBA pooled 4 stats: ALL, H1, H2 (3). Per stat x {ALL,H1,H2} (12). Pooled by position {LOWEST,HIGHER} x {ALL,H1,H2} (6). Per stat x position, ALL only (8). V-310a NHL: for each of KXNHLPTS and KXNHLSOG, {LOWEST,HIGHER} x {ALL,H1,H2} (12, empty cells counted).
## Verdict (locked)
PASS (NBA YES holds) iff pooled NBA YES hit-minus-mid point estimate > 0 in BOTH H1 and H2 AND the H2 CI lower bound > 0 on both game- and date-clustered CIs. Otherwise NOT SUPPORTED. If PASS: write exp240_forward.py (freeze --date D / score) with a paper 10-50x ticket arm built from frozen legs; if not PASS: freeze nothing. V-310a (NHL low-rung YES) uses the same rule, descriptive only (no freeze either way).
## m
Start 4,018. Cells counted by the script registry.
