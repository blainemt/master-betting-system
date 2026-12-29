# CAND-20261228-yzrobo-draftkings-api-explorer-python-gui - yzRobo/draftkings_api_explorer: Python GUI application that retrieves and displays NFL data from the DraftKings API. It is designed to help users easily extract and organize betting market information, such as Regular Season Wins, Awards, Player Props, and

- **Discovered:** 2026-12-28 08:35 PST (cycle 5)
- **Source:** gnews - https://news.google.com/rss/articles/CBMiXkFVX3lxTE44V0k4aUxnSDQ2Qm9idE1YRFRPcFdOMk4yYlhkN243V284NHFMQnRyUkxGLXRheGgzZmxlMkhZZjZyUXR2T29qV2Y3WFNTT3QwTDBiZ2ZOVzdnR1NKSmc?oc=5
- **Sniper score:** 6.47 / 10 (novelty 0.38, testability 0.64, parlay/1Q-1H relevance 0.88)
- **Authors / owner:** n/a
- **Published:** Tue, 17 Jun 2025 00:05:33 GMT
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> yzRobo/draftkings_api_explorer: Python GUI application that retrieves and displays NFL data from the DraftKings API. It is designed to help users easily extract and organize betting market information, such as Regular Season Wins, Awards, Player Props, and GitHub

## Why it was promoted
- Matched concepts: player props
- Relevance hits: player props
- Testability hits: github
- Repo novelty: 0.38 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "yzRobo/draftkings_api_explorer: Python GUI application that retrieves and displays NFL data from the DraftKings API. It is designed to help users easily extract" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Rebuild player props from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

