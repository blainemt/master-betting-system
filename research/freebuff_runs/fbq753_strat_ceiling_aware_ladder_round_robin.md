# FBQ-753: Ceiling-aware ladders and round-robins

**Verdict: NO EDGE.** H1 (soft ceiling penalty beats hard veto for ladders) and H2 (round-robin beats a mega combo) are not supported by the data. Predictive gains over the market and parent are not significant after BH/Holm. Ladder ROI at 10+ legs is degenerate (almost no all-hit tickets), so ladder-level payout comparisons are **INCONCLUSIVE**. DEPLOYABLE FIX is not met because no predictive or risk improvement survives multiplicity correction.

Script: `research/freebuff_runs/fbq753_strat_ceiling_aware_ladder_round_robin.py`
Metrics: `research/freebuff_runs/fbq753_strat_ceiling_aware_ladder_round_robin.json`
OOS preds: `research/freebuff_runs/fbq753_strat_ceiling_aware_ladder_round_robin_preds.csv` (97,610 rows; p_model, p_market, outcome, date, gid, fold, side)

## Hypotheses

- **H1 (soft ceiling penalty > hard veto across 10/15/20/25-leg ladders): not supported.** The soft penalty's ceiling coefficient is small (F1 -0.124, F2 -0.096, standardized), and its Brier/log-loss gain over the parent proxy is about 1e-6, with CIs straddling zero. Ladder tickets at N>=10 almost never hit: 39/36 tickets at N=10 and 10/5 at N=15 in F1/F2, with zero all-hit outcomes. N=20 and N=25 had no eligible tickets. Payout comparisons between soft and hard arms are therefore not informative.
- **H2 (round-robin recovers value when one leg fails vs mega combo): not supported.** On 135/141 pooled 6-leg days, the soft-penalty RR loses less than the mega combo in F1 (RR -14.3% vs mega +17.4%, so RR is worse) and F2 (RR -22.0% vs mega -3.8%, so RR is worse). The one-failure days are rare (F1 soft 9, F2 soft 12) and show RR payouts of +1.94 and +1.88 per dollar vs -1.0 for the mega, which is a mechanical effect of one leg dropping out. The "significant" F2 RR-vs-mega result for the hard arm (+0.294, CI [0.000, 0.666], BH q=0) is an artifact: the mega-6 arm had zero all-hit days in F2, so its ROI is exactly -1.0 and any RR payout registers as a gain. It is not an edge.

## Data and coverage

- **Historical (F1/F2):** `fs_parlay_legs.parquet`, NBA `consensus_main` only (147,886 rows). `translated_main_fair` (631k rows) is excluded. Spread proxy |ask-fair| <= 0.05. Feature-complete and ask-valid filters leave 143,134 rows. The base table has zero DNP rows (min never 0 or null), so DNP exclusion removed 0 rows by construction.
- **F1:** train 2023-24 (45,524 rows), test 2024-25 (50,135 rows, 162 ET dates, 439 games). **F2:** train 2023-24 + 2024-25 (95,659 rows), test 2025-26 (47,475 rows, 161 dates, 435 games). Gid overlap between train and test is zero.
- **Fees:** exact `ceil(7*p*(1-p))/100`, applied to ask per leg. Combo price = product of effective leg prices (ask + fee); this is an approximation (see limitations).
- **F3 (Dec-2026 real Kalshi):** `quote_time_log` pregame, ask-valid, spread <= 0.05, last snapshot before tip, joined to `results.jsonl` (finalized yes/no). ET slate dates via `America/New_York` from `game_start_utc`. 28,072 legs, 17 ET dates (2026-12-03..12-25), 5,320 games. Gate (>=15 dates and >=23k legs) passes. This is fewer dates than the parent's 25 because of the pregame snapshot and spread filters.
- **Maker:** no maker ROI or EDGE claim. `research/strategy_lab/shadow_quotes.db` is 0 bytes. `shadow_sim.parquet` has only 10 ET dates, and the maker simulator was not run.
- **Archived RFQ combos:** `data/real_kalshi_combos.jsonl` (1,926 lines). The 732 settled rows carry only ticker, won, and revenue; there is no ticket id, contracts, cost, fees, or placement time, so combo ROI cannot be rebuilt. Benchmark = INCONCLUSIVE.

## Predictive results (NBA real-vig, clustered 95% bootstrap, B=400)

Brier and log-loss are on all test rows. "Market" = `consensus_main` fair. "Parent" = offset logit on market with base features (is_NO, opportunity-stability proxy min_sd/min_mean, pct_min20). "Soft" = parent + ceiling-margin features.

| Fold | Metric | Market | Parent | Soft | Soft - Market (gid CI) | Soft - Parent | Parent - Market (gid CI) |
|---|---|---|---|---|---|---|---|
| F1 | Brier | 0.245013 | 0.244812 | 0.244811 | -0.000201 [-0.000451, +0.000073], q=0.26 | -1e-6 [-0.000089, +0.000107], q=0.95 | -0.000201 [-0.000452, +0.000067], q=0.26 |
| F1 | Log-loss | 0.682994 | 0.682581 | 0.682572 | -0.000422 [-0.001002, +0.000120], q=0.22 | -9e-6 [-0.000220, +0.000184], q=0.95 | -0.000413 [-0.000932, +0.000093], q=0.22 |
| F2 | Brier | 0.245600 | 0.245347 | 0.245339 | -0.000261 [-0.000520, -0.000028], p=0.035, q=0.18, Holm=0.88 | -8e-6 [-0.000097, +0.000070], q=0.95 | -0.000253 [-0.000508, +0.000011], q=0.21 |
| F2 | Log-loss | 0.684260 | 0.683743 | 0.683728 | -0.000532 [-0.001054, -0.000025], p=0.045, q=0.18, Holm=0.88 | -1.4e-5 [-0.000175, +0.000169], q=0.95 | -0.000518 [-0.001044, -0.000038], q=0.18 |

Reading: the parent improves on the market in F2 (log-loss p=0.03 unadjusted). The ceiling features add essentially nothing over the parent (soft - parent is ~0 in both folds). The improvement is from the is_NO and opportunity-stability terms, not the ceiling mechanism. None of these survives BH (min q=0.18) or Holm (min 0.81).

## Execution results

**F3 Kalshi (Dec-2026, real asks and mids, 28,072 legs, 17 ET dates):**
- Model vs Kalshi mid: Brier 0.139488 (model) vs 0.135285 (mid). dBrier = +0.00420, 95% gid CI [+0.00297, +0.00523]. The live model is **worse** than the mid.
- Flat taker on every eligible leg (no selection, diagnostic only): ROI = **-9.44%**, date CI [-11.35%, -7.52%], gid CI [-10.90%, -7.99%].
- F3 ceiling features, ladders, and round-robins were not run. `quote_time_log` has no per-player trailing-stat history, so the ceiling variables cannot be built for Dec-2026. F3 ceiling = INCONCLUSIVE.

**Historical ladders (1 leg per game, mpg=1, real asks, fees):** no tickets at any N. Only 1 leg per game is available on most dates (about 2.7 games per test date in `consensus_main`).

**Historical ladders (up to 3 distinct-player legs per game, mpg=3, product-of-asks price):**

| Fold | Arm | N=10 tickets (ROI, hit rate) | N=15 tickets | N=20 / N=25 |
|---|---|---|---|---|
| F1 | market_rank | 39 (-100%, 0%) | 10 (-100%, 0%) | 0 |
| F1 | parent_rank | 39 (-100%, 0%) | 10 (-100%, 0%) | 0 |
| F1 | hard_veto_parent | 39 (-100%, 0%) | 10 (-100%, 0%) | 0 |
| F1 | soft_penalty | 39 (-100%, 0%) | 10 (-100%, 0%) | 0 |
| F2 | market_rank | 36 (-100%, 0%) | 5 (-100%, 0%) | 0 |
| F2 | parent_rank | 36 (-100%, 0%) | 5 (-100%, 0%) | 0 |
| F2 | hard_veto_parent | 36 (-100%, 0%) | 5 (-100%, 0%) | 0 |
| F2 | soft_penalty | 36 (-100%, 0%) | 5 (-100%, 0%) | 0 |

Stakes: $1 per ticket, so the N=10 total dollars risked are 39 (F1) and 36 (F2), all lost. Staged vs fixed bankroll (`stage = 1 + max(0, cum profit)`) gives identical results here, so the staged-ladder hypothesis has no test power on this sample.

Round-robin (6-leg pool, 5-of-6 combos at 1/6 stake each, vs mega 6-leg at $1):

| Fold | Arm | RR ROI | Mega ROI | Days | One-leg-fail days (RR avg vs mega) |
|---|---|---|---|---|---|
| F1 | soft_penalty | -14.3% | +17.4% | 135 | 9 (+1.94 vs -1.00) |
| F1 | hard_veto_parent | +30.6% | +169.1% | 135 | 1 (+34.72 vs -1.00) |
| F2 | soft_penalty | -22.0% | -3.8% | 141 | 12 (+1.88 vs -1.00) |
| F2 | hard_veto_parent | -70.6% | -100.0% | 141 | 3 (+12.82 vs -1.00) |

The mega ROI values are driven by a handful of all-hit days, so the bootstrap CIs are very wide. These are not edge estimates.

## Multiplicity

BH/Holm are applied to the 28 non-degenerate tests (predictive comparisons, plus two RR-vs-mega comparisons). Degenerate ladder tests (ROI = -1.0 with zero variance) are excluded from inference. Minimum BH q across the family = 0.18 for the calibration tests and 0.0 for the RR-hard artifact (flagged above). No calibration comparison reaches q <= 0.05.

## Verdict gate

- **EDGE:** fails. No OOS Brier or log-loss improvement over both parent and market survives BH (F1 q>=0.21; F2 q=0.18). Fee-adjusted ROI is negative or degenerate on every arm. 50-bet minimum is not met for N>=10 (at most 39 tickets per fold).
- **DEPLOYABLE FIX:** fails. No significant predictive or risk improvement after correction. Soft-vs-hard ladder payout comparison is not decidable (zero hits).
- **INCONCLUSIVE:** applies to the ladder ROI arms at N>=10, the F3 ceiling/ladder arms (ceiling features unavailable), and the archived-RFQ benchmark.
- **Final: NO EDGE.** Expected-value evidence is negative (F3 flat taker -9.4%) and the mechanism (ceiling penalty) carries no measurable predictive value over the parent.

## Limitations and gaps (stated, not hidden)

1. **Feature discovery:** this study built two new derived variables (ceiling margin z and opportunity-stability min_sd/min_mean) from existing parquet fields. PBP-derived variables (rotation, shot geometry, fatigue) were not built. The spec asked for at least two new PBP-based candidates; this is not met.
2. **Coverage:** NBA `consensus_main` covers only about 2.7 games per test date (about 35% of NBA games), so one-leg-per-game ladders of 10+ legs cannot form. Multi-leg tickets use up to 3 distinct-player legs per game.
3. **Combo price:** the ticket price is the product of effective leg prices. For same-game legs this ignores correlation (SGP pricing), so ladder ROI is approximate and not a valid SGP baseline. Only cross-game results would be price-valid, and those are too sparse. The archived RFQ fills could not be used (see above).
4. **Maker:** no maker claim. `shadow_quotes.db` is empty; the maker adverse-selection simulator was not run.
5. **F3 breadth:** 17 ET dates (the parent reported 25 under a different snapshot filter). The gate passes at 15, but the window is short. No ceiling features, no F3 ladders.
6. **Read-only compliance:** no SQLite files were opened. `data/real_kalshi_combos.jsonl` was read, not edited. No bets or API calls. No secrets read. Outputs are new files only. The script refuses to write over any git-tracked path.

## Reproduce

`python3 research/freebuff_runs/fbq753_strat_ceiling_aware_ladder_round_robin.py` (about 20 s, local NumPy/pandas only). Seeded (RNG seed 753).
