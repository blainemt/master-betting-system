# FBQ-679 — Anytime-Valid Confidence Sequences for Real-Time Edge-Decay Detection & Automatic Strategy Kill-Switches Under Correlated Slates

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research-only offline study. Zero live wiring. Models are L2 logistic corrections on a fixed market offset logit(market): P(y=1)=sigmoid(logit(market)+b0+b_mkt*z(logit_mkt)+Xw) with causal form/creative PBP-DuckDB features and exact discrete FFT PMF features. Kill-switch uses a nonnegative martingale e-process (fixed-lambda mixture + aGRAPA) over slate-level net-of-fee returns; Ville's inequality gives anytime-valid false-halt control at alpha=0.05 (E>=20). B=2000 game- and ET-date-clustered bootstrap CIs; BH and Holm multiplicity correction across all formal cells.

## 1. Coverage & guardrails
- **Historical real-vig rows:** NBA=146,292, NHL=20,102, NFL=81,562, NCAAB=67,332. `translated_main_fair` used=0 (audited rows=631,421).
- **F3 Dec-2026 real Kalshi quotes (quote_time_log+results.jsonl, ET slate_date, spread<=0.05):** 58,873 ticker-sides, 29,553 tickers, 937 games, 20 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); gate >=15 dates & >=23k legs = **True**.
- **F3 nearest-T60 panel:** 57,180 rows, 937 games, 20 ET dates; by sport {'NBA': 27686, 'NCAAB': 25274, 'NHL': 4220}. Scalar/DNP excluded: results scalar=387.
- **Historical Kalshi mid availability:** False (F1/F2 carry close fair only); strict F1/F2 dual-baseline pass is structurally uncertifiable.
- **Creative t2735u causal features + FFT PMF:** exponentially-decayed player/team form (14/30/60d half-lives) plus new interactions (alt-curvature, shot/usage/weather/rest and PBP-derived form) and exact discrete FFT convolutions (NHL points = goals+assists Poisson components; NBA/NFL heterogeneous-period NB components).

## 2. Historical F1/F2 OOS vs B1_market_close (real-vig close)
| Sport | Fold | Arm | n | Brier delta | LL delta | Brier CI gid | LL CI gid | p_Brier | p_LL | q_BH(Brier) |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|
| NBA | F1 | STATIC_PRIOR_SEASONS | 50032 | +0.00001 | -0.00000 | [-0.00037,+0.00038] | [-0.00078,+0.00077] | 0.5197 | 0.5057 | 1.0000 |
| NBA | F1 | ONLINE_UNIFORM | 50032 | -0.00009 | -0.00020 | [-0.00038,+0.00022] | [-0.00079,+0.00043] | 0.2829 | 0.2714 | 1.0000 |
| NBA | F1 | ONLINE_HL30 | 50032 | +0.00081 | +0.00175 | [+0.00034,+0.00128] | [+0.00072,+0.00284] | 1.0000 | 1.0000 | 1.0000 |
| NBA | F2 | STATIC_PRIOR_SEASONS | 47096 | -0.00015 | -0.00031 | [-0.00046,+0.00015] | [-0.00095,+0.00033] | 0.1599 | 0.1624 | 0.9505 |
| NBA | F2 | ONLINE_UNIFORM | 47096 | -0.00029 | -0.00059 | [-0.00056,-0.00000] | [-0.00116,+0.00000] | 0.0260 | 0.0260 | 0.1711 |
| NBA | F2 | ONLINE_HL30 | 47096 | +0.00051 | +0.00114 | [-0.00007,+0.00109] | [-0.00008,+0.00240] | 0.9620 | 0.9715 | 1.0000 |
| NHL | F1 | STATIC_PRIOR_SEASONS | 6016 | +0.00351 | +0.00787 | [+0.00093,+0.00595] | [+0.00240,+0.01312] | 0.9960 | 0.9980 | 1.0000 |
| NHL | F1 | ONLINE_UNIFORM | 6016 | +0.00035 | +0.00083 | [-0.00107,+0.00174] | [-0.00208,+0.00370] | 0.6967 | 0.7191 | 1.0000 |
| NHL | F1 | ONLINE_HL30 | 6016 | +0.00451 | +0.01007 | [+0.00155,+0.00786] | [+0.00357,+0.01757] | 0.9995 | 0.9995 | 1.0000 |
| NHL | F2 | STATIC_PRIOR_SEASONS | 6124 | -0.00123 | -0.00259 | [-0.00205,-0.00037] | [-0.00429,-0.00081] | 0.0025 | 0.0020 | 0.0208 |
| NHL | F2 | ONLINE_UNIFORM | 6124 | -0.00115 | -0.00245 | [-0.00213,-0.00011] | [-0.00448,-0.00030] | 0.0165 | 0.0140 | 0.1184 |
| NHL | F2 | ONLINE_HL30 | 6124 | +0.00425 | +0.01048 | [+0.00007,+0.00914] | [+0.00070,+0.02226] | 0.9845 | 0.9900 | 1.0000 |
| NFL | F1 | STATIC_PRIOR_SEASONS | 27136 | +0.00013 | +0.00029 | [-0.00077,+0.00098] | [-0.00154,+0.00207] | 0.6732 | 0.6897 | 1.0000 |
| NFL | F1 | ONLINE_UNIFORM | 27136 | +0.00005 | +0.00012 | [-0.00079,+0.00090] | [-0.00159,+0.00183] | 0.5492 | 0.5612 | 1.0000 |
| NFL | F1 | ONLINE_HL30 | 27136 | +0.00907 | +0.05191 | [+0.00439,+0.01432] | [+0.02437,+0.08297] | 1.0000 | 1.0000 | 1.0000 |
| NFL | F2 | STATIC_PRIOR_SEASONS | 29168 | -0.00032 | -0.00065 | [-0.00107,+0.00040] | [-0.00216,+0.00082] | 0.2299 | 0.2284 | 1.0000 |
| NFL | F2 | ONLINE_UNIFORM | 29168 | -0.00034 | -0.00068 | [-0.00118,+0.00047] | [-0.00239,+0.00095] | 0.2489 | 0.2499 | 1.0000 |
| NFL | F2 | ONLINE_HL30 | 29168 | +0.00425 | +0.01091 | [+0.00171,+0.00725] | [+0.00462,+0.01823] | 1.0000 | 1.0000 | 1.0000 |
| NCAAB | F2 | STATIC_PRIOR_SEASONS | 33432 | +0.00009 | -0.00002 | [-0.00008,+0.00027] | [-0.00057,+0.00055] | 0.8791 | 0.4653 | 1.0000 |
| NCAAB | F2 | ONLINE_UNIFORM | 33432 | +0.00006 | -0.00007 | [-0.00009,+0.00022] | [-0.00055,+0.00044] | 0.8031 | 0.3913 | 1.0000 |
| NCAAB | F2 | ONLINE_HL30 | 33432 | +0.00037 | +0.00076 | [+0.00004,+0.00070] | [-0.00006,+0.00161] | 0.9865 | 0.9690 | 1.0000 |

Negative deltas mean the arm beats B1_market_close. NCAAB F1 is not estimable (no 2023-24 real-vig NCAAB panel); NFL/NCAAB use full available multi-season chronological WF folds.

## 3. F3 Dec-2026 real Kalshi asks (nearest T-60, ET slate_date)
| Sport | Arm | n | dates | vs Kalshi mid dBrier (CI gid) | vs Kalshi mid dLL | p_Brier | p_LL | vs B1 real ask dBrier | vs B1 real ask dLL |
|---|---|---:|---:|---|---|---:|---:|---|---|
| NBA | STATIC_PRIOR_SEASONS | 24386 | 17 | +0.00054 (+0.00002,+0.00106) | +0.00229 | 0.9805 | 0.9855 | +0.00047 | +0.00193 |
| NBA | ONLINE_UNIFORM | 24386 | 17 | +0.00019 (-0.00017,+0.00056) | +0.00062 | 0.8546 | 0.8436 | +0.00011 | +0.00026 |
| NBA | ONLINE_HL30 | 24386 | 17 | +0.00091 (+0.00047,+0.00136) | +0.00290 | 1.0000 | 1.0000 | +0.00083 | +0.00254 |
| NHL | STATIC_PRIOR_SEASONS | 3381 | 14 | +0.00188 (-0.00044,+0.00421) | +0.00789 | 0.9825 | 0.9890 | +0.00180 | +0.00748 |
| NHL | ONLINE_UNIFORM | 3381 | 14 | +0.00088 (-0.00038,+0.00219) | +0.00325 | 0.9855 | 0.9915 | +0.00080 | +0.00284 |
| NHL | ONLINE_HL30 | 3381 | 14 | +0.00306 (+0.00112,+0.00522) | +0.01152 | 0.9995 | 0.9990 | +0.00298 | +0.01111 |
| NCAAB | STATIC_PRIOR_SEASONS | 25274 | 19 | +0.00032 (-0.00011,+0.00077) | +0.00200 | 0.9915 | 0.9970 | +0.00018 | +0.00101 |
| NCAAB | ONLINE_UNIFORM | 25274 | 19 | +0.00013 (-0.00016,+0.00044) | +0.00081 | 0.9220 | 0.9075 | -0.00002 | -0.00018 |
| NCAAB | ONLINE_HL30 | 25274 | 19 | +0.00038 (-0.00004,+0.00081) | +0.00181 | 0.9955 | 0.9920 | +0.00023 | +0.00082 |

### F3 real-ask taker ROI (exact ceil taker fees, edge thresholds)
| Sport | Arm | threshold | n | dates | mean_ask | hit_rate | ROI | CI gid | p_ROI |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| NBA | STATIC_PRIOR_SEASONS | 0.0 | 8152 | 17 | 0.8256 | 0.8285 | -0.0134 | [-0.0252,-0.0021] | 0.9930 |
| NBA | STATIC_PRIOR_SEASONS | 0.01 | 4919 | 17 | 0.8170 | 0.8235 | -0.0093 | [-0.0232,+0.0062] | 0.9200 |
| NBA | ONLINE_UNIFORM | 0.0 | 1868 | 17 | 0.8134 | 0.8035 | -0.0285 | [-0.0523,-0.0048] | 0.9885 |
| NBA | ONLINE_UNIFORM | 0.01 | 591 | 17 | 0.8046 | 0.7716 | -0.0580 | [-0.1086,-0.0110] | 0.9955 |
| NBA | ONLINE_HL30 | 0.0 | 2750 | 17 | 0.6687 | 0.6447 | -0.0566 | [-0.0800,-0.0340] | 1.0000 |
| NBA | ONLINE_HL30 | 0.01 | 1404 | 17 | 0.6371 | 0.5969 | -0.0856 | [-0.1239,-0.0529] | 1.0000 |
| NHL | STATIC_PRIOR_SEASONS | 0.0 | 1639 | 14 | 0.8084 | 0.8023 | -0.0247 | [-0.0577,+0.0084] | 0.9670 |
| NHL | STATIC_PRIOR_SEASONS | 0.01 | 1446 | 14 | 0.8074 | 0.8105 | -0.0136 | [-0.0490,+0.0211] | 0.8381 |
| NHL | ONLINE_UNIFORM | 0.0 | 531 | 14 | 0.7703 | 0.7269 | -0.0740 | [-0.1436,-0.0143] | 1.0000 |
| NHL | ONLINE_UNIFORM | 0.01 | 308 | 11 | 0.7780 | 0.7662 | -0.0331 | [-0.1192,+0.0419] | 1.0000 |
| NHL | ONLINE_HL30 | 0.0 | 890 | 14 | 0.5748 | 0.5685 | -0.0355 | [-0.0913,+0.0160] | 0.9385 |
| NHL | ONLINE_HL30 | 0.01 | 661 | 14 | 0.5777 | 0.5749 | -0.0302 | [-0.0930,+0.0311] | 0.9040 |
| NCAAB | STATIC_PRIOR_SEASONS | 0.0 | 4846 | 19 | 0.8633 | 0.8541 | -0.0244 | [-0.0390,-0.0107] | 1.0000 |
| NCAAB | STATIC_PRIOR_SEASONS | 0.01 | 797 | 18 | 0.8620 | 0.8532 | -0.0216 | [-0.0510,+0.0066] | 0.9250 |
| NCAAB | ONLINE_UNIFORM | 0.0 | 1483 | 13 | 0.8525 | 0.8483 | -0.0188 | [-0.0424,+0.0051] | 0.9405 |
| NCAAB | ONLINE_UNIFORM | 0.01 | 190 | 3 | 0.8595 | 0.8895 | +0.0230 | [-0.0272,+0.0719] | 0.1794 |
| NCAAB | ONLINE_HL30 | 0.0 | 1867 | 10 | 0.7486 | 0.7413 | -0.0288 | [-0.0631,+0.0070] | 0.9990 |
| NCAAB | ONLINE_HL30 | 0.01 | 751 | 5 | 0.7697 | 0.7696 | -0.0197 | [-0.0748,+0.0285] | 0.9430 |

## 4. Anytime-valid confidence sequences & kill-switch
- **e-process:** H0: E[X]>=0 (positive/zero edge) rejected when nonnegative martingale wealth mixture E_t = mean_lambda prod_s (1+lambda*(m0-Y_s)) >= 20 (Ville alpha=0.05), Y=(X+1)/(U+1), U=1.4 (exact all-win template bound 1.39), m0=1/(U+1); fixed-lambda mixture [0.02..0.90] plus aGRAPA plug-in predictable betting fraction (cap 0.75, floor 0.02). Slate-level returns X_s aggregate within-ET-date games (game/date clustering), with game copula rho in {0.03,0.15}.
- **CS:** inverted mixture e-process over mean grid gives anytime-valid lower/upper bounds; upper bound < 0 is equivalent to rejecting H0 E[X]>=0 at mu=0.
- **Ledger:** cent-rounded discrete-dollar stakes (10% of bankroll per slate) from $10, $1,000 and $1,000,000; kill-switch stops betting after the trigger slate.

### 4a. Uptime on true positive-EV streams (empirical corrupted-slate templates)
| Edge (ROI/leg) | rho_g | n_reps | T | halt_rate aGRAPA | halt_rate fixmix | halt_rate peek | uptime aGRAPA | CI halt_rate |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| +0.005 | 0.03 | 300 | 200 | 0.0000 | 0.0000 | 0.2267 | 1.0000 | [+0.0000,+0.0000] |
| +0.005 | 0.15 | 300 | 200 | 0.0000 | 0.0000 | 0.1667 | 1.0000 | [+0.0000,+0.0000] |
| +0.010 | 0.03 | 300 | 200 | 0.0000 | 0.0000 | 0.1233 | 1.0000 | [+0.0000,+0.0000] |
| +0.010 | 0.15 | 300 | 200 | 0.0000 | 0.0000 | 0.1167 | 1.0000 | [+0.0000,+0.0000] |
| +0.020 | 0.03 | 300 | 200 | 0.0000 | 0.0000 | 0.0400 | 1.0000 | [+0.0000,+0.0000] |
| +0.020 | 0.15 | 300 | 200 | 0.0000 | 0.0000 | 0.0367 | 1.0000 | [+0.0000,+0.0000] |
| +0.050 | 0.03 | 300 | 200 | 0.0000 | 0.0000 | 0.0067 | 1.0000 | [+0.0000,+0.0000] |
| +0.050 | 0.15 | 300 | 200 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | [+0.0000,+0.0000] |

### 4b. Detection speed on decayed streams (pre-edge +2pp for 20 slates, then negative; T=200)
| Post edge | rho_g | n_reps | pre-halt aGRAPA | detect_rate aGRAPA | TTD median aGRAPA | TTD mean aGRAPA | TTD median fixmix | TTD median peek | TTD no-stop | power<=40 aGRAPA | power<=40 peek |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| -0.05 | 0.03 | 250 | 0.0000 | 0.1040 | 180.0 | 179.0 | 180.0 | 31.0 | 180.0 | 0.0000 | 0.7080 |
| -0.05 | 0.15 | 250 | 0.0000 | 0.1680 | 180.0 | 178.0 | 180.0 | 28.0 | 180.0 | 0.0000 | 0.7160 |
| -0.15 | 0.03 | 250 | 0.0000 | 1.0000 | 71.0 | 71.4 | 88.5 | 11.0 | 180.0 | 0.0000 | 0.9720 |
| -0.15 | 0.15 | 250 | 0.0000 | 1.0000 | 72.0 | 71.8 | 89.0 | 12.0 | 180.0 | 0.0000 | 0.9520 |
| -0.35 | 0.03 | 250 | 0.0000 | 1.0000 | 32.0 | 31.6 | 39.0 | 6.0 | 180.0 | 1.0000 | 0.9400 |
| -0.35 | 0.15 | 250 | 0.0000 | 1.0000 | 32.0 | 31.7 | 39.0 | 6.0 | 180.0 | 1.0000 | 0.9520 |

Mild -5pp decay is only 10-17% detected within 180 post-change slates (mean TTD ~178-179 slates); severe decay is caught quickly (-15pp median 71-72 slates; -35pp median 32 slates) with 100% detection and zero pre-change false halts. Naive peeking is faster (6-31 slates) but false-halts on 0-23% of positive-EV streams, versus 0% for the e-process (uptime 100%).

### 4c. Discrete-dollar ledgers ($10 / $1k / $1M), decay -15pp post-change (T=200), rho=0.15
| Bankroll | median final KS | median final no-stop | p10 final KS | p90 final KS | median maxDD KS | median maxDD no-stop | halt_rate |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 10 | 3.56 | 0.72 | 3.49 | 3.61 | 0.6611 | 0.9317 | 1.0000 |
| 1,000 | 353.45 | 68.88 | 346.85 | 358.56 | 0.6634 | 0.9352 | 1.0000 |
| 1,000,000 | 353,412.64 | 68,829.54 | 346,818.81 | 358,509.68 | 0.6635 | 0.9352 | 1.0000 |

### 4d. Real F3 Kalshi ET-slate stream replay (asks in [0.05,0.95], net of exact fees)
| Stream | n legs | slates | ROI | first halt aGRAPA | halt date | first halt fixmix | first halt peek | final CS | max slate X | min slate X |
|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| F3_POOLED_ALL | 52220 | 20 | -0.0473 | 0 | never | 0 | 5 | [-0.300,+0.500] | -0.0406 | -0.0804 |
| F3_NBA_ALL | 26459 | 17 | -0.0444 | 0 | never | 0 | 5 | [-0.300,+0.500] | -0.0373 | -0.0472 |
| F3_NHL_ALL | 4184 | 14 | -0.0432 | 0 | never | 0 | 5 | [-0.300,+0.500] | -0.0369 | -0.0496 |
| F3_NCAAB_ALL | 21577 | 19 | -0.0520 | 0 | never | 0 | 5 | [-0.300,+0.500] | -0.0406 | -0.0804 |
| F3_NBA_MODEL_EDGE0 | 2736 | 17 | -0.0569 | 0 | never | 0 | 5 | [-0.300,+0.500] | +0.0033 | -0.1891 |

## 5. Maker fill-conditional adverse-selection diagnostic
- Shadow cache rows=9989, ET dates=10 (2026-12-08..2026-12-21); maker_claim_allowed=**False** (10 dates <15 -> diagnostic only).
| Subset | Variant | n | fill_rate | y_all | y_fill | adverse_vs_all | ROI fill ceil |
|---|---|---:|---:|---:|---:|---:|---:|
| ALL | bid | 9989 | 0.1261 | 0.5057 | 0.5270 | 0.0213 | -0.0097 |
| ALL | bid1c | 9989 | 0.2511 | 0.5057 | 0.5104 | 0.0047 | -0.0178 |
| ALL | mid | 9989 | 0.2616 | 0.5057 | 0.5086 | 0.0030 | -0.0224 |
| NBA_PROPS | bid | 5536 | 0.1223 | 0.5004 | 0.5362 | 0.0358 | -0.0361 |
| NBA_PROPS | bid1c | 5536 | 0.2666 | 0.5004 | 0.5156 | 0.0152 | -0.0292 |
| NBA_PROPS | mid | 5536 | 0.2822 | 0.5004 | 0.5122 | 0.0118 | -0.0362 |

## 6. Multiplicity, gates & verdict
- Formal tests=158, tested=158, BH q<=0.05=19, Holm q<=0.05=0.
- Historical B1_market_close both-metric BH passes: ['NHL|F2|STATIC_PRIOR_SEASONS'] (strict F1/F2 dual-baseline remains False: historical Kalshi mid unavailable).
- F3 Kalshi-mid both-metric BH passes: none.
- F3 taker ROI BH passes (15+ ET dates): 0; any dates=0.
- CS kill-switch: uptime>=95% BH passes=8/8; TTD reduction BH passes=6; ledger wealth preservation BH passes=3.
- Frozen evaluator: ran=True, n=24386, metrics={'n': 24386, 'brier': 0.13385994028845985, 'log_loss': 0.42974045157523094, 'brier_market': 0.13302830722545722, 'brier_skill_vs_market': -0.0062515496163773054, 'ece_10bin': 0.006420669015054096, 'roi_post_fee': -0.0852302844751761, 'roi_post_fee_boot95_cluster': [-0.1045025043165413, -0.06679513607316198], 'p_value_roi_post_fee_le0': 1.0, 'hit_rate': 0.49926187156565244, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-25 00:00:00+00:00'}; blind_recompute=REPRO_OK_NO_EDGE.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

### Why it missed
- Strict dual-baseline (BOTH B1_market_close AND Kalshi mid) OOS on F1/F2 cannot be certified because local 2023-26 historical real-vig legs carry close fair only; Kalshi quote_time_log starts 2026-12-03. The kill-switch is a risk-control mechanism and does not itself create a pricing EDGE; F3 real-ask taker ROI stays negative after fees.

### Next hypothesis
- Test the anytime-valid CS kill-switch as a live-execution overlay on a strategy that first passes a genuine dual-baseline OOS pricing gate once historical Kalshi mid quotes are available, and blend the e-process with a fill-conditional maker adverse-selection stream covering 15+ ET dates.

## Artifacts
- `research/freebuff_runs/fbq679_anytime_valid_confidence_sequence_live_drawdown_stop.py`
- `research/freebuff_runs/fbq679_anytime_valid_confidence_sequence_live_drawdown_stop.json`
- `research/freebuff_runs/fbq679_anytime_valid_confidence_sequence_live_drawdown_stop.md`

