# FBQ-160 — RFQ-markup-aware ticket architecture x sizing portfolio compounding ($10 start)

Pillar: betting_strategies | Parents: SLQ-012, FBQ-143, FBQ-082 | Research only. No bets, no RFQs, no trading APIs, no SQLite opened, nothing committed or pushed beyond local commit.

## 1. Hypothesis (pre-registered, unchanged)
Cross-game (conc_max=1) vs high-corr (conc_max=2) ticket and round-robin portfolios, compounded from $10, under the Kalshi RFQ markup curve. Architectures: (a) K=1 singles, (b) K=2 cross-game, (c) K=3 cross-game, (d) K=5 cross-game, (e) K=3 with one high-corr same-game pair, (f) 2-of-4 round-robin. Sizing: $1 flat per ticket, and fractional Kelly 0.10 and 0.25.

## 2. Pre-registered rules (fixed before the test seasons were scored)
- Leg eligibility: p_model - ask >= 0.05 and 0.02 <= ask <= 0.98.
- At most 5 tickets per slate; at most 2 correlated tickets per slate; round-robin is one 4-leg block per slate (6 pair tickets, $1 each).
- Cross-game tickets use distinct gids. Correlated pairs use the same gid with distinct `player_key`, plus one leg from another game. (A first run that allowed same-player pairs produced duplicate-event tickets with inflated ROI. It was fixed and rerun. The reported results are from the fixed run only.)
- Ticket probability p_joint = prod(p_i), independence assumed. Ticket price a_post = prod(ask_i). Singles have H=1. For K>=2, a_eff = a_post / H(K, conc), where H = filled_allin_mult / posted_mult from the RFQ fit.
- Fee = ceil(7 a (1-a)) / 100 per $1-face contract, with a = a_eff.
- Ticket ROI (prompt formula, contract-weighted) = sum(y - c) / sum(c), c = a_eff + fee.
- Kelly: f* = (p_joint - c)/(1 - c), scaled by 0.10 or 0.25, total capped at 1.0 of bankroll per slate.
- Bankroll: <redacted> start, 1,000 date-block bootstrap trajectories (dates resampled with replacement) plus the chronological path.
- Headline slice: pooled OOS, K=3 cross-game, $1 flat.

## 3. Data
- **RFQ markup (fit):** `data/real_kalshi_combos.jsonl` (read-only), rows with `filled_allin_mult`, `posted_mult`, `n_legs` and game info, excluding 2026-11-28/29. **Only 70 rows across 6 dates.** Two rows have an exact conc_max; the rest use the proxy conc = n_legs / n_distinct_games.
- **Leg panel (primary):** `fs_parlay_legs.parquet`, seasons 2023-24 (282,345 rows), 2024-25 (338,106 test rows), 2025-26 (329,520 test rows). Prices are **proxies** (`translated_main_fair`, `consensus_main`, `book_contract`, `book_game_contract`); none is an executable Kalshi ask.
- **Forward (secondary):** `fs_parlay_forward_legs.parquet`, `price_source = kalshi_ask`, Dec 2026 only, 58,866 legs on 43 dates after excluding 2026-11-28/29 and rows without stored `f_p_model`.
- **Not used:** master.db, pm.db, snapshots.db, odds_hist.db (no SQLite opened at all), and no `data/` recursive grep.

## 4. Folds
| fold | train | test | train rows | test rows | gid overlap (sport,gid) |
|---|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | 282,345 | 338,106 | 0 |
| F2 | 2023-24, 2024-25 | 2025-26 | 620,451 | 329,520 | 0 |
| FWD | none (zero refit, stored `f_p_model`) | Dec 1-16 2026 kalshi_ask | n/a | 58,866 | n/a |

There is no 2026-27 season in `fs_parlay_legs` (its last date is 2026-04-16), so the Dec 2026 forward panel is the only 2026-27 segment.

**Leg model.** LightGBM (300 trees, 31 leaves, min_child 300), trained only on the train seasons. Features are the `f_*` columns minus excluded families (`f_p_model`, `f_p_market`, `f_shifts`, `f_toi`, `f_pp_toi`, `f_toi_trend`, `f_snap`, `f_target_share`, `f_wopr`, `f_route`, `f_close_ml`, `f_close_tot`, `f_implied`, `f_spread`, `f_total`, `f_abs_spread`), plus ask, fair, alt_dist, line and sport. This is a conservative subset, not an audited leakage review.

**Leg-level calibration on eligible legs (proxy asks).**
- F1: n=10,240; mean p 0.774, mean hit 0.749, mean ask 0.704; Brier model 0.17475 vs ask 0.17534.
- F2: n=8,484; mean p 0.837, mean hit 0.834, mean ask 0.771; Brier model 0.17578 vs ask 0.17649.

The model barely beats the proxy ask. The gap between mean ask (0.70 to 0.77) and mean hit (0.75 to 0.83) is large for a real market, which suggests the proxy prices are systematically low. This is the main reason the proxy-price singles result is not executable.

## 5. RFQ markup fit
Model: log(H) = a + b * n_legs + c * conc, OLS, 70 rows, date-cluster bootstrap CI (2000 draws).

| term | coef | 95% CI (date cluster) |
|---|---|---|
| const | -0.263 | [-0.411, +0.312] |
| n_legs | -0.0112 | [-0.0264, +0.0021] |
| conc | -0.0013 | [-0.320, +0.059] |

Median H = 0.615. Implied H (K, conc=1): K2 0.751, K3 0.743, K5 0.726.

**The SLQ-012 leg-count coefficient (-0.3381 on log(fill/fair)) is not reproduced.** The CI for the n_legs coefficient excludes -0.3381. The fit here is on a different target (fill/posted rather than fill/fair) and uses 6 dates, so the markup is effectively a near-constant ~25% haircut for K>=2 with a very wide interval. Treat H as a rough pricing penalty, not a curve.

## 6. Results

### 6a. Primary walk-forward (per season and pooled OOS), $1 flat

Contract-weighted ROI (prompt formula) with game-clustered and date-clustered 95% CIs (2000 draws). Dollar-stake ROI is the evaluator's `roi_post_fee` ($1 per ticket), which is the number a $1-flat bankroll actually earns. The two can disagree sharply, so both are shown. BH and Holm are over all 72 tests (54 historical + 18 forward; sizing variants share preds, so duplicates are counted, which is conservative).

| slice | arch | n | contract ROI [game CI] [date CI] | dollar ROI | BH q | Holm p | P(ruin<$1) | P(>=$100) | P(>=$1000) | req leg edge pp | realized leg edge pp |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 2024-25 | a singles | 853 | +0.033 [-0.024,+0.086] [-0.025,+0.085] | -0.300 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 1.57 | 10.80 |
| F1 | b K2 cross | 749 | -0.141 [-0.208,-0.070] [-0.213,-0.078] | -0.477 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 9.38 | 9.92 |
| F1 | c K3 cross | 638 | -0.093 [-0.199,+0.005] [-0.204,+0.016] | -0.501 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 9.16 | 9.43 |
| F1 | d K5 cross | 271 | -0.436 [-0.845,-0.017] [-0.920,-0.002] | -0.881 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 18.07 | 9.74 |
| F1 | e K3 corr | 301 | -0.040 [-0.176,+0.091] [-0.179,+0.083] | -0.539 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 4.39 | 9.84 |
| F1 | f RR 2of4 | 732 | -0.229 [-0.323,-0.139] [-0.351,-0.117] | -0.791 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 7.19 | 11.54 |
| F2 2025-26 | a singles | 803 | +0.101 [+0.061,+0.137] [+0.061,+0.137] | +0.103 | 0.006 | 0.036 | 0.006 | 0.302 | 0.000 | 1.91 | 9.40 |
| F2 | b K2 cross | 692 | -0.083 [-0.135,-0.037] [-0.139,-0.030] | -0.088 | 1.000 | 1.000 | 0.998 | 0.000 | 0.000 | 13.28 | 8.72 |
| F2 | c K3 cross | 449 | -0.031 [-0.122,+0.056] [-0.123,+0.062] | -0.065 | 1.000 | 1.000 | 0.933 | 0.000 | 0.000 | 8.78 | 8.32 |
| F2 | d K5 cross | 39 | +0.013 [-0.316,+0.292] [-0.509,+0.254] | -0.488 | 1.000 | 1.000 | 0.944 | 0.000 | 0.000 | 8.33 | 8.10 |
| F2 | e K3 corr | 280 | +0.051 [-0.051,+0.147] [-0.049,+0.152] | +0.056 | 1.000 | 1.000 | 0.221 | 0.000 | 0.000 | 8.95 | 9.20 |
| F2 | f RR 2of4 | 270 | -0.071 [-0.155,+0.009] [-0.169,+0.028] | -0.190 | 1.000 | 1.000 | 0.998 | 0.000 | 0.000 | 11.84 | 9.12 |
| **pooled OOS** | a singles | 1656 | **+0.074 [+0.042,+0.105] [+0.044,+0.105]** | -0.106 | 0.006 | 0.036 | 1.000 | 0.000 | 0.000 | 1.73 | 10.12 |
| **pooled** | **c K3 cross (headline)** | **1087** | **-0.057 [-0.122,+0.014] [-0.130,+0.009]** | -0.323 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 9.00 | 8.97 |
| pooled | b K2 cross | 1441 | -0.105 [-0.146,-0.066] [-0.148,-0.063] | -0.292 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 11.25 | 9.35 |
| pooled | d K5 cross | 310 | -0.263 [-0.571,+0.012] [-0.636,+0.020] | -0.832 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 16.84 | 9.53 |
| pooled | e K3 corr | 581 | +0.021 [-0.056,+0.095] [-0.062,+0.098] | -0.255 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 6.59 | 9.53 |
| pooled | f RR 2of4 | 1002 | -0.144 [-0.208,-0.086] [-0.222,-0.067] | -0.632 | 1.000 | 1.000 | 1.000 | 0.000 | 0.000 | 8.44 | 10.89 |

Note: singles (+7.4%) and the corr pair (+2.1%) are the only architectures with positive contract-weighted ROI pooled. Singles' dollar-stake ROI is negative (-10.6%); the corr pair's is also negative (-25.5%). Contract weighting favours high-cost, high-hit tickets, so the sign flips with the weighting. The bankroll sim uses dollar stakes, so the dollar figure is the relevant one for compounding.

### 6b. Sizing (pooled OOS): Kelly 0.10 and 0.25 vs flat

| arch | sizing | P(ruin<$1) | P(>=$100) | P(>=$1000) | chron final $ | boot median $ | median geo growth /slate |
|---|---|---|---|---|---|---|---|
| a singles | flat | 1.000 | 0.000 | 0.000 | 0.00 | — | -0.0579 (floor) |
| a singles | k10 | 0.003 | 0.030 | 0.000 | 14.89 | 15.57 | +0.0011 |
| a singles | k25 | 0.413 | 0.228 | 0.019 | 4.96 | 4.71 | -0.0019 |
| b K2 cross | k10 | 0.000 | 0.000 | 0.000 | 2.77 | 2.75 | -0.0032 |
| c K3 cross | k10 | 0.000 | 0.000 | 0.000 | 5.61 | 5.63 | -0.0015 |
| d K5 cross | k10 | 0.000 | 0.000 | 0.000 | 9.29 | 9.32 | -0.0002 |
| e K3 corr | k10 | 0.000 | 0.000 | 0.000 | 2.39 | 2.39 | -0.0036 |
| f RR | k10 | 0.905 | 0.000 | 0.000 | 0.74 | 0.74 | -0.0065 |
| c K3 cross | k25 | 0.014 | 0.000 | 0.000 | 2.27 | 2.26 | -0.0037 |

Flat $1 per ticket with a $10 bankroll ruins ~100% of trajectories for every architecture (the stake does not shrink with the bankroll). Kelly only grows the bankroll for singles, and only under the proxy price; for all cross-game and round-robin architectures the Kelly median growth is negative.

### 6c. Dec 1-16 2026 forward sanity check (zero refit, real kalshi_ask, stored f_p_model)

| variant | n | contract ROI [game CI] | dollar ROI | BH q | hit rate | mean p_joint | P(ruin) |
|---|---|---|---|---|---|---|---|
| a singles flat | 215 | -0.004 [-0.299,+0.275] | -0.128 | 1.000 | 0.326 | 0.713 | 0.923 |
| b K2 flat | 214 | -0.184 [-0.603,+0.286] | -0.288 | 1.000 | 0.140 | 0.503 | 0.974 |
| c K3 flat | 203 | -0.030 [-0.791,+0.864] | +0.048 | 1.000 | 0.069 | 0.345 | 0.936 |
| d K5 flat | 202 | -0.629 [-1.000,-0.063] | -0.610 | 1.000 | 0.010 | 0.157 | 1.000 |
| e K3 corr flat | 9 | +0.477 [-0.610,+1.538] | +0.451 | 1.000 | 0.444 | 0.544 | 0.000 |
| f RR flat | 246 | -0.210 [-0.485,+0.086] | -0.375 | 1.000 | 0.118 | 0.463 | 0.999 |

Interpretation:
- The stored NCAAB `f_p_model` is badly overconfident on the legs it selects. On eligible NCAAB legs the mean p is 0.709 against a hit rate of 0.553. Singles' hit rate is 0.326 against mean p 0.713.
- The e-variant n=9 is too small to read. Its +48% ROI is noise.
- The forward panel is a sanity check only. It does not confirm any architecture.

## 7. Multiplicity
- 72 ROI tests in total: 54 historical (3 slices x 6 archs x 3 sizings) and 18 forward (6 archs x 3 sizings).
- BH and Holm are applied over all 72 (`bh_q`, `holm_p` in the JSON). Sizing variants share ticket-level preds, so each ticket test is counted three times. This over-counts and is conservative.
- Minimum BH q = 0.006, reached only by singles on F2 and pooled. Holm = 0.036 for singles pooled.
- All cross-game, round-robin and corr variants have BH q = 1.000 pooled.
- Singles survives BH/Holm, but its ROI is on proxy prices and its dollar ROI is negative pooled. It fails the executable-price gate, so multiplicity does not rescue it.

## 8. Verdict
**NO EDGE** for all six architectures under all three sizings.

- The EDGE gate requires executable prices (post-fee ROI > 0, clustered CI lower bound > 0, n >= 50, BH q <= 0.05, blind PROMOTE_OK). Only singles on proxy prices passes the statistical part (pooled BH q 0.006, Holm 0.036, and blind PROMOTE_OK on arithmetic); the prices are proxies, so the gate fails.
- The only executable-price evidence (Dec 2026, kalshi_ask) gives singles ROI -0.4% with CI [-30%, +28%]. Dollar-stake ROI is -12.8%.
- The DEPLOYABLE FIX gate is not met. The RFQ-markup pricing effect (H ~ 0.75 for K>=2) is the one consistent finding, but it rests on 70 rows and 6 dates, so it is not strong enough to recommend a fix. Sizing changes cannot create edge that the legs do not have.
- Blind recompute on the headline (pooled, K3 cross, flat): **PROMOTE_OK** on arithmetic only (n=1087, contract ROI -0.056889, hit rate 0.412144 all match). This confirms the arithmetic and says nothing about edge.

## 9. Why it worked / failed
- **Worked (mechanism, as expected):** multi-leg RFQ tickets carry a ~25% haircut on the posted combo price, so a K-leg cross-game ticket must beat a much higher break-even probability. The same leg edge that clears singles does not clear K>=2 tickets once H is applied. Pooled contract ROI: singles +7.4%, K2 -10.5%, K3 -5.7%, K5 -26.3%, RR -14.4%.
- **Failed:** the leg-level edge is not real. Realized leg hit rates sit close to the model p, and the proxy ask is far below the realized hit rate. The apparent singles edge is a proxy-price artifact. The forward executable panel shows no edge.
- **Corr pair (e):** it looks best of the multi-leg architectures (pooled +2.1%), but the sample is small (n=581), its CI spans zero, and its dollar-stake ROI is -25.5%. An earlier run that allowed same-player pairs gave +4.3% pooled; those duplicate-event pairs were removed, which is why the figure moved.

## 10. Limitations
- **Proxy prices.** Historical prices in `fs_parlay_legs` are translated/consensus/book proxies. Only Dec 2026 has real Kalshi asks, and that panel is small (215 singles, 9 corr).
- **RFQ markup fit.** 70 rows, 6 dates, proxy conc for most rows, and the SLQ-012 leg-count coefficient is not reproduced. H is a rough constant.
- **Independence.** p_joint = prod(p_i), including for correlated same-game pairs. Joint correlation was not modelled, so the corr architecture is under-specified.
- **Leg model.** A conservative LightGBM subset with no full leakage audit. The model barely beats the proxy ask (Brier improvement ~0.0006).
- **Clustering.** Game-cluster bootstrap uses each ticket's first gid as the cluster (approximate).
- **Kelly.** Sized on independence-based p_joint, with per-slate sum capped at 1.0.
- **Forward panel.** Stored `f_p_model` (not walk-forward refit). Not validated against a fold.
- **No 2026-27 walk-forward** (no full 2026-27 season in the panel); Dec 2026 is zero-refit only.

## 11. Five-line summary
1. OOS (pooled 2024-25 + 2025-26, $1 flat): headline K3 cross-game contract ROI -5.7% (CI [-12.2%, +1.4%] game-clustered); singles +7.4% (CI [+4.2%, +10.5%]) on proxy prices only.
2. Mechanism: RFQ combo haircut H ~ 0.75 (70 rows, 6 dates) makes K>=2 tickets unprofitable at observed leg edge; flat $1 with a $10 bankroll ruins ~100% of paths.
3. Dec 2026 real-ask check (zero refit): singles -0.4% (CI [-29.9%, +27.5%]), stored NCAAB model overconfident (p 0.71 vs hit 0.55).
4. Verdict NO EDGE (all six archs, all sizings); blind recompute PROMOTE_OK on arithmetic only; singles survives BH q 0.006 but fails the executable-price gate.
5. Artifacts: research/freebuff_runs/fbq160_rfq_markup_aware_ticket_portfolio_compounding.{py,json,md}, _preds.csv, fbq160_work/ (per-variant preds, 72 frozen-evaluator logs, blind_recompute_headline.json).
