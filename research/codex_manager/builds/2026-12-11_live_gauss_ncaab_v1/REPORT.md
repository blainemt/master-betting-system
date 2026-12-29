# live_gauss_ncaab_v1 — build report (PAPER ONLY)
Frozen at: see `FREEZE.json` (`frozen_at_utc`). Spec: `research/live_game/PREREG_live_gauss_v1.md`. Reproduce: `nice -n 5 python3 build_fit.py` then `python3 dev_holdout.py`, `python3 -m pytest -q test_model.py`.

## Training data
`data/cbb/summaries/*.json` (ESPN NCAAM PBP): 2,142 files; 2,128 usable games ended before 2026-12-11 00:00 PT (last game ended 2026-12-10 8:49 PM PT); 9 lacked PBP, 5 dropped because PBP final score != header score.
Snapshots: one per game per game-minute (t = 2400..60 s in regulation; t = 300..60 s in each OT) = 85,655. `R_i` = points scored from the snapshot to the END OF THE CURRENT SEGMENT (regulation end, or that OT's end). 87 OT games.
Games span 2026-11-01 to 2026-12-10. 289 are neutral-site and are not separated (spec has no neutral term), so the home offset is diluted.

## Fitted parameters (units per team per second)
| r (pace) | home offset h on r | a (variance rate) | rho (corr of R_home, R_away) |
|---|---|---|---|
| 0.0319095 | 0.0031589 | 0.0763354 | -0.0537 |
r = 1.91 pts/min per team (76.6 per 40 min); home +0.19 pts/min; sd of a team's remaining points at t=2400 is sqrt(a*t) = 13.5.
`rho` is the correlation of the *residuals* of R_home, R_away about their fitted means (the raw corr of R_home vs R_away is 0.83 because both scale with t; see deviations).

## Development evidence (NOT promotion evidence)
Chronological holdout: params refit on earliest 1,809 games (by end time), scored on last 319 games (2026-12-05 to 2026-12-10 PT), 12,865 game-minute snapshots, vs naive base rate (dev-train frequency of the same event at that line). Lower is better. Full table with time bins in `results/dev_holdout.json`.
| market/line | Brier model | Brier base | logloss model | logloss base |
|---|---|---|---|---|
| ML (home) | 0.1253 | 0.1995 | 0.3786 | 0.5890 |
| TOTAL over 135 | 0.1300 | 0.1945 | 0.3972 | 0.5799 |
| TOTAL over 145 | 0.1555 | 0.2468 | 0.4648 | 0.6868 |
| TOTAL over 155 | 0.1496 | 0.2332 | 0.4560 | 0.6593 |
| SPREAD home -4 (N=-4) | 0.1037 | 0.1587 | 0.3219 | 0.4977 |
| SPREAD home +1 (N=1, =ML) | 0.1253 | 0.1995 | 0.3786 | 0.5890 |
| SPREAD home +6 | 0.1414 | 0.2359 | 0.4236 | 0.6649 |
The baseline ignores game state, so beating it is a low bar (a code/fit sanity check). It says nothing about beating Kalshi asks; that is judged only by the forward protocol.
Calibration is mildly high on home ML (mean p 0.772 vs 0.727 realised) — the holdout week has fewer home wins than the training mean; not tuned.

## Tests
`test_model.py` (6 pass): t=0 deterministic, t=0 tie → OT (home ML ≈ 0.61), symmetric tie = 0.5 exactly when offset is 0, complements, monotone in line (TOTAL/SPREAD/TEAMTOTAL), monotone in lead.

## Deviations / interpretation choices (none tune anything)
1. `rho` = residual correlation (the raw corr of R's is t-driven and not meaningful for a model with mean r*t).
2. Snapshots include OT minutes (t ≤ 300) in the pooled fit with R measured to end of that OT; regulation-only fit is nearly identical (results/fit_summary.json).
3. PBP score corrections (score drops at the same clock) were kept, using the feed's score after the last play at/before the snapshot clock; ~38% of feeds contain these.
4. Team variance equal for home/away (spec: shared a). Margin and total are therefore independent Gaussians; implemented analytically. OT-after-OT handled geometric, truncated at 4 extra OTs.
5. Remaining-points normal is continuous (no integer lattice/continuity correction beyond the spec's ±0.5 strikes).
6. Holdout split by game end time, ~15% (319 of 2,128 games); holdout/train overlap in the final frozen fit is expected (final fit uses all games before cutoff).
7. Location/route: the PREREG build route says Codex writes under `research/live_game/live_gauss/`; per the assignment this was built by Grok work in `research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1/` and research/live_game/ was not touched (see HANDOFF.md). Home offset applies to the listed home team even at neutral sites.
