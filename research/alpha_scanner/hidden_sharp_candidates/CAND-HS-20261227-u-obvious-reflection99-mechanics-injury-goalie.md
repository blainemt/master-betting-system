# CAND-HS-20261227-u-obvious-reflection99-mechanics-injury-goalie - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:44 PST (crawler cycle 7)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** u/Obvious_Reflection99 (reddit) - hidden_sharp_score 5.21
- **Sport niche:** MLB
- **Primary structural method:** `mechanics_injury_goalie`
- **All inferred method tags:** mechanics_injury_goalie, verification_quant
- **Evidence note:** Source candidate: u/Obvious_Reflection99 (reddit; hidden_sharp_score 5.21). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 time windows, Statcast integration, player props, the whole thing. Open sourced the whole repo including the DB and trained weights. https://github.com/companygondu-cyber/MLB-SYSTEM-ig-montecarlopicks
- Best URL: https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/
- Quote: > Problem is it's barely above 50% in backtest and live has been inconsistent. The codebase is a mess of late-night experiments and I know there's data leakage in the backtest (ELO/H2H computed on full dataset before train/test split) so the numbers are probably lieing anyway. **Known issues:** * Backtest has lookahead bias — features leak 
- Other: [Been grinding on this MLB ensemble model (HGB, RF, XGBoost) with ~85 features across 4 tim](https://www.reddit.com/r/algobetting/comments/1u8opiu/been_grinding_on_this_mlb_ensemble_model_hgb_rf/) - reddit.com/r/algobetting

## Hypothesis
Test early injury/lineup/goalie/umpire shock capture for MLB: does the first public news timestamp precede a full line move, leaving stale executable prices?

## Test plan
1. Timestamp public injury/lineup/goalie/umpire notices and join to pre-tip quotes on ET slate dates.
2. Measure post-news price drift and whether pre-news quotes are still available and profitable after real vig/fees.
3. Require full multi-date F3 quote coverage; clustered CIs across games.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
