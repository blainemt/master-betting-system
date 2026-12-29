# NFL receptions under-projection: root cause, fix, verification (Issues Bot, written Tue Dec 8 2026 4:22 PM PST)

Answers research/nfl_specialist/calibration_audit_2026-12-08.md §5.4. All DB access was read-only. No protected item was touched. No model source or artifact was edited.

## Root cause: stale snap counts that the model treated as zero snaps
`models/v2/nfl/core.py:load()` left-joins `data/raw/nfl_v2/snap_counts_<season>.csv` onto the weekly stats. It then runs `fillna(0)`, and the README admits this ("missing snaps are zero, a limitation"). Those snap files were cached once and never downloaded again ("current cached files are never re-downloaded"). The cached 2026 file stopped at **week 6**. Every game after that joined as `snap = 0`, which pulled down these features:
- `snap3`, `snap8`, `snap_ewma`
- `routes_proxy = snap_ewma × team_attempts`, and `route_proxy = dropbacks × snap_ewma`
- the opportunity chain `targets_chain_h7 = route_proxy × tprr`, and `receptions_chain_h7` / `receiving_yards_chain_h7` built from it

The p0 LightGBM/GLM artifacts are frozen and trained on complete snaps. They read those values as a part-time player and cut volume.

Served forecasts with `snap3 == 0` (from the receipts in `data/predictions/nfl_*.json`):

| issuance | share of rows with snap3 = 0 |
|---|---|
| Oct 31 to Nov 12 | 0.00 to 0.06 |
| Nov 15 | 0.49 |
| Nov 19 | 0.61 |
| Nov 22 | 0.76 |
| Nov 23 onward | ~0.00 |

The drop at Nov 23 is when someone restored fresh snap_counts at 1:33 PM PT. That is the "recovery" to 1.06x the audit saw on Nov 29.

The files were then deleted by disk offloads: `ARCHIVED_TO_DRIVE.md` was written Nov 22 at 9:23 PM PT, and `offload_20261201T1404` ran Dec 1 at 2:14 PM PT. Before this fix, `data/raw/nfl_v2/` was empty, so `core.load()` could not run at all. There are no NFL v2 forecasts for any December date. The Nov 22 archive also took `data/raw/nfl_v2/v3/pbp_teams.csv`, and nothing rebuilt it, so every forecast since Nov 23 served `pbp_available = 0`. That is a second, smaller degradation affecting dropbacks and EPA.

Ruled out:
- **Games-played denominator:** the 3/8-game windows count only games with stat rows.
- **Wrong-week join:** `features_asof` is correct.
- **Stale weekly stats:** `receptions3` and `receptions8` were correct. For example, Lamb on Nov 22 had receptions3 = 8.0 and receptions8 = 8.0, yet was projected 3.77.
- **Target share:** it was correct, 0.376.

### Lamb trace (receipt features → frozen artifact; reproduction error 0.0)
Columns are as of the Lamb forecast for each slate date. True snap% by week (nflverse): wk5 .57, wk6 .88, wk7 .81, wk8 .76, wk9 .94, wk10 .87, wk11 .86.

| slate | snap3 served → true | snap8 served → true | route_proxy | rec_chain_h7 | projection served → fixed | season avg | P(U7.5) served → fixed | market | actual |
|---|---|---|---|---|---|---|---|---|---|
| Nov 1 (wk8) | .48 → .75 (wk7 missing) | .64 | 18.7 | 4.35 | 4.42 | 7.57 | | | |
| Nov 15 | 0.00 → .84 | .48 → .80 | 8.2 → 31.9 | 2.72 → 7.87 | 4.73 → 7.70 | 7.78 | .86 → .52 | .55 | 7 |
| Nov 22 | 0.00 → .86 | .39 → .81 | 5.6 → 33.5 | 2.13 → 7.64 | **3.77 → 7.50** | 7.70 | **.94 → .54** | .53 | 11 |
| Nov 26 (after restore) | .89 = .89 | | 32.1 | 8.18 | 8.00 (unchanged) | 8.00 | .49 | | |

Other players, receptions, served → fixed projection (season avg):
- Jennings Nov 22: 0.64 → 1.12 (1.00)
- Flowers Nov 22: 2.79 → 5.63 (5.44)
- Kittle Nov 15: 2.88 → 5.31 (4.75)
- Helm Nov 15: 1.17 → 2.21 (2.43)
- Mumpfield Nov 15: 0.71 → 1.64 (1.38)
- Chase Nov 23: 4.28 → 7.37 (7.11)
- St. Brown Nov 22: 3.51 → 6.04 (7.22)

Full table: `legs_rescored_analyzed.csv`.

## Verification (1,303 graded Dabble legs with v2 serving receipts, from the NFL Specialist's audit set)
`trace_snaps.py` finds each leg's exact served forecast (mean == pick_log projected_stat). It reproduces the served mean with error 0.0, and the raw p matches pick_log `model_prob` (corr 1.0, median diff 0). It then recomputes only the snap-derived features from fresh nflverse snaps and re-scores the same frozen artifact.

Median projection / season average:

| market | served | fixed |
|---|---|---|
| receptions | 0.68 (Nov 15/22: 0.57) | 1.05 (Nov 15/22: 1.03) |
| rec yds | 0.81 | 1.04 |
| rush yds | 0.92 | 1.05 |
| pass yds | 0.85 | 0.99 |

Nov 29 legs are unchanged (1.07 → 1.07), which confirms the patch only changes affected rows.

Brier score (lower is better):

| leg set | served | fixed | market |
|---|---|---|---|
| bug window Nov 1-22 (n=839) | 0.2865 | 0.2619 | 0.2483 |
| all legs | 0.2796 | 0.2636 | 0.2471 |
| receptions only | 0.2706 | 0.2538 | 0.2441 |
| Nov 29+ | 0.2671 | 0.2667 | 0.2448 |

Log loss, bug window: 0.802 served → 0.726 fixed.

The 80%+ bucket in the bug window: served had 131 legs hitting 56.5% at mean p .869. After the fix only 19 legs stay at 80%+. The 138 served 80%+ legs average a fixed p of .635. The fixed 80%+ legs that remain (n=26 overall, 38% hit) are low-volume or role-change players such as Emmett Johnson and Anthony Gould. That is a separate overconfidence problem the fix does not touch, so the audit's shrink-to-market recommendation still stands. The fix removes the false 80% legs; it does not create real ones.

These are out-of-sample in the sense that the artifacts are frozen with train cutoff 2026-10-19, and there was no refit.

## Fix
1. **`scripts/nfl_inputs_refresh.py` (new).** It downloads any missing season of nflverse snap counts and always re-downloads the current season, writing atomically. With `--pbp` it rebuilds `data/raw/nfl_v2/v3/pbp_teams.csv` for 2025-26. It then runs a coverage gate: every completed 2026 week needs ≥ 90% of active WR/TE/RB/QB rows matched to snaps. It writes `data/raw/nfl_v2/INPUTS_CHECK.json` and exits 2 on failure.
   - Run Dec 8 at 4:19 PM PT: restored all 7 season files. The 2020-2025 files are byte-identical (sha256) to the offloaded copies, so training parity holds. 2026 now runs through week 13, with coverage 0.988-1.000 every week. pbp_teams was rebuilt with 100% coverage of 2026 team-games.
2. **Live path smoke test (`smoke_next_slate.py`, Dec 13 slate, read-only).** It ran the real `core.build` → `enrich` → `nfl_opportunity` → p0 artifacts. Median projection / season average: receptions 1.06, rec yds 1.00, rush 1.17, pass 0.95. snap3 = 0 on 0.7% of rows, pbp_available = 1. Examples: Chase 6.68 (avg 6.83), St. Brown 6.45 (6.92).
3. **Proposed guard, not applied:** `predict_daily_input_gate.patch` runs the refresh and gate inside `models/v2/nfl/predict_daily.py` and fails closed. It is not applied because model source is protected. Until it is, **run `nice -n 10 ionice -c2 -n7 python3 scripts/nfl_inputs_refresh.py --pbp` before every NFL `predict_daily.py`**.
4. **Backup/offload must exclude** `data/raw/nfl_v2/**`, plus `data/raw/nfl_v4/roster_weekly_2026.csv`, which is cached write-once and is also stale since Oct 30. The 7-day mtime rule deleted live model inputs twice.

## The 0.5 placeholder on NFL spreads/totals
`picks.true_prob()` (picks.py ~line 193) returns `0.5, 'unknown_neutral'` when a leg has neither p_model nor p_market. In `app_picks.candidates()` game lines, `p_model` is set only for ML (`gp['p_home_win']`). `p_market` is the no-vig consensus of non-DFS books **at the exact same line**. Kalshi alt spreads and totals (e.g. away -16.5, total 27.5) almost never have a book quote at that strike, so p is None and 0.5 gets logged as `blended_prob`. That covers 9,346 of 9,655 SPREAD rows and 6,733 of 7,186 TOTAL rows. It is a "no information" sentinel, not a model output.

What it should be: `nfl_factors.alt_dist.prob(market, selection, line, anchor, asof)`, anchored on the main-line consensus. That function is already in the repo and walk-forward. On 3,657 graded Kalshi NFL spread legs and 2,696 total legs over 72 games (`placeholder_05_check.py`), with the anchor taken from the nflverse spread_line/total_line (closing-ish, so treat this as indicative):

| market | 0.5 placeholder | Kalshi price | alt_dist |
|---|---|---|---|
| spread | 0.2500 | 0.1564 | 0.1566 |
| total | 0.2500 | 0.1693 | 0.1695 |

alt_dist is well calibrated by bucket; spread 80-90% hits 87.0% at p .852. Wiring it in means a change to `app_picks.py`, which is served by :8787, so it needs a swap step. It also gives no edge over the Kalshi price by itself.

## Follow-up (Dec 8 2026 4:40 PM PST): gate wrapper, roster refresh, placeholder audit
- **Decision:** `predict_daily_input_gate.patch` is NOT applied. The gate is a wrapper instead: `scripts/nfl_predict_gated.py --date D` runs `nice -n 10 ionice -c2 -n7 python3 scripts/nfl_inputs_refresh.py --pbp`, aborts on a non-zero exit, aborts if snap counts, weekly player stats or the roster lag the slate's NFL week by more than 1, then runs `models/v2/nfl/predict_daily.py --date D`. Aborts exit 3 and log one line to `data/logs/issues_nfl_gate.log`.
- **Callers that still need repointing** (all protected or tracked source; not edited): `app.py:917` `run_v2_predictions` (`models/v2/<d>/predict_daily.py` for d == "nfl"), `scripts/weekend_football_slate.py:66,77`, `research/codex_nov5_best_mix/future_nfl.py:28` (runpy). Meanwhile a crontab entry (`25 */4 * * *`) keeps the inputs fresh, so an ungated call still sees current files.
- **Roster:** `scripts/nfl_inputs_refresh.py` now also refreshes `data/raw/nfl_v4/roster_weekly_2026.csv` (verified before an atomic replace).
- **0.5 placeholder in ticket builders:** see `research/issues_bot/nfl_placeholder_audit/` (audit_paths.py, tests, `unknown_neutral_missing.patch`).
