# CAND-20261227-grinding-mlb-ensemble-model-hgb-rf - Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 time windows, Statcast integration, player props, the whole thing. Open sourced the whole repo including the DB and trained weights. https://github.com/companygondu-cyber/MLB-SYSTEM-ig-montecarlopicks

- **Discovered:** 2026-12-27 22:21 PST (cycle 2)
- **Source:** reddit - https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/
- **Sniper score:** 8.36 / 10 (novelty 0.45, testability 1.00, parlay/1Q-1H relevance 1.00)
- **Authors / owner:** Obvious_Reflection99
- **Published:** 1781735254
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Problem is it's barely above 50% in backtest and live has been inconsistent. The codebase is a mess of late-night experiments and I know there's data leakage in the backtest (ELO/H2H computed on full dataset before train/test split) so the numbers are probably lieing anyway. **Known issues:** * Backtest has lookahead bias — features leak future info * Statcast sync is held together with duct tape * Lineup guesser is just a markov chain, no real injury tracking * Feature set is bloated, probably tons of noise * No proper odds integration yet for EV calculation I'm not trying to sell anything, it's all open source. If anyone wants to roast the code, point out obvious mistakes, or suggest what

## Why it was promoted
- Matched concepts: player props, injury, lineup
- Relevance hits: player props
- Testability hits: dataset, github, open source, statcast, model, backtest
- Repo novelty: 0.45 (low token overlap with existing reports/candidates)

## Hypothesis stub
Translate the "Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 time windows, Statcast integration, player props, the whole thing. Open s" idea into a player-prop distribution (minutes/opportunity x per-minute rate -> count distribution) and test calibration and net ROI against real-vig closing prices.

## Test plan (for Claude / Freebuff audit)
1. Rebuild player props from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
2. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
3. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
4. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

