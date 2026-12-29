# FBQ-513: Conditional 2H-vs-1H Live Fatigue, Altitude & Eastward-Travel Decay on NBA Halftime Lines

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Parent FBQ-472 was NO EDGE on 48-minute pregame closing Brier. This child tests whether conditioning on 1H score/pace/starter minutes reveals a 2H-minus-1H fade for fatigued teams that is underpriced in live halftime lines vs B1_market_close.

Artifacts: `fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay.py`, `fbq513_fbq472_c1_nba_2h_vs_1h_live_fatigue_altitude_decay.json`, this report, and a 5-line verified summary in `MASTER_FINDINGS.md`.

## 1. Coverage and data audit
- **F3 coverage gate:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03..2026-12-25); results.jsonl rows=30,799, settled binary=30,434, settled ET dates=21; gate=True.
- **Guardrail 1 (real-vig):** fs_parlay_legs NBA audit `{'nba_rows': 779307, 'price_source_counts': {'translated_main_fair': 631421, 'consensus_main': 147886}, 'translated_main_fair_used': 0}`; translated_main_fair rows used=0. F1/F2 use real ESPN/DraftKings closing lines; F3 uses real Kalshi asks only.
- **Historical games:** n=3,648 by season {'2023-24': 1216, '2024-25': 1220, '2025-26': 1212}; dropped missing close=1.
- **Historical 1H split availability:** {'2023-24': 0, '2024-25': 0, '2025-26': 2450}. 2023-24/2024-25 1H team scores/plays are absent locally (same structural limit documented by FBQ-494). So the 1H-conditioned 2H-vs-1H mechanism is tested on 2025-26 (mechanism + supplementary chronological OOS) and Dec-2026 F3 live halftime lines; F1/F2 walk-forward tests use pregame fatigue/altitude/travel + historical rolling fade features vs B1_market_close.
- **F3 pregame player props:** n=26817, dates=16, games=104, dnp_dropped=0, box_cov=1.000.
- **F3 live halftime panel:** earliest period==3 snapshot per event; events=116, ET dates=19, lines=4031, markets={'TOTAL': 2476, 'SPREAD': 1555}, h1_join_cov=0.857, fatigue_cov=1.000.
- **Guardrail 2 (ET):** all UTC timestamps converted to America/New_York ET `slate_date`; Nov 28-29 excluded.

## 2. Mechanism: 2H-minus-1H fade conditional on 1H stats (2025-26)
- Panel: games=1231, team-rows=2462, h1_total_mean=116.29, h2_total_mean=114.91, h1_starter_min_cov=0.995 (mean=74.78 min), h1_3p_pct_cov=0.995.
- Fatigue rates: road_b2b=0.092, three_in_four=0.269, altitude_visitor=0.033, east_tz2=0.044.

Unconditional and conditional (controls: h1_total, h1_pace, h1_starter_min) fade differences; negative = fatigued team fades more. p is one-sided in the hypothesized negative-fade direction (positive coef with p=1.0 means the opposite of fade). Top 12 cells by |coef|:
- Conditional fade cells=20; negative-and-significant fade cells=0; positive-and-significant reverse-fade cells=2 ([('altitude_visitor', 'fade_for', 3.71), ('altitude_visitor', 'fade_total', 6.08)]).
- Supplementary 2025-26 chronological 2H model OOS R2 vs naive: total=0.0285, margin=-0.0245; F3 live primary model Brier=0.1320 vs real-ask market Brier=0.1264, ROI_post_fee=-4.16%.
| fatigue | outcome | n | coef | CI95 (gid) | p |
|---|---|---|---|---|---|
| altitude_visitor | fade_total | 2450 | 6.0836 | [3.0701, 9.4208] | 1.000 |
| altitude_visitor | fade_for | 2450 | 3.7076 | [1.2659, 6.3748] | 1.000 |
| east_tz2 | fade_margin | 2420 | 2.1324 | [-1.3527, 5.6529] | 0.890 |
| altitude_visitor | fade_margin | 2450 | 1.3316 | [-2.5110, 5.2850] | 0.745 |
| east_tz2 | fade_for | 2420 | 1.1937 | [-0.8311, 3.2295] | 0.876 |
| road_b2b | fade_margin | 2450 | -0.7729 | [-3.2836, 1.7977] | 0.259 |
| road_b2b | fade_total | 2450 | 0.7408 | [-0.9891, 2.5879] | 0.800 |
| fatigue_stack | fade_margin | 2450 | 0.6302 | [-1.0505, 2.2931] | 0.756 |
| three_in_four | fade_total | 2450 | 0.6170 | [-0.8321, 2.0222] | 0.797 |
| fatigue_stack | fade_for | 2450 | 0.5277 | [-0.7239, 1.6707] | 0.790 |
| fatigue_stack | fade_total | 2450 | 0.4251 | [-1.2299, 2.1861] | 0.684 |
| three_in_four | fade_for | 2450 | 0.2677 | [-0.7366, 1.2942] | 0.695 |

F3 descriptive (away-team fatigue, uncond mean diff; n_fat/n_nofat):
| fatigue | outcome | n_fat | n_nofat | diff |
|---|---|---|---|---|
| road_b2b | fade_for | 14 | 182 | -0.8681 |
| road_b2b | fade_total | 14 | 182 | -0.8901 |
| road_b2b | fade_margin | 14 | 182 | -0.8462 |
| road_b2b | fade_3p | 14 | 182 | -0.0083 |
| three_in_four | fade_for | 34 | 162 | -1.7582 |
| three_in_four | fade_total | 34 | 162 | 0.0421 |
| three_in_four | fade_margin | 34 | 162 | -3.5585 |
| three_in_four | fade_3p | 34 | 162 | -0.0169 |
| east_tz2 | fade_for | 11 | 185 | -3.8880 |
| east_tz2 | fade_total | 11 | 185 | -0.7450 |
| east_tz2 | fade_margin | 11 | 185 | -7.0310 |
| east_tz2 | fade_3p | 11 | 185 | -0.0185 |
| fatigue_stack | fade_for | 19 | 177 | 0.0690 |
| fatigue_stack | fade_total | 19 | 177 | 2.7606 |
| fatigue_stack | fade_margin | 19 | 177 | -2.6227 |

## 3. Historical F1/F2 OOS vs B1_market_close (real closing lines, alt thresholds)
### total
| Fold | n_train | n_test | games | dates | B1 Brier | B1 logloss | sigma | df |
|---|---|---|---|---|---|---|---|---|
| F1 | 6016 | 6100 | 1220 | 163 | 0.24160 | 0.67618 | 17.713 | 25.0 |
| F2 | 12116 | 6060 | 1212 | 163 | 0.24159 | 0.67616 | 17.644 | 25.0 |

Top F1/F2 features by OOS dBrier vs B1_market_close (negative = better):
| Fold | Feature | dBrier | dLogLoss | coef |
|---|---|---|---|---|
| F1 | away_t_q4_fade10 | -0.000320 | -0.000656 | 0.0176 |
| F1 | away_altitude_visitor | -0.000288 | -0.000592 | 0.0322 |
| F1 | away_stack_alt30 | -0.000288 | -0.000592 | 0.0322 |
| F1 | away_three_in_four | -0.000182 | -0.000374 | -0.0127 |
| F1 | away_b2b | -0.000156 | -0.000320 | -0.0136 |
| F1 | away_fatigue_stack | -0.000115 | -0.000236 | -0.0142 |
| F2 | away_altitude_visitor | -0.000638 | -0.001323 | 0.0626 |
| F2 | away_stack_alt30 | -0.000638 | -0.001323 | 0.0626 |
| F2 | away_alt_x_q4_fade | -0.000404 | -0.000868 | 0.0608 |
| F2 | away_t_bench_share10 | -0.000169 | -0.000348 | -0.0160 |
| F2 | away_rest_days | -0.000078 | -0.000161 | -0.0102 |
| F2 | away_t_starter_trunc | -0.000063 | -0.000128 | -0.0267 |

### spread
| Fold | n_train | n_test | games | dates | B1 Brier | B1 logloss | sigma | df |
|---|---|---|---|---|---|---|---|---|
| F1 | 5988 | 6100 | 1220 | 163 | 0.23231 | 0.65708 | 13.610 | 25.0 |
| F2 | 12088 | 6060 | 1212 | 163 | 0.23389 | 0.66031 | 13.586 | 25.0 |

Top F1/F2 features by OOS dBrier vs B1_market_close (negative = better):
| Fold | Feature | dBrier | dLogLoss | coef |
|---|---|---|---|---|
| F1 | rest_adv | -0.000221 | -0.000474 | 0.0406 |
| F1 | away_t_q4_fade_trend | -0.000205 | -0.000443 | -0.0210 |
| F1 | home_b2b | -0.000146 | -0.000304 | -0.0361 |
| F1 | away_rest_days | -0.000133 | -0.000284 | -0.0155 |
| F1 | away_b2b | -0.000111 | -0.000228 | 0.0439 |
| F1 | away_alt_x_q4_fade | -0.000090 | -0.000202 | -0.0218 |
| F2 | away_t_pace10 | -0.000279 | -0.000586 | 0.0348 |
| F2 | home_fatigue_stack | -0.000272 | -0.000590 | -0.0454 |
| F2 | away_four_in_six | -0.000199 | -0.000420 | 0.0304 |
| F2 | home_b2b | -0.000138 | -0.000299 | -0.0455 |
| F2 | away_t_3p_trend | -0.000129 | -0.000283 | -0.0153 |
| F2 | away_tz_abs | -0.000112 | -0.000241 | 0.0099 |

## 4. F3 Dec-2026 real-ask taker ROI (live halftime + pregame props)
- Live halftime unconditional: n=6908, games=98, dates=17, hit=0.500, mean_ask=0.507, ROI=-4.16% gidCI=[-4.24%, -4.08%] dateCI=[-4.27%, -4.06%].

Live taker arms (exact ceil 0.07 fee; both gid and ET-date clustered 95% CI):
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI | q_BH(gid) |
|---|---|---|---|---|---|---|---|---|---|
| best_side_tau00 | 2686 | 98 | 17 | 0.382 | 0.371 | -1.22% | [-12.30%, 9.69%] | [-14.71%, 9.65%] | 1.000 |
| best_side_tau02 | 2142 | 96 | 17 | 0.380 | 0.361 | 0.77% | [-13.23%, 13.75%] | [-14.49%, 13.05%] | 1.000 |
| all_edges_tau00 | 2686 | 98 | 17 | 0.382 | 0.371 | -1.22% | [-12.17%, 9.32%] | [-13.27%, 9.18%] | 1.000 |
| all_edges_tau02 | 2142 | 96 | 17 | 0.380 | 0.361 | 0.77% | [-12.29%, 13.06%] | [-15.78%, 12.90%] | 1.000 |
| total_best_tau00 | 1704 | 90 | 16 | 0.327 | 0.348 | -9.83% | [-23.82%, 3.91%] | [-24.20%, 2.14%] | 1.000 |
| total_best_tau02 | 1385 | 90 | 16 | 0.314 | 0.332 | -9.64% | [-25.92%, 6.46%] | [-28.50%, 5.33%] | 1.000 |
| spread_best_tau00 | 982 | 87 | 12 | 0.477 | 0.412 | 11.46% | [-5.01%, 27.08%] | [-3.67%, 23.01%] | 0.929 |
| spread_best_tau02 | 757 | 73 | 12 | 0.499 | 0.413 | 16.16% | [-4.58%, 34.81%] | [-2.64%, 29.29%] | 0.801 |
| fat_away_fatigue_stack>=1_best_tau00 | 844 | 29 | 11 | 0.392 | 0.396 | -4.59% | [-22.06%, 12.34%] | [-22.68%, 8.40%] | 1.000 |
| fat_away_fatigue_stack>=2_best_tau00 | 264 | 9 | 4 | 0.280 | 0.360 | -25.30% | [-67.15%, 6.58%] | [-82.03%, 5.93%] | 1.000 |
| fat_away_b2b_best_tau00 | 422 | 14 | 5 | 0.367 | 0.380 | -7.04% | [-36.81%, 21.26%] | [-47.50%, 12.64%] | 1.000 |
| fat_away_three_in_four_best_tau00 | 365 | 12 | 6 | 0.277 | 0.367 | -27.69% | [-61.81%, -0.61%] | [-69.61%, -7.22%] | 1.000 |
| fat_away_altitude_visitor_best_tau00 | 106 | 4 | 4 | 0.406 | 0.385 | 1.49% | [-32.00%, 31.67%] | [-32.00%, 38.75%] | 1.000 |
| fat_away_east_tz2_best_tau00 | 250 | 9 | 6 | 0.484 | 0.445 | 5.14% | [-17.79%, 30.94%] | [-24.51%, 28.68%] | 1.000 |
| fat_under_total_tau00 | 173 | 14 | 9 | 0.295 | 0.361 | -21.50% | [-53.19%, 1.14%] | [-48.64%, -5.09%] | 1.000 |
| fat_home_spread_tau00 | 119 | 14 | 9 | 0.277 | 0.264 | -0.72% | [-75.36%, 66.51%] | [-73.22%, 65.60%] | 1.000 |

Secondary pregame player-prop taker arms:
| Arm | n | games | dates | hit | mean ask | ROI | gid CI | date CI | q_BH(gid) |
|---|---|---|---|---|---|---|---|---|---|
| yes_80_92_all | 2439 | 104 | 16 | 0.860 | 0.863 | -1.65% | [-3.28%, 0.03%] | [-3.26%, 0.12%] | 1.000 |
| yes_80_92_fatigue_stack_count_>=1 | 1029 | 99 | 16 | 0.854 | 0.862 | -2.31% | [-5.34%, 0.51%] | [-4.65%, 0.17%] | 1.000 |
| yes_80_92_three_in_four_==1 | 488 | 31 | 6 | 0.842 | 0.863 | -3.76% | [-8.16%, 0.20%] | [-7.04%, -0.32%] | 1.000 |
| yes_80_92_altitude_visitor_==1 | 42 | 4 | 3 | 0.857 | 0.862 | -1.99% | [-8.80%, 7.62%] | [-11.08%, 10.91%] | 1.000 |
| yes_80_92_east_tz2_==1 | 149 | 12 | 8 | 0.893 | 0.863 | 2.07% | [-4.13%, 8.00%] | [-2.77%, 7.69%] | 1.000 |
| yes_80_92_b2b_==1 | 244 | 19 | 4 | 0.840 | 0.863 | -3.94% | [-11.62%, 2.56%] | [-8.65%, 2.26%] | 1.000 |
| yes_35_65_all | 649 | 103 | 16 | 0.439 | 0.444 | -5.39% | [-14.15%, 3.27%] | [-12.14%, 1.88%] | 1.000 |
| yes_35_65_fatigue_stack_count_ge1 | 271 | 69 | 14 | 0.399 | 0.447 | -14.64% | [-30.54%, -0.14%] | [-31.97%, -1.43%] | 1.000 |
| yes_35_65_three_in_four_ge1 | 134 | 29 | 6 | 0.381 | 0.445 | -18.15% | [-45.81%, 6.11%] | [-59.10%, -5.31%] | 1.000 |
| yes_35_65_east_tz2_ge1 | 43 | 11 | 8 | 0.442 | 0.450 | -5.99% | [-33.98%, 37.25%] | [-29.79%, 41.41%] | 1.000 |
| no_35_65_fatigue_stack_count_ge1 | 247 | 67 | 14 | 0.547 | 0.527 | 0.01% | [-12.34%, 13.89%] | [-13.11%, 14.62%] | 1.000 |
| no_35_65_three_in_four_ge1 | 116 | 28 | 6 | 0.595 | 0.532 | 7.75% | [-13.78%, 29.03%] | [-5.14%, 35.95%] | 1.000 |
| no_35_65_east_tz2_ge1 | 47 | 12 | 8 | 0.489 | 0.515 | -8.51% | [-37.98%, 17.91%] | [-45.29%, 14.36%] | 1.000 |

## 5. Multiplicity and gate verdict
- Formal tests=626 (finite p=626); BH q<=0.05=0; Holm p<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Hist F1 checks={'delta_brier|gid': False, 'delta_brier|date': False, 'delta_logloss|gid': False, 'delta_logloss|date': False}; F2 checks={'delta_brier|gid': False, 'delta_brier|date': False, 'delta_logloss|gid': False, 'delta_logloss|date': False}; hist_score_pass=False.
- F3 ROI pass=False; pass arms=[].
- Best F1/F2 dBrier=-0.000638 (F2|total|away_altitude_visitor|delta_brier|gid); best F3 ROI=16.16% (F3LIVE|spread_best_tau02|gid, n=757, dates=12).
- **EDGE=False**, **DEPLOYABLE_FIX=False**, **Verdict=NO EDGE**.
- Diagnosis: Historical 1H team scores only exist locally for 2025-26 (2023-24/2024-25 absent); 1H-conditioned 2H fade tested on 2025-26 mechanism + supplementary chronological split + Dec-2026 F3 live lines. In 2025-26 the conditional 2H-minus-1H fade hypothesis is not supported: negative-and-significant fade cells=0 of 20, while altitude visitors show a significant positive reverse-fade in 2H scoring; supplementary 2H total model OOS R2=0.0285 (tiny) and margin R2=-0.0245 (negative). On Dec-2026 F3 real Kalshi asks the live halftime model underperforms the market (Brier 0.1320 vs 0.1264; uncond ROI -4.16%) and no F3 arm passes the 15-ET-date + both-cluster CI>0 + BH q<=0.05 gate. No F1/F2 1H-conditioned model can be certified because 2023-24/2024-25 1H outcomes are missing locally.
- Next testable mechanism: acquire/backfill 2023-24 and 2024-25 NBA 1H play-by-play linescores (ESPN summary archive) so the identical 2H-vs-1H fatigue conditional can be walk-forward trained on 2023-24/24-25 and OOS-tested on 2025-26 with live-halftime proxy baselines, and add real live 2H player-prop quote logs (currently only pregame props and live TOTAL/SPREAD are available).

## 6. Guardrail-3 shadow maker diagnostic
- No maker-priced ROI or |Delta_AS| gate claim is made: shadow_sim cache has 10 ET dates (<14/15-date gate), so maker fill-conditional cells are diagnostic only.
- ok=True, shadow_cache_rows=9989, shadow ET dates=10 (<15-date gate -> diagnostic only), NBA rows=5536, NBA dates=9.
- **NBA_ALL**: n=5536, dates=9, fills(bid)=677, fill_rate=0.122, y_all=0.5004, y_fill=0.5362, AS=0.0358, ROI_fill=-3.61% gidCI=[-9.20%, 1.70%]; 1c fills=1476 ROI_fill_1c=-2.92%.
- **NBA_35_65_ALL**: n=419, dates=9, fills(bid)=80, fill_rate=0.191, y_all=0.4916, y_fill=0.4500, AS=-0.0416, ROI_fill=-4.94% gidCI=[-33.49%, 21.89%]; 1c fills=130 ROI_fill_1c=-2.42%.
- **NBA_80_92_YES**: n=881, dates=9, fills(bid)=143, fill_rate=0.162, y_all=0.8558, y_fill=0.8462, AS=-0.0097, ROI_fill=-1.55% gidCI=[-9.29%, 5.09%]; 1c fills=283 ROI_fill_1c=-1.53%.

## 7. Frozen evaluator + blind recompute
- Primary F3 live prediction table: variant=f3_live_halftime_fade_model, raw_rc=0, blind_result=PROMOTE_OK, metrics={"n": 6908, "hit_rate": 0.5, "brier": 0.1319971197819767, "brier_model": 0.1319971197819767, "brier_market": 0.1264394614939201, "brier_skill_vs_market": -0.04395509299384237, "log_loss": 0.410910814520107, "log_loss_market": 0.39323036892320407, "ece_10bin": 0.028002111528973785, "roi_pre_fee": -0.013807832432988061, "roi_post_fee": -0.04158053193112923, "cluster_col": "gid", "n_clusters": 98}.
- Temp prediction CSV/claims deleted after evaluation; only compact JSON/MD/scripts remain.

Guardrails: read-only inputs; odds_hist.db not opened/written; no live wiring/API/secrets/bets/git push.

