# CAND-20261227-wford26-bettrack - WFord26/BetTrack

- **Discovered:** 2026-12-27 22:20 PST (cycle 1)
- **Source:** github - https://github.com/WFord26/BetTrack
- **Sniper score:** 8.13 / 10 (novelty 0.51, testability 0.88, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** WFord26
- **Published:** 2026-09-17T05:23:13Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> FastMCP server providing sports betting odds and ESPN data to Claude Desktop. Features player props, live scores, visual artifacts, and optional React dashboard for bet tracking. | topics: betting, claude-desktop, espn, fastmcp, mcp, mlb, model-context-protocol, nba, nfl, nhl, nodejs, odds, react, sports, sports-data, the-odds-api, typescript

## Why it was promoted
- Matched concepts: player props
- Relevance hits: player props
- Testability hits: model
- Repo novelty: 0.51 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "WFord26/BetTrack" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Audit the linked repo (README, license, data inputs) and reproduce its core result on our historical panels before trusting it.
2. Rebuild player props from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

