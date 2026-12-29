# Exp 154 / IDEA-208 — FROZEN forward spec: did the maker tax change after Nov 28? (paper, receipts only)
Frozen Dec 2 2026 ~11:15 PM PT by Strategy Lab. Exploratory spec, not the formal prereg registry. Paper only: no RFQ, no order, no network.
Do not edit; a change is a new spec with a new SHA-256. The scorer `exp154_idea208_scorer.py` is frozen with this spec (hashes in exp154_idea208_SHA256.txt).

## What is scored
Receipts = rows of data/real_kalshi_combos.jsonl with numeric `filled_pct_of_posted` and `posted_mult`, `ts_pt` date >= 2026-12-03 (PT), ordered by `ts_pt`.
Book = the 550 non-barred real fills with every leg ask (exp147_ticket_legs.json, nights 2025-11-26..2026-11-30, 199 days).
Curves (frozen, from Exp 153): BOOK_LL = min(1, exp(1.3599 - 0.3173 ln posted)); BOOK_PW = piecewise points
ln posted [2.278, 4.074, 5.195, 6.405, 7.384, 9.091] -> PCT [.8752, .8236, .7793, .6545, .3554, .0635], flat beyond the end bins.

## Tests
1. Frequency: among the FIRST 20 new receipts with posted >= 100, the share with filled_pct_of_posted > BOOK_LL(posted). Needs >= 14 of 20. BOOK_PW share is printed beside it (not scored).
2. Regime flag at 500x+: on posted >= 1000 (real ~500x+), fit ln PCT = a + b ln posted + c flag over the book plus all receipts dated >= 2026-11-30
   (Nov 28-29 barred, removed), flag = date >= 2026-11-30, stratified day-cluster bootstrap B = 2000, seed 208. Needs c CI lower > 0 AND at least 6 NEW receipts
   (>= Dec 3) at posted >= 1000 on at least 2 distinct new days. Dec 2 is in-sample and does not count toward the minimum. Fewer = TOO THIN, which is not a pass.
PASS = test 1 AND test 2. Everything else is NO PASS / INCOMPLETE / TOO THIN. Every output prints n_days (< 14 = IDEA-56 TOO SHORT).

## In-sample numbers at freeze (Exp 154; scorer dry-run only, no look)
Flag coefficient on ln PCT (negative = maker takes more):
- Additive, Nov 29+ (includes 13 barred Nov 29 receipts, show-only): -0.026 [-0.294, +0.119] (day-cluster); ratio .975 [.745, 1.126].
- Additive, Nov 30+ with Nov 29 removed: -0.089 [-0.485, +0.019]; ratio .915 [.615, 1.019].
- At 500x+ (posted >= 1081 / 1819 / 2631, interaction model, Nov 30+): +0.151 / +0.226 / +0.279, every CI includes 0 (e.g. [-0.036, +0.539] at 1081).
- Subset posted >= 1000, Nov 29+: +0.157 [-0.005, +0.305] (17 receipts, 2 days). Same, Nov 30+ only: +0.082 [-0.053, +0.223] (6 receipts, 1 day).
So nothing is above 0 yet. The 500x+ signal rests on 6 Dec 2 tickets (4 above BOOK_LL, 5 above BOOK_PW) and one barred day.
Caveat the spec cannot remove: the two largest Dec 2 tickets filled WORSE than the book (LLa 2,559.5 posted at .1395 vs BOOK_LL .323; Va 3,907.97 at .1968 vs .2824), while four near 1,228-1,334 posted filled .509-.554 vs .397-.408. Forced-attempt tickets are all high-payout, so the receipts are a different sample from the book.
