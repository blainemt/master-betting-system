# NCAAB injury/availability source test — Nov 30, 2026

Tested with Firecrawl the evening of Monday Nov 30, 2026 (America/Los_Angeles). Monday's D-I games were already final. The live slate is Tuesday Dec 1 (65 scheduled D-I games; first tips 8:00 AM PT, featured games include Florida State @ Tennessee 4:00 PM PT, Northern Iowa @ Kansas 5:00 PM PT, Texas @ Louisville 6:00 PM PT, Duke @ Florida 6:30 PM PT, Oregon @ UCLA 7:00 PM PT).

Credit check before the first scrape: 51,751 remaining (plan 100,000; floor 15,000). After this pass, including a 2-credit live run of `ncaab_injury_scrape.py`, remaining was about 51,724. This pass used roughly 27 Firecrawl credits (searches, basic scrapes, stealth retries, and the prototype run). No live daemons, live DBs, or bets were touched.

Daily-pull estimate for the prototype (Action Network + Tip-Off Status injury-notes): **2 credits** (1 basic scrape each). That is well under a few hundred. Optional extra game pages or beat-writer articles would add about 1 credit per URL; even 50 game pages would stay under 100 credits.

## What works (use these)

### 1. Action Network — best league-wide structured IR
- URL: https://www.actionnetwork.com/ncaab/injury-report
- Firecrawl basic, 1 credit, usable structured data: player, team, pos, status, injury/update text, date.
- Live prototype pull Nov 30, 9:15 PM PT: 99 rows (82 out, 15 questionable, 1 probable, 1 doubtful).
- Freshness: several Tuesday statuses dated Nov 30, including Florida G **Boogie Fland** questionable (shoulder) vs Duke and Kansas G **Tyran Stokes** doubtful (leg) vs Northern Iowa. Earlier the same evening, the page's `__NEXT_DATA__` JSON had 101 rows with UTC timestamps through 2026-12-01T04:27:01Z (8:27 PM PT Nov 30). The live script parse used the markdown table (date column like "Nov 30"), which collapsed `out` / `out_for_season` and missed 2 rows vs that JSON snapshot. The script now requests full HTML (`onlyMainContent: false`) so a later run can read `__NEXT_DATA__` when present.
- Reliability: high for a free aggregated board; statuses are short ("out with foot") and `is_starter` / `is_key_player` were all false in the JSON snapshot, so do not treat those flags as meaningful yet.

### 2. Tip-Off Status — best notes + official-report tracker
- URLs: https://tipoffstatus.com/ (schedule), https://tipoffstatus.com/injury-notes/ (unofficial notes tables), https://tipoffstatus.com/changes/ (change log), and per-game pages such as https://tipoffstatus.com/games/2026-12-01-duke-at-florida/
- Firecrawl basic, 1 credit. The injury-notes page returned 100 structured unofficial rows (player, team, pos, status, note, source name, source date, game). Homepage markdown can truncate later games; prefer `/injury-notes/` or HTML.
- Site stamp: "Last updated Nov 30, 9:10 PM PT." Auto-updates every 15 minutes on game days. It also tracks official conference availability reports (the homepage said 12 players were on official reports at that snapshot) and flags that **non-conference games usually have no official report**.
- Notes are written in their own words and cite a dated source (Alligator, Through The Phog, syracuse.com, UNC/UCLA athletics, RotoWire/Rothstein, Action Network, Covers, etc.).
- Reliability: high for cited unofficial notes; can lag same-day beat downgrades. Example: Action Network listed Stokes doubtful vs Northern Iowa on Nov 30, and a FansOfKU post quoted Bill Self saying Stokes likely won't play because of a bone bruise, but the Tip-Off Kansas game page and injury-notes list only Melvin Council (out, broken fifth metatarsal) and do not yet list Stokes as doubtful.

Prototype: `research/scout/ncaab_injury_scrape.py` pulls those two sources into `research/scout/ncaab_injury_sample.jsonl` (199 rows from the Nov 30, 9:15 PM PT run). Fields: team, player, status, note, source, fetched_at, plus pos, updated_at, url, game.

## Tuesday Dec 1 examples (verified from fetched pages)

- Florida G Boogie Fland, questionable (shoulder) vs Duke. Action Network (Nov 30); Tip-Off Status citing The Independent Florida Alligator (2026-11-30); Florida athletics pregame by Chris Harry (Nov 30) calls Fland's status "an on-going question" after missed games.
- Kansas G Tyran Stokes, doubtful (leg) vs Northern Iowa. Action Network only (Nov 30). Not on Tip-Off's current unofficial list for that game.
- Kansas G Melvin Council, out (broken foot / fifth metatarsal), back around Big 12 play. Action Network (updated Nov 9, less specific); Tip-Off citing Ericka Brockish, Through The Phog (2026-11-25).
- Texas G Mikey Lewis, out (foot surgery, no season debut yet). Both sources; Tip-Off cites RotoWire / Jon Rothstein (2026-11-26).
- Florida State F Shon Abaev, out indefinitely (lower leg, surgery). Both sources; Tip-Off cites the Tallahassee Democrat via Palm Beach Post (2026-11-27).
- Florida athletics HTML (Chris Harry, Nov 30): "CJ Ingram has returned to full-contact work after missing two months with a back injury. He'll suit up Tuesday, but will not play." Firecrawl's markdown of that article included the Fland paragraph but truncated before the Ingram sentence. Ingram was not on the Action Network or Tip-Off lists in this pull.

## Other sources tested

| Source | URL | Firecrawl result | Freshness | Credits | Reliability |
| --- | --- | --- | --- | --- | --- |
| RotoWire CBB injury report | https://www.rotowire.com/cbasketball/injury-report.php | Search index showed a teaser table (player / team / injury / "Game Time Decision") with Est. Return locked as "Subscribers Only." Live scrape, basic and stealth (wait 8s), stopped on a CookieYes consent wall; no table in the markdown. Full report is login-gated. | Teaser names (e.g. Jaylen Carey, Missouri; Marcus Vaughns, Arizona State) matched other sources. | Search 2; scrapes 1 each | Partial teaser only without a login or a cookie-accept interact session |
| RotoWire CBB injury news | https://www.rotowire.com/cbasketball/news.php?view=injuries | Search index had dated free news (player, team, status, reason, date) through Nov 27. Live basic and stealth scrapes hit the same cookie wall. Lineup URLs (`/lineups.php`, `/daily-lineups.php`) 404. | News in the index was 3 days stale vs Action Network's Nov 30 updates. | 1 per scrape | Useful if the cookie wall is cleared; not usable from a plain scrape tonight |
| CBS Sports injuries | https://www.cbssports.com/college-basketball/injuries/ | HTTP 200, title "Injury Report and Status 2026-27." Basic and stealth (wait 10s) returned only a JS shell (`player_injuries_by_team`, `media/spln/collegebasketball/reg/free/injury`) and no player rows. | n/a | 1 each | Not usable via Firecrawl tonight |
| Yahoo injuries | https://sports.yahoo.com/college-basketball/injuries/ | Basic: title "NCAAB Injury Report" but only a scoreboard widget (Rider @ UConn final), no injury rows. Stealth: "Sorry, page not found." | n/a | 1 each | Not a working IR |
| Covers NCAAB injuries | https://www.covers.com/sport/basketball/ncaab/injuries | Basic scrape returned real tables (player, POS, status like "Doubtful - Lower Leg (Fri, Nov 27)", a sentence note, team injury counts). Markdown stopped early in the alphabet (Abilene Christian through Arkansas). A second scrape with wait 15s and HTML still did not yield a full D-I dump in the returned document. | Dates in the A-section went through Nov 27. | 1 each | Structured and useful, but Firecrawl output was truncated; Tip-Off already cites Covers for some rows |
| 247Sports injuries | https://247sports.com/Season/2026-Basketball/Injuries/ | HTTP 200, but basic and stealth both returned a "Client Challenge" bot wall, no roster data. | n/a | 1 each | Blocked |
| ESPN injuries HTML | https://www.espn.com/mens-college-basketball/injuries (and `/college-basketball/injuries`) | HTTP 404. The site API `.../mens-college-basketball/injuries` returns 200 with an empty `injuries` array (season labeled 2026-27). | Empty | 0 (curl) | No league-wide ESPN IR for NCAAB |
| ESPN team / game pages | Florida team page; Duke @ Florida game `401906775` | Firecrawl basic, 1 credit each, 200. Schedule, odds, projected context — no injury module. Game summaries also lack an `injuries` key. | n/a | 1 each | Not an IR; still fine for scores/news |
| ESPN news HTML | `/mens-college-basketball/news` | HTTP 404. The news API works and was mostly recaps, not pregame availability. | Recaps | 0 (curl) | Weak as a firehose |
| VSiN | https://vsin.com/college-basketball/ ; `/injuries/ncaab` redirected to odds | Firecrawl of the CBB page: picks/best bets, plus injury-report links for NFL, CFB, NBA, NHL — **no NCAAB IR link**. | n/a | 1 | No CBB injury report |
| Sports Reference | https://www.sports-reference.com/cbb/schools/kansas/men/2027.html | Firecrawl 200, 1 credit. Team history/stats, no injury section. | n/a | 1 | Not an IR (box-score DNPs would be a separate build) |
| StatSharp IR | https://www.statsharp.com/ncaab/ncaa-basketball-player-injury-report/ | HTTP 200 redirected to a login/subscribe page. | n/a | 0 (curl) | Paywalled |
| Florida athletics | https://floridagators.com/sports/mens-basketball and Chris Harry pregame https://floridagators.com/news/2026/11/30/mens-basketball-florida-vs-duke-stuff-dec-1-2026 | Team page: schedule and a link to the Nov 30 pregame (8h ago), no IR table. Pregame article: Firecrawl 1 credit, 200, included Fland's shoulder status; full HTML also has the CJ Ingram "suit up but will not play" line, which the markdown truncated. Projected starters listed did **not** include Fland. | Same day (Nov 30) | 1 each | High for that one team, not a league feed |
| SEC official reports | https://www.secsports.com/mbbreports | HTTP 200, title "SEC Student-Athlete Availability Report: Men's Basketball." Curl HTML is a JS shell with no player names. Tip-Off links here and notes official reports are usually absent for non-conference games (Duke @ Florida is tagged that way). `/mens-basketball` 404. | Unverified (no rows in static HTML) | 0 (curl only) | Official when it hydrates; not confirmed in this pass |
| Conference / athletics in general | KU, Florida team sites exist (200) | Not scraped as a full conference set. No single free official league-wide CBB IR. | — | — | Use per-game athletics notes as a supplement |
| Beat writers | Search + Tip-Off citations; KU Facebook post quoting Self on Stokes; Alligator; Through The Phog; Syracuse.com; Rothstein via RotoWire | Firecrawl search found corroboration, not a single scrapeable league feed. X via Firecrawl is expensive (30 credits) and was not used. | Same-day for Stokes/Fland | Search 2 | Best as citations already gathered by Tip-Off, plus targeted article scrapes (1 credit each) |

## Notes for the next build
- Do not treat a 404 or login wall as the end of the search: alternative URLs and Firecrawl search often still surface data (RotoWire teaser and news in the search index; ESPN's empty injuries API vs the 404 HTML page; Tip-Off as a free replacement for paywalled or JS-heavy boards).
- Stealth did not get past RotoWire's cookie wall, CBS's JS shell, or 247's bot challenge in this test (and still billed 1 credit each). An interact session to click "Accept All" on RotoWire, or a longer CBS hydration, was not tried.
- Official conference IRs are sparse in November/early December because most games are still non-conference. Unofficial boards (Action Network, Tip-Off) are the practical pregame feed until league play.
- Public %, books, and these injury flags are model inputs only. No bets were placed from this pass.
