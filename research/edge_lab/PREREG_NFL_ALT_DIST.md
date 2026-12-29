# NFL alt-ladder distribution width: Kalshi spread/total ladders vs our margin distribution. Registered 2026-10-21 ~13:09 PT (see commit time), before any Kalshi spread/total price was pulled or inspected.

Lead (nfl_factors d5636dd): since 2015 the NFL spread residual SD is 12.2–12.8 pts, while many alt ladders imply ~13.9. If Kalshi's ladders are too wide, strikes far from the centre are overpriced (YES on a big margin or a far total) and near-certain strikes are underpriced.

## Data
- **Markets:** Kalshi `KXNFLSPREAD` ("<Team> wins by over X", floor_strike X, team-relative) and `KXNFLTOTAL` ("Over X"), settled yes/no, from the public API (market list already in pm.db). Prices are minute candles from the public batch/historical candlestick endpoints, taking the bid/ask close. Depth is unverified, so everything here is execution-approximate and report-only for a live go decision. Requests go through `recorder.http.Client`, which respects the shared 2 s Kalshi reservation and the http_backoff policy (429 means 1 h).
- **Kickoff:** nflverse `nfl_games.csv` gameday+gametime (ET). Outcomes: Kalshi settlement (result yes/no). Void, scalar or unsettled markets are excluded and counted.
- **Decision time:** T−2h is primary and T−60m secondary. The quote is the latest minute candle with both bid and ask whose end timestamp is in [T−10min, T]. NO price = 1 − YES bid (exact binary complement). Fee = ceil(7·p·(1−p)) cents on one contract. No last-trade substitution.

## Fair distribution (frozen; fit on earlier seasons only)
- **Residuals:** nflverse games (REG+POST) with spread_line/total_line and scores. Spread residual: e_s = (home − away) − spread_line. Total residual: e_t = (home + away) − total_line.
- **Fit windows:** for 2025-season games, seasons 2015–2024. For 2026-season games, 2015–2025.
- **Primary shape:** the empirical residual distribution, which keeps key numbers. **Secondary:** normal with σ = SD of the residuals.
- **Location: the ladder itself, so there is no lookahead.** For each event at the decision time, choose the location m (home margin, or total) that minimises Σ (F(m; s) − mid_s)² over that event's strikes with mid ∈ [0.15, 0.85]. F is our fitted shape. Away-team spread strikes map to P(home margin < −X). If fewer than 2 strikes are in range, the event is ineligible. Report-only alternative: nflverse close spread_line/total_line as the location (this uses the close, i.e. lookahead).
- **Fair:** P(YES at strike X) under the primary shape. Gap = fair(side) − (price + fee).

## Tests (one BH family, q = 0.10, one-sided ROI > 0, primary shape, T−2h)
- **NA1 spread gap:** buy every side with gap ≥ 5pp.
- **NA2 total gap:** buy every side with gap ≥ 5pp.
- **NA3 spread tail structure:** at every strike with |X − m| ≥ 0.75σ in standardized distance, buy the side that is the likelier outcome under our distribution. Below centre that is YES (near-certain); above centre it is NO (fade the long tail). No gap filter.
- **NA4 total tail structure:** the same rule for totals.

**Inference:** game-clustered bootstrap, 9,999 draws, PCG64 seed 20261021. Each game aggregates all its strikes and both markets within a test. p = (1 + #null ≥ obs)/10000 with game-level centring. ROI = Σnet/Σcost. Fewer than 30 clusters means untestable (p = 1).

**Periods:** the primary result is the 2025 season (games 2025-08-01..2026-02-28). The 2026 season to date is reported separately as a fresh holdout, with no re-screening. A survivor needs q ≤ 0.10, ROI > 0, N ≥ 200 bets, ≥ 30 games, and a 2026-to-date ROI that is not negative beyond its CI. Secondary (normal shape, T−60m, close-anchored) and calibration tables (fair-probability bucket vs realized vs average ask) are descriptive.

## Forward paper angle (pregame only)
`paper:nfl_alt_dist`: at T−60m (the recorder's existing decision grid), using live `kalshi_ladder_snapshot` KXNFLSPREAD/KXNFLTOTAL rows no older than 120 s, the same frozen location fit and empirical shape (fit 2015–2025). Freeze every side with gap ≥ 5pp through edge_log.log_legs. The go/stop rule is the same as the other paper angles: go at N ≥ 200 with a CLV win-rate CI excluding 50% and an ROI 95% clustered CI lower bound > 0; stop at N ≥ 100 if the CLV CI upper bound is < 50%.

## Addendum (~13:10 PT, see commit time; before any pull): acquisition route and subset
- **Primary route:** per-event candlesticks `GET /series/{S}/events/{E}/candlesticks`, minute candles over [T−2h15m, T−50m]. This applies to every matched REG/POST game (nflverse) of the 2025 and 2026 seasons settled before today. Preseason Kalshi events have no nflverse kickoff and are excluded.
- **Archived games:** when the event route returns no candles, the per-market `GET /historical/markets/{T}/candlesticks` is used, but only for a fixed random subset of 60 games: `random.Random(20261021).sample(sorted(nflverse game_ids), 60)`, written to `data/raw/nfl_alt/subset.json` before any request. The run is capped at 3,000 requests.
- **Stopping:** any 429 sets the shared 1 h backoff and the fetch stops. A partial pull is analysed as-is and reported with its coverage. A game is never selected by its prices or outcomes.
