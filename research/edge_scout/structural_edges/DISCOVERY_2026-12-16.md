# Structural-edge discovery pass — Dec 16-17 2026 (Edge Scout)

Trigger: Blaine via Grok Bot, Dec 16 11:46-11:47 PM PT: "Try much much harder to find an edge please" / "You really need to figure this out." Pregame closing-taker GBDT tweaks keep losing to taker fees and RFQ haircuts, so this pass looks only at **structural** edges that could beat Kalshi execution.

Rules followed: no live DBs opened (master.db, snapshots.db, odds_hist.db, pm.db), no recursive search of data/, public keyless Kalshi market-data GETs only (no auth, no orders, no RFQs). Every number below comes from a file in this folder or a named study report. **Full multi-season walk-forward (commit 42b3c3af5) is the primary gate.** Everything measured live tonight is a *secondary* sanity check or a baseline. None of it is a verdict.

## 0. Fee schedule (verified tonight)
- Kalshi fee schedule PDF (kalshi.com/docs/kalshi-fee-schedule.pdf, fetched Dec 16): taker fee = round up(0.07 x C x P x (1-P)). Resting orders pay **no fee unless the series is listed under "Maker Fees"**. Listed series pay round up(0.0175 x C x P x (1-P)). The PDF rounds fee + position cost up to a centicent. `frozen_evaluator.py` rounds per order up to a whole cent, which is conservative for 1-contract orders.
- Live `GET /series/{s}` fee_type, Dec 16 11:50 PM PT (`kalshi_live_scan_20261216_2355.json`):
  - **quadratic (0% maker):** every player-prop series (KXNBAPTS/REB/AST/3PT/PRA, KXNFLRECYDS/RSHYDS/PASSYDS/REC/TD), every period series (KXNBA1H, KXNBA1Q, KXNBA1HSPREAD, KXNBA1HTOTAL, KXNHL1P, KXNFL1H, KXNCAAMB1H), KXNBATEAMTOTAL, KXNHLSPREAD, KXNHLTOTAL, and all 326 series' fee metadata pulled from the event sample (Elections, Economics, Entertainment, Weather, etc.).
  - **quadratic_with_maker_fees (0.0175):** KXNBAGAME/SPREAD/TOTAL, KXNHLGAME, KXNFLGAME/SPREAD/TOTAL, KXNCAAMBGAME/SPREAD/TOTAL.

## 1. Audit: what already exists or is queued, by pillar
| Pillar | Already done | Already queued (status Dec 17 ~12:10 AM PT) | Gap this pass fills |
|---|---|---|---|
| 1 Maker / resting limit | FBQ-022 NO EDGE (205 cells, 0 BH survivors; NBA M1 Kalshi-fee proxy -0.80% [-3.07, +1.44]). E2 combo maker cut failed its prereg confirm | FBQ-034 (running_opencode): fee drag by price band on **our own** real-ask legs, with fills assumed | No study measured what the resting side actually earns on the exchange tape (fill-conditional, adverse selection) → **ESS-001** |
| 2 Sharp vs Kalshi lag / period markets | E3 (Line Movement Watcher): no visible Kalshi lag at a 7-21 min cadence. Stale-window net edge IS -1.1c (n=224), OOS -1.6c (n=48), CIs below 0. T9 NBA 1Q total NO: in-sample +7.43pp, forward -8.57 | FBQ-019 (running): open vs close vs live regimes. GH-003: cross-era under-bias | No study of period markets (1Q/1H/1P) vs a sharp-derived fair, or of maker quotes inside their wide spreads → **ESS-002** |
| 3 Breeden-Litzenberger ladders | FBQ-023: binary baseline has 3.83% NBA / 2.05% NHL adjacent-rung violations, and ZINB removes them | **XRES-007** covers BL bin distributions and monotonicity on real asks | No new brief. Live baseline below goes to XRES-007 |
| 4 Combine proven signals, no RFQ | FBQ-011 NO CERTIFIED EDGE (under edge real: NBA 2023-24 +1.94pp, NHL 2025-26 +3.77pp; always-under fee ROI -2.34% to -9.52%). FBQ-013 EDGE conditional (NBA pts x 3PM over +21.9% [17.9, 26.1] at proxy, no haircut; blocked because no 2-3 leg RFQ fill was ever observed). FBQ-023 DEPLOYABLE FIX (ZINB reb Brier -0.00081 [-0.00104, -0.00059]; Dec NBA 3PT real asks ROI -0.5% [-4.6, +2.4], n=89). Exp 231: Veto-B kept minus vetoed +4.49c [0.39, 8.42] on real asks Dec 3-16 (TOO SHORT, 12 days) | FBQ-031 (proxy→real-ask transfer gap), FBQ-033, XRES-006, XRES-008, FBQ-026 copulas | Nothing yet stacks all four signals or uses fixed-payout (Dabble) slips in place of RFQ → **ESS-003** |

Note: FBQ-023 is listed as "queued" in queue.json, but its report and artifacts exist (`fbq023_quantile_distribution_models.md`, verdict DEPLOYABLE FIX).

## 1b. Parallel run found while committing (Grok Bot, commit 0b1543fa1, Dec 17 12:12 AM PT)
research/edge_breakthrough_dec16/BREAKTHROUGH_REPORT.md ran in parallel and overlaps Pillars 1 and 2:
- Its verdict: "none of the 5 avenues has a real, verified, positive-EV Kalshi edge." Maker cells that looked hugely positive at 100% fill (e.g. NBA period SPREAD YES <=10c +115.7% [+78.2, +157.8], n=3,747) **fell apart on real Kalshi trade prints because of adverse selection**. Fill rate before tip was 0% in every cell, because the snapshots sit at tip.
- It also says Pillar 2's sharp-vs-Kalshi test is **impossible on current disk data**: odds_hist.db ends Oct 21 2026 (NHL) / Apr 2026 (NBA), there are 0 matched forward NHL legs, and Odds API access was lost Dec 8. ESS-002's step-0 inventory will most likely end in NO DATA.
- How it fits with section 2 Pillar 1b: our aggregate tape result (maker +1.86c, all from longshot takers) is consistent with its finding that conditional maker cells do not survive real fills. ESS-001 must split pre-tip from in-game prints and per-cell fill-conditional returns. "Pre-tip passive quoting with cancel-at-tip", the report's cheapest remaining lever, is exactly what the trade tape can test, because prints carry timestamps relative to occurrence time.
- Queue note: a worker already claimed the ESS-001 prompt (it is in queue/launched/), though queue.json still shows it as queued.

## 2. Empirical findings (exact numbers)

### Pillar 1a — live spreads and what a maker saves (snapshot Dec 16 2026 11:50 PM PT; `kalshi_live_scan_20261216_2355_analysis.json`)
"Saving" = (ask + taker fee at ask) - (bid + maker fee at bid), per contract, at the raw fee formula, median over two-sided markets. That is what a **filled** resting bid saves versus lifting the ask. It ignores whether the bid fills and what you are adversely selected into.

| Series | open | med spread | <=1c | >=5c | maker saving med (c) | % of taker cost | fee_type |
|---|---|---|---|---|---|---|---|
| KXNBAPTS | 133 | 1.0c | 63.9% | 7.5% | 2.63 | 7.85% | quadratic |
| KXNBAREB | 149 | 2.0c | 32.2% | 11.4% | 3.52 | 7.88% | quadratic |
| KXNBAAST | 115 | 2.0c | 38.4% | 4.5% | 3.30 | 9.11% | quadratic |
| KXNBA3PT | 161 | 2.0c | 23.1% | 19.4% | 3.52 | 14.54% | quadratic |
| KXNBAPRA | 96 | 2.0c | 41.7% | 6.2% | 3.31 | 7.46% | quadratic |
| KXNFLRECYDS | 1517 | 4.0c | 7.7% | 42.0% | 5.46 | 17.17% | quadratic |
| KXNFLRSHYDS | 628 | 4.0c | 14.7% | 33.8% | 4.69 | 17.38% | quadratic |
| KXNFLTD | 615 | 2.0c | 34.7% | 12.2% | 2.84 | 31.54% | quadratic |
| KXNBA1H | 45 | **12.0c** | 6.7% | 73.3% | 12.79 | 36.07% | quadratic |
| KXNBA1Q | 45 | **13.0c** | 11.1% | 80.0% | 13.84 | 33.62% | quadratic |
| KXNHL1P | 48 | 5.5c | 31.2% | 50.0% | 6.98 | 18.91% | quadratic |
| KXNCAAMB1H | 63 | 6.0c | 0% | 65.0% | 6.46 | 35.19% | quadratic |
| KXNBASPREAD | 99 | 1.0c | 73.7% | 0% | 2.19 | 9.39% | maker fees |
| KXNFLSPREAD | 407 | 1.0c | 66.6% | 0% | 2.25 | 8.76% | maker fees |
| KXNCAAMBTOTAL | 215 | 5.0c | 2.8% | 69.3% | 6.16 | 11.36% | maker fees |

No NHL player-prop markets were open (KXNHLPTS/GOAL/AST = 0). By category (event sample, first 25 pages = 5,000 events, Elections-heavy): Economics median spread 10c (87% >= 5c), Entertainment 5c (58% >= 5c), Climate and Weather 1c (n=22 markets only, too few). Full table in the JSON.

### Pillar 1b — realized maker vs taker return on the settled public trade tape (`maker_taker_trades_20261217_0012.jsonl`, summary `maker_taker_trades_partial_summary.json`)
Sample: 25 settled markets per series (deterministic hash sample), 8 series, 242,714 prints. Each print's maker is the opposite of `taker_side`. Returns are contract-weighted, with a market-clustered bootstrap 95% CI. **Secondary only.** The windows are short and recent: props closed Dec 15-17, tennis Dec 3-16, NBA/NHL game lines Oct 10-Dec 14, NYC weather Oct 13-Dec 13. A few large markets dominate the contract weights.

| Series | prints | mkts | contracts | taker gross c/ct | taker net c/ct | maker net c/ct [95% CI] |
|---|---|---|---|---|---|---|
| KXNBAGAME (maker fee) | 73,354 | 25 | 17,738,238 | -1.37 | -1.64 | +1.31 [+0.59, +2.10] |
| KXNHLGAME (maker fee) | 66,398 | 24 | 6,637,470 | -3.56 | -4.57 | +3.31 [-3.64, +10.59] |
| KXATPCHALLENGERMATCH | 56,110 | 25 | 6,609,300 | -1.44 | -2.32 | +1.44 [-3.54, +6.90] |
| KXHIGHNY (weather) | 33,547 | 25 | 804,868 | -1.73 | -2.27 | +1.73 [-0.73, +3.75] |
| KXNBA1Q | 6,415 | 25 | 526,266 | -8.64 | -9.76 | +8.64 [-6.82, +21.34] |
| KXNBA3PT | 1,852 | 25 | 132,686 | -2.76 | -3.66 | +2.76 [-8.10, +15.53] |
| KXNBAPTS | 3,437 | 25 | 334,976 | -0.51 | -1.42 | +0.51 [-11.80, +14.06] |
| KXNBAREB | 1,601 | 25 | 60,172 | -0.15 | -0.96 | +0.15 [-5.71, +6.61] |
| **ALL** | 242,714 | 199 | 32,843,976 | -1.95 | -2.52 | **+1.86 [+0.10, +3.87]** |
| ALL, taker price < 0.50 | 128,791 | 192 | 18,880,578 | -6.91 | -7.43 | +6.82 [+4.73, +9.06] |
| ALL, taker price 0.50-0.80 | 49,814 | 132 | 3,434,578 | +5.80 | +4.20 | -6.04 [-19.31, +6.03] |
| ALL, taker price >= 0.80 | 64,109 | 197 | 10,528,820 | +4.41 | +4.09 | -4.45 [-5.56, -3.35] |

Read:
- In every series the maker's point estimate is above the taker's. Gross taker return is negative in all 8. Pooled maker net is +1.86c per contract with a CI that just clears 0. This points the same way as Becker 2026, but the sample is small and recent.
- The whole maker advantage comes from **takers buying longshots** (taker price < 0.50: maker +6.82c [+4.73, +9.06]). Takers who bought **favourites at >= 0.80 made +4.09c net** (maker -4.45c [-5.56, -3.35]). So a blanket resting-bid policy is adversely selected on the favourite side. The structural edge, if real, is to **rest as the seller of longshots / buyer of favourites**, which is also the side Blaine's 80%+ safe-leg style already wants.
- Caveat: the favourite-taker result conflicts with RANKED.md (pregame mids calibrated; favourites at ask + fee lose 0-3c on n > 1,000 per bucket). Contract weighting by a few whale markets may explain it. ESS-001 must settle this on full seasons, by market-clustered and per-market-equal weighting.

### Pillar 2 — sharp vs Kalshi, period markets
- No multi-season period-market data exists in non-DB research files. `fs_parlay_legs.parquet` (949,971 legs, 2023-09-07..2026-04-16) holds only NBA pts/reb/ast/tpm, NFL rec yds/receptions/rush yds, NHL points/SOG, and NCAAB moneyline/spread/total, with no 1Q/1H/1P markets. `fs_parlay_forward_legs.parquet` (59,814 legs, Oct 13-Dec 16 2026) has Kalshi asks for NBA 7,280, NCAAB 51,051 and NHL 1,483 legs. I ran no historical Pillar 2 backtest because I did not open odds_hist.db (out of bounds for me). ESS-002 starts with a read-only inventory step and returns NO DATA plus a capture spec if the history is missing.
- Live structure (from 1a): period markets are Kalshi's widest sports books (NBA 1H 12c, 1Q 13c, NCAAMB 1H 6c, NHL 1P 5.5c medians), with 0% maker fees. On the tape, NBA 1Q takers lost -9.76c per contract net (25 markets, maker CI [-6.82, +21.34], so not significant).
- Prior lag result stands: E3 found no visible lag at the current cadence. Net stale-window edge was negative (IS -1.1c, OOS -1.6c).

### Pillar 3 — live prop-ladder monotonicity / Breeden-Litzenberger (same snapshot)
- 688 ladders, 3,789 rungs, 3,101 adjacent strike pairs across NBA PTS/REB/AST/3PT/PRA and NFL REC/RECYDS/RSHYDS/PASSYDS/TD. 3,047 pairs were checkable (both sides quoted).
- **Hard no-arbitrage violations (YES ask at the lower strike + NO ask at the higher strike < $1): 0 of 3,047.** Executable bin upper bound (ask_k - bid_{k+1}) < 0: **0**. Mid-implied negative bins: **11** (8 KXNFLRECYDS, 2 RSHYDS, 1 PASSYDS). Ask inversions (higher strike asks more): **17**. Bid inversions: **3**.
- Median mid-implied bin probability per adjacent strike: NBA 0.18-0.25, NFL yards 0.075-0.11. Median executable cost to buy a bin (ask_k - bid_{k+1}): NBA 0.22-0.275, NFL yards 0.11-0.14. So buying a bin costs about 2-4c more than its mid-implied price.
- Conclusion: the ladders hold together at the touch, and there is no riskless ladder arbitrage. The only possible BL value is a model-vs-ladder bin disagreement, which XRES-007 already tests. The 3.83%/2.05% violations in FBQ-023 were in a **derived binary model**, not in Kalshi quotes. No new brief.

### Pillar 4 — stacked signals, descriptive single-season check (`pillar4_stack_check.json`)
Source: `fbq023_nba_2025_26_tail_predictions.parquet` (93,901 rows, 428 games, 2025-10-21..2026-04-12). Price = derived market alt probability p_market, a **proxy and not a Kalshi ask**. The rules were fixed before running, nothing was tuned, CIs are game-clustered (B=1000). Single season, so this is **not a gate**.

| Rule | n | games | hit | mean p | taker ROI [CI] | 0%-maker ROI [CI] | taker H1 / H2 |
|---|---|---|---|---|---|---|---|
| all rows | 93,901 | 428 | .8897 | .8957 | -1.37% [-1.72, -1.02] | -0.67% [-1.02, -0.33] | -1.23 / -1.51 |
| NO side only (FBQ-011 under analogue) | 62,223 | 428 | .8878 | .9019 | -2.21% [-2.67, -1.76] | -1.56% [-2.02, -1.10] | -2.04 / -2.39 |
| NO + ZINB agrees (p_zinb > p_market) | 20,089 | 428 | .8938 | .8825 | +0.47% [-0.27, +1.23] | **+1.27% [+0.52, +2.04]** | +0.71 / +0.21 |
| NO + ZINB agree + Exp231-style veto (gap < 3pp) | 16,033 | 428 | .8955 | .8907 | -0.20% [-0.98, +0.57] | +0.54% [-0.24, +1.31] | -0.11 / -0.30 |
| NO + ZINB gap >= 3pp (the vetoed rows) | 4,056 | 418 | .8871 | .8504 | **+3.24% [+1.51, +4.62]** | +4.31% [+2.57, +5.71] | +3.93 / +2.43 |

Read: at proxy prices the **veto points the wrong way**. The large-disagreement rows are the positive ones, the opposite of Exp 231 on real Dec asks (vetoed legs -3.89c to -6.26c). That is the FBQ-031 proxy-to-real transfer gap, seen directly. The stack clears 0 only with 0% maker execution (+1.27%) at proxy prices. ESS-003 must test it on full-season folds with real-price transfer.

## 3. Newly queued strict briefs (all `validate_queue_brief.py --strict` PASS; registered via `queue_lock.py`; queue check canonical, 63 items, no duplicate ids)
| ID | File | Hypothesis | Primary design | Gate |
|---|---|---|---|---|
| ESS-001 | research/freebuff_runs/queue/ESS-001_kalshi_maker_trade_tape_structural.txt | Resting-side (maker) return on the Kalshi trade tape is positive and pre-selectable by series x price band x time-to-close x side, net of adverse selection | Season folds on settled-market close date (2023-24→2024-25→2025-26→2026-27 YTD; quarter folds for newer series, labeled), zero event overlap, policy chosen on train only | Pooled OOS maker return CI-low > 0, every fold positive, n >= 500 prints and >= 50 events per fold, BH q <= 0.05, blind_recompute PROMOTE_OK |
| ESS-002 | research/freebuff_runs/queue/ESS-002_period_markets_vs_sharp_fair.txt | Sharp-derived period fair beats Kalshi 1Q/1H/1P prices, and maker quotes inside 5-13c spreads pay | Step-0 read-only inventory, then season folds with period-share fits on train only | Post-fee OOS ROI CI-low > 0 per fold, n >= 50, BH, PROMOTE_OK; NO DATA + capture spec if history is missing |
| ESS-003 | research/freebuff_runs/queue/ESS-003_stacked_signals_no_rfq.txt | Under + ZINB agree (+/- veto) + same-player pairs pay as singles (taker/maker) or Dabble 2-3 pick slips, without RFQ | Train 2023-24→test 2024-25; 2023-24..2024-25→2025-26; 2026-27 YTD; ZINB refit per fold; 5 pre-registered variants | Pooled OOS CI-low > 0, every fold positive, real-price transfer required, BH, PROMOTE_OK |

No Pillar 3 brief: XRES-007 already covers it (live baseline above).

## 4. Roadmap: what beats Kalshi execution first
1. **ESS-001, maker on the favourite side (Pillar 1).** It is the only check tonight with a positive pooled number on real exchange prints (maker +1.86c/contract [+0.10, +3.87]). Its mechanism is structural: fees are 0 for resting orders on props and period series, and the longshot-taker loss runs at -7.43c net. Immediate refinement: the maker edge sits on the longshot side, so the deployable version is resting NO / favourite bids on legs we already like. That pairs naturally with FBQ-034, which is running now.
2. **ESS-003 with maker execution (Pillar 4).** NO + ZINB agree was the only stack positive at proxy (+1.27% maker), and it needs real-price transfer. Highest value per hour if ESS-001 shows that maker fills on favourites are not adversely selected.
3. **ESS-002 (Pillar 2).** Widest spreads and 0% maker fees, but data-gated. Expect NO DATA unless period history is found. The capture spec then goes to Line Movement Watcher.
4. **XRES-007 (Pillar 3).** Lowest: 0 hard violations in 3,047 live pairs.

Files: `kalshi_live_scan.py`, `analyze_live_scan.py`, `maker_taker_trades.py`, `maker_taker_summary.py`, `pillar4_stack_check.py` (all in this folder). Raw pulls (`kalshi_live_scan_20261216_2355.json`, `maker_taker_trades_*.jsonl`) stay local and uncommitted because of their size, and can be rebuilt by rerunning the scripts.
