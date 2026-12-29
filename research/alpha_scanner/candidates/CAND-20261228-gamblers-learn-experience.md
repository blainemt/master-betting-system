# CAND-20261228-gamblers-learn-experience - Gamblers Learn from Experience

- **Discovered:** 2026-12-28 13:11 PST (cycle 12)
- **Source:** arxiv - https://arxiv.org/abs/2011.00432v2
- **Sniper score:** 6.16 / 10 (novelty 0.49, testability 0.81, parlay/1Q-1H relevance 0.53)
- **Authors / owner:** Joshua E. Blumenstock, Matthew Olckers
- **Published:** 2020-11-01T05:38:18Z
- **Status:** PENDING AUDIT - not backtested; do not treat as EDGE

## Signal
> Mobile phone-based sports betting has exploded in popularity in many African countries. Commentators worry that low-ability gamblers will not learn from experience, and may rely on debt to gamble. Using data on financial transactions for over 50 000 Kenyan smartphone users, we find that gamblers do learn from experience. Gamblers are less likely to bet following poor results and more likely to bet following good results. The reaction to positive and negative feedback is of equal magnitude and is consistent with a model of Bayesian updating. Using an instrumental variables strategy, we find no evidence that increased gambling leads to increased debt.

## Why it was promoted
- Matched concepts: bayesian updating
- Relevance hits: n/a
- Testability hits: model, bayesian
- Repo novelty: 0.49 (low token overlap with existing reports/candidates)

## Hypothesis stub
Test whether the signal in "Gamblers Learn from Experience" (bayesian updating) adds out-of-sample information beyond the closing no-vig consensus in the core-6 sports, with chronological folds and a proper scoring rule.

## Test plan (for Claude / Freebuff audit)
1. Read the full paper; confirm the dataset, formula, and out-of-sample protocol before any backtest.
2. Rebuild bayesian updating from public play-by-play/box-score/odds derived panels (core-6 sports); never open protected DBs (master.db/pm.db/snapshots.db).
3. Use America/New_York (ET) slate-date joins on UTC game timestamps; require full multi-date F3 coverage.
4. Evaluate walk-forward out-of-sample: calibration/log loss first, then net ROI vs real-vig consensus and real Kalshi ask; never claim ROI from zero-vig translated_main_fair rows.
5. Report date-clustered bootstrap CIs and BH correction across variants; mark NO EDGE if the effect does not survive.

## Data needed
Public core-6 play-by-play, box scores, injury/lineup, and odds/Kalshi snapshots already in derived research parquets; no new paid feeds required for a first pass.

