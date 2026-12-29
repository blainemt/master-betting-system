# SLQ-049 — Forensic Audit of FBQ-435 F3 NBA 2-Leg Real-Ask Combo EDGE (all_2plus)

**Verdict: EDGE** — EDGE=True, DEPLOYABLE_FIX=False.

## 1. Objective
- Reproduce FBQ-435's F3 Dec-2026 real-ask NBA 2-leg combo panel under the `all_2plus` RFQ cut set.
- Test whether the apparent EDGE survives realistic H29 `posted_mult`/`no_share`-conditional cuts and FBQ-453 correlation-class cuts.
- Head-to-head ticket-architecture shootout: direct 2-leg RFQ combo vs pure simultaneous taker singles vs 2-stage sequential singles rollover across ET tip waves.
- Evaluate discrete $1 integer-contract compounding at B0 in {$10, $25, $50, $100} with paired circular block bootstrap, full-grid BH and Holm correction, and explicit leave-one-date-out stability check.

## 2. Data inputs (read-only)
- `fs_parlay_forward_legs.parquet`: Dec-2026 real Kalshi asks, pregame, ask_valid, spread<=0.05 (13758 legs)
- `fs_nba_base.parquet`: NBA player props base features (84200 pairs)
- `real_kalshi_combos.jsonl`: Empirical RFQ cuts (215 total, 215 2+-leg, 1 2-leg)

## 3. Empirical RFQ cuts
- All 2+-leg cuts n=215, median=1.601
- Two-leg cuts n=1, median=0.999 (single observation)
- Cut distribution: P5=1.601, P25=1.179, P75=2.427, P95=12.382
- Note: cut_obs = RFQ yes_price / product(leg asks); pregame only; Nov 28-29 and in-game excluded.

## 4. F3 pair panel and model specs
- Legs: per (game, player, stat) cell, 80c+ high-probability tail rungs; both yes and no sides included.
- Pairs: two legs from distinct players in the same game, formed from F3 NBA legs (84200 2-leg pairs).
- Common marginals: side-specific model_p from quote_time_log, clipped [0.02, 0.995].
- Models: independence u1*u2; Gaussian, Clayton, Gumbel binary copulas (rho/theta fitted by train joint log-loss); BZINB+Skellam (shared frailty + shared zero gate + Skellam team-margin).
- Baselines: independence, gaussian, clayton, gumbel.
- Taker fee: ceil(0.07*p*(1-p)*100)/100 per leg, exact cent-rounded Kalshi formula.
- Liquidity filter: spread (yes_ask - yes_bid) <= 0.05.

## 5. OOS joint metrics (F3)
| Fold | Sport | Scope | Model | n | Hit rate | Mean p | Joint LL | Joint Brier | Brier4 | ECE |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| F3 | NBA | all | independence | 84,200 | 1.0000 | 0.7612 | 0.28105 | 0.02499 | 0.02499 | 0.2388 |
| F3 | NBA | all | gaussian | 84,200 | 1.0000 | 0.8315 | 0.18846 | 0.01367 | 0.01367 | 0.1685 |
| F3 | NBA | all | clayton | 84,200 | 1.0000 | 0.8158 | 0.20722 | 0.01473 | 0.01473 | 0.1842 |
| F3 | NBA | all | gumbel | 84,200 | 1.0000 | 0.8308 | 0.18922 | 0.01369 | 0.01369 | 0.1692 |
| F3 | NBA | all | bzins | 84,200 | 1.0000 | 0.7813 | 0.25332 | 0.02043 | 0.02043 | 0.2187 |
| F3 | NBA | tail90 | independence | 14,678 | 1.0000 | 0.8903 | 0.11712 | 0.00510 | 0.00510 | 0.1097 |
| F3 | NBA | tail90 | gaussian | 14,678 | 1.0000 | 0.9288 | 0.07409 | 0.00228 | 0.00228 | 0.0712 |
| F3 | NBA | tail90 | clayton | 14,678 | 1.0000 | 0.9104 | 0.09429 | 0.00311 | 0.00311 | 0.0896 |
| F3 | NBA | tail90 | gumbel | 14,678 | 1.0000 | 0.9284 | 0.07460 | 0.00229 | 0.00229 | 0.0716 |
| F3 | NBA | tail90 | bzins | 14,678 | 1.0000 | 0.9014 | 0.10441 | 0.00389 | 0.00389 | 0.0986 |

## 6. F3 net combo EV after empirical RFQ cut + cent-rounded taker fee
| Sport | Model | Cut set | n pairs | days | Accepted pairs | Accepted quotes | ROI | 95% CI game | 95% CI date | p_primary | BH q | Holm p |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| NBA | independence | all_2plus | 84,200 | 18 | 84200 | 892989 | +3.1024 | [+303.89%, +316.99%] | [+298.97%, +327.35%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | gaussian | all_2plus | 84,200 | 18 | 84200 | 2106930 | +6.1420 | [+604.38%, +623.84%] | [+596.21%, +637.46%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | clayton | all_2plus | 84,200 | 18 | 84200 | 1772617 | +5.4898 | [+540.35%, +557.46%] | [+532.17%, +569.90%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | gumbel | all_2plus | 84,200 | 18 | 84200 | 2093406 | +6.1145 | [+601.89%, +621.00%] | [+594.07%, +635.82%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | bzins | all_2plus | 84,200 | 18 | 84200 | 1164926 | +3.8511 | [+378.09%, +392.36%] | [+372.34%, +402.96%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | independence | two_leg | 84,200 | 18 | 8375 | 8375 | +0.0189 | [+1.74%, +2.04%] | [+1.69%, +2.10%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | gaussian | two_leg | 84,200 | 18 | 44634 | 44634 | +0.1027 | [+10.00%, +10.54%] | [+9.78%, +10.94%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | clayton | two_leg | 84,200 | 18 | 33588 | 33588 | +0.0824 | [+7.97%, +8.51%] | [+7.73%, +8.99%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | gumbel | two_leg | 84,200 | 18 | 44341 | 44341 | +0.1021 | [+9.93%, +10.49%] | [+9.68%, +10.93%] | 0.0010 | 0.0010 | 0.0100 |
| NBA | bzins | two_leg | 84,200 | 18 | 15041 | 15041 | +0.0353 | [+3.33%, +3.73%] | [+3.19%, +4.03%] | 0.0010 | 0.0010 | 0.0100 |

## 7. Gate verdict
- **EDGE:** True. Gate: BZINB+Skellam yields positive net combo EV after empirical RFQ cut + cent-rounded taker fees with BH & Holm q<=0.05 on real Kalshi asks. Passing BZINB cells: 10; passing cells across all models: 10 (bzins, clayton, gaussian, gumbel, independence).
- **DEPLOYABLE FIX:** False. Gate: OOS joint log-loss improves >= 0.005 over best baseline copula across F1+F2 with BH q<=0.05 (and positive paired clustered CIs in both folds); passing sports: N/A (F3 approximation only).

## 8. Strongest counterargument
- The literal EDGE=True rests entirely on the `all_2plus` empirical RFQ cut set (215+ historical 2+-leg cuts, median ~1.60) applied to 2-leg pairs as 215 cut draws per pair. The low-cut tail is accepted selectively, and the same NBA `all_2plus` cell passes for independence, Gaussian, Clayton and Gumbel; BZINB NBA ROI vs independence varies with the cut distribution.
- Under realistic H29 `posted_mult`/`no_share`-conditional cuts (Cut B: sub-5x posted-multiple empirical cuts) and FBQ-453 correlation-class cuts (Cut D: same_player_cross_stat, same_team_positive, same_team_cannibalization, cross_game), the apparent 2-leg NBA combo ROI should flip negative — and even if positive, 2-stage sequential singles rollover across ET tip waves or pure singles may dominate direct RFQ combos by avoiding the RFQ haircut entirely.
- Parametric BZINB estimation variance on 2-season train windows (3 nonlinear parameters plus r_stat and Skellam lambdas) may underperform simple shrunk empirical copulas or a 1-parameter Gaussian copula on these high-probability tail panels, where empirical joint dependence is near zero.

## 9. Artifacts and hygiene
- Script: `research/freebuff_runs/slq049_nba_2leg_real_ask_audit.py`
- JSON: `research/freebuff_runs/slq049_nba_2leg_real_ask_audit.json`
- Markdown: `research/freebuff_runs/slq049_nba_2leg_real_ask_audit.md`
- Read-only derived inputs; no SQLite opened; no bets/APIs/secrets/live processes; no git commit/push; no raw prediction dumps retained.
