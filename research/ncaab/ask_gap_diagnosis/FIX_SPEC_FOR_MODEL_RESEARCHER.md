# FIX SPEC for Model Researcher: NCAAB game-line gap vs real Kalshi asks

Written 2026-12-23, morning PT, by NCAAB Specialist. Paper/research only.
Status: **specification only. Nothing here is fitted, promoted or deployed.** No model in use is modified by this document.
Evidence: `research/ncaab/ask_gap_diagnosis/RESULTS.md` (prereg cc0cce9f9).

## 0. What the diagnosis established (inputs to the design)

- Official frozen model, fresh pre-tip contracts (<=60 min, two-sided), Dec 1-22, 18 PT dates:
  - GAME dBrier vs ask +0.01314 [+0.00477, +0.02131]
  - SPREAD +0.01416 [+0.00947, +0.01903]
  - TOTAL +0.00584 [+0.00227, +0.00952]
  - Full-game three markets +0.00960 [+0.00656, +0.01273]
  - 1HSPREAD +0.00162 and 1HTOTAL -0.00000 (parity)
- The travel model (`cbb_track_travel_v1`, the one behind the forward-tracker / Nightly Deep figures) is worse on the same contracts: +0.01251 vs +0.00960.
- Walk-forward on Dec 6-22 (13 OOS dates, TS):
  - Platt on the model removes ~0% of the gap; SD width rescale ~2%.
  - A model+mid blend removes 94%; recalibrated mid alone removes 95%.
  - Blend weight on the model goes to about 0 or negative.
- Model-minus-market disagreement does not predict market residuals (full-game slope -0.007 [-0.026, +0.012]).
- Encompassing regression: the model mean gets ~0 weight once the market-implied mean is included, for both margin and total.
- Identifiable biases:
  - Major vs non-major margin: model underrates the major by +3.51 pts [+1.78, +5.25]; market by +0.91.
  - Total mean 1.85 pts too high.
  - D1 vs non-D1 (27 games): margin +13.4, total +9.6.
  - Margin SD ~6% too narrow.

**Design consequence:** the target is not "recalibrate the model". The target is a **market-anchored** probability in which the model may contribute only through a residual that is informative *conditional on the market*. Structural fixes are tested as residual features against the anchor, not as standalone recalibrations.

## 1. Data and seasons

| set | source | seasons / dates | role |
|---|---|---|---|
| Actuals + as-of features | `data/cbb/games.parquet`, `research/cbb/model.build_features` (as-of, leak-free) | 2023, 2024, 2025, 2026 full; 2027 to date | fit structural residual coefficients |
| Sportsbook closes (market proxy) | `data/cbb/closing_lines.parquet` (chosen close; home_spread, total, moneylines) | 2024: 5,445 games; 2025: 5,763; 2026: 5,748; 2027: 2,224 with close | multi-season market anchor where no Kalshi exists |
| Kalshi, 2025-26 | `research/cbb_track_2026-11-30/data/scored_contracts.parquet`, phase=development | winner 2025-11-03..2026-04-04 (4,751 games); spread/total only 2025-11-03..12-17 | real-ask fold |
| Kalshi, Nov 2026 | same file, phase=replay_2026 | 2026-11-01..11-27, winner/spread/total ladders | real-ask fold |
| Kalshi, Dec 2026 capture | `research/ncaab/capture/settled_last_pretip.parquet` + frozen forecasts + travel shadow `research/cbb_track_2026-11-30/shadow/forecasts.jsonl` | Dec 1-22 settled (fresh subset 18 PT dates) | real-ask fold, already inspected: **development only** |
| Kalshi, forward | same capture, PT dates after the prereg commit of this fix | future | **untouched confirmatory holdout** |

Market proxy definition (sportsbook close):
- Margin anchor `mkt_margin = -home_spread`.
- Total anchor `mkt_total = total`.
- Moneyline anchor: de-vig proportional, `p = imp(home) / (imp(home) + imp(away))`.
- Sportsbook close is **not** a Kalshi ask. Proxy folds can support or reject a structural coefficient, but **cannot pass** a candidate. Passing requires real Kalshi asks.

## 2. Walk-forward scheme

1. **Structural layer (multi-season, proxy market).** Expanding season folds:
   - F1: train 2023-2024 -> test 2025.
   - F2: train 2023-2025 -> test 2026.
   - F3: train 2023-2026 -> test 2027 through Nov 27 (before the Dec capture window).
   - Within a test season, refit weekly (every Monday PT) on all strictly earlier games.
2. **Probability layer (real Kalshi).** Chronological by PT date:
   - K1: fit on 2025-26 development -> test Nov 2026 replay.
   - K2: fit on development + Nov 2026 -> test Dec 2026 capture (development; already inspected).
   - K3: fit on everything before the prereg date -> **forward holdout** of new PT dates after prereg. This is the only confirmatory fold.
   - Refit daily on strictly earlier PT dates. Burn-in: no scoring until at least 5 prior PT dates with Kalshi asks exist in the fold.
3. Every feature is as-of tip. Assert `feature_time < start_utc` and `fit_dates < test_date` in code, and log the assertion result.
4. Unit of inference: game-clustered bootstrap, B=2000, seed fixed in the prereg. Also report date-clustered CIs.

## 3. Candidate adjustments (explicit form)

Let `mu_M`, `sd_M`, `mu_T`, `sd_T` be the official model means and SDs. Let `A_M`, `A_T` be the market anchors (Kalshi ladder-implied mean from mid where available, else sportsbook close). Let `D1x` = 1 if exactly one team has no conference id (D1 vs non-D1). Let `MAJ` = major-vs-nonmajor signed indicator (MAJOR conference ids {2, 4, 7, 8, 23}, as in creative_angles). Let `NEU` = neutral flag.

**Anchor-implied mean from a Kalshi ladder** (same as diagnosis): for each strike with mid in (.03, .97), `mu_hat = strike + 0.5 - sd * Phi^{-1}(1 - mid)` for totals, and `side * (strike + 0.5 - sd * Phi^{-1}(1 - mid))` for spreads. Take the median over strikes, requiring at least 3 strikes.

- **B0 (reference):** official model probability, unchanged.
- **MKT (anchor):** probability from the anchor mean with the official SD and the official continuity-corrected Normal (`gt_probability`). For ML, anchor win probability from the de-vig close, or from the GAME mid.
- **C1 market-anchored residual (primary):**
  - `mu_M' = A_M + a_M + b_M * (mu_M - A_M) + c_M * MAJ + d_M * NEU + e_M * D1x * sign_D1 + f_M * 1[min_games < 5]`
  - `mu_T' = A_T + a_T + b_T * (mu_T - A_T) + d_T * NEU + e_T * D1x + f_T * 1[min_games < 5] + g_T * coaching_pace`
  - Coefficients by ridge OLS (lambda chosen inside the training fold only) on strictly earlier games.
  - SD: `sd' = s * sd`, with `s` from training residuals of `mu'`.
  - Prior expectation from the diagnosis: `b_M` and `b_T` near 0.
- **C2 structural-only (no market input; model improvement check):**
  - `mu_M'' = mu_M + a + c * MAJ + d * NEU + e * D1x * sign_D1`
  - `mu_T'' = mu_T + a + d * NEU + e * D1x + g * coaching_pace`
  - Scored vs actuals and vs the ask. Expected to beat B0 vs actuals, but not to beat the ask (diagnosis: coaching_pace already fails vs ask).
- **C3 probability blend (calibration layer on top of C1 or B0):** `logit p = a + b * logit p_cand + c * logit mid`, fit per market family on strictly earlier Kalshi dates. Report the fitted `b`. If `b` CI includes 0, the candidate adds nothing beyond the market.
- **C4 travel-model check:** replace the official model with the travel model inside C1 and C3, to test whether the travel adjustment helps conditional on the market. Diagnosis expectation: no.

Each market family (GAME, SPREAD, TOTAL, 1H, 1HSPREAD, 1HTOTAL, TEAMTOTAL) is fit separately. 1H and team totals use their own anchors only where Kalshi ladders exist.

## 4. Scoring

- **Primary:** dBrier and dLL of candidate vs the **real pre-tip Kalshi ask** (YES side; fresh <=60 min, two-sided), on K1, K2 and K3. Also vs the mid.
- **Secondary:** dBrier / dLL vs B0 (official model); reliability slope and intercept; executable fee-adjusted return `r = (y - a - 0.07*a*(1-a)) * 100` in cents per $1 contract, for legs where candidate side p >= ask + fee. Descriptive only.
- **Actuals:** MAE / RMSE of the adjusted mean vs actual margin and total, on the structural folds.
- **Proxy folds (F1-F3):** actuals accuracy and encompassing weights only. Never a pass.
- Report every candidate tried, including failures. Slices with fewer than 14 PT dates are labelled TOO SHORT. Nov 28-29 is barred, as elsewhere.

## 5. Pass / fail rule (preregister before running)

A candidate **passes for shadow use** only if all hold:
1. On the forward holdout K3 (>= 14 PT dates and >= 300 games): dBrier vs ask 95% CI upper < 0 **and** dLL vs ask 95% CI upper < 0, on the full-game markets pooled and on each of SPREAD and TOTAL separately.
2. On K1 (Nov 2026 replay): dBrier vs ask point estimate <= 0.
3. In C3, the candidate's blend weight `b` has 95% CI lower bound > 0 on K3 (incremental information beyond the market).
4. No market family's dBrier vs ask CI lower bound > 0 on K3 (no significant harm).
5. Multiplicity: Holm across the candidates C1-C4.

Otherwise:
- **FAIL** if dBrier vs ask CI lower bound > 0.
- **OPEN** if the CI spans 0.
- **PARITY** if the candidate matches the ask (|dBrier| CI within +/-0.002) but shows no incremental weight. Parity is useful for calibration labelling only, and still needs the existing certification gate. It is not an edge.

Promotion to any live or planner use follows the existing promotion rule and CoS-037. This spec does not change either.

## 6. Must not be touched

- Models in use: `data/cbb/production_calibration.json`, `research/cbb/model.py`, the frozen travel model `research/cbb_track_2026-11-30/frozen_model.json`, `data/iteration/cal_blend_v1.json`. Candidates are written as new files under `research/ncaab/` or the Model Researcher's own folder.
- Protected live processes and DBs: live master.db, snapshots.db, odds_hist.db, pm.db, recorder, stall_watchdog, the :8787 app, the Codex forever2 loop.
- `data/raw/gap_capture` (read-only copies only), `research/codex_buckwild_2026-11-17`, `overnight_nov3`.
- Capture loops and `research/ncaab/capture/` outputs: read-only.
- No bets, no deposits/withdrawals, no external sends, no push.
- Do not use the forward holdout for tuning. Do not refit on Dec 2026 and call it confirmatory.

## 7. Heavy compute

If feature rebuilds across 2023-2027 are needed, queue them through Codex Manager by appending to `research/codex_manager/CODEX_WORK_QUEUE.md` (ask, inputs, output path, constraints). Note: Nightly Deep reported the Codex CLI usage-limited until Jan 9, 2027.
