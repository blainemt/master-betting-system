# SLQ-022: Path-Dependent Drawdown Governors, Profit-Lock Ratchets & Circuit-Breaker Staking Under Edge Uncertainty

Generated: 2026-12-24  |  Seed: 20261224  |  MC paths/cell: 10,000  |  Paired date-block bootstrap CI B=1000 (block length 5)

## Verdict
**NO EDGE** — no path-dependent governor (drawdown throttle, profit-lock ratchet, or circuit breaker) establishes positive edge or robustly dominates static fractional Kelly across realized, walk-forward, and regime-stress environments. **Confidence: high** that the realized stream (Env A) and observed walk-forward slates (Env B) remain negative after fees/ask-gap and are dominated by ruin; **moderate** that the Env C circuit-breaker pause and low-bankroll profit ratchet are real conditional risk-control effects in the synthetic regime process; **low/unknown** for generalizing any of them to a positive-edge live regime. This is **not a deployable edge or a universal deployable fix**.

## Strongest counterargument (tested first)
By Kelly optimality, any path-dependent throttle or locked-profit vault strictly reduces asymptotic E[log W] and P($10 -> $1M) when true edge is positive, while under negative edge it merely delays ruin without reversing negative drift. This study confirms the negative-drift half and finds only narrow conditional exceptions: (i) in Env A every cell has P(active ruin < $1) ≈ 1.000 and negative E[log W]; no governor creates positive growth; (ii) in Env B (observed NCAAB walk-forward), every family remains ruin-dominated (median terminal wealth < $1 in every cell; active ruin 0.971-0.9998, except 6 of 204 cells with positive E[log W] only through rare heavy-tail winners in F2 B0=$100 ratchet, still median <$1 and active ruin 99.8%), and the profit ratchet only reduces *wealth* ruin (0.73-0.86 vs ~1.00) by banking residual profits from rare winners—it does not restore edge; (iii) in Env C, the DD throttle does not dominate static Kelly, the profit ratchet helps only when its 2x milestone binds (B0=$10) but raises active trading ruin to 0.793 because locked profit is untouchable, and the circuit-breaker pause improves E[log W] modestly only in the persistent-regime stress (4.77 vs 4.70 at B0=$100) and does not generalize to Env B F1 (near-zero/mixed diffs, slightly negative at B0=$10). The strongest counterargument therefore stands: no universal dominance.

## Data, protocol and guardrail compliance
- **All fees taker**: exact cent-rounded `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim; `shadow_quotes.db` is absent and no maker fill-conditional adverse-selection simulation is claimed because no maker pricing is used. This addresses the CoS-064 synthetic-ask/maker guardrails.
- **No synthetic-ask ROI claims**: `translated_main_fair` (ask==fair, zero-vig) rows were NOT used for any ROI/EDGE claim. Env B uses `book_game_contract` (NCAAB; ask>fair) with model `f_p_model`, exact per-leg fees, and FBQ-215 Q50 ask-gap 0.006412. The real-vig `consensus_main` NBA floor is reported separately: all-leg ROI at ask+gap+fee = -10.80% over 323 dates (n=98,462), negative as expected.
- **ET slate dates / F3**: No box-score JSON UTC slicing was used. Env B uses precomputed ET slate dates from `fs_parlay_legs.parquet`; Nov 28-29 excluded everywhere. No F3 claim is made; F3 `quote_time_log` / `results.jsonl` files are absent, and Env A uses 41 multi-date realized ticket dates (not a single date). F1/F2 gid overlap = 0.
- **Read-only**: no SQLite DB opened; `data/real_kalshi_combos.jsonl` only reconciled read-only via the SLQ-007 derived stream; no bets/APIs/commits.
- **Min ticket / contracts / caps**: every stake enforces $1 minimum ticket, integer Kalshi contracts, and liquidity caps C ∈ {$50, $250, $1,000} from B0 ∈ {$10, $100}. Caps are near-nonbinding in Env A and Env C because desired/Kelly stakes stay far below $50; Env B B0=$100 differs slightly across caps (max E[logW] diff 0.044).
- **Env C belief vs truth**: sizing uses a fixed believed edge +2.0 pp over all-in cost; true regime edge is drawn from {-3%, 0%, +2%, +4%} with equal stationary weights and Markov persistence p_stay=0.92 (mean true edge +0.75 pp), so the model is optimistic on average and regimes persist—the intended model-drift/slippage stress.

## Environments and coverage
| env | kind | date_min | date_max | n_days | n | too_short | base note |
|---|---|---|---|---:|---:|---|---|
| env_a | realized_stream | 2026-10-21 | 2026-12-16 | 41 | 313 | no | deduped SLQ-007 stream; dollar-weighted ROI -0.6607; 3 exact duplicate rows dropped (raw canonical ROI -0.4232); Kelly tradeable tickets 175 |
| env_b_f1 | observed_walkforward | 2024-11-04 | 2025-04-07 | 149 | 435 | no | NCAAB book_game_contract; rung ROI singles=-0.191, 2-5x=-0.222, 10-50x=-0.568 |
| env_b_f2 | observed_walkforward | 2025-11-03 | 2026-04-06 | 145 | 425 | no | NCAAB book_game_contract; rung ROI singles=-0.046, 2-5x=-0.220, 10-50x=-0.396 |
| env_c | regime_stress | 2025-10-21 | 2026-10-22 | 365 | 18,250,000 | no | synthetic trading dates skip Nov 28-29; 5 tickets/day; 10,000 paths; per-path tickets 1,825 |

## Policy grid
| policy | family | key parameters |
|---|---|---|
| FLAT_1 | baseline | stake=1.0 |
| STATIC_FKELLY_0.10 | static_kelly | alpha=0.1 |
| STATIC_FKELLY_0.25 | static_kelly | alpha=0.25 |
| STATIC_FKELLY_0.50 | static_kelly | alpha=0.5 |
| DD_THROTTLE_0.25 | dd_throttle | dd_max=0.25, f_base_alpha=0.25 |
| DD_THROTTLE_0.40 | dd_throttle | dd_max=0.4, f_base_alpha=0.25 |
| DD_THROTTLE_0.60 | dd_throttle | dd_max=0.6, f_base_alpha=0.25 |
| PROFIT_RATCHET_0.25 | profit_ratchet | r_lock=0.25, milestones=[2, 5, 10, 50, 100], f_base_alpha=0.25 |
| PROFIT_RATCHET_0.50 | profit_ratchet | r_lock=0.5, milestones=[2, 5, 10, 50, 100], f_base_alpha=0.25 |
| CB_HALVE_W10_-10pct | circuit_breaker_halve | W=10, thr=-0.1, cooldown_days=3, f_base_alpha=0.25 |
| CB_HALVE_W10_-20pct | circuit_breaker_halve | W=10, thr=-0.2, cooldown_days=3, f_base_alpha=0.25 |
| CB_HALVE_W20_-10pct | circuit_breaker_halve | W=20, thr=-0.1, cooldown_days=3, f_base_alpha=0.25 |
| CB_HALVE_W20_-20pct | circuit_breaker_halve | W=20, thr=-0.2, cooldown_days=3, f_base_alpha=0.25 |
| CB_PAUSE_W10_-10pct | circuit_breaker_pause | W=10, thr=-0.1, cooldown_days=3, f_base_alpha=0.25 |
| CB_PAUSE_W10_-20pct | circuit_breaker_pause | W=10, thr=-0.2, cooldown_days=3, f_base_alpha=0.25 |
| CB_PAUSE_W20_-10pct | circuit_breaker_pause | W=20, thr=-0.1, cooldown_days=3, f_base_alpha=0.25 |
| CB_PAUSE_W20_-20pct | circuit_breaker_pause | W=20, thr=-0.2, cooldown_days=3, f_base_alpha=0.25 |

## Headline cells (cap=$250, B0=$100)
Metrics: active ruin = P(active staking bankroll ever < $1); wealth ruin = P(active+vault < $1); E[log W] = mean log terminal total wealth (floor 1e-12); max DD q50/q95 on total wealth; P(reach $1k/$1M) = ever peak ≥ threshold; t_ruin = median day of active ruin among ruined paths; ΔlogW and Δruin vs STATIC_FKELLY_0.25 with paired date-block bootstrap 95% CI and BH q across the full 816-test grid.

### Env A realized stream — cap=$250, B0=$100
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($1k) | P($1M) | t_ruin | ΔlogW [95% CI] | BH q | Δruin | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|
| FLAT_1 | 1.000 | 1.000 | -1.01 | 0.52 | 1.00/1.00 | 0.000 | 0.000 | 17 | -0.19 [-0.21,-0.16] | 0.007 | +0.000 | 1.000 |
| STATIC_FKELLY_0.10 | 1.000 | 1.000 | -1.18 | 0.45 | 1.00/1.00 | 0.000 | 0.000 | 13 | -0.36 [-0.39,-0.32] | 0.007 | -0.000 | 1.000 |
| STATIC_FKELLY_0.25 | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| STATIC_FKELLY_0.50 | 1.000 | 1.000 | -1.35 | 0.39 | 1.00/1.00 | 0.000 | 0.000 | 5 | -0.53 [-0.56,-0.50] | 0.007 | +0.000 | 1.000 |
| DD_THROTTLE_0.25 | 1.000 | 1.000 | -1.03 | 0.51 | 0.99/1.00 | 0.000 | 0.000 | 20 | -0.21 [-0.24,-0.18] | 0.007 | +0.000 | 1.000 |
| DD_THROTTLE_0.40 | 1.000 | 1.000 | -1.05 | 0.46 | 1.00/1.00 | 0.000 | 0.000 | 19 | -0.23 [-0.25,-0.20] | 0.007 | +0.000 | 1.000 |
| DD_THROTTLE_0.60 | 1.000 | 1.000 | -1.03 | 0.50 | 0.99/1.00 | 0.000 | 0.000 | 17 | -0.21 [-0.24,-0.19] | 0.007 | +0.000 | 1.000 |
| PROFIT_RATCHET_0.25 | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| PROFIT_RATCHET_0.50 | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| CB_HALVE_W10_-10pct | 1.000 | 1.000 | -0.84 | 0.56 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.02 [-0.03,-0.00] | 0.038 | +0.000 | 1.000 |
| CB_HALVE_W10_-20pct | 1.000 | 1.000 | -0.84 | 0.56 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.02 [-0.03,-0.00] | 0.048 | +0.000 | 1.000 |
| CB_HALVE_W20_-10pct | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.00 [-0.01,+0.01] | 1.000 | +0.000 | 1.000 |
| CB_HALVE_W20_-20pct | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.00 [-0.01,+0.01] | 1.000 | +0.000 | 1.000 |
| CB_PAUSE_W10_-10pct | 1.000 | 1.000 | -0.86 | 0.56 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.04 [-0.06,-0.02] | 0.007 | +0.000 | 1.000 |
| CB_PAUSE_W10_-20pct | 1.000 | 1.000 | -0.86 | 0.56 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.04 [-0.06,-0.02] | 0.007 | +0.000 | 1.000 |
| CB_PAUSE_W20_-10pct | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.00 [-0.01,+0.01] | 1.000 | +0.000 | 1.000 |
| CB_PAUSE_W20_-20pct | 1.000 | 1.000 | -0.82 | 0.58 | 0.99/1.00 | 0.000 | 0.000 | 7 | -0.00 [-0.01,+0.01] | 1.000 | +0.000 | 1.000 |

### Env B F1 (2024-25) — cap=$250, B0=$100
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($1k) | P($1M) | t_ruin | ΔlogW [95% CI] | BH q | Δruin | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|
| FLAT_1 | 0.999 | 0.999 | -1.22 | 0.48 | 1.00/1.00 | 0.000 | 0.000 | 87 | +0.01 [-0.03,+0.04] | 1.000 | -0.001 | 0.209 |
| STATIC_FKELLY_0.10 | 0.999 | 0.999 | -1.25 | 0.47 | 1.00/1.00 | 0.003 | 0.000 | 56 | -0.03 [-0.06,+0.01] | 0.427 | -0.000 | 1.000 |
| STATIC_FKELLY_0.25 | 1.000 | 1.000 | -1.23 | 0.46 | 1.00/1.00 | 0.041 | 0.000 | 28 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| STATIC_FKELLY_0.50 | 0.999 | 0.999 | -1.22 | 0.49 | 1.00/1.00 | 0.065 | 0.000 | 14 | +0.01 [-0.02,+0.05] | 1.000 | -0.001 | 0.231 |
| DD_THROTTLE_0.25 | 0.971 | 0.971 | -1.08 | 0.49 | 1.00/1.00 | 0.021 | 0.000 | 79 | +0.14 [+0.10,+0.18] | 0.007 | -0.028 | 0.007 |
| DD_THROTTLE_0.40 | 0.972 | 0.972 | -1.09 | 0.49 | 1.00/1.00 | 0.029 | 0.000 | 71 | +0.13 [+0.09,+0.18] | 0.007 | -0.028 | 0.007 |
| DD_THROTTLE_0.60 | 0.976 | 0.976 | -1.09 | 0.49 | 1.00/1.00 | 0.033 | 0.000 | 62 | +0.14 [+0.10,+0.18] | 0.007 | -0.024 | 0.007 |
| PROFIT_RATCHET_0.25 | 0.999 | 0.827 | -0.30 | 0.59 | 1.00/1.00 | 0.035 | 0.000 | 27 | +0.93 [+0.89,+0.97] | 0.007 | -0.000 | 1.000 |
| PROFIT_RATCHET_0.50 | 1.000 | 0.827 | -0.20 | 0.59 | 1.00/1.00 | 0.024 | 0.000 | 27 | +1.03 [+0.98,+1.08] | 0.007 | +0.000 | 1.000 |
| CB_HALVE_W10_-10pct | 0.999 | 0.999 | -1.24 | 0.47 | 1.00/1.00 | 0.038 | 0.000 | 32 | -0.01 [-0.05,+0.03] | 1.000 | -0.000 | 1.000 |
| CB_HALVE_W10_-20pct | 0.999 | 0.999 | -1.24 | 0.47 | 1.00/1.00 | 0.038 | 0.000 | 31 | -0.01 [-0.05,+0.02] | 1.000 | -0.000 | 0.889 |
| CB_HALVE_W20_-10pct | 0.999 | 0.999 | -1.23 | 0.47 | 1.00/1.00 | 0.039 | 0.000 | 28 | -0.01 [-0.03,+0.02] | 1.000 | -0.000 | 1.000 |
| CB_HALVE_W20_-20pct | 0.999 | 0.999 | -1.22 | 0.47 | 1.00/1.00 | 0.040 | 0.000 | 28 | +0.00 [-0.02,+0.03] | 1.000 | -0.001 | 0.459 |
| CB_PAUSE_W10_-10pct | 0.998 | 0.998 | -1.22 | 0.47 | 1.00/1.00 | 0.043 | 0.000 | 66 | +0.00 [-0.03,+0.04] | 1.000 | -0.002 | 0.007 |
| CB_PAUSE_W10_-20pct | 0.999 | 0.999 | -1.22 | 0.47 | 1.00/1.00 | 0.043 | 0.000 | 60 | +0.00 [-0.03,+0.04] | 1.000 | -0.001 | 0.440 |
| CB_PAUSE_W20_-10pct | 0.999 | 0.999 | -1.22 | 0.48 | 1.00/1.00 | 0.041 | 0.000 | 48 | +0.01 [-0.02,+0.04] | 1.000 | -0.001 | 0.509 |
| CB_PAUSE_W20_-20pct | 0.999 | 0.999 | -1.24 | 0.47 | 1.00/1.00 | 0.042 | 0.000 | 44 | -0.01 [-0.04,+0.02] | 1.000 | -0.001 | 0.353 |

### Env B F2 (2025-26) — cap=$250, B0=$100
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($1k) | P($1M) | t_ruin | ΔlogW [95% CI] | BH q | Δruin | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|
| FLAT_1 | 0.988 | 0.988 | -1.19 | 0.48 | 1.00/1.00 | 0.000 | 0.000 | 119 | +0.04 [+0.00,+0.08] | 0.118 | -0.011 | 0.007 |
| STATIC_FKELLY_0.10 | 0.998 | 0.998 | -1.23 | 0.47 | 1.00/1.00 | 0.001 | 0.000 | 69 | +0.01 [-0.03,+0.05] | 1.000 | -0.001 | 0.634 |
| STATIC_FKELLY_0.25 | 0.998 | 0.998 | -1.24 | 0.48 | 1.00/1.00 | 0.015 | 0.000 | 32 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| STATIC_FKELLY_0.50 | 0.998 | 0.998 | -1.26 | 0.47 | 1.00/1.00 | 0.046 | 0.000 | 15 | -0.02 [-0.06,+0.02] | 0.696 | -0.000 | 0.989 |
| DD_THROTTLE_0.25 | 0.973 | 0.973 | -1.12 | 0.49 | 1.00/1.00 | 0.002 | 0.000 | 107 | +0.12 [+0.08,+0.16] | 0.007 | -0.025 | 0.007 |
| DD_THROTTLE_0.40 | 0.974 | 0.974 | -1.12 | 0.49 | 1.00/1.00 | 0.004 | 0.000 | 98 | +0.12 [+0.08,+0.16] | 0.007 | -0.025 | 0.007 |
| DD_THROTTLE_0.60 | 0.979 | 0.979 | -1.15 | 0.49 | 1.00/1.00 | 0.006 | 0.000 | 85 | +0.09 [+0.05,+0.13] | 0.007 | -0.019 | 0.007 |
| PROFIT_RATCHET_0.25 | 0.999 | 0.732 | 0.08 | 0.68 | 0.99/1.00 | 0.011 | 0.000 | 31 | +1.31 [+1.27,+1.36] | 0.007 | +0.000 | 1.000 |
| PROFIT_RATCHET_0.50 | 0.998 | 0.732 | 0.24 | 0.68 | 0.99/1.00 | 0.006 | 0.000 | 31 | +1.48 [+1.43,+1.53] | 0.007 | -0.000 | 1.000 |
| CB_HALVE_W10_-10pct | 0.998 | 0.998 | -1.24 | 0.47 | 1.00/1.00 | 0.014 | 0.000 | 38 | -0.00 [-0.04,+0.03] | 1.000 | -0.000 | 1.000 |
| CB_HALVE_W10_-20pct | 0.999 | 0.999 | -1.26 | 0.47 | 1.00/1.00 | 0.014 | 0.000 | 36 | -0.02 [-0.06,+0.01] | 0.410 | +0.000 | 1.000 |
| CB_HALVE_W20_-10pct | 0.998 | 0.998 | -1.23 | 0.48 | 1.00/1.00 | 0.015 | 0.000 | 34 | +0.01 [-0.02,+0.04] | 1.000 | -0.001 | 0.671 |
| CB_HALVE_W20_-20pct | 0.998 | 0.998 | -1.21 | 0.48 | 1.00/1.00 | 0.015 | 0.000 | 33 | +0.03 [-0.00,+0.05] | 0.251 | -0.001 | 0.543 |
| CB_PAUSE_W10_-10pct | 0.996 | 0.996 | -1.21 | 0.48 | 1.00/1.00 | 0.016 | 0.000 | 71 | +0.03 [-0.01,+0.06] | 0.496 | -0.002 | 0.014 |
| CB_PAUSE_W10_-20pct | 0.997 | 0.997 | -1.22 | 0.48 | 1.00/1.00 | 0.015 | 0.000 | 63 | +0.02 [-0.02,+0.06] | 0.616 | -0.001 | 0.166 |
| CB_PAUSE_W20_-10pct | 0.998 | 0.998 | -1.22 | 0.48 | 1.00/1.00 | 0.016 | 0.000 | 56 | +0.02 [-0.01,+0.05] | 0.443 | -0.001 | 0.679 |
| CB_PAUSE_W20_-20pct | 0.998 | 0.998 | -1.23 | 0.48 | 1.00/1.00 | 0.016 | 0.000 | 48 | +0.01 [-0.03,+0.04] | 1.000 | -0.001 | 0.304 |

### Env C regime stress — cap=$250, B0=$100
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($1k) | P($1M) | t_ruin | ΔlogW [95% CI] | BH q | Δruin | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|
| FLAT_1 | 0.016 | 0.016 | 4.69 | 129.95 | 0.35/0.80 | 0.000 | 0.000 | 280 | -0.01 [-0.01,-0.01] | 0.007 | +0.000 | 1.000 |
| STATIC_FKELLY_0.10 | 0.016 | 0.016 | 4.69 | 129.95 | 0.35/0.80 | 0.000 | 0.000 | 280 | -0.01 [-0.01,-0.01] | 0.007 | +0.000 | 1.000 |
| STATIC_FKELLY_0.25 | 0.016 | 0.016 | 4.70 | 126.94 | 0.37/0.80 | 0.000 | 0.000 | 280 | +0.00 [+0.00,+0.00] | 1.000 | +0.000 | 1.000 |
| STATIC_FKELLY_0.50 | 0.033 | 0.033 | 4.68 | 120.47 | 0.59/0.93 | 0.021 | 0.000 | 264 | -0.02 [-0.04,-0.00] | 0.043 | +0.017 | 0.007 |
| DD_THROTTLE_0.25 | 0.016 | 0.016 | 4.69 | 129.29 | 0.35/0.80 | 0.000 | 0.000 | 280 | -0.00 [-0.01,-0.00] | 0.007 | +0.000 | 1.000 |
| DD_THROTTLE_0.40 | 0.016 | 0.016 | 4.70 | 128.99 | 0.35/0.80 | 0.000 | 0.000 | 280 | -0.00 [-0.00,-0.00] | 0.007 | +0.000 | 1.000 |
| DD_THROTTLE_0.60 | 0.016 | 0.016 | 4.70 | 128.91 | 0.36/0.80 | 0.000 | 0.000 | 280 | -0.00 [-0.00,-0.00] | 0.007 | +0.000 | 1.000 |
| PROFIT_RATCHET_0.25 | 0.016 | 0.016 | 4.70 | 127.14 | 0.36/0.80 | 0.000 | 0.000 | 280 | -0.00 [-0.00,-0.00] | 0.007 | +0.000 | 1.000 |
| PROFIT_RATCHET_0.50 | 0.016 | 0.016 | 4.70 | 127.21 | 0.36/0.80 | 0.000 | 0.000 | 280 | -0.00 [-0.00,-0.00] | 0.007 | +0.000 | 1.000 |
| CB_HALVE_W10_-10pct | 0.016 | 0.016 | 4.70 | 127.49 | 0.36/0.80 | 0.000 | 0.000 | 280 | +0.00 [-0.00,+0.00] | 0.788 | +0.000 | 1.000 |
| CB_HALVE_W10_-20pct | 0.016 | 0.016 | 4.70 | 126.95 | 0.37/0.80 | 0.000 | 0.000 | 280 | +0.00 [+0.00,+0.00] | 0.007 | +0.000 | 1.000 |
| CB_HALVE_W20_-10pct | 0.016 | 0.016 | 4.70 | 127.23 | 0.37/0.80 | 0.000 | 0.000 | 280 | +0.00 [-0.00,+0.00] | 0.170 | +0.000 | 1.000 |
| CB_HALVE_W20_-20pct | 0.016 | 0.016 | 4.70 | 126.94 | 0.37/0.80 | 0.000 | 0.000 | 280 | +0.00 [-0.00,+0.00] | 0.196 | +0.000 | 1.000 |
| CB_PAUSE_W10_-10pct | 0.002 | 0.002 | 4.77 | 123.50 | 0.31/0.63 | 0.000 | 0.000 | 345 | +0.07 [+0.05,+0.09] | 0.007 | -0.015 | 0.007 |
| CB_PAUSE_W10_-20pct | 0.008 | 0.008 | 4.75 | 126.13 | 0.34/0.71 | 0.000 | 0.000 | 298 | +0.05 [+0.03,+0.07] | 0.007 | -0.009 | 0.007 |
| CB_PAUSE_W20_-10pct | 0.003 | 0.003 | 4.77 | 124.30 | 0.33/0.67 | 0.000 | 0.000 | 336 | +0.07 [+0.05,+0.09] | 0.007 | -0.014 | 0.007 |
| CB_PAUSE_W20_-20pct | 0.013 | 0.013 | 4.72 | 126.31 | 0.36/0.77 | 0.000 | 0.000 | 296 | +0.02 [+0.01,+0.04] | 0.007 | -0.004 | 0.007 |

## Low-bankroll cells (cap=$250, B0=$10) — where the $1 floor and ratchet bind
Selected policies shown; full 17-policy grid is in the JSON.

### Env A realized stream — cap=$250, B0=$10
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($100) | P($1k) | t_ruin | ΔlogW | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| FLAT_1 | 1.000 | 1.000 | -0.38 | 0.87 | 0.91/0.99 | 0.000 | 0.000 | 2 | +1.12 | 0.007 |
| STATIC_FKELLY_0.25 | 1.000 | 1.000 | -1.50 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | +0.00 | 1.000 |
| STATIC_FKELLY_0.50 | 1.000 | 1.000 | -0.98 | 0.60 | 0.94/1.00 | 0.000 | 0.000 | 3 | +0.52 | 0.007 |
| DD_THROTTLE_0.25 | 1.000 | 1.000 | -0.74 | 0.57 | 0.94/0.99 | 0.000 | 0.000 | 3 | +0.75 | 0.007 |
| DD_THROTTLE_0.60 | 1.000 | 1.000 | -0.65 | 0.75 | 0.92/0.99 | 0.000 | 0.000 | 3 | +0.84 | 0.007 |
| PROFIT_RATCHET_0.25 | 1.000 | 1.000 | -1.50 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | +0.00 | 1.000 |
| PROFIT_RATCHET_0.50 | 1.000 | 1.000 | -1.50 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | +0.00 | 1.000 |
| CB_PAUSE_W10_-10pct | 1.000 | 1.000 | -1.49 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | +0.00 | 0.761 |
| CB_PAUSE_W20_-10pct | 1.000 | 1.000 | -1.50 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | -0.00 | 1.000 |
| CB_HALVE_W10_-10pct | 1.000 | 1.000 | -1.48 | 0.33 | 0.97/1.00 | 0.000 | 0.000 | 3 | +0.01 | 0.007 |

### Env B F1 (2024-25) — cap=$250, B0=$10
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($100) | P($1k) | t_ruin | ΔlogW | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| FLAT_1 | 1.000 | 1.000 | -1.22 | 0.52 | 0.96/1.00 | 0.000 | 0.000 | 6 | -0.02 | 0.288 |
| STATIC_FKELLY_0.25 | 1.000 | 1.000 | -1.20 | 0.51 | 0.96/1.00 | 0.026 | 0.001 | 6 | +0.00 | 1.000 |
| STATIC_FKELLY_0.50 | 0.994 | 0.994 | -1.37 | 0.40 | 0.97/1.00 | 0.041 | 0.012 | 5 | -0.16 | 0.007 |
| DD_THROTTLE_0.25 | 0.999 | 0.999 | -1.24 | 0.50 | 0.96/1.00 | 0.025 | 0.001 | 6 | -0.04 | 0.007 |
| DD_THROTTLE_0.60 | 0.999 | 0.999 | -1.31 | 0.47 | 0.97/1.00 | 0.025 | 0.001 | 6 | -0.10 | 0.007 |
| PROFIT_RATCHET_0.25 | 1.000 | 0.860 | -0.80 | 0.63 | 0.95/1.00 | 0.019 | 0.001 | 6 | +0.41 | 0.007 |
| PROFIT_RATCHET_0.50 | 1.000 | 0.860 | -0.72 | 0.63 | 0.95/1.00 | 0.011 | 0.000 | 6 | +0.49 | 0.007 |
| CB_PAUSE_W10_-10pct | 0.999 | 0.999 | -1.21 | 0.51 | 0.96/1.00 | 0.026 | 0.001 | 6 | -0.01 | 0.908 |
| CB_PAUSE_W20_-10pct | 1.000 | 1.000 | -1.22 | 0.51 | 0.96/1.00 | 0.026 | 0.001 | 6 | -0.01 | 0.020 |
| CB_HALVE_W10_-10pct | 1.000 | 1.000 | -1.21 | 0.51 | 0.96/1.00 | 0.025 | 0.001 | 6 | -0.00 | 0.805 |

### Env B F2 (2025-26) — cap=$250, B0=$10
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($100) | P($1k) | t_ruin | ΔlogW | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| FLAT_1 | 0.998 | 0.998 | -1.19 | 0.53 | 0.97/1.00 | 0.001 | 0.000 | 7 | +0.07 | 0.007 |
| STATIC_FKELLY_0.25 | 0.999 | 0.999 | -1.26 | 0.49 | 0.97/1.00 | 0.015 | 0.000 | 7 | +0.00 | 1.000 |
| STATIC_FKELLY_0.50 | 0.998 | 0.998 | -1.26 | 0.51 | 0.97/1.00 | 0.043 | 0.002 | 6 | -0.00 | 1.000 |
| DD_THROTTLE_0.25 | 0.999 | 0.999 | -1.26 | 0.49 | 0.97/1.00 | 0.005 | 0.000 | 7 | +0.00 | 1.000 |
| DD_THROTTLE_0.60 | 0.998 | 0.998 | -1.27 | 0.49 | 0.97/1.00 | 0.010 | 0.000 | 7 | -0.01 | 0.990 |
| PROFIT_RATCHET_0.25 | 0.998 | 0.730 | -0.52 | 0.77 | 0.94/1.00 | 0.010 | 0.000 | 7 | +0.73 | 0.007 |
| PROFIT_RATCHET_0.50 | 0.998 | 0.730 | -0.36 | 0.77 | 0.94/1.00 | 0.006 | 0.000 | 7 | +0.89 | 0.007 |
| CB_PAUSE_W10_-10pct | 0.996 | 0.996 | -1.25 | 0.49 | 0.97/1.00 | 0.014 | 0.000 | 7 | +0.01 | 0.761 |
| CB_PAUSE_W20_-10pct | 0.996 | 0.996 | -1.24 | 0.50 | 0.97/1.00 | 0.015 | 0.000 | 7 | +0.02 | 0.007 |
| CB_HALVE_W10_-10pct | 0.999 | 0.999 | -1.27 | 0.49 | 0.97/1.00 | 0.014 | 0.000 | 7 | -0.01 | 0.277 |

### Env C regime stress — cap=$250, B0=$10
| policy | ruinA | ruinW | E[logW] | medW | maxDD q50/q95 | P($100) | P($1k) | t_ruin | ΔlogW | BH q |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| FLAT_1 | 0.705 | 0.705 | 0.23 | 0.81 | 0.96/1.00 | 0.121 | 0.000 | 23 | -0.00 | 0.020 |
| STATIC_FKELLY_0.25 | 0.705 | 0.705 | 0.23 | 0.81 | 0.96/1.00 | 0.121 | 0.000 | 23 | +0.00 | 1.000 |
| STATIC_FKELLY_0.50 | 0.706 | 0.706 | 0.23 | 0.81 | 0.96/1.00 | 0.135 | 0.000 | 23 | +0.00 | 0.559 |
| DD_THROTTLE_0.25 | 0.705 | 0.705 | 0.23 | 0.81 | 0.96/1.00 | 0.121 | 0.000 | 23 | -0.00 | 0.058 |
| DD_THROTTLE_0.60 | 0.705 | 0.705 | 0.23 | 0.81 | 0.96/1.00 | 0.121 | 0.000 | 23 | -0.00 | 0.205 |
| PROFIT_RATCHET_0.25 | 0.743 | 0.441 | 0.81 | 2.78 | 0.91/0.99 | 0.114 | 0.000 | 24 | +0.58 | 0.007 |
| PROFIT_RATCHET_0.50 | 0.793 | 0.441 | 0.92 | 5.33 | 0.87/0.99 | 0.102 | 0.000 | 25 | +0.69 | 0.007 |
| CB_PAUSE_W10_-10pct | 0.660 | 0.660 | 0.44 | 0.85 | 0.95/1.00 | 0.097 | 0.000 | 26 | +0.21 | 0.007 |
| CB_PAUSE_W20_-10pct | 0.677 | 0.677 | 0.35 | 0.83 | 0.95/1.00 | 0.109 | 0.000 | 21 | +0.12 | 0.007 |
| CB_HALVE_W10_-10pct | 0.705 | 0.705 | 0.23 | 0.81 | 0.96/1.00 | 0.121 | 0.000 | 23 | -0.00 | 1.000 |

## Exact chronological replay (no resampling)
| env | policy cap/B0 | terminal | peak | maxDD | ruin day active |
|---|---|---:|---:|---:|---:|
| env_a | FLAT_1 250/10 | 0.87 | 10.00 | 0.91 | 3 |
| env_a | FLAT_1 250/100 | 0.64 | 100.00 | 0.99 | 19 |
| env_a | STATIC_FKELLY_0.25 250/100 | 0.49 | 100.00 | 1.00 | 22 |
| env_a | PROFIT_RATCHET_0.50 250/10 | 0.19 | 10.00 | 0.98 | 8 |
| env_a | CB_PAUSE_W10_-10pct 250/100 | 0.49 | 100.00 | 1.00 | 22 |
| env_b_f1 | FLAT_1 250/10 | 0.80 | 10.00 | 0.92 | 4 |
| env_b_f1 | FLAT_1 250/100 | 0.72 | 128.40 | 0.99 | 96 |
| env_b_f1 | STATIC_FKELLY_0.25 250/100 | 0.96 | 451.91 | 1.00 | 29 |
| env_b_f1 | PROFIT_RATCHET_0.50 250/10 | 0.49 | 10.00 | 0.95 | 3 |
| env_b_f1 | CB_PAUSE_W10_-10pct 250/100 | 0.94 | 451.91 | 1.00 | 110 |
| env_b_f2 | FLAT_1 250/10 | 0.39 | 17.63 | 0.98 | 10 |
| env_b_f2 | FLAT_1 250/100 | 0.01 | 107.63 | 1.00 | 106 |
| env_b_f2 | STATIC_FKELLY_0.25 250/100 | 0.76 | 243.21 | 1.00 | 22 |
| env_b_f2 | PROFIT_RATCHET_0.50 250/10 | 6.13 | 22.16 | 0.72 | 8 |
| env_b_f2 | CB_PAUSE_W10_-10pct 250/100 | 0.81 | 243.21 | 1.00 | 51 |
| env_c | FLAT_1 250/10 | 123.95 | 125.05 | 0.56 | 0 |
| env_c | FLAT_1 250/100 | 213.95 | 215.05 | 0.23 | 0 |
| env_c | STATIC_FKELLY_0.25 250/100 | 282.27 | 282.93 | 0.30 | 0 |
| env_c | PROFIT_RATCHET_0.50 250/10 | 123.95 | 125.05 | 0.56 | 0 |
| env_c | CB_PAUSE_W10_-10pct 250/100 | 336.03 | 337.13 | 0.17 | 0 |

## Pareto / dominance and multiplicity
- **Pareto frontier** on (E[log W] max, active ruin min, max-DD q95 min) at cap=$250:
  - env_a, B0=$10: frontier = FLAT_1, STATIC_FKELLY_0.10, DD_THROTTLE_0.25; best E[logW] = FLAT_1 (-0.38); # policies dominating STATIC_FKELLY_0.25 = 12
  - env_a, B0=$100: frontier = STATIC_FKELLY_0.10, STATIC_FKELLY_0.25, PROFIT_RATCHET_0.25, PROFIT_RATCHET_0.50; best E[logW] = STATIC_FKELLY_0.25 (-0.82); # policies dominating STATIC_FKELLY_0.25 = 0
  - env_b_f1, B0=$10: frontier = STATIC_FKELLY_0.25, STATIC_FKELLY_0.50, DD_THROTTLE_0.25, DD_THROTTLE_0.40, PROFIT_RATCHET_0.50, CB_HALVE_W20_-10pct; best E[logW] = PROFIT_RATCHET_0.50 (-0.72); # policies dominating STATIC_FKELLY_0.25 = 0
  - env_b_f1, B0=$100: frontier = FLAT_1, DD_THROTTLE_0.25, PROFIT_RATCHET_0.25, PROFIT_RATCHET_0.50; best E[logW] = PROFIT_RATCHET_0.50 (-0.20); # policies dominating STATIC_FKELLY_0.25 = 8
  - env_b_f2, B0=$10: frontier = PROFIT_RATCHET_0.25, PROFIT_RATCHET_0.50, CB_PAUSE_W10_-10pct, CB_PAUSE_W10_-20pct, CB_PAUSE_W20_-10pct; best E[logW] = PROFIT_RATCHET_0.50 (-0.36); # policies dominating STATIC_FKELLY_0.25 = 10
  - env_b_f2, B0=$100: frontier = FLAT_1, DD_THROTTLE_0.25, DD_THROTTLE_0.40, PROFIT_RATCHET_0.50; best E[logW] = PROFIT_RATCHET_0.50 (0.24); # policies dominating STATIC_FKELLY_0.25 = 12
  - env_c, B0=$10: frontier = PROFIT_RATCHET_0.25, PROFIT_RATCHET_0.50, CB_PAUSE_W10_-10pct; best E[logW] = PROFIT_RATCHET_0.50 (0.92); # policies dominating STATIC_FKELLY_0.25 = 5
  - env_c, B0=$100: frontier = CB_PAUSE_W10_-10pct, CB_PAUSE_W20_-10pct; best E[logW] = CB_PAUSE_W20_-10pct (4.77); # policies dominating STATIC_FKELLY_0.25 = 8
- **Multiplicity** (BH/Holm across all env/fold × policy × cap × B0 × 2 metrics = 816 tests): 189 cells have BH q<0.05 on ΔE[logW] (105 positive, 84 negative); 80 cells have BH q<0.05 on Δruin (68 lower ruin, 12 higher ruin).
- The significance pattern is **not** a clean dominance: profit ratchet shows positive ΔE[logW] in Env B/C B0=$10 cells but higher active ruin in Env C and no effect where the 2x milestone is not reached; CB pause lowers ruin in Env C and Env B F2 but is near-zero/mixed in Env B F1 (slightly negative E[logW] at B0=$10); DD throttle has mixed signs in Env B (worse at B0=$10, better at B0=$100 where static 0.25 overbets relative to the $1 floor) and does not outperform in Env C.

## Interpretation by environment
- **Env A (realized stream; 41 days, 313 deduped tickets, Nov 28-29 excluded)**: negative dollar-weighted ROI -66.1% (raw canonical -42.3% with 3 duplicate winners). Every policy/cap/B0 has P(active ruin < $1) ≈ 1.000 (0.9999-1.000) and E[logW] negative (-1.50 to -0.38); median terminal wealth ≤ $0.87. At B0=$10 `FLAT_1`/`STATIC_FKELLY_0.10` are less bad than `STATIC_FKELLY_0.25` because the $1 minimum forces flat-like stakes; at B0=$100 `STATIC_FKELLY_0.25` is least bad (-0.82), but no governor reverses negative drift. Profit ratchet never reaches milestones in the median path and is identical to static 0.25 in this stream. No positive edge.
- **Env B (observed NCAAB walk-forward, 149/145 dates)**: after exact fees and FBQ-215 Q50 ask-gap, dollar-weighted rung ROI is negative in both seasons (F1: singles -0.191, 2-5x -0.222, 10-50x -0.568; F2: singles -0.046, 2-5x -0.220, 10-50x -0.396). Every policy/cap/B0 has median terminal wealth < $1 and active ruin 0.971-0.9998 (near-certain). Profit ratchet's lower *wealth* ruin (0.73-0.86) reflects vault preservation of residual rare-winner profits, not edge; in F2 B0=$100 it has positive mean E[logW] (≤ +0.24) from rare heavy-tail paths, but the median path still ends below $1 with 99.8% active ruin. DD throttle's sign depends on bankroll: at B0=$10 it is slightly worse than static 0.25 (e.g., F1 ΔE[logW] -0.035), while at B0=$100 it improves E[logW] and lowers active ruin (F1 ΔE[logW] +0.143, Δruin -0.028) because the 0.25 Kelly base overbets at that scale; either way no family establishes positive edge.
- **Env C (regime stress, belief edge +2pp vs true mean +0.75pp, p_stay=0.92)**: At B0=$10 the $1 minimum dominates: FLAT_1 and STATIC_FKELLY_0.25 are numerically identical (E[logW]=0.23, active ruin=0.705), caps never bind, DD throttle offers no benefit, profit ratchet raises median terminal wealth (5.33 vs 0.81) and lowers wealth ruin (0.441 vs 0.705) but raises active trading ruin (0.793 vs 0.705) because locked profit is untouchable; CB pause improves tail/ruin modestly (e.g., W10 -10%: E[logW]=0.44, ruin=0.660). At B0=$100, static/DD/ratchet are nearly identical (E[logW]≈4.70, median≈$127, active ruin≈1.6%, maxDD95≈0.80), while CB pause W10 -10% and W20 -10% improve E[logW] to 4.77 and cut active ruin to 0.2-0.3% and maxDD95 to 0.63-0.67. This is a conditional regime-detection benefit in a synthetic persistent negative-regime process; it does not dominate empirical Env A/B or prove edge.

## Confidence and limitations
- **High confidence**: Env A negative realized PnL and ruin; Env B negative post-fee/ask-gap rung ROI and near-certain active ruin (median terminal wealth < $1 everywhere); $1 minimum floor collapses small-bankroll policy separation. Directly verified from outputs.
- **Moderate confidence**: Env C conditional effects (CB pause tail reduction; profit ratchet wealth preservation at low B0) because Env C is a synthetic Markov regime process with fixed belief edge +2pp, fixed ask grid and no real-ask order book; results depend on p_stay and belief bias.
- **Low / unknown**: any deployment inference to a truly positive-edge regime, live fills, queue/adverse selection, or maker pricing. No shadow_quotes maker simulation exists or is claimed. The profit ratchet's active-vs-wealth ruin distinction depends on the untouchable-vault rule; releasing vault capital would change ruin timing.
- **Short sample caveat**: Env A has 41 dates (not TOO SHORT by the <14 rule, but short and forward-only); Env B seasons have 149/145 dates; Env C is synthetic. No F3 2026-27 real-ask coverage file was present, so no F3 claim is made.

Full per-cell metrics, CIs, clocks, BH/Holm q-values and chronological replays are in `slq022_drawdown_governor_ratchet_floor_staking_pareto.json` (408 cells).
