# FBQ-579: NBA Teammate Rebound Cannibalization (Center vs PF/G) & High-3PA Long-Rebound Guard Correlation Copula for Combos & Stacks

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates:** formal tests=381, BH<=0.05=6, Holm<=0.05=0, hist prob-pass cells=0, F3 ROI pass cells=[], maker pass cells=[], |Delta_AS| reduction pass=False; B=2000 gid/ET-date clustered bootstrap.

## 1. Hypothesis & Guardrails
- Test the unpriced second-order structure branching FBQ-552 & FBQ-549: (a) negative teammate rebound cannibalization in bounded team DREB pools (Center REB YES x PF/G REB NO), and (b) positive high-3PA missed-shot -> guard long-rebound correlation (guard REB YES pairs + single-leg guard REB residual).
- Benchmark strictly against B1_market_close: historical F1/F2 real-vig `consensus_main` marginals (product for pairs) and F3 real Kalshi `KXNBAREB` quotes (mid-implied B1 product / single mid); zero `translated_main_fair`.
- CoS-064: ET slate_date joins (UTC->America/New_York), full Dec-2026 F3 coverage gate, real Kalshi asks spread<=0.05, exact ceil taker fees, DNP excluded, Nov 28-29 excluded; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`; no SQLite opened.

## 2. Data & Fixed Split
- Historical real-vig `consensus_main` audit: total fs_parlay rows=949,971; NBA rows=779,307; banned translated_main_fair rows=631,421; consensus_main rows=147,886; featured REB YES legs=18,724; base join match=1.0000; line match=1.0000; fair==ask rate=0.000000.
- Historical pair frame counts: {'CANN_TOP_YN': 2124, 'CANN_TOP_YY': 2124, 'CANN_ALL_YN': 17807, 'CANN_ALL_YY': 17807, 'LONG_GUARD_YY': 2443}.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`, KXNBAREB): quote files=499, quote rows=2,972,628; settled Dec ET dates=20, valid settled ticker-sides=57,450; NBA REB tickers=3,840 across 17 ET dates; T-60 entry sides=7,585; main-line tickers=1,336; kept legs=1,335 over 16 ET dates / 104 games; DNP excluded=0, unmatched=1.
- F3 pair frame counts: {'CANN_TOP_YN': 168, 'CANN_TOP_YY': 168, 'CANN_ALL_YN': 1088, 'CANN_ALL_YY': 1088, 'LONG_GUARD_YY': 183}, pair dates=16; forward-leg coverage: Dec-2026 all-sport legs=24,064/16 ET dates, NBA=7,280/15 dates; multi-date gate=True.
- Fixed WF: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 Dec-2026 zero-refit full-hist models; zero gid overlap asserted; Nov 28-29 excluded.

## 3. Empirical Teammate Rebound Correlation Matrix (Box Score)
| era | test | n | corr | CI_gid |
|---|---|---:|---:|---|
| historical_2023_24_to_2025_26 | C_C_opp_real_tpa_rate_HIGH | 1232 | -0.1566 | [-0.2104, -0.1005] |
| historical_2023_24_to_2025_26 | C_C_opp_real_tpa_rate_LOW | 1235 | -0.1434 | [-0.1970, -0.0894] |
| historical_2023_24_to_2025_26 | C_C_total_miss_fg_real_HIGH | 1334 | -0.1356 | [-0.1849, -0.0865] |
| historical_2023_24_to_2025_26 | C_C_total_miss_fg_real_LOW | 1313 | -0.1733 | [-0.2200, -0.1230] |
| historical_2023_24_to_2025_26 | C_C_opp_prior_tpa_rate_ALL | 3694 | -0.1445 | [-0.1747, -0.1147] |
| historical_2023_24_to_2025_26 | C_C_opp_prior_tpa_rate_HIGH | 1227 | -0.1712 | [-0.2235, -0.1200] |
| historical_2023_24_to_2025_26 | C_C_opp_prior_tpa_rate_LOW | 1229 | -0.1386 | [-0.1921, -0.0855] |
| historical_2023_24_to_2025_26 | C_C_total_miss_fg_prior_HIGH | 1241 | -0.1268 | [-0.1763, -0.0767] |
| historical_2023_24_to_2025_26 | C_C_total_miss_fg_prior_LOW | 1228 | -0.1840 | [-0.2355, -0.1337] |
| historical_2023_24_to_2025_26 | C_F_opp_real_tpa_rate_HIGH | 9799 | -0.0483 | [-0.0679, -0.0299] |
| historical_2023_24_to_2025_26 | C_F_opp_real_tpa_rate_LOW | 9812 | -0.0621 | [-0.0786, -0.0447] |
| historical_2023_24_to_2025_26 | C_F_total_miss_fg_real_HIGH | 10387 | -0.0777 | [-0.0961, -0.0608] |
| historical_2023_24_to_2025_26 | C_F_total_miss_fg_real_LOW | 10288 | -0.0788 | [-0.0953, -0.0625] |
| historical_2023_24_to_2025_26 | C_F_opp_prior_tpa_rate_ALL | 29313 | -0.0592 | [-0.0697, -0.0485] |
| historical_2023_24_to_2025_26 | C_F_opp_prior_tpa_rate_HIGH | 9730 | -0.0577 | [-0.0760, -0.0387] |
| historical_2023_24_to_2025_26 | C_F_opp_prior_tpa_rate_LOW | 9731 | -0.0672 | [-0.0845, -0.0501] |
| historical_2023_24_to_2025_26 | C_F_total_miss_fg_prior_HIGH | 9737 | -0.0530 | [-0.0711, -0.0339] |
| historical_2023_24_to_2025_26 | C_F_total_miss_fg_prior_LOW | 9917 | -0.0646 | [-0.0833, -0.0456] |
| historical_2023_24_to_2025_26 | C_G_opp_real_tpa_rate_HIGH | 14401 | -0.0096 | [-0.0233, 0.0054] |
| historical_2023_24_to_2025_26 | C_G_opp_real_tpa_rate_LOW | 14397 | -0.0212 | [-0.0361, -0.0076] |
| historical_2023_24_to_2025_26 | C_G_total_miss_fg_real_HIGH | 15144 | -0.0195 | [-0.0334, -0.0059] |
| historical_2023_24_to_2025_26 | C_G_total_miss_fg_real_LOW | 15312 | -0.0280 | [-0.0411, -0.0143] |
| historical_2023_24_to_2025_26 | C_G_opp_prior_tpa_rate_ALL | 43164 | -0.0087 | [-0.0167, -0.0001] |
| historical_2023_24_to_2025_26 | C_G_opp_prior_tpa_rate_HIGH | 14337 | -0.0047 | [-0.0185, 0.0101] |
| historical_2023_24_to_2025_26 | C_G_opp_prior_tpa_rate_LOW | 14339 | -0.0148 | [-0.0289, -0.0002] |
| historical_2023_24_to_2025_26 | C_G_total_miss_fg_prior_HIGH | 14717 | -0.0087 | [-0.0248, 0.0073] |
| historical_2023_24_to_2025_26 | C_G_total_miss_fg_prior_LOW | 14760 | -0.0015 | [-0.0149, 0.0120] |
| historical_2023_24_to_2025_26 | C_W_opp_real_tpa_rate_HIGH | 24186 | -0.0316 | [-0.0425, -0.0193] |
| historical_2023_24_to_2025_26 | C_W_opp_real_tpa_rate_LOW | 24165 | -0.0438 | [-0.0544, -0.0327] |
| historical_2023_24_to_2025_26 | C_W_total_miss_fg_real_HIGH | 25531 | -0.0484 | [-0.0583, -0.0381] |
| historical_2023_24_to_2025_26 | C_W_total_miss_fg_real_LOW | 25600 | -0.0571 | [-0.0669, -0.0473] |
| historical_2023_24_to_2025_26 | C_W_opp_prior_tpa_rate_ALL | 72477 | -0.0359 | [-0.0427, -0.0298] |
| historical_2023_24_to_2025_26 | C_W_opp_prior_tpa_rate_HIGH | 24065 | -0.0334 | [-0.0441, -0.0218] |
| historical_2023_24_to_2025_26 | C_W_opp_prior_tpa_rate_LOW | 24070 | -0.0416 | [-0.0523, -0.0307] |
| historical_2023_24_to_2025_26 | C_W_total_miss_fg_prior_HIGH | 24242 | -0.0299 | [-0.0411, -0.0186] |
| historical_2023_24_to_2025_26 | C_W_total_miss_fg_prior_LOW | 24386 | -0.0374 | [-0.0481, -0.0261] |
| historical_2023_24_to_2025_26 | F_F_opp_real_tpa_rate_HIGH | 12215 | -0.0336 | [-0.0487, -0.0186] |
| historical_2023_24_to_2025_26 | F_F_opp_real_tpa_rate_LOW | 12250 | -0.0488 | [-0.0631, -0.0339] |
| historical_2023_24_to_2025_26 | F_F_total_miss_fg_real_HIGH | 13047 | -0.0565 | [-0.0696, -0.0437] |
| historical_2023_24_to_2025_26 | F_F_total_miss_fg_real_LOW | 12424 | -0.0627 | [-0.0765, -0.0489] |
| historical_2023_24_to_2025_26 | F_F_opp_prior_tpa_rate_ALL | 36500 | -0.0440 | [-0.0520, -0.0350] |
| historical_2023_24_to_2025_26 | F_F_opp_prior_tpa_rate_HIGH | 12113 | -0.0414 | [-0.0562, -0.0266] |
| historical_2023_24_to_2025_26 | F_F_opp_prior_tpa_rate_LOW | 12112 | -0.0522 | [-0.0659, -0.0376] |
| historical_2023_24_to_2025_26 | F_F_total_miss_fg_prior_HIGH | 12646 | -0.0465 | [-0.0614, -0.0317] |
| historical_2023_24_to_2025_26 | F_F_total_miss_fg_prior_LOW | 12347 | -0.0416 | [-0.0566, -0.0269] |
| historical_2023_24_to_2025_26 | F_G_opp_real_tpa_rate_HIGH | 34493 | -0.0257 | [-0.0349, -0.0160] |
| historical_2023_24_to_2025_26 | F_G_opp_real_tpa_rate_LOW | 34529 | -0.0129 | [-0.0224, -0.0037] |
| historical_2023_24_to_2025_26 | F_G_total_miss_fg_real_HIGH | 36393 | -0.0372 | [-0.0462, -0.0279] |
| historical_2023_24_to_2025_26 | F_G_total_miss_fg_real_LOW | 35806 | -0.0314 | [-0.0401, -0.0224] |
| historical_2023_24_to_2025_26 | F_G_opp_prior_tpa_rate_ALL | 103181 | -0.0226 | [-0.0284, -0.0173] |
| historical_2023_24_to_2025_26 | F_G_opp_prior_tpa_rate_HIGH | 34261 | -0.0287 | [-0.0382, -0.0186] |
| historical_2023_24_to_2025_26 | F_G_opp_prior_tpa_rate_LOW | 34261 | -0.0131 | [-0.0223, -0.0037] |
| historical_2023_24_to_2025_26 | F_G_total_miss_fg_prior_HIGH | 34992 | -0.0243 | [-0.0336, -0.0147] |
| historical_2023_24_to_2025_26 | F_G_total_miss_fg_prior_LOW | 34944 | -0.0184 | [-0.0282, -0.0082] |
| historical_2023_24_to_2025_26 | G_G_opp_real_tpa_rate_HIGH | 20324 | -0.0344 | [-0.0463, -0.0210] |
| historical_2023_24_to_2025_26 | G_G_opp_real_tpa_rate_LOW | 20308 | -0.0274 | [-0.0404, -0.0142] |
| historical_2023_24_to_2025_26 | G_G_total_miss_fg_real_HIGH | 21152 | -0.0442 | [-0.0565, -0.0307] |
| historical_2023_24_to_2025_26 | G_G_total_miss_fg_real_LOW | 21534 | -0.0408 | [-0.0524, -0.0291] |
| historical_2023_24_to_2025_26 | G_G_opp_prior_tpa_rate_ALL | 60791 | -0.0300 | [-0.0378, -0.0224] |
| historical_2023_24_to_2025_26 | G_G_opp_prior_tpa_rate_HIGH | 20193 | -0.0341 | [-0.0459, -0.0219] |
| historical_2023_24_to_2025_26 | G_G_opp_prior_tpa_rate_LOW | 20194 | -0.0225 | [-0.0348, -0.0090] |
| historical_2023_24_to_2025_26 | G_G_total_miss_fg_prior_HIGH | 20435 | -0.0262 | [-0.0399, -0.0115] |
| historical_2023_24_to_2025_26 | G_G_total_miss_fg_prior_LOW | 20691 | -0.0297 | [-0.0423, -0.0170] |
| box_2026_27_Oct20_Dec23 | C_C_opp_real_tpa_rate_HIGH | 183 | 0.1305 | [-0.0238, 0.2945] |
| box_2026_27_Oct20_Dec23 | C_C_opp_real_tpa_rate_LOW | 182 | 0.0626 | [-0.0765, 0.2087] |
| box_2026_27_Oct20_Dec23 | C_C_total_miss_fg_real_HIGH | 186 | 0.0423 | [-0.0976, 0.1977] |
| box_2026_27_Oct20_Dec23 | C_C_total_miss_fg_real_LOW | 182 | 0.2396 | [0.0862, 0.3825] |
| box_2026_27_Oct20_Dec23 | C_C_opp_prior_tpa_rate_ALL | 537 | 0.0688 | [-0.0217, 0.1587] |
| box_2026_27_Oct20_Dec23 | C_C_opp_prior_tpa_rate_HIGH | 179 | 0.1425 | [-0.0126, 0.2984] |
| box_2026_27_Oct20_Dec23 | C_C_opp_prior_tpa_rate_LOW | 179 | 0.0530 | [-0.0912, 0.2086] |
| box_2026_27_Oct20_Dec23 | C_C_total_miss_fg_prior_HIGH | 182 | 0.1833 | [0.0088, 0.3489] |
| box_2026_27_Oct20_Dec23 | C_C_total_miss_fg_prior_LOW | 186 | -0.0352 | [-0.1570, 0.0983] |
| box_2026_27_Oct20_Dec23 | C_F_opp_real_tpa_rate_HIGH | 1301 | -0.0580 | [-0.1063, -0.0100] |
| box_2026_27_Oct20_Dec23 | C_F_opp_real_tpa_rate_LOW | 1342 | -0.0247 | [-0.0683, 0.0209] |
| box_2026_27_Oct20_Dec23 | C_F_total_miss_fg_real_HIGH | 1422 | -0.0658 | [-0.1052, -0.0198] |
| box_2026_27_Oct20_Dec23 | C_F_total_miss_fg_real_LOW | 1342 | -0.0167 | [-0.0563, 0.0250] |
| box_2026_27_Oct20_Dec23 | C_F_opp_prior_tpa_rate_ALL | 3893 | -0.0401 | [-0.0675, -0.0120] |
| box_2026_27_Oct20_Dec23 | C_F_opp_prior_tpa_rate_HIGH | 1300 | -0.0482 | [-0.0970, 0.0003] |
| box_2026_27_Oct20_Dec23 | C_F_opp_prior_tpa_rate_LOW | 1300 | -0.0137 | [-0.0617, 0.0357] |
| box_2026_27_Oct20_Dec23 | C_F_total_miss_fg_prior_HIGH | 1339 | -0.0412 | [-0.0842, 0.0037] |
| box_2026_27_Oct20_Dec23 | C_F_total_miss_fg_prior_LOW | 1331 | -0.0406 | [-0.0896, 0.0107] |
| box_2026_27_Oct20_Dec23 | C_G_opp_real_tpa_rate_HIGH | 1943 | 0.0487 | [0.0029, 0.0917] |
| box_2026_27_Oct20_Dec23 | C_G_opp_real_tpa_rate_LOW | 1945 | -0.0362 | [-0.0760, 0.0034] |
| box_2026_27_Oct20_Dec23 | C_G_total_miss_fg_real_HIGH | 2227 | -0.0033 | [-0.0419, 0.0348] |
| box_2026_27_Oct20_Dec23 | C_G_total_miss_fg_real_LOW | 2217 | -0.0194 | [-0.0566, 0.0168] |
| box_2026_27_Oct20_Dec23 | C_G_opp_prior_tpa_rate_ALL | 5825 | -0.0018 | [-0.0261, 0.0212] |
| box_2026_27_Oct20_Dec23 | C_G_opp_prior_tpa_rate_HIGH | 1944 | 0.0308 | [-0.0076, 0.0741] |
| box_2026_27_Oct20_Dec23 | C_G_opp_prior_tpa_rate_LOW | 1942 | 0.0028 | [-0.0381, 0.0419] |
| box_2026_27_Oct20_Dec23 | C_G_total_miss_fg_prior_HIGH | 1955 | 0.0013 | [-0.0421, 0.0445] |
| box_2026_27_Oct20_Dec23 | C_G_total_miss_fg_prior_LOW | 2031 | -0.0124 | [-0.0543, 0.0316] |
| box_2026_27_Oct20_Dec23 | C_W_opp_real_tpa_rate_HIGH | 3240 | -0.0173 | [-0.0497, 0.0136] |
| box_2026_27_Oct20_Dec23 | C_W_opp_real_tpa_rate_LOW | 3246 | -0.0456 | [-0.0728, -0.0186] |
| box_2026_27_Oct20_Dec23 | C_W_total_miss_fg_real_HIGH | 3649 | -0.0546 | [-0.0803, -0.0296] |
| box_2026_27_Oct20_Dec23 | C_W_total_miss_fg_real_LOW | 3282 | -0.0340 | [-0.0628, -0.0062] |
| box_2026_27_Oct20_Dec23 | C_W_opp_prior_tpa_rate_ALL | 9718 | -0.0354 | [-0.0520, -0.0188] |
| box_2026_27_Oct20_Dec23 | C_W_opp_prior_tpa_rate_HIGH | 3251 | -0.0214 | [-0.0493, 0.0058] |
| box_2026_27_Oct20_Dec23 | C_W_opp_prior_tpa_rate_LOW | 3256 | -0.0222 | [-0.0485, 0.0045] |
| box_2026_27_Oct20_Dec23 | C_W_total_miss_fg_prior_HIGH | 3265 | -0.0416 | [-0.0681, -0.0165] |
| box_2026_27_Oct20_Dec23 | C_W_total_miss_fg_prior_LOW | 3259 | -0.0352 | [-0.0659, -0.0061] |
| box_2026_27_Oct20_Dec23 | F_F_opp_real_tpa_rate_HIGH | 1665 | -0.0166 | [-0.0598, 0.0308] |
| box_2026_27_Oct20_Dec23 | F_F_opp_real_tpa_rate_LOW | 1645 | -0.0186 | [-0.0541, 0.0211] |
| box_2026_27_Oct20_Dec23 | F_F_total_miss_fg_real_HIGH | 1663 | -0.0350 | [-0.0745, 0.0082] |
| box_2026_27_Oct20_Dec23 | F_F_total_miss_fg_real_LOW | 1696 | -0.0490 | [-0.0807, -0.0166] |
| box_2026_27_Oct20_Dec23 | F_F_opp_prior_tpa_rate_ALL | 4922 | -0.0067 | [-0.0317, 0.0200] |
| box_2026_27_Oct20_Dec23 | F_F_opp_prior_tpa_rate_HIGH | 1643 | 0.0040 | [-0.0439, 0.0556] |
| box_2026_27_Oct20_Dec23 | F_F_opp_prior_tpa_rate_LOW | 1654 | 0.0144 | [-0.0256, 0.0621] |
| box_2026_27_Oct20_Dec23 | F_F_total_miss_fg_prior_HIGH | 1672 | 0.0024 | [-0.0452, 0.0550] |
| box_2026_27_Oct20_Dec23 | F_F_total_miss_fg_prior_LOW | 1695 | -0.0072 | [-0.0476, 0.0371] |
| box_2026_27_Oct20_Dec23 | F_G_opp_real_tpa_rate_HIGH | 4361 | -0.0199 | [-0.0514, 0.0094] |
| box_2026_27_Oct20_Dec23 | F_G_opp_real_tpa_rate_LOW | 4315 | -0.0322 | [-0.0606, -0.0038] |
| box_2026_27_Oct20_Dec23 | F_G_total_miss_fg_real_HIGH | 4577 | -0.0212 | [-0.0473, 0.0059] |
| box_2026_27_Oct20_Dec23 | F_G_total_miss_fg_real_LOW | 4362 | -0.0315 | [-0.0564, -0.0067] |
| box_2026_27_Oct20_Dec23 | F_G_opp_prior_tpa_rate_ALL | 12944 | -0.0295 | [-0.0458, -0.0121] |
| box_2026_27_Oct20_Dec23 | F_G_opp_prior_tpa_rate_HIGH | 4321 | -0.0378 | [-0.0665, -0.0095] |
| box_2026_27_Oct20_Dec23 | F_G_opp_prior_tpa_rate_LOW | 4315 | -0.0456 | [-0.0771, -0.0154] |
| box_2026_27_Oct20_Dec23 | F_G_total_miss_fg_prior_HIGH | 4382 | -0.0193 | [-0.0484, 0.0084] |
| box_2026_27_Oct20_Dec23 | F_G_total_miss_fg_prior_LOW | 4388 | -0.0371 | [-0.0632, -0.0101] |
| box_2026_27_Oct20_Dec23 | G_G_opp_real_tpa_rate_HIGH | 2561 | 0.0158 | [-0.0197, 0.0515] |
| box_2026_27_Oct20_Dec23 | G_G_opp_real_tpa_rate_LOW | 2556 | 0.0042 | [-0.0305, 0.0391] |
| box_2026_27_Oct20_Dec23 | G_G_total_miss_fg_real_HIGH | 2916 | 0.0044 | [-0.0285, 0.0372] |
| box_2026_27_Oct20_Dec23 | G_G_total_miss_fg_real_LOW | 2868 | -0.0177 | [-0.0487, 0.0141] |
| box_2026_27_Oct20_Dec23 | G_G_opp_prior_tpa_rate_ALL | 7653 | 0.0058 | [-0.0149, 0.0271] |
| box_2026_27_Oct20_Dec23 | G_G_opp_prior_tpa_rate_HIGH | 2562 | 0.0061 | [-0.0270, 0.0447] |
| box_2026_27_Oct20_Dec23 | G_G_opp_prior_tpa_rate_LOW | 2551 | 0.0195 | [-0.0172, 0.0581] |
| box_2026_27_Oct20_Dec23 | G_G_total_miss_fg_prior_HIGH | 2570 | 0.0230 | [-0.0153, 0.0635] |
| box_2026_27_Oct20_Dec23 | G_G_total_miss_fg_prior_LOW | 2566 | -0.0199 | [-0.0512, 0.0099] |

Conditional high/low tercile cuts are listed in JSON `empirical_pair_correlation.eras.*.tests`.

## 4. Historical OOS F1/F2 vs B1_market_close (real-vig consensus_main)
### 4.1 Teammate Pair Joint Probability (primary copula / residual logit)
| fold | cell | model | n | hit | B1 Brier | model Brier | dBrier | CI_gid | CI_date | dLL | q_BH |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | CANN_TOP_YN_ALL | BOX_GAUSSIAN | 741 | 0.256 | 0.1890 | 0.1891 | 0.00007 | [-0.00037, 0.00046] | [-0.00032, 0.00047] | 0.00024 | 1.0000 |
| F1 | CANN_TOP_YN_ALL | BOX_STUDENTT | 741 | 0.256 | 0.1890 | 0.1891 | 0.00006 | [-0.00038, 0.00046] | [-0.00033, 0.00047] | 0.00023 | 1.0000 |
| F1 | CANN_TOP_YN_ALL | RESID_LOGIT | 741 | 0.256 | 0.1890 | 0.1891 | 0.00004 | [-0.00020, 0.00027] | [-0.00018, 0.00028] | 0.00011 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 330 | 0.267 | 0.1933 | 0.1933 | 0.00005 | [-0.00046, 0.00058] | [-0.00045, 0.00052] | 0.00024 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_CENTER_SHARE | BOX_STUDENTT | 330 | 0.267 | 0.1933 | 0.1933 | 0.00005 | [-0.00047, 0.00058] | [-0.00046, 0.00051] | 0.00024 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_CENTER_SHARE | RESID_LOGIT | 330 | 0.267 | 0.1933 | 0.1933 | 0.00006 | [-0.00025, 0.00038] | [-0.00025, 0.00040] | 0.00017 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_MISSFG | BOX_GAUSSIAN | 352 | 0.236 | 0.1789 | 0.1789 | 0.00008 | [-0.00069, 0.00085] | [-0.00068, 0.00080] | 0.00028 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_MISSFG | BOX_STUDENTT | 352 | 0.236 | 0.1789 | 0.1789 | 0.00008 | [-0.00069, 0.00085] | [-0.00068, 0.00080] | 0.00028 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_MISSFG | RESID_LOGIT | 352 | 0.236 | 0.1789 | 0.1787 | -0.00012 | [-0.00035, 0.00012] | [-0.00038, 0.00015] | -0.00030 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_OPP3PA | BOX_GAUSSIAN | 418 | 0.273 | 0.1963 | 0.1962 | -0.00007 | [-0.00070, 0.00052] | [-0.00070, 0.00054] | -0.00010 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_OPP3PA | BOX_STUDENTT | 418 | 0.273 | 0.1963 | 0.1962 | -0.00008 | [-0.00070, 0.00052] | [-0.00071, 0.00053] | -0.00012 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_OPP3PA | RESID_LOGIT | 418 | 0.273 | 0.1963 | 0.1964 | 0.00017 | [-0.00008, 0.00043] | [-0.00009, 0.00042] | 0.00044 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_BOTH | BOX_GAUSSIAN | 160 | 0.237 | 0.1782 | 0.1782 | 0.00005 | [-0.00093, 0.00095] | [-0.00092, 0.00094] | 0.00027 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_BOTH | BOX_STUDENTT | 160 | 0.237 | 0.1782 | 0.1782 | 0.00004 | [-0.00093, 0.00095] | [-0.00092, 0.00094] | 0.00027 | 1.0000 |
| F1 | CANN_TOP_YN_HIGH_BOTH | RESID_LOGIT | 160 | 0.237 | 0.1782 | 0.1780 | -0.00013 | [-0.00045, 0.00023] | [-0.00048, 0.00021] | -0.00034 | 1.0000 |
| F1 | CANN_TOP_YY_ALL | BOX_GAUSSIAN | 741 | 0.273 | 0.1984 | 0.1985 | 0.00013 | [-0.00030, 0.00056] | [-0.00028, 0.00061] | 0.00041 | 1.0000 |
| F1 | CANN_TOP_YY_ALL | BOX_STUDENTT | 741 | 0.273 | 0.1984 | 0.1985 | 0.00012 | [-0.00031, 0.00055] | [-0.00029, 0.00060] | 0.00039 | 1.0000 |
| F1 | CANN_TOP_YY_ALL | RESID_LOGIT | 741 | 0.273 | 0.1984 | 0.2009 | 0.00247 | [0.00046, 0.00450] | [0.00041, 0.00447] | 0.00709 | 1.0000 |
| F1 | CANN_TOP_YY_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 330 | 0.267 | 0.1953 | 0.1953 | 0.00005 | [-0.00047, 0.00060] | [-0.00048, 0.00066] | 0.00015 | 1.0000 |
| F1 | CANN_TOP_YY_HIGH_CENTER_SHARE | BOX_STUDENTT | 330 | 0.267 | 0.1953 | 0.1953 | 0.00004 | [-0.00048, 0.00058] | [-0.00049, 0.00065] | 0.00012 | 1.0000 |
| F1 | CANN_TOP_YY_HIGH_CENTER_SHARE | RESID_LOGIT | 330 | 0.267 | 0.1953 | 0.1975 | 0.00224 | [-0.00078, 0.00535] | [-0.00077, 0.00538] | 0.00639 | 1.0000 |
| F1 | CANN_ALL_YN_ALL | BOX_GAUSSIAN | 6261 | 0.269 | 0.1951 | 0.1950 | -0.00011 | [-0.00024, 0.00002] | [-0.00024, 0.00001] | -0.00028 | 0.9126 |
| F1 | CANN_ALL_YN_ALL | BOX_STUDENTT | 6261 | 0.269 | 0.1951 | 0.1950 | -0.00011 | [-0.00024, 0.00002] | [-0.00024, 0.00001] | -0.00028 | 0.9126 |
| F1 | CANN_ALL_YN_ALL | RESID_LOGIT | 6261 | 0.269 | 0.1951 | 0.1952 | 0.00012 | [-0.00000, 0.00024] | [-0.00000, 0.00024] | 0.00030 | 1.0000 |
| F1 | CANN_ALL_YN_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 3179 | 0.275 | 0.1979 | 0.1978 | -0.00016 | [-0.00035, 0.00004] | [-0.00039, 0.00004] | -0.00042 | 0.9126 |
| F1 | CANN_ALL_YN_HIGH_CENTER_SHARE | BOX_STUDENTT | 3179 | 0.275 | 0.1979 | 0.1978 | -0.00016 | [-0.00035, 0.00004] | [-0.00039, 0.00004] | -0.00042 | 0.9126 |
| F1 | CANN_ALL_YN_HIGH_CENTER_SHARE | RESID_LOGIT | 3179 | 0.275 | 0.1979 | 0.1981 | 0.00012 | [-0.00006, 0.00030] | [-0.00004, 0.00029] | 0.00031 | 1.0000 |
| F1 | CANN_ALL_YN_HIGH_MISSFG | BOX_GAUSSIAN | 2992 | 0.260 | 0.1904 | 0.1903 | -0.00008 | [-0.00030, 0.00014] | [-0.00032, 0.00015] | -0.00018 | 1.0000 |
| F1 | CANN_ALL_YN_HIGH_MISSFG | BOX_STUDENTT | 2992 | 0.260 | 0.1904 | 0.1903 | -0.00008 | [-0.00030, 0.00013] | [-0.00032, 0.00015] | -0.00017 | 1.0000 |
| F1 | CANN_ALL_YN_HIGH_MISSFG | RESID_LOGIT | 2992 | 0.260 | 0.1904 | 0.1904 | -0.00000 | [-0.00013, 0.00013] | [-0.00013, 0.00014] | -0.00002 | 1.0000 |
| F1 | CANN_ALL_YY_ALL | BOX_GAUSSIAN | 6261 | 0.241 | 0.1816 | 0.1816 | 0.00001 | [-0.00011, 0.00013] | [-0.00011, 0.00013] | 0.00003 | 1.0000 |
| F1 | CANN_ALL_YY_ALL | BOX_STUDENTT | 6261 | 0.241 | 0.1816 | 0.1816 | 0.00001 | [-0.00011, 0.00013] | [-0.00011, 0.00013] | 0.00002 | 1.0000 |
| F1 | CANN_ALL_YY_ALL | RESID_LOGIT | 6261 | 0.241 | 0.1816 | 0.1824 | 0.00084 | [-0.00028, 0.00194] | [-0.00035, 0.00202] | 0.00232 | 1.0000 |
| F1 | LONG_GUARD_YY_ALL | BOX_GAUSSIAN | 845 | 0.228 | 0.1755 | 0.1756 | 0.00016 | [-0.00026, 0.00056] | [-0.00028, 0.00058] | 0.00045 | 1.0000 |
| F1 | LONG_GUARD_YY_ALL | BOX_STUDENTT | 845 | 0.228 | 0.1755 | 0.1756 | 0.00015 | [-0.00027, 0.00056] | [-0.00028, 0.00057] | 0.00044 | 1.0000 |
| F1 | LONG_GUARD_YY_ALL | RESID_LOGIT | 845 | 0.228 | 0.1755 | 0.1751 | -0.00037 | [-0.00193, 0.00118] | [-0.00207, 0.00130] | -0.00098 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_OPP3PA | BOX_GAUSSIAN | 480 | 0.219 | 0.1699 | 0.1702 | 0.00023 | [-0.00039, 0.00082] | [-0.00041, 0.00088] | 0.00066 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_OPP3PA | BOX_STUDENTT | 480 | 0.219 | 0.1699 | 0.1702 | 0.00023 | [-0.00040, 0.00083] | [-0.00040, 0.00088] | 0.00067 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_OPP3PA | RESID_LOGIT | 480 | 0.219 | 0.1699 | 0.1688 | -0.00113 | [-0.00300, 0.00084] | [-0.00301, 0.00086] | -0.00329 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_MISSFG | BOX_GAUSSIAN | 416 | 0.243 | 0.1822 | 0.1822 | -0.00002 | [-0.00078, 0.00064] | [-0.00065, 0.00064] | 0.00001 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_MISSFG | BOX_STUDENTT | 416 | 0.243 | 0.1822 | 0.1822 | -0.00002 | [-0.00078, 0.00063] | [-0.00065, 0.00063] | 0.00001 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_MISSFG | RESID_LOGIT | 416 | 0.243 | 0.1822 | 0.1827 | 0.00048 | [-0.00178, 0.00283] | [-0.00179, 0.00280] | 0.00125 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_BOTH | BOX_GAUSSIAN | 246 | 0.244 | 0.1826 | 0.1825 | -0.00011 | [-0.00119, 0.00086] | [-0.00120, 0.00091] | -0.00018 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_BOTH | BOX_STUDENTT | 246 | 0.244 | 0.1826 | 0.1825 | -0.00011 | [-0.00119, 0.00085] | [-0.00119, 0.00090] | -0.00019 | 1.0000 |
| F1 | LONG_GUARD_YY_HIGH_BOTH | RESID_LOGIT | 246 | 0.244 | 0.1826 | 0.1828 | 0.00018 | [-0.00256, 0.00299] | [-0.00255, 0.00302] | 0.00040 | 1.0000 |
| F2 | CANN_TOP_YN_ALL | BOX_GAUSSIAN | 716 | 0.240 | 0.1823 | 0.1824 | 0.00010 | [-0.00018, 0.00039] | [-0.00017, 0.00037] | 0.00030 | 1.0000 |
| F2 | CANN_TOP_YN_ALL | BOX_STUDENTT | 716 | 0.240 | 0.1823 | 0.1824 | 0.00010 | [-0.00019, 0.00039] | [-0.00017, 0.00035] | 0.00029 | 1.0000 |
| F2 | CANN_TOP_YN_ALL | RESID_LOGIT | 716 | 0.240 | 0.1823 | 0.1825 | 0.00014 | [-0.00001, 0.00029] | [0.00000, 0.00028] | 0.00040 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 285 | 0.242 | 0.1822 | 0.1823 | 0.00007 | [-0.00032, 0.00049] | [-0.00031, 0.00045] | 0.00024 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_CENTER_SHARE | BOX_STUDENTT | 285 | 0.242 | 0.1822 | 0.1823 | 0.00006 | [-0.00032, 0.00048] | [-0.00031, 0.00045] | 0.00023 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_CENTER_SHARE | RESID_LOGIT | 285 | 0.242 | 0.1822 | 0.1824 | 0.00012 | [-0.00016, 0.00039] | [-0.00018, 0.00040] | 0.00036 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_MISSFG | BOX_GAUSSIAN | 315 | 0.229 | 0.1742 | 0.1743 | 0.00012 | [-0.00038, 0.00058] | [-0.00037, 0.00056] | 0.00038 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_MISSFG | BOX_STUDENTT | 315 | 0.229 | 0.1742 | 0.1743 | 0.00011 | [-0.00039, 0.00057] | [-0.00038, 0.00054] | 0.00035 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_MISSFG | RESID_LOGIT | 315 | 0.229 | 0.1742 | 0.1742 | 0.00002 | [-0.00022, 0.00025] | [-0.00023, 0.00025] | 0.00010 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_OPP3PA | BOX_GAUSSIAN | 307 | 0.231 | 0.1768 | 0.1771 | 0.00034 | [-0.00008, 0.00075] | [-0.00008, 0.00075] | 0.00096 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_OPP3PA | BOX_STUDENTT | 307 | 0.231 | 0.1768 | 0.1771 | 0.00034 | [-0.00009, 0.00076] | [-0.00008, 0.00075] | 0.00096 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_OPP3PA | RESID_LOGIT | 307 | 0.231 | 0.1768 | 0.1770 | 0.00019 | [-0.00006, 0.00044] | [-0.00007, 0.00045] | 0.00054 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_BOTH | BOX_GAUSSIAN | 126 | 0.254 | 0.1850 | 0.1848 | -0.00013 | [-0.00062, 0.00035] | [-0.00057, 0.00034] | -0.00027 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_BOTH | BOX_STUDENTT | 126 | 0.254 | 0.1850 | 0.1848 | -0.00014 | [-0.00064, 0.00033] | [-0.00059, 0.00032] | -0.00031 | 1.0000 |
| F2 | CANN_TOP_YN_HIGH_BOTH | RESID_LOGIT | 126 | 0.254 | 0.1850 | 0.1849 | -0.00010 | [-0.00056, 0.00036] | [-0.00056, 0.00032] | -0.00015 | 1.0000 |
| F2 | CANN_TOP_YY_ALL | BOX_GAUSSIAN | 716 | 0.240 | 0.1818 | 0.1818 | -0.00007 | [-0.00033, 0.00018] | [-0.00032, 0.00018] | -0.00020 | 1.0000 |
| F2 | CANN_TOP_YY_ALL | BOX_STUDENTT | 716 | 0.240 | 0.1818 | 0.1818 | -0.00006 | [-0.00033, 0.00019] | [-0.00032, 0.00019] | -0.00018 | 1.0000 |
| F2 | CANN_TOP_YY_ALL | RESID_LOGIT | 716 | 0.240 | 0.1818 | 0.1818 | -0.00003 | [-0.00021, 0.00014] | [-0.00020, 0.00016] | -0.00010 | 1.0000 |
| F2 | CANN_TOP_YY_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 285 | 0.260 | 0.1913 | 0.1914 | 0.00007 | [-0.00034, 0.00047] | [-0.00030, 0.00044] | 0.00020 | 1.0000 |
| F2 | CANN_TOP_YY_HIGH_CENTER_SHARE | BOX_STUDENTT | 285 | 0.260 | 0.1913 | 0.1914 | 0.00007 | [-0.00034, 0.00047] | [-0.00030, 0.00044] | 0.00020 | 1.0000 |
| F2 | CANN_TOP_YY_HIGH_CENTER_SHARE | RESID_LOGIT | 285 | 0.260 | 0.1913 | 0.1913 | 0.00001 | [-0.00030, 0.00031] | [-0.00030, 0.00032] | 0.00003 | 1.0000 |
| F2 | CANN_ALL_YN_ALL | BOX_GAUSSIAN | 6003 | 0.253 | 0.1875 | 0.1875 | -0.00007 | [-0.00025, 0.00012] | [-0.00026, 0.00013] | -0.00017 | 1.0000 |
| F2 | CANN_ALL_YN_ALL | BOX_STUDENTT | 6003 | 0.253 | 0.1875 | 0.1875 | -0.00007 | [-0.00026, 0.00012] | [-0.00026, 0.00012] | -0.00018 | 1.0000 |
| F2 | CANN_ALL_YN_ALL | RESID_LOGIT | 6003 | 0.253 | 0.1875 | 0.1875 | -0.00000 | [-0.00032, 0.00031] | [-0.00033, 0.00032] | -0.00000 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_CENTER_SHARE | BOX_GAUSSIAN | 2639 | 0.255 | 0.1888 | 0.1887 | -0.00007 | [-0.00038, 0.00023] | [-0.00038, 0.00021] | -0.00018 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_CENTER_SHARE | BOX_STUDENTT | 2639 | 0.255 | 0.1888 | 0.1887 | -0.00007 | [-0.00038, 0.00023] | [-0.00038, 0.00022] | -0.00018 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_CENTER_SHARE | RESID_LOGIT | 2639 | 0.255 | 0.1888 | 0.1887 | -0.00003 | [-0.00050, 0.00045] | [-0.00050, 0.00042] | -0.00006 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_MISSFG | BOX_GAUSSIAN | 2678 | 0.252 | 0.1871 | 0.1870 | -0.00007 | [-0.00038, 0.00022] | [-0.00040, 0.00023] | -0.00020 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_MISSFG | BOX_STUDENTT | 2678 | 0.252 | 0.1871 | 0.1870 | -0.00008 | [-0.00038, 0.00022] | [-0.00040, 0.00023] | -0.00020 | 1.0000 |
| F2 | CANN_ALL_YN_HIGH_MISSFG | RESID_LOGIT | 2678 | 0.252 | 0.1871 | 0.1871 | 0.00002 | [-0.00047, 0.00051] | [-0.00053, 0.00054] | 0.00007 | 1.0000 |
| F2 | CANN_ALL_YY_ALL | BOX_GAUSSIAN | 6003 | 0.234 | 0.1788 | 0.1788 | 0.00001 | [-0.00016, 0.00020] | [-0.00017, 0.00018] | 0.00005 | 1.0000 |
| F2 | CANN_ALL_YY_ALL | BOX_STUDENTT | 6003 | 0.234 | 0.1788 | 0.1788 | 0.00001 | [-0.00016, 0.00020] | [-0.00017, 0.00018] | 0.00004 | 1.0000 |
| F2 | CANN_ALL_YY_ALL | RESID_LOGIT | 6003 | 0.234 | 0.1788 | 0.1787 | -0.00004 | [-0.00063, 0.00057] | [-0.00061, 0.00052] | -0.00008 | 1.0000 |
| F2 | LONG_GUARD_YY_ALL | BOX_GAUSSIAN | 821 | 0.236 | 0.1782 | 0.1782 | -0.00003 | [-0.00035, 0.00033] | [-0.00038, 0.00032] | -0.00013 | 1.0000 |
| F2 | LONG_GUARD_YY_ALL | BOX_STUDENTT | 821 | 0.236 | 0.1782 | 0.1782 | -0.00004 | [-0.00037, 0.00032] | [-0.00040, 0.00030] | -0.00017 | 1.0000 |

### 4.2 Single-Leg REB YES Residual Models (guard/center/wing cells)
| fold | cell | model | n | hit | B1 Brier | model Brier | dBrier | CI_gid | CI_date | dLL | q_BH |
|---|---|---|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | GUARD_REB_YES_ALL | RESID_LOGIT | 3094 | 0.481 | 0.2451 | 0.2450 | -0.00013 | [-0.00108, 0.00087] | [-0.00110, 0.00091] | -0.00028 | 1.0000 |
| F1 | GUARD_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 1759 | 0.489 | 0.2453 | 0.2454 | 0.00013 | [-0.00105, 0.00135] | [-0.00106, 0.00131] | 0.00028 | 1.0000 |
| F1 | GUARD_REB_YES_HIGH_MISSFG | RESID_LOGIT | 1453 | 0.493 | 0.2422 | 0.2427 | 0.00049 | [-0.00088, 0.00184] | [-0.00088, 0.00190] | 0.00097 | 1.0000 |
| F1 | GUARD_REB_YES_HIGH_BOTH | RESID_LOGIT | 859 | 0.510 | 0.2435 | 0.2448 | 0.00132 | [-0.00036, 0.00299] | [-0.00033, 0.00301] | 0.00266 | 1.0000 |
| F1 | CENTER_REB_YES_ALL | RESID_LOGIT | 1045 | 0.511 | 0.2469 | 0.2493 | 0.00245 | [0.00034, 0.00461] | [0.00022, 0.00462] | 0.00490 | 1.0000 |
| F1 | CENTER_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 597 | 0.509 | 0.2456 | 0.2478 | 0.00224 | [-0.00054, 0.00497] | [-0.00081, 0.00516] | 0.00447 | 1.0000 |
| F1 | CENTER_REB_YES_HIGH_MISSFG | RESID_LOGIT | 510 | 0.512 | 0.2465 | 0.2487 | 0.00222 | [-0.00070, 0.00508] | [-0.00101, 0.00533] | 0.00444 | 1.0000 |
| F1 | CENTER_REB_YES_HIGH_CENTER_SHARE | RESID_LOGIT | 543 | 0.510 | 0.2473 | 0.2497 | 0.00245 | [-0.00063, 0.00527] | [-0.00050, 0.00548] | 0.00493 | 1.0000 |
| F1 | WING_REB_YES_ALL | RESID_LOGIT | 2262 | 0.479 | 0.2477 | 0.2474 | -0.00029 | [-0.00132, 0.00074] | [-0.00140, 0.00080] | -0.00058 | 1.0000 |
| F1 | WING_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 1280 | 0.472 | 0.2484 | 0.2478 | -0.00065 | [-0.00213, 0.00084] | [-0.00233, 0.00093] | -0.00128 | 1.0000 |
| F1 | WING_REB_YES_HIGH_MISSFG | RESID_LOGIT | 1159 | 0.497 | 0.2477 | 0.2483 | 0.00061 | [-0.00088, 0.00213] | [-0.00085, 0.00201] | 0.00121 | 1.0000 |
| F2 | GUARD_REB_YES_ALL | RESID_LOGIT | 3026 | 0.478 | 0.2456 | 0.2455 | -0.00014 | [-0.00098, 0.00067] | [-0.00089, 0.00063] | -0.00030 | 1.0000 |
| F2 | GUARD_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 1254 | 0.483 | 0.2448 | 0.2447 | -0.00008 | [-0.00122, 0.00102] | [-0.00105, 0.00092] | -0.00018 | 1.0000 |
| F2 | GUARD_REB_YES_HIGH_MISSFG | RESID_LOGIT | 1321 | 0.473 | 0.2459 | 0.2456 | -0.00039 | [-0.00150, 0.00070] | [-0.00148, 0.00077] | -0.00079 | 1.0000 |
| F2 | GUARD_REB_YES_HIGH_BOTH | RESID_LOGIT | 633 | 0.463 | 0.2458 | 0.2448 | -0.00099 | [-0.00236, 0.00031] | [-0.00226, 0.00024] | -0.00202 | 0.9126 |
| F2 | CENTER_REB_YES_ALL | RESID_LOGIT | 1029 | 0.484 | 0.2494 | 0.2492 | -0.00018 | [-0.00075, 0.00041] | [-0.00069, 0.00034] | -0.00035 | 1.0000 |
| F2 | CENTER_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 443 | 0.456 | 0.2479 | 0.2477 | -0.00029 | [-0.00099, 0.00041] | [-0.00101, 0.00044] | -0.00059 | 1.0000 |
| F2 | CENTER_REB_YES_HIGH_MISSFG | RESID_LOGIT | 452 | 0.482 | 0.2494 | 0.2493 | -0.00013 | [-0.00074, 0.00048] | [-0.00072, 0.00044] | -0.00027 | 1.0000 |
| F2 | CENTER_REB_YES_HIGH_CENTER_SHARE | RESID_LOGIT | 466 | 0.489 | 0.2501 | 0.2498 | -0.00031 | [-0.00119, 0.00060] | [-0.00119, 0.00054] | -0.00062 | 1.0000 |
| F2 | WING_REB_YES_ALL | RESID_LOGIT | 2077 | 0.473 | 0.2465 | 0.2460 | -0.00052 | [-0.00140, 0.00042] | [-0.00138, 0.00034] | -0.00106 | 1.0000 |
| F2 | WING_REB_YES_HIGH_OPP3PA | RESID_LOGIT | 916 | 0.467 | 0.2458 | 0.2449 | -0.00082 | [-0.00228, 0.00056] | [-0.00218, 0.00065] | -0.00165 | 1.0000 |
| F2 | WING_REB_YES_HIGH_MISSFG | RESID_LOGIT | 945 | 0.474 | 0.2475 | 0.2472 | -0.00033 | [-0.00162, 0.00101] | [-0.00157, 0.00090] | -0.00065 | 1.0000 |

### 4.3 Pair Joint-Hit Lift Diagnostics (joint hit / product of market marginals)
| frame | n | joint hit | mean B1 | lift | hit A | hit B |
|---|---:|---:|---:|---:|---:|---:|
| CANN_TOP_YN | 2124 | 0.2476 | 0.2496 | 0.9920 | 0.4920 | 0.5108 |
| CANN_TOP_YY | 2124 | 0.2444 | 0.2469 | 0.9897 | 0.4920 | 0.4892 |
| CANN_ALL_YN | 17807 | 0.2564 | 0.2504 | 1.0240 | 0.4865 | 0.5204 |
| CANN_ALL_YY | 17807 | 0.2301 | 0.2456 | 0.9368 | 0.4865 | 0.4796 |
| LONG_GUARD_YY | 2443 | 0.2280 | 0.2469 | 0.9235 | 0.4851 | 0.4756 |
| F3_CANN_TOP_YN | 168 | 0.2440 | 0.2564 | 0.9520 | 0.4464 | 0.5595 |
| F3_CANN_TOP_YY | 168 | 0.2024 | 0.1976 | 1.0240 | 0.4464 | 0.4405 |
| F3_CANN_ALL_YN | 1088 | 0.2555 | 0.2466 | 1.0361 | 0.4596 | 0.5717 |
| F3_CANN_ALL_YY | 1088 | 0.2040 | 0.2019 | 1.0104 | 0.4596 | 0.4283 |
| F3_LONG_GUARD_YY | 183 | 0.1694 | 0.2065 | 0.8202 | 0.3880 | 0.4098 |

## 5. F3 Dec-2026 Real Kalshi (KXNBAREB main lines, real asks)
### 5.1 Pair Cells: Joint Probability & RFQ / W2 Taker Arms
| cell | n | dates | joint hit | B1 Brier | model Brier | dBrier | RFQ_ALL ROI [CI_gid] [CI_date] | RFQ_EDGE n/ROI | W2_STACK ROI |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| CANN_TOP_YN_ALL | 168 | 16 | 0.2440 | 0.1568 | 0.1570 | 0.00026 | -19.44% [-38.76%, 0.41%] [-33.76%, -4.75%] | 0/- | -5.69% |
| CANN_TOP_YN_HIGH_CENTER_SHARE | 57 | 13 | 0.2632 | 0.1536 | 0.1539 | 0.00029 | -7.43% [-40.41%, 28.56%] [-35.79%, 27.96%] | 0/- | -0.60% |
| CANN_TOP_YN_HIGH_MISSFG | 38 | 13 | 0.2105 | 0.1370 | 0.1364 | -0.00061 | -27.02% [-72.13%, 22.93%] [-75.98%, 27.30%] | 0/- | -16.41% |
| CANN_TOP_YN_HIGH_OPP3PA | 82 | 16 | 0.2073 | 0.1391 | 0.1393 | 0.00019 | -32.91% [-55.98%, -7.33%] [-59.59%, -3.91%] | 0/- | -9.03% |
| CANN_TOP_YY_ALL | 168 | 16 | 0.2024 | 0.1507 | 0.1511 | 0.00040 | -14.51% [-40.03%, 12.23%] [-38.37%, 15.66%] | 0/- | -6.42% |
| CANN_TOP_YY_HIGH_CENTER_SHARE | 57 | 13 | 0.1053 | 0.1045 | 0.1052 | 0.00074 | -51.09% [-91.31%, -8.06%] [-85.19%, 5.39%] | 0/- | -21.77% |
| CANN_ALL_YN_ALL | 1088 | 16 | 0.2555 | 0.1563 | 0.1562 | -0.00005 | -12.55% [-27.48%, 2.06%] [-25.88%, 2.57%] | 0/- | -1.83% |
| CANN_ALL_YN_HIGH_CENTER_SHARE | 410 | 13 | 0.2707 | 0.1613 | 0.1613 | 0.00000 | -8.75% [-34.60%, 17.83%] [-30.18%, 20.71%] | 0/- | 1.17% |
| CANN_ALL_YN_HIGH_MISSFG | 298 | 13 | 0.2081 | 0.1344 | 0.1345 | 0.00011 | -28.65% [-53.20%, -1.62%] [-55.34%, 2.56%] | 0/- | -6.46% |
| CANN_ALL_YY_ALL | 1088 | 16 | 0.2040 | 0.1364 | 0.1364 | -0.00002 | -15.56% [-29.97%, -1.27%] [-29.33%, 4.26%] | 0/- | -6.84% |
| LONG_GUARD_YY_ALL | 183 | 16 | 0.1694 | 0.1152 | 0.1147 | -0.00048 | -31.25% [-51.94%, -10.38%] [-52.58%, -8.85%] | 0/- | -15.74% |
| LONG_GUARD_YY_HIGH_OPP3PA | 93 | 16 | 0.0968 | 0.0796 | 0.0790 | -0.00056 | -57.97% [-80.99%, -33.34%] [-79.48%, -32.99%] | 0/- | -23.23% |
| LONG_GUARD_YY_HIGH_MISSFG | 46 | 13 | 0.1957 | 0.0873 | 0.0870 | -0.00032 | -29.75% [-56.89%, -5.82%] [-58.39%, -2.82%] | 0/- | -19.76% |

### 5.2 Single-Leg REB YES Cells: Probability & Taker Arms
| cell | n | dates | hit | B1 Brier | model Brier | dBrier | PURE_YES ROI [CI_gid] [CI_date] | MODEL_EDGE n/ROI |
|---|---:|---:|---:|---:|---:|---:|---|---|
| GUARD_REB_YES_ALL | 603 | 16 | 0.3980 | 0.1822 | 0.1811 | -0.00109 | -15.55% [-22.54%, -8.16%] [-21.00%, -9.94%] | 0/- |
| GUARD_REB_YES_HIGH_OPP3PA | 316 | 16 | 0.3544 | 0.1715 | 0.1698 | -0.00176 | -20.94% [-30.78%, -11.91%] [-29.68%, -13.71%] | 0/- |
| GUARD_REB_YES_HIGH_MISSFG | 145 | 13 | 0.3862 | 0.1678 | 0.1659 | -0.00194 | -22.47% [-36.31%, -10.03%] [-33.23%, -12.00%] | 0/- |
| GUARD_REB_YES_HIGH_BOTH | 83 | 12 | 0.3855 | 0.1590 | 0.1575 | -0.00148 | -19.11% [-35.99%, -6.41%] [-34.17%, -9.05%] | 0/- |
| CENTER_REB_YES_ALL | 211 | 16 | 0.4645 | 0.1938 | 0.1947 | 0.00086 | -1.25% [-14.97%, 12.62%] [-15.20%, 16.00%] | 0/- |
| CENTER_REB_YES_HIGH_OPP3PA | 104 | 16 | 0.4808 | 0.2119 | 0.2132 | 0.00136 | 0.34% [-19.93%, 19.62%] [-19.39%, 22.53%] | 0/- |
| CENTER_REB_YES_HIGH_MISSFG | 57 | 13 | 0.4561 | 0.1956 | 0.1954 | -0.00016 | -6.04% [-28.64%, 15.05%] [-30.72%, 16.03%] | 0/- |
| CENTER_REB_YES_HIGH_CENTER_SHARE | 83 | 13 | 0.4096 | 0.1956 | 0.1963 | 0.00074 | -8.16% [-31.69%, 16.53%] [-30.74%, 21.63%] | 0/- |
| WING_REB_YES_ALL | 521 | 16 | 0.4741 | 0.1962 | 0.1969 | 0.00076 | -3.44% [-10.89%, 3.37%] [-9.81%, 4.28%] | 0/- |
| WING_REB_YES_HIGH_OPP3PA | 273 | 16 | 0.4908 | 0.2045 | 0.2057 | 0.00124 | -1.80% [-10.89%, 7.69%] [-11.44%, 9.31%] | 0/- |
| WING_REB_YES_HIGH_MISSFG | 129 | 13 | 0.4961 | 0.2016 | 0.2029 | 0.00132 | 1.88% [-15.40%, 16.44%] [-18.34%, 17.53%] | 0/- |

## 6. Maker Fill-Conditional Simulation & Adverse Selection (CoS-064 Guardrail 3)
- Shadow cache rows=9,989, NBA KXNBAREB rows=552, ET dates=9 (diagnostic <15 dates).
| cell | n | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill_bid | AS_diff_vs_all (point / CI_gid / CI_date) |
|---|---:|---:|---:|---:|---:|---:|---|
| SH_ALL_REB_YES | 276 | 60 | 0.217 | 0.5500 | -0.0297 | 0.73% | -0.0209 [-0.0641, 0.0735] [-0.0653, 0.0766] |
| SH_CENTER_REB_YES | 45 | 8 | 0.178 | 0.5000 | -0.1000 | -4.76% | 0.0494 [-0.0713, 0.3584] [-0.0603, 0.4949] |
| SH_GUARD_REB_YES | 116 | 20 | 0.172 | 0.5500 | -0.0017 | 14.58% | -0.0488 [-0.1049, 0.1884] [-0.1257, 0.0708] |
| SH_WING_REB_YES | 115 | 32 | 0.278 | 0.5625 | -0.0375 | -5.06% | -0.0131 [-0.0816, 0.1578] [-0.0807, 0.2387] |
| SH_CANN_TOP_YN | 0 | 1 | 0.050 | 0.0000 | -0.2500 | -100.00% | - - - |
| SH_CANN_TOP_YY | 0 | 3 | 0.150 | 0.3333 | 0.0833 | 2.21% | - - - |
| SH_CANN_ALL_YN | 0 | 3 | 0.027 | 0.0000 | -0.1727 | -100.00% | - - - |
| SH_CANN_ALL_YY | 0 | 10 | 0.091 | 0.2000 | -0.1273 | -27.21% | - - - |
| SH_LONG_GUARD_YY | 0 | 2 | 0.095 | 0.0000 | -0.3333 | -100.00% | - - - |

## 7. Dabble Hedge Stack Diagnostic
| stack size | n_stacks | realized net | EV independent | EV copula | delta EV (cop-ind) |
|---:|---:|---:|---:|---:|---:|
| 6 | 120 | -0.8467 | -0.1604 | -0.1605 | -0.00005 |
| 8 | 120 | -0.8167 | 0.0536 | 0.0535 | -0.00010 |
| 10 | 120 | -0.9767 | -0.0562 | -0.0564 | -0.00022 |
| 12 | 120 | -0.9750 | -0.3115 | -0.3117 | -0.00021 |
| 16 | 120 | -0.9542 | 0.7734 | 0.7715 | -0.00194 |

## 8. Frozen Evaluator / Blind Recompute
- Primary F3 panel: F3_CANN_TOP_YN_BOX_GAUSSIAN; frozen_evaluator={"preds_rows": 168, "variant": "FBQ579_PRIMARY_F3_OOS", "panel": "F3_CANN_TOP_YN_BOX_GAUSSIAN", "metrics": {"n": 168, "hit_rate": 0.24404761904761904, "brier": 0.15702881483476536, "log_loss": 0.47988366187457354, "brier_model": 0.15702881483476536, "brier_market": 0.1567728452641369, "brier_skill_vs_market": -0.0016327417557371326, "roi_post_fee": -0.10456154910852, "p_value_roi_post_fee_le0": 0.8215892053973014}}
- blind_recompute result=PROMOTE_OK comparisons=[{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 168, 'claimed': 168.0, 'units': 'count', 'recomputed': 168, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'hit_rate', 'metric': 'hit_rate', 'claimed_raw': 0.24404761904761904, 'claimed': 0.24404761904761904, 'units': 'fraction', 'recomputed': 0.24404761904761904, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier_model', 'metric': 'brier_model', 'claimed_raw': 0.15702881483476536, 'claimed': 0.15702881483476536, 'units': 'fraction', 'recomputed': 0.15702881483476536, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier_market', 'metric': 'brier_market', 'claimed_raw': 0.1567728452641369, 'claimed': 0.1567728452641369, 'units': 'fraction', 'recomputed': 0.1567728452641369, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.47988366187457354, 'claimed': 0.47988366187457354, 'units': 'fraction', 'recomputed': 0.47988366187457354, 'diff': 0.0, 'status': 'MATCH'}]
- Temp prediction files deleted after harness; only compact JSON/MD/script remain.

## 9. Artifacts
- Script: `fbq579_corr_nba_teammate_rebound_cannibalization_long_reb_copula.py`
- Metrics: `fbq579_corr_nba_teammate_rebound_cannibalization_long_reb_copula.json`
- Report: `fbq579_corr_nba_teammate_rebound_cannibalization_long_reb_copula.md`
- MASTER_FINDINGS: `MASTER_FINDINGS.md`
