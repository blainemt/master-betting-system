# NFL pbp_teams.csv restored to 2020-2026 (Issues Bot, Dec 9 2026 ~1:21 AM PT)

## Problem
`data/raw/nfl_v2/v3/pbp_teams.csv` (the v3 team-game play-by-play input read by `models/v2/nfl/v3_features.py`)
was lost on Nov 22. Issues Bot's `scripts/nfl_inputs_refresh.py --pbp` (449e604c3, 73a6955b1) rebuilt it on Dec 9
with a default of `--pbp-seasons 2025 2026`. The 4-hourly cron (`25 */4 * * *`, `... nfl_inputs_refresh.py --pbp`)
kept rewriting it that way. Model Researcher (research/model_release/nfl_bug006/REPORT.md) found that retrains via
`models/v2/market/p0_train.py nfl` on that file do not reproduce the live p0 weights.

## What the original held
- `models/v2/nfl/v3_sources.py` is the original builder: `for season in range(2020, 2027)`, nflverse
  `pbp/play_by_play_{season}.csv.gz`, keeps rows with posteam and defteam, `plays=1`,
  `pass_epa=epa*pass`, `pass_plays=pass`, sums `epa, plays, pass_epa, pass_plays, qb_dropback` by
  `(game_id, posteam, defteam)`. Output columns:
  `game_id,posteam,defteam,epa,plays,pass_epa,pass_plays,qb_dropback`.
- So the original covered **2020-2026**. CV is expanding seasons 2021-2024 (models/v2/nfl/README_v2.md), so the
  2020-24 rows matter for retrains.

## Fix (scripts/nfl_inputs_refresh.py only)
- `--pbp` now builds every season 2020..`--season` (default 2026) unless `--pbp-seasons` is given.
- Per-season aggregates cached in `data/raw/nfl_v2/v3/pbp_seasons/pbp_teams_<season>.csv` (~40 KB each, ~280 KB total;
  raw ~19 MB gz downloads are not kept). Seasons older than the previous one are read from cache (or seeded from the
  existing combined file) and downloaded only when missing. Current and previous season are always re-downloaded.
- Cached seasons are read with `float_precision='round_trip'`. Without it, pandas' default parser moved some values by
  1 ulp, so the second run rewrote the file with different text (seen at 1:21 AM PT; fixed by restoring the first
  restored copy from its .bak and adding round_trip). Third run reported `unchanged`.
- Before replacing, the current combined file is copied to `pbp_teams.csv.<YYYYmmddTHHMMSS>.bak` in the same dir;
  the replace is atomic (tmp + os.replace). If the bytes are identical, nothing is written and no .bak is made.
- A candidate is REJECTED (old file kept, logged in INPUTS_CHECK.json actions) if any expected season 2020..current is
  missing or a season has fewer team-games than the current file.
- Coverage/INPUTS_CHECK.json gains `pbp_seasons`, `pbp_expected_seasons`, `pbp_missing_seasons`; `ok` is false (exit 2)
  if a pbp season is missing. The 90% snap-match check is unchanged. The gate failure message now names the cause.

## Result
| file | rows | seasons (team-games) |
|---|---|---|
| before: pbp_teams.csv.20261209T012119.bak (sha 70eae519...) | 956 | 2025: 570, 2026: 386 |
| after: pbp_teams.csv (sha 62cd4269...) | 3772 | 2020: 538, 2021: 570, 2022: 568, 2023: 570, 2024: 570, 2025: 570, 2026: 386 |
| Model Researcher work/pbp_teams_full.csv | 3772 | same |

Match vs Model Researcher copy: same columns, same keys, same row order. 2020-24 (2,816 rows) is **byte-identical**.
2025-26 (956 rows): all values equal within 3.6e-15 (float text formatting differs on a few epa values; MR took 2025-26
from the earlier live file). The 2025-26 part is byte-identical to the before file.

## Retrain reproduction
Not re-run end to end: free disk fell to ~5.2 GB at 1:21 AM PT (new 17.2 GB master.db snapshot), and p0_train.py writes
live artifacts/results.json. Instead used Model Researcher's saved unpatched retrain (work/model_unpatched, built on
work/pbp_teams_full.csv, which equals the restored file) and its H1 predictions (work/preds.pkl).
- GLM coefficients: corr >= 0.9999 vs live; relative L1 diff 0.3%-1.1% (targets6 0.47%, rec yds 0.99%, pass yds 1.10%, rush yds 0.34%).
- H1 (2026-10-20 on, n=4,050): pooled log loss live A 0.61398 vs retrain U 0.61409 (+0.0001). Per market U-A:
  targets6 +0.00006, receptions -0.00017, rec yds +0.00052, pass yds -0.00012, rush yds -0.00001. Mean |dp| 0.0006-0.0049.
- Why not exact: MR's features vs stored live p0 features differ on `opponent_pass_epa` and `team_state_epa` in all
  65,716 rows (mean abs 0.019 / 0.012), consistent with nflverse EPA revisions after the live fit (nflverse pbp releases
  for 2020-25 were last modified Nov 28 2026; live artifacts are dated Oct 28). Also ~1,200-1,500 rows differ in
  dropback/chain features. The pre-Nov-22 pbp file is not on the box.
- Conclusion: close, not bit-exact. Restoring 2020-24 removes the season gap; the small EPA-revision residual remains.
