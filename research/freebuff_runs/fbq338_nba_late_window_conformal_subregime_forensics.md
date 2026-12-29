# FBQ-338: NBA <45m Conformal-Abstain Sub-Regime Forensics

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False, STRESS_ROBUST_EDGE=False)
- **Timestamp:** 2026-12-23T17:49:54.536857+00:00
- **Bootstrap/multiplicity:** B=1000 date- and gid-clustered; full family=228 tests, BH q<=0.05: 0, Holm q<=0.05: 0, min BH q=0.1752
- **Data:** read-only `odds_hist.db?mode=ro`, `fs_parlay_legs.parquet`, `fs_parlay_part_nba_2023-24_scored.parquet`, `fs_parlay_forward_legs.parquet`, `fs_nba_base.parquet`; F1/F2 F3 chronological, zero gid/date overlap, Nov 28-29 excluded.

## 1. Exact FBQ-312 reproduction

| Fold | Panel | FBQ-312 n_opp/n_tr/ROI | Recomputed n_opp/n_tr/ROI | Match |
|---|---|---|---|---|
| F1 | baseline | 102092/17174/-1.33% | 102092/17174/-1.33% | EXACT |
| F1 | lt45m | 37476/4502/+0.73% | 37476/4502/+0.73% | EXACT |
| F2 | baseline | 99295/9746/+1.35% | 99295/9746/+1.35% | EXACT |
| F2 | lt45m | 42594/6486/+1.49% | 42594/6486/+1.49% | EXACT |

## 2. Sub-regime decomposition (FBQ-312 <45m conformal gate, taker fee)

| Fold | Slice | n_opp | n_traded | ROI | Date CI95 | Gid CI95 | BH q date/gid | Hit | gap_crit c | Maker ROI |
|---|---|---:|---:|---:|---|---|---|---:|---:|---:|
| F1 | side=YES | 18673 | 499 | -5.22% | [-0.1343, +0.0252] | [-0.1295, +0.0221] | 1/1 | 0.55 | 15.60 | -4.13% |
| F1 | side=NO | 18803 | 4003 | +1.46% | [-0.0144, +0.0445] | [-0.0118, +0.0442] | 0.413/0.3917 | 0.60 | 29.40 | +1.99% |
| F1 | stat_variance=high_var_3pm_ast | 15329 | 1059 | +0.94% | [-0.0442, +0.0564] | [-0.0380, +0.0571] | 0.6119/0.5988 | 0.63 | 13.80 | +0.90% |
| F1 | stat_variance=low_var_pts_reb | 22147 | 3443 | +0.65% | [-0.0255, +0.0409] | [-0.0228, +0.0375] | 0.5957/0.5957 | 0.58 | 29.40 | +1.38% |
| F1 | market=tpm | 7176 | 452 | +1.52% | [-0.0533, +0.0847] | [-0.0563, +0.0884] | 0.5957/0.5957 | 0.65 | 13.80 | +1.18% |
| F1 | market=ast | 8153 | 607 | +0.49% | [-0.0659, +0.0722] | [-0.0610, +0.0692] | 0.7276/0.7276 | 0.62 | 12.50 | +0.66% |
| F1 | market=pts | 12513 | 2365 | -1.78% | [-0.0570, +0.0237] | [-0.0535, +0.0228] | 1/1 | 0.56 | 17.90 | -1.52% |
| F1 | market=reb | 9634 | 1078 | +5.66% | [+0.0042, +0.1051] | [+0.0065, +0.1052] | 0.1752/0.1752 | 0.64 | 29.40 | +7.09% |
| F1 | book_liquidity=thin_nbooks_le4 | 21624 | 4175 | +1.11% | [-0.0209, +0.0427] | [-0.0160, +0.0387] | 0.4946/0.4871 | 0.60 | 29.40 | +2.07% |
| F1 | book_liquidity=mid_nbooks_5_6 | 10856 | 252 | +0.12% | [-0.1044, +0.1006] | [-0.1002, +0.0974] | 0.7766/0.7285 | 0.60 | 9.40 | -0.65% |
| F1 | book_liquidity=liquid_nbooks_ge7 | 4996 | 75 | -17.62% | [-0.3374, -0.0088] | [-0.3488, -0.0075] | 1/1 | 0.51 | 7.90 | -9.65% |
| F1 | rest_uncertainty=b2b_0day_rest | 5770 | 647 | +7.31% | [+0.0057, +0.1363] | [+0.0055, +0.1339] | 0.1752/0.1752 | 0.63 | 13.70 | +5.58% |
| F1 | rest_uncertainty=one_day_rest | 24323 | 2889 | -0.11% | [-0.0392, +0.0345] | [-0.0349, +0.0322] | 0.8034/0.8034 | 0.59 | 29.40 | +0.90% |
| F1 | rest_uncertainty=rested_2plus_days | 6852 | 885 | -2.32% | [-0.0793, +0.0337] | [-0.0832, +0.0334] | 1/1 | 0.58 | 9.90 | -1.43% |
| F1 | b2b=b2b | 5770 | 647 | +7.31% | [+0.0085, +0.1383] | [+0.0086, +0.1368] | 0.1752/0.1752 | 0.63 | 13.70 | +5.58% |
| F1 | b2b=not_b2b | 31706 | 3855 | -0.38% | [-0.0357, +0.0294] | [-0.0344, +0.0274] | 0.8702/0.8938 | 0.59 | 29.40 | +0.53% |
| F1 | late_move_dp_late=high_move_ge2pp | 622 | 105 | +13.08% | [-0.0802, +0.2838] | [-0.0827, +0.2896] | 0.3244/0.3584 | 0.65 | 12.90 | +16.57% |
| F1 | late_move_dp_late=static_lt2pp | 457 | 25 | +38.58% | [+0.1264, +0.6349] | [+0.1363, +0.6367] | 0.1752/0.1752 | 0.76 | 9.30 | +29.91% |
| F1 | late_move_dp_late=no_open_snapshot | 36397 | 4372 | +0.24% | [-0.0275, +0.0299] | [-0.0248, +0.0297] | 0.7276/0.7285 | 0.59 | 29.40 | +0.72% |
| F1 | quote_deviation=dev_ge2pp | 5078 | 2899 | +3.61% | [+0.0013, +0.0671] | [+0.0051, +0.0660] | 0.1752/0.1752 | 0.61 | 29.40 | +4.55% |
| F1 | quote_deviation=dev_lt2pp | 32398 | 1603 | -4.41% | [-0.0912, -0.0018] | [-0.0910, +0.0007] | 1/1 | 0.57 | 10.50 | -2.43% |
| F1 | combo=NO_x_thin | 10646 | 3676 | +1.96% | [-0.0136, +0.0507] | [-0.0073, +0.0486] | 0.3776/0.3244 | 0.60 | 29.40 | +3.12% |
| F1 | combo=NO_x_highvar | 7768 | 907 | +2.88% | [-0.0218, +0.0754] | [-0.0174, +0.0791] | 0.3787/0.3881 | 0.65 | 13.80 | +2.68% |
| F1 | combo=NO_x_thin_x_highvar | 4015 | 772 | +3.83% | [-0.0157, +0.0966] | [-0.0186, +0.0923] | 0.3244/0.3502 | 0.65 | 13.80 | +6.12% |
| F1 | combo=NO_x_thin_x_b2b | 1652 | 536 | +7.66% | [-0.0023, +0.1427] | [+0.0054, +0.1458] | 0.2082/0.1752 | 0.63 | 13.70 | +7.82% |
| F1 | combo=YES_x_liquid | 2360 | 0 | NA | NA | NA | NA/NA | NA | 0.30 | NA |
| F2 | side=YES | 17914 | 742 | -1.95% | [-0.0811, +0.0393] | [-0.0818, +0.0415] | 0.9812/0.9923 | 0.57 | 17.70 | +1.33% |
| F2 | side=NO | 24680 | 5744 | +1.89% | [-0.0065, +0.0427] | [-0.0018, +0.0427] | 0.2961/0.2161 | 0.66 | 14.90 | +2.65% |
| F2 | stat_variance=high_var_3pm_ast | 16311 | 1499 | +1.15% | [-0.0303, +0.0532] | [-0.0282, +0.0522] | 0.5957/0.5705 | 0.66 | 17.70 | +1.28% |
| F2 | stat_variance=low_var_pts_reb | 26283 | 4987 | +1.60% | [-0.0102, +0.0411] | [-0.0091, +0.0392] | 0.3777/0.3593 | 0.64 | 16.30 | +2.91% |
| F2 | market=tpm | 7488 | 560 | -0.49% | [-0.0779, +0.0606] | [-0.0661, +0.0496] | 0.82/0.8322 | 0.66 | 15.40 | +0.47% |
| F2 | market=ast | 8823 | 939 | +2.16% | [-0.0274, +0.0680] | [-0.0314, +0.0686] | 0.4413/0.4384 | 0.65 | 17.70 | +1.80% |
| F2 | market=pts | 15064 | 3626 | +0.63% | [-0.0232, +0.0340] | [-0.0240, +0.0365] | 0.5957/0.5988 | 0.64 | 16.30 | +2.19% |
| F2 | market=reb | 11219 | 1361 | +4.18% | [-0.0001, +0.0795] | [-0.0027, +0.0806] | 0.2082/0.2093 | 0.66 | 14.90 | +4.56% |
| F2 | book_liquidity=thin_nbooks_le4 | 24575 | 6328 | +1.74% | [-0.0063, +0.0381] | [-0.0041, +0.0373] | 0.3189/0.2603 | 0.65 | 17.70 | +2.99% |
| F2 | book_liquidity=mid_nbooks_5_6 | 12672 | 146 | -4.65% | [-0.1888, +0.0905] | [-0.1973, +0.0981] | 0.9812/0.9812 | 0.53 | 8.50 | -0.88% |
| F2 | book_liquidity=liquid_nbooks_ge7 | 5347 | 12 | -71.21% | [-1.0000, -0.3286] | [-1.0000, -0.2630] | 1/1 | 0.17 | 6.00 | -21.62% |
| F2 | rest_uncertainty=b2b_0day_rest | 6010 | 873 | +5.78% | [-0.0010, +0.1112] | [-0.0024, +0.1177] | 0.2082/0.2082 | 0.67 | 10.70 | +5.87% |
| F2 | rest_uncertainty=one_day_rest | 27641 | 4155 | +0.22% | [-0.0234, +0.0274] | [-0.0214, +0.0273] | 0.7276/0.7221 | 0.64 | 17.70 | +1.58% |
| F2 | rest_uncertainty=rested_2plus_days | 8365 | 1375 | +2.41% | [-0.0374, +0.0795] | [-0.0245, +0.0649] | 0.4412/0.413 | 0.65 | 17.30 | +2.72% |
| F2 | b2b=b2b | 6010 | 873 | +5.78% | [-0.0026, +0.1111] | [-0.0012, +0.1160] | 0.2082/0.2082 | 0.67 | 10.70 | +5.87% |
| F2 | b2b=not_b2b | 36584 | 5613 | +0.83% | [-0.0165, +0.0297] | [-0.0143, +0.0303] | 0.5378/0.4946 | 0.64 | 17.70 | +1.95% |
| F2 | late_move_dp_late=high_move_ge2pp | 1438 | 316 | +7.72% | [-0.0165, +0.1601] | [-0.0074, +0.1666] | 0.2562/0.2164 | 0.69 | 9.80 | +5.17% |
| F2 | late_move_dp_late=static_lt2pp | 696 | 42 | +14.85% | [-0.0820, +0.4004] | [-0.0958, +0.4001] | 0.3593/0.3776 | 0.64 | 6.40 | +16.92% |
| F2 | late_move_dp_late=no_open_snapshot | 40460 | 6128 | +1.09% | [-0.0115, +0.0337] | [-0.0121, +0.0319] | 0.4115/0.4184 | 0.65 | 17.70 | +2.26% |
| F2 | quote_deviation=dev_ge2pp | 8490 | 4917 | +2.82% | [+0.0060, +0.0498] | [+0.0076, +0.0515] | 0.1752/0.1752 | 0.66 | 17.70 | +4.11% |
| F2 | quote_deviation=dev_lt2pp | 34104 | 1569 | -2.77% | [-0.0760, +0.0228] | [-0.0778, +0.0203] | 1/1 | 0.61 | 0.60 | -1.23% |
| F2 | combo=NO_x_thin | 15725 | 5586 | +2.18% | [-0.0015, +0.0477] | [-0.0001, +0.0441] | 0.2082/0.2082 | 0.66 | 14.90 | +3.21% |
| F2 | combo=NO_x_highvar | 9173 | 1277 | +2.36% | [-0.0172, +0.0673] | [-0.0199, +0.0652] | 0.4032/0.4032 | 0.67 | 12.40 | +1.82% |
| F2 | combo=NO_x_thin_x_highvar | 4991 | 1272 | +2.39% | [-0.0221, +0.0624] | [-0.0193, +0.0709] | 0.4032/0.4032 | 0.67 | 12.40 | +2.98% |
| F2 | combo=NO_x_thin_x_b2b | 2341 | 757 | +5.91% | [-0.0073, +0.1213] | [-0.0095, +0.1225] | 0.2158/0.2327 | 0.68 | 10.00 | +6.42% |
| F2 | combo=YES_x_liquid | 2338 | 0 | NA | NA | NA | NA/NA | NA | 0.90 | NA |

## 3. Within-fold paired contrasts (ROI difference, same opportunity rows)

| Fold | Contrast | dROI | Date CI95 | Gid CI95 | BH q date/gid |
|---|---|---:|---|---|---|
| F1 | side_NO_minus_YES | +6.67% | [-0.0273, +0.1586] | [-0.0095, +0.1514] | 0.3189/0.2327 |
| F1 | stat_highvar_minus_lowvar | +0.29% | [-0.0595, +0.0605] | [-0.0577, +0.0631] | 0.7566/0.7566 |
| F1 | book_thin_minus_liquid | +18.72% | [+0.0261, +0.3516] | [+0.0219, +0.3620] | 0.1752/0.1752 |
| F1 | rest_b2b_minus_rested | +9.63% | [+0.0087, +0.1720] | [+0.0123, +0.1812] | 0.1752/0.1752 |
| F1 | move_high_minus_static | -25.51% | [-0.5682, +0.0284] | [-0.5751, +0.0434] | 1/1 |
| F2 | side_NO_minus_YES | +3.84% | [-0.0264, +0.1081] | [-0.0312, +0.1052] | 0.3733/0.3776 |
| F2 | stat_highvar_minus_lowvar | -0.45% | [-0.0556, +0.0483] | [-0.0520, +0.0463] | 0.8322/0.8641 |
| F2 | book_thin_minus_liquid | +72.95% | [+0.3305, +1.0267] | [+0.2637, +1.0246] | 0.1752/0.1752 |
| F2 | rest_b2b_minus_rested | +3.37% | [-0.0464, +0.1204] | [-0.0322, +0.1099] | 0.4738/0.4412 |
| F2 | move_high_minus_static | -7.13% | [-0.3303, +0.1868] | [-0.3305, +0.1623] | 0.9812/0.9812 |

## 4. Isolation strategies (trade only sub-regime) vs pooled <45m and all-window baseline

| Fold | Isolation | dROI vs pooled | BH q date/gid | dROI vs all-window | BH q date/gid |
|---|---|---:|---|---:|---|
| F1 | NO_x_thin | +1.23% | 0.1752/0.1752 | +3.28% | 0.1752/0.1752 |
| F1 | NO_x_highvar | +2.15% | 0.4462/0.4032 | +4.20% | 0.2327/0.2562 |
| F1 | NO_x_thin_x_highvar | +3.11% | 0.3776/0.3244 | +5.16% | 0.2088/0.2025 |
| F1 | NO_x_thin_x_b2b | +6.94% | 0.2222/0.1752 | +8.99% | 0.1752/0.1752 |
| F1 | YES_x_liquid | -0.73% | 1/1 | +1.33% | 1/1 |
| F2 | NO_x_thin | +0.69% | 0.2327/0.2327 | +0.83% | 0.4946/0.5007 |
| F2 | NO_x_highvar | +0.87% | 0.5957/0.5957 | +1.02% | 0.5957/0.5957 |
| F2 | NO_x_thin_x_highvar | +0.89% | 0.5957/0.5957 | +1.04% | 0.5957/0.6045 |
| F2 | NO_x_thin_x_b2b | +4.41% | 0.3244/0.3244 | +4.56% | 0.3244/0.3244 |
| F2 | YES_x_liquid | -1.49% | 1/1 | -1.35% | 1/1 |

## 5. Empirical NBA ask-fair gap and break-even stress

- Source: `fs_nba_base.parquet consensus book implied probs (po/pu) minus no-vig nv_over`, n=147886, mean=3.43c, q25/q50/q75/q90=3.14/3.40/3.68/4.01c; best-book q50/q75/q90=2.01/2.77/3.45c.
| Fold | Scenario | n_traded | ROI | Date CI95 | Gid CI95 | BH q date/gid |
|---|---|---:|---:|---|---|---|
| F1 | pooled|gap_q50_replace | 2857 | -0.68% | [-0.0399, +0.0261] | [-0.0361, +0.0257] | 0.9012/0.9012 |
| F1 | pooled|gap_q50_add_extra | 4502 | +0.73% | [-0.0199, +0.0328] | [-0.0197, +0.0305] | 0.5957/0.5957 |
| F1 | pooled|gap_q75_replace | 2495 | -1.14% | [-0.0483, +0.0228] | [-0.0445, +0.0225] | 0.9923/0.9945 |
| F1 | pooled|gap_q75_add_extra | 4192 | +0.86% | [-0.0198, +0.0361] | [-0.0202, +0.0336] | 0.5549/0.5475 |
| F1 | pooled|gap_q90_replace | 2184 | -2.02% | [-0.0569, +0.0159] | [-0.0566, +0.0130] | 1/1 |
| F1 | pooled|gap_q90_add_extra | 3852 | +0.96% | [-0.0185, +0.0394] | [-0.0162, +0.0369] | 0.5066/0.4946 |
| F1 | pooled|maker_gap_q50_replace | 4508 | -1.01% | [-0.0388, +0.0161] | [-0.0359, +0.0177] | NA/NA |
| F2 | pooled|gap_q50_replace | 2465 | -3.37% | [-0.0668, -0.0027] | [-0.0677, -0.0021] | 1/1 |
| F2 | pooled|gap_q50_add_extra | 6486 | +1.49% | [-0.0089, +0.0362] | [-0.0061, +0.0368] | 0.3593/0.3189 |
| F2 | pooled|gap_q75_replace | 2146 | -3.61% | [-0.0710, -0.0004] | [-0.0728, -0.0058] | 1/1 |
| F2 | pooled|gap_q75_add_extra | 6054 | +1.40% | [-0.0099, +0.0376] | [-0.0069, +0.0333] | 0.3777/0.3244 |
| F2 | pooled|gap_q90_replace | 1785 | -3.97% | [-0.0771, +0.0009] | [-0.0800, -0.0031] | 1/1 |
| F2 | pooled|gap_q90_add_extra | 5520 | +0.97% | [-0.0135, +0.0327] | [-0.0117, +0.0318] | 0.4462/0.4509 |
| F2 | pooled|maker_gap_q50_replace | 4170 | -2.67% | [-0.0548, -0.0026] | [-0.0541, -0.0033] | NA/NA |

### Break-even gap_crit and cushion (pooled <45m and key sub-regimes at q50 replace)

| Fold | Cell | gap_crit c | q50-replace ROI | q50-replace CI date | q50-replace BH q date |
|---|---|---:|---:|---|---|
| F1 | pooled_lt45m | 29.40 | NA | NA | NA |
| F1 | side=NO | 29.40 | -0.21% | [-0.0358, +0.0346] | 0.8034 |
| F1 | side=YES | 15.60 | -10.25% | [-0.2619, +0.0497] | 1 |
| F1 | book_liquidity=thin_nbooks_le4 | 29.40 | -0.70% | [-0.0397, +0.0310] | 0.9012 |
| F1 | book_liquidity=liquid_nbooks_ge7 | 7.90 | -5.12% | [-0.1871, +0.0792] | 1 |
| F1 | NO_x_thin | 29.40 | -0.14% | [-0.0412, +0.0352] | 0.8034 |
| F1 | NO_x_thin_x_highvar | 13.80 | -4.27% | [-0.1158, +0.0321] | 1 |
| F2 | pooled_lt45m | 17.70 | NA | NA | NA |
| F2 | side=NO | 14.90 | -3.41% | [-0.0681, -0.0023] | 1 |
| F2 | side=YES | 17.70 | -2.75% | [-0.1448, +0.0843] | 0.968 |
| F2 | book_liquidity=thin_nbooks_le4 | 17.70 | -2.95% | [-0.0638, +0.0026] | 1 |
| F2 | book_liquidity=liquid_nbooks_ge7 | 6.00 | -25.34% | [-0.5222, +0.0034] | 1 |
| F2 | NO_x_thin | 14.90 | -3.01% | [-0.0658, +0.0049] | 1 |
| F2 | NO_x_thin_x_highvar | 12.40 | -0.93% | [-0.0909, +0.0596] | 0.8938 |

## 6. Coverage / ask-proxy audit

| Fold | n_opp | n_has_open | n_high_move | n_static | markup mean c | markup=0 frac | entry-fair thin/mid/liquid (c) | entry-fair YES/NO (c) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| F1 | 37476 | 1079 | 622 | 457 | 2.78 | 0.221 | -0.92/0.00/0.00 | -0.46/-0.61 |
| F2 | 42594 | 2134 | 1438 | 696 | 2.35 | 0.339 | -1.26/-0.00/-0.00 | -0.47/-0.91 |

## 7. F3 Dec-2026 zero-refit sanity (all-window common features)

- n=7230, traded=5032, base ROI (ask==fair, 0c gap)=-3.10%, CI_date=[-0.0483, -0.0094], CI_gid=[-0.0430, -0.0190], Brier=0.151247, gap_crit=18.10c, max |ask-fair|=0.00c.
- gap_q50_replace: n_traded=3991, ROI=-5.97%, CI_date=[-0.0765, -0.0390], CI_gid=[-0.0706, -0.0478], qBH=1/1.
- gap_q75_replace: n_traded=3991, ROI=-6.26%, CI_date=[-0.0799, -0.0427], CI_gid=[-0.0744, -0.0513], qBH=1/1.
- gap_q90_replace: n_traded=3966, ROI=-6.62%, CI_date=[-0.0829, -0.0473], CI_gid=[-0.0779, -0.0542], qBH=1/1.

## 8. Gate verdicts

- **EDGE gate:** False; cells=0
- **DEPLOYABLE_FIX gate:** False; cells=0
- **STRESS-ROBUST EDGE (q50 gap replace):** False; cells=0
- Full-family BH/Holm applied to every registered p-value (reproduction, slices, combos, paired contrasts, isolation deltas, stress, F3); no subset-only correction.

## Limitations

- Historical entry asks are consensus no-vig snapshot probabilities plus recorded Kalshi ask-over-fair markup, not executable Kalshi order-book asks; thin-book snapshots with zero leg markup have an artificial discount versus fair.
- Exact dp_late requires an earlier >=45m snapshot on the same (event_id, market, player, line) key and is available for only ~2.7% of matched opportunities (F1 1079, F2 2134); full-coverage quote_deviation relative to fair is reported separately as a non-strict proxy.
- F3 Dec-2026 forward parquet has ask == fair (zero markup), so F3 zero-refit base ROI is optimistic; empirical NBA gap stress is reported on F3 as well.
- Costs use exact Kalshi taker fee and maker stress; no liquidity/depth haircut is applied.
- BH and Holm are applied across the full family of all tested p-values, not subset-only.
