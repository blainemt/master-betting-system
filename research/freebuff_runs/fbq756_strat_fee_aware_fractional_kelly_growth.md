# FBQ-756: Fee-aware fractional Kelly from $10 toward $1M

Generated 2026-12-26T23:17:09Z. Runtime 69.82 s. Research only. Read-only inputs.

## Bottom line
- **Verdict:** NO EDGE. EDGE=False, DEPLOYABLE_FIX=False.
- F3 coverage gate: PASS (23 ET dates, 54141 model_p ticker-sides; selected panel 5541 positive-edge legs on 18 dates).
- Prior-trained fee-aware lower-bound gate admitted F1 0/16367, F2 0/26525, F3 0/5541 candidate legs.
- Strongest counterargument confirmed: with no real edge after vig+fee, abstention equals HOLD (zero bets, no growth) and risk reduction from abstaining is not a deployable growth fix.
- Feature discovery nuance: recalibrating the raw parent model improves OOS Brier/log-loss (24 BH-significant vs-parent rows), but the new variables add ~0 beyond recalibration (0 feature units pass incremental + market conditions) and no feature model beats the market.

## Guardrails
- translated_main_fair_used: 0
- real_vig_only_historical: NBA consensus_main, NCAAB book_game_contract
- f3_real_kalshi_two_sided: True
- exact_ceil_taker_fee: ceil(0.07*p*(1-p)*100)/100
- et_slate_date_from_utc: True
- nov28_29_excluded: True
- f3_coverage_gate: PASS
- odds_hist_readonly_uri: True
- maker_claim: none; diagnostic adverse-selection audit only
- no_live_actions: True

## Data audit
- Historical real-vig rows: 212116 before band/spread, 206936 in band/spread, positive-edge by season: {('NBA', '2023-24'): 14679, ('NBA', '2024-25'): 16367, ('NBA', '2025-26'): 15320, ('NCAAB', '2024-25'): 10987, ('NCAAB', '2025-26'): 11205}.
- F3 all-window coverage: tickers=27081, model_p_sides=54141, ET dates=23 (2026-12-03 00:00:00..2026-12-26 00:00:00); selected by sport={'NBA': 3322, 'NCAAB': 1059, 'NHL': 1160}.
- Maker adverse-selection audit (diagnostic only): {"bid": {"n_fill": 1260, "n_unfill": 8729, "E[y|fill]": 0.526984, "E[y|unfill]": 0.502578, "adverse_pp": 2.440651}, "bid+1c": {"n_fill": 6686, "n_unfill": 3303, "E[y|fill]": 0.502393, "E[y|unfill]": 0.512262, "adverse_pp": -0.986852}, "source": "fbq404_work/shadow_sim.parquet via maker_fill_simulator.standardize_shadow_cache", "note": "Fill-conditional adverse-selection audit only; no maker-priced ROI/EDGE claim."}

## SLQ-082 H1: fee-aware lower-bound abstention vs always-on sizing
### F1 (test legs=16367, dates=162, gate admitted=0)

| Policy | W_end | total stake | P/L | ROI (game CI / date CI) | maxDD | ruin | n bets |
|---|---:|---:|---:|---|---:|---:|---:|
| always_on | 0.7447 | 25.2553 | -9.2553 | -0.366469 ([-0.6481090651136928, -0.05641647174567977] / [-0.6713713920439492, -0.06891819949440925]) | 0.935082 | True | 43 |
| fee_aware_gate | 10.0 | 0.0 | 0.0 | None (None / None) | 0.0 | False | 0 |
- Paired gate minus always-on: ruin_reduction=1.0 CI=[1.0, 1.0] p=0.01199400299850075; maxdd_reduction=0.9350821007423519 CI=[0.9058248149126771, 0.9972383024169048] p=0.0009995002498750624; d_log_growth=0.01603303855117575 CI=[0.01431905872958527, 0.035146615808401394] p=0.00399800099950025.

### F2 (test legs=26525, dates=172, gate admitted=0)

| Policy | W_end | total stake | P/L | ROI (game CI / date CI) | maxDD | ruin | n bets |
|---|---:|---:|---:|---|---:|---:|---:|
| always_on | 0.0316 | 52.9684 | -9.9684 | -0.188196 ([-0.39179659103189984, 0.019437019148817895] / [-0.34852479280501397, -0.015048595954762106]) | 0.997411 | True | 89 |
| fee_aware_gate | 10.0 | 0.0 | 0.0 | None (None / None) | 0.0 | False | 0 |
- Paired gate minus always-on: ruin_reduction=1.0 CI=[0.0, 1.0] p=0.36281859070464767; maxdd_reduction=0.9974106811396803 CI=[0.8822683102347786, 0.9983720010000583] p=0.0009995002498750624; d_log_growth=0.03347871476307427 CI=[0.00917060872072343, 0.03653958882771684] p=0.0029985007496251873.

### F3 (test legs=5541, dates=18, gate admitted=0)

| Policy | W_end | total stake | P/L | ROI (game CI / date CI) | maxDD | ruin | n bets |
|---|---:|---:|---:|---|---:|---:|---:|
| always_on | 8.08 | 36.92 | -1.92 | -0.052004 ([-0.29864312435335955, 0.20021822149481716] / [-0.35138843218056265, 0.2549627730388044]) | 0.674963 | False | 87 |
| fee_aware_gate | 10.0 | 0.0 | 0.0 | None (None / None) | 0.0 | False | 0 |
- Paired gate minus always-on: ruin_reduction=0.0 CI=[0.0, 1.0] p=1.0; maxdd_reduction=0.6749633967789167 CI=[0.1548620123481124, 0.9225091563786009] p=0.0009995002498750624; d_log_growth=0.011844067803391232 CI=[-0.05342904275178469, 0.13827303728808552] p=0.7866066966516742.

### Gate calibration table (prior-trained lower bound on hit-ask minus fee)
| sport | p bin | n | mean raw edge | LB raw edge | LB fair edge |
|---|---|---:|---:|---:|---:|
| NBA | [0.0, 0.4) | 52 | 0.03957 | -0.07337 | -0.05312 |
| NBA | [0.4, 0.45) | 195 | -0.10407 | -0.15712 | -0.13222 |
| NBA | [0.45, 0.5) | 535 | -0.07064 | -0.10446 | -0.07703 |
| NBA | [0.5, 0.55) | 1607 | -0.0439 | -0.06417 | -0.03375 |
| NBA | [0.55, 0.6) | 2910 | -0.01945 | -0.03463 | -0.0016 |
| NBA | [0.6, 0.65) | 3140 | -0.02064 | -0.03524 | -0.00037 |
| NBA | [0.65, 0.7) | 2503 | -0.01317 | -0.02944 | 0.00698 |
| NBA | [0.7, 0.75) | 1685 | -0.03322 | -0.05302 | -0.01538 |
| NBA | [0.75, 0.8) | 983 | -0.01884 | -0.04466 | -0.00699 |
| NBA | [0.8, 0.85) | 503 | -0.03802 | -0.07496 | -0.03798 |
| NBA | [0.85, 0.9) | 281 | 0.04614 | -0.00151 | 0.03502 |
| NBA | [0.9, 1.0) | 285 | 0.02955 | -0.01792 | 0.01858 |

## SLQ-082 H2: weekly accumulated ticket vs daily fractional stakes
### F1 (weeks=25, dates=162)
- Daily point: W_end=2.893, stake=36.107, P/L=-7.107, granularity_dev=111.003, maxDD=0.792095, ruin=False, bets=63.
- Weekly point: W_end=0.1152, stake=26.8848, P/L=-9.8848, granularity_dev=16.1458, maxDD=0.993259, ruin=True, bets=2.
- Boot medians: daily W=2.559281 ruin=0.0 dev=109.647236; weekly W=0.273437 ruin=1.0 dev=34.614765.
  - d_W_end: point=-2.777798 CI=[-4.719333098500972, -1.600879974335431] p=0.001
  - ruin_reduction: point=-1.0 CI=[-1.0, -1.0] p=0.001
  - d_granularity_dev: point=-94.857179 CI=[-117.18383306344666, 63.27489096166608] p=0.078961
  - d_maxdd: point=0.201164 CI=[0.10419433890970943, 0.2863204113368625] p=0.001

### F2 (weeks=25, dates=172)
- Daily point: W_end=3.0758, stake=29.9242, P/L=-6.9242, granularity_dev=248.6313, maxDD=0.69242, ruin=False, bets=52.
- Weekly point: W_end=0.2814, stake=9.7186, P/L=-9.7186, granularity_dev=15.1718, maxDD=0.97186, ruin=True, bets=1.
- Boot medians: daily W=4.012688 ruin=0.0 dev=213.986091; weekly W=0.26839 ruin=1.0 dev=49.847995.
  - d_W_end: point=-2.794398 CI=[-7.99051238797607, -2.2148600351959558] p=0.001
  - ruin_reduction: point=-1.0 CI=[-1.0, -1.0] p=0.001
  - d_granularity_dev: point=-233.459475 CI=[-254.41792465111737, -10.582068898425545] p=0.048976
  - d_maxdd: point=0.27944 CI=[0.17834723532299224, 0.5337221022093352] p=0.001

### F3 (weeks=4, dates=18)
- Daily point: W_end=5.51, stake=14.49, P/L=-4.49, granularity_dev=22.655, maxDD=0.578424, ruin=False, bets=36.
- Weekly point: W_end=0.27, stake=49.73, P/L=-9.73, granularity_dev=30.7425, maxDD=0.99325, ruin=True, bets=2.
- Boot medians: daily W=6.23 ruin=0.0 dev=20.319715; weekly W=0.27 ruin=1.0 dev=9.813244.
  - d_W_end: point=-5.24 CI=[-22.08, -4.6499999999999995] p=0.001
  - ruin_reduction: point=-1.0 CI=[-1.0, -1.0] p=0.001
  - d_granularity_dev: point=8.0875 CI=[-19.3925, 8.087499999999991] p=0.458771
  - d_maxdd: point=0.414826 CI=[0.29038501560874086, 0.802388888888889] p=0.001

## GH-027 H1: game-count vs ticket-count scaling on parlay portfolios
### F1 (dates=162, ticket dates=135)
- Ticket-count point: W_end=1.4543, maxDD=0.854571, ruin=False, stake=18.5457, P/L=-8.5457, bets=61.
- Game-count point: W_end=1.4543, maxDD=0.854571, ruin=False, stake=18.5457, P/L=-8.5457, bets=61.
  - maxdd_reduction: point=0.0 CI=[-0.002427377712854292, 0.0028279279586124785] p=1.0
  - ruin_reduction: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_log_growth_per_date: point=0.0 CI=[-0.0002067015391366903, 0.00023499458155470138] p=1.0
  - d_W_end: point=0.0 CI=[-0.05723421879322782, 0.06480178996958345] p=1.0

### F2 (dates=172, ticket dates=169)
- Ticket-count point: W_end=2.605, maxDD=0.822365, ruin=False, stake=22.395, P/L=-7.395, bets=57.
- Game-count point: W_end=2.5239, maxDD=0.827894, ruin=False, stake=21.4761, P/L=-7.4761, bets=58.
  - maxdd_reduction: point=-0.005529 CI=[-0.13831699661355668, 0.08292322794697492] p=0.929535
  - ruin_reduction: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_log_growth_per_date: point=-0.000184 CI=[-0.0033970446147495205, 0.0006737943788712671] p=0.747626
  - d_W_end: point=-0.081081 CI=[-3.0827408630700432, 0.289058018441551] p=0.747626

### F3 (dates=18, ticket dates=18)
- Ticket-count point: W_end=5.7445, maxDD=0.743941, ruin=False, stake=23.2555, P/L=-4.2555, bets=109.
- Game-count point: W_end=7.9062, maxDD=0.73291, ruin=False, stake=24.0938, P/L=-2.0938, bets=110.
  - maxdd_reduction: point=0.011032 CI=[-0.14047700000000016, 0.11207529810412119] p=0.876562
  - ruin_reduction: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_log_growth_per_date: point=0.017745 CI=[-0.02462695292189187, 0.07342024913018814] p=0.971514
  - d_W_end: point=2.1617 CI=[-13.950184999999998, 39.51364749999998] p=0.971514

## GH-027 H2: parlay-to-singles switch at prior-trained threshold
### F1 (threshold W=10; train frac_dates_ge2=[(10, 0.5486111111111112), (20, 0.9930555555555556), (35, 1.0), (50, 1.0), (75, 1.0), (100, 1.0), (150, 1.0), (200, 1.0), (300, 1.0), (500, 1.0), (1000, 1.0)])
- Parlay-only point: W_end=0.7299, maxDD=0.927014, ruin=True, stake=21.2701, P/L=-9.2701, bets=59.
- Switch point: W_end=0.8976, maxDD=0.92175, ruin=True, stake=32.1024, P/L=-9.1024, bets=88, switched_frac=1.0.
- Boot: parlay median W=0.87733 ruin=0.955; switch median W=0.875166 ruin=0.9535 switched=1.0.
  - d_median_W_end: point=0.167779 CI=[0.698593497310296, 2.8254269720441094] p=0.001
  - d_log_growth_per_date: point=0.001277 CI=[-0.0019446020041826672, 0.0017948341688989635] p=0.997501
  - ruin_diff_switch_minus_parlay: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_maxdd: point=-0.005264 CI=[-0.026501809760497697, 0.03215590732630431] p=0.957521

### F2 (threshold W=20; train frac_dates_ge2=[(10, 0.3069620253164557), (20, 0.9841772151898734), (35, 1.0), (50, 1.0), (75, 1.0), (100, 1.0), (150, 1.0), (200, 1.0), (300, 1.0), (500, 1.0), (1000, 1.0)])
- Parlay-only point: W_end=0.7413, maxDD=0.928955, ruin=True, stake=17.2587, P/L=-9.2587, bets=42.
- Switch point: W_end=0.7413, maxDD=0.928955, ruin=True, stake=17.2587, P/L=-9.2587, bets=42, switched_frac=0.0.
- Boot: parlay median W=0.883427 ruin=0.93; switch median W=0.883191 ruin=0.9285 switched=0.06.
  - d_median_W_end: point=0.0 CI=[0.7127757497667733, 4.316794652038631] p=0.001
  - d_log_growth_per_date: point=0.0 CI=[-0.000278980432976141, 1.3336346780682528e-05] p=1.0
  - ruin_diff_switch_minus_parlay: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_maxdd: point=0.0 CI=[-0.003163859199351196, 0.0] p=1.0

### F3 (threshold W=20; train frac_dates_ge2=[(10, 0.23565573770491804), (20, 0.9713114754098361), (35, 1.0), (50, 1.0), (75, 1.0), (100, 1.0), (150, 1.0), (200, 1.0), (300, 1.0), (500, 1.0), (1000, 1.0)])
- Parlay-only point: W_end=10.8524, maxDD=0.653839, ruin=False, stake=20.1476, P/L=0.8524, bets=18.
- Switch point: W_end=10.1093, maxDD=0.697543, ruin=False, stake=20.8907, P/L=0.1093, bets=22, switched_frac=1.0.
- Boot: parlay median W=11.19275 ruin=0.0; switch median W=10.8284 ruin=0.0 switched=0.4475.
  - d_median_W_end: point=-0.7431 CI=[2.745052499999999, 48.72436749999996] p=0.001
  - d_log_growth_per_date: point=-0.003941 CI=[-0.04815128123055562, 0.018863771538860315] p=1.0
  - ruin_diff_switch_minus_parlay: point=0.0 CI=[0.0, 0.0] p=1.0
  - d_maxdd: point=0.043704 CI=[-0.19208722433297482, 0.16493540171155516] p=1.0

## Benchmarks (OOS Brier / log-loss)
| Fold | n | parent Brier | market Brier | feature Brier | parent logloss | market logloss | parent-market Brier (CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| F1 | 16367 | 0.269297 | 0.245263 | - | 0.744408 | 0.683525 | 0.024034 [0.021203967862630898, 0.026987474740605626] |
| F2 | 26525 | 0.26489 | 0.242863 | - | 0.730811 | 0.678157 | 0.022027 [0.019894541107825618, 0.024124729496958368] |
| F3 | 5541 | 0.192612 | 0.181644 | - | 0.572736 | 0.545816 | 0.010968 [0.00788186235958155, 0.013894546646419913] |

## Feature discovery (strict WF OOS, BH/Holm)
- Audits: odds_hist {'source': 'data/odds_hist.db prop_lines read-only URI ?mode=ro', 'raw_rows': 480387, 'consensus_rows': 88273, 'dates': 476, 'date_min': '2023-10-24', 'date_max': '2026-04-12', 'n_books_mean': 4.820375426234523, 'price_disp_mean': 0.011315349349649558, 'overround_mean': 0.0693948172220024, 'note': 'closing snapshot per book; real-vig devig fair; >=2 books; no writes'}; PBP {'n_team_games': 3162, 'n_games': 1581, 'by_season': {'2025-26': 2474, '2026-27': 688}, 'date_min': '2025-10-21', 'date_max': '2026-12-25', 'feature_cover_25_26': 0.986661277283751, 'feature_cover_26_27': 1.0, 'parse_note': 'team-game aggregates from summary JSON plays; rolling prior-5 lagged features'}.
- Formal tests: 96; incremental feature units passing (vs recalibrated parent, both clusters, both metrics, BH q<=0.05, and beating market): 0. Raw incremental vs-recal significant rows: 4.
| family | fold | feature | baseline | metric | cluster | delta | CI95 | p | BH q |
|---|---|---|---|---|---|---:|---|---:|---:|
| odds_hist | F1 | price_disp | vs_recal | brier | game_cluster | 8.9e-05 | [-0.0001599658481482686, 0.0003547207360719992] | 0.48076 | 0.591704 |
| odds_hist | F1 | price_disp | vs_recal | logloss | game_cluster | -6.4e-05 | [-0.0006096712138726751, 0.0005315067599651591] | 0.806597 | 0.870037 |
| odds_hist | F1 | price_disp | vs_recal | brier | date_cluster | 8.9e-05 | [-0.00016883697077851013, 0.00033989118731328575] | 0.505747 | 0.605327 |
| odds_hist | F1 | price_disp | vs_recal | logloss | date_cluster | -6.4e-05 | [-0.0006738850596058281, 0.0005085958105050279] | 0.821589 | 0.876362 |
| odds_hist | F1 | overround | vs_recal | brier | game_cluster | 7e-06 | [1.5014616611306304e-06, 1.3705738326873664e-05] | 0.015992 | 0.027415 |
| odds_hist | F1 | overround | vs_recal | logloss | game_cluster | 2.2e-05 | [8.537622095739503e-06, 3.620988317418647e-05] | 0.003998 | 0.008529 |
| odds_hist | F1 | overround | vs_recal | brier | date_cluster | 7e-06 | [1.7753942942803309e-06, 1.297850671529072e-05] | 0.015992 | 0.027415 |
| odds_hist | F1 | overround | vs_recal | logloss | date_cluster | 2.2e-05 | [9.697507044648823e-06, 3.449004573785905e-05] | 0.001 | 0.002399 |
| odds_hist | F2 | price_disp | vs_recal | brier | game_cluster | 5.5e-05 | [-9.364328082574841e-05, 0.00020105827994939046] | 0.462769 | 0.581943 |
| odds_hist | F2 | price_disp | vs_recal | logloss | game_cluster | 9.2e-05 | [-0.00023321430413728866, 0.0004104241443342653] | 0.594703 | 0.67966 |
| odds_hist | F2 | price_disp | vs_recal | brier | date_cluster | 5.5e-05 | [-9.606647779927311e-05, 0.00020963665492412974] | 0.466767 | 0.581943 |
| odds_hist | F2 | price_disp | vs_recal | logloss | date_cluster | 9.2e-05 | [-0.00023998896128338507, 0.0004366360461923174] | 0.583708 | 0.675132 |
| odds_hist | F2 | overround | vs_recal | brier | game_cluster | -1.2e-05 | [-9.037534861199371e-05, 6.209695276497906e-05] | 0.754623 | 0.832687 |
| odds_hist | F2 | overround | vs_recal | logloss | game_cluster | -7.5e-05 | [-0.00024095432054547903, 8.775394506072655e-05] | 0.364818 | 0.486423 |
| odds_hist | F2 | overround | vs_recal | brier | date_cluster | -1.2e-05 | [-9.401103286410023e-05, 6.699793774075089e-05] | 0.778611 | 0.849393 |
| odds_hist | F2 | overround | vs_recal | logloss | date_cluster | -7.5e-05 | [-0.00024747367444250326, 9.544023649935343e-05] | 0.430785 | 0.558856 |
| pbp | PB1_2025_26_chrono | oreb_rate5 | vs_recal | brier | game_cluster | -6.4e-05 | [-0.00018757183119414057, 6.19984409892346e-05] | 0.33983 | 0.459489 |
| pbp | PB1_2025_26_chrono | oreb_rate5 | vs_recal | logloss | game_cluster | -0.00018 | [-0.0004701586224889134, 0.0001162639152989798] | 0.23988 | 0.348916 |
| pbp | PB1_2025_26_chrono | oreb_rate5 | vs_recal | brier | date_cluster | -6.4e-05 | [-0.00018647888618900636, 5.265063107181359e-05] | 0.304848 | 0.430373 |
| pbp | PB1_2025_26_chrono | oreb_rate5 | vs_recal | logloss | date_cluster | -0.00018 | [-0.0004737359685408734, 9.456153881872814e-05] | 0.209895 | 0.309999 |
| pbp | PB1_2025_26_chrono | ast_rate5 | vs_recal | brier | game_cluster | 3.5e-05 | [-6.207126536030222e-05, 0.00013725572373649912] | 0.510745 | 0.605327 |
| pbp | PB1_2025_26_chrono | ast_rate5 | vs_recal | logloss | game_cluster | 0.000122 | [-0.0001123357597305322, 0.000366036049600456] | 0.337831 | 0.459489 |
| pbp | PB1_2025_26_chrono | ast_rate5 | vs_recal | brier | date_cluster | 3.5e-05 | [-7.1969679515095e-05, 0.00013421048403747368] | 0.504748 | 0.605327 |
| pbp | PB1_2025_26_chrono | ast_rate5 | vs_recal | logloss | date_cluster | 0.000122 | [-0.0001181155327857158, 0.0003565844807343232] | 0.324838 | 0.451948 |
| pbp | PB1_2025_26_chrono | three_share5 | vs_recal | brier | game_cluster | 0.0 | [-4.633035834439956e-06, 5.150829592285017e-06] | 0.911544 | 0.936532 |
| pbp | PB1_2025_26_chrono | three_share5 | vs_recal | logloss | game_cluster | -1e-06 | [-1.2628512545716293e-05, 1.045766308626934e-05] | 0.849575 | 0.896255 |
| pbp | PB1_2025_26_chrono | three_share5 | vs_recal | brier | date_cluster | 0.0 | [-4.74798515123433e-06, 5.070710341172346e-06] | 0.936532 | 0.936532 |
| pbp | PB1_2025_26_chrono | three_share5 | vs_recal | logloss | date_cluster | -1e-06 | [-1.3382456773801556e-05, 1.0722566019090266e-05] | 0.86057 | 0.897986 |
| pbp | PB1_2025_26_chrono | plays5 | vs_recal | brier | game_cluster | 6e-06 | [-2.589573099350612e-05, 3.955581094410508e-05] | 0.716642 | 0.799972 |
| pbp | PB1_2025_26_chrono | plays5 | vs_recal | logloss | game_cluster | -2e-06 | [-7.664261148237972e-05, 7.273869518033717e-05] | 0.934533 | 0.936532 |
| pbp | PB1_2025_26_chrono | plays5 | vs_recal | brier | date_cluster | 6e-06 | [-2.2046150278322886e-05, 3.635066364666902e-05] | 0.677661 | 0.765358 |
| pbp | PB1_2025_26_chrono | plays5 | vs_recal | logloss | date_cluster | -2e-06 | [-6.709922564901799e-05, 6.787458710025942e-05] | 0.931534 | 0.936532 |
| pbp | PB2_2025_26_to_F3 | oreb_rate5 | vs_recal | brier | game_cluster | 0.000305 | [0.00014432169009025782, 0.0004819490598605465] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | oreb_rate5 | vs_recal | logloss | game_cluster | 0.000818 | [0.0004113630872990328, 0.0012659545370266154] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | oreb_rate5 | vs_recal | brier | date_cluster | 0.000305 | [0.00012556543401214568, 0.0005164360835502328] | 0.002999 | 0.006694 |
| pbp | PB2_2025_26_to_F3 | oreb_rate5 | vs_recal | logloss | date_cluster | 0.000818 | [0.0003660921478831845, 0.0013528760405653473] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | ast_rate5 | vs_recal | brier | game_cluster | 8e-06 | [-1.3107116608421881e-05, 2.798210738412626e-05] | 0.389805 | 0.51262 |
| pbp | PB2_2025_26_to_F3 | ast_rate5 | vs_recal | logloss | game_cluster | 1.6e-05 | [-4.263854392791265e-05, 6.836293683370956e-05] | 0.535732 | 0.627199 |
| pbp | PB2_2025_26_to_F3 | ast_rate5 | vs_recal | brier | date_cluster | 8e-06 | [-6.448328432421091e-06, 2.3499870171920586e-05] | 0.262869 | 0.376647 |
| pbp | PB2_2025_26_to_F3 | ast_rate5 | vs_recal | logloss | date_cluster | 1.6e-05 | [-2.6331588933495364e-05, 5.415754346457155e-05] | 0.438781 | 0.561639 |
| pbp | PB2_2025_26_to_F3 | three_share5 | vs_recal | brier | game_cluster | 3.9e-05 | [2.579731213451898e-05, 5.277075115453494e-05] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | three_share5 | vs_recal | logloss | game_cluster | 9.5e-05 | [6.041849969737683e-05, 0.00012861050927252604] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | three_share5 | vs_recal | brier | date_cluster | 3.9e-05 | [2.412234650677733e-05, 5.432133745816959e-05] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | three_share5 | vs_recal | logloss | date_cluster | 9.5e-05 | [5.763908143251802e-05, 0.00013214516293431636] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | plays5 | vs_recal | brier | game_cluster | -5.3e-05 | [-8.173810672556976e-05, -2.511363083319792e-05] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | plays5 | vs_recal | logloss | game_cluster | -0.000142 | [-0.00022308025390695586, -6.897925522526707e-05] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | plays5 | vs_recal | brier | date_cluster | -5.3e-05 | [-9.345377024418326e-05, -1.9172582385929296e-05] | 0.001 | 0.002399 |
| pbp | PB2_2025_26_to_F3 | plays5 | vs_recal | logloss | date_cluster | -0.000142 | [-0.0002441896313675314, -5.879050308189123e-05] | 0.001 | 0.002399 |

## Policy multiplicity tests (BH/Holm within hypothesis family)
| family | fold | comparison | metric | delta | CI95 | p | BH q |
|---|---|---|---|---:|---|---:|---:|
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | ruin_reduction | 1.0 | [1.0, 1.0] | 0.011994 | 0.017991 |
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.935082 | [0.9058248149126771, 0.9972383024169048] | 0.001 | 0.002999 |
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.016033 | [0.01431905872958527, 0.035146615808401394] | 0.003998 | 0.007196 |
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | ruin_reduction | 1.0 | [1.0, 1.0] | 0.011994 | 0.017991 |
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.935082 | [0.9058248149126771, 0.9972383024169048] | 0.001 | 0.002999 |
| SLQ082_H1 | F1 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.016033 | [0.01431905872958527, 0.035146615808401394] | 0.003998 | 0.007196 |
| SLQ082_H2 | F1 | weekly_minus_daily_f0.25 | d_W_end | -2.777798 | [-4.719333098500972, -1.600879974335431] | 0.001 | 0.001499 |
| SLQ082_H2 | F1 | weekly_minus_daily_f0.25 | ruin_reduction | -1.0 | [-1.0, -1.0] | 0.001 | 0.001499 |
| SLQ082_H2 | F1 | weekly_minus_daily_f0.25 | d_granularity_dev | -94.857179 | [-117.18383306344666, 63.27489096166608] | 0.078961 | 0.088831 |
| GH027_H1 | F1 | gamecount_minus_ticketcount_f0.25 | maxdd_reduction | 0.0 | [-0.002427377712854292, 0.0028279279586124785] | 1.0 | 1.0 |
| GH027_H1 | F1 | gamecount_minus_ticketcount_f0.25 | ruin_reduction | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |
| GH027_H1 | F1 | gamecount_minus_ticketcount_f0.25 | d_log_growth_per_date | 0.0 | [-0.0002067015391366903, 0.00023499458155470138] | 1.0 | 1.0 |
| GH027_H2 | F1 | switch_minus_parlay_f0.25 | d_median_W_end | 0.167779 | [0.698593497310296, 2.8254269720441094] | 0.001 | 0.002999 |
| GH027_H2 | F1 | switch_minus_parlay_f0.25 | d_log_growth_per_date | 0.001277 | [-0.0019446020041826672, 0.0017948341688989635] | 0.997501 | 1.0 |
| GH027_H2 | F1 | switch_minus_parlay_f0.25 | ruin_diff_switch_minus_parlay | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | ruin_reduction | 1.0 | [0.0, 1.0] | 0.362819 | 0.466481 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.997411 | [0.8822683102347786, 0.9983720010000583] | 0.001 | 0.002999 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.033479 | [0.00917060872072343, 0.03653958882771684] | 0.002999 | 0.006747 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | ruin_reduction | 1.0 | [0.0, 1.0] | 0.362819 | 0.466481 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.997411 | [0.8822683102347786, 0.9983720010000583] | 0.001 | 0.002999 |
| SLQ082_H1 | F2 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.033479 | [0.00917060872072343, 0.03653958882771684] | 0.002999 | 0.006747 |
| SLQ082_H2 | F2 | weekly_minus_daily_f0.25 | d_W_end | -2.794398 | [-7.99051238797607, -2.2148600351959558] | 0.001 | 0.001499 |
| SLQ082_H2 | F2 | weekly_minus_daily_f0.25 | ruin_reduction | -1.0 | [-1.0, -1.0] | 0.001 | 0.001499 |
| SLQ082_H2 | F2 | weekly_minus_daily_f0.25 | d_granularity_dev | -233.459475 | [-254.41792465111737, -10.582068898425545] | 0.048976 | 0.062969 |
| GH027_H1 | F2 | gamecount_minus_ticketcount_f0.25 | maxdd_reduction | -0.005529 | [-0.13831699661355668, 0.08292322794697492] | 0.929535 | 1.0 |
| GH027_H1 | F2 | gamecount_minus_ticketcount_f0.25 | ruin_reduction | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |
| GH027_H1 | F2 | gamecount_minus_ticketcount_f0.25 | d_log_growth_per_date | -0.000184 | [-0.0033970446147495205, 0.0006737943788712671] | 0.747626 | 1.0 |
| GH027_H2 | F2 | switch_minus_parlay_f0.25 | d_median_W_end | 0.0 | [0.7127757497667733, 4.316794652038631] | 0.001 | 0.002999 |
| GH027_H2 | F2 | switch_minus_parlay_f0.25 | d_log_growth_per_date | 0.0 | [-0.000278980432976141, 1.3336346780682528e-05] | 1.0 | 1.0 |
| GH027_H2 | F2 | switch_minus_parlay_f0.25 | ruin_diff_switch_minus_parlay | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | ruin_reduction | 0.0 | [0.0, 1.0] | 1.0 | 1.0 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.674963 | [0.1548620123481124, 0.9225091563786009] | 0.001 | 0.002999 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.011844 | [-0.05342904275178469, 0.13827303728808552] | 0.786607 | 0.884933 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | ruin_reduction | 0.0 | [0.0, 1.0] | 1.0 | 1.0 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | maxdd_reduction | 0.674963 | [0.1548620123481124, 0.9225091563786009] | 0.001 | 0.002999 |
| SLQ082_H1 | F3 | gate_minus_alwayson_f0.25 | d_log_growth_per_date | 0.011844 | [-0.05342904275178469, 0.13827303728808552] | 0.786607 | 0.884933 |
| SLQ082_H2 | F3 | weekly_minus_daily_f0.25 | d_W_end | -5.24 | [-22.08, -4.6499999999999995] | 0.001 | 0.001499 |
| SLQ082_H2 | F3 | weekly_minus_daily_f0.25 | ruin_reduction | -1.0 | [-1.0, -1.0] | 0.001 | 0.001499 |
| SLQ082_H2 | F3 | weekly_minus_daily_f0.25 | d_granularity_dev | 8.0875 | [-19.3925, 8.087499999999991] | 0.458771 | 0.458771 |
| GH027_H1 | F3 | gamecount_minus_ticketcount_f0.25 | maxdd_reduction | 0.011032 | [-0.14047700000000016, 0.11207529810412119] | 0.876562 | 1.0 |
| GH027_H1 | F3 | gamecount_minus_ticketcount_f0.25 | ruin_reduction | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |
| GH027_H1 | F3 | gamecount_minus_ticketcount_f0.25 | d_log_growth_per_date | 0.017745 | [-0.02462695292189187, 0.07342024913018814] | 0.971514 | 1.0 |
| GH027_H2 | F3 | switch_minus_parlay_f0.25 | d_median_W_end | -0.7431 | [2.745052499999999, 48.72436749999996] | 0.001 | 0.002999 |
| GH027_H2 | F3 | switch_minus_parlay_f0.25 | d_log_growth_per_date | -0.003941 | [-0.04815128123055562, 0.018863771538860315] | 1.0 | 1.0 |
| GH027_H2 | F3 | switch_minus_parlay_f0.25 | ruin_diff_switch_minus_parlay | 0.0 | [0.0, 0.0] | 1.0 | 1.0 |

## Artifacts
- Script: `fbq756_strat_fee_aware_fractional_kelly_growth.py`
- Metrics: `fbq756_strat_fee_aware_fractional_kelly_growth.json`
- OOS predictions: `fbq756_strat_fee_aware_fractional_kelly_growth_preds.csv` (48433 rows)
- Report: `fbq756_strat_fee_aware_fractional_kelly_growth.md`
