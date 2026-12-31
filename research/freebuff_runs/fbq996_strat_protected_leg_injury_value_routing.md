# FBQ-996 — When is the NBA *PROT surcharge worth its protection value?

Generated: 2026-12-31T08:05:03.683820+00:00. Research only: no bets, no trading APIs, no SQLite opened, no live/recorder changes, no secrets, no git commit/push. Preregistration written before scoring: `research/freebuff_runs/fbq996_preregistration.json`.

## Verdict: NO EDGE

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate against a deployable *PROT routing edge on the evaluated panel; low-moderate on the high-risk slice because only 8 held-in ET dates, 999 legs, and 0 F3 *PROT rows exist.
- **Strongest counterargument first:** The *PROT surcharge is charged on every protected leg, but protection only pays YES on a rare 1H-only exit that misses the line; FBQ-742/Exp332 documented that scalar event at ~1.173% (value ~1.06c at p0=0.90) versus ~1.45-1.7c observed surcharge, and the market already prices availability risk. Model-based protection value exceeds surcharge in the top hazard tercile (+0.31c/leg, date CI +0.20c to +0.41c), but realized protected-leg ROI is worst there (-7.59% vs -3.64% low risk; H2 low-minus-high ROI diff +2.32pp, p=0.835), and local *PROT quote coverage is only 8 held-in ET dates (999 legs, 56 games, 94 tickets), no historical *PROT series exist, quote_time_log has 0 *PROT rows, and B1 close / Kalshi mid are absent on PROT legs; the >=15-date, multi-season and dual-baseline gates cannot be met locally.
- **Hypothesis test in one line:** the pregame exit-hazard model had OOS signal (F1/F2/F3 Brier improvement 0.00052/0.00073/0.00112); estimated protection value p0*h_scaled averaged 0.0176 in the top risk tercile versus observed paired surcharge 0.0145 (date CI [0.010775, 0.02049245]), net margin 0.0031 (date CI [0.00195153, 0.00405686]).

## 1. Data audit and guardrails
- **Primary leg input:** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` read-only (9223 legs, 475 tickets). Filtered `sport='nba'`, `is_holdout=0`, and excluded Nov 28-29 and Dec 28-29 (documented holdout); held-in NBA legs 5231, of which *PROT 999 over 8 ET dates (['2026-11-10', '2026-11-27', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26', '2026-12-27']), 56 games, 94 tickets.
- **Player box history (DuckDB readable, ET slate dates):** `data/lake/sport=nba/table=player_box/season=*/part.parquet`; rows=151810 for seasons 2023-2027 used as history/train/test; UTC-to-ET game-date mismatches=0. Leg-to-box feature mapping: {'id_map_ok': 4519, 'feat_match': 4408, 'total': 5231}.
- **Injury snapshots:** `research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet` joined strictly pre-tip (`snap_ts <= placed_utc`, 7-day tolerance); snapshot coverage held-in NBA PROT rows=0.214, listed Out/DTD share=0.214. Coverage starts 2026-11-25, so early Nov dates have no snapshot coverage; snapshot flags are used only in sensitivity and feature discovery, not in the historical hazard fit.
- **Exact paired *PROT vs standard quotes:** `research/claude_handoff/real_ticket_legs_export.csv` (read-only derived) identical base-series+rest keys on held-in NBA dates with non-null real asks on both sides: n=59 keys over 5 ET dates, 59 match held-in real-leg features. Mean ask PROT=0.8857, standard=0.8712, surcharge=0.0145 (date 95% CI [0.010775, 0.02049245], p=0.001998; game CI [0.00910317, 0.02152827], p=0.001998); identical leg outcomes=1.000.
- **F3 coverage:** quote_time_log files=656, rows=3846254, ET dates=29, *PROT rows=0, results.jsonl lines=38257, coverage_gate_15_dates_23k_legs=True; derived_f3={'n': 37485, 'prot_rows': 0, 'dates': 20, 'games': 571}. **F3 *PROT is INCONCLUSIVE because quote_time_log has 0 *PROT rows.**
- **Guardrails:** exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; no F3 *PROT rows exist (quote_time_log has 0 *PROT rows) so the F3 spread <=0.05 filter has no applicable rows; spread is not recorded on real selected ticket legs — limitation; zero `translated_main_fair` rows; no synthetic-ask ROI; no maker-ROI claim; no same-game product as SGP baseline; no SQLite opened; no bets/RFQ/API; no live files touched; no existing git-tracked report overwritten.

## 2. Pregame first-half exit hazard model (full-season walk-forward)
- **Target:** box early-exit proxy (FBQ-742): played, prior mean minutes >= 15, game minutes <= min(12, 0.65*prior_mean), fouls < 6, not ejected, |final margin| < 15. **Features (pregame only):** prior 10/5 played minutes, start rate, DNP rate, injury-DNP rate from reason field, minutes CV, fouls/36, prior box-exit rate, rest days, B2B. No test-date outcomes used for fitting. Scalar risk calibrates predicted hazard to mean 1.173% on the held-in *PROT panel (scale=0.6064; mean box-proxy h_hat=0.0193).

| fold | train seasons | test season | n_train | n_test | games tr/te | overlap | train base | test base | Brier improvement | log-loss improvement |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 2023-24 | 2024-25 | 27944 | 27999 | 1320/1324 | 0 | 0.0309 | 0.0314 | 0.00052 | 0.00931 |
| F2 | 2023-24,2024-25 | 2025-26 | 55943 | 28442 | 2644/1326 | 0 | 0.0311 | 0.0340 | 0.00073 | 0.01058 |
| F3 | 2023-24,2024-25,2025-26 | 2026-27 | 84385 | 10041 | 3970/463 | 0 | 0.0321 | 0.0346 | 0.00112 | 0.01547 |

- **Hazard coefficient signs (last fold F3, standardized logit):** log_prior10_min=+1.533, log_prior5_min=-0.428, prior10_start_rate=-0.882, prior10_dnp_rate=+0.058, prior10_injury_dnp_rate=-0.029, prior10_min_cv=+0.231, prior10_fouls_per36=+0.106, prior10_early_exit_rate=+0.318, rest_days=+0.071, b2b=-0.083.
- **Hazard fold ledger cells:** see global ledger below (BH/Holm); positive Brier/log-loss improvement = model beats train base rate.

## 3. H1 — Protection value vs surcharge by pregame risk tercile
- Setup: p0 proxy = *PROT ask - paired surcharge (0.0145); protection value = p0 * h_scaled; net margin = value - surcharge. Equal-count hazard terciles on 0 held-in *PROT legs (999 legs, 8 ET dates).

| risk tercile | n legs | dates | tickets | mean price | mean h_scaled | mean value | surcharge | mean net margin | net 95% CI date | p_date | realized hit | realized ROI | ROI 95% CI date | box exit+miss rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---:|
| low_risk | 333 | 8 | 72 | 0.8922 | 0.00633 | 0.0056 | 0.0145 | -0.0089 | [-0.00913718, -0.00876484] | 0.0020 | 0.8739 | -0.0364 | [-0.13412793, 0.02895857] | 0.0000 |
| mid_risk | 333 | 8 | 79 | 0.9027 | 0.00871 | 0.0077 | 0.0145 | -0.0067 | [-0.00700835, -0.00657267] | 0.0020 | 0.8769 | -0.0442 | [-0.10456511, 0.01383085] | 0.0000 |
| high_risk | 333 | 8 | 73 | 0.8852 | 0.02015 | 0.0176 | 0.0145 | 0.0031 | [0.00195153, 0.00405686] | 0.0040 | 0.8318 | -0.0759 | [-0.13984869, -0.01682892] | 0.0030 |

- **High-risk minus low-risk net margin:** 0.0120 (date CI [0.01096881, 0.01302738], p=0.0040; game CI [0.0106461, 0.01397141], p=0.0040).
- **Exact-pair subset by hazard tercile:** low_risk n=20 surcharge=0.0195, value=0.0056, net=-0.0139 (CI [-0.02216828, -0.00074243], p=0.0500); mid_risk n=19 surcharge=0.0084, value=0.0080, net=-0.0004 (CI [-0.01056319, 0.00898493], p=0.8631); high_risk n=20 surcharge=0.0153, value=0.0162, net=0.0010 (CI [-0.02234711, 0.01025014], p=0.5295).
- **Reading:** estimated protection value is below the observed surcharge in 2 of 3 risk terciles; the top tercile net margin is 0.0031 (95% CI [0.00195153, 0.00405686]). Realized protected-leg ROI is the direct executable check; the box exit+miss diagnostic is post-hoc only.

## 4. H2 — Matched protected-leg replacement at similar price
- Strata = (ET date x stat mtype x 5c price band); matched rows=588 in 70 strata, 7 dates, 51 games; endpoint = low-risk tercile minus high-risk tercile *PROT legs.

| endpoint | estimate | 95% CI date | p_date | 95% CI game | p_game | strata |
|---|---:|---|---:|---|---:|---:|
| roi | 0.02320868 | [-0.12181446, 0.15985285] | 0.83516484 | [-0.06120864, 0.12428165] | 0.5034965 | 70 |
| hit_minus_ask | 0.01964454 | [-0.10657111, 0.1411063] | 0.83516484 | [-0.05464655, 0.10660203] | 0.51148851 | 70 |
| prot_value | -0.01194599 | [-0.01264007, -0.01128322] | 0.001998 | [-0.0133351, -0.01064287] | 0.001998 | 70 |
| net_margin | -0.01194599 | [-0.01264007, -0.01128322] | 0.001998 | [-0.0133351, -0.01064287] | 0.001998 | 70 |

- **Reading:** negative ROI difference means low-hazard protected legs outperformed high-hazard protected legs at matched price; positive difference would support replacing high-hazard protected legs with lower-hazard protected legs.

## 5. H3 — Combo fill multiple nonlinearity and recorded-fill ROI
- Ticket panel from `data/real_kalshi_combos.jsonl` (+ read-only export protected counts): tickets_total=577, regression tickets=296 over 20 ET dates, protected tickets=88; fill sources={'nan': 280, 'filled_allin_mult': 200, 'fill_multiple': 97}. Target = log(fill_multiple/posted_mult), controls log(posted_mult), log(n_legs); held-in dates only.
- Linear protected-share coefficient: -0.12422056 (date p=0.42714571); quadratic protected-share^2 coefficient: 1.47551615 (date p=0.54690619); R2 linear=0.51573213 vs quadratic=0.52631789.
- Joint nonlinearity (adding protected-share^2): delta R2=0.01058577 (date CI [9.029e-05, 0.06215182], p=0.00997506); n=296, dates=20.
- **Recorded-fill combo ROI (all-in multiple, complete settled held-in tickets):** protected_tickets n=50 dates=5 mean ROI=7.9031 (date CI [-1.0, 20.19788712], p=0.6547, win=0.040); nonprotected_tickets n=193 dates=20 mean ROI=-0.9862 (date CI [-1.0, -0.95676753], p=0.0040, win=0.005).

## 6. Mandatory autonomous feature discovery (all cells in BH/Holm)
| candidate | source column | n | dates | ΔBrier vs price+prot | p_brier | Δlog-loss | p_logloss |
|---|---|---:|---:|---:|---:|---:|---:|
| box_nba_prior_pts_per_min_l10 | prior10_pts_per_min | 4106 | 29 | -0.00021 | 0.8579 | -0.00056 | 0.6883 |
| box_nba_prior_fga_l10 | prior10_fga | 4106 | 29 | -0.00002 | 0.9975 | -0.00019 | 0.8928 |
| box_nba_prior_reb_l10 | prior10_reb | 4106 | 29 | -0.00031 | 0.2793 | -0.00095 | 0.2843 |
| box_nba_prior_foul_rate_l10 | prior10_fouls_per36 | 4216 | 29 | -0.00003 | 0.6733 | -0.00029 | 0.1746 |
| box_nba_prior_min_cv_l10 | prior10_min_cv | 4216 | 29 | 0.00007 | 0.6284 | 0.00004 | 0.8828 |
| box_nba_prior_3in4_flag | three_in4 | 4216 | 29 | 0.00052 | 0.4888 | 0.00141 | 0.3591 |
| pbp_nba_prior_q1_min_share | pbp_prior_q1_share | 1272 | 4 | -0.00006 | 0.6933 | -0.00041 | 0.6833 |
| pbp_nba_prior_stint_minutes | pbp_prior_stint_min | 1272 | 4 | -0.00003 | 0.0050 | -0.00009 | 0.0848 |
| snap_nba_listed_out_or_dtd | snap_any | 4216 | 29 | -0.00029 | 0.1446 | -0.00191 | 0.0648 |

- Verified sources: `box_nba_prior_pts_per_min_l10`: data/lake/sport=nba/table=player_box/season=*/part.parquet (DuckDB readable) (prior10_pts_per_min); `box_nba_prior_fga_l10`: data/lake/sport=nba/table=player_box/season=*/part.parquet (prior10_fga); `box_nba_prior_reb_l10`: data/lake/sport=nba/table=player_box/season=*/part.parquet (prior10_reb); `box_nba_prior_foul_rate_l10`: data/lake/sport=nba/table=player_box/season=*/part.parquet (prior10_fouls_per36); `box_nba_prior_min_cv_l10`: data/lake/sport=nba/table=player_box/season=*/part.parquet (prior10_min_cv); `box_nba_prior_3in4_flag`: data/lake/sport=nba/table=player_box/season=*/part.parquet (three_in4); `pbp_nba_prior_q1_min_share`: research/feature_mart/pbp/nba_player_box.parquet (PBP) (pbp_prior_q1_share); `pbp_nba_prior_stint_minutes`: research/feature_mart/pbp/nba_player_box.parquet (PBP) (pbp_prior_stint_min); `snap_nba_listed_out_or_dtd`: research/runpod_gpu/batch19_build/data/nba_injury_snapshots.parquet (DuckDB readable) (snap_any). All candidates were walk-forward tested on held-in NBA prop legs (expanding ET-date train -> next date test) and all cells are in the global ledger.

## 7. Leg walk-forward calibration model and frozen evaluator
- Expanding ET-date OOS leg model (features: logit ask, prot, h_scaled, start rate, DNP rate, rest, B2B, snapshot flag): n=4903, dates=31, games=223, protected rows=999; Brier model=0.10542 vs ask=0.10402 (gain -0.00140, date CI [-0.00356973, 1.539e-05], p=0.0599; game CI [-0.00302857, 5.409e-05], p=0.0679); log-loss model=0.35895 vs ask=0.35393 (gain -0.00501, date CI [-0.01010069, -0.00100307], p=0.0060; game p=0.0500).
- Beats Kalshi mid / B1 close on Brier and log-loss point estimate: False / False (Kalshi mid and B1 close are not recorded on real ticket *PROT legs; F3 has 0 *PROT rows).
- Frozen evaluator ran=True rc=0, blind rc=0, blind_result=REPRO_OK_NO_EDGE, temp_deleted=True; metrics={'n': 4903, 'hit_rate': 0.87477055, 'brier': 0.10542175, 'log_loss': 0.35894517, 'brier_model': 0.10542175, 'brier_market': 0.10402099, 'brier_skill_vs_market': -0.01346615, 'ece_10bin': 0.01075247, 'roi_pre_fee': -0.00126443, 'roi_post_fee': -0.01446478, 'p_value_roi_post_fee_le0': 0.9890055}.

## 8. Multiplicity, gates and verdict
- Global ledger: 51 cells (51 finite two-sided date-cluster bootstrap p); BH q<=0.05: 23; Holm <=0.05: 0; min BH q=0.00727843; min Holm p=0.101898.
- Gate checks (EDGE requires all): roi_positive=False, ci_roi_date_lo_positive=False, ci_roi_game_lo_positive=False, n_ge_50=True, dates_ge_15=False, bh_q_le_0_05=True, holm_le_0_05=False, consistent_fold_direction=False, beats_kalshi_mid_brier_logloss_point=False, beats_b1_close_brier_logloss_point=False, beats_price_matched_placebo=False, f3_prot_coverage=False, multi_season_prot_prices=False.
- Gate blockers: roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, dates_ge_15, holm_le_0_05, consistent_fold_direction, beats_kalshi_mid_brier_logloss_point, beats_b1_close_brier_logloss_point, beats_price_matched_placebo, f3_prot_coverage, multi_season_prot_prices.
- **Why NO EDGE:** the model-based high-risk tercile shows a +0.31c/leg value-minus-surcharge surplus, but it does not translate to realized returns: high-risk *PROT realized ROI is -7.59% (date CI [-13.98%, -1.68%]), low-risk is -3.64%, the matched low-minus-high ROI difference is +2.32pp (p=0.835), H3 nonlinearity is not Holm-significant, and every structural EDGE gate (>=15 ET dates, F3 *PROT coverage, multi-season *PROT prices, B1 close + Kalshi mid, BH/Holm significance) fails.

## 9. Next branches
1. Add *PROT and identical standard quotes to quote_time_log across >=15 held-in ET dates (and historical replays if available), then rerun paired surcharge-by-hazard-tercile and dual-baseline Brier/log-loss checks.
2. Run a forward shadow log of pre-tip injury snapshots matched to *PROT vs standard same-contract asks; test high-hazard PROT replacement and standard-leg fallback with fee-adjusted ROI and game/date-cluster CIs.

## 10. Artifacts
- Report: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.md`
- Metrics JSON: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.json`
- Script: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.py`
- Preregistration: `research/freebuff_runs/fbq996_preregistration.json`
- Work summary: `research/freebuff_runs/fbq996_work/fbq996_fit_summary.json`
- OOS predictions CSV: not kept (verdict is not EDGE or DEPLOYABLE FIX); temporary evaluator files deleted.

## Verified 5-line summary (for findings owner; not appended to MASTER_FINDINGS.md)
1. OOS metric: NBA *PROT held-in 999 legs / 8 ET dates; paired surcharge 0.0145; top risk-tercile protection value 0.0176, net margin 0.0031 (date CI [0.00195153, 0.00405686]); realized ROI -0.0759 (date CI [-0.13984869, -0.01682892]).
2. 95% CI: surcharge date CI [0.010775, 0.02049245]; top-tercile net date CI [0.00195153, 0.00405686], game CI [0.00170799, 0.00482863]; H2 ROI diff point 0.02320868 date CI [-0.12181446, 0.15985285].
3. n: 999 held-in *PROT legs, 56 games, 94 tickets, 59 exact paired keys; F3 *PROT rows=0 -> F3 INCONCLUSIVE.
4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); ledger 51 cells, BH<=0.05 23, Holm<=0.05 0.
5. Artifacts: `research/freebuff_runs/fbq996_strat_protected_leg_injury_value_routing.{py,json,md}` + `fbq996_preregistration.json`; preds CSV not kept; no SQLite/bets/maker/SGP claims; no git commit/push.
