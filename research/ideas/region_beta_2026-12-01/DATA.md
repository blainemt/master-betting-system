# Data for the region-beta / margin-bucket note

All play-by-play used here is **nflverse** play-by-play, licensed **CC BY 4.0**. Attribute [nflverse](https://github.com/nflverse/nflverse-data). License text is also at `research/ideas/data_dig/sources/nflverse_LICENSE.md`.

## Files

| Season | Path | Plays / games used | sha256 |
|---|---|---|---|
| 2021 | downloaded 2026-12-01 to `data/play_by_play_2021.parquet` (not committed; ~22MB) | 49,922 plays, 285 games | `525f86e44e53ca39d51931816b464e76a3522491e295af957dc397ad458aa4e4` |
| 2022 | `data/play_by_play_2022.parquet` | 49,434 / 284 | `4c5cb1a1659ee858fcef2fbe33f5cbf5de6c9a3e4d2cd9ed89209092ff0b4d63` |
| 2023 | `data/play_by_play_2023.parquet` | 49,665 / 285 | `110cff7521eb00d6c93b9b9fce34676687158b069e917b93943518fd8b0db053` |
| 2024 | `data/play_by_play_2024.parquet` | 49,492 / 285 | `01c6467c21672ef192dcd1cff42604be378dcda4fa7476f3d0f7c0e509775a3f` |
| 2025 | `research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet` (already in the repo's data dig) | 48,771 plays, 285 games, dates 2025-09-04..2026-02-08 | `79e2e57c5fab184a45b4040287a0b624b02b058be3a829550ff76d48f7c5d633` |
| 2026 | `research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet` | 31,060 plays, 178 REG games, weeks 1–12, dates 2026-09-09..2026-11-29 | `7cf2a5ed5144d925a85d6ad4982892a6fcf8799d5648819bddd6301ecebbe7d8` |

2021–2024 copies were pulled 2026-12-01 ~2:56 AM PT from `https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_YYYY.parquet`. They are gitignored. Re-download with the same URL if needed; `analyze_pbp.py` will use them if present.

## Sample used in the note

- **Historical rates (NOTE.md tables):** 2021–2025 regular season only: **1,359 games**, 235,933 plays. Playoffs (13 games per season) were computed in `pbp_results.json` under `hist_2021_2025_all` but are not the headline sample.
- **2026 check only:** 178 regular-season games through 2026-11-29. **Not used to fit a rule.** The 2026-11-29 games sit in this file; treat them as descriptives only.

## Other sources mentioned

- One mid-market Kalshi alt-spread snapshot for `KXNFLSPREAD-26NOV26CHIDET`, from `research/codex_buckwild_2026-11-17/round_328/KXNFLSPREAD_0.json.gz`. Markets created 2026-11-19 (about a week before kickoff). This is **not** a stamped pre-tip close and is used only as a qualitative ladder example in the note. Do not score a test off this file.
