# PREREG: NCAAB schedule/experience segments vs real pre-tip Kalshi asks

Written 2026-12-16 ~8:00 PM PT, BEFORE any segment score was computed. Paper only.

Why: every preregistered factor cell vs the ask now reads FAIL (LOOP_2026-12-16_1752.md). NEXT_SEGMENTS.md
(written 2026-12-01, before the sealed looks) pre-declared two schedule slices to score as subgroups:
#3 early-season / short-prior games and #5 non-conference. This file fixes their definitions and rules.

Honesty note: the pooled (all-games) official-vs-ask result is already known (official loses to the ask on
winner, spread and total). The slice-level results have not been computed or seen by this author.

## Custody (identical to the sealed factor looks)

- Contracts: research/ncaab/capture/settled_last_pretip.parquet, last pre-tip quote, 0 < yes bid <= yes ask < 1,
  observed <= 60 min before tip, tip after T0 (2026-11-29 00:25:44 PT), pre-tip official forecast snapshot
  (last snapshot created before tip).
- Clean PT dates as counted before: Dec 14 excluded (stale asks), Dec 15 has no pre-tip quotes.
- Official p from the custody forecast mean/sd with research/cbb/model.gt_probability, same side handling as
  score_factor_looks.py (spread away side: P(-home margin > k)).

## Segments (game-level, from data known before tip)

1. Experience (NEXT_SEGMENTS #3): m = min(home_prior_games, away_prior_games) from
   research/ncaab/capture/forecast_scratch/features.parquet (season-to-date prior games). Bins: 0-2, 3-5, 6-8, 9+.
2. Schedule type (NEXT_SEGMENTS #5): from data/cbb/games.parquet conference ids.
   - CONF: both conferences present and equal.
   - NONCONF_D1: both present and different.
   - VS_NOND1: exactly one conference missing (treated as non-D1 opponent).
   Games with both missing are dropped from this split and counted.

## Metrics

Per segment x market (winner KXNCAAMBGAME, spread KXNCAAMBSPREAD, total KXNCAAMBTOTAL):
- official - yes ask: Brier difference and log-loss difference, 95% game-clustered bootstrap CI, 2,000 draws,
  seed 20261201 (negative = official better than the ask).
- Descriptive: ask calibration gap (mean yes ask - hit rate), contracts, games, PT dates.

## Verdicts (per cell)

- TOO SHORT: segment has < 100 games or < 8 PT dates in that market.
- PASS (segment edge candidate): both Brier and log-loss CI upper bounds < 0.
- FAIL: Brier CI lower bound > 0.
- OPEN: otherwise.
- Multiplicity: 7 segments x 3 markets = 21 cells. A PASS is only a candidate; it must then hold on forward
  games settled after this prereg (Dec 17 onward) before it is called an edge. No promotion from this look.
