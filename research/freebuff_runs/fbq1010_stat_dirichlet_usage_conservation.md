# FBQ-1010 — Dirichlet usage redistribution after confirmed NBA absences

- Study: `FBQ-1010` | generated: 2026-12-31T06:25:11Z | seed: 10102026 | B=2000
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- Formal tests in global ledger: 136 | BH q<=0.05: 7 | Holm<=0.05: 0 | min BH q=0.0388 | min Holm q=0.1359

## Bottom Line (strongest counterargument first)
- **Counterargument:** the market already prices confirmed absences and rotation changes (books, Kalshi and bettors see injury reports, starting lineups and rotation news before props lock); any residual team-level usage redistribution is inside bid-ask spread, vig (~6.8% historical) and the 7% taker fee. A softer Dirichlet allocation avoids FBQ-979's hard-conservation damage but can still fail to add information beyond the market close.
- **Empirical result:** Historical pooled primary F1+F2 (real-vig consensus, n=48008): Brier 0.24545 vs market 0.24553 (ΔBrier -0.00007, ET-date CI [-0.00024, +0.00009], p=0.3818), ΔlogLoss -0.00014 (ET CI [-0.00049, +0.00019], p=0.3998). Fee-adjusted ROI -14.54% (ET-date CI [-0.24299, -0.05506], game CI [-0.23480, -0.05001]; n=599 bets / 149 dates).
- **F3 Dec-2026 real Kalshi (n=11907, 14 ET dates):** ΔBrier vs mid +0.00013 (CI [+0.00001, +0.00023]), ΔlogLoss +0.00035; vs latest pre-tip close ΔBrier +0.00013, ΔlogLoss +0.00035; fee-adjusted ROI -16.90% (ET CI [-0.53904, +0.42223], game CI [-0.63985, +0.42381]; n=43 bets / 12 dates).
- **Placebo (price-matched permutation within ET date, 200 draws):** hist realized -14.54% vs placebo mean -12.30% (p=0.8258706467661692); F3 realized -16.90% vs placebo mean +4.82% (p=0.9651741293532339).
- **Verdict basis:** h=72014 real-vig historical rows over 472 ET dates (fair==ask synthetic dropped=0; po+pu-1 mean vig=0.0686) and F3 real-Kalshi panel 13727 rows / 18 ET dates / 117 games; F3 coverage gate True ({'n_legs': 29269, 'tickers': 29269, 'dates': 21, 'dmin': '2026-12-03T00:00:00', 'dmax': '2026-12-26T00:00:00'}). Gate components: {"hist_roi_et_positive_ci_lo_gt_0": false, "hist_roi_game_positive_ci_lo_gt_0": false, "f3_roi_et_positive_ci_lo_gt_0": false, "f3_roi_game_positive_ci_lo_gt_0": false, "bh_q_le_05": false, "holm_q_le_05": false, "n_bets_ge_50": false, "n_bet_dates_ge_15": false, "consistent_fold_direction": false, "model_beats_market_brier_logloss": true, "f3_beats_kalshi_mid_brier_logloss": false, "f3_beats_b1_close_brier_logloss": false, "coverage_gate_f3": true, "beats_placebo": false}.
- **Why no edge:** the Dirichlet minutes/shots allocation with empirical-Bayes shrinkage does not reliably beat the real-vig market close or Kalshi mid on Brier/log-loss and its fee-adjusted betting rule has no positive clustered-CI ROI; the market's pre-tip probabilities already absorb the public absence-driven redistribution. Confidence: moderate-high for NO EDGE on the ROI hypothesis.

## Data & Fixed Split
- Parent reports read first: FBQ-979 (hard 240-minute conservation NO EDGE, Brier +0.02928), FBQ-980 (rotation trait persistence within Dec-2026; it claimed no multi-season box data locally), FBQ-976 (role-state GBDT NO EDGE). **Coverage correction:** FBQ-979 was right that multi-season box data exist; `data/lake/sport=nba/table=player_box/season=*/part.parquet` covers 2003-2027, and our 4-season panel uses 2023-24..2026-27 with ET slate dates via America/New_York conversion (`box` audit: rows=116906, games=4420, seasons={'2023-24': 35004, '2024-25': 35250, '2025-26': 34850, '2026-27': 11802}, holdout rows excluded=104). This contradicts FBQ-980's limited-data claim.
- **Historical panel:** `research/runpod_gpu/batch16_build/data/fs_nba_base.parquet` real-vig consensus_main (nv_over fair, po/pu asks; vig mean 0.0686); fair==ask synthetic rows dropped=0; base rows=72014 over seasons {'2023-24': 23866, '2024-25': 25092, '2025-26': 23756}, games=1286, dates=472; y mismatch vs actual>line=0. Spread filter |po-nv_over|<=0.05 and |pu-(1-nv_over)|<=0.05, asks in [0.05,0.97), DNP/zero-min excluded. 240-minute/number of roster players per team-game mean=16.9.
- **F3 Dec-2026 real Kalshi:** f3_legs real asks + quotes_compact close mid + results.jsonl; F3 gate True with {'n_legs': 29269, 'tickers': 29269, 'dates': 21, 'dmin': '2026-12-03T00:00:00', 'dmax': '2026-12-26T00:00:00'} (by sport [{'sport': 'NBA', 'n_legs': 14654, 'dates': 18}, {'sport': 'NCAAB', 'n_legs': 12228, 'dates': 19}, {'sport': 'NHL', 'n_legs': 2387, 'dates': 15}]); NBA base rows=13727, dates=18, games=117, close-mid coverage=1.0000, mean abs close-vs-entry mid=0.00000 (limitation: latest pre-tip quote log snapshot is near entry, so B1 close is near-collinear with entry mid). Real injury snapshot out share among active F3 rows=0.1217; listed coverage=0.4539. DNP/zero-min excluded=0 (f3_legs already pre-filters DNP: dnp_flag true rows=0 and box DNP join=0); rows dropped by ask/fair/box filters=757 of 14,484.
- **Absence information:** real injury snapshots cover only 2026-11-25..2026-12-27 (144 snapshots, Out=11,896, Day-To-Day=2,464, Suspension=70). Historical folds therefore use a strictly-prior proxy: player missed team's immediately previous game, with soft absence probability q estimated only on training seasons (F1 q=0.7605, F2 q=0.7640, F3 frozen q=0.7618); F3 additionally sets q=1 when latest pre-tip snapshot status is Out/Suspension. This is the main data limitation: historical absences are not real-time injury status.
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; zero game overlap=True; F3 frozen params from 2023-24..2025-26 with canonical Design-B test folds ['2026-12-07..2026-12-13', '2026-12-14..2026-12-19', '2026-12-21..2026-12-26']; Nov 28-29 never fitted; Dec 27-28 holdout never read; zero leakage from current game box features (strictly prior team-game state only).

## Model
- **H1 Dirichlet:** per team-game, strictly-prior decayed last-5 team-game minutes weights w_min5 and FGA weights w_fga5; minute shares ~ Dirichlet(alpha) with alpha_i proportional to base share, FGA shares similarly. Expected share for target i conditional on target playing = w_i / (w_i + sum_{j!=i} w_j*(1-q_j)). Team minute total 240; team FGA projected from decayed last-5 team FGA mean. pts/tpm use the FGA channel with shrunk prior per-FGA rate (k0=100 FGA); reb/ast use the minute channel with shrunk prior per-minute rate (k0=100 min). Predictive distribution NB2 with alpha_eff = alpha_cal + Dirichlet share-variance term 1/(kappa+1).
- **H2 shrinkage:** mu_adj = mu_base + lambda*(mu_dir_raw - mu_base); lambda, kappa, and market blend weight w tuned on each training fold only by logloss (grids in prereg). H1 unshrunk (lambda=1) and H3 bounded log-odds offset (clip +/-0.25) also tested.
- **Tuned params:** F1 primary={'ll': 0.6828102870868876, 'kappa': 5, 'lambda': 1.0, 'w': 0.1}, F2 primary={'ll': 0.6831567448201529, 'kappa': 5, 'lambda': 1.0, 'w': 0.05}, F3 frozen primary={'ll': 0.6834939730978002, 'kappa': 5, 'lambda': 1.0, 'w': 0.05}; alpha_cal F1={'pts': 0.7836472557886941, 'reb': 0.5447293711477267, 'ast': 0.36798448526799155, 'tpm': 0.39172247670428734}, F2={'pts': 0.7766533085805625, 'reb': 0.5147573214370809, 'ast': 0.362644703211309, 'tpm': 0.21297195066693256}, F3={'pts': 0.7772139015423902, 'reb': 0.6208760117905149, 'ast': 0.3516655163327657, 'tpm': 0.14741011273141946}.
- **Bet rule:** both-side spread<=0.05, asks in [0.05,0.97), DNP/void excluded, exact ceil taker fee = ceil(round(0.07*p*(1-p)*100,6)-1e-9)/100, bet the side with larger p_side - ask - fee if >0, profit = y - ask - fee. Taker only; no maker claim.

## FBQ-979 Diagnostic: Allocation Error vs Probability-Link Error (training folds)
| Fold | Minutes RMSE base | Minutes RMSE FBQ-979 hard | Minutes RMSE Dirichlet | Stat-mean RMSE base | Stat-mean RMSE hard | Stat-mean RMSE Dirichlet | Brier market | Brier hard raw | Brier hard recalibrated | Link error (raw-recal) | Allocation+info (recal-market) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 7.627 | 7.627 | 7.568 | 4.131 | 4.138 | 4.130 | 0.24517 | 0.26655 | 0.24894 | +0.01761 | +0.00376 |
| F2 | 7.931 | 7.931 | 7.859 | 4.161 | 4.170 | 4.161 | 0.24526 | 0.26921 | 0.24913 | +0.02009 | +0.00387 |
- Interpretation: the 48-minute cap almost never binds, so FBQ-979-style hard conservation produces the same minutes RMSE as the base prior and its raw NB2 probability Brier is damaged mainly by a large probability-link/scale mismatch (raw minus recalibrated); even after in-sample logistic recalibration, hard conservation remains worse than the market (allocation+information error). The Dirichlet allocation with soft absence weighting lowers minutes RMSE below the base prior without hard caps, and the final shrunk+blended primary model stays near market calibration.

## Primary Historical Results (pooled F1+F2, real-vig consensus)
| Fold | n_test | n_bets | dates | Brier model | Brier market | ΔBrier | ΔBrier ET CI | Δlogloss | Δlogloss ET CI | ROI | ROI ET CI | ROI game CI |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|---|
| F1 | 24681 | 560 | 127 | 0.24535 | 0.24533 | +0.00002 | [-0.00026, +0.00029] | +0.00005 | [-0.00050, +0.00061] | -13.76% | [-0.22817, -0.04709] | [-0.23160, -0.04344] |
| F2 | 23327 | 39 | 22 | 0.24556 | 0.24573 | -0.00017 | [-0.00035, -0.00001] | -0.00035 | [-0.00066, -0.00002] | -25.54% | [-0.53703, +0.09138] | [-0.53773, +0.07329] |
| **Pooled** | 48008 | 599 | 149 | 0.24545 | 0.24553 | -0.00007 | [-0.00024, +0.00009] | -0.00014 | [-0.00049, +0.00019] | -14.54% | [-0.24299, -0.05506] | [-0.23480, -0.05001] |

### H1 (unshrunk Dirichlet) and H3 (bounded offset) historical pooled
| Variant | Brier model | Brier market | ΔBrier (CI) | Δlogloss | ROI | ROI ET CI | n_bets/dates |
|---|---:|---:|---|---:|---|---|---|
| H1 unshrunk | 0.24545 | 0.24553 | -0.00007 ([-0.00024, +0.00009]) | -0.00014 | -14.54% | [-0.24299, -0.05506] | 599/149 |
| H3 bounded ±0.25 logit | 0.24544 | 0.24553 | -0.00009 ([-0.00025, +0.00007]) | -0.00018 | -14.26% | [-0.23764, -0.04911] | 580/149 |

### Per-stat pooled historical primary
| Stat | n | n_bets | Brier model | Brier market | ΔBrier | Δlogloss | ROI | ROI ET CI |
|---|---:|---:|---:|---:|---:|---:|---|---|
| PTS | 12756 | 190 | 0.24920 | 0.24932 | -0.00012 | -0.00024 | -12.01% | [-0.25196, +0.01232] |
| REB | 12522 | 159 | 0.24653 | 0.24644 | +0.00009 | +0.00017 | -20.16% | [-0.34622, -0.05407] |
| AST | 11682 | 123 | 0.24466 | 0.24490 | -0.00024 | -0.00047 | -4.25% | [-0.24373, +0.14405] |
| TPM | 11048 | 127 | 0.24075 | 0.24078 | -0.00003 | -0.00004 | -21.25% | [-0.37988, -0.04286] |

## F3 Dec-2026 Real Kalshi Design-B Execution Check (frozen historical params)
| Fold | test dates | n_test | n_bets | dates | ΔBrier vs mid | Δlogloss vs mid | ΔBrier vs close | Δlogloss vs close | ROI | ROI ET CI | ROI game CI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| F3_1 | 2026-12-07..2026-12-13 | 4188 | 17 | 4 | +0.00008 | +0.00018 | +0.00008 | +0.00018 | -1.83% | [-0.69776, +1.27344] | [-0.83964, +1.48471] |
| F3_2 | 2026-12-14..2026-12-19 | 3078 | 12 | 3 | +0.00015 | +0.00044 | +0.00015 | +0.00044 | -13.49% | [-1.06522, +4.82353] | [-1.06818, +1.14144] |
| F3_3 | 2026-12-21..2026-12-26 | 4641 | 14 | 5 | +0.00015 | +0.00045 | +0.00015 | +0.00045 | -32.61% | [-1.05072, +0.07386] | [-1.05148, +0.26419] |
| **Pooled** | 2026-12-07..2026-12-26 | 11907 | 43 | 12 | +0.00013 | +0.00035 | +0.00013 | +0.00035 | -16.90% | [-0.53904, +0.42223] | [-0.63985, +0.42381] |
- F3 H1 unshrunk: ΔBrier +0.00013, ΔlogLoss +0.00035, ROI -16.90% (ET CI [-0.53904, +0.42223]). F3 H3 bounded: ΔBrier +0.00013, ΔlogLoss +0.00035, ROI -16.90%.
- F3 close-mid equals entry mid almost everywhere (mean abs diff above), so the B1 close baseline is near-collinear with Kalshi mid; reported as a limitation.

## Mechanism
- hist: mean market residual (y - p_market) when primary Dirichlet direction is up=-0.01433 vs down=-0.01571; diff=+0.00138 CI [-0.02446, +0.02667] p=0.9195.
- hist: mean market residual when target has absent/prior-missed teammate=-0.01583 vs none=-0.01137; diff=-0.00445 CI [-0.03089, +0.02259] p=0.7306.
- f3: mean market residual (y - p_market) when primary Dirichlet direction is up=-0.00304 vs down=+0.00000; diff=-0.00304 CI [-0.01432, +0.00890] p=0.6207.
- f3: mean market residual when target has absent/prior-missed teammate=+0.00036 vs none=-0.01383; diff=+0.01419 CI [-0.01796, +0.04159] p=0.3498.

## Mandatory Autonomous Feature Discovery (10 candidates, all in BH/Holm)
| Candidate | Source columns | Split | n | ΔBrier (with-base) | Δlogloss (with-base) | p (LL) |
|---|---|---|---:|---:|---:|---:|
| cand_min_cv10 | box lake strictly prior | hist | 48008 | -0.00002 | -0.00005 | 0.5857 |
| cand_min_cv10 | box lake strictly prior | f3 | 11907 | +0.00004 | +0.00009 | 0.6357 |
| cand_starter_flip_rate5 | box lake strictly prior | hist | 48008 | -0.00001 | -0.00002 | 0.7126 |
| cand_starter_flip_rate5 | box lake strictly prior | f3 | 11907 | +0.00004 | +0.00009 | 0.5867 |
| cand_dnp_streak_prior | box lake strictly prior | hist | 48008 | -0.00004 | -0.00009 | 0.3458 |
| cand_dnp_streak_prior | box lake strictly prior | f3 | 11907 | +0.00004 | +0.00009 | 0.5597 |
| cand_team_fga_trend | box lake strictly prior | hist | 48008 | +0.00001 | +0.00001 | 0.9235 |
| cand_team_fga_trend | box lake strictly prior | f3 | 11907 | +0.00004 | +0.00011 | 0.4418 |
| cand_usage_trend_5v10 | box lake strictly prior | hist | 48008 | +0.00007 | +0.00015 | 0.1079 |
| cand_usage_trend_5v10 | box lake strictly prior | f3 | 11907 | +0.00003 | +0.00008 | 0.5807 |
| cand_pts_per_fga_trend_5v10 | box lake strictly prior | hist | 48008 | +0.00005 | +0.00029 | 0.1719 |
| cand_pts_per_fga_trend_5v10 | box lake strictly prior | f3 | 11907 | +0.00003 | +0.00008 | 0.5587 |
| cand_pbp_q1_share | feature_mart pbp prior (Dec20-26 only) | f3_pbp | 1546 | +0.00030 | +0.00080 | 0.3978 |
| cand_pbp_q4_share | feature_mart pbp prior (Dec20-26 only) | f3_pbp | 1546 | +0.00056 | +0.00141 | 0.2219 |
| cand_pbp_usage_per_min | feature_mart pbp prior (Dec20-26 only) | f3_pbp | 1546 | +0.00005 | +0.00017 | 0.7556 |
| cand_pbp_stint_rate | feature_mart pbp prior (Dec20-26 only) | f3_pbp | 1546 | +0.00023 | +0.00040 | 0.6667 |
- PBP candidate coverage is limited to the local feature_mart PBP dates ['2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'] (51 games, 1,306 player-rows); PBP candidates test train <=2026-12-23 -> test >=2026-12-25, so they are low-power diagnostics and not multi-season conclusions. Box candidates cover the full panel.

## Multiplicity & Guardrails
- Global ledger: 136 tests; groups={"primary_score": {"n": 38, "bh_le_005": 0, "holm_le_005": 0}, "primary_roi": {"n": 30, "bh_le_005": 4, "holm_le_005": 0}, "H1_score": {"n": 8, "bh_le_005": 0, "holm_le_005": 0}, "H1_roi": {"n": 8, "bh_le_005": 2, "holm_le_005": 0}, "H3_score": {"n": 8, "bh_le_005": 0, "holm_le_005": 0}, "H3_roi": {"n": 8, "bh_le_005": 1, "holm_le_005": 0}, "mechanism": {"n": 4, "bh_le_005": 0, "holm_le_005": 0}, "candidate": {"n": 32, "bh_le_005": 0, "holm_le_005": 0}}; BH q<=0.05: 7; Holm<=0.05: 0; min BH q=0.03883772399514528, min Holm q=0.1359320339830085.
- Real-vig consensus_main historical and real Kalshi asks F3 only; translated_main_fair synthetic rows used=0; exact ceil taker fee applied; spread<=0.05; DNP/void excluded; ET slate dates from America/New_York; Nov 28-29 excluded from all fits; Dec 27+ holdout untouched. No maker-ROI claim made. No SQLite opened. No bets, no trading APIs, no live processes touched. No independent SGP product baseline; products of single-leg asks are not executable combo ROI.

## Next Branches
1. **Within-team line-move timing test:** use intraday prop snapshots around injury/starting-lineup news to test whether teammate lines move after a star's line moves; only feasible with high-frequency pregame snapshots around news releases.
2. **Joint team-total / cross-player constraint with real injury state:** acquire historical real pre-tip injury snapshots (not just Nov-Dec 2026) and test team-level cross-player spreads/totals or correlated same-game combinations instead of single-leg props, with a full fill-conditional maker adverse-selection simulation before any maker claim.

## Artifacts
- Report: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.md`
- Metrics JSON: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.json`
- Script: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.py`
- Prereg: `research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation_prereg.json`
- OOS predictions CSV: not kept (verdict is not EDGE or DEPLOYABLE FIX)

## 5-Line Verified Summary (for findings owner; not appended to MASTER_FINDINGS.md)
1. OOS metric: historical pooled primary (F1+F2 real-vig consensus, n=48008) ΔBrier=-0.00007, Δlogloss=-0.00014; F3 real Kalshi (n=11907) ΔBrier vs mid=+0.00013, Δlogloss=+0.00035.
2. 95% CI: hist ΔBrier ET-date CI [-0.00024, +0.00009]; hist ROI -14.54% ET CI [-0.24299, -0.05506], game CI [-0.23480, -0.05001]; F3 ROI -16.90% ET CI [-0.53904, +0.42223].
3. n: historical 72014 rows / 472 ET dates, 599 bets; F3 13727 rows / 18 ET dates, 43 bets; F3 gate ok=True ({'n_legs': 29269, 'tickers': 29269, 'dates': 21, 'dmin': '2026-12-03T00:00:00', 'dmax': '2026-12-26T00:00:00'}).
4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); gate components {"hist_roi_et_positive_ci_lo_gt_0": false, "hist_roi_game_positive_ci_lo_gt_0": false, "f3_roi_et_positive_ci_lo_gt_0": false, "f3_roi_game_positive_ci_lo_gt_0": false, "bh_q_le_05": false, "holm_q_le_05": false, "n_bets_ge_50": false, "n_bet_dates_ge_15": false, "consistent_fold_direction": false, "model_beats_market_brier_logloss": true, "f3_beats_kalshi_mid_brier_logloss": false, "f3_beats_b1_close_brier_logloss": false, "coverage_gate_f3": true, "beats_placebo": false}.
5. Artifacts: research/freebuff_runs/fbq1010_stat_dirichlet_usage_conservation.md, fbq1010_stat_dirichlet_usage_conservation.json, fbq1010_stat_dirichlet_usage_conservation.py, fbq1010_stat_dirichlet_usage_conservation_prereg.json; OOS preds kept=False.

