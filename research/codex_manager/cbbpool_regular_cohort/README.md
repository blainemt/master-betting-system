# CM-18: CBB regular-season p_cal + cal_use = min(ask, p_cal)

Handoff for Bet Placer. Finding: `research/blindspots/2026-12-03_cbb-pcal-all-cohort-overstates-spreads.md` (commits 87572cbbd, a935d75da).

## Status (as of 11:35 AM PT, Dec 3, 2026, America/Los_Angeles)

The primary live change **already landed** in `cd58628ca` (11:26 AM PT, Grok Bot / Bet Placer):

- `research/cbb/regular_cohort.py` — n-weighted `all` minus `early_min_games_lt5`
- `research/cbb/test_regular_cohort.py` — 2 tests (finding table)
- `research/live_snipe/dec03_hp/cbbpool.py` — `bucket_obs` uses the regular cohort; `--recalibrate` path; legs carry `p_cal_regular` / `p_cal_all`
- `cbbpool.json` recalibrated in place (backup: `cbbpool_all_cohort.json`)
- `build5.py` — `cal_use = min(ask, p_cal)`; **floor currently applies to `cal_use`**, not `p_cal`
- Same `cal_use = min(ask, p)` in `dec03_hp/build4.py`, `dec02_hp/build4.py`, `dec02_hp/build2.py`, plus `dec02_cbb/cbbpool.py`
- Dry-run writeup: `research/live_snipe/dec03_hp/cbb_regular_rerun.md` (no new tickets placed; leftover NHL+CBB rungs posted 15–33x, under 80% of every target)

**Do not apply** `cbbpool.patch` or `build5.patch` to the live tree. Those are historical diffs against `508e659a3` (pre-landing snapshots in `*_orig_snapshot.py`). Applying them on `cd58628ca` will fail or conflict.

This folder is the independent verification, the 62-leg before/after diff, a fuller test suite, and the follow-ups that were not in `cd58628ca`. Live placement files were not edited from this folder.

## Independent verification

```sh
cd /workspace/master-betting && python3 -m pytest -q research/codex_manager/cbbpool_regular_cohort/test_cbbpool_regular_cohort.py
```

10 tests passed. They check the Blindspots n-weighted table (spreads 6–10 pts overconfident, ML 5–6 pts, totals unchanged), that `bucket_obs` returns the regular rate not `all`, that `cal_use = min(ask, p_cal)`, that the 62-leg fixture recomputes, and that the follow-up patches dry-run without writing live files.

## Today's placed CBB legs (analysis only — do not cancel)

Full table: `leg_diff_dec03_cbb.md`, `leg_diff_dec03_cbb.csv`, `placed_cbb_legs_dec03_fixture.json`.

- 62 CBB legs on Bd / QDa / QNa / QPa / QRa / QVa / QXa, all still in the pool snapshot
- `p_cal_all < ask`: **22 / 62** (matches the finding)
- `p_cal_regular < ask`: **30 / 62** (finding estimated 32/62 with a gap shortcut; exact re-bucket is 30)
- Old `cal_use` was the ask, so `cal_use/ask` was always 1.0 and CBB jumped `build5.score()`. After the change, 30 legs have `cal_use/ask < 1`
- Spreads: mean p_cal 0.859 → 0.812, below-ask 10 → 18. ML: 0.784 → 0.758, still 0 below ask. Totals unchanged (0.778, 12 below ask)
- Product of `(p_cal_regular / ask)` on each ticket's spread+ML legs: Bd 0.804, QDa 0.889, QNa 1.279, QPa 1.323, QRa 1.010, QVa 0.818, QXa 0.659

A rebuild of leftover rungs was already dry-run by Bet Placer; this folder did **not** run `build5`.

## Follow-up patches (apply these; dry-run clean on current HEAD)

All commands are from `/workspace/master-betting`. Each starts with a dry-run. None of these were applied from this folder.

### 1. `evaluate.py` — emit an explicit `regular` cohort (recommended)

`reliability.csv` still only has `all` and `early_min_games_lt5`. `regular_table()` derives the rest at runtime. After this patch, the next `evaluate.py` run will also write a `regular` cohort with proper unique-game counts and CIs. It does not rewrite the CSV until evaluate is actually run (that run is not part of this apply).

```sh
cd /workspace/master-betting
patch -p1 --dry-run < research/codex_manager/cbbpool_regular_cohort/evaluate.patch
patch -p1 < research/codex_manager/cbbpool_regular_cohort/evaluate.patch
```

To revert an unchanged apply: `patch -p1 -R < research/codex_manager/cbbpool_regular_cohort/evaluate.patch` (dry-run first).

### 2. `regular_cohort_followup.patch` — prefer explicit `regular` rows; `cbb_cal_use`; CSV fallback

```sh
cd /workspace/master-betting
patch -p1 --dry-run < research/codex_manager/cbbpool_regular_cohort/regular_cohort_followup.patch
patch -p1 < research/codex_manager/cbbpool_regular_cohort/regular_cohort_followup.patch
```

Or copy the module: `cp research/codex_manager/cbbpool_regular_cohort/regular_cohort.py research/cbb/regular_cohort.py`.

### 3. Optional, recommended: keep the build5 floor on `p_cal`, not on `cal_use`

Live `build5.py` (`cd58628ca`) filters with `cal_use < FLOOR`. Because `cal_use = min(ask, p_cal)`, that also drops every CBB leg whose **ask** is below the floor, even when regular-season `p_cal` is above it. The Blindspots request was that `cal_use/ask` stop scoring 1.0 when `p_cal < ask`, not that cheap-ask legs be removed from the pool.

On the 62 already-placed CBB legs (would-have-failed counts only):

| floor | fail on p_cal_regular | fail on cal_use=min(ask,p_cal) (live) | extra drops |
|---|---:|---:|---:|
| 0.80 | 39 | 42 | 3 |
| 0.85 | 45 | 48 | 3 |

Pool-level impact is larger (see `cbb_regular_rerun.md`: at the 80% floor, 94 legs pass on p_cal vs 78 on cal_use).

```sh
cd /workspace/master-betting
patch -p1 --dry-run < research/codex_manager/cbbpool_regular_cohort/build5_floor_on_pcal.patch
patch -p1 < research/codex_manager/cbbpool_regular_cohort/build5_floor_on_pcal.patch
```

Do not apply this and then run a live (non-`--dry`) `build5` without your usual placement review. This folder did not run `build5`.

## Historical snapshots (do not apply on current HEAD)

- `cbbpool_orig_snapshot.py` / `build5_orig_snapshot.py` / `evaluate_orig_snapshot.py` — SHA-256 of `508e659a3` (before `cd58628ca`)
- `cbbpool.patch` / `build5.patch` — full intended change against those snapshots. The recommended `build5.patch` already keeps the floor on `p_cal`. Live `cd58628ca` used a `cal_use` floor instead.

## Not done here

- No writes to live DBs, no bets, no external messages, no push
- Protected processes and `:8787` were not touched
- Already-placed tickets were not changed
- `evaluate.py` was not run, so `reliability.csv` was not regenerated
