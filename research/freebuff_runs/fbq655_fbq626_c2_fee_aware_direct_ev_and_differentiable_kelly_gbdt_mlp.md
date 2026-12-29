# FBQ-655 — FBQ-626 Child #2: Direct Fee-Adjusted EV & Differentiable Kelly Log-Wealth Loss for Residual-Over-Market-Logit GBDT & MLP

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Generated: 2026-12-26T06:22:09.478851+00:00 | Seed: 6552026 | Bootstrap B=2000
- Research only: zero API calls, zero SQLite opened, zero live wiring/bets; `translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; H29 1.0854 RFQ cut N/A for single-leg taker arms; Nov 28-29 excluded.

## 1. Data & Fixed Split
- Real-vig historical rows used (both sides, main line, played rows): NBA=146,292, NHL=20,102, NFL=81,562, NCAAB=67,332. `translated_main_fair` audited=631,421, used=0.
- F3 Dec-2026 `quote_time_log` + `results.jsonl` real Kalshi asks (spread<=0.05, pregame, valid, ET `slate_date`): **57,456 ticker-sides** over **20 ET dates** (2026-12-03T00:00:00..2026-12-25T00:00:00); gate 15 dates / 23k legs = **True**.
- F3 nearest-T-60 panel: 55,788 rows, 933 games, 20 ET dates; by sport: {'NBA': 26294, 'NCAAB': 25274, 'NHL': 4220}.
- Models: residual-over-market-logit LightGBM and PyTorch tabular MLP with three objectives: standard log-loss (BCE), fee-aware asymmetric EV (`w_win=1-c, w_loss=c`, c=ask+ceil fee), and differentiable fractional Kelly log-wealth `-log(1+f*r) + 0.1*BCE` (frac=0.5, cap=0.25).
- Features: base causal pregame stats + t2735u causal families (box luck, backup-center rim drop, injury return ramp, ref-crew whistle, custom) + quote-microstructure (`micro_spread`, `ask_dist_fee_cliff`, `book_vs_kalshi_basis`; book basis available F3-only because historical Kalshi mid is absent).

## 2. Historical F1/F2 OOS vs `B1_market_close` (real-vig; negative delta = better)

| sport | fold | model | n | dBrier | dLogLoss | p_Brier | p_LL | pass_BH_B | pass_BH_LL |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| NBA | F1 | LGBM_BCE | 50032 | -0.00000 | -0.00001 | 0.4783 | 0.4748 | False | False |
| NBA | F1 | LGBM_FEE_EV | 50032 | +0.00598 | +0.01216 | 1.0000 | 1.0000 | False | False |
| NBA | F1 | LGBM_KELLY | 50032 | -0.00005 | -0.00010 | 0.3753 | 0.3618 | False | False |
| NBA | F1 | MLP_BCE | 50032 | +0.00145 | +0.00300 | 1.0000 | 1.0000 | False | False |
| NBA | F1 | MLP_FEE_EV | 50032 | +0.00789 | +0.01606 | 1.0000 | 1.0000 | False | False |
| NBA | F1 | MLP_KELLY | 50032 | +0.00160 | +0.00332 | 1.0000 | 1.0000 | False | False |
| NBA | F2 | LGBM_BCE | 47096 | -0.00043 | -0.00088 | 0.0025 | 0.0025 | False | False |
| NBA | F2 | LGBM_FEE_EV | 47096 | +0.00555 | +0.01122 | 1.0000 | 1.0000 | False | False |
| NBA | F2 | LGBM_KELLY | 47096 | -0.00044 | -0.00091 | 0.0020 | 0.0020 | False | False |
| NBA | F2 | MLP_BCE | 47096 | +0.00278 | +0.00571 | 1.0000 | 1.0000 | False | False |
| NBA | F2 | MLP_FEE_EV | 47096 | +0.00724 | +0.01466 | 1.0000 | 1.0000 | False | False |
| NBA | F2 | MLP_KELLY | 47096 | +0.00085 | +0.00174 | 1.0000 | 1.0000 | False | False |
| NHL | F1 | LGBM_BCE | 6016 | +0.00025 | +0.00065 | 0.6522 | 0.6882 | False | False |
| NHL | F1 | LGBM_FEE_EV | 6016 | +0.00789 | +0.01602 | 1.0000 | 1.0000 | False | False |
| NHL | F1 | LGBM_KELLY | 6016 | +0.00091 | +0.00198 | 0.8796 | 0.8971 | False | False |
| NHL | F1 | MLP_BCE | 6016 | +0.00086 | +0.00188 | 0.8921 | 0.9035 | False | False |
| NHL | F1 | MLP_FEE_EV | 6016 | +0.00537 | +0.01089 | 1.0000 | 1.0000 | False | False |
| NHL | F1 | MLP_KELLY | 6016 | +0.00098 | +0.00215 | 0.9060 | 0.9215 | False | False |
| NHL | F2 | LGBM_BCE | 6124 | -0.00065 | -0.00139 | 0.1279 | 0.1209 | False | False |
| NHL | F2 | LGBM_FEE_EV | 6124 | +0.01276 | +0.02601 | 1.0000 | 1.0000 | False | False |
| NHL | F2 | LGBM_KELLY | 6124 | -0.00114 | -0.00237 | 0.0790 | 0.0730 | False | False |
| NHL | F2 | MLP_BCE | 6124 | -0.00060 | -0.00129 | 0.1364 | 0.1284 | False | False |
| NHL | F2 | MLP_FEE_EV | 6124 | +0.00886 | +0.01807 | 1.0000 | 1.0000 | False | False |
| NHL | F2 | MLP_KELLY | 6124 | -0.00060 | -0.00128 | 0.1859 | 0.1809 | False | False |
| NFL | F1 | LGBM_BCE | 27136 | -0.00020 | -0.00042 | 0.1479 | 0.1549 | False | False |
| NFL | F1 | LGBM_FEE_EV | 27136 | +0.01309 | +0.02695 | 1.0000 | 1.0000 | False | False |
| NFL | F1 | LGBM_KELLY | 27136 | -0.00019 | -0.00042 | 0.1079 | 0.1064 | False | False |
| NFL | F1 | MLP_BCE | 27136 | +0.00019 | +0.00037 | 0.6812 | 0.6707 | False | False |
| NFL | F1 | MLP_FEE_EV | 27136 | +0.00669 | +0.01384 | 1.0000 | 1.0000 | False | False |
| NFL | F1 | MLP_KELLY | 27136 | +0.00069 | +0.00140 | 0.9425 | 0.9355 | False | False |
| NFL | F2 | LGBM_BCE | 29168 | +0.00004 | +0.00009 | 0.6702 | 0.6822 | False | False |
| NFL | F2 | LGBM_FEE_EV | 29168 | +0.00482 | +0.00978 | 1.0000 | 1.0000 | False | False |
| NFL | F2 | LGBM_KELLY | 29168 | +0.00003 | +0.00005 | 0.6637 | 0.6682 | False | False |
| NFL | F2 | MLP_BCE | 29168 | +0.00074 | +0.00151 | 0.9360 | 0.9375 | False | False |
| NFL | F2 | MLP_FEE_EV | 29168 | +0.00498 | +0.01013 | 1.0000 | 1.0000 | False | False |
| NFL | F2 | MLP_KELLY | 29168 | +0.00071 | +0.00145 | 0.9420 | 0.9430 | False | False |
| NCAAB | F2 | LGBM_BCE | 33432 | +0.00004 | -0.00006 | 0.6512 | 0.4153 | False | False |
| NCAAB | F2 | LGBM_FEE_EV | 33432 | +0.00956 | +0.02230 | 1.0000 | 1.0000 | False | False |
| NCAAB | F2 | LGBM_KELLY | 33432 | +0.00005 | -0.00001 | 0.6907 | 0.4888 | False | False |
| NCAAB | F2 | MLP_BCE | 33432 | +0.00003 | -0.00003 | 0.6287 | 0.4708 | False | False |
| NCAAB | F2 | MLP_FEE_EV | 33432 | +0.00507 | +0.01197 | 1.0000 | 1.0000 | False | False |
| NCAAB | F2 | MLP_KELLY | 33432 | +0.00010 | +0.00012 | 0.8351 | 0.7261 | False | False |

Note: historical 2023-26 real-vig legs carry close fair only; Kalshi mid quote_time_log starts 2026-12-03. Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified locally (same structural gap as FBQ-596/598/600/619/626/629/631/643).

## 3. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)

| sport | model | n | dBrier_vs_mid | dLL_vs_mid | dBrier_vs_ask | dLL_vs_ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | LGBM_BCE | 23158 | +0.00011 | +0.00031 | +0.00004 | -0.00005 |
| NBA | LGBM_FEE_EV | 23158 | +0.00218 | +0.00648 | +0.00210 | +0.00612 |
| NBA | LGBM_KELLY | 23158 | +0.00027 | +0.00070 | +0.00020 | +0.00034 |
| NBA | MLP_BCE | 23158 | +0.00033 | +0.00108 | +0.00025 | +0.00072 |
| NBA | MLP_FEE_EV | 23158 | +0.00645 | +0.01862 | +0.00638 | +0.01826 |
| NBA | MLP_KELLY | 23158 | +0.00106 | +0.00348 | +0.00099 | +0.00312 |
| NHL | LGBM_BCE | 3381 | +0.00116 | +0.00258 | +0.00108 | +0.00217 |
| NHL | LGBM_FEE_EV | 3381 | +0.00165 | +0.00434 | +0.00157 | +0.00393 |
| NHL | LGBM_KELLY | 3381 | +0.00090 | +0.00158 | +0.00082 | +0.00117 |
| NHL | MLP_BCE | 3381 | +0.00028 | +0.00073 | +0.00020 | +0.00032 |
| NHL | MLP_FEE_EV | 3381 | +0.00159 | +0.00454 | +0.00151 | +0.00414 |
| NHL | MLP_KELLY | 3381 | +0.00038 | +0.00083 | +0.00030 | +0.00042 |

## 4. F3 chronological WF (fee-aware + micro + t2735u features, expanding ET dates)

| sport | n_oos | dates | model | dBrier_vs_mid | dLL_vs_mid | dBrier_vs_ask | dLL_vs_ask |
|---|---:|---:|---|---:|---:|---:|---:|
| NBA | 21846 | 15 | LGBM_BCE | +0.00118 | +0.00366 | +0.00110 | +0.00330 |
| NBA | 21846 | 15 | LGBM_FEE_EV | +0.07145 | +0.16929 | +0.07138 | +0.16893 |
| NBA | 21846 | 15 | LGBM_KELLY | +0.00083 | +0.00255 | +0.00076 | +0.00219 |
| NHL | 2833 | 12 | LGBM_BCE | +0.00086 | +0.00299 | +0.00078 | +0.00260 |
| NHL | 2833 | 12 | LGBM_FEE_EV | +0.04968 | +0.11665 | +0.04961 | +0.11626 |
| NHL | 2833 | 12 | LGBM_KELLY | +0.00056 | +0.00185 | +0.00049 | +0.00146 |

## 5. F3 real-ask taker ROI arms (exact ceil fees; BH over all formal cells)

| sport | model | arm | n | dates | ROI | gid CI | date CI | p | BH q | pass_BH |
|---|---|---|---:|---:|---:|---|---|---:|---:|---|
| NBA | LGBM_BCE | edge0 | 1844 | 17 | -0.0185 | [-0.05150333921108401, 0.015058104295237369] | [-0.04944839978988586, 0.014568379580125114] | 0.8756 | 1.0 | False |
| NBA | LGBM_BCE | edge1c | 476 | 16 | +0.0176 | [-0.04238185572365801, 0.07213915182746732] | [-0.030345212664131913, 0.07440184811793252] | 0.2709 | 1.0 | False |
| NBA | LGBM_FEE_EV | edge0 | 19682 | 17 | -0.0470 | [-0.05004591092707663, -0.04409808746089924] | [-0.04996464428039703, -0.044096391281099954] | 1.0000 | 1.0 | False |
| NBA | LGBM_FEE_EV | edge1c | 15228 | 17 | -0.0611 | [-0.06837521839432292, -0.05338971543014369] | [-0.07057417245297633, -0.05298573059020498] | 1.0000 | 1.0 | False |
| NBA | LGBM_KELLY | edge0 | 2625 | 17 | -0.0236 | [-0.05680284001674118, 0.009711798774250099] | [-0.06133107520507276, 0.008606615632014673] | 0.9240 | 1.0 | False |
| NBA | LGBM_KELLY | edge1c | 1134 | 17 | -0.0403 | [-0.10610642574354905, 0.025273204312151073] | [-0.10238939643382727, 0.02491338651284648] | 0.8901 | 1.0 | False |
| NBA | MLP_BCE | edge0 | 5634 | 17 | -0.0151 | [-0.028777618112756687, -0.001357693419998256] | [-0.02653968182925919, -0.002727429060135761] | 0.9930 | 1.0 | False |
| NBA | MLP_BCE | edge1c | 1989 | 17 | -0.0195 | [-0.04406029926926797, 0.004125497595609148] | [-0.044202968581600256, 0.0037011063818609986] | 0.9500 | 1.0 | False |
| NBA | MLP_FEE_EV | edge0 | 21427 | 17 | -0.0452 | [-0.04708069583403955, -0.04328157342839392] | [-0.04727334196606559, -0.0433660481284053] | 1.0000 | 1.0 | False |
| NBA | MLP_FEE_EV | edge1c | 19910 | 17 | -0.0471 | [-0.049761488891544574, -0.044656374202173825] | [-0.04946527622731065, -0.04458125456440634] | 1.0000 | 1.0 | False |
| NBA | MLP_KELLY | edge0 | 502 | 16 | -0.1217 | [-0.29632918640570655, 0.05997313040038593] | [-0.2520066180101579, 0.062169289767189995] | 0.9225 | 1.0 | False |
| NBA | MLP_KELLY | edge1c | 262 | 16 | -0.1778 | [-0.3967511576708485, 0.07222945817062619] | [-0.3953289470000877, 0.11771514632657012] | 0.9340 | 1.0 | False |
| NBA | F3WF_LGBM_BCE | edge0 | 4174 | 14 | -0.0434 | [-0.07061476681693245, -0.01772510715312877] | [-0.06195598372913412, -0.022182453265220024] | 1.0000 | 1.0 | False |
| NBA | F3WF_LGBM_BCE | edge1c | 2488 | 14 | -0.0558 | [-0.0941876575802259, -0.020225092964444476] | [-0.07064996921871683, -0.03572198296569504] | 1.0000 | 1.0 | False |
| NBA | F3WF_LGBM_FEE_EV | edge0 | 10780 | 15 | -0.1604 | [-0.1944685400704486, -0.12482859171177828] | [-0.19388670328229396, -0.12267532248524161] | 1.0000 | 1.0 | False |
| NBA | F3WF_LGBM_FEE_EV | edge1c | 10736 | 15 | -0.1584 | [-0.19274949401587377, -0.12348330872129151] | [-0.19276100203555993, -0.11741744717242561] | 1.0000 | 1.0 | False |
| NBA | F3WF_LGBM_KELLY | edge0 | 6346 | 15 | -0.0356 | [-0.05412263937317815, -0.01848148674250062] | [-0.04689252916301342, -0.02011586206601096] | 1.0000 | 1.0 | False |
| NBA | F3WF_LGBM_KELLY | edge1c | 3894 | 12 | -0.0405 | [-0.0657973122454757, -0.01708291657122907] | [-0.053242536652196776, -0.022051759012719382] | 1.0000 | 1.0 | False |
| NHL | LGBM_BCE | edge0 | 677 | 14 | -0.0063 | [-0.05907677164805394, 0.04604102489893016] | [-0.05300868668554409, 0.033416393383054674] | 0.6202 | 1.0 | False |
| NHL | LGBM_BCE | edge1c | 503 | 14 | -0.0100 | [-0.07522271321734147, 0.04984576960332754] | [-0.06908012280768794, 0.0329460190890205] | 0.6532 | 1.0 | False |
| NHL | LGBM_FEE_EV | edge0 | 1793 | 14 | -0.0183 | [-0.04261305835883694, 0.006492109507406123] | [-0.0477771917547942, 0.0029775978216411763] | 0.9535 | 1.0 | False |
| NHL | LGBM_FEE_EV | edge1c | 1194 | 14 | -0.0146 | [-0.05304802479310713, 0.023157979638923173] | [-0.050341840362800955, 0.012298756057707498] | 0.8386 | 1.0 | False |
| NHL | LGBM_KELLY | edge0 | 980 | 14 | +0.0012 | [-0.039231281324256524, 0.04000131401157815] | [-0.03130229710049895, 0.029718195322402004] | 0.4963 | 1.0 | False |
| NHL | LGBM_KELLY | edge1c | 742 | 14 | +0.0148 | [-0.03450155862229384, 0.05880929369871635] | [-0.02816412795329333, 0.04989464844190391] | 0.2654 | 1.0 | False |
| NHL | MLP_BCE | edge0 | 228 | 14 | -0.0517 | [-0.15515579734236518, 0.04029825854790701] | [-0.14049456955222445, 0.023795940678337728] | 0.9140 | 1.0 | False |
| NHL | MLP_BCE | edge1c | 34 | 10 | -0.1556 | [-0.3992763849854737, 0.0026800818340480164] | [-0.36992975273342127, 0.01698977363893916] | 0.9715 | 1.0 | False |
| NHL | MLP_FEE_EV | edge0 | 1560 | 14 | -0.1196 | [-0.2131606306329162, -0.026384381126224193] | [-0.18273521669896542, -0.05018962678886794] | 0.9985 | 1.0 | False |
| NHL | MLP_FEE_EV | edge1c | 1099 | 14 | -0.1406 | [-0.25198173907842397, -0.030583953261437945] | [-0.22395203442301834, -0.05001702597114527] | 0.9980 | 1.0 | False |
| NHL | MLP_KELLY | edge0 | 239 | 14 | -0.1487 | [-0.2557207463243098, -0.04909610373434006] | [-0.2100587365894198, -0.09075644680142132] | 1.0000 | 1.0 | False |
| NHL | MLP_KELLY | edge1c | 116 | 14 | -0.1637 | [-0.36418269964436084, 0.018950370379854822] | [-0.32738088679792726, -0.017353144440397015] | 0.9875 | 1.0 | False |
| NHL | F3WF_LGBM_BCE | edge0 | 297 | 9 | -0.0970 | [-0.1864384920893383, -0.004456154476186937] | [-0.1515802156635289, -0.037082040612763975] | 0.9980 | 1.0 | False |
| NHL | F3WF_LGBM_BCE | edge1c | 160 | 9 | -0.0957 | [-0.2192948242448097, 0.0330599303846806] | [-0.18202984503380362, 0.03556407588819983] | 0.9370 | 1.0 | False |
| NHL | F3WF_LGBM_FEE_EV | edge0 | 1033 | 9 | -0.1481 | [-0.30372246359194754, 0.01558228916702638] | [-0.27703971123346993, 0.0020045151030805924] | 0.9725 | 1.0 | False |
| NHL | F3WF_LGBM_FEE_EV | edge1c | 1033 | 9 | -0.1481 | [-0.29714385474669897, 0.00225711847404918] | [-0.2842209542737256, 0.010899176558801347] | 0.9720 | 1.0 | False |
| NHL | F3WF_LGBM_KELLY | edge0 | 162 | 6 | -0.2337 | [-0.4282702477276262, -0.039228637542841435] | [-0.3740219092331768, 0.11438787209746572] | 0.9910 | 1.0 | False |
| NHL | F3WF_LGBM_KELLY | edge1c | 71 | 6 | -0.2795 | [-0.5946082722398512, 0.057482144228553765] | [-0.5575221238938053, 0.2782694198623402] | 0.9375 | 1.0 | False |

## 6. Maker fill-conditional simulation (diagnostic; shadow cache <15 ET dates)
- available=True, shadow cache rows=9989, dates=10 (2026-12-08..2026-12-21), maker_claim_allowed=False, arms=16.
- Most adverse-selected arm: SHADOW|NBA_PROPS|ALL|bid n_fill=677 adverse_vs_all=0.035827797747628454 ≤? ([-0.010424352151392481, 0.0779622959742965]).

## 7. Gates, Multiplicity, Frozen Evaluator
- EDGE=False, DEPLOYABLE_FIX=False, verdict=NO EDGE.
- Formal tests=262, p available=262, BH<=0.05=0, Holm<=0.05=0.
- Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts 2026-12-03 (same structural gap as prior studies).
- Against B1_market_close alone, models passing BH q<=0.05 on both Brier and log-loss in BOTH F1 and F2: none.
- F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): none; vs B1_real_ask: none.
- F3 real-ask taker ROI arms passing BH with 15+ ET dates: 0 (any dates: 0); F1/F2 hist taker ROI arms passing BH: 0.
- Maker fill-conditional simulation diagnostic only: shadow_sim covers 10 ET dates (<15); maker_claim_allowed=False; adverse-selection pricing reported separately.
- frozen_evaluator ran=True n=23158 dates=17 returncode=0 metrics={'n': 23158, 'brier': 0.1335849790726096, 'log_loss': 0.42869698377167753, 'brier_market': 0.13338660506088607, 'brier_skill_vs_market': -0.0014872108907262316, 'ece_10bin': 0.00567719645576048, 'roi_post_fee': -0.08192550687988531, 'roi_post_fee_boot95_cluster': [-0.10148631538327266, -0.06187379837526287], 'p_value_roi_post_fee_le0': 1.0, 'hit_rate': 0.49926591242767077, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-25 00:00:00+00:00'}; blind_recompute_result=REPRO_OK_NO_EDGE.

## 8. Limitations & Next Hypothesis
- Strict F1/F2 dual-baseline (BOTH B1_market_close AND Kalshi mid) cannot be certified because historical 2023-26 Kalshi mid is absent locally; F1/F2 score tests compare against real-vig B1_market_close only.
- book_vs_kalshi_basis is unavailable on historical F1/F2 (no Kalshi mid) and NaN on historical training; it is exercised only in the F3 chronological WF models.
- F3 unified models are trained on 2025-26 historical real-vig panels with the same causal feature set; t2735u 2026-27 features come from prior box/shot/crew/injury data and are strictly pregame.
- Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker results are diagnostic only and cannot certify a maker ROI/EDGE claim.
- Exact ceil taker fee ceil(0.07*p*(1-p)*100)/100 applied to F3 real asks and historical real-vig book asks; H29 1.0854 RFQ cut does not apply to single-leg taker arms.
- Collect 15+ ET dates of shadow maker quotes to certify fill-conditional adverse-selection reduction for the fee-aware Kelly arm.
- Add historical Kalshi mid snapshots (or a forward shadow lock panel) so the strict dual-baseline F1/F2 gate can be evaluated.
- Test residual feed-forward selection heads over the fee-adjusted EV loss in a forward shadow panel.

Runtime: 176.9s | JSON: `fbq655_fbq626_c2_fee_aware_direct_ev_and_differentiable_kelly_gbdt_mlp.json` | Script: `fbq655_fbq626_c2_fee_aware_direct_ev_and_differentiable_kelly_gbdt_mlp.py`
