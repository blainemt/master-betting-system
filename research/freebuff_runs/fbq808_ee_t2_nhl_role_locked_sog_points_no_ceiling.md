# FBQ-808: EE all-sport boosters T2 — NHL role-locked structural NO ceilings for stay-at-home defensemen and fourth-line forwards (SOG NO, points NO)

Research only. Zero live wiring, zero bets/orders/API calls/RFQs, no secrets read or printed, no recorder touched, all new files inside `research/freebuff_runs/`, SQLite opened read-only `?mode=ro` (`data/odds_hist.db` only). Generated: 2026-12-27T10:54:01.762419Z

**Verdict: INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

## 0. Strongest counterargument first

- **The market already prices the role, and the historical booster band barely exists.** In the real-vig multi-book NHL prop panel (odds_hist.db `prop_lines`), the 85-98c NO band with >=2-book consensus and spread <= 0.06 has **0 legs in F1 test (2024-25) and 0 legs in F2 test (2025-26)**; the SOG 85-98c NO band has **0 legs in every season**; 2023-24 (training fold) has 296 points NO band legs but only 1 of them are role-locked skaters. Where the band does exist (Dec-2026 KXNHLPTS), the role-locked cell is tiny (n=12 in the band) and the coverage gate fails (14 ET dates < 15; 2050 legs < 23k).
- **Role lock lowers the ceiling but the price already follows it.** Even in the available real-vig NO panel (all price levels), the anchored role model does not beat the real-vig B1 consensus fair out of sample on Brier/log-loss with clustered CIs and BH q<=0.05; the few F3 role-locked band legs that exist all hit but n is far below 50. The 2026-27 single-book 85-98c sensitivity (n=51, 22 games) shows role-locked hit 0.8889 vs ask 0.8702 while non-role placebo hit 0.9583 vs ask 0.8742: the role cell did worse than the placebo, not better.
- **Data coverage, not the hypothesis, is the binding constraint.** Dec-2026 Odds API `player_shots_on_goal_alternate` is Over-only (no Under/NO price), main two-way SOG/points never reaches an 85-98c NO ask with >=2 books, KXNHLSOG is absent from quote_time_log/results, and F1/F2 test folds have no 85-98c NO legs for either market. Per the pass/fail gate this forces INCONCLUSIVE rather than a NO EDGE verdict on F1/F2.

## 1. Data, fixed split and guardrails

- **Historical real-vig NO panel (`data/odds_hist.db?mode=ro` `prop_lines`, sport=`icehockey_nhl`):** 64,828 quotes / 389 events / 12 books; per-book de-vig Over/Under, vig<=0.07 (median raw overround 0.0652); consensus `p_market` = median de-vig NO probability across books, executable real ask = min raw NO implied across books; require nbooks>=2 and ask-p_market <= 0.06. Final primary NO legs = 11,315 across seasons 2023-24: 3568, 2024-25: 2673, 2025-26: 2785, 2026-27: 2289 (pre-exclusion 11,406; Nov 28-29 excluded rows=91).
- **fs_parlay_legs audit:** total rows=949,971.0; translated_main_fair rows=631,421.0 (banned, used=0); NHL rows=20,302.0 (293.0 games, 291.0 dates), all `book_contract`; NHL NO 85-98c band with |ask-fair|<=0.06 season/market/line groups=3 (2023-24 player_points 1.5: n=311, 2023-24 player_shots_on_goal 3.5: n=1, 2024-25 player_points 0.5: n=6).
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> test 2026-27 YTD book panel (Oct 7-20 2026) and Dec-2026 real Kalshi KXNHLPTS secondary forward check. Zero gid overlap: {'F1': 0, 'F2': 0, 'F3_book': 0}. Nov 28-29 excluded from fitting and scoring.
- **F3 Dec-2026 Kalshi KXNHLPTS coverage:** global quote_time_log pregame rows=3,125,146, tickers=69,693, ET dates=26; results.jsonl rows=31,540.0, settled yes/no=31,153.0, scalar/void rows=387.0; KXNHLPTS NO spread<=0.05 legs=5,827; settled yes/no NO legs=2,094, games=99, ET dates=14, scalar/void settlements excluded=26; box-player matched=2,050 (97.90%) and hit-vs-box match=99.95% (1 mismatch); feature matched (exact gid/pid or strictly-prior asof last dataset row)=2,050 legs / 14 ET dates / 97 games; band 85-98c n=1,062 / 14 dates / 97 games. **15+ date gate=False; 23k+ legs gate=False; KXNHLSOG present=False.**
- **Dec-2026 Odds API book SOG alternate:** markets at close=player_shots_on_goal_alternate, player_shots_on_goal, player_points, ...; alt SOG quotes=36,416 with outcomes={'OVER': 36416} (Over-only; **no Under/NO price exists**), events=76, books=7, ET dates=9; player-point groups nbooks>=2=7,481, box-matched=7,410, feature-matched=7,410 / 9 ET dates. Main two-way SOG/points panel: nbooks>=2 spread<=0.06 groups=2,019, max under ask=0.7778, 85-98c NO band legs=0 (nbooks>=1: 4).
- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 on Kalshi quotes and <=0.06 ask-consensus on book panels; real-vig B1_market_close (F1/F2/F3_book) and Kalshi mid (F3) baselines; DNP scalar/void excluded; ET slate dates from UTC timestamps; paid feeds not used; no maker-ROI claim; no bets/APIs/secrets/live wiring.

## 2. Role definitions and vetoes (strictly prior features only)

- **Stay-at-home D (`role_D`):** pos_D=1 AND pp_unit_prior<=0.04 AND sog_rate60_prior<=3.6 AND toi_prior>=16.0. **Fourth-line F (`role_F`):** pos_D=0 AND toi_prior<=13.5 AND sog_rate60_prior<=6.2 AND point_rate60_prior<=1.5. **role_locked = role_D OR role_F.**
- **Vetoes:** `veto_pp1` = pp_unit_prior>=0.06 OR pp_share_prior>=0.25 (PP1 promotion); `veto_callup` = n_prior<10 OR (pp_share_prior-pp_share_prior3)>=0.08 OR (toi_prior-toi_prior3)>=1.5 (injury call-up / recent minutes-or-PP jump proxy). `role_clean` = role_locked AND NOT veto_pp1 AND NOT veto_callup.
- **Dataset coverage:** rows=161,297; role_D=15,409; role_F=5,056; role_locked=20,465 (12.69%); veto_pp1=79,760; veto_callup=30,062; role_locked vetoed share=10.27%; role_clean=18,364.

## 3. Coverage of the formal 85-98c NO booster band

| Fold | Real-vig NO legs | Band 85-98c legs | Band games | Band dates | Band role-locked | Max NO ask | Band status |
|---|---:|---:|---:|---:|---:|---:|---|
| F1_train_2023-24 | 3,568 | 296 | 80 | 78 | 1 | 0.9804 | INCONCLUSIVE |
| F1_test_2024-25 | 2,673 | 0 | 0 | 0 | 0 | 0.7468 | INCONCLUSIVE |
| F2_test_2025-26 | 2,785 | 0 | 0 | 0 | 0 | 0.7647 | INCONCLUSIVE |
| F3_book_2026-27 | 2,289 | 0 | 0 | 0 | 0 | 0.8462 | INCONCLUSIVE |
| F3_kalshi_Dec2026 | 2,050 | 1,062 | 97 | 14 | 12 | 0.9900 | INCONCLUSIVE_COVERAGE_GATE |

- **Historical band by season/market/line (primary nbooks>=2, spread<=0.06):**
| Season | Market | Line | n | Games | Hit | Mean ask | Role share | Role clean n |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | player_points | 1.5 | 296 | 80 | 0.8986 | 0.9168 | 0.003 | 0 |

- **Single-book sensitivity (nbooks>=1, vig<=0.07):** band legs by season={'2023-24': 297, '2024-25': 5, '2025-26': 0, '2026-27': 51}, role-locked by season={'2023-24': 1, '2024-25': 2, '2025-26': 0, '2026-27': 27}. 2026-27 single-book band cell: n=51, games=22, dates=8, hit=0.9216, ask=0.8721, role n=27 hit=0.8889 ask=0.8702, non-role hit=0.9583 ask=0.8742.
- **Conclusion:** the formal F1/F2 85-98c NO booster cells are INCONCLUSIVE (no/negligible real-vig quotes in test folds; SOG band 0 legs in every season). F3 Kalshi has band legs but fails the 15-date and 23k-leg coverage gate and has only 12 role-locked legs; F3_book band has 0 legs. Per the pass/fail gate: **INCONCLUSIVE**.

## 4. F1/F2/F3_book available-band secondary diagnostic (all real-vig NO legs, nbooks>=2, spread<=0.06)

| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier B1 | dBrier | dLL |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|
| F1 | all_no_realvig | 2,673 | 95 | 95 | 0.5166 | 0.5314 | -0.0148 | 0.0200 | -6.31% | [-0.1041,-0.0193] | [-0.1053,-0.0184] | 0.4834 | 0.2507 | 0.2450 | -0.00566 | -0.01194 |
| F1 | role_locked_all | 16 | 12 | 12 | 0.5000 | 0.6825 | -0.1825 | 0.0200 | -28.83% | [-0.6523,+0.0220] | [-0.6456,+0.0223] | 0.5000 | 0.2909 | 0.2624 | -0.02849 | -0.06483 |
| F1 | role_locked_minus_pp1 | 14 | 11 | 11 | 0.5000 | 0.6785 | -0.1785 | 0.0200 | -28.42% | [-0.6292,+0.0320] | [-0.6270,+0.0250] | 0.5000 | 0.2896 | 0.2565 | -0.03312 | -0.07571 |
| F1 | role_locked_minus_callup | 13 | 9 | 9 | 0.4615 | 0.6731 | -0.2116 | 0.0200 | -33.41% | [-0.8428,+0.0037] | [-0.7596,+0.0045] | 0.5385 | 0.2953 | 0.2700 | -0.02531 | -0.05667 |
| F1 | role_locked_clean | 11 | 8 | 8 | 0.4545 | 0.6663 | -0.2118 | 0.0200 | -33.77% | [-0.6610,+0.0429] | [-0.8239,+0.0491] | 0.5455 | 0.2945 | 0.2639 | -0.03062 | -0.06903 |
| F1 | role_D_all | 16 | 12 | 12 | 0.5000 | 0.6825 | -0.1825 | 0.0200 | -28.83% | [-0.6563,+0.0197] | [-0.6554,+0.0206] | 0.5000 | 0.2909 | 0.2624 | -0.02849 | -0.06483 |
| F1 | role_F_all | 0 | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA | NA |
| F1 | placebo_price_matched | 695 | 95 | 95 | 0.5871 | 0.6068 | -0.0198 | 0.0200 | -6.35% | [-0.1251,-0.0021] | [-0.1291,+0.0003] | 0.4129 | 0.2427 | 0.2400 | -0.00267 | -0.00542 |
| F2 | all_no_realvig | 2,785 | 91 | 91 | 0.5443 | 0.5355 | 0.0088 | 0.0200 | -2.01% | [-0.0644,+0.0247] | [-0.0602,+0.0208] | 0.4557 | 0.2455 | 0.2428 | -0.00270 | -0.00555 |
| F2 | role_locked_all | 28 | 19 | 19 | 0.5714 | 0.6743 | -0.1029 | 0.0200 | -17.70% | [-0.4336,+0.0383] | [-0.4373,+0.0396] | 0.4286 | 0.2496 | 0.2552 | 0.00555 | 0.01358 |
| F2 | role_locked_minus_pp1 | 24 | 15 | 15 | 0.6250 | 0.6748 | -0.0498 | 0.0200 | -10.04% | [-0.3643,+0.1109] | [-0.3865,+0.1213] | 0.3750 | 0.2311 | 0.2398 | 0.00873 | 0.01981 |
| F2 | role_locked_minus_callup | 27 | 19 | 19 | 0.5926 | 0.6734 | -0.0808 | 0.0200 | -14.54% | [-0.4082,+0.0838] | [-0.4290,+0.0842] | 0.4074 | 0.2417 | 0.2486 | 0.00683 | 0.01652 |
| F2 | role_locked_clean | 23 | 15 | 15 | 0.6522 | 0.6737 | -0.0215 | 0.0200 | -5.99% | [-0.3252,+0.1611] | [-0.3444,+0.1791] | 0.3478 | 0.2210 | 0.2314 | 0.01037 | 0.02353 |
| F2 | role_D_all | 27 | 18 | 18 | 0.5556 | 0.6754 | -0.1198 | 0.0200 | -20.11% | [-0.4716,+0.0224] | [-0.4843,+0.0270] | 0.4444 | 0.2472 | 0.2590 | 0.01172 | 0.02616 |
| F2 | role_F_all | 1 | 1 | 1 | 1.0000 | 0.6454 | 0.3546 | 0.0200 | NA | NA | NA | 0.0000 | 0.3142 | 0.1530 | -0.16119 | -0.32600 |
| F2 | placebo_price_matched | 1,118 | 91 | 91 | 0.5975 | 0.6034 | -0.0059 | 0.0200 | -4.15% | [-0.0900,+0.0105] | [-0.0877,+0.0098] | 0.4025 | 0.2386 | 0.2344 | -0.00418 | -0.00837 |
| F3_book | all_no_realvig | 2,289 | 96 | 14 | 0.5531 | 0.5609 | -0.0078 | 0.0200 | -4.79% | [-0.0842,-0.0116] | [-0.0729,-0.0138] | 0.4469 | 0.2398 | 0.2368 | -0.00307 | -0.00626 |
| F3_book | role_locked_all | 75 | 45 | 13 | 0.7867 | 0.7017 | 0.0850 | 0.0200 | 9.00% | [-0.0388,+0.2064] | [-0.0462,+0.2529] | 0.2133 | 0.1804 | 0.1810 | 0.00058 | 0.00200 |
| F3_book | role_locked_minus_pp1 | 71 | 42 | 13 | 0.7887 | 0.7078 | 0.0809 | 0.0200 | 8.37% | [-0.0445,+0.1988] | [-0.0452,+0.2484] | 0.2113 | 0.1809 | 0.1820 | 0.00113 | 0.00302 |
| F3_book | role_locked_minus_callup | 72 | 44 | 13 | 0.7778 | 0.7010 | 0.0768 | 0.0200 | 7.88% | [-0.0401,+0.2046] | [-0.0602,+0.2444] | 0.2222 | 0.1842 | 0.1843 | 0.00006 | 0.00070 |
| F3_book | role_locked_clean | 68 | 41 | 13 | 0.7794 | 0.7073 | 0.0721 | 0.0200 | 7.16% | [-0.0548,+0.1963] | [-0.0673,+0.2289] | 0.2206 | 0.1850 | 0.1856 | 0.00061 | 0.00170 |
| F3_book | role_D_all | 67 | 41 | 13 | 0.7612 | 0.7086 | 0.0526 | 0.0200 | 4.48% | [-0.0941,+0.1619] | [-0.0922,+0.1966] | 0.2388 | 0.1829 | 0.1842 | 0.00130 | 0.00361 |
| F3_book | role_F_all | 8 | 7 | 5 | 1.0000 | 0.6441 | 0.3559 | 0.0200 | NA | NA | NA | 0.0000 | 0.1592 | 0.1537 | -0.00547 | -0.01154 |
| F3_book | placebo_price_matched | 1,389 | 96 | 14 | 0.5954 | 0.6106 | -0.0152 | 0.0200 | -5.58% | [-0.0984,-0.0143] | [-0.0956,-0.0144] | 0.4046 | 0.2373 | 0.2341 | -0.00315 | -0.00647 |

- **Score tests vs real-vig B1 consensus fair** (anchored offset logistic, per-market, train seasons strictly prior):
| Fold | Variant | n | Brier model | Brier B1 | dBrier vs B1 | dLL vs B1 | CI gid dBrier | CI date dBrier |
|---|---|---:|---:|---:|---:|---:|---|---|
| F1 | parent | 2,673 | 0.2502 | 0.2450 | -0.00523 | -0.01106 | [-0.0089,-0.0018] | [-0.0088,-0.0020] |
| F1 | role_model | 2,673 | 0.2507 | 0.2450 | -0.00566 | -0.01194 | [-0.0094,-0.0021] | [-0.0094,-0.0023] |
| F1 | role_plus_cand_zero_sog_rate_prior | 2,673 | 0.2506 | 0.2450 | -0.00563 | -0.01185 | [-0.0093,-0.0020] | [-0.0096,-0.0019] |
| F1 | role_plus_cand_zero_pts_rate_prior | 2,673 | 0.2512 | 0.2450 | -0.00620 | -0.01312 | [-0.0099,-0.0025] | [-0.0098,-0.0026] |
| F1 | role_plus_cand_exp_sog_prior | 2,673 | 0.2506 | 0.2450 | -0.00565 | -0.01191 | [-0.0094,-0.0018] | [-0.0093,-0.0023] |
| F1 | role_plus_cand_exp_pts_prior | 2,673 | 0.2507 | 0.2450 | -0.00566 | -0.01194 | [-0.0091,-0.0020] | [-0.0091,-0.0020] |
| F1 | role_plus_cand_role_b2b | 2,673 | 0.2507 | 0.2450 | -0.00566 | -0.01194 | [-0.0091,-0.0019] | [-0.0094,-0.0020] |
| F2 | parent | 2,785 | 0.2454 | 0.2428 | -0.00257 | -0.00527 | [-0.0048,-0.0002] | [-0.0047,-0.0003] |
| F2 | role_model | 2,785 | 0.2455 | 0.2428 | -0.00270 | -0.00555 | [-0.0050,-0.0004] | [-0.0051,-0.0005] |
| F2 | role_plus_cand_zero_sog_rate_prior | 2,785 | 0.2455 | 0.2428 | -0.00271 | -0.00564 | [-0.0051,-0.0003] | [-0.0053,-0.0001] |
| F2 | role_plus_cand_zero_pts_rate_prior | 2,785 | 0.2456 | 0.2428 | -0.00277 | -0.00568 | [-0.0052,-0.0006] | [-0.0051,-0.0002] |
| F2 | role_plus_cand_exp_sog_prior | 2,785 | 0.2455 | 0.2428 | -0.00270 | -0.00555 | [-0.0049,-0.0002] | [-0.0049,-0.0004] |
| F2 | role_plus_cand_exp_pts_prior | 2,785 | 0.2454 | 0.2428 | -0.00260 | -0.00534 | [-0.0050,-0.0003] | [-0.0050,-0.0001] |
| F2 | role_plus_cand_role_b2b | 2,785 | 0.2455 | 0.2428 | -0.00270 | -0.00555 | [-0.0051,-0.0004] | [-0.0051,-0.0003] |
| F3_book | parent | 2,289 | 0.2396 | 0.2368 | -0.00286 | -0.00582 | [-0.0049,-0.0009] | [-0.0042,-0.0006] |
| F3_book | role_model | 2,289 | 0.2398 | 0.2368 | -0.00307 | -0.00626 | [-0.0052,-0.0012] | [-0.0046,-0.0005] |
| F3_book | role_plus_cand_zero_sog_rate_prior | 2,289 | 0.2397 | 0.2368 | -0.00299 | -0.00605 | [-0.0052,-0.0007] | [-0.0045,-0.0003] |
| F3_book | role_plus_cand_zero_pts_rate_prior | 2,289 | 0.2397 | 0.2368 | -0.00298 | -0.00606 | [-0.0052,-0.0009] | [-0.0044,-0.0003] |
| F3_book | role_plus_cand_exp_sog_prior | 2,289 | 0.2399 | 0.2368 | -0.00313 | -0.00638 | [-0.0052,-0.0010] | [-0.0045,-0.0002] |
| F3_book | role_plus_cand_exp_pts_prior | 2,289 | 0.2400 | 0.2368 | -0.00327 | -0.00665 | [-0.0054,-0.0012] | [-0.0050,-0.0006] |
| F3_book | role_plus_cand_role_b2b | 2,289 | 0.2398 | 0.2368 | -0.00307 | -0.00626 | [-0.0051,-0.0009] | [-0.0046,-0.0003] |
| F3_kalshi | parent | 2,050 | 0.1357 | 0.1344 | -0.00125 | -0.00449 | [-0.0041,+0.0013] | [-0.0038,+0.0007] |
| F3_kalshi | role_model | 2,050 | 0.1358 | 0.1344 | -0.00135 | -0.00490 | [-0.0040,+0.0013] | [-0.0039,+0.0005] |
| F3_kalshi | role_plus_cand_zero_sog_rate_prior | 2,050 | 0.1362 | 0.1344 | -0.00172 | -0.00639 | [-0.0046,+0.0010] | [-0.0045,+0.0004] |
| F3_kalshi | role_plus_cand_zero_pts_rate_prior | 2,050 | 0.1359 | 0.1344 | -0.00141 | -0.00527 | [-0.0042,+0.0014] | [-0.0039,+0.0005] |
| F3_kalshi | role_plus_cand_exp_sog_prior | 2,050 | 0.1358 | 0.1344 | -0.00137 | -0.00497 | [-0.0041,+0.0014] | [-0.0038,+0.0006] |
| F3_kalshi | role_plus_cand_exp_pts_prior | 2,050 | 0.1360 | 0.1344 | -0.00153 | -0.00523 | [-0.0043,+0.0013] | [-0.0038,+0.0004] |
| F3_kalshi | role_plus_cand_role_b2b | 2,050 | 0.1358 | 0.1344 | -0.00135 | -0.00490 | [-0.0042,+0.0014] | [-0.0037,+0.0006] |

- Sign convention: dBrier = Brier_B1 - Brier_model and dLL = LL_B1 - LL_model; positive means the model beats B1 (lower Brier/log-loss), negative means the model is worse than B1.

## 5. Veto diagnostics (kept/unvetoed vs flagged/vetoed; blowup = loss share)

| Fold | Base cell | Veto | Kept n | Kept hit | Kept ROI | Kept blowup | Flagged n | Flagged hit | Flagged ROI | Flagged blowup | Removed share | p blowup | p ROI two-sided | Net ROI delta |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | role_locked_all | veto_callup | 13 | 0.4615 | -33.41% | 0.5385 | 3 | 0.6667 | -10.31% | 0.3333 | 18.75% | 0.5594 | 0.5654 | 0.2310 |
| F1 | role_locked_all | ALL_VETOES | 11 | 0.4545 | -33.77% | 0.5455 | 5 | 0.6000 | -18.71% | 0.4000 | 31.25% | 0.5954 | 0.6633 | 0.1506 |
| F1 | all_no_realvig | veto_pp1 | 200 | 0.5850 | -4.63% | 0.4150 | 2473 | 0.5111 | -6.46% | 0.4889 | 92.52% | 0.0619 | 0.7532 | -0.0184 |
| F1 | all_no_realvig | veto_callup | 2012 | 0.5244 | -5.74% | 0.4756 | 661 | 0.4932 | -8.10% | 0.5068 | 24.73% | 0.2697 | 0.6793 | -0.0235 |
| F1 | all_no_realvig | ALL_VETOES | 195 | 0.5795 | -5.16% | 0.4205 | 2478 | 0.5117 | -6.41% | 0.4883 | 92.70% | 0.0759 | 0.8831 | -0.0125 |
| F2 | role_locked_all | veto_pp1 | 24 | 0.6250 | -10.04% | 0.3750 | 4 | 0.2500 | -63.85% | 0.7500 | 14.29% | 0.2058 | 0.1658 | -0.5380 |
| F2 | role_locked_all | ALL_VETOES | 23 | 0.6522 | -5.99% | 0.3478 | 5 | 0.2000 | -71.31% | 0.8000 | 17.86% | 0.0959 | 0.0619 | -0.6533 |
| F2 | all_no_realvig | veto_pp1 | 265 | 0.5321 | -13.24% | 0.4679 | 2520 | 0.5456 | -0.70% | 0.4544 | 90.48% | 0.6673 | 0.0080 | 0.1254 |
| F2 | all_no_realvig | veto_callup | 2158 | 0.5352 | -4.16% | 0.4648 | 627 | 0.5758 | 5.54% | 0.4242 | 22.51% | 0.1718 | 0.0559 | 0.0969 |
| F2 | all_no_realvig | ALL_VETOES | 248 | 0.5323 | -12.95% | 0.4677 | 2537 | 0.5455 | -0.82% | 0.4545 | 91.10% | 0.6673 | 0.0220 | 0.1213 |
| F3_book | role_locked_all | veto_pp1 | 71 | 0.7887 | 8.37% | 0.2113 | 4 | 0.7500 | 22.27% | 0.2500 | 5.33% | 0.9650 | 0.7053 | 0.1389 |
| F3_book | role_locked_all | veto_callup | 72 | 0.7778 | 7.88% | 0.2222 | 3 | 1.0000 | 35.30% | 0.0000 | 4.00% | 0.0020 | 0.0719 | 0.2743 |
| F3_book | role_locked_all | ALL_VETOES | 68 | 0.7794 | 7.16% | 0.2206 | 7 | 0.8571 | 28.45% | 0.1429 | 9.33% | 0.5574 | 0.3097 | 0.2129 |
| F3_book | all_no_realvig | veto_pp1 | 438 | 0.6781 | 0.24% | 0.3219 | 1851 | 0.5235 | -6.24% | 0.4765 | 80.87% | 0.0020 | 0.1159 | -0.0648 |
| F3_book | all_no_realvig | veto_callup | 1523 | 0.5758 | -2.81% | 0.4242 | 766 | 0.5078 | -8.98% | 0.4922 | 33.46% | 0.0220 | 0.1718 | -0.0616 |
| F3_book | all_no_realvig | ALL_VETOES | 411 | 0.6764 | -0.02% | 0.3236 | 1878 | 0.5261 | -6.05% | 0.4739 | 82.04% | 0.0020 | 0.1798 | -0.0603 |
| F3_kalshi | all_no_band | veto_pp1 | 325 | 0.8954 | -2.83% | 0.1046 | 737 | 0.8928 | -1.65% | 0.1072 | 69.40% | 0.9451 | 0.5874 | 0.0118 |
| F3_kalshi | all_no_band | veto_callup | 802 | 0.8928 | -2.23% | 0.1072 | 260 | 0.8962 | -1.33% | 0.1038 | 24.48% | 0.8791 | 0.7193 | 0.0091 |
| F3_kalshi | all_no_band | ALL_VETOES | 312 | 0.8942 | -2.99% | 0.1058 | 750 | 0.8933 | -1.60% | 0.1067 | 70.62% | 1.0000 | 0.5355 | 0.0140 |
| F3_kalshi | role_locked_allprices | veto_pp1 | 43 | 0.7907 | -0.93% | 0.2093 | 3 | 1.0000 | 35.14% | 0.0000 | 6.52% | 0.0020 | 0.1778 | 0.3607 |
| F3_kalshi | role_locked_allprices | veto_callup | 43 | 0.8372 | 4.99% | 0.1628 | 3 | 0.3333 | -55.56% | 0.6667 | 6.52% | 0.2937 | 0.2138 | -0.6054 |
| F3_kalshi | role_locked_allprices | ALL_VETOES | 41 | 0.8293 | 3.60% | 0.1707 | 5 | 0.6000 | -19.35% | 0.4000 | 10.87% | 0.4156 | 0.5754 | -0.2295 |

- Notes: Kept = legs that pass the veto (unvetoed); Flagged = legs removed by the veto. `p blowup` tests loss(flagged) - loss(kept) (positive effect = flagged legs lose more often, so the veto lowers blowup); `Net ROI delta` = ROI(flagged) - ROI(kept); `p ROI two-sided` tests zero difference.

## 6. F3 Dec-2026 Kalshi KXNHLPTS NO cells (real asks; coverage gate False -> secondary descriptive only, no F3 ROI/EDGE claim)

| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee | ROI (desc.) | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | dBrier | dLL | Stake $ | P&L $ |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| F3_kalshi | all_no_band | 1,062 | 97 | 14 | 0.8936 | 0.9019 | -0.0084 | 0.0100 | -2.01% | [-0.0478,+0.0045] | [-0.0425,+0.0007] | 0.1064 | 0.0955 | 0.0948 | -0.00069 | -0.00567 | 968.49 | -19.49 |
| F3_kalshi | role_locked_band | 12 | 12 | 7 | 1.0000 | 0.9217 | 0.0783 | 0.0100 | 7.33% | [+0.0554,+0.0949] | [+0.0490,+0.0893] | 0.0000 | 0.0044 | 0.0087 | 0.00437 | 0.02822 | 11.18 | 0.82 |
| F3_kalshi | role_locked_minus_pp1_band | 12 | 12 | 7 | 1.0000 | 0.9217 | 0.0783 | 0.0100 | 7.33% | [+0.0554,+0.0969] | [+0.0479,+0.0914] | 0.0000 | 0.0044 | 0.0087 | 0.00437 | 0.02822 | 11.18 | 0.82 |
| F3_kalshi | role_locked_minus_callup_band | 12 | 12 | 7 | 1.0000 | 0.9217 | 0.0783 | 0.0100 | 7.33% | [+0.0545,+0.0959] | [+0.0490,+0.0899] | 0.0000 | 0.0044 | 0.0087 | 0.00437 | 0.02822 | 11.18 | 0.82 |
| F3_kalshi | role_locked_clean_band | 12 | 12 | 7 | 1.0000 | 0.9217 | 0.0783 | 0.0100 | 7.33% | [+0.0554,+0.0949] | [+0.0490,+0.0909] | 0.0000 | 0.0044 | 0.0087 | 0.00437 | 0.02822 | 11.18 | 0.82 |
| F3_kalshi | role_D_band | 10 | 10 | 7 | 1.0000 | 0.9280 | 0.0720 | 0.0100 | 6.61% | [+0.0493,+0.0870] | [+0.0465,+0.0870] | 0.0000 | 0.0038 | 0.0076 | 0.00381 | 0.02615 | 9.38 | 0.62 |
| F3_kalshi | role_F_band | 2 | 2 | 1 | 1.0000 | 0.8900 | 0.1100 | 0.0100 | NA | NA | NA | 0.0000 | 0.0072 | 0.0143 | 0.00716 | 0.03855 | NA | NA |
| F3_kalshi | all_no_allprices | 2,050 | 97 | 14 | 0.8127 | 0.8178 | -0.0051 | 0.0141 | -2.31% | [-0.0529,+0.0047] | [-0.0496,-0.0013] | 0.1873 | 0.1358 | 0.1344 | -0.00135 | -0.00490 | 1705.33 | -39.33 |
| F3_kalshi | role_locked_allprices | 46 | 33 | 10 | 0.8043 | 0.7780 | 0.0263 | 0.0163 | 1.26% | [-0.1100,+0.1324] | [-0.1236,+0.1101] | 0.1957 | 0.1367 | 0.1390 | 0.00230 | 0.01395 | 36.54 | 0.46 |
| F3_kalshi | role_clean_allprices | 41 | 31 | 10 | 0.8293 | 0.7846 | 0.0446 | 0.0159 | 3.60% | [-0.0883,+0.1524] | [-0.1287,+0.1676] | 0.1707 | 0.1230 | 0.1242 | 0.00124 | 0.01220 | 32.82 | 1.18 |
| F3_kalshi | placebo_price_matched_band | 1,050 | 97 | 14 | 0.8924 | 0.9017 | -0.0093 | 0.0100 | -2.12% | [-0.0486,+0.0048] | [-0.0448,+0.0002] | 0.1076 | 0.0965 | 0.0958 | -0.00075 | -0.00606 | 957.31 | -20.31 |

- Note: F3 KXNHLPTS has only 14 feature-matched ET dates (<15) and 2,050 legs (<23k); KXNHLSOG does not exist in quote_time_log/results. No F3 ROI/EDGE claim is made.

## 7. Dec-2026 Odds API book SOG high-rung NO (Over-only ladder; derived fair proxy, no real NO ask)

| Cell | n | Events | ET dates | Under hit | Under fair proxy | Hit - fair proxy | No-break proxy | Hit - break proxy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all_proxy_band | 2,448 | 76 | 9 | 0.9432 | 0.9208 | 0.0224 | 0.8981 | 0.0451 |
| role_locked_proxy_band | 19 | 12 | 7 | 0.8947 | 0.9244 | -0.0297 | 0.9025 | -0.0077 |
| role_D_proxy_band | 16 | 10 | 6 | 0.8750 | 0.9263 | -0.0513 | 0.9035 | -0.0285 |
| role_F_proxy_band | 3 | 2 | 2 | 1.0000 | 0.9143 | 0.0857 | 0.8968 | 0.1032 |
| role_clean_proxy_band | 19 | 12 | 7 | 0.8947 | 0.9244 | -0.0297 | 0.9025 | -0.0077 |

By line (role_locked vs non-role):
| Line | Role locked | n | Events | Under hit | Fair proxy | Hit - fair proxy |
|---:|---:|---:|---:|---:|---:|---:|
| 2.5 | 0 | 8 | 6 | 1.0000 | 0.9015 | 0.0985 |
| 2.5 | 1 | 1 | 1 | 1.0000 | 0.8989 | 0.1011 |
| 3.5 | 0 | 529 | 76 | 0.9282 | 0.8908 | 0.0374 |
| 3.5 | 1 | 12 | 12 | 0.9167 | 0.9129 | 0.0038 |
| 4.5 | 0 | 946 | 76 | 0.9345 | 0.9189 | 0.0155 |
| 4.5 | 1 | 4 | 4 | 0.7500 | 0.9467 | -0.1967 |
| 5.5 | 0 | 780 | 76 | 0.9564 | 0.9421 | 0.0143 |
| 5.5 | 1 | 2 | 2 | 1.0000 | 0.9623 | 0.0377 |
| 6.5 | 0 | 133 | 68 | 0.9850 | 0.9245 | 0.0605 |
| 7.5 | 0 | 33 | 28 | 0.9697 | 0.9441 | 0.0256 |

- **No real NO/Under ask exists** for the Dec-2026 SOG alternate ladder (Over-only quotes). The fair proxy assumes a 7% two-way overround and the no-break proxy `1 - max(q_over)` is a conservative lower bound on fair under probability; no ROI or EDGE claim is made from this panel.

## 8. New candidate variables (walk-forward OOS, 5 invented strictly-prior variables)

| Variable | Mechanism | F1 model-add dBrier | F2 model-add dBrier | F3_book model-add dBrier | F3_kalshi model-add dBrier | min BH q |
|---|---|---:|---:|---:|---:|---:|
| cand_zero_sog_rate_prior | opportunity_quality_zero_shot_floor | -0.00040 | -0.00014 | -0.00013 | -0.00046 | 0.0929 |
| cand_zero_pts_rate_prior | opportunity_quality_zero_point_floor | -0.00097 | -0.00019 | -0.00012 | -0.00016 | 0.0743 |
| cand_exp_sog_prior | scheme_shot_diet_geometry | -0.00042 | -0.00012 | -0.00026 | -0.00011 | 0.5007 |
| cand_exp_pts_prior | scheme_team_offense_and_opp_suppression | -0.00044 | -0.00003 | -0.00041 | -0.00027 | 0.3164 |
| cand_role_b2b | schedule_fatigue_role_interaction | -0.00043 | -0.00013 | -0.00021 | -0.00010 | 0.4565 |

Definitions: `cand_zero_sog_rate_prior` / `cand_zero_pts_rate_prior` = Laplace-smoothed expanding prior share of 0-SOG / 0-point games (strictly prior per player); `cand_exp_sog_prior` = (sog_rate60_prior*toi_prior/60)*(opp_team_sog_a10/30)*(team_sog_f10/30); `cand_exp_pts_prior` = (point_rate60_prior*toi_prior/60)*(team_gf10/3)*(opp_team_ga10/3); `cand_role_b2b` = role_locked * b2b.

## 9. Multiplicity and gate status

- **Formal tests=187 (valid p=186); BH q<=0.05=24; Holm p<=0.05=0; families={'score_vs_baseline': 56, 'new_variable': 40, 'cell_roi': 28, 'veto_blowup': 22, 'veto_roi': 22, 'model_add_role': 8, 'role_vs_placebo': 8, 'alt_sog_proxy': 3}.**
- BH-significant tests (first 30):
  - SCORE|F1|role_model|brier_vs_B1 (score_vs_baseline, F1): metric=d_brier, effect=-0.00566, n=2673, p_cons=0.0040, q_bh=0.0338
  - SCORE|F1|role_model|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01194, n=2673, p_cons=0.0040, q_bh=0.0338
  - SCORE|F1|role_plus_cand_zero_sog_rate_prior|brier_vs_B1 (score_vs_baseline, F1): metric=d_brier, effect=-0.00563, n=2673, p_cons=0.0040, q_bh=0.0338
  - SCORE|F1|role_plus_cand_zero_sog_rate_prior|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01185, n=2673, p_cons=0.0040, q_bh=0.0338
  - SCORE|F1|role_plus_cand_zero_pts_rate_prior|brier_vs_B1 (score_vs_baseline, F1): metric=d_brier, effect=-0.00620, n=2673, p_cons=0.0020, q_bh=0.0232
  - SCORE|F1|role_plus_cand_zero_pts_rate_prior|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01312, n=2673, p_cons=0.0020, q_bh=0.0232
  - SCORE|F1|role_plus_cand_exp_sog_prior|brier_vs_B1 (score_vs_baseline, F1): metric=d_brier, effect=-0.00565, n=2673, p_cons=0.0020, q_bh=0.0232
  - SCORE|F1|role_plus_cand_exp_sog_prior|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01191, n=2673, p_cons=0.0040, q_bh=0.0338
  - SCORE|F1|role_plus_cand_exp_pts_prior|brier_vs_B1 (score_vs_baseline, F1): metric=d_brier, effect=-0.00566, n=2673, p_cons=0.0060, q_bh=0.0465
  - SCORE|F1|role_plus_cand_exp_pts_prior|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01194, n=2673, p_cons=0.0020, q_bh=0.0232
  - SCORE|F1|role_plus_cand_role_b2b|logloss_vs_B1 (score_vs_baseline, F1): metric=d_ll, effect=-0.01194, n=2673, p_cons=0.0060, q_bh=0.0465
  - NEWVAR|F3_kalshi|cand_zero_sog_rate_prior|model_add_d_brier|logloss (new_variable, F3_kalshi): metric=d_ll_add, effect=-0.00190, n=2050, p_cons=0.0040, q_bh=0.0338
  - ROLEPLACEBO|F3_book|hit_diff_role_minus_placebo (role_vs_placebo, F3_book): metric=hit_diff, effect=0.18402, n=1457, p_cons=0.0020, q_bh=0.0232
  - VETO|F3_book|role_locked_all|veto_callup|blowup_reduction (veto_blowup, F3_book): metric=blowup_diff_removed_minus_kept, effect=-0.22222, n=75, p_cons=0.0020, q_bh=0.0232
  - VETO|F3_book|all_no_realvig|veto_pp1|blowup_reduction (veto_blowup, F3_book): metric=blowup_diff_removed_minus_kept, effect=0.15458, n=2289, p_cons=0.0020, q_bh=0.0232
  - VETO|F3_book|all_no_realvig|ALL_VETOES|blowup_reduction (veto_blowup, F3_book): metric=blowup_diff_removed_minus_kept, effect=0.15031, n=2289, p_cons=0.0020, q_bh=0.0232
  - CELLROI|F3_kalshi|role_locked_band (cell_roi, F3_kalshi): metric=roi, effect=0.07335, n=12, p_cons=0.0010, q_bh=0.0232
  - CELLROI|F3_kalshi|role_locked_minus_pp1_band (cell_roi, F3_kalshi): metric=roi, effect=0.07335, n=12, p_cons=0.0010, q_bh=0.0232
  - CELLROI|F3_kalshi|role_locked_minus_callup_band (cell_roi, F3_kalshi): metric=roi, effect=0.07335, n=12, p_cons=0.0010, q_bh=0.0232
  - CELLROI|F3_kalshi|role_locked_clean_band (cell_roi, F3_kalshi): metric=roi, effect=0.07335, n=12, p_cons=0.0010, q_bh=0.0232
  - CELLROI|F3_kalshi|role_D_band (cell_roi, F3_kalshi): metric=roi, effect=0.06610, n=10, p_cons=0.0010, q_bh=0.0232
  - ROLEPLACEBO|F3_kalshi|hit_diff_role_minus_placebo (role_vs_placebo, F3_kalshi): metric=hit_diff, effect=0.10762, n=1062, p_cons=0.0020, q_bh=0.0232
  - ROLEPLACEBO|F3_kalshi|roi_diff_role_minus_placebo (role_vs_placebo, F3_kalshi): metric=roi_diff, effect=0.09456, n=1062, p_cons=0.0020, q_bh=0.0232
  - VETO|F3_kalshi|role_locked_allprices|veto_pp1|blowup_reduction (veto_blowup, F3_kalshi): metric=blowup_diff_removed_minus_kept, effect=-0.20930, n=46, p_cons=0.0020, q_bh=0.0232
- **Gates:** verdict=INCONCLUSIVE; EDGE=False; DEPLOYABLE_FIX=False; F3 coverage gate=False (15-date=False, 23k-legs=False); historical F1 test band legs=0, F2 test band legs=0; role-locked band F1=0, F2=0; ROI-pass cells=[]; dual-baseline score-pass tests=0; veto blowup-pass tests=2; KXNHLSOG present=False.
- **Maker adverse-selection guardrail:** no maker-ROI claim is made; no maker simulation is required or reported.

## 10. Frozen evaluator / blind recompute

- Primary OOS panel rows=9797 by fold={'F2': 2785, 'F1': 2673, 'F3_book': 2289, 'F3_kalshi': 2050}; frozen_evaluator ran=True rc=0 n=9,797 brier=0.222621 brier_market=0.219087 brier_skill_vs_market=-0.016127 log_loss=0.632685 roi_post_fee=-0.038012 hit_rate=0.594978.
- blind_recompute result=REPRO_OK_NO_EDGE reproduction_ok=True promotion_edge=FAIL blocks=[].
- Primary preds CSV was emitted for the frozen evaluator and then deleted because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene).

## 11. Verdict rationale and limitations

- **INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).
- The 85-98c NO booster band required by the hypothesis is absent in the historical F1/F2 test folds (no real-vig multi-book NO quotes at 85-98c in 2024-25 or 2025-26; SOG band 0 legs in every historical season; the only substantial band is 2023-24 points line 1.5 with 1 role-locked leg), and the 2026-27 YTD nbooks>=2 band has 0 legs (max NO ask 0.8462 < 0.85), while the single-book sensitivity band has 51 legs (role hit 0.8889 vs ask 0.8702; non-role hit 0.9583 vs ask 0.8742). This is a coverage failure, not a tested NO EDGE on the booster band.
- The F3 Dec-2026 KXNHLPTS panel has 14 feature-matched ET dates (<15) and ~2.05k legs (<23k), so the F3 fold is INCONCLUSIVE by the coverage gate; KXNHLSOG does not exist locally; the Dec-2026 Odds API SOG alternate ladder is Over-only and cannot provide a real NO ask. The required dual-baseline EDGE/DEPLOYABLE FIX gate therefore cannot be met.
- Available-fold evidence (all real-vig NO legs, all prices) shows no role model or new candidate beats B1 consensus fair OOS with clustered CIs and BH q<=0.05 (all dBrier/dLL vs B1 are negative, i.e. the model is worse than B1). For the role-locked cells no veto passes the blowup-reduction gate; two F3_book all_no_realvig veto tests (veto_pp1, ALL_VETOES) do reduce blowup with BH q<=0.05, but they apply to the all-legs base cell rather than the role-locked cell and the F3 coverage gate is false, so the DEPLOYABLE FIX gate is not met. This does not establish NO EDGE for the booster band because the band itself is untestable with current data.
- Paid feeds (Evolving-Hockey etc.) were not used (single Dec-26 snapshot; lookahead ban). No PBP-derived NHL 2026 PBP file beyond the dataset was used; box scores provide outcomes and name maps.

## 12. Forward capture checklist (specification only, no live changes made)

- Capture real two-way Under/NO quotes for NHL player SOG alternate rungs (and full points alternate ladder) with book vig <= 8% and multiple books, pre-tip snapshots, for 15+ ET dates and 23k+ settled legs; store raw quotes per book so the best executable NO ask and consensus fair can be reconstructed without synthetic complement prices.
- Add KXNHLSOG (or current equivalent SOG series) to the pregame quote logger and results settlement with explicit DNP scalar exclusion; keep the 15-ET-date / 23k-leg gate.
- Pre-register role-lock thresholds (pos_D, pp_unit_prior, toi_prior, sog_rate60_prior, point_rate60_prior) from training seasons only; record PP1 promotion and injury call-up flags before tip; run the role cell vs price-matched placebo and veto diagnostics under the existing BH/Holm ledger and dual-baseline rule before any EDGE/DEPLOYABLE FIX claim.

## 13. Artifacts and hygiene

- Script `research/freebuff_runs/fbq808_ee_t2_nhl_role_locked_sog_points_no_ceiling.py`; report `fbq808_ee_t2_nhl_role_locked_sog_points_no_ceiling.md`; metrics `fbq808_ee_t2_nhl_role_locked_sog_points_no_ceiling.json`.
- Intermediate prediction CSV (`*_preds.csv`), temp frozen_evaluator files and `fbq808_work/` were deleted per disk hygiene because verdict is not EDGE/DEPLOYABLE FIX; no shared input parquet/csv/JSON was deleted.
- `data/odds_hist.db` opened read-only with `?mode=ro`; no DB writes/copies; no recursive grep/find over data/ or *.db; no existing git-tracked report overwritten; no bets/orders/APIs/RFQs; no secrets read/printed; no recorder/live process touched; no git commit/push; verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
