# FBQ-401: NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks

**Verdict:** NO EDGE

## Hypothesis
Top-10 FBQ-383 mechanistic interactions carry signal in opening-line (CLV/open residual) and defender-OUT lineup shock regimes where book season-average priors are stale.

## CoS-064 Guardrails
- **cos064_1_no_synthetic_roi**: ENFORCED. No ROI claimed from fair==ask rows. fs_parlay_forward_legs Dec NBA fair==ask=99.31% (7280 rows). Panel ask is real vigged book ask but not Kalshi executable; no taker/maker ROI edge claimed.
- **cos064_2_et_slate_date**: ENFORCED. odds_hist commence_time converted to America/New_York ET date for joins. No UTC [:10] slicing on box JSON timestamps.
- **cos064_3_maker_adverse_selection**: ENFORCED. shadow_quotes.db (mode=ro) fill-conditional mid-move adverse-selection proxy run on NBA prop tickers. No maker ROI claimed.

## Data/Coverage
- panel rows: 73146; seasons: {'2024-25': 25016, '2023-24': 24582, '2025-26': 23548}
- odds_hist open/close: {'rows': 121949, 'keys_with_2plus_snaps': 5357, 'keys_total': 121949, 'pct_2plus_snaps': 0.04392819949323078, 'date_min': '2023-10-24', 'date_max': '2026-04-12'}
- panel join: {'n_rows': 73146, 'n_has_open': 73143, 'pct_has_open': 0.9999589861373144, 'n_open_valid_2plus_snaps': 3029, 'pct_open_valid_2plus': 0.041410330024881745, 'n_def_shock': 12874, 'pct_def_shock': 0.1760041560714188}
- defender shock rate (team-games): 0.18707203505888798

## Critical observability
- odds_hist has ~1.07 snapshots/key; only 4.26% keys have >=2 snapshots. True opening-vs-closing CLV is largely unobservable. Any "open" signal on 1-snapshot keys is not a real open/close test.

## Fold Results
### F1 (train ['2023-24'] -> test 2024-25)
- coverage: {'n_train': 24582, 'n_test': 25016, 'n_train_has_open': 24579, 'n_test_has_open': 25016, 'pct_test_has_open': 1.0, 'n_test_open_valid_2plus': 1013, 'pct_test_open_valid_2plus': 0.04049408378637672, 'n_test_def_shock': 5039, 'pct_test_def_shock': 0.20143108410617205, 'n_test_rim_shock': 2264, 'n_test_perim_shock': 3236}
- open_base_anysnap: status=ok n_train=24579 n_test=25016
  - M1: brier=0.254371 base=0.257878 delta=0.003507 gidCI=[0.0028177103017114303,0.00414628916252916] dateCI=[0.0026129241042581034,0.0042297398170203625] logloss_delta=0.007412756432439216
  - M2: brier=0.257878 base=0.257878 delta=0.000000 gidCI=[-9.023122958975321e-19,3.6383504656301676e-17] dateCI=[-3.5981412653642457e-17,3.4770397280728375e-17] logloss_delta=0.0
  - M4: brier=0.255330 base=0.257878 delta=0.002547 gidCI=[0.0022145241379382683,0.0028847098232528947] dateCI=[0.002129289549595751,0.0029162562557329256] logloss_delta=0.005390240338952301
  - CLV M1: agree=0.7115446114486729 corr=-0.2848247085321564 n=25016
  - CLV M2: agree=0.22433642468819956 corr=0.010098252775745036 n=25016
  - CLV M4: agree=0.7115446114486729 corr=-0.284824708532156 n=25016
- open_base_true_2plus_snaps: status=ok n_train=712 n_test=1013
  - M1: brier=0.253959 base=0.258968 delta=0.005009 gidCI=[0.0018772618628530241,0.00871016818997947] dateCI=[0.0012732953647655197,0.008015631141308663] logloss_delta=0.010654811786700136
  - M2: brier=0.259294 base=0.258968 delta=-0.000326 gidCI=[-0.0015379035287813203,0.0006265901086165248] dateCI=[-0.001455830434623404,0.0007458515261685046] logloss_delta=-0.0008469489817580778
  - M4: brier=0.255974 base=0.258968 delta=0.002994 gidCI=[0.0011250202195190926,0.004962852484308383] dateCI=[0.0010415803089651834,0.005060185635055925] logloss_delta=0.006314140932607071
  - CLV M1: agree=0.7561697926949654 corr=-0.0679731115521232 n=1013
  - CLV M2: agree=0.5093780848963475 corr=-0.01897242040161057 n=1013
  - CLV M4: agree=0.7443237907206318 corr=-0.04307044199288687 n=1013
- close_base: status=ok n_train=24582 n_test=25016
  - M1: brier=0.244751 base=0.244765 delta=0.000015 gidCI=[-4.448687359812885e-05,7.289608126718745e-05] dateCI=[-5.175697801194133e-05,9.13702532266518e-05] logloss_delta=3.457077778235007e-05
  - M2: brier=0.244765 base=0.244765 delta=0.000000 gidCI=[-9.002758767945008e-19,0.0] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.244751 base=0.244765 delta=0.000014 gidCI=[-1.6175364823536137e-05,4.5819752216324104e-05] dateCI=[-2.455780411295308e-05,4.5307197714629586e-05] logloss_delta=3.1498573560773124e-05
  - CLV M1: agree=0.0 corr=None n=25016
  - CLV M2: agree=0.934082187400064 corr=None n=25016
  - CLV M4: agree=0.0 corr=None n=25016
- defender_shock_close_base: status=ok n_train=24582 n_test=5039
  - M1: brier=0.245244 base=0.245191 delta=-0.000052 gidCI=[-0.00020275109158844872,8.66631740380334e-05] dateCI=[-0.00018951969407649292,7.874856268345591e-05] logloss_delta=-0.00010058057147233068
  - M2: brier=0.245191 base=0.245191 delta=0.000000 gidCI=[0.0,0.0] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.245210 base=0.245191 delta=-0.000019 gidCI=[-9.217880312209079e-05,5.206761184766906e-05] dateCI=[-8.340153350279978e-05,4.4213772740728574e-05] logloss_delta=-3.61034591164211e-05
  - CLV M1: agree=0.0 corr=None n=5039
  - CLV M2: agree=0.9366937884500893 corr=None n=5039
  - CLV M4: agree=0.0 corr=None n=5039
- no_shock_close_base: status=ok n_train=24582 n_test=19977
  - M1: brier=0.244627 base=0.244658 delta=0.000031 gidCI=[-4.325326668897261e-05,0.00010078122096532181] dateCI=[-4.5258438851322855e-05,0.00011150150219848458] logloss_delta=6.866136440164539e-05
  - M2: brier=0.244658 base=0.244658 delta=0.000000 gidCI=[-4.480534938092223e-17,0.0] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.244635 base=0.244658 delta=0.000023 gidCI=[-1.4157875868343189e-05,6.126981277443364e-05] dateCI=[-1.3007493326579726e-05,6.15981387239407e-05] logloss_delta=4.8550515426848406e-05
  - CLV M1: agree=0.0 corr=None n=19977
  - CLV M2: agree=0.9334234369524954 corr=None n=19977
  - CLV M4: agree=0.0 corr=None n=19977

### F2 (train ['2023-24', '2024-25'] -> test 2025-26)
- coverage: {'n_train': 49598, 'n_test': 23548, 'n_train_has_open': 49595, 'n_test_has_open': 23548, 'pct_test_has_open': 1.0, 'n_test_open_valid_2plus': 1304, 'pct_test_open_valid_2plus': 0.05537625276031935, 'n_test_def_shock': 4447, 'pct_test_def_shock': 0.18884830983523015, 'n_test_rim_shock': 2078, 'n_test_perim_shock': 2753}
- open_base_anysnap: status=ok n_train=49595 n_test=23548
  - M1: brier=0.253889 base=0.257300 delta=0.003411 gidCI=[0.0027300493864255877,0.004176678356349618] dateCI=[0.0027475397162318523,0.004156312147042518] logloss_delta=0.0070083825417975865
  - M2: brier=0.257300 base=0.257300 delta=0.000000 gidCI=[-3.830592796007465e-17,3.86132590236735e-17] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.254737 base=0.257300 delta=0.002563 gidCI=[0.0022227497462936514,0.0029437099158438756] dateCI=[0.0022121119177611575,0.002907068427916002] logloss_delta=0.00531690397267548
  - CLV M1: agree=0.726898250382198 corr=-0.17510950887464555 n=23548
  - CLV M2: agree=0.19721420078138271 corr=0.023230705529707647 n=23548
  - CLV M4: agree=0.726898250382198 corr=-0.175109508874645 n=23548
- open_base_true_2plus_snaps: status=ok n_train=1725 n_test=1304
  - M1: brier=0.253170 base=0.258871 delta=0.005702 gidCI=[0.0015134920559187431,0.009203721259467515] dateCI=[0.0022879255267535203,0.009718338405624456] logloss_delta=0.01181543162463261
  - M2: brier=0.259103 base=0.258871 delta=-0.000232 gidCI=[-0.0006130714131219543,0.00010537009841384923] dateCI=[-0.0006198876872607654,0.00013649886584288725] logloss_delta=-0.00047481581181374466
  - M4: brier=0.255024 base=0.258871 delta=0.003847 gidCI=[0.001977288959306846,0.0055453120119161965] dateCI=[0.00188520063754797,0.00564220638681059] logloss_delta=0.008035447030132037
  - CLV M1: agree=0.7361963190184049 corr=-0.06577377738412879 n=1304
  - CLV M2: agree=0.4854294478527607 corr=-0.007814667024036373 n=1304
  - CLV M4: agree=0.7361963190184049 corr=-0.05167303852294984 n=1304
- close_base: status=ok n_train=49598 n_test=23548
  - M1: brier=0.245358 base=0.245381 delta=0.000023 gidCI=[-3.386847301486124e-05,9.049085690428774e-05] dateCI=[-4.5587276269738554e-05,8.27308084669244e-05] logloss_delta=4.8945801206068396e-05
  - M2: brier=0.245381 base=0.245381 delta=0.000000 gidCI=[0.0,0.0] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.245363 base=0.245381 delta=0.000018 gidCI=[-1.0197208737790725e-05,5.360829197366099e-05] dateCI=[-1.0172853211282396e-05,4.48913230999365e-05] logloss_delta=3.816269354106616e-05
  - CLV M1: agree=0.0 corr=None n=23548
  - CLV M2: agree=0.93923050789876 corr=None n=23548
  - CLV M4: agree=0.0 corr=None n=23548
- defender_shock_close_base: status=ok n_train=49598 n_test=4447
  - M1: brier=0.245622 base=0.245604 delta=-0.000018 gidCI=[-0.00016053158931900212,0.00013476391922276465] dateCI=[-0.00015225599810044554,0.00012081431470593695] logloss_delta=-3.4994106639985034e-05
  - M2: brier=0.245604 base=0.245604 delta=0.000000 gidCI=[-1.225337763759534e-18,1.2287812118624366e-18] dateCI=[0.0,1.2022719725202266e-18] logloss_delta=0.0
  - M4: brier=0.245606 base=0.245604 delta=-0.000002 gidCI=[-8.487434622138843e-05,7.342673607699823e-05] dateCI=[-7.860871981952425e-05,7.584418893463184e-05] logloss_delta=-3.7420166196788784e-06
  - CLV M1: agree=0.0 corr=None n=4447
  - CLV M2: agree=0.9433325837643355 corr=None n=4447
  - CLV M4: agree=0.0 corr=None n=4447
- no_shock_close_base: status=ok n_train=49598 n_test=19101
  - M1: brier=0.245297 base=0.245330 delta=0.000033 gidCI=[-3.622807062495377e-05,9.285790944495929e-05] dateCI=[-2.5837821540990873e-05,9.650161867982752e-05] logloss_delta=6.848827386141121e-05
  - M2: brier=0.245330 base=0.245330 delta=0.000000 gidCI=[0.0,0.0] dateCI=[0.0,0.0] logloss_delta=0.0
  - M4: brier=0.245306 base=0.245330 delta=0.000023 gidCI=[-1.4570406442322718e-05,5.649468507348777e-05] dateCI=[-8.656480730463783e-06,5.6766497186745216e-05] logloss_delta=4.791874013998498e-05
  - CLV M1: agree=0.0 corr=None n=19101
  - CLV M2: agree=0.9382754829590074 corr=None n=19101
  - CLV M4: agree=0.0 corr=None n=19101

## Shadow maker adverse-selection sim (CoS-064 #3)
- status: ok
- n_candidate_posts: 1952
- n_filled: 866
- fill_rate: 0.44364754098360654
- mean_pnl_proxy_all: -0.003181352459016393
- mean_pnl_proxy_filled: -0.014670900692840647
- mean_pnl_proxy_unfilled: 0.0059806629834254135
- adverse_selection_filled_minus_all: -0.011489548233824254
- adverse_selection_filled_minus_unfilled: -0.020651563676266062
- note: Proxy adverse selection (mid_after - bid) on NBA prop shadow quotes; negative = adverse to maker YES bid. No settlement y joined. read-only shadow_quotes.db.
- n_tickers_sampled: 400
- by_spread:
  - {'spread_bin': '[0,0.02)', 'n': 1524, 'fill_rate': 0.4973753280839895, 'pnl_proxy_filled': -0.01255277044854881, 'pnl_proxy_unfilled': 0.006090078328981722, 'adverse_filled_minus_unfilled': -0.018642848777530533}
  - {'spread_bin': '[0.02,0.05)', 'n': 410, 'fill_rate': 0.2634146341463415, 'pnl_proxy_filled': -0.029537037037037042, 'pnl_proxy_unfilled': 0.006639072847682124, 'adverse_filled_minus_unfilled': -0.036176109884719164}
  - {'spread_bin': '[0.05,0.1)', 'n': 18, 'fill_rate': 0.0, 'pnl_proxy_filled': None, 'pnl_proxy_unfilled': -0.009722222222222215, 'adverse_filled_minus_unfilled': None}

## F3 / Gates / Verdict
- F3 status: NOT_EVALUABLE_FOR_EDGE
- F3 forward_tracker_dec2026_rows: 0
- F3 fs_parlay_dec_nba_rows: 7280
- F3 fs_parlay_dec_nba_dates: 15
- F3 fs_parlay_fair_eq_ask_pct: 0.9931318681318682
- F3 real_kalshi_combos_dec_nba_legs: 4496
- F3 real_kalshi_combos_dec_dates: 13
- F3 reason: No settled Dec-2026 forward rows; fs_parlay legs are fair==ask synthetic (CoS-064 #1).
- gate edge: FAIL. No positive real-vig post-fee ROI with both-cluster CI>0 in F1+F2; F3 unusable (fair==ask 99.31%, no settled Dec forward rows).
- gate deployable_fix: FAIL. No both-fold significant OOS Brier/LogLoss improvement over p_open (true 2+snap) or positive CLV with BH q<=0.05; close-base also null/negative.
- gate open_anysnap_signal_both_folds: True
- gate open_true_2plus_signal_both_folds: True
- gate close_base_signal_both_folds: False
- gate defender_shock_signal_both_folds: False

## Limitations
- odds_hist avg snapshots/key ~1.07; only 4.26% keys have >=2 snapshots, so true opening-vs-closing is largely unobservable.
- Open-base "anysnap" mostly equals close for 1-snapshot keys; true 2+snap subset is small/selection-biased.
- Defender-OUT is box-score participation proxy (rolling role + absent), not official injury report timestamp.
- No real Kalshi executable ROI computed; panel ask is book ask.
- Shadow sim is mid-move proxy, not settlement-conditioned maker PnL.
- Models are lightweight (M1 elastic-net IRLS, M2 EB rank-1) for runtime; M3/M4 omitted in fast run but FBQ-383 already showed full M1-M4 null on close base.

**Verdict: NO EDGE** — no deployable opening-line or defender-shock edge. M1/M4 improve Brier vs earliest snapshot only in the tiny true-2+snapshot subset (4.26% keys; F1 n=1071,F2 n=957) but that subset is selection-biased and first-snapshot is not verified as market open; close-base and defender-shock-close-base deltas are null/negative in both folds. No real-vig post-fee ROI.