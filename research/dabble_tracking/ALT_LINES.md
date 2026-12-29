# Dabble app sides and alternate lines — Nov 25, 2026

At 11:23 AM PT we refreshed the public `api.dabble.com/competitions/active` and `frontend-api/competitions/{id}/sport-fixtures` boards. Full market objects, both selections and both prices for the four MIA @ PHI double-double markets are in [four_players_board.json](ops/mainlines_fix_2026-11-25/four_players_board.json). All are 0.5 lines. The screenshot information below is from Blaine's description; its capture time is unknown.

| Player | App Less / More | Public Less / More decimal price | Public side flags on both |
|---|---|---|---|
| Bam Adebayo | 0.6x shield / 1.4x | 1.62 / 2.63 | displayed, not scratched, prices present |
| Davion Mitchell | 0.4x shield / 1.6x | 1.44 / 3.31 | displayed, not scratched, prices present |
| Jabari Walker | hidden / 2.5x | 1.10 / 11.19 | displayed, not scratched, prices present |
| Jaylen Brown | hidden / 2.2x | 1.17 / 7.17 | displayed, not scratched, prices present |

Every market is `status=open`, `isDisplayed=true`, `isDfsAllowed=true`; all eight selection objects have `isDisplayed=true`, `isScratched=false`, with a linked price and no selection status or other suspension/availability field. Thus the public flags **do not distinguish the app-hidden sides**; there is no identified app hidden/offered field. No `multiplier`, `boost`, `shield`, `payout`, `alternate`, or `alt-line` key was found in the recursive scan of the fixture responses. The public decimal `price` is a sportsbook reference, not the app multiplier. The screenshot's multipliers are direct user-reported observations, not a mapping from decimal price. The capture time is unknown, so they do not establish current availability.

The 11:11 AM scan found one distinct line per player-stat group on the public board: NBA 872, NHL 682, NFL 518, CFB 449 allowed-stat groups and zero multi-line groups. These endpoints did not expose the app ladder then; another endpoint may. Parsing retains separate lines if they appear, but a side must separately pass the app evidence gate and have a defensible probability. One-sided lines are excluded where no such probability is available.

A leg now needs a recent exact player, league, start, stat, line and side observation from an app screenshot or verified app API in `DABBLE_APP_OFFERS`, plus the public board checks, model gap, injury and pregame checks. Observations older than 15 minutes, future, missing, hidden or contradictory fail closed. Public display flags alone are never treated as app confirmation. The source-file schema is documented in `app_offers.py`; no observed app data was invented or written. App multipliers may be recorded from the verified observation, with shield below 1x; the multiplier product alone is not a total payout without the app's base payout and rules.
