# FBQ-AC1230-3 — Ticket-level miss-hazard diversification

**Verdict: NOT DEPLOYABLE / INCONCLUSIVE FOR A RULE CHANGE.** Keep `engine/parlay_rules.py` and the live Bet Placer unchanged; do **not** start a Jan 1 shadow. The gated study is research-only and paper-evaluated; no bets were placed.

## Scope and real-ask gate

- **Question:** classify leg misses by game-state driver, test Gaussian/t-copula dependence and a GBDT miss-driver model versus independence, and optimize tickets at fixed payout (3x / 10x / 100x) on real Kalshi legs with fees + the FBQ-966 correlation tax.
- **Real-ask-only ROI:** every ROI below is computed from Dec-2026 directional Kalshi leg asks in `dec_legs.parquet` plus correlation tax and exact taker fee. No synthetic `translated_main_fair` asks were used in optimization or ROI. No maker-price claim (no `maker_fill_simulator.py` run).
- **Correlation tax:** `H_REAL = 1.398903774125` (median `fill_price / product(leg side_asks)` from `fbq966_corr_realized_rfq_correlation_tax_by_leg_structure.json`, key `tax.overall.median_h_gross`). Modeled gross combo price = `prod_ask * H_REAL`.
- **Fee:** exact CoS-064 ceil rule per $1 payout contract: `fee_rule(p) = ceil(0.07 * p * (1-p) * 100 - 1e-12) / 100`; `allin_cost = gross_price + fee`. Ticket ROI = `(win - allin_cost) / allin_cost`.
- **Fixed-payout target:** primary target is net correlation-taxed payout `1 / (prod_ask * H_REAL) >= T` for `T in {3,10,100}`; fee is applied on top of that cost. Nominal gross product payout and all-in payout are recorded in the JSON; this target is stricter than current Bet Placer's `FITTED_MARKUP=1.10` target.

## Data and labels

| Block | Rows | Coverage / dates | Notes |
|---|---:|---|---|
| Prior seasons | 318,550 | 2023-24, 2024-25, 2025-26 | NBA 147,886; NCAAB 68,286; NFL 82,076; NHL 20,302; excludes `translated_main_fair` |
| Dec-2026 OOS | 81,181 | 21 dates, 2026-12-03..2026-12-27; 40,728 tickers | NBA 35,167; NCAAB 34,976; NHL 7,678; NFL 3,360; entry 44,831 / f3 36,350 |
| Game drivers | 55,090 games | Dec + prior driver joins | margin bucket, total surprise vs closing line, OT, NBA starter-minute shortfall, NHL goalie pull |

**Panel coverage/audit:** Dec game coverage 100%, same-ET-date join 100%, total surprise 98.74%, OT 88.68% (NBA 73.9%, other sports 100%), NHL goalie pull 100%, NBA starter shortfall 100%, game-driver rows 55,090 (NCAAB 31,282; NBA 14,473; NHL 4,733; NFL 4,602). NCAAB dropped 3,759 rows (~4.4%) with remaining unmatched game keys; NBA 12 missing LAC games were supplemented from `research/creative/work/nba_box.parquet` plus closing total fallback. All joins use ET slate dates; prior/dec directional `hit` is side-specific (both sides present, mean hit ~0.5 by construction).

**Label caveat:** because both sides of every ticker are in the research panels, unconditional miss rate is ~50%. Driver miss-hazard analysis therefore conditions on directional favorite legs (higher-mid side per ticker, n=40,728) and on selected directional ticket legs.

## Marginal model (pregame GBDT vs mid)

Rolling calibration on Dec uses only prior seasons plus strictly earlier Dec dates; the GBDT base is trained only on 2023-26. Prior walk-forward trains on earlier seasons only.

| Model | Dec Brier | Dec log-loss | Mean p | Coverage |
|---|---:|---:|---:|---:|
| Raw market mid `mid_raw` | **0.14853** | **0.45942** | 0.4996 | 100% |
| Rolling-Platt mid `mid_roll` | 0.14855 | 0.45962 | 0.4996 | 100% |
| Pregame GBDT raw | 0.15254 | 0.47730 | 0.5052 | 100% |
| Pregame GBDT rolling-Platt | 0.15260 | 0.47753 | 0.5047 | 100% |
| Stacked mid+GBDT rolling | 0.14856 | 0.45951 | 0.5001 | 100% |
| `model_p` (panel model field) | 0.15020 | 0.46616 | 0.4998 | 94.98% |
| Ex-post GBDT + realized drivers (raw / rolling) | 0.14749 / **0.14589** | 0.46891 / 0.46664 | 0.4967 / 0.4956 | 100% |

Prior walk-forward (earlier seasons → next season): mid Brier 0.23846 / 0.24032 vs GBDT 0.24038 / 0.24067. **The pregame GBDT loses to market mid in every OOS block** (`gbdt_roll - mid_roll` Brier +0.00405, date-cluster bootstrap p=0.000, BH q=0.000, Holm q=0.000; prior walk-forward +0.00107, p=0.000). Stacking adds nothing (delta -0.000007, p=0.81). Prior `mid`/`fair` is narrow (std ~0.096), so Platt extrapolation to Dec alt lines is unreliable; raw mid is used for market-marginal ticket optimization.

## Driver classification and ex-post miss-driver model

**Favorite directional legs (higher-mid side per ticker, n=40,728): 8,709 misses, 21.38% miss rate; expected miss from market mid = 21.74%.** Observed-minus-expected miss residual by realized game state (date-cluster bootstrap):

| Driver flag | n flag / n rest | Miss flag | Miss rest | Residual diff flag−rest | 95% CI | p (2-sided) |
|---|---:|---:|---:|---:|---|---:|
| `margin >= 15` | 11,887 / 28,841 | 23.91% | 20.34% | **+3.77 pp** | [+2.21, +5.45] | 0.000 |
| `abs(total_surprise) >= 8` | 23,805 / 16,923 | 24.78% | 16.60% | **+8.15 pp** | [+6.67, +9.66] | 0.000 |
| `total_surprise <= -8` | 11,723 / 29,005 | 24.44% | 20.15% | **+4.18 pp** | [+2.29, +5.97] | 0.000 |
| `total_surprise > 8` | 11,861 / 28,867 | 25.21% | 19.81% | **+5.43 pp** | [+4.20, +6.57] | 0.000 |
| `OT` | 2,270 / 38,458 | 22.38% | 21.32% | +0.12 pp | [-1.44, +1.29] | 0.845 |
| `NBA starter shortfall >= 20` | 4,459 / 36,269 | 22.76% | 21.21% | +2.63 pp | [-0.61, +5.97] | 0.138 |
| `NHL goalie pull` | 2,075 / 38,653 | 20.53% | 21.43% | -0.34 pp | [-1.80, +1.37] | 0.643 |

**Primary-driver shares of favorite-leg misses (overlap-priority hierarchy = margin15+ > total-surprise>=8 > OT > starter20+ > goalie pull > margin8-14 > total3-8 > starter<20 > normal):** total surprise extreme 8+ 42.70%; margin blowout 15+ 32.63%; margin 8-14 6.19%; total surprise 3-8 5.12%; normal close/other 4.59%; goalie pull 4.56%; OT 2.27%; NBA starter shortfall 20+ 1.29%; starter shortfall <20 0.64%. Full bucket tables are in the JSON.

**Ex-post GBDT with realized drivers:** gain share from driver features 16.93% of total model gain (total_surprise 9.21%, margin_abs 6.38%, total_cat 1.13%, ot 0.12%; pregame `mid` 31.96%, `line` 12.86%, `ask` 9.35%, `logit_mid` 8.91%). Driver model Brier 0.14589 rolling vs 0.14855 mid rolling (paired delta +0.00266; date-cluster p=0.055; not Holm-robust). **Shuffled-driver placebo:** actual base driver-model Brier 0.14749 vs shuffled game-driver labels mean 0.15576 (B=100; lower-is-better p=0.0099; BH q=0.0287, Holm q=0.198). This confirms the ex-post driver signal is real but not robust under strict multiple testing and is **not tradeable pregame** because it uses realized final margin/total/OT/goalie state.

**Selected-ticket leg misses (all methods, all targets):** 1,875 legs, 558 misses (29.76%): total-surprise extreme 192 (34.4%), margin blowout 107 (19.2%), total surprise 3-8 62 (11.1%), normal 61 (10.9%), margin 8-14 55 (9.9%), goalie pull 39 (7.0%), OT 24 (4.3%), NBA starter shortfall 20+ 15 (2.7%), shortfall <20 3 (0.5%).

## Dependence: Gaussian / t copula vs independence

Prior same-game pairwise residual correlations are near zero at sport level after excluding opposite sides of the same market/line (same-ticker pairs):

| Sport | Prior pairs | Prior residual corr | Prior joint hit / independent | Dec realized pairs | Dec residual corr | Dec joint / independent |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 8,290,250 | -0.00009 | 1.0000 | 5,657,350 | -0.00034 | 0.9996 |
| NFL | 6,050,708 | -0.00009 | 0.9999 | 152,818 | -0.00258 | 0.9984 |
| NHL | 598,584 | +0.00624 | 1.0073 | 222,835 | +0.00210 | 1.0039 |
| NCAAB | 135,084 | ~0.00000 | 1.0000 | 1,044,668 | -0.00156 | 0.9989 |

Category-level same-game pairs do carry modest correlations (e.g., NFL reception-yards + receptions same-side corr +0.048, joint lift 1.0465; NBA pts/reb same-side corr +0.003, joint lift 1.0036; NBA pts/tpm same-side corr +0.022, joint lift 1.0227); estimates are shrunk toward sport-level (`k=5000`), and ticket optimization is capped at 2 legs/game. Result: Gaussian copula predicted ticket hit probabilities differ from independence by ~0.0001–0.002, and t5 copula predictions differ from Gaussian by ≤0.001 on typical tickets. **Gaussian Brier minus t5 Brier = 0.00000 (p=1.0) on selected tickets**; the copula signal is economically negligible at these leg counts and correlations.

## Fixed-payout ticket evaluation (real asks + fee + H_REAL)

Methods: `placer_model` = offline approximation of current Bet Placer (`p_model` p>=0.89, ask<=0.90, max 2/game, max 1/player, efficiency ranking); `indep_opt_mid` / `copula_opt_mid` = multi-start greedy optimizer (7 ranking paths, choose best predicted joint hit) using raw market mid marginals, independence vs Gaussian-copula objective; `indep_opt_gbdt` / `copula_opt_gbdt` = same using rolling-GBDT marginals; `copula_opt_mid_p1` = max 1 leg/game sensitivity. Pooled across targets:

| Method | Tickets (dates) | Mean legs / games | Mean prod_ask | Realized win | Mean p_indep | Mean p_gauss | Mean p_t | Brier indep / gauss | Net ROI (cost-weighted) | Date-cluster 95% ROI CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `placer_model` | 25 (15) | 11.76 / 8.16 | 0.1580 | 0.200 | 0.448 | 0.449 | 0.456 | 0.2109 / 0.2113 | **-0.156** | [-0.829, +0.617] |
| `indep_opt_mid` | 62 (21) | 6.44 / 4.23 | 0.0746 | 0.032 | 0.069 | 0.070 | 0.071 | 0.0333 / 0.0333 | **-0.726** | [-1.000, -0.172] |
| `copula_opt_mid` | 62 (21) | 9.42 / 5.26 | 0.0790 | 0.065 | 0.074 | 0.075 | 0.076 | 0.0561 / 0.0561 | **-0.477** | [-1.000, +0.149] |
| `indep_opt_gbdt` | 62 (21) | 3.13 / 2.35 | 0.0211 | 0.048 | 0.180 | 0.180 | 0.180 | 0.0573 / 0.0573 | +0.218 | [-1.000, +1.958] |
| `copula_opt_gbdt` | 62 (21) | 3.08 / 2.18 | 0.0212 | 0.032 | 0.179 | 0.179 | 0.180 | 0.0562 / 0.0563 | -0.189 | [-1.000, +1.865] |
| `copula_opt_mid_p1` | 62 (21) | 3.44 / 3.44 | 0.0632 | 0.081 | 0.060 | 0.060 | 0.060 | 0.0695 / 0.0695 | -0.205 | [-1.000, +0.718] |

**By target (realized win / net ROI):**

| Method | 3x | 10x | 100x |
|---|---|---|---|
| `placer_model` | n=15, win .267, ROI -.192 | n=9, win .111, ROI +.045 | n=1, win 0, ROI -1.000 |
| `indep_opt_mid` | n=21, win .048, ROI -.811 | n=21, win .048, ROI -.395 | n=20, win 0, ROI -1.000 |
| `copula_opt_mid` | n=21, win .143, ROI -.463 | n=21, win .048, ROI -.428 | n=20, win 0, ROI -1.000 |
| `indep_opt_gbdt` | n=21, win .095, ROI +.721 | n=21, win .048, ROI +.047 | n=20, win 0, ROI -1.000 |
| `copula_opt_gbdt` | n=21, win .048, ROI -.145 | n=21, win .048, ROI +.045 | n=20, win 0, ROI -1.000 |
| `copula_opt_mid_p1` | n=21, win .143, ROI -.311 | n=21, win .095, ROI +.240 | n=20, win 0, ROI -1.000 |

**Readout:** The positive GBDT pooled ROI is driven by extreme tail predictions on low-ask legs (e.g., target-100 GBDT tickets have mean predicted win ~7.3% on average product asks ~0.007) and **zero wins in 40 target-100 tickets**; the confidence interval spans -100% to +196%. That is miscalibration/overconfidence outside the prior support, not an edge. All copula and market-mid optimizers have negative cost-weighted ROI; every 100x ticket across every method lost. Fees + `H_REAL` dominate the gross payout. Predicted ticketing edges from GBDT do not survive real asks.

## Multiple-testing ledger, CIs, and placebos

- **29 tests** recorded in the JSON (`ledger`); 12 uncorrected p<0.05, 10 BH q<0.05, 9 Holm q<0.05. Most BH/Holm-significant results are **negative findings** (GBDT/mid/model_p worse Brier) or favorite-leg driver lifts (total-surprise extreme and margin blowout) plus the driver-model shuffle placebo at BH only.
- **No ticket ROI test is positive and significant** after BH or Holm. `roi_positive_indep_opt_mid` is significantly negative at uncorrected p=0.022 (ROI -72.6%, BH q=0.058, Holm q=0.418). Copula-vs-independence ROI differences have p=0.269 (mid) and p=0.732 (GBDT), with CIs spanning zero. `copula_opt_mid - indep_opt_mid` win-rate diff +3.2 pp (p=0.238).
- **Copula predicted-likelihood tests are null or trivially negative:** `copula_opt_mid - indep_opt_mid` Gaussian-vs-independence Brier improvement is -2.5e-5 (p=0.794); GBDT counterpart is -4.9e-5 (p=0.000, BH/Holm significant but direction is copula slightly worse). Gaussian vs t5 Brier delta 0.0 (p=1.0).
- **Driver shuffle placebo** (100 permutations of game-driver states within sport+ET date, fixed ex-post model): p=0.0099; BH q=0.0287, Holm q=0.198. Exact driver labels beat shuffled labels on Brier, supporting realized-driver attribution, but the effect is not robust to Holm and is ex-post only.
- **Bootstrap:** all date-cluster CIs resample the 21 ET dates (2,000 draws); ticket ROI uses date-level profit/cost sums. Small date counts make 3x/10x/100x estimates wide.

## Decision and next actions

- **No Bet Placer change. No Jan 1 shadow.** Miss-hazard diversification does not clear the gate: GBDT pregame probabilities lose to market mid, realized-driver GBDT is not pregame-tradeable, same-game dependence is near zero and copula adds no measurable value over independence, and real-ask ROI after fees + `H_REAL` is negative or statistically indistinguishable from zero. Target 100x is not credible on this sample (0 wins across all methods, including 40 GBDT tickets with overconfident predicted 7% hit probability).
- **What remains valid for monitoring only:** use the driver taxonomy (`total_surprise` extreme ±8, margin 15+, margin 8–14, OT, NBA starter shortfall 20+ / <20, NHL goalie pull) as an ex-post postmortem of ticket misses, never as a pregame selection feature. Keep `mid`-anchored calibrated P as the audit baseline; do not replace it with the pregame GBDT or `model_p`.
- **If revisited:** require larger date samples (not 21 dates), a pregame driver-risk mapping (e.g., predicted blowout/total-tail probabilities rather than realized states), and explicit tracking of fee/tax-adjusted ROI by ticket payout multiple. No maker-priced claim is made; any future maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet`.

## Files

- Final report: `research/freebuff_runs/fbq_ac1230_3_miss_hazard_diversification.md`
- Machine results: `research/freebuff_runs/fbq_ac1230_3_miss_hazard_diversification.json`
- Work/build/study code and panels: `research/freebuff_runs/fbq_ac1230_3_work/` (`build_panel.py`, `build_audit.json`, `dec_legs.parquet`, `prior_legs.parquet`, `game_drivers.parquet`, `nhl_meta.parquet`, `ticker_gid_dec.parquet`, `run_study.py`)
