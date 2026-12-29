# FBQ-369 — Pace- & Blowout-Conditioned Cross-Team Negative-Correlation Bundles vs Uncoupled Maker Singles

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

Research only. Read-only derived parquet inputs; no SQLite opened, no bets/RFQs/APIs/live processes/secrets touched, no raw prediction dumps written, no git push.

## Hypothesis and pre-registered design
- FBQ-357 (static same-team YES+NO) failed: shared pace/scoring variance swamps zero-sum substitution and the H=0.618 RFQ haircut destroys modest lifts. FBQ-369 partials pace+spread out of each leg probit, tests conditioned regimes, fits train-only residual copulas, and compares execution wrappers on identical pairs.
- Regimes (one bundle/game): R1 NBA low-pace (bottom-tercile `pace_game`, train-fold cut) same-team PTS rank1 YES + rank2 NO; R2 NBA blowout (|spread_proxy_home|>=8.5) favored rank3 YES + underdog rank1 NO; R3 NBA tight (|spread|<=4.0) home lead-reb YES + away lead-reb NO; R4 NFL lopsided (|spread|>=7) favored RB rush YES + trailing WR1 rec-yds NO.
- Residualization: per-leg probit OLS on train-standardized [pace, spread] (NBA) / [total, |spread|] (NFL); Gaussian / Student-t (rho+nu grid) / Clayton / Gumbel (tau-mapped, rotated for tau<0) fit on train residuals; OOS joint = copula CDF at residual-adjusted marginals vs fair-product independence.
- Wrappers on identical pairs: W1 RFQ combo `clip(ask1*ask2/H,.01,.98)` H in {0.618, 0.7705, 0.90} (taker + maker stress); W2 uncoupled maker singles (exact maker fee, zero haircut); W3 cross-game highest-edge pairing (diagnostic, point ROI only). Fees: taker `ceil(0.07p(1-p)100)/100`, maker `ceil(0.0175p(1-p)100)/100`.
- Folds F1 (train 2023-24 -> test 2024-25), F2 (train 2023-24+2024-25 -> test 2025-26), strict chronological, zero gid/date overlap asserted, Nov 28-29 excluded. F3 Dec-2026 zero-refit sanity (see below). B=1000 paired date+gid clustered CIs.
- Primary multiplicity: 4 regimes x 2 folds x 3 endpoints (W2 maker ROI, lift, Gaussian dBrier) = 24 tests (BH + Holm).

## Data census
- `nba_main_leg_rows_wide`: 56073
- `nfl_main_leg_rows_wide`: 9928
- `bundles_by_family`: {"R1_NBA_LOWPACE_PTS_TOP2": 2402, "R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR": 483, "R2V_VICEVERSA_DIAG": 483, "R3_NBA_TIGHT_XTEAM_REB": 362, "R4_NFL_SCRIPT_FAVRB_TRAILWR": 139}
- `bundles_seasons_by_family`: {"R1_NBA_LOWPACE_PTS_TOP2": {"2024-25": 866, "2025-26": 848, "2023-24": 688}, "R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR": {"2024-25": 182, "2025-26": 158, "2023-24": 143}, "R2V_VICEVERSA_DIAG": {"2024-25": 182, "2025-26": 158, "2023-24": 143}, "R3_NBA_TIGHT_XTEAM_REB": {"2025-26": 141, "2024-25": 129, "2023-24": 92}, "R4_NFL_SCRIPT_FAVRB_TRAILWR": {"2025-26": 54, "2024-25": 46, "2023-24": 39}}
- `detail`: {"min_prior_nba": 5, "min_prior_nfl": 3, "blowout_nba_abs_spread_ge": 8.5, "tight_nba_abs_spread_le": 4.0, "nfl_abs_spread_ge": 7.0, "nov28_29_excluded": true, "nba_total_proxy": "pace_game (f_total all-NaN for NBA legs)", "phil2_note": "Gauss-Legendre quadrature for Gaussian/t copulas"}

## F1 / F2 results
| fold | regime | n | n_train | rho_resid | tau | nu_t | OOS L | L CI date | dBrier Gauss/fair | dLL Gauss/fair | W2 maker ROI | W2 CI date | W1 ROI@.618 taker | W1 ROI@.90 taker | qBH(W2) | qBH(L) | qBH(dBrier) |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| F1 | R1_NBA_LOWPACE_PTS_TOP2 | 372 | 235 | 0.032 | -0.065 | 15 | 0.961 | [0.821, 1.109] | -0.00000 | 0.00002 | -0.1183 | [-0.1777, -0.0537] | -0.5006 | -0.2863 | 1.0 | 1.0 | 1.0 |
| F1 | R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR | 182 | 143 | -0.006 | -0.009 | 30 | 0.828 | [0.572, 1.111] | 0.00075 | 0.00201 | -0.0745 | [-0.1665, 0.0225] | -0.5697 | -0.3849 | 1.0 | 1.0 | 1.0 |
| F1 | R3_NBA_TIGHT_XTEAM_REB | 129 | 92 | 0.051 | 0.021 | 30 | 1.238 | [0.928, 1.557] | -0.00116 | -0.00317 | 0.0116 | [-0.0942, 0.1190] | -0.3562 | -0.0799 | 1.0 | 0.8031968031968031 | 1.0 |
| F1 | R4_NFL_SCRIPT_FAVRB_TRAILWR | 46 | 39 | -0.350 | -0.196 | 30 | 0.782 | [0.381, 1.257] | -0.00271 | -0.00754 | -0.2004 | [-0.4116, -0.0081] | -0.5932 | -0.4187 | 1.0 | 1.0 | 1.0 |
| F2 | R1_NBA_LOWPACE_PTS_TOP2 | 155 | 524 | -0.062 | -0.034 | 30 | 1.164 | [0.889, 1.460] | 0.00068 | 0.00185 | -0.0552 | [-0.1551, 0.0581] | -0.3944 | -0.1345 | 1.0 | 0.9510489510489512 | 1.0 |
| F2 | R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR | 158 | 325 | -0.030 | -0.022 | 30 | 0.977 | [0.707, 1.252] | 0.00002 | 0.00016 | -0.0788 | [-0.1804, 0.0223] | -0.4912 | -0.2728 | 1.0 | 1.0 | 1.0 |
| F2 | R3_NBA_TIGHT_XTEAM_REB | 141 | 221 | 0.039 | 0.028 | 30 | 0.993 | [0.683, 1.333] | -0.00335 | -0.00908 | -0.0807 | [-0.1957, 0.0354] | -0.4844 | -0.2631 | 1.0 | 1.0 | 0.8031968031968031 |
| F2 | R4_NFL_SCRIPT_FAVRB_TRAILWR | 54 | 85 | -0.248 | -0.156 | 30 | 1.041 | [0.632, 1.442] | 0.00301 | 0.00860 | -0.0084 | [-0.1594, 0.1319] | -0.4568 | -0.2237 | 1.0 | 1.0 | 1.0 |

## Copula comparison (OOS dBrier vs fair-product independence; <0 = copula better)
| fold | regime | Gaussian | Student-t | Clayton | Gumbel | W3 pairs | W3 ROI@.618 taker |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | R1_NBA_LOWPACE_PTS_TOP2 | -0.00000 | -0.00000 | 0.00045 | 0.00046 | 372 | -0.5122 |
| F1 | R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR | 0.00075 | 0.00075 | 0.00100 | 0.00100 | 182 | -0.5587 |
| F1 | R3_NBA_TIGHT_XTEAM_REB | -0.00116 | -0.00116 | -0.00082 | -0.00082 | 129 | -0.3745 |
| F1 | R4_NFL_SCRIPT_FAVRB_TRAILWR | -0.00271 | -0.00271 | 0.00729 | 0.00733 | 46 | -0.6837 |
| F2 | R1_NBA_LOWPACE_PTS_TOP2 | 0.00068 | 0.00068 | -0.00080 | -0.00081 | 154 | -0.4445 |
| F2 | R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR | 0.00002 | 0.00002 | 0.00011 | 0.00011 | 158 | -0.5049 |
| F2 | R3_NBA_TIGHT_XTEAM_REB | -0.00335 | -0.00335 | -0.00334 | -0.00334 | 141 | -0.4862 |
| F2 | R4_NFL_SCRIPT_FAVRB_TRAILWR | 0.00301 | 0.00301 | 0.00122 | 0.00121 | 54 | -0.3404 |

## Multiplicity
- Primary family: 24 tests, min p=0.056943056943056944, min BH q=0.8031968031968031, min Holm q=1.0, BH<=0.05=0, Holm<=0.05=0.
- Secondary (other copulas + W1 grid + R2-viceversa, diagnostic): 90 tests, min BH q=1.0, BH<=0.05=0, Holm<=0.05=0.

## F3 Dec-2026 zero-refit sanity
- Forward rows prepared=781, gids=75. Skipped: {"R1_NBA_LOWPACE_PTS_TOP2": "no forward pace_game", "R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR": "no forward spread", "R4_NFL_SCRIPT_FAVRB_TRAILWR": "no forward NFL rows"}.
- `R3_F3_NOTIGHT`: n=55, OOS L=1.014 CI date=[0.878, 1.146], W2 maker ROI=-0.0132, W1 ROI@.618 taker=-0.3253 (tight-spread unverifiable, fair marginals; sanity-only).

## Gate verdicts
- **EDGE: False** — family passes if W2 maker-singles ROI>0 with both date & gid 95% CI>0 AND BH q<=0.05 AND OOS lift>1 point-estimate in BOTH F1 and F2.
- **DEPLOYABLE_FIX: False** — family passes if train-fitted Gaussian residual copula beats fair-product independence on Brier AND log-loss with both date & gid 95% CI upper<0 AND BH q<=0.05 in BOTH F1 and F2 (Gaussian pre-registered as primary copula).
- `R1_NBA_LOWPACE_PTS_TOP2`: EDGE=False, DEPLOYABLE_FIX=False.
- `R2_NBA_BLOWOUT_FAVBENCH_DOGSTAR`: EDGE=False, DEPLOYABLE_FIX=False.
- `R3_NBA_TIGHT_XTEAM_REB`: EDGE=False, DEPLOYABLE_FIX=False.
- `R4_NFL_SCRIPT_FAVRB_TRAILWR`: EDGE=False, DEPLOYABLE_FIX=False.
- R2 vice-versa diagnostic F1: n=182, L=0.798, W2 maker ROI=-0.0866 (not gated).
- R2 vice-versa diagnostic F2: n=158, L=0.973, W2 maker ROI=-0.0806 (not gated).

## Limitations
- Historical combo ask is a proxy (product of single-leg ask proxies) with no observed multi-leg Kalshi quote; ROI is a translated-price calculation under the RFQ haircut H grid. W2 maker singles assume fills at the proxy ask (no adverse-selection haircut beyond the maker fee).
- NBA game-total line is absent from the allowed files for NBA rows (f_total all-NaN in fs_parlay_legs); pace_game is used as the total/pace conditioning proxy and partialled out.
- Forward F3 file has no pace/spread/NFL; R1/R2/R4 are unavailable forward and R3 is built unfiltered (sanity-only).
- Student-t joint uses chi-square mixing-strata quadrature; Gaussian joint uses Gauss-Legendre quadrature (both validated against rho=0 independence).
- Nov 28-29 dates excluded throughout.

## Artifacts
- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.py`
- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.json`
- `fbq369_pace_conditioned_cross_team_negative_corr_maker_vs_rfq.md`
