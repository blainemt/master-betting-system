# FBQ-816: EE all-sport boosters T4 — NBA blowout favorite moderate alt-spread + own star PRA ceiling NO stack

**Date:** 2026-12-27 | **Study:** FBQ-816 | **Mode:** research only (paper, read-only SQLite, no bets/APIs, no git commit/push)

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False)

## Strongest counterargument first

- Prior Exp 334/IDEA-402 killed naive >=0.80 SGP correlation lift (blowout starter-vs-bench lift -0.14pp, ROI -7.20%); historical 85-98c NO frontier is synthetic (banned) and no archived same-game spread+prop combo quotes exist, so real-ask combo ROI cannot be certified; F3 real asks show negative star-leg ROI and joint hit below naive product.

- The game-script story (favorite covers moderate alt spread -> star sits in garbage time -> star ceiling NO hits) fails on dependence: joint hit is below the naive product in F3, and prior Exp 334/IDEA-402 found negative correlation lift and ROI -7.20% for a naive >=0.80 SGP boost.

## Data, coverage and guardrail audits

- F3 `quote_time_log`+`results.jsonl`: files=544, quote rows=3,125,146, unique tickers=69,693, ET dates=21 ['2026-12-03', '2026-12-27']; NBA quote rows=1,431,408; results.jsonl lines=31,540, finalized=31,141, binary=31,141, scalar excluded=0, KXNBA finalized=14,328, KXNBASPREAD finalized=0; f3_props ET dates=17; **coverage gate=True** (quote_time_log ET dates >= 15, unique tickers >= 23000, f3 panel dates >= 15).

- F3 derived panel: props rows=14,118, props dates=17, in-band rows=4,891; star PRA band n=217 / games=99 / dates=17; pair n=152 / games=68 / dates=15; non-star placebo band n=2996.

- Fixed split overlap audit: {'F1': {'train_rows': 994, 'test_rows': 1059, 'train_games': 392, 'test_games': 427, 'gid_overlap': 0}, 'F2': {'train_rows': 2053, 'test_rows': 1033, 'train_games': 819, 'test_games': 417, 'gid_overlap': 0}, 'F3': {'train_rows': 3086, 'test_rows': 152, 'train_games': 1236, 'test_games': 68, 'gid_overlap': 0}}. Nov 28-29 excluded; ET slate dates; spread<=0.05; scalar/DNP excluded; exact taker fee ceil(7*p*(1-p))/100.

- `fs_parlay_legs`: total rows=949,971, NBA rows=779,307, NBA translated_main_fair=631,421 (**BANNED, used=0 for ROI/EDGE**), NBA consensus_main=147,886; PRA NO consensus_main 85-98c rows=0, PRA NO translated_main_fair 85-98c rows=119,838.

- `fs_nba_base` synthetic alt NO audit: rows=73,943, seasons=['2023-24', '2024-25', '2025-26'], rung entries in 85-98c=149,337, rows with any 85-98c rung=69,371, PRA rows with any=52,132 — BANNED from ROI/EDGE (translated fair == ask synthetic normal/Poisson, not tradeable prices).

- `odds_hist.db` (read-only): player_points: raw=138,570, consensus=45,115, 85-98c NO rows=0, q_no=0.287..0.782, max lines/player-game=7; player_rebounds: raw=122,374, consensus=30,665, 85-98c NO rows=0, q_no=0.297..0.761, max lines/player-game=4; player_assists: raw=89,691, consensus=25,110, 85-98c NO rows=0, q_no=0.281..0.712, max lines/player-game=3; player_threes: raw=108,550, consensus=22,885, 85-98c NO rows=2, q_no=0.282..0.949, max lines/player-game=3. odds_hist prop_lines are main lines only (American odds -> two-way devig); no 85-98c NO frontier for PRA.

- Odds API `close_alts`: [('alternate_totals', 1446048, '2024-10-22..2026-12-15'), ('alternate_spreads', 1233814, '2024-10-22..2026-12-15'), ('nan', 15, '2024-12-10..2026-06-04')]; player alt rows=0 — player column is NULL-typed in all NBA close_alts files; only alternate_spreads/alternate_totals exist.

- Archived combos (`data/real_kalshi_combos.jsonl`, read-only): lines=2,173, legs files=91, NBA combo lines=313, NBA legs=7,932, same-game NBA combos=264, same-game spread+prop pairs=0, 2-leg same-game NBA combos=0 — no archived same-game spread+prop combo quotes; combo ROI is INCONCLUSIVE per study rule.

## Dependence baseline and joint lift (F1/F2/F3, calibrated-marginal Gaussian copula)

| spread>= | fold | n_train | n_test | actual_joint | dep_baseline | naive_prod | rho | lift_vs_dep | lift CI gid / date | p_lift_cons | dep_vs_naive dBrier | p_cons |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4.5 | F1 | 668 | 759 | 0.5336 | 0.4887 | 0.5601 | -0.150 | 0.0449 | [-0.0074, 0.0984] / [-0.0081, 0.0949] | 0.0566 | -0.0015 | 0.6503 |
| 4.5 | F2 | 1427 | 659 | 0.5903 | 0.5109 | 0.5605 | -0.300 | 0.0794 | [0.0268, 0.1342] / [0.0279, 0.1306] | 0.0025 | -0.0051 | 0.9700 |
| 4.5 | F3 | 2086 | 115 | 0.4087 | 0.5231 | 0.5525 | 0.000 | -0.1144 | [-0.2317, 0.0060] / [-0.2047, 0.0278] | 0.9692 | 0.0055 | 0.1266 |
| 6.5 | F1 | 543 | 550 | 0.5309 | 0.4748 | 0.5618 | 0.100 | 0.0561 | [-0.0086, 0.1144] / [-0.0058, 0.1135] | 0.0475 | -0.0020 | 0.6486 |
| 6.5 | F2 | 1093 | 466 | 0.5923 | 0.5049 | 0.5613 | 0.000 | 0.0873 | [0.0229, 0.1555] / [0.0235, 0.1499] | 0.0058 | -0.0059 | 0.9259 |
| 6.5 | F3 | 1559 | 81 | 0.3333 | 0.5081 | 0.5535 | 0.000 | -0.1748 | [-0.3016, -0.0502] / [-0.2373, -0.0889] | 0.9983 | 0.0198 | 0.0133 |

Calibrated-marginal copula: logistic calibration of each leg on training seasons, then rho MLE; naive pA*pB is shown only for contrast. Historical pA/pB are real-vig spread fair (2024-25/2025-26) / proxy (2023-24) and translated synthetic alt-NO (descriptive only, banned from ROI/EDGE).

## F3 real-ask booster accounting (star ceiling NO, 85-98c band, real Kalshi NO ask)

### Star ceiling NO cells

| cell | n | games | dates | hit | ask | hit-ask | fee | fee-adj ROI | stake$ | P&L$ | blowup | ROI CI gid / date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| star_band_all_PRA | 217 | 99 | 17 | 0.8525 | 0.9000 | -0.0475 | 0.0100 | -0.0632 | 197.48 | -12.48 | 0.1475 | [-0.1172, -0.0115] / [-0.1038, -0.0124] |
| star_spread>=4.5 | 115 | 53 | 15 | 0.8174 | 0.8977 | -0.0803 | 0.0100 | -0.0994 | 104.38 | -10.38 | 0.1826 | [-0.1756, -0.0214] / [-0.1530, -0.0413] |
| star_spread>=5.5 | 98 | 46 | 14 | 0.8163 | 0.8986 | -0.0822 | 0.0100 | -0.1015 | 89.04 | -9.04 | 0.1837 | [-0.1844, -0.0261] / [-0.1564, -0.0381] |
| star_spread>=6.5 | 81 | 38 | 12 | 0.8148 | 0.8972 | -0.0823 | 0.0100 | -0.1018 | 73.48 | -7.48 | 0.1852 | [-0.1901, -0.0175] / [-0.1651, -0.0378] |
| star_spread>=7.5 | 70 | 34 | 12 | 0.8429 | 0.8976 | -0.0547 | 0.0100 | -0.0713 | 63.53 | -4.53 | 0.1571 | [-0.1560, 0.0161] / [-0.1404, -0.0014] |
| star_spread>=8.5 | 57 | 26 | 10 | 0.8246 | 0.8940 | -0.0695 | 0.0100 | -0.0879 | 51.53 | -4.53 | 0.1754 | [-0.1920, 0.0167] / [-0.1773, -0.0144] |

### Primary blowout>=6.5 by stat

| cell | n | games | dates | hit | ask | hit-ask | fee | fee-adj ROI | stake$ | P&L$ | blowup | ROI CI gid / date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| stat_pts | 26 | 26 | 11 | 0.8077 | 0.8881 | -0.0804 | 0.0100 | -0.1006 | 23.35 | -2.35 | 0.1923 | [-0.2744, 0.0590] / [-0.3019, 0.0655] |
| stat_reb | 28 | 27 | 10 | 0.9286 | 0.9064 | 0.0221 | 0.0100 | 0.0133 | 25.66 | 0.34 | 0.0714 | [-0.1065, 0.0931] / [-0.0722, 0.0978] |
| stat_ast | 27 | 25 | 10 | 0.7037 | 0.8963 | -0.1926 | 0.0100 | -0.2235 | 24.47 | -5.47 | 0.2963 | [-0.4453, -0.0248] / [-0.4203, -0.0481] |

### F3 favorite moderate alt-spread leg standalone (real Kalshi ask, cushion 2-5 nearest 3.5)

| cell | n | games | dates | hit | ask | hit-ask | fee | fee-adj ROI | stake$ | P&L$ | blowup | ROI CI gid / date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| moderate_spread_all | 77 | 77 | 16 | 0.5325 | 0.6206 | -0.0882 | 0.0200 | -0.1689 | 49.33 | -8.33 | 0.4675 | [-0.3521, -0.0071] / [-0.2921, -0.0017] |
| moderate_spread_4.5 | 61 | 61 | 16 | 0.5246 | 0.6274 | -0.1028 | 0.0200 | -0.1897 | 39.49 | -7.49 | 0.4754 | [-0.3923, 0.0111] / [-0.3244, 0.0117] |
| moderate_spread_5.5 | 53 | 53 | 15 | 0.4717 | 0.6275 | -0.1558 | 0.0200 | -0.2716 | 34.32 | -9.32 | 0.5283 | [-0.4760, -0.0396] / [-0.4010, -0.1024] |
| moderate_spread_6.5 | 44 | 44 | 13 | 0.4773 | 0.6282 | -0.1509 | 0.0200 | -0.2637 | 28.52 | -7.52 | 0.5227 | [-0.4761, -0.0186] / [-0.4065, -0.1000] |
| moderate_spread_7.5 | 39 | 39 | 13 | 0.4359 | 0.6287 | -0.1928 | 0.0200 | -0.3281 | 25.30 | -8.30 | 0.5641 | [-0.5644, -0.0887] / [-0.5392, -0.1333] |
| moderate_spread_8.5 | 30 | 30 | 11 | 0.4333 | 0.6280 | -0.1947 | 0.0200 | -0.3313 | 19.44 | -6.44 | 0.5667 | [-0.5893, -0.0702] / [-0.5807, -0.0470] |

### Veto accounting, primary star cell (blowup = share of losing legs, 1 - hit)

| veto | unv n | unv hit | unv ROI | unv blowup | kept n | kept hit | kept ROI | kept blowup | removed n | removed blowup | dBlowup CI gid/date | p_ge0 | dROI CI gid/date | p_le0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| veto_low_star_pull | 81 | 0.8148 | -0.1018 | 0.1852 | 59 | 0.8305 | -0.0841 | 0.1695 | 22 | 0.2273 | [-0.0385, 0.0846] / [-0.0269, 0.0867] | 0.7336 | [-0.0390, 0.0901] / [-0.0285, 0.1055] | 0.3189 |
| veto_low_team_pull | 81 | 0.8148 | -0.1018 | 0.1852 | 73 | 0.8082 | -0.1084 | 0.1918 | 8 | 0.1250 | [-0.0309, 0.0240] / [-0.0239, 0.0093] | 0.3114 | [-0.0350, 0.0231] / [-0.0251, 0.0107] | 0.7635 |
| veto_high_usage | 81 | 0.8148 | -0.1018 | 0.1852 | 52 | 0.8654 | -0.0488 | 0.1346 | 29 | 0.2759 | [-0.0117, 0.1293] / [-0.0080, 0.1340] | 0.9434 | [-0.0171, 0.1338] / [-0.0115, 0.1368] | 0.0858 |
| veto_high_min | 81 | 0.8148 | -0.1018 | 0.1852 | 50 | 0.8400 | -0.0685 | 0.1600 | 31 | 0.2258 | [-0.0404, 0.0916] / [-0.0276, 0.0712] | 0.8443 | [-0.0424, 0.1089] / [-0.0230, 0.0868] | 0.1865 |
| veto_fav_b2b | 81 | 0.8148 | -0.1018 | 0.1852 | 76 | 0.8289 | -0.0854 | 0.1711 | 5 | 0.4000 | [-0.0063, 0.0505] / [-0.0057, 0.0487] | 0.7752 | [-0.0056, 0.0576] / [-0.0051, 0.0556] | 0.3472 |
| veto_any | 81 | 0.8148 | -0.1018 | 0.1852 | 27 | 0.8519 | -0.0585 | 0.1481 | 54 | 0.2037 | [-0.0719, 0.1439] / [-0.0653, 0.1707] | 0.7527 | [-0.0857, 0.1695] / [-0.0685, 0.1964] | 0.2415 |

Veto thresholds are strictly-prior historical training quantiles: {'train_rows': 1559, 'star_pull_q25': 3.1500000000000057, 'star_pull_q50': 4.633333333333333, 'team_pull_q25': 12.700000000000017, 'team_pull_q50': 17.549999999999983, 'usage_q75': 26.323999999999998, 'min_q75': 35.8, 'prior_blow_min_q50': 31.85, 'prior_close_min_q50': 36.45, 'star_pull_mean': 4.416416037859399, 'team_pull_mean': 17.75664609598561}. Negative dBlowup/dROI = kept worse; p small for dBlowup means significant blowup reduction (kept lower).

### Price-matched placebo (non-star PRA legs in same 85-98c band, spread>=6.5)

| cell | n | games | dates | hit | ask | hit-ask | fee | fee-adj ROI | stake$ | P&L$ | blowup | ROI CI gid / date |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| star_primary | 81 | 38 | 12 | 0.8148 | 0.8972 | -0.0823 | 0.0100 | -0.1018 | 73.48 | -7.48 | 0.1852 | [-0.1956, -0.0135] / [-0.1646, -0.0373] |
| nonstar_placebo_primary | 1102 | 42 | 12 | 0.9029 | 0.9139 | -0.0110 | 0.0100 | -0.0227 | 1018.09 | -23.09 | 0.0971 | [-0.0410, -0.0055] / [-0.0408, -0.0072] |

- Stat-weighted placebo (star primary stat mix): hit=0.9034, ask=0.9142, hit-ask=-0.0108; star-minus-placebo ROI=-0.0791 CI=[-0.1709, 0.0090]/[-0.1404, -0.0200] p_le0=0.9942.

### Historical folds (descriptive star leg + real-vig spread leg standalone)

| fold | cell | star_n | joint | hitB | translated pB | hitB-pB | naive prod | spread_n | spread hit | spread ask | spread ROI | spread P&L$ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | thr_4.5 | 759 | 0.5336 | 0.8854 | 0.9116 | -0.0263 | 0.5601 | 307 | 0.6189 | 0.6377 | -0.0590 | -11.92 |
| F1 | thr_6.5 | 550 | 0.5309 | 0.8982 | 0.9119 | -0.0138 | 0.5618 | 222 | 0.5991 | 0.6387 | -0.0905 | -13.23 |
| F2 | thr_4.5 | 659 | 0.5903 | 0.8907 | 0.9113 | -0.0206 | 0.5605 | 269 | 0.6580 | 0.6419 | -0.0058 | -1.04 |
| F2 | thr_6.5 | 466 | 0.5923 | 0.8884 | 0.9111 | -0.0227 | 0.5613 | 192 | 0.6562 | 0.6424 | -0.0093 | -1.18 |

## Pair pricing, RFQ haircut and combo ROI (INCONCLUSIVE)

- Archived combo audit found **0** same-game spread+prop pairs and **0** 2-leg same-game NBA combo quotes, so pair pricing is reported as joint lift only; **combo ROI is INCONCLUSIVE** per study rule. The product ask below is an independent-leg execution proxy, NOT an archived combo quote, and is never used for an EDGE claim.

| spread>= | n | games | dates | joint hit | naive product | joint-naive | prod ask | prod mid | hit-prod ask | diag ROI prod ask | diag ROI exp335 8% |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 4.5 | 115 | 53 | 15 | 0.4087 | 0.5525 | -0.1438 | 0.5649 | 0.5525 | -0.1562 | -0.3013 | -0.3572 |
| 5.5 | 98 | 46 | 14 | 0.3469 | 0.5531 | -0.2062 | 0.5655 | 0.5531 | -0.2185 | -0.4074 | -0.4548 |
| 6.5 | 81 | 38 | 12 | 0.3333 | 0.5535 | -0.2201 | 0.5656 | 0.5535 | -0.2322 | -0.4308 | -0.4763 |
| 7.5 | 70 | 34 | 12 | 0.3143 | 0.5543 | -0.2400 | 0.5661 | 0.5543 | -0.2518 | -0.4638 | -0.5067 |
| 8.5 | 57 | 26 | 10 | 0.3333 | 0.5513 | -0.2180 | 0.5627 | 0.5513 | -0.2294 | -0.4280 | -0.4737 |

Exp 335 haircut sensitivity uses the 2-leg bucket 1-4 conservative interpolated estimate of 8% per FBQ-820; it is a diagnostic only because no archived combo quote exists.

## Feature discovery (strictly-prior, walk-forward OOS, BH/Holm)

- Definitions: `cand_team_pull_drop`: prior 10-game team starter-minutes drop in blowouts (team_pull_drop; strictly prior team_games); `cand_star_blowout_drop`: star prior 10-game minutes drop in blowouts (star_garbage_drop from player_features; strictly prior); `cand_star_blowout_ratio`: prior_blow_min / prior_close_min (star strictly prior 10-game minutes ratio); `cand_ceiling_cushion_z`: (ceiling line - prior 10-game player stat mean) / max(prior sd, 0.5); strictly prior box rolling as-of; `cand_fav_rest_days`: favorite team rest days since previous game (team_games date_et; capped 0-14, 7 default); `cand_opp_blowout_rate`: opponent team prior 10-game blowout share (team_games strictly prior); `cand_spread_vs_form`: pregame main_spread minus favorite prior 10-game mean margin (team_games strictly prior).

| candidate | task | fold | n_test | dBrier | dLogLoss | p_cons(Brier) | p_cons(LL) | coef |
|---|---|---|---|---|---|---|---|---|
| cand_team_pull_drop | star_leg | F1 | 550 | -0.00003 | -0.00039 | 0.5805 | 0.6517 | 0.133 |
| cand_team_pull_drop | star_leg | F2 | 466 | 0.00027 | 0.00147 | 0.0899 | 0.0811 | 0.083 |
| cand_team_pull_drop | star_leg | F3 | 81 | -0.00110 | -0.00570 | 0.9813 | 0.9775 | 0.129 |
| cand_team_pull_drop | pair_joint | F1 | 550 | 0.00104 | 0.00209 | 0.0275 | 0.0275 | -0.045 |
| cand_team_pull_drop | pair_joint | F2 | 466 | 0.00023 | 0.00047 | 0.4869 | 0.4856 | -0.135 |
| cand_team_pull_drop | pair_joint | F3 | 81 | 0.00460 | 0.00922 | 0.0412 | 0.0424 | -0.127 |
| cand_star_blowout_drop | star_leg | F1 | 550 | -0.00016 | -0.00117 | 0.8452 | 0.8964 | 0.081 |
| cand_star_blowout_drop | star_leg | F2 | 466 | -0.00001 | -0.00008 | 0.6429 | 0.6442 | -0.010 |
| cand_star_blowout_drop | star_leg | F3 | 81 | 0.00004 | 0.00015 | 0.3695 | 0.4120 | 0.016 |
| cand_star_blowout_drop | pair_joint | F1 | 550 | -0.00058 | -0.00118 | 0.8340 | 0.8352 | 0.044 |
| cand_star_blowout_drop | pair_joint | F2 | 466 | -0.00010 | -0.00019 | 0.6529 | 0.6517 | -0.018 |
| cand_star_blowout_drop | pair_joint | F3 | 81 | -0.00055 | -0.00110 | 0.7715 | 0.7703 | -0.023 |
| cand_star_blowout_ratio | star_leg | F1 | 550 | -0.00015 | -0.00107 | 0.8514 | 0.8914 | -0.073 |
| cand_star_blowout_ratio | star_leg | F2 | 466 | -0.00005 | -0.00028 | 0.6792 | 0.6879 | 0.026 |
| cand_star_blowout_ratio | star_leg | F3 | 81 | 0.00000 | -0.00003 | 0.4981 | 0.5418 | -0.013 |
| cand_star_blowout_ratio | pair_joint | F1 | 550 | -0.00039 | -0.00078 | 0.7928 | 0.7928 | -0.038 |
| cand_star_blowout_ratio | pair_joint | F2 | 466 | -0.00016 | -0.00032 | 0.8240 | 0.8252 | 0.010 |
| cand_star_blowout_ratio | pair_joint | F3 | 81 | -0.00017 | -0.00035 | 0.7890 | 0.7890 | 0.007 |
| cand_ceiling_cushion_z | star_leg | F1 | 550 | -0.00020 | -0.00075 | 0.6305 | 0.6105 | -0.255 |
| cand_ceiling_cushion_z | star_leg | F2 | 466 | 0.00006 | 0.00012 | 0.4831 | 0.5169 | -0.181 |
| cand_ceiling_cushion_z | star_leg | F3 | 81 | 0.00049 | 0.00131 | 0.3820 | 0.4370 | -0.155 |
| cand_ceiling_cushion_z | pair_joint | F1 | 550 | -0.00028 | -0.00056 | 0.7466 | 0.7441 | 0.034 |
| cand_ceiling_cushion_z | pair_joint | F2 | 466 | 0.00003 | 0.00006 | 0.4507 | 0.4507 | 0.013 |
| cand_ceiling_cushion_z | pair_joint | F3 | 81 | 0.00215 | 0.00431 | 0.0225 | 0.0225 | 0.042 |
| cand_fav_rest_days | star_leg | F1 | 550 | -0.00004 | 0.00006 | 0.5830 | 0.5368 | -0.116 |
| cand_fav_rest_days | star_leg | F2 | 466 | -0.00064 | -0.00319 | 1.0000 | 1.0000 | -0.105 |
| cand_fav_rest_days | star_leg | F3 | 81 | -0.00008 | -0.00035 | 0.6092 | 0.6005 | 0.032 |
| cand_fav_rest_days | pair_joint | F1 | 550 | -0.00008 | -0.00017 | 0.8414 | 0.8402 | -0.006 |
| cand_fav_rest_days | pair_joint | F2 | 466 | -0.00015 | -0.00029 | 0.6642 | 0.6642 | -0.026 |
| cand_fav_rest_days | pair_joint | F3 | 81 | 0.00071 | 0.00141 | 0.1748 | 0.1748 | -0.025 |
| cand_opp_blowout_rate | star_leg | F1 | 550 | 0.00013 | -0.00029 | 0.3296 | 0.6042 | -0.087 |
| cand_opp_blowout_rate | star_leg | F2 | 466 | 0.00012 | 0.00066 | 0.2147 | 0.2147 | -0.054 |
| cand_opp_blowout_rate | star_leg | F3 | 81 | -0.00025 | -0.00115 | 0.9875 | 0.9863 | -0.081 |
| cand_opp_blowout_rate | pair_joint | F1 | 550 | -0.00054 | -0.00110 | 0.6305 | 0.6367 | -0.091 |
| cand_opp_blowout_rate | pair_joint | F2 | 466 | -0.00172 | -0.00344 | 0.9700 | 0.9688 | -0.059 |
| cand_opp_blowout_rate | pair_joint | F3 | 81 | -0.00000 | -0.00000 | 1.0000 | 1.0000 | 0.002 |
| cand_spread_vs_form | star_leg | F1 | 550 | 0.00028 | 0.00108 | 0.2834 | 0.3283 | -0.166 |
| cand_spread_vs_form | star_leg | F2 | 466 | -0.00061 | -0.00356 | 0.8951 | 0.9051 | -0.168 |
| cand_spread_vs_form | star_leg | F3 | 81 | -0.00119 | -0.00584 | 1.0000 | 1.0000 | -0.075 |
| cand_spread_vs_form | pair_joint | F1 | 550 | -0.00194 | -0.00390 | 0.8951 | 0.8951 | -0.093 |
| cand_spread_vs_form | pair_joint | F2 | 466 | -0.00004 | -0.00008 | 0.6192 | 0.6192 | 0.007 |
| cand_spread_vs_form | pair_joint | F3 | 81 | -0.00017 | -0.00034 | 0.5968 | 0.5980 | 0.025 |

### Score gate vs Kalshi mid (F3 primary star cell) and historical calibration

| family | fold | model | cell | metric | n | est | CI gid | CI date | p | q_BH | q_Holm | passed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| historical_star_calibration | F1 | calibrated_vs_translated_pB | star_spread>=4.5 | dBrier | 759 | 0.00072 | [-0.00015, 0.00166] | [-0.00022, 0.00167] | 0.0708 | 0.8316 | 1.0000 | False |
| historical_star_calibration | F2 | calibrated_vs_translated_pB | star_spread>=4.5 | dBrier | 659 | 0.00013 | [-0.00098, 0.00138] | [-0.00102, 0.00140] | 0.4288 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | calibrated_vs_kalshi_mid | star_spread>=4.5 | Brier | 115 | 0.00068 | [-0.00114, 0.00242] | [-0.00037, 0.00147] | 0.2565 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | calibrated_vs_kalshi_mid | star_spread>=4.5 | LogLoss | 115 | 0.00513 | [-0.00659, 0.01800] | [-0.00371, 0.01487] | 0.2348 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | primary_3feat_vs_kalshi_mid | star_spread>=4.5 | Brier | 115 | 0.00034 | [-0.00185, 0.00294] | [-0.00187, 0.00208] | 0.4230 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | primary_3feat_vs_kalshi_mid | star_spread>=4.5 | LogLoss | 115 | 0.00395 | [-0.00953, 0.02081] | [-0.00974, 0.01671] | 0.3356 | 1.0000 | 1.0000 | False |
| historical_star_calibration | F1 | calibrated_vs_translated_pB | star_spread>=6.5 | dBrier | 550 | 0.00050 | [-0.00030, 0.00124] | [-0.00031, 0.00129] | 0.1157 | 1.0000 | 1.0000 | False |
| historical_star_calibration | F2 | calibrated_vs_translated_pB | star_spread>=6.5 | dBrier | 466 | -0.00008 | [-0.00165, 0.00165] | [-0.00174, 0.00166] | 0.5470 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | calibrated_vs_kalshi_mid | star_spread>=6.5 | Brier | 81 | -0.00257 | [-0.00588, 0.00056] | [-0.00498, -0.00073] | 0.9967 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | calibrated_vs_kalshi_mid | star_spread>=6.5 | LogLoss | 81 | -0.01046 | [-0.02713, 0.00577] | [-0.02213, -0.00231] | 0.9958 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | primary_3feat_vs_kalshi_mid | star_spread>=6.5 | Brier | 81 | -0.00392 | [-0.00833, -0.00006] | [-0.00772, -0.00138] | 0.9983 | 1.0000 | 1.0000 | False |
| score_gate_vs_kalshi_mid | F3 | primary_3feat_vs_kalshi_mid | star_spread>=6.5 | LogLoss | 81 | -0.01729 | [-0.03870, 0.00106] | [-0.03443, -0.00555] | 1.0000 | 1.0000 | 1.0000 | False |

## Multiplicity summary

- Total formal tests=141; BH q<=0.05=0; Holm q<=0.05=0; pre-BH passed=10; passed **and** BH<=0.05=0; feature-discovery BH survivors=0; veto BH survivors=0.

| family | fold | model | cell | metric | n | est | p | q_BH | q_Holm | passed |
|---|---|---|---|---|---|---|---|---|---|---|
| joint_lift_vs_dep_baseline | F2 | calibrated_copula | spread>=4.5 | lift_actual_minus_dep | 659 | 0.07941 | 0.0025 | 0.3522 | 0.3522 | True |
| joint_lift_vs_dep_baseline | F2 | calibrated_copula | spread>=6.5 | lift_actual_minus_dep | 466 | 0.08735 | 0.0058 | 0.4109 | 0.8160 | True |
| dependence_model_vs_naive | F3 | calibrated_copula | spread>=6.5 | dBrier_dep_minus_naive | 81 | 0.01976 | 0.0133 | 0.5532 | 1.0000 | True |
| feature_pair_joint | F3 | cand_ceiling_cushion_z | pair_spread>=6.5 | Brier | 81 | 0.00215 | 0.0225 | 0.5532 | 1.0000 | True |
| feature_pair_joint | F3 | cand_ceiling_cushion_z | pair_spread>=6.5 | LogLoss | 81 | 0.00431 | 0.0225 | 0.5532 | 1.0000 | True |
| feature_pair_joint | F1 | cand_team_pull_drop | pair_spread>=6.5 | LogLoss | 550 | 0.00209 | 0.0275 | 0.5532 | 1.0000 | True |
| feature_pair_joint | F1 | cand_team_pull_drop | pair_spread>=6.5 | Brier | 550 | 0.00104 | 0.0275 | 0.5532 | 1.0000 | True |
| feature_pair_joint | F3 | cand_team_pull_drop | pair_spread>=6.5 | Brier | 81 | 0.00460 | 0.0412 | 0.6650 | 1.0000 | True |
| feature_pair_joint | F3 | cand_team_pull_drop | pair_spread>=6.5 | LogLoss | 81 | 0.00922 | 0.0424 | 0.6650 | 1.0000 | True |
| joint_lift_vs_dep_baseline | F1 | calibrated_copula | spread>=6.5 | lift_actual_minus_dep | 550 | 0.05608 | 0.0475 | 0.6692 | 1.0000 | True |
| joint_lift_vs_dep_baseline | F1 | calibrated_copula | spread>=4.5 | lift_actual_minus_dep | 759 | 0.04492 | 0.0566 | 0.7258 | 1.0000 | False |
| historical_star_calibration | F1 | calibrated_vs_translated_pB | star_spread>=4.5 | dBrier | 759 | 0.00072 | 0.0708 | 0.8316 | 1.0000 | False |

## Frozen evaluator / blind recompute

- frozen_evaluator ran=True rc=0 n=81 hit_rate=0.8148 brier_model=0.155897 brier_market=0.153389 brier_skill_vs_market=-0.016353 log_loss=0.500717 roi_post_fee=-0.103779 pnl_post_fee_usd=-8.4984

- blind_recompute ran=True rc=0 result_status=REPRO_OK_NO_EDGE raw_excerpt=seen: f3)"
  ],
  "edge_notes": [
    "brier_skill_vs_market -0.01635297 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable"
  ],
  "recomputed": {
    "harness_version": "frozen_evaluator/1.0.1",
    "n": 81,
    "columns_used": {
      "date": "date",
      "outcome": "outcome",
      "p_market": "p_market",
      "p_model": "p_model",
      "split": "split",
      "group": "gid"
    },
    "hit_rate": 0.8148148148148148,
    "hit_rate_wilson95": [
   

## Verdict and pass/fail gate

- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False).

- Coverage gate=True; required data missing=True ({'historical_realvig_85_98c_star_NO_frontier': True, 'archived_same_game_spread_prop_combo_quotes': True, 'odds_hist_pra_no_85_98_rows': 0, 'close_alts_player_alt_rows': 0, 'combos_same_game_spread_prop_pairs': 0}).

- Score gate vs Kalshi mid=False; F3 primary star ROI gate=False; ROI BH gate=False; joint lift gate=False.

- EDGE requires: beat BOTH real-vig B1 (F1/F2) AND Kalshi mid (F3) OOS on Brier/log-loss, fee-adjusted taker ROI>0 at real ask, game+date clustered 95% CI lower>0, BH q<=0.05, n>=50. Historical 85-98c real-vig NO frontier and archived combo quotes are absent, so the dual-baseline historical leg and combo ROI cannot be certified; per study rule the verdict is INCONCLUSIVE (F3 real-ask secondary check shows NO EDGE).

## Limitations

- 2023-24 has no Odds API close_alts spread ladder; its spread leg is a normal-proxy (sigma 11.5) used only for descriptive dependence training. 2024-25/2025-26 spread legs use real-vig book best ask/median devig. Historical star ceiling NO legs are synthetic translated fair, banned from ROI/EDGE; only F3 has real Kalshi 85-98c NO asks. No archived same-game spread+prop combo quote exists, so all pair ROI figures are independent-leg diagnostic proxies only. No maker-ROI claim; paid feeds unused; read-only SQLite only (`?mode=ro`); no live/recorder/port/model touched.

## Artifacts and disk hygiene

- Artifacts: `research/freebuff_runs/fbq816_ee_t4_nba_blowout_favorite_spread_star_ceiling_no_stack.{py,md,json}`; MASTER_FINDINGS.md appended with verified 5-line summary; raw `*_preds.csv` and `fbq816_work` deleted after frozen_evaluator/blind_recompute per non-winner disk hygiene; no existing git-tracked study report overwritten; no git commit/push. UI is not applicable for this research-only study.
