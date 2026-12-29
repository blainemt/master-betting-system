# Starting-pitcher strikeouts and outs recorded: walk-forward backtest (Dec 8 2026)

Code: `features/starter_features.py` (as-of feature store), `backtests/k_outs_walkforward.py`. Raw results: `k_outs_results.json`, `k_outs_ladder_pick_calibration.json`. OOS predictions: `data/features/k_outs_oos_preds.parquet` (not tracked).

## Setup (no look-ahead)
- Unit: one regular or postseason start (about 4,940 per season; 2018-2026 box scores from the MLB Stats API).
- Features (35, all from games with `official_date` strictly before the game date; doubleheader game 1 never feeds game 2; asserted in code): shrunk career/season K per batter faced, last 3/5/10 starts (batters faced, outs, pitches, K), days rest, last-start pitches, opponent team K rate (shrunk to prior season), home-plate umpire K tendency, park K factor from prior seasons only, home/away, temperature, month, day/night, postseason flag.
- Walk-forward: test season T uses a LightGBM multiclass model trained on 2019..T-2, an isotonic calibrator per threshold fit on season T-1 predictions only, then applied unchanged to T. Tests: 2024, 2025, 2026 separately.
- Output: calibrated P(Y >= k) ladders. K rungs 2..10 (lines 1.5..9.5), outs rungs 10..21 (lines 9.5..20.5).
- Baselines: league (frequency of each rung in prior seasons); pitcher (K: Poisson with his shrunk season K/BF times recent batters faced; outs: normal around his last-10 average blended 70/30 with league).
- Caveat: features use the pitcher who actually started. In live use we use the probable pitcher (matched the actual starter in 99.8% of 2025 games); a scratch voids/invalidates the leg.
- **No historical K/outs prop prices exist free, so this measures probability quality, not profit.** The only price data for these markets is Kalshi 2026 (see `data/kalshi/`, candle sample in progress).

## Headline (all rungs pooled; log loss / Brier, lower is better)
| Target | Test season | Starts | Model (calibrated) | Model (raw) | Pitcher baseline | League baseline |
|---|---|---:|---|---|---|---|
| K | 2024 | 4,944 | 0.4153 / 0.1333 | 0.4140 / 0.1331 | 0.4291 / 0.1381 | 0.4615 / 0.1495 |
| K | 2025 | 4,954 | 0.4159 / 0.1330 | 0.4140 / 0.1328 | 0.4273 / 0.1371 | 0.4598 / 0.1487 |
| K | 2026 | 4,938 | 0.4047 / 0.1292 | 0.4028 / 0.1289 | 0.4152 / 0.1331 | 0.4632 / 0.1500 |
| Outs | 2024 | 4,944 | 0.4496 / 0.1441 | 0.4490 / 0.1443 | 0.4746 / 0.1537 | 0.5059 / 0.1653 |
| Outs | 2025 | 4,954 | 0.4407 / 0.1413 | 0.4403 / 0.1411 | 0.4712 / 0.1524 | 0.4972 / 0.1617 |
| Outs | 2026 | 4,938 | 0.4316 / 0.1385 | 0.4319 / 0.1385 | 0.4688 / 0.1514 | 0.5149 / 0.1691 |

Model beats the pitcher baseline in all 6 cells: K log loss about 3% better (0.012-0.013), outs about 6-8% better (0.025-0.037). Gains over league baseline are 10-16%.

## Calibration (calibrated model, 3 test seasons pooled; side probability = max(p, 1-p))
| Band | K: n | predicted | actual | Outs: n | predicted | actual |
|---|---:|---:|---:|---:|---:|---:|
| 60-70 | 17,354 | 65.1% | 65.1% | 23,987 | 65.1% | 65.4% |
| 70-75 | 11,264 | 72.8% | 72.7% | 12,087 | 72.5% | 72.8% |
| 75-80 | 7,862 | 77.2% | 78.1% | 15,927 | 77.7% | 78.2% |
| 80-85 | 14,108 | 82.6% | 81.9% | 24,455 | 82.6% | 82.2% |
| 85-90 | 15,166 | 87.5% | 87.9% | 28,253 | 87.6% | 87.9% |
| 90-95 | 20,660 | 92.7% | 92.3% | 30,008 | 92.7% | 93.1% |
Per season, 70-90% bands are within about 1.5 points almost everywhere (worst: K 2024 80-85 predicted 82.9 vs 81.3; outs 2026 80-85 82.7 vs 81.4; outs 2026 85-90 87.8 vs 87.1). Rows are rungs of the same start, so the real sample size is about 4,900 starts per season, not the bucket n; standard errors on a 75-85% bucket per season are roughly 0.6-1.0 points, so these gaps are inside noise.

## Ladder picks at a probability floor (one pick per start: the most aggressive rung whose calibrated p is at or above the floor)
| Floor | K over: predicted -> actual (2024 / 2025 / 2026) | typical line | Outs over: predicted -> actual | typical line |
|---|---|---|---|---|
| 70% | 77.9->77.2 / 77.4->77.1 / 77.6->76.3 | 3.5 (2.5 in 2026) | 76.1->76.3 / 78.4->77.9 / 76.8->74.8 | 14.5 |
| 75% | 83.1->82.8 / 81.5->81.1 / 82.5->81.4 | 2.5 | 79.6->80.2 / 81.2->80.6 / 81.1->78.9 | 14.5 |
| 80% | 87.0->86.3 / 87.1->86.5 / 85.0->84.0 | 2.5 | 83.9->85.3 / 82.7->82.4 / 83.7->81.5 | 12.5-13.5 |
| 85% | 90.1->90.3 / 90.3->89.7 / 90.3->89.7 | 1.5 | 87.1->88.5 / 88.0->87.7 / 88.3->86.7 | 11.5-12.5 |
Under-side picks (K under 6.5-7.5, outs under 18.5) track within about 2 points as well (e.g. K under floor 80: 85.1->82.9, 85.7->84.6, 84.9->84.9).

## Honest read
- Calibration is good where it matters for the 70-90% floors: pooled gaps are 0.1-0.9 points. In the 2026 outs over picks the model was about 2 points over-confident at the 70-80% floors; K over picks at 70-80% were about 0.3-1.2 points over-confident in 2025-26. The ladder picks lean slightly optimistic (typical gap -0.5 to -1 point, worse in 2026 outs), which matters for 40+ leg tickets (a 1-point bias per leg compounds to about 35% less hit rate over 40 legs).
- The isotonic recalibration step did not help: raw LightGBM probabilities have equal or slightly better log loss (K 0.414 vs 0.415). One season is too little data to fit 9-12 isotonic curves; use raw or pool calibration seasons.
- The 80-90% rungs are mostly "low line" overs (K 1.5-2.5, outs 11.5-13.5) and high under lines. Kalshi/Dabble prices on those rungs are near 85-95% already, so a calibrated model is necessary but **not shown to be profitable**. We cannot claim edge until we have prices (Kalshi 2026 candles are being collected for K and outs).
- Floor-test usable: K and outs rungs at p >= 75-85% are plentiful (about 4,500-4,900 picks/season at 75%), so a daily ladder has supply; correlation within a game and across a pitcher's rungs must be handled in parlay construction (same-pitcher rungs are not independent legs).

## Next fix to test
1. Remove isotonic or fit it on 2 pooled seasons; compare log loss and the 70-85% buckets (expect about +0.001 and smaller 2026 over-confidence).
2. Add Statcast pitch-level features per starter (as-of): whiff%, CSW%, K% by pitch type, velocity trend, and recent pitch-count leash; plus opposing lineup (confirmed batters) K rate vs handedness instead of team average. Target: K log loss -0.005, outs -0.005.
3. Test against Kalshi 2026 settled K/outs prices (hourly candles) for the first EV/edge read, using strictly the pre-game ask, with the calibrated p from the walk-forward file.

---
## Update (Dec 8 2026): calibration variants and first Kalshi edge test

### Fix #1: isotonic vs raw (mean log loss / Brier over all rungs; lower is better)
| Target | Season | iso1 (calib on T-1) | iso2 (calib on T-2,T-1 pooled) | raw_full (no calibration, train through T-1) |
|---|---|---|---|---|
| K | 2024 | 0.4153 / 0.1333 | 0.4167 / 0.1337 | **0.4123 / 0.1326** |
| K | 2025 | 0.4159 / 0.1330 | 0.4156 / 0.1331 | **0.4128 / 0.1323** |
| K | 2026 | 0.4048 / 0.1292 | 0.4051 / 0.1297 | **0.4018 / 0.1286** |
| Outs | 2024 | 0.4496 / 0.1441 | 0.4486 / 0.1443 | **0.4462 / 0.1433** |
| Outs | 2025 | 0.4407 / 0.1413 | 0.4414 / 0.1415 | **0.4386 / 0.1405** |
| Outs | 2026 | 0.4316 / 0.1385 | 0.4321 / 0.1389 | **0.4311 / 0.1383** |

Decision: drop isotonic. Raw LightGBM, trained on all seasons through T-1, wins every row; pooling over two seasons does not rescue isotonic (it also gives up a season of training data). Raw predictions were already close to calibrated.

### Fix #3: first Kalshi edge test (2026 settled KXMLBKS / KXMLBOUTS, raw_full predictions)
Method: join market to the walk-forward prediction for that pitcher-start, take the last hourly candle ending at or before first pitch (median 0.25 h before, 90th pct 0.67 h), buy YES at ask or NO at (1 - bid), fee = ceil(0.07 p (1-p) 100)/100 per contract (engine/venue.py formula, read only). Coverage: K 2,458 rungs, outs 2,237 rungs (about 95% of sampled/all settled markets). P/L is per $1 contract after fees; se is the standard error (rungs of one start are correlated, so true error is somewhat larger).

| Slice | n | model p | hit rate | avg cost incl. fee | realized P/L per contract (se) |
|---|---|---|---|---|---|
| K, buy YES, all | 2,458 | 0.447 | 0.447 | 0.470 | -0.024 (0.008) |
| K, buy NO, all | 2,458 | 0.553 | 0.553 | 0.587 | -0.034 (0.008) |
| K, YES, model EV>0 | 800 | 0.420 | 0.345 | 0.375 | -0.030 (0.014) |
| K, YES, model EV>5c | 263 | 0.436 | 0.319 | 0.342 | -0.023 (0.027) |
| K, NO, model EV>5c | 217 | 0.524 | 0.410 | 0.433 | -0.023 (0.031) |
| Outs, YES, all | 2,237 | 0.507 | 0.496 | 0.527 | -0.031 (0.010) |
| Outs, NO, all | 2,237 | 0.493 | 0.504 | 0.545 | -0.041 (0.010) |
| Outs, YES, model EV>5c | 440 | 0.618 | 0.482 | 0.505 | -0.023 (0.023) |
| Outs, NO, model EV>5c | 304 | 0.621 | 0.543 | 0.522 | +0.021 (0.028) |

Market calibration (YES ask vs hit): K 0.07->0.08, 0.18->0.16, 0.39->0.42, 0.60->0.58, 0.81->0.79, 0.93->0.92. Outs asks only span 30-70% (plus 24 rungs at 70-90%); the model saw many outs overs at 70%+ that the market priced near 55-60%, and those hit well below the model.
Brier vs Kalshi mid-price: K model 0.1632 vs market 0.1597; outs model 0.2467 vs market 0.2406. The market beats the model.

### Honest read
- No tradable edge yet. The model beats the league and pitcher-history baselines but not the Kalshi pregame price, and fees (about 2-3c per contract) make blind trades lose.
- Where the model "sees" edge (EV>5c), the realized result is no better than zero in 3 of 4 slices; the one positive slice (outs NO, +2.1c, n=304, se 2.8c) is well within noise and not a finding.
- Sample is one season (2026) and about 2.2-2.5k correlated rungs per series; it can only rule out large edges (more than roughly 5c), not small ones.
- Prices are within about 15 minutes of first pitch (close to the market's closing view), so this is a tough benchmark.

### Next fixes (in order)
1. Add what the market has and we do not: confirmed lineups (opposing handedness and K%), umpire strike zone, weather, and recent Statcast pitch-level form (velocity, whiff rate, pitch mix changes); these are the usual sources of pregame K/outs information.
2. Use the market price as a feature or shrink toward it (blend), and test whether the blend beats the mid in out-of-sample Brier before anything else.
3. Try earlier price snapshots (3-6 h before first pitch) where the market is less sharp, and test the same model there.
4. Extend the edge test to hits, total bases, HR, and the other KX series (settled data is already pulled), where the market is likely softer than strikeouts.

---
## Phase 3 (Dec 8 2026, evening): new starter features, market blend, earlier snapshots, batter props

### Data
- Statcast 2018-2026 all on Drive (2018 and 2022 finished tonight, size-verified, logged in DRIVE_ARCHIVE.csv). Raw pitch files are no longer kept locally; `scripts/agg_statcast.py` turns each season into compact per-game tables (`data/sc_agg/`, about 1.6 MB per season). Local data footprint is now about 190 MB.
- `pull_statcast.py` now sleeps 3 min and retries when free disk is below 5 GB (instead of aborting), and skips seasons already logged on Drive.
- Kalshi hourly candles added for a random 2,000 settled markets each of KXMLBHIT, KXMLBTB, KXMLBHR, KXMLBHRR.

### 1. Starter K/outs v2 features (raw LightGBM, train through T-1)
New as-of features (`features/starter_features_v2.py`, 52 added): Statcast whiff%, CSW%, K%, zone and chase rates (career and season, shrunk), usage/whiff/K share by pitch group (fastball, breaking, offspeed), velocity level and trend (last start, last 3, season vs career), rolling 3/5-start whiff/CSW/K, pitch-count leash (max of last 5, share of 100+ pitch starts, team's starter pitches per start), **confirmed lineup** (opponent's actual starting nine) K rate / whiff / xwOBA vs the starter's hand weighted by lineup slot, platoon count, rookies, and ump x weather (ump called-strike rate on takes, temp, wind out/cross, roof, interactions).

Mean log loss / Brier over all rungs (lower is better):
| Target | Season | raw_full (v1 features) | raw_v2 |
|---|---|---|---|
| K | 2024 | 0.4123 / 0.1326 | **0.4058 / 0.1302** |
| K | 2025 | 0.4128 / 0.1323 | **0.4081 / 0.1308** |
| K | 2026 | 0.4018 / 0.1286 | **0.3970 / 0.1270** |
| Outs | 2024 | 0.4461 / 0.1433 | 0.4458 / 0.1432 |
| Outs | 2025 | 0.4386 / 0.1405 | 0.4378 / 0.1403 |
| Outs | 2026 | 0.4311 / 0.1383 | 0.4318 / 0.1384 |
K improves about 1.2-1.6% in log loss every season; outs are unchanged. 2026 K calibration stays tight (e.g. 70-75% band 72.6 vs 73.5 hit, 85-90% 87.6 vs 88.4, n = 3-5k rungs each).

### 2-3. Kalshi 2026: market blend and earlier snapshot (raw_v2 predictions)
Blend = logistic regression on [logit(model), logit(mid)], refit each month on earlier months only, tested on the next month (May-Oct). '3-6h' = last hourly candle 3-6 h before first pitch (median 3.25 h). Differences are model (or blend) minus Kalshi mid; negative = better than the market. SEs are clustered by player-game.

| Series / snapshot | n rungs | Brier model - mid (se) | blend - mid on test months (se) |
|---|---|---|---|
| K, pregame (0.25 h) | 2,462 | +0.0019 (0.0012) | +0.0009 (0.0008) |
| K, 3-6 h | 2,392 | +0.0007 (0.0013) | +0.0006 (0.0010) |
| Outs, pregame | 2,237 | +0.0081 (0.0021) | +0.0022 (0.0011) |
| Outs, 3-6 h | 2,159 | +0.0063 (0.0021) | +0.0023 (0.0011) |
Read: the new features close most of the K gap (v1 was +0.0035 at pregame), and 3-6 h before first pitch the K model is statistically tied with Kalshi. The blend never beats the mid out of sample; the market already contains what the model knows. Outs: market clearly better.
EV after fees, model-EV > 5c trades: K pregame YES +1.1c (n=285, se 2.6c), K 3-6 h YES +1.8c (n=307, se 2.5c); outs YES -4c (n~500, se 2.2c). Blend-selected trades: all within noise, mostly negative. Blind trading loses 2-4c per contract everywhere.

### 4. Batter props: hits, total bases, HR, H+R+RBI
Features (`features/batter_features.py`, 68): box-score per-PA rates (career/season, shrunk), last-15-game form, Statcast quality (xwOBA overall / vs SP hand / season, barrel%, hard-hit%, EV, xBA per BBE, whiff%, K% and HR% vs hand), platoon edge, lineup slot from the confirmed lineup and expected PA, opposing SP (K%, xwOBA, HR%, barrel%, hits allowed, expected batters faced), opposing bullpen season-to-date xwOBA/K%, Savant park index (3-yr window ending the previous season), weather, and the closing total / win probability (consensus of free sources) with a derived team implied total.
Walk-forward (train 2019..T-1, test T; about 44.5k starting-batter games per season), mean log loss over rungs:
| Target | 2024 model / best baseline | 2025 | 2026 |
|---|---|---|---|
| Hits (1+,2+,3+) | 0.4516 / 0.4548 | 0.4550 / 0.4588 | 0.4520 / 0.4554 |
| Total bases (1+..5+) | 0.4884 / 0.4927 | 0.4916 / 0.4958 | 0.4878 / 0.4917 |
| HR (1+,2+) | 0.1924 / 0.1939 | 0.1982 / 0.1989 | 0.1932 / 0.1946 |
| H+R+RBI (1+..5+) | 0.5295 / 0.5341 | 0.5322 / 0.5367 | 0.5310 / 0.5349 |
Baselines: league rate by lineup slot, and Poisson(expected PA x shrunk season rate). The model beats both every season by about 0.7-1%. Top drivers: expected PA (slot), recent PA per game, team implied total, opposing SP K%. Calibration is good in the 40-70% range; the top bucket runs about 2 points hot (e.g. 1+ hits at 70-80%: predicted 72.5, hit 70.2; HR 20-30%: 23.1 vs 20.7).

Kalshi 2026 (random 2,000-market candle sample per series; 2,315-2,546 matched rungs; pregame n 1,827-1,964):
| Series, pregame | spread (avg) | Brier model - mid (se) | same, only spread <= 4c (n) |
|---|---|---|---|
| Hits | 2.7c | -0.0007 (0.0006) | +0.0001 (1,542) |
| Total bases | 4.5c | -0.0012 (0.0007) | +0.0002 (1,216) |
| HR | 1.4c | +0.0003 (0.0003) | +0.0005 (1,900) |
| H+R+RBI | 6.5c | **-0.0026 (0.0012)** | +0.0007 (1,164) |
Read: the batter model scores as well as or slightly better than the Kalshi mid, but only because wide-spread markets have a noisy mid; on tight markets it is tied or a hair worse. After paying the ask plus fees, very few rungs clear +3c model EV (n = 4-65 per series), and their results are noise (se 5-16c). Blind trading loses 1-7c per contract. The 3-6 h comparison is not fair to the market for batters (the model uses the confirmed lineup and closing total, which are not known 3-6 h out), so it is not counted.

### Honest bottom line
- Improved: K model (about 1.5% log loss, now tied with Kalshi 3-6 h out); new batter model beats simple baselines in all 3 test seasons.
- Beats the market out of sample: nothing tradable. The closest results are (a) K model at 3-6 h, Brier tied with the mid (diff +0.0007, se 0.0013, n 2,392), and (b) H+R+RBI pregame, Brier better than the mid by 0.0026 (se 0.0012, n 1,964), which vanishes on tight-spread markets and does not survive the spread plus fees.
- One season of Kalshi history (2026) and correlated rungs: we can rule out large edges, not small ones.

### Next steps
1. Price at the bid/ask we'd actually get with limit orders (maker, lower fee) rather than crossing the spread; re-run EV for the K model 3-6 h and batter props with a resting-order fill model (fill only if a later candle trades through our price).
2. Batter model at 3-6 h needs projected (not confirmed) lineups: build a lineup projector from the previous games' lineups so the earlier snapshot is fair.
3. Outs: add manager hook / bullpen rest features (relievers' recent workload) and pitch efficiency; it is the weakest market vs Kalshi.
4. Pull candles for the remaining HIT/TB/HR/HRR markets (only about 1.5% sampled) to tighten SEs, then re-test the narrow candidates above.

---
## Phase 4 (Dec 8 2026, 7-8:15 PM PT): fair 3-6 h tests, maker orders, outs fatigue/hook  — maker results PARTIAL

### Broad candle pull (still running)
`scripts/pull_kalshi_candles2.py` pulls hourly OHLC (bid, ask, trade price) for settled rungs with volume >= 100 into compact parquet (`data/kalshi/candles2/`). Kalshi only serves archived 2026 markets one ticker per request (the batch endpoint covers only markets settled after its Oct 9 cutoff), so this is about 130 markets/min per series. Targets: KS 16k, HIT/TB/HRR 14k, HR 12k. **At this write-up about 1,400-1,600 per series were done**; the full set finishes around 10 PM PT. Everything below marked "partial" uses that subset.

### 3. Projected lineups (no confirmed-lineup information)
`features/proj_lineup.py`: for every batter who appeared, as-of (earlier dates only) share of the team's last 10 / 30 games he started, starts vs the opposing SP's hand (last 20 such games), mean slot in last 10 starts, last slot, games since last start. Start-rate alone ranks who starts with AUC 0.78.
`batter_walkforward.py proj`: trained on every batter who appeared (Kalshi voids DNP markets as 'scalar', so conditioning on appearing is correct), with the confirmed slot, expected PA from the confirmed slot and the closing line removed; projected slot and the opening line used instead. It still beats the baselines (league-by-projected-slot, Poisson on projected PA) every season, about 2% log loss (e.g. 2026 hits 0.4273 vs 0.4372; HR 0.1758 vs 0.1788; n = 51-52k per season).
Fair 3-6 h taker test (legacy 2,000-market sample; model minus mid Brier, negative = model better; se clustered by player-game):
| Market | n rungs quoted 3-6 h | Brier model - mid (se) | avg spread |
|---|---|---|---|
| Hits | 488 | -0.0021 (0.0021) | 5.3c |
| Total bases | 506 | +0.0035 (0.0025) | 8.3c |
| HR | 540 | -0.0020 (0.0014) | 3.3c |
| H+R+RBI | 582 | -0.0017 (0.0029) | 10.0c |
None is beyond 2 SE. Taking the ask when model EV > 0 at 3-6 h: hits NO +8.7c (n=51, se 5.6c), everything else within noise or negative. Only about 1 in 5 batter rungs has a two-sided quote 3-6 h out.

### K without lineup features (fair at 3-6 h)
`k_outs_walkforward.py raw_v2nolu` (v2 minus confirmed-lineup features): 2026 K log loss 0.4000 (v1 0.4018, v2 with lineup 0.3970), so the confirmed lineup is most of the v2 gain. At 3-6 h vs Kalshi: Brier 0.1630 vs mid 0.1621 (tied; n 2,392). Taker trades where model EV > 5c: YES +4.1c (n=313, se 2.6c), NO +4.3c (n=198, se 3.4c). Both about 1.3-1.6 SE, chosen among many slices; not significant. At first pitch the same rules give +0.5c and +1.2c.

### 4. Outs: bullpen fatigue + manager hook (`features/starter_features_v3.py`)
Added: relief pitches / relievers used / heavy-use relievers over D-1, D-2..1, D-3..1, back-to-back relievers, and team-season hook tendency (outs per start, share under 15 outs, quick hooks under 85 pitches with <= 2 runs, 3rd-time-through share, pitches at removal when pitching well, plus the previous season), all as-of.
Walk-forward outs log loss: 2024 0.4458 -> 0.4445, 2025 0.4378 -> 0.4369, 2026 0.4318 -> 0.4308 (about -0.2 to -0.3%). Kalshi comparison unchanged: Brier 0.2488 vs mid 0.2406 at first pitch, 0.2499 vs 0.2436 at 3-6 h (n 2,237 / 2,159); model-EV > 5c YES trades lose 3-4c (se 2.2-2.3c). The market stays clearly better on outs.

### 2. Maker-order simulation (PARTIAL: about 1,300 K and 520-760 batter rungs quoted 3-6 h out)
Rule (`backtests/kalshi_maker_sim.py`): at the last candle 3-6 h before first pitch, post a YES bid at model p minus margin (and separately a NO bid at 1 - p minus margin), never crossing the book. Count a fill only if a later pregame candle shows a trade strictly through our price (a trade at our price does not count). Fee cases: maker 0, maker 0.0175 p(1-p) rounded up (Kalshi's published maker formula; engine/venue.py has only the taker 0.07 formula), and the venue.py taker formula as a worst case. Predictions: K raw_v2nolu; batters proj (both lineup-free).
K (1,317 orders per side):
| Side, margin | fill rate | win rate all orders -> filled | P/L per fill, no maker fee (se) | with 1.75% maker fee |
|---|---|---|---|---|
| YES 0c | 21.7% | 44.3% -> 46.9% | -0.5c (2.6c) | -1.5c |
| YES 4c | 13.3% | 46.0% -> 43.5% | -1.7c (3.4c) | -2.7c |
| YES 8c | 7.3% | 48.9% -> 38.4% | -5.1c (4.6c) | -6.1c |
| NO 0c | 28.3% | 55.7% -> 53.2% | +1.2c (2.1c) | +0.2c |
| NO 4c | 14.6% | 56.2% -> 47.6% | 0.0c (3.1c) | -1.0c |
| NO 8c | 7.8% | 58.6% -> 45.8% | +0.2c (4.3c) | -0.8c |
Batters, best cell per market (margin 0 unless noted): hits YES +0.3c per fill (n 51 fills, se 6.1c); TB NO +0.2c (223 fills, se 3.1c); HR NO -2.0c (171 fills, se 2.3c); HRR NO -1.8c (228 fills, se 3.2c). Wider margins fill rarely (1-10%) and lose more.
Adverse selection is strong and consistent: the further below fair we rest, the worse the filled orders do relative to all orders (K YES win rate falls from 46.9% on fills at margin 0 to 38.4% at 8c; HRR NO from 50.9% to 17.6%). Fills happen when informed flow moves the price through us (lineup news, scratches).

### Bottom line (phase 4)
- No strategy shows positive EV beyond 2 SE out of sample. Best: K NO maker at fair value, +1.2c per fill (se 2.1c, 372 fills, partial sample) before fees, about zero after the 1.75% maker fee.
- Improved: projected-lineup batter model (fair, still beats baselines by about 2%), outs log loss -0.2 to -0.3%.
- Rerun when candles finish: `python3 backtests/kalshi_maker_sim.py full_k data/features/k_outs_oos_preds_raw_v2nolu.parquet KXMLBKS:k:pit` and `... full_bat data/features/batter_oos_preds_proj.parquet KXMLBHIT:hit:bat_all KXMLBTB:tb:bat_all KXMLBHR:hr:bat_all KXMLBHRR:hrr:bat_all`.
- Next: (1) finish the full maker run (about 10x the fills) to see whether K NO at fair holds; (2) a news-aware cancel rule (pull resting orders when the lineup posts or the price moves 3c+), since adverse selection is the main loss; (3) stop investing in outs vs Kalshi.
