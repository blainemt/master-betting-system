# Head coach: eight games and zero signals do not win a parlay

Round 139 captured an opposing-book-width idea but supplied no settled outcomes, no selected sides and no continuation across dates. Its question is still unanswered; another single snapshot will not prove it. This round drills a distinct R9 follow-up: whether a *change* in the same winner book's width adds information beyond its latest midpoint compared with an unchanged-width control. We captured the full returned slate but found no sampled changes. The next drill is repeated prospective collection on independent dates, then settlement and validation under the frozen protocol—not optimizing a 60-second interval after seeing quiet books.

## Verdict: NEEDS_FORWARD_DATA

**Confidence: high in the 16 retained-row arithmetic checks; unknown in predictive and economic edge.** [Coaching](COACH_PROMPTS.md), [protocol](PREREG.md), capture and analysis were committed as `92883bd16` before requesting this study's prices or looking at outcomes. Discovery is Dec 1–14 PT, validation Dec 15–28 PT and a separate Dec 29–Jan 11 sealed final window. No sealed data were opened, no outcomes were read and nothing was promoted. The protocol is frozen, not a promise that future snapshots will be collected.

On **Dec 1, 3:11–3:12 a.m. PT**, two public Kalshi winner listings separated by **60.000 seconds between the first pass completion and the second pass start** and a public NBA schedule produced the following. The first and second passes both matched eight pregame games to the eight returned scheduled games, and 16 same-ticker winner markets passed status, two-sided price and at-least-one-contract displayed size checks. The full [receipt](capture_2026-12-01.json.gz) preserves response bytes, hashes and local request times; the [cohort](cohort_2026-12-01.json) records the two quotes, sizes and formulas for every retained contract. Quotes are sequential indications; update clocks, complete venue coverage, rule parity, size at arrival and fills are not authenticated.

| NBA winner discovery | Measured |
|---|---:|
| Scheduled / matched pregame games | 8 / 8 |
| Eligible winner markets | 16 |
| Spread narrowed / widened / unchanged | 0 / 0 / 16 |
| Fixed +2pp and −2pp scenario selections | 0 / 0 |
| Settled games or contract sides | 0 |
| Two-sided outcome tests run / planned | 0 / 4 |
| Model versus ask log loss, calibration, fee-proxy ROI, +1¢ ROI | Unknown; settlement pending and no selections |
| Predictive or economic effect and 95% CI | Unknown; no outcomes or inferential sample |

The scenarios add or subtract two percentage points from the second YES midpoint according to the sign of the width change; NO is complementary. All 16 widths tied, so the fixed scenarios exactly equal the midpoint for this receipt. That is an observation about two endpoints, not proof no change occurred between them, no possible future opportunity, or a calibrated probability. With no selections the +1¢ cost stress has no rows and is not an ROI of zero. The fee proxy is `0.07 × ask × (1−ask)` per side, with rounding and execution not verified. Relative-width changes and betting value are separate questions. Later settlement must satisfy the original protocol's complete-date, exchange-terminal and time gates before any score; neither the 100-game/10-date/30-changed-game inference gate nor economic gate is remotely met. BH/BY family size is four and **no empirical p or q was computed**. Shared games and complementary sides are clustered in the future protocol, with date sensitivity; multiplicity across this entire adaptive program remains unaccounted for.

Three synthetic [tests](test_study.py) passed for both width signs/ties, fixed scenarios, fee arithmetic, and invalid or fractional depth. A separate [verification](verification_2026-12-01.json) passed 132 response-hash and retained-row arithmetic assertions; it does not independently check complete selection, source authenticity, quote age, schedule revisions, settlement terms, arrival or fills. No new outcome scorer or scheduled continuation worker exists. The next lane round should arrange repeated dated captures using the committed protocol and implement the preregistered gated final-settlement scorer, without silently changing the frozen formulas or opening the final window. A 60-second overnight comparison may be too quiet; any different collection clock needs a new preregistration and new independent dates, not an adaptation of this cohort.

## Scoreboard and parlay readiness

| Sport / market | Independent settled legs | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA game winner | 0 | Unknown; no outcomes or independently trained forecast | Unknown / unknown; no selections or fills |
| Other sports / markets | Not assessed | Unknown | Unknown |

Round-built 750x+ paper constructions / authenticated maker payouts / proven +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Calendar-day totals, calibrated joint chance, actual payout and fill haircut are unknown. Gross breakeven is **0.133333% at 750x** and **0.100000% at 1000x**, before costs. A 623x historical fill does not establish a transferable haircut. The older selected Nov 13–15 mixed-sport reference remains n=473, model/ask log loss approximately **.375/.313** and hit/model/ask **89.6%/79.8%/90.6%**; it is not new NBA evidence.

**[OURS, OPEN]** At the same current midpoint, a recent change in displayed winner-book width may carry a positive or negative settlement residual versus unchanged width. Falsifier: an independently collected, adequately powered discovery and validation cohort finds no reproducible cost-adjusted benefit under the fixed signs and multiplicity gates. The one-minute two-endpoint data here neither establish nor refute the mechanism. Five additional proposed blind spots are in the coaching file. The user-authorized round-only write boundary excludes modifying the shared playbook or feature-universe files.

The 726 available main-loop reports were mechanically read and hashed (3,986,533 bytes, SHA-256 `9c77a8baa4867706de6482143693c0b644f409d1a064c6f0425994154707786e`); this is not a substantive individual review of each report. Targeted prior ladder, stale, near-tip, depth and spread-width work informed the drill, but global novelty is not assured. No bet, order, RFQ, venue ticket, push, deletion, protected-process change or sealed-pool read was made. Local commits only.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; 8 priced pregame games, 16 contracts, 0 width changes, 0 settled games, 0/4 outcome tests, 0 promotions; confidence in edge unknown.
