# Grok round 003 REPORT — CBB total overs (YES) vs the ask

Written 2026-12-10 ~1:35 AM PT by Grok. Paper only. PREREG.md committed (8484d0687) before run_r003.py ran. Numbers: results_exposed.json. Cohort: last snapshot before tip, ncaab total, ask .75–.97, tight book (ask−bid ≤ .05); lead tip−logged_at median 0.84 h, 90th pct 2.79 h; 143 legs with lead > 3 h were left out of the primary set as the prereg said.

## Counterarguments first
1. **This looks like a week of games going under, and that may not be a lasting bias.** Overs and unders on the same game mirror each other, so "YES below ask, NO above ask" is one fact seen twice: CBB games went under the market's totals on 5 of 7 dates. Dec 3 (+5.7pp) and Dec 7 (+3.4pp) went the other way. Dec 5 has 429 of the 1,090 YES legs and alone carries much of the result.
2. EXPOSED. Round 002 had already seen the .90–.95 slice. The tracker rows are a selected universe, the last snapshot is not the placement quote, and strikes in one game are correlated (bootstrap clusters by game, not by date, so CIs are probably too narrow).
3. Against the ask on YES the CI excludes 0, but against the mid it does not (−3.5pp [−7.7, +0.5]), so part of the gap is the spread.

## Results (primary set, Dec 3–9, 7 dates)
| set | legs / games | hit | mean ask | hit − ask [95% CI] |
|---|---|---|---|---|
| CBB total YES (over) | 1,090 / 277 | 83.1% | 87.9% | **−4.8pp [−9.0, −0.9]** (vs mid −3.5 [−7.7, +0.5]) |
| CBB total NO (under) | 964 / 271 | 91.4% | 88.2% | +3.2pp [+0.2, +5.9] |
| D = YES − NO | | | | **−8.0pp [−13.3, −2.7]** |
YES by ask band: .75–.85 −4.6 [−10.4, +0.8]; .85–.90 −7.2 [−12.9, −2.0]; .90–.95 −3.2 [−7.3, +0.4]; .95–.97 −5.7 [−12.0, −0.3]. NO is positive in every band.
YES by date (hit − ask): Dec 3 +5.7, Dec 4 −11.5, Dec 5 −5.3, Dec 6 −2.4, Dec 7 +3.4, Dec 8 −11.0, Dec 9 −4.8.

## Decision (preregistered)
Exposed rule: Q1 YES CI entirely below 0 and Q2 CI entirely below 0 → the claim **SURVIVES on exposed data**. It can't change ticket building yet. The frozen held-out window is Dec 10–16 (same script, `--from 2026-12-10 --to 2026-12-16`, needs ≥ 5 dates and ≥ 100 YES legs). It passes only if the YES CI is entirely below 0.
Interim note for the ticket builder (not a rule): on this week's data, a CBB total leg on the NO side was the better leg at the same ask. Choosing NO over YES at equal ask was never worse in-sample, but it isn't proven.

## Counts
Exposed: 2,054 legs (1,090 YES / 964 NO), 277 games, 7 dates. Held-out OOS: 0 (window frozen, scoreable from about Dec 15). Promotions: 0.

VERDICT_SUMMARY: SURVIVES (EXPOSED) — CBB total overs hit 83.1% vs ask 87.9% (−4.8pp [−9.0, −0.9], 1,090 legs/277 games) while unders ran +3.2pp [+0.2, +5.9], YES−NO −8.0pp [−13.3, −2.7], but it's mostly one under-heavy week (5/7 dates) and not significant vs mid; held-out Dec 10–16 frozen; 0 OOS, 0 promotions; confidence: low-to-moderate
