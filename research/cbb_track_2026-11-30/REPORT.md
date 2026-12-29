# NCAAB pregame track — 30 Nov 2026 (America/Los_Angeles)

**Verdict: do not promote, and do not bet, any NCAAB market from this track.** Official T0 n_ask is 0 for this model, which is non-evidence, not a winner. On the already-exposed 2026-27 Kalshi sample through 28 Nov (last pre-start candle, starts no later than 2026-11-28T19:00Z), a ratings/pace/rest/travel/home-court model is *worse* than the Kalshi ask on winners, spreads, and totals. Intervals exclude zero. NCAAB Kalshi prices do not look like a softer version of NBA in these files.

Paper only. Nothing was placed, no RFQ was sent, and `data/cbb` was not written (mtime snapshot: 6,100 files, 0 added/removed/changed).

## 1. Counter-case (lead)

The hypothesis was that Kalshi men's college basketball has bigger price gaps than NBA. The priced sample that exists does not support that as an edge.

Liquidity is mixed, not uniformly hopeless, and not uniformly lush:

- **Winner candles** (last pre-start, 12,358 contracts / 6,175 games, Nov 2025–28 Nov 2026): 93.9% two-sided, median spread 0.01, median volume 1,302, 94.4% with positive volume. Moneyline books can be tight.
- **Spread candles** (16,948 / 2,123 games): 92.5% two-sided, median spread 0.02, but median volume 0 and only 29.6% with any volume. Alt rungs are thin.
- **Total candles** (20,426 / 2,121 games): 99.3% two-sided, median spread 0.02, median volume 0, only 25.7% with volume.
- **2026-27 last candles** (37,871 rows / 1,207 games / 28 Pacific dates, starts 2026-11-01 through 2026-11-28T19:00Z): 95.5% two-sided, median spread 0.02, median volume still 0 (32.2% positive volume).
- **Live snapshots** in `data/cbb/kalshi` (454 files, 1,459 latest tickers, fetched 4 Nov and 28 Nov UTC): 80.1% two-sided, median spread **0.18**, median volume 0, median sizes 100 × 112 when two-sided. Snapshot books are much wider than the candle closes. Candles have no size field.

Injury information is not in this model. 2026-27 sportsbook closes in the shared file are thin (140 games, all DraftKings explicit_close, fetched 4 Nov). The certified game-line snapshot (`research/gamelines_rebuild_2026_11_04/history_snapshot.json`) is stale for CBB; the live certified path abstains. That is the case to beat. We did not beat it.

## 2. Data coverage

Redirected prepare (reads `data/cbb`, writes only here) rebuilt `data/games.parquet`: season 2027 has **1,506 finals** (possessions 1,504), starts 1 Nov through 28 Nov 19:00Z, matching the 1,506 unique STATUS_FINAL events on the on-disk scoreboards. Shared `data/cbb/games.parquet` remains stale at 212 finals through 3 Nov. The Nov 28 college-pregame derivative had 1,530 finals (extra summaries); we did not copy that file over the shared table.

Schedules and boxes exist for ending-years 2023–2027. Closing lines: 5,445 / 5,763 / 5,748 / 140 games in 2024–2027. Historical CBB v2 forecasts: 17,418 games (seasons 2024–2026). 2026-27 replay forecasts: 1,504 games (days 1–27 Nov).

Timed Kalshi asks: `kalshi_pregame_prices.parquet` has 170,280 CBB candle rows, 6,190 games with a last pre-start quote, series KXNCAAMBGAME / SPREAD / TOTAL, starts 3 Nov 2025–28 Nov 2026. **No last-candle row has a start after T0** (2026-11-29 00:25:44 PST). A Nov 29 v2 shadow file froze 50 CBB forecasts at 2026-11-28T23:24:42Z, all starts after T0 and after generation, and 45 winner (125 all-series) Nov 29 snapshot events exist from the 28 Nov fetch — but those are an older unpromoted model, local scoreboards have **zero T0 finals**, and this travel-augmented track has **no pre-start p**. This model's T0 n_ask = 0.

## 3. Model

Leak-free residual on top of existing CBB v2 (opponent-adjusted offense/defense/tempo, pace, rest, shrunk home court, returning-minute priors). Added away/home travel miles and log miles (haversine from a Geonames cities15000 gazetteer, receipt in `data/gazetteer_receipt.json`), timezone-shift proxies, back-to-back flags, and missing-coordinate flags. Venue and prior home location use only earlier games. Ridge alpha 100, coefficients fit on seasons 2024–2026 only (n = 17,418). Season 2027 held out of the fit. The model reads no prices.

Gazetteer: 390 unique city/state pairs, 316 exact, 28 city-level with a state miss, 39 unmatched (10%), 351 with coordinates. Missing miles were zero-filled and flagged, as declared. Train margin RMSE 12.69 → 12.60; 2027 exposed finals (n = 1,477, all before T0) 15.13 → 15.04. Total RMSE is essentially unchanged and slightly worse on those finals (18.01 → 18.03). Travel is a small residual; the missing-flag coefficients are large and should not be over-interpreted.

## 4. Comparisons (exposed diagnostic — not promotion)

Sign convention matches the segment scoreboard: **model minus ask, negative would mean the model beats the ask.** Sample = same 2026 replay contracts as `research/college_pregame_2026-11-28` (last candle, 0 < bid ≤ ask < 1), starts through 28 Nov. Already examined in that report. Game-clustered 95% percentile bootstrap, 2,000 draws, seed 20261130.

| Market | Contracts / games | Model−ask Brier [95% CI] | Model−ask log loss [95% CI] | Hit−ask | Model−ask mean (MAE) | v2−ask Brier |
|---|---:|---|---|---:|---|---|
| Winner | 2,016 / 1,034 | +0.02283 [+0.01550, +0.02998] | +0.06932 [+0.05081, +0.08731] | −0.00807 | −0.0069 (0.117) | +0.02041 |
| Spread | 14,238 / 1,140 | +0.02214 [+0.01709, +0.02725] | +0.05941 [+0.04545, +0.07326] | −0.02387 | −0.0370 (0.114) | +0.02093 |
| Total | 19,008 / 1,145 | +0.00726 [+0.00385, +0.01072] | +0.01669 [+0.00738, +0.02595] | −0.02308 | −0.0280 (0.073) | +0.00679 |

The travel residual is slightly *worse* versus the ask than frozen v2 on all three cells. Midpoint scores are essentially the same story (model worse by ~0.023 / 0.023 / 0.008 Brier). A market-anchored blend fit on earlier-season Kalshi only (development window, ≥100 games) is almost the ask on winners (Brier +0.00008, CI includes 0) and still worse than the ask on spreads and totals. That is shrinkage toward a better price, not an independent edge.

Calibration vs ask is unkind to the model on favorites: on winner contracts with ask in 0.90–1.00 (n = 325), mean ask 0.960 and hit rate 0.978, but mean model 0.828. On 0.00–0.10 (n = 278), mean ask 0.046 and hit rate 0.022, mean model 0.167. The market is the closer forecast.

Sportsbook closes on 2027 exposed finals are context only and thin: 126 moneyline and 140 spread/total joins from the 140-row early-November file. Model minus no-vig close Brier is +0.0245 [+0.0071, +0.0409] on winners and +0.0594 [+0.0207, +0.0972] on spreads; totals +0.0110 [−0.0067, +0.0301] (interval includes 0). Not Kalshi n_ask, not a promotion sample.

Development-window spread/total rows (one sampled rung per older event) are in-sample for the travel fit and are labeled NON-EVIDENCE. They are not a holdout.

## 5. NCAAB vs NBA

Committed scoreboard rows: NBA props raw model−ask Brier +0.00608 [+0.00450, +0.00786]; NBA game-line spreads +0.0139 [+0.0008, +0.0265]. This track's exposed CBB winner/spread figures (~+0.023) are *worse* for the model than those NBA rows; CBB totals (+0.007) are in the same direction and similar in size to NBA props. Disagreement with the ask is real (winner MAE 0.12) but it is not an edge: hit minus ask is slightly negative (juice), and Brier/log loss favor the ask. **I do not find evidence that NCAAB Kalshi gaps are larger in a usable way than NBA.** Confidence is high on that statement for this model and this exposed sample; confidence is high that we have no sealed T0 timed-ask grade for this model; confidence is only moderate that a better travel/injury model would change the conclusion, because v2 without travel already lost by a similar margin.

## 6. Promotion rule and next step

This model's T0 n_ask = 0 → **NON-EVIDENCE**. The exposed 2026-27 Kalshi window is not a sealed holdout and does not count as a win. No cell is promoted.

Recommended next step (paper only; not run in this pass): start the preregistered shadow capture in `PREREG.md`. Before tip, log this model's p and Kalshi bid/ask/size/volume for winner, spread, and total. After at least 40 games or 14 Pacific dates with both p and ask observed before start, *and* settlements, take one declared look under the same metrics. Do not retune on that look. Do not hook Bet Placer. An existing Nov 29 v2 shadow is inventory only and should not be graded as this model.

Source numbers: `audit.json`, `results.json`, `data/coverage.json`, `data/gazetteer_receipt.json`. Protocol: `PREREG.md`.

## Factor-vs-actuals and shadow (30 Nov 2026 follow-up)

See `RESULTS_FACTORS.md` and `factor_results.json` for the factor layer (ratings, pace, home court, rest, travel vs actual margin/total/win, and vs market residuals). Ratings are real and already in the Kalshi mid on the exposed 2026-27 replay; rest and travel have real but confounded univariate associations and do not add over ratings on OOS RMSE (CI includes 0). This is not a T0 look.

Shadow capture is preregistered in `PREREG_SHADOW.md` (price-free custody; one sealed look at n_days >= 14 Pacific dates). 3-in-5 / true B2B are sealed-window only (IDEA-92); the Nov 1-28 travel residual was not rerun. Historical pull-when-leading from player boxes is missing (IDEA-93). Official n_ask remains 0. No daemon was started.

A dry-run of `shadow_capture.py --once --dry-run` on 2026-11-30 21:27 PT wrote 137 price-free forecasts, then 1,780 public Kalshi quotes, only under `shadow/`. `data/cbb` was unchanged. Do not schedule a daemon; the entry point is `cd /workspace/master-betting && /usr/bin/timeout 12m python3 research/cbb_track_2026-11-30/shadow_capture.py --once`.

## Addendum — official data rebuild (30 Nov 2026, ~10:06 PM PT)

The shared Nov 4 board used in the original prepare had been corrupted (0 finals).
Official `data/cbb` was rebuilt, this track was re-prepared, and `fit_eval.py`
was re-run. See `REBUILD_2026-11-30.md` and `pre_rebuild_note/`. Kalshi cell
counts are unchanged; model−ask Brier moved only slightly (winner +0.02283 →
+0.02239, spread +0.02214 → +0.02206, total +0.00726 → +0.00647) and is still
worse than the ask. T0 n_ask remains 0; still NON-EVIDENCE. No bets.
