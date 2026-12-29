# FBQ-645: Structural Anatomy of Kalshi-vs-Sharp-Book Pricing Basis

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; strict dual-baseline F1/F2 pass=False; NO_EDGE=True).

## Summary
Decomposes `Kalshi_mid - Sharp_vig_free_fair` into series, price band, liquidity, time-to-tip, favorite/underdog, spread, latency and ladder-slope components, and benchmarks OOS walk-forward against `B1_market_close` (F1/F2) and Kalshi mid/real ask (F3).
The strict gate requires beating BOTH `B1_market_close` AND Kalshi mid on F1/F2 OOS. Local historical 2023-26 real-vig legs carry close fair only; Kalshi `quote_time_log` starts 2026-12-03, so historical Kalshi mid is absent and the dual-baseline F1/F2 gate cannot be certified. This is a structural data limit, not a falsified model.

## Coverage and mandatory guardrails
- F3 real Kalshi settled coverage: 57,456 ticker-sides, 28,844 tickers, 933 games, 20 ET dates (2026-12-03 00:00:00 to 2026-12-25 00:00:00); 15+ dates / 23k+ legs gate = True. ET slate_date uses `America/New_York`; Nov 28-29 excluded.
- F3 nearest-T-60 panel (deduplicated ticker-side rows): 55,788 side rows, 28,107 tickers, 933 games, 20 ET dates; rows with model_p = 50,034; spread <= 0.05; scalar/DNP excluded = 365 scalar result rows.
- CoS-064 Guardrail 1: `translated_main_fair` audited = 631,421; used in any ROI/EDGE claim = 0. Historical real-vig rows only (NBA=147,886, NFL=82,076, NCAAB=68,286, NHL=20,302).
- CoS-064 Guardrail 3: maker simulation ran via `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`; shadow dates = 10 (<15), so maker results are diagnostic only (maker_claim_allowed=False).
- F3 sharp-book data audit: `data/odds_hist.db` read-only earliest/latest prop snapshot = 2026-10-21T01:00:36Z; no Dec-2026 sportsbook sharp prop consensus. Raw shadow sqlite main files absent/offloaded; derived shadow parquet used. F3 prop basis therefore uses the served price-free model probability `model_p` as a disclosed proxy (not a sportsbook quote). NCAAB game total/spread/ML also uses a REAL DraftKings closing-line fair from `data/cbb/closing_lines.parquet`.

## F3 basis decomposition: Kalshi mid - model_p (YES-oriented tickers)
| series | n | dates | mean basis | mean |basis| | mean basis fav | Brier mid | Brier model | dBrier(mid-model) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KXNCAAMBTOTAL | 5062 | 18 | -0.04196 | +0.06022 | -0.00825 | 0.1256 | 0.1303 | -0.00468 |
| KXNCAAMBSPREAD | 4414 | 18 | +0.01254 | +0.07717 | -0.00895 | 0.1107 | 0.124 | -0.01322 |
| KXNBAREB | 3712 | 17 | +0.00666 | +0.04826 | +0.01418 | 0.1323 | 0.1356 | -0.00321 |
| KXNBA3PT | 3447 | 16 | -0.00257 | +0.03890 | +0.00989 | 0.133 | 0.1362 | -0.00320 |
| KXNBAPTS | 3444 | 16 | +0.01669 | +0.05609 | +0.01992 | 0.1444 | 0.1493 | -0.00487 |
| KXNBAAST | 2552 | 17 | +0.00516 | +0.05122 | +0.02171 | 0.1267 | 0.1308 | -0.00413 |
| KXNHLPTS | 2072 | 14 | +0.03940 | +0.04427 | -0.03593 | 0.1345 | 0.137 | -0.00254 |
| KXNCAAMBGAME | 357 | 19 | -0.04748 | +0.08774 | -0.02469 | 0.1365 | 0.1586 | -0.02215 |

### Structural pockets (favorite price band, time-to-tip, liquidity depth, spread, age)
| pocket | n | mean basis | mean |basis| | mean basis fav |
|---|---:|---:|---:|---:|
| favorite_price_band:0.80-0.90 | 8634 | -0.00065 | +0.04760 | +0.01226 |
| favorite_price_band:0.90-1.00 | 7638 | -0.01249 | +0.03546 | +0.02070 |
| favorite_price_band:0.70-0.80 | 5702 | +0.01051 | +0.05789 | -0.00333 |
| favorite_price_band:0.60-0.70 | 2270 | +0.01554 | +0.09705 | -0.06342 |
| favorite_price_band:0.50-0.60 | 816 | -0.00017 | +0.21248 | -0.06717 |
| time_to_tip:45-60 | 24001 | +0.00022 | +0.05587 | +0.00240 |
| time_to_tip:60-90 | 693 | -0.00139 | +0.05790 | -0.00792 |
| time_to_tip:30-45 | 186 | -0.01463 | +0.04841 | -0.00364 |
| time_to_tip:nan | 116 | -0.05851 | +0.10967 | -0.03690 |
| time_to_tip:15-30 | 64 | -0.01214 | +0.04292 | -0.01446 |
| depth_bucket:thin | 8358 | -0.00302 | +0.04748 | +0.00807 |
| depth_bucket:mid | 8352 | +0.00317 | +0.05243 | +0.00392 |
| depth_bucket:deep | 8350 | -0.00086 | +0.06837 | -0.00647 |
| spread_bucket:1c | 12654 | +0.00579 | +0.06306 | -0.00201 |
| spread_bucket:2c | 7290 | -0.00373 | +0.05226 | +0.00439 |
| spread_bucket:3c | 3304 | -0.00812 | +0.04497 | +0.00731 |
| spread_bucket:4-5c | 1812 | -0.01387 | +0.04308 | +0.00857 |
| age_bucket:5-30m | 18284 | +0.00024 | +0.05418 | +0.00868 |
| age_bucket:30-120m | 3079 | -0.01665 | +0.06538 | -0.00944 |
| age_bucket:>120m | 2982 | +0.01832 | +0.05597 | -0.02760 |
| age_bucket:<5m | 715 | -0.01912 | +0.06537 | -0.00164 |

### Side-level price band and favorite/underdog
| pocket | n | mean basis | mean |basis| | mean fav-oriented |
|---|---:|---:|---:|---:|
| side_price_band:0.10-0.25 | 11874 | -0.00974 | +0.04922 | +0.00974 |
| side_price_band:0.75-0.90 | 11518 | +0.00930 | +0.04961 | +0.00930 |
| side_price_band:0.90-1.00 | 7562 | +0.02066 | +0.03546 | +0.02066 |
| side_price_band:0.00-0.10 | 7254 | -0.02097 | +0.03521 | +0.02097 |
| side_price_band:0.25-0.40 | 5160 | +0.03167 | +0.07589 | -0.03167 |
| side_price_band:0.60-0.75 | 5002 | -0.03330 | +0.07710 | -0.03330 |
| side_price_band:0.40-0.60 | 1664 | +0.00174 | +0.21119 | -0.06898 |
| favorite_underdog_side:underdog | 25132 | -0.00181 | +0.05605 | +0.00181 |
| favorite_underdog_side:favorite | 24902 | +0.00164 | +0.05620 | +0.00164 |

### Descriptive component regression (favorite-oriented basis)
n=25,060, R2=0.02829; standardized coefficients: half_spread=+0.0007, ask_gap=+0.0007, log_volume=+0.0376, log_oi=-0.0430, log_ask_size=-0.0035, minutes_to_tip=-0.0019, model_age_min=-0.0099, abs_slope_error=-0.0040.
Correlation with |basis|: half_spread=-0.124, ask_gap=-0.124, log_volume=+0.297, log_oi=+0.296, log_ask_size=+0.156, minutes_to_tip=+0.062, model_age_min=+0.003, abs_slope_error=+0.202.

## F3 real sharp-book subset (NCAAB game total/spread/ML, DraftKings closing lines)
Matched tickers: 9,464 across 19 ET dates / 573 games; sigma_margin=11.2, sigma_total=16.53; books=['Caesars Sportsbook (Colorado)', 'Caesars Sportsbook (New Jersey)', 'DraftKings', 'ESPN BET', 'PointsBet', 'Unibet', 'accuscore'].
Identity: mean(mid-sharp)=-0.00135 = mean(mid-model)=-0.01826 + mean(model-sharp)=+0.01684; max residual=1.11e-16.
| cell | n | Brier mid | Brier sharp | dBrier(mid-sharp) | CI gid | pBrier | dLL | pLL |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| mid_vs_real_sharp | 9464 | 0.1184 | 0.1184 | -0.00007 | [-0.0005812845853143955, 0.0004481184166424385] | 0.4128 | -0.00006 | 0.4963 |
| model_vs_real_sharp | 9407 | 0.1271 | 0.1185 | +0.00858 | [0.0050092734466716535, 0.012079730487826713] | 1 | +0.03051 | 1 |
| mid_vs_model | 9407 | 0.1185 | 0.1271 | -0.00862 | [-0.012362275986540935, -0.004999597765084898] | 0.0004998 | -0.03053 | 0.0004998 |
| series:KXNCAAMBGAME (mid vs sharp) | 331 | 0.1344 | 0.135 | -0.00050 | [-0.0019193561576378905, 0.0008991087553052825] | 0.2439 | -0.00487 | 0.01399 |
| series:KXNCAAMBSPREAD (mid vs sharp) | 4091 | 0.1081 | 0.1083 | -0.00025 | [-0.0009932449021932547, 0.00044670564396473894] | 0.2839 | +0.00001 | 0.5292 |
| series:KXNCAAMBTOTAL (mid vs sharp) | 5042 | 0.1257 | 0.1256 | +0.00011 | [-0.0006053157437764808, 0.0008206371271953414] | 0.6297 | +0.00020 | 0.5802 |

## STD vs PROT audit
real_kalshi_combos leg_grades have side_ask + model_p only (no bid/mid); quote_time_log has no PROT series. Ask-minus-model is descriptive only.
| type | n | dates | series | mean ask | mean model_p | mean ask-model | median ask-model |
|---|---:|---:|---:|---:|---:|---:|---:|
| STD | 4629 | 12 | 22 | 0.8684 | 0.8786 | -0.01023 | -0.00358 |
| PROT | 265 | 1 | 4 | 0.9284 | 0.9011 | +0.02727 | +0.02556 |
| 2026-12-23 STD | 639 | - | 13 | - | - | -0.00014 | +0.00000 |
| 2026-12-23 PROT | 265 | - | 4 | - | - | +0.02727 | +0.02556 |

## Historical F1/F2 real-vig benchmark vs B1_market_close
| sport | fold | model | n | Brier B1 | Brier model | dBrier | CI gid | pBrier | dLL | pLL |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| NBA | F1 | RECAL_FAIR | 50512 | 0.2448 | 0.2445 | -0.00025 | [-0.0005177664842087872, 2.9248877373513016e-05] | 0.04048 | -0.00053 | 0.03748 |
| NBA | F2 | RECAL_FAIR | 47950 | 0.2454 | 0.2451 | -0.00027 | [-0.0005326784041817756, -1.2829843367385631e-05] | 0.02199 | -0.00055 | 0.02399 |
| NCAAB | F2 | RECAL_FAIR | 33944 | 0.2267 | 0.2268 | +0.00004 | [-0.00011317161825077233, 0.00019215748590855478] | 0.7201 | -0.00015 | 0.2959 |
| NCAAB | F2 | MODEL_FP | 33944 | 0.2267 | 0.2413 | +0.01460 | [0.012638913160803433, 0.01657919818610502] | 1 | +0.03488 | 1 |
| NCAAB | F2 | BLEND_FP | 33944 | 0.2267 | 0.2268 | +0.00003 | [-0.00012311629161412314, 0.0001913759007074897] | 0.6697 | -0.00017 | 0.2554 |
| NFL | F1 | RECAL_FAIR | 27650 | 0.2413 | 0.2414 | +0.00010 | [-7.423521729565073e-05, 0.00027366676174945685] | 0.8656 | +0.00021 | 0.8446 |
| NFL | F2 | RECAL_FAIR | 29168 | 0.2477 | 0.2477 | +0.00001 | [-1.977115689410372e-05, 3.9629560986832166e-05] | 0.7251 | +0.00002 | 0.7226 |
| NHL | F1 | RECAL_FAIR | 6070 | 0.2442 | 0.2443 | +0.00012 | [-0.0011611025179797667, 0.001395593149027696] | 0.5892 | +0.00031 | 0.5997 |
| NHL | F2 | RECAL_FAIR | 6186 | 0.2409 | 0.2399 | -0.00102 | [-0.0019204612237447723, -0.00010796456305279982] | 0.01549 | -0.00217 | 0.01399 |

Historical vig decomposition (`ask - fair`) by market/side is in the JSON; top rows:
| sport | market | side | n | mean ask-fair | Brier fair | Brier ask |
|---|---|---|---:|---:|---:|---:|
| NBA | pts | NO | 19347 | +0.03382 | 0.2492 | 0.2493 |
| NBA | pts | YES | 19347 | +0.03384 | 0.2492 | 0.2513 |
| NBA | reb | NO | 19146 | +0.03437 | 0.2467 | 0.2466 |
| NCAAB | total | NO | 11496 | +0.02371 | 0.2499 | 0.2507 |
| NCAAB | total | YES | 11496 | +0.02371 | 0.2499 | 0.2503 |
| NCAAB | spread | NO | 11476 | +0.02356 | 0.2499 | 0.2502 |
| NFL | player_reception_yds | NO | 21145 | +0.03383 | 0.2466 | 0.2476 |
| NFL | player_reception_yds | YES | 21145 | +0.03232 | 0.2466 | 0.248 |
| NFL | player_rush_yds | NO | 10105 | +0.03392 | 0.2444 | 0.2443 |
| NHL | player_points | NO | 5331 | +0.03636 | 0.2272 | 0.2269 |
| NHL | player_points | YES | 5331 | +0.02935 | 0.2272 | 0.2298 |
| NHL | player_shots_on_goal | NO | 4820 | +0.03341 | 0.2441 | 0.2436 |

## F3 head-to-head OOS vs Kalshi mid and real ask
| model | scope | n | dates | dBrier vs mid | pBrier | dLL vs mid | pLL | dBrier vs ask | pBrier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MODEL_P | ALL | 50034 | 20 | +0.00581 | 1 | +0.01938 | 1 | +0.00570 | 1 |
| MODEL_P | NBA | 26294 | 17 | +0.00382 | 1 | +0.01135 | 1 | +0.00374 | 1 |
| MODEL_P | NCAAB | 19595 | 19 | +0.00916 | 1 | +0.03256 | 1 | +0.00902 | 1 |
| MODEL_P | NHL | 4145 | 14 | +0.00254 | 0.9665 | +0.00797 | 0.953 | +0.00246 | 0.9655 |
| WF_BLEND_MP_MID | ALL | 47858 | 18 | +0.00022 | 0.9765 | +0.00077 | 0.9795 | - | - |
| WF_BLEND_MP_MID | ALL | 47858 | 18 | +0.00011 | 0.8151 | +0.00019 | 0.6477 | - | - |
| WF_BLEND_MP_MID | NBA | 25418 | - | +0.00002 | 0.5997 | +0.00004 | 0.5722 | -0.00006 | 0.2504 |
| WF_BLEND_MP_MID | NCAAB | 18811 | - | +0.00048 | 0.9795 | +0.00175 | 0.9815 | +0.00033 | 0.9195 |
| WF_BLEND_MP_MID | NHL | 3629 | - | +0.00026 | 0.8116 | +0.00079 | 0.7576 | +0.00018 | 0.7371 |
| WF_CAL_MID | ALL | 53545 | 18 | +0.00028 | 0.9895 | +0.00090 | 0.9805 | - | - |
| WF_CAL_MID | ALL | 53545 | 18 | +0.00017 | 0.9205 | +0.00024 | 0.7011 | - | - |
| WF_CAL_MID | NBA | 25418 | - | +0.00005 | 0.7256 | +0.00011 | 0.6822 | -0.00003 | 0.3993 |
| WF_CAL_MID | NCAAB | 24423 | - | +0.00053 | 0.997 | +0.00176 | 0.988 | +0.00039 | 0.974 |
| WF_CAL_MID | NHL | 3704 | - | +0.00022 | 0.7141 | +0.00065 | 0.6782 | +0.00015 | 0.6617 |
| WF_STRUCT_FIX | ALL | 47858 | 18 | +0.00023 | 0.98 | +0.00080 | 0.9805 | - | - |
| WF_STRUCT_FIX | ALL | 47858 | 18 | +0.00013 | 0.8691 | +0.00022 | 0.6757 | - | - |
| WF_STRUCT_FIX | NBA | 25418 | - | +0.00001 | 0.5612 | +0.00001 | 0.5107 | -0.00007 | 0.2209 |
| WF_STRUCT_FIX | NCAAB | 18811 | - | +0.00053 | 0.986 | +0.00187 | 0.986 | +0.00039 | 0.9475 |
| WF_STRUCT_FIX | NHL | 3629 | - | +0.00027 | 0.8126 | +0.00079 | 0.7631 | +0.00019 | 0.7131 |

## F3 taker ROI on real Kalshi asks (exact ceil fees)
| arm | n | dates | ROI | CI gid | CI date | p_roi | mean ask | hit rate |
|---|---:|---:|---:|---|---|---:|---:|---:|
| MODEL_P|margin_0.0 | 17073 | 20 | -0.04094 | [-0.05923892330007976, -0.021320910726458843] | [-0.058135455560955944, -0.021308811202961322] | 1 | 0.4463 | 0.442 |
| MODEL_P|margin_0.02 | 11537 | 20 | -0.04089 | [-0.06598470492961694, -0.015491377823016506] | [-0.06025970471113324, -0.02313279415590545] | 1 | 0.441 | 0.4376 |
| WF_BLEND_MP_MID|margin_0.0 | 1459 | 9 | -0.05939 | [-0.11660596637140269, -0.00607641232145929] | [-0.18893166484174204, -0.038581087277798465] | 0.9995 | 0.6937 | 0.6669 |
| WF_CAL_MID|margin_0.0 | 2091 | 17 | -0.06137 | [-0.10702924406309629, -0.01890492693223521] | [-0.116604839006929, -0.029239663186323924] | 0.9995 | 0.688 | 0.6609 |
| WF_STRUCT_FIX|margin_0.0 | 1513 | 10 | -0.06527 | [-0.11698985305944952, -0.011849207461344336] | [-0.19103247865867604, -0.04145002856273059] | 1 | 0.6875 | 0.657 |

## Maker diagnostics and reproducibility
Maker sim: shadow rows=9989, dates=10, maker_claim_allowed=False; diagnostic only because <15 ET dates.
| arm | n | fill rate | y_fill | adverse_vs_all | ROI fill ceil | n_dates |
|---|---:|---:|---:|---:|---:|---:|
| SHADOW|ALL|ALL|bid | 9989 | 0.1261 | 0.527 | +0.02133 | -0.00974 | 10 |
| SHADOW|ALL|ALL|bid1c | 9989 | 0.2511 | 0.5104 | +0.00471 | -0.01782 | 10 |
| SHADOW|ALL|35_95|bid | 5658 | 0.1529 | 0.6671 | -0.05087 | -0.00431 | 10 |
| SHADOW|ALL|35_95|bid1c | 5658 | 0.2743 | 0.6991 | -0.01882 | -0.00891 | 10 |
| SHADOW|ALL|80_95|bid | 2470 | 0.1012 | 0.872 | -0.00249 | +0.00308 | 10 |
| SHADOW|ALL|80_95|bid1c | 2470 | 0.2502 | 0.8738 | -0.00071 | -0.00222 | 10 |
| SHADOW|ALL|05_20|bid | 2455 | 0.07291 | 0.1341 | +0.01880 | +0.00293 | 10 |
| SHADOW|ALL|05_20|bid1c | 2455 | 0.2138 | 0.1219 | +0.00663 | -0.05269 | 10 |
| SHADOW|NBA_PROPS|ALL|bid | 5536 | 0.1223 | 0.5362 | +0.03583 | -0.03614 | 9 |
| SHADOW|NBA_PROPS|ALL|bid1c | 5536 | 0.2666 | 0.5156 | +0.01522 | -0.02921 | 9 |
| SHADOW|NBA_PROPS|35_95|bid | 2925 | 0.1494 | 0.7208 | -0.06242 | -0.03038 | 9 |
| SHADOW|NBA_PROPS|35_95|bid1c | 2925 | 0.2913 | 0.757 | -0.02621 | -0.01614 | 9 |
frozen_evaluator ran=True n=50034 rc=0; metrics={"n": "50034", "brier": 0.13443729939160529, "log_loss": 0.43306181652856457, "brier_market": 0.12863200723508014, "brier_skill_vs_market": -0.04513100806952153, "ece_10bin": 0.01352866202153867, "roi_post_fee": -0.052828197446788454, "roi_post_fee_boot95_cluster": [-0.07397312017011003, -0.030533355769522687], "p_value_roi_post_fee_le0": 1.0, "hit_rate": 0.49814126394052044, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00"}; blind_recompute result=REPRO_OK_NO_EDGE (reproduction check only); temp pred dumps deleted.

## Gates and limitations
- Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) on F1/F2 cannot be certified: local historical 2023-26 real-vig legs carry close fair only; Kalshi quote_time_log starts 2026-12-03. Same structural gap as prior FBQ studies.
- Against B1_market_close alone, historical models passing BH q<=0.05 on both Brier and log-loss: none.
- F3 score pass vs Kalshi mid (BH q<=0.05 both Brier & log-loss): none; F3 taker ROI pass BH with 15+ ET dates: 0; any dates: 0.
- Maker fill-conditional simulation diagnostic only: shadow_sim covers 10 ET dates (<15), maker_claim_allowed=False.
- F3 real sharp-book fair exists only for NCAAB game markets; prop-series basis uses the served price-free model_p proxy, disclosed as not a sportsbook quote.
- Formal multiplicity: tests=89, tested=89, BH q<=0.05 passes=2, Holm passes=0.
- F3 sharp-book caveat: real sharp fair is available only for NCAAB game markets; prop-series decomposition uses the served price-free model probability proxy (`model_p`), not a sportsbook quote, because Dec-2026 sportsbook prop consensus is absent locally.
- STD vs PROT caveat: quote_time_log has no PROT series; `real_kalshi_combos.jsonl` leg_grades has ask/model fields but no bid/mid; PROT rows with model_p exist on only ['2026-12-23'] in Dec-2026.

## Artifacts
- Script: `research/freebuff_runs/fbq645_cal_kalshi_vs_sharp_basis_decomposition_all_sports.py`
- Report: `research/freebuff_runs/fbq645_cal_kalshi_vs_sharp_basis_decomposition_all_sports.md`
- Metrics: `research/freebuff_runs/fbq645_cal_kalshi_vs_sharp_basis_decomposition_all_sports.json`
