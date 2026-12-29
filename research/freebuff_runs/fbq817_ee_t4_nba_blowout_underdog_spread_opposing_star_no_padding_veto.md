# FBQ-817: EE all-sport boosters T4 - NBA blowout underdog alt-spread cushion plus opposing star ceiling NO, with a garbage-time stat-padding veto by coach/star

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, no database writes, no paid feeds used, no maker-ROI claim. Generated: 2026-12-27T13:41:35.588987Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- The required historical boosters cell does not exist with executable quotes: real-vig star-on-favorite main-line NO legs have 0 quotes in the 85-98c band (max real ask 0.8191), and no real alternate-line star ceiling NO quote exists in 2024-26 (fs_nba_base alt rungs are model-implied, excluded; Dec-2026 book alt prop band star legs=4). F1/F2 booster-band pair n=0, so the primary historical cell is INCONCLUSIVE.
- Prior T4 blowout templates (Exp 334 / FBQ-816 explore) found no usable SGP lift in blowout templates; the historical relaxed pair cells here show near-zero to slightly negative residual correlation between the underdog cushion cover and the favorite star's under-NO (band_mainNO_sp0.0: joint=0.4565 vs dependence baseline=0.4545, band_mainNO_sp4.5: joint=0.4659 vs dependence baseline=0.4609, band_mainNO_sp6.5: joint=0.4689 vs dependence baseline=0.4663, band_mainNO_sp0.0: joint=0.4697 vs dependence baseline=0.4520).
- Both legs are high-vig boosters: compounding two taker asks and exact ceil fees leaves a negative indicative stack EV in every evaluable cell; no archived 2-leg Kalshi quote exists for this stack, so combo ROI is INCONCLUSIVE and no profitable-ROI claim is made.
- The garbage-time padding veto is a team/star-minutes proxy (no coach identifier column is present in the local box data); any veto blowup-lift is descriptive unless it survives BH q<=0.05 against the unvetoed cell and the price-matched placebo (veto blowup-pass tests=0).
- F3 Dec-2026 Kalshi panel is real-ask and meets the 15+ ET-date gate (17 ET dates), but it is a zero-refit secondary forward check with modest n (band pair rows=288); it cannot substitute for the missing historical executable quote. One F3 sub-cell passes the nominal ROI filter (mod_bandNO_Kalshi_sp6.5:legA ROI=0.2748) but fails BH q<=0.05 (min BH q=1.0000) and does not replicate in F1/F2 (mod underdog leg ROI negative there); it is reported as nominal only, not an EDGE.

## 1. Data, guardrails and coverage

- **Synthetic-ask guardrail (CoS-064 G1):** `fs_parlay_legs.parquet` has 949,971 rows; `translated_main_fair` rows=631,421 (NBA 631,421); NBA `consensus_main` real-vig rows=147,886; used=0 synthetic rows in any ROI/EDGE claim. Historical star NO legs use real-vig `fs_nba_base` main-line consensus prices (`pu`, `1-nv_over`); alt rungs in `fs_nba_base` are model-implied from main fair (not executable) and are excluded from ROI/EDGE (count of synthetic alt-rung rows in 85-98c band: 15,442, used for ROI=0).
- **ET slate-date + F3 coverage guardrail (CoS-064 G2):** Odds API commence times converted to America/New_York ET `slate_date` before joining box scores; Nov 28-29 excluded from fitting and scoring in every season. Dec-2026 Kalshi `quote_time_log`: rows=3,125,146, tickers=69,693, snapshots=544, window=2026-12-03T06:18:05+00:00..2026-12-27T05:42:55+00:00; NBA series=['KXNBA3PT', 'KXNBAREB', 'KXNBAPTS', 'KXNBASPREAD', 'KXNBAAST', 'KXNBATOTAL', 'KXNBAGAME']. `results.jsonl`: lines=31,540, NBA result tickers=14,690, NBA event dates=18. F3 settled NBA prop legs in 85-98c band: 288 star-on-favorite legs over 17 ET dates (>= 15 gate PASS).
- **Maker-ROI guardrail (CoS-064 G3):** no maker-ROI claim; all ROI numbers are taker at the real ask with exact ceil fee `ceil(7*p*(1-p))/100` per $1 contract. DNP scalar settlements excluded (`min_actual>0`); `translated_main_fair` excluded.
- **Historical underdog cushion alt-spread ladder coverage:** `close_alts` `alternate_spreads` consensus rows=195,843, events=2,982, matched to box gid=2,806, seasons={'2024-25': 1218, '2025-26': 1209, '2026-27': 379}; valid underdog cushion legs (cushion>=2, n_books>=2, p_std<=0.06, side spread<=0.06)=58,850; 85-98c band legs=23,931. **No 2023-24 alternate_spreads ladder exists** (series starts 2024-10-22); F1 training uses the main-spread proxy (`cushion=3.5`, pA=Phi(3.5/11.5)=0.6196) for dependence-fit only, never for ROI.
- **Historical star ceiling NO coverage:** real-vig main-line star-on-favorite NO legs=5,006, by season={'2024-25': 1704, '2025-26': 1652, '2023-24': 1650}; **real star main-line NO asks in the 85-98c booster band = 0** (max real ask=0.8191). No executable historical alternate-line star ceiling NO quote exists in the allowed sources (Odds API `close_alts` has only spreads/totals in 2024-26; real alt prop ladders exist only in Dec-16..27-2026 `kind=close`). 2023-24 favorite is the main-spread proxy.
- **Dec-2026 book alt prop ladder coverage:** real-vig book `player_*_alternate` consensus rows (Dec-16..27-2026, 85 events)=13939; book 85-98c NO band rows (all players, real-vig alt prop ladders, 11 ET dates Dec 16-26)=4, too thin for a star-level F3 book baseline of the booster cell.
- **F3 Kalshi panels:** KXNBASPREAD rows=4658, games=142, dates=23; settled games=130; underdog cushion band picks=130 games=130 dates=23 (hit=0.8769, ask=0.9184); KXNBA prop rows=14,118; star-on-favorite 85-98c NO legs (dedup one rung per player-stat closest to 0.915)=288 games=101 dates=17 (hit=0.8750, ask=0.8998, mid=0.8902).
- **Paid-feed lookahead ban:** Cleaning the Glass, Basketball Index, KenPom, Evolving-Hockey and PFF snapshots not used. All features are strictly prior games only.

## 2. Definitions (strictly prior, pregame)

- **Underdog cushion leg A (booster-band):** underdog alternate-spread rung with positive cushion `line_udog - main_underdog_line >= 2.0`, real devig ask in [0.85, 0.98], side ask-minus-fair spread <= 0.06, n_books>=2, cross-book p_std<=0.06, rung chosen per game with ask closest to 0.915 (pre-specified neutral target). Historical quote = min book implied cost across books, fair = median two-way devig; F3 quote = Kalshi NO on the favorite's `KXNBASPREAD` win-by rung (`ask_no = 1 - yes_bid`, `spread = yes_ask - yes_bid`). `moderate` variant = cushion in [2,5] closest to 3.5 (parent T4 convention), any ask.
- **Opposing star ceiling NO leg B:** favorite-team star (highest prior-10-game points player on that team, `stars.parquet`, strictly prior) on pts/reb/ast/tpm, NO side (under). Historical real quote = real-vig main-line Under ask `pu`, fair `1 - nv_over`, spread <= 0.06; F3 real quote = Kalshi NO at the 85-98c band rung (one rung per player-stat, closest ask to 0.915).
- **Garbage-time padding veto:** star-level `star_garbage_drop = prior_close_min - prior_blow_min` (20-game strictly-prior window, min 3 blowout |margin|>=12 and 3 close |margin|<=5 games); primary veto keeps stars with `star_garbage_drop >= 4.0` (coach pulls star in blowouts -> less padding risk; veto removes low-pull padding-risk stars). Coach proxy veto keeps favorite `team_pull_drop = prior_close_starter_min - prior_blow_start_min >= 4.0`. Padding-intensity veto keeps `gt_pad_ppm_diff <= 0` (new feature, below).
- **Blowup rate:** loss share = 1 - hit rate in the cell (single leg or joint pair). Exact ceil taker fee applied per leg.
- **Combo pricing guardrail:** no archived 2-leg Kalshi quote exists for this stack (see Section 8), so official combo ROI is INCONCLUSIVE; an indicative product-of-single-leg-asks stack ROI is shown only as a diagnostic and is not an ROI claim.

## 3. Booster accounting: single-leg cells

| fold | cell | n | games | ET dates | hit | mean ask | hit-ask | mean fee | taker ROI ($/$1) | ROI 95% CI (gid) | blowup |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1_test_2024_25 | udog_band_alone | 1146 | 1146 | 162 | 0.8778 | 0.9098 | -0.0320 | 0.0100 | -0.0456 | [-0.0686, -0.0253] | 0.1222 |
| F2_test_2025_26 | udog_band_alone | 1189 | 1189 | 163 | 0.8966 | 0.9145 | -0.0179 | 0.0100 | -0.0302 | [-0.0479, -0.0121] | 0.1034 |
| F3_Dec2026 | udog_band_alone_Kalshi | 130 | 130 | 23 | 0.8769 | 0.9184 | -0.0415 | 0.0100 | -0.0554 | [-0.1130, 0.0026] | 0.1231 |
| F1_test_2024_25 | star_mainNO_alone | 1704 | 428 | 161 | 0.5223 | 0.5418 | -0.0195 | 0.0200 | -0.0703 | [-0.1183, -0.0215] | 0.4777 |
| F2_test_2025_26 | star_mainNO_alone | 1652 | 418 | 159 | 0.5194 | 0.5373 | -0.0179 | 0.0200 | -0.0681 | [-0.1209, -0.0197] | 0.4806 |
| F3_Dec2026 | star_bandNO_alone_Kalshi | 288 | 101 | 17 | 0.8750 | 0.8998 | -0.0248 | 0.0100 | -0.0382 | [-0.0785, -0.0011] | 0.1250 |

## 4. OOS walk-forward: pair cells, baselines and dependence

| fold | cell | n | games | dates | hitA | hitB | joint hit | baseline joint | obs-base | 95% CI (gid) | p | d Brier model-base | d logloss model-base | legA ROI | legB ROI | indicative stack ROI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | band_mainNO_sp0.0 | 1608 | 404 | 156 | 0.8831 | 0.5249 | 0.4565 | 0.4545 | 0.0020 | [-0.0273, 0.0321] | 0.4531 | 0.0008 | 0.0016 | -0.0401 | -0.0660 | -0.1209 |
| F1 | band_mainNO_sp4.5 | 1157 | 291 | 142 | 0.8825 | 0.5359 | 0.4659 | 0.4609 | 0.0050 | [-0.0334, 0.0432] | 0.4192 | 0.0022 | 0.0045 | -0.0416 | -0.0470 | -0.1021 |
| F1 | band_mainNO_sp6.5 | 836 | 210 | 127 | 0.8852 | 0.5383 | 0.4689 | 0.4663 | 0.0026 | [-0.0413, 0.0413] | 0.4711 | -0.0002 | -0.0003 | -0.0391 | -0.0407 | -0.0971 |
| F2 | band_mainNO_sp0.0 | 1652 | 418 | 159 | 0.9128 | 0.5194 | 0.4697 | 0.4520 | 0.0177 | [-0.0123, 0.0467] | 0.1397 | 0.0001 | 0.0003 | -0.0127 | -0.0681 | -0.0888 |
| F2 | band_mainNO_sp4.5 | 1065 | 270 | 141 | 0.9258 | 0.5268 | 0.4817 | 0.4582 | 0.0235 | [-0.0077, 0.0616] | 0.0858 | 0.0005 | 0.0010 | 0.0009 | -0.0542 | -0.0635 |
| F2 | band_mainNO_sp6.5 | 756 | 192 | 120 | 0.9312 | 0.5317 | 0.4960 | 0.4635 | 0.0326 | [-0.0066, 0.0708] | 0.0659 | 0.0004 | 0.0009 | 0.0067 | -0.0453 | -0.0399 |
| F1 | mod_mainNO_sp0.0 | 1704 | 428 | 161 | 0.6326 | 0.5223 | 0.3281 | 0.3593 | -0.0313 | [-0.0602, -0.0011] | 0.9800 | 0.0021 | 0.0046 | -0.0307 | -0.0703 | -0.1062 |
| F1 | mod_mainNO_sp4.5 | 1225 | 308 | 148 | 0.6416 | 0.5363 | 0.3363 | 0.3690 | -0.0327 | [-0.0726, 0.0061] | 0.9681 | 0.0023 | 0.0051 | -0.0130 | -0.0459 | -0.0799 |
| F1 | mod_mainNO_sp6.5 | 884 | 222 | 132 | 0.6154 | 0.5407 | 0.3303 | 0.3787 | -0.0483 | [-0.0911, -0.0033] | 0.9820 | 0.0008 | 0.0017 | -0.0472 | -0.0364 | -0.0905 |
| F2 | mod_mainNO_sp0.0 | 1652 | 418 | 159 | 0.6120 | 0.5194 | 0.3142 | 0.3407 | -0.0265 | [-0.0584, 0.0056] | 0.9581 | -0.0003 | -0.0006 | -0.0685 | -0.0681 | -0.1394 |
| F2 | mod_mainNO_sp4.5 | 1065 | 270 | 141 | 0.5981 | 0.5268 | 0.3108 | 0.3487 | -0.0379 | [-0.0751, 0.0042] | 0.9701 | 0.0015 | 0.0037 | -0.0911 | -0.0542 | -0.1493 |
| F2 | mod_mainNO_sp6.5 | 756 | 192 | 120 | 0.6005 | 0.5317 | 0.3175 | 0.3521 | -0.0346 | [-0.0773, 0.0180] | 0.9281 | 0.0020 | 0.0047 | -0.0819 | -0.0453 | -0.1338 |
| F3 | band_bandNO_Kalshi_sp0.0 | 288 | 101 | 17 | 0.8611 | 0.8750 | 0.7465 | 0.8322 | -0.0857 | [-0.1582, -0.0205] | 0.9960 | 0.0011 | 0.0038 | -0.0731 | -0.0382 | -0.1164 |
| F3 | band_bandNO_Kalshi_sp4.5 | 154 | 54 | 15 | 0.8896 | 0.8377 | 0.7403 | 0.8334 | -0.0931 | [-0.1890, -0.0065] | 0.9940 | 0.0007 | 0.0030 | -0.0415 | -0.0807 | -0.1241 |
| F3 | band_bandNO_Kalshi_sp6.5 | 110 | 39 | 12 | 0.9364 | 0.8364 | 0.7909 | 0.8348 | -0.0439 | [-0.1365, 0.0426] | 0.8962 | 0.0010 | 0.0040 | 0.0092 | -0.0834 | -0.0667 |
| F3 | mod_bandNO_Kalshi_sp0.0 | 288 | 101 | 17 | 0.6007 | 0.8750 | 0.5104 | 0.5672 | -0.0568 | [-0.1500, 0.0275] | 0.8942 | -0.0002 | -0.0004 | -0.0668 | -0.0382 | -0.1241 |
| F3 | mod_bandNO_Kalshi_sp4.5 | 154 | 54 | 15 | 0.7273 | 0.8377 | 0.5974 | 0.5681 | 0.0293 | [-0.0776, 0.1382] | 0.3154 | -0.0025 | -0.0049 | 0.1312 | -0.0807 | 0.0220 |
| F3 | mod_bandNO_Kalshi_sp6.5 | 110 | 39 | 12 | 0.8182 | 0.8364 | 0.6909 | 0.5691 | 0.1218 | [-0.0172, 0.2367] | 0.0419 | -0.0048 | -0.0097 | 0.2748 | -0.0834 | 0.1833 |

- Dependence model: Gaussian copula fitted on prior-season pair outcomes (ML rho), joint probability = copula(market marginals); never a naive independent pA*pB baseline. Model fit uses offset logistic per leg anchored at logit(market fair/mid) plus strictly-prior features.

## 5. Veto, blowup and price-matched placebo

### F1_test_2024_25_band_sp65

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|

### F1_F2_hist_band

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|
| unvetoed | 3260 | 822 | 0.4632 | 0.5368 | 0.9123 | 0.5396 | -0.0262 | -0.0671 | n/a | n/a |
| veto_star_pull_ge4 | 2021 | 509 | 0.4636 | 0.5364 | 0.9119 | 0.5389 | -0.0231 | -0.0652 | [-0.0177, 0.0178] | 0.4691 |
| veto_coach_pull_ge4 | 3172 | 800 | 0.4631 | 0.5369 | 0.9124 | 0.5398 | -0.0253 | -0.0674 | [-0.0042, 0.0040] | 0.5010 |
| veto_pad_ppm_le0 | 1537 | 386 | 0.4782 | 0.5218 | 0.9110 | 0.5397 | -0.0019 | -0.0585 | [-0.0067, 0.0395] | 0.1257 |
| veto_combined | 1027 | 258 | 0.4810 | 0.5190 | 0.9105 | 0.5406 | -0.0025 | -0.0481 | [-0.0149, 0.0546] | 0.1337 |

### F1_hist_band

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|
| unvetoed | 1608 | 404 | 0.4565 | 0.5435 | 0.9100 | 0.5420 | -0.0401 | -0.0660 | n/a | n/a |
| veto_star_pull_ge4 | 987 | 248 | 0.4488 | 0.5512 | 0.9088 | 0.5417 | -0.0572 | -0.0602 | [-0.0331, 0.0179] | 0.7265 |
| veto_coach_pull_ge4 | 1580 | 397 | 0.4582 | 0.5418 | 0.9102 | 0.5416 | -0.0399 | -0.0624 | [-0.0017, 0.0057] | 0.1796 |
| veto_pad_ppm_le0 | 826 | 208 | 0.4552 | 0.5448 | 0.9085 | 0.5411 | -0.0272 | -0.0701 | [-0.0307, 0.0279] | 0.5130 |
| veto_combined | 551 | 139 | 0.4592 | 0.5408 | 0.9074 | 0.5420 | -0.0366 | -0.0539 | [-0.0369, 0.0468] | 0.4192 |

### F2_hist_band

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|
| unvetoed | 1652 | 418 | 0.4697 | 0.5303 | 0.9146 | 0.5373 | -0.0127 | -0.0681 | n/a | n/a |
| veto_star_pull_ge4 | 1034 | 261 | 0.4778 | 0.5222 | 0.9147 | 0.5364 | 0.0092 | -0.0700 | [-0.0170, 0.0288] | 0.2295 |
| veto_coach_pull_ge4 | 1592 | 403 | 0.4680 | 0.5320 | 0.9146 | 0.5380 | -0.0109 | -0.0724 | [-0.0103, 0.0053] | 0.7186 |
| veto_pad_ppm_le0 | 711 | 178 | 0.5049 | 0.4951 | 0.9140 | 0.5381 | 0.0274 | -0.0449 | [0.0018, 0.0709] | 0.0240 |
| veto_combined | 476 | 119 | 0.5063 | 0.4937 | 0.9141 | 0.5389 | 0.0366 | -0.0415 | [-0.0140, 0.0828] | 0.0758 |

### F3_band_Kalshi

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|
| unvetoed | 288 | 101 | 0.7465 | 0.2535 | 0.9190 | 0.8998 | -0.0731 | -0.0382 | n/a | n/a |
| veto_star_pull_ge4 | 195 | 65 | 0.7590 | 0.2410 | 0.9193 | 0.8991 | -0.0784 | -0.0185 | [-0.0347, 0.0628] | 0.3373 |
| veto_coach_pull_ge4 | 279 | 98 | 0.7563 | 0.2437 | 0.9188 | 0.8994 | -0.0584 | -0.0383 | [-0.0072, 0.0299] | 0.2096 |
| veto_pad_ppm_le0 | 140 | 48 | 0.7429 | 0.2571 | 0.9189 | 0.8989 | -0.0773 | -0.0491 | [-0.0792, 0.0605] | 0.5010 |
| veto_combined | 122 | 42 | 0.7787 | 0.2213 | 0.9193 | 0.8995 | -0.0563 | -0.0267 | [-0.0516, 0.0991] | 0.2355 |

### F3_band_sp65_Kalshi

| cell | n | games | joint hit | blowup | ask_A | ask_B | legA ROI | legB ROI | blowup lift CI (gid) | p |
|---|---|---|---|---|---|---|---|---|---|---|
| unvetoed | 110 | 39 | 0.7909 | 0.2091 | 0.9178 | 0.9025 | 0.0092 | -0.0834 | n/a | n/a |
| veto_star_pull_ge4 | 74 | 24 | 0.8108 | 0.1892 | 0.9182 | 0.9022 | 0.0045 | -0.0519 | [-0.0408, 0.0970] | 0.2295 |
| veto_coach_pull_ge4 | 108 | 38 | 0.8056 | 0.1944 | 0.9178 | 0.9026 | 0.0279 | -0.0767 | [0.0000, 0.0497] | 0.3752 |
| veto_pad_ppm_le0 | 48 | 16 | 0.7500 | 0.2500 | 0.9196 | 0.9006 | -0.0811 | -0.0620 | [-0.1553, 0.0708] | 0.7665 |
| veto_combined | 46 | 15 | 0.7826 | 0.2174 | 0.9196 | 0.9009 | -0.0412 | -0.0453 | [-0.1149, 0.1068] | 0.5010 |

**Price-matched placebo (same sport, stat and ask bin; non-star ceiling NO pool):**

- F3_star_vs_nonstar_bandNO: status=OK matched=288 hit_star=0.8750 hit_placebo=0.9132 diff=-0.0382 CI_gid=[-0.0860, 0.0103] p=0.9800 blowup_star=0.1250 blowup_placebo=0.0868
- F1_star_vs_nonstar_mainNO: status=OK matched=1704 hit_star=0.5223 hit_placebo=0.5387 diff=-0.0164 CI_gid=[-0.0508, 0.0179] p=0.8383 blowup_star=0.4777 blowup_placebo=0.4613
- F2_star_vs_nonstar_mainNO: status=OK matched=1652 hit_star=0.5194 hit_placebo=0.5109 diff=0.0085 CI_gid=[-0.0283, 0.0447] p=0.3473 blowup_star=0.4806 blowup_placebo=0.4891

## 6. Feature discovery (strictly-prior new variables, walk-forward + BH/Holm)

- New candidate variables (from local box-score / team-game tables, strictly prior): `gt_pad_ppm_diff` = star prior points-per-minute in blowout games (|margin|>=12) minus close games (|margin|<=5), 20-game window with min 3 each; `udog_blowout_loss_rate` = underdog team prior rate of losing by >=12 in last 20 games; `fav_team_pull_drop` = favorite coach-proxy prior starter-minutes drop in blowouts vs close games; `udog_prior_margin10` = underdog prior 10-game mean margin. Controls: `star_garbage_drop`, `prior_pts10`, `prior_min10`, `prior_usage10`, `main_spread`, `cushion`.
- Feature tests are listed in the JSON `feature_tests` and inside the multiplicity ledger (kind=feature); positive d_Brier/d_logloss means the anchored model beats the market marginal. No feature survives BH q<=0.05 unless reported in the gates.

## 7. F3 Dec-2026 zero-refit Kalshi check and book panel

- **band_bandNO_Kalshi_sp0.0** (n=None, games=101, dates=17): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.8322, obs-base=-0.0857, d_Brier=0.0011, d_logloss=0.0038, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.
- **band_bandNO_Kalshi_sp4.5** (n=None, games=54, dates=15): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.8334, obs-base=-0.0931, d_Brier=0.0007, d_logloss=0.0030, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.
- **band_bandNO_Kalshi_sp6.5** (n=None, games=39, dates=12): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.8348, obs-base=-0.0439, d_Brier=0.0010, d_logloss=0.0040, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.
- **mod_bandNO_Kalshi_sp0.0** (n=None, games=101, dates=17): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.5672, obs-base=-0.0568, d_Brier=-0.0002, d_logloss=-0.0004, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.
- **mod_bandNO_Kalshi_sp4.5** (n=None, games=54, dates=15): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.5681, obs-base=0.0293, d_Brier=-0.0025, d_logloss=-0.0049, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.
- **mod_bandNO_Kalshi_sp6.5** (n=None, games=39, dates=12): hit_A=n/a, hit_B=n/a, joint hit=n/a, Kalshi-mid baseline joint=0.5691, obs-base=0.1218, d_Brier=-0.0048, d_logloss=-0.0097, legA ask=n/a ROI=n/a, legB ask=n/a ROI=n/a, indicative stack ROI=n/a.

## 8. Archived receipt / combo pricing audit

- `data/real_kalshi_combos.jsonl`: lines=2173, NBA-containing lines=1214, mode counts={'combo': 1, 'bet7': 2, 'in-game': 1, 'mve_rfq': 30, 'mve_taker_limit_buy': 7, '': 186, 'mve_rfq_accept': 7, 'A_1800': 2, 'B_600': 2, 'H50': 3, 'H100': 3, 'H250b': 3, 'Ab': 3, 'Bb': 2, 'Eb': 3, 'Cb': 9, 'Fa': 3, 'Ma': 3, 'Sa': 3, 'Ta': 3, 'Va': 3, 'Xa': 3, 'Ya': 3, 'Za': 3, 'AAa': 3, 'BBa': 3, 'CCa': 3, 'LLa': 3, 'Bd': 2, 'GCa': 2, 'GFa': 4, 'GJa': 4, 'HAa': 7, 'HCa': 4, 'IBa': 2, 'JAa': 2, 'MAa': 2, 'MFa': 2, 'MGa': 2, 'PBa': 4, 'QAa': 4, 'RBa': 4, 'RDa': 4, 'RFa': 4, 'RHa': 4, 'SAa': 2, 'TDa': 4, 'TFa': 4, 'VAa': 4, 'VCa': 4, 'WAa': 4, 'T2a': 2, 'T1a': 2, 'J7A2Q2TVG': 3, 'BAa': 4, 'BCb': 2, 'BGa': 2, 'FW1': 3, 'FW2': 3, 'FW3': 3, 'FX1': 3, 'FX2': 2, 'FX3': 2, 'T3a': 1, 'DEC09A': 1, 'DEC10B': 7, 'GB50': 6, 'GB100': 5, 'GB250': 9, 'GB500': 12, 'GB1000': 7, 'GB250b': 5, 'K10a': 5, 'K10b': 3, 'K12': 5, 'K15': 5, 'K20': 5, 'K25': 5, 'K30': 3, 'K40': 3, 'K50': 3, 'K75b': 5, 'K100b': 5, 'GB250c': 5, 'GB500b': 5, 'GB1000b': 5, 'GB750': 5, 'GB1650': 5, 'D12_50': 3, 'D12_100': 3, 'D12_1000': 3, 'D12_250': 3, 'D12_750': 3, 'D12_500': 3, 'U14_Y2SDSEZNW': 3, 'U15_EF3OT736F': 2, 'U15_352PKOKQD': 2, 'U15_XBAD4OJFS': 6, 'U15_VMKJSAQWU': 7, 'U15_W2OOXWOEE': 2, 'D16_250': 3, 'D16_500': 3, 'R1': 3, 'D16_NOALT500': 3, 'D16_NO3PT500': 3, 'D16_NO3PT1000': 3, 'D16_NOALT500_TOPUP': 1, 'D16_NO3PT500_TOPUP': 1, 'D16_NO3PT1000_TOPUP': 1, 'D16_NOSTLBLK': 3, 'D16_NOALT1000': 3, 'R2': 2, 'D16_500_TOPUP_1534': 1, 'D16_250_TOPUP_1535': 1, 'D16_NBA90_LATE': 4, 'D16_NBANCAAB_1000': 4, 'U16_VIVKZAHDM': 3, 'D16_MIX85_500': 3, 'D16_LIVE_500': 3, 'D16_LIVE_1000': 3, 'D16_LIVE_40P': 3, 'D16_LIVE_HI': 3, 'D16_LIVE_HI2': 2, 'U16_2LOEYZQGL': 2, 'U16_TEIRXGR6S': 2, 'D17_LAD_25': 2, 'D17_LAD_50': 2, 'D17_LAD_100': 2, 'D17_LAD_250': 2, 'D17_LAD_500': 2, 'D17_LAD_1000': 2, 'D17_MAX_25': 2, 'D17_MAX_50': 2, 'D17_MAX_100': 2, 'D17_MAX_250': 2, 'D17_MAX_500': 2, 'D17_MAX_1000': 2, 'U17_M4ZR2KYBT': 2, 'D17_LIVE40_500': 2, 'D18_80P_25': 2, 'D18_80P_50': 2, 'D18_80P_100': 2, 'D18_80P_250': 2, 'D18_80P_500': 2, 'D18_80P_1000': 2, 'D21_PROT80_50': 3, 'D21_PROT80_100': 2, 'D21_PROT80_250': 2, 'D21_PROT80_500': 2, 'D21_PROT80_1000': 2, 'D21_PROT80_25': 2, 'D21_80P_25': 2, 'D21_80P_50': 2, 'D21_80P_100': 2, 'D21_P87_250': 2, 'D21_P87_500A': 2, 'D21_P87_500B': 2, 'D21_P87_1000A': 3, 'D21_P87_1000B': 2, 'D21_NBA_500A': 3, 'D21_NBANHL_500B': 3, 'D21_P90_YN_1000': 2, 'D21_NFLNBA70_100': 6, 'D21_NFLNBA85_100': 3, 'D21_NFLNBA70_250': 3, 'D21_NFLNBA70_500': 3, 'D21_NFLNBA70_1000': 3, 'D21_ALL85_100': 2, 'D21_ALL85_250': 2, 'D21_ALL85_500': 2, 'D21_ALL85_1000': 2, 'D22_P80_100': 5, 'D22_P80_250': 3, 'D22_P80_500': 4, 'D22_P80_1000': 5, 'D22_LOCK_250': 3, 'D22_LOCK_100': 4, 'D22_LOCK_500': 5, 'D22_LOCK_1000': 5, 'D22_TODAY_100': 3, 'D22_TODAY_250': 3, 'D22_TODAY_500': 3, 'D22_TODAY_1000': 3, 'U_5QA2R6A7A': 1, 'U_ODCJKSO35': 1, 'U_VPF6MXO5C': 1, 'U_3KVR24F2C': 1, 'U_5OQIC7ARH': 1, 'U_NVUH463EF': 1, 'U_Q7NKPUHTD': 1, 'U_Q3DIZSLYQ': 1, 'U_Y3YMFGARX': 1, 'U_6JC5JZDEG': 1, 'U_HI3DCQSNY': 1, 'U_P6YOOZXXW': 1, 'U_S7SVMUUQQ': 3, 'U_VEUZUILJT': 2, 'U_FSDGARKGS': 2, 'D23_LOCK_A': 4, 'D23_LOCK_B': 3, 'D23_LAD_100': 3, 'D23_LAD_250': 4, 'D23_LAD_500': 4, 'D23L_100': 4, 'D23L_250': 4, 'D23L_500': 4, 'D23L_1000': 4, 'D23_LIVE_1000': 4, 'D23_LIVE_50': 4, 'D23_LIVE_150': 4, 'D23_LIVE_500': 4, 'U_DTJKYJI5D': 4, 'D23N_100': 4, 'D23N_250': 4, 'D23N_500': 4, 'D23N_1000': 4, 'U_OAHNSZWEG': 3, 'U_XMFJOYOVA': 2, 'U_4KM3LAMCP': 2, 'D25_100': 3, 'D25_250': 3, 'D25_500': 3, 'D25_1000': 3, 'D25_50': 3, 'D25A_50': 3, 'D25A_100': 3, 'D25A_250': 4, 'D25A_500': 3, 'D25B_100': 3, 'D25C_MAX': 3, 'D25B_50': 3, 'D25W3_100': 3, 'D25W3_250': 3, 'D25W3_500': 4, 'D25W3L_250': 3, 'D25W3L_500': 5, 'D25W3_1000': 4, 'D25W4_35': 3, 'D25W4_45': 2, 'D25W4_50': 3, 'D25W4_50_PROT': 3, 'D25W4_45_PROT': 2, 'D25W4_35_PROT': 3, 'D25W5_90PLUS': 2, 'blaine_manual_20261225_34LI2IMEF': 4, 'blaine_manual_20261225_NDZJIZTZN': 2, 'D26_COS089_25': 7, 'D26_COS089_10': 1, 'D26_COS089_15': 7, 'D26_COS089_20': 8, 'D26_80_100X': 8, 'D26_80_250X': 3, 'D26_80_500X': 8, 'D26_80_1000X': 8, 'D26W2_80_100X': 8, 'D26W2_80_250X': 8, 'D26W2_80_500X': 8, 'D26W2B_F80_17X': 8, 'D26W2B_F85_15X': 8, 'D26W3_90_MAX': 5, 'D26W3_80_MAX': 8, 'D26W3_85_MAX': 8, 'D26W4_100X': 7, 'D26W4_MAX99X': 7, 'D26_80_50X': 6, 'D26_85_50X': 6, 'D26_PROT_250X': 8, 'D26_PROT_500X': 8, 'D26_PROT_1000X': 8, 'D26_ELYH3Y': 9, 'blaine_manual_20261226_VKA5VBCUX': 5, 'D26EVE_PROT_MAX': 6, 'D26EVE_PROT_100X': 7, 'D26EVE_PROT_250X': 7, 'D26EVE_PROT_500X': 7, 'D26EVE_PROT_1000X': 7, 'untracked_20261226_J433D7LNP': 6, 'untracked_20261226_32KXFZM2M': 3, 'untracked_20261226_ODN7H3D7K': 3, 'D26LATE_PROT_250X': 3, 'D26LATE_PROT_500X': 3, 'D26LATE_PROT_1000X': 4, 'D26LATE_PROT_100X': 3, 'D26LIVE_PROT_1000X': 4, 'D26LIVE_PROT_500X': 4, 'D26LIVE_PROT_100X_B': 4, 'D26LATE_BIG_PROT_5': 1}, leg-count distribution={'5': 6, '4': 3, '20': 24, '42': 14, '45': 17, '80': 4, '73': 5, '49': 9, '14': 21, '44': 6, '6': 6, '8': 6, '12': 14, '11': 8, '9': 8, '18': 11, '15': 21, '40': 12, '29': 11, '24': 28, '13': 12, '10': 11, '50': 13, '60': 4, '16': 18, '51': 6, '53': 19, '32': 18, '17': 15, '39': 16, '27': 26, '33': 22, '36': 22, '38': 14, '37': 17, '21': 14, '22': 14, '19': 17, '34': 26, '55': 8, '31': 4, '77': 8, '47': 21, '43': 9, '25': 21, '28': 9, '52': 16, '68': 7, '76': 1, '69': 4, '30': 5, '96': 3, '35': 33, '63': 4, '7': 2, '26': 7, '67': 6, '41': 16, '56': 6, '71': 10, '61': 8, '46': 20, '54': 7, '90': 5, '97': 3, '111': 3, '57': 3, '48': 6, '66': 5, '70': 3, '58': 7, '75': 3, '150': 2, '72': 2, '59': 2, '128': 2, '62': 2, '23': 5, '99': 6, '113': 6, '126': 6, '64': 6, '86': 6, '82': 6, '94': 6, '65': 5}; 2-leg NBA receipts=0, 2-leg spread+prop stack receipts=0. No archived 2-leg quote exists for an underdog cushion spread + opposing star ceiling NO stack, so combo ROI is INCONCLUSIVE (no nth-root smearing, no naive pA*pB baseline).

## 9. Multiplicity, gates and verdict

- Formal tests in ledger: total=527, valid p-values=527, BH q<=0.05=0, Holm p<=0.05=0, min BH q=1.0000.
- **Gates:** edge_gate=False, deployable_fix_gate=False, dual_baseline_pass=False, f3_coverage_gate=True, historical_band_star_quote_gate=False, required_field_absent=True, n_roi_pass_cells=1, n_score_pass_tests=0, n_veto_blowup_pass=0, archived_combo_quote=False.
- **Verdict: INCONCLUSIVE.** Pass/fail rule applied: EDGE requires beating BOTH B1_market_close (F1/F2) and Kalshi mid (F3) OOS on Brier/log-loss AND fee-adjusted taker ROI at real ask > 0 with game- and date-clustered 95% CI lower bounds > 0 and BH q<=0.05 across every cell tested with >=50 bets. DEPLOYABLE FIX needs the same dual-baseline and multiplicity rules with a significant predictive/calibration/risk improvement. Coverage is insufficient for the required booster cell because no executable historical star-ceiling alt quote exists and the historical 85-98c star-NO count is 0, so no EDGE/DEPLOYABLE FIX claim is possible.

## 10. Artifacts, frozen evaluation and hygiene

- **Artifacts:** `research/freebuff_runs/fbq817_ee_t4_nba_blowout_underdog_spread_opposing_star_no_padding_veto.py`, `fbq817_ee_t4_nba_blowout_underdog_spread_opposing_star_no_padding_veto.json`, `fbq817_ee_t4_nba_blowout_underdog_spread_opposing_star_no_padding_veto.md`; MASTER_FINDINGS verified 5-line summary appended; no existing git-tracked report overwritten.
- **OOS prediction rows evaluated:** 2,376; frozen_evaluator ran=True rc=0 variant=FBQ817_NBA_UNDERDOG_CUSHION_STAR_CEILING_NO_OOS n=2376 brier=0.242768 brier_skill_vs_market=0.005452 log_loss=0.678872 roi_post_fee=-0.019322 hit_rate=0.4907.
- **blind_recompute:** result=PROMOTE_OK rc=0; reproduction_ok=True. A PROMOTE_OK here only means the numeric claims reproduced and the joint-model Brier was marginally below the joint dependence baseline (+0.0055 skill); it does NOT override the failed ROI, multiplicity (BH q<=0.05 across cells) and historical-quote coverage gates, so the study verdict stays INCONCLUSIVE.
- **Disk hygiene:** verdict is not EDGE/DEPLOYABLE FIX, so raw OOS prediction CSV and work intermediates are deleted after frozen evaluation/blind recompute; only compact eval JSON, report and script remain. No bets/APIs/secrets/live wiring/git push; no database writes.
