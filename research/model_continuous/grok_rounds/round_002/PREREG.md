# Grok round 002 PREREG — is the high-ask shortfall just the buy-side spread? (follow-up to round 001, counterargument 3)

Written 2026-12-09 ~10:30 PM PT by Grok. Paper only. EXPOSED: the hit-vs-ask shortfall by ask band for these same legs was already computed in round_001 (post hoc), so this is exposed_n only; held-out OOS = 0; nothing can be promoted.
Not opened: round 450 sealed capture, Nov 29 live tickets. No DB access.

## Question
Round 001 found legs priced at ask 0.90-0.95 hit about 7-8 points below their ask. The ask is the price a taker pays; if the book is wide, the fair price is closer to the mid. Does the shortfall survive when compared with the mid, on legs with a tight book?

## Data (frozen)
`research/forward_tracker/log.jsonl` (streamed read-only): per leg the last pre-tip snapshot, tip dates 2026-12-03 .. 2026-12-09 PT, sports ncaab (moneyline/spread/total) and nhl player_points, fields ask and bid of the exact side. Results: `research/forward_tracker/results.jsonl` (read-only cache of Kalshi finalized yes/no) for Dec 3-8 and `../grok_dec09_scoring/dec09_results.json` for Dec 9. Void/scalar and unfinalized dropped.
Tight-book set T: 0.90 <= ask <= 0.95, bid present, ask - bid <= 0.05. Wide-book set W: same ask range, 0.05 < ask - bid <= 0.30. Mid = (ask + bid) / 2.

## Quantities (game-clustered bootstrap over (date, game), 5,000 draws, seed 20261209)
A1: mean(y - ask) and mean(y - mid) on T (primary) and on W; counts of legs and games.
A2: Brier of p_ask=ask vs p_mid=mid vs model p on T (negative difference = first better), diff CIs.
A3: same A1 by market/side groups with >= 40 legs.

## Decision rules
- "Shortfall is not a spread artifact" if on T the CI of mean(y - mid) is entirely below 0.
- "Shortfall is a spread artifact" if on T the CI of mean(y - mid) includes 0.
- No policy change recommended from this round; informs the round 001 held-out test only.

## Counterarguments to be led in the report
Exposed; 7 dates; tracker rows are selected; the last pre-tip snapshot is not the placement-time quote; bid on a high-ask contract is thin and noisy; clustering by game understates same-date shocks.
