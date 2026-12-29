# FBQ-728: FBQ-676 Child #1 -- Market-Anchored Nonnegative I-Spline Quantile-to-Density Transform for Bimodal Yardage & Multi-Rung Ladders

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | seed=7282026 | B=2000 gid/ET-date clustered bootstrap | mode=full

## 1. Headline
- Core test: nonnegative monotone cubic I-spline CDF/density shape fitted per sport x position x stat on strictly prior seasons, anchored exactly at the market main-line probability (Jacobian f=dG/dy>=0), predicting tail alt rungs of multi-rung ladders with 0% inversion.
- **hist_score_pass=False** (0/14 pooled alt-rung cells beat market + Gaussian + NB2); **f3_score_pass=False** (0/5 F3 NBA alt-rung cells); **ladder_coherence_ok=True** (0 inversions over 119,527 rung pairs / 19,656 ladders); **f3_taker_roi_pass=False**; **coverage_gate=True**.
- Global multiplicity: tests=765, BH<=0.05=13, Holm<=0.05=0 (all hist/F3 score cells x baselines x metrics, creative, ROI).
- Hist guardrail rows: NBA rows=72,946 main + 13,357 odds_hist consensus alt; NFL/NHL rows=49,998 (25,227 main, 24,771 alt); translated_main_fair used=0 (available/banned=631,421).

## 2. Coverage & guardrails
- F3 Dec-2026 real Kalshi: global quote_time_log+results gate=True (28,629 YES legs / 20 ET dates); prop ladders YES legs=15,621 over 18 ET dates (2026-12-03..2026-12-25); NBA props 13,519 legs / 17 ET dates (gate=True) / 8,296 alt rungs; NHL points 2,102 legs / 14 ET dates (gate=False, fail-closed if <15).
- ET alignment: UTC game_start_utc -> America/New_York agree with game_date_pt=1.0000 and recompute ET=1.0000; scalar/void excluded (387 scalar rows); Nov 28-29 excluded; spread<=0.05 both sides; exact Kalshi ceil fee ceil(7*p*(1-p))/100; odds_hist NBA ET-date differs from UTC date slice share=0.559.
- odds_hist.db read-only audit: prop_lines=480,392, events=1,298, consensus lines(>=2 books, vig=0.05)=87,134, matched=82,246, alt kept=13,357 over 4,266 ladders.
- Fold integrity: F1 gid overlap=0, F2 gid overlap=0; zero overlap enforced; zero SQLite writes.

## 3. Bimodality & held-out density diagnostics
- Zero-refit shape fits (train 2023-24..2025-26) per sport x position x stat; gmm2_dBIC = BIC(2-comp GMM) - BIC(1-comp Gaussian) (<0 favors bimodal); density NLL on held-out test unique player-games (negative delta = I-spline better).

| sport | market | pos | n_fit | mean | sd | sd_q | nb2_r | skew | exkurt | gmm2_dBIC |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | ast | ALL | 17,850 | 3.18 | 2.76 | 1.539 | 2.29 | 1.344 | 2.369 | -1681.4 |
| NBA | ast | C | 2,726 | 2.25 | 2.18 | 1.514 | 2.03 | 1.864 | 5.743 | -929.6 |
| NBA | ast | F | 6,161 | 2.59 | 2.28 | 1.649 | 2.54 | 1.309 | 2.348 | -1547.1 |
| NBA | ast | G | 8,963 | 3.87 | 3.02 | 1.566 | 2.85 | 1.126 | 1.534 | -1236.6 |
| NBA | pts | ALL | 19,133 | 13.26 | 8.70 | 1.274 | 2.82 | 0.875 | 0.941 | -692.0 |
| NBA | pts | C | 3,000 | 12.36 | 7.99 | 1.257 | 2.96 | 1.224 | 3.820 | -386.9 |
| NBA | pts | F | 6,781 | 13.01 | 8.37 | 1.196 | 2.96 | 0.726 | 0.283 | -640.7 |
| NBA | pts | G | 9,352 | 13.73 | 9.11 | 1.201 | 2.72 | 0.854 | 0.651 | -758.4 |
| NBA | reb | ALL | 18,935 | 4.91 | 3.46 | 1.213 | 3.42 | 1.164 | 1.816 | -1121.2 |
| NBA | reb | C | 3,005 | 7.93 | 4.10 | 1.136 | 7.09 | 0.620 | 0.302 | -187.0 |
| NBA | reb | F | 6,772 | 5.26 | 3.34 | 1.181 | 4.72 | 0.999 | 1.556 | -790.5 |
| NBA | reb | G | 9,158 | 3.66 | 2.53 | 1.632 | 4.93 | 1.031 | 1.533 | -846.6 |
| NBA | tpm | ALL | 17,028 | 1.66 | 1.60 | 1.357 | 3.09 | 1.155 | 1.508 | -1452.3 |
| NBA | tpm | C | 1,620 | 1.14 | 1.26 | 1.121 | 2.90 | 1.328 | 2.018 | -491.4 |
| NBA | tpm | F | 6,288 | 1.53 | 1.48 | 1.300 | 3.51 | 1.119 | 1.345 | -1444.4 |
| NBA | tpm | G | 9,120 | 1.85 | 1.70 | 1.365 | 3.30 | 1.084 | 1.275 | -1361.9 |
| NFL | rec | ALL | 6,369 | 3.13 | 2.37 | 1.599 | 3.93 | 0.992 | 1.154 | -969.3 |
| NFL | rec | RB | 1,628 | 2.34 | 1.87 | 1.448 | 4.74 | 0.895 | 0.930 | -203.1 |
| NFL | rec | TE | 1,428 | 3.17 | 2.30 | 1.205 | 4.70 | 0.981 | 0.995 | -213.9 |
| NFL | rec | WR | 3,305 | 3.51 | 2.52 | 1.572 | 4.30 | 0.892 | 0.845 | -459.2 |
| NFL | rec_yds | ALL | 6,727 | 33.96 | 33.41 | 1.585 | 1.07 | 1.543 | 3.193 | -2137.6 |
| NFL | rec_yds | RB | 1,742 | 16.90 | 18.24 | 1.406 | 0.90 | 1.422 | 2.171 | -688.1 |
| NFL | rec_yds | TE | 1,518 | 31.46 | 26.99 | 1.453 | 1.42 | 1.238 | 1.936 | -341.4 |
| NFL | rec_yds | WR | 3,459 | 43.64 | 37.92 | 1.522 | 1.37 | 1.239 | 1.922 | -865.0 |
| NFL | rush_yds | ALL | 3,201 | 35.21 | 34.54 | 1.249 | 1.07 | 1.400 | 2.482 | -1147.3 |
| NFL | rush_yds | QB | 1,054 | 18.25 | 19.28 | 1.181 | 0.94 | 1.268 | 1.622 | -415.9 |
| NFL | rush_yds | RB | 1,957 | 47.14 | 36.78 | 1.200 | 1.70 | 1.101 | 1.592 | -359.0 |
| NFL | rush_yds | WR | 154 | 3.88 | 7.73 | 1.058 | 0.30 | 2.112 | 4.775 | -435.2 |
| NHL | points | ALL | 4,643 | 0.67 | 0.85 | 1.399 | 10.54 | 1.279 | 1.502 | -13739.7 |
| NHL | sog | ALL | 4,287 | 2.27 | 1.69 | 1.514 | 9.01 | 0.985 | 1.744 | -463.9 |

| fold | sport|market | n_unique | NLL I-spline | NLL Gauss | NLL NB2 | dNLL I-G | dNLL I-NB |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | NBA|ast | 6,214 | 2.2962 | 2.4204 | 2.2117 | -0.1242 | 0.0845 |
| F1 | NBA|pts | 6,499 | 3.5908 | 3.5794 | 3.4936 | 0.0113 | 0.0972 |
| F1 | NBA|reb | 6,403 | 2.6381 | 2.6726 | 2.5411 | -0.0344 | 0.0970 |
| F1 | NBA|tpm | 5,863 | 1.7946 | 1.8970 | 1.7230 | -0.1023 | 0.0716 |
| F1 | NFL|rec | 2,116 | 2.3127 | 2.3053 | 2.1889 | 0.0075 | 0.1239 |
| F1 | NFL|rec_yds | 2,278 | 4.7899 | 4.9331 | None | -0.1432 | None |
| F1 | NFL|rush_yds | 1,097 | 4.9339 | 5.0299 | None | -0.0961 | None |
| F1 | NHL|points | 1,484 | 1.1203 | 1.2719 | 1.1192 | -0.1516 | 0.0011 |
| F1 | NHL|sog | 1,380 | 1.9533 | 1.9296 | 1.8366 | 0.0237 | 0.1167 |
| F2 | NBA|ast | 5,570 | 2.3855 | 2.4168 | 2.2476 | -0.0314 | 0.1378 |
| F2 | NBA|pts | 6,286 | 3.5955 | 3.5753 | 3.4976 | 0.0202 | 0.0979 |
| F2 | NBA|reb | 6,140 | 2.6205 | 2.6472 | 2.5218 | -0.0267 | 0.0986 |
| F2 | NBA|tpm | 5,450 | 1.8300 | 1.8878 | 1.7169 | -0.0578 | 0.1131 |
| F2 | NFL|rec | 2,366 | 2.2737 | 2.2580 | 2.1307 | 0.0158 | 0.1430 |
| F2 | NFL|rec_yds | 2,437 | 4.7397 | 4.8883 | None | -0.1486 | None |
| F2 | NFL|rush_yds | 1,177 | 4.8845 | 4.9778 | None | -0.0933 | None |
| F2 | NHL|points | 1,523 | 1.1257 | 1.2315 | 1.0605 | -0.1059 | 0.0651 |
| F2 | NHL|sog | 1,373 | 1.9223 | 1.9159 | 1.8162 | 0.0064 | 0.1061 |

## 4. Historical F1/F2 anchored alt-rung ladders (primary)
Paired delta = model - baseline (negative = model better); CI gid/date = 95% clustered bootstrap; q_BH across all formal tests.

| fold | sport | market | n | dBrier mkt | CI_date mkt | qBH brier mkt | dBrier gauss | qBH gauss | dBrier nb2 | qBH nb2 |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| F1 | NBA | ast | 442 | 0.01286 | [0.00233,0.02348] | 1.000 | 0.01154 | 1.000 | 0.01221 | 1.000 |
| F1 | NBA | pts | 2,036 | 0.00003 | [-0.00254,0.00246] | 1.000 | 0.00054 | 1.000 | 0.00121 | 1.000 |
| F1 | NBA | reb | 788 | 0.00198 | [-0.00313,0.00711] | 1.000 | 0.00352 | 1.000 | 0.00244 | 1.000 |
| F1 | NBA | tpm | 268 | 0.02185 | [0.00495,0.03956] | 1.000 | 0.01608 | 1.000 | 0.02035 | 1.000 |
| F1 | NFL | rec | 1,260 | 0.00421 | [0.00001,0.00875] | 1.000 | 0.00358 | 1.000 | 0.00294 | 1.000 |
| F1 | NFL | rec_yds | 4,315 | 0.00136 | [0.00003,0.00260] | 1.000 | 0.00061 | 1.000 | 0.00085 | 1.000 |
| F1 | NFL | rush_yds | 2,106 | 0.00112 | [-0.00086,0.00298] | 1.000 | 0.00051 | 1.000 | -0.00005 | 1.000 |
| F1 | NHL | points | 10 | None | [None,None] | None | None | None | None | None |
| F1 | NHL | sog | 131 | None | [None,None] | None | None | None | None | None |
| F2 | NBA | ast | 482 | 0.02532 | [0.01311,0.03749] | 1.000 | 0.02251 | 1.000 | 0.02678 | 1.000 |
| F2 | NBA | pts | 1,732 | -0.00164 | [-0.00422,0.00110] | 1.000 | 0.00034 | 1.000 | -0.00081 | 1.000 |
| F2 | NBA | reb | 708 | 0.00629 | [0.00074,0.01206] | 1.000 | 0.00613 | 1.000 | 0.00656 | 1.000 |
| F2 | NBA | tpm | 384 | 0.00882 | [-0.00292,0.02191] | 1.000 | 0.00846 | 1.000 | 0.00887 | 1.000 |
| F2 | NFL | rec | 610 | 0.02009 | [0.01163,0.02971] | 1.000 | 0.01268 | 1.000 | 0.01834 | 1.000 |
| F2 | NFL | rec_yds | 5,387 | 0.00029 | [-0.00083,0.00145] | 1.000 | 0.00069 | 1.000 | 0.00055 | 1.000 |
| F2 | NFL | rush_yds | 2,607 | 0.00015 | [-0.00122,0.00163] | 1.000 | 0.00024 | 1.000 | 0.00050 | 1.000 |
| F2 | NHL | points | 29 | None | [None,None] | None | None | None | None | None |
| F2 | NHL | sog | 136 | None | [None,None] | None | None | None | None | None |

### Unanchored main-line I-spline vs B1_market_close (secondary)
| fold | sport | market | n | dBrier mkt | CI_gid | CI_date | dBrier gauss | dBrier nb2 |
|---|---|---|---:|---:|---|---|---:|---:|
| F1 | NBA | ast | 6,214 | 0.01979 | [0.01582,0.02364] | [0.01606,0.02358] | 0.00643 | 0.00949 |
| F1 | NBA | pts | 6,499 | 0.02823 | [0.02411,0.03241] | [0.02372,0.03286] | 0.00632 | 0.00816 |
| F1 | NBA | reb | 6,403 | 0.02019 | [0.01650,0.02384] | [0.01620,0.02460] | 0.00601 | 0.00657 |
| F1 | NBA | tpm | 5,863 | 0.01782 | [0.01413,0.02160] | [0.01449,0.02118] | 0.00291 | 0.00729 |
| F1 | NFL | rec | 2,116 | 0.04813 | [0.03869,0.05789] | [0.03699,0.05993] | 0.00526 | 0.01625 |
| F1 | NFL | rec_yds | 2,278 | 0.05505 | [0.04569,0.06423] | [0.04540,0.06449] | 0.01457 | 0.01817 |
| F1 | NFL | rush_yds | 1,097 | 0.09458 | [0.07558,0.11514] | [0.07638,0.11435] | 0.01685 | 0.00870 |
| F1 | NHL | points | 1,484 | 0.02064 | [0.01152,0.02955] | [0.01150,0.02987] | 0.00022 | 0.00974 |
| F1 | NHL | sog | 1,380 | 0.02883 | [0.02018,0.03704] | [0.01979,0.03749] | 0.00752 | 0.01804 |
| F2 | NBA | ast | 5,570 | 0.02559 | [0.02116,0.03010] | [0.02128,0.03021] | 0.01042 | 0.01427 |
| F2 | NBA | pts | 6,286 | 0.02657 | [0.02217,0.03105] | [0.02214,0.03071] | 0.00613 | 0.00838 |
| F2 | NBA | reb | 6,140 | 0.01785 | [0.01406,0.02172] | [0.01414,0.02153] | 0.00416 | 0.00686 |
| F2 | NBA | tpm | 5,450 | 0.01092 | [0.00738,0.01436] | [0.00739,0.01475] | 0.00040 | 0.00510 |
| F2 | NFL | rec | 2,366 | 0.04325 | [0.03401,0.05236] | [0.03304,0.05345] | 0.00509 | 0.01582 |
| F2 | NFL | rec_yds | 2,437 | 0.03693 | [0.02816,0.04531] | [0.02789,0.04710] | 0.00252 | 0.00999 |
| F2 | NFL | rush_yds | 1,177 | 0.05961 | [0.04541,0.07370] | [0.04402,0.07808] | 0.01685 | 0.00663 |
| F2 | NHL | points | 1,523 | 0.01256 | [0.00611,0.01902] | [0.00596,0.01925] | -0.01305 | 0.00755 |
| F2 | NHL | sog | 1,373 | 0.02963 | [0.01907,0.03990] | [0.01997,0.03953] | 0.00546 | 0.01474 |

### Ladder coherence (0% inversions verified)
| scope | ladders | rung pairs | inv I-spline | inv Gauss | inv NB2 | inv unanchored |
|---|---:|---:|---:|---:|---:|---:|
| HIST_F1 | 7,720 | 45,424 | 0 | 0 | 0 | 0 |
| HIST_F2 | 7,096 | 48,300 | 0 | 0 | 0 | 0 |
| F3_PROPS | 4,840 | 25,803 | 0 | 0 | 0 | 0 |

## 5. Creative candidate variables (t2735u, walk-forward, BH/Holm)
C1 prior tail-heavy game rate; C2 market alt-rung tail residual logit(market)-logit(I-spline); C3 game-script volatility x rung distance (F3: quote spread x rung distance).

| cell | n | gamma | dBrier | CI_gid | CI_date | qBH brier | qBH ll |
|---|---:|---:|---:|---|---|---:|---:|
| HIST_CV_F1_C1_TAIL_HEAVY | 11,356 | 0.1356 | 0.00038 | [-0.00033,0.00108] | [-0.00028,0.00113] | 1.000 | 1.000 |
| HIST_CV_F1_C2_MKT_TAIL_RESID | 11,356 | 0.4599 | -0.00281 | [-0.00406,-0.00157] | [-0.00421,-0.00147] | 0.029 | 0.029 |
| HIST_CV_F1_C3_SCRIPT_VOL_X_DIST | 11,356 | -0.0687 | 0.00007 | [-0.00033,0.00047] | [-0.00046,0.00052] | 1.000 | 1.000 |
| HIST_CV_F2_C1_TAIL_HEAVY | 12,075 | 0.1311 | -0.00002 | [-0.00088,0.00090] | [-0.00087,0.00084] | 1.000 | 1.000 |
| HIST_CV_F2_C2_MKT_TAIL_RESID | 12,075 | 0.3433 | -0.00313 | [-0.00428,-0.00208] | [-0.00433,-0.00200] | 0.029 | 0.029 |
| HIST_CV_F2_C3_SCRIPT_VOL_X_DIST | 12,075 | -0.0374 | -0.00054 | [-0.00094,-0.00012] | [-0.00091,-0.00016] | 0.239 | 0.133 |
| F3_CV_NBA_F3_C1_TAIL_HEAVY | 7,664 | -0.0345 | 0.00016 | [-0.00037,0.00072] | [-0.00031,0.00086] | 1.000 | 0.067 |
| F3_CV_ALL_F3_C1_TAIL_HEAVY | 7,885 | -0.0345 | 0.00016 | [-0.00035,0.00068] | [-0.00032,0.00080] | 1.000 | 0.067 |
| F3_CV_NBA_F3_C2_MKT_TAIL_RESID | 7,664 | 1.2510 | -0.00468 | [-0.00592,-0.00348] | [-0.00579,-0.00371] | 0.029 | 0.029 |
| F3_CV_ALL_F3_C2_MKT_TAIL_RESID | 7,885 | 1.2510 | -0.00461 | [-0.00582,-0.00343] | [-0.00575,-0.00361] | 0.029 | 0.029 |
| F3_CV_NBA_F3_C3_SPREAD_X_DIST | 7,664 | 0.4463 | 0.00069 | [-0.00030,0.00175] | [-0.00026,0.00175] | 1.000 | 0.029 |
| F3_CV_ALL_F3_C3_SPREAD_X_DIST | 7,885 | 0.4463 | 0.00064 | [-0.00036,0.00161] | [-0.00032,0.00167] | 1.000 | 0.029 |

## 6. F3 Dec-2026 real Kalshi prop ladders (zero-refit)
Main rung anchored exactly (p_model=p_main by construction); alt rungs scored vs Kalshi mid, anchored Gaussian, anchored NB2 and existing served model_p.

| sport | market | n | dates | dBrier mid | CI_date mid | qBH mid brier | dBrier gauss | qBH gauss | dBrier nb2 | qBH nb2 | dBrier existing | qBH existing |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | ALL | 8,296 | 17 | 0.00482 | [0.00378,0.00604] | 1.000 | 0.00194 | 1.000 | -0.00507 | 0.051 | 0.00154 | 1.000 |
| NBA | ast | 1,441 | 17 | 0.00847 | [0.00560,0.01264] | 1.000 | 0.00349 | 1.000 | -0.00937 | 0.245 | 0.00528 | 1.000 |
| NBA | pts | 2,167 | 17 | 0.00204 | [0.00040,0.00363] | 1.000 | 0.00010 | 1.000 | -0.01431 | 0.029 | -0.00276 | 1.000 |
| NBA | reb | 2,393 | 17 | 0.00371 | [0.00214,0.00525] | 1.000 | 0.00055 | 1.000 | -0.00355 | 0.437 | 0.00098 | 1.000 |
| NBA | tpm | 2,295 | 17 | 0.00630 | [0.00416,0.00827] | 1.000 | 0.00414 | 1.000 | 0.00477 | 1.000 | 0.00386 | 1.000 |
| NHL | ALL | 305 | 14 | 0.00051 | [-0.00320,0.00506] | 1.000 | -0.00296 | 0.475 | 0.00063 | 1.000 | -0.00348 | 1.000 |
| NHL | points | 305 | 14 | 0.00051 | [-0.00331,0.00507] | 1.000 | -0.00296 | 0.518 | 0.00063 | 1.000 | -0.00348 | 1.000 |

### F3 real-ask taker ROI arms (exact ceil fee, contract stake, spread<=0.05)
| arm | n | dates | mean ask | mean hit | mean fee | ROI | CI_gid | CI_date | p_le0 | qBH |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| ALL_YES_SIDE | 15,621 | 18 | 0.376 | 0.367 | 0.015 | -0.0607 | [-0.0814,-0.0399] | [-0.0777,-0.0412] | 1.000 | 1.000 |
| ALT_YES_SIDE | 8,601 | 18 | 0.382 | 0.377 | 0.012 | -0.0434 | [-0.0654,-0.0211] | [-0.0607,-0.0221] | 1.000 | 1.000 |
| ALT_EDGE_GT_0 | 7,321 | 18 | 0.587 | 0.576 | 0.012 | -0.0379 | [-0.0506,-0.0250] | [-0.0511,-0.0267] | 1.000 | 1.000 |
| ALT_EDGE_GT_1C | 6,143 | 18 | 0.610 | 0.598 | 0.013 | -0.0388 | [-0.0535,-0.0238] | [-0.0530,-0.0262] | 1.000 | 1.000 |
| ALT_EDGE_GT_5C | 2,890 | 18 | 0.715 | 0.703 | 0.013 | -0.0352 | [-0.0552,-0.0148] | [-0.0526,-0.0156] | 1.000 | 1.000 |

## 7. Strongest counterargument tested head-on
- Counterargument: main-line anchoring is mechanically identical to market at the main rung, so any apparent tail gain is noise from sparse/high-vig alt lines and vanishes vs Kalshi mid and after fees; market alt-rung prices themselves carry tail information (C2 residual gamma>0).
- Head-on test 1 (C2 market-tail residual): HIST_CV_F1_C2_MKT_TAIL_RESID gamma=0.460 dBrier=-0.00281 q=0.029; HIST_CV_F2_C2_MKT_TAIL_RESID gamma=0.343 dBrier=-0.00313 q=0.029; F3_CV_NBA_F3_C2_MKT_TAIL_RESID gamma=1.251 dBrier=-0.00468 q=0.029; F3_CV_ALL_F3_C2_MKT_TAIL_RESID gamma=1.251 dBrier=-0.00461 q=0.029.
- Head-on test 2 (dual baseline): F3 alt cells must beat Kalshi mid AND anchored Gaussian AND anchored NB2 with BH q<=0.05 on 17 ET dates: f3_score_pass=False; hist pooled cells must pass in BOTH F1/F2 across NBA/NFL/NHL: hist_score_pass=False.
- Head-on test 3 (fee + real ask): best F3 ROI arm=ALT_EDGE_GT_5C ROI=-0.035 CI_date=[-0.0526,-0.0156] qBH=1.000; f3_taker_roi_pass=False.

## 8. Limitations & artifacts
- NCAAB has no player-prop / alt-rung ladder data locally (game-level only): not testable for this mechanism -> fail-closed. NFL has no Dec-2026 player-prop Kalshi asks (quote_time_log 0 NFL prop rows) -> F3 NFL fail-closed; F3 NHL points covers 14 ET dates (<15) -> fail-closed for EDGE.
- NBA historical alt rungs come from odds_hist.db consensus over >=2 books (median devigged fair, spread proxy raw_over-fair<=0.05); alt rungs are sparser (median 2 books) than main lines, and main-line anchoring fixes p(main)=p_market by construction (meaningful test is alt rungs + unanchored main).
- Anchored scale s uses causal prior dispersion (NBA per-row causal sd_stat; NFL/NHL/ F3 shrunk prior-season player sd); shape fitted on standardized group actuals captures group tail shape.
- Maker diagnostic (guardrail 3): shadow_sim ET dates=10 (<15), maker_claim_allowed=False; no maker ROI/EDGE claim; no synthetic-ask ROI claims (translated_main_fair used=0).
- Frozen verification: ran=True n=8296 brier_model=0.11303 brier_market=0.10821 blind=REPRO_OK_NO_EDGE (reproduction check only; NO EDGE gate unchanged).
- Per-row OOS preds: fbq728_fbq676_c1_nonnegative_ispline_quantile_density_bimodal_yardage_ladders_preds.csv (104,708 rows, deleted after frozen verification per non-winner disk hygiene); intermediate temp files deleted; script `fbq728_fbq676_c1_nonnegative_ispline_quantile_density_bimodal_yardage_ladders.py`; JSON `fbq728_fbq676_c1_nonnegative_ispline_quantile_density_bimodal_yardage_ladders.json`; this report.
- Zero SQLite writes (odds_hist.db opened ?mode=ro only), zero live wiring, no bets/APIs/secrets, no protected DBs touched, no git push.
