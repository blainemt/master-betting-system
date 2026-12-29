# TENNIS_HEAVYFAV_PREREG: Addendum 1 (clarification only)

**Dated:** Wed Dec 9 2026, ~6:15 PM PT. **Author:** Edge Scout. The frozen prereg (commit ea1c17de6) is not edited.

## 1. Settlement wording in prereg section 3
Section 3 says scalar settlement "covers walkovers, retirements before completion and cancellations". Per Kalshi `rules_secondary`, as checked by Kalshi Market Scout on Dec 9 (research/market_scout/sweep21_tennis_depth_2026-12-09.md, section 4):
- A retirement, default or disqualification after the first point resolves YES/NO to the official winner. It is scored normally, so a favourite who retires mid-match counts as a loss.
- A walkover or cancellation before the first point settles at $0.50 (ITF) or "a fair price" (Challenger). Such a leg has a non-yes/no result.

The scoring rule is unchanged: `tennis_heavyfav_logger.py` excludes only legs whose result is not yes/no, so it already follows the market rules. Retirement risk stays inside the test.

## 2. Execution notes from sweep 21 (descriptive, no verdict)
- Depth (one prospective snapshot, Dec 9 6:02 PM PT, n 19 pre-start events, mostly ITF women): median $238 at the favourite's YES ask, $394 counting the underdog-NO route. $100 filled at the ask on 14 of 19. $1,000 slipped a median 0.52c (CI 0.27 to 1.30c). 4 of 19 were thin ITF women's books with under $30 at the ask.
- Prints within an hour of T-6h on the 11 logged legs: 8 of 11 had favourite-side volume at or below the logged ask, with a median of 11 contracts. On BROISH about 1,202 contracts traded at 0.95, 1c above the logged 0.94, 16 minutes after the snapshot. The candle-close ask is not a guaranteed fill.
- Combos: no tennis combo quotes are logged anywhere, so there is no maker-cut estimate. At about +1.6% of price, a combo cut above about 1.016 would erase the retrospective edge. Single-market buys at the ask are the vehicle assumed for E14.
- Execution depth does not change scoring, which stays at the candle ask plus fee as frozen.
