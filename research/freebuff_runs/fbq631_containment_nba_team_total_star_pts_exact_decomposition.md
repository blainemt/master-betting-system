# FBQ-631: Exact Arithmetic Containment #3: NBA Team-Total = Star_PTS + Teammates_PTS

Generated: 2026-12-26T03:55:48.900609+00:00 | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Objective and exact model
- Exact decomposition: Team_Total = Star_PTS + Teammates_PTS, both modeled as discrete PMFs on integer grids (Star 0..60, Teammates 0..120), combined by exact FFT convolution (team grid 0..180).
- Causal PMFs: star prior 10 played games (Gaussian kernel smoothing); teammates prior 10 team games of (team points - current star points, 0 if absent).
- Pace-shared latent factor: 11-node Gauss-Hermite standard-normal latent z; conditional exponential tilts shift both Star and Teammates log-tilts with loadings kappa/sd. Per-game tilts exactly anchor both marginal probabilities to market (independent of kappa), then kappa fitted on each train fold by 4-cell likelihood.
- Cells: OO = Team-Total OVER + Star PTS YES; UU = Team-Total UNDER + Star PTS NO. Formal baseline comparisons: B1_market_close (F1/F2), Kalshi mid (F3), plus independent product and Gaussian copula.

## Coverage and guardrail audit
- Historical: games=1265, team-games=2523, by season={'2023-24': 801, '2024-25': 870, '2025-26': 852}.
- Real-vig audit: consensus_main YES main pts rows=19,347; translated_main_fair rows audited=260,047 (fair==ask rate=1.0000), used=0; base matched consensus rows=19,141; consensus fair==ask rate=0.0000.
- F3 global: quote rows=3003686, results= settled Dec ET dates=20, valid ticker-sides=57456, coverage gate=True.
- F3 NBA: KXNBATEAMTOTAL quote rows=0; T-60 entries=12531, team-games with box+causal PMFs=205, games=107, ET dates=17; star unmatched=6, DNP excluded=3, box-unmatched games=2.
- F3 real-ask combo receipts: rows with team-total legs=36, parsed pregame receipt rows=22, dates=['2026-12-08', '2026-12-11']; spread gate unverifiable -> formal combo ROI unavailable.
- ET slate dates converted with America/New_York; Nov 28-29 excluded; DNP excluded; exact ceil taker fees; RFQ cut 1.0854 per extra leg; B=2000 gid/ET-date clustered bootstrap; BH/Holm across all formal tests.

## Fitted dependence parameters
- F1: kappa=-0.8000, rho_gauss=0.3000, n_train=801, n_test=870.
- F2: kappa=-0.8000, rho_gauss=0.2500, n_train=1671, n_test=852.
- F3: kappa=-0.8000, rho_gauss=0.2500, n_f3=205, dates=17.

## OOS F1/F2 Brier/log-loss vs B1_market_close (real-vig consensus_main star + closing-implied team)
| fold | cell | model | n | hit | mean_B1 | mean_model | Brier_model | dBrier | dBrier CI_gid | p | q_BH | Brier_base | dLL |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| F1 | OO | B1_INDEP | 870 | 0.2563 | 0.2533 | 0.2533 | 0.1906 | 0.0000 | [0.0000, 0.0000] | - | - | 0.1906 | 0.0000 |
| F1 | OO | B1_GAUSS | 870 | 0.2563 | 0.2533 | 0.3017 | 0.1927 | 0.0020 | [-0.0009, 0.0050] | - | - | 0.1906 | 0.0050 |
| F1 | OO | EXACT_FFT | 870 | 0.2563 | 0.2533 | 0.2863 | 0.1928 | 0.0022 | [-0.0012, 0.0055] | 0.9135 | 1.0000 | 0.1906 | 0.0055 |
| F1 | OO | EXACT_FFT_CRE | 870 | 0.2563 | 0.2533 | 0.2993 | 0.2017 | 0.0110 | [0.0053, 0.0172] | 1.0000 | 1.0000 | 0.1906 | 0.0481 |
| F1 | UU | B1_INDEP | 870 | 0.3080 | 0.2467 | 0.2467 | 0.2164 | 0.0000 | [0.0000, 0.0000] | - | - | 0.2164 | 0.0000 |
| F1 | UU | B1_GAUSS | 870 | 0.3080 | 0.2467 | 0.2951 | 0.2128 | -0.0036 | [-0.0065, -0.0008] | - | - | 0.2164 | -0.0091 |
| F1 | UU | EXACT_FFT | 870 | 0.3080 | 0.2467 | 0.2798 | 0.2172 | 0.0008 | [-0.0024, 0.0041] | 0.7161 | 1.0000 | 0.2164 | 0.0024 |
| F1 | UU | EXACT_FFT_CRE | 870 | 0.3080 | 0.2467 | 0.2957 | 0.2215 | 0.0051 | [-0.0031, 0.0154] | 0.8696 | 1.0000 | 0.2164 | 0.0744 |
| F2 | OO | B1_INDEP | 852 | 0.2993 | 0.2536 | 0.2536 | 0.2119 | 0.0000 | [0.0000, 0.0000] | - | - | 0.2119 | 0.0000 |
| F2 | OO | B1_GAUSS | 852 | 0.2993 | 0.2536 | 0.2938 | 0.2099 | -0.0020 | [-0.0049, 0.0006] | - | - | 0.2119 | -0.0053 |
| F2 | OO | EXACT_FFT | 852 | 0.2993 | 0.2536 | 0.2820 | 0.2115 | -0.0004 | [-0.0036, 0.0028] | 0.3983 | 1.0000 | 0.2119 | -0.0007 |
| F2 | OO | EXACT_FFT_CRE | 852 | 0.2993 | 0.2536 | 0.2880 | 0.2126 | 0.0006 | [-0.0028, 0.0042] | 0.6492 | 1.0000 | 0.2119 | 0.0018 |
| F2 | UU | B1_INDEP | 852 | 0.2923 | 0.2463 | 0.2463 | 0.2087 | 0.0000 | [0.0000, 0.0000] | - | - | 0.2087 | 0.0000 |
| F2 | UU | B1_GAUSS | 852 | 0.2923 | 0.2463 | 0.2865 | 0.2066 | -0.0021 | [-0.0047, 0.0003] | - | - | 0.2087 | -0.0053 |
| F2 | UU | EXACT_FFT | 852 | 0.2923 | 0.2463 | 0.2748 | 0.2096 | 0.0009 | [-0.0022, 0.0038] | 0.7246 | 1.0000 | 0.2087 | 0.0024 |
| F2 | UU | EXACT_FFT_CRE | 852 | 0.2923 | 0.2463 | 0.2852 | 0.2138 | 0.0051 | [0.0002, 0.0094] | 0.9815 | 1.0000 | 0.2087 | 0.0128 |

## F3 Dec-2026 OOS Brier/log-loss vs Kalshi mid product (star PTS mid X Kalshi ladder-implied team-total)
| cell | model | n | hit | mean_Kalshi | Brier_model | dBrier | dBrier CI_gid | dBrier CI_date | q_BH | dLL |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| OO | KALSHI_MID_INDEP | 205 | 0.2732 | 0.2630 | 0.2009 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | - | 0.0000 |
| OO | KALSHI_GAUSS | 205 | 0.2732 | 0.2630 | 0.2016 | 0.0007 | [-0.0045, 0.0055] | [-0.0030, 0.0044] | - | 0.0004 |
| OO | EXACT_FFT | 205 | 0.2732 | 0.2630 | 0.2010 | 0.0001 | [-0.0065, 0.0062] | [-0.0067, 0.0066] | 1.0000 | -0.0013 |
| OO | EXACT_FFT_CRE | 205 | 0.2732 | 0.2630 | 0.2005 | -0.0004 | [-0.0066, 0.0055] | [-0.0071, 0.0052] | 1.0000 | -0.0031 |
| UU | KALSHI_MID_INDEP | 205 | 0.3268 | 0.2381 | 0.2259 | 0.0000 | [0.0000, 0.0000] | [0.0000, 0.0000] | - | 0.0000 |
| UU | KALSHI_GAUSS | 205 | 0.3268 | 0.2381 | 0.2205 | -0.0054 | [-0.0107, -0.0003] | [-0.0081, -0.0026] | - | -0.0154 |
| UU | EXACT_FFT | 205 | 0.3268 | 0.2381 | 0.2240 | -0.0019 | [-0.0075, 0.0037] | [-0.0064, 0.0031] | 1.0000 | -0.0065 |
| UU | EXACT_FFT_CRE | 205 | 0.3268 | 0.2381 | 0.2256 | -0.0003 | [-0.0082, 0.0076] | [-0.0077, 0.0079] | 1.0000 | -0.0021 |

## Creative candidate scan (t2735u, walk-forward offset logit on top of EXACT_FFT)
| feature | cell | n | dBrier | CI_gid | dBrier_F3 | p_brier | q_BH |
|---|---|---:|---:|---|---:|---:|---:|
| blowout_x_carry | OO | 1927 | 0.0002 | [-0.0001, 0.0005] | 0.0002 | 0.9505 | 1.0000 |
| blowout_x_carry | UU | 1927 | 0.0002 | [-0.0001, 0.0004] | 0.0002 | 0.8681 | 1.0000 |
| opp_pace10 | OO | 1927 | 0.0000 | [-0.0001, 0.0001] | 0.0000 | 0.6052 | 1.0000 |
| opp_pace10 | UU | 1927 | 0.0003 | [-0.0009, 0.0015] | 0.0003 | 0.6852 | 1.0000 |
| pace_x_total | OO | 1927 | 0.0002 | [-0.0001, 0.0005] | 0.0002 | 0.9475 | 1.0000 |
| pace_x_total | UU | 1927 | 0.0000 | [-0.0004, 0.0005] | 0.0000 | 0.5662 | 1.0000 |
| prior_corr_SR | OO | 1927 | -0.0000 | [-0.0002, 0.0001] | -0.0000 | 0.2909 | 1.0000 |
| prior_corr_SR | UU | 1927 | 0.0003 | [-0.0001, 0.0008] | 0.0003 | 0.9560 | 1.0000 |
| rest_prior_sd | OO | 1927 | 0.0004 | [-0.0003, 0.0012] | 0.0004 | 0.8751 | 1.0000 |
| rest_prior_sd | UU | 1927 | -0.0002 | [-0.0005, 0.0002] | -0.0002 | 0.1354 | 1.0000 |
| star_3pa_share | OO | 1927 | 0.0000 | [-0.0003, 0.0003] | 0.0000 | 0.5207 | 1.0000 |
| star_3pa_share | UU | 1927 | 0.0003 | [-0.0003, 0.0008] | 0.0003 | 0.8646 | 1.0000 |
| star_carry | OO | 1927 | -0.0001 | [-0.0004, 0.0003] | -0.0001 | 0.3538 | 1.0000 |
| star_carry | UU | 1927 | 0.0001 | [-0.0001, 0.0003] | 0.0001 | 0.8261 | 1.0000 |
| star_fta_rate | OO | 1927 | -0.0000 | [-0.0002, 0.0001] | -0.0000 | 0.4173 | 1.0000 |
| star_fta_rate | UU | 1927 | -0.0000 | [-0.0003, 0.0002] | -0.0000 | 0.3993 | 1.0000 |
| star_min_cv | OO | 1927 | 0.0003 | [-0.0004, 0.0010] | 0.0003 | 0.8021 | 1.0000 |
| star_min_cv | UU | 1927 | 0.0005 | [-0.0004, 0.0015] | 0.0005 | 0.8831 | 1.0000 |
| star_usg_share | OO | 1927 | -0.0001 | [-0.0005, 0.0004] | -0.0001 | 0.3828 | 1.0000 |
| star_usg_share | UU | 1927 | 0.0000 | [-0.0002, 0.0002] | 0.0000 | 0.5587 | 1.0000 |
| team_pace10 | OO | 1927 | 0.0000 | [-0.0004, 0.0005] | 0.0000 | 0.5767 | 1.0000 |
| team_pace10 | UU | 1927 | 0.0001 | [-0.0004, 0.0007] | 0.0001 | 0.6897 | 1.0000 |
| teammate_abs_shock | OO | 1927 | -0.0001 | [-0.0004, 0.0002] | -0.0001 | 0.2949 | 1.0000 |
| teammate_abs_shock | UU | 1927 | 0.0000 | [-0.0003, 0.0004] | 0.0000 | 0.5552 | 1.0000 |

## F3 real-ask ROI and maker diagnostics
| cell | n | dates | hit | mean_ask | ROI_post_fee | CI_gid | CI_date | p_le0 | claimable_15plus |
|---|---:|---:|---:|---:|---:|---|---|---:|---|
| STAR_ALL | 410 | 17 | 0.5000 | 0.5061 | -0.0496 | [-0.0503, -0.0489] | [-0.0510, -0.0484] | 1.0000 | True |
| STAR_YES | 205 | 17 | 0.4244 | 0.5126 | -0.2032 | [-0.3388, -0.0704] | [-0.2963, -0.1015] | 1.0000 | True |
| STAR_NO | 205 | 17 | 0.5756 | 0.4996 | 0.1079 | [-0.0333, 0.2384] | [0.0018, 0.1912] | 0.0655 | True |
| TT_ALL | 22 | 2 | 0.5000 | 0.4389 | 0.0895 | [-1.0000, 0.3426] | [-1.0000, 0.3426] | 0.2504 | False (spread<=0.05 unverifiable on receipt legs; n_dates<15) |
| TT_TT_NO_STAR_NO | 22 | 2 | 0.5000 | 0.4389 | 0.0895 | [-1.0000, 0.3426] | [-1.0000, 0.3426] | 0.2704 | False (spread<=0.05 unverifiable on receipt legs; n_dates<15) |
| TT_TT_YES_STAR_YES | 0 | 0 | - | - | - | - | - | - | False (spread<=0.05 unverifiable on receipt legs; n_dates<15) |

- Shadow maker diagnostic (no claim): cache_rows=9989, filtered KXNBAPTS rows=1480, dates=9 (<15), cells=['YES_PTS', 'NO_PTS', 'ALL_PTS'].
- Frozen evaluator primary F3 panel=F3 star PTS main-line real-ask long panel (YES+NO sides, spread<=0.05, 16 ET dates); team-total real asks unavailable in quote archive; rows=410; metrics={'n': 410, 'hit_rate': 0.5, 'brier': 0.24705365853658537, 'log_loss': 0.6872159461881062, 'brier_model': 0.24705365853658537, 'brier_market': 0.2470980487804878, 'brier_skill_vs_market': 0.00017964627451128035, 'roi_post_fee': -0.04960593416782571, 'p_value_roi_post_fee_le0': 1.0}; blind_recompute=PROMOTE_OK.

## Gate verdict and limitations
- Winner model on OOS F1/F2: **EXACT_FFT** (mean dBrier EXACT_FFT=0.0009, EXACT_FFT_CRE=0.0055).
- Gate: prob_pass_hist=False, prob_pass_f3=False, prob_pass_both=False, roi_pass_f3_combo_real_ask_15plus=False.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Reason: F3 real 15+ ET-date team-total asks are absent from quote_time_log; combo receipts span 4 dates and lack the opposite-side quote needed for spread<=0.05.
- Multiplicity: 75 formal tests; BH<=0.05=0; Holm<=0.05=0.
- Limitation: KXNBATEAMTOTAL has zero quote_time_log rows; F3 team-total real asks exist only in 36 combo receipts across 4 ET dates and lack opposite-side spread data.
- Limitation: Historical F1/F2 Kalshi mid unavailable (quote_time_log starts Dec-2026); F1/F2 are evaluated vs B1_market_close only.
- Limitation: F3 B1_market_close unavailable (no historical real-vig game/team-total closes for Dec-2026); F3 is evaluated vs Kalshi mid.
- Limitation: Historical team-total baseline is closing-line-implied Student-t(df=4), not a real-vig team-total market quote.
- Limitation: Maker simulation is diagnostic only: shadow_sim dates<15 and KXNBATEAMTOTAL absent; no maker ROI claim.

## Artifacts
- Script: `fbq631_containment_nba_team_total_star_pts_exact_decomposition.py` (0 live wiring)
- Report: `fbq631_containment_nba_team_total_star_pts_exact_decomposition.md`
- Metrics: `fbq631_containment_nba_team_total_star_pts_exact_decomposition.json`
- 5-line verified summary appended to `MASTER_FINDINGS.md`.
