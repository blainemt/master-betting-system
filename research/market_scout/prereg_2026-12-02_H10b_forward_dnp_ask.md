# Prereg — H10b (forward): does buying a scratched player's prop after "Out" news ever clear spread + fee?

**Frozen:** Wednesday, December 2, 2026, ~8:00 AM PT (America/Los_Angeles). Forward test only: scores news items first seen **after 2026-12-02T16:00:00Z** (8:00 AM PT). Nothing after that time has been looked at. Origin: sweep 7 (`sweep7_H10_findings_2026-12-02.md`) saw DNP props settle `scalar` at roughly the pre-news mid (median +1.5¢), about 3¢ above the post-news mid. That observation is in-sample and post-hoc, so this file freezes a fresh forward rule; sweep-7 data are NOT reused for scoring.

## Data
- A fresh read-only copy of `data/edge_watch/news_watch.db` taken at scoring time (live file untouched), same tables and same event/market definitions as `prereg_2026-12-02_sweep7_H10_stale_news.md` (ESPN status 'Out', NBA + NHL, player-prop series KXNBAPTS/REB/AST/3PT/PRA, KXNHLGOAL/PTS, name match, game date rule, first item per player per calendar day), restricted to `first_seen` > 2026-12-02T16:00Z.
- Settlement: public Kalshi `GET /trade-api/v2/markets` (result, settlement value). No orders, no auth.

## Rules (one contract per market; entry = first Kalshi poll at or after `first_seen`, quote = last quote row at or before that poll)
- m0 = mid of the last pre-news quote (yes_bid/yes_ask, both present). fee(P) = ceil_to_cent(0.07·P·(1−P)) at C = 1; also report C = 100.
- **Rule Y:** buy YES at yes_ask if yes_ask + fee(yes_ask) ≤ m0 − 0.01.
- **Rule N:** buy NO at no_ask if no_ask + fee(no_ask) ≤ (1 − m0) − 0.01.
- Payoff = settlement value of the side bought (scalar DNP settlement scored at its value; yes/no at 1/0). A later-reversed "Out" stays in (real risk).
- Skip null asks, asks ≥ 0.99 or ≤ 0.01.

## Stats and bar
- Primary: pooled ROI after fee of Y ∪ N, player-event bootstrap (2,000 reps, seed 20261216). Also Y and N separately, and the count of markets that qualify at all (the expected answer is "almost none", given 2–4¢ prop spreads).
- **high** = ≥ 100 player-events, 95% CI > 0, same sign in both chronological halves; **medium** = ≥ 40 player-events and CI > 0; else **low**. Positive edge is claimed only at medium or high.
- Scoring date: first run on or after **Wednesday, December 16, 2026 PT**, or earlier once ≥ 40 qualifying player-events exist (count-only check allowed, no ROI viewed before then).

## Known limits
~17-min polls (true fill 0–17 min after the ESPN item); asks only, no depth; ESPN is not the first public source.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.

## Count-only check (Wednesday, December 2, 2026, ~11:55 PM PT; no ROI or settlement viewed)
- Read-only backup of news_watch.db: 51 'Out' items after 8 AM PT Dec 2, 13 player-events with prop markets, and 212 markets with quotes.
- **0 markets and 0 player-events qualify** under Rule Y or Rule N. Even right after "Out" news, the ask plus the fee never sits 1¢ inside the pre-news mid.
- Scoring date stays Dec 16. Early result: the rule almost never triggers, as the prereg expected.

## Count-only check #2 (Thursday, December 3, 2026, ~8:05 PM PT; no ROI or settlement viewed)
- Fresh read-only backup of news_watch.db (sqlite backup API, source opened mode=ro): 71 'Out' items after 8 AM PT Dec 2, 19 player-events with prop markets, 230 markets with quotes.
- **Still 0 markets and 0 player-events qualify** under Rule Y or Rule N. Scoring date stays Dec 16; the rule looks like it will be untestable (n≈0) rather than negative.


## Scored (Wednesday, December 16, 2026, ~9:58 AM PT)
16 markets / 4 player-events qualified; ROI after fee -25.2% (C=1), 95% CI [-37.9%, -16.0%], low confidence. Rejected. See `H10b_forward_findings_2026-12-16.md`.

