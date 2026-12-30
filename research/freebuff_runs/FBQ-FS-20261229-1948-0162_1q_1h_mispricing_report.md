# FBQ-FS-20261229-1948-0162 — 1q 1h mispricing (ALL sports): pregame team pace, quote freshness and NHL goalie context variants

**Verdict: NO DEPLOYABLE EDGE (BH hits fragile/un-certified; WATCH only).** `EDGE=False`, `DEPLOYABLE_FIX=False`.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.

## 1. Hypothesis, audit rows and new predeclared variants
- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant `NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 2322-0045, 0502-0054, 1534-0093, 1715-0117, 1749-0126, 1846-0141) tested price bands 70-97c, pooled cells, adjacent strikes, opening-line context, parity, rest, tip slot/weekend, variance-scaling ratio, team-sum basis, open share, half-split skew, team-total ratio skew, period-sum vs opener, ladder width, home/away, strike gap, market-vs-model, ladder distance, implied sigma level, rung spacing, NBA spread and NHL full-game opening context, and near-miss bands.
- **6 untested audit rows** in the family: FBQ-296 (NFL pre-kickoff), FBQ-336 (multi-stream escape), FBQ-381 (live Q3/Q4 blowout), FBQ-516 (early-period non-sqrt(t) variance scaling), FBQ-537 and SCOUT-399 (live 1H->2H). These need live in-game capture or NFL props not present in the frozen pregame period panel; out of scope. This run extends the pregame period-market branch with new pregame context variants.
- **New predeclared real-ask variants (58 cells passed the predeclared min-n filter):**
  - **R6_team_pace_ctx (29):** 85-90c early legs split by train-median pregame rolling prior-10-game team scoring total (pace) and, for team markets, own scoring average, built strictly from `team_games.parquet` rows with `et_date < slate_date` (no same-day or future games) on NBA 1H/1Q TOTAL and SPREAD, NBA 1H TEAMTOTAL, NHL 1P TOTAL/SPREAD/WINNER, both sides.
  - **R7_quote_freshness (18):** 85-90c early legs split by train-median quote age before tip (`lag_min = tip_ts - quote_ts`): fresh vs stale, on all NBA 1H/1Q and NHL 1P early markets, both sides.
  - **R8_nhl_goalie_ctx (11):** NHL 1P TOTAL/SPREAD/WINNER 85-90c legs split by train-median starter goalie prior GSAA (`goalie_pregame_flags.parquet`), short-rest starter and team b2b.
- Data limitation persists: the frozen Kalshi panel has `KXNBA1HTEAMTOTAL` (7,179 rows) but **no `KXNBA1QTEAMTOTAL` family** (0 rows); 1Q is tested via `KXNBA1QTOTAL` as the early-period proxy. This is a genuine data gap, not a silent substitution.

## 2. Data, leakage and guardrails
- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`, read-only): **79,340 raw ticker rows, 49 ET dates (2026-11-06..2026-12-26)**; 61,484 rows after bid-ask <=5c filter; 58,370 early-period two-side legs (3,676 at 85-90c).
- ET slate date derived from `tip_ts` UTC -> `America/New_York` for all legs; loader-date match share = 93.5%; no raw UTC slicing.
- Full-game context uses **opening consensus lines only** (`consensus_games.parquet`): NBA join 319/328 (97.3%); NHL join 335/335 (100.0%). Opening lines only; no closing-line information.
- New context joins (pregame): rolling team pace/offense available on 58,370/58,370 legs (100%); NHL starter goalie flags on 5,172/58,370 legs (NHL only; goalie file ends 2026-12-22, so Dec 23-26 NHL legs have no goalie context). Team pace uses only `team_games` rows with `et_date < slate_date` (last 10 games, min 3).
- Max date 2026-12-26; Nov 28-29 excluded (rows after filter = 0); `quote_ts < tip_ts` true for 100% of rows; `0 < bid <= ask < 1` true for 100% of rows; spread <=5c applied.
- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, so no maker-fill simulator claim is made).
- 3 expanding ET-date OOS folds: F1 train<=11-30 / test 12-01..12-10; F2 train<=12-10 / test 12-11..12-18; F3 train<=12-18 / test 12-19..12-26 (24 OOS ET dates total; no single-date artifact).
- All split thresholds fitted on train dates <=2026-11-30 only.

## 3. Out-of-sample results — new predeclared variants (real asks, exact taker fee)
Top new variants by OOS ROI (all 58 formal variants in the ledger):
| family | variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | game t | BH q | exact-inverse ROI | inverse hit |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nhl_goalie_ctx | NHL\|1P\|TOTAL\|85-90\|YES\|teamb2b_yes | 30 | 15 | 0.861 | 0.9333 | +7.27 | +7.20% | +1.95 | +1.35 | 0.867 | -60.94% | 0.0667 |
| team_pace_ctx | NHL\|1P\|SPREAD\|85-90\|NO\|ownoff_high | 55 | 20 | 0.875 | 0.9455 | +7.02 | +6.80% | +4.62 | +1.81 | 0.005 | -64.37% | 0.0545 |
| team_pace_ctx | NHL\|1P\|SPREAD\|85-90\|NO\|pace_high | 51 | 18 | 0.875 | 0.9216 | +4.67 | +4.14% | +0.23 | +0.85 | 0.956 | -49.43% | 0.0784 |
| quote_freshness | NBA\|1Q\|TOTAL\|85-90\|YES\|lag_stale | 36 | 20 | 0.872 | 0.9167 | +4.50 | +3.97% | +0.85 | +0.74 | 0.956 | -48.10% | 0.0833 |
| team_pace_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|ownoff_high | 91 | 23 | 0.872 | 0.9121 | +4.00 | +3.40% | -0.24 | +0.79 | 0.956 | -47.61% | 0.0879 |
| quote_freshness | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|lag_stale | 64 | 20 | 0.870 | 0.9062 | +3.58 | +2.93% | +1.79 | +1.03 | 0.867 | -44.34% | 0.0938 |
| quote_freshness | NHL\|1P\|SPREAD\|85-90\|NO\|lag_fresh | 88 | 21 | 0.874 | 0.9091 | +3.51 | +2.84% | +0.72 | +0.72 | 0.956 | -41.52% | 0.0909 |
| team_pace_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|pace_high | 40 | 19 | 0.868 | 0.9000 | +3.20 | +2.51% | +0.11 | +0.44 | 0.956 | -39.30% | 0.1000 |
| team_pace_ctx | NBA\|1H\|SPREAD\|85-90\|NO\|ownoff_high | 114 | 23 | 0.871 | 0.9035 | +3.20 | +2.50% | +1.19 | +0.46 | 0.956 | -38.34% | 0.0965 |
| team_pace_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|pace_high | 93 | 19 | 0.872 | 0.9032 | +3.13 | +2.41% | -0.14 | +0.34 | 0.956 | -42.42% | 0.0968 |
| team_pace_ctx | NBA\|1H\|TOTAL\|85-90\|NO\|pace_high | 40 | 17 | 0.869 | 0.9000 | +3.10 | +2.39% | +0.25 | -0.02 | 0.956 | -38.56% | 0.1000 |
| team_pace_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|pace_low | 172 | 23 | 0.871 | 0.9012 | +3.00 | +2.27% | -0.26 | +1.12 | 0.956 | -40.29% | 0.0988 |
| quote_freshness | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|lag_fresh | 201 | 24 | 0.872 | 0.9005 | +2.88 | +2.13% | -0.67 | +1.02 | 0.956 | -39.98% | 0.0995 |
| team_pace_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|ownoff_low | 174 | 24 | 0.871 | 0.8966 | +2.55 | +1.75% | +0.09 | +0.95 | 0.956 | -37.57% | 0.1034 |
| quote_freshness | NBA\|1H\|SPREAD\|85-90\|NO\|lag_fresh | 276 | 24 | 0.872 | 0.8949 | +2.32 | +1.49% | +0.48 | +0.25 | 0.956 | -32.54% | 0.1051 |

- **All 58 formal new variants:** mean OOS ROI **-1.70%**, 20/58 positive; **BH q<=0.05: 1 of 58**; **certified gate-pass rows: 0**.
- **BH-significant row (fragile, not certified):**
  - `NHL|1P|SPREAD|85-90|NO|ownoff_high`: OOS n=55 / 20 dates / 53 games, mean ask 0.875, hit 0.9455 (+7.02pp), ROI **+6.80%**, date t=+4.62, game t=+1.81, BH q=0.005, folds {"F1": 0.06698280972139893, "F2": 0.06666666666666665, "F3": 0.07015457788347206}, exact inverse ROI -64.37%. **Train n=36 ROI -3.22% (negative)** — it fails the train>0 certification gate; the complementary `ownoff_low` cell is OOS -10.04%. This is a median-split of the small 109-leg base cell and is treated as WATCH only, not an edge.
- Split diagnostics: R7 `lag_min` train medians were 120 min in every cell (quotes are mostly 120 min before tip), so `fresh` = 120 min and `stale` > 120 min. R6 team-pace thresholds were fitted on train legs only. R8 goalie cells lose Dec 23-26 legs because goalie flags end Dec 22.

## 4. Primary 85-90c reproduction and MA-01 benchmark (real asks, exact fee)
| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | cons. BH q | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA|1H|SPREAD|85-90|NO | 375 | 24 | 0.872 | 0.8800 | +0.82 | -0.20% | +0.64 | 0.960 | -23.04% | 0.1200 |
| NBA|1H|TEAMTOTAL|85-90|NO | 264 | 24 | 0.871 | 0.8561 | -1.45 | -2.78% | +0.69 | 0.960 | -15.03% | 0.1439 |
| NBA|1H|TEAMTOTAL|85-90|YES | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | 0.960 | -41.04% | 0.0981 |
| NBA|1H|TOTAL|85-90|NO | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | 0.960 | -22.77% | 0.1243 |
| NBA|1H|TOTAL|85-90|YES | 193 | 24 | 0.871 | 0.8705 | -0.03 | -1.16% | -0.77 | 0.960 | -19.74% | 0.1295 |
| NBA|1Q|SPREAD|85-90|NO | 280 | 24 | 0.871 | 0.8643 | -0.66 | -1.88% | +0.29 | 0.960 | -13.46% | 0.1357 |
| NBA|1Q|TOTAL|85-90|NO | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.30% | +0.11 | 0.960 | +5.96% | 0.1655 |
| NBA|1Q|TOTAL|85-90|YES | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | 0.960 | -31.73% | 0.1095 |
| NHL|1P|SPREAD|85-90|NO | 109 | 23 | 0.875 | 0.8716 | -0.37 | -1.54% | -1.30 | 0.960 | -16.52% | 0.1284 |
| NHL|1P|TOTAL|85-90|YES | 118 | 23 | 0.859 | 0.8051 | -5.35 | -7.31% | -1.16 | 0.960 | +13.30% | 0.1949 |
- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates, mean ask 0.8714, hit 0.9019 (+3.05pp), ROI **+2.32%**, date t=-0.55, exact inverse ROI -41.04% (inverse hit 0.0981). Reproduces prior runs; not certified.

## 5. Near-miss lines, exact inverse side and walk-forward selector
- **Boundary near-miss reproduction** (bands 80-85, 82-85, 90-92, 92-95 across all early markets/sides): 27 cells; mean OOS ROI **-1.15%** (9/27 positive); mean exact-inverse OOS ROI **-25.02%**.
Top near-miss cells:
| variant | n_oos | dates | mean ask | hit | hit−ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NHL\|1P\|TOTAL\|80-85\|YES\|nearmiss_boundary | 58 | 20 | 0.833 | 0.9138 | +8.09 | +8.21% | +0.79 | -56.75% | 0.0862 |
| NBA\|1H\|TOTAL\|90-92\|YES\|nearmiss_boundary | 90 | 21 | 0.905 | 0.9444 | +3.90 | +3.17% | -0.06 | -55.95% | 0.0556 |
| NBA\|1H\|TEAMTOTAL\|92-95\|YES\|nearmiss_boundary | 99 | 20 | 0.928 | 0.9596 | +3.14 | +2.28% | +0.37 | -62.83% | 0.0404 |
| NBA\|1Q\|TOTAL\|90-92\|NO\|nearmiss_boundary | 73 | 21 | 0.905 | 0.9315 | +2.68 | +1.84% | +2.38 | -45.36% | 0.0685 |
| NBA\|1H\|TEAMTOTAL\|90-92\|YES\|nearmiss_boundary | 111 | 23 | 0.904 | 0.9279 | +2.37 | +1.50% | -0.53 | -44.48% | 0.0721 |
| NBA\|1H\|TOTAL\|92-95\|YES\|nearmiss_boundary | 174 | 24 | 0.930 | 0.9540 | +2.38 | +1.47% | -0.56 | -55.51% | 0.0460 |
- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is negative in nearly every cell because it pays the spread plus a second taker fee plus fee drag; any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.
- **Strict walk-forward train-only top-8 near-miss selector on the boundary grid:**
  - F1: n=295 (9 dates), OOS ROI -2.44% (t=+0.41), exact-inverse ROI -19.91%.
  - F2: n=387 (8 dates), OOS ROI +0.59% (t=+1.23), exact-inverse ROI -31.54%.
  - F3: n=383 (7 dates), OOS ROI -5.83% (t=-0.88), exact-inverse ROI +1.67%.
  Train-selected cells were negative/flat in 2 of 3 folds, confirming the hindsight-selection trap.

## 6. Calibration (OOS pooled early legs, exact ask/bid)
| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | 70-75 | 429 | 0.719 | 0.7529 | +3.35 | +1.83% | 0.1876 |
| YES | 75-80 | 421 | 0.771 | 0.8029 | +3.17 | +1.48% | 0.1590 |
| YES | 80-85 | 541 | 0.823 | 0.8336 | +1.09 | -0.50% | 0.1386 |
| YES | 85-87 | 312 | 0.854 | 0.8590 | +0.47 | -0.61% | 0.1209 |
| YES | 87-90 | 401 | 0.880 | 0.8878 | +0.76 | -0.27% | 0.0995 |
| YES | 90-93 | 410 | 0.910 | 0.9220 | +1.20 | +0.21% | 0.0723 |
| YES | 93-95 | 257 | 0.935 | 0.9533 | +1.81 | +0.85% | 0.0450 |
| NO | 70-75 | 1104 | 0.720 | 0.6920 | -2.77 | -6.45% | 0.2130 |
| NO | 75-80 | 1063 | 0.769 | 0.7526 | -1.68 | -4.66% | 0.1863 |
| NO | 80-85 | 1109 | 0.821 | 0.8088 | -1.26 | -3.36% | 0.1551 |
| NO | 85-87 | 501 | 0.855 | 0.8523 | -0.30 | -1.50% | 0.1257 |
| NO | 87-90 | 857 | 0.881 | 0.8740 | -0.67 | -1.87% | 0.1100 |
| NO | 90-93 | 1389 | 0.915 | 0.9078 | -0.76 | -1.90% | 0.0836 |
| NO | 93-95 | 368 | 0.940 | 0.9321 | -0.79 | -1.89% | 0.0634 |

YES legs show small positive hit-minus-price gaps in some bands but turn negative after fees/spread; NO legs are negative across every band (fee/spread drag).

## 7. Leakage and validation checks
- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`).
- [x] ET slate dates derived from `tip_ts` UTC -> `America/New_York`; no raw UTC slicing.
- [x] All rows satisfy `quote_ts < tip_ts` (True) and `0 < bid <= ask < 1` (True); spread <=5c applied.
- [x] Max date 2026-12-26; Nov 28-29 rows = 0; no future fitting data.
- [x] Full-game context uses opening consensus lines only; no closing lines enter selection.
- [x] Rolling team pace uses only strictly prior `et_date` rows (`et_date < slate_date`); goalie flags are pregame.
- [x] All split thresholds and selector rankings fitted on train dates <=2026-11-30 only.
- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks.
- [x] No maker-priced ROI/EDGE claim (taker fee only; maker adverse-selection simulator not claimed).
- [x] Every tested variant is listed in the ledger; primary BH over the 58 new formal variants and conservative BH over all 98 ledger rows both show 1 hit(s) at q<=0.05.
- [x] No-overwrite guard checked: all target output paths absent/untracked in git before write; prior 1q/1h reports and ledgers were not modified.
- [x] Disk hygiene: no raw prediction CSV/parquet dumps were created; copied Agent37 input bundle removed; only compact JSON, ledger CSV, report MD, study/build scripts, and Agent37 logs remain.

## 8. Compute
- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB), batch `f54093d4eebb41c5a6730653371d27e7`, job 60.318 s, runtime 96.497 s, estimated cost $0.000636; local Python only formatted this report.
- Multiple-testing ledger: 98 rows = 58 formal new variants (R6-R8) + 10 base 85-90 reproduction cells + 27 boundary near-miss reproduction cells + 3 walk-forward selector folds.

## 9. Disposition and files
- **Disposition**: No variant promoted. Read-only research artifact. Keep MA-01 (`NBA 1H TEAMTOTAL YES 85-90c`) as WATCH forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the full grid; never quote full-sample ROI without OOS folds and the exact-inverse side. The single BH-hit (`NHL 1P SPREAD NO ownoff_high`) has negative train ROI and small n, so it stays WATCH only. This run adds no certified evidence to change the family verdict.
- `research/freebuff_runs/FBQ-FS-20261229-1948-0162_1q_1h_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1948-0162_1q_1h_mispricing_results.json` (consolidated results)
- `research/freebuff_runs/FBQ-FS-20261229-1948-0162_1q_1h_mispricing_multiple_testing_ledger.csv` (all 98 variants)
- `research/freebuff_runs/fbq_fs_20261229_1948_0162_work/` (study script, report builder, Agent37 outputs/run log)
