# PREREG_SHADOW: paper NCAAB capture (frozen 30 Nov 2026, America/Los_Angeles)

Paper only. No bets, no RFQs, no Bet Placer hook, no production change, no live daemon or live DB writes, and no writes to `data/cbb/`. This protocol is frozen before any capture outcomes and before the first dry-run quotes are stored.

## Purpose
Log, before tip, a frozen model's probabilities for upcoming men's college basketball games, then — in a separate append-only step — log public Kalshi bid, ask, size and mid. After a sealed window, take exactly one look of model versus market. Do not peek nightly. Do not retune on the window.

## Frozen model
Model id: `cbb_track_travel_v1_2026-11-30`. Coefficients and file SHA-256 hashes are in `frozen_model.json` (committed with this prereg). Each forecast row must repeat `model_id` and the SHA-256 of `frozen_model.json` (or the equivalent recorded hash set). The independent model uses only pre-tip information and must not read Kalshi or sportsbook prices when computing p.

Hashes recorded at freeze (hex SHA-256):

- `fit_eval.py`: 402f7dbea0b47f7088f287ae299b55a10621d6cadbf95128eccd79fb552a0ed5
- `results.json`: aa64b0b6de864b7bb86869fbba53f42207e90aeba05feb849eef839ae6d66451
- `research/cbb/model.py`: cdb365390ef0aad242368a818a997d74febdc74942d089af20c8f364bd3ede6b
- `shadow_cbb_v2.py`: 0763a609ea9dca43a83b9ba169bbfb1c80b6c15f7ddac8d0f3b2807bb107ff4a
- `build_cbb_v2.py`: a56ed8abd44858971612d8d672d1a2a375dea2fb5231e930462362b0b1329a80
- `data/cbb/production_calibration.json`: da52dd8673662444730e0545d17eac8aedc8b4fe8a14b8c5777249be8965f23a

Verified from that calibration file, not taken on trust: margin residual SD is 15.717337078329448 on 4,107 early games and 11.834341108172637 on 14,728 regular games (training seasons 2024–2026, 18,835 games). Cite those file values if the early/late split is discussed. That split is context for the game-count secondary test; it is not a new fit.

Do not invent a returning-minutes transfer table; none exists on disk (only `roster_continuity_*.csv` share files). KenPom/Torvik priors are parked; no dated legal snapshot is on disk.

## Price-free custody (mandatory order)
Each run, in this order:

1. Build the slate of unstarted NCAAB games from pre-tip sources (on-disk paper games / read-only `research/college_pregame_2026-11-28/cbb_games.parquet` for 2026-27 finals through 28 Nov, plus optional public ESPN scoreboard GETs written only under `research/cbb_track_2026-11-30/shadow/`). Do not write to `data/cbb/`.
2. Compute frozen model means and probabilities (winner, and p at each later-needed distribution; also log mean/sd for margin and total, rest/travel/home/pace/ratings features, game-count, true back-to-back, and 3-in-5 flags). Write those rows append-only to `shadow/forecasts.jsonl` and fsync. No Kalshi URL may be requested, and no Kalshi book file for this run may be read, before this write completes.
3. Only then fetch public Kalshi market or orderbook GETs (no auth keys, no `/portfolio`, `/orders`, `/rfq` or other trading endpoints). Reuse the public read-only GET pattern from `research/college_pregame_2026-11-28/collect.py` and `research/offfeed_edges/kalshi_capture.py` / `common_oe.get` (timeout-bounded, no credentials), but cache and write only under `research/cbb_track_2026-11-30/shadow/`.
4. Append quote rows to `shadow/quotes.jsonl` (bid, ask, size, mid, observed_at, start, ticker, side, series). Mid = (bid+ask)/2 when 0 < bid <= ask < 1. NO ask = 1 − YES bid. Join to the already written forecast by game_id and run_id.

Idempotent by `(run_id, ticker, side)` for quotes and `(run_id, game_id)` for forecasts, where `run_id` is the UTC hour `YYYY-MM-DDTHH`. A retry in the same hour must not duplicate rows. Multiple hours before the same tip are allowed (append-only time series). Eligible scoring uses the last complete pre-start forecast and the last complete pre-start quote with 0 < bid <= ask < 1, both observed_at strictly before start.

## Network and process limits
Every network call has an explicit timeout (45 seconds). Cap a run at 80 HTTP requests. The script is a single idempotent command, safe to schedule hourly. This prereg does not start a daemon or crontab; a human may schedule:

```
cd /workspace/master-betting && /usr/bin/timeout 12m python3 research/cbb_track_2026-11-30/shadow_capture.py --once
```

Stdout/stderr may be appended to `research/cbb_track_2026-11-30/shadow/capture.log` by the scheduler. Dry-run uses the same script with `--once --dry-run`.

## One sealed look (pick: 14 Pacific dates)
Trigger, and take exactly one look, when `n_days >= 14`, where a Pacific date counts if at least one unique `(ticker, side)` has: frozen model p and Kalshi ask (and mid) both observed strictly before start, the game started on that America/Los_Angeles date, the contract is settled yes or no, and it is not void. Do not wait for a game-count target. Do not peek at model-versus-ask (or mid, or ROI) before this trigger, including nightly reviews. Voids are excluded from scores and counted in the look report. Unit of analysis for the look is unique `(ticker, side)` after start, using the last pre-start p and quote.

Primary metrics, all on that sealed sample, game-clustered 95% percentile bootstrap (2,000 resamples, seed 20261130), sign convention model minus benchmark (negative means the model beats the benchmark):

- Brier and log loss versus the recorded mid
- Brier and log loss versus the recorded ask
- Fee-adjusted ROI, descriptive, not a second fishing gate: cost = ask + fee, fee = round(0.07 * ask * (1 − ask) * 100) / 100, profit = (1 − cost) if YES settles yes else −cost (and the symmetric cost on a NO side using that side's ask). ROI = total profit / total cost. Report a game-clustered CI on per-game mean profit and on ROI.

Promotion remains forbidden unless both Brier and log loss beat the ask and beat the mid, with intervals excluding zero, plus the project's existing claim/prereg confirmation. This look cannot retune the model. n_ask of zero, or any peek before 14 dates, is non-evidence.

Kill rule: if at this look the model is worse than the ask on Brier or on log loss with the interval excluding zero, the capture is killed (no second look, no retune, no promotion). If intervals include zero or results are mixed, status stays OPEN; still no second look and no retune.

## Secondary tests (sealed-window only)
Declared now, scored only at that one look, not used to fit or to choose signs, and not to be estimated on Nov 29–30 games or by peeking at 2026-27 Kalshi residuals before the look.

1. Game-count buckets for the less experienced team (prior games entering the forecast, preseason-prior decay / early variance): 0–2, 3–5, 6–8, and 9+. Report model-minus-ask Brier and log loss (and n) in each bucket. This is motivated by the verified early versus regular margin SD above; no new SD is fitted on the window.
2. Pre-declared-sign fatigue flags, logged before tip: a true back-to-back if that team's previous tip was 30 hours or less before this tip; 3-in-5 if the team has three tips in a 5-day Pacific window ending on this game's Pacific date, counting only already scheduled or completed earlier tips. Declared sign (a priori, not estimated on 2026-27): fatigue hurts the tired team (home B2B or home 3-in-5 decreases expected home margin and P(home win); away fatigue increases them). At the look, report model-versus-ask scores on those subsets, and a one-sided game-clustered test that the tired team's residual versus the mid (actual signed margin residual, or win residual y − mid on the tired side) has the declared sign. Do not fit a new fatigue coefficient on the sealed window.

## Sources and exclusions
2026-27 results through 28 Nov also live in `research/college_pregame_2026-11-28/cbb_games.parquet` (1,530 finals, starts 1 Nov–28 Nov 19:00Z). Shared `data/cbb/games.parquet` stays untouched. Do not open Nov 28–29 paper-trial leg_grades or Nov 29 live ticket settlements to fit or choose a rule. T0 remains games starting strictly after 2026-11-29 00:25:44 PST.

A dry-run of `--once` is allowed after this prereg is committed, to prove writes stay under `research/cbb_track_2026-11-30/shadow/` and that forecasts are written before any Kalshi GET in that process. The dry-run must not grade settlements or inspect model-versus-ask performance.
