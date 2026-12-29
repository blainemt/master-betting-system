# Sweep 19 — H22 Out-of-Sample Scoring (Dec 9–22, 2026)

- **Scored:** Dec 23, 2026 ~02:00 AM PT (due on or after Dec 23, 2026 PT per `prereg_2026-12-09_sweep19_H22_drift_information.md`).
- **Script:** `research/market_scout/sweep19_H22_oos_score.py`
- **Inputs (read-only):** `research/line_movement/clv/clv_ledger.csv` (updated 2026-12-23T01:50 PT), Kalshi public markets API settlements (`sweep19_H22_oos_settlements_2026-12-23.json`).
- **Output JSON:** `research/market_scout/sweep19_H22_oos_results_2026-12-09_2026-12-22.json`

## Sample
- **1,400** unique Kalshi legs (`(event_key, side)`, earliest pick kept) with `status=closed` (close within 60 min of tip), known pick bid and ask, ask in 3–97¢, across **131 games** and **8 slates** (Dec 9, 10, 11, 12, 16, 17, 18, 21).
- Dec 22 had 242 Kalshi rows in the CLV ledger, all `unmatched` (`no_tip_time` or `picked_after_tip(in-game)`), so zero Dec 22 rows were eligible.
- Excluded from binary scoring: **8** `scalar` finalized markets (1,408 eligible → 1,400 scored). Outcome sources: 5 from ledger, 1,395 from Kalshi public API.
- Composition: **1,127 NBA** (56 games), **193 NHL** (22 games), **78 NCAAB** (52 games), **2 NFL** (1 game). **997 NO** (71.2%) vs **403 YES** (28.8%); zero `*PROT*` tickers in ladder-closed sample. Mean pick ask **88.13¢** (vs 82.1¢ in-sample), mean spread **1.66¢**.

## Preregistered Results (net ROI per leg at pick ask after `0.07*p*(1-p)` taker fee; 95% game-clustered bootstrap CIs, 2,000 reps)

| Group (`close_mid - pick_mid`) | n | Hit % | Mean ask | Hit − ask | Net ROI | 95% CI |
|---|---:|---:|---:|---:|---:|---|
| **A** adverse (≤ −2 pts) | 44 | 75.00% | 87.27¢ | −12.27 pp | **−15.57%** | [−34.55%, −0.97%] |
| **Z** flat (−2 to +2 pts) | 1,243 | 89.78% | 88.30¢ | +1.48 pp | **+0.89%** | [−1.14%, +2.85%] |
| **F** favorable (≥ +2 pts) | 113 | 80.53% | 86.54¢ | −6.01 pp | **−7.53%** | [−16.03%, +1.39%] |
| **Pooled** | 1,400 | 88.57% | 88.13¢ | +0.44 pp | **−0.31%** | — |

- **H22a (primary: `ROI(F) - ROI(A) > 0`) FAILS OOS.**
  - `ROI(F) - ROI(A)` = **+8.04%**, 95% CI **[−9.45%, +28.02%]** (includes 0; also fails prereg `n >= 300` each).
  - By date half: early (Dec 9–12, n=626, 41 games) **+19.83%** [−15.31%, +67.06%]; late (Dec 16–21, n=774, 90 games) **+2.93%** [−16.05%, +24.79%].
  - Both moving groups (`A` −15.57%, `F` −7.53%) underperformed flat legs (`Z` +0.89%). The in-sample anomaly where adverse legs (`A`) returned +7.2% (+9.0% NBA) **completely reversed** to −15.57% (−12.77% NBA), confirming it was noise.
  - **Confidence: medium** that pick-to-close drift is NOT a usable leg-selection signal. Do not add a drift-based drop/keep rule.
- **H22b (`Brier(close_mid) < Brier(pick_mid)`) FAILS OOS.**
  - `Brier(close) - Brier(pick)` = **−0.00004**, 95% CI **[−0.0006, +0.0005]** (NBA +0.00009 [−0.0005, +0.0008]; NHL +0.00028 [−0.0006, +0.0011]; NCAAB −0.00259 [−0.0060, +0.0001]).
  - **Confidence: medium** that Kalshi closing mids are no more accurate than pick-time mids.
- **H22c (descriptive: "wait for close" counterfactual) REVERSES OOS on pooled and NBA.**
  - Pooled (n=1,400, 131 games): waiting for close **HURT by −0.26% ROI/leg**, 95% CI **[−0.37%, −0.15%]** (early half −0.26% [−0.41%, −0.12%]; late half −0.25% [−0.41%, −0.10%]).
  - **NBA** (n=1,127, 56 games): **−0.30% ROI/leg**, 95% CI **[−0.42%, −0.18%]** (in-sample was +1.0% [+0.4%, +1.8%]).
  - **NHL** (n=193, 22 games): **−0.00% ROI/leg**, 95% CI **[−0.26%, +0.21%]** (in-sample was −0.5%).
  - **NCAAB** (n=78, 52 games): **−0.28% ROI/leg**, 95% CI **[−0.56%, −0.01%]**.

## Mechanism (side split explains the H22c flip)
Splitting OOS by side reveals the exact structural drift on Kalshi props (95% game-clustered CIs):

| Slice | n | Games | Mean `clv_mid` (close − pick) | 95% CI | H22c wait-for-close ROI diff | 95% CI | Pick-ask net ROI | 95% CI |
|---|---:|---:|---:|---|---:|---|---:|---|
| **All YES** | 403 | 69 | −0.18 pts | [−0.28, −0.08] | **+0.17%** | [+0.06%, +0.29%] | −0.87% | [−4.73%, +3.03%] |
| **All NO** | 997 | 123 | +0.41 pts | [+0.28, +0.54] | **−0.43%** | [−0.57%, −0.30%] | −0.08% | [−2.56%, +2.39%] |
| **NBA YES** | 380 | 48 | −0.21 pts | [−0.32, −0.11] | **+0.21%** | [+0.10%, +0.32%] | −1.03% | [−4.95%, +2.99%] |
| **NBA NO** | 747 | 56 | +0.54 pts | [+0.39, +0.70] | **−0.55%** | [−0.72%, −0.40%] | −0.04% | [−2.73%, +2.47%] |

- On Kalshi NBA player props, **YES prices systematically drift DOWN into tip** (−0.21 pts), which is the mirror image of **NO prices drifting UP into tip** (+0.54 pts).
- The Dec 9 in-sample H22c finding ("wait for tip on NBA") held only because YES legs drifted cheaper; once our combo mix shifted to 71% NO legs (Dec 9–21), waiting for tip systematically **cost** 0.55%/leg on NBA NO legs.

## Verdict & Actionable Handoffs (blunt)
1. **H22a & H22b are DEAD (confirmed OOS).** Do not build a drift-based drop/keep filter on Kalshi legs. Confidence: **medium**.
2. **H22c timing rule REVERSED for our current NO-heavy mix (confidence: high on direction, consistent in both date halves and across 56 NBA games).** **Bet Placer:** do **not** delay NO-heavy NBA combo placement toward tip; early placement beats the close by **+0.55% ROI/leg** on NBA NO legs (CI [+0.40%, +0.72%]), whereas only YES-heavy NBA combos get slightly cheaper (+0.21%/leg) into tip. (Caveat: assumes maker RFQ quotes track leg asks, which remains small-sample.)
3. **CLV ledger:** `research/line_movement/clv/clv_ledger.csv` is already live-updated (last run 2026-12-23 01:50 AM PT, 25,146 rows, 3,404 unique closed Kalshi legs, overall mean CLV +0.08 pts [+0.01, +0.14]). Note for **Issues**: all 242 Dec 22 Kalshi rows were `unmatched` (`no_tip_time` or `picked_after_tip`).
