# FBQ-702 — Podcast Alpha Batch 6/6: Coaching, Standings, Tanking & Contract-Incentive Episodes

Generated: 2026-12-26T13:20:13Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=500 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz/csv only). CoS-064 guardrails: real-vig consensus_main only (0 `translated_main_fair` rows), ET slate-date joins for Dec-2026 box/scoreboard, full F3 audit, no maker claim.

## 1. Deliverable: corpus mining
- Assigned batch `category == coaching_incentives`: **51 episodes / 458,364 words**, shows: Basketball Immersion (6), Mind the Game (podscripts) (6), The Joel Klatt Show (podscripts) (5), The Ringer NBA Show (podscripts) (5), NBA Front Office (4), NFL on NBC (3), The Coach JB Show with Big Smitty (2), BBALLBREAKDOWN (2), Pro Football Focus (1), Sports Gambling Podcast - SGPN (1), Locked On Packers (1), ESPN BET (1), Raw Dawg Sports (1), 49ers Report by Chat Sports (1)
- Corpus-wide motivation/standings passages: **11** passages across **9** episodes (theme `standings_motivation_incentives`), categories: {'sharp_betting': 3, 'analytics_film': 3, 'coaching_incentives': 5}
- Keyword coverage across the 51 coaching_incentives episodes: clinch_elim: eps=30/occ=186, tank_draft: eps=19/occ=56, incentive_contract: eps=24/occ=92, bowl_optout: eps=13/occ=160, motivation_letdown: eps=35/occ=112, rest_schedule: eps=44/occ=255, coaching_rotation: eps=45/occ=381
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq702_podcast_standings_incentives_motivation_extraction.jsonl` — **54** ideas covering **54** unique episodes; status counts: NOT-TESTABLE-YET=45, TESTED-NO-EDGE=9.
- Every ledger row has episode_id, URL, show, claim paraphrase, quote passage, feature definition, test status, and metrics or missing-data reason.

## 2. Regime definitions
- **NFL**: prior-week conference standings from `nfl_games.csv` scores -> `eliminated_proxy` (week>=13 and at least 7 conference teams already exceed the team's maximum possible wins), `clinched_proxy` (<=6 conference teams can still reach the team's current wins), `locked_seed_proxy` (<=1 can reach own wins & week>=15), `nothing_to_play_for` = eliminated or locked seed, `week18`, `late_season`; rest controls from clean panel.
- **NBA**: prior-date standings from full `data/nba_factors/team_games.pkl` -> `eliminated_proxy` (10-team conference play-in), `clinched_proxy` (top-6 locked), `locked_seed_proxy`, `tank_proxy` (late & conference rank>=11), `must_win_proxy` (rank 7-10 late), `post_deadline_tank_proxy` (date>=Feb-5 & rank>=11), `rest_risk_proxy`, plus rest_days/b2b/three_in_four.
- **NHL**: rest/back-to-back/three-in-four/opponent rest, late-season (month>=3) and strength-difference/contender/desperate interactions; exact historical clinch/elimination unavailable locally (marked NOT-TESTABLE-YET).
- **NCAAB**: rest differential, back-to-back, neutral venue, early/late/conference flags; closing consensus B1 from `data/cbb/closing_all_books.parquet`.
- **Missing datasets (NOT-TESTABLE-YET)**: exact NFL contract incentive thresholds, NBA draft-pick ownership ledger (own pick traded/owed), CFB bowl opt-out starter counts, coach play-call/fourth-down decision charting.

## 3. Historical walk-forward results (F1: 2023 -> 2024, F2: 2023-24 -> 2025-26)
Baseline = B1_market_close real-vig consensus (`market_p`/`nv_over`/closing_all_books devigged). Expanding chronological folds; clustered bootstrap gid/date CIs; BH q<=0.05 across all formal cells.

### 3a. NFL late-season / nothing-to-play-for (team totals & spreads)
| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| T1_late_n2p | total | F2 | 205 | 0.00763 | [0.0005501279763036259, 0.01451473707860776] | 0.040 | 0.01549 | 0.235 |
| T2_motivation | total | F2 | 205 | 0.00833 | [-0.0055905115349163545, 0.022618236422745158] | 0.272 | 0.01735 | 0.513 |
| T3_elim_only | total | F2 | 205 | 0.00632 | [-0.0008247794188409446, 0.014833382486787488] | 0.080 | 0.01431 | 0.293 |
| T4_week18 | total | F2 | 205 | 0.00798 | [0.00014520988925118726, 0.01680605193538008] | 0.048 | 0.01752 | 0.235 |
| T5_rest | total | F2 | 205 | 0.00494 | [-0.004276247042674057, 0.014007752836292664] | 0.304 | 0.01075 | 0.528 |
| T1_late_n2p | spread | F2 | 205 | -0.00995 | [-0.021533834245908018, 0.0023173225059724602] | 0.104 | -0.02134 | 0.343 |
| T2_motivation | spread | F2 | 205 | -0.02289 | [-0.038611262468120314, -0.007216247957903769] | 0.008 | -0.04885 | 0.117 |
| T3_elim_only | spread | F2 | 205 | -0.00986 | [-0.0201478972591488, 0.0015601644384072846] | 0.080 | -0.02080 | 0.293 |
| T4_week18 | spread | F2 | 205 | -0.00931 | [-0.019978078828314545, 0.0020731513484039538] | 0.100 | -0.01964 | 0.343 |
| T5_rest | spread | F2 | 205 | -0.00032 | [-0.013126547718747491, 0.012812956234348487] | 0.956 | 0.00021 | 0.990 |

- NFL regime calibration (pooled 2023-2025, actual rate vs market mean): total/home_n2p n=30 actual=0.500 mkt=0.497 res=+0.003; total/away_n2p n=30 actual=0.600 mkt=0.497 res=+0.103; total/any_n2p n=50 actual=0.560 mkt=0.497 res=+0.063; total/week18 n=30 actual=0.567 mkt=0.498 res=+0.069; spread/home_n2p n=30 actual=0.400 mkt=0.498 res=-0.098; spread/away_n2p n=30 actual=0.767 mkt=0.499 res=+0.267; spread/any_n2p n=50 actual=0.600 mkt=0.498 res=+0.102; spread/week18 n=30 actual=0.700 mkt=0.498 res=+0.202

### 3b. NFL player props (late-season/nothing-to-play-for/week18/rest)
| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| P1_regime | player_reception_yds | F1 | 6735 | 0.00307 | [0.000657824281766045, 0.005868086666087988] | 0.004 | 0.01004 | 0.088 |
| P2_regime_role | player_reception_yds | F1 | 6735 | -0.00165 | [-0.00537496355634135, 0.0021303445617379363] | 0.404 | -0.00002 | 0.604 |
| P3_n2p_only | player_reception_yds | F1 | 6735 | 0.00081 | [-0.00035962523866634296, 0.0020926520840129866] | 0.164 | 0.00163 | 0.416 |
| P4_week18_only | player_reception_yds | F1 | 6735 | 0.00116 | [-0.00032719228585258663, 0.002715106967280971] | 0.112 | 0.00234 | 0.348 |
| P5_elim_only | player_reception_yds | F1 | 6735 | 0.00064 | [-0.0004302078987518133, 0.0018454381767129624] | 0.272 | 0.00126 | 0.513 |
| P1_regime | player_receptions | F1 | 3430 | 0.00237 | [0.0007594759047079682, 0.004209767141461499] | 0.000 | 0.00529 | 0.000 |
| P2_regime_role | player_receptions | F1 | 3430 | -0.00267 | [-0.005593481375636588, 0.0002666233504330199] | 0.104 | -0.00547 | 0.343 |
| P3_n2p_only | player_receptions | F1 | 3430 | 0.00040 | [-0.00031298701615865035, 0.0010157718918310356] | 0.288 | 0.00078 | 0.528 |
| P4_week18_only | player_receptions | F1 | 3430 | 0.00125 | [0.00021644786160152744, 0.0023689831200081274] | 0.020 | 0.00267 | 0.155 |
| P5_elim_only | player_receptions | F1 | 3430 | 0.00054 | [-8.086331644605525e-05, 0.001126694275844992] | 0.124 | 0.00108 | 0.356 |
| P1_regime | player_rush_yds | F1 | 3260 | 0.00638 | [-0.0007565978301735305, 0.014446104836337958] | 0.068 | 0.01885 | 0.272 |
| P2_regime_role | player_rush_yds | F1 | 3260 | -0.00185 | [-0.009964395678672779, 0.0077883424905024305] | 0.684 | 0.00191 | 0.865 |
| P3_n2p_only | player_rush_yds | F1 | 3260 | 0.00067 | [-0.00337868723362122, 0.0046787292699803865] | 0.756 | 0.00186 | 0.907 |
| P4_week18_only | player_rush_yds | F1 | 3260 | 0.00052 | [-0.00376721099787418, 0.004515193451391102] | 0.824 | 0.00164 | 0.954 |
| P5_elim_only | player_rush_yds | F1 | 3260 | 0.00306 | [-0.002363991262147459, 0.007808179097586498] | 0.252 | 0.00847 | 0.512 |
| P1_regime | player_reception_yds | F2 | 7824 | 0.00091 | [3.251923620957079e-05, 0.0021313393211789184] | 0.044 | 0.00188 | 0.235 |
| P2_regime_role | player_reception_yds | F2 | 7824 | -0.00531 | [-0.008206323533076895, -0.002561663234646199] | 0.000 | -0.01086 | 0.000 |
| P3_n2p_only | player_reception_yds | F2 | 7824 | 0.00058 | [0.00021139225244350674, 0.0010163484667346265] | 0.004 | 0.00116 | 0.088 |
| P4_week18_only | player_reception_yds | F2 | 7824 | 0.00056 | [0.00018831980525339196, 0.0009917248390953384] | 0.008 | 0.00113 | 0.117 |
| P5_elim_only | player_reception_yds | F2 | 7824 | 0.00058 | [0.00017818407808800694, 0.001051050218873789] | 0.004 | 0.00117 | 0.088 |
| P1_regime | player_receptions | F2 | 2976 | 0.00004 | [-0.0005876904641653164, 0.0006988426421082176] | 0.884 | 0.00006 | 0.971 |
| P2_regime_role | player_receptions | F2 | 2976 | -0.01034 | [-0.013409878598249318, -0.007264402277250135] | 0.000 | -0.02204 | 0.000 |
| P3_n2p_only | player_receptions | F2 | 2976 | 0.00029 | [-0.00014653701038143638, 0.0007623644393539501] | 0.164 | 0.00060 | 0.416 |
| P4_week18_only | player_receptions | F2 | 2976 | 0.00023 | [5.941180018869267e-05, 0.00040975640561349787] | 0.016 | 0.00047 | 0.151 |
| P5_elim_only | player_receptions | F2 | 2976 | 0.00024 | [6.924478414447058e-05, 0.0004045315958274831] | 0.016 | 0.00048 | 0.151 |
| P1_regime | player_rush_yds | F2 | 3784 | 0.00267 | [3.099833951970229e-05, 0.005593029341355458] | 0.048 | 0.00553 | 0.235 |
| P2_regime_role | player_rush_yds | F2 | 3784 | -0.00424 | [-0.01092178127862932, 0.0018379521065185322] | 0.200 | -0.00857 | 0.451 |
| P3_n2p_only | player_rush_yds | F2 | 3784 | 0.00108 | [-0.0009565648683649789, 0.0032748964742829604] | 0.276 | 0.00223 | 0.513 |
| P4_week18_only | player_rush_yds | F2 | 3784 | 0.00098 | [-0.0013158927632953223, 0.0029150823125231548] | 0.388 | 0.00203 | 0.596 |
| P5_elim_only | player_rush_yds | F2 | 3784 | 0.00043 | [-0.001438312228877059, 0.002113700676320824] | 0.636 | 0.00089 | 0.831 |

### 3c. NBA tanking/clinch/rest: props and minutes
| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| N1_regime | player_assists | F1 | 6302 | 0.00040 | [-0.00034223278525748787, 0.0010568409495054281] | 0.276 | 0.00088 | 0.513 |
| N2_regime_role | player_assists | F1 | 6302 | 0.00025 | [-0.0006056556295483756, 0.0010495920539565526] | 0.540 | 0.00059 | 0.748 |
| N4_clinch_rest | player_assists | F1 | 6302 | 0.00014 | [-0.0005300847207805199, 0.0007820785872570008] | 0.684 | 0.00035 | 0.865 |
| N5_rest_only | player_assists | F1 | 6302 | 0.00007 | [-0.0002454628457816525, 0.0003794240017756475] | 0.604 | 0.00016 | 0.819 |
| N6_late_inter | player_assists | F1 | 6302 | 0.00042 | [-0.00027590531901733025, 0.001123047348048131] | 0.292 | 0.00095 | 0.528 |
| N1_regime | player_points | F1 | 6560 | 0.00003 | [-0.0004019433862256272, 0.0004210428047500919] | 0.892 | 0.00005 | 0.971 |
| N2_regime_role | player_points | F1 | 6560 | 0.00055 | [-0.00023444151218290695, 0.001259274680734975] | 0.152 | 0.00111 | 0.416 |
| N4_clinch_rest | player_points | F1 | 6560 | -0.00001 | [-0.00042447822146128805, 0.0003953358406927558] | 0.980 | -0.00001 | 1.000 |
| N5_rest_only | player_points | F1 | 6560 | -0.00028 | [-0.0006262135116912737, 9.954388824780148e-05] | 0.164 | -0.00056 | 0.416 |
| N6_late_inter | player_points | F1 | 6560 | 0.00005 | [-0.00047012386204562805, 0.0005593741264294054] | 0.904 | 0.00010 | 0.971 |
| N1_regime | player_rebounds | F1 | 6468 | 0.00127 | [0.00024071797600907477, 0.0023343718256650806] | 0.008 | 0.00262 | 0.117 |
| N2_regime_role | player_rebounds | F1 | 6468 | 0.00139 | [0.00031445831545008336, 0.002473871022618916] | 0.016 | 0.00286 | 0.151 |
| N4_clinch_rest | player_rebounds | F1 | 6468 | 0.00096 | [1.5054873985594178e-05, 0.001905484113764788] | 0.048 | 0.00200 | 0.235 |
| N5_rest_only | player_rebounds | F1 | 6468 | 0.00046 | [-0.00016130588720354933, 0.0011167899250763423] | 0.188 | 0.00092 | 0.443 |
| N6_late_inter | player_rebounds | F1 | 6468 | 0.00112 | [0.00019089161163319719, 0.0020743575286351792] | 0.024 | 0.00231 | 0.176 |
| N1_regime | player_threes | F1 | 5926 | -0.00010 | [-0.000773955928408327, 0.0006156972354971813] | 0.772 | -0.00022 | 0.910 |
| N2_regime_role | player_threes | F1 | 5926 | 0.00035 | [-0.0005569319459354599, 0.0013554415825084943] | 0.464 | 0.00071 | 0.659 |
| N4_clinch_rest | player_threes | F1 | 5926 | -0.00021 | [-0.000868960048021768, 0.00045560624213117893] | 0.472 | -0.00051 | 0.663 |
| N5_rest_only | player_threes | F1 | 5926 | -0.00039 | [-0.0009504531361962705, 0.00023310401825390163] | 0.212 | -0.00085 | 0.451 |
| N6_late_inter | player_threes | F1 | 5926 | 0.00004 | [-0.0006312736859229638, 0.0006761364901885982] | 0.888 | 0.00001 | 0.971 |
| N1_regime | player_assists | F2 | 5746 | -0.00025 | [-0.000721062402881124, 0.00021316813766655737] | 0.312 | -0.00052 | 0.528 |
| N2_regime_role | player_assists | F2 | 5746 | -0.00036 | [-0.0009975996533229975, 0.0002719099550408676] | 0.272 | -0.00074 | 0.513 |
| N4_clinch_rest | player_assists | F2 | 5746 | -0.00033 | [-0.0008208679846785512, 0.00016192266110237938] | 0.204 | -0.00066 | 0.451 |
| N5_rest_only | player_assists | F2 | 5746 | -0.00015 | [-0.000426844111276783, 0.00011152858027553043] | 0.260 | -0.00031 | 0.513 |
| N6_late_inter | player_assists | F2 | 5746 | -0.00037 | [-0.0008134561239594192, 0.00010089267240289424] | 0.124 | -0.00075 | 0.356 |
| N1_regime | player_points | F2 | 6397 | 0.00013 | [-0.0003305973072865863, 0.0006296063363035727] | 0.620 | 0.00026 | 0.824 |
| N2_regime_role | player_points | F2 | 6397 | 0.00033 | [-0.0002441853800767109, 0.0008910515517166454] | 0.248 | 0.00067 | 0.511 |
| N4_clinch_rest | player_points | F2 | 6397 | -0.00000 | [-0.0004043278083369233, 0.000417023802911507] | 0.936 | 0.00000 | 0.988 |
| N5_rest_only | player_points | F2 | 6397 | -0.00000 | [-0.00040969427220491144, 0.00042827260601297856] | 0.908 | -0.00000 | 0.971 |
| N6_late_inter | player_points | F2 | 6397 | 0.00007 | [-0.000365606305410569, 0.0004955070768268771] | 0.856 | 0.00014 | 0.971 |
| N1_regime | player_rebounds | F2 | 6251 | 0.00011 | [-0.0004696375457188425, 0.0006646191261959401] | 0.728 | 0.00022 | 0.890 |
| N2_regime_role | player_rebounds | F2 | 6251 | -0.00003 | [-0.0007517365370478265, 0.0006588576197734731] | 0.900 | -0.00006 | 0.971 |
| N4_clinch_rest | player_rebounds | F2 | 6251 | 0.00001 | [-0.0004998810737953326, 0.0005520196933013232] | 1.000 | 0.00002 | 1.000 |
| N5_rest_only | player_rebounds | F2 | 6251 | -0.00011 | [-0.0006012969272142723, 0.00042519634647858305] | 0.712 | -0.00022 | 0.887 |
| N6_late_inter | player_rebounds | F2 | 6251 | -0.00014 | [-0.0006196368655721697, 0.0003340596404106935] | 0.544 | -0.00030 | 0.748 |
| N1_regime | player_threes | F2 | 5581 | -0.00049 | [-0.0011339465263480906, 0.00011077414380624208] | 0.116 | -0.00099 | 0.348 |
| N2_regime_role | player_threes | F2 | 5581 | -0.00078 | [-0.0014909768642299107, -8.121795390396693e-05] | 0.020 | -0.00161 | 0.155 |
| N4_clinch_rest | player_threes | F2 | 5581 | -0.00074 | [-0.001342012227196017, -0.0001371707544787874] | 0.016 | -0.00150 | 0.151 |
| N5_rest_only | player_threes | F2 | 5581 | -0.00057 | [-0.0011526758104305984, 8.844458175637276e-06] | 0.056 | -0.00117 | 0.246 |
| N6_late_inter | player_threes | F2 | 5581 | -0.00065 | [-0.0012051677260032428, -0.0001015244414494742] | 0.028 | -0.00135 | 0.195 |

- Minutes F1 (M1_prior_min_plus_regime): n=25176, RMSE baseline=6.7524, model=6.4836, delta_rmse=-0.2688, delta_mse=-3.5584, CI_gid=[-4.89464205931421, -2.38267235246435], p_gid=0.0.
- Minutes F2 (M1_prior_min_plus_regime): n=23876, RMSE baseline=6.5228, model=6.3370, delta_rmse=-0.1858, delta_mse=-2.3894, CI_gid=[-3.2532273135537277, -1.6016817065089424], p_gid=0.0.

### 3d. NHL rest / B2B / late-season strength
| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| H1_rest | player_points | F1 | 1507 | 0.00564 | [1.8734329945695345e-06, 0.010806391563446219] | 0.052 | 0.01208 | 0.237 |
| H2_rest_role | player_points | F1 | 1507 | 0.00672 | [0.00032525487278046517, 0.012368205105906981] | 0.044 | 0.01475 | 0.235 |
| H3_late_strength | player_points | F1 | 1507 | 0.00089 | [-0.0014707526466064523, 0.0029873050104081353] | 0.412 | 0.00191 | 0.604 |
| H5_b2b_only | player_points | F1 | 1507 | 0.00521 | [-0.0005105981107733776, 0.010682779360539464] | 0.072 | 0.01115 | 0.280 |
| H1_rest | player_shots_on_goal | F1 | 1525 | 0.00139 | [-0.0011059600191424786, 0.0037243186181293584] | 0.300 | 0.00296 | 0.528 |
| H2_rest_role | player_shots_on_goal | F1 | 1525 | 0.00342 | [0.0007780710186299634, 0.0059674279803607864] | 0.016 | 0.00724 | 0.151 |
| H3_late_strength | player_shots_on_goal | F1 | 1525 | -0.00104 | [-0.0025133081034717083, 0.000394371659855536] | 0.208 | -0.00210 | 0.451 |
| H5_b2b_only | player_shots_on_goal | F1 | 1525 | 0.00116 | [-0.001323776387751064, 0.003169329997651916] | 0.340 | 0.00239 | 0.554 |
| H1_rest | player_points | F2 | 1566 | -0.00104 | [-0.002949876020046775, 0.0010173934280301245] | 0.328 | -0.00196 | 0.548 |
| H2_rest_role | player_points | F2 | 1566 | 0.00132 | [-0.0011998652810382184, 0.0042942141613898565] | 0.296 | 0.00282 | 0.528 |
| H3_late_strength | player_points | F2 | 1566 | -0.00127 | [-0.0027469858754033795, 0.0002771439329113446] | 0.116 | -0.00270 | 0.348 |
| H5_b2b_only | player_points | F2 | 1566 | -0.00098 | [-0.0027764655521279012, 0.0011000664221908396] | 0.332 | -0.00192 | 0.548 |
| H1_rest | player_shots_on_goal | F2 | 1526 | -0.00039 | [-0.0023160349605087192, 0.0013779294905937225] | 0.648 | -0.00088 | 0.839 |
| H2_rest_role | player_shots_on_goal | F2 | 1526 | -0.00021 | [-0.0020331436471015306, 0.0016271695176276163] | 0.864 | -0.00055 | 0.971 |
| H3_late_strength | player_shots_on_goal | F2 | 1526 | -0.00020 | [-0.001761363662726832, 0.001258466765202479] | 0.752 | -0.00042 | 0.907 |
| H5_b2b_only | player_shots_on_goal | F2 | 1526 | -0.00053 | [-0.002164001919733184, 0.0010370056816510194] | 0.440 | -0.00113 | 0.631 |

### 3e. NCAAB rest / venue / late-season team totals & spreads
| Variant | Market | Fold | n | dBrier | CI_gid | p_gid | dLogLoss | q_BH |
|---|---|---|---:|---:|---|---:|---:|---:|
| C1_rest | total | F1 | 5761 | 0.00037 | [-0.0001609107999032399, 0.0009027904064823275] | 0.180 | 0.00075 | 0.440 |
| C2_venue_late | total | F1 | 5761 | 0.00027 | [-0.00028921487082012894, 0.0008275032321194265] | 0.412 | 0.00055 | 0.604 |
| C3_full | total | F1 | 5761 | 0.00050 | [-0.00017130021410610984, 0.0010952157500472987] | 0.212 | 0.00101 | 0.451 |
| C4_b2b_only | total | F1 | 5761 | 0.00033 | [-0.00018975333745818325, 0.0008713588984285354] | 0.188 | 0.00067 | 0.443 |
| C1_rest | spread | F1 | 5761 | 0.00016 | [-0.00018082525429828945, 0.0005125000821107406] | 0.364 | 0.00031 | 0.572 |
| C2_venue_late | spread | F1 | 5761 | 0.00041 | [-0.00018550382273502418, 0.0009242832767760694] | 0.164 | 0.00081 | 0.416 |
| C3_full | spread | F1 | 5761 | 0.00053 | [-0.00013121013801161392, 0.0011001726872638695] | 0.144 | 0.00106 | 0.404 |
| C4_b2b_only | spread | F1 | 5761 | 0.00009 | [-0.0002426683401289632, 0.0004293743800053012] | 0.624 | 0.00018 | 0.824 |
| C1_rest | total | F2 | 5626 | 0.00001 | [-0.00017368864111573054, 0.00019319753976887777] | 0.864 | 0.00002 | 0.971 |
| C2_venue_late | total | F2 | 5626 | -0.00002 | [-0.00037563833695952395, 0.0003198300657669804] | 0.912 | -0.00004 | 0.971 |
| C3_full | total | F2 | 5626 | 0.00001 | [-0.0003630988534282914, 0.00035514923865501835] | 0.948 | 0.00002 | 0.990 |
| C4_b2b_only | total | F2 | 5626 | 0.00002 | [-0.00016467275042409346, 0.000206796388529319] | 0.816 | 0.00003 | 0.953 |
| C1_rest | spread | F2 | 5626 | 0.00012 | [-0.0001186460803848165, 0.00033628060663971204] | 0.396 | 0.00024 | 0.601 |
| C2_venue_late | spread | F2 | 5626 | 0.00016 | [-0.00020057938761018396, 0.00044829435396566013] | 0.384 | 0.00032 | 0.596 |
| C3_full | spread | F2 | 5626 | 0.00019 | [-0.00020788323114668137, 0.0004897539815941429] | 0.352 | 0.00037 | 0.560 |
| C4_b2b_only | spread | F2 | 5626 | 0.00013 | [-0.00010519583017120032, 0.00033960504662801236] | 0.348 | 0.00025 | 0.560 |

- Historical both-fold passing cells: `[]` (hist_score_pass=False); total formal cells=132, BH q<=0.05 cells=3.

## 4. F3 Dec-2026 real Kalshi asks
- Global audit: quote_time_log files=520, pregame rows=3012304, unique legs=66491, ET dates=24 (2026-12-03..2026-12-26); results.jsonl rows=31540 / settled dates=24; full gate=True; Nov 28-29 excluded; no UTC date slicing; `translated_main_fair` rows used=0.
- NBA KXNBAPTS/AST/REB/3PT: valid settled side legs=26978 across 17 ET dates (2026-12-03..2026-12-25); flag match=1.0; b2b rate=0.08725628289717548, rest_short=0.5935206464526651, three_in_four=0.1906738824227148.
- NBA F3 pooled vs Kalshi mid: n=26978, dates=17, dBrier=0.0001249418660298414, CI_date=[0.000101130556501781, 0.00014805258554671991], p_date=0.0.
- NBA F3 ROI cells (net exact ceil 7% taker fee): all_valid: n=26978, dates=17, hit=0.49796130180146786, ask=0.5078682630291349, ROI=-0.0919147080756673; b2b: n=2354, dates=4, hit=0.4957519116397621, ask=0.5077824978759558, ROI=-0.1015619842855509; rest_short: n=16012, dates=12, hit=0.4975643267549338, ask=0.5079627779165625, ROI=-0.09797514012753628; three_in_four: n=5144, dates=7, hit=0.4972783825816485, ask=0.5080909797822706, ROI=-0.11958522412020854; model_edge_pos: n=0, dates=0, hit=None, ask=None, ROI=None; ask_020_085: n=12956, dates=17, hit=0.5345785736338377, ask=0.5456182463723371, ROI=-0.07067461345873699
- NFL F3 KXNFLTOTAL/KXNFLSPREAD: dates=11 (<15 gate); total: n=1368, dates=11, dBrier_vs_mid=0.00167, p_date=0.0; spread: n=1844, dates=11, dBrier_vs_mid=0.01153, p_date=0.0
- NFL F3 ROI cells: total:all_valid(n=1368,dates=11,roi=-0.08752554981428279),n2p_game(n=152,dates=3,roi=-0.18448761307678718),week18(n=0,dates=0,roi=None),sel_n2p(n=114,dates=3,roi=-0.23057615971293685),model_edge_pos(n=169,dates=4,roi=-0.19183302902909985); spread:all_valid(n=1844,dates=11,roi=-0.10232355345090521),n2p_game(n=210,dates=3,roi=-0.08533013922621951),week18(n=0,dates=0,roi=None),sel_n2p(n=80,dates=3,roi=0.13059262111188719),model_edge_pos(n=1078,dates=9,roi=-0.06959774710637459)
- NHL F3 KXNHLPTS: valid settled legs=4195 across 14 ET dates (<15 gate); dBrier vs mid=0.00029931423618719736, p_date=0.0; ROI cells: all_valid: n=4195, dates=14, ROI=-0.09258021922132621; b2b: n=450, dates=11, ROI=-0.10655403782450766; rest_short: n=450, dates=11, ROI=-0.10655403782450766; three_in_four: n=625, dates=13, ROI=-0.08299898921186948

## 5. Pass/fail gate
- EDGE=False, DEPLOYABLE_FIX=False -> **NO EDGE**. No regime variant beats B1 on both F1 and F2 with clustered CI and BH q<=0.05; no F3 real-ask cell has positive net-of-fee ROI on n>=50 with 15+ ET dates.
- Frozen evaluator: ran=True, n=410, brier_model=0.24256911808104614, brier_market=0.24984801380917232, BSS=0.029133294346240457; blind_recompute=PROMOTE_OK. Temp preds deleted.

## 6. Artifacts
- Script: `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.py`
- Metrics: `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.json`
- Report: `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.md`
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq702_podcast_standings_incentives_motivation_extraction.jsonl`
- 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
