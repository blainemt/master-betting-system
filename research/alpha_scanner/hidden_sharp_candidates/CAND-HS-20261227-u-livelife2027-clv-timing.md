# CAND-HS-20261227-u-livelife2027-clv-timing - Hidden Sharp Backtest Hypothesis

- **Created:** 2026-12-27 23:40 PST (crawler cycle 6)
- **Assigned:** Devon (Alpha & Simulation backtest) + Marcus (Sandbox League paper lane)
- **Status:** PENDING AUDIT - not backtested; do NOT treat as EDGE
- **Source candidate:** u/LiveLife2027 (reddit) - hidden_sharp_score 5.76
- **Sport niche:** MLB
- **Primary structural method:** `clv_timing`
- **All inferred method tags:** clv_timing
- **Evidence note:** Source candidate: u/LiveLife2027 (reddit; hidden_sharp_score 5.76). Inferred from public text only - NOT verified P&L.

## Evidence from public feed
- Best title: Update: a few weeks ago I posted this MLB First-5 model for a sanity check (was 54-26-7). Here’s where it’s at now — 66-30-7 (75%)
- Best URL: https://www.reddit.com/r/algobetting/comments/1vinei0/update_a_few_weeks_ago_i_posted_this_mlb_first5/
- Quote: > A while back I posted this rules-based F5 (First 5 Innings) moneyline model here asking people to poke holes in it, rather than take my own numbers at face value. A few of you asked me to report back, so — here's the update. \*\*Then → Now:\*\* \- Record: \*\*54-26-7 → 66-30-7 \- Sample: \*\*87 → 103 bets\*\* \- \*\*Since that post: 12-4\
- Other: [Update: a few weeks ago I posted this MLB First-5 model for a sanity check (was 54-26-7). ](https://www.reddit.com/r/algobetting/comments/1vinei0/update_a_few_weeks_ago_i_posted_this_mlb_first5/) - reddit.com/r/algobetting

## Hypothesis
Test a pre-lock CLV timing filter for MLB: do legs selected in the inferred early/closing window earn positive CLV versus closing no-vig consensus and survive real-vig asks/fees?

## Test plan
1. Rebuild pregame line snapshots and ET slate dates from derived research parquets; never open protected DBs.
2. Split by timing window (open -> pre-tip) and evaluate beat-the-close rate, calibration, then net ROI vs real-vig consensus and real Kalshi asks.
3. Walk-forward folds; report date-clustered bootstrap CIs and BH correction across variants.

## Data & guardrails
- Use derived public research parquets/JSONs only (ET slate-date joins, full multi-date F3 coverage); never open master.db / odds_hist.db / pm.db / snapshots.db.
- Real-vig consensus or real Kalshi asks only; never claim taker/maker ROI from zero-vig translated_main_fair rows.
- Maker-priced ROI must include maker_fill_simulator.py fill-conditional adverse selection.
- No Dec 27+ holdout data; no bets or trading APIs; read-only research.
