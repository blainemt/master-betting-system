# MR-59 — scorer check, Fri Dec 11 2026 ~2:05 PM PT (Model Researcher)
Prereg commit b2fe8f080 (committed 2:02 PM PT, before any Dec 12 game tipped). score.py loaders/filters copied from MR-58 score.py
(sha256 feb8ee7c353c37f2b54534f8f57fc7aee7462168fe694b3d45c58e150fe777af).

## Sanity: `--sanity` (placed Dec 1–10, tracker Dec 3–10, as MR-58)
| cut | n | games | dates | r | CI game | CI date | MR-58 |
|---|---:|---:|---:|---:|---|---|---|
| ≤3h (primary) | 94 | 90 | 8 | +.0293 | [−.0153, +.0632] | [−.0322, +.0749] | identical |
| ≤1h (secondary) | 75 | 71 | 8 | +.0454 | [+.0036, +.0730] | [+.0012, +.0737] | identical |
Loader counts also identical to MR-58 (3h: tracker_last 11,892, stale 2,223, wide 119, unsettled 63, placed 1,164; 0 result conflicts).
Note: MR-58 drew the hit−cal and Brier bootstraps from the same RNG before the date bootstrap; score.py draws and discards them so the
date CI matches exactly (without that, date CIs differed in the 3rd–4th decimal).

## Forward: `score.py` (Dec 12–31)
n=0, games=0, dates=0 on both cuts, STATUS=CONTINUE. 1,036 Dec 12 tracker (ticker, side) last snapshots exist, all logged Dec 11
06:00–14:00 PT and so >3h before tip; none settled. No placed Dec 12+ legs yet.

## Volume (primary ≤3h, MR-58 window)
By PT date: Dec 3: 8, 4: 6, 5: 25, 6: 13, 7: 5, 8: 14, 9: 17, 10: 6 = 94 legs (22 placed, 72 tracker), 90 games.
= 11.75 legs per date with legs (Dec 3–10), 9.4 per calendar night Dec 1–10, 0.260 legs per scheduled D-I game (361 games Dec 3–10 PT).
Schedule-scaled projection from Dec 12 (0.260 × scheduled games): cumulative ≈ 104 by Dec 19, so min n=100 ≈ Sat Dec 19
(scored morning of Dec 20). Flat 11.75/night gives Dec 20. Projected ≈ 212 by Dec 31, below the n=250 stop, so Dec 31 is the likely end.
Secondary ≤1h (0.208/game) reaches 100 ≈ Dec 21. Placed legs were 22 of 94, so volume depends partly on placement activity.
Confidence: low–moderate.

## Scorer implementation notes (operational, not rule changes)
- "Dec 31 settled" is detected as: no unsettled Dec 31 KXNCAAMBSPREAD NO tracker legs that passed freshness/spread, checked on or after
  Jan 1 00:00 PT; and as a fallback, any run after Jan 1 06:00 PT counts the deadline as reached.
- Deadline KILL is only evaluated when the test has not passed.
