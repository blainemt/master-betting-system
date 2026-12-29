# FBQ-575: NBA Star Drive-and-Kick AST YES x Corner-Wing 3PM YES Same-Game Teammate Copula vs Kalshi RFQ Combo Tax & Dabble Stacks
Generated: 2026-12-25T18:13:19.326244+00:00 | Seed: 5752026 | B=2000 | Verdict: **NO EDGE**

## Objective & Hypothesis
- Branching FBQ-550 (r=0.551 PBP coupling): test whether a PBP-weighted teammate copula (Star AST YES + Corner-Wing 3PM YES same-game teammate, conditioned on drop-coverage opponent) beats independent/static-correlation B1_market_close on joint hit probability and creates positive EV on 2-3 leg Kalshi RFQ combos and Dabble 6-16 leg Hedge stacks.
- Counter-hypothesis: any teammate-assist coupling and opponent drop-coverage conditioning are already priced in real-vig close/Kalshi ask marginals; exact fees, RFQ cutoff, clustered uncertainty and multiplicity control remove the edge; NO EDGE.

## Data & Fixed Split
- Historical F1/F2 real-vig `consensus_main` ONLY: total legs=949,971; banned translated_main_fair rows=631,421; consensus_main rows=147,886; fair==ask rate=0.000000; one-leg rows=34,457; star AST legs=2,462; TPM legs=14,343; pair rows=14,055 by season={'2023-24': 4627, '2024-25': 4881, '2025-26': 4547}; wing pairs={'2023-24': 2894, '2024-25': 3105, '2025-26': 2720}; games=1,261, dates=465; base join match=1.0000, line match=1.0000.
- Historical joint diagnostics: y_ast mean=0.4911, y_tpm mean=0.4590, joint hit=0.2361 vs mean B1 independent joint=0.2408; PBP finite pairs=4,000.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAAST+KXNBA3PT): quote files=497, quote rows=2,966,758; Dec ET settled dates=19, valid settled ticker-sides=57,444; NBA AST/3PT tickers=6,163 across 16 ET dates; entry sides=12,222; main-line sides=4,714; matched box=2,359; DNP excluded=0; unmatched=0; featured rows=2,359 over 16 ET dates; star AST x wing TPM pairs=923 over 16 ET dates and 104 games (wing pairs=539, PBP finite=730).
- Forward-leg coverage audit: Dec-2026 all-sport legs=24,064 over 16 ET dates; NBA legs=7,280 over 15 ET dates; multi-date gate (15+ dates, 23k+ valid sides, 15+ pair dates)=True.
- Fixed walk-forward split: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit models trained on 2023-24..2025-26 real-vig consensus_main pairs. Zero gid overlap; strict chronology; Nov 28-29 excluded; ET slate_date joins everywhere (UTC->America/New_York).
- Pre-registered F1-train thresholds (q=0.6, n=2,894): drop_cov>=-0.1999; pair_box_coupling>=0.1252; PBP pair share (2025-26 train n=2,368)>=0.3000.

## Feature Engineering (Strictly Prior-Causal)
- Star = prior-10 rotation top-usage player on team; wing = role player with prior min>=12, prior usg share<0.13, prior 3PA>=1.5/g, G/F; one leg per player/stat closest to causal prior mean.
- PBP star-to-teammate assist-share weights: NBA PBP plays (2025-26 summary_slim + 2026-27 raw summaries) parsed into passer->shooter assisted FG/3PM/corner-3PM counts; causal prior-10 rolling pair assist share of star assists, star->wing 3PM share, share of wing 3PM assisted by star, pair assists per game (strict shift-1 by team/pair date).
- PBP pair coverage: pair rows=62,309; team-games=3,154; assisted FG=83,875; assisted 3PM=32,764.
- Box-proxy vs PBP validation (2025-26 wing pairs): corr(box pair coupling vs PBP pair assist share)=0.418 (n=2368); corr(box drop coverage vs PBP opponent corner-3 allowed share)=-0.026; corr(PBP pair share vs wing 3PM assisted share)=0.549.
- 2025-26 wing-pair joint hit by median PBP star->wing assist share: high=0.249 (n=1184) vs low=0.233 (n=1184); delta=0.0160 CI_gid=[-0.0212, 0.0532] CI_date=[-0.0182, 0.0529].
- Opponent drop coverage: box opp_pack_paint_index (prior-10 3PA share allowed - 2PA share allowed); PBP opponent prior-10 corner-3 allowed share (2025-26/2026-27).
- Copula families: Gaussian, Student-t (df=5), Clayton (theta=exp(eta)); each copula is fit on the 4-cell joint likelihood with fixed real-vig/Kalshi marginals (residual dependence over market marginals); B1_market_close joint baseline = product of market marginals (independent).

## F1/F2 OOS Joint Probability Results vs B1_market_close (real-vig consensus_main; conservative p=max gid/date; primary BOX_GAUSSIAN)
| Fold | Cell | n | Hit | B1 Brier | Model Brier | dBrier | CI_gid dBrier | CI_date dBrier | dLL | CI_gid dLL | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|---:|---|---|---:|---|---:|---:|
| F1 | ALL_PAIRS | 4881 | 0.245 | 0.1819 | 0.1818 | -0.0000 | [-0.0006, 0.0005] | [-0.0006, 0.0005] | -0.0000 | [-0.0016, 0.0015] | 0.9990 | 1.0000 |
| F1 | WING_PAIRS | 3105 | 0.252 | 0.1859 | 0.1858 | -0.0001 | [-0.0007, 0.0006] | [-0.0007, 0.0005] | -0.0002 | [-0.0019, 0.0015] | 0.9990 | 1.0000 |
| F1 | ALL_ASK_25_75 | 4806 | 0.248 | 0.1836 | 0.1835 | -0.0000 | [-0.0006, 0.0005] | [-0.0006, 0.0006] | -0.0001 | [-0.0017, 0.0015] | 0.9990 | 1.0000 |
| F1 | WING_ASK_25_75 | 3105 | 0.252 | 0.1859 | 0.1858 | -0.0001 | [-0.0007, 0.0006] | [-0.0006, 0.0006] | -0.0002 | [-0.0020, 0.0016] | 0.9990 | 1.0000 |
| F1 | ALL_ASK_35_70 | 4607 | 0.252 | 0.1864 | 0.1863 | -0.0001 | [-0.0007, 0.0005] | [-0.0007, 0.0005] | -0.0003 | [-0.0018, 0.0015] | 0.9990 | 1.0000 |
| F1 | WING_ASK_35_70 | 3047 | 0.251 | 0.1854 | 0.1854 | -0.0001 | [-0.0007, 0.0006] | [-0.0007, 0.0006] | -0.0002 | [-0.0019, 0.0017] | 0.9990 | 1.0000 |
| F1 | DROP_COV | 2324 | 0.255 | 0.1875 | 0.1873 | -0.0001 | [-0.0009, 0.0006] | [-0.0009, 0.0006] | -0.0005 | [-0.0026, 0.0015] | 0.9990 | 1.0000 |
| F1 | HIGH_COUPLING_BOX | 1366 | 0.239 | 0.1812 | 0.1816 | 0.0005 | [-0.0005, 0.0014] | [-0.0005, 0.0013] | 0.0010 | [-0.0016, 0.0036] | 0.9990 | 1.0000 |
| F1 | DROP_X_COUPLING | 990 | 0.255 | 0.1896 | 0.1895 | -0.0001 | [-0.0012, 0.0010] | [-0.0012, 0.0010] | -0.0005 | [-0.0036, 0.0025] | 0.9990 | 1.0000 |
| F2 | ALL_PAIRS | 4547 | 0.222 | 0.1707 | 0.1714 | 0.0007 | [0.0002, 0.0012] | [0.0002, 0.0013] | 0.0019 | [0.0005, 0.0034] | 0.9990 | 1.0000 |
| F2 | WING_PAIRS | 2720 | 0.231 | 0.1747 | 0.1753 | 0.0006 | [-0.0000, 0.0012] | [-0.0001, 0.0012] | 0.0016 | [-0.0001, 0.0032] | 0.9990 | 1.0000 |
| F2 | ALL_ASK_25_75 | 4532 | 0.222 | 0.1710 | 0.1717 | 0.0007 | [0.0002, 0.0012] | [0.0001, 0.0013] | 0.0019 | [0.0005, 0.0034] | 0.9990 | 1.0000 |
| F2 | WING_ASK_25_75 | 2720 | 0.231 | 0.1747 | 0.1753 | 0.0006 | [-0.0000, 0.0012] | [-0.0001, 0.0012] | 0.0016 | [-0.0001, 0.0032] | 0.9990 | 1.0000 |
| F2 | ALL_ASK_35_70 | 4380 | 0.224 | 0.1723 | 0.1730 | 0.0007 | [0.0001, 0.0012] | [0.0001, 0.0013] | 0.0019 | [0.0003, 0.0033] | 0.9990 | 1.0000 |
| F2 | WING_ASK_35_70 | 2667 | 0.229 | 0.1745 | 0.1751 | 0.0006 | [0.0000, 0.0012] | [-0.0001, 0.0012] | 0.0016 | [-0.0000, 0.0032] | 0.9990 | 1.0000 |
| F2 | DROP_COV | 1853 | 0.244 | 0.1812 | 0.1815 | 0.0003 | [-0.0005, 0.0010] | [-0.0005, 0.0010] | 0.0007 | [-0.0013, 0.0027] | 0.9990 | 1.0000 |
| F2 | HIGH_COUPLING_BOX | 1094 | 0.218 | 0.1698 | 0.1707 | 0.0009 | [0.0001, 0.0018] | [0.0001, 0.0018] | 0.0024 | [0.0000, 0.0048] | 0.9990 | 1.0000 |
| F2 | DROP_X_COUPLING | 722 | 0.222 | 0.1706 | 0.1715 | 0.0009 | [-0.0002, 0.0019] | [-0.0002, 0.0019] | 0.0024 | [-0.0004, 0.0052] | 0.9990 | 1.0000 |

Family robustness (F1/F2 dBrier by cell; negative beats B1 independent market joint):
| Fold | Cell | Gaussian dBrier | StudentT dBrier | Clayton dBrier | Static Gaussian dBrier |
|---|---|---:|---:|---:|---:|
| F1 | ALL_PAIRS | -0.0000 | -0.0000 | -0.0000 | -0.0001 |
| F1 | WING_PAIRS | -0.0001 | -0.0001 | -0.0001 | -0.0001 |
| F1 | ALL_ASK_25_75 | -0.0000 | -0.0000 | -0.0001 | -0.0001 |
| F1 | WING_ASK_25_75 | -0.0001 | -0.0001 | -0.0001 | -0.0001 |
| F1 | ALL_ASK_35_70 | -0.0001 | -0.0001 | -0.0001 | -0.0001 |
| F1 | WING_ASK_35_70 | -0.0001 | -0.0001 | -0.0001 | -0.0001 |
| F1 | DROP_COV | -0.0001 | -0.0002 | -0.0002 | -0.0002 |
| F1 | HIGH_COUPLING_BOX | 0.0005 | 0.0005 | 0.0004 | 0.0004 |
| F1 | DROP_X_COUPLING | -0.0001 | -0.0001 | -0.0002 | -0.0001 |
| F2 | ALL_PAIRS | 0.0007 | 0.0007 | 0.0007 | 0.0007 |
| F2 | WING_PAIRS | 0.0006 | 0.0006 | 0.0006 | 0.0006 |
| F2 | ALL_ASK_25_75 | 0.0007 | 0.0007 | 0.0007 | 0.0007 |
| F2 | WING_ASK_25_75 | 0.0006 | 0.0006 | 0.0006 | 0.0006 |
| F2 | ALL_ASK_35_70 | 0.0007 | 0.0007 | 0.0007 | 0.0007 |
| F2 | WING_ASK_35_70 | 0.0006 | 0.0006 | 0.0006 | 0.0006 |
| F2 | DROP_COV | 0.0003 | 0.0003 | 0.0003 | 0.0002 |
| F2 | HIGH_COUPLING_BOX | 0.0009 | 0.0009 | 0.0009 | 0.0009 |
| F2 | DROP_X_COUPLING | 0.0009 | 0.0009 | 0.0009 | 0.0009 |

## Supplementary PBP In-Season Arm (2025-26 chronological cut=2026-02-03; train=2,515, test=1,485)
| Cell | n | Hit | dBrier vs B1 | CI_gid | CI_date | dLL | CI_gid dLL |
|---|---:|---:|---:|---|---|---:|---|
| ALL_PAIRS | 1485 | 0.263 | -0.0002 | [-0.0006, 0.0001] | [-0.0006, 0.0002] | -0.0007 | [-0.0016, 0.0003] |
| WING_PAIRS | 914 | 0.269 | -0.0003 | [-0.0007, 0.0001] | [-0.0007, 0.0001] | -0.0009 | [-0.0020, 0.0002] |
| PBP_HIGH_COUPLING | 389 | 0.275 | -0.0004 | [-0.0009, 0.0002] | [-0.0010, 0.0002] | -0.0011 | [-0.0026, 0.0004] |

## F3 Dec-2026 Real Kalshi Pair Results (2-leg RFQ combo cost = ask_ast*ask_tpm*1.0854 + exact ceil taker fee; B1 mid marginals)
| Cell | n | Games | Dates | Hit | Mean model p | Mean B1 p | Mean combo ask | Mean cost | ROI_ALL | CI_gid ROI | CI_date ROI | ROI_EDGE | n_edge | ROI_EDGE CI_gid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---|---:|---|
| ALL_PAIRS | 923 | 104 | 16 | 0.186 | 0.1939 | 0.1867 | 0.2098 | 0.2246 | -17.03% | [-31.21%, -2.19%] | [-32.99%, 0.63%] | - | 0 | - |
| WING_PAIRS | 539 | 104 | 16 | 0.195 | 0.2033 | 0.1961 | 0.2202 | 0.2353 | -17.20% | [-32.17%, -0.42%] | [-34.19%, 2.26%] | - | 0 | - |
| ALL_ASK_25_75 | 307 | 78 | 16 | 0.179 | 0.2104 | 0.2016 | 0.2258 | 0.2419 | -25.92% | [-45.68%, -3.93%] | [-57.23%, 0.25%] | - | 0 | - |
| WING_ASK_25_75 | 182 | 72 | 16 | 0.187 | 0.2189 | 0.2101 | 0.2354 | 0.2515 | -25.71% | [-49.29%, -1.40%] | [-63.35%, 10.55%] | - | 0 | - |
| ALL_ASK_35_70 | 19 | 11 | 8 | 0.368 | 0.2501 | 0.2399 | 0.2671 | 0.2856 | 29.02% | [-48.19%, 100.78%] | [-52.66%, 71.37%] | - | 0 | - |
| WING_ASK_35_70 | 12 | 8 | 7 | 0.583 | 0.2484 | 0.2382 | 0.2656 | 0.2839 | 105.47% | [-13.21%, 199.50%] | [-27.29%, 199.50%] | - | 0 | - |
| DROP_COV | 404 | 95 | 16 | 0.191 | 0.2030 | 0.1957 | 0.2196 | 0.2347 | -18.79% | [-36.76%, -1.65%] | [-34.38%, -6.87%] | - | 0 | - |
| HIGH_COUPLING_BOX | 239 | 89 | 16 | 0.180 | 0.2003 | 0.1926 | 0.2164 | 0.2312 | -22.19% | [-43.65%, -0.21%] | [-40.14%, -3.58%] | - | 0 | - |
| DROP_X_COUPLING | 188 | 74 | 16 | 0.181 | 0.1987 | 0.1911 | 0.2147 | 0.2296 | -21.24% | [-44.21%, 1.54%] | [-40.45%, -6.20%] | - | 0 | - |
| PBP_HIGH_COUPLING | 169 | 72 | 14 | 0.237 | 0.2011 | 0.1937 | 0.2173 | 0.2323 | 1.90% | [-25.52%, 34.47%] | [-20.14%, 19.61%] | - | 0 | - |
- RFQ empirical cut applied: SLQ-028/FBQ-404 <25x median cost multiplier=1.0854; pre-cut ROI reported in JSON for every cell; realized 2-leg joint hit=0.1863 over n=923 pairs / 16 ET dates.

### 3-leg RFQ combo diagnostic (Star AST + two teammate wing TPM; Gaussian equicorrelation copula)
| Cell | n | Dates | Hit | Model p | B1 p | Mean cost | ROI_ALL | CI_gid | ROI_EDGE |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| TRIPLE_ALL | 3682 | 16 | 0.080 | 0.0853 | 0.0760 | 0.0985 | -18.36% | [-41.06%, 6.35%] | - |
| TRIPLE_WING | 1286 | 16 | 0.082 | 0.0890 | 0.0796 | 0.1028 | -19.83% | [-48.69%, 13.00%] | - |

## Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)
- maker_fill_simulator.py on fbq404_work/shadow_sim.parquet: total shadow rows=9,989, filtered NBA AST/3PT YES rows=1,181, matched main-line rows=447, pair rows=92, dates=9 (diagnostic <15 dates; cannot qualify EDGE); strict min ask<=L at bid and bid+1c; combo maker fee rate=0.035.
- SH_ALL_PAIRS | bid: n=92, fills=2, fill_rate=0.022, y_fill=0.000, y_all=0.370, AS=-0.3696 CI_gid=[-0.4952, -0.2336], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%] CI_date=[-100.00%, -100.00%].
- SH_ALL_PAIRS | bid1c: n=92, fills=49, fill_rate=0.533, y_fill=0.347, y_all=0.370, AS=-0.0226 CI_gid=[-0.1038, 0.0773], ROI_fill=16.22% CI_gid=[-33.56%, 62.43%] CI_date=[-53.67%, 79.34%].
- SH_WING_PAIRS | bid: n=63, fills=1, fill_rate=0.016, y_fill=0.000, y_all=0.381, AS=-0.3810 CI_gid=[-0.5203, -0.2360], ROI_fill=-100.00% CI_gid=[-100.00%, -100.00%] CI_date=[-100.00%, -100.00%].
- SH_WING_PAIRS | bid1c: n=63, fills=30, fill_rate=0.476, y_fill=0.333, y_all=0.381, AS=-0.0476 CI_gid=[-0.1548, 0.0748], ROI_fill=12.39% CI_gid=[-48.16%, 73.80%] CI_date=[-75.96%, 103.65%].

## Dabble 6-16 Leg Hedge Stack Pricing (payout curve from data/dabble_payouts.json; independent vs pair-copula EV)
| Legs | Stacks | Realized net | EV independent | EV copula | Delta EV (cop - ind) | Frac EV cop>0 | Frac EV ind>0 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 6 | 200 | -0.7290 | -0.7321 | -0.7108 | 0.0214 | 0.04 | 0.04 |
| 7 | 200 | -0.8600 | -0.7393 | -0.7233 | 0.0161 | 0.03 | 0.03 |
| 8 | 200 | -0.8775 | -0.7726 | -0.7530 | 0.0196 | 0.04 | 0.04 |
| 9 | 200 | -0.5140 | -0.8417 | -0.8301 | 0.0116 | 0.03 | 0.02 |
| 10 | 200 | -0.8610 | -0.8480 | -0.8328 | 0.0152 | 0.01 | 0.01 |
| 11 | 200 | -0.8450 | -0.8544 | -0.8421 | 0.0123 | 0.02 | 0.02 |
| 12 | 200 | -0.8575 | -0.9206 | -0.9094 | 0.0112 | 0.00 | 0.00 |
| 13 | 200 | -0.9550 | -0.8816 | -0.8664 | 0.0152 | 0.01 | 0.01 |
| 14 | 200 | -0.9625 | -0.8691 | -0.8549 | 0.0141 | 0.02 | 0.01 |
| 15 | 200 | -0.9175 | -0.8686 | -0.8531 | 0.0155 | 0.04 | 0.03 |
| 16 | 200 | -0.9375 | -0.8918 | -0.8796 | 0.0122 | 0.00 | 0.00 |
- Pooled F3 settled legs=2,359; mean realized net=-0.8470 vs independent EV=-0.8382 vs copula EV=-0.8232; mean delta EV=0.0149. Diagnostic only (sampled stacks, standard hedge table, no boosted/shielded/same-game adjustment).

## Gates & Ruling
- Coverage gate (15+ ET dates, 23k+ valid sides, 15+ pair dates)=True; formal tests=72; BH<=0.05=0; Holm<=0.05=0; EDGE=False; DEPLOYABLE_FIX=False; deploy cells=[]; edge cells=[].
- Cell gate detail: {'ALL_PAIRS': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'WING_PAIRS': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'ALL_ASK_25_75': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'WING_ASK_25_75': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'ALL_ASK_35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'WING_ASK_35_70': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'DROP_COV': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'HIGH_COUPLING_BOX': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}, 'DROP_X_COUPLING': {'F1_d_brier': False, 'F1_d_ll': False, 'F2_d_brier': False, 'F2_d_ll': False, 'prob_pass': False, 'F3_roi_pass': False}}.
- Verdict: **NO EDGE**.

## Frozen Evaluator & Blind Recompute
- Frozen evaluator preds rows=539, variant=FBQ575_PAIR_GAUSSIAN_BOX_PRIMARY_F3_OOS, metrics={"brier": 0.12711378379676067, "brier_market": 0.1270348616372913, "brier_model": 0.12711378379676067, "brier_skill_vs_market": -0.0006212637889486672, "hit_rate": 0.19480519480519481, "log_loss": 0.4058764146803433, "n": 539}; blind recompute result=PROMOTE_OK, n_recomputed=539.

## Limitations
- PBP pair assist data exists only for 2025-26 and 2026-27; F1 2023-24/2024-25 and most F2 training rely on box-score coupling proxies validated against PBP in 2025-26.
- Historical consensus_main marginals carry sportsbook vig; copula dependence estimated on fixed market marginals can absorb joint-level vig miscalibration. Static Gaussian copula is reported as a comparator.
- F3 2-leg pair sample with both legs 35-70c is thin; the broader 25-75c and all-pair cells are the powered cells. 3-leg combos use an equicorrelation Gaussian approximation.
- Shadow maker cache covers 10 ET dates (<15), so maker results are diagnostic and cannot qualify the EDGE gate; pair simultaneous fill is proxied by both legs' strict pre-tip ask crossing their bids.
- Dabble Hedge stack EV uses the saved US payout JSON, sampled stacks, and standard picks only (no boosts/shields/same-game payout adjustment); diagnostic, not a gate.

## Artifacts
- Script `fbq575_corr_nba_star_ast_corner_wing_3pm_teammate_copula.py`; metrics `fbq575_corr_nba_star_ast_corner_wing_3pm_teammate_copula.json`; report `fbq575_corr_nba_star_ast_corner_wing_3pm_teammate_copula.md`; 5-line verified summary appended to `MASTER_FINDINGS.md`.
