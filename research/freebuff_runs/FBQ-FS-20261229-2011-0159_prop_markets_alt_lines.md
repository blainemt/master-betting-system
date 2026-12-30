# FBQ-FS-20261229-2011-0159 — prop_markets_alt_lines (ALL sports): new walk-forward alt-line variants, near-miss lines and inverse sides

**Verdict: NO EDGE / NOT DEPLOYABLE** (`EDGE=false`, `deployable=false`; research only).
**Study:** FBQ-FS-20261229-2011-0159 (family `prop_markets_alt_lines`; focus sport ALL). **Date (PT):** 2026-12-29. **Data cutoff (ET):** 2026-12-26.
Research only: no bets/orders, no trading APIs, no SQLite/DB opened, no live model edits (`game_model.py`, `picks.py` untouched), no git commit/push. All new files are inside `research/freebuff_runs/`.

**Strongest result first:** 44 new predeclared variants were tested across **154 formal cells** (182 ledger rows incl. 28 calibration diagnostics). **Zero cells pass the EDGE gate.** The two positive cells with real-fee ROI are the known post-hoc WIN85 territory and both fail certification: (i) `G01_ncaab_spread_extreme_90_96_yes` Dec-2026 F3 real Kalshi, n=60 / 14 ET dates / mean ask 0.946 / hit **100%** / ROI **+4.69%**, date-cluster 95% CI [+4.15%, +5.27%], BH q≈0, Holm≈0 — but all-hit zero variance (t=∞), **14 dates < 15-date gate**, single-window post-hoc replication (prior WIN85 audit already flagged no independent season validation); (ii) `V14_nba_reb_35_45_85_90_yes` Dec-2026 F3, n=113 / 18 dates / mean ask 0.881 / hit **94.69%** / ROI **+6.31%**, date CI [+2.25%, +9.72%], date t=3.21, BH q=0.010 — but **Holm p=0.389** and one-sided BH q=0.077 fail, and it is the same post-hoc FBQ-WIN85 slice (historical real-vig hit 87.45% vs ~89.2% fee break-even in the prior audit; adjacent lines negative). `G03_ncaab_spread_all_90_96_yes` early-half n=92 / 11 dates +5.36% fails 15-date/Holm; full window +0.55% (CI spans 0). All near-miss adjacent-rung / inverse variants are **negative** (OOS hist near YES −13.72%, near NO −6.80%; F3_DEC near YES −11.36%, near NO −4.16%). Every positive-ROI cell is either small-n, zero-variance/post-hoc, or fails Holm/date-gate; the 78 BH-significant two-sided cells with ROI ≤ 0 are **significantly losing** cells, not edges.

## 1. Hypotheses and new variants (44)
All variants were predeclared before scoring and counted in the multiple-testing ledger. Historical panel: real-vig consensus over/under asks; F3: real Kalshi asks. Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100` per contract, flat-$1 stake; no maker ROI/EDGE claim.

| Group | Variants | Definition |
|---|---|---|
| Baselines | V01–V02 | main-line YES / NO |
| Near-miss adjacent rung & inverse | V03–V08 | near rung YES/NO; near lower YES/NO; near higher YES/NO (inverse side) |
| High-prob alt bands | V09–V12 | near/far rung side ask 80–90c and 90–96c |
| WIN85 continuity | V13–V14 | alt NBA prop YES 85–90c excl. rebounds; NBA REB line 3.5–4.5 YES 85–90c |
| Consensus book count (hist) | V15–V16 | near lower YES where consensus books >=3 vs <=2 |
| Broken ladder / monotonicity | V17–V18 | higher rung fair_yes >= main fair_yes -> NO; lower rung fair_yes <= main fair_yes -> YES |
| Prior-game near-miss / rest context (hist) | V19–V26 | near lower YES / near higher NO after prior game = today main line ±0.5; rest <=1 day; prior hot/cold |
| Leak-free logistic ladder model | M1–M4 | OOS model edge >=2pp/5pp on alt / near / near-lower rungs |
| NCAAB & ALL-game alt lines (F3 real Kalshi) | G01–G14 | NCAAB spread extreme (rank>=10) / mid-alt (5–9) / all 90–96c YES; exact inverse NO; near rung (rank=2) YES/NO all asks; NCAAB total extreme/near; ALL-game extreme/near |

## 2. Data, coverage, guardrails and leakage checks
- **Historical prop alt-ladder panel:** 170,131 rungs / 576 dates (2023-09-07..2026-10-20), seasons 2023-24 50,851 / 2024-25 53,703 / 2025-26 61,430 / 2026-27 partial (NHL Oct-2026) 4,147; main 103,250 / near 49,690 / far 17,191; 9 sport×market ladders (NBA pts/reb/ast/tpm, NFL rec/rec_yds/rush_yds, NHL pts/sog). Real-vig consensus asks; `fair_eq_ask_rate=0.0`; `y == (actual > line)` consistency **1.0000**.
- **Dec-2026 F3 real Kalshi prop ladder:** 15,805 rungs / **19 ET dates** 2026-12-03..2026-12-26; main 7,569 / near 5,241 / far 2,995; NBA 4 prop series + NHL points; real Kalshi yes/no asks, spread ≤5c, `fair_eq_ask_rate=0.0`.
- **Dec-2026 F3 full cross-sport panel:** 29,440 settled tickers (19 ET dates): NBA props, NCAAB game/spread/total, NHL points; ET slate_date = `America/New_York(game_start_utc)`, ET-date mismatch **0**, snapshot before tip **100%**.
- **CoS-064 F3 coverage gate:** quote_time_log Dec 3–26 ET **3,087,642 pregame rows / 68,254 legs / 24 ET dates**; results.jsonl finalized **31,363 / 24 dates** -> 15+ dates / 23k+ legs gate **True**. Not a single-date slice.
- **Folds (strictly chronological, zero game overlap):** F1 train 2023-24 -> test 2024-25; F2 2023-24..24-25 -> 2025-26; F3 2023-24..25-26 -> 2026-27 partial (NHL Oct-2026); OOS_hist = F1+F2+F3; F3_DEC = hist≤2026-10-20 -> Dec-2026 real Kalshi props. Game-line rules evaluated on Dec-2026 full (03..26), early (03..15), late (16..26). `gid_overlap` F1/F2/F3/F3_DEC = **0/0/0/0**; train max dates precede test min dates (F1 2024-04-18<2024-09-05; F2 2025-04-17<2025-09-04; F3 2026-10-20<2026-12-03).
- **Prior features strictly lagged:** coverage 95.9% of hist side rows; nonpositive rest-day violations **0**; features use only rows with strictly earlier ET date.
- **Validation:** max date used **2026-12-26** ≤ 2026-12-26; `translated_main_fair_used=false`; `fs_parlay_legs_used=false`; no synthetic ask rows (`fair_eq_ask_rate=0.0` hist/prop/full); no SQLite opened; taker-only (no maker claim); Nov 28–29 excluded; no DNP/void rows (settled yes/no only).

## 3. Calibration and leak-free ladder model
| panel | fold | n | mean ask | mean fair | hit | Brier fair | Brier ask | ECE fair | ECE ask | slope fair | ROI post-fee |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| props | F1 | 107,400 | 0.534 | 0.500 | 0.500 | 0.2428 | 0.2440 | 0.0061 | 0.0342 | 1.067 | -9.98% |
| props | F2 | 122,860 | 0.534 | 0.500 | 0.500 | 0.2402 | 0.2412 | 0.0091 | 0.0337 | 1.141 | -10.16% |
| props | F3 | 8,294 | 0.535 | 0.500 | 0.500 | 0.2328 | 0.2339 | 0.0136 | 0.0353 | 1.197 | -10.89% |
| props | OOS_hist | 238,554 | 0.534 | 0.500 | 0.500 | 0.2411 | 0.2422 | 0.0077 | 0.0340 | 1.115 | -10.10% |
| props | F3_DEC | 31,610 | 0.510 | 0.500 | 0.500 | 0.1418 | 0.1418 | 0.0115 | 0.0119 | 1.054 | -7.95% |
| f3_game_lines | F3_DEC | 57,974 | 0.502 | 0.493 | 0.493 | 0.1295 | 0.1296 | 0.0046 | 0.0111 | 1.016 | -9.30% |
| f3_game_lines | F3_EARLY | 31,874 | 0.502 | 0.492 | 0.492 | 0.1303 | 0.1304 | 0.0043 | 0.0108 | 1.013 | -9.19% |
| f3_game_lines | F3_LATE | 26,100 | 0.503 | 0.493 | 0.493 | 0.1285 | 0.1286 | 0.0087 | 0.0137 | 1.021 | -9.43% |

| fold | n_test | Brier model | Brier fair | Brier ask | skill vs fair | ECE model | cal slope |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1 | 53,703 | 0.24270 | 0.24280 | 0.24486 | 0.00041 | 0.0019 | 1.034 |
| F2 | 61,430 | 0.24000 | 0.24019 | 0.24240 | 0.00082 | 0.0051 | 1.012 |
| F3 | 4,147 | 0.23268 | 0.23284 | 0.23467 | 0.00067 | 0.0169 | 1.139 |
| F3_DEC | 15,805 | 0.14185 | 0.14185 | 0.14190 | -0.00001 | 0.0094 | 1.022 |

- The ladder logistic model gives only tiny in-fold Brier gains over de-vig fair (+0.04% F1, +0.08% F2, +0.07% F3 partial) and **−0.0006% on F3_DEC**; model-edge strategy variants M1–M4 are negative wherever powered (e.g. M1 F1 −5.96%, F2 −6.41%, F3_DEC −2.27%; M3 F3_DEC −0.55%).
- Real-ask calibration is tight: mean ask 0.5096 vs hit 0.5000 on F3_DEC props; ask Brier 0.14184 vs fair 0.14185; ECE ask 0.0119. Asking prices are ~0.7–3.3c above de-vig fair; fees/overround make unconditional ROI −7.9% to −10.2%.

## 4. Near-miss lines and exact inverse-side diagnostics
Near-miss outcome = `|actual − line| = 0.5` (half-point lines, no pushes). **Post-game selected inverse conditional returns are diagnostics only and excluded from EDGE/multiplicity.**

| fold | bucket | n rungs | near-miss share | over-loss nm | under-loss nm | inverse cond n | inverse cond post-fee ROI |
|---|---|---:|---:|---:|---:|---:|---:|
| F1 | main | 34,523 | 0.3700 | 0.2088 | 0.1613 | 12,774 | +40.37% |
| F1 | near | 15,054 | 0.1853 | 0.1011 | 0.0842 | 2,789 | +40.18% |
| F1 | far | 4,126 | 0.0422 | 0.0216 | 0.0206 | 174 | +41.21% |
| F2 | main | 33,584 | 0.3594 | 0.2017 | 0.1577 | 12,069 | +40.66% |
| F2 | near | 19,893 | 0.2026 | 0.1111 | 0.0915 | 4,030 | +40.11% |
| F2 | far | 7,953 | 0.0801 | 0.0405 | 0.0396 | 637 | +40.83% |
| F3 | main | 3,846 | 0.7223 | 0.4550 | 0.2673 | 2,778 | +38.03% |
| F3 | near | 301 | 0.4518 | 0.2159 | 0.2359 | 136 | +38.37% |
| train | main | 31,297 | 0.3695 | 0.2066 | 0.1628 | 11,563 | +40.61% |
| train | near | 14,442 | 0.2120 | 0.1163 | 0.0957 | 3,061 | +38.78% |
| train | far | 5,112 | 0.0585 | 0.0295 | 0.0290 | 299 | +40.98% |

- By sport/market hist alt rungs (near+far), near-miss share: NBA|ast 0.328 (n=5,449); NBA|pts 0.119 (n=22,304); NBA|reb 0.275 (n=9,362); NBA|tpm 0.444 (n=3,701); NFL|rec 0.344 (n=3,382); NFL|rec_yds 0.031 (n=14,375); NFL|rush_yds 0.030 (n=6,881); NHL|pts 0.505 (n=701); NHL|sog 0.424 (n=726).
- **Near-miss line-level pregame rules are negative:** adjacent-rung near YES/NO `V03/V04`: OOS_hist −13.72% / −6.80% (n=35,248 each, 392 dates), F3_DEC −11.36% / −4.16% (n=5,241, 19 dates); near lower YES/NO `V05/V06`: OOS_hist −10.26% / −9.14%, F3_DEC −2.59% / −9.95%; near higher YES/NO `V07/V08`: OOS_hist −16.10% / −5.16%, F3_DEC −14.17% / −2.12%.
- **Exact inverse side / negative vig:** ask_yes + ask_no is always > 1 (hist mean 1.0685, min 1.0214; F3 prop mean 1.0191, min 1.0100; F3 full mean 1.0195, min 1.0100); negative-vig rungs **0** in every panel. Buy-both arb does not exist.
- **Broken-ladder monotonicity violations:** hist alt rungs higher-violation 3.46% / lower-violation 3.37%; F3 real Kalshi 0.00% / 0.00%. Trading violations `V17/V18` is negative (OOS_hist −5.81% / −6.76%).
- **Prior-game near-miss / rest context** (V19–V26) is negative on OOS hist (e.g. V19 −5.78%, V21 −10.04%, V22 −4.74%, V23 −12.24%, V25 −10.81%, V26 −5.58%); tiny F3-partial positives are n≤44 and CIs span zero.

## 5. Out-of-sample results (real asks, exact taker fee)
All positive-ROI formal cells (18 of 154; sorted by ROI):

| variant | fold | n | dates | mean ask | hit | ROI post-fee | date CI | date t | BH q (2-sided) | Holm (2-sided) | BH q (1-sided) |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|
| G09_ncaab_total_near_yes | F3_LATE | 44 | 6 | 0.537 | 0.659 | +19.74% | [-3.02%, +41.72%] | 1.67 | 0.2326 | 1.0000 | 1.0000 |
| V11_far_highprob_80_90 | F2 | 1 | 0 | 0.826 | 1.000 | +18.68% | n/a | n/a | n/a | n/a | n/a |
| V09_near_highprob_80_90 | F3 | 1 | 0 | 0.857 | 1.000 | +15.51% | n/a | n/a | n/a | n/a | n/a |
| V14_nba_reb_35_45_85_90_yes | F3_DEC | 113 | 18 | 0.881 | 0.947 | +6.31% | [+2.25%, +9.72%] | 3.21 | 0.0102 | 0.3894 | 0.0769 |
| V10_near_highprob_90_96 | F1 | 1 | 0 | 0.935 | 1.000 | +5.93% | n/a | n/a | n/a | n/a | n/a |
| V10_near_highprob_90_96 | OOS_hist | 1 | 0 | 0.935 | 1.000 | +5.93% | n/a | n/a | n/a | n/a | n/a |
| G02_ncaab_spread_midalt_90_96_yes | F3_EARLY | 61 | 11 | 0.923 | 0.984 | +5.45% | [+0.61%, +7.54%] | 2.81 | 0.0329 | 1.0000 | 0.2306 |
| G03_ncaab_spread_all_90_96_yes | F3_EARLY | 92 | 11 | 0.930 | 0.989 | +5.36% | [+2.52%, +6.78%] | 4.43 | 0.0030 | 0.1100 | 0.0240 |
| G01_ncaab_spread_extreme_90_96_yes | F3_EARLY | 31 | 9 | 0.942 | 1.000 | +5.19% | [+4.24%, +5.92%] | 11.99 | 0.0000 | 0.0002 | 0.0001 |
| G01_ncaab_spread_extreme_90_96_yes | F3_DEC | 60 | 14 | 0.946 | 1.000 | +4.69% | [+4.15%, +5.27%] | 15.31 | 0.0000 | 0.0000 | 0.0000 |
| G01_ncaab_spread_extreme_90_96_yes | F3_LATE | 29 | 5 | 0.951 | 1.000 | +4.17% | [+3.50%, +4.70%] | 14.58 | 0.0003 | 0.0121 | 0.0032 |
| V09_near_highprob_80_90 | F2 | 9 | 9 | 0.837 | 0.889 | +4.07% | [-22.62%, +19.07%] | 0.31 | 0.7946 | 1.0000 | 1.0000 |
| G09_ncaab_total_near_yes | F3_DEC | 109 | 17 | 0.533 | 0.569 | +3.74% | [-13.52%, +19.08%] | 0.46 | 0.7218 | 1.0000 | 1.0000 |
| G06_ncaab_spread_near_inverse_no | F3_LATE | 73 | 6 | 0.506 | 0.548 | +3.50% | [-4.22%, +11.95%] | 0.82 | 0.5419 | 1.0000 | 1.0000 |
| V24_near_higher_no_rest_le1 | F1 | 356 | 54 | 0.607 | 0.635 | +1.61% | [-6.84%, +9.43%] | 0.38 | 0.7571 | 1.0000 | 1.0000 |
| V23_near_lower_yes_rest_le1 | F3 | 28 | 8 | 0.683 | 0.714 | +1.28% | [-22.38%, +21.17%] | 0.12 | 0.9346 | 1.0000 | 1.0000 |
| G03_ncaab_spread_all_90_96_yes | F3_DEC | 187 | 17 | 0.932 | 0.947 | +0.55% | [-4.51%, +5.49%] | 0.19 | 0.8787 | 1.0000 | 1.0000 |
| V22_near_higher_no_prior_over_nm | F3 | 32 | 11 | 0.675 | 0.688 | +0.20% | [-30.72%, +19.67%] | 0.01 | 0.9959 | 1.0000 | 1.0000 |

Notes on the positive rows: 4 are n=1 zero-date rows (V09 F3, V10 F1, V10 OOS_hist, V11 F2; not evaluable, cannot certify) and V09 F2 has n=9; other tiny-n positives with CIs spanning 0 are `V22` F3 n=32, `V23` F3 n=28, `G09` F3_LATE n=44, `G06` F3_LATE n=73 and `G09` F3_DEC n=109; `V24` F1 n=356 and `G03` F3_DEC n=187 also have CIs spanning 0. The only powered positive cells are the WIN85-corridor `G01` / `V14` / `G02` / `G03` rows, all failing at least one mandatory gate (15-date minimum, Holm, zero-variance, or single-window post-hoc selection).

### 5a. Baseline and near-miss/adjacent-rung variants (ROI post-fee)
| variant | F1 | F2 | F3(partial) | OOS_hist | F3_DEC |
|---|---:|---:|---:|---:|---:|
| V01_main_yes | -12.85% (n=34,523) | -13.25% (n=33,584) | -14.50% (n=3,846) | -13.12% (n=71,953) | -11.04% (n=7,569) |
| V02_main_no | -7.14% (n=34,517) | -6.51% (n=33,584) | -6.91% (n=3,846) | -6.84% (n=71,947) | -4.79% (n=7,569) |
| V03_near_yes | -12.67% (n=15,054) | -14.57% (n=19,893) | -9.96% (n=301) | -13.72% (n=35,248) | -11.36% (n=5,241) |
| V04_near_no | -7.30% (n=15,054) | -6.28% (n=19,893) | -16.14% (n=301) | -6.80% (n=35,248) | -4.16% (n=5,241) |
| V05_near_lower_yes | -10.06% (n=7,424) | -10.65% (n=6,824) | -4.34% (n=190) | -10.26% (n=14,438) | -2.59% (n=1,319) |
| V06_near_lower_no | -9.12% (n=7,424) | -8.78% (n=6,824) | -23.34% (n=190) | -9.14% (n=14,438) | -9.95% (n=1,319) |
| V07_near_higher_yes | -15.20% (n=7,630) | -16.59% (n=13,069) | -19.41% (n=111) | -16.10% (n=20,810) | -14.17% (n=3,922) |
| V08_near_higher_no | -5.51% (n=7,630) | -4.96% (n=13,069) | -3.59% (n=111) | -5.16% (n=20,810) | -2.12% (n=3,922) |
| V09_near_highprob_80_90 | -14.85% (n=294) | +4.07% (n=9) | +15.51% (n=1) | -14.19% (n=304) | -3.13% (n=2,915) |
| V10_near_highprob_90_96 | +5.93% (n=1) | — | — | +5.93% (n=1) | -1.72% (n=1,689) |
| V11_far_highprob_80_90 | -15.18% (n=431) | +18.68% (n=1) | — | -15.10% (n=432) | -1.28% (n=1,539) |
| V12_far_highprob_90_96 | — | — | — | — | -2.98% (n=1,007) |
| V13_alt_nba_exreb_85_90_yes | — | — | — | — | -0.15% (n=769) |
| V14_nba_reb_35_45_85_90_yes | — | — | — | — | +6.31% (n=113) |
| V17_higher_violation_no | -11.04% (n=816) | -1.55% (n=1,001) | — | -5.81% (n=1,817) | — |
| V18_lower_violation_yes | -6.31% (n=792) | -7.10% (n=1,043) | — | -6.76% (n=1,835) | — |

Note: `V14` has no historical fold rows because the historical real-vig book panel has no NBA YES asks in the 85–90c corridor (same data gap as the prior WIN85 audit, where historical real-vig hit was 87.45% vs ~89.2% fee break-even); `V13` (NBA ex-REB 85–90c YES) on F3_DEC is n=769 / 18 dates / hit 88.56% / ask 0.877 / ROI −0.15% (CI spans 0).

### 5b. NCAAB / ALL-game alt-line variants (Dec-2026 real Kalshi; fixed rules, no fit)
| variant | whole Dec (03–26) | early (03–15) | late (16–26) |
|---|---:|---:|---:|
| G01_ncaab_spread_extreme_90_96_yes | +4.69% (n=60, d=14) | +5.19% (n=31, d=9) | +4.17% (n=29, d=5) |
| G02_ncaab_spread_midalt_90_96_yes | -1.41% (n=127, d=17) | +5.45% (n=61, d=11) | -7.75% (n=66, d=6) |
| G03_ncaab_spread_all_90_96_yes | +0.55% (n=187, d=17) | +5.36% (n=92, d=11) | -4.11% (n=95, d=6) |
| G04_ncaab_spread_extreme_inverse_no | -100.00% (n=60, d=14) | -100.00% (n=31, d=9) | -100.00% (n=29, d=5) |
| G05_ncaab_spread_near_yes | -7.60% (n=201, d=17) | -2.98% (n=128, d=11) | -15.69% (n=73, d=6) |
| G06_ncaab_spread_near_inverse_no | -3.02% (n=201, d=17) | -6.75% (n=128, d=11) | +3.50% (n=73, d=6) |
| G07_ncaab_total_extreme_90_96_yes | -2.71% (n=1,174, d=17) | -3.12% (n=780, d=11) | -1.90% (n=394, d=6) |
| G08_ncaab_total_extreme_inverse_no | -10.82% (n=1,174, d=17) | -8.33% (n=780, d=11) | -15.75% (n=394, d=6) |
| G09_ncaab_total_near_yes | +3.74% (n=109, d=17) | -7.09% (n=65, d=11) | +19.74% (n=44, d=6) |
| G10_ncaab_total_near_inverse_no | -12.47% (n=109, d=17) | -0.73% (n=65, d=11) | -29.81% (n=44, d=6) |
| G11_allgame_alt_extreme_90_96_yes | -2.35% (n=1,234, d=17) | -2.80% (n=811, d=11) | -1.48% (n=423, d=6) |
| G12_allgame_alt_extreme_inverse_no | -15.16% (n=1,234, d=17) | -11.83% (n=811, d=11) | -21.53% (n=423, d=6) |
| G13_allgame_alt_near_yes | -3.61% (n=310, d=17) | -4.36% (n=193, d=11) | -2.38% (n=117, d=6) |
| G14_allgame_alt_near_inverse_no | -6.35% (n=310, d=17) | -4.72% (n=193, d=11) | -9.04% (n=117, d=6) |

- `G04` (exact inverse NO on the 60 all-hit extreme spread tickers) loses **−100%** (all 60 miss, ask mean 0.070) — the inverse of a perfect slice is a total loss; `G01`/`G04` are not independently re-tested season data. `G07` NCAAB total extreme 90–96 YES n=1,174/17 dates is **−2.71%** (CI [−4.63%, +0.21%]); `G08` inverse NO −10.82%; `G05/G06` near spread YES/NO −7.60%/−3.02%; `G09/G10` near total YES/NO +3.74%/−12.47% (CIs span 0). ALL-game extreme 90–96 YES n=1,234/17 dates −2.35% (CI spans 0); near YES −3.61%.
- **Data gap:** settled results in `results.jsonl` cover NBA props, NHL points and NCAAB game/spread/total only in this Dec-2026 window; NFL game lines and NBA/NHL game spread/total have 0 settled tickers, so those ALL-sport game-alt cells are **INCONCLUSIVE / not testable here**, not a negative finding.

## 6. Multiple testing, frozen evaluation, and blind recompute
- **Ledger:** 182 rows = 154 formal cells + 28 calibration diagnostics. Positive-ROI formal cells 18 / 154; negative-or-zero 136. Two-sided cluster-t BH q≤0.05: 84 rows, of which **78 are ROI ≤ 0 (significantly losing)** and 6 are positive-ROI; Holm≤0.05: 61 rows; one-sided BH q≤0.05: 4 rows (G01 x3 + G03 early). **Certified EDGE cells: 0.**
- **Frozen evaluator (`frozen_evaluator.py`):** 8 canonical OOS slices logged `status=discard` (0 keep / 8 discard / 0 crash; frozen multiplicity `rows_in_scope=8`, `variants_tried=8`). ROI post-fee: near lower YES hist OOS −10.26%, near lower NO hist OOS −9.14%, near YES hist OOS −13.72%, near NO hist OOS −6.80%; F3_DEC near lower YES −2.59%, near lower NO −9.95%; NCAAB extreme spread YES +4.69% (n=60, 14 dates, all-hit), inverse NO −100%.
- **Blind recompute (`blind_recompute.py`):** all 8 slices **reproduction_ok=true**, **10/10 numeric claims MATCH**, 0 DIFF, split **CLEAN** on every slice. Result labels: 7 `PROMOTE_OK` / 1 `REPRO_OK_NO_EDGE` — these are **reproduction-gate labels only**: the canonical slice sets `p_model = de-vig fair` vs `p_market = ask`, so `brier_skill_vs_market > 0` merely reflects removing vig; it is **not** a strategy ROI edge (the slices are negative-ROI except the all-hit 14-date post-hoc G01 slice, and inverse G04 is −100%). The study verdict remains **NO EDGE**.
- **Disk hygiene:** the 8 canonical prediction parquet dumps were **deleted after frozen_evaluator and blind_recompute** (not EDGE winners); sha256 hashes are recorded in `fbq_fs_20261229_2011_0159_work/canonical_sha256.txt`. Shared input parquets were not deleted.

## 7. Limitations
- Historical panel has real-vig consensus asks (fair != ask) but no bid/ask spread column; spread<=0.05 filter applied only to F3 real Kalshi quotes.
- NFL props exist only in the historical panel; F3 Dec-2026 has no NFL player-prop quotes, and NFL game lines lack settled tickers in the results.jsonl cutoff (INCONCLUSIVE data gap).
- Prior-game/rest/book-count context variants are evaluable only in historical folds; F3 Dec-2026 prop panel has no prior box log attached.
- Near-miss outcome diagnostics (|actual-line|=0.5) require actual stats; F3 alt panels only carry settled yes/no outcomes, so those diagnostics are historical-only.
- NCAAB extreme/near alt spread/total variants are single-window Dec-2026 real-Kalshi evaluations (no multi-season real-ask NCAAB alt-ladder history available), not independent season replication.
- No maker ROI/EDGE claim; taker-only with exact Kalshi ceil fee.

## 8. Next branches
- Source multi-season real-ask NCAAB alt spread/total ladder history to test extreme-alt high-prob asks out-of-window.
- Log F3 prior box/role features for prop alt rungs to test the near-miss prior-game context variants on real Kalshi asks.
- Test ladder curvature with simultaneous multi-rung price constraints when depth/size fields are available.

## 9. Artifacts and reproducibility
- Report: `research/freebuff_runs/FBQ-FS-20261229-2011-0159_prop_markets_alt_lines.md` (this file)
- Compact JSON: `research/freebuff_runs/FBQ-FS-20261229-2011-0159_prop_markets_alt_lines.json`
- Ledger: `research/freebuff_runs/FBQ-FS-20261229-2011-0159_multiple_testing_ledger.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_2011_0159_work/` (`results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `near_miss_diagnostics.csv`, `leakage_checks.json`, `frozen_eval_summary.csv`, `multiple_testing_frozen.json`, `canonical_sha256.txt`, `evals/`, `inputs/`, `agent37_out/`)
- Scripts: `research/freebuff_runs/fbq_fs_20261229_2011_0159_prep.py`, `fbq_fs_20261229_2011_0159_compute.py`, `fbq_fs_20261229_2011_0159_log_eval.py`, `fbq_fs_20261229_2011_0159_finalize.py`
- Agent37 compute command:
  `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_2011_0159_compute.py --input research/freebuff_runs/fbq_fs_20261229_2011_0159_work/inputs --pip numpy --pip pandas --pip scipy --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_2011_0159_work/agent37_out`
- Note: `MASTER_FINDINGS.md` was not modified (no-overwrite guard on git-tracked shared reports); this report and `experiment_log.jsonl` records are the study outputs.
