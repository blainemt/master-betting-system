# Exp 44 PREREG — scout-2026-11-30-93 (NFL Kalshi game-winner: is game-day price LESS accurate than T−5d?)
Written 2026-11-30 ~20:08 PT, BEFORE any candlestick was fetched or any Brier computed. Paper / research only. Read-only public Kalshi GETs.

## Claim under test (scout #93, CMC thesis 4214)
On 2025-26 NFL, Kalshi no-vig win prob had a WORSE Brier on game day than 5 days before (Kalshi 0.209 / 0.2108 / 0.2137 at 5d/3d/game day).
If true, the "close is sharpest" benchmark fails for NFL ML and early entry costs no accuracy.

## Data
- Settled KXNFLGAME markets: /historical/markets (2025-26 season + Sep 2026) and /markets?status=settled (Oct–Nov 2026). Cached in exp44_cache/.
- One market per event (alphabetically first ticker). Brier is side-symmetric for a 2-outcome event, so the choice does not matter.
  Drop events without exactly 2 markets, without one yes and one no result (ties), or preseason (Aug) games.
- S (kickoff) = expected_expiration_time − 3h (Exp 37 verified occurrence − ESPN start = 3h for 943/966 events). Spot-check vs ESPN for 2026 events reported.
- Hourly candles (period_interval=60), open_time → S. Price at horizon h = mid of the last candle with end_ts ≤ S − h whose bid > 0, ask < 1, spread ≤ 5c (else that horizon is missing for that event; staleness ≤ 12h for T−5d/T−3d, ≤ 3h for T−1d, ≤ 2h for S−1h).
- Horizons: T−5d (120h), T−3d (72h), T−1d (24h), S−1h (1h = last hourly candle before kickoff; the "game day" price).

## Splits (chronological)
- REPLICATION = 2025-26 season (Sep 2025–Feb 2026), the thesis's own sample. In-sample for the claim.
- HOLDOUT (OOS) = 2026-27 regular season, games Sep 2026 – Nov 29 2026. Verdict uses HOLDOUT only.

## Primary metric
- D5 = mean[Brier(S−1h) − Brier(T−5d)] on events with both prices. D5 > 0 means game day is worse (scout's claim).
- 95% CI: bootstrap clustered by NFL week (Thu–Wed PT block containing kickoff), B = 2000, seed 93.
- Secondary: D3 = Brier(S−1h) − Brier(T−3d); D1 = Brier(S−1h) − Brier(T−1d); the same in log loss (p clipped to [.01,.99]); per-horizon mean Brier.

## Verdict (HOLDOUT)
- CONFIRM: D5 > 0 and 95% CI lower > 0.
- KILL: D5 point estimate ≤ 0 (game day at least as accurate as T−5d).
- otherwise NOT CONFIRMED (positive but CI crosses 0).
- Separately, report the REPLICATION D5 (does the thesis's direction reproduce on Kalshi candles?).

## Use
No builder change from any outcome. CONFIRM would only reopen the early-entry question (Nov 25 order) for NFL ML, after a forward look.
