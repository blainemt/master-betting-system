# FBQ-998 — Overlap-aware fractional Kelly from $10 to $1M (research only)

Generated: 2026-12-31T07:43:35.298513+00:00  |  Preregistration: `fbq998_preregistration.json`  |  Cutoff ET slate_date <= 2026-12-27  |  Research only; no live changes, no bets.

## Verdict
- **EDGE gate: NO EDGE** (real all-leg ROI -2.21%; model-minus-market Brier 0.0010; B1 close gate: INCONCLUSIVE (closing-market B1 unavailable in local Dec-2026 F3 logs)).
- **No synthetic-ask ROI claim. No translated_main_fair rows. Exact ceil taker fee embedded.**

## Data audit
- Complete Kalshi tickets window: 465 tickets, 64 ET nights, 12 winners, 2026-09-23..2026-12-27. Combo ledger lines read: 2986. Multiple source counts: {'direct': 431, 'global_median': 34}. Posted/direct median haircut: 0.653 (rows=228). Fill multiple median=142.9x, p90=778.9x, frac>=100x=61.08%, frac>=250x=35.70%.
- Ticket leg model coverage: tickets fully matched 75.05%; legs matched 12281/14243. Stake_cap median=1.5, max_tickets_per_game median=4.0.
- Real OOS leg panel: 7850 graded legs, 46 ET dates (2026-10-21..2026-12-27), sports={'nba': 5226, 'nhl': 1207, 'nfl': 723, 'cbb': 662, 'cfb': 32}.
- F3 OOS leg panel: 35145 legs, 20 ET dates (2026-12-03..2026-12-27), sports={'nba': 20217, 'cbb': 11150, 'nhl': 3778}, coverage gate (>=15 dates & >=23k legs)=True.
- Historical pretrain: 309562 rows; sports={'nba': 143106, 'nfl': 78717, 'cbb': 67913, 'nhl': 19826}; years={'2023': 40807, '2024': 95378, '2025': 120804, '2026': 52573}. Sources: {"NBA": "consensus_main (hist_nba.parquet)", "NCAAB": "book_game_contract (ncaab_hist.parquet)", "NFL/NHL": "book_contract (nfl_nhl_hist.parquet)", "translated_main_fair": 0}.

## OOS leg model, ROI cells, calibration, placebo
- Model features: logit_ask, logit_model, gap_ask, fee, ask, side_no, model_avail, mc_points, mc_rebounds, mc_assists, mc_threes, mc_total, mc_spread, mc_moneyline, mc_goal, mc_saves, mc_sog, mc_receptions, mc_yards, mc_td, mc_other, sp_nba, sp_nfl, sp_nhl, sp_cbb, sp_cfb. Walk-forward strictly earlier ET dates with historical L2 prior; p_lcb = sigmoid(logit(p_hat)-1.2816*se).
### real_2026_27
- `all`: n=7850, hit=85.30%, p_model=83.71%, ROI=-2.21% CI[-3.08%,-1.26%], p<=0=1.000.
- `model_ev_pos`: n=690, hit=70.29%, p_model=75.30%, ROI=-1.92% CI[-8.77%,2.99%], p<=0=0.766.
- `lcb_ev_pos`: n=257, hit=63.42%, p_model=67.81%, ROI=4.85% CI[-3.84%,16.70%], p<=0=0.122.
- `top_decile_edge`: n=785, hit=72.74%, p_model=76.25%, ROI=-0.46% CI[-5.83%,4.01%], p<=0=0.589.
- `ask_ge_085`: n=5445, hit=90.43%, p_model=87.57%, ROI=-1.41% CI[-2.08%,-0.61%], p<=0=0.999.
- Calibration: Brier model=0.11749 vs market=0.11649 (delta=0.00101, p=0.495); logloss model=0.38983 vs market=0.38531 (delta=0.00452, p=0.491); market_col=ask.
### f3_2026_27
- `all`: n=35145, hit=49.57%, p_model=51.21%, ROI=-4.51% CI[-4.61%,-4.41%], p<=0=1.000.
- `model_ev_pos`: n=12674, hit=14.90%, p_model=21.95%, ROI=-15.44% CI[-19.08%,-12.36%], p<=0=1.000.
- `lcb_ev_pos`: n=10622, hit=12.18%, p_model=19.74%, ROI=-17.09% CI[-21.00%,-13.35%], p<=0=1.000.
- `top_decile_edge`: n=3515, hit=12.15%, p_model=24.30%, ROI=-14.32% CI[-21.96%,-4.35%], p<=0=0.994.
- `ask_ge_085`: n=8791, hit=89.97%, p_model=87.52%, ROI=-2.09% CI[-2.80%,-1.45%], p<=0=1.000.
- Calibration: Brier model=0.13839 vs market=0.13456 (delta=0.00383, p=0.480); logloss model=0.44202 vs market=0.43053 (delta=0.01149, p=0.430); market_col=mid.
- Placebo price-matched cells: {"model_ev_pos": {"n": 247, "roi": 0.03342875163747514, "ci": [-0.0432133037853172, 0.12098158471243763], "p_le0": 0.18081918081918083}, "lcb_ev_pos": {"n": 69, "roi": 0.09994310639104874, "ci": [-0.05142342034570973, 0.23678036342729397], "p_le0": 0.10789210789210789}}.

## Feature discovery (7 candidates; all in BH/Holm ledger)
- `pbp_minutes_cv_prior5` (f3_nba_pbp): n=1605, dates=2, Brier delta=0.00000 (p=0.752), logloss delta=0.00000 (p=0.725).
- `pbp_q4_share_prior5` (f3_nba_pbp): n=3277, dates=4, Brier delta=0.00000 (p=0.542), logloss delta=0.00000 (p=0.543).
- `pbp_starter_rate_prior5` (f3_nba_pbp): n=3277, dates=4, Brier delta=0.00000 (p=0.541), logloss delta=0.00000 (p=0.523).
- `pbp_team_minute_share_prior5` (f3_nba_pbp): n=3277, dates=4, Brier delta=0.00000 (p=0.599), logloss delta=0.00000 (p=0.620).
- `odds_fair_dispersion` H1: n_test=50127, dates=162, Brier delta=-0.00000 (p=0.508), logloss delta=-0.00000 (p=0.509).
- `odds_fair_dispersion` H2: n_test=47473, dates=161, Brier delta=-0.00000 (p=0.498), logloss delta=-0.00000 (p=0.500).
- `odds_fair_move` H1: n_test=50127, dates=162, Brier delta=-0.00000 (p=0.418), logloss delta=-0.00000 (p=0.452).
- `odds_fair_move` H2: n_test=47473, dates=161, Brier delta=0.00000 (p=0.452), logloss delta=0.00000 (p=0.477).
- `odds_vig_late_minus_mean` H1: n_test=50127, dates=162, Brier delta=0.00000 (p=0.444), logloss delta=0.00000 (p=0.464).
- `odds_vig_late_minus_mean` H2: n_test=47473, dates=161, Brier delta=-0.00000 (p=0.471), logloss delta=-0.00000 (p=0.469).

## Overlap / effective-bets structure
- Nights=64, tickets/night max=30, psi=N_eff/N mean=0.753, median=0.764, min=0.226; median N_eff/night=3.69.

## Bankroll simulation ($10 -> $1M, B=2000 paths x 365 nights, block bootstrap ET nights)
Policies: flat_1, tiered_dollar, kelly_1_16/1_8/1_4 LCB overlap-scaled, kelly_1_8 no-overlap ablation, reserve_core_5_kelly_1_8, reserve_core_5_rollover. Measured = actual ticket outcomes; placebo = shared-leg Bernoulli(ask); +2pp/-2pp/+5pp are hypothetical per-leg edge stress (not ROI claims).
### Regime: measured
| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |
|---|---|---|---|---|---|---|---|---|
| flat_1 | 0.50% | 0.50% | 0.10% | 0.00% | 99.50% | 100.00% | $0.00 | 26.57 |
| tiered_dollar | 0.55% | 0.55% | 0.10% | 0.00% | 99.45% | 100.00% | $0.00 | 25.86 |
| kelly_1_16_lcb_overlap | 0.00% | 0.00% | 0.00% | 0.00% | 98.60% | 100.00% | $0.00 | 16.79 |
| kelly_1_8_lcb_overlap | 0.00% | 0.00% | 0.00% | 0.00% | 99.80% | 100.00% | $0.00 | 14.94 |
| kelly_1_4_lcb_overlap | 0.00% | 0.00% | 0.00% | 0.00% | 100.00% | 100.00% | $0.00 | 13.21 |
| kelly_1_8_lcb_no_overlap | 0.00% | 0.00% | 0.00% | 0.00% | 99.80% | 100.00% | $0.00 | 14.94 |
| reserve_core_5_kelly_1_8 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 40.00% | $6.00 | 3.72 |
| reserve_core_5_rollover | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 50.00% | $5.00 | 4.56 |

### Regime: placebo
| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |
|---|---|---|---|---|---|---|---|---|
| flat_1 | 0.15% | 0.00% | 0.00% | 0.00% | 99.80% | 100.00% | $0.00 | 30.07 |
| tiered_dollar | 0.15% | 0.00% | 0.00% | 0.00% | 99.85% | 100.00% | $0.00 | 27.62 |
| kelly_1_16_lcb_overlap | 6.00% | 0.00% | 0.00% | 0.00% | 78.70% | 100.00% | $0.00 | 29.92 |
| kelly_1_8_lcb_overlap | 6.65% | 0.00% | 0.00% | 0.00% | 81.80% | 100.00% | $0.00 | 27.90 |
| kelly_1_4_lcb_overlap | 7.25% | 0.00% | 0.00% | 0.00% | 82.60% | 100.00% | $0.00 | 27.43 |
| kelly_1_8_lcb_no_overlap | 6.65% | 0.00% | 0.00% | 0.00% | 81.85% | 100.00% | $0.00 | 27.90 |
| reserve_core_5_kelly_1_8 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 40.00% | $6.00 | 3.72 |
| reserve_core_5_rollover | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 50.00% | $5.00 | 4.91 |

### Regime: +2pp
| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |
|---|---|---|---|---|---|---|---|---|
| flat_1 | 5.60% | 4.80% | 2.95% | 0.00% | 94.35% | 100.00% | $0.00 | 154.83 |
| tiered_dollar | 4.70% | 3.95% | 2.30% | 0.00% | 95.25% | 100.00% | $0.00 | 132.21 |
| kelly_1_16_lcb_overlap | 1.70% | 0.00% | 0.00% | 0.00% | 86.35% | 100.00% | $0.00 | 25.59 |
| kelly_1_8_lcb_overlap | 1.70% | 0.00% | 0.00% | 0.00% | 88.90% | 100.00% | $0.00 | 23.65 |
| kelly_1_4_lcb_overlap | 1.65% | 0.00% | 0.00% | 0.00% | 90.65% | 100.00% | $0.00 | 22.72 |
| kelly_1_8_lcb_no_overlap | 1.70% | 0.00% | 0.00% | 0.00% | 88.95% | 100.00% | $0.00 | 23.65 |
| reserve_core_5_kelly_1_8 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 40.00% | $6.00 | 3.72 |
| reserve_core_5_rollover | 0.30% | 0.20% | 0.05% | 0.00% | 0.00% | 50.00% | $5.00 | 10.92 |
| kelly_1_8_oracle_lcb_overlap | 10.50% | 7.10% | 2.10% | 0.00% | 89.40% | 100.00% | $0.00 | 120.54 |

### Regime: +5pp
| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |
|---|---|---|---|---|---|---|---|---|
| flat_1 | 25.70% | 25.70% | 25.70% | 0.00% | 74.30% | 100.00% | $0.00 | 590.09 |
| tiered_dollar | 26.45% | 26.45% | 26.40% | 0.00% | 73.55% | 100.00% | $0.00 | 583.07 |
| kelly_1_16_lcb_overlap | 9.20% | 0.30% | 0.00% | 0.00% | 76.40% | 100.00% | $0.00 | 30.86 |
| kelly_1_8_lcb_overlap | 8.80% | 0.45% | 0.00% | 0.00% | 80.25% | 100.00% | $0.00 | 28.37 |
| kelly_1_4_lcb_overlap | 9.25% | 0.45% | 0.00% | 0.00% | 81.90% | 100.00% | $0.00 | 27.36 |
| kelly_1_8_lcb_no_overlap | 8.80% | 0.45% | 0.00% | 0.00% | 80.25% | 100.00% | $0.00 | 28.37 |
| reserve_core_5_kelly_1_8 | 5.45% | 0.45% | 0.00% | 0.00% | 0.00% | 40.00% | $6.00 | 4.02 |
| reserve_core_5_rollover | 3.35% | 3.35% | 3.05% | 0.00% | 0.00% | 50.00% | $5.00 | 31.40 |
| kelly_1_8_oracle_lcb_overlap | 28.75% | 28.75% | 28.75% | 0.00% | 71.25% | 100.00% | $0.00 | 507.57 |

### Regime: -2pp
| policy | P($100) | P($1000) | P($2500) | P($1M) | ruin | p95 maxDD | median | mean attempts |
|---|---|---|---|---|---|---|---|---|
| flat_1 | 0.15% | 0.00% | 0.00% | 0.00% | 99.80% | 100.00% | $0.00 | 30.15 |
| tiered_dollar | 0.10% | 0.00% | 0.00% | 0.00% | 99.90% | 100.00% | $0.00 | 27.40 |
| kelly_1_16_lcb_overlap | 2.45% | 0.00% | 0.00% | 0.00% | 88.20% | 100.00% | $0.00 | 22.64 |
| kelly_1_8_lcb_overlap | 2.25% | 0.00% | 0.00% | 0.00% | 88.70% | 100.00% | $0.00 | 21.97 |
| kelly_1_4_lcb_overlap | 2.15% | 0.00% | 0.00% | 0.00% | 90.10% | 100.00% | $0.00 | 21.12 |
| kelly_1_8_lcb_no_overlap | 2.25% | 0.00% | 0.00% | 0.00% | 88.70% | 100.00% | $0.00 | 21.97 |
| reserve_core_5_kelly_1_8 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 40.00% | $6.00 | 3.74 |
| reserve_core_5_rollover | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 50.00% | $5.00 | 5.41 |

### Paired contrasts (same simulation seed)
- **measured**: kelly_1_8_lcb_overlap_vs_flat_1: dP1M=0.00%, druin=0.30%, ddraw=0.00%, dP2500=-0.10%; kelly_1_8_lcb_no_overlap_vs_flat_1: dP1M=0.00%, druin=0.30%, ddraw=0.00%, dP2500=-0.10%; reserve_core_5_kelly_1_8_vs_flat_1: dP1M=0.00%, druin=-99.50%, ddraw=-60.00%, dP2500=-0.10%; reserve_core_5_rollover_vs_flat_1: dP1M=0.00%, druin=-99.50%, ddraw=-50.00%, dP2500=-0.10%
- **placebo**: kelly_1_8_lcb_overlap_vs_flat_1: dP1M=0.00%, druin=-18.00%, ddraw=0.00%, dP2500=0.00%; kelly_1_8_lcb_no_overlap_vs_flat_1: dP1M=0.00%, druin=-17.95%, ddraw=0.00%, dP2500=0.00%; reserve_core_5_kelly_1_8_vs_flat_1: dP1M=0.00%, druin=-99.80%, ddraw=-60.00%, dP2500=0.00%; reserve_core_5_rollover_vs_flat_1: dP1M=0.00%, druin=-99.80%, ddraw=-50.00%, dP2500=0.00%
- **+2pp**: kelly_1_8_lcb_overlap_vs_flat_1: dP1M=0.00%, druin=-5.45%, ddraw=0.00%, dP2500=-2.95%; kelly_1_8_lcb_no_overlap_vs_flat_1: dP1M=0.00%, druin=-5.40%, ddraw=0.00%, dP2500=-2.95%; reserve_core_5_kelly_1_8_vs_flat_1: dP1M=0.00%, druin=-94.35%, ddraw=-60.00%, dP2500=-2.95%; reserve_core_5_rollover_vs_flat_1: dP1M=0.00%, druin=-94.35%, ddraw=-50.00%, dP2500=-2.90%
- **-2pp**: kelly_1_8_lcb_overlap_vs_flat_1: dP1M=0.00%, druin=-11.10%, ddraw=0.00%, dP2500=0.00%; kelly_1_8_lcb_no_overlap_vs_flat_1: dP1M=0.00%, druin=-11.10%, ddraw=0.00%, dP2500=0.00%; reserve_core_5_kelly_1_8_vs_flat_1: dP1M=0.00%, druin=-99.80%, ddraw=-60.00%, dP2500=0.00%; reserve_core_5_rollover_vs_flat_1: dP1M=0.00%, druin=-99.80%, ddraw=-50.00%, dP2500=0.00%
- **+5pp**: kelly_1_8_lcb_overlap_vs_flat_1: dP1M=0.00%, druin=5.95%, ddraw=0.00%, dP2500=-25.70%; kelly_1_8_lcb_no_overlap_vs_flat_1: dP1M=0.00%, druin=5.95%, ddraw=0.00%, dP2500=-25.70%; reserve_core_5_kelly_1_8_vs_flat_1: dP1M=0.00%, druin=-74.30%, ddraw=-60.00%, dP2500=-25.70%; reserve_core_5_rollover_vs_flat_1: dP1M=0.00%, druin=-74.30%, ddraw=-50.00%, dP2500=-22.65%

### Chronological halves replication
- first_half / measured: flat ruin=100.00%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=33.65%, P1M=0.00%, draw=100.00%.
- first_half / placebo: flat ruin=99.70%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=27.20%, P1M=0.00%, draw=100.00%.
- first_half / +2pp: flat ruin=95.70%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=29.10%, P1M=0.00%, draw=100.00%.
- first_half / +5pp: flat ruin=86.45%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=23.45%, P1M=0.00%, draw=100.00%.
- second_half / measured: flat ruin=97.60%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=100.00%, P1M=0.00%, draw=100.00%.
- second_half / placebo: flat ruin=99.90%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=79.70%, P1M=0.00%, draw=100.00%.
- second_half / +2pp: flat ruin=93.70%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=89.60%, P1M=0.00%, draw=100.00%.
- second_half / +5pp: flat ruin=62.00%, P1M=0.00%, draw=100.00%; kelly_1_8 ruin=90.30%, P1M=0.00%, draw=100.00%.

## Multiplicity ledger (BH / Holm)
- Total tests: 36. Min raw p=0.1079, min BH=0.8506, min Holm=1.0000.
- Full ledger is in the JSON artifact.

## Limitations and guardrails
- F3 closing market B1 is unavailable locally, so the EDGE comparison uses real-leg ask and F3 mid; the formal B1 gate is INCONCLUSIVE.
- +2pp/+5pp per-leg edge scenarios are hypothetical stress tests, not empirical ROI claims; multi-leg products amplify per-leg edge changes.
- The real ticket panel is selected history (Blaine's selected combos, 64 nights, 465 complete tickets); block bootstrap sampling nights with replacement is a mechanics/risk illustration.
- Reserve core policies cannot go below $5 total bankroll by construction; compare reach/working-capital risk as well as total ruin.
- No maker-ROI claim; no translated_main_fair rows; no SQLite; no live betting/model changes.

## Verified summary (5 lines)
1. Ticket panel rebuilt: 465 complete tickets / 64 nights / 12 winners; fill multiple median 142.9x.
2. OOS real leg all-ROI -2.21%; F3 all-ROI -4.51%; model-minus-ask Brier 0.0010.
3. EDGE verdict NO EDGE; B1 close gate INCONCLUSIVE (closing-market B1 unavailable in local Dec-2026 F3 logs).
4. Feature candidates tested=7; BH/Holm min q=0.8506.
5. Simulation regimes=5; policies per regime=8-9 (+oracle extra in +2pp/+5pp); artifacts written under research/freebuff_runs/.
