# CAND-20261227-thoughts-smartstake-mlb-sharp-books-data - Thoughts on the SmartStake MLB Sharp Books Data Study - claiming Pinnacle soft?

- **Discovered:** 2026-12-27 22:21 PST (cycle 2)
- **Source:** reddit - https://www.reddit.com/r/algobetting/comments/1v10cdw/thoughts_on_the_smartstake_mlb_sharp_books_data/
- **Sniper score:** 7.09 / 10 (novelty 0.41, testability 0.68, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** i_devour_kids
- **Published:** 1784491357
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Came across this article from SmartStake on sports betting twitter that has gotten a decent amount of attention. They looked at MLB player prop odds movement across all major bookmakers updated by the minute to try and answer what books are actually sharp. They posted a link to the full dataset for free on [huggingface](https://huggingface.co/datasets/SmartStake/mlb-player-props) as well, as far as I can tell it seems to be fully comprehensive. I was a little bit surprised by the results, especially Pinnacle giving away the most value. I think it's been known for a while that pinny isnt actually that sharp on player props, but coming in below DraftKings is shocking. I think the core methodol

## Why it was promoted
- Matched concepts: player props
- Relevance hits: player prop, player props
- Testability hits: dataset
- Repo novelty: 0.41 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "Thoughts on the SmartStake MLB Sharp Books Data Study - claiming Pinnacle soft?" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Rebuild player props from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

