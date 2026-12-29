# CAND-20261228-i-made-historical-sports-backtesting-tool - I made a historical sports backtesting tool using play-by-play data and live market prices. Open to feedback.

- **Discovered:** 2026-12-28 07:28 PST (cycle 3)
- **Source:** reddit - https://www.reddit.com/r/algobetting/comments/1x3mmdl/i_made_a_historical_sports_backtesting_tool_using/
- **Sniper score:** 6.85 / 10 (novelty 0.14, testability 0.84, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Comfortable_Rub3321
- **Published:** 1791761154.0
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> I'm working on sports analytics backtesting tool for my platform, which processes play-by-play data, scores, and each team's implied win probability based on moneyline prices across multiple prediction markets. The idea is that you can go back to any past game and see how the market prices and in-game stats moved together in real time. For instance, in the NBA, you can track scoring momentum, pace, points off turnovers, etc. For the NFL, you can see EPA at specific points throughout the game. My idea is that you can track momentum patterns in past games and use them as reference points for future live sports analysis. I've completed this for the NBA and NFL, with historical data covering all

## Why it was promoted
- Matched concepts: win probability
- Relevance hits: n/a
- Testability hits: play-by-play
- Repo novelty: 0.14 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "I made a historical sports backtesting tool using play-by-play data and live market prices. Open to feedback." (win probability) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Rebuild win probability from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

