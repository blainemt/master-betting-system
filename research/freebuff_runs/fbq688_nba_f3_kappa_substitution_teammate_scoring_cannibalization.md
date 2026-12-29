# FBQ-688 - FBQ-631 follow-up: kappa=-0.80 NBA star-vs-teammate scoring substitution in same-team opposite-direction 2-leg SGPs

- Generated: 2026-12-26T10:55:39.465844+00:00
- Verdict: **NO EDGE**; EDGE=False; DEPLOYABLE_FIX=False
- Winner model (chosen on historical F1/F2 target-cell mean dBrier): `KAPPA_FFT_FIT`
- Scope: research only; no bets/APIs/live wiring; read-only inputs.

## Mandatory guardrails / data audit

- Historical legs audit (pts, real-vig consensus_main): `{"alt_dist_nonzero_used": 0, "consensus_fair_eq_ask_rate": 0.0, "consensus_main_yes_main_rows": 19347, "nba_rows": 298741, "translated_fair_eq_ask_rate": 1.0, "translated_main_fair_rows_audited": 260047, "translated_rows_used": 0}`
- Historical pts pairs: 2516 pairs, 1265 games, 466 dates; by_season={'2023-24': 798, '2024-25': 870, '2025-26': 848}; skipped insufficient prior=45.
- F3 global coverage: quote_files=520, quote_total_rows=3012304, settled ET dates Dec-2026=20, valid settled ticker-sides=28240, multi-date >=15 gate=True, full F3 coverage gate=True.
- F3 pts panel: pairs=214, games=107, dates=17; entries=5566, matched_players=1432, dnp_excluded=16, unmatched=63, skipped_push=0, skipped_prior=0.
- F3 ET dates: 2026-12-03, 2026-12-04, 2026-12-05, 2026-12-06, 2026-12-07, 2026-12-08, 2026-12-10, 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23, 2026-12-25.
- PBP stagger intervals: {"n_games": 1573, "n_intervals_keys": 33923, "sample_gids": ["401809234", "401809235", "401809236"]}.
- `translated_main_fair` rows are NEVER used in any ROI/EDGE claim; historical uses real-vig `consensus_main` fair, F3 uses live Kalshi mid and real single-leg asks.
- Historical Kalshi mid is unavailable locally (quote archive begins Dec-2026); F3 has no historical real-vig consensus close. Strict dual-baseline (B1_market_close + Kalshi mid) is therefore structurally unavailable; reported separately with strict_dual_available=False.
- True 2-leg RFQ audit: real_kalshi_combos 2-leg quote rows=4 (NBA 2-leg PTS=0), safe_leg_requote 2-leg quote rows=4 (NBA 2-leg PTS=0); true_2leg_nba_pts_same_team=0. F3 uses fair-correlation markup on real leg asks (zero nth-root smearing).

## Model and exact discrete PMF / FFT / kappa definition

- Co-Star = second-highest main points-line teammate in the same team-game (Star1 = highest line).
- Strictly causal kernel-smoothed discrete PMFs on integer grid 0..60 (prior 10 played games, bw=1.8), calibrated to market P(over) by per-game exponential tilts; shared Gauss-Hermite latent factor (KZ=11) with signed loadings a1=|kappa|/sd1, a2=kappa/sd2 (kappa<0 = substitution).
- Models: `B1_GAUSS` (Gaussian copula rho fit on train); `KAPPA_FFT_FIT` (kappa fit on train); `KAPPA_FFT_M080` (fixed verified kappa=-0.80); `KAPPA_FFT_M080_SHARE` (co-star loading scaled by prior co-star share of teammate scoring); `KAPPA_M080_CRE` (offset logistic on top of M080 with base+creative features). Baseline reference `B1_CONST_CORR` = empirical per-cell multiplier on the independent product (correlation-aware reference, not the mandated gate baseline).
- Fair-correlation markup F3 ask: `M_fair = P_model(cell)/(p1_side_mid*p2_side_mid)`, `combo_ask = clip(ask1_side * ask2_side * M_fair, 0.01, 0.98)`; exact ceil 0.07 taker fee; spread<=0.05 on both legs; DNP/push excluded; 15+ ET slate dates. `MODEL_FAIR` and `INDEP_LEGASK_DIAG` are diagnostic only (not claimable).
- FFT convolution diagnostic (M080): n_rows=80, max_abs_diff_fft_vs_direct=2.7755575615628914e-17, max_abs_norm_err=8.881784197001252e-16, mean_sum_abs_diff=7.105427357601002e-15.
- E-values (winner primary F3): Brier improvement log10e=-0.0001 e-p=1.0000; hit-minus-faircorr-ask log10e=0.0675 e-p=0.8560.

## Fitted dependence / kappa by fold

| fold | n_train | n_test | kappa_fit | kappa_nll | rho_gauss | nll_gauss | gid_overlap | share2_mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 798 | 870 | 0.150 | 1.3877 | -0.000 | 1.3877 | 0 | 0.202 |
| F2 | 1668 | 848 | 0.150 | 1.3853 | -0.000 | 1.3853 | 0 | 0.198 |
| F3 | 2516 | 214 | 0.150 | 1.3847 | -0.000 | 1.3848 | - | 0.196 |

## Historical OOS probability evaluation (F1/F2; baseline B1_market_close = real-vig consensus_main independent product)

Target cells: Y1N2 = Star1 YES + Co-Star NO; N1Y2 = Star1 NO + Co-Star YES. Negative dBrier/dlogloss beats baseline. q_BH is across all formal tests.

| fold | cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier | q_BH(Brier) |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|
| F1 | Y1N2 | B1_GAUSS | 870 | 0.236 | 0.1798 | 0.1798 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.000 |
| F1 | Y1N2 | KAPPA_FFT_FIT | 870 | 0.236 | 0.1798 | 0.1797 | -0.00015 | [-0.0004, 0.0001] | [-0.0004, 0.0001] | 1.000 |
| F1 | Y1N2 | KAPPA_FFT_M080 | 870 | 0.236 | 0.1798 | 0.1861 | 0.00625 | [0.0026, 0.0100] | [0.0026, 0.0100] | 1.000 |
| F1 | Y1N2 | KAPPA_FFT_M080_SHARE | 870 | 0.236 | 0.1798 | 0.1807 | 0.00090 | [-0.0001, 0.0019] | [-0.0002, 0.0019] | 1.000 |
| F1 | Y1N2 | KAPPA_M080_CRE | 870 | 0.236 | 0.1798 | 0.2049 | 0.02505 | [0.0159, 0.0338] | [0.0155, 0.0342] | 1.000 |
| F1 | N1Y2 | B1_GAUSS | 870 | 0.278 | 0.2018 | 0.2018 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.000 |
| F1 | N1Y2 | KAPPA_FFT_FIT | 870 | 0.278 | 0.2018 | 0.2020 | 0.00012 | [-0.0001, 0.0004] | [-0.0001, 0.0004] | 1.000 |
| F1 | N1Y2 | KAPPA_FFT_M080 | 870 | 0.278 | 0.2018 | 0.2032 | 0.00140 | [-0.0025, 0.0054] | [-0.0023, 0.0052] | 1.000 |
| F1 | N1Y2 | KAPPA_FFT_M080_SHARE | 870 | 0.278 | 0.2018 | 0.2013 | -0.00052 | [-0.0016, 0.0006] | [-0.0016, 0.0005] | 1.000 |
| F1 | N1Y2 | KAPPA_M080_CRE | 870 | 0.278 | 0.2018 | 0.2181 | 0.01629 | [0.0066, 0.0277] | [0.0062, 0.0300] | 1.000 |
| F2 | Y1N2 | B1_GAUSS | 848 | 0.258 | 0.1914 | 0.1914 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.000 |
| F2 | Y1N2 | KAPPA_FFT_FIT | 848 | 0.258 | 0.1914 | 0.1914 | 0.00004 | [-0.0002, 0.0003] | [-0.0002, 0.0003] | 1.000 |
| F2 | Y1N2 | KAPPA_FFT_M080 | 848 | 0.258 | 0.1914 | 0.1947 | 0.00330 | [-0.0004, 0.0069] | [-0.0003, 0.0068] | 1.000 |
| F2 | Y1N2 | KAPPA_FFT_M080_SHARE | 848 | 0.258 | 0.1914 | 0.1913 | -0.00004 | [-0.0010, 0.0009] | [-0.0010, 0.0009] | 1.000 |
| F2 | Y1N2 | KAPPA_M080_CRE | 848 | 0.258 | 0.1914 | 0.1969 | 0.00549 | [0.0011, 0.0097] | [0.0010, 0.0096] | 1.000 |
| F2 | N1Y2 | B1_GAUSS | 848 | 0.243 | 0.1838 | 0.1838 | 0.00000 | [0.0000, 0.0000] | [0.0000, 0.0000] | 1.000 |
| F2 | N1Y2 | KAPPA_FFT_FIT | 848 | 0.243 | 0.1838 | 0.1837 | -0.00005 | [-0.0003, 0.0002] | [-0.0003, 0.0002] | 1.000 |
| F2 | N1Y2 | KAPPA_FFT_M080 | 848 | 0.243 | 0.1838 | 0.1892 | 0.00538 | [0.0016, 0.0093] | [0.0018, 0.0087] | 1.000 |
| F2 | N1Y2 | KAPPA_FFT_M080_SHARE | 848 | 0.243 | 0.1838 | 0.1842 | 0.00048 | [-0.0005, 0.0015] | [-0.0004, 0.0014] | 1.000 |
| F2 | N1Y2 | KAPPA_M080_CRE | 848 | 0.243 | 0.1838 | 0.1902 | 0.00638 | [0.0021, 0.0106] | [0.0023, 0.0103] | 1.000 |

## F3 OOS probability evaluation (Dec-2026; baseline KALSHI_MID = Kalshi mid independent product)

| cell | model | n | hit | brier_base | brier_model | dBrier | CI_gid dBrier | CI_date dBrier | q_BH(Brier) |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| Y1N2 | B1_GAUSS | 214 | 0.238 | 0.1834 | 0.1834 | -0.00000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 1.000 |
| Y1N2 | KAPPA_FFT_FIT | 214 | 0.238 | 0.1834 | 0.1833 | -0.00017 | [-0.0006, 0.0003] | [-0.0005, 0.0003] | 1.000 |
| Y1N2 | KAPPA_FFT_M080 | 214 | 0.238 | 0.1834 | 0.1897 | 0.00630 | [-0.0012, 0.0132] | [-0.0027, 0.0122] | 1.000 |
| Y1N2 | KAPPA_FFT_M080_SHARE | 214 | 0.238 | 0.1834 | 0.1840 | 0.00054 | [-0.0015, 0.0023] | [-0.0020, 0.0021] | 1.000 |
| Y1N2 | KAPPA_M080_CRE | 214 | 0.238 | 0.1834 | 0.1990 | 0.01557 | [0.0057, 0.0249] | [0.0068, 0.0230] | 1.000 |
| N1Y2 | B1_GAUSS | 214 | 0.290 | 0.2098 | 0.2098 | -0.00000 | [-0.0000, 0.0000] | [-0.0000, 0.0000] | 1.000 |
| N1Y2 | KAPPA_FFT_FIT | 214 | 0.290 | 0.2098 | 0.2101 | 0.00032 | [-0.0001, 0.0008] | [-0.0000, 0.0008] | 1.000 |
| N1Y2 | KAPPA_FFT_M080 | 214 | 0.290 | 0.2098 | 0.2082 | -0.00157 | [-0.0091, 0.0061] | [-0.0086, 0.0042] | 1.000 |
| N1Y2 | KAPPA_FFT_M080_SHARE | 214 | 0.290 | 0.2098 | 0.2089 | -0.00088 | [-0.0027, 0.0010] | [-0.0027, 0.0005] | 1.000 |
| N1Y2 | KAPPA_M080_CRE | 214 | 0.290 | 0.2098 | 0.2126 | 0.00279 | [-0.0051, 0.0105] | [-0.0040, 0.0090] | 1.000 |

## Creative t2735u PBP/DuckDB-derived univariate WF scan

Listed below are all 12 additional creative candidate variables; full formal rows are in JSON. Each is an OffsetLogit add-on using one feature on top of the KAPPA_FFT_M080 offset; delta is model vs the fold baseline (B1_market_close or Kalshi mid); delta vs the M080 base offset itself is stored in JSON (`delta_brier_vs_M080`).

| feature | cell | pooled hist dBrier | CI_gid | CI_date | F3 dBrier | CI_gid | CI_date |
|---|---|---:|---|---|---:|---|---|
| pbp_stagger_ratio | Y1N2 | 0.00479 | [0.0021, 0.0074] | [0.0020, 0.0075] | 0.00694 | [-0.0010, 0.0148] | [-0.0028, 0.0131] |
| pbp_stagger_ratio | N1Y2 | 0.00336 | [0.0006, 0.0062] | [0.0007, 0.0059] | -0.00148 | [-0.0086, 0.0050] | [-0.0083, 0.0040] |
| pbp_overlap_frac | Y1N2 | 0.00479 | [0.0022, 0.0074] | [0.0021, 0.0075] | 0.00923 | [0.0004, 0.0180] | [-0.0020, 0.0167] |
| pbp_overlap_frac | N1Y2 | 0.00336 | [0.0006, 0.0061] | [0.0008, 0.0061] | -0.00241 | [-0.0082, 0.0033] | [-0.0078, 0.0020] |
| pbp_stagger_x_usg | Y1N2 | 0.00479 | [0.0021, 0.0074] | [0.0020, 0.0075] | 0.00715 | [-0.0011, 0.0154] | [-0.0031, 0.0136] |
| pbp_stagger_x_usg | N1Y2 | 0.00336 | [0.0006, 0.0062] | [0.0007, 0.0059] | -0.00152 | [-0.0088, 0.0051] | [-0.0085, 0.0041] |
| stagger_x_usg | Y1N2 | 0.00477 | [0.0021, 0.0075] | [0.0020, 0.0074] | 0.00580 | [-0.0017, 0.0133] | [-0.0041, 0.0120] |
| stagger_x_usg | N1Y2 | 0.00367 | [0.0008, 0.0064] | [0.0010, 0.0064] | -0.00159 | [-0.0090, 0.0058] | [-0.0090, 0.0042] |
| absorption_x_lowtotal | Y1N2 | 0.00657 | [0.0031, 0.0098] | [0.0029, 0.0104] | 0.00748 | [-0.0001, 0.0146] | [0.0012, 0.0125] |
| absorption_x_lowtotal | N1Y2 | 0.00336 | [0.0006, 0.0060] | [0.0009, 0.0059] | -0.00156 | [-0.0090, 0.0058] | [-0.0091, 0.0040] |
| prior_corr_x_usg | Y1N2 | 0.00589 | [0.0030, 0.0086] | [0.0030, 0.0089] | 0.00611 | [-0.0010, 0.0132] | [-0.0030, 0.0122] |
| prior_corr_x_usg | N1Y2 | 0.00328 | [0.0004, 0.0061] | [0.0007, 0.0059] | -0.00131 | [-0.0086, 0.0062] | [-0.0089, 0.0048] |
| prior_corr_x_lowtotal | Y1N2 | 0.00481 | [0.0022, 0.0073] | [0.0021, 0.0075] | 0.00602 | [-0.0017, 0.0131] | [-0.0028, 0.0120] |
| prior_corr_x_lowtotal | N1Y2 | 0.00349 | [0.0007, 0.0062] | [0.0010, 0.0061] | -0.00132 | [-0.0092, 0.0062] | [-0.0097, 0.0051] |
| pace_x_usg | Y1N2 | 0.00467 | [0.0021, 0.0073] | [0.0019, 0.0074] | 0.00587 | [-0.0015, 0.0130] | [-0.0029, 0.0118] |
| pace_x_usg | N1Y2 | 0.00327 | [0.0006, 0.0059] | [0.0007, 0.0058] | -0.00186 | [-0.0092, 0.0053] | [-0.0089, 0.0040] |
| opp_def_adv | Y1N2 | 0.00476 | [0.0021, 0.0075] | [0.0020, 0.0074] | 0.00582 | [-0.0018, 0.0128] | [-0.0036, 0.0113] |
| opp_def_adv | N1Y2 | 0.00354 | [0.0006, 0.0064] | [0.0008, 0.0063] | -0.00163 | [-0.0090, 0.0055] | [-0.0090, 0.0039] |
| prior_pts_cv_sum | Y1N2 | 0.00455 | [0.0019, 0.0071] | [0.0020, 0.0073] | 0.00641 | [-0.0008, 0.0137] | [-0.0030, 0.0129] |
| prior_pts_cv_sum | N1Y2 | 0.00433 | [0.0010, 0.0075] | [0.0015, 0.0073] | -0.00121 | [-0.0085, 0.0062] | [-0.0083, 0.0044] |
| star_gap_rel | Y1N2 | 0.00492 | [0.0024, 0.0076] | [0.0023, 0.0076] | 0.00613 | [-0.0009, 0.0131] | [-0.0023, 0.0121] |
| star_gap_rel | N1Y2 | 0.00313 | [0.0003, 0.0060] | [0.0005, 0.0056] | -0.00018 | [-0.0073, 0.0066] | [-0.0067, 0.0052] |
| min_overlap_x_usg | Y1N2 | 0.00492 | [0.0023, 0.0075] | [0.0021, 0.0077] | 0.00618 | [-0.0011, 0.0135] | [-0.0029, 0.0119] |
| min_overlap_x_usg | N1Y2 | 0.00305 | [0.0003, 0.0058] | [0.0004, 0.0055] | -0.00175 | [-0.0096, 0.0055] | [-0.0092, 0.0041] |

## F3 real-ask ROI (fair-correlation markup ask, exact ceil 0.07 taker fee, 15+ ET dates)

`FAIRCORR_MARKUP` is claimable only if n_dates>=15; positive ROI with clustered CI>0 and BH q<=0.05.

| model | cell | n | dates | hit | mean_ask | mean_fee | ROI_net | CI_gid ROI | CI_date ROI | p_le0_cons | q_BH | claimable |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| B1_GAUSS | Y1N2 | 214 | 17 | 0.238 | 0.2634 | 0.0193 | -0.1567 | [-0.3683, 0.0618] | [-0.3318, 0.1063] | 0.922 | 1.000 | True |
| B1_GAUSS | N1Y2 | 214 | 17 | 0.290 | 0.2486 | 0.0194 | 0.0811 | [-0.1364, 0.2987] | [-0.0932, 0.2907] | 0.247 | 1.000 | True |
| KAPPA_FFT_FIT | Y1N2 | 214 | 17 | 0.238 | 0.2596 | 0.0191 | -0.1449 | [-0.3513, 0.0720] | [-0.3316, 0.1192] | 0.905 | 1.000 | True |
| KAPPA_FFT_FIT | N1Y2 | 214 | 17 | 0.290 | 0.2448 | 0.0192 | 0.0975 | [-0.1150, 0.3182] | [-0.0818, 0.3229] | 0.187 | 1.000 | True |
| KAPPA_FFT_M080 | Y1N2 | 214 | 17 | 0.238 | 0.3263 | 0.0200 | -0.3118 | [-0.4797, -0.1347] | [-0.4619, -0.0992] | 1.000 | 1.000 | True |
| KAPPA_FFT_M080 | N1Y2 | 214 | 17 | 0.290 | 0.3116 | 0.0200 | -0.1261 | [-0.2954, 0.0545] | [-0.2700, 0.0451] | 0.922 | 1.000 | True |
| KAPPA_FFT_M080_SHARE | Y1N2 | 214 | 17 | 0.238 | 0.2791 | 0.0198 | -0.2027 | [-0.3954, 0.0066] | [-0.3671, 0.0402] | 0.973 | 1.000 | True |
| KAPPA_FFT_M080_SHARE | N1Y2 | 214 | 17 | 0.290 | 0.2643 | 0.0197 | 0.0200 | [-0.1893, 0.2403] | [-0.1450, 0.2300] | 0.424 | 1.000 | True |
| KAPPA_M080_CRE | Y1N2 | 214 | 17 | 0.238 | 0.3414 | 0.0199 | -0.3403 | [-0.5016, -0.1600] | [-0.4786, -0.1265] | 1.000 | 1.000 | True |
| KAPPA_M080_CRE | N1Y2 | 214 | 17 | 0.290 | 0.2998 | 0.0197 | -0.0933 | [-0.2859, 0.0933] | [-0.2449, 0.1029] | 0.845 | 1.000 | True |

Break-even fair-correlation markup vs model markup (winner):

| cell | m_be_with_fee | m_model_mean | m_realized_gross | mean_profit_at_m_model |
|---|---:|---:|---:|---:|
| Y1N2 | 0.8356 | 0.9849 | 0.9049 | -0.04025 |
| N1Y2 | 1.0859 | 0.9838 | 1.1656 | 0.02583 |

Diagnostic non-claimable ROI arms (winner):

| arm | cell | n | dates | ROI_net | CI_gid | mean_ask |
|---|---|---:|---:|---:|---|---:|
| MODEL_FAIR | Y1N2 | 214 | 17 | -0.1256 | [-0.3392, 0.1011] | 0.2535 |
| INDEP_LEGASK_DIAG | Y1N2 | 214 | 17 | -0.1567 | [-0.3719, 0.0642] | 0.2634 |
| MODEL_FAIR | N1Y2 | 214 | 17 | 0.1245 | [-0.1120, 0.3394] | 0.2387 |
| INDEP_LEGASK_DIAG | N1Y2 | 214 | 17 | 0.0811 | [-0.1310, 0.3020] | 0.2486 |

## Maker fill-conditional diagnostic (shadow_sim.parquet; 9 ET dates <15, no claim)

- shadow_cache_rows=9989, filtered_nba_pts_rows=1480, dates=9, games=63, maker_claim_allowed=False.

| cell | side | fill_style | n | fill_rate | y_all | y_fill | adverse_vs_all | roi_fill_ceil | CI_gid adverse | CI_date adverse |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|
| KXNBAPTS | YES | bid | 740 | 0.242 | 0.5257 | 0.5642 | 0.0386 | -0.0632 | [-0.0370, 0.1101] | [-0.0704, 0.1090] |
| KXNBAPTS | YES | bid1c | 740 | 0.380 | 0.5257 | 0.5623 | 0.0366 | -0.0409 | [-0.0116, 0.0825] | [-0.0295, 0.0830] |
| KXNBAPTS | NO | bid | 740 | 0.082 | 0.4743 | 0.4918 | 0.0175 | -0.0257 | [-0.0946, 0.1360] | [-0.0841, 0.1424] |
| KXNBAPTS | NO | bid1c | 740 | 0.219 | 0.4743 | 0.5123 | 0.0380 | -0.0090 | [-0.0373, 0.1175] | [-0.0381, 0.0993] |
| KXNBAPTS | ALL | bid | 1480 | 0.162 | 0.5000 | 0.5458 | 0.0458 | -0.0548 | [-0.0236, 0.1084] | [-0.0514, 0.1080] |
| KXNBAPTS | ALL | bid1c | 1480 | 0.299 | 0.5000 | 0.5440 | 0.0440 | -0.0301 | [-0.0011, 0.0894] | [-0.0142, 0.0786] |

## Gate, multiplicity, frozen evaluation, verdict

- Formal tests=166 (by_family={'CREATIVE_UNI': 96, 'PROB': 60, 'ROI': 10}); pass BH q<=0.05=0; pass Holm=0.
- Available-baseline gates: prob_pass_hist=False, prob_pass_f3=False, roi_pass_f3=False, pre_gate_pass=False.
- Strict dual-baseline: available=False (historical Kalshi mid + F3 B1 absent), pass=False.
- Winner=KAPPA_FFT_FIT; scores={"B1_GAUSS": 0.0, "KAPPA_FFT_FIT": -1.131764458873857e-05, "KAPPA_FFT_M080": 0.004082632049627968, "KAPPA_FFT_M080_SHARE": 0.00020434554908561737, "KAPPA_M080_CRE": 0.013302260979429967}.
- frozen_evaluator: variant=FBQ688_PRIMARY_F3_FAIRCORR_OPPOSITE_PAIR, preds_rows=428, metrics={"brier": 0.1966864734862759, "brier_market": 0.1966903898164643, "brier_model": 0.1966864734862759, "brier_skill_vs_market": 1.9911141525774667e-05, "hit_rate": 0.26401869158878505, "log_loss": 0.5837395049977455, "n": 428, "p_value_roi_post_fee_le0": 0.6656671664167916, "roi_post_fee": -0.02697007261712792}.
- blind_recompute (reproduction-only check; NOT a study EDGE verdict): result=PROMOTE_OK, promotion_edge=PASS, reproduction_ok=True, brier_skill_vs_market=0.00001991, n_recomputed=428. The study verdict remains **NO EDGE** (ROI gate False, strict dual baseline unavailable).
- **Verdict NO EDGE**: strict dual-baseline unavailable (historical Kalshi mid absent for F1/F2; F3 historical B1 consensus close absent); available-baseline gates prob_hist=False prob_f3=False roi_f3=False pre_gate_pass=False.

## Limitations / interpretation

- The verified FBQ-631 kappa=-0.80 is a star-vs-rest-of-team aggregate parameter; applied directly to Star1-vs-Co-Star it may overstate single-teammate substitution. Fitted kappa per fold and the co-star-share-scaled variant are reported to expose this mapping uncertainty.
- Historical Kalshi mid and F3 historical real-vig consensus close do not exist locally, so the mandatory dual-baseline gate cannot be certified; no EDGE/DEPLOYABLE_FIX claim is made.
- True 2-leg NBA PTS same-team RFQ quotes are absent locally; F3 ROI is therefore a constructed fair-correlation-markup combo ask on real single-leg Kalshi asks, explicitly not an nth-root smear and not a synthetic zero-vig translated_main_fair price.
- Maker fill simulation uses only 9 shadow ET dates (<15), so it is diagnostic only.

## Artifacts

- Script: `research/freebuff_runs/fbq688_nba_f3_kappa_substitution_teammate_scoring_cannibalization.py`
- Metrics: `research/freebuff_runs/fbq688_nba_f3_kappa_substitution_teammate_scoring_cannibalization.json`
- Report: `research/freebuff_runs/fbq688_nba_f3_kappa_substitution_teammate_scoring_cannibalization.md`
