# FBQ-951: NFL favorite-underdog script drift

Verdict: **NO EDGE**

## Census
- games_total: 1046
- seasons: [2023, 2024, 2025, 2026]
- n_neutral: 26
- n_short_week: 235
- n_push: 39
- n_with_ask: 1046
- alt_key_status: {'-6.5': {'status': 'ok', 'n_events': 6350}, '-2.5': {'status': 'ok', 'n_events': 8393}, '3.5': {'status': 'ok', 'n_events': 8444}, '7.5': {'status': 'ok', 'n_events': 5332}}

## Walk-forward model evals (Brier / log-loss; model vs market close)
| fold | n_test | brier_model | brier_market | ll_model | ll_market | beats_brier | beats_logloss |
| base_f1 | 272 | 0.1925 | 0.2504 | 0.5684 | 0.6939 | True | True |
| base_f2 | 272 | 0.1987 | 0.2495 | 0.5798 | 0.6921 | True | True |
| base_f3 | 230 | 0.1793 | 0.2486 | 0.5367 | 0.6904 | True | True |

## Feature candidates (delta>0 improvement; p = welch vs base)
| cell | n | delta_brier | delta_logloss | p |
| cand_cand_rest_gap_f1 | 272 | 0.0001 | 0.0003 | 0.9944919504682248 |
| cand_cand_rest_gap_f2 | 272 | 0.0002 | 0.0002 | 0.993241273881995 |
| cand_cand_rest_gap_f3 | 230 | 0.0002 | 0.0008 | 0.9932997083992225 |

## Bet cells (clustered bootstrap CIs)
| cell | n | roi | ci_lo_game | ci_hi_game | ci_lo_date | ci_hi_date | p_one_sided |
| all | 44 | -0.3257 | -0.5776 | -0.0709 | -0.5919 | 0.0065 | 0.9870 |
| neutral | 0 | nan | nan | nan | nan | nan | nan |
| non_neutral | 44 | -0.3257 | -0.5776 | -0.0709 | -0.5919 | 0.0065 | 0.9870 |
| short_week | 1 | nan | nan | nan | nan | nan | nan |
| not_short_week | 43 | -0.3102 | -0.5693 | -0.0489 | -0.5881 | 0.0364 | 0.9880 |
| runheavy | 23 | -0.2730 | -0.5976 | 0.1276 | -0.6187 | 0.1354 | 0.9365 |
| shootout | 5 | nan | nan | nan | nan | nan | nan |
| fold1 | 10 | -0.4399 | -0.8142 | 0.1202 | -0.8444 | 0.2398 | 0.9490 |
| fold2 | 24 | -0.2308 | -0.5441 | 0.1488 | -0.6225 | 0.2561 | 0.8995 |
| fold3 | 10 | -0.4413 | -0.8157 | 0.1164 | -0.8677 | 0.1747 | 0.9490 |

## Gate
- n_bets: 44
- n_dates: 29
- roi: -0.32568484429113403
- ci_lo: -0.5776370198699334
- bh_max: 0.9944919504682248
- holm_max: 1.0
- model_beats_market_all_folds: True
- pass: False
- reasons: ['n_ge_50_and_15_et_dates', 'roi_ci_low_gt_0', 'bh_holm']

## Limitations
- PBP candidate feature cand_team_plays only covers 230/1046 games (PBP mart only has 2026-season coverage)
- PBP candidate feature cand_off_snaps only covers 230/1046 games (PBP mart only has 2026-season coverage)
- PBP candidate feature cand_play_count only covers 230/1046 games (PBP mart only has 2026-season coverage)
- only 44 qualifying bets (n>=50 required for EDGE)
- F3 implemented as season-expansion walk-forward (test 2026, capped at 2026-12-26) rather than the fbq911 Design B quote-time fold spec
