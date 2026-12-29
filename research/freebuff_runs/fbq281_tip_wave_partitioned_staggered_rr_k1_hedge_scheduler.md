# FBQ-281 — Tip-Time Wave Partitioned Staggered RR + K-1 Hedge Scheduler

## Verdict
**NO EDGE**.
No (variant, s0, cap) configuration met positive BH-corrected OOS dLogW and lower ruin in both F1 and F2 across at least 3 bankroll tiers.

## Hypotheses tested
- (a) Unpartitioned concurrent tickets (FBQ-262 scheduling) with one shared per-date hedge reserve.
- (b) Wave-partitioned K-1 final-leg hedge with recycled reserve, s0 in {10%, 20%, 30%, 40%}.
- (c) Wave-partitioned C(N,2) staggered final-leg round-robin + K-1 hedge.

## Data, folds, and causal wave definition
- Sources: FBQ-263 deterministic staggered ticket generator, `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_ncaab_features.parquet`, and read-only `data/odds_hist.db` (`mode=ro`, NBA `events.commence_time`).
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Nov 28-29 excluded; zero `final_gid` overlap verified.
- Wave 1 nominal ET 19:00-19:30; Wave 2 nominal ET 22:00-22:30. Every kept Wave 1 tip + 2.5h <= earliest Wave 2 tip. Off-window tips are excluded from the wave-scheduling universe. Causal dropped tickets: 439.
- Friction: empirical sport median ask-gaps NBA 0.00c, NHL 3.40c, NCAAB 2.38c; `q_fill=0.5`; exact taker `ceil(0.07p(1-p)100)/100` and maker `ceil(0.0175p(1-p)100)/100` fees.

## Fold ticket summary
| Fold | Wave tickets | Full-slate tickets | Test dates | Both-wave dates | Zero gid overlap |
|---|---|---|---|---|---|
| F1 | 2750 | 7008 | 155 | 71 | True |
| F2 | 2645 | 7028 | 158 | 68 | True |

## Multiplicity
- Tests: 320; BH q <= 0.05: 194; Holm q <= 0.05: 172; min BH q 0; min Holm q 0.

## Selected cells (sorted by BH q)
| Fold | Strategy | s0 | Cap | Tier | dLogW | 95% CI | BH q | ruin wave/base | P($10k) wave/base | starv wave/base |
|---|---|---|---|---|---|---|---|---|---|---|
| F2 | wave_k1 | 10% | 3 | $50 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.038 / 0.038 |
| F2 | wave_k1 | 10% | 3 | $200 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.038 / 0.038 |
| F2 | wave_k1 | 10% | 3 | $1000 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 0.999 | 0.000 / 0.000 | 0.038 / 0.038 |
| F2 | wave_k1 | 10% | 3 | $10000 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 0.997 | 0.000 / 0.000 | 0.038 / 0.038 |
| F2 | wave_k1 | 10% | 3 | $20 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.025 / 0.025 |
| F2 | wave_k1 | 10% | 5 | $20 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.025 / 0.025 |
| F2 | wave_k1 | 10% | 10 | $20 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.025 / 0.025 |
| F2 | wave_k1 | 10% | 20 | $20 | -0.0453 | [-0.0533, -0.0373] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.025 / 0.025 |
| F1 | wave_k1 | 10% | 3 | $20 | -0.0483 | [-0.0564, -0.0401] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.013 / 0.013 |
| F1 | wave_k1 | 10% | 5 | $20 | -0.0483 | [-0.0564, -0.0401] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.013 / 0.013 |
| F1 | wave_k1 | 10% | 10 | $20 | -0.0483 | [-0.0564, -0.0401] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.013 / 0.013 |
| F1 | wave_k1 | 10% | 20 | $20 | -0.0483 | [-0.0564, -0.0401] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.013 / 0.013 |
| F2 | wave_k1 | 10% | 10 | $200 | -0.0529 | [-0.0835, -0.0321] | 0 | 1.000 / 0.999 | 0.000 / 0.000 | 0.089 / 0.082 |
| F2 | wave_k1 | 10% | 10 | $1000 | -0.0529 | [-0.0835, -0.0321] | 0 | 1.000 / 0.999 | 0.000 / 0.000 | 0.089 / 0.082 |
| F2 | wave_k1 | 10% | 10 | $10000 | -0.0529 | [-0.0835, -0.0321] | 0 | 1.000 / 0.997 | 0.000 / 0.000 | 0.089 / 0.082 |
| F2 | wave_k1 | 10% | 5 | $50 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.998 | 0.000 / 0.000 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 5 | $200 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.995 | 0.000 / 0.000 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 5 | $1000 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.989 | 0.000 / 0.000 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 5 | $10000 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.967 | 0.000 / 0.001 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 10 | $50 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.998 | 0.000 / 0.000 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 20 | $50 | -0.0612 | [-0.1043, -0.0367] | 0 | 1.000 / 0.998 | 0.000 / 0.000 | 0.076 / 0.063 |
| F2 | wave_k1 | 10% | 20 | $200 | -0.0633 | [-0.1124, -0.0342] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.095 / 0.082 |
| F2 | wave_k1 | 10% | 20 | $1000 | -0.0633 | [-0.1124, -0.0342] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.095 / 0.082 |
| F2 | wave_k1 | 10% | 20 | $10000 | -0.0633 | [-0.1124, -0.0342] | 0 | 1.000 / 0.998 | 0.000 / 0.000 | 0.095 / 0.082 |
| F1 | wave_k1 | 10% | 3 | $50 | -0.0728 | [-0.1308, -0.0359] | 0 | 1.000 / 1.000 | 0.000 / 0.000 | 0.039 / 0.026 |

## Interpretation
- Wave partitioning can reduce same-day reserve contention only when both waves trade on the same date and the unused reserve/Wave 1 payouts recycle. The gate requires this gain to survive empirical ask-gap stress and BH correction in both folds across at least 3 tiers.
- The full-slate baseline in the JSON shows the ticket-volume cost of restricting to the two wave windows.
- In this run, 320 of 320 variant cells had negative delta dLogW versus unpartitioned scheduling. Per-wave caps allow up to twice the daily ticket capacity, and under empirical ask-gap friction the added ticket exposure outweighed any reserve-recycling gain.

## Limitations
- FBQ-263 tickets are generated conditioned on earlier legs having won; FBQ-281 restores the pre-purchase early-leg survival probability 1/(M_odds*p_final) with common seeded Bernoulli draws so all strategies share identical survival outcomes.
- Historical ask-gap is an empirical friction proxy; Dec-2026 real-ask forward panel is not re-scored here.
- Min $1 ticket affordability is evaluated at the initial bankroll tier for selection; within-path dollar minimums are not re-evaluated after drawdowns.
- Wave windows use nominal ET rounding of commence_time (7:00-7:30 PM and 10:00-10:30 PM slots); off-window tips are excluded from the wave universe.
- Repeated date-block bootstrap paths resample held-out test dates; they are horizon stress paths, not new seasons.

## Artifacts
- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.py`
- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.json`
- `fbq281_tip_wave_partitioned_staggered_rr_k1_hedge_scheduler.md`

