# XRES-014: Closing prices vs generic models: do price-lag windows give model edge?

**Study:** XRES-014 | **Pillar:** environments_regimes | **Source:** @0xTengen_ "How Quants Win on Sports Prediction Markets" (Dec 18 2026)
**Verdict:** NO EDGE | **Headline:** -9.85% post-fee ROI per contract, n=1,864 (NCAAB 2025-26, test)

## 1. Hypothesis

Closing prices are hard to beat with a generic model. Model edge should be sought in windows where prices lag information (early after listing, far from tip, after news). Test: in time/information windows, does the model's probability beat the contemporaneous price after effective cost, and does the later price move toward the model (CLV)?

## 2. Data

Everything is read-only. No database was opened. Nothing under `data/` was read.

| Input | Used for | Status |
|---|---|---|
| `fs_parlay_legs.parquet` | Historical legs with `f_p_model` (provided model), `ask` (book proxy), `fair` (de-vigged book) | Only **NCAAB** rows have `f_p_model` (68,286 rows; 2024-25 = 34,342, 2025-26 = 33,944). NBA/NFL/NHL historical rows have `f_p_model` null. |
| `fs_parlay_forward_legs.parquet` | Dec 2026 forward check, real Kalshi asks (`price_source=kalshi_ask`) | 59,814 legs in file; 58,865 with `f_p_model` after the study filters (NCAAB 51,051, NBA 7,146, NHL 668); dates 2026-11-01..2026-12-16 (the panel spans Nov 1 to Dec 16 as stored; the brief's secondary window is Dec 1-16, not re-cut here) |
| `ess001_trades.parquet` | Considered for time-since-listing / time-to-close windows | **Not usable as a model test.** `p_model` equals `p_maker` on 100% of 733,561 rows, so it carries no independent model. `outcome` is not `taker_win`. No model-vs-price test can be built from it. |
| `fbq137_book_time_to_tip_calibration_consensus_export.csv` | Time-to-tip windows | **Not used for a model test.** It is sportsbook-consensus vs outcome, with no Kalshi price and no generic model. Its own report (FBQ-137) is NO EDGE. |
| `data/odds_hist.db` | Not needed | Not opened. |
| `data/real_kalshi_combos.jsonl` | Not needed | Not read. |

Exclusions: rows dated 2026-11-28 and 2026-11-29 are excluded from every slice. Zero such rows in the NCAAB historical panel.

Labels:
- **Historical prices are PROXY.** `book_contract` (sportsbook contract price), not Kalshi asks. Proxy ROI cannot earn EDGE.
- **Dec 2026 prices are REAL** (`kalshi_ask`).
- **CLV is NOT computed.** The local NCAAB legs carry no closing-price series.

Windows (pre-game features only):
- `early_lt5_games`: `f_early=1` (fewer than 5 prior games in the NCAAB build). This is a thin-information / early-season window. It is **not** time since Kalshi listing, which the local data cannot reconstruct.
- `late_ge5_games`: complement.
- `thin_lt10_games` / `full_ge10_games`: prior-game count below or at/above 10.
- `all`.

## 3. Folds

- **Fold A (built):** train 2024-25 -> test 2025-26, NCAAB. Zero `gid` overlap is enforced by season separation (no game appears in both). Rule selection uses **train only**; the test season is evaluated once with the selected rule. No test-season tuning.
- **Fold B (not buildable):** 2023-24 -> 2024-25. No NCAAB 2023-24 rows with `f_p_model` exist in `fs_parlay_legs`. NBA and NHL historical rows have no `f_p_model`. The 2026-27 YTD fold has no historical model rows; only the forward panel covers it.
- **Forward (zero refit):** the train-selected rule family applied to Dec 2026 real Kalshi asks. Only the `all` window can be applied forward, because the forward panel lacks `f_early` and `f_min_games`.

## 4. Method

- Bet: buy the model's side at `ask` when `p_model - ask > thr`, one contract per row.
- Fee: exact Kalshi taker fee, `fee = ceil(7*a*(1-a))/100` dollars per contract. ROI = sum(y - a - fee) / sum(a + fee) (`frozen_evaluator --stake contract`).
- Grid: 5 windows x 3 thresholds (0.00, 0.02, 0.05) = 15 rules, evaluated on train and test.
- Selection rule: highest train post-fee ROI with n >= 50. Chosen: `early_lt5_games`, thr 0.02.
- Calibration: per window on test, paired Brier and log-loss of model vs book price.
- Bootstrap: 1,000 draws each for game-cluster and date-cluster 95% CIs. The evaluator's cluster bootstrap (B=1000) is reported alongside.

## 5. Results

### 5.1 Fold A (train 2024-25 -> test 2025-26, NCAAB, PROXY prices)

Per-season OOS = 2025-26 only. Pooled OOS = 2025-26 only, since 2023-24 has no model rows. The 2024-25 numbers are in-sample rule selection and are not OOS.

**Calibration, model vs book price (test 2025-26)**

| Window | n | Brier model | Brier price | Log-loss model | Log-loss price | Brier(price) - Brier(model) | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|---|
| all | 33,944 | 0.2413 | 0.2274 | 0.6744 | 0.6413 | -0.0139 | [-0.0160, -0.0119] | [-0.0165, -0.0115] |
| early_lt5_games | 4,920 | 0.2347 | 0.2124 | 0.6603 | 0.6039 | -0.0223 | [-0.0283, -0.0166] | [-0.0306, -0.0129] |
| late_ge5_games | 29,024 | 0.2425 | 0.2300 | 0.6768 | 0.6476 | -0.0125 | [-0.0146, -0.0104] | [-0.0144, -0.0105] |
| thin_lt10_games | 9,782 | 0.2359 | 0.2184 | 0.6619 | 0.6193 | -0.0175 | [-0.0217, -0.0139] | [-0.0237, -0.0121] |
| full_ge10_games | 24,162 | 0.2435 | 0.2311 | 0.6795 | 0.6502 | -0.0125 | [-0.0147, -0.0102] | [-0.0147, -0.0101] |

Negative values mean the book price is better calibrated than the model. The model loses to the price in every window. The gap is largest in the early-season window, the opposite of the hypothesis (see section 8).

**Betting rules, post-fee ROI per contract (test 2025-26)**

| Rule | n | Hit % | ROI post-fee | Game 95% CI (mine) | Date 95% CI (mine) |
|---|---:|---:|---:|---|---|
| **Headline: early_lt5_games, thr 0.02** (chosen on train) | 1,864 | 41.7 | **-9.85%** | [-14.66%, -5.27%] | [-16.25%, -2.98%] |
| all, thr 0.00 | 14,039 | 51.5 | -8.96% | [-10.62%, -7.36%] | - |
| early_lt5_games, thr 0.00 | 2,129 | - | -11.07% | - | - |
| full_ge10_games, thr 0.05 | 5,829 | - | -9.32% | - | - |

The full test grid spans -11.07% to -8.20% across the 15 rules. The headline pre-fee ROI is -6.07%. Every rule loses before and after fees.

**Train grid (2024-25, in-sample selection only):** the range is -8.08% to -5.64%. Selected rule: `early_lt5_games`, thr 0.02, n = 1,777, train ROI -5.64%. The selected rule was the least-bad train rule, and it lost more on test (-9.85%).

Headline n = 1,864 (clusters: 829 games). Blind recompute (`blind_recompute.py --stake contract`) returned PROMOTE_OK with zero diff on n, hit rate, Brier, ROI pre/post.

### 5.2 Dec 2026 forward sanity check (real Kalshi asks, zero refit)

Train-selected family, window `all`, applied to the real-ask panel. The headline window `early` cannot be applied forward (no feature).

| Thr | n | ROI post-fee (per contract) |
|---:|---:|---:|
| 0.00 | 24,500 | -3.79% |
| 0.02 | 18,047 | -4.26% |
| 0.05 | 13,048 | -4.91% |

Forward results are pooled across NCAAB, NBA and NHL (per-sport split not computed). The forward ROI is negative, which is consistent with the historical result. These are real asks, so this is the closest evidence to executable P&L in the study. They are still negative. The forward panel's `p_value` (P(ROI <= 0)) is 1.0, 1.0 and 0.999.

## 6. Multiplicity

- 38 tests in total: 15 train-grid, 15 test-grid, 3 forward, 5 calibration. All were counted, including discarded variants.
- The evaluator's `multiplicity` command reports 33 distinct variant IDs. Its log also holds duplicate rows from one crashed run and from the earlier dollar-stake run (both superseded by the `--stake contract` run). Duplicates share variant IDs, so the distinct-ID count is unaffected.
- The ROI tests give P(ROI <= 0) = 1.0 on every rule, so no rule is significant. BH q = 1.0 and Holm = 1.0 for all of them.
- The calibration p-values are 0.0 by construction: that is the bootstrap floor, p < 1/1000 (B = 1,000). They show the price beats the model, which is the reverse of the hypothesis.

## 7. Verdict

**NO EDGE.**

- Fold A: no rule has positive post-fee ROI on test, and the train-selected rule loses out of sample. The 95% CIs exclude zero on the loss side.
- The model is worse than the book price in every window (Brier and log-loss).
- Forward (real Kalshi asks): negative in all three thresholds.
- Historical prices are PROXY. Even a positive proxy result could not earn EDGE. The only real-ask evidence is negative.

**Why it missed:** the provided model (`f_p_model`) is less informative than the de-vigged book price in every window, so there is no window where a lagging price gives the model an advantage. The early-window gap is the largest (Brier -0.022 vs -0.013 overall). That is the opposite of the hypothesis. Thin-information windows are where the book is most informed relative to this model, not where the price is stale. The price is not lagging the model where the hypothesis expected. A ~2% fee per contract at ~50c prices cannot absorb a ~10% model-side ROI gap.

**Next hypothesis:** treat the de-vigged book (`fair`) as the base and ask whether a stacked, train-only logistic on logit(p_fair_book) and logit(p_model) beats the book in any window (early and thin, the largest gaps). The test is market-residual, not model-vs-price. It needs a real Kalshi close series for CLV, which is not available locally for NCAAB. Next step: request or build a NCAAB Kalshi close-price export (read-only) so CLV can be measured. Then run the stacked test as a new XRES item, with its own train-only fold and BH correction.

## 8. Limitations

- **One model, one sport, one fold.** Only NCAAB has historical `f_p_model`. The 2023-24 -> 2024-25 fold and the NBA/NHL/NFL folds cannot be built from local inputs. The primary full-season multi-fold window in the brief is therefore **not met**; this is a documented gap, not an omission.
- **Historical prices are proxy** (`book_contract`). Forward prices are real but only cover Nov 1 - Dec 16 2026, and only the `all` window applies.
- **No CLV.** The "later close moves toward the model" test cannot be run without a close series.
- **Windows are proxies.** `f_early` is a prior-game-count window, not time since Kalshi listing or time to tip. `ess001` lacks an independent model, and `fbq137` has no Kalshi price or generic model, so neither could test time-to-tip or time-since-listing.
- **The forward panel spans Nov 1 - Dec 16**, not only Dec 1-16 as the brief specified. I did not re-cut it.
- **Calibration p-values** sit at the bootstrap floor (1/B).
- **Duplicate evaluator log rows** from one crashed run and the superseded dollar-stake run. Variant-ID counts are unaffected.
- Per-sport forward ROI was not computed.

## 9. Five-line summary

1. OOS NCAAB 2025-26 headline (early_lt5_games, thr 0.02, n=1,864): post-fee ROI per contract -9.85%; Brier model 0.2394 vs price 0.2109.
2. 95% CI (game-cluster): [-14.66%, -5.27%]; date-cluster [-16.25%, -2.98%]; q_BH = 1.0 over 38 tests.
3. Mechanism: the provided model is less informative than the de-vigged book price in every window, with the largest gap in early-season windows (Brier diff -0.022), not the lag the hypothesis predicted.
4. Verdict: NO EDGE (historical prices are proxy; Dec 2026 real-ask forward check ROI -3.8% to -4.9%, n = 13k-24k, also negative).
5. Artifacts: `xres014_closing_price_lag_windows.py`, `xres014_closing_price_lag_windows.json`, `xres014_closing_price_lag_windows.md`, `xres014_closing_price_lag_windows_preds.csv`, `xres014_headline_claim.json`, `xres014_eval/` (33 eval JSONs).

Why it missed: see section 7. Next hypothesis: see section 7.
