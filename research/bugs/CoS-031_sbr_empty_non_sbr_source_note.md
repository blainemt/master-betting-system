# CoS-031: paper-only note on the empty SBR odds capture (Bugs, Wed Dec 16 2026 ~7:05 AM PT)

Scope, from Chief of Staff relaying Grok Bot's decision: check whether an odds source already on the box, other than SBR, covers Dec 14-16 for the exp270 (CBB) and exp280 (NBA) forward tests. No capture code and no frozen exp270/exp280 scripts were changed. No region spoofing and no route around the California geolocation. Nothing was restarted.

## What the tags need
Both specs tag each game by how far apart the sportsbooks' full-game totals are. They use the latest capture taken 0-3h before tip, and need **at least 4 distinct sportsbooks** with a non-null total. AGREE means the range is <= 0.5, and SPLIT means the range is >= 1.0. A source with only one or two books can't produce this tag, whatever its coverage.

## SBR state
- The last SBR captures with games were on Dec 11 at 9:57 PM PT: exp270 had 20/17/100 games for Dec 10/11/12, and exp280 had 13/1/8.
- There are no SBR captures at all between Dec 11 9:57 PM PT and Dec 15 9:59 PM PT.
- Every capture from Dec 15 9:59 PM PT through Dec 16 5:54 AM PT returned HTTP 200 with `games: []`, for the Dec 14, 15, 16 and 17 pages, in both exp270 and exp280. exp271 refs are empty too (148 bytes).
- So Dec 14 and Dec 15 have no usable pre-tip SBR tag. Dec 16 stays untagged unless SBR starts returning books again before tonight's tips.

## Other odds sources on the box, checked read-only
| Source | Books per game | Dec 14-16 coverage | Usable for the AGREE/SPLIT tag? |
|---|---|---|---|
| data/game_lines.db (ESPN game-line capture) | DraftKings only | CBB totals: 11 events Dec 14, 35 Dec 15, 44 Dec 16. NBA totals: 11 Dec 14, 2 Dec 15, 13 Dec 16 | No, 1 book |
| data/raw/gap_capture/cbb_game_lines.sqlite3 | DraftKings only | CBB totals Dec 14-16 present | No, 1 book |
| data/raw/gap_capture/game_lines.sqlite3 | DraftKings only | NBA totals only through Dec 14 (1 event) | No, 1 book, and no Dec 15-16 |
| data/_guardian_close_capture/{nba,ncaab} | DraftKings only (`book: DraftKings`) | Dec 14 has 7 rows each; NBA Dec 15 is empty, ncaab Dec 15 has 3 | No, 1 book |
| Raw ESPN summary payloads (data/raw/game_lines_capture, cbb_game_lines_capture) | `pickcenter` lists DraftKings only: 381 of 389 sampled Dec 14-16 payloads, 0 with more than one provider | same as game_lines | No, 1 book |
| data/snapshots.db line_snapshot | Bovada, Dabble, ESPN odds, FanDuel, Kalshi, Pinnacle, Underdog | last fetched Nov 26-27; recorder down | No, stale |
| data/odds_hist.db | multi-book props | latest NBA Apr 12 2026, NHL Oct 21 2026; no CBB | No, stale |
| research/strategy_lab/exp267_data SBR totals/spreads | multi-book SBR | Dec 1-9 only | No, wrong dates |
| Kalshi ladders (recorder quotes, kalshi_ladder_snapshot) | Kalshi exchange only | n/a | No, it's the market being tested, not sportsbook totals |

## Conclusion
No odds source already on the box, other than SBR, has 4 or more sportsbooks' totals for Dec 14-16. The only book lines on the box for those dates are DraftKings via ESPN, which is a single book. Under the current specs, the exp270 and exp280 forward games for Dec 14-15 stay UNTAGGED, and Dec 16 will too unless SBR recovers. Per the decision, those forward tests stay unscored for these dates.

Not proposed, and would need a spec decision by Strategy Lab or Grok Bot: redefining the tag around a single book, or adding a new multi-book capture. Either one changes the frozen experiment definition, which is outside this note.
