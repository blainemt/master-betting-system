# FBQ-397 / CoS-065 Track 3 #3: OT & Blowout Minute-Tail Hazards

- Generated: 2026-12-24T03:07:26Z
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, DEPLOYABLE_FIX_game_cluster_only=False)

## Hypothesis & design
- Close-spread/high-pace games carry elevated OT probability (+5 min) which can bust high-probability NO overs; wide-spread mismatches carry Q4 starter bench-pull hazard (-8 min) which can bust high-probability YES overs.
- Strictly causal pregame competing-risks models: `P(OT | |spread|, total, pace)` at game level and `P(starter_Q4_pull | |spread|, coach_pull_rate, starter_tier)` at player-game level, for NBA and NHL.
- Fixed walk-forward folds: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), F3 Dec-2026 zero-refit real Kalshi asks (15+ ET dates). Nov 28-29 excluded; zero gid overlap.
- Filter: top-decile predicted OT hazard vetoes NO legs; top-decile predicted blowout-pull hazard vetoes YES legs; thresholds fixed from training-fold predictions only.

## Data & guardrail compliance
- Read-only SQLite: `data/odds_hist.db?mode=ro` (real-vig consensus alt-line panel) and `research/line_movement/shadow_logger/shadow_quotes.db?mode=ro` (fill-conditional maker sim; the brief path `research/strategy_lab/shadow_quotes.db` does not exist). No writes to any DB.
- Guardrail 1: real-vig ROI claims use real-vig consensus_main/book_contract or real Kalshi asks with exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, spread<=0.05 (F3), DNP scalar-settlement exclusion (F3 result in {yes,no}); `translated_main_fair` zero-vig rows are used for probability/bust metrics only and are never used for ROI or EDGE claims.
- Guardrail 2: ET `slate_date` from UTC `game_start_utc`/`commence_time` converted to America/New_York; F3 uses multi-date quote_time_log + results.jsonl.
- Guardrail 3: any maker-ROI claim is conditional on shadow_quotes.db fills (strict min ask <= bid L and <= L+1c before tip), with P(fill | bid, spread, time_to_tip) and E[y | ask_crosses_bid_pretip] reported.

## F3 Dec-2026 coverage audit
- Snapshot files=459, settled binary prop legs=27363, ET dates=16 (2026-12-03..2026-12-22), gids=188, result_counts={'nan': 26882, 'no': 17374, 'yes': 9989, 'scalar': 601}.
- Bands: >=80-96 YES=2435 NO=6043; >=90-96 YES=849 NO=2662.

## Hazard model diagnostics
- full `nba_ot` coef={'abs_spread': -0.2318, 'total': -0.0288, 'pace': -0.0698} intercept=-3.04
- full `nba_pull` coef={'abs_spread': 0.4278, 'coach_pull': -0.0743, 'min_mean': 1.4207} intercept=-4.2687
- full `nhl_ot` coef={'fav_mag': -0.0151, 'total': -0.0435, 'pace': -0.0798} intercept=-1.2643
- full `nhl_pull` coef={'fav_mag': -0.0334, 'coach_pull': 0.1489, 'toi_prior': 0.4662} intercept=-5.1413
- F1 q90 OT={'NBA': 0.0652, 'NHL': 0.2268} q90 pull={'NBA': 0.1625, 'NHL': 0.0252}; coef={'nba_ot': {'abs_spread': -0.2496, 'total': -0.177, 'pace': 0.0267}, 'nba_pull': {'abs_spread': 0.3572, 'coach_pull': -0.0979, 'min_mean': 1.3995}, 'nhl_ot': {'fav_mag': -0.0573, 'total': -0.0676, 'pace': 0.0143}, 'nhl_pull': {'fav_mag': -0.0718, 'coach_pull': 0.1995, 'toi_prior': 0.4729}}
- F2 q90 OT={'NBA': 0.0613, 'NHL': 0.2222} q90 pull={'NBA': 0.1572, 'NHL': 0.0224}; coef={'nba_ot': {'abs_spread': -0.2027, 'total': -0.1139, 'pace': 0.0158}, 'nba_pull': {'abs_spread': 0.3718, 'coach_pull': -0.0536, 'min_mean': 1.4072}, 'nhl_ot': {'fav_mag': -0.0084, 'total': -0.0689, 'pace': 0.0002}, 'nhl_pull': {'fav_mag': -0.0343, 'coach_pull': 0.1624, 'toi_prior': 0.4755}}

## Historical OOS results (F1/F2) - probability/bust metrics
| Panel | Fold | Cell | n | mean_ask | mean_fair | mean_p_cal | hit | bust | d_Brier | d_LL | bust_red |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nba_translated_fair | F1 | NBA|YES|band80_96 | 30316 | 0.8746 | 0.8746 | 0.8723 | 0.8809 | 0.1191 | -0.0001..+0.0000 | -0.0003..+0.0001 | -0.0022..+0.0009 |
| nba_translated_fair | F1 | NBA|YES|band90_96 | 9993 | 0.9292 | 0.9292 | 0.9286 | 0.9332 | 0.0668 | -0.0000..+0.0000 | -0.0002..+0.0002 | -0.0021..+0.0014 |
| nba_translated_fair | F1 | NBA|NO|band80_96 | 53519 | 0.8871 | 0.8871 | 0.8670 | 0.8720 | 0.1280 | +0.0000..+0.0004 | +0.0006..+0.0026 | -0.0016..+0.0017 |
| nba_translated_fair | F1 | NBA|NO|band90_96 | 23627 | 0.9321 | 0.9321 | 0.9102 | 0.9117 | 0.0883 | +0.0002..+0.0006 | +0.0017..+0.0046 | -0.0016..+0.0016 |
| nba_translated_fair | F2 | NBA|YES|band80_96 | 28909 | 0.8752 | 0.8752 | 0.8776 | 0.8860 | 0.1140 | +0.0000..+0.0001 | +0.0001..+0.0004 | -0.0015..+0.0011 |
| nba_translated_fair | F2 | NBA|YES|band90_96 | 9785 | 0.9294 | 0.9294 | 0.9325 | 0.9374 | 0.0626 | +0.0000..+0.0001 | +0.0001..+0.0006 | -0.0011..+0.0017 |
| nba_translated_fair | F2 | NBA|NO|band80_96 | 50835 | 0.8866 | 0.8866 | 0.8692 | 0.8741 | 0.1259 | -0.0000..+0.0003 | +0.0006..+0.0023 | -0.0007..+0.0016 |
| nba_translated_fair | F2 | NBA|NO|band90_96 | 22102 | 0.9321 | 0.9321 | 0.9131 | 0.9108 | 0.0892 | +0.0003..+0.0006 | +0.0023..+0.0047 | -0.0008..+0.0009 |
| nba_consensus_main | F1 | NBA|NO|band80_96 | 112 | 0.8296 | 0.7761 | 0.8158 | 0.8036 | 0.1964 | -0.0054..+0.0062 | -0.0166..+0.0196 | -0.0336..+0.0066 |
| nba_consensus_main | F2 | NBA|NO|band80_96 | 44 | 0.8285 | 0.7692 | 0.8053 | 0.7955 | 0.2045 | -0.0090..+0.0085 | -0.0259..+0.0255 | -0.0262..+0.0000 |
| odds_hist_NBA | F1 | NBA|NO|band80_96 | 79 | 0.8246 | 0.7709 | 0.7891 | 0.8228 | 0.1772 | -0.0023..+0.0045 | -0.0061..+0.0132 | -0.0418..-0.0064 |

## F3 Dec-2026 real Kalshi results (zero-refit)
| Cell | n | dates | mean_ask | mean_fair | mean_p_cal | hit | realized-ask | bust | d_Brier(g) | d_LL(g) | bust_red(g) | taker ROI all | taker ROI kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|
| NBA|YES|band80_96 | 2430 | 15 | 0.8726 | 0.8628 | 0.8671 | 0.8700 | -0.0027 | 0.1300 | -0.0001..+0.0002 | -0.0005..+0.0008 | -0.0002..+0.0002 | -0.0166 | -0.0166 |
| NBA|YES|band90_96 | 849 | 15 | 0.9212 | 0.9113 | 0.9164 | 0.9128 | -0.0084 | 0.0872 | -0.0003..+0.0002 | -0.0015..+0.0010 | +0.0000..+0.0017 | -0.0200 | -0.0195 |
| NBA|NO|band80_96 | 4629 | 15 | 0.8847 | 0.8748 | 0.8587 | 0.8719 | -0.0128 | 0.1281 | -0.0005..+0.0002 | -0.0029..+0.0008 | +0.0024..+0.0155 | -0.0273 | -0.0176 |
| NBA|NO|band90_96 | 2038 | 15 | 0.9287 | 0.9182 | 0.8998 | 0.9176 | -0.0111 | 0.0824 | -0.0008..+0.0002 | -0.0046..+0.0013 | +0.0017..+0.0154 | -0.0228 | -0.0136 |
| NHL|NO|band80_96 | 1414 | 14 | 0.8826 | 0.8729 | 0.8838 | 0.8868 | +0.0043 | 0.1132 | -0.0002..+0.0009 | -0.0016..+0.0035 | -0.0104..+0.0065 | -0.0079 | -0.0106 |
| NHL|NO|band90_96 | 624 | 14 | 0.9245 | 0.9142 | 0.9222 | 0.9119 | -0.0127 | 0.0881 | -0.0004..+0.0005 | -0.0031..+0.0029 | -0.0144..+0.0055 | -0.0245 | -0.0297 |

## Shadow maker fill-conditional sim (F3)
- matched meta tickers=3161, sim rows=6100, sim dates=10.
- fill_at_L: n=6100, fill_rate=0.1269, y_given_fill=0.5129, mean_fair_given_fill=0.5349, y_minus_fair_given_fill=-0.0220, y_all=0.5003, E[y|ask_crosses_bid_pretip]=0.5129.
  - fill_prob logit coefs: {'L': 0.1317, 'spread': -0.992, 'minutes_to_tip': 0.1373} intercept=-2.231.
  - P(fill) by spread_bucket: (-0.001000001, 0.01]: n=638 fill=0.1520 y_fill=0.2680 y-fair=-0.0213; (0.01, 0.02]: n=2889 fill=0.1893 y_fill=0.5484 y-fair=-0.0068; (0.02, 0.03]: n=1720 fill=0.0576 y_fill=0.6061 y-fair=-0.0213; (0.03, 0.05]: n=853 fill=0.0363 y_fill=0.3548 y-fair=-0.2929
  - P(fill) by ttt_bucket: (-0.001000001, 30.0]: n=5858 fill=0.1233 y_fill=0.5125 y-fair=-0.0185; (120.0, 240.0]: n=2 fill=0.5000 y_fill=0.0000 y-fair=-0.6500; (30.0, 60.0]: n=230 fill=0.2174 y_fill=0.5200 y-fair=-0.0645; (60.0, 120.0]: n=10 fill=0.1000 y_fill=1.0000 y-fair=0.2150
- fill_at_L_plus_1c: n=6100, fill_rate=0.6456, y_given_fill=0.4995, mean_fair_given_fill=0.5022, y_minus_fair_given_fill=-0.0027, y_all=0.5003, E[y|ask_crosses_bid_pretip]=0.4995.
  - fill_prob logit coefs: {'L': 0.0229, 'spread': -2.0962, 'minutes_to_tip': -0.0995} intercept=0.7526.
  - P(fill) by spread_bucket: (-0.001000001, 0.01]: n=638 fill=0.9718 y_fill=0.2597 y-fair=-0.0180; (0.01, 0.02]: n=2889 fill=0.8764 y_fill=0.5355 y-fair=-0.0015; (0.02, 0.03]: n=1720 fill=0.3727 y_fill=0.5757 y-fair=0.0202; (0.03, 0.05]: n=853 fill=0.1700 y_fill=0.5586 y-fair=-0.0602
  - P(fill) by ttt_bucket: (-0.001000001, 30.0]: n=5858 fill=0.6482 y_fill=0.4991 y-fair=-0.0020; (120.0, 240.0]: n=2 fill=0.5000 y_fill=0.0000 y-fair=-0.6500; (30.0, 60.0]: n=230 fill=0.5783 y_fill=0.5113 y-fair=-0.0171; (60.0, 120.0]: n=10 fill=0.7000 y_fill=0.5714 y-fair=-0.0014
- maker ROI (filled legs, fill-conditional): [{"bh_q": 0.5345765345765346, "ci95": [-0.09084005339852912, 0.029554680574840928], "estimate": -0.02938731602366633, "n": 774, "p": 0.3176823176823177, "test_id": "F3|shadow|fill_at_L|maker_fee0|all|date"}, {"bh_q": 0.5345765345765346, "ci95": [-0.09204498910158027, 0.03323886381037363], "estimate": -0.02503764579770807, "n": 727, "p": 0.33966033966033965, "test_id": "F3|shadow|fill_at_L|maker_fee0|kept|date"}, {"bh_q": 0.34265734265734266, "ci95": [-0.08735027340285612, 0.0036784712448103525], "estimate": -0.032064823280890366, "n": 524, "p": 0.0939060939060939, "test_id": "F3|shadow|fill_at_L|maker_fee0|model_sel|date"}, {"bh_q": 0.34265734265734266, "ci95": [-0.12154678481377806, 0.005055770123809606], "estimate": -0.04831059605887244, "n": 774, "p": 0.06993006993006994, "test_id": "F3|shadow|fill_at_L|maker_stress_1.75c|all|date"}, {"bh_q": 0.34909090909090906, "ci95": [-0.1068953154677782, 0.015489421764860503], "estimate": -0.04359255761721244, "n": 727, "p": 0.15584415584415584, "test_id": "F3|shadow|fill_at_L|maker_stress_1.75c|kept|date"}, {"bh_q": 0.2909090909090909, "ci95": [-0.17415975247511534, -0.006257888574330658], "estimate": -0.0815617618452133, "n": 280, "p": 0.023976023976023976, "test_id": "F3|shadow|fill_at_L|maker_stress_1.75c|model_sel|date"}]

## Gate & verdict
- **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict=NO EDGE.
- F3 coverage gate (dates>=15 & settled legs>=23000): True.
- NBA|YES|band80_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NBA|YES|band90_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NBA|NO|band80_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NBA|NO|band90_96: deployable=False (score=True, bust=False), f3_roi_pass=False, edge=False.
- NHL|YES|band80_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NHL|YES|band90_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NHL|NO|band80_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.
- NHL|NO|band90_96: deployable=False (score=False, bust=False), f3_roi_pass=False, edge=False.

## Multiplicity
- Total tests=216, families={'hist_elevation_nba_translated_fair': 16, 'hist_bust_nba_translated_fair': 16, 'hist_score_nba_translated_fair': 32, 'hist_elevation_nba_consensus_main': 4, 'hist_bust_nba_consensus_main': 4, 'hist_score_nba_consensus_main': 8, 'hist_elevation_odds_hist_NBA': 2, 'hist_bust_odds_hist_NBA': 2, 'hist_score_odds_hist_NBA': 4, 'f3_elevation': 12, 'f3_bust': 12, 'f3_score': 24, 'f3_roi_taker': 24, 'f3_roi_maker': 56}, BH<=0.05=47, Holm<=0.05=13, min BH q=0.001998001998001998, min Holm p=0.003996003996003996.

## Limitations
- NBA F1/F2 high-band probability/bust evaluation uses fs_parlay_legs translated_main_fair zero-vig rows (not executable; no ROI claim). Real-vig consensus_main high-band YES rows are absent (n=0) and NO rows are sparse.
- NHL historical real-vig high-band rows (book_contract) are sparse; YES >=80% has <20 rows per fold.
- NBA pull label = starter-tier (prior min_mean>=28) with >=20% minutes cut in a |margin|>=15 game; NHL pull label = top-tier (prior TOI>=16) with >=25% TOI cut in a |margin|>=3 game. Outcome-based candidate labels, causal pregame predictors.
- NBA historical odds_hist alt lines rarely reach >=0.80; real-vig odds_hist panel is used for probability/calibration checks, not ROI gate.
- F3 zero-refit uses last-2025-26 player/team priors and Kalshi game-line rungs (50/50 rung spread/total; moneyline fav_mag for NHL); unmatched players/teams fall back to league medians.
- Shadow maker sim covers only F3 tickers present in shadow_quotes.db (Dec 8-21); fills evaluated with strict min side ask <= L and L+1c before tip.
- No raw uncalibrated model_p is used: p_cal is prior-season/full-history market-anchored logistic on B1 fair plus causal hazards; B1=fair.

## Artifacts / hygiene
- Script `fbq397_cos065_ot_blowout_minute_tail_hazards.py`; JSON `fbq397_cos065_ot_blowout_minute_tail_hazards.json`; report `fbq397_cos065_ot_blowout_minute_tail_hazards.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- No raw prediction dumps written or retained; no bets/APIs/secrets/live processes; no git commit/push; SQLite only via ?mode=ro.
