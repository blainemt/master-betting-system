# Head coach: three single-game marks never priced a combo sale

Round 135's four directional comparisons were too small and measured indicative pregame singles, not a surviving combo with a sale bid. The next drill must distinguish the money received from the value given up. This round reconstructs that tradeoff for the already-public, selected NFL sales and finds a small but material source accounting discrepancy. Do not call this a repeatable cash-out edge.

**Verdict: NOT_GO for a sell threshold or model promotion; NEEDS_FORWARD_DATA for NBA and NFL survivor-combo economics.** Confidence is high in the arithmetic conditional on the rounded source table, unknown in the decision-time probability, and low in generalization. No conditional joint forecast or independently verified selected-leg finality was available. Three overlapping tickets are one slate, not three independent market experiments. Two future economic tests were planned, zero run; sample for them is **n=0**, and effect size, CI, p and BH/BY q are unavailable. The larger adaptive search is uncorrected. The [preregistration](PREREG.md) and [coaching prompts](COACH_PROMPTS.md) were committed as `63dca07c6` before calculation; the source and its favorable outcome were already known, making the case descriptive.

## What the exits really imply

The source is the [previous NFL report](../../../../grok_work/blaine_nfl_ml_2026-11-24/REPORT.md), using its displayed contract counts, prices, costs and after-fee proceeds. They are not independently authenticated fill records. If each contract pays $1 only when the combo wins, then at sale the risk-neutral breakeven joint probability equals **net proceeds ÷ contracts**. A probability below that threshold favors the observed net sale; one above favors holding. This assumes no future settlement fee and excludes risk preferences, execution uncertainty and opportunity costs. The table does not establish the probability at that time.

| Selected reported sale | Contracts | Net sale / reported entry cost | Conditional win chance at which hold breaks even | If entry had cost 1¢ more per contract: ROI | Exit price −1¢, floored at zero: proxy net sale |
|---|---:|---:|---:|---:|---:|
| 10-leg ML | 1,000 | $19.56 / $7.91 | 1.956% | +9.21% | $10.24 |
| 12-leg ML | 1,014.49 | $18.90 / $6.94 | 1.863% | +10.62% | $9.44 |
| Mixed 12-leg | 2,608.69 | $18.21 / $5.86 | 0.698% | −43.00% | $0.00 |

The source reports all three would have lost if held; on that selected hindsight outcome sale proceeds exceeded terminal payout by the table's sale amounts. That is not an estimate of the expected improvement at the decision time. Whether an earlier selected leg was officially final YES at sale is unverified; the case cannot establish the strict survivor eligibility either. Conditional probabilities could have fallen on either side of these break-even values, and no live correlation-aware reconstruction is present. No `k` has been fitted.

For entry stress, adding 1¢ per contract assumes the full entry fills at that hypothetical price, holds the reported fee unchanged and changes ROI, but cancels out of incremental sale-versus-hold. For exit stress, recompute `N × [b − 0.07 b(1−b)]` at the original reported gross sale price minus 1¢, floored at zero. Zero is a mathematical stress outcome, not an available zero-price bid. It ignores actual fee rounding, depth, queue, cancellation and market movement. The third observed gross price was only 0.75¢, so that stress removes the hypothetical proceeds entirely. Price and dollar amounts in the source are rounded; the thresholds are approximate.

## Accounting caution

Displayed row costs sum to **$20.71** and displayed row net proceeds sum to **$56.67**, yielding **$35.96** by subtraction. The source's portfolio line says **$20.72**, **$56.66**, and **$35.94**; its listed row profits sum to $35.94 but two do not equal the difference between their displayed cost and proceeds. The discrepancy is consistent with rounding or transcription but its cause is **not established**. Avoid treating a penny-precision P&L as reconciled until the underlying read-only fills and fee receipts are independently checked. The source's headline is retained as reported, and the row-based arithmetic is separately labeled. [Calculation](study.py), [results](results.json), [independent arithmetic checks](verification.json): 20/20 pass; no external receipt or timestamp validation is implied.

## Scoreboard

| Sport / market | Model vs native market log loss / calibration | Paper ROI at actual ask, after fees / +1¢ entry |
|---|---|---|
| NFL combo cash-out | Unknown / unknown; no timed conditional prediction | Unknown / unknown; historical real sales are not a fresh paper cohort |
| NBA survivor combos | Unknown / unknown | Unknown / unknown |
| Other sports and markets | Not newly assessed | Not newly assessed |

New independent graded legs 75–<85% / 85–<95%: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker prices / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day totals, actual priced joint chance and fill haircut are unknown. Gross payout-implied chance at 750x / 1000x is **0.133333% / 0.100000%** before fees. The exposed mixed-sport Nov 13–15 reference remains n=473, hit/model/ask 89.6%/79.8%/90.6%, model/ask log loss .375/.313; no new confirmation. [Local scoreboard entry](SCOREBOARD_ENTRY.md).

## Next drill

Find an independently reconciled, schedule-complete NBA or NFL record of actual **full-position** combo sale depth, selected-leg official finality and a prior conditional forecast. First resolve fractional contract and source-total accounting against receipts; precommit fixed roster, forecasts, decision slots and exclusions. Track every missed slot and use connected-game and date clusters, actual fee rounding, both directions, +1¢ entry and −1¢ exit stress. If no such data exist, pursue a different genuinely testable economic source rather than another selected winner. The forward protocol in the prereg is conditional on checking it does not overlap an existing sealed cohort; no collector was deployed or venue called.

**[OURS, OPEN]** When several overlapping long combos are sold in the same slate, individual exit marks can look diversified while their decision errors share one unresolved event. Falsify with a precommitted eligible cohort: measure connected-game dependence and compare date- and connected-game-cluster uncertainty; do not infer dependence from three selected tickets. The lane-only restriction prevents editing the shared playbook or feature-universe files; blind spots and a test are in the [coaching prompts](COACH_PROMPTS.md) and prereg.

The [inventory](prior_reports_inventory.json) records byte reads and hashes for 682 prior top-level reports and requested context; it does not claim substantive individual analysis of each. No held-out sets, frozen lists, protected processes, real-bet data or existing preregs were changed. No bets, orders, RFQs, tickets, venue calls, file deletions or pushes.
