# FBQ-1001: Quote freshness and liquidity behind losing Kalshi-versus-book divergences

**Study ID:** `fbq1001_env_quote_freshness_thin_liquid_divergence`  
**Date:** 2026-12-30  
**Verdict:** **NO EDGE**  
**Confidence:** High that the preregistered Dec-2026 Kalshi-panel primary gate fails (both synchronized and stale positive divergences lose after exact taker fees, and no cell passes BH/Holm). Moderate on cross-season generalization because prior-season mapped Kalshi real-quote game folds do not exist. H3 and multi-season Kalshi walk-forward are **INCONCLUSIVE**.

## Strongest counterargument (addressed first)

**Counterargument:** even synchronized multi-book divergences are likely smaller than the ask spread plus fees. **Result: supported.** In the primary panel, synchronized positive divergences averaged +0.0140 probability points against an average real Kalshi ask of 0.7685; pre-fee ROI was already -1.71%, and the exact taker fee pushed post-fee ROI to -3.77%. The Kalshi mid also beat the fitted model and book fair on Brier and log-loss. The data are consistent with the apparent divergence being mostly Kalshi being right (or a spread/fee artifact) rather than a stale-book discount.

## Data, alignment and compliance

- **Primary real Kalshi quotes:** `research/model_continuous/quote_time_log/log/*.parquet` (pregame, `ask_valid`, real ask/bid, game markets moneyline/spread/total), mapped through FBQ-988 strict `kalshi_book_event_map_strict.parquet`. **F3 gate: PASS.** 654 files, 3,837,618 total rows; 2,392,962 pregame valid game-market rows over 29 ET dates (2026-12-03 to 2026-12-31); 16,308 game-market tickers overlap `results.jsonl` tickers (38,257 results tickers).
- **Book fair:** FBQ-988 real-vig multi-book tables `book_game_main_h2h/spread/total.parquet`, retaining vig and `n_books`; spread/total at Kalshi threshold using normal sigmas calibrated on pre-2026-07 `hist_games`. No synthetic `fair==ask` rows; no `translated_main_fair` used.
- **Entry alignment:** entry E = game start (UTC converted to America/New_York ET slate date) minus 60 minutes; only latest Kalshi quote and book consensus snapshot with timestamp <= E used. No UTC date-string slicing; no Nov 28-29, 2026 fitting.
- **Panel:** 26,994 rows, 13,703 eligible (ask 0.50-0.99, spread<=0.05, |offset_std|<=2.0, settled hit/miss only), 2,893 positive divergences, 23 ET dates (Dec 3-26 2026), 1,287 games. Sports: {'NBA': 14434, 'NCAAB': 5378, 'NHL': 3858, 'NFL': 3324}. Freshness counts: {'SYNC': 17448, 'STALE': 8363, 'INTERMEDIATE': 1183}.
- **Freshness definitions (preregistered):** SYNCHRONIZED = max(k_age, b_age) <= 60 min AND n_books >= 5; STALE = max_age > 120 min; INTERMEDIATE otherwise. Book-stale and Kalshi-stale subcategories as preregistered.
- **Pricing:** real Kalshi asks; exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract; plain dollars; void/DNP/push excluded.
- **Fixed split:** Kalshi real game quotes exist only Dec-2026 (2026-27 season), so prior-season mapped Kalshi game folds are unavailable -> multi-season Kalshi walk-forward **INCONCLUSIVE**. Fitted model/feature discovery: train Dec 3-10 (n=3,640, 8 ET dates) -> test Dec 11-26 (n=10,063, 15 ET dates), zero game overlap. Multi-season book-side walk-forward on `fs_parlay_legs` real-vig rows (NBA `consensus_main`, NFL/NHL `book_contract`; `ask != fair` verified; main line `alt_dist==0`): 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26.
- **Read-only / scope:** no writes to SQLite databases, recorders, live models, port 8787, or other studies; no secrets printed; no git commit/push; no append to `MASTER_FINDINGS.md`. CoS-064 G1/G2/G3 obeyed (no synthetic-ask ROI; ET joins and full F3 coverage; no maker-ROI claim because shadow data have no NFL rows).

## H1 primary results (full Dec 2026 panel, real Kalshi asks, post-fee)

| Cell | n / dates / games | Hit | Avg ask | Mean div | ROI pre-fee | ROI post-fee | Date-cluster 95% CI | Game-cluster 95% CI | p (ROI<=0) | Move to close (date CI) | Placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P1_SYNC_DIVPOS | 1639 / 20 / 433 | 75.5% | 0.7685 | +0.0140 | -1.71% | **-3.77%** | [-8.17%, +0.73%] | [-8.68%, +0.77%] | 0.955 | 0.00064 ([-0.00053, +0.00190]) | 0.193 |
| P2_STALE_DIVPOS | 1153 / 22 / 296 | 71.3% | 0.7263 | +0.0216 | -1.85% | **-4.20%** | [-10.81%, +2.33%] | [-11.45%, +2.86%] | 0.901 | -0.00073 ([-0.00265, +0.00076]) | 0.689 |

- **P1 minus P2:** ROI difference +0.43pp (date CI [-8.76%, +8.79%], p=0.452; game CI [-8.88%, +10.34%], p=0.476). Movement difference 0.00137 (date CI [-0.00063, +0.00361]; game CI [-0.00058, +0.00338]). Direction is sync-better than stale, but tiny and statistically indistinguishable from zero.
- **OOS test-only canonical `frozen_evaluator` (test Dec 11-26, p_market=ask, game clusters):** P1 n=1291 / 340 games, ROI pre -3.52%, post **-5.50%**, game-cluster 95% CI [-11.38%, +0.52%], p=0.960; P2 n=725 / 185 games, ROI pre 2.23%, post **-0.16%**, game-cluster 95% CI [-9.04%, +8.28%], p=0.499; all eligible test n=10063, ROI post -2.43%, game-cluster 95% CI [-4.14%, -0.54%].
- **Per-sport H1:** 
| Sport | Sync n / dates | Sync ROI post | Sync date 95% CI | Stale n / dates | Stale ROI post | Stale date 95% CI |
|---|---|---|---|---|---|---|
| NBA | 487 / 13 | -7.61% | [-17.94%, +1.04%] | 589 / 16 | -4.99% | [-18.18%, +5.41%] |
| NHL | 279 / 17 | 0.31% | [-9.41%, +6.63%] | 427 / 17 | -3.72% | [-9.07%, +1.96%] |
| NFL | 371 / 10 | -5.00% | [-14.71%, +9.35%] | 41 / 2 | 10.85% | [+2.95%, +14.68%] |
| NCAAB | 502 / 6 | -1.67% | [-14.34%, +5.20%] | 96 / 4 | -7.68% | [-10.75%, +23.93%] |
- NFL stale is positive (+10.85%) but rests on only n=41 bets over 2 ET dates (p=0.146), so it does not replicate the hypothesis and fails the >=15-date gate. No sport shows a robust positive sync or stale cell.

### Secondary H1 splits (selected; all in multiplicity ledger)

- Age asymmetry (sync, div>0): mid bucket n=1429, ROI -2.63%; >+30 min n=210, ROI -11.87%. No profitable bucket.
- Book-stale vs Kalshi-stale: book-stale n=783, ROI -5.64% [-13.79%, +3.58%]; Kalshi-stale n=298, ROI 1.52% [-5.36%, +26.25%]. Small Kalshi-stale sample (4 dates) and not significant.
- Div<=0 comparison: sync n=7217, ROI -2.15%; stale n=3094, ROI -1.90%. All eligible: sync -2.44%, stale -2.49%. Negative across the board.
- n_books buckets (sync div>0): <=10 n=269, -8.63%; 11-19 n=779, -0.19%; >=20 n=591, -6.26%. Non-monotonic, all CIs span zero.
- Ask bands (sync div>0): 0.20-0.50 ROI -5.36%; 0.80-0.99 ROI -2.23%; |offset|<=1 ROI -6.54%. Same negative pattern for stale.

## H2: thin vs liquid markets (sync and stale, div>0, ask 0.50-0.99, spread<=0.05)

| Sport | Sync thin (n_books<=10) | Sync liquid (n_books>=20) | Stale thin | Stale liquid | Thin-minus-liquid contrast |
|---|---|---|---|---|---|
| NBA | n=70, 4.45%, date CI [-42.01%, +45.24%] | n=161, -17.73%, date CI [-39.72%, +0.60%] | n=121, -8.81%, date CI [-31.30%, +30.29%] | n=128, -2.02%, date CI [-35.70%, +19.55%] | p_date=0.081, p_game=0.149 |
| NFL | n=8, -102.15%, date CI NA | n=188, -5.64%, date CI [-18.23%, +10.15%] | n=0 | n=22, 12.96%, date CI [+2.95%, +28.57%] | p_date=1.000, p_game=1.000 |
| NHL | n=3, -11.31%, date CI NA | n=213, 0.68%, date CI [-11.28%, +8.38%] | n=16, 6.25%, date CI [-4.23%, +22.65%] | n=223, 0.83%, date CI [-8.29%, +9.90%] | not pooled/insufficient |

- Pooled sync: SYNC pooled thin n=269, -8.63% [-33.04%, +8.52%]; liquid n=591, -6.26% [-15.10%, +1.66%].
- **H2 conclusion:** No replicated thin-market edge. NBA sync thin was nominally +4.45% (n=70, 6 dates, date CI [-42.01%, +45.24%]), but the thin-minus-liquid contrast p-values were 0.081 (date) / 0.149 (game) and it does not survive multiplicity. NFL and NHL thin cells have n<50 (NFL sync thin n=8 on 1 game/1 date; NHL sync thin n=3 on 1 game/1 date), so thin-vs-liquid is underpowered for those sports.

## Calibration / model gate

Logistic model fit on Dec 3-10 (n=3,640, 8 dates) and tested on Dec 11-26 (n=10,063, 15 dates, 963 games). Test losses:

| Metric | Model | B1_market_close | Kalshi mid | Book fair |
|---|---|---|---|---|
| Brier | 0.15663 | 0.15201 | 0.15166 | 0.15225 |
| Log-loss | 0.48032 | 0.46875 | 0.46805 | 0.47026 |

- Deltas are model minus baseline (positive = model worse): Brier vs B1 +0.00462 (date CI [+0.00058, +0.01053], p_date=0.093, p_game=0.0000); Brier vs Kalshi mid +0.00497 (date CI [+0.00096, +0.01085], p_date=0.076, p_game=0.0000); log-loss vs B1 +0.01157; log-loss vs mid +0.01227.
- The model **fails** the calibration gate: it does not beat B1 or Kalshi mid on either Brier or log-loss. The Kalshi mid is the strongest probability baseline (Brier 0.15166, log-loss 0.46805), reinforcing that the observed "divergence" is not a simple mispricing signal.
- Fitted coefficients: logit(mid) 1.674, logit(book fair) -0.652, div -0.067, log1p(n_books) 0.073, log1p(k_age) -0.067, log1p(b_age) -0.069.

## Mandatory feature discovery (all candidates logged; all in BH/Holm)

- 9 Dec-panel candidates from verified local tables (walk-forward Dec 3-10 -> Dec 11-26) and 28 multi-season book-side cells across 22 unique candidates (NBA: f_rest_days, f_b2b, f_travel, f_pace, f_dvp, f_p_pf36, f_blowout_rate; NFL: f_target_share, f_route, f_snap, f_line_vs_modal; NHL: f_b2b, f_toi, f_pp_share).
- Panel candidates (incremental Brier/log-loss delta; positive = candidate worse):

| Candidate | n | Delta Brier | Delta log-loss | p_used |
|---|---|---|---|---|
| cand_n_books | 10063 | 0.000062 | 0.000319 | 0.7893 |
| cand_book_overround | 10063 | -0.000031 | -0.000038 | 0.8512 |
| cand_kalshi_oi_log | 10063 | 0.000129 | 0.000384 | 0.0124 |
| cand_kalshi_volume_log | 10063 | 0.000115 | 0.000340 | 0.0155 |
| cand_rest_diff_home_minus_away | 7354 | 0.000020 | 0.000051 | 0.2672 |
| cand_prior5_margin_diff | 7354 | 0.001276 | 0.003186 | 0.0443 |
| cand_prior5_total_sum | 7354 | -0.000025 | -0.000061 | 0.2938 |
| cand_nfl_pbp_dropbacks_diff | 1028 | -0.000535 | -0.001627 | 0.5606 |
| cand_nfl_pbp_targets_diff | 1028 | -0.000047 | -0.000136 | 0.3968 |

- Multi-season book-side candidates on `fs_parlay_legs` real-vig main-line rows: all tested candidates had **numeric-zero increments (treated as null p=1.0)** because the supplied `f_*` columns are orthogonalized/residualized against `fair`/`hit` (verified `corr(hit)` ~1e-17 and `corr(fair)` ~1e-9); `f_line_vs_modal` has no variation and is logged as skipped (p=None). No multiseason candidate improves Brier/log-loss or yields significant OOS signal.
- **Multiplicity:** 106 ledger cells total, **99 tested p-values** entering BH/Holm; **0 pass q<=0.05 and Holm<=0.05**. Smallest q=0.2449 (Holm=0.9463) at `CAL_TEST_P2_STALE_DIVPOS_brier_vs_Kalshi_mid`. The panel candidate with the smallest nominal p was `cand_kalshi_oi_log` (p=0.0124, delta Brier 0.000129 — wrong direction, worse); `cand_kalshi_volume_log` p=0.0155 also worse. Nothing survives correction, and nothing is economically meaningful.

## H3: NFL receiving-yard repeated one-sided pre-tip moves (INCONCLUSIVE)

- Audit of `prop_lines` NFL `player_reception_yds` snapshot structure by season: 2023-24 2,075 single / 336 double / **0 triple**; 2024-25 2,374 single / 7 double / **22 triple** (5 events); 2025-26 1,384 single / 135 double / **1,038 triple** (94 events, 269 players); 2026-27 absent. Triple sequences: 2024-25 22 (2 UP signals); 2025-26 1,038 (24 UP, 12 DOWN, 1,002 NONE; 970 matched outcomes; 36 signal sequences).
- Matched signal sequences are tiny: n=36 overall (2024-25: 100.00% hit vs fair 50.51%, book pre-fee ROI +84.76pp (n=2, 1 dates); 2025-26: 61.76% hit vs fair 50.71%, book pre-fee ROI +18.88pp (n=34, 21 dates)). Descriptive book pre-fee ROI is unadjusted, tiny-sample, and not a real-Kalshi OOS claim; the 2024-25 -> 2025-26 persistence test has only 2 signal sequences in the earlier season and no 2026-27 data, so **H3 is INCONCLUSIVE**. No multi-season persistence or later-season validation claim is made.
- **Maker data:** `shadow_sim` has {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564} and 0 NFL rows (dates ['2026-12-08', '2026-12-21']). Per CoS-064 G3, no NFL fill-conditional maker simulation or maker-ROI claim is made.

## Gate evaluation

| EDGE gate requirement | Result |
|---|---|
| Fee-adjusted OOS ROI at real prices > 0 | **FAIL**: P1 -3.77% full panel / -5.50% OOS test; P2 -4.20% full / -0.16% OOS test |
| Both game- and ET-date-clustered 95% CI lower bounds > 0 | **FAIL**: P1 date CI [-8.17%, +0.73%], game CI [-8.68%, +0.77%]; P2 date [-10.81%, +2.33%], game [-11.45%, +2.86%] |
| BH q <= 0.05 and Holm <= 0.05 | **FAIL**: 0/99 cells pass; smallest q=0.2449 |
| n >= 50 bets over >= 15 ET dates | **PASS** for P1 (n=1639, 20 dates; OOS test n=1291, 15 dates) and P2 (n=1153, 22 dates; test n=725, 15 dates) |
| Consistent direction across full-season folds | **INCONCLUSIVE**: no prior-season mapped Kalshi game quotes; available 2026-27 fold is negative |
| Model beats B1_market_close and Kalshi mid on Brier and log-loss | **FAIL**: model Brier 0.15663 vs B1 0.15201 / mid 0.15166; log-loss 0.48032 vs 0.46875 / 0.46805 |
| Price-matched placebo comparison | No significant edge: P1 real -3.77% vs placebo mean -4.57% (p=0.193); P2 real -4.20% vs placebo -3.65% (p=0.689) |

## Verdict, why, and next branches

**Verdict: NO EDGE.** The primary hypothesis that synchronized multi-book divergences predict closing movement and profitable post-fee returns better than stale ones is **not supported**: both P1 and P2 lose ~3.8-4.2% post-fee on the full Dec-2026 panel (P1 OOS test -5.50%), both cluster-CI lower bounds are negative, the sync-minus-stale difference is small and insignificant, the logistic model loses to B1 and Kalshi mid on Brier/log-loss, and 0 of 99 tested cells pass BH/Holm. Directionally sync is slightly better than stale (ROI ++0.43pp, movement +0.00137), which is consistent with a small adverse-selection gradient, but it is far below the spread+fee hurdle and statistically weak. H2 thin-vs-liquid is underpowered outside NBA and shows no robust edge; H3 is INCONCLUSIVE; the multi-season Kalshi walk-forward is INCONCLUSIVE.

**Why:** average divergence (+1.4c sync, +2.2c stale) is small versus the real ask spread/fee, and real Kalshi asks are already sharper than book fair (Kalshi mid has the best Brier/log-loss). The apparent discounts behind FBQ-988's losing divergences are therefore better explained by pricing noise/spread/fee and Kalshi accuracy than by exploitable stale-book pricing.

**2 next branches:**
1. Acquire >=15+ prior-season real Kalshi game quotes plus synchronized multi-book snapshots with receipt timestamps to test cross-season persistence and late-info ordering; reconstruct Kalshi quote-age asymmetry and exact alt-line book quotes.
2. Test execution/queue/maker effects only where fill-conditional shadow data exist (NBA/NHL/NCAAB) using FBQ-400 `maker_fill_simulator` on populated shadow data; separately quantify book-stale vs Kalshi-fresh receipt latency and cancellation probabilities before any maker claim.

## Artifacts and disk hygiene

- Report: `research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.md`
- Metrics JSON: `research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.json`
- Script: `research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.py` (driver orchestrating `research/freebuff_runs/fbq1001_work/*.py`)
- Compact work JSONs/scripts: `research/freebuff_runs/fbq1001_work/` (preregistration.md, panel_eval.json, feature_discovery_panel.json, feature_discovery_multiseason.json, h3_nfl_receiving.json, combined_ledger.json, f3_audit.json, frozen_*.json, and build/eval scripts)
- OOS predictions `research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence_preds.csv` were created (10,063 test rows, columns p_model, p_market, ask, outcome, et_date, game_id, fold plus diagnostic fields) and evaluated with `frozen_evaluator` (variants FBQ-1001_TEST_ALL, FBQ-1001_P1_SYNC_DIVPOS, FBQ-1001_P2_STALE_DIVPOS), then **deleted per disk hygiene** because the verdict is NO EDGE (not a certified EDGE/DEPLOYABLE FIX winner). Intermediate panel parquets were also deleted; shared input parquets and other studies' files were not touched.
- No `MASTER_FINDINGS.md` append was made (not authorized as findings owner).

## 5-line verified summary for findings owner

OOS metric (frozen_evaluator, test-only P1 SYNC div>0, p_market=real ask, exact taker fee): fee-adjusted ROI -5.50% (pre-fee -3.52%); full Dec-2026 primary P1 post-fee ROI -3.77%, P2 -4.20%.
95% CI: P1 OOS test game-cluster bootstrap [-11.38%, +0.52%]; full-panel ET-date cluster [-8.17%, +0.73%] and game-cluster [-8.68%, +0.77%].
n = 1291 OOS test bets / 15 ET dates / 340 games (full Dec panel 1639 / 20 dates / 433 games; stale full 1153 / 22 dates; test stale 725).
Verdict: NO EDGE (primary gate fails; BH/Holm 0/99 pass; model loses to B1 and Kalshi mid; H2 thin/liquid no robust edge; H3 and multi-season Kalshi folds INCONCLUSIVE; no maker claim).
Artifacts: research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.md; research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.json; research/freebuff_runs/fbq1001_env_quote_freshness_thin_liquid_divergence.py; OOS preds CSV created/evaluated then deleted per disk hygiene (NO EDGE); compact work JSONs/scripts in research/freebuff_runs/fbq1001_work/.
