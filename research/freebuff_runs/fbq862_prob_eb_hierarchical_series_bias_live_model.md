# FBQ-862 — Empirical-Bayes hierarchical model_p bias by series x price band (Dec-2026 live model)

Generated: 2026-12-28T02:12:30.462952+00:00. Research only. Read-only parquet/jsonl inputs (no SQLite opened or written); no bets, RFQs, trading APIs, recorder/live-model/daemon changes, secrets, or git push. All new files are inside `research/freebuff_runs/`.

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: moderate-high for NO EDGE on the veto-map/process-fix claim over this Dec-2026 window (8 test ET dates < 15-date EDGE gate, 10 train ET dates; cell-level train->test net-edge correlation is negative); low for generalization to 2027 without a longer panel.
- **Strongest counterargument first:** The veto map only removes losses and cannot create edge; it also fails its own OOS test: the primary EB 'clearly negative' rule vetoes 85.3% of test entries and its price-matched placebo shows the flagged cells are no worse (actually slightly better) than same-ask random entries, while kept ROI is worse than no veto.
- **Why NO EDGE / no deployable fix:** model_p is biased high versus outcomes across almost every series and price band on the train split (global bias -6.05 pp; 59/71 tested ask-band cells and 8/8 series have negative raw bias), so the bias does **not** concentrate in a few cells: 89.5% of train entries sit in cells with a 95% upper bound below zero. The primary OOS veto rule does not beat a price-matched placebo (delta -22.3 dollars, z -1.07, p 0.859); kept-subset ROI is worse than no veto (-4.78% vs -4.55%). No EB veto rule survives BH/Holm (best ask-band rule min p=0.0033, family q=0.062; global Holm 0.75); feature calibration has 0/12 BH/Holm hits; EB debiasing beats raw model_p but is worse than Kalshi mid/ask/close. Secondary feature-veto tails show 3/12 family-BH/Holm hits (selection-gap low, depth-imbalance low, rest-advantage high) and global-BH hits, but 0 survives global Holm across the full pre-specified ledger (min global Holm 0.0622611732429873) and kept-subset ROI stays negative; this is a process lead only, not a deployable fix.
- **Fixed split:** train 2026-12-03..2026-12-12 (33709 entries, 10 ET dates, 470 games); test 2026-12-13..2026-12-25 (25724 entries, 8 ET dates, 273 games); train/test game overlap = 0. Test ET dates = 8 < 15, so the EDGE gate is unreachable by construction in this window.
- **Baseline test (real Kalshi ask, exact taker fee, one contract):** n=25724, hit rate 42.38%, mean model_p 48.76%, mean ask 42.94%, mean fee 1.46 c/contract, realized net edge -2.02 c/contract, **ROI -4.55%**; game-clustered 95% CI [-7.13%, -2.17%], ET-date-clustered 95% CI [-6.14%, -2.83%].
- **EDGE gate checks:** oos_roi_positive=False; game_clustered_ci_lb_gt_0=False; date_clustered_ci_lb_gt_0=False; n_bets_ge_50=True; test_et_dates_ge_15=False; any_veto_rule_survives_bh_and_holm_positive=False; model_beats_mid_brier_and_logloss=False; model_beats_market_close_brier_and_logloss=False; calibration_fix_beats_mid_brier_and_logloss=False; calibration_fix_beats_close_brier_and_logloss=False.

## 1. Data audit and guardrails

- **Verified row counts (read-only parquet):** kalshi_pregame_snapshots=3,028,906; book_game_snapshots_dec=1,515,041; sharp_event_odds=5,442,994; nba_games=3,904; nhl_games=4,547; nfl_games=1,127; nba_box_player_games=6,579; nhl_box_player_games=17,712; results.jsonl=31,540 lines; quote_time_log=565 files / 3,259,282 metadata rows; shadow_sim=9,989 rows / 10 dates.
- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = 1,293,346 pregame quote rows, 20 ET dates (2026-12-03..2026-12-25), 60,470 settled ticker-sides, 30,235 tickers; PASS=True. Entry panel = 159,398 entries / 18 ET dates / 8 series. Model-positive `model_p > real Kalshi ask` = 59,433 entries / 22,672 tickers / 18 dates (matches XRES-043 n=59,433).
- **Guardrails:** `translated_main_fair` rows used = 0 (model_source contains 'translated' = 0); real Kalshi bid/ask only; exact taker fee via `frozen_evaluator.taker_fee(1, ask)`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date from `game_start_utc` -> America/New_York (panel field `slate_et`); Nov 28-29 rows used = 0; no SQLite opened/written; no maker-ROI claim (shadow_sim is proxy only; shadow_quotes.db 0 bytes); no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.
- **Prior-season split note:** the Dec-2026 Kalshi quote panel is the only local panel with served `model_p` + settled outcomes; the prior-season batch19 tables lack `model_p`/outcomes, so the feasible chronological split is the fixed Dec-2026 train/test stated above (no prior-season fitting).

## 2. Methods

- **Universe:** served model_p > real Kalshi ask at entry (naive pre-fee model-positive), spread <= 0.05, pregame, ask in (0,1), settled yes/no; one entry per (ticker, side, horizon stratum) from the XRES-037 panel (horizons 180/90/60/30/15 min). Profit per contract = hit - ask - fee; ROI = sum(profit)/sum(ask+fee). Fees exact Kalshi taker ceil(0.07*p*(1-p)*100)/100.
- **Hierarchical Beta-binomial EB:** for each cell c=(series x 10c ask price band) on train dates, y_c ~ Binomial(n_c, theta_c), raw bias b_c = y_c/n_c - mean(model_p)_c with sampling variance v_c = pbar(1-pbar)/n_c. Level 1 shrinks raw series bias to the global pooled bias mu0 using DerSimonian-Laird tau^2; level 2 shrinks each cell bias to its shrunk series bias using within-series DL tau^2. Posterior means use Beta-binomial prior centering pi_c = pbar_c + B_series with prior strength kappa_c = pi(1-pi)/tau_c^2 - 1; cell shrunken bias = theta_c - pbar_c; 95% credible interval uses posterior sd combining cell sampling variance and shrunk series uncertainty. A cell is 'clearly negative' if the 95% upper bound < 0 and n_train >= 30. `edge_shrunk` = shrunk theta - cell mean (ask+fee). Sensitivity: series x model_p 10c bands.
- **OOS veto rule:** cells flagged on train are vetoed on test. Loss avoided = -sum(net) over vetoed entries (dollars per 1-contract position). **Price-matched placebo:** stratified random-subset expectation using the same exact ask-cent (primary) or ask-band (sensitivity) counts as the vetoed set, with hypergeometric variance; z and one-sided p test whether vetoed entries lose more than same-price random entries (higher loss avoided = better veto). Game- and ET-date-cluster bootstrap (B=1000) for ROI and primary-rule delta.
- **Per-cell placebo:** every tested train cell is compared OOS to the rest of the same ask band (price-matched), z-test on mean net edge; BH and Holm applied across all cells.
- **Calibration check:** train EB cell/series/global/band bias corrections applied to test model_p; Brier and log-loss compared to raw model_p, Kalshi mid, ask, and last-pregame Kalshi mid/ask close; paired deltas with date- and game-cluster t p-values (p_used = max).
- **Feature discovery:** candidate variables from local games/box tables (strictly prior games only, merge_asof with allow_exact_matches=False) and entry-snapshot microstructure: team rest days, rest differential, player trailing 5-game stat residual vs line, NBA trailing 3-vs-10 minute trend, depth imbalance log((bid_size+1)/(ask_size+1)), selection gap model_p - ask. Strict expanding walk-forward by ET date (initial train Dec 3-12; test dates predicted from all prior dates), logistic regression baseline logit(mid)+logit(model_p) vs +feature, paired Brier/log-loss deltas with date/game-cluster t; plus feature-tail veto cells vs exact-ask-cent placebo. BH and Holm across every tested cell/rule/feature.
- **Multiplicity:** global ledger of every formal test (bias cells, cell OOS placebos, veto rules, calibration comparisons, feature calibration/veto cells) with BH and Holm p-values globally and by family.

## 3. EB bias map (train 2026-12-03..2026-12-12)

- **Global:** pooled bias (hit - model_p) = -6.05 pp over n=33,709; tau_series = 2.46 pp.
- **Concentration:** 59/71 tested ask-band cells clearly negative; these hold 89.5% of train entries; series raw bias range [-14.94, -1.96] pp; 8/8 series negative. Model_p-band sensitivity: 54/66 cells clearly negative holding 88.6% of train entries. Bias is pervasive, not concentrated in a few cells.

**Series-level EB (ask-band model; pooled train):**

| Series | n_train | hit | mean model_p | raw bias pp | shrunk bias pp | 95% CI pp | shrunk edge c |
|---|---:|---:|---:|---:|---:|---|---:|
| KXNCAAMBGAME | 562 | 45.37% | 60.31% | -14.94 | -11.20 | [-13.56, -8.85] | -3.41 |
| KXNCAAMBSPREAD | 6,821 | 50.86% | 59.46% | -8.60 | -8.46 | [-9.56, -7.36] | -1.94 |
| KXNCAAMBTOTAL | 7,281 | 45.42% | 53.15% | -7.73 | -7.64 | [-8.72, -6.55] | -3.85 |
| KXNHLPTS | 4,112 | 72.69% | 78.14% | -5.46 | -5.50 | [-6.67, -4.33] | -2.71 |
| KXNBAPTS | 3,920 | 37.58% | 42.53% | -4.96 | -5.05 | [-6.47, -3.64] | -1.57 |
| KXNBAREB | 4,193 | 38.73% | 42.97% | -4.24 | -4.39 | [-5.76, -3.02] | -1.67 |
| KXNBA3PT | 3,831 | 41.82% | 45.76% | -3.94 | -4.14 | [-5.57, -2.71] | -1.96 |
| KXNBAAST | 2,989 | 35.03% | 36.98% | -1.96 | -2.39 | [-3.94, -0.84] | 1.01 |

**Worst 15 tested cells (series x ask band, train n>=30, sorted by shrunken bias):**

| Series | Ask band | n_train | pbar | mean ask | raw bias pp | shrunk bias pp | 95% CI pp | shrunk edge c | clearly neg |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| KXNCAAMBGAME | 0.5-0.6 | 53 | 75.05% | 54.38% | -54.29 | -45.22 | [-54.43, -36.01] | -26.55 | True |
| KXNCAAMBSPREAD | 0.5-0.6 | 358 | 76.22% | 55.11% | -25.66 | -23.81 | [-27.75, -19.88] | -4.70 | True |
| KXNCAAMBGAME | 0.2-0.3 | 30 | 26.84% | 22.57% | -26.84 | -23.67 | [-36.31, -11.02] | -21.39 | True |
| KXNCAAMBSPREAD | 0.3-0.4 | 86 | 62.77% | 34.69% | -31.38 | -23.05 | [-29.57, -16.53] | 3.04 | True |
| KXNCAAMBSPREAD | 0.4-0.5 | 174 | 75.12% | 44.89% | -21.09 | -18.55 | [-23.69, -13.41] | 9.68 | True |
| KXNCAAMBTOTAL | 0.5-0.6 | 205 | 74.61% | 55.25% | -25.34 | -18.33 | [-21.96, -14.71] | -0.97 | True |
| KXNCAAMBGAME | 0.8-0.9 | 71 | 90.96% | 84.48% | -14.90 | -14.46 | [-20.35, -8.58] | -9.24 | True |
| KXNCAAMBTOTAL | 0.4-0.5 | 54 | 73.38% | 45.59% | -28.93 | -13.66 | [-17.09, -10.24] | 12.12 | True |
| KXNHLPTS | 0.6-0.7 | 463 | 73.23% | 65.56% | -15.13 | -13.24 | [-16.49, -9.99] | -7.58 | True |
| KXNCAAMBSPREAD | 0.6-0.7 | 554 | 78.23% | 64.76% | -13.25 | -12.91 | [-16.11, -9.72] | -1.45 | True |
| KXNCAAMBTOTAL | 0.3-0.4 | 46 | 39.30% | 32.74% | -26.26 | -12.47 | [-16.21, -8.72] | -7.90 | True |
| KXNCAAMBGAME | 0.0-0.1 | 108 | 11.37% | 4.46% | -11.37 | -11.37 | [-17.36, -5.38] | -5.46 | True |
| KXNCAAMBTOTAL | 0.2-0.3 | 750 | 27.01% | 23.43% | -10.87 | -10.51 | [-13.33, -7.69] | -8.93 | True |
| KXNBAREB | 0.3-0.4 | 239 | 38.27% | 32.12% | -14.42 | -10.23 | [-13.87, -6.60] | -6.08 | True |
| KXNHLPTS | 0.3-0.4 | 55 | 33.34% | 31.42% | -18.80 | -10.11 | [-14.49, -5.72] | -10.18 | True |

**Train->test cell persistence:** Pearson correlation of train vs test cell mean net edge = -0.107 (ask bands, 66 cells); raw bias correlation = 0.513; model_p-band net-edge correlation = -0.219 (60 cells). The bias ranking persists moderately (positive correlation) but the economically relevant net-edge ranking is negative: cells with larger negative model bias often have lower asks, so bias alone does not translate into worse OOS net edge and a train-fitted bias veto is anti-persistent on P&L in this window.

## 4. OOS veto rule vs price-matched placebo (test 2026-12-13..2026-12-25)

**Primary pre-specified rule R1 (veto train cells with 95% EB upper bound < 0, n_train>=30; ask bands):**

- Flagged cells: 59; test entries vetoed: 21,969 (85.4%); kept: 3,755.
- Vetoed mean net edge: -1.94 c/contract; baseline test ROI -4.55% -> kept-subset ROI -4.78% (improvement -0.23 pp).
- Loss avoided actual = $426.22 vs exact-ask-cent price-matched placebo $448.51; delta = $-22.29, z = -1.07, one-sided p = 0.859 (fails: vetoed cells are not worse than same-price random).
- Cluster bootstrap delta (actual - placebo) by game: 95% CI [-94.29, 49.89], one-sided p=0.742; by ET date: [-56.53, 13.95], one-sided p=0.893.
- Kept-subset ROI clustered 95% CI: game [-8.56%, -0.99%], date [-9.10%, -2.31%]. Baseline ROI CI: game [-7.13%, -2.17%], date [-6.14%, -2.83%].

**Full ask-band veto rule grid (all compared to exact ask-cent price-matched placebo; p one-sided for higher loss avoided = better veto):**

| Rule | cells | n_test_veto | share | veto net c | kept ROI | baseline ROI | ROI impr pp | actual avoid $ | placebo avoid $ | delta $ | z | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1_clear_neg_bias | 59 | 21,969 | 85.4% | -1.94 | -4.78% | -4.55% | -0.23 | 426.2 | 448.5 | -22.3 | -1.07 | 0.859 |
| R2_shrunk_edge_neg | 54 | 21,746 | 84.5% | -2.03 | -3.94% | -4.55% | +0.62 | 440.5 | 460.4 | -20.0 | -0.93 | 0.823 |
| R3_raw_train_edge_neg | 53 | 20,554 | 79.9% | -1.93 | -4.15% | -4.55% | +0.40 | 396.1 | 446.0 | -49.9 | -2.17 | 0.985 |
| R_bhat_lt_-02pp | 62 | 22,394 | 87.1% | -2.17 | -1.59% | -4.55% | +2.96 | 486.2 | 464.8 | 21.3 | 1.22 | 0.112 |
| R_bhat_lt_-04pp | 47 | 14,879 | 57.8% | -1.85 | -4.45% | -4.55% | +0.10 | 275.2 | 327.4 | -52.1 | -2.15 | 0.984 |
| R_bhat_lt_-06pp | 30 | 6,680 | 26.0% | -0.24 | -5.93% | -4.55% | -1.38 | 16.1 | 95.4 | -79.3 | -3.41 | 1.000 |
| R_bhat_lt_-08pp | 21 | 2,824 | 11.0% | 1.09 | -5.59% | -4.55% | -1.04 | -30.8 | 14.2 | -45.0 | -2.71 | 0.997 |
| R_edge_lt_-01c | 45 | 18,526 | 72.0% | -1.99 | -3.80% | -4.55% | +0.75 | 369.2 | 423.6 | -54.4 | -2.20 | 0.986 |
| R_edge_lt_-02c | 32 | 9,949 | 38.7% | -1.09 | -6.21% | -4.55% | -1.65 | 108.8 | 180.0 | -71.2 | -2.78 | 0.997 |
| R_edge_lt_-03c | 25 | 6,141 | 23.9% | -1.29 | -5.24% | -4.55% | -0.68 | 79.3 | 119.1 | -39.8 | -1.74 | 0.959 |
| R_edge_lt_-04c | 17 | 2,515 | 9.8% | 0.09 | -5.15% | -4.55% | -0.60 | -2.3 | 43.7 | -46.0 | -2.64 | 0.996 |
| R_pneg_ge_0.975 | 59 | 21,969 | 85.4% | -1.94 | -4.78% | -4.55% | -0.23 | 426.2 | 448.5 | -22.3 | -1.07 | 0.859 |
| R_worst5_bhat | 5 | 409 | 1.6% | -0.77 | -4.61% | -4.55% | -0.06 | 3.1 | -16.8 | 19.9 | 2.72 | 0.003 |
| R_worst5_edge | 5 | 300 | 1.2% | -0.02 | -4.59% | -4.55% | -0.04 | 0.1 | 11.2 | -11.1 | -1.65 | 0.950 |
| R_worst10_bhat | 10 | 1,122 | 4.4% | 2.15 | -5.05% | -4.55% | -0.50 | -24.2 | -26.2 | 2.0 | 0.19 | 0.426 |
| R_worst10_edge | 10 | 756 | 2.9% | -1.75 | -4.54% | -4.55% | +0.02 | 13.2 | 27.6 | -14.4 | -1.39 | 0.917 |
| R_worst20_bhat | 20 | 2,776 | 10.8% | 1.16 | -5.59% | -4.55% | -1.04 | -32.3 | 13.8 | -46.1 | -2.77 | 0.997 |
| R_worst20_edge | 20 | 3,992 | 15.5% | -1.07 | -4.92% | -4.55% | -0.36 | 42.8 | 77.5 | -34.6 | -1.69 | 0.954 |
| R_series_clear_neg_bias | 8 | 25,724 | 100.0% | -2.02 | NA | -4.55% | NA | 519.9 | 519.9 | 0.0 | NA | NA |
| R_series_bias_lt_-5pp | 5 | 13,229 | 51.4% | -0.97 | -8.12% | -4.55% | -3.57 | 128.6 | 228.3 | -99.7 | -3.58 | 1.000 |

**Model_p-band sensitivity (primary and key rules):**

| Rule | cells | n_test_veto | share | veto net c | kept ROI | baseline ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| R1_clear_neg_bias | 54 | 21,693 | 84.3% | -2.04 | -5.85% | -4.55% | 443.3 | 421.5 | 21.8 | 1.11 | 0.133 |
| R2_shrunk_edge_neg | 52 | 21,309 | 82.8% | -1.88 | -6.84% | -4.55% | 399.8 | 400.5 | -0.6 | -0.03 | 0.512 |
| R3_raw_train_edge_neg | 49 | 20,508 | 79.7% | -1.98 | -4.49% | -4.55% | 405.6 | 404.8 | 0.8 | 0.03 | 0.487 |
| R_bhat_lt_-06pp | 25 | 8,212 | 31.9% | -1.55 | -5.41% | -4.55% | 127.6 | 140.8 | -13.2 | -0.51 | 0.696 |
| R_bhat_lt_-08pp | 17 | 4,670 | 18.2% | 0.56 | -6.02% | -4.55% | -26.1 | 68.6 | -94.7 | -4.13 | 1.000 |
| R_edge_lt_-02c | 35 | 11,257 | 43.8% | -2.07 | -4.24% | -4.55% | 232.9 | 242.2 | -9.3 | -0.33 | 0.630 |

**Best nominal rule in the grid:** R_worst5_bhat (ask_band), p=0.003, delta=$19.9. Ask-band rule family: 0/19 BH q<=0.05 and 0/19 Holm p<=0.05; model-band rule family: 0/19 BH and 0/19 Holm. Global ledger BH/Holm hits (134/93) are dominated by the descriptive train bias-cell tests and per-cell OOS placebo tests, not by any train-fitted veto rule.

**Per-cell OOS vs price-matched rest-of-band placebo (top/bottom cells):**

- Tested cells (n_train>=30 & n_test>=20): 66; cells nominally worse than price-matched rest-of-band at p<=0.05: 14; family BH q<=0.05: 7/66, family Holm p<=0.05: 4/66. These are post-hoc OOS cell screens, not train-fitted veto cells (only a minority overlap the train 'clearly negative' flags; e.g., KXNBAPTS 0.6-0.7 and KXNBAAST 0.2-0.3 were flagged, while KXNHLPTS 0.0-0.1 (n=31) and KXNHLPTS 0.1-0.2 were not), and selecting them from test outcomes is lookahead; they do not rescue the train-fitted veto map.

| Series | Ask band | n_test | test net c | price-matched rest c | test bias pp | shrunken train bias pp | z | p(worse) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| KXNHLPTS | 0.0-0.1 | 31 | -7.52 | -1.71 | -7.24 | -0.62 | -13.04 | 0.000 |
| KXNBAPTS | 0.6-0.7 | 286 | -12.85 | 0.46 | -20.62 | -4.51 | -4.20 | 0.000 |
| KXNBAAST | 0.2-0.3 | 603 | -10.20 | -3.72 | -14.19 | -2.66 | -3.88 | 0.000 |
| KXNBAAST | 0.0-0.1 | 772 | -3.77 | -1.30 | -5.70 | -3.20 | -3.20 | 0.001 |
| KXNBA3PT | 0.7-0.8 | 511 | -5.95 | 0.31 | -7.88 | -2.35 | -2.87 | 0.002 |
| KXNCAAMBSPREAD | 0.9-1.0 | 788 | -3.72 | -0.50 | -5.27 | -1.79 | -2.77 | 0.003 |
| KXNHLPTS | 0.1-0.2 | 54 | -11.31 | -2.13 | -12.77 | -5.26 | -2.76 | 0.003 |
| KXNCAAMBSPREAD | 0.4-0.5 | 131 | -0.24 | 13.92 | -25.59 | -18.55 | -2.30 | 0.011 |
| KXNCAAMBSPREAD | 0.5-0.6 | 217 | -0.94 | 7.83 | -20.85 | -23.81 | -2.15 | 0.016 |
| KXNBAAST | 0.9-1.0 | 99 | -9.02 | -1.28 | -9.48 | -0.02 | -2.06 | 0.020 |
| KXNBA3PT | 0.6-0.7 | 230 | -7.14 | -0.82 | -12.77 | -5.42 | -1.85 | 0.032 |
| KXNBAREB | 0.1-0.2 | 1,245 | -3.68 | -1.82 | -7.39 | -3.88 | -1.81 | 0.035 |

And the nominally best (least-losing) cells OOS:

| Series | Ask band | n_test | test net c | price-matched rest c | z | p(worse) |
|---|---|---:|---:|---:|---:|---:|
| KXNBAREB | 0.3-0.4 | 128 | 5.51 | -8.21 | 2.92 | 0.998 |
| KXNCAAMBTOTAL | 0.9-1.0 | 555 | 1.05 | -2.49 | 3.08 | 0.999 |
| KXNHLPTS | 0.8-0.9 | 334 | 3.80 | -2.56 | 3.54 | 1.000 |
| KXNBAPTS | 0.2-0.3 | 940 | -0.53 | -6.31 | 3.57 | 1.000 |
| KXNHLPTS | 0.7-0.8 | 173 | 13.77 | -1.68 | 6.52 | 1.000 |
| KXNCAAMBGAME | 0.8-0.9 | 22 | 13.00 | -2.04 | 16.73 | 1.000 |

## 5. Calibration / debias check (OOS test)

| Probability | Brier | Log-loss | mean p |
|---|---:|---:|---:|
| model_p | 0.13775 | 0.44340 | 48.76% |
| mid | 0.13220 | 0.42372 | 42.10% |
| ask | 0.13219 | 0.42387 | 42.94% |
| mid_close | 0.13174 | 0.42244 | 42.16% |
| ask_close | 0.13197 | 0.42339 | 43.22% |
| global EB | 0.13366 | 0.43084 | 42.75% |
| series EB | 0.13391 | 0.43061 | 43.45% |
| band EB | 0.13323 | 0.42849 | 42.85% |
| series x band EB | 0.13388 | 0.42992 | 43.71% |

Paired OOS deltas (positive = candidate better; p_used = max of ET-date and game-cluster t p-values):

| Candidate | Baseline | Metric | n | mean delta | CI date | p_date | p_game | p_used |
|---|---|---|---:|---:|---|---:|---:|---:|
| p_global_eb | p_model | brier | 25,724 | 0.004086 | [-0.001608, 0.009781] | 0.134 | 0.001 | 0.134 |
| p_global_eb | p_model | log_loss | 25,724 | 0.012556 | [-0.007130, 0.032242] | 0.175 | 0.027 | 0.175 |
| p_series_eb | p_model | brier | 25,724 | 0.003840 | [0.000940, 0.006740] | 0.017 | 0.021 | 0.021 |
| p_series_eb | p_model | log_loss | 25,724 | 0.012789 | [0.001895, 0.023682] | 0.027 | 0.080 | 0.080 |
| p_band_eb | p_model | brier | 25,724 | 0.004518 | [-0.000909, 0.009945] | 0.090 | 0.009 | 0.090 |
| p_band_eb | p_model | log_loss | 25,724 | 0.014905 | [-0.002573, 0.032383] | 0.084 | 0.012 | 0.084 |
| p_cell_eb | p_model | brier | 25,724 | 0.003874 | [0.000652, 0.007096] | 0.025 | 0.173 | 0.173 |
| p_cell_eb | p_model | log_loss | 25,724 | 0.013477 | [0.002596, 0.024358] | 0.022 | 0.106 | 0.106 |
| p_cell_eb | p_band_eb | brier | 25,724 | -0.000644 | [-0.003279, 0.001991] | 0.582 | 0.666 | 0.666 |
| p_cell_eb | p_band_eb | log_loss | 25,724 | -0.001428 | [-0.009831, 0.006976] | 0.700 | 0.679 | 0.700 |
| p_cell_eb | p_mid | brier | 25,724 | -0.001677 | [-0.006148, 0.002793] | 0.404 | 0.341 | 0.404 |
| p_cell_eb | p_mid | log_loss | 25,724 | -0.006203 | [-0.019934, 0.007528] | 0.321 | 0.182 | 0.321 |
| p_cell_eb | p_mid_close | brier | 25,724 | -0.002131 | [-0.006456, 0.002194] | 0.282 | 0.231 | 0.282 |
| p_cell_eb | p_mid_close | log_loss | 25,724 | -0.007479 | [-0.020271, 0.005313] | 0.209 | 0.112 | 0.209 |
| p_cell_eb | p_ask | brier | 25,724 | -0.001684 | [-0.005703, 0.002336] | 0.355 | 0.340 | 0.355 |
| p_cell_eb | p_ask | log_loss | 25,724 | -0.006052 | [-0.018135, 0.006031] | 0.275 | 0.199 | 0.275 |
| p_global_eb | p_mid | brier | 25,724 | -0.001465 | [-0.003643, 0.000713] | 0.156 | 0.415 | 0.415 |
| p_global_eb | p_mid | log_loss | 25,724 | -0.007124 | [-0.012364, -0.001884] | 0.015 | 0.140 | 0.140 |
| p_model | p_mid | brier | 25,724 | -0.005551 | [-0.012950, 0.001847] | 0.119 | 0.035 | 0.119 |
| p_model | p_mid | log_loss | 25,724 | -0.019680 | [-0.042774, 0.003414] | 0.084 | 0.026 | 0.084 |
| p_model | p_mid_close | brier | 25,724 | -0.006005 | [-0.013341, 0.001332] | 0.094 | 0.023 | 0.094 |
| p_model | p_mid_close | log_loss | 25,724 | -0.020956 | [-0.043420, 0.001507] | 0.063 | 0.018 | 0.063 |
| p_mid | p_mid_close | brier | 25,724 | -0.000453 | [-0.000961, 0.000054] | 0.073 | 0.033 | 0.073 |
| p_mid | p_mid_close | log_loss | 25,724 | -0.001276 | [-0.002767, 0.000215] | 0.083 | 0.048 | 0.083 |

EB bias correction strongly improves on raw model_p (re-anchoring toward the market), but the corrected probability is still worse than Kalshi mid, ask and last-pregame mid close on Brier/log-loss; calibration-debias family has 0/24 BH or Holm hits (min p_used=0.021, min family q=0.251), and the market mid already dominates the served model. No calibration fix beats the market price.

## 6. Shadow_sim proxy check (descriptive only)

- PROXY ONLY: 10 ET dates (<15), shadow_quotes.db 0 bytes; no maker ROI claim; descriptive only. Rows=9,989, ET dates=10; all-rows hit=50.57% vs model_p=50.48% (bias +0.09 pp); model-positive subset n=4,047, hit=46.18% vs model_p=54.65% (bias -8.47 pp), mean ask=47.18%, mean net at ask=-2.58 c/contract. The full shadow panel is near-calibrated in level, but conditioning on model_p > ask selects overconfident rows: the pervasive bias in the model-positive universe is a selection/winner's-curse effect, not only a level miscalibration. Proxy only (10 dates <15; shadow_quotes.db 0 bytes); no maker-ROI claim.

## 7. Feature discovery (new candidate variables, strict WF + BH/Holm)

| Feature | Definition | Non-null % | Train non-null | Test non-null |
|---|---|---:|---:|---:|
| team_rest_days | schedule/fatigue: days since team's previous game (games table, strictly prior) | 62.3% | 19,045 | 17,987 |
| rest_adv | schedule/fatigue: team rest days minus opponent rest days (games table) | 60.4% | 18,139 | 17,748 |
| trail_resid | opportunity quality: trailing 5-game stat mean minus current line (box player games, strictly prior) | 61.9% | 18,858 | 17,905 |
| player_min_trend | coach/rotation: trailing 3-game minutes minus trailing 10-game minutes (NBA box) | 53.4% | 14,764 | 16,973 |
| depth_imb_log | market microstructure: log((bid_size+1)/(ask_size+1)) at entry snapshot | 100.0% | 33,709 | 25,724 |
| selection_gap | market microstructure: model_p - real Kalshi ask at entry | 100.0% | 33,709 | 25,724 |

**Walk-forward calibration (expanding by ET date; baseline logit(mid)+logit(model_p); positive delta = feature improves):**

| Feature | n_oos | dates | Brier base | Brier +feat | delta Brier | p_used Brier | delta logloss | p_used logloss |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| team_rest_days | 17,987 | 8 | 0.13346 | 0.13350 | -0.000034 | 0.788 | -0.000071 | 0.858 |
| rest_adv | 17,748 | 8 | 0.13410 | 0.13410 | 0.000002 | 0.972 | -0.000004 | 0.984 |
| trail_resid | 17,905 | 8 | 0.13369 | 0.13371 | -0.000021 | 0.265 | -0.000070 | 0.271 |
| player_min_trend | 16,973 | 8 | 0.13511 | 0.13515 | -0.000041 | 0.796 | -0.000104 | 0.827 |
| depth_imb_log | 25,724 | 8 | 0.13208 | 0.13207 | 0.000002 | 0.978 | 0.000015 | 0.942 |
| selection_gap | 25,724 | 8 | 0.13208 | 0.13210 | -0.000028 | 0.606 | -0.000081 | 0.546 |

**Feature-tail veto cells (price-matched exact ask-cent placebo, test):**

| Feature | Tail | threshold | n_flag | share | flag net c | flag ROI | kept ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| team_rest_days | low | 2.000 | 14,118 | 78.5% | -2.10 | -5.16% | -10.97% | 297.0 | 361.8 | -64.8 | -3.26 | 0.999 |
| team_rest_days | high | 4.000 | 166 | 0.9% | 5.60 | 11.67% | -6.57% | -9.3 | 3.5 | -12.8 | -2.71 | 0.997 |
| rest_adv | low | -1.000 | 3,716 | 20.9% | 0.80 | 1.89% | -9.31% | -29.7 | 93.0 | -122.7 | -6.21 | 1.000 |
| rest_adv | high | 1.000 | 4,373 | 24.6% | -4.12 | -10.11% | -5.73% | 180.2 | 117.7 | 62.5 | 3.00 | 0.001 |
| trail_resid | low | -2.500 | 5,182 | 28.9% | -1.75 | -4.37% | -7.37% | 90.9 | 115.6 | -24.6 | -1.25 | 0.894 |
| trail_resid | high | 1.700 | 4,226 | 23.6% | -3.32 | -9.40% | -5.76% | 140.4 | 116.8 | 23.6 | 1.17 | 0.121 |
| player_min_trend | low | -1.250 | 3,768 | 22.2% | -2.36 | -5.89% | -8.30% | 89.0 | 120.0 | -31.0 | -1.57 | 0.941 |
| player_min_trend | high | 1.917 | 4,438 | 26.1% | -2.22 | -5.54% | -8.57% | 98.7 | 124.0 | -25.3 | -1.21 | 0.887 |
| depth_imb_log | low | -2.282 | 6,067 | 23.6% | -3.38 | -9.06% | -3.44% | 205.1 | 130.0 | 75.1 | 3.13 | 0.001 |
| depth_imb_log | high | 2.900 | 5,333 | 20.7% | -1.87 | -3.76% | -4.79% | 99.8 | 111.7 | -12.0 | -0.51 | 0.693 |
| selection_gap | low | 0.012 | 4,735 | 18.4% | -3.63 | -8.03% | -3.75% | 171.7 | 101.3 | 70.5 | 3.49 | 0.000 |
| selection_gap | high | 0.082 | 6,156 | 23.9% | -0.16 | -0.34% | -5.93% | 9.6 | 81.8 | -72.2 | -3.21 | 0.999 |

Selection-gap low tail cluster checks: delta vs exact-ask-cent placebo by game 95% CI [-8.94, 138.22], one-sided p=0.040; by ET date [3.21, 147.08], one-sided p=0.021; kept ROI -3.75% with game CI [-6.81%, -0.74%], date CI [-5.69%, -1.76%].

**Feature multiplicity summary:** walk-forward calibration: 0/12 BH or Holm hits. Feature-tail veto loss avoidance: 3/12 survive family BH and family Holm and global BH, but 0/12 survive global Holm across the full 349-test ledger (min global Holm 0.0623). The family-level hits are: selection_gap|low (n=4735, flag net -3.63c, kept ROI -3.75%, p=0.0002, family q=0.0029, family Holm=0.0029, global q=0.0009, global Holm=0.0623); depth_imb_log|low (n=6067, flag net -3.38c, kept ROI -3.44%, p=0.0009, family q=0.0053, family Holm=0.0097, global q=0.0029, global Holm=0.2147); rest_adv|high (n=4373, flag net -4.12c, kept ROI -5.73%, p=0.0013, family q=0.0053, family Holm=0.0133, global q=0.0042, global Holm=0.3183). These are secondary feature signals, not the EB series x band map; the kept subset still loses money and the test window has only 8 ET dates (<15), so this is reported as a process lead only and not promoted to DEPLOYABLE FIX.
Causal/prior-only box joins are restricted to NBA/NHL coverage; NCAAB series have no local box/PBP table (0% coverage for box features), so box features are tested on NBA/NHL rows only.

## 8. Multiplicity ledger

- Global formal tests: 349; BH q<=0.05 hits: 134; Holm p<=0.05 hits: 93.

| Family | tests | BH<=0.05 | Holm<=0.05 | min p | min q_BH | min p_Holm |
|---|---:|---:|---:|---:|---:|---:|
| bias_cell_train_askband | 71 | 62 | 52 | 0.0000 | 0.0000 | 0.0000 |
| bias_cell_train_modelband | 66 | 55 | 44 | 0.0000 | 0.0000 | 0.0000 |
| calibration_debias | 24 | 0 | 0 | 0.0208 | 0.2511 | 0.4981 |
| cell_oos_vs_price_matched_askband | 66 | 7 | 4 | 0.0000 | 0.0000 | 0.0000 |
| cell_oos_vs_price_matched_modelband | 60 | 10 | 9 | 0.0000 | 0.0000 | 0.0000 |
| feature_calibration | 12 | 0 | 0 | 0.2654 | 0.9835 | 1.0000 |
| feature_veto | 12 | 3 | 3 | 0.0002 | 0.0029 | 0.0029 |
| veto_rules_askband | 19 | 0 | 0 | 0.0033 | 0.0623 | 0.0623 |
| veto_rules_modelband | 19 | 0 | 0 | 0.0268 | 0.5086 | 0.5086 |

## 9. Verification hooks

- **frozen_evaluator.py** eval on OOS model_p taker table at real ask (stake=contract, taker, --no-log): rc=0; metrics n=25724, brier_model=0.1377492394967108, brier_market=0.1321914243508008, log_loss=0.44339952186342857, roi_post_fee=-0.04552116365521096, brier_skill_vs_market=-0.04204368909106426.
- **blind_recompute.py**: rc=0, result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.04204368909106426 (counts/Brier/log-loss/ROI reproduce; model does not beat the real ask on Brier -> REPRO_OK_NO_EDGE).

## 10. Interpretation, recommendation, and hygiene

- **Interpretation:** XRES-043's diagnosis is confirmed and sharpened. In the model-positive universe (`model_p > ask`), the served model_p is overconfident by a large, pervasive margin across every series and most price bands. The hierarchical EB map shrinks cell noise, but while raw bias ranks persist moderately train->test (r=0.51), the net-edge ranking is negative (r=-0.11) because cell asks differ; the primary veto rule does not beat a same-price random veto, and no EB veto rule/threshold survives BH/Holm.
- **Counterargument handled:** If one believed bias concentrated in a few series/bands, a targeted veto should beat a price-matched placebo. It does not: the map flags ~85% of entries and the kept subset is not improved relative to no veto; stricter thresholds (e.g., shrunk bias < -6pp) actually select cells that perform *better* than same-price average OOS (anti-persistent).
- **Recommendation:** do not deploy a series x band veto map from this Dec-2026 window. Keep the parent XRES-043 recommendation (taker baseline at real ask is negative; the market price, not served model_p, should be anchor). Revisit with a longer multi-month panel (test ET dates >= 15) and frozen cell definitions; until then further cell-veto tuning is fitting noise.
- **Artifacts/hygiene:** script `research/freebuff_runs/fbq862_prob_eb_hierarchical_series_bias_live_model.py`; compact JSON `fbq862_prob_eb_hierarchical_series_bias_live_model.json`; report `fbq862_prob_eb_hierarchical_series_bias_live_model.md`; OOS preds CSV kept=False (verdict not EDGE/DEPLOYABLE FIX; temporary preds and fbq862_work deleted after frozen_evaluator/blind_recompute); no existing git-tracked report overwritten; no SQLite opened/written; no bets/RFQs/trading APIs/secrets/live wiring; no git commit/push.
