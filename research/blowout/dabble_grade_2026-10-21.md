# Blaine’s real Dabble entries · 2026-10-21

As of 2026-10-22T02:08:32.436370+00:00. This is a snapshot; non-final games remain pending.

- The two real:dabble / blaine_slip entries come from commit b35ccc3192065df2c37591f96cb242a60675f971: 32 entry legs, with overlapping picks counted per entry.
- ESPN summary endpoints fetched through existing recorder.http.Client with robots, pacing and 403/429 handling. Existing HTTP backoff state was copied read-only into an in-memory database. No engine/UI code or application database was written.
- Only completed=true and STATUS_FINAL are graded. Non-final actuals, minutes, final margins and flags remain null. Missing final player/stat stays pending, with no inferred zero or DNP settlement.
- Miss margin = actual minus line, for hits as well as misses. Negative favors under. Threes use made field goals. Game final margin is absolute score difference; signed home-minus-away is also in JSON. Blowout means absolute final margin >=15.
- Minutes cut: starter <28 minutes OR actual at least 20% AND 5 minutes below mean of the last 10 available prior regular-season appearances. Baselines use local ESPN boxes deduplicated by event ID and exclude the target date; per-game inputs are in JSON. History may span offseason/roster changes and is not a contemporaneous projection. Daily prediction snapshot has no minutes projection. A minutes flag does not establish blowout causation.
- Both entries are Hedge slips. Status is pending while games remain unfinished; partial-hit payout table is unknown, so a missed leg does not establish an entry loss. No payout inferred.

| Entry | Stake | Hit | Miss | Pending | Status |
|---|---:|---:|---:|---:|---|
| 01a16098-93fb-774d-9b1a-2411686a38e1 | $5.00 | 3 | 1 | 12 | pending |
| 01a160a5-7d7f-77a7-9ee9-d8b8ee7242b2 | $3.30 | 3 | 2 | 11 | pending |

Final games: ATL 132–ORL 125 (margin 7); MIL 116–WAS 128 (margin 12). Neither meets the blowout threshold.

## Entry 01a16098-93fb-774d-9b1a-2411686a38e1

| # | Player | Stat | Line | Side | Actual | Hit/miss | Actual − line | Min | Game | Final margin | Blowout | Minutes cut |
|---:|---|---|---:|---|---:|---|---:|---:|---|---:|---|---|
| 1 | Kel'el Ware | rebounds | 8.5 | under | 3.0 | hit | -5.5 | 14.0 | MIL@WAS | 12.0 | no | yes |
| 2 | Kyle Kuzma | threes | 1.5 | under | 1.0 | hit | -0.5 | 27.0 | MIL@WAS | 12.0 | no | yes |
| 3 | Bilal Coulibaly | threes | 1.5 | under | 1.0 | hit | -0.5 | 29.0 | MIL@WAS | 12.0 | no | no |
| 4 | Aaron Wiggins | threes | 1.5 | under | 3.0 | miss | 1.5 | 32.0 | ATL@ORL | 7.0 | no | no |
| 5 | Jamal Shead | threes | 1.5 | under | — | pending | — | — | CHI@TOR | — | — | — |
| 6 | Davion Mitchell | threes | 1.5 | under | — | pending | — | — | MIN@MIA | — | — | — |
| 7 | Tim Hardaway Jr. | threes | 2.5 | under | — | pending | — | — | MIN@MIA | — | — | — |
| 8 | Dennis Schroder | assists | 6.5 | under | — | pending | — | — | CHA@BKN | — | — | — |
| 9 | Keyonte George | assists | 7.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 10 | Ty Jerome | threes | 3.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 11 | Jaylen Wells | rebounds | 3.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 12 | Zaccharie Risacher | threes | 1.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 13 | Kyrie Irving | assists | 5.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 14 | Jabari Smith Jr. | threes | 2.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 15 | Khaman Maluach | points_rebounds | 16.5 | under | — | pending | — | — | PHO@POR | — | — | — |
| 16 | Draymond Green | threes | 1.5 | under | — | pending | — | — | GS@LAL | — | — | — |

Hedge partial-hit payout table unknown; do not infer entry loss from a missed leg. Entry remains pending while games are unfinished.

## Entry 01a160a5-7d7f-77a7-9ee9-d8b8ee7242b2

| # | Player | Stat | Line | Side | Actual | Hit/miss | Actual − line | Min | Game | Final margin | Blowout | Minutes cut |
|---:|---|---|---:|---|---:|---|---:|---:|---|---:|---|---|
| 1 | Kel'el Ware | rebounds | 8.5 | under | 3.0 | hit | -5.5 | 14.0 | MIL@WAS | 12.0 | no | yes |
| 2 | Kyle Kuzma | threes | 1.5 | under | 1.0 | hit | -0.5 | 27.0 | MIL@WAS | 12.0 | no | yes |
| 3 | Bilal Coulibaly | threes | 1.5 | under | 1.0 | hit | -0.5 | 29.0 | MIL@WAS | 12.0 | no | no |
| 4 | Aaron Wiggins | threes | 1.5 | under | 3.0 | miss | 1.5 | 32.0 | ATL@ORL | 7.0 | no | no |
| 5 | CJ McCollum | threes | 2.5 | under | 4.0 | miss | 1.5 | 25.0 | ATL@ORL | 7.0 | no | yes |
| 6 | Davion Mitchell | threes | 1.5 | under | — | pending | — | — | MIN@MIA | — | — | — |
| 7 | Tim Hardaway Jr. | threes | 2.5 | under | — | pending | — | — | MIN@MIA | — | — | — |
| 8 | Dennis Schroder | assists | 6.5 | under | — | pending | — | — | CHA@BKN | — | — | — |
| 9 | Keyonte George | rebounds | 4.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 10 | Ty Jerome | threes | 3.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 11 | Jaylen Wells | rebounds | 3.5 | under | — | pending | — | — | UTA@MEM | — | — | — |
| 12 | Zaccharie Risacher | threes | 1.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 13 | Kyrie Irving | assists | 5.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 14 | Jabari Smith Jr. | threes | 2.5 | under | — | pending | — | — | DAL@HOU | — | — | — |
| 15 | Khaman Maluach | points_rebounds | 16.5 | under | — | pending | — | — | PHO@POR | — | — | — |
| 16 | Draymond Green | threes | 1.5 | under | — | pending | — | — | GS@LAL | — | — | — |

Hedge partial-hit payout table unknown; do not infer entry loss from a missed leg. Entry remains pending while games are unfinished.

## Minutes context

- Kel'el Ware: 14 min; starter=False; last-10 available mean 19.7 min (2026-03-25 through 2026-04-12); cut=True: at least 20% and 5 minutes below last-10 available mean.
- Kyle Kuzma: 27 min; starter=True; last-10 available mean 23.1 min (2026-03-12 through 2026-04-11); cut=True: starter below 28 minutes.
- Bilal Coulibaly: 29 min; starter=True; last-10 available mean 24.8 min (2026-03-16 through 2026-04-10); cut=False: no threshold triggered.
- Aaron Wiggins: 32 min; starter=False; last-10 available mean 15.7 min (2026-03-21 through 2026-04-13); cut=False: no threshold triggered.
- CJ McCollum: 25 min; starter=True; last-10 available mean 30.1 min (2026-03-23 through 2026-04-10); cut=True: starter below 28 minutes.

Kel’el Ware recorded six fouls in 14 minutes; low minutes cannot be attributed to a blowout (final margin 12).

## ESPN sources

- [401909091: In Progress](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909091) — fetched 2026-10-22T02:05:53.289949+00:00; 4:28 - 4th Quarter.
- [401909092: Scheduled](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909092) — fetched 2026-10-22T02:05:55.941368+00:00; Wed, October 21st at 10:00 PM EDT.
- [401909834: Final](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909834) — fetched 2026-10-22T02:05:57.366691+00:00; Final.
- [401909835: Final](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909835) — fetched 2026-10-22T02:05:59.310033+00:00; Final.
- [401909836: In Progress](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909836) — fetched 2026-10-22T02:06:01.298411+00:00; 3:22 - 4th Quarter.
- [401909837: In Progress](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909837) — fetched 2026-10-22T02:06:03.298185+00:00; 5:32 - 4th Quarter.
- [401909838: In Progress](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909838) — fetched 2026-10-22T02:06:05.299404+00:00; 11:08 - 4th Quarter.
- [401909840: In Progress](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909840) — fetched 2026-10-22T02:06:07.299378+00:00; 8:54 - 3rd Quarter.
- [401909841: Scheduled](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909841) — fetched 2026-10-22T02:06:09.315480+00:00; Wed, October 21st at 10:00 PM EDT.
