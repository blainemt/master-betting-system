# PREREG — CoS-094 low-count Poisson NO audit (written before scoring)

Written 2026-12-25 ~10:40 PM PT, before any hit rate was computed. Paper only, 0 live wiring.

## Context (commit 564116669 / abe6322ad)
The three Dec 25 cash-out tickets (D25W4_45_PROT MZNGRATHN, D25W4_45 E2I2NMAUR, D25W5_90PLUS PSPHSHSCH) finished 44/45, 44/45, 49/50. Each missed only Derrick Jones Jr. 3+ steals NO (KXNBASTL-26DEC25DENGSW-DENDJONES5-3, side ask 0.90, 3 steals, landed exactly on the line). model_p on that leg was the ask itself (has_model false) or null.

## Data
- Dataset A: data/real_kalshi_combos.jsonl. Latest leg_grades row per ticket. Tickets with no leg_grades row: legs from the placement row / data/real_bets file, outcomes from public Kalshi market results (GET, read-only). Legs still unfinalized in the latest leg_grades row: resolved from public Kalshi results, then from later missed_legs_final_regrade rows. Unresolved legs are dropped and counted.
- Dataset B: research/forward_tracker/log.jsonl joined to results.jsonl. Strictly pre-tip: logged_at < tip and model_generated < tip. One snapshot per (ticker, side): the last pre-tip snapshot. Side price = the logged ask/bid for that side. scalar results = void, excluded.
- No translated_main_fair rows are used.
- ET slate_date from the ticker date code (26DEC25 -> 2025-12-25). Game = event code in the ticker.

## Units
- Unique contract = (market_ticker, side). Price = median side_ask across instances (A) or the last pre-tip ask (B).
- Instance = one ticket-leg.

## Bands
[0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,0.99]; pooled >=0.85 and >=0.90 (ask < 1.00).

## Metrics
wilson 95, ET-date clustered bootstrap B=2000 (seed 94), taker fee ceil(7*ask*(1-ask))/100 per contract, net taker ROI = mean((hit - ask - fee)/(ask + fee)).

## Families
Low-count NO: KXNBASTL, KXNBABLK, KXNBASTOCK, KXNBA3PT, KXNBA3PTPROT, KXNFLTD, KXNFLREC, KXNFLRECPROT, KXNFLPASSTDS, KXNFLPASSINT, KXNHLGOAL, KXNHLPTS, KXNHLAST (plus any other low-count series found).
High-count anchors: KXNBAPTS, KXNBAREB, KXNBAAST, KXNBAPRA (+PROT), NFL yardage (KXNFLRECYDS, KXNFLRSHYDS, KXNFLPASSYDS +PROT), KXNHLSOG if present.

## Classification (fail-closed), on unique contracts, side NO, ask >= 0.85
1. QUARANTINE if n_unique < 30 or n_dates < 7 (sparse).
2. QUARANTINE if hit - mean_ask <= -0.03 and the clustered 95% upper bound of (hit - ask) < 0.
3. CAPPED if not quarantined and either the point estimate hit - ask < 0, or the clustered lower bound of hit < 0.85, or the series is a discrete single-play family (STL, BLK, STOCK, TD, GOAL, AST-NHL) — single-play families are never ALLOWED_STD.
   Cap: max 1 per ticket for single-play families, max 2 otherwise; min_ask 0.90; spread <= 0.04 where bid known; never repeat the same contract across tickets on a slate.
4. ALLOWED_STD otherwise.
Dataset A is primary (real placed legs). Dataset B is the check where the series exists.

## Counterargument test
Compare low-count NO hit - ask against high-count anchor NO hit - ask in the same bands, and measure how much of ticket busts in >=8-leg tickets come from low-count NO legs vs other legs. If low-count NO hits near its ask, the pain is stacking plus binary jumps, not miscalibration.
