# Head coach: a sound warning needs a price threshold

R143 exposed gaps in an outcome validator, but produced no economic score or estimate of whether its proposed forecasts could clear friction. This round turns R140's frozen pregame books and ±3-point forecasts into an exact hurdle: even if those forecasts are correct, a one-cent worse ask erases every positive scenario value. Next drill the original frozen cohorts through authenticated settlement after their gates; measure whether any forecast is accurate before claiming that it beats the market.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is **high** in this narrow arithmetic on the frozen rows, and **unknown** in any forecast edge, future fill, or real profitability. This is a pre-outcome audit of R140, not a settled economic test. The [audit plan](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `18fb437e8` before the calculations. It opens zero new economic preregistrations, scores zero settled tests, formally reports four already-open preregistrations below, and promotes nothing. Those status reports do not close or score them. R137–R140 remain open and none was retired.

## Scope limitation

This round reviewed the standing orders, priorities, the previous lane report and the original R137–R140 preregistrations and reports. The requested full review of all 741 prior main-round reports was not completed; no claim of a comprehensive novelty search is made.

## What the frozen prices demand

R140 froze one sized total book per game, a midpoint `m = (YES ask + 1 − NO ask)/2`, and both YES forecasts `m − .03` and `m + .03`. For each of **5 games**, two shifts and two sides give **20 scenario-side calculations**, not 20 independent games. The forecasts are deliberately fixed assumptions, not trained or validated probabilities. For a side priced at `a` and forecast `q`, the calculation is `q − a − .07a(1−a)`, per contract, using the registered continuous fee proxy.

- At recorded asks, **10 of 20** scenario-side values are positive: one direction under each sign for each game. Their expected profit is **0.2500–0.7563 cents per contract**, conditional on the assumed scenario probability being correct. These opposite signs cannot both be correct for the same game; this is not 10 verified opportunities.
- Add **1 cent** to the relevant ask and recompute the fee: **0 of 20** are positive; all 20 remain mathematically tradeable. For the 10 originally positive values, stressed hypothetical profit is **−0.7500 to −0.2388 cents** per contract.
- Clearing ask plus fee requires a probability shift from the midpoint of **2.2437–2.7500 percentage points** in the chosen side's direction. After the one-cent stress, the hurdle is **3.2388–3.7500 points**, above the fixed 3-point shift. These bounds depend on the five observed books, not a general estimate across the market.
- A hypothetical equal YES+NO purchase of the same contract costs **4.4909–5.4972 cents more than $1** after proxy fees; adding one cent to each side makes the excess **6.4881–7.4930 cents**. This accounting assumes complementary normal binary settlement and ignores execution and actual fee rounding; it is neither a trade nor proof that both quoted sides could fill. It does not apply automatically to cancellation, void, fair-value or other nonbinary treatment.

The independently written [decimal verification](verify.py) reproduced **20/20** profits and the hurdle ranges ([verification output](verification.json)). [Audit code](audit.py) and [row-level arithmetic](audit.json) identify the source cohort hash. Both computations rely on the same existing cohort: they do not independently establish original quote custody, book persistence, official rule version or clock accuracy. Prior R141 checked its recorded book reconstructions; R143 identified identity and rules checks still needed before outcome grading. This audit does not estimate an effect, CI, calibration, loss, ROI from outcomes, or probability of execution. There are no new statistical hypothesis tests or meaningful BH/BY calculation here. R140's **12-slot** family and its original correction remain unchanged and unscored.

## Open preregistrations — formal status

| Existing frozen study | Enrolled sample as previously reported | First permitted outcome gate, Pacific time | Status |
|---|---:|---|---|
| [R137 ladder pairs](../round_137/PREREG.md) | 286 pairs in 8 games | Dec 2, 4:00 AM | WAITING; verify pair rules and all venue outcomes. |
| [R138 recovery/altitude](../round_138/PREREG.md) | 1 game, 4 overlapping factor/side rows | Dec 2, 1:30 AM | WAITING; require normal final, correct event and venue settlement. |
| [R139 previous game script](../round_139/PREREG.md) | 4 games, 8 factor/side rows | Dec 2, 4:00 AM | WAITING; authenticate rules, event and home/away identities. |
| [R140 starter workload / totals](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 AM | WAITING; independently check full-game terms, normal final and threshold against venue result. |

Gate times are necessary, not sufficient: exact markets must also settle. Retain unresolved, postponed, void and disputed records rather than turning them into binary losses. Reproduce all originally registered slots and price stress, with game/date clustering and correction as specified; the seven-day validation window itself cannot satisfy the ten-date inference gate. Do not access the Dec 8–14 holdout or other protected pools. Do not alter any old cohort, preregistration, process, or grader.

## Market and parlay scoreboard

| Sport / market | Newly settled independent games | Model vs ask log loss / calibration | Paper ROI at ask plus fee / +1 cent |
|---|---:|---|---|
| NBA full-game total, R140 | 0 | Unknown / unknown | Unknown / unknown |
| NBA winner, R138–R139 | 0 | Unknown / unknown | Unknown / unknown |
| NBA spread, total, points ladder, R137 | 0 | Unknown / unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The earlier selected Nov 13–15 mixed-sport reference remains **473 legs**, model/ask log loss approximately **.375/.313**, and hit/model/ask **89.6%/79.8%/90.6%**. It is exposed, selected, mixed-sport background and is not this round's OOS result. No new 75–<85% or 85–<95% model legs have been graded.

Round-built 750x+ paper constructs / authenticated maker prices / proven positive-EV constructs / settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts are unknown. Pre-cost break-even is **0.133333% at 750x** and **0.100000% at 1000x**; no calibrated joint, executable payout, or fill haircut is available. No 99%-versus-50% claim is supported.

Next: score the existing frozen cohorts only after their gates, preserving raw receipts and independently checking identity, rule compatibility, finality and numerical scoring. Explore a prospective workload coefficient only after the lane cap permits a new cohort; do not equate an assumed three-point shift with an estimated coefficient. This round did not inspect target outcomes or held-out pools and placed no bet, order, RFQ or ticket. Shared logs have unrelated uncommitted changes; updates were appended to the shared logs but not committed, to avoid committing other lanes’ work. Round-owned [scoreboard](SCOREBOARD_ENTRY.md) and [feature entry](FEATURE_ENTRY.md) are committed with this report.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four frozen cohorts formally reported waiting, zero economic preregs opened, zero settled tests, all ten favorable R140 fixed-scenario price margins turn negative under +1c stress; no promotion; arithmetic confidence high, edge unknown.
