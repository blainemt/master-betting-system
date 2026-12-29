# FBQ-731 (AP-2026-12-26-0022 / CoS-098 / CLA-006 §5.6): Minute-Scale Cross-Venue Price-Discovery Lag & Polymarket Sharp-Wallet Steam -> 35-70c Kalshi Hidden Locks

**Date:** 2026-12-26 | **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | **Stage 1 kill test:** FAIL (fail-closed) | Research only; no bets, no APIs, no live wiring, no SQLite writes.

## 1. Objective and headline result

Test CLA-006 §5.6 price-only hypothesis: sharp 5-minute sportsbook steam (The Odds API) and verified Polymarket sharp-wallet orderflow (`80520184c`) lead Kalshi 1-minute candlesticks / `quote_time_log` prints in rung-probability space by `delta_p_rung >= exact_ceil_fee + half_spread`, enough to yield positive-EV 35-70c taker singles and 2-leg combos.

**Headline:** The local inputs required for a minute-scale cross-venue lag test do **not** exist in the allowed read-only sources. Stage 1 cannot confirm any executable cross-venue lead (0 timestamp-overlapping Odds API/Kalshi events; 0 local Polymarket orderflow; 0 Kalshi 1-minute candles; 0 measurable Kalshi rung-probability pairs at T+1m, T+3m, T+5m). At the finest measurable local Kalshi cadence (median 30.2 min), only **1.0%** of 35-70c rung-probability steps clear `ceil_fee + half_spread` (mean |delta_p| 0.0032 vs mean threshold 0.0289). Stage 2 diagnostic OOS cells meeting the promotion bar = **0/18 wf_test cells** (33 total cells); BH/Holm-significant formal tests = **0/66**. Fail-closed **NO EDGE**.

## 2. Stage 0 — Data availability audit

| Input | Verified local state |
|---|---|
| `data/odds_hist.db` (read-only URI) | Tables `events, prop_lines, ledger, runs`; 689,912 prop_lines rows; player-prop markets only (0 game-level markets); 2,248 events, only **343** with >=2 snapshots, max **4** snapshots/event, 0 events with >=6 snapshots; snapshot gap median **355 min** (p10 350, min 4.97 min, frac gaps <=5.5 min = 0.042); snapshot range `2023-09-08..2026-10-21`; snapshots inside Dec-2026 Kalshi window = **0**; 5-min tape available = **False** |
| Kalshi candlestick caches | 1-hour candles only (step mode **3600s**); `scout396_kalshi_nba_ml_1p5_candles.json` 142 tickers (138 non-empty), `scout319_candle_px_cache.json` 3,415 tickers, `scout318b_candle_cache.json` (volumes); 16 ET candle dates (`2026-11-30..12-09`, `2026-12-18..12-23`); **1-minute candles available = False** |
| Polymarket sharp-wallet `80520184c` | No local derived orderflow tape in allowed inputs; `pm.db` excluded by hard rule (never opened); `research/strategy_lab/shadow_quotes.db` = **0 bytes**; `fbq404_work/shadow_sim.parquet` = 9,989 rows, 10 ET dates, 435 gids |
| `quote_time_log` (F3 Kalshi tape) | 3,032,158 rows, 523 snapshots, 68,645 tickers, 1,122 games, `2026-12-03..2026-12-26`; snapshot cadence median **30.1 min** (p10 24.6, p90 36.7, min 11.7, frac gaps <=15 min = **0.0019**); candles/cadence cannot resolve T+1/3/5m |

## 3. F3 coverage and CoS-064 guardrails

- **Panel:** settled valid rows = **482,440**; distinct settled ticker-sides = **29,469**; games = **935**; ET `slate_date` = **20** (`2026-12-03..2026-12-25`); sports = NBA 267,067 / NCAAB 183,276 / NHL 32,097; 35-70c mid-band rows = 49,256.
- **F3 coverage gate = True** (>=15 ET dates and >=23,000 settled ticker-sides; count 20 dates / 29,469 legs). Nov 28-29 excluded (0 rows after filter).
- **ET alignment:** `game_start_utc` converted to `America/New_York` for `slate_date`; no raw UTC `[:10]` slicing.
- **Guardrail 1:** `translated_main_fair` used = **0**; F3 uses only real two-sided Kalshi quotes joined to `results.jsonl` (`result in {yes,no}`; scalar/void dropped).
- **Fees/quotes:** spread <= 0.05; exact ceil taker fee `ceil(7*p*(1-p))/100`; DNP/scalar-void excluded; taker entries at real Kalshi ask.
- **Guardrail 3:** maker fill-conditional diagnostic run on `fbq404_work/shadow_sim.parquet` via `maker_fill_simulator.py` (10 ET dates < 15 -> `maker_claim_allowed=False`, diagnostic only).
- **SGP/RFQ guardrail:** no same-player SGP / RFQ / 2-leg claims were made; nth-root smearing and `pA*pB` banned.

## 4. Stage 1 — Kill test (cross-venue timestamped lag in rung-probability space)

**Cross-venue overlap = 0 events.** Odds API `odds_hist.db` has 0 snapshots in the Dec-2026 Kalshi window and no 5-min cadence; Polymarket sharp-wallet orderflow is absent locally; Kalshi 1-min candles are absent locally (caches are 1-hour candles).

**Horizon-resolvability and exceed-fraction (35-70c band, Kalshi own tape, threshold = exact ceil fee + 0.5*spread):**

| Horizon | measurable pairs | frac |delta_p_rung| >= fee+half_spread | frac tradable ask step |
|---|---:|---:|---:|
| T+1m | 0 | — | — |
| T+3m | 0 | — | — |
| T+5m | 0 | — | — |
| T+15m | 118 | 0.0000 | 0.0000 |

**Finest measurable Kalshi own-tape step distribution:** 45,152 consecutive pairs in the 35-70c band; consecutive gap min 11.7m / p10 24.6m / median **30.2m** / p90 36.8m; pairs <=1m/<=3m/<=5m = 0/0/0; <=15m = 118.

| Gap bucket | n pairs | frac exceed mid | frac exceed ask | mean |delta_mid| | mean threshold |
|---|---:|---:|---:|---:|---:|
| 0-5m | 0 | — | — | — | — |
| 5-15m | 118 | 0.0000 | 0.0000 | 0.0014 | 0.0263 |
| 15-45m | 42,747 | 0.0101 | 0.0107 | 0.0032 | 0.0289 |
| 45-120m | 737 | 0.0448 | 0.0543 | 0.0093 | 0.0358 |
| >120m | 1,550 | 0.1787 | 0.1897 | 0.0185 | 0.0343 |
| **All 35-70c** | **45,152** | **0.0164** | **0.0175** | **0.0038** | **0.0291** |

Stage 1 verdict: **not confirmed** (`stage1_lag_confirmed=False`). No executable cross-venue lag can be established, and at the shortest measurable cadence rung moves die far inside fee+half-spread. Fail-closed to NO EDGE.

## 5. Stage 2 — Fail-closed diagnostic OOS taker test (F3 real Kalshi asks, 35-70c)

All arms are strictly causal local-tape diagnostics (they are **not** cross-venue lag tests; Stage 1 failed). Chronological expanding split on ET `slate_date`: train = 10 dates `2026-12-03..12-12`; test = 10 dates `2026-12-13..2026-12-25` (zero date overlap, max train < min test). CV3 volume threshold calibrated on train only (`q75(dvol)=142.33`). Bootstrap B=2000, gid- and ET-date-clustered; global BH/Holm across 66 formal tests (ROI one-sided max clustered p + dBrier two-sided).

| Arm (wf_test, ALL sides) | n | games | dates | hit | mean ask | ROI post-fee | ROI 95% CI gid | ROI 95% CI date | dBrier vs mid | BH / Holm q_min |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| LAG_CONT (follow prior 30m move) | 278 | 108 | 10 | 0.4712 | 0.4914 | -0.0786 | [-0.2014, 0.0413] | [-0.2334, 0.0570] | +0.00582 | 1.000 / 1.000 |
| LAG_REV (fade prior 30m move) | 309 | 110 | 10 | 0.5663 | 0.5660 | -0.0336 | [-0.1336, 0.0623] | [-0.1525, 0.1020] | +0.00684 | 0.799 / 1.000 |
| CV1_STALE_MID (ask lags prior rung prob) | 354 | 128 | 10 | 0.5311 | 0.5673 | -0.0958 | [-0.2071, 0.0160] | [-0.2288, 0.0605] | +0.00977 | 0.799 / 1.000 |
| CV2_BOOK_IMB (bid/ask size skew) | 13,416 | 340 | 10 | 0.5558 | 0.5585 | -0.0392 | [-0.0746, -0.0051] | [-0.0677, -0.0176] | +0.00193 | 0.799 / 1.000 |
| CV3_VOLUME (volume-confirmed move) | 155 | 61 | 10 | 0.4903 | 0.4802 | -0.0197 | [-0.2117, 0.1729] | [-0.2485, 0.1489] | +0.00282 | 1.000 / 1.000 |
| D0_MID_TAKER (all band, p_model=mid) | 38,712 | 344 | 10 | 0.5390 | 0.5451 | -0.0462 | [-0.0598, -0.0326] | [-0.0565, -0.0361] | 0.00000 | 1.000 / 1.000 |

- Full-F3 fixed-rule cells (zero-refit, 20 dates): LAG_CONT ALL n=515 ROI -0.0635; LAG_REV ALL n=559 ROI -0.0306; CV1_STALE_MID ALL n=707 ROI -0.0657; CV2_BOOK_IMB ALL n=30,444 ROI -0.0202; D0 baseline ALL n=89,640 ROI -0.0470. All CIs cross 0 or are negative; all dBrier >= 0 (worse than Kalshi mid) or trivial.
- **Best cell** (descriptive, not promotable): LAG_CONT full_f3 NO n=203 ROI +0.0420, CI gid [-0.1194, 0.1902], CI date [-0.1208, 0.1848], BH q=1.000, Holm q=1.000.
- **Strict promotion bar** (`ROI >= +2.0%`, both clustered CI lower bounds > 0, dBrier < 0, BH & Holm q <= 0.05, Stage 1 pass): **0 cells**. BH<=0.05 = 0/66; Holm<=0.05 = 0/66.

## 6. Counterargument tested head-on

Counterargument: *"Cross-venue minute-scale lead cannot be monetized because Kalshi rung moves at the finest measurable cadence do not clear fee+half-spread, and absent minute-scale local inputs cannot confirm a lead."*
- Tested via the own-tape step distribution: 15-45m bucket frac exceed fee+half-spread = **0.0101** (mid) / **0.0107** (ask); mean |delta_mid| = **0.0032** vs mean threshold **0.0289** (about 9x inside). All-band frac exceed = **0.0164**. The counterargument holds; no material edge is hidden inside the fee+spread band at the finest local resolution.

## 7. Maker fill-conditional diagnostic (Guardrail 3; diagnostic only)

`fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded; not searched): 9,989 rows, 435 gids, **10 ET dates (< 15) -> maker_claim_allowed=False**.
- 35-70c ask band: n=2,246, fills=435 (fill rate 0.194), ask_crosses_bid_pretip rate 0.126; y_all 0.5303, y_fill 0.5195, adverse selection y_fill - y_all = **-1.07pp**; fill-conditional maker ROI (ceil maker fee, L=bid) = **-1.06%** (gid CI [-13.46%, +10.85%], date CI [-10.56%, +8.70%]).
- ALL35-95 band: n=5,658, fills=865, adverse = -5.09pp, roi_fill_ceil = -0.43%. No maker ROI claim is made.

## 8. Verdict and fail-closed rationale

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`, `promotion_met=False`). Fail-closed per gate: Stage 1 cannot confirm an executable cross-venue minute-scale lag exceeding fee+half-spread (zero overlapping Odds API / Polymarket / 1-min Kalshi inputs; zero resolvable pairs at T+1/3/5m; T+15m exceed-fraction 0.0), and Stage 2 has zero cells meeting the strict +2% ROI + clustered CI + dBrier + BH/Holm bar. F3 coverage gate = True (20 ET dates, 29,469 settled legs).

## 9. Artifacts and hygiene

- Script: `research/freebuff_runs/fbq731_ap_2026_12_26_0022_minute_scale_cross_venue_lag_polymarket_sharp_steam.py`
- Metrics: `research/freebuff_runs/fbq731_ap_2026_12_26_0022_minute_scale_cross_venue_lag_polymarket_sharp_steam.json`
- Report: `research/freebuff_runs/fbq731_ap_2026_12_26_0022_minute_scale_cross_venue_lag_polymarket_sharp_steam.md`
- OOS predictions CSV (`p_model,p_market,outcome,date,gid` + arm/side/ticker/ask/fee/roi): `research/freebuff_runs/fbq731_ap_2026_12_26_0022_minute_scale_cross_venue_lag_polymarket_sharp_steam_preds.csv` (14,512 rows; test-fold arms only; compact)
- Read-only SQLite (`odds_hist.db` via `?mode=ro`); no writes; `pm.db`/`master.db`/`snapshots.db`/WAL/SHM untouched; no recorders/daemons/models/APIs/bets/secrets; no intermediate/variant raw dumps left; no git commit/push.
