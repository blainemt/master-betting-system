# Sweep 7 findings — H10 stale player-prop quotes after ESPN "Out" news

**Written:** Wednesday, December 2, 2026, ~2:40 AM PT. Prereg: `prereg_2026-12-02_sweep7_H10_stale_news.md` (frozen ~2:10 AM PT, before paths/settlements). Script: `sweep7_H10_stale.py`; per-market output: `sweep7_H10_results.json`. Data: copy of `data/edge_watch/news_watch.db` (Nov 14 – Dec 2 2026 UTC) + public Kalshi market settlements. No orders.

**Scoring bug fixed before reading results (not a rule change):** the first run dropped markets that settled `scalar`; the prereg already said DNP settlements are scored at their value, so the scorer was fixed to pay NO = 1 − settlement value and re-run.

## Result — no edge; rule S loses after fees. Confidence: HIGH (negative).
- 175 Out player-events matched to 1,858 prop markets; rule S eligible: **1,659 markets / 131 player-events**.
- **Rule S (buy NO at first poll after the ESPN Out item): ROI −7.8% (1-contract fee), −7.1% (100-contract fee); 95% CI [−9.6%, −6.3%]; halves −7.5% / −8.2%.** Negative in every series (NBA PTS −9.0%, REB −7.9%, AST −6.3%, 3PT −6.1%, PRA −11.1%; NHL GOAL −5.2%, PTS −9.3%).
- **M0:** only 60/1,858 (3%) were already ≤3¢ before ESPN showed the news.
- **M1:** of 1,676 markets still ≥3¢ bid at the news, only 50 ever repriced below 3¢ in the capture (median lag 64 min); 1,626 never did. Quotes do go stale — but it does not matter, see below.

## Why: Kalshi settles DNP props at a fair value ≈ the pre-news mid
- 1,563 of 1,659 scored markets (119 events) settled **`scalar`**, not yes/no. Settlement value minus the last pre-news mid: **median +1.5¢, mean +0.8¢**; minus the mid when rule S would trade: median +3.0¢.
- So an Out player's prop is effectively frozen at its pre-news price. Buying either side after the news pays the spread plus fee for no information value. Stale quotes after injury news are **not** a free roll.
- Combo implication (fits the Help Center rule already in sweep 1): a DNP leg multiplies the payout by about its own pre-news price. A 0.90 leg on a scratched player cuts the ticket to ~0.90×, not to zero and not void-and-reprice.

## Limits
17-min polls; asks only (no depth); ESPN is not the first public source; some events are news posted during/after the game (e.g. Gafford Nov 14), kept as prereg'd. The 96 non-scalar markets (players who played) are too few to read (ROI −2.0%, CI [−35%, +20%]).

## Open / next
- H10b (post-hoc idea, needs its own forward prereg): sv sits ~3¢ above the post-news mid — check whether YES at the ask ever clears spread + fee. Expect no, given typical prop spreads.
- Still pending: H9b after Dec 8 PT; H4/H7/H8 NCAAB interim after Dec 7 PT, ROI after Dec 14 PT.
