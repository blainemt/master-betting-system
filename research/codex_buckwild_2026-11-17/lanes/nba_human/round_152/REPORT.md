# Head coach review: a waiting label is not an edge

Round 151 respected the embargo but did not produce an economic score or improve the outcome gate. R140 has only five frozen games, so even perfect grading cannot prove its workload coefficient. Today's drill checks whether its existing independent validator can accept the wrong matchup or an impossible NBA score; grade all four cohorts after their gates rather than repeat this synthetic drill.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high for the nine fabricated examples below; whether the real cohort has any such problem is unknown. Four previously opened studies are formally reported below. Zero new preregs, cohorts, economic outcome tests, settled observations, or promotions. A WAITING report neither scores nor closes a prereg. The manager's explicit cap prohibits creating the requested new PREREG while at least two lane cohorts remain unscored; none was retired merely to evade the cap. This round's software check is not a historical replay or a new economic study.

## The drill

The [R141 validator](../round_141/audit_r140.py) checks venue ticker, ESPN game ID, normal final status, total, and venue agreement, but did not inspect the competitor identities or reject an NBA tie or negative/boolean score. Using exclusively invented responses and the actual old validation function, the prior validator accepted **five of five invalid examples**: wrong opponent, duplicated team, tied final, negative score and boolean score. It rejected cancellation, a missing competitor and a venue/score disagreement; it accepted the properly matched synthetic final.

The separate [additional guard](validate_r140.py) accepted that valid fixture and rejected all eight invalid fixtures, as recorded in [synthetic results](synthetic_results.json). It checks the exact frozen away/home abbreviations, two distinct competitors, nonnegative integer scores and no tie in addition to the prior checks. Unrecognized legitimate aliases fail closed and require independent review, not forced matching. **No claim is made that any fabricated error occurred in the real cohort.** Synthetic cases do not establish real event identity, original prices, settlement rules, statistical validity, profitability or a model improvement.

For later grading only, the optional `--grade` mode refuses to read an outcome file before **Dec 2, 4:00 AM PT**; that rejection was tested using a nonexistent path. After the gate it checks the frozen R140 cohort hash, row preservation, corresponding receipt URLs and the additional guard on resolved rows; unresolved rows remain unresolved. Run it on an independently obtained R140 grade artifact without altering any old cohort or prereg. A pass is necessary but insufficient: independently authenticate the actual event, teams and terms, normal final, result, all missing/voids, fee arithmetic and inferential calculations. The original grader's generic completed flag alone remains insufficient; do not publish its aggregate before these checks. The code reads no real outcome by default, uses no network and does not place or simulate venue tickets.

## Existing prospective studies — formal status

| Study | Frozen price sample already reported | Earliest PT gate | Status / next action |
|---|---|---|---|
| [R137](../round_137/PREREG.md), adjacent ladders | 286 sized pairs / 8 games | Dec 2, 4:00 AM | WAITING; authenticate identities, paired terms, nonbinary outcomes and final venue settlements. |
| [R138](../round_138/PREREG.md), recovery | 1 game; four overlapping factor-side rows | Dec 2, 1:30 AM | WAITING; finality, event identity and terms required. |
| [R139](../round_139/PREREG.md), prior game script | 4 games; eight factor-side rows | Dec 2, 4:00 AM | WAITING; independently establish game and team identity, terms and finality. |
| [R140](../round_140/PREREG.md), prior starter workload / totals | 5 games; A=2, B=3, C=0 | Dec 2, 4:00 AM | WAITING; all original gates plus additional validation and final settlement required. |

Gate times are necessary, not sufficient. Report unresolved and void cases, both directions, 12 R140 prespecified slots, its actual scored-test count, +1¢ stress, game/date clustering and original multiplicity rules. One date cannot satisfy R140's 10-date and 100-game promotion requirements. Its Dec 1–7 validation window cannot itself supply ten dates; an extension needs its own prereg only when permitted. The separately sealed Dec 8–14 period and all named protected holdouts remain untouched.

## Market and parlay scoreboard

| Sport / market | Newly settled OOS observations | Model / ask log loss and calibration | Paper ROI after fee / +1¢ |
|---|---:|---|---|
| NBA totals, winners, spreads and props | 0 | Unknown / unknown | Unknown / unknown |
| Other sports / market types | Not tested | Unknown / unknown | Unknown / unknown |

The previously exposed selected Nov 13–15 mixed-sport reference remains **473 legs**, model/ask log loss about **0.375/0.313**, observed/model/ask **89.6%/79.8%/90.6%**. It is neither a new result nor an NBA-specific estimate. Round-built 750x+ paper constructs / maker prices / positive-EV proven / newly settled / hits: **0/0/0/0/0**; whole-day counts, calibrated joint chance, actual fill haircut and payout remain unknown. Gross pre-fee joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**. No 99%-versus-50% opportunity was established.

This round did not complete the requested full read of every prior main-loop report; no exhaustive novelty claim is made. Paper only: no bets, orders, RFQs, Kalshi/Dabble tickets, protected service changes, or outcome access.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four existing studies formally WAITING, zero newly opened economic preregs or scored outcomes; five synthetic cases accepted by the old validator are rejected by the additional guard; no promotion.
