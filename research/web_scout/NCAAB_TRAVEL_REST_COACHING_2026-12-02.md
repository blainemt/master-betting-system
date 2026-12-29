# NCAAB travel, rest and coaching sources (2026-12-02, Web Research Scout)

Scope: sources our NCAAB model can use now. The model (research/cbb/REPORT.md) has no rest, travel or coach-change inputs; it carries ratings at 40% + 40% x returning-minute share and tempo at 65%. Everything below is a lead with a preregistered test, not a result. Nothing was run on our data. Hold-out for every test is 2026-27 only.

## Logged hypotheses (research/scout/FINDINGS.md, hypotheses.jsonl)
| id | angle | claim in one line | source quality |
|---|---|---|---|
| scout-2026-12-02-144 | rest | Team with 2+ days off vs opponent that played yesterday covers more than 52.4% (third-party site: 55.9% on unseen seasons 2024-25 on) | Third-party website, 1 of 21 rules passed (selection risk). Page read. |
| scout-2026-12-02-145 | travel | Eastbound time-zone crossings and >150 miles from home lower win odds; the market may already price it | Winthrop 2014 article read (numbers verified in text); Allegheny 2025 undergraduate thesis read (null on miles) |
| scout-2026-12-02-146 | coaching | New head coach resets tempo; our 65% carry-over ignores it | KenPom blog read; Three-Man-Weave read (hindsight-selected record, not evidence of edge) |
| scout-2026-12-02-147 | coaching/roster | Continuity effect may be shrinking; refit carry-over by season | Pitts & Evans abstract (Crossref); Miyakawa post read; his tables not visible |
| scout-2026-12-02-148 | rest/calendar | Holiday-break empty buildings and long layoffs | Practitioner blog, no data; unverified |

## Verified at the source (what I actually read)
- College Hoops Lab trends page https://www.apexgrades.app/cbb/systems : fit on 2020-21 to 2023-24, judged on 2024-25 onward; rested vs 1-day-rest opponent "holds up" 266-231 (53.5%) then 180-142 (55.9%); home/road team with 3+ more days of rest, both teams on 1 day of rest (under), neutral-site rules all "no edge". Lines from FanDuel or best available.
- Winthrop Intelligence PDF (Clay, Bro, Clay, Feb 17 2014): east odds ratio .861 (p .019), west .937 (p .257), 150+ miles .664, elevation/temperature not significant; 1985/86 to 2010/11 tournaments; authors suggest the east effect reflects daytime tips.
- Allegheny thesis PDF (Williams, Apr 28 2025): 327 NCAA tournament games 2008-09 to 2012-13, regression of score differential on travel differences with the spread as a control; no statistical evidence on miles; one totals model weakly significant for time zones.
- KenPom "Change of pace" (Jan 19 2016): tempo preseason model from head coach's history (up to 5 seasons), new coaches regressed to D-I average, average error ~1.7 possessions.
- Three-Man-Weave "New Coach, New Pace" (Dec 6 2018): coach-change tempo movers 34-18-1 overs and 19-28 unders, selected after the fact.
- Pitts & Evans, Managerial and Decision Economics (Sep 6 2026) abstract via Crossref API.
- Miyakawa, EvanMiya blog, May 1 2026.
- arXiv 2009.06750 abstract (NBA timeouts: regression to the mean) and Benz NESSIS 2019 (via search result text).

## Not verified / unusable
- Clay & Clay 2014 (IJPAS) player-rotation paper: only the first sentence of the abstract was readable. Any claim that deeper rotations help is unverified.
- Bang the Over article (rest, exam breaks): practitioner text, no numbers.
- Crown Wagers short-rest article: gives a test recipe only, no results.
- Sleep 1997 NBA travel/rest abstract: read via a search result, not the journal page.
- Search-engine synthesis lines (for example "33.6%", "13.9%") were checked against the Winthrop PDF text; other synthesis claims were not used.

## Free data and APIs: what we have and what to join
| need | source | status |
|---|---|---|
| Schedule, start time, neutral flag, venue city/state, attendance | data/cbb/schedule_2023..2027.parquet (ESPN/hoopR) | On disk. Venue city/state present for all rows; attendance >0 for about 94-95% of games in 2025-26. |
| Scores, tempo, possessions | data/cbb/games.parquet, player_box, participation | On disk. |
| Closing spread/total | data/cbb/closing_lines.parquet | 2024: 5,445 games; 2025: 5,763; 2026: 5,748; 2027: 1,396 so far. Retrospective ESPN-provider closes. |
| Head coach per team-season | ESPN core API `.../seasons/{yr}/teams/{teamId}/coaches` then `.../seasons/{yr}/coaches/{id}` | Tested 2026-12-02 for Duke 2027 and 2026: returns a coach id (Jon Scheyer 31709). The `experience` field returned 0, so don't use it. Not bulk-pulled. |
| Coach history | Sports-Reference CBB (`/cbb/coaches/`, school-season pages list "Coach:") | Plain GET returned 200 with content; rate limit applies (keep under ~20 requests/min). Not bulk-pulled. |
| City coordinates | US Census 2023 Gazetteer places file (www2.census.gov/geo/docs/maps-data/data/gazetteer/2023_Gazetteer/2023_Gaz_place_national.zip) | Download tested 200; has INTPTLAT/INTPTLONG. Need a manual map for a few neutral venues and a time-zone lookup. |
| Barttorvik | barttorvik.com | Plain fetch returns a JavaScript "Verifying Browser" page; not scrapable without a browser. Use only through a sanctioned path. |
| KenPom | kenpom.com | Paid API; not used. |

Joins needed: ESPN team id + season for coach ids; home-venue city per team (mode of home games) for distance; the schedule game_id to closing_lines.game_id and features.parquet for model margin.

## Heavy work
A Codex queue entry was appended to research/codex_manager/CODEX_WORK_QUEUE.md for building the rest, travel and coach-change features and scoring 144-147. No bets, RFQs or live files touched.
