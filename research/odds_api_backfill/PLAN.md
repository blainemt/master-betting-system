# Credit allocation plan (5M credits / month)

Verified live on 2026-12-26 (response headers `x-requests-last`):

| Endpoint | Cost |
|---|---|
| `/v4/sports` | 0 |
| `/v4/historical/sports/{sport}/events` | 1 (0 if empty) |
| `/v4/historical/sports/{sport}/odds` (h2h,spreads,totals; regions us,eu) | 60 = 10 x 3 markets x 2 regions |
| `/v4/historical/sports/{sport}/events/{id}/odds` | 10 x unique markets RETURNED x regions (us = 1). NBA close with 10 markets = 100; markets not offered are free |
| event odds for an event not yet listed at that time | 404 EVENT_NOT_FOUND, cost 0 |

Historical featured odds go back to 2020-06-06 (5-minute snapshots since Sept 2022). Additional markets (props, alternates) go back to 2023-05-03.

## Existing coverage (read-only inspection)

- `data/odds_hist.db` (Oct 21 2026 pull, regions=us only, so no Pinnacle): sampled player props only.
  NBA points/rebounds/assists/threes, 1,297 events, 2023-10 to 2026-04. NFL reception yds/receptions/rush yds, 561 events, 2023-09 to 2026-01.
  NHL points/shots on goal, 389 events, 2023-10 to 2026-10. No game lines, no alt ladders, no NCAAB/NCAAF/MLB, nothing after mid-October 2026 for NBA/NFL.
- `data/game_lines.db`: DraftKings via ESPN captures for the current season (NBA/NHL/NFL/CBB) plus nflverse NFL closes back to 1999. No multi-book or Pinnacle history.

## Phases

| Phase | Scope | Snapshots | Budget cap |
|---|---|---|---|
| 1 | Dec 15-26 2026 PT, NBA/NFL/NHL/NCAAB/NCAAF | game lines open + T-60 + close (us+eu); close props + ladders + alts; opening props for NBA/NFL/NHL | 250,000 |
| 2 | 2024-25, 2025-26 and 2026-27 to Dec 14 for NBA/NHL/NFL/NCAAB/NCAAF; MLB 2024, 2025, 2026 | game lines open + close (+T-60 for football), us+eu; alt spreads/totals at close | 1,000,000 |
| 3 | Prop ladders + close props: NBA/NHL/NFL 2025-26 + 2026-27 to Dec 14; MLB 2026 | close props + ladders + alts | 1,150,000 |

Harvester ceiling `--max-spend 2400000`, and a hard floor `--floor 1500000` on API remaining. That leaves at least 1.5M credits
(and in practice about 2.6M) of the monthly 5M for live sharp capture and follow-up pulls.

Measured Phase 1 cost per event (Dec 20 PT chunk): NBA about 300, NFL about 260, NHL about 225, NCAAB about 100 including its share of game snapshots.
Phase 1 for 12 days is expected to land around 100k-200k credits.
