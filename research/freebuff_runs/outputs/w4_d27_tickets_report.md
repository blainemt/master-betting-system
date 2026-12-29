# W4-D27 — 3/5/8/12-leg 85%+ / 90%+ Pregame Ticket Optimizer (with negative-correlation cross-game variant and actual RFQ fill audit)

Research only. No bets, no live/model changes, no external messages, no git commit/push. Read-only inputs; new files only inside `research/freebuff_runs/`. Hard date cutoff `slate_date <= 2026-12-26` (all joins use America/New_York ET game dates). Generated: 2026-12-27T21:59:30.399969+00:00

## Verdict — no actionable rule made money out-of-sample

**EDGE=False. No 3/5/8/12-leg pregame ticket rule made money out-of-sample on real Kalshi asks. No deployable rule exists; no paper test is proposed.**

- **All 64 predeclared ticket configurations (8 pools × 8 leg counts 1/2/3/5/8/12/16/20) lost money on the out-of-sample test window (2026-12-13..2026-12-25) after exact Kalshi taker fees**, both with the DISC-002 empirical RFQ haircut and **even with 0% haircut** (`all_negative_no_haircut=True`).
- **Best 3/5/8/12-leg configuration:** `negcorr_trainpos_85` k=5: OOS ticket hit 65.7%, avg product ask 0.640, ROI **-0.7% no haircut**, **-14.4% after DISC-002 haircut** (-20.5% after FBQ-WIN85 curve), $-0.36 P&L per $2.50 ticket, max drawdown $731 on 5000 staked, break-even RFQ haircut -0.7%, date-cluster t=-2.80. Still negative.
- **Best configuration including singles/reference sizes:** `unfilt_85` k=1 (single leg): OOS hit 92.8%, avg ask 0.928, ROI **-1.1%**; singles have no RFQ haircut. Larger tickets are worse at every pool.
- **85%+ vs 90%+:** unfiltered 85%+ (`unfilt_85`, single-leg test ROI -1.1%) and 90%+ (`unfilt_90`, -2.0%) both lose at every leg count; the 96c-cap sensitivity pools also lose at every size. Train-selected 85%+ and 90%+ pools did not generalize: test single-leg ROI -0.5% (`trainpos_85`) and -3.0% (`trainpos_90`).
- **Negative-correlation cross-game variant:** reduces losses versus random sampling in the train-selected pools (e.g., `negcorr_trainpos_85` k=5 ROI -14.4% vs -18.6%; k=8 -18.6% vs -31.0%; `negcorr_trainpos_90` k=12 -29.5% vs -39.4%) but **never turns positive** and never clears break-even even at 0% haircut.
- **Break-even RFQ haircut is negative for every configuration** (best is about -0.5% to -2.2% at singles; all 3/5/8/12 are worse), so no empirical haircut curve can rescue these pools.
- **Actual RFQ fills (separate from estimates):** the tiny actual 3/5/8/12-leg fill sample (n=7 matched combos, median 8 legs, median all-in fill/fair 0.929) went 0/7 (-$2.50 per $2.50 ticket). Actual 2-19-leg fills (n=55) had median fill/fair 0.834 (haircut 16.6%) vs DISC-002 0.862 (13.8%); larger actual combos had much larger haircuts (overall median fill/fair 0.590). Actual fills confirm losses; the small-k actual sample is too small to estimate a curve.
- **No positive ticket variant is BH-significant; all ticket configurations are negative.** Three single-leg 96-99c test cells are positive with global BH q<=0.01: `NBA KXNBAPTS NO 96-99` (n=86, ask 0.977, hit 100%, ROI +1.3%, q=0.001), `NBA KXNBAAST YES 96-99` (n=27, ask 0.979, hit 100%, ROI +1.2%, q=0.0001), and `NCAAB KXNCAAMBGAME YES 96-99` (n=48, ask 0.983, hit 100%, ROI +0.7%, q=0.0005, the only one of the three that was train-selected). These are all-hit, zero-failure single-leg samples with tiny margins (one miss makes them negative) and cluster t inflated by zero failures; they are not 3/5/8/12-leg ticket rules, and the ticket pool containing the train-selected one still loses OOS (`trainpos_90` single-leg -3.0%, k=3 -24.4%). Treat only as forward-shadow single-leg observations, not deployable.

## 1. Strongest counterargument first

- **Only 20 ET dates (Dec 3-25, 2026) of real Kalshi quotes exist locally; train/test is 10/10 dates.** The results are one-month estimates. However, all configurations lose **before** any RFQ haircut (0% haircut) and the best break-even haircut is negative, so the conclusion does not depend on the haircut curve or on the short window being unlucky at a small margin: the pools are priced above realized hit rates by several points.
- **Train-only leg selection failed out-of-sample.** The 11 train-positive 85%+ cells and 5 train-positive 90%+ cells had negative test single-leg ROI on aggregate (`trainpos_85` -0.5%, `trainpos_90` -3.0%). Small train cells with 100% hits (NCAAB spread/game YES 90-96) regressed to negative OOS (`test_n=94` ROI -4.8% for NCAAB spread YES 90-96). This is the same overfitting failure seen in prior studies.
- **High-price legs carry vig and favourite-longshot overpricing.** The F3 90-99c band hits 93.6% at mean ask 94.8% -> already -2.0% at single-leg level after fees; multiplying 3-12 such legs multiplies negative EV before adding the RFQ haircut. 96-99c legs have 97.4% hit but mean ask 98.05%, also negative.
- **Actual RFQ fill data are mostly long tickets.** The 3/5/8/12 actual-fill sample is n=7; the actual-fill curve is dominated by 10-60-leg combos. No reliable actual small-k haircut estimate is available locally, so small-ticket PRICES in the main tables are **estimated** from leg asks × empirical curve and are labelled as such. The loss conclusion holds before haircut, so the lack of small-k actual fills is not hiding a positive edge.

## 2. Data audit and guardrails

- **Real Kalshi F3 panel (primary):** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame snapshot per ticker+side (min `minutes_to_tip`, dedupe repeated snapshots), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; `game_start_utc` converted to `America/New_York` ET `slate_date` before joins; settled from `research/forward_tracker/results.jsonl`; cutoff `slate_date <= 2026-12-26`. Settled side-legs **61,911** / unique tickers **30,964** / **20 ET dates** (2026-12-03..2026-12-25); sports NBA 28,499, NCAAB 29,166, NHL 4,246. This clears the multi-date guardrail (20 dates >= 15; 61,911 settled side-legs >= 23k).
- **85%+ band (ask 0.85<a<=0.99, spread<=0.05):** 15,104 legs / 20 dates / 923 games; mean ask 0.9243, hit 0.9157. Bands: 85-90c 5,346 (hit .8784), 90-96c 6,729 (hit .9192), 96-99c 3,029 (hit .9736).
- **90%+ band (ask 0.90<a<=0.99, spread<=0.05):** 9,758 legs / 20 dates / 909 games; mean ask 0.9479, hit 0.9361.
- **Chronological split:** train 2026-12-03..2026-12-12 (10 dates, 7,924 legs), test 2026-12-13..2026-12-25 (10 dates, 7,180 legs). No same-game train/test overlap was allowed in ticket selection.
- **Secondary real-Kalshi panel (labelled secondary, not used for primary claims):** `legs_all.jsonl` 2,847 legs (NBA 2,236, NHL 448, NFL 163), `kalshi_combo_legs.parquet` 4,881 legs (NBA 3,285, NHL 747, NCAAB 436, NFL 368, NCAAF 45), `fs_parlay_forward_legs.parquet` 23,111 legs (NCAAB 19,152, NBA 3,444, NHL 515) in the same 85-99c band after dedupe. Provides the only NFL/NCAAF coverage; primary F3 has no settled NFL/NCAAF/MLB.
- **Actual RFQ fills:** 256 unique combo tickers with actual `stake`/`cost`/`max_payout` in `data/real_kalshi_combos.jsonl`; **153 usable matched combos** with complete leg `side_ask` in `kalshi_combo_legs.parquet` and game dates `2026-10-21..2026-11-29` (23 dates). Prices are actual all-in fills; the small 3/5/8/12 subset is tiny (n=7). Cross-check against `real_ticket_legs_export.csv` per-leg `fill_price`: 153 matched, median fill/fair 0.598 vs 0.590, correlation 1.000
- **Synthetic-ask ban:** `translated_main_fair` rows are not used anywhere; all prices are real Kalshi asks (F3 or actual combo/ticket records). No sportsbook/proxy ROI is claimed.
- **Maker claim:** none. All ROI uses taker asks; `maker_fill_simulator.py` was not needed because no maker-priced ROI or EDGE claim is made; `shadow_sim.parquet` remains untouched.
- **Forbidden files:** no database (`master.db`, `pm.db`, `snapshots.db`, any `-wal`/`-shm`) was opened; no recorder, live process, `:8787`, port, model, or trading API was touched; no git commit/push.

## 3. Method and predeclared variants

- **Leg selection rule (predeclared):** single-leg cell family = `sport × series × side × ask-band` where bands are 85-90, 90-96, 96-99. Select cells with **train n>=25 and train fee ROI>0** on the 10 train dates only. Pools are formed from test-date legs in selected cells (`trainpos_85` = all selected 85%+ cells; `trainpos_90` = selected cells restricted to 90%+ bands). No test-date performance is used to build pools.
- **Predeclared pools:** `unfilt_85`, `unfilt_90`, `unfilt_85_cap96`, `unfilt_90_cap96` (sensitivities capping ask at 0.96 as in prior study), `trainpos_85`, `trainpos_90`, `negcorr_trainpos_85`, `negcorr_trainpos_90`.
- **Ticket construction:** same ET slate date per ticket; **one leg per game and one leg per player/entity**; cross-game; ticket wins only if all legs hit; `B=2000` sampled tickets per (pool, leg count) on Agent37 Tier 2 (`w4_d27_tickets_ticket_sim_agent37.py`, 59 s, ~$0.0002). Leg counts: 1, 2, 3, 5, 8, 12, 16, 20. Dates with fewer than k distinct games/players cannot host k-leg tickets.
- **Negative-correlation cross-game variant:** bucket = `sport|series|side|ask-band`; per-date mean residual `hit - ask` computed on **train dates only**; Pearson correlation across train dates for buckets with >=5 legs on >=6 dates (24 buckets kept; off-diagonal min -0.841, median -0.008, max +0.840). For each ticket, after a random first leg, later legs are chosen greedily from unused games/players with minimum mean correlation to already-selected buckets. This is a genuine cross-game negative-correlation construction, trained only on earlier dates.
- **Pricing (estimated small tickets):** product ask `A = Π leg_ask`; Kalshi taker combo fee `fee = ceil(0.07*A*(1-A)*100)/100` per $1-payout contract; cost `A+fee`. Haircut convention: win pays `(1-h)` per contract. Primary curve = **DISC-002** test-bin median all-in fill/fair (`2-19 legs: h=13.84%`; `20-29: h=41.99%`); secondary = FBQ-WIN85/FBQ-836 curve (`k=3 10%, 5 20%, 8 32.24%, 12 17.27%, 16 28.38%, 20 40%`); DISC-002 pre-fee sensitivity also stored. **ROI is on fixed $2.50 ticket stake:** `roi(h)=E[win*(1-h)/(A+fee)-1]`; dollar P&L per ticket = `2.50*roi(h)`; max drawdown is sequential peak-to-trough on $2.50 per ticket ordered by ET date. Break-even haircut solves `(1-h)*E[win/(A+fee)]-1=0`.
- **Statistics:** date-clustered t-stat on per-ticket ROI (`cluster_t_date`); anchor-game-clustered t sensitivity; single-leg cells also game-clustered and date-clustered t. Two-sided t p-values, Benjamini-Hochberg q across all logged variants (and family-specific q in the ledger CSV).

## 4. Single-leg results (test = 2026-12-13..2026-12-25)

Train-selected cells (11 cells in 85%+; 5 in 90%+). Test stats:
| sport | series | side | band | n | games | dates | ask | hit | fee ROI | t date | t game | BH q (global) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | KXNBA3PT | no | 85-90 | 289 | 67 | 8 | 0.881 | 90.7% | +1.8% | 0.82 | 0.86 | 0.533 |
| NBA | KXNBA3PT | yes | 85-90 | 128 | 60 | 8 | 0.882 | 92.2% | +3.4% | 1.90 | 1.10 | 0.175 |
| NBA | KXNBAAST | yes | 85-90 | 116 | 58 | 8 | 0.884 | 87.9% | -1.6% | -0.59 | -0.44 | 0.666 |
| NBA | KXNBAPTS | yes | 90-96 | 78 | 47 | 8 | 0.925 | 88.5% | -5.4% | -2.50 | -1.44 | 0.086 |
| NBA | KXNBAREB | yes | 85-90 | 203 | 65 | 8 | 0.883 | 88.2% | -1.4% | -0.56 | -0.63 | 0.675 |
| NCAAB | KXNCAAMBGAME | yes | 90-96 | 25 | 25 | 6 | 0.934 | 88.0% | -6.8% | -1.07 | -0.95 | 0.440 |
| NCAAB | KXNCAAMBGAME | yes | 96-99 | 48 | 48 | 9 | 0.983 | 100.0% | +0.7% | 7.80 | 6.12 | 0.001 |
| NCAAB | KXNCAAMBSPREAD | yes | 85-90 | 52 | 51 | 9 | 0.879 | 94.2% | +6.0% | 2.30 | 1.62 | 0.102 |
| NCAAB | KXNCAAMBSPREAD | yes | 90-96 | 94 | 79 | 9 | 0.938 | 90.4% | -4.8% | -1.06 | -1.15 | 0.435 |
| NCAAB | KXNCAAMBSPREAD | yes | 96-99 | 112 | 71 | 8 | 0.981 | 98.2% | -0.9% | -0.90 | -0.71 | 0.501 |
| NCAAB | KXNCAAMBTOTAL | no | 85-90 | 282 | 192 | 9 | 0.884 | 88.3% | -1.3% | -0.49 | -0.46 | 0.718 |

Pool-level singles (test, k=1):
| pool | legs | games | dates | ask | hit | fee ROI | t date | t game |
|---|---|---|---|---|---|---|---|---|
| unfilt_85 | 7180 | 401 | 10 | 0.925 | 91.8% | -1.8% | -6.42 | -3.84 |
| unfilt_90 | 4654 | 389 | 10 | 0.948 | 93.9% | -2.0% | -5.45 | -4.44 |
| unfilt_85_cap96 | 5694 | 387 | 10 | 0.910 | 90.4% | -1.8% | -5.37 | -3.27 |
| unfilt_90_cap96 | 3168 | 367 | 10 | 0.933 | 92.3% | -2.2% | -4.01 | -3.62 |
| trainpos_85 | 1427 | 297 | 10 | 0.901 | 90.6% | -0.5% | -0.55 | -0.48 |
| trainpos_90 | 357 | 163 | 10 | 0.955 | 93.6% | -3.1% | -2.89 | -1.86 |

Unfiltered 85%+ test single-leg fee ROI is **-1.8%** (legs=7,180; games=401; 10 dates; ask 0.925; hit 91.8%); 90%+ is **-2.1%** (legs=4,654; ask 0.948; hit 93.9%). Train-selected pools improve slightly in-sample but lose OOS: `trainpos_85` **-0.5%**, `trainpos_90` **-3.0%**. Best individual test cells with n>=25: `NCAAB KXNCAAMBSPREAD YES 85-90` **+6.1%** (n=52, q=0.102), `NBA KXNBA3PT YES 85-90` **+3.4%** (n=128, q=0.175), and three 96-99c all-hit cells (`NBA KXNBAPTS NO 96-99` n=86 +1.3% q=0.001; `NBA KXNBAAST YES 96-99` n=27 +1.2% q=0.0001; `NCAAB KXNCAAMBGAME YES 96-99` n=48 +0.7% q=0.0005). The 96-99 cells are outside the requested 85%/90% ticket pools' usable break-even logic: one miss wipes the margin and zero-failure t-stats are inflated; only `NCAAB KXNCAAMBGAME YES 96-99` was train-selected, and its ticket pool `trainpos_90` loses OOS.

## 5. Ticket results — ESTIMATED prices (leg asks × empirical RFQ haircut)

All rows below are **estimated** ticket prices from real F3 leg asks plus the empirical haircut curve (not actual combo fills). `ROI no hc` = 0% haircut; `ROI DISC` = DISC-002 all-in haircut; `ROI BASE` = FBQ-WIN85/FBQ-836 curve. `$ P&L/tix` and `total P&L` use $2.50 stake per ticket (2,000 tickets => $5,000 staked), `DD $` is max drawdown. Break-even haircut is the h where fixed-stake ROI is 0.

**unfilt_85**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.928 | 92.8% | -1.1% | -1.1% | -1.1% | $-0.03 | $-54.4 | $+70.9 | +1.4% | -1.1% | -1.67 | - |
| 2 | 2000 | 10 | 0.867 | 86.6% | -1.5% | -15.2% | -6.5% | $-0.38 | $-757.9 | $+758.1 | +15.2% | -1.6% | -12.94 | - |
| 3 | 2000 | 10 | 0.807 | 79.1% | -3.9% | -17.2% | -13.5% | $-0.43 | $-859.2 | $+860.8 | +17.2% | -4.0% | -13.30 | - |
| 5 | 2000 | 10 | 0.692 | 68.0% | -4.2% | -17.5% | -23.4% | $-0.44 | $-874.5 | $+885.0 | +17.7% | -4.4% | -6.83 | - |
| 8 | 2000 | 9 | 0.574 | 53.0% | -10.7% | -23.1% | -39.5% | $-0.58 | $-1,153.9 | $+1,153.9 | +23.1% | -12.0% | -6.36 | - |
| 12 | 2000 | 9 | 0.433 | 38.8% | -14.8% | -26.6% | -29.5% | $-0.67 | $-1,330.3 | $+1,349.8 | +27.0% | -17.4% | -5.69 | - |
| 16 | 2000 | 8 | 0.309 | 25.1% | -23.7% | -34.3% | -45.4% | $-0.86 | $-1,714.0 | $+1,723.0 | +34.5% | -31.1% | -5.20 | - |
| 20 | 2000 | 8 | 0.231 | 18.2% | -26.8% | -57.5% | -56.1% | $-1.44 | $-2,877.4 | $+2,877.4 | +57.5% | -36.6% | -14.83 | - |

**unfilt_90**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.953 | 94.3% | -2.0% | -2.0% | -2.0% | $-0.05 | $-98.9 | $+125.0 | +2.5% | -2.0% | -2.04 | - |
| 2 | 2000 | 10 | 0.908 | 90.2% | -1.6% | -15.2% | -6.5% | $-0.38 | $-760.0 | $+760.0 | +15.2% | -1.6% | -13.36 | - |
| 3 | 2000 | 10 | 0.867 | 85.2% | -3.0% | -16.5% | -12.7% | $-0.41 | $-822.8 | $+824.4 | +16.5% | -3.1% | -10.66 | - |
| 5 | 2000 | 10 | 0.787 | 76.6% | -4.9% | -18.1% | -23.9% | $-0.45 | $-903.6 | $+907.7 | +18.2% | -5.2% | -5.85 | - |
| 8 | 2000 | 9 | 0.688 | 65.5% | -7.5% | -20.3% | -37.3% | $-0.51 | $-1,014.7 | $+1,019.7 | +20.4% | -8.1% | -4.70 | - |
| 12 | 2000 | 9 | 0.574 | 53.7% | -10.8% | -23.1% | -26.2% | $-0.58 | $-1,155.3 | $+1,159.1 | +23.2% | -12.1% | -3.49 | - |
| 16 | 2000 | 8 | 0.446 | 34.6% | -25.4% | -35.7% | -46.6% | $-0.89 | $-1,786.9 | $+1,790.6 | +35.8% | -34.1% | -5.18 | - |
| 20 | 2000 | 8 | 0.365 | 30.0% | -20.4% | -53.8% | -52.3% | $-1.35 | $-2,692.1 | $+2,694.6 | +53.9% | -25.7% | -9.47 | - |

**trainpos_85**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.906 | 89.3% | -2.5% | -2.5% | -2.5% | $-0.06 | $-127.2 | $+152.3 | +3.0% | -2.6% | -1.46 | - |
| 2 | 2000 | 10 | 0.827 | 80.5% | -4.6% | -17.8% | -9.3% | $-0.44 | $-889.0 | $+889.5 | +17.8% | -4.8% | -6.81 | - |
| 3 | 2000 | 10 | 0.747 | 72.7% | -5.1% | -18.3% | -14.6% | $-0.46 | $-913.6 | $+921.4 | +18.4% | -5.4% | -3.63 | - |
| 5 | 2000 | 10 | 0.619 | 60.6% | -5.5% | -18.6% | -24.4% | $-0.46 | $-929.8 | $+939.1 | +18.8% | -5.8% | -2.83 | - |
| 8 | 2000 | 8 | 0.443 | 36.5% | -19.9% | -31.0% | -45.7% | $-0.77 | $-1,549.5 | $+1,658.3 | +33.2% | -24.9% | -3.01 | - |
| 12 | 2000 | 8 | 0.295 | 21.1% | -30.4% | -40.0% | -42.4% | $-1.00 | $-2,001.6 | $+2,207.4 | +44.1% | -43.7% | -2.53 | - |
| 16 | 2000 | 7 | 0.190 | 14.8% | -25.0% | -35.4% | -46.3% | $-0.88 | $-1,767.9 | $+2,351.4 | +47.0% | -33.3% | -1.60 | - |
| 20 | 2000 | 6 | 0.121 | 8.1% | -34.9% | -62.2% | -61.0% | $-1.56 | $-3,112.5 | $+3,195.5 | +63.9% | -53.7% | -3.88 | - |

**trainpos_90**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.949 | 91.2% | -4.9% | -4.9% | -4.9% | $-0.12 | $-245.9 | $+273.0 | +5.5% | -5.2% | -3.02 | - |
| 2 | 2000 | 10 | 0.899 | 81.8% | -10.2% | -22.6% | -14.7% | $-0.57 | $-1,132.1 | $+1,132.1 | +22.6% | -11.4% | -7.28 | - |
| 3 | 2000 | 10 | 0.856 | 76.7% | -12.3% | -24.4% | -21.0% | $-0.61 | $-1,219.7 | $+1,219.9 | +24.4% | -14.0% | -4.87 | - |
| 5 | 2000 | 10 | 0.770 | 58.6% | -27.3% | -37.4% | -41.8% | $-0.93 | $-1,868.1 | $+1,889.4 | +37.8% | -37.6% | -4.12 | - |
| 8 | 2000 | 8 | 0.654 | 40.9% | -39.8% | -48.1% | -59.2% | $-1.20 | $-2,405.6 | $+2,517.0 | +50.3% | -66.1% | -3.79 | - |
| 12 | 2000 | 5 | 0.538 | 41.0% | -29.7% | -39.4% | -41.8% | $-0.99 | $-1,970.3 | $+2,351.1 | +47.0% | -42.2% | -1.94 | - |
| 16 | 2000 | 4 | 0.418 | 15.8% | -64.7% | -69.6% | -74.7% | $-1.74 | $-3,481.0 | $+3,481.6 | +69.6% | -183.6% | -6.85 | - |
| 20 | 2000 | 4 | 0.335 | 7.0% | -82.2% | -89.7% | -89.3% | $-2.24 | $-4,483.5 | $+4,483.5 | +89.7% | -461.6% | -14.87 | - |

**negcorr_trainpos_85**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.907 | 89.6% | -2.2% | -2.2% | -2.2% | $-0.05 | $-109.3 | $+174.8 | +3.5% | -2.2% | -0.90 | - |
| 2 | 2000 | 10 | 0.820 | 82.3% | -1.6% | -15.2% | -6.5% | $-0.38 | $-760.6 | $+761.8 | +15.2% | -1.6% | -6.77 | - |
| 3 | 2000 | 10 | 0.747 | 75.2% | -1.9% | -15.5% | -11.8% | $-0.39 | $-775.8 | $+776.2 | +15.5% | -2.0% | -4.89 | - |
| 5 | 2000 | 10 | 0.640 | 65.7% | -0.7% | -14.4% | -20.5% | $-0.36 | $-720.8 | $+731.2 | +14.6% | -0.7% | -2.80 | - |
| 8 | 2000 | 8 | 0.485 | 47.3% | -5.5% | -18.6% | -36.0% | $-0.46 | $-928.7 | $+965.8 | +19.3% | -5.8% | -3.02 | - |
| 12 | 2000 | 8 | 0.340 | 27.4% | -22.7% | -33.4% | -36.1% | $-0.83 | $-1,669.9 | $+1,878.5 | +37.6% | -29.4% | -2.11 | - |
| 16 | 2000 | 7 | 0.232 | 22.1% | -12.8% | -24.9% | -37.6% | $-0.62 | $-1,244.4 | $+1,704.5 | +34.1% | -14.7% | -1.37 | - |
| 20 | 2000 | 6 | 0.161 | 15.4% | -8.1% | -46.7% | -44.9% | $-1.17 | $-2,335.4 | $+2,672.3 | +53.4% | -8.8% | -2.14 | - |

**negcorr_trainpos_90**

| k | n tickets | dates | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | total P&L | DD $ | DD % staked | break-even h | t date | BH q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2000 | 10 | 0.949 | 91.6% | -4.5% | -4.5% | -4.5% | $-0.11 | $-227.2 | $+252.8 | +5.1% | -4.8% | -2.79 | - |
| 2 | 2000 | 10 | 0.906 | 85.2% | -7.0% | -19.9% | -11.7% | $-0.50 | $-995.0 | $+995.0 | +19.9% | -7.6% | -8.99 | - |
| 3 | 2000 | 10 | 0.860 | 80.5% | -8.2% | -20.9% | -17.4% | $-0.52 | $-1,045.4 | $+1,045.6 | +20.9% | -8.9% | -5.82 | - |
| 5 | 2000 | 10 | 0.776 | 63.7% | -21.6% | -32.4% | -37.3% | $-0.81 | $-1,622.3 | $+1,651.3 | +33.0% | -27.5% | -3.33 | - |
| 8 | 2000 | 8 | 0.667 | 46.6% | -33.9% | -43.1% | -55.2% | $-1.08 | $-2,152.8 | $+2,279.5 | +45.6% | -51.3% | -2.85 | - |
| 12 | 2000 | 5 | 0.549 | 50.2% | -18.2% | -29.5% | -32.3% | $-0.74 | $-1,475.1 | $+2,057.7 | +41.2% | -22.2% | -1.17 | - |
| 16 | 2000 | 4 | 0.444 | 29.8% | -45.6% | -53.1% | -61.0% | $-1.33 | $-2,655.8 | $+3,127.7 | +62.6% | -83.8% | -1.66 | - |
| 20 | 2000 | 4 | 0.371 | 23.5% | -52.7% | -72.6% | -71.6% | $-1.81 | $-3,628.7 | $+3,668.4 | +73.4% | -111.5% | -2.94 | - |

**96c-cap sensitivity pools (same method; all negative):**
| pool | k | avg prod ask | ticket hit | ROI no hc | ROI DISC | ROI BASE | $ P&L/tix | break-even h | t date |
|---|---|---|---|---|---|---|---|---|---|
| unfilt_85_cap96 | 1 | 0.910 | 90.2% | -1.9% | -1.9% | -1.9% | $-0.05 | -1.9% | -2.57 |
| unfilt_85_cap96 | 2 | 0.829 | 82.5% | -2.1% | -15.7% | -7.0% | $-0.39 | -2.2% | -10.82 |
| unfilt_85_cap96 | 3 | 0.753 | 70.9% | -8.3% | -21.0% | -17.5% | $-0.53 | -9.1% | -9.34 |
| unfilt_85_cap96 | 5 | 0.624 | 57.4% | -11.0% | -23.3% | -28.8% | $-0.58 | -12.4% | -5.01 |
| unfilt_85_cap96 | 8 | 0.471 | 37.8% | -23.2% | -33.8% | -47.9% | $-0.85 | -30.2% | -3.66 |
| unfilt_85_cap96 | 12 | 0.328 | 25.4% | -26.6% | -36.7% | -39.2% | $-0.92 | -36.2% | -7.74 |
| unfilt_85_cap96 | 16 | 0.227 | 18.6% | -23.8% | -34.3% | -45.4% | $-0.86 | -31.2% | -5.08 |
| unfilt_85_cap96 | 20 | 0.156 | 11.9% | -28.7% | -58.6% | -57.2% | $-1.47 | -40.2% | -10.68 |
| unfilt_90_cap96 | 1 | 0.935 | 92.8% | -1.7% | -1.7% | -1.7% | $-0.04 | -1.7% | -1.17 |
| unfilt_90_cap96 | 2 | 0.873 | 86.5% | -2.1% | -15.6% | -7.0% | $-0.39 | -2.1% | -7.84 |
| unfilt_90_cap96 | 3 | 0.814 | 80.8% | -2.8% | -16.2% | -12.5% | $-0.41 | -2.8% | -4.73 |
| unfilt_90_cap96 | 5 | 0.709 | 66.5% | -8.7% | -21.4% | -27.0% | $-0.53 | -9.6% | -5.42 |
| unfilt_90_cap96 | 8 | 0.577 | 49.2% | -17.4% | -28.8% | -44.0% | $-0.72 | -21.0% | -5.53 |
| unfilt_90_cap96 | 12 | 0.438 | 37.2% | -18.7% | -29.9% | -32.7% | $-0.75 | -22.9% | -3.30 |
| unfilt_90_cap96 | 16 | 0.333 | 24.6% | -29.6% | -39.4% | -49.6% | $-0.98 | -42.1% | -4.19 |
| unfilt_90_cap96 | 20 | 0.254 | 18.4% | -32.1% | -60.6% | -59.3% | $-1.52 | -47.4% | -7.37 |

- **Read:** every estimated pool × size is negative before haircut. The 3/5/8/12-leg best is `negcorr_trainpos_85` k=5 at **-14.4%** DISC-002 ROI (-20.5% BASE) and -0.7% before haircut. All k=3/5/8/12 break-even haircuts are negative (range about -0.7% to -66%), so no realistic RFQ haircut can make them break even.
- **Singles vs larger:** singles lose least (`unfilt_85` k=1 -1.1%; `unfilt_90` k=1 -2.0%); adding legs multiplies survival below cost and grows the haircut. At k=12, `unfilt_85` ROI DISC is -26.6% (BASE -29.5%), `trainpos_90` -39.4% (BASE -41.8%), and `unfilt_90_cap96` -29.9%. k=16/20 are worse (-34% to -90%).
- **Negative-correlation cross-game variant:** helps relative to random in the selected pools at almost every size (e.g., `negcorr_trainpos_85`: k=2 -15.2% vs -17.8%, k=5 -14.4% vs -18.6%, k=8 -18.6% vs -31.0%, k=12 -33.4% vs -40.0%; `negcorr_trainpos_90`: k=12 -29.5% vs -39.4%), but all remain clearly negative. It cannot fix a negative-EV leg pool.

## 6. Actual RFQ combo fills — ACTUAL prices, separate from estimates

Source: `data/real_kalshi_combos.jsonl` actual `stake`/`cost`/`max_payout` joined to `kalshi_combo_legs.parquet` leg `side_ask` (complete legs only), game date code <= 2026-12-26. These are **actual Kalshi RFQ fills**, not estimates. `ROI actual` = per $1 staked using actual all-in fill multiple `max_payout/stake`; `$ P&L/ticket` at $2.50. Outcome-known means all legs hit/miss (no void/unfinalized).

| leg bin | n | outcome known | median legs | median fill/fair all-in | median haircut | actual hit | ROI actual | $ P&L/tix |
|---|---|---|---|---|---|---|---|---|
| (1, 2] | 2 | 2 | 2.0 | 0.946 | 0.054 | 50.0% | -23.2% | $-0.58 |
| (2, 3] | 3 | 3 | 3.0 | 0.888 | 0.112 | 0.0% | -100.0% | $-2.50 |
| (3, 5] | 3 | 3 | 4.0 | 0.898 | 0.102 | 33.3% | +19.2% | $+0.48 |
| (5, 8] | 3 | 3 | 7.0 | 1.041 | -0.041 | 0.0% | -100.0% | $-2.50 |
| (8, 12] | 13 | 13 | 11.0 | 0.929 | 0.071 | 0.0% | -100.0% | $-2.50 |
| (12, 19] | 31 | 30 | 16.0 | 0.719 | 0.281 | 0.0% | -100.0% | $-2.50 |
| exact_k=2 | 2 | 2 | 2.0 | 0.946 | 0.054 | 50.0% | -23.2% | $-0.58 |
| exact_k=3 | 3 | 3 | 3.0 | 0.888 | 0.112 | 0.0% | -100.0% | $-2.50 |
| exact_k=8 | 1 | 1 | 8.0 | 1.041 | -0.041 | 0.0% | -100.0% | $-2.50 |
| exact_k=12 | 3 | 3 | 12.0 | 0.929 | 0.071 | 0.0% | -100.0% | $-2.50 |
| exact_k=16 | 7 | 7 | 16.0 | 0.813 | 0.187 | 0.0% | -100.0% | $-2.50 |
| exact_small_3_5_8_12 | 7 | 7 | 8.0 | 0.929 | 0.071 | 0.0% | -100.0% | $-2.50 |

- **Actual small 3/5/8/12 fills:** n=7 usable matched fills (3-leg 3, 5-leg 0, 8-leg 1, 12-leg 3), median fill/fair 0.929 (haircut 7.1%), **hit 0/7, ROI -100%, -$2.50 per $2.50 ticket**. This is too small to estimate a curve but agrees that high-price small tickets miss often enough to lose.
- **Actual fill/fair vs DISC-002 curve:** actual 2-19-leg median fill/fair **0.834** (haircut 16.6%, n=55) vs DISC-002 test 2-19 median 0.862 (13.8%); actual 20-29 0.761 vs 0.580; actual 29-39 0.436 vs 0.551; actual 49+ 0.384. Actual long combos have much larger haircuts, and actual outcomes are overwhelmingly misses (135 outcome-known combos, hit rate 3.0%). All-in fill medians include Kalshi fees.
- **Cross-check:** `real_ticket_legs_export.csv` per-leg `fill_price` product gives median fill/fair 0.598 vs 0.590 from `side_ask` (n=153/152, correlation 1.000); the fill records are consistent. `real_ticket_legs_export.csv` also has 420 tickets with complete leg fill prices, but only the 153 matched fills have actual combo-level all-in price and are used above.

## 7. Coverage and mandated sports

- Primary F3 real-Kalshi panel has settled legs only for **NBA, NCAAB, NHL**. **NFL, NCAAF and MLB have zero settled legs in F3**, so no primary claim can be made for them; this is a data gap, not a refutation. Secondary real-Kalshi panel (`combo_legs`, `legs_all`) has limited NFL (531 legs across sources) and NCAAF (45 legs) in 85-99c, but was not used for primary ROI claims because it is ticket-derived/deduped and has few dates.
- 85%+ and 90%+ were evaluated separately (`unfilt_85`/`unfilt_90`, `trainpos_85`/`trainpos_90`, `negcorr_*`), plus 96c-cap sensitivities matching the prior study band. No soccer, tennis or UFC data is included.
- **Why no edge can be claimed:** no positive out-of-sample ROI on real executable Kalshi asks at any 3/5/8/12-leg configuration, before or after fees/haircut; no BH-significant positive ticket. Per rules, winners go only to a proposed paper test — there are none.

## 8. Multiple-testing ledger and artifacts

- Formal variants logged under study `FBQ-W4-TICKETS` in `research/freebuff_runs/experiment_log.jsonl` (append-only via `frozen_evaluator.append_log`; newly appended this run: 0): **188** rows (cell variants across train/test/all splits + 64 ticket configurations). p<=0.05: 90; BH q<=0.05 (global): 73; positive with q<=0.05 and n>=25: 8 across train/test/all splits (3 on the test split: the three single-leg 96-99c all-hit cells listed above; 0 positive ticket configurations).
- Local ledger copy: `research/freebuff_runs/w4_d27_tickets_multiple_testing_ledger.csv` (all 188 rows with global and family-specific q).
- Scripts kept: `w4_d27_tickets_build_panel.py`, `w4_d27_tickets_stage1.py`, `w4_d27_tickets_ticket_sim_agent37.py`, `w4_d27_tickets_actual_rfq.py`, `w4_d27_tickets_finalize.py`. Compact outputs kept: `w4_d27_tickets_ticket_sim_results.json`, `w4_d27_tickets_actual_rfq_summary.json`, `w4_d27_tickets_results.json`, this report (`w4_d27_tickets_report.md` and identical `outputs/w4_d27_tickets_report.md`), `w4_d27_tickets_multiple_testing_ledger.csv`.
- **Disk hygiene:** intermediate panels/pools/CSV/parquet and Agent37 staging outputs were deleted after evaluation (`w4_d27_tickets_work/` removed). No raw prediction dumps remain; none belong to an EDGE winner (EDGE=False). No shared input parquets or other studies' files were touched.
- **Next step (research only):** no deployable rule. If revisited, require a forward shadow on new dates after 2026-12-26 with actual RFQ fills at 3/5/8/12 legs and real-Kalshi NFL/NCAAF/MLB coverage; current evidence says high-price leg pools lose before haircut, so do not paper-test these configurations.

