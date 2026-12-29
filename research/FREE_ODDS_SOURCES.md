# Free and near-free US odds sources: live endpoint audit

Tested **2026-10-20 Pacific / 2026-10-21 UTC** from this machine using actual `curl` GETs, without account credentials, paid keys, proxies, CAPTCHA services, or browser impersonation libraries. This is a point-in-time audit, not an uptime study. HTTP success and future-dated markets establish availability, not independent confirmation of every quote's freshness or executability.

**Recommendation:** For a zero-dollar prototype, use **Bovada + modern DraftKings + FanDuel + Pinnacle guest** for sportsbook prices, **Dabble US + Underdog v1** for pick'em, and ESPN for schedule/game-line fallback. These really returned odds here. **PrizePicks direct was blocked; current Caesars and theScore Bet coverage remains incomplete in the free stack.** For the full requested book panel at the stated volume, The Odds API's **$30/month, 20,000-credit plan is the practical recommendation**, with named-book filtering to avoid multiplying region costs. It is optional for a reduced prototype, not a prerequisite to collecting any odds.

Evidence: [request manifest](odds_samples/manifest.json) records 85 actual curl requests, exact URLs (public FanDuel key redacted), status, redirect destination, timestamp, response byte count, and errors. Each source has small response excerpts and selected HTTP headers. Files ending `_joined.json` retain related event/market/selection records together. Other JSON samples shorten arrays and dictionaries; they are valid JSON projections, not complete responses. Large original bodies remained in `/tmp`, not the repository. No API key values or session cookies are saved here.

## Ranked choices

Ranking balances cost, useful coverage, integration work, and support. The free endpoints are technical options with substantial permission/stability risk; an anonymously readable endpoint is not an open-data licence.

| Rank | Source | Best use | Actual result here | Main limitation |
|---|---|---|---|---|
| 1 | The Odds API 20K, $30/month | Full requested panel, normalized sportsbook props and blocked DFS feeds | API reached; **401 without key**. Pricing/docs verified; authenticated odds **not tested** | Paid; per-event prop collection; actual book/market availability must be checked with a key |
| 2 | Bovada coupon JSON, $0 | Easiest complete single-book lines + props | **200**, NFL/NBA/NHL, `marketFilterId=all` includes props | One offshore book; undocumented; large payloads |
| 3 | DraftKings modern sportscontent, $0 | Mainstream game lines and category-specific props | **200**, all three league boards; NFL passing props **200** | Older v5 routes **403**; category IDs and schemas change |
| 4 | FanDuel content/event JSON, $0 | Mainstream lines, props and ladders | **200**, NFL/NBA/NHL CUSTOM pages and NFL event page | Public frontend `_ak` parameter required; page caching; selected tabs only |
| 5 | Pinnacle guest Arcadia, $0 | Benchmark game prices and player props | **200**, NFL/NBA/NHL matchups **and priced markets** | Unsupported guest access; parent/child joins; website delay possible |
| 6 | Dabble **US** API, $0 | Actual destination pick'em board | **200**, competitions, all three fixture boards, NFL details | Pick'em settlement/payout rules required; internal decimal `price` is not a guaranteed standalone bet |
| 7 | Underdog v1, $0 | Broad pick'em board | **200**, 8,684 lines across sports, with future games | 22.8 MB decoded response; v3 obsolete; fantasy price fields need interpretation |
| 8 | ESPN scoreboard/core/pickcenter, $0 | Convenient DraftKings game lines and event IDs | **200**, all three sports; core/pickcenter confirmed NFL | One observed current book; no validated player-prop board; restrictive terms |
| 9 | Action Network, $0 | Multi-book game-line cross-check | **200**, NFL/NBA/NHL; DK/FD/BetMGM game quotes observed | Explicit automation restrictions; book IDs misleading; props route tested **404** |
| 10 | SBR / VegasInsider, $0 | Additional multi-book game-line fallback | **200**, structured SBR data and VI odds HTML | Freshness discrepancy observed; site/schema dependencies; no verified complete prop feed |
| 11 | Covers / OddsShark, $0 | Human cross-check, further adapter investigation | **200 HTML**; OddsShark redirects to Covers | No usable upcoming game quote extracted in this audit |
| 12 | PrizePicks direct, $0 | Would supply its own pick'em thresholds | **403** on two projections query variants | Not usable from this server as tested |

**Kalshi is recommended separately for Kalshi trading data:** its documented public API works, but it supplies its own exchange contracts rather than any requested sportsbook's odds.

## Live samples, coverage, and practical caveats

### ESPN public APIs: genuinely useful game prices, not broad book/prop coverage

- NFL scoreboard, core odds, and summary `pickcenter` all returned **200**. Upcoming **New England at Chicago, 2026-10-23 00:15Z**, ESPN ID `401873010`: DraftKings CHI -3 (-102), NE +3 (-118), CHI ML -155 / NE +130, total 50.5 over -115 / under -105. [Core response](odds_samples/espn_core.sample.json), [joined scoreboard](odds_samples/espn_nfl_joined.json).
- Tomorrow's dated NBA board: **Atlanta at Orlando, 2026-10-21 23:00Z**, ORL -3.5, total 235.5. NHL: **Philadelphia at Buffalo, 2026-10-21 23:30Z**, BUF ML -185, total 5.5. Both provider labels are DraftKings. [NBA](odds_samples/espn_nba_joined.json), [NHL](odds_samples/espn_nhl_joined.json).
- Default NBA/NHL boards initially contained already-finished games and absent odds. Always request the intended date and filter pregame events; HTTP 200 does not imply upcoming coverage.
- Core uses `items[]`, with `homeTeamOdds.moneyLine`, `spreadOdds`, `current`, `open`, `overOdds`, `underOdds`; summary exposes `pickcenter[]`. Scoreboard can already contain moneyline/spread/total prices, avoiding per-event requests. Do not interpret a pregame `close` field as a final closing snapshot. No usable player props were established in these responses.
- No published public quota or support contract found. Disney's [terms §2.B.x](https://disneytermsofuse.com/english/) explicitly restrict automated extraction/database compilation. **High terms risk**, even though technically very easy.

### DraftKings: modern route succeeds where legacy routes fail

Legacy `.../sites/US-SB/api/v5/eventgroups/88808` and NJ variant returned **403 Access Denied**. Modern `.../api/sportscontent/dkusnj/v1/leagues/88808` returned **200**, as did NBA `42648` and NHL `42133`. The Ontario path also returned 200, but use the US site context when collecting US prices.

Real NFL event `34118033`, NE @ CHI on October 23: CHI -3 (-102), ML -155, total 50.5, matching the ESPN observation. Category path `/leagues/88808/categories/1000/subcategories/9524` returned **19 priced markets / 38 selections**: Caleb Williams passing yards **249.5, over -111 / under -113**. [Game sample](odds_samples/draftkings_us_joined.json), [prop sample](odds_samples/dk_props_path_joined.json).

Join `events.id → markets.eventId` and `markets.id → selections.marketId`; take thresholds from `points` and prices from `displayOdds`/`trueOdds`. Normalize Unicode minus. Discover categories/subcategories from the league response; NFL passing O/U currently `1000/9524`, NBA points O/U listed as `1215/12488`, NHL shots O/U as `1189/12040` (latter two discovered, **prop routes not separately tested**). The query-only `?subcategoryId=9524` returned **200 with zero events/markets**, while the category path worked. A bare `/events/34118033` returned 404. These failures are saved rather than hidden.

No official anonymous quota established; community estimates such as “100 requests/minute” are **not verified limits**. Internal API, no SLA, high access/terms risk. The nominal [legal URL](https://sportsbook.draftkings.com/legal/us-terms-of-use) currently renders DFS terms that explicitly exclude sportsbook services: it is **not sufficient evidence of sportsbook permission or the applicable sportsbook clause**. Check the actual state/product agreement before recurring use. [Working-route source code](https://github.com/colemcph/dk-scraper), [category reference](https://github.com/nchemb/sports-odds-fetch/blob/master/references/draftkings-endpoints.md).

### FanDuel: CUSTOM page works; old SPORT request does not

`page=SPORT&sportId=7522` returned **404** with a public frontend key and **400** without it. `page=CUSTOM&customPageId=nfl&pbHorizontal=false` with that same public frontend configuration key returned **200**, as did `nba` and `nhl`. No account login was used. The key is intentionally omitted from saved files; supply `FD_PUBLIC_KEY` from the public frontend configuration at runtime.

NE @ CHI event `36190129`, October 23 00:16Z: NE +3 -115 / CHI -3 -105. The board includes anytime TD and alternate passing/receiving yards. NFL `event-page?eventId=36190129&tab=passing-props` also returned **200**. NBA sample Minnesota @ Miami includes spreads/totals/ML plus 10+/15+/20+ points and made-three ladders. NHL Florida @ Ottawa includes game lines, goal scorers and player point ladders. [NFL event](odds_samples/fanduel_event_joined.json), [NBA](odds_samples/fanduel_nba_joined.json), [NHL](odds_samples/fanduel_nhl_joined.json).

Read `attachments.events` and `attachments.markets`, join `eventId`, inspect `runners[].handicap`, `runnerName`, `winRunnerOdds`; alternate thresholds may be encoded in labels. The CUSTOM page is **not a guarantee of all six desired standard O/U markets**: inspect event tabs and verify both sides. Observed response headers: `max-age=30, stale-while-revalidate=60`, `Age: 30`, ETag. Cache age is real; no public request quota established. Undocumented, geographically contextual, public key can rotate; high terms risk, no validated redistribution permission. [Adapter source](https://github.com/colemcph/dk-scraper/blob/main/src/server/fanduel/rest.ts).

### Bovada: best simple free single-book feed, including props

NFL/NBA/NHL default coupons and `marketFilterId=all` returned **200**. The default filter returned game lines, not the full prop board; `all` returned about **1.51 MB NFL, 3.10 MB NBA, 0.20 MB NHL** decoded. Individual event ID and description detail patterns tested returned **404**; use the working league coupon rather than those guessed detail URLs.

NE @ CHI event `29513980`, October 23 00:15Z: game spread CHI -3 / NE +3, both -110 in the default snapshot. Full coupon includes Caleb Williams passing yards **245.5 over -120 / under -110**, passing/rushing/receiving, TD scorers and combined yards. NBA Atlanta @ Orlando includes player points, rebounds, assists/threes and combos. NHL Florida @ Ottawa includes shots on goal and goal scorers. [NFL](odds_samples/bovada_nfl_joined.json), [NBA](odds_samples/bovada_nba_joined.json), [NHL](odds_samples/bovada_nhl_joined.json).

Traverse `[].events[].displayGroups[].markets[].outcomes[]`; threshold `price.handicap`, American/decimal price, event `startTime` epoch milliseconds. Filter event live state, market/outcome open state and period. A group's name is not sufficient to distinguish player props from team/game props. No documented anonymous quota found; no load test performed. Technical stability medium-to-low: unofficial frontend surface, no SLA. Terms/licensing risk high/unresolved; anonymous access does not authorize a recurring or redistributed feed. Bovada covers only itself, not US regulated competitors.

### Pinnacle guest API: works with player-prop prices, not just fixtures

`guest.api.arcadia.pinnacle.com/0.1` returned **200 without an API key**. Tested league matchups **and** `/markets/straight` for NFL `889`, NBA `487`, NHL `1456`. Football sport ID `15` also worked. Counts in matchup responses: NFL **14 parent game matchups / 44 Player Props**, NBA **11 / 346**, NHL **3 / 444**. These are response-record counts, not guaranteed unique playable markets; live, future, period and stale entries still require filtering.

NE @ CHI parent `1637847775`, October 23 00:15Z: ML CHI -164 / NE +144. Child `1638847285`, **Eli Raridon total receiving yards 13.5**, prices -127 / -104; map child participant IDs to Over/Under before assigning sides. NBA sample Phoenix @ Portland October 22 02:00Z; NHL Florida @ Ottawa October 21 23:30Z. [NFL joined](odds_samples/pinnacle_nfl_joined.json), [NBA](odds_samples/pinnacle_nba_joined.json), [NHL](odds_samples/pinnacle_nhl_joined.json).

Join `matchups.id` to `markets.matchupId`; special markets use `parentId` and `special.description`, with price participant IDs. Do not discard specials if you need props. Capture cutoff, status, limits and versions.

This is **not** Pinnacle's supported account API. [Official documentation](https://github.com/pinnacleapi/pinnacleapi-documentation) says general-public API access closed July 23, 2025; it uses Basic auth and restricts odds calls to one per two minutes per endpoint/sport. Those limits are **not documented guest quotas**. Guest quota unknown; unsupported and high permission/stability risk. The Odds API itself [notes website Pinnacle prices may be delayed](https://the-odds-api.com/sports-odds-data/bookmaker-apis.html).

### Dabble US: working anonymous pick'em board, distinct from AU sportsbook

`https://api.dabble.com/competitions/active` returned **200**, listing the actual US NBA/NFL/NHL competitions. All three `/frontend-api/competitions/{id}/sport-fixtures` returned **200** with markets, selections and prices. NFL `/frontend-api/sport-fixtures/details/{fixtureId}` also returned **200**. AU `/competitions/active` returned 200 too, but its competitions and sportsbook terms are separate. Initial `/frontend-api/competitions/active` guesses returned 404; API roots returned only a service greeting, which was not counted as odds success.

US competition IDs observed:

| Sport | Competition ID | First upcoming fixture and line |
|---|---|---|
| NFL | `7f7c2f8f-ff04-4e5a-a3c8-d503a523d9ad` | NE @ CHI, Oct 23 00:15Z; Caleb Williams passing yards **249.5** More/Less |
| NBA | `2acf8935-8d89-455b-bb4b-dbfba9c4ae3b` | Atlanta @ Orlando, Oct 21 23:00Z; Jalen Johnson assists **6.5** |
| NHL | `ab37a56f-0131-41e8-8a5f-e29bce546f9a` | Philadelphia @ Buffalo, Oct 21 23:30Z; Michael Bunting shots **1.5** |

[Joined NFL](odds_samples/dabble_nfl_joined.json), [NBA](odds_samples/dabble_nba_joined.json), [NHL](odds_samples/dabble_nhl_joined.json). Data explicitly marks `isDfsAllowed=true`, `isSingleAllowed=false`. Join `prices.marketId` to markets and `prices.selectionId` to selections; labels carry thresholds and over/under, which may be absent from the market name. Internal decimal prices exist but **do not prove that a standalone sportsbook wager at that price is offered**. Store the displayed pick'em threshold and validate the actual entry payout/multiplier/rules separately. Fixture metadata can contain old or contradictory fields, e.g. an old `actualCloseTime` on an otherwise open NBA fixture; do not rely on one flag.

No official developer quota established. The community adapter's `3 rps` setting is a client policy, not an operator promise. No special app headers were needed here, despite older AU-oriented documentation suggesting them. High terms/continuity risk; no API licence identified. The applicable [US terms](https://help.dabblefantasy.com/en/articles/12051129-general-dabble-terms-and-conditions) must be distinguished from AU rules. [Open-source discovery reference](https://github.com/DanielTomaro13/sportsdata-mcp/blob/main/src/sportsdata_mcp/specs/dabble.yaml).

### Underdog: use v1, retain payout context

`/beta/v3/over_under_lines` returned **426**; `/v1/over_under_lines` returned **200**, decoded **22,776,248 bytes**: 8,684 lines, 1,818 appearances, 1,794 players, 118 games and 76 solo games across sports. These are totals across sports. Joining lines to appearances/players identified NFL 2512, NBA 913, NHL 236 line records (including alternatives, not unique markets). Separate [NBA](odds_samples/underdog_nba_joined.json) and [NHL](odds_samples/underdog_nhl_joined.json) future-game examples are saved. Sample: **Tetairoa McMillan anytime TD 0.5**, TB @ Carolina on **2026-10-25 17:00Z**. [Joined sample](odds_samples/underdog_joined.json).

Join `line.over_under.appearance_stat.appearance_id → appearances.id → player_id / match_id → players / games`; account for `match_type` and solo games. Line `stat_value` and option `choice` are primary. Sample higher option has `payout_multiplier=1.2`, `odds.fantasy` populated and `odds.sportsbook=null`, despite top-level `american_price`/`decimal_price`. Thus a price-looking field is **not evidence of an independently tradable sportsbook quote**. Filter sport IDs from linked players/games and preserve alternate/boost/live flags.

No documented public quota or SLA established. Large feed, endpoint version churn, high terms risk/unresolved recurring-use permission. Three snapshots daily is only 90 full-board requests monthly, but about **2.05 GB decoded** at this snapshot's size. Published community v5/v3 recipes should not override the successful v1 test.

### PrizePicks: inaccessible from this machine as tested

`/projections?league_id=7&per_page=10&single_stat=true` and the `per_page=250&game_mode=pickem` variant both returned **403 HTML**, not projections. No upcoming player/game sample can honestly be supplied. [Failure sample](odds_samples/prizepicks.sample.txt). Do not describe this as working merely because old scrapers call it. No proxy or CAPTCHA workaround was attempted.

Expected JSON pattern from [open-source research](https://github.com/vageeshadatta2000/Sportsbook-Odds-Scraper/blob/main/docs/SOURCE_ANALYSIS.md): `data` projections and `included` player relationships; stat/threshold and game start metadata. This schema and NFL/NHL availability were **not validated here**. No official public quota established; high block/terms/stability risk. [Current terms](https://www.prizepicks.com/help-center/terms-of-service). The Odds API documents `prizepicks` as a supported DFS book; authenticated event coverage remains to be verified.

### Kalshi: strongest supported free API, different product

Markets, sports-series discovery and a market orderbook returned **200**, no authentication. Sample `KXNBAGAME-26OCT26GSWDEN`: Golden State vs Denver, occurrence **2026-10-27 05:00Z**; sampled Golden State contract yes bid **$0.20**, yes ask **$0.39** (derive from the saved actual market fields; a last trade is not an executable ask). [Market sample](odds_samples/kalshi.sample.json), [orderbook](odds_samples/kalshi_orderbook.sample.json).

Sports series include game winners and additional contract types; discover series and inspect exact resolution rules for spreads, totals and player thresholds. NFL/NHL series exist in the returned sports catalogue, but their individual priced contracts were not separately tested. Kalshi does not provide DK/FD/etc. prices. Contracts may use `>=` thresholds instead of sportsbook `>` semantics; fees, depth and Yes/No bid/ask must be retained. Paginate with `cursor`; the sports-series response ignored the hoped-for small size and was ~6.3 MB, so do not assume `limit` bounds every endpoint.

[Official market-data guide](https://docs.kalshi.com/getting_started/quick_start_market_data) explicitly supports keyless reads. [Current authenticated rate documentation](https://docs.kalshi.com/getting_started/rate_limits) uses token budgets: Basic reads 200 tokens/sec, default request cost 10 tokens, i.e. normally 20 reads/sec; the unauthenticated quota was **not established**, so do not promise the authenticated allowance to anonymous clients. Low technical risk relative to scrapers; use remains subject to API/data terms, including redistribution.

### Action Network: working multi-book game lines, automation restrictions

`/web/v1/books` and dated `/web/v1/scoreboard/{nfl,nba,nhl}` all returned **200**. NE @ CHI October 23: DK (`68`) CHI ML -155, spread -3, total 50.5; FD (`69`) ML -156; BetMGM (`75`) ML -160. [Joined NFL](odds_samples/action_nfl_joined.json), [book map](odds_samples/action_book_mapping.json). NBA/NHL future examples are in their joined samples.

**ID traps:** `15=Consensus`, `30=Open`; neither is a sportsbook. `76` was not returned in the book catalogue. Caesars ID `49` was not in this catalogue either; do not hard-code old guides' mappings. `/books` contains many jurisdiction-specific Caesars/theScore IDs, but presence in that catalogue does not prove odds exist in a requested scoreboard. Passing `bookIds=68,69,75,49` still returned the same broad NFL body, so filtering may be ignored or non-strict. Check actual `book_id` values and `type=game`; other rows are halves/quarters. No current Caesars/theScore quote confirmed. `/web/v1/props/nfl` returned **404**; no working prop API established.

Quota unknown. [Terms §2](https://www.actionnetwork.com/terms) restrict automated access; API `robots.txt` returned `Disallow: /`. **High permission risk: do not build a recurring production feed without appropriate authorization.** Reachability does not resolve this.

### OddsShark, Covers, VegasInsider, SportsbookReview

| Source and tested URL | Status / real observation | Coverage and verdict |
|---|---|---|
| `oddsshark.com/nfl/odds` | **200 after redirect to Covers** `/sport/football/nfl/odds#oddsshark` | Not an independent second feed |
| `covers.com/sports/nfl/odds` | **200 after canonical redirect**, ~3.42 MB HTML; date query yielded the same size | Book links/odds UI present, but no validated upcoming game quote extracted; no props feed demonstrated |
| `vegasinsider.com/nfl/odds/las-vegas/` | **200**, actual NE/CHI rows, NE +3 -118 / CHI -3 -102 under the DraftKings column; separate Open column +1.5 / -1.5 | Mainstream multi-book spreads and total/ML controls; HTML parser required; no complete player-prop API validated |
| `sportsbookreview.com/betting-odds/nfl-football/` | **200** with `__NEXT_DATA__`; build-specific JSON URL also **200** | Structured game rows with per-book opening/current lines; useful game-line candidate |
| `sportsbookreview.com/betting-odds/props/nfl/` | **200 HTML**, but page state lacked actual prop odds tables | Landing page success is not a validated prop feed |

[SBR real row](odds_samples/sbr_joined.json): NE @ CHI, October 23, event `380012`. BetMGM current CHI -2.5 (-130), while its DK row says CHI -1.5 (-110), materially different from direct DK/ESPN -3. **Suspected stale/inconsistent feed; do not call it confirmed current**, or substitute its opener for a fresh line. VegasInsider's [small extracted rows](odds_samples/vegasinsider.visible_excerpt.txt) are also saved.

For these four sites, no supported free developer quotas, SLA, or permission for systematic odds redistribution established. All carry high scraper/terms risk; HTML/CSS/build IDs change. SBR's `__NEXT_DATA__.props.pageProps.oddsTables[].oddsTableModel.gameRows` is easier than visual scraping, but freshness validation is mandatory. NBA/NHL routes exist conceptually; only NFL pages were live-tested here. Availability of props pages on a site does not prove a stable prop extraction endpoint.

## Reproducible curl / URL patterns

These are read-only calls. Sample IDs are real observed upcoming events, not evergreen constants; rediscover IDs as games roll off. `curl` used `--max-time 35 --compressed -L` and `User-Agent: Mozilla/5.0 (compatible; odds-research/1.0)`. Status should be logged separately from body, then validate nonempty priced markets and future start times.

```bash
# ESPN: use football/nfl, basketball/nba, hockey/nhl.
curl -sS -L --compressed --max-time 35 \
 'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261021'
curl -sS --compressed \
 'https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/events/401873010/competitions/401873010/odds?lang=en&region=us'
curl -sS --compressed \
 'https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event=401873010'

# DraftKings: NFL=88808, NBA=42648, NHL=42133.
curl -sS --compressed \
 'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/88808'
curl -sS --compressed \
 'https://sportsbook-nash.draftkings.com/api/sportscontent/dkusnj/v1/leagues/88808/categories/1000/subcategories/9524'

# FanDuel: public frontend config key supplied only through environment.
# FD_PUBLIC_KEY must be obtained from current public frontend configuration;
# no key value is included in this report or samples. CUSTOM nfl/nba/nhl tested.
curl -sS --compressed --get \
 'https://sbapi.nj.sportsbook.fanduel.com/api/content-managed-page' \
 --data-urlencode 'page=CUSTOM' --data-urlencode 'customPageId=nfl' \
 --data-urlencode 'pbHorizontal=false' --data-urlencode "_ak=${FD_PUBLIC_KEY:?}" \
 --data-urlencode 'timezone=America/New_York'
curl -sS --compressed --get \
 'https://sbapi.nj.sportsbook.fanduel.com/api/event-page' \
 --data-urlencode 'eventId=36190129' --data-urlencode 'tab=passing-props' \
 --data-urlencode "_ak=${FD_PUBLIC_KEY:?}"

# Bovada: replace football/nfl with basketball/nba or hockey/nhl.
curl -sS --compressed \
 'https://www.bovada.lv/services/sports/event/coupon/events/A/description/football/nfl?marketFilterId=all&preMatchOnly=true&lang=en'

# Pinnacle: NFL=889, NBA=487, NHL=1456; BOTH endpoints required.
curl -sS --compressed \
 'https://guest.api.arcadia.pinnacle.com/0.1/leagues/889/matchups'
curl -sS --compressed \
 'https://guest.api.arcadia.pinnacle.com/0.1/leagues/889/markets/straight'

# Dabble US, not .com.au. Discover IDs instead of guessing.
curl -sS --compressed 'https://api.dabble.com/competitions/active'
curl -sS --compressed \
 'https://api.dabble.com/frontend-api/competitions/7f7c2f8f-ff04-4e5a-a3c8-d503a523d9ad/sport-fixtures'
curl -sS --compressed \
 'https://api.dabble.com/frontend-api/sport-fixtures/details/01a14202-4a35-772e-a7cf-303134b3533b'

# Underdog: one large board request, then filter locally.
curl -sS --compressed --max-time 60 \
 'https://api.underdogfantasy.com/v1/over_under_lines'

# PrizePicks: TESTED FAILURE (403), included for reproducibility only.
curl -sS --compressed -w '\nHTTP %{http_code}\n' \
 'https://api.prizepicks.com/projections?league_id=7&per_page=250&single_stat=true&game_mode=pickem'

# Kalshi: documented public market data; paginate returned cursor.
curl -sS --compressed \
 'https://api.elections.kalshi.com/trade-api/v2/markets?status=open&limit=5&series_ticker=KXNBAGAME'
# /markets/{ticker}/orderbook was also tested successfully.

# Action: technically working; automated use restricted by terms.
curl -sS --compressed 'https://api.actionnetwork.com/web/v1/books'
curl -sS --compressed \
 'https://api.actionnetwork.com/web/v1/scoreboard/nfl?bookIds=68,69,75&date=20261022'

# SBR: extract current buildId from HTML; NEVER hard-code it indefinitely.
curl -sS --compressed \
 'https://www.sportsbookreview.com/betting-odds/nfl-football/'
# Tested build-specific pattern:
# /_next/data/{buildId}/betting-odds/nfl-football.json?league=nfl-football
```

## Open-source scraper assessment

Repositories were searched/read as endpoint references; **none was installed or run as an application**, and no embedded example was accepted as evidence of live success. Actual curl outcomes above take precedence over README claims. Open-source code licences do not grant licences to the source odds.

| Repository | Useful part | Audit verdict |
|---|---|---|
| [colemcph/dk-scraper](https://github.com/colemcph/dk-scraper) | Modern DK sportscontent, FanDuel CUSTOM request, relational normalization, ETag/cache handling | Best route-discovery reference; README's curl/DK rejection was not universal here: modern route worked |
| [nchemb/sports-odds-fetch](https://github.com/nchemb/sports-odds-fetch/blob/master/references/draftkings-endpoints.md) | DK category/filter query patterns | Its control-data pattern also returned 200 with passing props; direct category path is simpler |
| [DanielTomaro13/sportsdata-mcp](https://github.com/DanielTomaro13/sportsdata-mcp) | Dabble discovery/fixture/detail route schema | AU-focused, but adapting host to US yielded actual DFS boards here; don't copy AU-only/geoblock assumptions |
| [declanwalpole/sportsbook-odds-scraper](https://github.com/declanwalpole/sportsbook-odds-scraper) | Normalization across DK, BetMGM, Caesars, Bovada and others | Candidate adapter reference; those BetMGM/Caesars adapters were not independently run or verified |
| [vageeshadatta2000/Sportsbook-Odds-Scraper](https://github.com/vageeshadatta2000/Sportsbook-Odds-Scraper) | DK/FD/PrizePicks reconnaissance | Useful starting map; numerical quotas/claims that standard clients always fail are not authoritative |
| [nkgilley/sbrscrape](https://github.com/nkgilley/sbrscrape) | SBR structured-data parser, line/price separation | Inspect before reuse: [NFL date/week issue](https://github.com/nkgilley/sbrscrape/issues/6) illustrates date/schema drift |
| [flancast90/sportsbookreview-scraper](https://github.com/flancast90/sportsbookreview-scraper) | Historical NFL/NBA/NHL/MLB game datasets | Historical 2011–2021 focus; not evidence of current player-prop coverage |
| [ctrlaltdylan/bovadaAPI](https://github.com/ctrlaltdylan/bovadaAPI) | Older Bovada parser ideas | Legacy code includes account/betting functionality and Python-2-era syntax; use only read-only parsing concepts, prefer current coupon JSON |

## The Odds API: exact pricing, book keys, and credit budget

Official [live pricing page](https://the-odds-api.com/) verified through web browsing **and curl**:

| Plan | Monthly USD | Monthly credits |
|---|---:|---:|
| Starter | $0 | 500 |
| 20K | **$30** | **20,000** |
| 100K | $59 | 100,000 |
| 5M | $119 | 5,000,000 |
| 15M | $249 | 15,000,000 |

Free includes all market categories, including current player props, but only most books and no historical odds. Paid tiers add all books and history. **Caesars is paid-only**, so free cannot satisfy that book requirement regardless of credit conservation. Pricing-page HTML uses a strike-through for free historical access; do not misread it as included. [Official book coverage](https://the-odds-api.com/sports-odds-data/bookmaker-apis.html).

Book keys/regions for this task: `draftkings,fanduel,betmgm,bovada,williamhill_us` in `us`; `espnbet` in `us2` now represents **theScore Bet**; `pinnacle` in `eu`; `dabble_us_dfs,prizepicks,underdog` in `us_dfs`. These ten identifiers fit one named-book billing group. Book presence does not guarantee every prop is offered for every sport/event. DFS prices are indicative and require payout context. ESPN BET rebranded December 2025; [ESPN support confirms the transition](https://support.espn.com/hc/en-us/articles/43046430406036-What-happens-to-my-funds-within-ESPN-BET-after-this-transition-period).

[Official v4 billing](https://the-odds-api.com/liveapi/guides/v4/): current odds cost **markets × regions** per call; props use the **single-event odds endpoint**. All players in one requested market are included; this is not a per-player fee. `bookmakers` overrides `regions`; each started group of ten books counts as one region, even across geographic regions. Events discovery is quota-free; market discovery costs one credit. Read `x-requests-last`, `x-requests-used`, `x-requests-remaining`; budget billed returned markets rather than assuming each empty request is charged. Historical odds have different costs and are outside the estimates below.

[Market reference](https://the-odds-api.com/sports-odds-data/betting-markets.html): additional markets are per-event and described as updating at one-minute intervals. Six example NBA markets: `player_points,player_rebounds,player_assists,player_threes,player_points_rebounds_assists,player_steals`. NFL/NHL require their own valid keys; unavailable markets won't become available because six were requested. [Error docs](https://the-odds-api.com/liveapi/guides/v4/api-error-codes.html) currently state 30 API calls/sec; use backoff and stay below burst limits.

**Live API limitation:** this audit's unauthenticated NBA request returned **401 MISSING_KEY**, as expected. No account key was provided or searched for. Therefore **no current authenticated event sample, actual response-credit header, or complete book-by-prop matrix was tested**. The pricing and cost rules are verified official claims, not fabricated successful authenticated calls.

### Our monthly calculation (30 days, overlapping in-season workloads)

Assume six distinct requested prop markets **per game**, three snapshots of each game, one equivalent billing region, and NFL 16 games per seven days. This counts **three snapshots per game total**, not three every day for a week of lookahead.

| Sport | Games/month | Prop calculation | Credits/month |
|---|---:|---|---:|
| NBA | 10 × 30 = 300 | 300 × 6 × 3 | 5,400 |
| NHL | 8 × 30 = 240 | 240 × 6 × 3 | 4,320 |
| NFL | 16 × 30/7 ≈ 68.57 | 68.57 × 6 × 3 | ≈1,234 |
| **Props total** | **≈608.57** | **≈608.57 × 18** | **≈10,954** |
| All game lines, bulk by sport | 3 sports | 3 sports × 3 markets × 3 snapshots/day × 30 days | **810** |
| **Total if paying for everything** | | | **≈11,764** |

Rounding NFL to 69 actual monthly games gives **10,962 props + 810 lines = 11,772**. A 31-day month with the same average cadence gives roughly **12,157 total**. A 20K subscription therefore leaves substantial room for normal retries/discovery, but not unlimited extra snapshots.

| Request strategy | Props/month | With daily bulk game lines | Fits $30/20K? |
|---|---:|---:|---|
| `bookmakers=` ten requested books, one billing group | ≈10,954 | ≈11,764 | **Yes** |
| `regions=us,us2,eu,us_dfs`, four groups | ≈43,817 | ≈47,057 | **No; $59/100K** |
| Four regions, but all game lines covered free | ≈43,817 | same | **No** |
| Named books, all game lines covered free | ≈10,954 | same | **Yes** |
| Named books, six snapshots/game instead of three | ≈21,909 | ≈22,719 with three daily line snapshots | **No** |

**Important scheduling multiplier:** if each NFL game's board is polled three times daily for seven days, NFL alone becomes about **8,640 credits/month**, rather than 1,234. With the NBA/NHL baseline that is about **18,360 props / 19,170 with game lines**, leaving little of 20K. Refreshing all NBA/NHL future slates each day similarly multiplies costs. Plan around event lifecycle and a fixed per-game capture budget.

**Is $30 needed if the free sources cover the rest?**

- **No for a reduced free prototype:** direct sources already cover DK, FD, Bovada, Pinnacle, Dabble and Underdog; ESPN supplies convenient game context. Spend $0 if omission of PrizePicks/current Caesars/theScore quotes is acceptable.
- **Yes for full six-market, three-snapshot missing-book coverage at this workload:** even fetching only Caesars and PrizePicks through one named-book group still costs approximately **10,954 credits** if they have all six markets on every event. Dropping books within the same ten-book group does **not** reduce the market/event cost. Free game lines save only 810 credits compared with full collection.
- The **500-credit free tier** supports at most **83 six-market single-event snapshots**, about **27 games at three snapshots/game** (and cannot supply paid-only Caesars). With one prop market it covers 500 snapshots, still below ~1,826 event snapshots/month. For selectively selected PP-only events/markets, free can be useful; it does not meet the full requirement.
- If all ten books are needed, request them together through The Odds API for the same nominal one-group cost, and use free direct boards to validate destination thresholds and bridge outages. Reserve credits for missing or stale records rather than duplicating event calls per bookmaker.

```bash
# Documented keyed patterns; NOT successful authenticated tests in this audit.
# Set ODDS_API_KEY only in the process environment. Never log/save the expanded URL.
curl -sS --get 'https://api.the-odds-api.com/v4/sports/basketball_nba/events' \
 --data-urlencode "apiKey=${ODDS_API_KEY:?}"

# EVENT_ID comes from events discovery; it is NOT an ESPN/DK event ID.
curl -sS --get \
 "https://api.the-odds-api.com/v4/sports/basketball_nba/events/${EVENT_ID:?}/odds" \
 --data-urlencode "apiKey=${ODDS_API_KEY:?}" \
 --data-urlencode 'bookmakers=draftkings,fanduel,betmgm,williamhill_us,espnbet,pinnacle,bovada,dabble_us_dfs,prizepicks,underdog' \
 --data-urlencode 'markets=player_points,player_rebounds,player_assists,player_threes,player_points_rebounds_assists,player_steals' \
 --data-urlencode 'oddsFormat=american' --data-urlencode 'includeMultipliers=true'

# Bulk game lines for an entire sport; substitute NFL/NHL sport keys as appropriate.
curl -sS --get 'https://api.the-odds-api.com/v4/sports/basketball_nba/odds' \
 --data-urlencode "apiKey=${ODDS_API_KEY:?}" \
 --data-urlencode 'bookmakers=draftkings,fanduel,betmgm,williamhill_us,espnbet,pinnacle,bovada' \
 --data-urlencode 'markets=h2h,spreads,totals' --data-urlencode 'oddsFormat=american'
```

## Collection policy suggested by these findings

Use a per-source adapter and archive `captured_at`, provider timestamp/cache age, source event/market/selection IDs, start time, sport, jurisdiction, player, stat, period, exact threshold/operator, side, price, and status. Preserve original labels so over/under, ladders and combos can be audited. De-duplicate same-book observations from ESPN, aggregators and the book itself; they are not independent consensus votes.

For uncontracted endpoints, **no tested/public quota should be invented**: this audit used isolated requests, not a sustained-load experiment. A starting engineering cadence of three captures/game and sequential requests with backoff is a proposed policy, not evidence of operator permission or safe unlimited access. Respect cache TTLs, stop on blocks, and monitor nonempty coverage and quote timestamps. For a supported recurring production feed across all books, prefer the licensed API route and verify its storage/display/redistribution terms for this application.

Remaining uncertainties: sustained uptime, source latency to the executable app, full six-market availability across all books/sports, actual paid API responses, current Caesars/theScore direct adapters, and every operator's applicable state-specific data licence. This research establishes what actually answered here and preserves failures; it does not claim these unanswered questions were tested.
