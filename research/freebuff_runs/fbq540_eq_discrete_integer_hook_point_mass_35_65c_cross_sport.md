# FBQ-540 Discrete Integer Boundary P(X=N) & Half-Point Hook Pricing (35-65c Cross-Sport)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; tests=1490, BH q<=0.05=37, Holm p<=0.05=0).

## 1. Coverage & Guardrails

- F3 full coverage gate=True | quote_time_log rows=2,958,020, unique_legs=65,478, ET dates=24 (2026-12-03 00:00:00 .. 2026-12-26 00:00:00); results.jsonl rows=30,799, settled ET dates=22.
- Real-vig audit: translated_main_fair rows banned total=631421, NBA banned=631421, used=0; NBA consensus_main rows=73943; NCAAB spread hit agreement=1.0000, total hit agreement=1.0000.
- ET slate_date joins: game_start_utc -> America/New_York; Nov 28-29 excluded; DNP excluded; spread<=0.05, 35-65c, exact ceil taker fee (0.07).

## 2. Methods

- PMFs: Hurdle-NB2 and CMP for count props/totals; Skellam-OT (empirical margin-variance kappa + OT mixture) for spreads. Historical F1/F2 folds: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; chronological, zero gid overlap. Models benchmarked vs B1_market_close (real-vig); residual/shape logistic calibrations anchored to B1_market_close; F3 ladder models anchored to each ladder's main-line B1_market_close devig mid; hidden-lock hook mass = model_tail(lower rung) - model_tail(upper rung) vs market implied integer mass.
- Cluster bootstrap B=2000 by game (gid) and ET date; BH and Holm multiplicity across all formal cells; creative boundary-shape features (z at integer N, local density, prior hook mass, dispersion ratio, rest/context interactions) WF-tested as CRE_ ablation on props.

## 3. Historical OOS F1/F2 vs B1_market_close

- Matched F1&F2 pass specs=False (F1=False, F2=True); pass tests=28.
| stat | fold | model | metric | n | delta_loss | CI_gid | p | q_BH |
|---|---|---|---|---|---|---|---|---|
| NFL|player_receptions | F2 | CRE_CMP_RESID | logloss | 2813 | -0.02749 | [-0.036114571551958956, -0.019005221610219985] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CMP_RESID | logloss | 2813 | -0.02399 | [-0.03210636988273512, -0.015839734726695108] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_CMP_RAW | logloss | 2813 | -0.02282 | [-0.0364162392956228, -0.010475622921042656] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_NB2_RESID | logloss | 2813 | -0.01777 | [-0.025557439612547472, -0.009517377551322431] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | NB2_RESID | logloss | 2813 | -0.01654 | [-0.02420497817976113, -0.008921733057054265] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_CMP_SHAPE | logloss | 2813 | -0.01328 | [-0.019323706922493418, -0.007225063443553442] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_CMP_RESID | brier | 2813 | -0.01278 | [-0.01703042446388744, -0.008638965899237863] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CMP_RESID | brier | 2813 | -0.01124 | [-0.01495045879941603, -0.0074309092024913296] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_CMP_RAW | brier | 2813 | -0.01041 | [-0.015753808520550028, -0.00505584496806728] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CMP_SHAPE | logloss | 2813 | -0.00964 | [-0.014858255718652246, -0.004264266539075613] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_NB2_RESID | brier | 2813 | -0.00884 | [-0.01244084922453558, -0.005247721945646278] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | NB2_RESID | brier | 2813 | -0.00795 | [-0.011500806691273383, -0.004467939930963994] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CRE_CMP_SHAPE | brier | 2813 | -0.00647 | [-0.00926908731060111, -0.003782369274553623] | 0.0005 | 0.0266 |
| NFL|player_receptions | F2 | CMP_SHAPE | brier | 2813 | -0.00479 | [-0.007242009652478288, -0.002321464012601314] | 0.0005 | 0.0266 |
| NFL|player_reception_yds | F2 | CRE_NB2_RESID | brier | 7793 | -0.00501 | [-0.008444675468814689, -0.0016650058291805484] | 0.0020 | 0.0693 |
| NFL|player_reception_yds | F2 | CRE_NB2_RESID | logloss | 7793 | -0.01027 | [-0.017647192009342262, -0.0029746214827475275] | 0.0025 | 0.0846 |
| NBA|tpm | F2 | CMP_RESID | brier | 5188 | -0.00092 | [-0.0016215083556103233, -0.0002506596175007227] | 0.0030 | 0.0951 |
| NBA|tpm | F2 | CMP_RESID | logloss | 5188 | -0.00191 | [-0.003396141336624575, -0.00044340480922732756] | 0.0040 | 0.1103 |
| NFL|player_reception_yds | F2 | NB2_RESID | brier | 7793 | -0.00404 | [-0.0070019829735387725, -0.0009487670771154828] | 0.0050 | 0.1221 |
| NFL|player_reception_yds | F2 | NB2_RESID | logloss | 7793 | -0.00820 | [-0.014307316472109142, -0.001857642710670004] | 0.0065 | 0.1354 |

## 4. F3 Ladder Hook Mass & Taker ROI

- F3 scored 35-65c rows=25,139; rungs=13,210; multi-rung ladders=2,256; adjacent hook boundaries=6,111; boundaries with |model-market mass|>=2c=1,738.
| cell | boundaries | frac>=2c | mean|diff| | mkt_mass | model_mass |
|---|---|---|---|---|---|
| NBA|prop_assists | 54 | 18.52% | 0.0137 | 0.2681 | 0.2654 |
| NBA|prop_points | 116 | 52.59% | 0.0240 | 0.2630 | 0.2484 |
| NBA|prop_rebounds | 177 | 29.38% | 0.0151 | 0.2372 | 0.2367 |
| NBA|prop_threes | 238 | 96.64% | 0.1280 | 0.2377 | 0.1099 |
| NBA|spread | 895 | 0.78% | 0.0058 | 0.0325 | 0.0307 |
| NBA|total | 678 | 3.54% | 0.0073 | 0.0454 | 0.0400 |
| NCAAB|spread | 1145 | 76.68% | 0.0368 | 0.0931 | 0.0576 |
| NCAAB|total | 2283 | 11.56% | 0.0112 | 0.0618 | 0.0525 |
| NFL|spread | 183 | 33.88% | 0.0183 | 0.0428 | 0.0333 |
| NFL|total | 192 | 5.21% | 0.0070 | 0.0415 | 0.0396 |
| NHL|spread | 17 | 52.94% | 0.0194 | 0.1356 | 0.1550 |
| NHL|total | 133 | 98.50% | 0.0435 | 0.1218 | 0.1567 |

Top F3 taker ROI arms (real asks, net of exact ceil fee):
| arm | n | dates | avg_ask | hit | ROI | CI_gid | q_BH |
|---|---|---|---|---|---|---|---|
| PRIMARY_HOOK|thr0.01|NCAAB|total | 39 | 14 | 0.422 | 0.538 | 21.81% | [-0.13445606516989697, 0.5832844142710467] | 0.8325 |
| ANCHOR_CMP|thr0.02|ALL|ALL | 82 | 14 | 0.640 | 0.720 | 9.00% | [-0.07565184986697245, 0.2294435751500248] | 0.9680 |
| RAW_TOTAL|thr0.02|NHL|total | 101 | 19 | 0.499 | 0.554 | 6.79% | [-0.12764868990981001, 0.2653286133191427] | 1.0000 |
| ANCHOR_CMP|thr0.02|NBA|prop_points | 48 | 14 | 0.644 | 0.708 | 6.75% | [-0.13821624365828147, 0.2566760917373546] | 1.0000 |
| ANCHOR_CMP|thr0.01|NBA|prop_points | 48 | 14 | 0.644 | 0.708 | 6.75% | [-0.1435385131049873, 0.26844519627107116] | 1.0000 |
| RAW_SKEL|thr0.02|NBA|spread | 766 | 18 | 0.506 | 0.560 | 6.48% | [-0.11475603399355777, 0.2446720682107349] | 1.0000 |
| RAW_SKEL|thr0.01|NBA|spread | 818 | 18 | 0.507 | 0.559 | 5.93% | [-0.10609945330947682, 0.22655204009945473] | 1.0000 |
| ANCHOR_CMP|thr0.01|ALL|ALL | 100 | 16 | 0.639 | 0.690 | 4.70% | [-0.10520062386886984, 0.18854834701235335] | 1.0000 |
| ANCHOR_CMP|thr0.01|NBA|prop_rebounds | 40 | 13 | 0.633 | 0.675 | 3.37% | [-0.18003000067211283, 0.2373770901588119] | 1.0000 |
| ANCHOR_TOTAL|thr0.01|NCAAB|total | 82 | 15 | 0.397 | 0.427 | 2.46% | [-0.23148012058799675, 0.28139687652234446] | 1.0000 |
| PRIMARY|thr0.01|NCAAB|total | 82 | 15 | 0.397 | 0.427 | 2.46% | [-0.24421631837932326, 0.28359636245004477] | 1.0000 |
| ANCHOR_NB2|thr0.02|NHL|prop_points | 84 | 14 | 0.378 | 0.405 | 1.80% | [-0.25628093813467456, 0.27441122994169576] | 1.0000 |
| PRIMARY|thr0.02|NHL|prop_points | 84 | 14 | 0.378 | 0.405 | 1.80% | [-0.2407479928677547, 0.2874253935673371] | 1.0000 |
| RAW_TOTAL|thr0.01|NHL|total | 132 | 19 | 0.496 | 0.523 | 1.29% | [-0.15510127707190013, 0.19814887919970067] | 1.0000 |
| RAW_TOTAL|thr0.02|NBA|total | 601 | 18 | 0.493 | 0.517 | 0.96% | [-0.1716074706360272, 0.1958338124257406] | 1.0000 |
| RAW_NB2|thr0.02|NHL|prop_points | 124 | 14 | 0.455 | 0.476 | 0.17% | [-0.2138796659492347, 0.2160295095584913] | 1.0000 |
| RAW_NB2|thr0.02|NBA|prop_points | 1037 | 17 | 0.412 | 0.432 | 0.07% | [-0.06313719971040628, 0.06506781906462171] | 1.0000 |
| RAW_CMP|thr0.01|NBA|prop_points | 1126 | 17 | 0.411 | 0.429 | -0.36% | [-0.06471512204491543, 0.05729841709994171] | 1.0000 |
| RAW_CMP|thr0.02|NBA|prop_points | 1030 | 17 | 0.406 | 0.424 | -0.39% | [-0.06940489522545015, 0.06235872378985402] | 1.0000 |
| RAW_NB2|thr0.01|NBA|prop_points | 1132 | 17 | 0.415 | 0.431 | -0.97% | [-0.0655593643813359, 0.05131580642291613] | 1.0000 |
| RAW_TOTAL|thr0.01|NBA|total | 641 | 18 | 0.493 | 0.505 | -1.52% | [-0.18654725225273344, 0.16481823408556445] | 1.0000 |
| ANCHOR_NB2|thr0.01|NHL|prop_points | 89 | 14 | 0.381 | 0.393 | -1.82% | [-0.2751436801110789, 0.22471863382409113] | 1.0000 |
| PRIMARY|thr0.01|NHL|prop_points | 89 | 14 | 0.381 | 0.393 | -1.82% | [-0.2700942795775833, 0.2285076520370637] | 1.0000 |
| RAW_NB2|thr0.01|NHL|prop_points | 129 | 14 | 0.454 | 0.465 | -1.88% | [-0.2131133753530111, 0.17628376184038386] | 1.0000 |
| RAW_CMP|thr0.02|NHL|prop_points | 129 | 14 | 0.454 | 0.465 | -1.88% | [-0.2123653182254317, 0.17522152462374202] | 1.0000 |
- Taker ROI both-cluster pass=False (15d=0, gid-only=0); maker pass=False.

Top F3 Brier/logloss deltas vs real Kalshi devig mid (negative=better):
| cell | model | metric | n | delta_loss | CI_gid | q_BH |
|---|---|---|---|---|---|---|
| NHL|spread | ANCHOR_SKEL | logloss | 209 | -0.00125 | [-0.0038090759959470643, 0.001521492089182134] | 0.8017 |
| NHL|spread | ANCHOR_SKEL | brier | 209 | -0.00058 | [-0.0017931644148862257, 0.0006917076320147297] | 0.8024 |
| NBA|prop_rebounds | ANCHOR_NB2 | brier | 2782 | -0.00011 | [-0.0003596730608613311, 0.00012373878039388395] | 0.8024 |
| NBA|prop_rebounds | ANCHOR_NB2 | logloss | 2782 | -0.00025 | [-0.0007961605588042456, 0.000324901538579216] | 0.8068 |
| NBA|prop_threes | ANCHOR_CMP | brier | 2693 | -0.00011 | [-0.000461038665253244, 0.00025754803346364057] | 0.9538 |
| NBA|prop_threes | ANCHOR_CMP | logloss | 2693 | -0.00024 | [-0.0009786949736960869, 0.0005584799846064525] | 0.9569 |
| NBA|prop_rebounds | ANCHOR_CMP | logloss | 2782 | -0.00038 | [-0.001754741613939194, 0.0009971306267710577] | 0.9934 |
| NHL|prop_points | ANCHOR_CMP | logloss | 239 | -0.00000 | [-3.4608331551585405e-06, 1.18702198576517e-10] | 0.9934 |
| NHL|total | RAW_TOTAL | logloss | 523 | -0.00109 | [-0.014822142346700082, 0.012912457819529915] | 1.0000 |
| NBA|total | ANCHOR_TOTAL | logloss | 1499 | -0.00053 | [-0.0030498362403213247, 0.001912642696792677] | 1.0000 |
| NHL|total | RAW_TOTAL | brier | 523 | -0.00044 | [-0.007276065909994923, 0.0059541950869048685] | 1.0000 |
| NBA|total | ANCHOR_TOTAL | brier | 1499 | -0.00027 | [-0.001445954652329358, 0.0009472230713609643] | 1.0000 |
| NBA|prop_rebounds | ANCHOR_CMP | brier | 2782 | -0.00016 | [-0.0007974892979819124, 0.0004307038676813258] | 1.0000 |
| NBA|prop_assists | ANCHOR_CMP | logloss | 2210 | -0.00014 | [-0.0007421924347893696, 0.0005536699415498176] | 1.0000 |
| NBA|prop_assists | ANCHOR_CMP | brier | 2210 | -0.00007 | [-0.0003413652261080601, 0.0002245473578074288] | 1.0000 |

## 5. Maker / Adverse Selection

- shadow_sim rows=9989, matched arms=46, shadow dates=10 (<15 => diagnostic only); |Delta_AS| reduction pass=False (n=0).
- maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched.

## 6. Verification

- frozen_evaluator primary F3 rows=25139; blind_recompute={"result": "PROMOTE_OK", "preds": "/workspace/master-betting/research/freebuff_runs/fbq540_work/tmp_preds_primary.csv", "preds_sha256": "f3d53eeda8815c94547c203bd8dc2016192281a2c6a8de21bf85f3de0f2521c6", "claimed": "/workspace/master-betting/research/freebuff_runs/fbq540_work/tmp_claimed.json", "tol": 0.01, "n_recomputed": 25139, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-24)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 25139, "claimed": 25139.0, "units": "count", "recomputed": 25139, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.24259329, "claimed": 0.24259329, "units": "fraction", "

## 7. Verdict & Gates

- **NO EDGE** | EDGE=False, DEPLOYABLE_FIX=False; EDGE = F1&F2 both-cluster Brier/log-loss improvement vs B1_market_close (real-vig) AND positive net-of-fee real-ask taker (15+ ET dates) or fill-conditional maker ROI (BH q<=0.05). DEPLOYABLE FIX = hist matched or fill-conditional |Delta_AS| reduction (BH q<=0.05).
- Next: Test whether Kalshi ladder step-2 missing half-point interpolation differs from exact discrete boundary mass in game totals/spreads, and test cross-book consensus hook jumps against real Kalshi ladder quotes.
