# Game lines data: Phase 1 acquisition and coverage

Acquired 2026-10-21 18:11 UTC. Database: `/workspace/master-betting/data/game_lines.db`, shared through `MB_DATA_DIR=/workspace/master-betting/data`. **167,232 quote rows, 42,686 event identities, 42,493 stored result rows, 42,686 context rows.** Counts describe storage/coverage only. No scores have been compared with lines; no hit rates, profits, ROI, model scores or significance tests have been calculated. The separate [preregistration](HYPOTHESES_GAMES.md) defines **173 tests** and is awaiting the orchestrator commit. Stop here until that commit.

## Headline coverage

| Sport | Seasons with lines (start year) | Full-game spread | Full-game total | Full-game moneyline | Observed half/team-total markets |
|---|---|---|---|---|---|
| NBA | 2011–2021 | Open and source-labeled close; no posted prices; converter sign caveat | Open and source-labeled close; no posted prices | Source-labeled close with actual paired prices except one partial quote; no opens | None verified |
| NFL | 1999–2026 (2026 partial) | nflverse documented close; actual juice mainly 2006+; mirror open/close without juice; 61 cached 2026 games have explicit open/close and juice | nflverse documented close; actual juice mainly 2006+; mirror open/close without juice; same cached 2026 subset actual prices | nflverse 2006–2026 actual prices but closing timing unspecified; mirror closes 2011–2021; cache explicit opens/closes 2026 | None verified |
| NHL | 2011–2021 | Actual-price closing puck lines 2014–2021; no opens; earlier zero placeholders excluded | Open and source-labeled close; single juice field has ambiguous side, treated as missing | Open and close, actual paired prices | None verified |

Season labels use starting year: NBA/NHL 2021 means 2021–22; NFL 2021 includes January/February 2022 postseason. The archives contain postseason games as well as regular season. Storage coverage is **not** the preregistered eligible regular-season sample. Unknown season type, settlement, identity or pregame feature provenance excludes a row from primary inference until independently resolved. NBA/NHL have **no 2025+ lines** here; their tests cannot satisfy the current survivor gate. NFL has 2025+ documented spread/total closes and a small 2026 explicit moneyline close cache. Scheduled future nflverse quotes are stored with is_close=0, never called close.

## Sources, permissions and price interpretation

| Source | Evidence / URLs | Acquisition and terms | Price and close semantics |
|---|---|---|---|
| nflverse / Lee Sharpe schedules | [games.csv](https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv), [README](https://raw.githubusercontent.com/nflverse/nfldata/master/README.md), [schedule dictionary](https://raw.githubusercontent.com/nflverse/nflreadr/main/data-raw/dictionary_schedules.csv), [nflfastR NEWS](https://raw.githubusercontent.com/nflverse/nflfastR/master/NEWS.md) | Explicitly offered public research dataset; single plain GET per file. GitHub API reports no nfldata license; attribution retained, no broad redistribution license claimed. nflreadr's MIT code license is not relabeled as an upstream-data license. | NEWS documents spread_line and total_line as closing and cites Pro-Football-Reference. Home handicap is **negative** nflverse spread_line. Actual home/away spread odds, over/under odds and ML are retained where present. No price imputation; moneyline closing timing unspecified. No PFR requests. |
| flancast90 / Finn Lancaster mirror | [repository](https://github.com/flancast90/sportsbookreview-scraper), [README](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/README.md), [MIT notice](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/LICENSE.md), [converter](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/scrapers/sportsbookreview.py); `data/{nba,nfl,nhl}_archive_10Y.json` | Public pre-scraped data explicitly offered by author, MIT notice cached. Repository formerly FinnedAI/finned-tech; redirects resolved manually with separate robots checks per host. README calls origin sportsbookreview.com, while converter uses SBR Online archive format. Upstream ownership/precise book/time not independently verified; permission to fetch mirror is not claimed to establish upstream data ownership. No original SBR data endpoint fetched. | Explicit open/close labels. Actual paired moneylines; actual paired NHL closing puck-line prices. NBA/NFL spread and total prices absent. NHL total price copied from one original row; over/under side not documented, so neither over_price nor under_price assigned. Source-labeled closes lack quote timestamps/book identity. |
| ESPN core odds cache | `data/outside_models/espn_cache`; original URLs stored in provenance/raw_manifest | **Cache reuse only**. Core robots returned 403, fail closed: zero new odds requests, including zero attempted payload requests after denial. No summary fetches needed. Some cached provider labels are DraftKings; retained from pre-existing cache only, never fetched from DraftKings or ESPN in this task. | Only explicit open/close objects parsed, never current/top-level odds. Closes retained only for independently completed matched events. Actual prices in American fields. 61 NFL games / 366 quote rows. No matching NBA/NHL odds in this cache. |
| ESPN cached scoreboards / NBA boxes | `data/raw/games_v2`, `data/raw/nba_v2/box` | Local read-only inputs; hashes and original endpoint URLs recorded. No new network requests. | Identity, schedule, full scores, quarter scores and half-score sums only. No synthetic market or prices. UTC event starts normalized to Eastern schedule date; NFL native nflverse dates preserved. |
| NHL cached gamecenter boxes | `data/raw/nhl_v2/box`; [API host robots](https://api-web.nhle.com/robots.txt) | 1,312 existing box files reused; no new boxscore request. One dispensable standings discovery GET returned redirect and supplied no data. | Actual retrospective starter flags, player IDs, venue offset, final scores/OT metadata. These are not timestamped pregame goalie announcements. No future information represented as pregame. |
| SBR Online original archive | [archive index](https://www.sportsbookreviewsonline.com/scoresoddsarchives/), [terms](https://www.sportsbookreviewsonline.com/terms/) | Robots 200 permits archive pages, but terms prohibit using/reproducing materials without express consent. Checked index and three sport landing pages; no XLS/XLSX links exposed there. **Spreadsheets skipped**, no evasion. | No original spreadsheet imported; no assumption that old SBR spreads/totals had -110 posted. Mirror provenance is tracked separately. |
| kyleskom NBA OddsData mirror | [public raw SQLite](https://raw.githubusercontent.com/kyleskom/NBA-Machine-Learning-Sports-Betting/master/Data/OddsData.sqlite) | Downloaded and inspected read-only; license request returned 404, close timing and sign undocumented. **Quarantined raw only, not ingested.** No repository scripts or model outputs executed. | Contains more recent NBA lines/ML, but cannot be used to claim validated closes or bypass permission/provenance checks. No performance figures from that repository used. |
| NBA official assignments | [current assignments](https://official.nba.com/referee-assignments/), [NBA terms](https://www.nba.com/termsofuse) | Robots 200; current page only, no verified public historical crew archive established. Terms limit downloads to personal noncommercial use and restrict redistribution. No crew dataset copied. | NBA crew hypotheses currently untestable. Cached ESPN officials were not represented as an official historical assignment archive. |

No Odds API requests, paid endpoints, logins, captcha handling, paywalls, authenticated sessions or DraftKings requests. Plain Python requests GET with honest UA `MBGameLinesResearch/1.0 (public historical sports research; Python requests)`, automatic redirects off, >=1.1 seconds between requests; downloader now persists spacing across processes under a lock. Initial runs also paced sequential GETs >=1.1 seconds within each invocation. Robots checked once per host, including failed checks; unavailable/denied fails closed. Discovery search used Firecrawl search only; raw data/docs retrieval followed the explicit plain-GET requirement. No credentials printed or read. The live master.db/snapshots.db, protected iteration files, scorecards, CHANGELOG.md and .git were not written.

## Robots audit

HTTP 404 means no published robots file (allowed under the standard absent-file convention), not positive consent. HTTP 403 is treated as unavailable/blocked. Each response, including robots, error and redirect bodies, is cached with URL, fetched_at, SHA256 and HTTP status in a `.meta.json`; rules snapshots additionally live in `robots_<host>.json`.

| Robots URL | HTTP | SHA256 | fetched_at UTC |
|---|---:|---|---|
| https://api-web.nhle.com/robots.txt | 200 | `3073d1e371afb3271c7666148766fedc5145f7d8440f7114062db79b7bd58add` | 2026-10-21T17:52:22Z |
| https://api.github.com/robots.txt | 404 | `edbd0367cec893df36f67acb56c3aa23810be28850977c35e0fedaf64aad286b` | 2026-10-21T17:52:19Z |
| https://github.com/robots.txt | 200 | `b622e2dd9b60e8540ffd1f4b0974c9dbee73bce606f9660c6344d09357889956` | 2026-10-21T17:53:35Z |
| https://official.nba.com/robots.txt | 200 | `6fb025d97f620db9c0d437cf760f4e772b4da61a94b49bb82ee5d370eaf94565` | 2026-10-21T17:51:58Z |
| https://raw.githubusercontent.com/robots.txt | 404 | `d5558cd419c8d46bdc958064cb97f963d1ea793866414c025906ec15033512ed` | 2026-10-21T17:51:49Z |
| https://sports.core.api.espn.com/robots.txt | 403 | `58bf2215b395dcac74c009aa98701854e43cbe54a1cd3a95fee6a647ca9910d4` | 2026-10-21T17:51:56Z |
| https://www.nba.com/robots.txt | 200 | `d1520cdfce9ec3a01a3686fc101006f5719625b2a8f30ca973b638302040dd67` | 2026-10-21T17:52:24Z |
| https://www.sportsbookreviewsonline.com/robots.txt | 200 | `ced62f3a31ba1a6c0cd0728e217d01565a180b98ef246ff71892d878098c9703` | 2026-10-21T17:51:54Z |

## Storage and quality gates

`game_lines` includes all requested fields plus separate `away_price` and `over_price`, `price_assumed`, `closing_status`, `notes`. NULL price is preserved: `price_assumed=1` means either required side is absent/partial, **not** that -110 was stored. Per-side actual fields can remain available on partial quotes; model anchors require both. Moneyline `line` is NULL. Home spread is the home handicap; positive means home gets points. NHL spread denotes puck line. Flags distinguish source-labeled close, documented_close, explicit_close, opening and unverified/scheduled quotes. No half or team-total rows have been invented.

`game_results` stores full scores, available first-half scores, period arrays JSON and known OT flags; unknown OT stays NULL. The `period_scores_json` field is the requested q/period-score JSON. `game_context.features_json` stores nflverse rest, referee, temp/wind/roof/surface/stadium/division, cached venue/start/neutral metadata, native NHL starter flags and cached-schedule rest/b2b. Rest inferred from incomplete caches is flagged unverified; complete-schedule and pregame gates apply before tests. Travel timezone differences, prior pace/ratings and referee residuals have NOT been computed; they require validated venue/schedule links and the committed protocol first. No weather API was needed because nflverse supplies temperature/wind, but final reported weather is not treated as a historical forecast.

`game_events` provides identity, sport/season/date, teams, native ID and completion. `provenance` records each fetched source/doc and imported cache URL, terms/robots notes, rows and price interpretation. `raw_manifest` records every fetched/reused raw file. Reused cache bodies stay at their original paths, with consolidated hash/URL/time manifest in `data/raw/game_lines/reused_inputs_manifest.json`; new network bodies all live under `data/raw/game_lines/`. For old caches, fetched_at uses file mtime as a clearly inferred acquisition time, not a fabricated server timestamp. Hashes cover raw bytes, never normalized estimates.

Mirror quality gates: numeric team placeholders excluded; implausible NBA |spread|>40 and NFL |spread|>30 quarantined; totals outside NBA [100,350], NFL [20,100], NHL [3,10] excluded. NHL zero/invalid puck-line placeholders are not real offers. Half fields are quarantined because e.g. a claimed 2H spread can have full-half-total magnitude and the claimed half total can be a spread. Converter chooses NBA/NFL spread sign from closing ML, so opening sign and any crossing move are not independently verified. All affected spread hypotheses/movement claims require independent sign validation before primary inference; range checks alone do not repair source mistakes. Alias normalization retains franchise identities; retrospective nicknames are not proof of historical location. No outcome-driven data repair was performed.

Excluded malformed records/quotes: `{"NBA_implausible_spread": 935, "NBA_invalid_team": 10, "NFL_implausible_spread": 259, "NFL_invalid_team": 10, "NHL_invalid_team": 10}`. Spread exclusion counts are quote phases, not unique games; raw bodies retained.

| Imported source | Quote rows | Distinct event keys |
|---|---:|---:|
| espn_cached | 366 | 61 |
| finned_mirror | 146,656 | 30,502 |
| nflverse | 20,210 | 7,397 |

## Coverage by sport × season × market × phase × prices

Every cell is **actual-both-side / missing-or-partial-price quote rows**, not betting results and not unique games. Zero means no rows. A game can have multiple sources; do not sum cells as independent bets. Close includes documented or explicit source labels, with validation caveats above. “Other” includes nflverse timing-unverified moneylines and scheduled/unplayed quotes. NBA/NFL mirror spread/total price absence is not evidence of a posted -110 offer. Complete machine-readable granular counts: [CSV](game_lines_coverage.csv), [JSON](game_lines_coverage.json).

| Sport | Start season | Market | Open actual/absent | Close actual/absent | Other actual/absent |
|---|---:|---|---:|---:|---:|
| NBA | 2011 | moneyline | 0 / 0 | 1,073 / 0 | 0 / 0 |
| NBA | 2011 | spread | 0 / 1,073 | 0 / 1,026 | 0 / 0 |
| NBA | 2011 | total | 0 / 1,073 | 0 / 1,026 | 0 / 0 |
| NBA | 2012 | moneyline | 0 / 0 | 1,313 / 0 | 0 / 0 |
| NBA | 2012 | spread | 0 / 1,313 | 0 / 1,249 | 0 / 0 |
| NBA | 2012 | total | 0 / 1,312 | 0 / 1,249 | 0 / 0 |
| NBA | 2013 | moneyline | 0 / 0 | 1,318 / 0 | 0 / 0 |
| NBA | 2013 | spread | 0 / 1,318 | 0 / 1,244 | 0 / 0 |
| NBA | 2013 | total | 0 / 1,318 | 0 / 1,244 | 0 / 0 |
| NBA | 2014 | moneyline | 0 / 0 | 1,310 / 0 | 0 / 0 |
| NBA | 2014 | spread | 0 / 1,310 | 0 / 1,224 | 0 / 0 |
| NBA | 2014 | total | 0 / 1,309 | 0 / 1,224 | 0 / 0 |
| NBA | 2015 | moneyline | 0 / 0 | 1,315 / 0 | 0 / 0 |
| NBA | 2015 | spread | 0 / 1,315 | 0 / 1,224 | 0 / 0 |
| NBA | 2015 | total | 0 / 1,315 | 0 / 1,224 | 0 / 0 |
| NBA | 2016 | moneyline | 0 / 0 | 1,308 / 0 | 0 / 0 |
| NBA | 2016 | spread | 0 / 1,308 | 0 / 1,194 | 0 / 0 |
| NBA | 2016 | total | 0 / 1,307 | 0 / 1,194 | 0 / 0 |
| NBA | 2017 | moneyline | 0 / 0 | 1,311 / 0 | 0 / 0 |
| NBA | 2017 | spread | 0 / 1,311 | 0 / 1,233 | 0 / 0 |
| NBA | 2017 | total | 0 / 1,311 | 0 / 1,233 | 0 / 0 |
| NBA | 2018 | moneyline | 0 / 0 | 1,311 / 0 | 0 / 0 |
| NBA | 2018 | spread | 0 / 1,311 | 0 / 1,224 | 0 / 0 |
| NBA | 2018 | total | 0 / 1,311 | 0 / 1,224 | 0 / 0 |
| NBA | 2019 | moneyline | 0 / 0 | 1,142 / 0 | 0 / 0 |
| NBA | 2019 | spread | 0 / 1,140 | 0 / 1,072 | 0 / 0 |
| NBA | 2019 | total | 0 / 1,140 | 0 / 1,072 | 0 / 0 |
| NBA | 2020 | moneyline | 0 / 0 | 1,170 / 0 | 0 / 0 |
| NBA | 2020 | spread | 0 / 1,170 | 0 / 1,067 | 0 / 0 |
| NBA | 2020 | total | 0 / 1,166 | 0 / 1,067 | 0 / 0 |
| NBA | 2021 | moneyline | 0 / 0 | 1,322 / 0 | 0 / 0 |
| NBA | 2021 | spread | 0 / 1,322 | 0 / 1,203 | 0 / 0 |
| NBA | 2021 | total | 0 / 1,318 | 0 / 1,203 | 0 / 0 |
| NFL | 1999 | spread | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 1999 | total | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 2000 | spread | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 2000 | total | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 2001 | spread | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 2001 | total | 0 / 0 | 0 / 259 | 0 / 0 |
| NFL | 2002 | spread | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2002 | total | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2003 | spread | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2003 | total | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2004 | spread | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2004 | total | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2005 | spread | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2005 | total | 0 / 0 | 0 / 267 | 0 / 0 |
| NFL | 2006 | moneyline | 0 / 0 | 0 / 0 | 220 / 0 |
| NFL | 2006 | spread | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2006 | total | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2007 | moneyline | 0 / 0 | 0 / 0 | 266 / 0 |
| NFL | 2007 | spread | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2007 | total | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2008 | moneyline | 0 / 0 | 0 / 0 | 194 / 0 |
| NFL | 2008 | spread | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2008 | total | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2009 | moneyline | 0 / 0 | 0 / 0 | 253 / 0 |
| NFL | 2009 | spread | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2009 | total | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2010 | moneyline | 0 / 0 | 0 / 0 | 267 / 0 |
| NFL | 2010 | spread | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2010 | total | 0 / 0 | 267 / 0 | 0 / 0 |
| NFL | 2011 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2011 | spread | 0 / 266 | 515 / 0 | 0 / 0 |
| NFL | 2011 | total | 0 / 266 | 515 / 0 | 0 / 0 |
| NFL | 2012 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2012 | spread | 0 / 266 | 517 / 0 | 0 / 0 |
| NFL | 2012 | total | 0 / 266 | 517 / 0 | 0 / 0 |
| NFL | 2013 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2013 | spread | 0 / 266 | 502 / 0 | 0 / 0 |
| NFL | 2013 | total | 0 / 266 | 502 / 0 | 0 / 0 |
| NFL | 2014 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2014 | spread | 0 / 266 | 513 / 0 | 0 / 0 |
| NFL | 2014 | total | 0 / 266 | 513 / 0 | 0 / 0 |
| NFL | 2015 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2015 | spread | 0 / 266 | 509 / 0 | 0 / 0 |
| NFL | 2015 | total | 0 / 266 | 509 / 0 | 0 / 0 |
| NFL | 2016 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2016 | spread | 0 / 266 | 506 / 0 | 0 / 0 |
| NFL | 2016 | total | 0 / 266 | 506 / 0 | 0 / 0 |
| NFL | 2017 | moneyline | 0 / 0 | 266 / 0 | 266 / 0 |
| NFL | 2017 | spread | 0 / 266 | 511 / 0 | 0 / 0 |
| NFL | 2017 | total | 0 / 265 | 511 / 0 | 0 / 0 |
| NFL | 2018 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2018 | spread | 0 / 266 | 511 / 0 | 0 / 0 |
| NFL | 2018 | total | 0 / 266 | 511 / 0 | 0 / 0 |
| NFL | 2019 | moneyline | 0 / 0 | 266 / 0 | 267 / 0 |
| NFL | 2019 | spread | 0 / 266 | 500 / 0 | 0 / 0 |
| NFL | 2019 | total | 0 / 265 | 500 / 0 | 0 / 0 |
| NFL | 2020 | moneyline | 0 / 0 | 268 / 0 | 269 / 0 |
| NFL | 2020 | spread | 0 / 268 | 513 / 0 | 0 / 0 |
| NFL | 2020 | total | 0 / 267 | 513 / 0 | 0 / 0 |
| NFL | 2021 | moneyline | 0 / 0 | 284 / 0 | 285 / 0 |
| NFL | 2021 | spread | 0 / 284 | 547 / 0 | 0 / 0 |
| NFL | 2021 | total | 0 / 283 | 547 / 0 | 0 / 0 |
| NFL | 2022 | moneyline | 0 / 0 | 0 / 0 | 284 / 0 |
| NFL | 2022 | spread | 0 / 0 | 284 / 0 | 0 / 0 |
| NFL | 2022 | total | 0 / 0 | 284 / 0 | 0 / 0 |
| NFL | 2023 | moneyline | 0 / 0 | 0 / 0 | 285 / 0 |
| NFL | 2023 | spread | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2023 | total | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2024 | moneyline | 0 / 0 | 0 / 0 | 285 / 0 |
| NFL | 2024 | spread | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2024 | total | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2025 | moneyline | 0 / 0 | 0 / 0 | 285 / 0 |
| NFL | 2025 | spread | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2025 | total | 0 / 0 | 285 / 0 | 0 / 0 |
| NFL | 2026 | moneyline | 61 / 0 | 61 / 0 | 121 / 0 |
| NFL | 2026 | spread | 61 / 0 | 154 / 0 | 28 / 0 |
| NFL | 2026 | total | 61 / 0 | 154 / 0 | 28 / 0 |
| NHL | 2011 | moneyline | 1,314 / 0 | 1,314 / 0 | 0 / 0 |
| NHL | 2011 | total | 0 / 1,314 | 0 / 1,314 | 0 / 0 |
| NHL | 2012 | moneyline | 805 / 0 | 805 / 0 | 0 / 0 |
| NHL | 2012 | total | 0 / 805 | 0 / 805 | 0 / 0 |
| NHL | 2013 | moneyline | 1,321 / 0 | 1,321 / 0 | 0 / 0 |
| NHL | 2013 | total | 0 / 1,321 | 0 / 1,321 | 0 / 0 |
| NHL | 2014 | moneyline | 1,318 / 0 | 1,318 / 0 | 0 / 0 |
| NHL | 2014 | spread | 0 / 0 | 1,313 / 0 | 0 / 0 |
| NHL | 2014 | total | 0 / 1,318 | 0 / 1,318 | 0 / 0 |
| NHL | 2015 | moneyline | 1,320 / 0 | 1,320 / 0 | 0 / 0 |
| NHL | 2015 | spread | 0 / 0 | 1,320 / 0 | 0 / 0 |
| NHL | 2015 | total | 0 / 1,320 | 0 / 1,320 | 0 / 0 |
| NHL | 2016 | moneyline | 1,316 / 0 | 1,316 / 0 | 0 / 0 |
| NHL | 2016 | spread | 0 / 0 | 1,316 / 0 | 0 / 0 |
| NHL | 2016 | total | 0 / 1,316 | 0 / 1,316 | 0 / 0 |
| NHL | 2017 | moneyline | 1,354 / 0 | 1,354 / 0 | 0 / 0 |
| NHL | 2017 | spread | 0 / 0 | 1,354 / 0 | 0 / 0 |
| NHL | 2017 | total | 0 / 1,354 | 0 / 1,354 | 0 / 0 |
| NHL | 2018 | moneyline | 1,357 / 0 | 1,357 / 0 | 0 / 0 |
| NHL | 2018 | spread | 0 / 0 | 1,357 / 0 | 0 / 0 |
| NHL | 2018 | total | 0 / 1,357 | 0 / 1,357 | 0 / 0 |
| NHL | 2019 | moneyline | 1,211 / 0 | 1,211 / 0 | 0 / 0 |
| NHL | 2019 | spread | 0 / 0 | 1,211 / 0 | 0 / 0 |
| NHL | 2019 | total | 0 / 1,211 | 0 / 1,211 | 0 / 0 |
| NHL | 2020 | moneyline | 946 / 0 | 947 / 0 | 0 / 0 |
| NHL | 2020 | spread | 0 / 0 | 947 / 0 | 0 / 0 |
| NHL | 2020 | total | 0 / 945 | 0 / 947 | 0 / 0 |
| NHL | 2021 | moneyline | 1,400 / 0 | 1,400 / 0 | 0 / 0 |
| NHL | 2021 | spread | 0 / 0 | 1,398 / 0 | 0 / 0 |
| NHL | 2021 | total | 0 / 1,399 | 0 / 1,400 | 0 / 0 |

| Sport | Seasons | Market | Open | Close | Price availability |
|---|---|---|---:|---:|---|
| NBA | All acquired | h1_spread, h1_total, h2_total, team_total_home, team_total_away | 0 | 0 | None verified |
| NFL | All acquired | h1_spread, h1_total, team_total_home, team_total_away | 0 | 0 | None verified |
| NHL | All acquired | team_total_home, team_total_away | 0 | 0 | None verified |

## Hypothesis readiness and material gaps

- **Bench mechanism / real half bets untestable:** no verified historical bench-to-basket mapping, no timestamped pregame 1H orientation and no trusted half lines. Existing bench PBP covers 2022–23/2023–24, later than accepted NBA mirror lines. Full-total/2 proxy variants remain preregistered, report-only/non-survivable; even proxy execution needs identity/orientation/full-line overlap. No team totals can be recovered by dividing a game total or combining spread without becoming a synthetic market.
- **NBA referee crews untestable:** no historical official assignment archive verified. NFL referees are available in nflverse, but historical pregame assignment timing needs validation; prior-crew residuals are not yet computed.
- **NHL backup-goalie primary tests untestable now:** actual starters from 2023–24 box cache do not overlap accepted 2011–2021 lines; historical pregame announcements and prior roster/primary status are not established. Retrospective starters alone cannot qualify.
- **Pace mismatch and prior-rating models need more aligned earlier-season boxes:** cached NBA/NHL recent boxes do not establish the required historical feature panel for old lines, and NFL prior-season snap pace is not in games.csv. No current-season outcomes may fill the gap. Market-only probability comparisons require actual paired prices and validation of settlement.
- **Weather:** nflverse temp/wind/roof available; timestamped pregame weather forecasts/observations and dome-team home-stadium history are not established. Retrospective final-weather tests are diagnostic/non-survivable. No Meteostat/Open-Meteo requests made.
- **Rest/travel/early starts:** native NFL rest fields available, cached NBA/NHL schedule-derived rest flagged incomplete. Prior venue timezone, DST-aware offsets, actual early tip and complete schedules require validation before use. NHL venue offsets retained, not extrapolated to missing venues.
- **Open-to-close:** source opens available for NBA/NFL spreads/totals and NHL totals/ML; NHL puck-line opens absent. NBA/NFL mirror sign inference and malformed records need independent validation, and assumed-price spread/total variants cannot survive. NFL 2026 cached quotes have both explicit phases and actual juice.
- **2025+ gate:** no accepted NBA/NHL 2025+ lines means no NBA/NHL survivor is possible from this snapshot. NFL spread/total sources include 2025+ actual posted prices; moneyline closes only have 61 cached 2026 games in that newer segment. No positive 2025+ ROI is claimed or computed.

## Reproduction and handoff

Scripts: `scripts/game_lines/fetch.py` (GET/cache/robots, forbidden-provider guard), `build.py` (ingestion only; refuses to overwrite an existing DB), `audit.py` (read-only metadata audit), `preregister.py` (definitions only), `report_data.py` (this metadata report). Rebuilding requires an explicitly new output DB or deliberate handling of the generated DB, never master.db/snapshots.db. Fetch source URLs are recorded in provenance and metadata; failed discovery guesses remain visible rather than silently discarded.

[Validation](game_lines_validation.json): integrity, event references, no duplicate native IDs, valid American-price magnitudes, completed-only close flags, no fabricated half/team markets, 173 registry IDs/hash/seed-stream agreement. [Ingestion](game_lines_ingestion.json) and [quote audit](game_lines_audit.json) contain metadata only. No outcome-statistics runner was invoked or delivered. The orchestrator must commit HYPOTHESES_GAMES.md and game_tests.json before any outcome-versus-line work begins. This worker stops after the two requested reports.

## 2026-10-21 11:35 PT — SBR-derived mirror data dropped
Decision (Blaine): the flancast90 / FinnedAI sportsbookreview-scraper mirror (`finned_mirror`, 146,656 rows: all NBA and NHL lines plus NFL mirror opens/closes) was deleted from `data/game_lines.db`. SBR's terms forbid reuse without express consent, and the mirror's MIT license covers the scraper code, not the data. The quarantined kyleskom OddsData.sqlite and the cached SBR archive index pages were also deleted from `data/raw/game_lines/`. `scripts/game_lines/build.py` no longer ingests the mirror, and `fetch.py` no longer allows the SBR host. The remaining rows are 20,210 nflverse and 366 cached ESPN rows (7,397 NFL games). Round results (RESULTS_GAMES.md) are unaffected: the frozen gates had already excluded every mirror quote (edge_lab/games_data.py), and the tested NFL rows came from nflverse. The coverage tables above describe the pre-deletion state; NBA and NHL now have no game lines.

## 2026-10-21 13:00 PT — leftover mirror copies removed
A second copy of the same flancast90 SBR-derived mirror lived outside `game_lines.db`, in `data/raw/games_v2/` (`nba_archive_10Y.json`, `nhl_archive_10Y.json`, plus the mirror's README/LICENSE/book/repo files), and also in the `mb-vac` worktree. It had been downloaded by `models/v2/games/fetch.py`. Both copies were deleted, and `fetch.py` no longer downloads the mirror. **Open item:** the v2 game models in `models/v2/games/artifacts/` (`nba_*`/`nhl_*` h2h/spreads/totals `.pkl`) were trained by `train_eval.py` on these archives, so they are SBR-derived. They need retraining without the mirror, or retiring. That retrain cannot run now, because `train_eval.py` reads the deleted files. `data/raw/games_v2/odds_sample.csv` has an unverified origin; it is not SBR-labelled and was left in place.
