# FBQ-776: NHL power-play vs penalty-kill goal dependence and defensive-pair quality

**Verdict: NO EDGE**  
**Study:** FBQ-776 · **Generated:** 2026-12-27T02:08:54Z UTC

**Strongest counterargument first:** Penalty rates are noisy and largely priced through the closing total; the shared-frailty PP dependence is weak (train PP log-likelihood gain small, residual PP correlation near zero), so any special-teams-aware calibration edge can vanish against the real-vig closing total and Kalshi mid, and the F3 NHL-only results join lacks the required 15 ET dates / 23k legs.

## Gate summary

- H1 dual-baseline (B1 market close F1/F2 + Kalshi mid F3) pass: **False** (game total), **False** (skater points)
- H2 dual-baseline pass: **False** (skater points), **False** (team PP conversion)
- Fee-adjusted taker ROI gate (real ask, ceil fee, clustered 95% CI lower > 0, n>=50, BH q<=0.05): **False**
- F3 coverage gate (global 15+ ET dates & 23k+ legs; cell 15+ ET dates): **False**
- Multiplicity ledger: 75 tests; BH q<=0.05: 18; Holm q<=0.05: 0; strict global pass: 0

## Data and fixed split

- PBP cache: 4395 files, games=4536, team-games=9072, seasons={'2023-24': 1312, '2024-25': 1312, '2025-26': 1312, '2026-27': 600}, ET date vs gameDate mismatches=0
- F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 -> Dec-2026 zero-refit secondary; excluded Nov 28-29.
- F1/F2 skater points panel: raw=5,331, books>=2=5,129, final real-vig consensus_main spread<=0.05=5,065, games=289, dates=287, by season={'2023-24': 2180, '2024-25': 1415, '2025-26': 1470}
- Team-map rate=1.000, PBP feature match=1.000, odds_hist close-vig coverage=0.993
- F3 results join: results rows=31540, scalar=387; global results+quote pregame tickers=30964, ET dates=20, 15d/23k gate=True
- F3 NHL-only results join by series: {'KXNHLPTS': {'tickers': 2123, 'dates': 14}}
- F3 KXNHLPTS settled spread-filtered legs=2102, dates=14 (2026-12-03..2026-12-21)
- F3 feature-matched points: box map=2057/2102 (0.979); feature matched=2056 legs / 14 dates
- F3 totals/spreads matching: {'raw_quotes': 1957, 'matched_quotes': 1723, 'match_rate': 0.8804292284108329, 'matched_games': 133, 'matched_dates': 19, 'by_series': {'KXNHLSPREAD': 529, 'KXNHLTOTAL': 1194}}

## H1: bivariate special-teams Poisson vs independent components vs market close

**F1** shared frailty k=69.473 (k_raw=69.473), PP train d_ll shared-indep=0.0001, n=1299, emp PP corr=0.067, residual PP corr=0.065
- Team total line_2.5_brier: n=2596, joint=0.2397, indep=0.2397, d(joint-indep)=0.0000, gid[0.0000,0.0000] date[0.0000,0.0000], p=0.004
- Team total line_3.5_brier: n=2596, joint=0.2336, indep=0.2336, d(joint-indep)=0.0000, gid[-0.0000,0.0000] date[-0.0000,0.0000], p=0.993
**F2** shared frailty k=68.399 (k_raw=68.399), PP train d_ll shared-indep=0.0001, n=2597, emp PP corr=0.072, residual PP corr=0.074
- Team total line_2.5_brier: n=2572, joint=0.2370, indep=0.2370, d(joint-indep)=0.0000, gid[0.0000,0.0000] date[0.0000,0.0000], p=0.006
- Team total line_3.5_brier: n=2572, joint=0.2384, indep=0.2384, d(joint-indep)=0.0000, gid[-0.0000,0.0000] date[-0.0000,0.0000], p=0.855

## H2: defensive-pair / opponent PK weakness and skater PP points

**F1** team PP conversion: H2 vs parent Brier d=0.0016, gid[-0.0000,0.0033] date[0.0001,0.0029], p=0.056; logloss d=0.0034, gid[0.0002,0.0070] date[0.0003,0.0068], p=0.042; count NLL d=0.0014, gid[-0.0024,0.0047] date[-0.0021,0.0048]
- PP conversion weak vs strong opponent PK (threshold 0.137): weak=0.1664, strong=0.1584, diff=0.0080, gid[-0.0117,0.0263] date[-0.0097,0.0253], p=0.438, n=2596
**F2** team PP conversion: H2 vs parent Brier d=0.0004, gid[-0.0006,0.0014] date[-0.0005,0.0012], p=0.446; logloss d=0.0009, gid[-0.0010,0.0029] date[-0.0010,0.0027], p=0.390; count NLL d=0.0003, gid[-0.0017,0.0024] date[-0.0017,0.0020]
- PP conversion weak vs strong opponent PK (threshold 0.143): weak=0.1698, strong=0.1520, diff=0.0178, gid[-0.0006,0.0366] date[0.0001,0.0363], p=0.060, n=2572
- F1 same-team skater pair joint-hit excess weak minus strong opponent PK: diff=0.0124, gid[-0.0603,0.0789] date[-0.0499,0.0810], p=0.729, n=4771
- F2 same-team skater pair joint-hit excess weak minus strong opponent PK: diff=0.0057, gid[-0.0561,0.0646] date[-0.0519,0.0671], p=0.839, n=5454

## Skater points anchored logistic (F1/F2, real-vig consensus_main, ask=1/over_decimal, spread<=0.05, ceil fee)

**F1** train=2,180, test=1,415, games=94, dates=94
- parent vs market: Brier d=0.0134, gid[0.0046,0.0219] date[0.0049,0.0222], p=0.002; logloss d=0.0300, gid[0.0119,0.0478] date[0.0112,0.0494], p=0.004
- special_teams vs market: Brier d=0.0126, gid[0.0033,0.0216] date[0.0036,0.0217], p=0.006; logloss d=0.0304, gid[0.0119,0.0523] date[0.0116,0.0504], p=0.004
  - special_teams vs parent: Brier d=-0.0008, p=0.807; logloss d=0.0004, p=0.931
- H2_weak_def vs market: Brier d=0.0132, gid[0.0046,0.0220] date[0.0049,0.0223], p=0.002; logloss d=0.0295, gid[0.0107,0.0495] date[0.0100,0.0487], p=0.006
  - H2_weak_def vs parent: Brier d=-0.0003, p=0.731; logloss d=-0.0005, p=0.751
- cand cand_pp_shot_share_prior10 (PBP own prior10 PP shot share): Brier d=-0.0021, gid[-0.0036,-0.0009] date[-0.0033,-0.0007], p=0.004; logloss d=-0.0050, p=0.004, n=1415
- cand cand_pen_diff_trend (PBP own penalty-differential trend (last5-prev5)): Brier d=-0.0005, gid[-0.0009,-0.0001] date[-0.0009,-0.0002], p=0.010; logloss d=-0.0012, p=0.012, n=1415
- cand cand_pp_conversion_prior10 (PBP own prior10 PP conversion): Brier d=0.0001, gid[-0.0011,0.0014] date[-0.0010,0.0014], p=0.839; logloss d=0.0005, p=0.743, n=1415
- cand cand_opp_pk_weak_prior10 (PBP opp prior10 PP conversion allowed): Brier d=0.0002, gid[-0.0005,0.0009] date[-0.0004,0.0010], p=0.535; logloss d=0.0005, p=0.535, n=1415
- cand cand_own_pp_goals_for_prior10 (PBP own prior10 PP goals/game): Brier d=0.0007, gid[0.0001,0.0014] date[0.0001,0.0014], p=0.036; logloss d=0.0018, p=0.010, n=1415
- cand cand_opp_pp_goals_against_prior10 (PBP opp prior10 PP goals allowed/game): Brier d=0.0005, gid[-0.0006,0.0015] date[-0.0007,0.0016], p=0.434; logloss d=0.0013, p=0.330, n=1415
- cand cand_odds_over_move (odds_hist open->close over implied move): Brier d=0.0000, gid[0.0000,0.0000] date[-0.0000,0.0000], p=0.056; logloss d=0.0000, p=0.022, n=1415
- cand cand_odds_close_vig (odds_hist closing vig): Brier d=0.0001, gid[0.0000,0.0002] date[0.0000,0.0002], p=0.014; logloss d=0.0003, p=0.010, n=1415
- ROI selected (p_model > ask+fee): n=211, roi=-0.1047, stake=$112.81, pnl=$-11.81, gid[-0.2976,0.0711] date[-0.2824,0.0779]; all-YES: n=1415, roi=-0.0911, stake=$751.49, pnl=$-68.49
**F2** train=3,595, test=1,470, games=91, dates=91
- parent vs market: Brier d=0.0008, gid[-0.0038,0.0053] date[-0.0035,0.0050], p=0.763; logloss d=0.0019, gid[-0.0074,0.0113] date[-0.0072,0.0118], p=0.739
- special_teams vs market: Brier d=0.0012, gid[-0.0054,0.0079] date[-0.0053,0.0075], p=0.799; logloss d=0.0029, gid[-0.0115,0.0158] date[-0.0117,0.0168], p=0.715
  - special_teams vs parent: Brier d=0.0004, p=0.887; logloss d=0.0010, p=0.847
- H2_weak_def vs market: Brier d=0.0018, gid[-0.0029,0.0061] date[-0.0028,0.0059], p=0.494; logloss d=0.0039, gid[-0.0064,0.0137] date[-0.0049,0.0131], p=0.464
  - H2_weak_def vs parent: Brier d=0.0010, p=0.042; logloss d=0.0020, p=0.046
- cand cand_pp_shot_share_prior10 (PBP own prior10 PP shot share): Brier d=-0.0009, gid[-0.0027,0.0007] date[-0.0025,0.0008], p=0.320; logloss d=-0.0017, p=0.370, n=1470
- cand cand_pen_diff_trend (PBP own penalty-differential trend (last5-prev5)): Brier d=0.0004, gid[-0.0008,0.0015] date[-0.0008,0.0014], p=0.533; logloss d=0.0007, p=0.577, n=1470
- cand cand_pp_conversion_prior10 (PBP own prior10 PP conversion): Brier d=-0.0004, gid[-0.0012,0.0003] date[-0.0011,0.0003], p=0.308; logloss d=-0.0008, p=0.286, n=1470
- cand cand_opp_pk_weak_prior10 (PBP opp prior10 PP conversion allowed): Brier d=0.0002, gid[-0.0001,0.0006] date[-0.0002,0.0007], p=0.200; logloss d=0.0005, p=0.200, n=1470
- cand cand_own_pp_goals_for_prior10 (PBP own prior10 PP goals/game): Brier d=0.0001, gid[-0.0002,0.0003] date[-0.0002,0.0003], p=0.557; logloss d=0.0001, p=0.547, n=1470
- cand cand_opp_pp_goals_against_prior10 (PBP opp prior10 PP goals allowed/game): Brier d=0.0008, gid[-0.0003,0.0019] date[-0.0004,0.0019], p=0.194; logloss d=0.0017, p=0.180, n=1470
- cand cand_odds_over_move (odds_hist open->close over implied move): Brier d=0.0000, gid[-0.0000,0.0000] date[-0.0000,0.0000], p=0.434; logloss d=0.0000, p=0.374, n=1470
- cand cand_odds_close_vig (odds_hist closing vig): Brier d=-0.0002, gid[-0.0004,0.0001] date[-0.0004,0.0001], p=0.190; logloss d=-0.0003, p=0.226, n=1470
- ROI selected (p_model > ask+fee): n=222, roi=-0.1182, stake=$114.53, pnl=$-13.53, gid[-0.2828,0.0436] date[-0.2739,0.0404]; all-YES: n=1470, roi=-0.1869, stake=$776.01, pnl=$-145.01

## F3 Dec-2026 Kalshi real-ask secondary check (zero refit)

- KXNHLPTS n=2056 legs, dates=14 (coverage gate cell 15 dates=False)
  - vs mid: Brier model=0.1585, base=0.1345, d=0.0240, gid[0.0174,0.0312] date[0.0162,0.0306], p=0.002; logloss d=0.0899, gid[0.0629,0.1188] date[0.0651,0.1146], p=0.002
  - vs ask: Brier model=0.1585, base=0.1347, d=0.0238, gid[0.0169,0.0312] date[0.0164,0.0309], p=0.002; logloss d=0.0891, gid[0.0625,0.1189] date[0.0641,0.1131], p=0.002
  - ROI selected: n=532, roi=-0.0925, stake=$122.32, pnl=$-11.32, gid[-0.2547,0.0828] date[-0.2704,0.1273]; all-YES roi=-0.1317, n=2056
- F3 totals/spreads (outcome_source=box_score_official, no results.jsonl join, no EDGE/ROI claim): n=1723, dates=19
  - KXNHLTOTAL n=1194, dates=19: Brier model=0.1354, mid=0.1338, d=0.0016, gid[-0.0016,0.0048] date[-0.0011,0.0051], p=0.306; logloss d=0.0041, gid[-0.0056,0.0134] date[-0.0052,0.0152], p=0.404; ROI sel n=174, roi=0.1030
  - KXNHLSPREAD n=529, dates=19: Brier model=0.1823, mid=0.1698, d=0.0125, gid[0.0029,0.0214] date[0.0021,0.0216], p=0.026; logloss d=0.0321, gid[0.0066,0.0564] date[0.0045,0.0564], p=0.028; ROI sel n=104, roi=-0.2620
- Frozen evaluator: ran=True, preds_rows=2056, metrics={'n': 2056, 'brier': 0.15850355610894062, 'brier_model': 0.15850355610894062, 'brier_market': 0.1347375, 'brier_skill_vs_market': -0.17638783641481104, 'log_loss': 0.5228367643801857, 'ece_10bin': 0.08727846195661976, 'roi_pre_fee': -0.08798891652903061, 'roi_post_fee': -0.14055075874471162, 'hit_rate': 0.1872568093385214, 'p_value_roi_post_fee_le0': 0.9710144927536232}, blind_recompute={'result': 'REPRO_OK_NO_EDGE', 'label_sanity': 'OK', 'label_sanity_code': None, 'label_check': {'label_sanity': 'OK', 'label_sanity_code': None, 'promotion': None, 'n': 2056, 'checked': True, 'corr': 0.3416949968569296, 'brier': 0.1347375, 'brier_inverse': 0.5739690175097276, 'std_p_mkt': 0.12186711716974105, 'diagnostic': 'label sanity OK: n=2056, corr(p_mkt, y)=0.341695, brier(p_mkt, y)=0.134738, brier(1 - p_mkt, y)=0.573969', 'groups': []}, 'reproduction_ok': True, 'promotion_edge': 'FAIL', 'brier_skill_vs_market': -0.17638783641481104, 'tol': 0.01, 'n_recomputed': 2056, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-21)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 2056, 'claimed': 2056.0, 'units': 'count', 'recomputed': 2056, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier', 'metric': 'brier', 'claimed_raw': 0.15850355610894062, 'claimed': 0.15850355610894062, 'units': 'fraction', 'recomputed': 0.15850355610894062, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.5228367643801857, 'claimed': 0.5228367643801857, 'units': 'fraction', 'recomputed': 0.5228367643801857, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.14055075874471162, 'claimed': -0.14055075874471162, 'units': 'fraction', 'recomputed': -0.14055075874471162, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], 'edge_notes': ['brier_skill_vs_market -0.17638784 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable'], 'recomputed': {'harness_version': 'frozen_evaluator/1.0.1', 'n': 2056, 'columns_used': {'date': 'date', 'outcome': 'outcome', 'p_market': 'p_market', 'p_model': 'p_model', 'split': 'split', 'group': 'gid'}, 'hit_rate': 0.1872568093385214, 'hit_rate_wilson95': [0.17098280151837394, 0.20469730507766284], 'prob_source': 'p_model', 'n_prob': 2056, 'brier': 0.15850355610894062, 'log_loss': 0.5228367643801857, 'ece_10bin': 0.08727846195661976, 'brier_model': 0.15850355610894062, 'brier_market': 0.1347375, 'brier_skill_vs_market': -0.17638783641481104, 'log_loss_market': 0.43370307340847797, 'stake': 'flat_$1', 'liquidity_default': 'taker', 'fee_series_default': 'standard', 'n_priced': 2056, 'fees_total_usd': 125.74000000000005, 'capital_pre_fee_usd': 2056.0, 'pnl_pre_fee_usd': -180.90521238368694, 'pnl_post_fee_usd': -306.64521238368724, 'roi_pre_fee': -0.08798891652903061, 'roi_post_fee': -0.14055075874471162, 'roi_one_contract_pre_fee': -0.06759342229541546, 'roi_one_contract_post_fee': -0.1316899343692912, 'roi_post_fee_boot95_row': [-0.22615546192251176, -0.044958966082976975], 'p_value_roi_post_fee_le0_row': 0.999000999000999, 'roi_post_fee_boot95_cluster': [-0.2795148921156487, 0.005062074298130997], 'cluster_col': 'gid', 'n_clusters': 97, 'n_effective_cluster': 94.38099490935072, 'p_value_roi_post_fee_le0': 0.967032967032967, 'dates_unparseable': 0, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-21 00:00:00+00:00', 'dropped_rows': {'outcome_missing': 0, 'price_invalid': 0}}, 'harness_version': 'frozen_evaluator/1.0.1'}

## Guardrails

- Read-only inputs only; SQLite opened with file:<path>?mode=ro (odds_hist.db); no writes to any database.
- translated_main_fair rows banned: F1/F2 use real-vig consensus_main (books>=2, market_p, ask=1/over_decimal, spread<=0.05); F3 uses real Kalshi ask/mid.
- Exact ceil taker fee applied: ceil(7*p*(1-p))/100; selection rule p_model > ask + fee.
- ET slate dates: all UTC timestamps converted to America/New_York before joins; Nov 28-29 excluded; F3 KXNHLPTS uses game_start_utc -> ET date.
- Evolving-Hockey 2026-12-26 snapshot excluded from all pregame features (captured after all local games; no forward post-capture settled games); H2 uses strictly-prior PBP opponent PK proxy instead.
- No maker-ROI claim; no shadow_quotes.db maker simulation run.
- No live endpoints, no orders, no bets, no git commit/push; outputs only under research/freebuff_runs/.
- F3 KXNHLTOTAL/KXNHLSPREAD outcomes settled from local box scores (box_score_official) as secondary only; no results.jsonl join exists for these series; no EDGE/ROI claim from them.
- SGP/RFQ guardrail: no nth-root price smearing and no naive independent product baseline for same-game SGPs; pair dependence test uses empirical within-team pair excess.
- Date-clustered and game-clustered 95% bootstrap CIs (B=1000) and BH/Holm multiplicity across the full test ledger.

## Limitations

- F3 NHL-only results.jsonl join has 14 ET dates / 2,149 KXNHLPTS tickers (cell 14 dates < 15; global 15d/23k gate false for NHL-only); no KXNHLTOTAL/SPREAD results.jsonl settlements.
- PBP cache ends 2026-12-03; box-only 2026-27 games use box score totals, box powerPlayGoals, approximate PP shots (pp_goals/0.16), and pim/2 penalties; shorthanded goals for box-only games set to 0 (approximation).
- Team rolling features use strictly prior team games (shift(1)); early-season values carry prior season and are not leakage.
- F3 player features fill unavailable schedule/travel/goalie/team-context fields via train-mean imputation in the anchored logistic; only prior state/team/PBP features matched.
- F3 totals/spreads use box scores as official outcome (SO-deciding goal incl.); box coverage ends 2026-12-22 so later Dec-2026 quotes do not match.
- No paid-feed Evolving-Hockey defensive-pair RAPM/GAR used because the only snapshot is post-capture and no post-capture settled games exist locally.
- H2 defensive-pair quality is a PBP-derived opponent PK/PP-defense proxy, not true on-ice pair identity.

## Artifacts

- `/workspace/master-betting/research/freebuff_runs/fbq776_corr_nhl_pp_pk_goal_dependence_pair_quality.md`
- `/workspace/master-betting/research/freebuff_runs/fbq776_corr_nhl_pp_pk_goal_dependence_pair_quality.json`
- `/workspace/master-betting/research/freebuff_runs/fbq776_corr_nhl_pp_pk_goal_dependence_pair_quality_preds.csv`
- `/workspace/master-betting/research/freebuff_runs/fbq776_corr_nhl_pp_pk_goal_dependence_pair_quality.py`
