# Round 1306 — two newly settled frozen CBB games

Coach: Round 1305 correctly waited. The drill is to score new frozen games with verified settlement and preserve the closed samples. This increment is too small to establish an edge.

Two previously unscored December 2 frozen home-winner games passed the unchanged grader and independent checks: UNLV defeated San Francisco 75–58, and USC defeated Washington 77–72. Their frozen model forecasts and exact-side Kalshi asks predated the starts; game identities, native contract wording, scores and finalized market results were reconciled. The [status gate](gate.json), [preregistration](PREREG.md), and analysis code were locally committed as `95110dd34` before reading scores or settlement results. Saved [receipts](delta.json.gz), [verification](verify_delta.log) and [analysis](analysis.json) document the increment. This is prospective paper evidence; recorded asks are not demonstrated fills.

| CBB home-winner YES | Games / hits | Mean model p / ask | Model / ask Brier | Model / ask log loss | Hit minus p |
|---|---:|---:|---:|---:|---:|
| All verified | 2 / 1 | 69.16% / 72.50% | 0.11832 / 0.14985 | 0.37372 / 0.43542 | −19.16 pp |
| Model p below 70% | 1 / 0 | 47.73% / 54.00% | 0.22780 / 0.29160 | 0.64872 / 0.77653 | −47.73 pp |
| Model p 70–90% | 0 / 0 | unavailable | unavailable | unavailable | unavailable |
| Model p above 90% | 1 / 1 | 90.60% / 91.00% | 0.00883 / 0.00810 | 0.09871 / 0.09431 | +9.40 pp |

The two-sided exact game-level sign-flip tests for the two fixed paired comparisons both have **Holm-adjusted p = 1.00**. Whole-game inference is extremely coarse with two games; date-cluster uncertainty is unavailable with one date. Buying one hypothetical contract per game at the frozen ask plus a fixed two-cent fee would lose **$0.49 on $1.49 outlay (−32.89%)**; there is no evidence of a fill. No existing cumulative or closed sample was rescored or pooled.

Both fixed comparisons are registered as a separate two-game increment in the [exposed-look ledger receipt](ledger_receipt.json), with intervals unavailable rather than presenting unadjusted intervals. No promotion or kill decision is justified: the frozen rule calls for approximately 400 pooled priced games. New 750x+ paper tickets / verified payouts / hits: **0 / 0 / 0**.

The scoring poll began at **10:00:02 PM Pacific December 2**. The next shared status or scoring poll is no earlier than **10:30:03 PM Pacific**, and at least 30 minutes after any later poll, subject to a genuinely newly final priced game. Both game IDs are now scored and must not be scored again. No bets, orders, RFQs, production changes, or pushes occurred.
