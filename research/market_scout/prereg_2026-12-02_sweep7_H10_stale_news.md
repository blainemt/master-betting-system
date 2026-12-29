# Prereg — Sweep 7: H10 stale Kalshi player-prop quotes after injury news (NBA/NHL "Out")

**Frozen:** Wednesday, December 2, 2026, ~2:10 AM PT (America/Los_Angeles), before any quote path around a news time or any settlement has been looked at. Seen so far: table schemas and row counts only.

## Data
- Copy of `data/edge_watch/news_watch.db` (copied 2026-12-02 ~2:05 AM PT to `/workspace/scratch/market_scout_2026-12-02/nw.db`; live file untouched). Tables: `news` (ESPN injury items, `first_seen` = first poll that saw the item, polls ~every 17 min), `quote` (Kalshi yes/no bid/ask, a row only when the quote changes; poll ~1,100 markets each ~17 min), `poll`. Range Nov 14 – Dec 2 2026 UTC.
- Settlement: public Kalshi API `GET /trade-api/v2/markets` (result / settlement value). No orders, no auth.

## Events
- News items with status = 'Out' (NBA and NHL), `first_seen` > 2026-11-14T20:00Z (excludes the start-up dump), first item per player per calendar day.
- Affected markets: player-prop series (KXNBAPTS/REB/AST/3PT/PRA, KXNHLGOAL/PTS) whose subtitle player name (text before ':', case/punctuation-normalized) equals the news player, whose event-ticker game date (ET) is the first such date ≥ the ET date of `first_seen` and ≤ that date + 1 day, and that have ≥ 1 quote before `first_seen`.

## Measures (descriptive)
- **M0 Kalshi-led:** share of affected markets whose last pre-news quote already had yes_ask ≤ 0.03 (Kalshi priced the news before ESPN showed it).
- **M1 stale lag:** for markets with pre-news yes_bid ≥ 0.03, time from `first_seen` to the first quote with yes_bid < 0.03 (or no further quote = never repriced in the capture).

## Tradable rule S (primary)
At the first Kalshi poll at or after `first_seen`, take the market's current quote (last quote row with fetched_at ≤ that poll). If yes_bid ≥ 0.03, buy NO at no_ask (if no_ask is null/≥ 0.99 skip). 1 contract per market. Payoff = NO settlement value (1 if result 'no'; DNP settled at a fair value is scored at that value, per Kalshi combo/market rules). Fee: Kalshi taker fee ceil(0.07·C·P·(1−P)) to the cent, scored at C = 1 (worst case) and C = 100 (per-contract).
- **Primary stat:** ROI after fee of S, pooled, with a player-event bootstrap (2,000 reps, seed 20261202). Also by sport and by family. Report n markets and n player-events.
- **Confirmation bar:** high = ≥ 100 player-events, 95% CI > 0, same sign in both chronological halves; medium = ≥ 40 player-events and CI > 0; else low.
- **Known limits (stated before scoring):** 17-min polls (true fill time is 0–17 min after the ESPN item); asks only, no depth; ESPN timing is not the first public source; an "Out" that is later reversed is kept (that is the real risk).

No changes after outcomes are viewed except as dated addenda labeled post-hoc.
