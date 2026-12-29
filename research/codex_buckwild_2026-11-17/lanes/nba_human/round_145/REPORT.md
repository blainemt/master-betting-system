# Head coach: R144 measured the toll; now account for the middle

R144's fixed three-point total forecasts were assumptions and its stress test did not show an edge. R137's negative guaranteed ladder margins also did not, by themselves, rule out a profitable middle: both legs can win. This round computes how often that must happen at the previously recorded native asks. The next drill is to score the original frozen cohorts after their gates and verify actual market terms and settlement, not invent a middle probability.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is **high** in the conditional arithmetic on R137's saved rows; **unknown** for middle probabilities, execution, settlement and economic edge. The [audit plan](PREREG.md) and [coaching questions](COACH_PROMPTS.md) were committed as `f7911914b` before the calculations. It opened **zero** economic preregistrations, ran **zero** settled economic tests, formally reports **four** existing studies below, and promoted nothing. These status reports are neither scores nor closures.

## What the frozen books require

R137's existing prospective screen contains 286 displayed, size-backed adjacent-rung pairs across eight NBA games, from one Dec 1 slate. Its payoff construction purchases the easier YES and the harder NO. If these contracts settle on compatible, normal binary terms, the pair pays $1 outside the middle and $2 inside it. With one unit on each leg and both obtained at the recorded asks, the required middle probability for break-even is **both asks + both fee proxies − $1**. For example, a 7.8% hurdle means a middle hit chance greater than 7.8% is needed for positive expected profit per pair, under those assumptions; it is not an estimate of the actual middle chance.

| NBA market | Pairs / games | Required middle hit, min / median / max | Required middle hit under R137 stress, min / median / max |
|---|---:|---:|---:|
| Spread | 108 / 8 | 2.27% / 7.99% / 13.55% | 3.34% / 9.98% / 15.53% |
| Total | 112 / 8 | 4.66% / 9.42% / 28.48% | 6.65% / 11.41% / 29.79% |
| Player points | 66 / 5 | 17.17% / 32.45% / 55.49% | 19.15% / 34.40% / 57.41% |

These are pair-weighted descriptive ranges, not independent-game samples or confidence intervals. All 286 hurdles are positive and below 100%; whether any actual middle chance clears a hurdle is **unknown**. Exact thresholds and scoring distributions matter: a wider price hurdle does not itself tell us whether a particular middle is likely. All amounts use R137's continuous per-contract fee proxy `0.07 × p × (1 − p)`; actual exchange fee rounding is not modeled. R137's stress adds one cent to each ask **but caps each at 99¢**. It capped 11 spread legs and one total leg; for those legs it is less than a full one-cent worsening and may represent an unavailable price. It is a fixed protocol sensitivity, not proof that either stressed leg would fill.

[Code](hurdle.py) recomputed all 286 saved margins from asks and fees. An [independent check](verify_hurdle.py) reproduced all family summaries from the original stored margins and counted capped stress legs ([results](hurdle_results.json), [verification](verification.json)). Both rely on the same previously captured screen and do not independently authenticate event mapping, rules, timestamps or execution. R137 retained parsed response bodies rather than original wire bytes; it did not establish that displayed depth persisted until both legs could fill. DNP, void, canceled, disputed, corrected and nonbinary outcomes can invalidate the simple $1/$2 identity. This is an outcome-free derived price hurdle; it has no middle-probability estimate, ROI, model score, new statistical test, or p-value. The original six-slot settlement family remains unscored, with its original BH/BY and game/date clustering rules unchanged; its three decreasing-threshold slots had no eligible observations in the original screen.

## Existing preregistrations

| Study | Frozen sample as reported | Earliest gate, PT | Status |
|---|---:|---|---|
| [R137 adjacent ladders](../round_137/PREREG.md) | 286 priced pairs / 8 games | Dec 2, 4:00 AM | WAITING; verify actual terms, identity, game finality and all venue outcomes. |
| [R138 recovery and altitude](../round_138/PREREG.md) | 1 game / 4 overlapping factor-side rows | Dec 2, 1:30 AM | WAITING; authenticate settlement; overlap is one game, not four. |
| [R139 previous script](../round_139/PREREG.md) | 4 games / 8 factor-side rows | Dec 2, 4:00 AM | WAITING; authenticate identity, rules and finality. |
| [R140 starter workload / total](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 AM | WAITING; authenticate full-game terms, event and final venue settlement. |

Times are necessary, not sufficient; unresolved markets must stay unresolved. The original seven-day validation windows cannot meet their ten-date inference gates. Their frozen rules and dates cannot be changed after the fact. The lane already has more than two unscored frozen cohorts: no new cohort was opened and none was retired. The old instruction to produce a newly settled economic test was not met; those outcome gates have not arrived. No target outcomes or named sealed pools were accessed.

## Scoreboard and 750x readiness

| Sport / market | Newly settled independent legs | Model vs ask log loss / calibration | Paper ROI at ask plus fee / stress |
|---|---:|---|---|
| NBA spread, total and points ladders, R137 | 0 | Unknown: no frozen model or final outcome | Unknown / unknown |
| NBA winner, R138–139 | 0 | Unknown: no independent model or final outcome | Unknown / unknown |
| NBA total, R140 | 0 | Unknown: no final outcome | Unknown / unknown |
| Other sports / markets | Not assessed | Unknown | Unknown |

New 75–<85% and 85–<95% model legs graded: **0 / 0**. Exposed mixed-sport Nov 13–15 background remains **473 selected legs**, model/ask log loss approximately **.375/.313**, and hit/model/ask **89.6%/79.8%/90.6%**; it is neither fresh nor sport-specific. Round-built 750x+ paper constructs / authenticated maker prices / positive-EV constructs / settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day counts are unknown. Gross pre-cost break-even is **0.133333% at 750x** and **0.100000% at 1000x**. Calibrated joint chance, real payout, fill haircut and the joint-to-break-even gap are unknown. No 99%-versus-50% claim is supported.

Next: after each original gate, independently check the saved pregame ticker, team, threshold and settlement terms against suitable historical evidence; then grade all eligible rows, preserve voids and unavailable results, and apply the original family and uncertainty rules. The middle-probability question needs a separately preregistered and prospectively captured study only after the lane cap permits it; R137's reported pair costs alone cannot establish it. Do not backfill missed capture windows, change frozen lists, or use a sealed holdout as an extension.

This round read the standing orders, current priorities, required coaching guidance, the prior lane report, four original protocols and selected related reports. It did **not** complete a full substantive review of every previous main-round report; no comprehensive novelty claim is made. Shared logs contain unrelated uncommitted work: the round-owned entries are committed; shared log additions are left uncommitted to avoid committing other lanes' changes. Paper only: no bet, order, RFQ or ticket was placed.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; 286 previously frozen pair prices transformed into conditional middle break-even hurdles; four open studies formally reported, none scored or retired; zero new economic preregs or promotions; execution and actual middle probabilities unknown.
