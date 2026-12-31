# Round 608 preregistration correction 1 — deterministic tie-break for same-date prior games

**Written:** 2026-12-30 ~08:50 PT (after the first off-box scoring run and its independent verification found a tie-ordering discrepancy; before registering any look in `LOOK_LEDGER.jsonl`).

## What happened

The pre-registered factor rules say "last min(10, n) prior same-season games" and "prior games 6–15 most recent" for the two form factors, ordered by date. The outcome table `nba_outcomes_599.parquet` contains **7 team-date duplicate rows** (different `gid`, same team on the same date): DAL 2026-11-15, DET 2026-10-28, DET 2026-11-18, LAL 2026-11-18, MIA 2026-10-24, TOR 2026-11-18, UTAH 2026-11-18. These are a source-data artifact (NBA teams do not play twice on one date; the rows differ in `gid`/`srcs` and may be mis-dated scoreboard/update rows).

When a team has two prior games on the same date at a window boundary, the order of equal-date games decides which game is inside the 10-game or 15-game window. The first worker run sorted by date only (pandas quicksort), so equal-date games had an unspecified order. The independent verifier sorted by `(date, gid)` and found:
- `total_vs_form10`: **1 of 2,894** panel rows differed (max abs diff 1.100);
- `form_momentum`: **2 of 2,894** panel rows differed (max abs diff 3.575);
- `h2h_total_gap`: 0 rows (mean over all prior meetings is order-independent).

## Frozen correction (outcome-independent)

Prior game history for the form factors is ordered ascending by **`(match_date, gid)`** (ESPN game id as string). This is deterministic and uses no outcome information beyond the already-frozen outcome table. The worker was updated to this sort order, scoring was re-run off-box with the same frozen cohort, folds, models, looks, seeds and bootstrap, and the result was re-verified.

The initial (pre-correction) run gave look1 ΔBrier −0.00015208, look2 +0.00024665, look3 +0.00024160 (all Holm p 1.0); the corrected run gave look1 −0.00014993, look2 +0.00023639, look3 +0.00024160 (all Holm p 1.0; see `REPORT.md` / `result.json`). The correction changes 3 factor values out of 2,894 panel rows and no design, cohort, look, seed or decision rule. No look was registered in the ledger before the corrected run was verified.
