# Data Guardian copy log

All times are Pacific (America/Los_Angeles). Copies used `cp -n` (no-clobber). Destinations did not exist before the copy, so nothing was skipped. No live databases were opened for write. Prepared live-format files were validated against neighbor schemas before copy.

Copied at **2026-11-30 9:55:07 PM Pacific**.

| Source | Destination | sha256 | Bytes | Result |
|---|---|---|---:|---|
| `data/_guardian_backfill/2026-11-30/nba_box/401910065.json` (live-format compact box derived from `401910065.summary.json`) | `data/raw/nba_box/401910065.json` | `c38e67b7f718ac4718fbb18e9ebfb7b9e9a9706bd59dcefc8421b36c78a9785d` | 21,842 | Copied. Dest did not exist. Source and dest hashes match. |
| `data/_guardian_backfill/2026-11-30/nhl_box/2026020435.liveformat.json` (7-key slim of the full `2026020435.json` boxscore) | `data/raw/nhl_box/2026020435.json` | `38e6634f6107bdc45cfe0118e2d025e4166ae73b93bb0288355a28887357cbf8` | 13,151 | Copied. Dest did not exist. Source and dest hashes match. |

## Format notes

Live `data/raw/nba_box` neighbors are compact `{id, date, players}` ESPN player boxes (~20 KB), not full summaries. The backfill file was a 447 KB `summary?event=` payload, so it was reduced to that three-key shape (`id` `401910065`, `date` `2026-12-01T01:00Z`, `players` from `boxscore.players`) before copy. Team/stat/athlete keys and MIN/PTS/FG column names match neighbor `401910064.json`. Game is Final, BOS 125 at DAL 101, 14 + 13 player rows.

Live `data/raw/nhl_box` neighbors keep only `id`, `gameDate`, `startTimeUTC`, `awayTeam`, `homeTeam`, `playerByGameStats`, `gameState`. The backfill file was a full NHL `gamecenter/.../boxscore` payload; extra keys were dropped, nested team keys already matched neighbors, and `playerByGameStats` has forwards/defense/goalies on both sides. Game is FINAL, MTL 0 at UTA 1 (OT).

Both destinations parse as JSON after copy and `cmp` equal their prepared sources.



---

Copied at **2026-11-30 10:41:29 PM Pacific** (all-sports audit follow-up). Same rules: no live-database writes. The NBA box destination did not exist. The CFB scoreboard used a new unique `asof` filename, so the mid-slate Nov 28 boards were not overwritten.

| Source | Destination | sha256 | Bytes | Result |
|---|---|---|---:|---|
| `data/_guardian_backfill/2026-11-30_allsports/nba_box/401910067.liveformat.json` (compact `{id, date, players}` derived from ESPN `summary?event=401910067`) | `data/raw/nba_box/401910067.json` | `4fcaa0f67d77d8e585b02cbac486e7bd08998514882a47244f16f76e9298f34a` | 18,665 | Copied with `cp -n`. Dest did not exist. Source and dest hashes match. Game is Final, NO 113 at SAC 105. 12 + 13 athlete rows (10 + 11 played). Team/stat keys match neighbor `401910066.json`. |
| `data/_guardian_backfill/2026-11-30_allsports/scoreboards/cfb/20261128.json` (ESPN FBS scoreboard `dates=20261128&groups=80`, fetched Nov 30 ~10:40 PM PT) | `data/raw/cfb/scoreboard/20261128_asof_20261201T064208990396Z.json` (receipt alongside) | `8f1dd558e71a8f3058e7d044412e6437206451d8cd0e0ce2acdb2289fce00cd0` | 877,280 | New file only. 53/53 events Final. Mid-slate `20261128_asof_20261128T2128*` files left untouched. `data/raw/cfb/games.jsonl` was not modified. |

Live `data/raw/` is gitignored; hashes above are the verification record. Prepared sources remain under `data/_guardian_backfill/2026-11-30_allsports/`.

## Pass Dec 2 2026 ~12:10 AM PT
| Source | Dest | SHA-256 | Bytes | Notes |
|---|---|---|---:|---|
| `data/_guardian_backfill/2026-12-02/nba_box/401910073.liveformat.json` (ESPN `summary?event=`, compact `{id,date,players}`) | `data/raw/nba_box/401910073.json` | `1f87aa7dbac908023c324e40f04e391d0e6f9333ea4e38a657452d557f221abb` | 20,722 | cp -n, dest was missing. LAC 104, PHX 94, Final. |
| `.../401910074.liveformat.json` | `data/raw/nba_box/401910074.json` | `ba275d7e9ee74ef0bfc4e92992bc2d37cab6457510c6a4f9fc1c085eaefec8bf` | 19,477 | cp -n. MIN 113, POR 104, Final. |
| `.../401910075.liveformat.json` | `data/raw/nba_box/401910075.json` | `2c294b0a38ff61d7bf0877ddd4aaa1e8364751992cf1e7d41b6b0ad18c03858e` | 20,196 | cp -n. UTAH 114, GS 110, Final. |

Follow-up **2026-12-02 12:07:21 AM PT** — late Dec 1 NHL boxes (official NHL IDs; dest files did not exist).
| Source | Dest | SHA-256 | Bytes | Notes |
|---|---|---|---:|---|
| `data/_guardian_backfill/2026-12-02/nhl_box/2026020442.json` (NHL gamecenter boxscore, slim 7-key format) | `data/raw/nhl_box/2026020442.json` | `a5cac11e965d101e2b6ae52354f019294802c527d5a026ad71e6f5be8c70af46` | 13,859 | New file only (dest missing). DAL 4 at SEA 2, OFF. |
| `data/_guardian_backfill/2026-12-02/nhl_box/2026020443.json` (NHL gamecenter boxscore, slim 7-key format) | `data/raw/nhl_box/2026020443.json` | `494d1e47380975a4485c412d83fccd95a0dd8458a5392179f937518b49f5038b` | 14,047 | New file only (dest missing). MIN 5 at ANA 4, OFF. |
| `data/_guardian_backfill/2026-12-02/nhl_box/2026020444.json` (NHL gamecenter boxscore, slim 7-key format) | `data/raw/nhl_box/2026020444.json` | `48d8a275b30407f239d58e94594afda7866d96dff56881b35c739c0f7463d78c` | 13,920 | New file only (dest missing). VGK 3 at LAK 4, OFF. |


---

## Pass Dec 3 2026 ~12:04 AM PT

Safe backfill only (new folder). Shared data/raw/nba_box and data/raw/nhl_box were **not** written (cp -n not used). Dest files still do not exist in the live trees. No live databases were opened for write.

| Source | Destination | SHA-256 | Bytes | Notes |
|---|---|---|---:|---|
| ESPN summary?event=401910083, reduced to compact {id,date,players} | data/_guardian_backfill/2026-12-03/nba_box/401910083.liveformat.json | f045174ea4b1b1a0e89b694958c35a6b3d67dc535ac62ea5fc07e1afef33cafa | 20,055 | Final, SAC 101 at PHX 116. 2 player groups. Team/stat keys match neighbor 401910088.json. Shared data/raw/nba_box/401910083.json not created. |
| ESPN summary?event=401910084, compact {id,date,players} | data/_guardian_backfill/2026-12-03/nba_box/401910084.liveformat.json | 855f840d2dbdb1e7ddc8e867159416c4f48fe4d32d39442b2c18fae741137b6c | 18,469 | Final, MIN 124 at LAC 122. 2 player groups. Shared file not created. |
| NHL gamecenter boxscore 2026020447, slim 7-key format | data/_guardian_backfill/2026-12-03/nhl_box/2026020447.json | 8810024495325625ef20314029edc3f30b391a15fd46ccf8c6038a5d1431abad | 13,921 | OFF, WPG 5 at UTA 6. Keys id, gameDate, startTimeUTC, awayTeam, homeTeam, playerByGameStats, gameState. Shared data/raw/nhl_box/2026020447.json not created. |

---

## Pass Dec 8 2026 ~5:57 PM PT

Backfill went into a new folder only, using the existing `models/fetch_data.py` functions (`nba_one`, `nhl_one`, `update_nfl_csvs`) with RAW redirected. The shared data/raw/nba_box, nhl_box and nfl_week_2026.csv were **not** written. Reason: the app `data` job has not run since Dec 7 3:05 PM PT.

| Source | Destination | SHA-256 | Bytes | Notes |
|---|---|---|---:|---|
| ESPN summary 401937103 (MIA@IND) | data/_guardian_backfill/2026-12-08/nba_box/401937103.json | 4bfd3fd47e105bc8088a227aca94daf583d5dc5c72054028c970409e0d8eca56 | 22,491 | Dec 7 final; missing in shared |
| ESPN summary 401937104 (CHA@TOR) | data/_guardian_backfill/2026-12-08/nba_box/401937104.json | 1ff5d82ba58c5c017e3efd18529c1facd19550627d46daa012e0e8ba5d4663dd | 20,213 | same |
| ESPN summary 401937105 (BKN@CHI) | data/_guardian_backfill/2026-12-08/nba_box/401937105.json | 758619a2a08f18b727ffdb72eeb037b7f83458cdbb9e47dec364d8cd9b0f6d7d | 20,503 | same |
| ESPN summary 401937106 (GS@NO) | data/_guardian_backfill/2026-12-08/nba_box/401937106.json | 8774f617dd9ed24064b6e7da0fd6f3ae9fd87cf458009d3c529816241d586ad4 | 21,011 | same |
| NHL boxscore 2026020483 (CBJ@TBL) | data/_guardian_backfill/2026-12-08/nhl_box/2026020483.json | 1148d44cbd25c7306640fa429b4dba2a2eb13c85096b4ce05f2b8927bc01d738 | 14,217 | OFF; missing in shared |
| NHL boxscore 2026020484 (NJD@NYR) | data/_guardian_backfill/2026-12-08/nhl_box/2026020484.json | 07541bd4ffec18faf61b28618596cda929d90af719c6654112780be78abaa41e | 13,914 | same |
| NHL boxscore 2026020485 (WSH@VAN) | data/_guardian_backfill/2026-12-08/nhl_box/2026020485.json | 05101566b5c1e09ec28830fd1ec218003fe86546f4d5d17f168bd43817241b7f | 14,097 | same |
| nflverse player week 2026 | data/_guardian_backfill/2026-12-08/nfl/nfl_week_2026.csv | 9d026fb3d84408f4a8bbea568b323660ccc3dcb167f3b489a06f57d9a34a7094 | 5,960,057 | Week 13 = 14 games incl. 2026_13_DAL_SEA (shared has 13) |
| nflverse games | data/_guardian_backfill/2026-12-08/nfl/nfl_games.csv | 63c13602b76c52977d5ba61dec181dc3278d2eb77fbbaf6fd9f2cfa268f88684 | 2,194,366 | companion file |

Injury archive (copy-only, cp -n, hash verified): data/raw/nba_v2/injuries/2026-12-08_T1453.json → data/_guardian_injury_archive/2026-12-08/2026-12-08_T1453_145348.json (c25eaf3a…, 1,149,998 B). 2026-12-08_T1717.json → data/_guardian_injury_archive/2026-12-08/2026-12-08_T1717_171711.json (80b7ebfe…, 1,149,998 B). Both indexed in index.csv.
