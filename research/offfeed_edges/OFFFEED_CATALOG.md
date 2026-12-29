# Off-feed data catalog — what books/feeds don't track (or all copy wrong), ranked (Nov 25 2026)
Why this matters (book_evolution adoption law): books price what cheap feeds carry. Edges survive in (a) data no feed carries, (b) data every book gets late or wrong together, (c) recording artifacts. Kalshi is a market of makers who mostly copy the same feeds, so the same blind spots apply there.
Cost = Firecrawl credits (free APIs cost 0). Priority = (expected edge × how often it fires × how testable) ÷ cost.

| # | Source / signal | Off-feed type | Sports | How we get it | Cost | Fires | Testable on Kalshi? | Status / priority |
|---|---|---|---|---|---|---|---|---|
| 1 | Forecast wind/gusts/precip at kickoff (24 h, 6 h, 2 h leads) | Feed doesn't carry; books adjust only part-way (NFL09: windy games close 1.1 pts lower but score 3.4 fewer) | NFL, NCAAF | Open-Meteo + NWS (free), every ~5 min loop | 0 | ~2–5 NFL + ~15 CFB games/week in late season | Yes: KXNFLTOTAL / KXNCAAFTOTAL ladders | **BUILT** (W1/W1e/W1m, forward from Nov 25) + W1h archived-forecast backtest |
| 2 | Stadium wind attenuation / roof state | Structural, not in feeds; new Highmark (BUF 2026) cuts in-bowl wind to ~1/3 | NFL, NCAAF | Firecrawl (architect interviews, Wikipedia roof lists) | ~10 | every windy game | Yes (W1a2/W1e2) | **BUILT** (attenuation table; extend to CFB bowls w/ open ends) |
| 3 | Arena scorekeeper generosity (assists, blocks, rebounds) | Recording artifact, no feed tags it | NBA | Free NBA play-by-play | 0 | every game | Yes: KXNBAAST/BLK (REB control) | **BUILT** (S1 index validated OOS; forward S1L/S1P) |
| 4 | NHL arena scorer bias (shots on goal, hits, blocks) | Recording artifact (hockeyviz.com scorer-bias work; edgehalla says hit inflation faded) | NHL | Free NHL API play-by-play | 0 | every game | Yes if Kalshi lists NHL SOG props; else Dabble/Underdog SOG | **NEXT** (lane: build like S1) |
| 5 | Injury/OUT news → teammate props before the price moves | Shared-feed lag (everyone waits for the same wire) | NBA (then NFL inactives, NHL) | Recorder's news_event (read-only) + our 5-min Kalshi poller | 0 | ~5–20 OUT flips/day in season | Yes: KXNBAPTS/REB/AST | **BUILT** (N1b paper signals + 30-min CLV) |
| 6 | NHL starting-goalie confirmations (morning skate) | Late-released info; books/Kalshi copy the same confirmation | NHL | Firecrawl DailyFaceoff hourly 7 AM–4 PM PT | ~10/day | every NHL game | Yes: KXNHLGAME / KXNHLTOTAL | **COLLECTING** (fc_daily.py); test N1c in lane |
| 7 | NBA referee assignments (posted ~9 AM ET) | Late-released; crew whistle index failed OOS (QO3), but FT-rate → points props untested | NBA | Firecrawl official.nba.com daily | ~1/day | every game | Yes: player points/FT-heavy props | **COLLECTING**; lane tests crew → FT attempts → points props |
| 8 | NFL practice participation (DNP/limited, Wed–Fri) | Partly in feeds; beat-reporter detail (walk-through vs real) isn't | NFL | Firecrawl RotoWire practice reports + beat-writer search | ~1–5/day | weekly | Yes: NFL player props, game totals | **COLLECTING**; lane: Fri-DNP→Sunday-inactive base rates vs Kalshi prices |
| 9 | NFL inactives (90 min pre-kick) | Shared-feed timing | NFL | ESPN/NFL.com (free) + recorder news | 0 | weekly | Yes | LANE (same design as N1b) |
| 10 | MLB pitcher scratches / lineup cards | Shared-feed timing | MLB (spring) | free MLB API | 0 | daily in season | Yes (KXMLB…) | PARKED until MLB returns |
| 11 | Travel disruption (flight delays, late arrivals, weather-diverted charters) | Not in any feed | NBA, NHL | FlightAware-style public pages via Firecrawl; team beat posts | ~5–20/day | rare | Weak (few cases) | IDEA: catalog cases first, test only if ≥50/season |
| 12 | Altitude after short rest (DEN/UTA) | Public; tested QO-null | NBA, NHL | free | 0 | – | – | DROPPED (priced; QO null) |
| 13 | Ice/arena conditions (warm months, outdoor games) | Public-ish; QO-null for warm-ice months | NHL | free + Firecrawl for outdoor games | ~2 | rare | Yes for outdoor games | LOW |
| 14 | College outdoor weather (wind/rain/snow) | Same as #1 but thinner markets, slower books | NCAAF, CBB n/a | same pipeline | 0 | many games | Yes | **BUILT** (W1 includes NCAAF, separate test) |
| 15 | Podcast / press-conference hints (minutes limits, "he'll play through it") | Text not in feeds; existing fc_signals_nba lane collects transcripts | NBA, NFL | Firecrawl YouTube transcript scrapes (1 credit each) | ~20–100/day | daily | Yes (props) | EXISTING lane fc_signals_* (F1–F6); feed N1b-style tests from their timestamps |

## What "shared feed errors" look like in our own data (N1a, descriptive)
The recorder's quote captures run on fixed slots (about hourly), so they can't time price moves to the minute. In those captures, most props on the affected games had not changed by the next capture after an injury-status flip (books moved on only 10–38% of NBA prop pairs; median ~1–1.5 h to the next changed quote). Kalshi was barely captured there (10 capture times, NHL only). That's why we added our own 5-minute Kalshi poller (N1b) — the real latency test runs forward.

## Hidden AI-agent instructions
None found on any page pulled for this work (fc_common.check_hidden ran on every page; nothing logged under offfeed_edges in research/firecrawl_sources/HIDDEN_INSTRUCTIONS.md).
