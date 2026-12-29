# XRES-LIVE-2136952075145838812 — Cross-Venue Live Lead-Lag Audit: Kalshi vs Polymarket vs Sharp Sportsbooks

**Generated (UTC):** `2026-12-27T17:22:47Z` | **Study:** XRES-LIVE-2136952075145838812 | **Source:** https://x.com/i/status/2136952075145838812  
**Verdict:** **NO-GO / NO EDGE** (`EDGE=False`, `DEPLOYABLE_FEATURE=False`) | Research only: no bets, no live APIs, no protected DB writes, no git commit/push.

## Executive summary

- **Claim tested:** https://x.com/i/status/2136952075145838812 — Kalshi and Polymarket sat within 1c most of the game; the widest gaps came when Kalshi repriced first and Polymarket matched ~1 minute later; never the reverse.
- **Kalshi vs Polymarket (1-min overlap, 36 events, 4,278 matched minutes):** 64.6% of minutes within 1c (95% event-clustered CI [61.5%, 67.6%]), 85.9% within 2c ([83.2%, 88.1%]), median absolute gap 0.57c.
- **Direction:** Kalshi led in 183/464 >=2c gap episodes (39.4%, CI [33.5%, 44.9%]); Polymarket led in 91/464 (19.6%, CI [14.7%, 25.4%]); simultaneous 105 (22.6%). Among directional episodes Kalshi led 66.8% (183/274, CI [58.5%, 74.6%], binomial p < 1e-6). **The 'never the reverse' part of the claim is false**, but Kalshi clearly leads about 2:1.
- **Information share:** Hasbrouck VECM information share Kalshi **83.9–85.2%** vs Polymarket **14.8–16.1%**; VAR FEVD at h=5: 41.0% of PM variance from Kalshi shocks vs 0.1% of Kalshi variance from PM; Granger PM-on-Kalshi t=4.74, Kalshi-on-PM t=0.93.
- **Sharp books vs Kalshi:** local The Odds API historical tape is sparse global batches (per-event in-game snapshots median 2, median gap 30 min), so a minute-scale sharp lead-lag test is **not identifiable**. At snapshot times Kalshi is usually already ahead: 69.7% of >=2c sharp moves were already in Kalshi (CI [67.5%, 72.0%]), only 25.9% of observations had Kalshi still >=2c behind the new sharp level (CI [23.7%, 27.9%]), and Kalshi mid has better Brier than sharp de-vig.
- **Fillable edge after real Kalshi ask + exact ceil fee and latency:** all 9 latency/threshold cells are negative. Out-of-sample (chronological 60/40 test) ROI ranges from **-19.99% to -23.66%** with both event- and date-clustered CIs below zero. No fillable edge.
- **Stale-quote flag for live leg-hit accuracy (OOS 26-27, n=1,649, 481 events):** Kalshi mid Brier **0.1550**; sharp fair **0.1749** (delta +0.0199, CI [0.0144, 0.0252]); flag-adjusted variants are all worse. On stale rows the sharp-favored side hit only 25.4% vs Kalshi-implied 29.3% (OOS lift -3.84pp, CI [-6.76pp, -0.90pp]); sharp implied 39.8% (lift -14.34pp). The flag degrades accuracy.
- **Cash-out test (Kalshi bid minus fee proxy):** using sharp overpricing (sharp fair <= bid - 2c) to trigger cash-out loses **-4.62pp** per triggered ticket vs holding (CI [-7.54, -1.92]); with the big-upside guard (skip bid <= 20c) -4.85pp (CI [-7.67, -2.11]). Unconditional early cash-out loses -3.11pp (CI [-5.04, -1.05]). Never use the flag to force earlier cash-outs on big-upside tickets.
- **Recommendation:** **NO-GO** for an automated live stale-quote feature (execution, leg-selection veto, or cash-out trigger). Passive display/telemetry only. Revisit only with sub-5-minute sharp + PM tape and a fresh OOS test.

## 1. Data coverage and guardrails

| Input | Verified local state |
|---|---|
| Kalshi 1-min bars (`kalshi_min.parquet`) | 958,697 rows; 9 season×sport cells: 24-25 NBA/NHL, 25-26 NBA/NFL/NHL, 26-27 NBA/NCAAB/NFL/NHL; markets h2h 398,187, spreads 344,974, totals 215,536 |
| Sharp books (`odds_min.parquet`) | 30,390 in-game rows, 1,823 events; Pinnacle 27,292, BetOnline 1,504, LowVig 1,456, Circa 138; h2h matched snapshots 5,021 over 1,725 events and 196 ET dates |
| Polymarket trades (read-only `pm.db` copy) | 23,686 trades, 52 events (NBA 5, NFL 14, NHL 33), 25-26 season (2025-11-08..2026-01-04); 4,278 matched 1-min rows over 36 events |
| Game-state capture (ESPN, 2026-12) | 19,276 rows, 138 matched events; score flag 3.9%, timeout flag 2.6%, injury flag 0.0% |

Guardrails (CoS-064):
- **No synthetic-ask ROI:** `translated_main_fair` rows used = **0**. Sharp reference is two-way de-vigged real-vig consensus/Pinnacle; Kalshi entries use real bid/ask with exact ceil taker fee.
- **Maker adverse-selection sim:** no maker-priced ROI/EDGE claim is made in this study (all fills are taker at Kalshi ask/bid), so the maker-fill-simulator requirement is not triggered.
- **ET dates:** all game dates are America/New_York `et_date` from the panel builders; no raw UTC `[:10]` slicing.
- **F3:** no F3 quote_time_log/results.jsonl claim. The leg-hit test uses multi-season Kalshi 1-min resolved h2h settlement (24-25 through 26-27; 1,343 resolved events / 3,771 resolved snapshot legs).
- **Read-only:** protected SQLite DBs were not opened directly; the `pm.db` byte copy was read read-only and deleted at cleanup. No live orders, APIs, recorders, or `:8787` touched.

## 2. Kalshi vs Polymarket — 1-minute overlap

### 2.1 Price agreement

| Slice | matched minutes | events | within 1c | within 2c | within 3c | mean |gap| | median |gap| |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 4,278 | 36 | 64.6% | 85.9% | 92.5% | 1.93pp | 0.57pp |
| NBA | 292 | 3 | 45.5% | 71.2% | 82.5% | 3.38pp | 1.50pp |
| NFL | 757 | 9 | 67.2% | 90.0% | 96.3% | 1.03pp | 0.50pp |
| NHL | 3,229 | 24 | 65.7% | 86.2% | 92.5% | 2.01pp | 0.57pp |

- Event-clustered 95% CI for all-minute within-1c: [61.5%, 67.6%]; within-2c: [83.2%, 88.1%]; mean |gap| 1.93pp (CI [1.66, 2.20]).
- Polymarket VWAP-based comparison (n=3,062): within 1c 62.1%, within 2c 83.0%.
- Coverage caveat: 25-26 sample only (NBA 3 events, NFL 9, NHL 24 with both series); 2 weeks. PM last trade is carried forward up to 5 min; Kalshi bar within 3 min.

### 2.2 Cross-correlation at lags -5..+5 min

`ccf[lag] = corr(dKalshi_t, dPolymarket_{t-lag})`. Negative lag = Polymarket change AFTER Kalshi (Polymarket follows); positive lag = Polymarket change BEFORE Kalshi (Polymarket leads):

| lag (min) | -5 | -4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4 | +5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| corr(dK_t, dPM_{t-lag}) | 0.018 | -0.009 | 0.022 | 0.020 | 0.195 | **0.619** | 0.059 | 0.032 | -0.016 | -0.017 | -0.011 |

Peak is at lag 0 (0.619). PM's next-minute change after a Kalshi move (lag -1 = 0.195) is larger than PM's previous-minute change before a Kalshi move (lag +1 = 0.059), consistent with PM following Kalshi. By sport the same asymmetry holds in NHL (lag -1 0.160 vs lag +1 0.036) and NFL (0.299 vs 0.055); NBA is noisier (0.342 vs 0.230) on only 3 events.

### 2.3 Directional >=2c gap episodes

Total >=2c gap episodes: **464** over 36 events, median duration 120s, mean gap at start 5.79pp, censored 5.6%.

| Slice | episodes | Kalshi led | PM led | simultaneous | Kalshi only | PM only | no move | median lead (s) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 464 | 183 (39.4%) | 91 (19.6%) | 105 (22.6%) | 31 | 30 | 24 | 63.0 |
| NBA | 58 | 30 (51.7%) | 9 (15.5%) | 9 (15.5%) | 4 | 3 | 3 | 73.0 |
| NFL | 72 | 43 (59.7%) | 9 (12.5%) | 12 (16.7%) | 1 | 3 | 4 | 76.0 |
| NHL | 334 | 110 (32.9%) | 73 (21.9%) | 84 (25.1%) | 26 | 24 | 17 | 53.0 |

- Event-clustered CIs: Kalshi-led share [33.5%, 44.9%], PM-led share [14.7%, 25.4%], simultaneous [18.6%, 26.4%].
- Among directional episodes (Kalshi led vs PM led), Kalshi share 66.8% (183/274, CI [58.5%, 74.6%], two-sided binomial p < 1e-6).
- Lead time when both moved: median 63s, mean 82s.
- **Verdict on claim:** within-1c most of the time is supported (64.6%); Kalshi leading is supported; **'never the reverse' is rejected** — Polymarket led 19.6% of episodes (33.2% of directional episodes).

### 2.4 Granger, FEVD, Hasbrouck information share

| Statistic | Value |
|---|---|
| Granger PM change on lagged Kalshi change | coef 0.246, t=4.74 |
| Granger Kalshi change on lagged PM change | coef 0.048, t=0.93 |
| FEVD h=5: PM variance from Kalshi shocks | 41.0% |
| FEVD h=5: Kalshi variance from PM shocks | 0.1% |
| Hasbrouck information share Kalshi | 83.9% – 85.2% |
| Hasbrouck information share Polymarket | 14.8% – 16.1% |
| VECM adjustment speeds alpha (Kalshi, PM) | -0.0230, 0.0255 |

## 3. Sharp sportsbooks vs Kalshi

**Cadence limitation (headline):** local `data/odds_api_historical/game_snapshots` are sparse global capture batches. Among 4,362 in-game event-snapshots (1,771 events), 467 events have only 1 snapshot, 545 have 2, 431 have 3; median gap between consecutive snapshots is 30 min (p10 10 min). This cannot resolve minute-scale sharp leadership; results below are interval-censored snapshot diagnostics, not a minute lead-lag test.

### 3.1 Snapshot price gap and staleness

| Metric | Value (95% event-cluster CI) |
|---|---|
| h2h matched snapshot rows / events / ET dates | 5,021 / 1,725 / 196 |
| Within 1c | 21.8% ([20.5%, 23.2%]) |
| Within 2c | 37.5% ([35.9%, 39.3%]) |
| Within 5c | 60.9% ([59.3%, 62.4%]) |
| >=2c gap | 63.9% ([62.2%, 65.5%]) |
| Mean absolute gap | 7.34pp ([7.03, 7.65]) |

By season×sport (mean |gap|, within 1c, >=2c):

| Season | Sport | rows | mean |gap| | within 1c | >=2c |
|---|---|---:|---:|---:|---:|
| 24-25 | NBA | 66 | 11.70pp | 3.0% | 89.4% |
| 24-25 | NHL | 86 | 7.49pp | 18.6% | 67.4% |
| 25-26 | NBA | 826 | 8.98pp | 11.9% | 79.9% |
| 25-26 | NFL | 28 | 14.37pp | 0.0% | 100.0% |
| 25-26 | NHL | 1190 | 8.52pp | 23.4% | 63.4% |
| 26-27 | NBA | 854 | 8.32pp | 12.2% | 78.0% |
| 26-27 | NCAAB | 16 | 8.17pp | 12.5% | 87.5% |
| 26-27 | NFL | 133 | 9.33pp | 13.5% | 77.4% |
| 26-27 | NHL | 1822 | 4.93pp | 31.7% | 47.5% |

### 3.2 Move events (>=2c sharp move between snapshots)

- Move events: **2261** over 1141 events; mean |sharp move| 16.6pp; median snapshot gap 30 min.
- Kalshi already at/above the new sharp level at observation: **69.7%** (CI [67.5%, 72.0%]); Kalshi still >=2c behind (stale): **25.9%** (CI [23.7%, 27.9%]); sharp-led with Kalshi followed: 7.6% of all move events (171/2261; = 29.2% of the 585 stale-at-obs observations).
- Classification counts: `{"kalshi_led": 812, "kalshi_moved_in_gap_order_unknown": 799, "stale_no_convergence_5m": 335, "sharp_led_kalshi_followed": 171, "sharp_led_kalshi_followed_slow": 79, "other": 65}`.
- Post-snapshot Kalshi movement toward sharp (mean signed pp): 1m -0.14, 3m -0.19, 5m -0.32, 10m -0.58; Kalshi does not systematically chase the stale sharp level.

| Sport | move events | events | stale at obs | Kalshi already moved | Kalshi led | followed | median conv (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 884 | 457 | 35.1% | 60.3% | 38.5% | 12.2% | 262.0 |
| NCAAB | 6 | 2 | 66.7% | 33.3% | 33.3% | 33.3% | 924.0 |
| NFL | 62 | 41 | 40.3% | 56.5% | 33.9% | 12.9% | 262.0 |
| NHL | 1309 | 641 | 18.8% | 76.9% | 34.3% | 4.0% | 84.0 |

Splits by phase, liquidity (Kalshi spread quartile), and week (walk-forward descriptive):

- **Phase (fraction of expected game length):** stale-at-obs early 34.5%, mid1 24.3%, mid2 24.1%, late 32.0%; Kalshi-led 39.7% / 37.0% / 37.2% / 30.3%; followed 17.2% / 5.8% / 9.5% / 4.1%.
- **Liquidity proxy (Kalshi spread quartiles tight→wide):** stale-at-obs 18.7% → 23.9% → 27.8% → 33.1%; Kalshi-led 43.5% → 31.9% → 32.4% → 35.9%. Wider Kalshi spreads are more often behind the sharp snapshot.
- **By week:** 32 ISO-week cells (walk-forward descriptive) are in the JSON for inspection.

### 3.3 Event-conditioned cross-correlation and VAR

Mean signed Kalshi change (pp) in the minute ending at tag around the sharp snapshot minute:

| lag (min) | -5 | -4 | -3 | -2 | -1 | 0 | +1 | +2 | +3 | +4 | +5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| mean signed dK (pp) | 0.15 | 0.12 | -0.00 | -0.02 | 0.09 | 0.17 | -0.14 | -0.00 | -0.05 | -0.05 | -0.07 |

- VAR(1) Kalshi change on lagged sharp move: coef -0.0059, t=-1.00, p=0.320; lag2 p=0.965. No significant sharp→Kalshi response at minute lags.
- FEVD at h=5 is degenerate because sharp moves are interval-censored at sparse snapshots: Kalshi share from sharp 0.000033, sharp share from Kalshi 0.000042. Treat as uninformative; do not use as an information-share claim.

### 3.4 Gap episodes (snapshot gaps >=2c)

- 3,208 snapshot gaps over 1,443 events; mean gap 10.96pp; median duration 1800s; censored 66.4%.
- Closers: {"unresolved": 2129, "kalshi_converged": 889, "sharp_caught_up": 190} — most gaps are unresolved within the 30-min snapshot window, so they mostly reflect snapshot timing, not tradable stale Kalshi quotes.

| Sport | gaps | events | mean |gap| | median duration (s) | censored |
|---|---:|---:|---:|---:|---:|
| NBA | 1385 | 584 | 10.79pp | 1800 | 59.7% |
| NCAAB | 14 | 4 | 9.21pp | 1800 | 50.0% |
| NFL | 131 | 79 | 12.32pp | 1800 | 72.5% |
| NHL | 1678 | 776 | 11.01pp | 1800 | 71.5% |

### 3.5 Game-state splits (score / timeout / injury)

Only 138 events overlapped the 2026-12 ESPN capture (19,276 rows); flags are heuristics from play-by-play text; injury flag count = 0 (untestable).

| Flag | move events with flag | stale at obs | followed | median conv (s) | without flag stale / followed |
|---|---:|---:|---:|---:|---|
| score | 89 | 37.1% | 14.6% | 264.0 | 25.4% / 7.3% |
| timeout | 58 | 25.9% | 13.8% | 444.0 | 25.9% / 7.4% |
| injury | 0 | n/a | n/a | n/a | 25.9% / 7.6% |

Score flags (n=89) show somewhat more staleness/following than non-flag moves, but n is small and flags are coarse.

### 3.6 Spreads/totals descriptive alignment

Exact-line snapshot match only: 639 rows / 335 events (Kalshi spreads/totals exist only for a 2026-27 subset). No outcome grading used; descriptive only.

| Market | rows | events | mean |gap| | median |gap| | within 1c | within 2c |
|---|---:|---:|---:|---:|---:|---:|
| spreads | 592 | 325 | 6.44pp | 1.69pp | 36.7% | 56.6% |
| totals | 47 | 35 | 10.42pp | 7.29pp | 10.6% | 14.9% |

## 4. Fillable-edge estimate (sharp lead → Kalshi stale, after spread/fee/latency)

Entry: if sharp fair > Kalshi mid by >= threshold at snapshot and still >= threshold at decision time, buy YES at Kalshi ask; if sharp fair < Kalshi mid, buy NO at 1 - Kalshi bid. Fee = exact `ceil(7*p*(1-p))/100`. Chronological 60/40 walk-forward split by ET date inside each cell. 30s and 60s latency collapse to the same next 1-min Kalshi bar (snapshot seconds ~:36); 120s uses the following bar.

| lag (s) | thr | all n | hit | mean entry | all ROI | wf_test n | wf_test hit | wf_test ROI | wf_test ROI 95% CI (gid) | 95% CI (date) | mtm5 (pp) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 30 | 0.02 | 2211 | 27.5% | 0.304 | -14.1% | 1091 | 24.7% | -21.2% | [-29.1%, -13.3%] | [-28.4%, -14.3%] | 0.31 |
| 30 | 0.03 | 1811 | 27.3% | 0.302 | -14.2% | 896 | 25.2% | -20.0% | [-29.1%, -11.0%] | [-28.2%, -11.0%] | 0.46 |
| 30 | 0.05 | 1398 | 27.0% | 0.298 | -13.9% | 705 | 24.5% | -20.8% | [-30.9%, -10.7%] | [-29.9%, -12.4%] | 0.69 |
| 60 | 0.02 | 2211 | 27.5% | 0.304 | -14.1% | 1091 | 24.7% | -21.2% | [-29.1%, -13.3%] | [-28.4%, -14.3%] | 0.31 |
| 60 | 0.03 | 1811 | 27.3% | 0.302 | -14.2% | 896 | 25.2% | -20.0% | [-29.1%, -11.0%] | [-28.2%, -11.0%] | 0.46 |
| 60 | 0.05 | 1398 | 27.0% | 0.298 | -13.9% | 705 | 24.5% | -20.8% | [-30.9%, -10.7%] | [-29.9%, -12.4%] | 0.69 |
| 120 | 0.02 | 2107 | 27.2% | 0.301 | -14.4% | 1058 | 24.5% | -21.8% | [-29.7%, -13.2%] | [-29.4%, -14.4%] | 0.43 |
| 120 | 0.03 | 1712 | 26.9% | 0.300 | -15.0% | 867 | 25.0% | -20.4% | [-29.6%, -11.5%] | [-28.0%, -12.6%] | 0.60 |
| 120 | 0.05 | 1315 | 26.3% | 0.298 | -16.2% | 649 | 23.9% | -23.7% | [-33.8%, -13.1%] | [-32.5%, -14.4%] | 0.81 |

Baseline (any gap, 60s, no threshold): n=3,041, hit 30.9%, ROI -10.6% (CI [-15.5%, -5.8%]).

**Read:** every cell is negative out of sample (-20% to -24%); clustered CIs are entirely below zero. The tiny positive 5-min mark-to-market move (+0.3 to +0.8pp) is far below fee+spread and does not survive settlement. There is no fillable edge from betting against Kalshi when it is behind a stale sharp snapshot.

## 5. Does the stale-quote flag improve live leg-hit accuracy? (Test 4a)

Snapshot-level h2h resolved legs: n=3,771 (events=1,343); stale flag on when |sharp fair - Kalshi mid| >= 2c. Season walk-forward: train 24-25 + 25-26, test 26-27 (n=1,649, 481 events).

| Model (OOS 26-27) | Brier | Log loss | ΔBrier vs Kalshi (95% event CI) | ΔLogLoss vs Kalshi (95% CI) |
|---|---:|---:|---|---|
| Kalshi mid (baseline) | 0.1550 | 0.4712 | — | — |
| Sharp de-vig fair | 0.1749 | 0.5234 | +0.0199 (CI [0.0144, 0.0252]) | +0.0523 (CI [0.0394, 0.0647]) |
| Train-fit blend of Kalshi + sharp | 0.1558 | 0.4741 | +0.0008 (CI [0.0004, 0.0011]) | +0.0029 (CI [0.0017, 0.0039]) |
| Train-fit linear gap adjustment | 0.1562 | 0.4760 | +0.0012 (CI [0.0007, 0.0017]) | +0.0048 (CI [0.0027, 0.0067]) |
| Train-fit flag-only slope adjustment | 0.1558 | 0.4742 | +0.0008 (CI [0.0004, 0.0012]) | +0.0030 (CI [0.0019, 0.0040]) |

**Expanding weekly walk-forward** (5 folds, pooled test n=3,628): Kalshi mean fold Brier 0.1772; sharp 0.1926 (worse in 5/5 folds); blend 0.1773 (worse in 5/5); flag slope 0.1776 (better in 2/5).

### Calibration on stale-leg cells

Direction = sharp-favored side (YES if sharp fair > Kalshi mid, else NO). `lift` = hit rate minus implied probability.

| Cell | n | hit rate | Kalshi-implied | Sharp-implied | lift vs Kalshi (CI) | lift vs Sharp (CI) | ΔBrier sharp-Kalshi (CI) |
|---|---:|---:|---:|---:|---|---|---|
| All resolved | 3,771 | 34.1% | 34.9% | 42.3% | -0.79pp ([-2.37, 0.76]pp) | -8.20pp ([-9.80, -6.66]pp) | +0.0159 ([0.0126, 0.0192]) |
| Stale flag ON (all) | 2,442 | 30.1% | 31.3% | 42.3% | -1.20pp ([-2.97, 0.46]pp) | -12.13pp ([-14.11, -10.46]pp) | +0.0245 ([0.0193, 0.0300]) |
| Stale flag OFF | 1,329 | 41.3% | 41.4% | 42.3% | -0.04pp ([-2.83, 2.99]pp) | -0.98pp ([-3.75, 2.07]pp) | +0.0001 ([-0.0005, 0.0007]) |
| Test 26-27 all | 1,649 | 31.2% | 33.2% | 39.7% | -2.06pp ([-4.54, 0.46]pp) | -8.55pp ([-11.07, -5.99]pp) | +0.0199 ([0.0144, 0.0252]) |
| Test 26-27 stale ON | 956 | 25.4% | 29.3% | 39.8% | -3.84pp ([-6.76, -0.90]pp) | -14.34pp ([-17.49, -11.23]pp) | +0.0341 ([0.0248, 0.0438]) |

By gap size (all resolved):

| |gap| bucket | n | hit | Kalshi implied | Sharp implied | lift vs Kalshi | lift vs Sharp |
|---|---:|---:|---:|---:|---|---|
| 2-5c | 902 | 32.0% | 32.6% | 35.7% | -0.51pp | -3.70pp |
| 5-10c | 539 | 27.8% | 31.1% | 38.4% | -3.23pp | -10.54pp |
| >10c | 1001 | 29.7% | 30.4% | 50.3% | -0.73pp | -20.59pp |

**Read:** Kalshi mid is well calibrated; the sharp-favored side underperforms both Kalshi mid and the sharp fair probability, and the gap grows with |gap| (>10c: sharp implied 50.3% vs actual 29.7%). The flag is anti-informative for leg-hit accuracy because the sharp snapshot is the stale series.

## 6. Does the flag improve cash-out decisions? (Test 4b; big-upside guard)

Proxy: liquidate at Kalshi bid minus exact ceil fee; hold = settlement y. Delta = cash-out proceeds - hold value (positive means cash-out is better). No real cash-out offer tape exists, so this is a Kalshi-bid proxy. Big-upside guard = never trigger cash-out when bid <= 20c.

| Rule (threshold) | triggered n (events) | mean delta vs hold (pp) | 95% event-cluster CI | share cash-out better | share hold better |
|---|---:|---:|---|---:|---:|
| Overpriced by >= thr → cash out (all) (thr 0.01) | 1301 (826) | -3.83 | [-6.40, -1.12] | 29.9% | 70.1% |
| Overpriced by >= thr → cash out (all) (thr 0.02) | 1050 (715) | -4.62 | [-7.54, -1.92] | 28.4% | 71.6% |
| Overpriced by >= thr → cash out (guard) (thr 0.02) | 1025 (699) | -4.85 | [-7.67, -2.11] | 26.8% | 73.2% |
| Underpriced by >= thr → cash out (all) (thr 0.02) | 1055 (719) | +0.03 | [-2.76, 2.67] | 68.2% | 28.2% |
| Underpriced by >= thr → cash out (guard) (thr 0.02) | 631 (490) | +0.32 | [-3.59, 4.07] | 59.0% | 41.0% |
| Overpriced by >= thr → cash out (all) (thr 0.03) | 870 (628) | -4.37 | [-7.31, -1.30] | 28.3% | 71.7% |
| Unconditional cash-out at snapshot | 3771 (1343) | -3.11 | [-5.04, -1.05] | 48.4% | 50.1% |
| Big-upside subset (bid<=20c), cash out vs hold | 718 (491) | -3.18 | [-5.95, -0.41] | 80.2% | 12.0% |

Threshold sensitivity (all rows, overpriced rule): thr 1c delta -3.83pp (CI [-6.40, -1.12]); thr 2c -4.62pp (CI [-7.54, -1.92]); thr 3c -4.37pp (CI [-7.31, -1.30]).

By season (overpriced 2c, all): 24-25 -6.96pp, 25-26 -3.88pp, 26-27 -5.37pp (CI [-9.02, -1.08]).

**Read:** cashing out when the stale sharp snapshot says Kalshi is overpriced loses ~4-5pp per trigger vs holding; unconditional early cash-out also loses. Big-upside tickets 'win' the cash-out 80% of the time (small locked gains) but lose -3.18pp on average vs holding because the 12% wins are large — this is exactly why the guard against earlier cash-outs on big-upside tickets must stay. The flag is not a safe cash-out trigger.

## 7. Counterargument tested head-on

Counterargument: *"Even if sharp snapshots are sparse, Kalshi could still underreact to big moves elsewhere; a stale-quote flag could improve live leg selection and let us cash out before Kalshi converges."*
- Tested directly: 69.7% of >=2c sharp moves were already in Kalshi at observation; only 25.9% left Kalshi behind. Betting the stale-sharp direction at 30/60/120s loses -20% to -24% OOS with CIs below zero. A flag adjustment degrades OOS Brier in both season and 5-fold weekly walk-forward. Sharp-overprice cash-out loses vs hold in every season and threshold. The counterargument does not hold on this tape.

## 8. Recommendation for live betting, leg selection and cash-out

**GO/NO-GO: NO-GO for a live actionable stale-quote feature.**
- **Live betting / execution:** do not add a sharp-lead stale-quote taker or maker strategy. No certified edge; all fillable-edge cells are negative after fee and latency.
- **Leg selection:** do not use a sharp-vs-Kalshi stale flag as a leg probability adjustment, veto, or boost. It degrades OOS Brier/log loss and stale-cell hit accuracy; Kalshi mid is the better calibrated input.
- **Cash-out:** do not trigger earlier cash-outs from the flag. It loses vs holding. Keep the hard rule: never force earlier cash-outs on big-upside tickets; if a future verified signal exists, use it only as one input, never as an automatic cash-out trigger.
- **Optional passive telemetry:** a display-only monitor of Kalshi-vs-PM divergence (Kalshi usually leads) is acceptable for awareness, not for orders. Re-open only with sub-5-minute sharp + PM tape, multi-season outcomes, and a pre-registered OOS test that beats Kalshi mid on Brier/log loss with clustered CIs.

## 9. Artifacts and hygiene

- Scripts: `research/freebuff_runs/xres_live_2136952075145838812_work/step1_build_panels.py`, `.../step2_analyze.py`, `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.py`, `research/freebuff_runs/xres_live_2136952075145838812_write_report.py`.
- Metrics: `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.json` (merged part1 + part2 + verdict/guardrails/coverage); `..._work/metrics_part1.json`, `..._work/metrics_part2.json`, `..._work/build_summary.json`.
- Report: `research/freebuff_runs/xres_live_2136952075145838812_cross_venue_leadlag.md`.
- Hygiene: deleted the 2.8 GB `pm_copy.db` read-only byte copy and temporary probe scripts/caches; only compact panels, metrics JSONs, and scripts remain. No prediction dumps were created. Shared input parquets and other studies' files untouched. No git commit/push. No protected DB writes; no live orders/APIs.
