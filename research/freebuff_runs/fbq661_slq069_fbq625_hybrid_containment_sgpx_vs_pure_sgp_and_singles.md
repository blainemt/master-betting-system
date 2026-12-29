# FBQ-661: SLQ-069 x FBQ-625 Hybrid: Containment-Seeded 3-4 Leg SGPx (PTS+3PM Core + 1-2 Disjoint-Game High-Prob Legs) vs Pure 2-Leg SGP & Singles

**Verdict: DEPLOYABLE FIX** (EDGE=False, DEPLOYABLE_FIX=True; generated 2026-12-26T05:21:36.789687+00:00)

## Executive summary
- F3 coverage gate=True (Dec settled ET dates=20, valid settled ticker-sides=58148, matched F3 legs=26824, dates=17, games=105).
- Formal tests=170 (BH<=0.05=119, Holm<=0.05=0); B=2000 gid/ET-date clustered bootstrap.
- Prompt-gate edge cells=['core_oo', 'hyb3_oo', 'core_uu', 'hyb3_uu']; strict CoS-088 edge cells=[]; deployable cells=['core_uu', 'hyb3_uu'].
- F3 hp 80-92c real Kalshi legs: n=6585 hit=0.8565 fair=0.8560 (calibrated, no standalone edge).

## Data and fixed split
- Read-only inputs: `research/freebuff_runs/fs_parlay_legs.parquet` (real-vig `consensus_main` NBA core; translated_main_fair rows used=0, banned rows=631421), `fs_nba_base.parquet` (historical alt-line band legs + causal features), `data/odds_hist.db` (`?mode=ro` schema audit only), `data/real_kalshi_combos.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- Expanding WF: F1 (2023-24 -> 2024-25), F2 (2023-24..2024-25 -> 2025-26), F3 = Dec-2026 real Kalshi asks (17 matched ET dates, 20 settled ET dates); Nov 28-29 excluded; zero gid overlap; ET slate_date = UTC -> America/New_York; DNP excluded.
- Historical high-prob 80-92c legs: real-vig main-line-implied alt-line fair (fs_nba_base distribution-implied; probability tests only, no historical ROI/EDGE claim). F3 high-prob legs: real Kalshi asks in [0.80, 0.92].

## RFQ multiplier audit and CoS-088 caveat
- Pregame priced combos=183, direct 2-leg pregame rows=1, containment rows=50 (median n_legs=+43.5), containment OO n=18 per-leg median=+1.01357, pair2 median=+1.02732.
- Pricing used: empirical per-leg cut 1.0142^k (k=2,3,4) and H29 constant 1.0854. CoS-088: 0 real 2-leg containment RFQ quotes; n=56 containment rows are multi-leg cross-game parlays (median 43.5 legs). 1.0142^k is an nth-root smear, not a real 2-leg SGP price; fair-correlation M_train and break-even cut reported for every cell.

## Historical F1/F2 walk-forward OOS (real-vig consensus_main product B1)
| fold | cell | model | n | hit | mean B1 | mean model | dBrier vs B1 | CI_gid dBrier | dLL vs B1 | dBrier vs CONST_CORR | CI_gid corr |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---|
| F1 | hp_single | HP_CAL | 60635 | +0.855 | +0.860 | +0.850 | -0.00004 | [-0.00017, +0.00007] | -0.00035 | n/a | n/a |
| F1 | core_oo | COP_T4 | 5842 | +0.344 | +0.240 | +0.341 | -0.01102 | [-0.01323, -0.00888] | -0.02765 | n/a | n/a |
| F1 | hyb3_oo | COP_T4+HP_CAL | 5488 | +0.291 | +0.206 | +0.290 | -0.00725 | [-0.00925, -0.00530] | -0.02038 | -0.00027 | [-0.00067, +0.00010] |
| F1 | hyb4_oo | COP_T4+HP_CAL | 4302 | +0.242 | +0.177 | +0.246 | -0.00440 | [-0.00620, -0.00269] | -0.01347 | -0.00005 | [-0.00043, +0.00033] |
| F1 | core_uu | COP_T4 | 5838 | +0.404 | +0.260 | +0.399 | -0.02075 | [-0.02386, -0.01762] | -0.04983 | n/a | n/a |
| F1 | hyb3_uu | COP_T4+HP_CAL | 5484 | +0.349 | +0.224 | +0.339 | -0.01548 | [-0.01804, -0.01273] | -0.04068 | -0.00016 | [-0.00087, +0.00054] |
| F1 | hyb4_uu | COP_T4+HP_CAL | 4299 | +0.297 | +0.192 | +0.288 | -0.01110 | [-0.01371, -0.00855] | -0.03248 | -0.00069 | [-0.00146, +0.00005] |
| F2 | hp_single | HP_CAL | 57850 | +0.860 | +0.860 | +0.853 | -0.00001 | [-0.00011, +0.00010] | -0.00022 | n/a | n/a |
| F2 | core_oo | COP_T4 | 5476 | +0.352 | +0.242 | +0.344 | -0.01222 | [-0.01450, -0.01000] | -0.03097 | n/a | n/a |
| F2 | hyb3_oo | COP_T4+HP_CAL | 5221 | +0.303 | +0.208 | +0.293 | -0.00889 | [-0.01085, -0.00693] | -0.02493 | -0.00009 | [-0.00052, +0.00035] |
| F2 | hyb4_oo | COP_T4+HP_CAL | 3886 | +0.254 | +0.179 | +0.250 | -0.00573 | [-0.00768, -0.00390] | -0.01765 | -0.00008 | [-0.00053, +0.00035] |
| F2 | core_uu | COP_T4 | 5476 | +0.407 | +0.258 | +0.398 | -0.02229 | [-0.02583, -0.01901] | -0.05336 | n/a | n/a |
| F2 | hyb3_uu | COP_T4+HP_CAL | 5221 | +0.348 | +0.222 | +0.339 | -0.01590 | [-0.01889, -0.01282] | -0.04147 | +0.00007 | [-0.00058, +0.00076] |
| F2 | hyb4_uu | COP_T4+HP_CAL | 3886 | +0.313 | +0.191 | +0.289 | -0.01445 | [-0.01754, -0.01143] | -0.04195 | -0.00007 | [-0.00075, +0.00065] |

## F3 Dec-2026 real Kalshi asks (main lines; 1.0854 and 1.0142^k cuts; exact ceil taker fees)
| cell | model | n | dates | hit | mean mid | mean model | dBrier vs mid | CI_gid | dLL vs mid | dBrier vs devig | dBrier vs CONST_CORR | ROI const | ROI emp | ROI fair-corr | M_be | M_be CI_gid |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| core_oo | COP_T4 | 1172 | 16 | +0.264 | +0.188 | +0.252 | -0.00661 | [-0.00992, -0.00345] | -0.02406 | -0.00661 | -0.00102 | +16.575% | +22.735% | -7.269% | +1.275 | [+1.206, +1.340] |
| hyb3_oo | COP_T4+HP_CAL | 1159 | 15 | +0.247 | +0.162 | +0.215 | -0.00711 | [-0.01000, -0.00427] | -0.02543 | -0.00711 | +0.00232 | +24.793% | +29.623% | +0.074% | +1.369 | [+1.280, +1.447] |
| hyb4_oo | COP_T4+HP_CAL | 1079 | 12 | +0.212 | +0.141 | +0.186 | -0.00523 | [-0.00771, -0.00290] | -0.02115 | -0.00523 | +0.00099 | +21.234% | +24.267% | -1.994% | +1.327 | [+1.229, +1.423] |
| core_uu | COP_T4 | 1171 | 16 | +0.392 | +0.320 | +0.408 | -0.00574 | [-0.00985, -0.00167] | -0.01765 | -0.00574 | -0.02160 | +4.635% | +10.185% | -23.337% | +1.138 | [+1.101, +1.178] |
| hyb3_uu | COP_T4+HP_CAL | 1158 | 15 | +0.348 | +0.275 | +0.349 | -0.00586 | [-0.00971, -0.00193] | -0.01611 | -0.00586 | -0.01356 | +6.303% | +10.482% | -22.202% | +1.156 | [+1.105, +1.202] |
| hyb4_uu | COP_T4+HP_CAL | 1078 | 12 | +0.296 | +0.236 | +0.297 | -0.00412 | [-0.00777, -0.00043] | -0.01466 | -0.00412 | -0.01396 | +4.280% | +6.935% | -23.260% | +1.133 | [+1.070, +1.199] |

### F3 ROI clustered CIs (emp cut / constant cut / fair-corr)
| cell | ROI emp | CI_gid | CI_date | ROI const | CI_gid | ROI fair-corr | CI_gid | CI_date |
|---|---:|---|---|---:|---|---:|---|---|
| core_oo | +22.735% | [+11.63%, +33.83%] | [+13.01%, +32.61%] | +16.575% | [+6.93%, +26.56%] | -7.269% | [-15.67%, +0.88%] | [-14.56%, +0.28%] |
| hyb3_oo | +29.623% | [+17.30%, +41.66%] | [+19.92%, +41.15%] | +24.793% | [+13.13%, +36.43%] | +0.074% | [-9.65%, +9.53%] | [-7.01%, +8.86%] |
| hyb4_oo | +24.267% | [+9.11%, +39.20%] | [+13.23%, +37.12%] | +21.234% | [+6.68%, +35.22%] | -1.994% | [-13.44%, +9.49%] | [-10.44%, +7.88%] |
| core_uu | +10.185% | [+4.20%, +16.03%] | [+4.33%, +17.05%] | +4.635% | [-1.00%, +10.40%] | -23.337% | [-27.53%, -18.99%] | [-27.58%, -18.59%] |
| hyb3_uu | +10.482% | [+2.88%, +18.33%] | [+3.50%, +18.17%] | +6.303% | [-1.62%, +13.80%] | -22.202% | [-27.93%, -16.56%] | [-27.36%, -16.38%] |
| hyb4_uu | +6.935% | [-3.50%, +17.38%] | [-5.87%, +22.66%] | +4.280% | [-5.42%, +14.09%] | -23.260% | [-30.40%, -16.19%] | [-32.86%, -12.13%] |

### F3 singles (no RFQ cut, taker fee)
| arm | n | dates | hit | mean ask | ROI | CI_gid | CI_date |
|---|---:|---:|---:|---:|---:|---|---|
| core_singles_oo | 2344 | 16 | +0.436 | +0.442 | -5.406% | [-9.40%, -1.17%] | [-9.60%, -1.25%] |
| core_singles_uu | 2342 | 16 | +0.564 | +0.574 | -4.794% | [-7.98%, -1.56%] | [-7.83%, -1.65%] |
| hp_singles | 6585 | 17 | +0.856 | +0.864 | -2.218% | [-3.22%, -1.25%] | [-3.59%, -1.03%] |

## Architecture E[log W]/slate and M1 turnover-matched controls (F3 real asks)
| arm | B0 | logW/slate | ROI | P(ruin) | M1 logW | delta vs M1 | CI_date delta |
|---|---:|---:|---:|---:|---:|---:|---|
| oo|PURE_2LEG_SGP | 25 | -0.00720 | -18.470% | +0.00 | -0.00720 | +0.00000 | [+0.00000, +0.00000] |
| oo|PURE_2LEG_SGP | 100 | -0.00592 | -33.415% | +0.00 | -0.00172 | -0.00419 | [-0.01014, +0.00483] |
| oo|PURE_2LEG_SGP | 250 | -0.00487 | -24.753% | +0.00 | -0.00300 | -0.00187 | [-0.00448, +0.00197] |
| oo|HYBRID_3LEG | 25 | +0.01625 | +48.948% | +0.00 | +0.01625 | +0.00000 | [+0.00000, +0.00000] |
| oo|HYBRID_3LEG | 100 | +0.00378 | +38.490% | +0.00 | +0.00445 | -0.00067 | [-0.00225, +0.00019] |
| oo|HYBRID_3LEG | 250 | +0.00587 | +41.877% | +0.00 | +0.00518 | +0.00070 | [-0.00347, +0.00642] |
| oo|HYBRID_4LEG | 25 | -0.01602 | -38.448% | +0.00 | -0.01602 | +0.00000 | [+0.00000, +0.00000] |
| oo|HYBRID_4LEG | 100 | -0.00373 | -38.448% | +0.00 | -0.00373 | +0.00000 | [+0.00000, +0.00000] |
| oo|HYBRID_4LEG | 250 | -0.00527 | -42.168% | +0.00 | -0.00492 | -0.00035 | [-0.00339, +0.00432] |
| oo|CORE_SINGLES | 25 | -0.01788 | -20.582% | +0.00 | -0.01788 | +0.00000 | [+0.00000, +0.00000] |
| oo|CORE_SINGLES | 100 | -0.00401 | -20.582% | +0.00 | -0.00401 | +0.00000 | [+0.00000, +0.00000] |
| oo|CORE_SINGLES | 250 | -0.00157 | -20.582% | +0.00 | -0.00157 | +0.00000 | [+0.00000, +0.00000] |
| uu|PURE_2LEG_SGP | 25 | +0.00546 | +15.492% | +0.00 | +0.00546 | +0.00000 | [+0.00000, +0.00000] |
| uu|PURE_2LEG_SGP | 100 | +0.00626 | +21.290% | +0.00 | +0.00401 | +0.00225 | [-0.00123, +0.00690] |
| uu|PURE_2LEG_SGP | 250 | +0.00724 | +22.376% | +0.00 | +0.00350 | +0.00374 | [+0.00117, +0.00656] |
| uu|HYBRID_3LEG | 25 | +0.03767 | +135.490% | +0.00 | +0.03767 | +0.00000 | [+0.00000, +0.00000] |
| uu|HYBRID_3LEG | 100 | +0.02326 | +121.898% | +0.00 | +0.02373 | -0.00047 | [-0.00137, +0.00000] |
| uu|HYBRID_3LEG | 250 | +0.02945 | +130.781% | +0.00 | +0.02926 | +0.00018 | [-0.00695, +0.00524] |
| uu|HYBRID_4LEG | 25 | +0.02717 | +84.795% | +0.00 | +0.02717 | +0.00000 | [+0.00000, +0.00000] |
| uu|HYBRID_4LEG | 100 | +0.01563 | +88.319% | +0.00 | +0.00312 | +0.01252 | [-0.00416, +0.03535] |
| uu|HYBRID_4LEG | 250 | +0.01341 | +65.757% | +0.00 | +0.01365 | -0.00024 | [-0.00085, +0.00014] |
| uu|CORE_SINGLES | 25 | +0.00704 | +10.635% | +0.00 | +0.00704 | +0.00000 | [+0.00000, +0.00000] |
| uu|CORE_SINGLES | 100 | +0.00184 | +10.635% | +0.00 | +0.00184 | +0.00000 | [+0.00000, +0.00000] |
| uu|CORE_SINGLES | 250 | +0.00074 | +10.635% | +0.00 | +0.00074 | +0.00000 | [+0.00000, +0.00000] |
| hp|HP_SINGLES | 25 | -0.01026 | -14.286% | +0.00 | -0.01026 | +0.00000 | [+0.00000, +0.00000] |
| hp|HP_SINGLES | 100 | -0.00240 | -14.286% | +0.00 | -0.00240 | +0.00000 | [+0.00000, +0.00000] |
| hp|HP_SINGLES | 250 | -0.00095 | -14.286% | +0.00 | -0.00095 | +0.00000 | [+0.00000, +0.00000] |

- Historical F1/F2 architecture diagnostic (core real ask, hp fair zero-vig; not a real-ask ROI claim): {"F1|oo|core": {"log_w_per_slate": 0.004132318213691048, "roi": 0.2606605150918302}, "F1|oo|hyb3": {"log_w_per_slate": -0.0015794389575843884, "roi": -0.1872376072248348}, "F1|oo|hyb4": {"log_w_per_slate": 0.0029626941582444476, "roi": 0.35106194161896}, "F1|uu|core": {"log_w_per_slate": 0.0056173478395924676, "roi": 0.18145257231946132}, "F1|uu|hyb3": {"log_w_per_slate": 0.00245433040094562, "roi": 0.145162590561453}, "F1|uu|hyb4": {"log_w_per_slate": -0.0006129201873554008, "roi": -0.03850910469358112}, "F2|oo|core": {"log_w_per_slate": 0.00496848908312113, "roi": 0.3316334697280689}, "F2|oo|hyb3": {"log_w_per_slate": 0.006468515688256468, "roi": 0.6096705105816312}, "F2|oo|hyb4": {"log_w_per_slate": -9.34954576087244e-05, "roi": -0.011969856965755823}, "F2|uu|core": {"log_w_per_slate": 0.0028670377846582427, "roi": 0.0923383942838207}, "F2|uu|hyb3": {"log_w_per_slate": 0.0016558675309630145, "roi": 0.08218249965897698}, "F2|uu|hyb4": {"log_w_per_slate": 0.005783107211972774, "roi": 0.33541332238676297}}

## Creative causal variables (t2735u) univariate WF residual logit on 4-leg hybrid vs B1
| sport | cell | variable | F1 n | F1 dBrier | F2 n | F2 dBrier | F2 CI_gid | weight(F2) |
|---|---|---|---:|---:|---:|---:|---|---:|
| NBA | hyb4_oo | hp_fair_min | 4302 | -0.00447 | 3886 | -0.00578 | [-0.00766, -0.00385] | +0.049 |
| NBA | hyb4_oo | hp_fair_mean | 4302 | -0.00442 | 3886 | -0.00571 | [-0.00763, -0.00377] | +0.033 |
| NBA | hyb4_oo | hp_n_no | 4302 | -0.00435 | 3886 | -0.00569 | [-0.00760, -0.00389] | -0.014 |
| NBA | hyb4_oo | hp_rest_mean | 4302 | -0.00435 | 3886 | -0.00565 | [-0.00742, -0.00383] | -0.000 |
| NBA | hyb4_oo | hp_b2b_count | 4302 | -0.00433 | 3886 | -0.00569 | [-0.00746, -0.00388] | -0.010 |
| NBA | hyb4_oo | hp_pace_mean | 4302 | -0.00433 | 3886 | -0.00565 | [-0.00744, -0.00379] | -0.004 |
| NBA | hyb4_oo | prior_min_cv | 4302 | -0.00446 | 3886 | -0.00562 | [-0.00745, -0.00387] | +0.042 |
| NBA | hyb4_uu | hp_fair_min | 4299 | -0.01076 | 3886 | -0.01457 | [-0.01775, -0.01135] | -0.007 |
| NBA | hyb4_uu | hp_fair_mean | 4299 | -0.01074 | 3886 | -0.01455 | [-0.01775, -0.01135] | +0.003 |
| NBA | hyb4_uu | hp_n_no | 4299 | -0.01093 | 3886 | -0.01434 | [-0.01753, -0.01116] | -0.054 |
| NBA | hyb4_uu | hp_rest_mean | 4299 | -0.01072 | 3886 | -0.01435 | [-0.01773, -0.01105] | +0.037 |
| NBA | hyb4_uu | hp_b2b_count | 4299 | -0.01043 | 3886 | -0.01440 | [-0.01765, -0.01123] | -0.037 |
| NBA | hyb4_uu | hp_pace_mean | 4299 | -0.01075 | 3886 | -0.01461 | [-0.01780, -0.01127] | +0.009 |
| NBA | hyb4_uu | prior_min_cv | 4299 | -0.01067 | 3886 | -0.01460 | [-0.01794, -0.01120] | +0.022 |

## Gate checks (F3 cells with real-ask coverage)
| cell | model | F1 B1 | F2 B1 | F3 Kalshi mid | F3 devig | F3 const-corr | F3 15+ dates | F3 emp ROI | F3 const ROI | F3 fair-corr ROI | deployable | prompt edge | strict EDGE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| core_oo | COP_T4 | True | True | True | True | False | True | True | True | False | False | True | False |
| hyb3_oo | COP_T4+HP_CAL | True | True | True | True | False | True | True | True | False | False | True | False |
| hyb4_oo | COP_T4+HP_CAL | True | True | True | True | False | False | False | False | False | False | False | False |
| core_uu | COP_T4 | True | True | True | True | True | True | True | False | False | True | True | False |
| hyb3_uu | COP_T4+HP_CAL | True | True | True | True | True | True | True | False | False | True | True | False |
| hyb4_uu | COP_T4+HP_CAL | True | True | False | False | True | False | False | False | False | False | False | False |

## Frozen evaluator / blind recompute / maker diagnostic
{
 "frozen_evaluator": {
  "preds_rows": 1159,
  "variant": "FBQ661_PRIMARY_F3_OOS",
  "panel": "hyb3_oo",
  "metrics": {
   "n": 1159,
   "hit_rate": 0.24676445211389128,
   "brier": 0.15480795778514647,
   "log_loss": 0.4799054431558289,
   "brier_model": 0.15480795778514647,
   "brier_market": 0.15884040411612033,
   "brier_skill_vs_market": 0.02538677960064828,
   "roi_post_fee": 0.29623477247906105,
   "p_value_roi_post_fee_le0": 0.0004997501249375312
  }
 },
 "blind_recompute": {
  "result": "PROMOTE_OK",
  "tol": 0.01,
  "n_recomputed": 1159,
  "split": {
   "status": "CLEAN",
   "checks": [
    "dates parseable (2026-12-03 .. 2026-12-23)"
   ]
  },
  "comparisons": [
   {
    "claim_path": "n",
    "metric": "n",
    "claimed_raw": 1159,
    "claimed": 1159.0,
    "units": "count",
    "recomputed": 1159,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "hit_rate",
    "metric": "hit_rate",
    "claimed_raw": 0.24676445211389128,
    "claimed": 0.24676445211389128,
    "units": "fraction",
    "recomputed": 0.24676445211389128,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "brier_model",
    "metric": "brier_model",
    "claimed_raw": 0.15480795778514647,
    "claimed": 0.15480795778514647,
    "units": "fraction",
    "recomputed": 0.15480795778514647,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "roi_post_fee",
    "metric": "roi_post_fee",
    "claimed_raw": 0.29623477247906105,
    "claimed": 0.29623477247906105,
    "units": "fraction",
    "recomputed": 0.29623477247906105,
    "diff": 0.0,
    "status": "MATCH"
   },
   {
    "claim_path": "log_loss",
    "metric": "log_loss",
    "claimed_raw": 0.4799054431558289,
    "claimed": 0.4799054431558289,
    "units": "fraction",
    "recomputed": 0.4799054431558289,
    "diff": 0.0,
    "status": "MATCH"
   }
  ],
  "blocks": [],
  "notes": [
   "split column 'split' has no recognizable train/test labels (labels seen: f3_oos)"
  ]
 }
}

Shadow maker fill-conditional diagnostic (diagnostic only, no maker ROI claim): {"available": true, "maker_roi_claim": false, "diagnostic_only": true, "shadow_cache_rows": 9989, "shadow_dates": ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-12", "2026-12-13", "2026-12-16", "2026-12-17", "2026-12-18", "2026-12-21"], "shadow_n_dates": 10, "lt15_dates_diagnostic_only": true, "maker_fill_simulator_loaded": true, "maker_fee_ceil_fn": true, "fill_at_L_bid": {"n": 9989, "n_fill": 1260, "n_ask_crosses_bid_pretip": 1260, "fill_rule_equals_min_ask_le_L": true, "E_y_fill": 0.526984126984127, "E_y_nofill": 0.5025776148470615, "E_y_all": 0.5056562218440285, "adverse_selection_delta_fill_minus_all": 0.021327905140098524, "adverse_selection_delta_fill_minus_nofill": 0.02440651213706546, "band_80_92": {"point": {"n": 2022, "n_fill": 226, "fill_rate": 0.11177052423343224, "y_all": 0.8610286844708209, "y_fill": 0.8584070796460177, "y_unfilled": 0.861358574610245, "adverse_vs_all": -0.0026216048248032253, "adverse_vs_unfilled": -0.002951494964227308, "mean_ask": 0.8689960435212661, "mean_p_cal": 0.8457898167165384, "n_p_cal": 1945, "p_cal_coverage": 0.9619188921859545, "realized_hit_rate": 0.8610286844708209, "realized_minus_ask": -0.007967359050445107, "tail_bust_rate": 0.13897131552917907, "roi_uncond_ceil": 0.00043097256141357774, "roi_fill_ceil": -0.004719885081058909, "roi_fill_ceil_07": -0.007520335601371072, "roi_fill_exact": 0.004388275922689322, "roi_fill_fee0": 0.006955257967403724, "n_games": 309, "n_dates": 10, "close_price": 0.8506577645895153, "edge_cents_fill": -0.002250684943497552}, "ci_gid": {"n_clusters": 309, "fill_rate": [0.09045420290302865, 0.13378088533347213], "y_fill": [0.8074057084607544, 0.9041815476190476], "y_all": [0.8456740627663906, 0.8768875232574782], "adverse_vs_all": [-0.0504270274701704, 0.041116098033771455], "adverse_vs_unfilled": [-0.05629440912641526, 0.046223034730818416], "realized_minus_ask": [-0.02310416351009387, 0.007639972880216943], "tail_bust_rate": [0.12311247674252183, 0.15432593723360943], "roi_fill_ceil": [-0.06243185152110765, 0.04635997839069654], "roi_uncond_ceil": [-0.017045988713634677, 0.018513719086301034], "p_roi_fill_pos": 0.5662168915542228, "p_rma_two": 0.303848075962019}, "ci_date": {"n_clusters": 10, "fill_rate": [0.08899172838545108, 0.1424822867396458], "y_fill": [0.8372093023255814, 0.878384236837994], "y_all": [0.8441208446305518, 0.8755071411045218], "adverse_vs_all": [-0.026493429795473433, 0.023003350639810512], "adverse_vs_unfilled": [-0.029635846648088816, 0.025841210290170703], "realized_minus_ask": [-0.023352180936995155, 0.00515987905384976], "tail_bust_rate": [0.12449285889547827, 0.1558791553694482], "roi_fill_ceil": [-0.030254203816179177, 0.016754127023192837], "roi_uncond_ceil": [-0.017248065567189944, 0.014967088889710265], "p_roi_fill_pos": 0.6811594202898551, "p_rma_two": 0.25487256371814093}}}, "fill_at_L_plus_1c": {"n": 9989, "n_fill": 2508, "n_ask_crosses_bid_pretip": 2508, "fill_rule_equals_min_ask_le_L": true, "E_y_fill": 0.5103668261562998, "E_y_nofill": 0.5040769950541372, "E_y_all": 0.5056562218440285, "adverse_selection_delta_fill_minus_all": 0.004710604312271327, "adverse_selection_delta_fill_minus_nofill": 0.006289831102162635, "band_80_92": {"point": {"n": 2022, "n_fill": 530, "fill_rate": 0.26211671612265086, "y_all": 0.8610286844708209, "y_fill": 0.8566037735849057, "y_unfilled": 0.8626005361930295, "adverse_vs_all": -0.004424910885915234, "adverse_vs_unfilled": -0.005996762608123762, "mean_ask": 0.8689960435212661, "mean_p_cal": 0.8457898167165384, "n_p_cal": 1945, "p_cal_coverage": 0.9619188921859545, "realized_hit_rate": 0.8610286844708209, "realized_minus_ask": -0.007967359050445107, "tail_bust_rate": 0.13897131552917907, "roi_uncond_ceil": -0.005818900290659501, "roi_fill_ceil": -0.010418937181219761, "roi_fill_ceil_07": -0.01289326636662102, "roi_fill_exact": -0.0013512498471300214, "roi_fill_fee0": 0.001146687836288263, "n_games": 309, "n_dates": 10, "close_price": 0.8560682492581602, "edge_cents_fill": -0.009464475673254471}, "ci_gid": {"n_clusters": 309, "fill_rate": [0.23543489956317612, 0.28779104546682627], "y_fill": [0.8284600389863548, 0.886076560285421], "y_all": [0.8456740627663906, 0.8768875232574782], "adverse_vs_all": [-0.030038639270032672, 0.020348892914169373], "adverse_vs_unfilled": [-0.04046267215107466, 0.027250979898487925], "realized_minus_ask": [-0.02310416351009387, 0.007639972880216943], "tail_bust_rate": [0.12311247674252183, 0.15432593723360943], "roi_fill_ceil": [-0.04325445178946253, 0.023642254107107123], "roi_uncond_ceil": [-0.023276852329857635, 0.012269978688441178], "p_roi_fill_pos": 0.7206396801599201, "p_rma_two": 0.303848075962019}, "ci_date": {"n_clusters": 10, "fill_rate": [0.22948983239082427, 0.2987037771388916], "y_fill": [0.8403837719298246, 0.8711808684334157], "y_all": [0.8441208446305518, 0.8755071411045218], "adverse_vs_all": [-0.022607654566387848, 0.014924111642140669], "adverse_vs_unfilled": [-0.02987412173453369, 0.020756396035597337], "realized_minus_ask": [-0.023352180936995155, 0.00515987905384976], "tail_bust_rate": [0.12449285889547827, 0.1558791553694482], "roi_fill_ceil": [-0.030020471686772982, 0.007359428040395405], "roi_uncond_ceil": [-0.023635970921865836, 0.009086729637850987], "p_roi_fill_pos": 0.8580709645177411, "p_rma_two": 0.25487256371814093}}}, "note": "Fill-conditional diagnostic only (<15 ET dates in shadow cache; no maker ROI/EDGE claim); strict min-side pre-tip ask <= limit at bid and bid+1c."}

## Why it missed and next hypothesis
- Why it missed: DEPLOYABLE_FIX from probability cells=['core_uu', 'hyb3_uu']; no EDGE because strict CoS-088 gate fails (correlation-aware baseline or fair-correlation-priced ROI not significant).
- Next hypothesis: Run a zero-fill, read-only RFQ probe of real 2-leg containment and 3-4 leg hybrid SGP quotes vs fair-correlation M_train pricing over >=15 ET dates, and require a true per-leg RFQ quote rather than nth-root smear.

## Guardrails
- Research only; read-only SQLite schema audit only (no DB writes); no bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push.
- CoS-064: translated_main_fair rows banned and used=0; real-vig consensus_main / real Kalshi asks only; exact ceil taker fees; ET slate_date from UTC->America/New_York; Nov 28-29 excluded; DNP excluded; full 15+ ET-date F3 coverage gate reported.
- CoS-088: all F3 combo cells also benchmarked against the correlation-aware constant-fair-correlation baseline CONST_CORR_MID and fair-correlation-priced ROI; strict EDGE requires both, so synthetic nth-root RFQ cuts alone cannot create an EDGE claim.
- Maker ROI/EDGE not claimed; shadow_sim + maker_fill_simulator fill-conditional diagnostic only (<15 ET dates). No temp prediction dumps retained.

## Artifacts
- Script: `fbq661_slq069_fbq625_hybrid_containment_sgpx_vs_pure_sgp_and_singles.py`
- Metrics JSON: `fbq661_slq069_fbq625_hybrid_containment_sgpx_vs_pure_sgp_and_singles.json`
- Report MD: `fbq661_slq069_fbq625_hybrid_containment_sgpx_vs_pure_sgp_and_singles.md`
