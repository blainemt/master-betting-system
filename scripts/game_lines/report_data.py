"""Final Phase 1 coverage report: metadata counts only, no outcome calculations."""
import collections,datetime,hashlib,json,pathlib,sqlite3
P=pathlib.Path('research/edge_lab');D=pathlib.Path('/workspace/master-betting/data');R=D/'raw/game_lines';c=sqlite3.connect(f'file:{D}/game_lines.db?mode=ro',uri=True)
summary=json.loads((P/'game_lines_ingestion.json').read_text());audit=json.loads((P/'game_lines_audit.json').read_text());tests=json.loads((P/'game_tests.json').read_text())
assert len(tests)==173 and len({t['id'] for t in tests})==173
assert c.execute('pragma integrity_check').fetchone()[0]=='ok'
assert audit['invalid_price_count']==0
assert not audit['duplicate_event_identities'],audit['duplicate_event_identities']
assert c.execute('select count(*) from game_lines where is_close=1 and event_key not in (select event_key from game_events where completed=1)').fetchone()[0]==0
assert c.execute("select count(*) from game_lines where source='nflverse' and market='moneyline' and is_close=1").fetchone()[0]==0
assert c.execute("select count(*) from game_lines where market like 'h1_%' or market like 'team_total_%' or market like 'h2_%'").fetchone()[0]==0
assert 'spawn(173)' in (P/'HYPOTHESES_GAMES.md').read_text()
assert hashlib.sha256((P/'game_tests.json').read_bytes()).hexdigest() in (P/'HYPOTHESES_GAMES.md').read_text()
checks={'phase':1,'checks':['SQLite integrity ok','all close rows belong to completed events','no duplicate native source event identities','no malformed American prices','no nflverse moneylines misclassified as close','no half/team-total proxies mislabeled as observed lines','173 unique test IDs, seed stream count and registry hash match'],'outcome_vs_line_statistics':'NOT RUN','commit_status':'awaiting orchestrator; worker made no git mutations'}
(P/'game_lines_validation.json').write_text(json.dumps(checks,indent=2)+'\n')
# Manifest includes every GET response and reused file; no secrets or credentialed URLs.
rows=list(c.execute('SELECT sport,season,market,is_open,is_close,price_assumed,count(*) FROM game_lines GROUP BY 1,2,3,4,5 ORDER BY 1,2,3'))
table={}
for sport,season,market,op,cl,assumed,n in rows:
 key=(sport,season,market);v=table.setdefault(key,collections.Counter());v[('open' if op else 'close' if cl else 'other', 'absent/partial' if assumed else 'actual')]+=n
source_rows=list(c.execute('select source,count(*),count(distinct event_key) from game_lines group by source'))
robots=[]
for p in sorted(R.glob('robots_*.json')):
 d=json.loads(p.read_text());m=d['meta'];robots.append((m['url'],m['status'],m['sha256'],m['fetched_at']))
text=f'''# Game lines data: Phase 1 acquisition and coverage

Acquired {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}. Database: `/workspace/master-betting/data/game_lines.db`, shared through `MB_DATA_DIR=/workspace/master-betting/data`. **{summary['lines']:,} quote rows, {summary['events']:,} event identities, {summary['results']:,} stored result rows, {summary['context']:,} context rows.** Counts describe storage/coverage only. No scores have been compared with lines; no hit rates, profits, ROI, model scores or significance tests have been calculated. The separate [preregistration](HYPOTHESES_GAMES.md) defines **173 tests** and is awaiting the orchestrator commit. Stop here until that commit.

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
| flancast90 / Finn Lancaster mirror | [repository](https://github.com/flancast90/sportsbookreview-scraper), [README](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/README.md), [MIT notice](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/LICENSE.md), [converter](https://raw.githubusercontent.com/flancast90/sportsbookreview-scraper/main/scrapers/sportsbookreview.py); `data/{{nba,nfl,nhl}}_archive_10Y.json` | Public pre-scraped data explicitly offered by author, MIT notice cached. Repository formerly FinnedAI/finned-tech; redirects resolved manually with separate robots checks per host. README calls origin sportsbookreview.com, while converter uses SBR Online archive format. Upstream ownership/precise book/time not independently verified; permission to fetch mirror is not claimed to establish upstream data ownership. No original SBR data endpoint fetched. | Explicit open/close labels. Actual paired moneylines; actual paired NHL closing puck-line prices. NBA/NFL spread and total prices absent. NHL total price copied from one original row; over/under side not documented, so neither over_price nor under_price assigned. Source-labeled closes lack quote timestamps/book identity. |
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
'''
for url,status,sha,fetched in robots:text+=f'| {url} | {status} | `{sha}` | {fetched} |\n'
text+='''
## Storage and quality gates

`game_lines` includes all requested fields plus separate `away_price` and `over_price`, `price_assumed`, `closing_status`, `notes`. NULL price is preserved: `price_assumed=1` means either required side is absent/partial, **not** that -110 was stored. Per-side actual fields can remain available on partial quotes; model anchors require both. Moneyline `line` is NULL. Home spread is the home handicap; positive means home gets points. NHL spread denotes puck line. Flags distinguish source-labeled close, documented_close, explicit_close, opening and unverified/scheduled quotes. No half or team-total rows have been invented.

`game_results` stores full scores, available first-half scores, period arrays JSON and known OT flags; unknown OT stays NULL. The `period_scores_json` field is the requested q/period-score JSON. `game_context.features_json` stores nflverse rest, referee, temp/wind/roof/surface/stadium/division, cached venue/start/neutral metadata, native NHL starter flags and cached-schedule rest/b2b. Rest inferred from incomplete caches is flagged unverified; complete-schedule and pregame gates apply before tests. Travel timezone differences, prior pace/ratings and referee residuals have NOT been computed; they require validated venue/schedule links and the committed protocol first. No weather API was needed because nflverse supplies temperature/wind, but final reported weather is not treated as a historical forecast.

`game_events` provides identity, sport/season/date, teams, native ID and completion. `provenance` records each fetched source/doc and imported cache URL, terms/robots notes, rows and price interpretation. `raw_manifest` records every fetched/reused raw file. Reused cache bodies stay at their original paths, with consolidated hash/URL/time manifest in `data/raw/game_lines/reused_inputs_manifest.json`; new network bodies all live under `data/raw/game_lines/`. For old caches, fetched_at uses file mtime as a clearly inferred acquisition time, not a fabricated server timestamp. Hashes cover raw bytes, never normalized estimates.

Mirror quality gates: numeric team placeholders excluded; implausible NBA |spread|>40 and NFL |spread|>30 quarantined; totals outside NBA [100,350], NFL [20,100], NHL [3,10] excluded. NHL zero/invalid puck-line placeholders are not real offers. Half fields are quarantined because e.g. a claimed 2H spread can have full-half-total magnitude and the claimed half total can be a spread. Converter chooses NBA/NFL spread sign from closing ML, so opening sign and any crossing move are not independently verified. All affected spread hypotheses/movement claims require independent sign validation before primary inference; range checks alone do not repair source mistakes. Alias normalization retains franchise identities; retrospective nicknames are not proof of historical location. No outcome-driven data repair was performed.

'''
text+='Excluded malformed records/quotes: `'+json.dumps(summary['rejected'],sort_keys=True)+'`. Spread exclusion counts are quote phases, not unique games; raw bodies retained.\n\n'
text+='| Imported source | Quote rows | Distinct event keys |\n|---|---:|---:|\n'
for src,n,g in source_rows:text+=f'| {src} | {n:,} | {g:,} |\n'
text+='''
## Coverage by sport × season × market × phase × prices

Every cell is **actual-both-side / missing-or-partial-price quote rows**, not betting results and not unique games. Zero means no rows. A game can have multiple sources; do not sum cells as independent bets. Close includes documented or explicit source labels, with validation caveats above. “Other” includes nflverse timing-unverified moneylines and scheduled/unplayed quotes. NBA/NFL mirror spread/total price absence is not evidence of a posted -110 offer. Complete machine-readable granular counts: [CSV](game_lines_coverage.csv), [JSON](game_lines_coverage.json).

| Sport | Start season | Market | Open actual/absent | Close actual/absent | Other actual/absent |
|---|---:|---|---:|---:|---:|
'''
for (sport,season,market),v in sorted(table.items()):
 text+=f'| {sport} | {season} | {market} | '+ ' | '.join(f'{v[phase,"actual"]:,} / {v[phase,"absent/partial"]:,}' for phase in ['open','close','other'])+' |\n'
text+='''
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
'''
# Last write of Phase 1: both requested documents now exist; no downstream analysis.
(P/'GAME_LINES_DATA.md').write_text(text)
print(json.dumps({'quote_rows':summary['lines'],'tests':len(tests),'validation':'passed; no outcome analysis','source_rows':source_rows,'docs':['research/edge_lab/GAME_LINES_DATA.md','research/edge_lab/HYPOTHESES_GAMES.md']}))
c.close()
