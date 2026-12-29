# CAND-HS-20261227-u-mangoman40114-mechanics-injury-goalie - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:44 PST (crawler cycle 7)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** u/mangoman40114 (reddit) - hidden_sharp_score 4.70
- **Sport niche:** NBA, MLB
- **Primary structural method:** `mechanics_injury_goalie`
- **All inferred method tags:** mechanics_injury_goalie, verification_quant
- **Evidence note:** Source candidate: u/mangoman40114 (reddit; hidden_sharp_score 4.70). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Bootstrap on my first 421 picks: 88% confidence of long-run +ROI, but I'm 42.8% straight up. What am I missing?
- Best URL: https://www.reddit.com/r/algobetting/comments/1tc9mhs/bootstrap_on_my_first_421_picks_88_confidence_of/
- Quote: > Spent the last few months building a probabilistic prediction model for NBA and MLB game outcomes. Standard hobbyist stack: Elo + recent form + injury drag + pitcher-level priors for MLB + line-movement signal + per-sport calibration shrink. Outputs a calibrated p(side wins) for each market. Yesterday I finally ran proper validation on 42
- Other: [Bootstrap on my first 421 picks: 88% confidence of long-run +ROI, but I'm 42.8% straight u](https://www.reddit.com/r/algobetting/comments/1tc9mhs/bootstrap_on_my_first_421_picks_88_confidence_of/) - reddit.com/r/algobetting

## Hypothesis
Test early injury/lineup/goalie/umpire shock capture for NBA, MLB: does the first public news timestamp precede a full line move, leaving stale executable prices?

## Test plan
1. Timestamp public injury/lineup/goalie/umpire notices and join to pre-tip quotes on ET slate dates.
2. Measure post-news price drift and whether pre-news quotes are still available and profitable after real vig/fees.
3. Require full multi-date F3 quote coverage; clustered CIs across games.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
