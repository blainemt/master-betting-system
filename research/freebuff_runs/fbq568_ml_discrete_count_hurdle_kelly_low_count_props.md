# FBQ-568 — Joint Discrete-Count (NB2/ZIP/Hurdle-Poisson) + Differentiable Fee-Adjusted Kelly Head on Low-Count Props

Generated: 2026-12-25 17:50:58 UTC | Seed: 5682026 | Bootstrap B=2000

## Verdict
- **DEPLOYABLE FIX**
- EDGE gate: `False`
- DEPLOYABLE FIX gate: `True`
- Historical strict B1-beating cells (both metrics/folds/clusters): `15`
  - `NBA_PROP_tpm|HURDLE_BCE_FULL` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|HURDLE_BCE_MKT` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|HURDLE_KELLY_FULL` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|HURDLE_KELLY_MKT` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|NB2_BCE_MKT` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|NB2_KELLY_FULL` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|NB2_KELLY_MKT` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|ZIP_BCE_FULL` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|ZIP_BCE_MKT` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|ZIP_KELLY_FULL` (gid, date clusters; F1 & F2)
  - `NBA_PROP_tpm|ZIP_KELLY_MKT` (gid, date clusters; F1 & F2)
  - `POOLED_LOWCOUNT|HURDLE_BCE_MKT` (gid, date clusters; F1 & F2)
  - `POOLED_LOWCOUNT|NB2_BCE_FULL` (gid, date clusters; F1 & F2)
  - `POOLED_LOWCOUNT|NB2_BCE_MKT` (gid, date clusters; F1 & F2)
  - `POOLED_LOWCOUNT|NB2_KELLY_FULL` (gid, date clusters; F1 & F2)
- Historical loose cells: `67` — not gate-qualified
- F3 positive net-fee taker pass arms: `[]`
- Maker AS reduction pass arms (diagnostic, shadow 10 dates): `[]`

## Data & Guardrails
- F3 coverage gate: pass=`True` (quote_time_log rows=2,963,834, unique tickers=65,481, game ET dates=24, snapshot ET dates=21; results.jsonl rows=30,799, settled=30,434, ET dates=22); Nov 28-29 excluded rows=0.
- `translated_main_fair` rows used in any claim: 0. Historical baseline B1_market_close is devigged real-vig closing book probability (NBA nv_over, NHL/NFL market_p). F3 uses real Kalshi asks (ask 0.05-0.95, spread<=0.05, exact ceil taker fee, DNP excluded).
- Historical low-count event panel rows=37182; groups={'NBA_PROP_tpm': 17250, 'NFL_PROP_receptions': 9788, 'NHL_PROP_points': 5324, 'NHL_PROP_shots_on_goal': 4820}; seasons={'2023-24': 12917, '2024-25': 12615, '2025-26': 11650}; features MKT=18, FULL=291.
- F3 scored low-count panel: rows=18957, unique tickers=9851, games=207, ET dates=18 (2026-12-03..2026-12-23), groups={'NBA_PROP_tpm': 10558, 'NHL_PROP_points': 8399}, group_dates={'NBA_PROP_tpm': 17, 'NHL_PROP_points': 14}, outcome sources={'results_jsonl': 11093, 'nhl_box': 4178, 'nba_box': 3686}.
- Coverage note: local data has no NFL ATTD market and Dec-2026 quote_time_log has no NFL props or NHL SOG; historical F1/F2 tests NBA 3PM, NHL Points, NHL SOG, NFL Receptions; F3 real-ask tests NBA 3PM + NHL Points.

## Objective / Models
- Discrete count heads: NB2 (feature-dependent dispersion alpha = softplus(a0 + X_disp w)), ZIP (zero-inflated Poisson), Hurdle-Poisson (zero hurdle + truncated Poisson). Each is fit on actual integer counts (event-level count NLL).
- Two-stage joint architecture: stage 1 fits the count head on event-level integer count NLL; stage 2 fits a residual MLP (hidden 24, delta=3*tanh(...)) on paired YES/NO sides with count-head input z_count = logit(p_count(win)), z_count - logit(B1_market_close), and z_count appended to features. Final p_side = sigmoid(side_sign*(logit(B1_market_close) + delta_mlp)). Binary loss is either BCE or smooth differentiable fee-adjusted Kelly log-wealth (c = ask + exact ceil fee, f = 0.25*sigmoid(30*(p_side-c)-3.5), loss = -[y log(1+f r)+(1-y) log(1-f)]); early stopping on last 15% chronological dates.
- Variants: {NB2,ZIP,HURDLE} x {KELLY,BCE} x {MKT,FULL}. B1_market_close/A is always the residual anchor and comparator.
- Creative t2735u count-variance features: c_nba_tpm_diet_conc; c_nba_tpm_foul_risk; c_nba_tpm_mincv; c_nba_tpm_minvol; c_nba_tpm_minx3pa; c_nba_tpm_rest_shot; c_nba_tpm_shot_diet_vol; c_nba_tpm_usage_vol; c_nba_tpm_var_proxy; c_nfl_rec_role_mix; c_nfl_rec_route_vol; c_nfl_rec_rz; c_nfl_rec_short_rest; c_nfl_rec_snapstab; c_nfl_rec_tgtcv; c_nfl_rec_tgtvol; c_nfl_rec_vac_tgt; c_nfl_rec_wopr_x_snap; c_nhl_goal_reg; c_nhl_phys_sog_block; c_nhl_pp1_sog60; c_nhl_pp1_toivar; c_nhl_pp1_toivar_phys; c_nhl_pp_pts_share; c_nhl_pts_finish_reg; c_nhl_sog_finish_reg; c_nhl_sog_rate_var; c_nhl_sog_toivar.

## F1/F2 Walk-Forward OOS (vs B1_market_close)
F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; zero gid overlap asserted.

| fold | group | n | B1_brier | NB2_KELLY_F | ZIP_KELLY_F | HURL_KELLY_F | NB2_BCE_F | best_model | best_dB | best_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | POOLED_LOWCOUNT | 25230 | 0.2379 | -0.0002 | -0.0002 | -0.0002 | -0.0002 | ZIP_BCE_MKT | -0.0002 | -0.0005 |
| F1 | NBA_PROP_tpm | 11844 | 0.2384 | -0.0002 | -0.0003 | -0.0003 | -0.0001 | ZIP_BCE_MKT | -0.0004 | -0.0008 |
| F1 | NFL_PROP_receptions | 7316 | 0.2319 | -0.0002 | -2.200e-05 | -2.000e-05 | -0.0003 | NB2_BCE_FULL | -0.0003 | -0.0006 |
| F1 | NHL_PROP_points | 3020 | 0.2421 | 1.400e-05 | 0.0001 | 9.600e-05 | -0.0002 | NB2_BCE_FULL | -0.0002 | -0.0004 |
| F1 | NHL_PROP_shots_on_goal | 3050 | 0.2463 | -0.0003 | -0.0004 | -0.0003 | -0.0002 | HURDLE_BCE_FULL | -0.0007 | -0.0014 |
| F2 | POOLED_LOWCOUNT | 23300 | 0.2406 | -0.0005 | -0.0007 | -0.0008 | -0.0009 | HURDLE_BCE_FULL | -0.0010 | -0.0020 |
| F2 | NBA_PROP_tpm | 11162 | 0.2399 | -0.0005 | -0.0005 | -0.0007 | -0.0007 | HURDLE_BCE_FULL | -0.0007 | -0.0015 |
| F2 | NFL_PROP_receptions | 5952 | 0.2414 | -0.0004 | -0.0009 | -0.0007 | -0.0014 | NB2_BCE_FULL | -0.0014 | -0.0028 |
| F2 | NHL_PROP_points | 3132 | 0.2393 | -0.0011 | -0.0014 | -0.0016 | -0.0015 | ZIP_BCE_FULL | -0.0018 | -0.0038 |
| F2 | NHL_PROP_shots_on_goal | 3054 | 0.2426 | -0.0003 | -0.0006 | -0.0004 | -0.0005 | ZIP_KELLY_FULL | -0.0006 | -0.0012 |

### Count-head and residual-MLP diagnostics (test event count NLL, residual fit, dispersion)
| fold | model | count_nll_test | resid_best_epoch | resid_train_loss | alpha_mean | pi_mean |
| --- | --- | --- | --- | --- | --- | --- |
| F1 | NB2_KELLY_MKT | 1.6821 | 2 | 0.0041 | 0.1023 | NA |
| F1 | NB2_KELLY_FULL | 1.6933 | 1 | 0.0043 | 0.2556 | NA |
| F1 | NB2_BCE_MKT | 1.6821 | 2 | 0.6520 | 0.1023 | NA |
| F1 | NB2_BCE_FULL | 1.6933 | 2 | 0.6510 | 0.2556 | NA |
| F1 | ZIP_KELLY_MKT | 1.6868 | 2 | 0.0042 | NA | 0.0286 |
| F1 | ZIP_KELLY_FULL | 1.7103 | 1 | 0.0041 | NA | 0.0773 |
| F1 | ZIP_BCE_MKT | 1.6868 | 3 | 0.6518 | NA | 0.0286 |
| F1 | ZIP_BCE_FULL | 1.7103 | 1 | 0.6519 | NA | 0.0773 |
| F1 | HURDLE_KELLY_MKT | 1.7896 | 2 | 0.0043 | NA | 0.2443 |
| F1 | HURDLE_KELLY_FULL | 1.7994 | 2 | 0.0037 | NA | 0.2455 |
| F1 | HURDLE_BCE_MKT | 1.7896 | 1 | 0.6523 | NA | 0.2443 |
| F1 | HURDLE_BCE_FULL | 1.7994 | 2 | 0.6512 | NA | 0.2455 |
| F2 | NB2_KELLY_MKT | 1.6243 | 2 | 0.0039 | 0.1114 | NA |
| F2 | NB2_KELLY_FULL | 1.6234 | 1 | 0.0037 | 0.2580 | NA |
| F2 | NB2_BCE_MKT | 1.6243 | 2 | 0.6589 | 0.1114 | NA |
| F2 | NB2_BCE_FULL | 1.6234 | 2 | 0.6571 | 0.2580 | NA |
| F2 | ZIP_KELLY_MKT | 1.6284 | 3 | 0.0037 | NA | 0.0242 |
| F2 | ZIP_KELLY_FULL | 1.6335 | 2 | 0.0033 | NA | 0.0752 |
| F2 | ZIP_BCE_MKT | 1.6284 | 3 | 0.6589 | NA | 0.0242 |
| F2 | ZIP_BCE_FULL | 1.6335 | 2 | 0.6575 | NA | 0.0752 |
| F2 | HURDLE_KELLY_MKT | 1.7254 | 4 | 0.0036 | NA | 0.2355 |
| F2 | HURDLE_KELLY_FULL | 1.7247 | 2 | 0.0027 | NA | 0.2363 |
| F2 | HURDLE_BCE_MKT | 1.7254 | 3 | 0.6590 | NA | 0.2355 |
| F2 | HURDLE_BCE_FULL | 1.7247 | 3 | 0.6572 | NA | 0.2363 |

## NFL Multi-Season Chronological Count WF (2020 -> 2021-2025 receptions)
| fold | model | n_test | count_nll | dNLL_vs_Pois | dBrier_P>=3 | alpha | pi |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NFL_EXP_2021 | NB2 | 5332 | 1.7502 | -0.0478 | -0.0688 | 0.3033 | NA |
| NFL_EXP_2021 | ZIP | 5332 | 1.8023 | 0.0043 | -0.0662 | NA | 0.1055 |
| NFL_EXP_2021 | HURDLE | 5332 | 1.8985 | 0.1006 | -0.0616 | NA | 0.2471 |
| NFL_EXP_2021 | POISSON | 5332 | 1.7980 | 0.0000 | -0.0663 | NA | NA |
| NFL_EXP_2022 | NB2 | 5285 | 1.7222 | -0.0398 | -0.0701 | 0.3096 | NA |
| NFL_EXP_2022 | ZIP | 5285 | 1.7634 | 0.0015 | -0.0688 | NA | 0.0991 |
| NFL_EXP_2022 | HURDLE | 5285 | 1.8647 | 0.1028 | -0.0624 | NA | 0.2535 |
| NFL_EXP_2022 | POISSON | 5285 | 1.7619 | 0.0000 | -0.0692 | NA | NA |
| NFL_EXP_2023 | NB2 | 5234 | 1.7250 | -0.0193 | -0.0770 | 0.3041 | NA |
| NFL_EXP_2023 | ZIP | 5234 | 1.7551 | 0.0108 | -0.0766 | NA | 0.0997 |
| NFL_EXP_2023 | HURDLE | 5234 | 1.8567 | 0.1124 | -0.0670 | NA | 0.2601 |
| NFL_EXP_2023 | POISSON | 5234 | 1.7443 | 0.0000 | -0.0776 | NA | NA |
| NFL_EXP_2024 | NB2 | 5271 | 1.6960 | -0.0320 | -0.0758 | 0.2963 | NA |
| NFL_EXP_2024 | ZIP | 5271 | 1.7357 | 0.0077 | -0.0747 | NA | 0.0959 |
| NFL_EXP_2024 | HURDLE | 5271 | 1.8592 | 0.1312 | -0.0663 | NA | 0.2557 |
| NFL_EXP_2024 | POISSON | 5271 | 1.7280 | 0.0000 | -0.0756 | NA | NA |
| NFL_EXP_2025 | NB2 | 5444 | 1.6303 | -0.0208 | -0.0774 | 0.3020 | NA |
| NFL_EXP_2025 | ZIP | 5444 | 1.6589 | 0.0078 | -0.0769 | NA | 0.0951 |
| NFL_EXP_2025 | HURDLE | 5444 | 1.7986 | 0.1475 | -0.0682 | NA | 0.2598 |
| NFL_EXP_2025 | POISSON | 5444 | 1.6511 | 0.0000 | -0.0770 | NA | NA |

## F3 Dec-2026 Real Kalshi Ask Calibration & Taker ROI

| cell | model | n | dates | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL_LOWCOUNT | NB2_KELLY_MKT | 18957 | 18 | 0.1575 | 0.1588 | 0.0012 | 0.4809 | 0.4846 | 0.0037 |
| ALL_LOWCOUNT | NB2_KELLY_FULL | 18957 | 18 | 0.1575 | 0.1629 | 0.0054 | 0.4809 | 0.4982 | 0.0173 |
| ALL_LOWCOUNT | NB2_BCE_MKT | 18957 | 18 | 0.1575 | 0.1596 | 0.0021 | 0.4809 | 0.4861 | 0.0052 |
| ALL_LOWCOUNT | NB2_BCE_FULL | 18957 | 18 | 0.1575 | 0.1579 | 0.0003 | 0.4809 | 0.4816 | 0.0007 |
| ALL_LOWCOUNT | ZIP_KELLY_MKT | 18957 | 18 | 0.1575 | 0.1592 | 0.0017 | 0.4809 | 0.4875 | 0.0066 |
| ALL_LOWCOUNT | ZIP_KELLY_FULL | 18957 | 18 | 0.1575 | 0.1612 | 0.0037 | 0.4809 | 0.4955 | 0.0146 |
| ALL_LOWCOUNT | ZIP_BCE_MKT | 18957 | 18 | 0.1575 | 0.1594 | 0.0019 | 0.4809 | 0.4863 | 0.0054 |
| ALL_LOWCOUNT | ZIP_BCE_FULL | 18957 | 18 | 0.1575 | 0.1581 | 0.0005 | 0.4809 | 0.4821 | 0.0012 |
| ALL_LOWCOUNT | HURDLE_KELLY_MKT | 18957 | 18 | 0.1575 | 0.1579 | 0.0003 | 0.4809 | 0.4815 | 0.0006 |
| ALL_LOWCOUNT | HURDLE_KELLY_FULL | 18957 | 18 | 0.1575 | 0.1598 | 0.0022 | 0.4809 | 0.4873 | 0.0064 |
| ALL_LOWCOUNT | HURDLE_BCE_MKT | 18957 | 18 | 0.1575 | 0.1581 | 0.0006 | 0.4809 | 0.4822 | 0.0013 |
| ALL_LOWCOUNT | HURDLE_BCE_FULL | 18957 | 18 | 0.1575 | 0.1585 | 0.0009 | 0.4809 | 0.4831 | 0.0022 |
| NBA_PROP_tpm | NB2_KELLY_MKT | 10558 | 17 | 0.1564 | 0.1579 | 0.0015 | 0.4794 | 0.4840 | 0.0046 |
| NBA_PROP_tpm | NB2_KELLY_FULL | 10558 | 17 | 0.1564 | 0.1625 | 0.0061 | 0.4794 | 0.4997 | 0.0203 |
| NBA_PROP_tpm | NB2_BCE_MKT | 10558 | 17 | 0.1564 | 0.1589 | 0.0025 | 0.4794 | 0.4859 | 0.0065 |
| NBA_PROP_tpm | NB2_BCE_FULL | 10558 | 17 | 0.1564 | 0.1569 | 0.0005 | 0.4794 | 0.4806 | 0.0012 |
| NBA_PROP_tpm | ZIP_KELLY_MKT | 10558 | 17 | 0.1564 | 0.1584 | 0.0020 | 0.4794 | 0.4874 | 0.0081 |
| NBA_PROP_tpm | ZIP_KELLY_FULL | 10558 | 17 | 0.1564 | 0.1602 | 0.0038 | 0.4794 | 0.4948 | 0.0154 |
| NBA_PROP_tpm | ZIP_BCE_MKT | 10558 | 17 | 0.1564 | 0.1587 | 0.0023 | 0.4794 | 0.4863 | 0.0069 |
| NBA_PROP_tpm | ZIP_BCE_FULL | 10558 | 17 | 0.1564 | 0.1571 | 0.0007 | 0.4794 | 0.4812 | 0.0018 |
| NBA_PROP_tpm | HURDLE_KELLY_MKT | 10558 | 17 | 0.1564 | 0.1568 | 0.0004 | 0.4794 | 0.4803 | 0.0009 |
| NBA_PROP_tpm | HURDLE_KELLY_FULL | 10558 | 17 | 0.1564 | 0.1592 | 0.0028 | 0.4794 | 0.4876 | 0.0082 |
| NBA_PROP_tpm | HURDLE_BCE_MKT | 10558 | 17 | 0.1564 | 0.1572 | 0.0008 | 0.4794 | 0.4813 | 0.0019 |
| NBA_PROP_tpm | HURDLE_BCE_FULL | 10558 | 17 | 0.1564 | 0.1577 | 0.0013 | 0.4794 | 0.4827 | 0.0033 |
| NHL_PROP_points | NB2_KELLY_MKT | 8399 | 14 | 0.1590 | 0.1599 | 0.0010 | 0.4828 | 0.4853 | 0.0025 |
| NHL_PROP_points | NB2_KELLY_FULL | 8399 | 14 | 0.1590 | 0.1635 | 0.0045 | 0.4828 | 0.4962 | 0.0134 |
| NHL_PROP_points | NB2_BCE_MKT | 8399 | 14 | 0.1590 | 0.1606 | 0.0016 | 0.4828 | 0.4863 | 0.0035 |
| NHL_PROP_points | NB2_BCE_FULL | 8399 | 14 | 0.1590 | 0.1591 | 0.0002 | 0.4828 | 0.4829 | 0.0002 |
| NHL_PROP_points | ZIP_KELLY_MKT | 8399 | 14 | 0.1590 | 0.1603 | 0.0013 | 0.4828 | 0.4876 | 0.0048 |
| NHL_PROP_points | ZIP_KELLY_FULL | 8399 | 14 | 0.1590 | 0.1625 | 0.0035 | 0.4828 | 0.4964 | 0.0136 |
| NHL_PROP_points | ZIP_BCE_MKT | 8399 | 14 | 0.1590 | 0.1604 | 0.0015 | 0.4828 | 0.4863 | 0.0035 |
| NHL_PROP_points | ZIP_BCE_FULL | 8399 | 14 | 0.1590 | 0.1593 | 0.0003 | 0.4828 | 0.4832 | 0.0004 |
| NHL_PROP_points | HURDLE_KELLY_MKT | 8399 | 14 | 0.1590 | 0.1592 | 0.0002 | 0.4828 | 0.4830 | 0.0002 |
| NHL_PROP_points | HURDLE_KELLY_FULL | 8399 | 14 | 0.1590 | 0.1605 | 0.0015 | 0.4828 | 0.4869 | 0.0041 |
| NHL_PROP_points | HURDLE_BCE_MKT | 8399 | 14 | 0.1590 | 0.1593 | 0.0004 | 0.4828 | 0.4833 | 0.0005 |
| NHL_PROP_points | HURDLE_BCE_FULL | 8399 | 14 | 0.1590 | 0.1594 | 0.0005 | 0.4828 | 0.4836 | 0.0008 |

| arm | n | games | dates | hit | mean_ask | roi_post_fee | CI_gid | CI_date | p_gid |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NB2_BCE_FULL\|EDGE0 | 17 | 15 | 10 | 0.8235 | 0.7900 | 0.0271 | [-0.1924, 0.2299] | [-0.1729, 0.2487] | 0.7116 |
| NB2_BCE_FULL\|NBA_TPM_EDGE0 | 17 | 15 | 10 | 0.8235 | 0.7900 | 0.0271 | [-0.1965, 0.2365] | [-0.1702, 0.2336] | 0.7656 |
| ZIP_BCE_FULL\|NBA_TPM_EDGE0 | 162 | 78 | 17 | 0.6914 | 0.6812 | -0.0068 | [-0.1106, 0.0876] | [-0.0961, 0.0859] | 0.9125 |
| HURDLE_BCE_MKT\|NHL_PTS_EDGE0 | 704 | 98 | 14 | 0.6250 | 0.6132 | -0.0105 | [-0.0818, 0.0597] | [-0.0760, 0.0357] | 0.7816 |
| ZIP_KELLY_MKT\|NHL_PTS_EDGE0 | 3541 | 99 | 14 | 0.7653 | 0.7676 | -0.0224 | [-0.0535, 0.0079] | [-0.0444, -0.0041] | 0.1539 |
| ZIP_KELLY_MKT\|EDGE2 | 3864 | 207 | 18 | 0.7963 | 0.8005 | -0.0235 | [-0.0436, -0.0034] | [-0.0359, -0.0101] | 0.0230 |
| NB2_KELLY_MKT\|EDGE2 | 1421 | 203 | 18 | 0.7664 | 0.7718 | -0.0270 | [-0.0573, 0.0042] | [-0.0550, -0.0021] | 0.0910 |
| NB2_KELLY_MKT\|NHL_PTS_EDGE0 | 3525 | 99 | 14 | 0.7316 | 0.7364 | -0.0273 | [-0.0628, 0.0062] | [-0.0535, -0.0036] | 0.1049 |
| ZIP_KELLY_FULL\|EDGE4 | 2805 | 207 | 18 | 0.7636 | 0.7694 | -0.0275 | [-0.0531, -0.0013] | [-0.0480, -0.0077] | 0.0420 |
| ZIP_KELLY_MKT\|EDGE0 | 6799 | 207 | 18 | 0.7669 | 0.7737 | -0.0280 | [-0.0463, -0.0089] | [-0.0383, -0.0174] | 0.0040 |
| ZIP_KELLY_FULL\|NHL_PTS_EDGE0 | 4082 | 99 | 14 | 0.7151 | 0.7206 | -0.0289 | [-0.0622, 0.0029] | [-0.0555, -0.0069] | 0.0860 |
| HURDLE_KELLY_FULL\|NHL_PTS_EDGE0 | 3768 | 99 | 14 | 0.7168 | 0.7223 | -0.0290 | [-0.0645, 0.0038] | [-0.0548, -0.0044] | 0.0890 |
| ZIP_KELLY_FULL\|EDGE2 | 5544 | 207 | 18 | 0.7404 | 0.7473 | -0.0292 | [-0.0510, -0.0067] | [-0.0435, -0.0155] | 0.0080 |
| NB2_KELLY_FULL\|NHL_PTS_EDGE0 | 3990 | 99 | 14 | 0.7118 | 0.7175 | -0.0294 | [-0.0646, 0.0043] | [-0.0566, -0.0057] | 0.0860 |
| NB2_KELLY_MKT\|EDGE0 | 6772 | 207 | 18 | 0.7375 | 0.7447 | -0.0303 | [-0.0518, -0.0092] | [-0.0428, -0.0176] | 0.0050 |
| ZIP_BCE_MKT\|NHL_PTS_EDGE0 | 3806 | 99 | 14 | 0.7039 | 0.7100 | -0.0306 | [-0.0678, 0.0015] | [-0.0554, -0.0085] | 0.0700 |
| HURDLE_BCE_FULL\|NHL_PTS_EDGE0 | 1638 | 99 | 14 | 0.6789 | 0.6838 | -0.0306 | [-0.0844, 0.0156] | [-0.0674, 0.0043] | 0.1999 |
| NB2_BCE_MKT\|NHL_PTS_EDGE0 | 3371 | 99 | 14 | 0.6740 | 0.6788 | -0.0312 | [-0.0690, 0.0065] | [-0.0590, -0.0094] | 0.1349 |
| ZIP_KELLY_FULL\|EDGE0 | 7624 | 207 | 18 | 0.7202 | 0.7288 | -0.0327 | [-0.0536, -0.0120] | [-0.0447, -0.0209] | 0.0030 |
| ZIP_BCE_FULL\|EDGE0 | 210 | 103 | 18 | 0.6714 | 0.6792 | -0.0333 | [-0.1293, 0.0572] | [-0.1198, 0.0469] | 0.4848 |
| NB2_KELLY_MKT\|NBA_TPM_EDGE0 | 3247 | 108 | 17 | 0.7438 | 0.7538 | -0.0335 | [-0.0569, -0.0089] | [-0.0538, -0.0133] | 0.0060 |
| ZIP_KELLY_MKT\|NBA_TPM_EDGE0 | 3258 | 108 | 17 | 0.7686 | 0.7803 | -0.0339 | [-0.0563, -0.0125] | [-0.0525, -0.0167] | 0.0020 |
| HURDLE_KELLY_FULL\|EDGE2 | 3426 | 207 | 18 | 0.7099 | 0.7198 | -0.0364 | [-0.0617, -0.0119] | [-0.0531, -0.0200] | 0.0060 |
| ZIP_KELLY_FULL\|NBA_TPM_EDGE0 | 3542 | 108 | 17 | 0.7261 | 0.7384 | -0.0370 | [-0.0593, -0.0145] | [-0.0569, -0.0186] | 0.0020 |
| HURDLE_KELLY_FULL\|EDGE0 | 7474 | 207 | 18 | 0.7063 | 0.7176 | -0.0373 | [-0.0585, -0.0166] | [-0.0492, -0.0250] | 0.0020 |
| ZIP_BCE_MKT\|EDGE2 | 3338 | 207 | 18 | 0.6845 | 0.6944 | -0.0385 | [-0.0664, -0.0096] | [-0.0544, -0.0215] | 0.0070 |
| ZIP_BCE_MKT\|EDGE0 | 7592 | 207 | 18 | 0.6974 | 0.7092 | -0.0385 | [-0.0604, -0.0185] | [-0.0498, -0.0265] | 0.0010 |
| HURDLE_BCE_FULL\|EDGE0 | 3995 | 207 | 18 | 0.6608 | 0.6725 | -0.0417 | [-0.0686, -0.0133] | [-0.0602, -0.0233] | 0.0090 |
| NB2_KELLY_FULL\|EDGE0 | 8300 | 207 | 18 | 0.6595 | 0.6726 | -0.0420 | [-0.0626, -0.0213] | [-0.0557, -0.0298] | 0.0010 |
| HURDLE_BCE_FULL\|EDGE2 | 23 | 21 | 12 | 0.5652 | 0.5709 | -0.0434 | [-0.4201, 0.2987] | [-0.4776, 0.2997] | 0.8206 |
| NB2_KELLY_FULL\|EDGE2 | 6362 | 207 | 18 | 0.6380 | 0.6507 | -0.0438 | [-0.0684, -0.0192] | [-0.0594, -0.0263] | 0.0010 |
| HURDLE_BCE_MKT\|EDGE0 | 1522 | 205 | 18 | 0.5972 | 0.6072 | -0.0455 | [-0.0916, -0.0004] | [-0.0797, -0.0145] | 0.0490 |
| ZIP_KELLY_MKT\|EDGE4 | 607 | 159 | 18 | 0.7809 | 0.8036 | -0.0457 | [-0.0843, -0.0077] | [-0.0715, -0.0227] | 0.0200 |
| HURDLE_KELLY_FULL\|NBA_TPM_EDGE0 | 3706 | 108 | 17 | 0.6956 | 0.7128 | -0.0457 | [-0.0682, -0.0251] | [-0.0650, -0.0256] | 0.0010 |
| NB2_BCE_MKT\|EDGE0 | 7324 | 207 | 18 | 0.6331 | 0.6468 | -0.0460 | [-0.0688, -0.0224] | [-0.0591, -0.0331] | 0.0010 |
| ZIP_BCE_MKT\|NBA_TPM_EDGE0 | 3786 | 108 | 17 | 0.6910 | 0.7084 | -0.0464 | [-0.0696, -0.0236] | [-0.0646, -0.0260] | 0.0020 |
| HURDLE_BCE_MKT\|MID_EDGE0 | 1162 | 204 | 18 | 0.5447 | 0.5524 | -0.0483 | [-0.1002, 0.0043] | [-0.0907, -0.0113] | 0.0660 |
| NB2_KELLY_FULL\|EDGE4 | 3679 | 207 | 18 | 0.6170 | 0.6307 | -0.0485 | [-0.0803, -0.0162] | [-0.0724, -0.0277] | 0.0070 |
| HURDLE_BCE_FULL\|NBA_TPM_EDGE0 | 2357 | 108 | 17 | 0.6483 | 0.6647 | -0.0495 | [-0.0820, -0.0186] | [-0.0771, -0.0240] | 0.0020 |
| F3_ALL_TAKER | 18957 | 207 | 18 | 0.4818 | 0.4910 | -0.0496 | [-0.0506, -0.0484] | [-0.0506, -0.0484] | 0.0010 |

## Maker Fill-Conditional Simulation (Guardrail 3, diagnostic)
- maker_fill_simulator.py on shadow_sim.parquet: rows=9989, ET dates=10 (['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']), matched F3 rows=1939, matched dates=10.
- Gate note: shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation is diagnostic only and never used for an EDGE claim. Strict min ask <= L pre-tip fill rule; L=bid+1c; exact ceil maker fee 0.0175.
- base_bid1c: {"n": 1939, "n_fill": 508, "fill_rate": 0.26199, "y_all": 0.49819, "y_fill": 0.45866, "y_unfilled": 0.51223, "adverse_vs_all": -0.03953, "adverse_vs_unfilled": -0.05357, "roi_fill_ceil": -0.051882, "ci_gid_adverse": [-0.08168791739554652, 7.816445662239629e-05], "ci_date_adverse": [-0.11226715032835947, 0.019232623812868926], "ci_gid_roi_fill": [-0.11500641251778908, 0.009536365038111845], "ci_date_roi_fill": [-0.13750854113474584, 0.011208681758625997]}
- Maker arms evaluated: 24; sample: [{"model": "NB2_KELLY_MKT", "threshold": "EDGE0", "n": 662, "dates": 10, "games": 87, "stats": {"n": 662, "n_fill": 152, "fill_rate": 0.22961, "y_all": 0.7145, "y_fill": 0.70395, "y_unfilled": 0.71765, "adverse_vs_all": -0.01055, "adverse_vs_unfilled": -0.0137, "roi_fill_ceil": -0.014097, "ci_gid_adverse": [-0.0755099327034439, 0.05690285672242996], "ci_date_adverse": [-0.07177058076152296, 0.031046831108399894], "ci_gid_roi_fill": [-0.09996880336526005, 0.07172475397664013], "ci_date_roi_fill": [-0.09091322238931765, 0.030354423010951148]}, "delta_as_gid": {"point": -0.028979, "ci": [-0.064015, 0.044677], "p_two": 0.62268866, "arm_as": -0.010554, "base_as": -0.039534}, "delta_as_slate_date": {"point": -0.028979, "ci": [-0.088911, 0.039901], "p_two": 0.52173913, "arm_as": -0.010554, "base_as": -0.039534}}, {"model": "NB2_KELLY_MKT", "threshold": "EDGE2", "n": 439, "dates": 10, "games": 84, "stats": {"n": 439, "n_fill": 106, "fill_rate": 0.24146, "y_all": 0.79043, "y_fill": 0.76415, "y_unfilled": 0.7988, "adverse_vs_all": -0.02628, "adverse_vs_unfilled": -0.03465, "roi_fill_ceil": 0.000494, "ci_gid_adverse": [-0.09193838636367423, 0.041505302378723276], "ci_date_adverse": [-0.08062571199753299, 0.0127855158033729], "ci_gid_roi_fill": [-0.09204769856317586, 0.09831272516610237], "ci_date_roi_fill": [-0.06742466429159687, 0.07221446547890717]}, "delta_as_gid": {"point": -0.013252, "ci": [-0.058204, 0.048858], "p_two": 0.82458771, "arm_as": -0.026282, "base_as": -0.039534}, "delta_as_slate_date": {"point": -0.013252, "ci": [-0.079588, 0.044374], "p_two": 0.64167916, "arm_as": -0.026282, "base_as": -0.039534}}]

## Frozen Evaluator / Blind Recompute
- frozen_evaluator: status=ran, rows=18957, rc=0, metrics={"n": 18957, "brier": 0.16293655326068757, "brier_model": 0.16293655326068757, "brier_market": 0.1575394972833254, "brier_skill_vs_market": -0.03425843087245539, "log_loss": 0.4981512927613636, "log_loss_market": 0.4808749327007482, "ece_10bin": 0.03503247996488488, "roi_pre_fee": 9.855345429858548e-05, "roi_post_fee": -0.03183095575553335, "hit_rate": 0.4817745423853985, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute: {"result": "PROMOTE_OK", "rc": 0}

## Multiplicity
- Formal tests=860, BH q<=0.05=455, Holm p<=0.05=0, B=2000, clustering=game (gid) and ET slate_date.

## Artifacts / Guardrails
- Script: `research/freebuff_runs/fbq568_ml_discrete_count_hurdle_kelly_low_count_props.py` (0 live wiring)
- Metrics: `research/freebuff_runs/fbq568_ml_discrete_count_hurdle_kelly_low_count_props.json`
- Report: `research/freebuff_runs/fbq568_ml_discrete_count_hurdle_kelly_low_count_props.md`
- Read-only derived parquet/json inputs; odds_hist.db opened ?mode=ro audit only; zero SQLite writes, zero translated_main_fair rows used, zero synthetic asks, ET slate_date joins, Nov 28-29 excluded, exact ceil fees, DNP excluded, maker simulation via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet; temp prediction dumps deleted.
