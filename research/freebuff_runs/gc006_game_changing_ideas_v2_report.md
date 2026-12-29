# GC-006 / 00_FBQ-GAME-CHANGING-IDEAS-V2 — Six Architectural Experiments (Combined Report)

**Date:** 2026-12-27 (America/Los_Angeles)  
**Scope:** Research only. No bets, no trading APIs, no live-model edits, no recorder/process touches, no SQLite writes, no git commit/push.  
**Role split:** Devon (isolated prototypes + backtests), Maya (red-team: exact fees, leakage, multiplicity).  
**Final result:** **0 certified EDGE winners across E1–E6. Nothing staged to PAPER_TEST_READY.**

---

## 1. Executive verdict table

| Experiment | Verdict | Formal cells | Certified (real-fee, t>=3, BH) | Key result |
|---|---|---:|---:|---|
| **E1** RFQ correlation-haircut arbitrage | **NO EDGE** | 16 | 0 | Historical same-player lifts are real (1.05–1.62), but Dec-2026 F3 real-ask combo ROI is +0.96% before RFQ premium and **−10.2% to −15.0%** under empirical RFQ/RFQ-haircut prices; best cell fails multiplicity. |
| **E2** Blowout / garbage-time minute-tail | **NO EDGE** | 12 | 0 | Blowout raises miss rate (11.22% vs 8.57%) but attributes only ~9.2% of misses; all F3 spread/minute filters are negative post-fee (−1.3% to −2.1%). |
| **E3** 1Q/1H "guaranteed script" | **NO EDGE** | 133 | 0 | 14,732 matched period-total rows; 133 cells, 0 BH/Holm certified; top cells insignificant (best t=2.33). NFL/MLB not testable locally. |
| **E4** Live fair cash-out value simulator | **DIAGNOSTIC PROTOTYPE** (no EDGE claim) | n/a | n/a | Reference bands built for 14/16 settled + 2 live: hold EV vs net cash-out bid; at discounts 0–25%, net bid never exceeded hold EV; rule: keep auto cash-out OFF and sell only if net bid > hold EV. |
| **E5** Sharp-book velocity / stale-leg sniper | **NO EDGE / LOW POWER** | 24 | 0 | 2,893 matched sharp-consensus legs; >3pp alt-threshold jumps occurred in 0.035% of legs; 0 certified. Sharp main-line velocity exists (1.38% of 30-min pairs >=3pp) but 85–95c alt thresholds barely move with it. |
| **E6** Joint 5-ticket ladder portfolio optimizer | **NO EDGE** | 6 | 0 | Shared-anchor vs diversified both lose post-fee (~−32% to −45% with RFQ haircuts); diversified slightly better drawdown/any-day hit; no positive EV. |

**Paper-test staging:** `research/freebuff_runs/PAPER_TEST_READY.md` left untouched (no forward t>=3 real-fee winner). `research/dreamer/PAPER_TEST_READY.md` does not exist locally.

---

## 2. Mandatory guardrails (CoS-064, CoS-108)

### 2.1 Synthetic-ask ban
- No ROI or EDGE claim uses `translated_main_fair` (fair == ask) or synthetic asks.
- E1 uses `fs_parlay_legs` outcomes only for historical dependence; all ROI claims use real Dec-2026 Kalshi asks (`f3_legs`, real bid/ask).
- E2 historical rungs use real-vig `consensus_main` calibration only; ROI uses real F3 asks.
- E3 uses real period quotes / real full-game quotes from `quote_time_log` snapshots.
- E4 uses real F3 quote spreads for spread calibration; no ROI claim.
- E5 uses real Kalshi game-leg quotes (`kalshi_game_legs_dec`) and real sharp-book snapshots (`book_game_snapshots_dec`, Pinnacle/Circa), with an explicit normal-distribution approximation for alt thresholds (not synthetic asks).
- E6 uses real F3 asks only (`f3_legs`).

### 2.2 ET slate-date joins & full F3 coverage
- All slate dates use `America/New_York` conversion from UTC, never raw UTC `[:10]`.
- F3 coverage audit (`gc006_f3_coverage_audit.json`): `quote_time_log` 573 parquet files, 3,273,906 rows, 73,336 tickers, 27 ET dates overall; <=2026-12-26: 68,254 tickers, 24 ET dates; settled `results.jsonl` (status finalized yes/no) <=Dec 26: 30,967 tickers over 20 ET dates (2026-12-03..2026-12-25). **F3 gate (15+ dates, 23k+ legs) = PASS.**
- F3 evaluation panel: 57,566 real-ask side-legs, 18 ET dates 2026-12-03..2026-12-25; Nov 28–29 excluded; max date 2026-12-26.

### 2.3 Maker-priced ROI
- **No maker-priced ROI or EDGE claim is made.** All ROI calculations are taker at real asks with exact flat-$1 Kalshi fee `ceil(0.07*C*P*(1-P)*100)/100`, `C=1/P` matching `frozen_evaluator.py`.
- Maker fill simulator (`fbq667_work/maker_fill_simulator.py` / `fbq732_work/maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet`) was therefore not invoked. No `shadow_quotes.db` lookup was attempted.

### 2.4 Compute-plane offload (CoS-108)
- Final E1–E6 compute ran via Agent37 Tier 2 `run-batch --manifest` (6 jobs, 8 GB RAM each, parallel 6, `--pip numpy pandas scipy pyarrow`, timeout 300s).
- All 6 jobs succeeded; all sandboxes deleted; estimated cost **$0.0038** total.
- Local work was limited to input building/lightweight tests, formatting, and frozen evaluator logging; no heavy local loops were left running.

---

## 3. Per-experiment details

### E1 — RFQ Correlation-Haircut Arbitrage
**Files:** `gc006_e1_rfq_correlation_haircut.py`, `gc006_e1_rfq_correlation_haircut.json`

**Historical dependence (outcomes only; 2023-24..2025-26):**
- NBA same-player lifts: AST+PTS 1.082, AST+REB 1.116, AST+TPM 1.053, PTS+REB 1.172, PTS+TPM 1.557, REB+TPM 1.084.
- NFL same-player lifts: rec_yds+receptions 1.623, rec_yds+rush_yds 1.040, receptions+rush_yds 0.980.
- NHL same-player points+SOG 1.159.
- Cross-game baselines ≈ 0.98–1.01 (independent reference).

**Dec-2026 F3 same-player pairs (n=3,147, 17 dates, real asks):**
- Realized lifts: AST+REB 1.017 (95% CI 1.004–1.032), PTS+3PT 1.106, PTS+AST 1.024, PTS+REB 1.031.
- Realized joint average 0.7188; average product ask ~0.71.

**Price-scenario ROI (exact fee, date-cluster t):**
- Product of leg asks, no RFQ premium: **+0.96%** (n=3,147, t=−0.16).
- FBQ-853 M1 regression RFQ price: **−10.20%** (t=−6.04).
- Haircut h=0.862: **−12.29%** (t=−7.37).
- Haircut h=0.834: **−14.95%** (t=−9.07).

**Multiplicity:** 16 pair-type × scenario formal cells; 0 certified. Best raw cell (PTS+3PT, product ask) ROI +8.36%, cluster t=1.49, BH q≈1.0 (not significant).

**Availability limits:** NFL QB+WR, NHL goalie+Under, MLB pitcher+Under are **NOT TESTABLE locally** with exact requested archetypes (no QB passing props/NHL goalie+Under/MLB panels). Same-player receiving pair, NHL points+SOG, and NBA same-player pairs were tested as proxies only.

**Maya notes:** RFQ premium/haircut is the binding constraint; independent-leg product ROI before RFQ premium is not a real combo fill. Historical lifts use outcomes only and are not combined across seasons into a fitted live model. No leakage from post-tip data.

---

### E2 — Blowout & Garbage-Time Minute-Tail Engine
**Files:** `gc006_e2_blowout_minute_tail.py`, `gc006_e2_blowout_minute_tail.json`

**Historical attribution (NBA 2023-24..2025-26 real-vig alt rungs 85–95%):**
- All rungs: n=52,379; 476 dates; 1,297 games; hit 90.41%; miss 9.59%.
- Blowout (|final margin| >=15) includes 33.1% of rungs; miss rate blowout 10.70% vs close 9.05%; miss enrichment 1.115; attributable share of misses 5.69%.
- Starters: n=38,470; miss rate blowout 11.22% vs close 8.57%; enrichment 1.188; attributable share of misses 9.22%; 13.96% of misses are blowout + minutes <24; p(min<24) blowout 18.24% vs close 10.15%.

**Dec-2026 F3 real-ask test (NBA 85–95c sides, box matched):**
- Baseline: n=5,723; 17 dates; 109 games; hit 0.8929; ROI post-fee **−1.69%**; cluster t=−2.97; p=0.996; BH q=0.997.
- Spread/minute/starter filter variants: ROI **−1.33% to −2.06%** (ALL, STARTERS_ONLY, spread <=6/8/10, favorite/dog, starter variants); none positive.
- Chronological split baseline: train (<=Dec 12) ROI −1.55% (n=2,328); test ROI −1.79% (n=3,395).

**Multiplicity:** 12 formal F3 variants; 0 certified.

**Availability limits:** NFL floor/margin panel not available locally → **NOT TESTABLE**.

**Maya notes:** Final margin is a noisy proxy for Q4 benching; most misses occur in close games too. Pregame spread filter removes some blowout exposure only at a sample-size cost and cannot fix normal 10% tail misses.

---

### E3 — 1Q / 1H "Guaranteed Script" Engine
**Files:** `gc006_e3_period_script_engine.py`, `gc006_e3_period_script_engine.json`

**Data:** period panel 61,484 pre-tip real Kalshi period quotes across 49 ET dates (2026-11-06..2026-12-26), spread<=5c, Nov 28–29 excluded; families NBA 1Q/1H/2Q/2H/3Q/4Q winners/spreads/totals + 1H team totals; NHL 1P/2P/3P winners/spreads/totals; full-game split lines from 275 NBA/NHL main total tickers at T-60; matched period-total rows = 14,732 across 24 dates.

**Result:** 133 formal variants (period/quarter × market/side × basis/price bucket); **0 BH/Holm certified**. Top raw cells all insignificant:
- NBA 2H TOTAL YES 50–65: ROI +13.7%, n=265, 23 dates, cluster t=−0.39, BH q=0.998.
- NHL 1P YES basis_pos: ROI +12.2%, n=183, 20 dates, t=0.79, BH q=0.998.
- NBA 1Q TOTAL NO 50–65: ROI +7.5%, n=205, 20 dates, t=2.33, BH q=0.998.
- NHL 1P YES basis>=1pt: ROI +11.1%, n=144, t=0.44.

**Availability limits:** NFL opening scripted drives **NOT TESTABLE** (no NFL period snapshots locally); MLB first-time-through-order **NOT TESTABLE**; NBA Q1 starter-minute locks tested only indirectly via 1Q total vs full-game total splits (no Q1 starter-minute prop markets); NHL 1P unders tested directly.

**Maya notes:** 133 variants without multiplicity correction would manufacture false positives; BH q values are ~0.998 for all top cells. Period quote spreads are thin; exact taker fee erodes several positive pre-fee cells. No leakage: quotes pre-tip; no outcome-based selection.

---

### E4 — Live Fair Cash-Out Value Simulator (Diagnostic Prototype)
**Files:** `gc006_e4_live_cashout_sim.py`, `gc006_e4_live_cashout_sim.json`

**Inputs:** 56,720 F3 quote rows for spread calibration; median half-spread 0.5c–1.0c across mid bands; bankroll = 100× ticket face; discount grid 0/5/10/15/25%; p_live grid 0.5–0.95; dependence multiplier 1.0–1.15.

**Reference bands for 14/16 settled hits + 2 live legs:**
- p_live=0.50: joint prob/hold EV 0.250; net cash-out bid at discount 0%/10%/15% = 0.225/0.200/0.1875.
- p_live=0.60: hold EV 0.360; net bid 0.335/0.299/0.281.
- p_live=0.70: hold EV 0.490; net bid 0.465/0.416/0.3915.
- p_live=0.80: hold EV 0.640; net bid 0.615/0.551/0.519.
- p_live=0.85: hold EV 0.7225; net bid 0.6975/0.6252/0.5891.
- p_live=0.90: hold EV 0.810; net bid 0.780/0.699/0.6585.
- p_live=0.95: hold EV 0.9025; net bid 0.8825/0.7823/0.7371.

**Monte Carlo (14/16 + 2 live):** mean hold EV 0.6228; mean net bid 0.5808 at d=0 down to 0.4143 at d=25%; **sell_share = 0** at all discount levels (no bid exceeded hold EV); strategy=hold P&L identical to hold.

**Rule:** risk-neutral sell only if net cash-out bid (after sale fee and half-spread) > hold EV = product of live-leg probabilities; risk-averse log/CRRA certainty equivalent is close to hold EV at bankroll=100× face; practical recommendation: **keep live auto cash-out strictly OFF**; manual cash-out should be evaluated against the hold-EV band, not sold below hold EV.

**Maya notes:** This is a diagnostic reference tool, not an edge/trading strategy; no ROI or EDGE claim. No live auto cash-out wiring. Spread/fee assumptions should be re-checked against real live cash-out fee schedule before any use.

---

### E5 — Sharp-Book Velocity / Stale-Leg Sniper
**Files:** `gc006_e5_sharp_velocity_stale_sniper.py`, `gc006_e5_sharp_velocity_stale_sniper.json`

**Data:** 3,798 Dec-2026 pro game legs matched to 3,673 book events (NBA/NFL/NHL totals/spreads/h2h); sharp consensus (Pinnacle+Circa) from 5-min snapshots: 10,470 consensus rows, 388 events; legs with sharp consensus at quote = 2,893 (22 dates, 230 games); all-book consensus sensitivity = 2,898 legs (23 dates, 232 games).

**Matched sample:** mean ask 0.9056; hit 0.8949; mean sharp fair 0.8663; mean lag (sharp fair − ask) −3.93c; share jump30 >=3pp **0.035%** (1/2,893); jump30 >=5pp **0%**; lag>=2c **0.69%**; jump30>=3pp & lag>=2c **0%**.

**Formal variants:** 24 consensus × variant cells (12 sharp + 12 all-books); **0 certified**.
- LAG_ge1c sharp: n=73, hit 0.945, ROI +5.95%, cluster t=2.66 (fails t>=3; not certified).
- JUMP30_ge2 sharp: n=15, hit 1.0, ROI +11.4%, BH q=0.001, but n=15 fails n>=50 and dates>=10 minimum.
- JUMP30_ge3 sharp: n=1; JUMP60_ge3 n=6; all tiny.
- LAG_ge2c sharp: n=20, hit 0.80, ROI −8.72%.
- ALL matched legs: n=2,893, hit 0.8949, ROI −2.21%, t=−1.92.

**Sharp main-line velocity diagnostic:** 2,970 30-min pairs; share |Δp| >=3pp = 1.38%; >=5pp = 0.44% (by market: h2h 1.62%/0.40%, spreads 1.11%/0.51%, totals 1.41%/0.40%). Main lines do move >3pp occasionally, but 85–95c alt thresholds are insensitive to those moves.

**Maya notes:** Sharp-book file contains main lines only; alt Kalshi thresholds are mapped via normal distribution with historical sport SD (2023-25 games) — this is an explicit model approximation and a source of potential σ misspecification. No leakage: sharp snapshots strictly <= quote_ts and <= quote_ts−30/60m; rule buckets fixed in advance; chronological split Dec 1–12 vs Dec 13–26. The stated >3–5pp jump hypothesis has almost no eligible events in this alt-threshold sample, so the result is **NO EDGE / LOW POWER**, not proof that sharp lag is impossible in other instrument spaces.

---

### E6 — Joint 5-Ticket Ladder Portfolio Optimizer
**Files:** `gc006_e6_five_ticket_ladder_optimizer.py`, `gc006_e6_five_ticket_ladder_optimizer.json`

**Design:** 12,168 real-ask F3 side-legs with ask in [0.85, 0.95], 18 ET dates Dec 3–25; daily 5-ticket ladder $5 each targeting 50x/100x/250x/500x/1000x; 100 allocation seeds per date; exact combo fee `ceil(0.07*C*P*(1-P)*100)/100` with `C=5/P` contracts; RFQ haircut stress h=0.862/0.834 (`p_eff = p/h`).

**Selection diagnostics:** average legs per ticket shared-anchor [38.2, 44.7, 53.8, 60.3, 67.1] vs diversified [38.2, 44.8, 53.7, 60.5, 65.8]; average pairwise ticket leg overlap shared **45.46 legs** vs diversified **0.0**. Implied multipliers close to targets (diversified ~53x/106x/265x/529x/1001x; shared ~53x/106x/265x/531x/1059x).

**Formal cells (6 = 2 strategies × 3 haircuts), 0 certified:**

| Strategy | Haircut | ROI post-fee | cluster t | BH q | Ticket hit rate | Any-ticket day | Terminal bankroll | Max DD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| diversified | none | −32.1% | −1.05 | 0.946 | 0.58% | 2.89% | $845.4 | $291.1 (25.9%) |
| diversified | h=0.862 | −41.5% | −1.57 | 0.946 | 0.58% | 2.89% | — | — |
| diversified | h=0.834 | −43.4% | −1.69 | 0.946 | 0.58% | 2.89% | — | — |
| shared_anchor | none | −33.6% | −0.99 | 0.946 | 0.43% | 1.22% | $838.1 | $269.0 (26.9%) |
| shared_anchor | h=0.862 | −42.8% | −1.46 | 0.946 | 0.43% | 1.22% | — | — |
| shared_anchor | h=0.834 | −44.6% | −1.57 | 0.946 | 0.43% | 1.22% | — | — |

**Per-target hit rate (none haircut):**
- Diversified: 50x 1.22%, 100x 0.78%, 250x 0.22%, 500x 0.28%, 1000x 0.39%.
- Shared-anchor: 50x 1.22%, 100x 0.50%, 250x 0.22%, 500x 0.11%, 1000x 0.11%.

**Chronological split:** diversified train ROI −21.0%, test −46.0%; shared train −77.2%, test +20.9% (rare jackpot variance; not a real edge).

**Maya notes:** 85–95c favorites compound vig across 38–67 legs, so both ladders are deeply negative EV; diversified has lower drawdown and higher any-day hit rate, shared-anchor concentrates all tickets on one anchor sequence (correlated jackpots). Haircut stress makes results worse. Terminal bankroll and test ROI are seed-dependent because jackpot hits are rare over 18 dates; no promotion.

---

## 4. Red-team / Maya checklist

1. **Exact Kalshi fee math:** all ROI cells use exact `ceil(0.07*C*P*(1-P)*100)/100` matching `frozen_evaluator.py`; E6 uses exact combo fee per ticket and explicit $5 contract scaling. No flat-rate or zero-fee approximations.
2. **Synthetic asks:** banned and not used for any ROI/EDGE claim. Real Kalshi asks only.
3. **Leakage:** quotes strictly pre-tip; Dec-2026 evaluation window not fit; rule buckets fixed; historical calibration uses pre-game/prior information; chronological train/test split Dec 12 in E2/E5/E6; E1/E3 evaluation only.
4. **Multiplicity:** E1 16, E2 12, E3 133, E5 24, E6 6 formal cells, each with BH/Holm adjustment; 0 certified. E3/E5 have tiny cells that look positive raw but fail n/dates/t>=3 gates.
5. **Experiment ledger:** 75 formal variant rows appended to git-tracked `research/freebuff_runs/experiment_log.jsonl` via `frozen_evaluator.log_evaluation(..., status='discard', family=...)` with harness v1.0.1:
   - GC006-E1: 16 cells; GC006-E2: 12; GC006-E3: 25 retained top variants; GC006-E5: 12 retained top variants; GC006-E6: 10 ticket-level seed-0 diagnostic variants.
   - All rows marked `discard`; no `keep`.
6. **Family metadata:** `research/dreamer/hypothesis_families.jsonl` is **absent locally**; family names were assigned in the evaluator log (`gc006_rfq_correlation_haircut`, `gc006_blowout_minute_tail`, `gc006_period_script_engine`, `gc006_sharp_velocity_stale_sniper`, `gc006_five_ticket_ladder`). Note this gap in any future dreamer audit.
7. **PAPER_TEST_READY:** no forward t>=3 real-fee winner. Existing `research/freebuff_runs/PAPER_TEST_READY.md` left untouched; `research/dreamer/PAPER_TEST_READY.md` absent locally.
8. **E4:** diagnostic prototype only; no ROI/EDGE claim; not logged as a binary variant.

---

## 5. Artifacts

Created/updated under `research/freebuff_runs/` (all new files untracked; no git commit/push):
- `gc006_common.py` — shared exact fee/ROI/date-cluster bootstrap/BH helpers
- `gc006_build_inputs.py` — builds compact inputs from read-only shared derived parquets (rebuildable)
- `gc006_e1_rfq_correlation_haircut.py` + `.json`
- `gc006_e2_blowout_minute_tail.py` + `.json`
- `gc006_e3_period_script_engine.py` + `.json`
- `gc006_e4_live_cashout_sim.py` + `.json`
- `gc006_e5_sharp_velocity_stale_sniper.py` + `.json`
- `gc006_e6_five_ticket_ladder_optimizer.py` + `.json`
- `gc006_f3_coverage_audit.json`
- `gc006_game_changing_ideas_v2_report.md` (this file)
- `experiment_log.jsonl` — append-only rows via frozen evaluator (tracked)

**Disk hygiene:** deleted `gc006_work/` intermediates (compact derived inputs, Agent37 download copies, manifest, temporary single-variant prediction files) and all `*_variant_preds.parquet` dumps after evaluator logging. Kept only compact JSONs, scripts, audit JSON, report, and existing shared inputs untouched. No shared input parquets or other studies' files deleted. No git commit/push.

---

## 6. Verification & limitations

- Final compute: E1–E6 all succeeded on Agent37 (exit code 0 each, all sandboxes deleted; total estimated cost $0.0038). Final JSONs copied into `research/freebuff_runs/` and inspected.
- E4 JSON inspected for reference bands; E1/E2/E3/E5/E6 JSON summaries and formal variant tables inspected.
- Frozen evaluator logged 75 rows with 0 failures; all statuses discard.
- **Could not verify:** no UI/visual check (not applicable, research-only scripts); no live trades/cash-out API validation; no exact-line sharp alt-threshold quotes (E5 uses normal-distribution mapping); requested NFL QB+WR, NHL goalie+Under, MLB pitcher+Under (E1), NFL floors (E2), NFL opening script/MLB FTO (E3) are not locally testable from available derived panels.
- No git commits or pushes were made by this work. Unrelated modified/deleted files present in `git status` belong to other workspace activity and were not touched.
