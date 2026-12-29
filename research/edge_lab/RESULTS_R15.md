# Edge R15 results — Kalshi price dynamics (2026-11-14 PT, Grok Bot, no Codex) — NOT_GO

Prereg commit 9c98f006 (HYPOTHESES_R15.md), committed before extraction/fits. Zero network / zero Odds API.
Data: one read-only scan of kalshi_ladder_snapshot (2,427,479 rows → 55,579 NBA/NHL tickers; r15_extract.py),
settlements from cached hunt_b_settlements.json. Walk-forward by PT date (fit < d, test d), Oct 28–Nov 13.
Bets at real last-pregame Kalshi ask + fee, width ≤ .06, edge > 2c. Game-clustered bootstrap 4,000 reps (seed 15).
BH q=.10 over 12 endpoints.

| ID | Cohort | OOS tickers/games | dLL vs recal-market [95% CI] | q_LL | Bets/games | ROI at ask [95% CI] | q_ROI | Verdict |
|---|---|---:|---|---:|---:|---|---:|---|
| R15-01 | NBA 3h momentum | 28940/104 | -0.00001 [-0.00028, +0.00027] | 1.00 | 235/16 | -4.6% [-21.1, +7.0] | 1.00 | NOT_GO |
| R15-02 | NHL 3h momentum | 10050/87 | +0.00027 [-0.00062, +0.00163] | 1.00 | 830/48 | -5.7% [-18.6, +6.9] | 1.00 | NOT_GO |
| R15-03 | NBA open→last move | 33058/120 | -0.00055 [-0.00122, +0.00015] | 1.00 | 793/22 | -5.5% [-12.3, +0.2] | 1.00 | NOT_GO |
| R15-04 | NHL open→last move | 11950/109 | -0.00086 [-0.00192, +0.00009] | 1.00 | 1521/76 | -5.3% [-14.8, +4.2] | 1.00 | NOT_GO |
| R15-05 | NBA ladder residual | 20220/120 | -0.00004 [-0.00017, +0.00008] | 1.00 | 0/0 | +0.0% [+0.0, +0.0] | 1.00 | NOT_GO |
| R15-06 | NHL ladder residual | 1508/85 | +0.00064 [-0.00204, +0.00352] | 1.00 | 715/79 | -3.5% [-17.4, +10.7] | 1.00 | NOT_GO |

* No feature improves OOS log loss over the recalibrated market (all CIs span 0; MOMOPEN leans worse). Every bet
  set loses money at the ask (−3.5% to −5.7%); recal-market controls lose too (−3.7% to −9.5%).
* Fitted momentum coefficients are mostly negative (mild reversal), but too small to clear spread+fee.
* NBA ladder residual generated 0 bets (Kalshi NBA ladders are internally coherent to within the 2c threshold).
* Bet-game counts are far below the 100-game gate except NHL; nothing near GO. Nothing promoted; no live changes.
Files: r15_extract.py, r15_run.py, results_r15.json.
