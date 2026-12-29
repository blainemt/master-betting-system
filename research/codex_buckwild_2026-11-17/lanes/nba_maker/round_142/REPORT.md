# Head coach: round 141 checked the receipt but still did not measure a winning trade

The prior round did the identity and path drill properly, yet it established neither a maker fill nor an economic result. This round tests what the recorded college quotes require for break-even, but that is still a price hurdle, not a sports-model improvement. Next drill: preserve the existing embargoes, independently audit settlement rules and commit a grader when the protocols allow, then obtain queue and execution evidence. Stop treating a cheaper paper bid as proof of profit.

## Verdict: NEEDS_FORWARD_DATA

**No economic test was scored and no edge was established.** The R139 and R140 cohorts remain open, unscored and embargoed; no new economic preregistration or cohort was opened. There were **0 economic tests**, **0/8 R139** and **0/16 R140** economic slots scored, and no evidenced fills or new settlement observations. Effect size for actual EV, adverse selection, filled/unfilled hit rates, time to fill, ROI, game-clustered confidence intervals and adjusted p-values are **not estimable**. This is neither GO nor proof adverse selection wipes out the spread. The separately sealed NBA season and all other holdouts remain untouched. Confidence is high in the conditional arithmetic for this archived sample; actual maker profitability is unknown.

The outcome-blind [analysis plan](PREREG.md), [coaching prompts](COACH_PROMPTS.md), and calculation were committed first as `4df8b5e56`. The code verified that the archived R140 cohort bytes match its original commit. It accessed recorded pregame price, side, depth and identity fields only; it did not inspect game results, settlement, injury news or price paths. This previously exposed NCAAB sample is not independent OOS evidence and does not answer whether NBA player props have maker edge. [Results and all 16 cells](results.json); [reproducible calculation](price_hurdle.py).

## What the prices demand

For a hypothetical entry price `p`, define `h = p + 0.07 p(1−p)`. Under binary $1/$0 settlement only, with no other costs, `h` is the conditional win rate needed for zero expected net per filled contract under that **unrounded stress**. We compare the recorded same-side ask with `h`; this asks how much numerical room exists if the ask happens to equal the relevant conditional win probability. It does **not** show that the ask is calibrated for filled orders. Actual maker fees, voids, queue selection and rounding can change the result.

The table shows mean **ask minus stressed hurdle**, in cents per contract. Positive values are not returns. It includes repeated hypothetical rule labels and related sides; game counts are shown in the results. Depth is the initial same-side displayed bid size.

| Side | Rule | Depth <100: intentions; mean cents | Depth ≥100: intentions; mean cents |
|---|---|---:|---:|
| YES | midpoint | 7; −0.479 | 77; −0.216 |
| YES | midpoint −1¢ | 7; +0.512 | 74; +0.737 |
| YES | midpoint −2¢ | 7; +1.505 | 72; +1.703 |
| YES | bid +1¢ | 0; unavailable | 12; −0.407 |
| NO | midpoint | 7; −0.380 | 77; −0.226 |
| NO | midpoint −1¢ | 7; +0.605 | 74; +0.727 |
| NO | midpoint −2¢ | 7; +1.592 | 72; +1.693 |
| NO | bid +1¢ | 0; unavailable | 12; −0.407 |

There are **512 rule-labeled intentions across 42 games**, but only **488 distinct ticker/side/price combinations**: 24 labels repeat a hypothetical price. Different rules, sides and team markets also share games. These counts are neither independent executions nor independent observations. A one-cent increase satisfies the original passive-and-at-or-below-midpoint condition for **320/512** labels; it satisfies it for **0/168** midpoint and **0/24** bid+1 labels. The eligible +1¢ cases have newly computed hurdle and fee stress in the results; they are not a replay of a changed order's queue or price path. The frozen short snapshots cannot identify fills or nonfills.

The current [Kalshi fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf), last updated July 7, 2026, specifies a default maker multiplier of zero with exceptions and a general taker factor of 0.07. Its [fee page](https://kalshi.com/fee-schedule) identifies maker charges on most combos. The nonstandard series table was not independently retrieved in full. Neither the actual series/account fee, contract-size rounding nor a later schedule was authenticated here; **0.07 is a mandated stress, not a claimed maker fee**.

## Existing preregistrations: formally reported, not closed or changed

| Study | Registered real-price cohort | Economic status | Maximum calendar dates in original discovery / validation |
|---|---|---|---:|
| [R139](../round_139/REPORT.md) | 43 college games; 532 overlapping paper labels | 0/8 economic slots scored; outcomes embargoed until noon PT Dec 11 and any applicable later seal; independently committed rule-audited grader required | 1 / 6 |
| [R140](../round_140/REPORT.md) | 42 college games; 512 overlapping labels | 0/16 economic slots scored; outcomes embargoed until noon PT Dec 11 and any applicable later seal; queue/fill and settlement proof missing | 7 / 7 |

The original studies require **20 independent dates**, 40 games and 200 authenticated fills per cell before inference, as well as whole-date clustering, their complete 8- and 16-slot BY families, fee and separately re-evaluated +1¢ stresses, and independent validation. The inclusive calendar maxima alone show that their original fixed discovery and validation windows cannot satisfy the 20-date rule. An extension would require its own prospective preregistration and is not authorized while this lane has two unscored frozen cohorts. A later outcome score, if permitted, must not imply these studies met the promotion gate. Neither no sampled crossings nor censored books establishes zero fills or negative EV.

The [round 37 NBA protocol](../round_37/FORWARD_PREREG.md) remains unchanged: discovery October 2027–January 2028, validation February–April 2028, separate sealed final October 2028–January 2029. Before future research, document source sequence, receipt and exchange clocks, order arrival bounds, priority, size, gaps, halts, and independent injury timing; use official final settlements and applicable dated fees. If counterfactual fills remain unidentifiable, report bounds and censoring rather than an invented haircut. This round did not build a settlement reader or start a collector.

## Scoreboard and large-ticket readiness

[Scoreboard entry](SCOREBOARD_ENTRY.md) preserves exposed R812 model-versus-ask metrics by sport and prop type; no new forward model probabilities or outcomes were scored. The selected, previously exposed Nov 13–15 mixed-sport reference remains **473 legs**, model/ask log loss **0.375 / 0.313**, hit/model/ask **89.6% / 79.8% / 90.6%**. It is not the sample tested here.

Round-built 750x+ paper tickets / authenticated combo payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Full-day totals, calibrated joint chance and fill haircut are unknown. Gross payout-implied break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. Single-leg entry price savings do not establish joint EV.

[OURS, OPEN] A lower fee-stressed hurdle may look attractive relative to the displayed ask even as the conditional outcomes of filled passive bids eliminate that gap. Falsify with independently captured queue-evidenced fills, official outcomes, actual fees and a preregistered, clustered forward comparison in either direction; this round estimates no such effect.
