# Preregistration: forward score of frozen `live_gauss_ncaab_v1` against the in-game Kalshi ask

**Status: FROZEN as committed (commit that removes the DRAFT label). Not registered. Nothing graded at freeze time.** Paper only. Frozen 2026-12-16 ~8:18 AM PT by Live-Game Model. Any later change is a new prereg version and must be committed before scoring under it.
Written 2026-12-16 ~8:16 AM PT by Live-Game Model. It becomes binding only when it is committed with the DRAFT label removed,
and that commit must come before any model-vs-ask number for this rule is computed.
Design prereg: `PREREG_live_gauss_v1.md`. Scoring protocol: `PREREG_live_p_scoring_v1.md`.
Model: `research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/` (`FREEZE.json` frozen_at_utc 2026-12-11T11:26:47Z = Dec 11 3:26:47 AM PT).
sha256 re-checked on Dec 16: `model.py` 531b4ff0...6754 and `params.json` c7fc9cc5...d914, both match FREEZE.json.
The rule is **not** in `live_p/RULES.json`, and this draft does not add it.

## 1. Data question (answered Dec 16, read-only)

In-game NCAAB Kalshi prices **do exist** in two readable places. Neither `master.db` nor `snapshots.db` has any.

| source | in-game NCAAB Kalshi prices? | detail |
|---|---|---|
| `data/master.db` `quotes` | **No** | Full group-by of league x book: leagues are only mlb, nba, nfl, nhl. There is no cbb/ncaab league. The 244 captured NCAAB ESPN event_ids have 0 quote rows. |
| `data/snapshots.db` `kalshi_ladder_snapshot` | **No** | Full scan of all 3,996,416 rows: leagues are only nba, nfl, nhl, and no series contains "NCAA". `kalshi_offer_capture`, `kalshi_offer_page`, `line_snapshot` and `kalshi_alt_series_run` are also nba/nfl/nhl only. |
| `data/cbb/kalshi/` | No | 454 files, all fetched Nov 4 or Nov 28 (pregame era, before the freeze). |
| `research/live_game/forward/ladder_2026-12-15/kalshi_hist/` | No | NBA only: 1,768 candle files (KXNBASPREAD/KXNBATOTAL) and 56 market files. |
| **`research/ncaab/capture/quotes.jsonl`** (NCAAB specialist capture, designed for pre-tip) | **Yes** | It polls `status=open` markets about every 30 min, and markets stay `active` during games. 1,282,977 rows, 688 observation times, Dec 1 7:50 AM PT to Dec 16 8:11 AM PT. Capture gap: Dec 14 2:28 AM PT to Dec 15 9:06 PM PT. |
| **Public Kalshi 1-min candlesticks** (historical, same endpoint the NBA candle grid used) | **Yes** | Checked with 6 public GETs in total. `KXNCAAMBGAME-26DEC12GWBC-GW`: 150 one-minute candles from 9:00 to 11:29 AM PT Dec 12, 148 with volume > 0. `KXNCAAMBTOTAL-26DEC12GWBC-145`: 143 candles. Both carry yes_bid/yes_ask closes. |

Stored in-game observations in `quotes.jsonl`. An observation counts as live when the latest `research/live_game/capture` NCAAB state row
at or before `observed_at` has status `in`, is not final, and is at most 180 s old. The state capture began Dec 9, so earlier dates cannot be labelled.

| PT start date | games with live obs | live obs (game x time) | distinct live obs times | live obs span (PT) |
|---|---:|---:|---:|---|
| Dec 9 (before freeze) | 40 | 162 | 26 | 8:28 AM - 10:42 PM |
| Dec 10 (before freeze) | 16 | 65 | 15 | 1:06 PM - 8:21 PM |
| **Dec 11 (after freeze)** | **15** | 56 | 13 | 9:03 AM - 8:33 PM |
| **Dec 12 (after freeze)** | **91** | 351 | 27 | 9:17 AM - 11:15 PM |
| **Dec 13 (after freeze)** | **28** | 97 | 16 | 9:15 AM - 5:10 PM |
| Dec 14-15 | 0 | 0 | 0 | capture gap |

- **Forward window (tip after the freeze): 134 games** with stored live prices: ML 134, SPREAD 134, TOTAL 134, TEAMTOTAL 20, 1H series 66/29/29.
- The live-game logger saw 171 NCAAB games with tip after the freeze. 134 of them have stored live prices. The other 37 are Dec 11: 2, Dec 12: 11, Dec 13: 8, Dec 14: 12, Dec 15: 4.
- Stored cadence is about 30 min, so each game has 3-5 live observations (distribution over all labelled games: 1 obs: 1 game, 3: 56, 4: 107, 5: 24, 6: 1, 8: 1).
- Post-freeze live observations by game phase (scoreboard state): 1st half 271 obs / 134 games; 2nd half with more than 8 min left 128 / 121; last 8 min 96 / 94; OT 9 / 8.
- Spot check of candles against stored quotes (GW @ BC, Dec 12): the last candle ending at or before `observed_at` was within 0-3 cents of the stored bid/ask. This is 2 tickers only, so it is not a validation.
- Script and output: `ncaab_forward/price_source_inventory.py`, `ncaab_forward/price_source_inventory.json`.

## 2. Sample

- **Forward window:** games whose scheduled tip (`start_utc`) is strictly after 2026-12-11T11:26:47Z. Games already exposed: the dev holdout (Dec 5-10) and every Dec 8 live leg are excluded.
- **Already on disk:** 134 games from Dec 11-13 (stored), plus up to 37 more from Dec 11-15 that candles may recover.
- **Honest caveat:** these outcomes are already known and the files already exist. The protection is that this prereg is committed before any model-vs-ask
  computation, and that the scoring code is fixed in that commit. Report the Dec 11-15 block separately from games tipped after this prereg is committed
  ("prospective" block). The gate is applied to the combined forward window, and also shown per block.
- **Game state:** ESPN summary play-by-play `data/cbb/summaries/<espn_id>.json`, using the last play with `wallclock` <= T, the same rule as the NBA ladder grading.
  All 171 post-freeze captured games have summaries, and 170 have play-by-play with wallclocks. A game without PBP is dropped and counted.
  The live logger's NCAAB rows are scoreboard-only and about 45 s apart. They are used only to confirm the game was live.
- **Mapping:** Kalshi event code to ESPN game_id comes from `research/ncaab/capture/event_game_map.json`. Home/away comes from the ESPN summary.
  The spread team code must equal the Kalshi code or a documented alias. Unmapped games are dropped and counted.
- **Outcome:** the final score including OT, from the ESPN summary.

## 3. Price source and as-of rule

- **Primary price source: public Kalshi 1-min candlesticks** for KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL and KXNCAAMBTEAMTOTAL.
  They are fetched historically after the fact, paced at 0.6 s or more apart, with backoff on 429, and cached under `research/live_game/ncaab_forward/kalshi_hist/`.
  This is not a poller. Nothing writes to master.db or snapshots.db.
- **Secondary / cross-check source: stored `research/ncaab/capture/quotes.jsonl`** (about 30-min cadence). It is read-only and owned by the NCAAB specialist.
- **Decision times T:** a fixed 5-minute wall-clock grid from tip (tip+0, +5, ...), the same as the NBA candle grid. Keep T only while the game is in progress:
  the aligned play is in period >= 1, the game is not final, and T is before the last play.
- **Price at T:** yes_ask = `yes_ask.close` and yes_bid = `yes_bid.close` of the last candle with `end_period_ts` <= T.
  Require T - `end_period_ts` <= 180 s, otherwise the rung is dropped and counted. NO ask = 1 - yes_bid.
- **Batch alignment (no look-ahead from stale prices):** model state and price are both taken at the same T. Never attach a price older than T to a later state.
  The NBA work showed that pairing a newer state with an older price makes the model look better, so that view is not used.
- **Stored-quote view (secondary):** T = `observed_at`, price = the stored yb/ya, state = the last play with wallclock <= `observed_at`. Report it separately and never pool it with the candle grid.
- **Candle validation before scoring:** on the stored live observations of the 134 games, compare the candle yes_ask at or before `observed_at` with the stored ya.
  Report n, median absolute difference, share exact and share within 0.01. If the median absolute difference is above 0.01, stop and report. Do not score.
- **Two-sided quotes only:** require 0 < yes_bid <= yes_ask < 1. Degenerate asks (<= 0.01 or >= 0.99) are separated and excluded from the headline, as in the NBA ladder grading.
- **Contract mapping (checked on GW @ BC tickers):**
  - TOTAL `...-N`: YES = total > floor_strike. Model line N = floor_strike + 0.5.
  - SPREAD `...-TEAMN`: YES = TEAM wins by more than floor_strike. Model N = floor_strike + 0.5, side = TEAM mapped to home/away.
  - ML: side = team mapped to home/away.
  - TEAMTOTAL: line N = floor_strike + 0.5.

## 4. Unit, sides, metrics

- Both sides of every rung: YES and NO.
- **Headline unit:** the first grid observation per (ticker, side) in the game. This mirrors the protocol's "first observation per (ticker, side)".
- Also report all grid observations, which are descriptive only.
- Per row: d_brier = (model_p - y)^2 - (ask - y)^2 and d_logloss likewise. Negative favours the model. Probabilities are clipped to [0.001, 0.999].
- Interval: game-clustered bootstrap, 5,000 resamples, seed 20261209, percentile 90% (also 95%).

## 5. Cells and gate (protocol gate, unchanged)

- **Gate cells** are rule x series: `live_gauss_ncaab_v1` x {ML (KXNCAAMBGAME), SPREAD (KXNCAAMBSPREAD), TOTAL (KXNCAAMBTOTAL), TEAMTOTAL (KXNCAAMBTEAMTOTAL)}.
- **A cell passes only if** it has at least 30 distinct games AND at least 150 first-observation (ticker, side) legs, AND the 90% upper bound is below 0 on **both** Brier and log loss.
- Passing means "candidate only". It still needs independent review. Until a cell passes, NCAAB live_ingame legs stay **UNMODELED**.
- If a cell is short of 30 games or 150 legs, wait. Do not pool cells to pass.

## 6. Pre-declared slices (from Blindspots QA-2026-12-11-0351; descriptive, cannot promote)

Half x side:
1. 1st half x home ML (YES on the home team).
2. 1st half x away ML.
3. 1st half x spread, home-team side.
4. 1st half x spread, away-team side.
5. 2nd half x home ML.
6. 2nd half x away ML.
7. 2nd half x spread, home-team side.
8. 2nd half x spread, away-team side.

Last 8 minutes (period 2 and seconds remaining in regulation <= 480, OT excluded) x total side:
9. Last 8 min x OVER.
10. Last 8 min x UNDER.

For each slice report n, games, hit rate, mean model_p, mean ask, d_brier and d_logloss with 90% intervals, and mean(model_p - ask).
**Kill flags (QA-0351):** in slice 1 (early home-ML YES) or slice 10 (late UNDER), flag the bias as confirmed against the market if mean(model_p - ask) >= 0.05 AND hit rate < mean ask.
A kill flag does not by itself fail a gate cell, but it must be reported next to any pass.

QA-0351 holdout numbers were reproduced on Dec 16 without refitting (`ncaab_forward/holdout_replication.py` -> `holdout_replication.json`).
Using the dev-holdout params on the 319-game holdout:
- First-half home ML: mean p 0.7884 vs realised 0.7273.
- Over 145, 2H 20-5 min: 0.5107 vs 0.5674.
- Over 155, last 5 min: 0.2975 vs 0.3605.
- Over 135, last 5 min: 0.7000 vs 0.7398.

These replicate exactly. With the frozen params the same cells are 0.7849 vs 0.7273, 0.5075 vs 0.5674 and 0.2968 vs 0.3605.
This is development evidence against outcomes only, not against the Kalshi ask.

## 7. If in-game NCAAB prices had not existed (kept for completeness)

They do exist (section 1). If a later check shows the candle history is unavailable or fails validation, and the stored quotes are unusable:
- Do not start a poller and do not change any recorder.
- The rule stays unregistered and ungraded, and NCAAB live legs stay UNMODELED.
- Report the gap. Any new capture would need its own proposal and would write only under `research/live_game/`.

## 8. Registration

Not registered by this draft. Recommendation: commit this prereg as frozen before scoring. Registration in `RULES.json` only matters for publishing live_p on
Bet Placer legs. No NCAAB live_ingame legs have been recorded since Dec 8 (see notes), so registration can wait for the forward score.
Even if registered, legs stay UNMODELED until a gate cell passes.
