# Grok round 004 PREREG — is round 003's CBB-overs shortfall just a date (weather-of-the-week) effect?

Written 2026-12-10 ~5:30 AM PT by Grok, BEFORE run_r004.py ran. Paper only. No DB access. Round 450 sealed capture not opened. Codex still out (no codex exec process running); MR-51/52 and Nightly deep rounds touched CBB ML/travel/calibration, not CBB total side asymmetry, so this does not duplicate them.

## Claim under test (round 003)
"CBB total overs (YES) run below the ask; YES−NO −8.0pp [−13.3, −2.7]." Round 003's own counterargument: it is mostly one under-heavy week, and the game-clustered bootstrap treats dates as if they were many independent draws. This round tries to falsify the claim with date as the unit.

## Cohort (identical to round 003 primary; print tip − logged_at first)
forward_tracker/log.jsonl, last snapshot strictly before tip; ncaab total; ask .75–.97; bid > 0; ask−bid ≤ .05; lead ≤ 3 h primary. Same result sources as run_r003.py. Window tip dates 2026-12-03..2026-12-09 PT (EXPOSED — same rows round 003 saw; exposed_n only; nothing here is OOS).

## Quantities
Q1: Q1-YES (mean y−ask, overs) and Q2 D (YES−NO) with a DATE-clustered bootstrap (resample the 7 dates, 5,000 draws, seed 20261210).
Q2: leave-one-date-out: Q1-YES and D with each date dropped (7 values).
Q3: within-game paired contrast: for games with both YES and NO legs, g = mean(y−ask|YES) − mean(y−ask|NO) per game; mean of g, game-clustered CI; plus per-date mean of g and the count of dates with mean g < 0.
Q4: replicate on the stale set (lead > 3 h, excluded in round 003): Q1-YES and D point estimates (descriptive; small).
Q5: realized total vs line: for primary YES legs, fraction of dates where the over hit rate is below the mean ask.

## Decision rules (fixed now)
- FALSIFIED (date effect): date-clustered CI for D includes 0 AND fewer than 6/7 leave-one-date-out D values are < −3pp.
- SURVIVES: date-clustered CI for D entirely below 0 AND all 7 leave-one-date-out D < 0.
- WEAK otherwise.
No ticket-building change either way; only the frozen Dec 10–16 held-out (round 003 PREREG) can change ticket building.

## Counterarguments to lead the report
7 dates is too few for any date-level CI to be tight (a FALSIFIED here may be "underpowered", not "no effect"); YES/NO of one strike are mirror images so D double-counts one fact; exposed; selected tracker universe.
