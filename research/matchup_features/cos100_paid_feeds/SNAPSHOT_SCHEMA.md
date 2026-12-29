# CoS-100 — Append-only daily paid-feed snapshots

Aligned with Data Guardian's CoS-100 handoff and CLA-006 §4 (`research/claude_architect/reports/CLA-006_cross_sport_dispersion_and_feeds_spec.md`). Offline research only; no live wiring.

## 1. Ownership and exact layout

Data Guardian owns raw capture:

```text
/workspace/master-betting/data/_guardian_paid_feeds/<source>/YYYY-MM-DD/
    manifest.json
    <original vendor filename or dataset__capture UTC timestamp>   # CSV, JSON, JSONL, Parquet, HTML
```

Exact `<source>` names: `cleaning_the_glass`, `bball_index`, `kenpom`, `evolving_hockey`, `pff`.

The partition date expected by this validator is the **America/New_York calendar date of capture**. Data Guardian's handoff did not specify a partition timezone; morning captures have the same date in Pacific and Eastern time. Capture every day before the first event of that league. CLA-006 assigns games starting between 00:00 and 06:00 ET to the previous game slate; retain that game-slate convention separately and join games by event ID.

Matchup Engineer owns downstream normalization, ID crosswalks, and point-in-time features. Normalized output goes only to `research/matchup_features/cos100_paid_feeds/normalized/<source>/YYYY-MM-DD/`. Nothing downstream writes to the raw directory.

## 2. Append-only rules

- Never overwrite, delete, or backdate a captured file or a past date.
- For a second capture or correction on the same day, add a new file with a distinct UTC capture timestamp and append a new manifest entry. Preserve every earlier entry.
- Publish `manifest.json` only after the raw files are complete. If the manifest is updated, preserve all previous entries.
- Record failed captures in Data Guardian's polling/freshness log. Do not mark a login page, empty export, or failed request as a valid snapshot.
- Do not store cookies, credentials, authorization headers, or URLs containing secrets.
- If a day is missed, leave it missing. A later download is a new capture and cannot be labeled as the missed day.

## 3. Manifest contract

```json
{
  "source": "kenpom",
  "date": "2026-12-26",
  "captured_at_utc": "2026-12-26T16:55:00Z",
  "captured_at_pt": "2026-12-26T08:55:00-08:00",
  "files": [
    {
      "path": "team_ratings__20261226T165500Z.csv",
      "dataset": "team_ratings",
      "url": "https://kenpom.com/",
      "row_count": 365,
      "sha256": "<64 lowercase hexadecimal characters>",
      "season": "2026-27",
      "vendor_asof": null,
      "model_version": null,
      "filters": {"league": "NCAAB"},
      "http_status": 200
    }
  ]
}
```

The example illustrates the format only; it is not a captured file.

Required manifest information: capture timestamps in UTC and Pacific, source URLs, row counts, and SHA256 of each file's original bytes. Timestamps may be stored at the top level or per file; per-file values take precedence. `season`, vendor-as-of time, model version, and filter settings should be recorded per file whenever available.

The read-only validator also accepts common aliases: `files`, `captures`, `snapshots`, `entries`, or `artifacts`; file path keys `path`, `file`, `filename`, `local_path`, `relative_path`, `raw_path`; row-count keys `row_count`, `rows`, `n_rows`; and `sha256` or `content_sha256`. Nested capture groups containing `files` are supported.

## 4. Required datasets and join keys

All normalized rows use the following common columns:

| Column | Meaning |
|---|---|
| `source`, `dataset`, `league`, `season` | Vendor, exported table, league, season |
| `entity_type` | `player`, `team`, or `lineup`; also `league` for reference averages |
| `vendor_entity_id`, `entity_name` | Original vendor identifier and name |
| `canonical_id` | ESPN athlete/team ID for NBA and NCAAB; NHL official ID for NHL; nflverse GSIS/team ID for NFL |
| `team` | Canonical team code |
| `metric`, `value`, `sample_n` | Long-form numeric metric and underlying sample |
| `as_of_date` | ET capture partition |
| `captured_at_utc` | Actual receipt time; this is when the data became available |
| `vendor_asof`, `content_sha256`, `model_version` | Vendor date, raw-file hash, model version |
| `filter_context` | JSON describing garbage-time, situation, week, and other filters |
| `mapping_status` | `mapped`, `unmapped`, `ambiguous`, or `reference` |

The normalizer removes date or season suffixes from known vendor filenames to keep dataset names stable across days. KenPom ending-year seasons and abbreviated winter seasons are converted to YYYY-YY (for example, 2027 and 26-27 become 2026-27). Percentage strings retain percentage-point units (53.9% becomes 53.9). Blank and NULL numeric values are omitted rather than converted to zero. Cleaning the Glass Average rows are retained as league reference rows and excluded from entity joins.

Only uniquely mapped rows may enter feature joins. Keep unmapped and ambiguous rows for review; never resolve ambiguous names by guessing.

Crosswalk CSV columns: `source, league, entity_type, vendor_entity_id, vendor_name, team, canonical_id, valid_from, valid_to`. `valid_to` is exclusive. Prefer vendor IDs; use normalized name plus team and season only when unique.

| Source | Capture today and daily thereafter | Vendor identity / canonical join key | Important metrics |
|---|---|---|---|
| `cleaning_the_glass` | NBA player, team, and lineup tables with garbage time filtered out; shot location and frequency; on/off where available | Vendor player/team/lineup ID → ESPN `pid`, ESPN team code; lineup = sorted player IDs | Minutes, possessions, offensive/defensive/net rating, rim and corner/above-break frequency and accuracy, usage, on/off |
| `bball_index` | NBA player and team matchup tables, including available role, physicality, rim-pressure, and defensive grades | Vendor player/team ID → ESPN `pid`, ESPN team code | Grade and underlying values, minutes/possessions, role, rim pressure, defensive matchup metrics |
| `kenpom` | NCAAB team ratings, Four Factors, efficiency, tempo, and available player/team detail | KenPom team name → ESPN NCAAB team ID through dated crosswalk | Adjusted offense, defense, efficiency margin, tempo, eFG%, turnover rate, offensive rebounding, free-throw rate |
| `evolving_hockey` | NHL skater, goalie, team, and line/pair tables; retain model version | Evolving-Hockey/NHL player ID → NHL player ID; NHL team code | TOI, xG, GAR/WAR, xGF/xGA, goalie GSAx, shot and deployment rates, strength situation |
| `pff` | NFL weekly and season player/team grades; NCAAF separately if captured | PFF player/team ID → nflverse GSIS ID and team code; include week | Passing, receiving, rushing, blocking, coverage, pass-rush and defensive grades; snaps, routes, targets, pressures |

Normalize NBA codes to ESPN conventions (for example NYK→NY, GSW→GS, SAS→SA). Normalize NFL codes to nflverse conventions (LAR→LA, JAC→JAX). Keep PFF NFL and NCAAF rows distinct.

## 5. Point-in-time use

For a target game:

1. Require `as_of_date < target_date`.
2. Require `captured_at_utc < start_utc` and `captured_at_utc <= decision_ts`.
3. Join on canonical entity ID and event ID; use ET `slate_date` as the secondary date check.
4. Select the latest eligible snapshot separately for each source, dataset, entity, metric, and filter context.
5. Treat vendor restatements as new observations. Never replace an earlier snapshot with a revised value.

A Dec 26 capture therefore first becomes eligible for Dec 27 targets under this conservative daily rule. Current season-to-date exports cannot be used to backtest earlier dates in 2023–2026. CLA-006 also requires preserving DNP and scalar outcomes and keeping realized target-game columns out of feature allow-lists.

## 6. Inventory and remaining capture for December 26, 2026

Read-only check at 2026-12-26 09:21 PST. Data Guardian's capture is in progress.

| Source | CSV files | Raw rows | Normalized metric rows (offline parse) | Manifest | Validator |
|---| ---| ---| ---| ---| ---| 
| cleaning_the_glass | 8 | 964 | 18,858 | absent | invalid |
| bball_index | 1 | 505 | 6,060 | absent | invalid |
| kenpom | 6 | 2,190 | 45,258 | absent | invalid |
| evolving_hockey | 3 | 1,591 | 19,855 | absent | invalid |
| pff | 0 | 0 | 0 | absent | missing |

- Cleaning the Glass: six league tables (summary, four factors, offensive/defensive shooting accuracy and frequency) and two player tables (offensive overview, on/off efficiency). Each league table contains 30 teams plus an Average row.
- KenPom: summary, offense, defense, miscellaneous, height, and point-distribution exports, 365 teams each.
- Evolving-Hockey: skater GAR, goalie GAR, and even-strength skater RAPM.
- Basketball Index: 505-player LEBRON CSV and a positional raw JSON companion with the same 505 player identities. The normalizer reads the CSV, extracts vendor player IDs from player URLs, and skips the raw JSON only after checking that the companion identities match. Both files remain subject to manifest validation.
- PFF: no captured files at this check. PFF remains to be captured, along with any additional datasets listed in section 4.

The 18 available CSV files (5,250 raw rows, 90,031 numeric metric rows) parsed without duplicate normalized keys. This offline format check called the per-file normalizer directly with placeholder metadata in memory and wrote no normalized output. The command-line normalizer requires a valid manifest. Data Guardian needs to publish manifest.json for every completed partition, including capture timestamps, URLs, row counts, SHA256, season, and filter settings. In particular, record whether Cleaning the Glass exports excluded garbage time; the filenames alone do not establish that.

Original vendor filenames such as summary27.csv are accepted as-is. No captured file was modified. None of today's paid data entered the CoS-095B backtest.

## 7. Commands

```bash
cd /workspace/master-betting
nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 \
  python3 research/matchup_features/cos100_paid_feeds/validate_paid_snapshots.py --date 2026-12-26

nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 \
  python3 research/matchup_features/cos100_paid_feeds/normalize_paid_snapshots.py --date 2026-12-26 --dry-run
```

Validator exit codes: `0` all requested partitions valid; `1` invalid; `2` missing. Save validator output outside the raw directory and pass it later with `--baseline` to detect removed or changed files.

The normalizer is a scaffold: it supports tabular CSV, TSV, JSON, JSONL, and Parquet exports. Raw HTML requires a vendor-specific adapter. Supply `--crosswalk` to map entities; without it, rows remain explicitly unmapped.

Run synthetic fixture tests:

    cd /workspace/master-betting
    PYTHONDONTWRITEBYTECODE=1 nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 python3 research/matchup_features/cos100_paid_feeds/test_paid_snapshots.py

The asof_join() function in normalize_paid_snapshots.py selects mapped observations for target events under the point-in-time rules above.

## 8. Actual Data Guardian format and completed December 26 normalization

Data Guardian's published manifests use snapshot_date, file_count, total_data_rows, and file entries with file, bytes, data_rows, and sha256. The root manifest_YYYY-MM-DD.json contains the same per-source objects under sources. The validator checks both manifests for consistency and checks CSV headers against csv_schema.json. These manifests omit source URLs; their absence is reported as a warning.

For downstream use, run build_crosswalks.py --date YYYY-MM-DD with the same low-priority Python environment. It writes 25 wide dataset parquets and dated team and player crosswalks to research/matchup_features/cos100_paid_feeds/normalized/YYYY-MM-DD/. Use as_of_join_helper.py for strict point-in-time joins. The earlier long-form normalize_paid_snapshots.py remains available as a legacy scaffold. See RUN_2026-12-26.md for the completed run.
