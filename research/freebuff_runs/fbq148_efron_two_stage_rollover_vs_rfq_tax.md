# FBQ-148 — Efron-approved 2-stage rollover (2x2) vs single-shot K=4/K=5 under the SLQ-012 empirical Kalshi RFQ n_legs markup curve

Pillar: betting_strategies | Parent studies: FBQ-134, SLQ-012, FBQ-076 | Verdict: **NO EDGE**
All numbers below are generated from `fbq148_efron_two_stage_rollover_vs_rfq_tax.json` by `fbq148_work/make_report.py`; pre-registration: `fbq148_preregistration.md` (written before any test-season simulation).

## Hypothesis
A 2-stage Efron-approved cross-game rollover (K=2->K=2, K=3->K=2 on the next slate) pays the Kalshi taker fee twice but avoids the SLQ-012 empirical RFQ markup of -0.3381 per extra leg on log(fill/fair). Under a steep per-extra-leg RFQ markup the rollover should beat a single-shot K=4/K=5 combo in post-fee ROI and log-wealth; under zero markup the single-shot should win because it pays the taker fee once. Every bin, threshold, model family and variant was pre-registered before looking at test seasons.

## Data
- `fs_nba_base.parquet`: 73943 rows after excluding 0 rows dated 2026-11-28/29; season rows={"2023-24": 24712, "2024-25": 25256, "2025-26": 23975}; season dates={"2023-24": 153, "2024-25": 162, "2025-26": 161}.
- Primary probabilities and Efron-approved labels rebuilt with FBQ-134/FBQ-074/FBQ-112 (LightGBM 350-tree market-offset model + logistic + meta-logit). Approval rule: FBQ-074 `meta_logit_score > train-only threshold`; F1/F2 thresholds=0.5500/0.5500. Positive-claimed-edge candidates: {"2023-24_oof": 16122, "2024-25": 21289, "2025-26": 17942}; test approved legs F1=5536, F2=4805.
- RFQ curve from `data/real_kalshi_combos.jsonl` (READ-ONLY) verified against the derived `slq012_fill_level.csv`: 314 raw rows with derivable fill/fair, 128 exact matches to the derived panel, max absolute diff 2.220446049250313e-16. Panel 203 rows, 25 flagged Nov 28-29 rows excluded, 178 rows / 20 dates fitted.
- Fitted OLS `log(fill_fair) = b0 + b1*log(max(n_legs,1)) + b2*conc_max_game (unweighted OLS)`: b0=0.9929, b_log_n_legs=-0.3381, b_conc_max=-0.1262 (R^2=0.2727). Date-cluster (n=20) CI95: log_n_legs [-88.95%, -1.72%], conc_max [-20.54%, -8.95%]; game-cluster (n=90) CI95: log_n_legs [-70.38%, -7.06%], conc_max [-17.91%, -8.35%].
- Pre-registered descriptive bins (never used to fit): n_legs counts={"1-2": 1, "3-4": 2, "5-7": 5, "8-10": 9, "11+": 161}, median fill/fair={"1-2": 0.9854, "3-4": 0.9014, "5-7": 0.9868, "8-10": 0.878, "11+": 0.5866}; conc_max counts={"1": 6, "2": 35, "3": 42, "4+": 95}, median fill/fair={"1": 1.0107, "2": 0.7842, "3": 0.6137, "4+": 0.5101}.
- Pricing regimes: `ZERO` = book implied-probability proxy (`best_po`/`best_pu`) ask; `RFQ_REL` (primary) = proxy ask inflated by `exp(-b1*(log K - log 2))` using the fitted per-extra-leg coefficient; `RFQ_ABS` (sensitivity) = absolute fitted curve clipped to <=1. All historically priced tickets are PROXIES; only Dec 2026 uses executable `kalshi_ask`.
- Fee is the exact Kalshi taker schedule `ceil(7*a*(1-a))/100` per $1-face contract, charged once per K=2/K=3 stage and twice for a rollover. For evaluator preds the all-in cost (ask+fee) is in `p_market` with `fee_type=maker` to prevent double-counting.

## Folds (strict chronological walk-forward, zero gid overlap)
| Fold | Train seasons | Test season | Train rows | Test rows | Train window | Test window | Shared gids | Meta threshold | Approved test legs |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 24712 | 25256 | 2023-10-24..2024-04-14 | 2024-10-22..2025-04-13 | 0 | 0.5500 | 5536 |
| F2 | 2023-24,2024-25 | 2025-26 | 49968 | 23975 | 2023-10-24..2025-04-13 | 2025-10-21..2026-04-12 | 0 | 0.5500 | 4805 |
NBA has no 2026-27 rows in `fs_nba_base`, so the primary window stops at F2; Dec 2026 is secondary only.

## Results per season and pooled
ROI is `sum(y - all_in_cost)/sum(all_in_cost)`; brackets are 95% cluster bootstrap CIs [game; date], 1,000 draws. `ROI_eq` is the frozen-evaluator flat-$1 equal-capital ROI. Log-wealth starts at $10; ruin = wealth < $1.

### F1
| Regime | Arch | n | hit | mean cost | ROI [game CI; date CI] | ROI_eq | log-wealth flat mean/median | ruin flat | ruin kelly25 |
|---|---|---:|---:|---:|---|---:|---|---:|---:|
| ZERO | single_K4 | 22000 | 0.1383 | 0.1441 | -4.06% [[-7.84%, -0.27%]; [-7.78%, -0.33%]] | -3.13% | -6.9251 / -2.9395 | 0.761 | 0.999 |
| ZERO | single_K5 | 13400 | 0.0840 | 0.0910 | -7.77% [[-13.20%, -1.70%]; [-13.49%, -1.85%]] | -6.48% | -10.4561 / -3.5823 | 0.750 | 0.995 |
| ZERO | roll_2x2 | 22000 | 0.1383 | 0.1488 | -7.08% [[-10.73%, -3.41%]; [-10.69%, -3.47%]] | -6.23% | -6.7035 / -3.0087 | 0.786 | 0.997 |
| ZERO | roll_3x2 | 13400 | 0.0840 | 0.0932 | -9.89% [[-15.18%, -3.95%]; [-15.46%, -4.10%]] | -8.49% | -11.2605 / -4.2083 | 0.759 | 0.998 |
| RFQ_REL | single_K4 | 22000 | 0.1383 | 0.1829 | -24.42% [[-27.39%, -21.44%]; [-27.36%, -21.50%]] | -23.40% | -7.0352 / -3.0779 | 0.917 | 1.000 |
| RFQ_REL | single_K5 | 13400 | 0.0840 | 0.1205 | -30.33% [[-34.42%, -25.74%]; [-34.64%, -25.85%]] | -29.27% | -11.1392 / -3.9859 | 0.891 | 0.999 |
| RFQ_REL | roll_2x2 | 22000 | 0.1383 | 0.1488 | -7.08% [[-10.73%, -3.41%]; [-10.69%, -3.47%]] | -6.23% | -6.7035 / -3.0087 | 0.786 | 0.997 |
| RFQ_REL | roll_3x2 | 13400 | 0.0840 | 0.1057 | -20.60% [[-25.26%, -15.36%]; [-25.51%, -15.50%]] | -19.36% | -10.7110 / -3.7517 | 0.817 | 0.998 |
| RFQ_ABS | single_K4 | 22000 | 0.1383 | 0.1441 | -4.06% [[-7.84%, -0.27%]; [-7.78%, -0.33%]] | -3.13% | -6.9251 / -2.9395 | 0.761 | 0.999 |
| RFQ_ABS | single_K5 | 13400 | 0.0840 | 0.0910 | -7.77% [[-13.20%, -1.70%]; [-13.49%, -1.85%]] | -6.48% | -10.4561 / -3.5823 | 0.750 | 0.995 |
| RFQ_ABS | roll_2x2 | 22000 | 0.1383 | 0.1488 | -7.08% [[-10.73%, -3.41%]; [-10.69%, -3.47%]] | -6.23% | -6.7035 / -3.0087 | 0.786 | 0.997 |
| RFQ_ABS | roll_3x2 | 13400 | 0.0840 | 0.0932 | -9.89% [[-15.18%, -3.95%]; [-15.46%, -4.10%]] | -8.49% | -11.2605 / -4.2083 | 0.759 | 0.998 |

### F2
| Regime | Arch | n | hit | mean cost | ROI [game CI; date CI] | ROI_eq | log-wealth flat mean/median | ruin flat | ruin kelly25 |
|---|---|---:|---:|---:|---|---:|---|---:|---:|
| ZERO | single_K4 | 24400 | 0.1381 | 0.1391 | -0.72% [[-5.29%, +4.27%]; [-6.95%, +5.77%]] | -0.39% | -6.3652 / -2.8473 | 0.730 | 0.998 |
| ZERO | single_K5 | 14600 | 0.0840 | 0.0872 | -3.64% [[-10.89%, +2.82%]; [-11.48%, +4.27%]] | -3.22% | -10.3034 / -3.4960 | 0.731 | 0.996 |
| ZERO | roll_2x2 | 24400 | 0.1381 | 0.1437 | -3.91% [[-8.33%, +0.92%]; [-9.92%, +2.38%]] | -3.60% | -6.8993 / -2.9977 | 0.777 | 0.999 |
| ZERO | roll_3x2 | 14600 | 0.0840 | 0.0891 | -5.66% [[-12.76%, +0.67%]; [-13.35%, +2.07%]] | -5.14% | -10.5070 / -3.6802 | 0.745 | 0.998 |
| RFQ_REL | single_K4 | 24400 | 0.1381 | 0.1759 | -21.46% [[-25.06%, -17.55%]; [-26.36%, -16.35%]] | -20.99% | -7.3085 / -3.1444 | 0.914 | 1.000 |
| RFQ_REL | single_K5 | 14600 | 0.0840 | 0.1153 | -27.09% [[-32.57%, -22.20%]; [-33.03%, -21.11%]] | -26.72% | -11.0457 / -4.0853 | 0.875 | 0.999 |
| RFQ_REL | roll_2x2 | 24400 | 0.1381 | 0.1437 | -3.91% [[-8.33%, +0.92%]; [-9.92%, +2.38%]] | -3.60% | -6.8993 / -2.9977 | 0.777 | 0.999 |
| RFQ_REL | roll_3x2 | 14600 | 0.0840 | 0.1011 | -16.86% [[-23.11%, -11.28%]; [-23.63%, -10.03%]] | -16.40% | -11.4760 / -4.4437 | 0.829 | 0.998 |
| RFQ_ABS | single_K4 | 24400 | 0.1381 | 0.1391 | -0.72% [[-5.29%, +4.27%]; [-6.95%, +5.77%]] | -0.39% | -6.3652 / -2.8473 | 0.730 | 0.998 |
| RFQ_ABS | single_K5 | 14600 | 0.0840 | 0.0872 | -3.64% [[-10.89%, +2.82%]; [-11.48%, +4.27%]] | -3.22% | -10.3034 / -3.4960 | 0.731 | 0.996 |
| RFQ_ABS | roll_2x2 | 24400 | 0.1381 | 0.1437 | -3.91% [[-8.33%, +0.92%]; [-9.92%, +2.38%]] | -3.60% | -6.8993 / -2.9977 | 0.777 | 0.999 |
| RFQ_ABS | roll_3x2 | 14600 | 0.0840 | 0.0891 | -5.66% [[-12.76%, +0.67%]; [-13.35%, +2.07%]] | -5.14% | -10.5070 / -3.6802 | 0.745 | 0.998 |

### pooled
| Regime | Arch | n | hit | mean cost | ROI [game CI; date CI] | ROI_eq | log-wealth flat mean/median | ruin flat | ruin kelly25 |
|---|---|---:|---:|---:|---|---:|---|---:|---:|
| ZERO | single_K4 | 46400 | 0.1382 | 0.1415 | -2.33% [[-5.38%, +1.19%]; [-5.99%, +1.27%]] | -1.69% | -6.8820 / -3.0052 | 0.809 | 0.999 |
| ZERO | single_K5 | 28000 | 0.0840 | 0.0890 | -5.66% [[-9.90%, -1.03%]; [-10.46%, -0.52%]] | -4.78% | -10.5167 / -3.6781 | 0.808 | 1.000 |
| ZERO | roll_2x2 | 46400 | 0.1382 | 0.1461 | -5.44% [[-8.39%, -2.03%]; [-8.98%, -1.96%]] | -4.85% | -6.9087 / -3.0565 | 0.850 | 0.999 |
| ZERO | roll_3x2 | 28000 | 0.0840 | 0.0910 | -7.73% [[-11.87%, -3.22%]; [-12.43%, -2.71%]] | -6.74% | -10.6740 / -3.7108 | 0.848 | 1.000 |
| RFQ_REL | single_K4 | 46400 | 0.1382 | 0.1792 | -22.89% [[-25.30%, -20.09%]; [-25.77%, -20.05%]] | -22.14% | -7.8914 / -3.2942 | 0.983 | 1.000 |
| RFQ_REL | single_K5 | 28000 | 0.0840 | 0.1178 | -28.67% [[-31.88%, -25.18%]; [-32.30%, -24.79%]] | -27.94% | -11.2068 / -3.9354 | 0.971 | 1.000 |
| RFQ_REL | roll_2x2 | 46400 | 0.1382 | 0.1461 | -5.44% [[-8.39%, -2.03%]; [-8.98%, -1.96%]] | -4.85% | -6.9087 / -3.0565 | 0.850 | 0.999 |
| RFQ_REL | roll_3x2 | 28000 | 0.0840 | 0.1033 | -18.69% [[-22.33%, -14.71%]; [-22.83%, -14.26%]] | -17.81% | -11.1313 / -3.9120 | 0.916 | 1.000 |
| RFQ_ABS | single_K4 | 46400 | 0.1382 | 0.1415 | -2.33% [[-5.38%, +1.19%]; [-5.99%, +1.27%]] | -1.69% | -6.8820 / -3.0052 | 0.809 | 0.999 |
| RFQ_ABS | single_K5 | 28000 | 0.0840 | 0.0890 | -5.66% [[-9.90%, -1.03%]; [-10.46%, -0.52%]] | -4.78% | -10.5167 / -3.6781 | 0.808 | 1.000 |
| RFQ_ABS | roll_2x2 | 46400 | 0.1382 | 0.1461 | -5.44% [[-8.39%, -2.03%]; [-8.98%, -1.96%]] | -4.85% | -6.9087 / -3.0565 | 0.850 | 0.999 |
| RFQ_ABS | roll_3x2 | 28000 | 0.0840 | 0.0910 | -7.73% [[-11.87%, -3.22%]; [-12.43%, -2.71%]] | -6.74% | -10.6740 / -3.7108 | 0.848 | 1.000 |

Median log-wealth (flat $1) and 0.25-Kelly mean/median log-wealth for every variant are in the JSON (`per_window.*.wealth_flat/kelly25`); 0.25-Kelly ruin is >=0.995 in every full-season cell.

### Paired deltas (same legs, rollover minus single-shot)
| Window | Regime | Pair | delta ROI | game 95% CI | date 95% CI | p_used | BH q | Holm p |
|---|---|---|---:|---|---|---:|---:|---:|
| F1 | ZERO | roll_2x2-single_K4 | -3.02% | [-3.14%, -2.90%] | [-3.14%, -2.90%] | 1.0000 | 1.0000 | 1.0000 |
| F1 | ZERO | roll_3x2-single_K5 | -2.11% | [-2.26%, -1.98%] | [-2.25%, -1.99%] | 1.0000 | 1.0000 | 1.0000 |
| F1 | RFQ_REL | roll_2x2-single_K4 | +17.34% | [+16.67%, +18.03%] | [+16.68%, +18.02%] | 0.0010 | 0.0060 | 0.0360 |
| F1 | RFQ_REL | roll_3x2-single_K5 | +9.73% | [+9.10%, +10.36%] | [+9.15%, +10.33%] | 0.0010 | 0.0060 | 0.0360 |
| F2 | ZERO | roll_2x2-single_K4 | -3.19% | [-3.34%, -3.03%] | [-3.37%, -3.00%] | 1.0000 | 1.0000 | 1.0000 |
| F2 | ZERO | roll_3x2-single_K5 | -2.02% | [-2.16%, -1.87%] | [-2.19%, -1.85%] | 1.0000 | 1.0000 | 1.0000 |
| F2 | RFQ_REL | roll_2x2-single_K4 | +17.55% | [+16.71%, +18.43%] | [+16.55%, +18.57%] | 0.0010 | 0.0060 | 0.0360 |
| F2 | RFQ_REL | roll_3x2-single_K5 | +10.23% | [+9.47%, +10.99%] | [+9.38%, +11.08%] | 0.0010 | 0.0060 | 0.0360 |
| pooled | ZERO | roll_2x2-single_K4 | -3.11% | [-3.21%, -3.00%] | [-3.21%, -2.99%] | 1.0000 | 1.0000 | 1.0000 |
| pooled | ZERO | roll_3x2-single_K5 | -2.07% | [-2.17%, -1.97%] | [-2.18%, -1.96%] | 1.0000 | 1.0000 | 1.0000 |
| pooled | RFQ_REL | roll_2x2-single_K4 | +17.45% | [+16.86%, +18.00%] | [+16.83%, +18.06%] | 0.0010 | 0.0060 | 0.0360 |
| pooled | RFQ_REL | roll_3x2-single_K5 | +9.98% | [+9.50%, +10.47%] | [+9.48%, +10.54%] | 0.0010 | 0.0060 | 0.0360 |

### Breakeven per-extra-leg markup
The pooled `roll_2x2` ROI is -5.44%; the grid varies the single-shot K=4 multiplier `exp(b1*log(4/2))` and recomputes its ROI (delta = single_K4 - roll_2x2). The crossing is b1=-0.0487; the empirically fitted b1=-0.3381, i.e. steeper than breakeven (rollover favoured).

| b1 grid | single_K4 ROI | delta vs rollover |
|---:|---:|---:|
| -0.5000 | -31.68% | -26.24% |
| -0.4500 | -29.09% | -23.65% |
| -0.4000 | -26.38% | -20.94% |
| -0.3500 | -23.57% | -18.13% |
| -0.3000 | -20.68% | -15.25% |
| -0.2500 | -17.74% | -12.31% |
| -0.2000 | -14.76% | -9.32% |
| -0.1500 | -11.73% | -6.29% |
| -0.1000 | -8.65% | -3.21% |
| -0.0500 | -5.52% | -0.08% |
| -0.0000 | -2.33% | +3.11% |

## Dec 2026 forward sanity check (secondary, real executable asks, zero refit)
7146 NBA legs on 13 dates from `fs_parlay_forward_legs.parquet` with `price_source=kalshi_ask`, Dec 1-16 2026 only; Nov 28-29 excluded; rows with non-finite ask/model dropped. Approval features are absent, so no Efron filter is applied here. This is a zero-refit execution sanity check, never a pass/fail gate and never pooled with F1/F2.

| Arch | n | dates | hit | mean ask | ROI contract | ROI_eq | price |
|---|---:|---:|---:|---:|---|---|---|
| kalshi_ask_K2 | 240 | 12 | 0.7250 | 0.6941 | +1.76% | +1.52% | kalshi_ask (executable) |
| kalshi_ask_K4 | 160 | 8 | 0.5125 | 0.4873 | +1.04% | +3.14% | kalshi_ask (executable) |

## Multiplicity and evaluator/promotion
48 tests registered; 36 enter the primary BH/Holm family (24 ZERO/RFQ_REL ROI + 12 paired deltas) and 12 RFQ_ABS sensitivity ROI tests receive a separate correction. Minimum primary BH q=0.0060, minimum Holm p=0.0360, 6 tests significant under BH.
Frozen evaluator: 36 variants run (`frozen_evaluator.py eval --study-id FBQ-148 --variant-id ...`), 36 returned cleanly; compact metrics in `fbq148_work/eval/`. Headline slice `pooled_roll_2x2_rfq_rel`: n=46400, hit=0.1382, evaluator post-fee ROI=-4.85%, contract ROI=-5.44%, game CI [-8.39%, -2.03%], date CI [-8.98%, -1.96%].
`blind_recompute.py --preds fbq148_efron_two_stage_rollover_vs_rfq_tax_preds.csv --claims fbq148_work/headline_claims.json --claims-path headline`: **PROMOTE_OK** (n=46400, blocks=[]).

## Verdict
**NO EDGE.** Every full-season fold and pooled cell has negative post-fee contract ROI; the headline rollover ROI -5.44% has both cluster CI upper bounds below zero, so the pre-registered EDGE gate (ROI>0, both CI lower bounds>0, n>=50, BH q<=0.05, executable asks, blind PROMOTE_OK) fails. Prices for F1/F2 are book proxies with a modelled RFQ markup, not executable RFQ fills, so EDGE cannot be certified; the Dec 2026 real-ask panel is a short secondary check only.

## Why it worked or failed
Under zero markup the single-shot K=4 beats the 2x2 rollover by +3.11% pooled (the rollover pays the taker fee twice on two large K=2 asks). Applying the empirical per-extra-leg markup flips the ranking: the rollover outperforms single_K4 by +17.45% pooled (game CI [+16.86%, +18.00%], date CI [+16.83%, +18.06%], BH q=0.0060) and outperforms single_K5 by +9.98% with the 3x2 stage. The mechanism is therefore supported at the level of the *ranking*: the fitted b1=-0.3381 is far beyond the breakeven b1=-0.0487. It does not translate into positive ROI because the double taker fee plus the surviving left tail still make both architectures negative EV on proxy prices, and because the K=2-5 region is an extrapolation of a fill curve whose support is 8-111 legs (only 8/178 fitted fills have n_legs<=7).

## Limitations
- Historical F1/F2 asks are best-sportsbook implied-probability proxies; the RFQ regimes apply a fitted, conditional-association markup curve to those proxies, not observed RFQ fills at K=2-5. Proxy ROI alone cannot earn EDGE.
- The RFQ fill curve is fit on large combos (median n_legs ~32, conc_max ~4); only 1-2-leg and 3-4-leg bins have 1 and 2 fills. The absolute curve extrapolates to fill/fair>1 at K=2-5, hence the pre-registered incremental `RFQ_REL` primary and the clipped `RFQ_ABS` sensitivity (numerically identical to ZERO after clipping).
- Leg-matched pairing uses the same legs in both architectures, but stage 2 is drawn from the next test-season slate date and cross-game vs stage 1; ticket sampling is stratified to identical anchor dates and 200 draws/date, so perceived-draw noise is shared but cross-slate availability is limited (~2.7 games/date).
- Game clustering uses the stage-1 anchor gid; a ticket spans 4-5 games, so this is an approximation to full multi-game clustering. Date clustering uses the anchor date.
- The approval label is the FBQ-074 meta-logit flag (FBQ-134's Efron interpretation), not a separately fitted Efron/NPMLE posterior per row; thresholds are train-only and fixed from the parent.
- Dec 2026 forward asks are executable but short (8-12 dates), carry no approval filter (features missing), and are not pooled into the primary OOS verdict. Daily flat-$1 and 0.25-Kelly log-wealth paths are date-block bootstrap simulations, not realised betting accounts.
- No SQLite database, trading API, RFQ, recorder, live model or daemon was touched; Nov 28-29 2026 rows were excluded from every fit; no secrets were read or written.

## 5-line summary
1. OOS metric (pooled F1+F2, headline `roll_2x2` under RFQ_REL): n=46400, hit 0.1382, post-fee contract ROI -5.44% (evaluator equal-capital -4.85%); paired rollover-minus-single_K4 delta +17.45%.
2. 95% CI: headline ROI game [-8.39%, -2.03%], date [-8.98%, -1.96%]; delta game [+16.86%, +18.00%], date [+16.83%, +18.06%]; primary min BH q=0.0060, min Holm p=0.0360; blind_recompute PROMOTE_OK.
3. Mechanism: the fitted per-extra-leg log(fill/fair) slope -0.3381 exceeds the -0.0487 breakeven, so under the empirical RFQ tax the 2x2 rollover outperforms single_K4 by +17.45%; under zero markup the single-shot wins by +3.11%. Both ROIs remain negative.
4. Verdict: **NO EDGE** — no cell has positive post-fee ROI on executable prices with cluster CIs above zero; 36 primary tests, 36 evaluator variants, DEC-2026 real-ask check is secondary only.
5. Artifacts: `fbq148_efron_two_stage_rollover_vs_rfq_tax.py`, `fbq148_efron_two_stage_rollover_vs_rfq_tax.json`, `fbq148_efron_two_stage_rollover_vs_rfq_tax.md`, `fbq148_efron_two_stage_rollover_vs_rfq_tax_preds.csv`; pre-registration `fbq148_preregistration.md`; compact evaluator/preds in `fbq148_work/`.
