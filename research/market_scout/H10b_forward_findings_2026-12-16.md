# H10b forward scoring: buy a scratched player's prop after "Out" news (scored Wed Dec 16 2026, ~9:58 AM PT)

Prereg: `prereg_2026-12-02_H10b_forward_dnp_ask.md` (frozen Dec 2, 8:00 AM PT). Script: `h10b_forward_score.py`. Raw rows: `H10b_forward_results_2026-12-16.json`. Data: a fresh sqlite-backup copy of data/edge_watch/news_watch.db (source opened mode=ro, copy deleted after), news first_seen after 2026-12-02T16:00Z through 2026-12-16T17:51Z; settlement from public Kalshi GET /markets.

## Result
- 471 'Out' items, 67 player-events with NBA/NHL prop markets, 579 markets with a pre-news quote.
- Qualifying under Rule Y or N: **16 markets across 4 player-events** (Y 4, N 12). All 16 settled.
- **Pooled ROI after fee: -25.2% at C=1, -24.5% at C=100. Player-event bootstrap 95% CI [-37.9%, -16.0%]** (2,000 reps, seed 20261216).
- Confidence: **low** (4 player-events, bar for medium is 40). No positive edge. Verdict: **H10b rejected as a trading rule; do not use.**

## Why it lost (every triggered leg)
- Tyrese Haliburton, Dec 7 MIA@IND (6 markets, news 01:14Z = mid-game): the "Out" was an in-game exit, not a scratch. He had already played, so the props settled yes/no, not DNP scalar. Pre-news mid was a stale pregame mid; the "cheap" asks were the market correctly pricing his partial stat line. 2 of 6 won (3PT 6+ YES at 0.24 and AST 6+ NO at 0.83), 4 lost. Net -1.04 on 3.07 cost.
- Klay Thompson, same game, REB 2+ YES at 0.05: same in-game exit, lost.
- Draymond Green, Dec 10 DEN@GSW (8 markets, news 03:20Z, after tip): settled scalar at or near the post-news price, so buying 1-5c "inside" the pre-news mid still lost the fee plus spread on every one (-0.01 to -0.18 each).
- De'Anthony Melton, same game, 3PT 3+ YES at 0.26, scalar 0.28: scratch, about break-even after fee.
- Root cause: the only times ask+fee sat 1c inside the pre-news mid were (a) in-game injury exits, where the pre-news mid is stale and the post-news price is right, and (b) post-tip scratches that settle scalar near the post-news price. The sweep-7 "DNP settles near the pre-news mid" pattern did not repeat forward.
- Fix to test (not adopted): none worth testing. A pregame-only filter (news before scheduled tip) would have left 0 qualifying events, which is the same "untestable" answer as the Dec 2-3 count checks. Closing this line of research.

## Data note
news_watch.db prop quotes exist every day Dec 2-13 and resumed Dec 16; there are no prop quote rows on Dec 14-15 (capture gap). The earlier "quote capture stalled since Dec 6" warning is out of date: capture came back by Dec 7.
