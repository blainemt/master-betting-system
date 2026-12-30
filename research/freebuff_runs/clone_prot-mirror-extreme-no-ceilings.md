# 00_FBQ-CLONE-20261229-1944-prot-mirror-extreme-no-ceilings

**Verdict: NO EDGE / INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).

- Run (UTC): 2026-12-30T04:27:44Z; pre-registered formal cells=12; B=2000 date- and game-cluster bootstrap; BH q across 12 formal cells (+ conservative BH across 103 ledger rows).
- Research only: zero bets/RFQs/API calls; zero SQLite opened; `translated_main_fair` used=0; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; ET `slate_date`; max date 2026-12-26; Nov 28-29 excluded; no git commit/push; no existing git-tracked report overwritten.

## 1. Strongest Counterargument First

- **No pre-Dec-3 quote rows and no *PROT quote panel.** `quote_time_log` starts 2026-12-03T06:10Z, so the fixed train slice (<= 2026-12-02) has zero rows; every formal cell is a static no-fit price/line rule. `quote_time_log` has **0 true *PROT series rows**; true *PROT YES 85-95c legs exist only in `real_kalshi_combos.jsonl` leg-grades (429 hit/miss legs overall, 408 NBA, 5 ET dates), which is outcome context only and never an ROI panel.
- **Active settled sports cover only 3 of the 6 requested, not 6.** Dec-2026 `quote_time_log` contains NBA/NCAAB/NHL/NFL, and the derived settlement file has NBA/NCAAB/NHL finalized outcomes only (NFL settled game-total rows = 0; MLB and WNBA are out of season in December). Settlement gaps also remove Dec 14, 19, 20, 24, leaving 19 ET dates.
- **No extreme NO ceiling cell clears the gate.** Broad high-alt NO ceilings (C01) lose -1.88% post-fee (t=-1.77, q=0.15); the only nominally positive band (C02, NO ask 0.93-0.97) is +0.21% with t=+0.20 and 95% date CI [-1.69%, +2.13%]. Upper ceilings (C03 >0.95) lose -3.18% (t=-2.38), and NHL NO ceilings (C07, includes NO Over 9.5 goals) lose -5.01% (t=-2.05).
- **Cheap extreme YES tails are a lottery, not an edge.** C08 (high-alt YES ask <=0.05) shows +44.7% mean ROI on n=240 but t=+1.08 and a 95% date CI of [-34.1%, +126.9%]; the 0.05-0.10 tail (C09) loses -27.5% (t=-2.74). Mirror low-alt YES floors (C10) lose -2.31% (t=-2.30).
- **Boosters are near-independent but near-fair, not accretive enough.** On 35 overlapping NBA games (5 ET dates), true *PROT YES floors and high-alt NO ceilings co-occur at 1.016x the independence product (phi=0.028, Fisher p=1.0); one PROT floor + one NO ceiling multiplies payout by ~1.22x on average, but the PROT floor itself is a negative-EV leg and the core NO ceiling band adds only +0.21% post-fee. In the 1000x game-cluster ladder sim, PROT + NO ceiling needs ~70 legs for 1000x with empirical joint survival ~0.1% and wide CIs [-100%, +100%]; with RFQ haircut ROI is -67.9% to -100%.
- **Maker claims are not allowed.** `shadow_sim.parquet` has 0 true *PROT rows and only 10 ET dates (<15), NCAAB totals only; the fill-conditional simulator is diagnostic only. Extreme NO ceiling fill arms show negative adverse selection (-8.8pp to -22.8pp) and negative fill ROI (-9.6% to -29.1%).

## 2. Data, Split and Guardrail Audit

- **F3 panel (real Kalshi asks):** `quote_time_log` 624 snapshots (2026-12-03..2026-12-30 files), pre-tip game-total rows compact panel=30,592; filtered universe=30,158 legs, 15,079 tickers, 903 games, **19 ET dates** (2026-12-03..2026-12-26), gate(15+ dates & 23k+ legs)=True. By sport: NBA 6714 legs/116 games/18 dates; NCAAB 21252/662/17; NHL 2192/125/17. NFL=0 settled rows.
- **Entry and filters:** per game_key, pregame snapshot closest to 30 min before tip (0 < minutes_to_tip <= 120; tie-break earlier), `quote_ts < game_start_utc` on 100% of rows; `ask_valid` on universe 100% (14 raw invalid rows filtered); `0 < bid <= ask`, `spread <= 0.05`, `0 < ask < 1`; settled finalized yes/no only. `main_line` = rank-1 line (tie-break closest yes mid to 0.50).
- **Line-gap definitions (pre-registered):** high-alt = `line - main_line >= +15` for NBA/NCAAB, `>= +2` for NHL; low-alt = `<= -15` for NBA/NCAAB, `<= -2` for NHL. Entry snapshot is real top-of-book asks/bids; no model or synthetic fair is used anywhere.
- **ET slate dates & holdout:** slate_date from `game_start_utc -> America/New_York`; max date 2026-12-26; Nov 28-29 rows=0; Dec 27+ sealed and excluded; `settlements_le_2026_12_26.jsonl` is the derived settlement source (read-only JSONL). Settlement coverage has gaps on Dec 14, 19, 20, 24.
- **PROT outcome context:** `real_kalshi_combos.jsonl` leg-grades yielded 429 true *PROT YES 85-95c hit/miss legs overall, of which 408 are NBA legs over 5 ET dates (Dec 21, 22, 23, 25, 26) and 35 games (all 35 NBA games overlap F3 NBA totals); 0 true *PROT series rows in `quote_time_log`. Used only for joint-correlation diagnostics, never for ROI/EDGE claims.
- **CoS-064 Guardrail 1:** `synthetic_ask_used=False`; `translated_main_fair_used=False`; all prices are real Kalshi asks/bids. **Guardrail 2:** full multi-date F3 coverage 19 ET dates / 30,158 legs from `quote_time_log` + `results`/settlements, ET joins only. **Guardrail 3:** no maker-priced ROI/EDGE claim; `maker_fill_simulator.py` run on `fbq404_work/shadow_sim.parquet` (diagnostic only, 10 dates, 0 PROT rows). **CoS-108:** all bootstrap/ladder/maker compute ran on Agent37 Tier 2 batch `09c8e60801c64172a93f13bbe0499406` (4 vCPU/8 GB, job 38.344 s, runtime 54.009 s, cost $0.000424); local Python only formatted outputs and ran frozen/blind evaluators.

## 3. Formal Pre-Registered Cells (n=12, exact taker fee, real asks)

| cell | n | dates | games | hit | mean ask | hit−ask pp | ROI post-fee | 95% date CI | p (2-sided) | date-cluster t | BH q | exact-inverse ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| C01_HIGHALT_NO_CEILING_ALL | 2935 | 19 | 884 | 0.9066 | 0.9145 | -0.79 | -1.88% | [-4.02%, +0.13%] | 0.0740 | -1.77 | 0.1479 | -17.51% |
| C02_HIGHALT_NO_CEILING_93_97 | 631 | 19 | 418 | 0.9635 | 0.9520 | +1.15 | +0.21% | [-1.69%, +2.13%] | 0.7716 | 0.20 | 0.8418 | -49.79% |
| C03_HIGHALT_NO_CEILING_95_995 | 444 | 18 | 254 | 0.9527 | 0.9746 | -2.19 | -3.18% | [-6.35%, -0.80%] | 0.0070 | -2.38 | 0.0540 | +0.62% |
| C04_HIGHALT_NO_CEILING_85_93 | 2094 | 19 | 867 | 0.8878 | 0.8961 | -0.83 | -1.97% | [-4.38%, +0.32%] | 0.1049 | -1.59 | 0.1799 | -16.70% |
| C05_HIGHALT_NO_CEILING_NBA | 693 | 18 | 116 | 0.9221 | 0.9120 | +1.01 | +0.00% | [-4.83%, +3.96%] | 0.9175 | 0.00 | 0.9175 | -35.43% |
| C06_HIGHALT_NO_CEILING_NCAAB | 2104 | 17 | 643 | 0.9035 | 0.9154 | -1.19 | -2.29% | [-4.97%, -0.07%] | 0.0470 | -1.88 | 0.1127 | -13.97% |
| C07_HIGHALT_NO_CEILING_NHL | 138 | 17 | 125 | 0.8768 | 0.9134 | -3.66 | -5.01% | [-10.08%, -0.27%] | 0.0450 | -2.05 | 0.1127 | +18.51% |
| C08_EXTREME_TAIL_YES_HIGHALT_LE5 | 240 | 18 | 151 | 0.0583 | 0.0402 | +1.81 | +44.73% | [-34.07%, +126.87%] | 0.2849 | 1.08 | 0.3798 | -4.84% |
| C09_EXTREME_TAIL_YES_HIGHALT_5_10 | 1086 | 19 | 629 | 0.0654 | 0.0824 | -1.70 | -27.46% | [-45.48%, -7.80%] | 0.0090 | -2.74 | 0.0540 | -1.50% |
| C10_MIRROR_LOWALT_YES_FLOOR_90PLUS | 2135 | 19 | 870 | 0.9279 | 0.9404 | -1.26 | -2.31% | [-4.04%, -0.25%] | 0.0350 | -2.30 | 0.1127 | -16.34% |
| C11_MIRROR_LOWALT_NO_TAIL_LE10 | 1686 | 19 | 805 | 0.0641 | 0.0705 | -0.64 | -16.19% | [-42.59%, +6.02%] | 0.1529 | -1.30 | 0.2294 | -2.32% |
| C12_HIGHALT_NO_CEILING_93_97_TIGHT | 378 | 19 | 278 | 0.9524 | 0.9507 | +0.16 | -0.82% | [-3.28%, +1.84%] | 0.5447 | -0.61 | 0.6537 | -29.77% |

- All 12 pre-registered cells have n>=50. Cell C02 is the nominated core booster band and is the primary slice for `frozen_evaluator.py` / `blind_recompute.py`; C01 is the broad high-alt NO ceiling hypothesis; C05-C07 split by active settled sport (NFL/MLB/WNBA unavailable as noted); C08-C09 test the cheap extreme Over tails; C10-C11 are mirror low-alt YES floors and left-tail NO; C12 is a tight-spread variant of C02.
- **BH q across 12 formal cells: 0 cells at q<=0.05** (smallest q=0.0540 for C03 and C09, both negative ROI). **Cells passing all gate conditions: 0** (need positive EV, n>=50, date-cluster t>=3.0, BH q<=0.05, 95% bootstrap CI lower>0).
- **Walk-forward stability (static no-fit rules; 3 chronological folds WF1 12-03..12-10, WF2 12-11..12-18, WF3 12-19..12-26):** C01 loses in all 3 folds (-0.7%, -4.1%, -0.8%); C02 is +1.1%, -1.5%, +1.0% (no fold |t|>=1); C05 NBA is +1.1%, -0.9%, +0.0%; C07 NHL is -7.4%, +3.7%, -13.7% (WF3 n=25, t=-3.23); C08 tail is +108%, -24%, +25% (variance-driven); C10 floor loses in all 3 folds (-2.7%, -0.6%, -4.1%, WF3 t=-3.10). No cell is consistently positive with |t|>=3 across folds.

## 4. Extreme Tail-Total / High-Alt NO Ceiling Calibration and Booster Accounting

| side | ask band | n | dates | mean ask | hit | hit−ask pp | ROI post-fee | date-cluster t |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| yes | 0.02-0.05 | 222 | 18 | 0.0418 | 0.0586 | +1.67 | +35.42% | 0.90 |
| yes | 0.05-0.10 | 1086 | 19 | 0.0824 | 0.0654 | -1.70 | -27.46% | -2.74 |
| yes | 0.10-0.15 | 1237 | 19 | 0.1280 | 0.1083 | -1.97 | -20.84% | -2.25 |
| yes | 0.85-0.90 | 946 | 19 | 0.8802 | 0.8605 | -1.98 | -3.22% | -1.55 |
| yes | 0.90-0.93 | 821 | 19 | 0.9210 | 0.9135 | -0.75 | -1.79% | -1.26 |
| yes | 0.93-0.95 | 474 | 19 | 0.9444 | 0.9219 | -2.24 | -3.33% | -2.23 |
| yes | 0.95-0.97 | 355 | 19 | 0.9645 | 0.9493 | -1.52 | -2.55% | -2.35 |
| yes | 0.97-0.99 | 293 | 18 | 0.9860 | 0.9795 | -0.65 | -1.64% | -1.72 |
| no | 0.02-0.05 | 319 | 19 | 0.0417 | 0.0251 | -1.66 | -47.75% | -2.94 |
| no | 0.05-0.10 | 1256 | 19 | 0.0822 | 0.0780 | -0.42 | -8.21% | -0.56 |
| no | 0.10-0.15 | 1030 | 19 | 0.1279 | 0.1252 | -0.27 | -8.99% | -0.87 |
| no | 0.85-0.90 | 1075 | 19 | 0.8825 | 0.8847 | +0.22 | -0.74% | -0.47 |
| no | 0.90-0.93 | 880 | 19 | 0.9202 | 0.9034 | -1.68 | -2.81% | -2.76 |
| no | 0.93-0.95 | 397 | 19 | 0.9445 | 0.9547 | +1.01 | +0.08% | 0.06 |
| no | 0.95-0.97 | 234 | 18 | 0.9647 | 0.9786 | +1.39 | +0.43% | 0.37 |
| no | 0.97-0.99 | 210 | 18 | 0.9856 | 0.9238 | -6.18 | -7.20% | -2.87 |

- NO ceilings in 0.93-0.95 and 0.95-0.97 hit slightly above ask (+1.01pp and +1.39pp) and are near break-even after exact fee (+0.08% and +0.43%); NO ceilings above 0.97 bust sharply (hit 92.4% vs ask 98.6%, ROI -7.20%). YES floors 0.85-0.99 are negative in every band. The extreme left tail (NO <=0.05) is strongly negative (-47.8%).

| booster band | n | mean ask | hit | payout multiplier / leg | hit/ask | flat-$ ROI post-fee | legs for 1000x at mean ask | independent joint hit at 1000x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| C01_HIGHALT_NO_CEILING_ALL | 2935 | 0.9145 | 0.9066 | 1.0953x | 0.9914 | -1.88% | 77.3 | 0.0512% |
| C02_HIGHALT_NO_CEILING_93_97 | 631 | 0.9520 | 0.9635 | 1.0505x | 1.0121 | +0.21% | 140.5 | 0.5421% |
| C07_HIGHALT_NO_CEILING_NHL | 138 | 0.9134 | 0.8768 | 1.0957x | 0.9599 | -5.01% | 76.3 | 0.0044% |

- Each high-alt NO ceiling leg multiplies parlay payout by ~1.05x-1.10x and costs ~1.0%-3.7% hit probability; to reach 1000x requires ~76-141 legs at mean ask, with independence joint hit probability only ~0.0004%-0.54%. The nominal best band C02 is +1.21% hit/ask pre-fee and +0.21% post-fee (t=0.20), so boosters do not fix negative *PROT floor EV; they only scale a negative-EV base.

## 5. Joint Correlation vs *PROT YES Floors and Ladder Simulation

| comparison | games | dates | P(floor all hit) | P(NO ceiling all hit) | P(both) | independence product | ratio | phi | Fisher p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| *PROT YES 85-95 vs high-alt NO ceiling (all) | 35 | 5 | 0.2857 | 0.8857 | 0.2571 | 0.2531 | 1.016 | 0.028 | 1.0000 |
| *PROT YES 85-95 vs core NO ceiling 0.93-0.97 | 27 | 5 | 0.2593 | 1.0000 | 0.2593 | 0.2593 | 1.000 | 0.000 | 1.0000 |
| STD low-alt YES floor 0.90+ vs high-alt NO ceiling (proxy) | 862 | 19 | 0.9107 | 0.8735 | 0.7842 | 0.7955 | 0.986 | -0.119 | 0.0000 |

- **True PROT overlap (35 NBA games, 5 dates):** co-occurrence is 1.016x the independence product (phi=0.028, Fisher p=1.0; date-cluster difference CI [-1.43pp, +4.69pp]); for the core NO ceiling band all 27 games' ceilings hit, so P(both)=P(PROT) exactly and there is zero measurable joint damage. Mean pair asks product=0.8217 → payout multiplier 1.217x per PROT leg + NO ceiling leg. This supports near-independence but cannot rescue the negative-EV PROT floor base, and n=5 dates is far below the 15-date coverage gate.
- **Proxy STD totals (862 games, 19 dates):** P(both)=0.7842 vs independence 0.7955 (ratio 0.986, phi=-0.119, Fisher p=3.7e-5; date-cluster diff CI [-1.42pp, -0.81pp]); date-level Pearson +0.140 / Spearman +0.167 across 19 dates. Same-game YES floor and NO ceiling are mildly negatively co-dependent on all-hit; adding NO ceiling boosters preserves most but not all joint hit rate.
- **100x-1000x parlay ladder simulation (35 overlapping NBA games, 5 dates, game-cluster resampling B=1000):**

| target | pool | haircut | mean k | ticket price | empirical joint survival | naive independence survival | ratio | ROI | p(ROI<=0) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100x | PROT_ONLY | taker | 45.1 | 0.00944 | 0.0030 | 0.00106 | 2.84 | -70.19% | 0.997 |
| 100x | PROT_ONLY | RFQ | 45.0 | 0.00944 | 0.0030 | 0.00106 | 2.82 | -90.12% | 0.997 |
| 100x | PROT_PLUS_NO_CEILING | taker | 46.8 | 0.00945 | 0.0130 | 0.00366 | 3.55 | +31.92% | 0.987 |
| 100x | PROT_PLUS_NO_CEILING | RFQ | 47.1 | 0.00948 | 0.0090 | 0.00358 | 2.51 | -70.55% | 0.991 |
| 250x | PROT_ONLY | taker | 53.8 | 0.00378 | 0.0000 | 0.00028 | 0.00 | -100.00% | 1.000 |
| 250x | PROT_ONLY | RFQ | 53.6 | 0.00379 | 0.0020 | 0.00029 | 6.93 | -83.82% | 0.998 |
| 250x | PROT_PLUS_NO_CEILING | taker | 56.3 | 0.00378 | 0.0060 | 0.00118 | 5.07 | +48.52% | 0.994 |
| 250x | PROT_PLUS_NO_CEILING | RFQ | 56.3 | 0.00379 | 0.0060 | 0.00118 | 5.10 | -51.45% | 0.994 |
| 500x | PROT_ONLY | taker | 60.4 | 0.00189 | 0.0000 | 0.00010 | 0.00 | -100.00% | 1.000 |
| 500x | PROT_ONLY | RFQ | 60.4 | 0.00189 | 0.0000 | 0.00010 | 0.00 | -100.00% | 1.000 |
| 500x | PROT_PLUS_NO_CEILING | taker | 63.3 | 0.00189 | 0.0000 | 0.00052 | 0.00 | -100.00% | 1.000 |
| 500x | PROT_PLUS_NO_CEILING | RFQ | 63.1 | 0.00189 | 0.0050 | 0.00053 | 9.52 | -16.19% | 0.995 |
| 1000x | PROT_ONLY | taker | 67.2 | 0.00095 | 0.0000 | 0.00004 | 0.00 | -100.00% | 1.000 |
| 1000x | PROT_ONLY | RFQ | 67.1 | 0.00095 | 0.0000 | 0.00004 | 0.00 | -100.00% | 1.000 |
| 1000x | PROT_PLUS_NO_CEILING | taker | 70.1 | 0.00095 | 0.0010 | 0.00023 | 4.43 | +4.68% | 0.999 |
| 1000x | PROT_PLUS_NO_CEILING | RFQ | 70.2 | 0.00095 | 0.0010 | 0.00023 | 4.42 | -67.91% | 0.999 |

- Ladder ROIs have percentile CIs [-100%, +100%] at all targets and p(ROI<=0) of 0.98-1.00; positive mean ROI at some taker targets is driven by rare jackpot sims. With RFQ haircut, 500x/1000x combined-pool ROI is negative (-16.2% to -67.9%) and survival is <=0.5%. Ladder cells are descriptive only (5 dates, not pre-registered formal ROI cells).

## 6. Maker Fill-Conditional Diagnostic & Multiplicity

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, NCAAB total rows=1758, ET dates=10 (<15), true *PROT rows=0. `maker_claim_allowed=False`. shadow_sim.parquet has 0 true *PROT rows and only 10 ET dates (<15), NCAAB totals only; diagnostics are descriptive and no maker ROI/EDGE claim is made. Diagnostic arms only:

| arm | n | n_fill | fill rate | y_fill | y_all | adverse vs all | fill ROI ceil |
|---|---:|---:|---:|---:|---:|---:|---:|
| SHADOW|NCAAB_TOTAL_NO|ASK90_97|bid | 152 | 3 | 0.020 | 0.6667 | 0.8947 | -22.81% | -29.08% |
| SHADOW|NCAAB_TOTAL_NO|ASK90_97|bid1c | 152 | 13 | 0.086 | 0.7692 | 0.8947 | -12.55% | -17.36% |
| SHADOW|NCAAB_TOTAL_NO|ASK85_995|bid | 278 | 4 | 0.014 | 0.7500 | 0.9029 | -15.29% | -18.03% |
| SHADOW|NCAAB_TOTAL_NO|ASK85_995|bid1c | 278 | 27 | 0.097 | 0.8148 | 0.9029 | -8.81% | -9.65% |
| SHADOW|NCAAB_TOTAL_ALL|ASK90_97|bid | 192 | 4 | 0.021 | 0.7500 | 0.8854 | -13.54% | -20.42% |
| SHADOW|NCAAB_TOTAL_ALL|ASK90_97|bid1c | 192 | 17 | 0.089 | 0.7647 | 0.8854 | -12.07% | -17.83% |
| SHADOW|NCAAB_TOTAL_ALL|ALL|bid | 1758 | 206 | 0.117 | 0.4757 | 0.5102 | -3.45% | -0.41% |
| SHADOW|NCAAB_TOTAL_ALL|ALL|bid1c | 1758 | 380 | 0.216 | 0.4605 | 0.5102 | -4.97% | -2.93% |

- Extreme NO ceiling maker arms show negative adverse selection (fill hit rate below all quotes by 8.8pp-22.8pp) and negative fill ROI (-9.6% to -29.1%); wider all-total arms are also negative. No maker ROI/EDGE claim is made.
- **Multiplicity:** 103 ledger rows = 12 formal + 36 walk-forward folds + 12 exact-inverse + 16 calibration + 3 correlation diagnostics + 16 ladder + 8 maker. Primary BH over 12 formal cells: 0 hits at q<=0.05. Conservative BH over 103 rows: 5 hits at q<=0.05, all negative-ROI/inverse or correlation diagnostics (C02 inverse, C07 WF3, C09 WF3, C10 WF3, proxy joint correlation); zero positive-EV rows.

## 7. Frozen Evaluator, Blind Recompute and Verdict

- `frozen_evaluator.py` on primary cell C02 (real ask, taker fee): n=631, brier=0.035131378764, brier_market=0.035131378764, brier_skill_vs_market=0.000000, log_loss=0.156123479548, ece_10bin=0.011521394612, roi_pre_fee=0.012103, roi_post_fee=0.002082, hit_rate=0.963549920761, cluster CI=[-0.021702689052115236, 0.020004301768375286].
- `blind_recompute.py`: result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, split_status=CLEAN, blocks=[]. `p_model=p_market` (no pre-cutoff data), so brier_skill_vs_market=0 and promotion edge fails as expected.
- **Gate:** PASS requires every pre-registered cell to clear positive real-fee EV, date-cluster t>=3.0, BH q<=0.05, n>=50, 95% bootstrap CI lower>0, AND `blind_recompute.py` to exit PROMOTE_OK. Cells passing all=0; blind PROMOTE_OK=False. Verdict remains **NO EDGE / INCONCLUSIVE**.
- Hard human boundary respected: research only; no live bets/orders/RFQs/API calls/secrets/live wiring; no existing git-tracked report overwritten; per-row prediction dump deleted per disk hygiene after evaluation.

## 8. Red-Team Checklist (Maya)

- [x] Chronological split clean; ET slate_date joins only; max date 2026-12-26; no post-tip or holdout leakage; no pre-Dec-3 quote rows (static no-fit cells).
- [x] Exact Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; taker-only claims; maker claims disabled (diagnostic simulator run, no maker ROI claim).
- [x] Multiplicity controlled: 12 pre-registered formal cells; every variant/fold/diagnostic logged; BH q<=0.05 count=0 formal.
- [x] `frozen_evaluator.py` / `blind_recompute.py` rerun; raw prediction dump (`primary_preds.csv`) deleted after evaluation.
- [x] Hard human boundary respected: research only, no live bets/code/DBs/external messages; all new files under `research/freebuff_runs/`.

## 9. Artifacts

- `research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.md`
- `research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.json`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/fbq_clone_prot_mirror_extreme_study.py`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_totals_panel.py`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_prot_panel.py`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_report.py`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/multiple_testing_ledger.csv`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/prereg.json`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/eval_primary.json`
- `research/freebuff_runs/fbq_prot_mirror_extreme_work/blind_primary.json`
- Shared inputs read-only: `research/model_continuous/quote_time_log/log/*.parquet`, `research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl`, `data/real_kalshi_combos.jsonl` (leg-grades outcome context only), `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/maker_fill_simulator.py`.
