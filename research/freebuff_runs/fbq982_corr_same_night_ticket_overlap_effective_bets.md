# FBQ-982 — Same-night ticket overlap: effective number of independent bets in Blaine's real portfolio

**Verdict: DEPLOYABLE FIX** | EDGE=False | DEPLOYABLE_FIX=True | Confidence: high on same-night overlap concentration and sizing-cap process result; high against any positive fee-adjusted F3 ROI; moderate on exact effective-bet ratio generalization beyond the observed portfolio

- **Generated:** 2026-12-31T03:48:17.951346+00:00 (research only; no bets, no API calls, no SQLite, no DB writes, no live files touched).
- **Strongest counterargument first:** Shared games do not imply shared outcomes: the real tickets mostly share team/game exposure while their exact legs differ, and only 13 complete real tickets won, so binary ticket-win correlation is weakly identified. Capping same-night exposure also cuts upside reach toward the FBQ-946 1M-dollar target, and the market already charges a correlation premium inside combo prices, so this is a risk-process finding, not a positive-ROI claim.

## 1. Data audit and preregistered primary test
- Real portfolio legs: `research/claude_handoff/real_ticket_legs_export.csv` (rows=24798; platforms={'kalshi': 24253, 'dabble': 545}); brief-referenced path `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` is absent locally, so the verified handoff export with the same schema is used and the path discrepancy is reported. Kalshi leg rows=24253, tickets=681, bad-ts rows=72. Leg results={'hit': 20548, 'miss': 3786, 'nan': 230, 'void': 169, 'unfinalized': 65}.
- Combos ledger `data/real_kalshi_combos.jsonl` read-only: lines=2881, row categories={'fill': 305, 'settlement_grade': 1027, 'other': 41, 'order_or_quote': 415, 'leg_grades': 1093}, unique KX ids=697, tickets matched=681, tickets with stake=681, with max_payout=394, with pnl=679.
- Primary portfolio frame: complete settled Kalshi tickets (all legs hit/miss) in window slate_date<= 2026-12-27, Nov 28-29 excluded: tickets=465, nights=64, date range=['2026-09-23', '2026-12-27'], shared-leg nights=42/54 (0.7777777777777778).
- Preregistered P1: per multi-ticket ET night, ticket x unique-leg cosine similarity matrix S; N_eff = N^2 / sum_ij S_ij^2; R=N_eff/N (R=1 if no shared legs). Primary = equal-weight mean R < 1 across nights.

## 2. Leg overlap matrix and effective number of independent bets
- **Primary result:** mean R = **0.7070984915905244** over n=54 multi-ticket nights (median 0.6938741950857075, range [0.22560794620248067, 1.0000000000000002]); 95% ET-night bootstrap CI [0.6414240233451888, 0.7706677849764185]; one-sided p=1.047954572381223e-12 (bootstrap p for mean>=1: 0.0004997501249375312). Mean tickets per night=8.425925925925926, median N_eff=3.8725081708544282, median shared-leg entry share=0.3009798728813559.
- Effective games: median N_eff_games/N = 0.29663216800260883; median stake-weighted independent legs = 0.13876247472765924; mean max single-game stake share = 0.8747260241077112; fraction of multi-ticket nights with >=1 shared leg = 0.7777777777777778.
- Chronological replication halves:

| half | nights | mean R | 95% boot CI | p(R<1) | date range |
|---|---:|---:|---|---:|---|
| first_half | 27 | 0.7312 | [0.6486315877543434, 0.809790933629113] | 3.9118834033744767e-07 | ['2026-09-27', '2026-11-15'] |
| second_half | 27 | 0.6830 | [0.5889208671617459, 0.7816103244675525] | 4.3348468744476493e-07 | ['2026-11-20', '2026-12-27'] |

- Sensitivity with night = ET placement date: n=54 nights, mean R=0.7145519877445137, median=0.7044471336486016, CI=[0.6533188511503774, 0.773852748031419], shared-leg fraction=0.7592592592592593.
- Selected per-night overlap rows (first 12 of table, full list in JSON):

| night | N tickets | N_eff | R | shared legs | shared-leg share | max game share |
|---|---:|---:|---:|---:|---:|---:|
| 2026-09-27 | 2 | 1.20 | 0.600 | 6 | 0.400 | 1.000 |
| 2026-10-04 | 5 | 3.38 | 0.676 | 12 | 0.297 | 1.000 |
| 2026-10-10 | 4 | 3.76 | 0.939 | 10 | 0.164 | 1.000 |
| 2026-10-11 | 3 | 1.55 | 0.518 | 10 | 0.500 | 1.000 |
| 2026-10-16 | 5 | 2.34 | 0.467 | 34 | 0.512 | 0.798 |
| 2026-10-17 | 4 | 3.60 | 0.901 | 9 | 0.141 | 1.000 |
| 2026-10-18 | 9 | 6.26 | 0.695 | 22 | 0.305 | 1.000 |
| 2026-10-21 | 11 | 9.08 | 0.825 | 44 | 0.228 | 0.760 |
| 2026-10-22 | 2 | 2.00 | 1.000 | 0 | 0.000 | 1.000 |
| 2026-10-23 | 6 | 5.14 | 0.857 | 19 | 0.162 | 0.657 |
| 2026-10-24 | 2 | 2.00 | 1.000 | 0 | 0.000 | 1.000 |
| 2026-10-25 | 4 | 3.79 | 0.948 | 5 | 0.071 | 1.000 |

## 3. Outcome correlation across tickets and legs
- Ticket-pair leg-hit-fraction correlation (within-night pairs): shared-leg pairs corr=0.606186833984803 (n=1361) vs non-shared pairs corr=0.20704314811793537 (n=1495); difference=0.39914368586686766, 95% night-bootstrap CI=[0.19572449642243686, 0.5877231077272017], p=0.001998001998001998. Shared-game vs non-shared-game pairs: 0.43883700859067676 vs 0.10277529744070416 (diff 0.33606171114997263). Binary won phi (descriptive, pairs with both won=5): shared-leg 0.12064049017255402 vs non-shared 0.05548917185150701.
- F3 leg residual same-game correlation=-0.006856441178698574 (CI [-0.008151012534627654, -0.005903063361993771]) vs different-game=9.022115875389998e-07 (CI [-1.997566524185249e-06, 4.018695124314292e-06]); same-minus-diff=-0.006857343390286113, diff CI=[-0.008151595460244878, -0.00590305530129561], p_boot=0.001998001998001998 over 22 dates/60654 legs.
- Historical NBA consensus_main leg residual same-game corr=-0.008667464940123831 vs different-game=-4.634507969433335e-15; diff=-0.008667464940119196, diff CI=[-0.008736400049379906, -0.00859865598626062], p_boot=0.001998001998001998 over 476 dates/147881 legs.

## 4. Simulated drawdown and sizing adjustment rule (DEPLOYABLE FIX cap)
- Simulation: 465 settled complete tickets over 64 nights, W0=100.0 units, B=1500 Monte Carlo draws; leg probabilities strict chronological sport-smoothed prior; same-game stress rho=0.0 (measured same-game residual correlation is slightly negative, so the copula rho is clipped to 0 and OVERLAP_GAME equals OVERLAP). Models: INDEP (independent ticket wins), OVERLAP (shared-leg same draw), OVERLAP_GAME (copula stress), OVERLAP_CAP (stakes scaled by psi=N_eff/N).

| model | mean terminal P&L | mean maxDD | p95 maxDD | p99 maxDD | ruin P (bank<=50% W0) |
|---|---:|---:|---:|---:|---:|
| INDEP | 1672.67 | 569.99 | 928.23 | 1125.82 | 0.9953 |
| OVERLAP | 1653.97 | 600.93 | 1037.41 | 1163.82 | 0.9933 |
| OVERLAP_GAME | 1653.97 | 600.93 | 1037.41 | 1163.82 | 0.9933 |
| OVERLAP_CAP | 2156.49 | 340.15 | 551.22 | 661.30 | 0.9553 |

- Night-bootstrap (B=150): overlap p95 maxDD > independent in 0.9866666666666667 of resamples; cap p95 maxDD < overlap in 1.0; cap closer to independent in 0.0; ratio overlap/indep=1.1176282309909031, cap/indep=0.5938430680178721.
- Cap scaling grid lambda*psi p95 maxDD: {"0.25": 105.23649042086943, "0.5": 216.29395609412222, "0.75": 370.0535684005645, "1.0": 551.2201599638097}; independent p95 maxDD=928.2252999999998; overlap p95 maxDD=1037.4108. The full psi=N_eff/N cap is conservative and lands below the independent level; lambda around the grid midpoint can match it if a smaller cut is preferred.
- Realized actual track (combos pnl): tickets=465, won=12, total pnl=$-571.0789000000001, total stake=$1276.7518, max drawdown=$1027.4296000000004.
- **Deployable cap rule:** pre-bet nightly cap: compute N_eff = N^2 / sum_ij S_ij^2 from planned ticket leg sets; scale every ticket stake in the night by psi = clip(N_eff/N, 0.05, 1.0), equivalently cap nightly total stake at psi x planned stake (or f_ticket x N_eff x bankroll when base unit is one ticket at fraction f_ticket); also cap any single game at 1/N_eff of nightly stake
- Observed psi = N_eff/N on multi-ticket nights: median=0.6938741950857075, IQR=[0.5159699761248013, 0.9622095656564191]; halves=[{'half': 'first_half', 'n_nights': 27, 'median_psi': 0.6951048732386187}, {'half': 'second_half', 'n_nights': 27, 'median_psi': 0.6828665357537359}]; lookup by shared-leg share=[{'shared_leg_share_bucket': 'no_shared_legs', 'n_nights': 12, 'median_psi': 1.0, 'mean_psi': 1.0}, {'shared_leg_share_bucket': '0-25pct_shared', 'n_nights': 12, 'median_psi': 0.855372086174678, 'mean_psi': 0.8547858578543458}, {'shared_leg_share_bucket': '25-50pct_shared', 'n_nights': 14, 'median_psi': 0.6660574122133698, 'mean_psi': 0.6531603076158072}, {'shared_leg_share_bucket': '>50pct_shared', 'n_nights': 16, 'median_psi': 0.4584541050018238, 'mean_psi': 0.42385274656342903}]; validation={'cap_p95dd_ratio_vs_indep': 0.5938430680178721, 'overlap_p95dd_ratio_vs_indep': 1.1176282309909031, 'frac_cap_closer_to_indep': 0.0}.

## 5. Dec-2026 F3 secondary execution check (real Kalshi asks, Design B)
- Coverage gate: quote_time_log files=652, rows=3829532; results lines=38257, settled tickers=37723, matched tickers=31651; valid legs=60654, ET dates=22; gate 15+ dates=True, 23k+ legs=True -> PASS=True. translated_main_fair rows used=0.
- F3 panel provenance: research/freebuff_runs/fbq880_work/f3_panel.parquet cross-checked against research/freebuff_runs/fbq917_work/f3_panel.parquet (equal fractions {'ask': 1.0, 'hit': 1.0, 'spread': 1.0}); sports={'NBA': 31199, 'NCAAB': 24349, 'NHL': 5106}, mean ask=0.5304049197085106, mean mid=0.5205018630263462, hit mean=0.5207570811488113, mean fee=0.014373495565008079, all-valid fee ROI=-0.08770813251135787.
- F3 overlap joint model (Design B; features same_night_game_leg_share, same_night_player_leg_count, same_night_team_leg_count), OOS n=48945 dates=18 games=738:
  - vs Kalshi mid: Brier model=0.13324 vs mid=0.13325 (delta=-0.000011, p_date=0.4887974679869507, p_game=0.572229138892815, CI_date=[-4.01773003242032e-05, 2.002796854506216e-05]); log-loss model=0.42618 vs mid=0.42619 (delta=-0.000011, p_date=0.8405012031612408, p_game=0.8987620316127849); fold Brier deltas={'1': 4.97950168412702e-06, '2': -1.470984329243549e-05, '3': -2.5897680740123298e-05}.
  - vs calibrated mid baseline: dBrier=0.000000 (p_date=0.002435514909933514), dLogLoss=-0.000000 (p_date=0.860291659442186); fold dLL={'1': -3.0399287547341975e-07, '2': 1.1772277866919663e-06, '3': -6.315575290547436e-07}.
- F3 ROI cells (exact ceil taker fee, spread<=0.05):

| cell | n | dates | games | mean ask | ROI cap-wt | ROI eq-wt | ROI date CI | ROI game CI | p_roi |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| F3_overlap_joint_selected_ev_pos | 0 | 0 | 0 | None | None | None | [None, None] | [None, None] | None |
| F3_overlap_joint_top_decile_edge | 4895 | 17 | 623 | 0.8926026557711951 | -0.01997175345839068 | -0.020454640250288432 | [-0.027760463161777327, -0.01108677274235032] | [-0.03145629591512394, -0.009445573218318432] | 1.0 |
| F3_all_valid_legs | 48945 | 18 | 738 | 0.5310630299315557 | -0.044014509825219164 | -0.08639438020158235 | [-0.04586891619147114, -0.04233763603628163] | [-0.04484457657926806, -0.0432340569689846] | 1.0 |

- Price-matched placebo: selected n=0, placebo n=0, ROI sel=None, placebo=None, diff=None, CI=[None, None], p=None.
- Frozen evaluator: ran=True, frozen_rc=0, blind_rc=0, metrics={'n': 48945, 'hit_rate': 0.5214832975789151, 'brier': 0.13324148399744143, 'log_loss': 0.4261831741028715, 'brier_model': 0.13324148399744143, 'brier_market': 0.133373472264787, 'brier_skill_vs_market': 0.0009896140897008854, 'ece_10bin': 0.006156979438308219, 'roi_pre_fee': -0.018038786006013958, 'roi_post_fee': -0.044014509825219164, 'p_value_roi_post_fee_le0': 1.0}, blind_result={'result': 'PROMOTE_OK', 'n_recomputed': 48945, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 48945, 'claimed': 48945.0, 'units': 'count', 'recomputed': 48945, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'hit_rate', 'metric': 'hit_rate', 'claimed_raw': 0.5214832975789151, 'claimed': 0.5214832975789151, 'units': 'fraction', 'recomputed': 0.5214832975789151, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier_model', 'metric': 'brier_model', 'claimed_raw': 0.13324148399744143, 'claimed': 0.13324148399744143, 'units': 'fraction', 'recomputed': 0.13324148399744143, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier_market', 'metric': 'brier_market', 'claimed_raw': 0.133373472264787, 'claimed': 0.133373472264787, 'units': 'fraction', 'recomputed': 0.133373472264787, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.4261831741028715, 'claimed': 0.4261831741028715, 'units': 'fraction', 'recomputed': 0.4261831741028715, 'diff': 0.0, 'status': 'MATCH'}], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: test)"]}, temp_deleted=True.
- B1_market_close comparator: INCONCLUSIVE: no consensus closing baseline for Dec-2026 Kalshi leg panel (same as parent FBQ-946/947).

## 6. Mandatory autonomous feature discovery (strict WF OOS, all tested cells in BH/Holm)
- Sources: {"hist_fatigue_index": "fs_parlay_legs f_b2b,f_three_in_four,f_travel", "hist_form_gap": "fs_parlay_legs consensus_main f_mean,f_sd,line", "hist_minutes_tail_ratio": "fs_parlay_legs f_pct_min20,f_pct_min24", "mkt_log_volume": "f3 panel volume", "mkt_mid_model_gap": "f3 panel fbq880 model_p,mid", "mkt_spread_over_mid": "f3 panel spread,mid", "odds_book_count": "prop_lines book,player,market,line,slate_date_et", "odds_book_dispersion": "prop_lines sport=basketball_nba over_fair_novig,player,market,line,slate_date_et", "odds_fair_move": "prop_lines snapshot_ts,over_fair_novig,player,market,line,slate_date_et", "odds_vig_median": "prop_lines vig,player,market,line,slate_date_et", "pbp_nba_gap": "pbp/nba_player_box.parquet minutes_gap_vs_box,player_name,slate_date_et", "pbp_nba_q4_share": "pbp/nba_player_box.parquet q4_minutes,minutes_box,player_name,slate_date_et", "pbp_nba_usage": "pbp/nba_player_box.parquet usage_proxy_per_min,player_name,slate_date_et", "same_night_game_leg_share": "f3 panel slate_date,game_key,ticker (pre-tip quoted leg universe)", "same_night_player_leg_count": "f3 panel slate_date,player_n,ticker", "same_night_team_leg_count": "f3 panel slate_date,team,ticker", "sched_opp_rest_diff": "batch19 nba_games/nhl_games date,home,away", "sched_team_b2b": "batch19 nba_games/nhl_games date,home,away", "sched_team_rest_days": "batch19 nba_games/nhl_games date,home,away"}
- PBP coverage warning: research/feature_mart/pbp nba_player_box covers 2026-12-20..2026-12-26 only; strict date-expanding WF has few OOS dates and NBA rows only.

| candidate | panel | n | dates | dBrier vs base | p_brier_date | dLogLoss vs base | p_ll_date | fold dLL (test_against base) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| F3_same_night_game_leg_share | f3_candidates | 48945 | 18 | 1.12299286306008e-08 | 0.23548357479761553 | 1.081393455858394e-08 | 0.8967085060104212 | {'1': 7.145585669467537e-09, '2': 3.6598845170353387e-07, '3': -2.1086966506257108e-07} |
| F3_same_night_player_leg_count | f3_candidates | 48945 | 18 | 5.5342855046205937e-08 | 0.09205580501874319 | -2.762622021296159e-07 | 0.39624139749520276 | {'1': -6.23060784328311e-07, '2': 8.773271534033292e-07, '3': -6.315702028360507e-07} |
| F3_same_night_team_leg_count | f3_candidates | 48945 | 18 | 4.9889962604159915e-08 | 0.14480083390682907 | -2.109927224221266e-07 | 0.5345299907143631 | {'1': -6.136803039644915e-07, '2': 1.1899247471906653e-06, '3': -6.625869546934127e-07} |
| F3_mkt_spread_over_mid | f3_candidates | 48945 | 18 | 2.297995425251104e-05 | 0.1395349590956647 | 0.0001388182647618582 | 0.09026676826073435 | {'1': 0.0003087418941357383, '2': 6.0922979517541436e-05, '3': 3.2557193882936024e-06} |
| F3_mkt_mid_model_gap | f3_candidates | 44261 | 18 | 1.3735804970880437e-05 | 0.20523379896331262 | 3.363338598371022e-05 | 0.16622409318329934 | {'1': 6.85954696639102e-06, '2': 0.0001142786267523292, '3': 1.593798371660776e-05} |
| F3_mkt_log_volume | f3_candidates | 48945 | 18 | 1.1843583035992936e-08 | 0.16286935693573584 | -3.952253089076478e-09 | 0.9731110388603668 | {'1': 6.528031945923807e-08, '2': -7.625202052305389e-08, '3': -3.3411392340338586e-08} |
| F3_sched_team_rest_days | f3_candidates | 31181 | 16 | 8.738137942144296e-08 | 0.15428617470125455 | 4.2749751464257573e-07 | 0.4022570293608757 | {'1': 1.5063344437981263e-06, '2': -3.397238248965599e-08, '3': -1.911357973245125e-07} |
| F3_sched_team_b2b | f3_candidates | 31181 | 16 | 1.4135744909256235e-08 | 0.17857637537357993 | -2.6043858322487627e-08 | 0.8076650801928931 | {'1': -1.3984197907346555e-08, '2': -9.047381333445301e-08, '3': -1.4683085505567428e-09} |
| F3_sched_opp_rest_diff | f3_candidates | 28283 | 15 | 4.925064134907594e-10 | 0.9598239616491533 | -3.32513449914996e-07 | 0.21535996080595116 | {'1': -1.4791262119051426e-08, '2': 1.1843690531152162e-07, '3': -9.631909125400856e-07} |
| PBP_pbp_nba_q4_share | pbp_candidates | 5645 | 3 | 7.681634887480945e-07 | 0.2924072530523823 | 3.436327299769606e-06 | 0.30894048118461026 | {'19': 3.1701015608090436e-06, '20': 8.044114458570864e-06, '21': 2.075137687521504e-07} |
| PBP_pbp_nba_gap | pbp_candidates | 5645 | 3 | 1.1449603238792152e-07 | 0.11369247483347403 | 6.721856543425265e-07 | 0.14674582505671943 | {'19': -1.6549591102194372e-07, '20': 9.284722097182972e-07, '21': 9.191156041353601e-07} |
| PBP_pbp_nba_usage | pbp_candidates | 5624 | 3 | 1.0668134181592429e-07 | 0.2371922700066038 | -5.826389109584848e-08 | 0.829311084889061 | {'19': 5.553662040954006e-07, '20': -4.7172352114996417e-07, '21': -6.908522987096688e-08} |
| HIST_hist_form_gap | hist_candidates | 98100 | 323 | -5.837214352927524e-10 | 0.7609579076277628 | 1.0903056251248799e-09 | 0.811824605507935 | {'1': 8.503917833545106e-12, '2': 2.2309186331392905e-09} |
| HIST_hist_minutes_tail_ratio | hist_candidates | 98100 | 323 | 3.040179068732882e-14 | 0.9757654512726529 | -1.5931556108329569e-15 | 0.9987298328105455 | {'1': -1.1943722429425488e-13, '2': 1.2265741337209818e-13} |
| HIST_hist_fatigue_index | hist_candidates | 98458 | 323 | 4.777173184289071e-13 | 0.6331755379285064 | -5.41902193883373e-13 | 0.8476817725812474 | {'1': -2.258886792803427e-12, '2': 1.2666787888539387e-12} |
| HIST_odds_book_dispersion | hist_candidates | 90084 | 323 | 4.2923256382402014e-20 | 0.999999965778776 | 3.6556980671310895e-19 | 0.9999997085438687 | {'1': 1.4659845698764894e-20, '2': 7.380653317168016e-19} |
| HIST_odds_vig_median | hist_candidates | 98458 | 323 | 1.5167639323409908e-11 | 0.003490102833884978 | -1.7518973462872344e-11 | 0.5944610588237405 | {'1': -9.046000013393739e-11, '2': 5.93132554235125e-11} |
| HIST_odds_book_count | hist_candidates | 98458 | 323 | 3.800952288387566e-12 | 0.041291845492633525 | -7.312161404831005e-12 | 0.45737991493365093 | {'1': -3.0253170229903684e-11, '2': 1.685268684828205e-11} |
| HIST_odds_fair_move | hist_candidates | 98458 | 323 | 2.59247686010306e-15 | 0.9979331104117926 | 3.3385581208153156e-16 | 0.9997338283418952 | {'1': -5.904487925665799e-15, '2': 6.9049979498530056e-15} |

## 7. Multiplicity
- Global ledger: formal tests=94 (with p=93); BH q<=0.05: 11; Holm<=0.05: 4; min BH q=0.0; min Holm p=0.0. All invented candidates and primary/secondary cells are in the ledger.

## 8. Decision, limitations and next branches
- **Decision: DEPLOYABLE FIX.** Gate detail: {"primary_roi_cap_wt": null, "n_bets_selected": 0, "est_dates_selected": 0, "ci_lower_both_gt0": false, "bh_q_le_0_05": false, "holm_le_0_05": false, "beats_kalshi_mid_brier_and_logloss_point": true, "beats_kalshi_mid_brier_and_logloss_sig": false, "beats_price_matched_placebo": false, "EDGE": false, "P1_primary_ci_upper_lt1": true, "P1_both_halves_ci_upper_lt1": true, "P1_shared_leg_nights_frac_gt_0_5": true, "P3_drawdown_overlap_gt_indep_and_cap_reduces": true, "DEPLOYABLE_FIX": true}
- Why this verdict: the real portfolio's same-night tickets share many exact legs (effective independent tickets far below N, replicated in both chronological halves), and overlap-aware simulation raises tail drawdown versus an independent-ticket assumption; scaling nightly stakes by N_eff/N reduces the p95 tail drawdown below the independent-ticket level (a conservative overshoot; the lambda grid shows the exact-match point). This is a process/risk finding without any fee-adjusted ROI proof, so EDGE=False and DEPLOYABLE_FIX follows only from the preregistered replication criteria.
- Limitations: (1) no historical ticket archive exists for 2023-24..2025-26, so ticket-level overlap cannot be replayed across full seasons; the multi-season historical leg panel (fs_parlay_legs consensus_main, NBA only) is used only for leg-level feature discovery and is a real-vig closing proxy, not Kalshi executable asks. (2) Brief-referenced `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` is missing; the verified `research/claude_handoff/real_ticket_legs_export.csv` was used and documented. (3) Only 13 complete real Kalshi tickets won, so binary ticket outcome correlation is weakly identified; leg-hit-fraction and leg-level residual correlations are more informative. (4) PBP files cover only 6 NBA dates (Dec 20-26 2026), so PBP candidates have few OOS test dates and are NBA-only. (5) F3 B1_market_close baseline is unavailable (same limitation as parent FBQ-946/947). (6) The drawdown simulation uses observed real-leg hit rates estimated chronologically and real ticket structures/stakes; it is a risk simulation, not a tradable ROI claim. (7) No maker-ROI claim; shadow_quotes.db not needed.
- Next branches: (i) log bid/ask/spread and full lunch-time leg files for every placed ticket so overlap-aware sizing can be paper-tracked forward on >=15 new settled ET nights with realized drawdown; (ii) test the N_eff/N cap against FBQ-946 fractional-Kelly ladders in a forward paper bankroll with the same cap, measuring reach probability and survival together.
- Artifacts: script `research/freebuff_runs/fbq982_corr_same_night_ticket_overlap_effective_bets.py`, prereg `research/freebuff_runs/fbq982_preregistration.json`, report `research/freebuff_runs/fbq982_corr_same_night_ticket_overlap_effective_bets.md`, metrics `research/freebuff_runs/fbq982_corr_same_night_ticket_overlap_effective_bets.json`, OOS preds kept=True; intermediate dumps deleted; no translated_main_fair, no maker claim, no SQLite, no bets/APIs/secrets, no tracked report overwritten, no git commit/push; runtime 39.4 s.
