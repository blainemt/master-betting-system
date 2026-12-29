# FBQ-245: Low-Total / Slow-Pace Regime SGP

**Verdict: NO EDGE** | generated 2026-12-22T22:35:22.399225

Hypothesis: in structurally low-total / slow-pace games, pairing game Under (or opponent +cushion) with secondary/non-star NO prop alt rungs has joint-hit lift beating Kalshi combo pricing and fees.

## 1. Data and method
- Prop alt-rung panel: `fs_parlay_legs.parquet` (NO side, alt rungs, ask/fair/hit).
- Player roles (pregame, no outcome leakage): NBA team rank >2 by prior mean stat; NHL bottom half of team skaters by prior TOI; NFL team rank >2 by prior targets.
- Low-total regime (cutoffs fit only on training folds): NBA bottom-quartile pregame total (`<=` train q25); NHL total <=5.5; NFL total <=40.5.
- A leg variants: (a) game Under at closing total; (b) opponent +cushion (+1.5 NHL, +3.5 NBA/NFL).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. F3 2026-27 not estimable (no full-season 2026-27 prop+game-total panel).
- Observed K=2 haircut from `rfq_fills.csv`: multiplier **0.9987** (n_K2=1). Combo-premium sensitivity multiplier (median across combos legs files): 2.856 (n=26).
- Fee formulas: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.
- Multiplicity: BH and Holm across all cells, per metric; bootstrap B=1000 game- and date-clustered.

## 2. OOS cell results

| Sport | Fold | A leg | Market | n pairs | games | hitA | hitB | hitBoth | expected | lift | lift CI(game) | lift CI(date) | ROI ind | ROI K2 | ROI K2 CI(date) | q_BH(ROI K2) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|
| NBA | F1 | game_under | ast | 6846 | 134 | 0.525 | 0.880 | 0.475 | 0.424 | 1.121 | [0.934, 1.299] | [0.918, 1.327] | +7.04% | +7.17% | [-12.26%, +26.89%] | 0.672 |
| NBA | F1 | game_under | pts | 14858 | 135 | 0.532 | 0.769 | 0.423 | 0.366 | 1.157 | [0.966, 1.336] | [0.962, 1.360] | +9.66% | +9.80% | [-8.63%, +29.05%] | 0.672 |
| NBA | F1 | game_under | tpm | 5675 | 135 | 0.531 | 0.907 | 0.488 | 0.435 | 1.122 | [0.939, 1.301] | [0.931, 1.317] | +7.31% | +7.44% | [-10.87%, +26.08%] | 0.672 |
| NBA | F1 | opp_cushion | ast | 6846 | 134 | 0.556 | 0.880 | 0.495 | 0.492 | 1.007 | [0.944, 1.075] | [0.940, 1.079] | -3.24% | -3.12% | [-9.58%, +3.83%] | 0.672 |
| NBA | F1 | opp_cushion | pts | 14858 | 135 | 0.569 | 0.769 | 0.446 | 0.424 | 1.052 | [0.990, 1.108] | [0.995, 1.113] | +0.43% | +0.56% | [-4.83%, +6.43%] | 0.883 |
| NBA | F1 | opp_cushion | tpm | 5675 | 135 | 0.572 | 0.907 | 0.524 | 0.504 | 1.041 | [0.982, 1.099] | [0.984, 1.107] | +0.10% | +0.22% | [-5.25%, +6.63%] | 0.920 |
| NBA | F2 | game_under | ast | 2551 | 54 | 0.514 | 0.872 | 0.460 | 0.431 | 1.068 | [0.789, 1.362] | [0.759, 1.363] | +2.06% | +2.18% | [-27.39%, +30.45%] | 0.883 |
| NBA | F2 | game_under | pts | 5794 | 54 | 0.512 | 0.763 | 0.414 | 0.371 | 1.115 | [0.827, 1.409] | [0.803, 1.419] | +5.80% | +5.93% | [-23.72%, +34.82%] | 0.846 |
| NBA | F2 | game_under | tpm | 2144 | 54 | 0.511 | 0.919 | 0.479 | 0.440 | 1.088 | [0.810, 1.379] | [0.792, 1.381] | +4.12% | +4.25% | [-24.12%, +32.25%] | 0.878 |
| NBA | F2 | opp_cushion | ast | 2551 | 54 | 0.532 | 0.872 | 0.483 | 0.501 | 0.964 | [0.869, 1.055] | [0.872, 1.068] | -7.26% | -7.15% | [-16.06%, +2.86%] | 0.459 |
| NBA | F2 | opp_cushion | pts | 5794 | 54 | 0.543 | 0.763 | 0.425 | 0.432 | 0.984 | [0.905, 1.061] | [0.900, 1.071] | -5.97% | -5.85% | [-13.85%, +2.53%] | 0.459 |
| NBA | F2 | opp_cushion | tpm | 2144 | 54 | 0.556 | 0.919 | 0.516 | 0.512 | 1.007 | [0.922, 1.091] | [0.924, 1.101] | -3.10% | -2.98% | [-11.00%, +6.08%] | 0.672 |
| NFL | F1 | game_under | player_reception_yds | 654 | 38 | 0.456 | 0.531 | 0.271 | 0.261 | 1.036 | [0.642, 1.417] | [0.742, 1.368] | -13.13% | -13.02% | [-37.75%, +14.86%] | 0.672 |
| NFL | F1 | opp_cushion | player_reception_yds | 654 | 38 | 0.584 | 0.531 | 0.312 | 0.344 | 0.907 | [0.747, 1.058] | [0.784, 1.071] | -19.27% | -19.17% | [-30.23%, -4.61%] | 0.096 |
| NFL | F2 | game_under | player_reception_yds | 685 | 33 | 0.463 | 0.518 | 0.260 | 0.250 | 1.039 | [0.639, 1.470] | [0.681, 1.451] | -13.22% | -13.12% | [-43.00%, +21.39%] | 0.672 |
| NFL | F2 | opp_cushion | player_reception_yds | 685 | 33 | 0.618 | 0.518 | 0.337 | 0.318 | 1.062 | [0.870, 1.272] | [0.865, 1.257] | -6.02% | -5.91% | [-23.31%, +11.42%] | 0.672 |
| NHL | F1 | game_under | player_points | 9 | 6 | 0.111 | 0.556 | 0.111 | 0.268 | 0.415 | [0.000, 1.631] | [0.000, 1.644] | -64.81% | -64.76% | [-100.00%, +38.76%] | 0.459 |
| NHL | F1 | game_under | player_shots_on_goal | 62 | 35 | 0.258 | 0.435 | 0.129 | 0.230 | 0.561 | [0.199, 0.971] | [0.210, 1.015] | -53.27% | -53.21% | [-82.49%, -15.36%] | 0.096 |
| NHL | F1 | opp_cushion | player_points | 9 | 6 | 0.333 | 0.556 | 0.222 | 0.385 | 0.577 | [0.000, 1.244] | [0.000, 1.273] | -48.31% | -48.25% | [-100.00%, +14.21%] | 0.459 |
| NHL | F1 | opp_cushion | player_shots_on_goal | 62 | 35 | 0.742 | 0.435 | 0.323 | 0.357 | 0.903 | [0.589, 1.231] | [0.615, 1.221] | -19.53% | -19.43% | [-45.25%, +8.92%] | 0.459 |
| NHL | F2 | game_under | player_points | 4 | 4 | 0.500 | 0.500 | 0.000 | 0.336 | 0.000 | [0.000, 0.000] | [0.000, 0.000] | -100.00% | -100.00% | [-100.00%, -100.00%] | 0.000 |
| NHL | F2 | game_under | player_shots_on_goal | 62 | 25 | 0.839 | 0.516 | 0.435 | 0.238 | 1.830 | [1.224, 2.371] | [1.256, 2.410] | +52.91% | +53.10% | [+5.20%, +101.59%] | 0.180 |
| NHL | F2 | opp_cushion | player_points | 4 | 4 | 1.000 | 0.500 | 0.500 | 0.494 | 1.012 | [0.000, 2.024] | [0.000, 2.024] | -8.37% | -8.25% | [-100.00%, +83.49%] | 0.846 |
| NHL | F2 | opp_cushion | player_shots_on_goal | 62 | 25 | 0.823 | 0.516 | 0.419 | 0.365 | 1.147 | [0.779, 1.536] | [0.786, 1.525] | +2.34% | +2.47% | [-29.90%, +36.14%] | 0.883 |

## 3. Gate checks
- EDGE: **False** (positive post-fee OOS ROI with date-clustered CI > 0 at K=2 haircut, both F1 and F2, BH q<=0.05).
- DEPLOYABLE FIX: **False** (lift >1.10x and clustered CI >1.05x in both F1 and F2).
- Rule: **NO EDGE**.

## 4. Regime coverage
- NBA F1: NBA q25 total <= 221.0; train low-total legs=20644, test low-total legs=27379
- NBA F2: NBA q25 total <= 220.5; train low-total legs=47390, test low-total legs=10489
- NHL F1: NHL total <= 5.5; train low-total legs=118, test low-total legs=71
- NHL F2: NHL total <= 5.5; train low-total legs=189, test low-total legs=66
- NFL F1: NFL total <= 40.5; train low-total legs=1201, test low-total legs=654
- NFL F2: NFL total <= 40.5; train low-total legs=1855, test low-total legs=685

## 5. Limitations
- odds_hist.db has player props only, no game totals or final scores; game total/margin outcomes came from existing derived game tables.
- NBA game-total closing odds are not present locally; NBA Under fair probability is a walk-forward logistic model on closing total line, used as both pA and ask proxy.
- NFL/NHL game Under prices use closing total odds (vig-inclusive ask for NFL under_odds, NHL close_d_under).
- Opponent +cushion leg has no historical alt-spread ask locally; pA proxy is the training-fold low-total empirical cushion hit rate.
- Only one K=2 RFQ fill exists in rfq_fills.csv; observed multiplier is fill_price / implied product of leg asks (~0.999).
- No 2-leg combos exist in real_kalshi_combos.jsonl; premium sensitivity uses median multiplier across available 4-96 leg combos.
- F3 2026-27 YTD not estimable on the full historical protocol; Dec 1-22 forward legs lack matching 2026-27 game-total outcomes.

Forward Dec 1-22 sanity: Dec 1-22 2026 zero-refit forward legs are available for NBA/NHL (fs_parlay_forward_legs.parquet), but 2026-27 game-total outcome/price tables are not available for NBA and are sparse for NHL in allowed derived sources; forward execution check not estimable without new data.
