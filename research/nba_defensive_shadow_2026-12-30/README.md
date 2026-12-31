# NBA steals and blocks: shadow model, Dec 30 2026

Shadow only. Not connected to live selection, and no bets were placed.

The model estimates each player's per-minute rate from prior games, shrinking toward the league rate, applies a bounded opponent adjustment, and averages Poisson distributions over the player's last 10 games' minutes. Each historical prediction uses only earlier dates. Players need at least 10 prior appearances. Predictions are conditional on the player appearing.

Data: 63,394 regular-season player-games from 2024-10-22 through 2026-12-27. Rows marked holdout were excluded. The history therefore does not include Dec 28 or Dec 29. Blend weights were selected on January through April 2026; that selection used the rate model alone for all three stats.

Evaluation below is on the current season, Oct 20 through Dec 27 2026. The baseline is the player's smoothed frequency over their previous 20 games. Lower Brier score is better.

| Stat | Test player-games | Baseline Brier | Model Brier | Accuracy near 50/50 | High-probability NO, predicted / actual |
|---|---:|---:|---:|---:|---:|
| Steals | 9,898 | 0.14791 | 0.14036 | 56.1% (4,537) | 91.3% / 91.0% (5,474) |
| Blocks | 9,898 | 0.10061 | 0.09425 | 56.1% (2,244) | 92.1% / 92.3% (6,573) |
| Steals + blocks | 9,898 | 0.12493 | 0.11863 | 54.4% (5,498) | 92.2% / 91.4% (7,348) |

The near-50/50 column picks, for each player-game, the tested threshold closest to 50% and keeps it if the probability is within 10 points of 50%. High-probability columns include multiple threshold lines per player-game, so those observations are correlated. This backtest does not compare against historical betting prices.

At 2026-12-30T10:05:21.363454-08:00, the model priced 181 of 181 open protected Kalshi markets for today's steals, blocks, and combined steals and blocks.

Screening requires model probability and ask of at least 85%, ask no higher than 95%, probability at least ask plus fee, the same side as the model's lean on the market's main line, at least 25 projected minutes, and no current injury flag. One leg passed this preliminary screen:

- Ja'Kobe Walter: NO on 3+ steals, model 89.4%, ask 0.87, bid 0.83. Forward recalibration and the full live gates have not been applied.

## Remaining work
Refresh the history, forward-test today's saved predictions, and recalibrate before considering live use. Also verify the official NBA injury report and refresh quotes. The live pool already scans these series but needs this new forecast registered before it can use it.

## Reproduce

```sh
cd /workspace/master-betting
PYTHONDONTWRITEBYTECODE=1 nice -n 15 python3 research/nba_defensive_shadow_2026-12-30/run.py
```

Rerunning overwrites the saved snapshot in this folder. Copy the current outputs first to preserve them for forward grading.
