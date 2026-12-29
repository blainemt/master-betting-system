# Head coach review: one priced game did not answer the question

Round 138 improved quote custody, but its single game and zero settled observations did not establish a fatigue edge or a forecast improvement. This round drilled a different, explicitly priced human-factor question with four independent prospective games. Four games still do not prove anything: the next drill is more prospectively frozen dates, not another historical replay or an early look at the sealed holdout.

**Verdict: NEEDS_FORWARD_DATA.** Confidence in an economic edge: **unknown**. The Dec 1, 2026 PT cohort has four games with sized native NBA winner asks, zero settled outcomes, and no independently frozen model probabilities. There is no measured effect size, interval, ROI, calibrated edge, or model promotion. Six directional tests were planned and **zero scored**; under the committed protocol, missing slots receive p=1 and BH/BY q=1 provisionally, not as observed significance results. Preregistration commit `a028389a3` predates the capture and cohort commit `8d2575412` predates the games.

| Prior-game condition | Eligible team-games | Distinct games | Priced YES / NO rows | Settled |
|---|---:|---:|---:|---:|
| Latest game overtime | 0 | 0 | 0 / 0 | 0 |
| Latest game win by 15+ | 2 | 2 | 2 / 2 | 0 |
| Latest game loss by 15+ | 2 | 2 | 2 / 2 | 0 |

Prior wins: Atlanta by 24, Minnesota by 18; prior losses: Philadelphia by 38, New York by 24. This is a prior-margin proxy for game script, not a measurement of player minutes, coach intent, or causality. The two sides of each contract are mutually exclusive observations of the same game; they are not eight independent games. Each side's quote and depth are in [the frozen cohort](cohort_v2.json). Prices ranged from 26¢ to 75¢, with at least 58.2 contracts displayed at every captured best price. A displayed order book is not an actual fill or a guarantee that depth persisted. The fee formula is an unrounded proxy and actual fees may differ. +1¢ stress asks are frozen, but stress ROI cannot be calculated before settlement.

ESPN target schedule matched **8/8** games; **16** Kalshi winner books were requested, all successful. [Byte-exact compressed receipts](receipt.json.gz) contain 21 responses, timing and SHA-256 hashes. The independent [verification](verification.json) checks all 21 response hashes and all eight enrolled rows against prior-game identity, margin and period, official winner terms, pregame timing, prices, depth and fee arithmetic. It does not independently audit every excluded game, venue clock synchronization, fill availability or final settlement. Four prior-game team conditions qualified; no other condition qualified, and missing overtime periods would be recorded as unknown rather than no overtime.

The first [cohort output](cohort.json) incorrectly excluded all four qualifying teams: the implementation looked for the phrase “official final result” in the primary rather than the secondary settlement rules. Both outputs and the correction are retained; the primary rule explicitly says the named team wins and the secondary rule mentions the official final result. The fix used the same original receipt, before target outcomes and before games began; the amended cohort was independently checked and committed. This was an implementation correction, not a new capture. The extra wording's explicit reference is to postponed games, so independent review of official overtime and void treatment remains required before any inference from settlement.

The [grader](grade_after_settlement.py) refused to query outcomes before the fixed time gate. Earliest permitted grading is **Dec 2, 4:00 AM PT**, eight hours after the latest scheduled tip in the cohort; it additionally checks ESPN final and final binary Kalshi result and preserves source responses. Outcome, full-portfolio ROI for voids/nonbinary cases, and conditional binary ROI remain unknown. Its future calculations require review against actual final responses, particularly settlement status and cancellation handling. The seven-day validation cannot satisfy the ten-date inference gate; any extension requires a separate preregistration. No December 8–14 sealed holdout was opened.

## Market and parlay scoreboard

| Sport / market | Fresh priced games / settled | Model / ask log loss and calibration | Paper ROI at ask plus fee / +1¢ |
|---|---:|---|---|
| NBA game winners, prior-margin groups | 4 / 0 | Unknown / unknown; no forecast or settlement | Unknown / unknown |
| NBA props, spreads and totals | Not newly evaluated | Unknown | Unknown |
| Other sports | Not newly evaluated | Unknown | Unknown |

Newly graded 75–<85% and 85–<95% model-probability legs: **0 / 0**. Previously reported selected, exposed Nov 13–15 mixed-sport reference remains 473 legs, model/ask log loss about .375/.313 and hit/model/ask 89.6%/79.8%/90.6%; it is not this study's independent result. Round-built 750x+ paper tickets / maker-priced / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**; daily totals are unknown. Gross break-even before fees is **0.133333% at 750x** and **0.100000% at 1000x**. Calibrated joint probability, fill haircut and gap to break-even are unknown; no 99%-versus-50% claim is supported.

Next, after the time gate and final settlement, grade these exact frozen rows, preserving nonbinary and missing outcomes. Separately preregister a longer multi-date forward design, preferably including exact spread/total or player-floor contract identity plus actual coach/rotation workload; do not reuse the four outcomes to choose a winning direction. No live systems or protected datasets were changed. Paper research only: no orders, RFQs, bets, or venue tickets.
