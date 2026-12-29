# Head coach: the middle hurdle is arithmetic; check the evidence before scoring

R145 correctly showed the price hurdle for a middle, but it could not estimate the middle probability or verify that the original winner-market grader had the right identity and terms. This round checked the actual pregame custody for the two frozen winner studies. The saved prices and mappings reconcile, but explicit overtime wording is absent from the captured market-level text. Drill the historical rule evidence and the original settlements after their gates; do not turn a matching price into a claimed edge.

**Verdict: NEEDS_FORWARD_DATA.** As of Dec 1, 2026, 5:53 AM PT, this round opened **zero economic preregistrations**, formally reports **four** existing studies, scored **zero** settled economic tests, and promoted nothing. The [audit plan](PREREG.md) and [coaching board](COACH_PROMPTS.md) were committed as `0570a58ce` before this diagnostic. Those four status reports are not scores, closures, or retirements. This does not meet the older requirement for a settled economic test; the newer cap and original embargoes prevent opening another study or scoring these prematurely.

## Frozen pregame evidence

| Check | R138: short recovery | R139: previous game script |
|---|---:|---:|
| Factor-side rows / distinct physical games / markets | 4 / 1 / 1 | 8 / 4 / 4 |
| Original response-body SHA-256 values reproduced | 21 / 21 | 21 / 21 |
| Original receipt hash matches cohort | yes | yes |
| Enrolled row: captured ticker/event, start and home-away identity agree | 4 / 4 | 8 / 8, after NY alias below |
| Enrolled row: ask, displayed opposite bid size, time and fee reconcile | 4 / 4 | 8 / 8 |
| Market-level rules explicitly say overtime | 0 / 4 | 0 / 8 |

The factor and direction rows overlap; they are **not** independent samples. The five physical games do not overlap between these two cohorts. Captured books completed 18.25 hours before scheduled tip in R138, and 15.91–19.91 hours before tip in R139, exceeding the original one-hour minimum. Every captured opposite-side best-bid size for the selected rows was at least one contract. These are indications at capture, not proof of an actual or persistent fill. No external source, venue rulebook or live endpoint was queried.

The first literal comparison flagged both New York rows: ESPN's archived schedule uses `NY`, while the cohort and venue use `NYK`. The **existing** R139 enrollment code already listed this alias; the archived ESPN team ID 18 and name New York Knicks support it. The audit was corrected to require that ID and name before mapping NY to NYK; the JSON retains the literal failures as well as the normalized checks. This is a transparent diagnostic correction, not a change to a cohort or original protocol. R139's other six rows matched literally.

The captured market text says the named team wins the named basketball game, and secondary language refers to the official final result if the game begins within 48 hours of its original start. It does **not explicitly spell out overtime**. That is not evidence the venue excludes overtime or settles incorrectly; it means this audit cannot independently verify the original R139 rule-compatibility condition or historical rule version from those fields alone. Require appropriate contemporaneous official terms or a documented, sound reason the archived terms suffice before treating this issue as resolved. Canceled or not-started-within-48-hours games can resolve at fair price; do not turn these or other nonbinary results into losses. Later settlement remains independently unverified.

[Audit code](audit.py) rehashes source bytes and checks each frozen row; [per-row results and source digests](audit_results.json) preserve the evidence. Both local captures already stored original response bytes. This is an independent reimplementation of a subset of checks, **not** a full factor/exclusion audit, external authentication of historical rules, confirmation of system-clock accuracy or proof of execution. It does not inspect target outcomes. No CI, effect size, multiplicity adjustment or p-value applies to these deterministic source checks. A false alias, unauthenticated factor coverage, an unavailable historical rule or a later disputed/nonbinary settlement must stay visible rather than be forced into a pass.

## Four open studies

| Existing protocol | Frozen sample already reported | Earliest outcome gate, PT | Status |
|---|---:|---|---|
| [R137 adjacent ladders](../round_137/PREREG.md) | 286 priced pairs / 8 games | Dec 2, 4:00 AM | WAITING; authenticate exact pair terms, target finality and every venue outcome. |
| [R138 recovery and altitude](../round_138/PREREG.md) | 1 game / 4 overlapping factor-side rows | Dec 2, 1:30 AM | WAITING; settle only after gate and confirm terms, identity and finality. |
| [R139 prior script](../round_139/PREREG.md) | 4 games / 8 factor-side rows | Dec 2, 4:00 AM | WAITING; independently establish historical overtime/settlement compatibility and finality. |
| [R140 starter workload / totals](../round_140/PREREG.md) | 5 games | Dec 2, 4:00 AM | WAITING; verify original full-game terms, normal final and threshold. |

Times are necessary but not sufficient. Follow each unchanged original protocol, account for all voids and failed lookups, and apply its original family, game/date clusters, fee and stress rules. The original seven-date windows cannot meet their ten-date inference gates. No sealed cohort, target result, or protected pool was accessed. The original winner protocols have six planned directional slots each and no independent model forecast; there are no fresh effect sizes, economic confidence intervals or p-values to report.

## Scoreboard and readiness

| Sport / market | Newly settled independent observations | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA winner, R138–139 | 0 | Unknown / unknown | Unknown / unknown |
| NBA spread, total, points ladders, R137 | 0 | Unknown / unknown | Unknown / unknown |
| NBA totals, R140 | 0 | Unknown / unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The previously exposed selected Nov 13–15 mixed-sport reference is 473 legs, model/ask log loss approximately **.375/.313**, and hit/model/ask **89.6%/79.8%/90.6%**. It is not a new independent or sport-specific result. New 75–<85% and 85–<95% model legs graded: **0 / 0**. Round-built 750x+ paper constructs / authenticated maker payouts / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; whole-day counts, calibrated joint probability, fill haircut and joint-to-break-even gap are unknown. Gross pre-fee break-even is **0.133333% at 750x** and **0.100000% at 1000x**. No 99%-versus-50% opportunity is established.

Next round: after the fixed gates, authenticate the relevant contemporaneous terms and independently score every eligible original row; retain raw settlement evidence and unresolved results, and report all original slots with their registered inferential gates. Preserve the Dec 8–14 holdout and every separately named seal. No new cohort until the lane cap permits it. This round did not comprehensively review every prior main-round report, so makes no full-history novelty claim. Scope restrictions precluded editing the shared playbook and shared feature universe; the five candidate blind spots are in this round's [feature universe](FEATURE_UNIVERSE.md). Shared logs contain concurrent work, so this round's appended entries are also preserved in round-owned files and only round-owned files are committed. Paper only: no bet, order, RFQ or ticket was placed; no production service or model was changed.

VERDICT_SUMMARY: NEEDS_FORWARD_DATA; four original preregs reported waiting, zero economic tests and zero new economic preregs; 12 pregame rows reconciled subject to documented NY alias and unresolved explicit overtime terms; no promotion.
