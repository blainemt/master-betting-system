# Data dig — 2026-11-30 (evening PT)

Blaine: data is the key for all sports. This folder is the only write target for the dig. Nothing here places bets, touches live daemons/DBs, or calls Kalshi. `research/cbb/prepare.py` was not run. `data/cbb/*` was not rewritten.

Fetched-at timestamps are stored on collected rows so they can be used as-of / leak-free. Do not treat a file pulled tonight as a contemporaneous pregame snapshot for a past tip, except where the source itself is dated (official injury PDFs, nflverse weekly reports, play wallclocks).

Pacific times below are America/Los_Angeles. Collection ran the night of 2026-11-30 PT (UTC already 2026-12-01).

**Disk:** `data_dig/` is **114M** after packing `raw/` into `raw_archived.tar.gz` (49M; manifest + sha256 in `raw/MANIFEST.tsv`, 389 files / 106,664,937 bytes before pack). `clean/` is 63M. The box has **29G free** of 128G (78% used). Uncompressed raw was 103M and was not about to fill the disk; it was packed so we are not carrying a second copy of sources already summarized in `clean/`.

## What was blocked, and what this unblocks

| Idea | Gap | Status after this dig |
|---|---|---|
| IDEA-91 late-game fouling | No event-level clock/foul PBP | **Unblocked (NBA).** ESPN PBP has clock, score, wallclock, and foul types including Personal Take Foul (190 events). NBA.com stats PBP is a second source: 153,832 plays / 299 games / 14,308 fouls, clock 0 nulls. NCAAB PBP exists too (coarser foul labels). |
| IDEA-87 pace by lead/trail | Only lagged `pbp_team` aggregates | **Unblocked (NBA and NCAAB).** Event PBP has period, clock_secs, home/away score on every play (0 nulls) for 299 NBA games and 1,573 NCAAB games. |
| IDEA-90 injury-return / minutes restriction | No 2026-27 dated injury feed on disk (`nba_injury_pdf` had been archived to Drive) | **Mostly unblocked (NBA official PDFs + ESPN/nflverse snapshots).** Official NBA PDFs 2026-10-21..11-30, 41/41 days, 163 PDFs. Parser is imperfect (suffix names like "Jr., Jaron"; wrapped reason lines). ESPN snapshot is current-as-of only (2026-12-01T05:25:01Z), not a history. NCAAB ESPN injuries are empty. |
| IDEA-89 min_last7 / 2026-27 boxes | `nba_box` started 2026-11-11; factor store ended 2026-10-20 | **Unblocked (NBA).** ESPN player boxes for **all 299 completed games** 2026-10-21T23:00Z..2026-12-01T01:00Z, including the **151-game gap** before 2026-11-11T00:30Z (4,061 box rows, **3,412 with minutes**). |
| IDEA-92 NCAAB 3-in-X | Shared 2027 boxes stale (finals only through 2026-11-03); player_box_2027 only Nov 1–2 | **Unblocked (in this folder, not in data/cbb).** ESPN schedule 1,584 games / 1,580 completed / 28 days 2026-11-01..11-28; player boxes 49,693 rows on all 1,580 completed games (43,815 rows / 1,395 games with tip ≥ 2026-11-04Z, 31,309 with minutes). Rest flags: 3-in-4 ET 87/3,168 team-games (2.7%), 3-in-5 154 (4.9%), B2B 211 (6.7%). Do not run prepare.py or rewrite data/cbb. |
| IDEA-82/83 alt-line shape | Historical closes | **Do not chase as a positive.** Strategy Lab Exp 51 (2026-10-21..11-27 PT, n_days=29, 212 games, 24,956 legs) found the NBA alt ladder ≈ Gaussian around the main number and **no fee-adjusted hit−ask edge at any distance** (ALL SPREAD −3.28, TOTAL −3.45; 75%+ far−near −0.38, NOT CONFIRMED). `nba_joined` still has book closes 2007-10-30..2026-11-23; no new free contemporaneous Kalshi/Pinnacle close archive was found. |
| IDEA-88 NBA 3-in-4 | Need 2026-27 schedule | **Unblocked.** See `clean/schedule_rest_flags_2026-27.parquet`. |

## Catalog (verified from files in this folder)

### 1. ESPN site API — NBA event PBP + boxes (fills the main holes)

- URL pattern: `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMMDD` and `.../summary?event={id}`
- Fields (PBP): game_id, date_utc, period, clock, clock_secs, home_score, away_score, type_id, type_text, text, is_foul, wallclock, team_id/abbr, scoring flags
- Fields (box): athlete_id/name, starter, did_not_play, minutes, pts/reb/ast/tov/stl/blk/pf, plus_minus, reason
- Coverage: **299 completed games**, tips 2026-10-21T23:00Z..2026-12-01T01:00Z. Schedule file has 300 games (1 not completed at fetch). **148,026 plays**, **14,115 fouls** (Shooting 5,987; Personal 4,342; Offensive 985 + Offensive Foul Turnover 1,199; Loose Ball 959; **Personal Take 190**; technicals/flagrants smaller). clock_secs, wallclock, and scores: **0 nulls**. Player box: **7,897 rows**, 503 players, all completed. Gap vs old `data/raw/nba_box`: **151 games / 76,034 plays / 4,061 box rows (3,412 with minutes)** with tip before 2026-11-11T00:30Z. Overall box minutes are present on 6,643 of 7,897 rows (the rest are DNP / empty).
- License/ToS: unofficial, undocumented public JSON used internally by ESPN pages. ESPN terms generally restrict scraping/redistribution. `www.espn.com/robots.txt` blocks some AI crawlers; `site.api.espn.com/robots.txt` returned Access Denied to a direct GET. **Internal research only. Do not republish the raw dump.**
- Usable / leak-free: play `wallclock` is the event timestamp (usable as a contemporaneous log). The file's `fetched_at_utc` is 2026-12-01 and must not be used as a pregame as-of. Final boxes are post-game (fine for trailing features on later games).

### 2. ESPN site API — injury snapshot (current only)

- URL: `https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/injuries`
- Snapshot timestamp in the payload: **2026-12-01T05:25:01Z**. File: `clean/injuries_espn_snapshot_20261201T052502Z.parquet` (**1,033 rows**, athlete_id complete).
  - NBA: 112 players, 29 teams, all 112 have a return_date, statuses Out 79 / Day-To-Day 32 / Suspension 1
  - NHL: 121 players, 30 teams, all 121 have a return_date, IR 95 / Out 16 / DTD 9 / Suspension 1
  - NFL: 800 players, 32 teams, 202 have a return_date, Active 598 / Out 99 / Questionable 56 / IR 42 / Doubtful 5
  - **NCAAB: 0 rows** (endpoint returned an empty `injuries` list)
- This is **not** a historical 2026-27 time series. It is one as-of snapshot.

### 3. Official NBA injury report PDFs (dated — the real IDEA-90 source)

- URL pattern: `https://ak-static.cms.nba.com/referee/injury/Injury-Report_YYYY-MM-DD_HH_MM{AM|PM}.pdf` (linked from https://www.nba.com/players/injury-report)
- Fetched times per day (not every 15-minute update): 12:00 AM, 1:00 PM (40/41 days), 5:00 PM, 11:30 PM ET
- Coverage: **163 PDFs, 41/41 days 2026-10-21..2026-11-30**, 15.8 MB total. Parsed table: `clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet` — **13,500 rows**, 159 reports parsed (4 PDFs failed the parser or were too thin). Status counts: Out 10,089; Questionable 1,690; Available 935; Probable 493; Doubtful 293. Unique cleaned player strings: 387, but **791 rows still have suffix-first names** (e.g. "Jr., Jaron") and wrapped "Reason" lines sometimes leak onto the next row (Isaac/Nelson/Penda on the 10/21 1:00 PM report).
- License: official public NBA reports. Use for research; do not claim the parser is complete.
- Leak-free: each row has `report_date` + `report_time_et` + `report_asof_et` from the filename/header. Use only reports whose as-of is before tip.

### 4. Official NHL API — schedule, PBP, boxes

- URL: `https://api-web.nhle.com/v1/schedule/{date}`, `/v1/gamecenter/{id}/play-by-play`, `/boxscore`
- Games: **392**, game dates 2026-10-07..2026-12-01, states OFF 382 / FINAL 1 / FUT 9
- PBP: **121,899 plays**, **383 games** (all finished; 9 future skipped), dates 2026-10-07..2026-11-30. `time_remaining` / `time_in_period`: 0 nulls. `type=penalty` 2,905; `is_penalty` 3,879. Also faceoff, shot, hit, goal (2,467), etc.
- Boxes: **15,320 rows**, 383 games, 879 players, **TOI present on all rows**
- ToS: official NHL site backend. `api-web.nhle.com/robots.txt` states content-signal policy (search / ai-input / ai-train). Internal research; do not republish the dump.
- Leak-free: game date and in-game clock are source fields; `fetched_at_utc` is tonight.

### 5. nflverse releases (CC BY 4.0 — cleanest license)

- URLs: `https://github.com/nflverse/nflverse-data/releases/download/...`
- License file saved at `raw/nflverse/LICENSE.md` (**CC BY 4.0**; attribute nflverse).
- `play_by_play_2026.parquet`: **31,060 plays, 178 games**, weeks 1–12 REG, game_date **2026-09-09..2026-11-29**, 372 columns including clock (`quarter_seconds_remaining`, `game_seconds_remaining`, `qtr`, `time`). n_days=38 unique game dates. **Do not use 2026-11-29 settlements to fit a rule.**
- `play_by_play_2025.parquet`: 48,771 plays, 285 games, 2025-09-04..2026-02-08
- `injuries_2026.parquet`: **3,834 rows**, weeks 1–12, practice + report status (a real dated weekly injury history)
- `snap_counts_2026.parquet`: **16,615 rows**, 178 games, weeks 1–12 (minutes/load analogue)

### 6. ESPN schedules (NFL, NBA) + rest flags

- NFL ESPN scoreboard 2026-09-03..11-30: **179 completed games**, tips 2026-09-10T00:20Z..2026-12-01T01:15Z, 39 board dates
- NBA ESPN scoreboard: **300 games** (299 final), 39 board dates
- `clean/schedule_rest_flags_2026-27.parquet`: team-game rows with rest_days, b2b (tip-to-tip ≤ 36h), **three_in_four_et** (3 games whose first-to-third ET calendar dates span ≤ 3 days — about 24.5% of NBA team-games, close to the 26.2% rate in the old factor store), three_in_five_et, plus a 96h clock-span variant (do not confuse the two). Flags use only that team's prior start times (known before tip).

  | league | team-games | games | b2b | 3-in-4 ET |
  |---|---:|---:|---:|---:|
  | NBA | 600 | 300 | 102 (17.0%) | 147 (24.5%) |
  | NHL | 784 | 392 | 100 (12.8%) | 117 (14.9%) |
  | NFL | 358 | 179 | 0 | 0 |
  | NCAAB | 3168 | 1584 | 211 (6.7%) | 87 (2.7%) |

### 7. NBA.com stats API (second NBA PBP source)

- URL: `https://stats.nba.com/stats/scoreboardv3`, `playbyplayv3`, `boxscoretraditionalv3` with a browser-like Referer. Works without auth.
- Official `GameID` form `00226xxxxx`. Clock/foul/score fields present in the probe (`actionType`, `clock`, `period`, `scoreHome`/`scoreAway`, `timeActual`).
- Pull completed: scoreboard **300 games**, 39 dates 2026-10-21..2026-11-30. PBP **153,832 plays / 299 games**, **14,308 fouls**, clock 0 nulls, `time_actual` present. Boxes **7,913 rows / 299 games / 509 players**, minutes present on all rows. Slightly denser than the ESPN PBP (148,026 plays on the same 299 games) — different event granularity, not a second season.
- ToS: unofficial stats endpoint in front of nba.com. `www.nba.com/robots.txt` disallows `/api/*` and `/stats/events/` on that host (different host than stats.nba.com). Internal research only.

### 8. Historical book closes already on disk (not re-fetched)

- `research/quirky_edges/data/nba_joined.parquet`: 23,773 rows, 2007-10-30..2026-11-23, src sbr 19,822 / espn 3,951. ML odds almost complete; two-way over/under odds on ~3,950 rows (ESPN). Used in E3/E4. These are recorded closes, not a new feed.
- CBB `data/cbb/closing_*.parquet` already exist and are labeled retrospective in that README — do not treat as contemporaneous quotes. Not copied here.


### 9. ESPN site API — NCAAB event PBP + boxes (post-Nov 3 gap)

- Same URL pattern as NBA, path `basketball/mens-college-basketball`, `groups=50` (D1) on the scoreboard.
- Schedule: **1,584 games**, **1,580 completed**, board dates 2026-11-01..2026-11-28 (n_days=28), tips 2026-11-01T14:30Z..2026-11-29T03:30Z. (A Nov 29 03:30Z tip is a Nov 28 ET late game; do not use Nov 29 settlements to fit a rule.)
- PBP: **768,199 plays / 1,573 games**. clock_secs, wallclock, and scores: **0 nulls**. **57,018 fouls** (PersonalFoul 56,497; Technical 521 — college type labels are coarser than NBA; “take foul” may only appear in the text). **7 completed games have a summary but no plays** (ids 401917950, 401918987, 401920378, 401921153, 401928791, 401929181, 401929413).
- Post stale-box cutoff (tip ≥ 2026-11-04Z): **1,388 games / 674,565 plays**.
- Player boxes: **49,693 rows / 1,580 games** (every completed game), 10,473 players, minutes present on 35,774 rows. Post ≥ 2026-11-04Z: 43,815 rows / 1,395 games / 31,309 with minutes.
- Rest flags are in `schedule_rest_flags_2026-27.parquet` (league=`ncaab`).
- Same ESPN ToS caveat as the NBA ESPN pull. Written only here, not into `data/cbb/`.

## Sources tried that are still missing or not usable

- **KenPom:** homepage loads; useful data is paywalled. No file saved.
- **Barttorvik:** free pages exist but a direct GET hit a "Verifying Browser..." JS challenge. Not collected this run (could retry later with a stealth browser if needed).
- **Sports-Reference (BRef, CBBRef, hockey-reference, PFR):** not bulk-scraped. Their terms generally forbid scraping. hoopR/sportsdataverse already wrap ESPN/NBA stats; this project already uses SportsDataverse receipts under `data/cbb/raw/`.
- **NCAAB injury feed:** ESPN injuries list is empty. No official dated CBB equivalent of the NBA PDF reports was found.
- **Pre-2026-27 Kalshi alt asks:** still none (already audited in run 28).
- **Contemporaneous historical Pinnacle/DK close archive, freely licensed:** not added. See also `research/FREE_ODDS_SOURCES.md`.

## Quant experiments (stream 3)

See `methods.md` and `experiments/results.json`. Four preregistered, leak-free, paper-only tests. **None promoted.**

1. **Shrinkage to ask** (w in {0, 0.13, 0.25, 0.5, 1}): on 9,804 NBA game rungs, 121 games, 2026-10-21..11-22, n_days=21 (ok), ask-only logloss **0.51490** beats model-only **0.55088**. Best preregistered w on the full window is 0.0 (descriptive; matches production `nba|game` using the ask). Test split n_days=9, TOO SHORT.
2. **Fractional Kelly vs flat $1**: one rung per game, start $1,000. Flat $1 pnl **−6.72** (roi −0.0556) on 121 bets. Quarter / half / full Kelly ended at **176.18 / 19.33 / 0.04**. The model is worse than the ask, so Kelly compounds fake edge into a wipeout. Do not Kelly-size this `p_model`.
3. **De-vig** (multiplicative, additive, power, Shin): on prior-season NBA MLs (n=23,508, n_days=3,632) the four methods are tied to four decimals (multiplicative logloss 0.58746 barely first). Current-season ranking flips with tiny gaps. Raw implied (no de-vig) is worse, as expected.
4. **Gaussian copula vs independence** for home-win ∧ over: prior rho ≈ 0 (Pearson 0.0118, P11-inverted 0.0). Holdout 245 games, n_days=32 (ok), 4-way logloss identical at 1.25984. Independence is enough here. Follow-up: IDEA-94 (Kalshi same-game joints, do not refit rho on that window).


## Corrections from teammates (do not build on these as positives)

- The **1.465× same-game miss clustering** figure does **not** hold on the legal sample. `research/quant_models_2026-11-30/REPORT.md`: k_legs, Nov 6–27 (Nov 28–29 excluded before aggregation), pooled D **1.1787**, P(null D ≥ observed) **0.0925** (train D 1.0363 p=0.3825; six-day eval D 1.4782 p=0.0265 is not a tradable edge). Locked train copula rho **0.015** globally; neither copula variant beat independence on log loss (CIs cross 0). **Promote nothing.**
- Strategy Lab **Exp 51** (IDEA-82/83): window 2026-10-21..11-27 PT, n_days=29, 212 games, 24,956 legs. Ladder ≈ Gaussian around the main; fee-adjusted hit−ask is negative in every distance bucket; 75%+ far minus near **−0.38 [−4.59, +4.26], NOT CONFIRMED**. The far tail is not worse than juice. The old rungs_scored TEST cell (n=559, n_days=9, TOO SHORT) stays unpromoted.
- This dig's E1–E4 agree with those negatives and do not reopen them. E4 (book home-win ∧ over, ESPN two-way, holdout 2026-10-21..11-22, n=245, n_days=32) found rho≈0 and no copula gain, consistent with the legal k_legs copula failure (different universe, same conclusion). IDEA-94, if run, must not cite 1.465× and must not refit rho on the scoring window.

## How to rebuild

```
python3 research/ideas/data_dig/collect_feeds.py --stage injuries
python3 research/ideas/data_dig/collect_feeds.py --stage nflverse
python3 research/ideas/data_dig/collect_feeds.py --stage nba_pbp
python3 research/ideas/data_dig/collect_feeds.py --stage ncaab_pbp
python3 research/ideas/data_dig/collect_feeds.py --stage nhl
python3 research/ideas/data_dig/collect_feeds.py --stage nfl_espn
python3 research/ideas/data_dig/collect_feeds.py --stage nba_stats
python3 research/ideas/data_dig/parse_nba_injury_pdfs.py
python3 research/ideas/data_dig/experiments/run_quant_experiments.py
```

Polite rate limit is 0.45s plus 429 backoff. Official injury PDFs were pulled by a one-off snippet in `logs/nba_injury_pdf.jsonl`.

## Confidence

- **High (8/10)** on the ESPN NBA PBP/box counts, official PDF day coverage, nflverse row counts, NHL official PBP counts — all recounted from the files in `clean/`.
- **Medium (5/10)** on the injury PDF *parser* (usable dated statuses; name/reason quality is not production-grade).
- **High (8/10)** on E1–E2 (same rungs file, predeclared weights/fractions, IDEA-56 labels).
- **Medium-high (7/10)** on E3 prior-season ML; **medium (4/10)** on claiming a best de-vig method.
- **Medium-low (4/10)** on E4 as a general “parlays are independent” claim — it is one book sample of home-win vs over.
