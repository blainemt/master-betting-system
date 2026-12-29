# Sweep 21b: tennis heavy-favourite depth, second prospective snapshot (Dec 10 2026, ~9:55 AM PT)

Kalshi Market Scout, data supply for Edge Scout E14 (research/edge_scout/new_markets/TENNIS_HEAVYFAV_PREREG.md). Descriptive only, no outcomes used, no verdict. Public read-only GETs; no orders, no RFQs. Same scripts as sweep 21, unchanged: `sweep21_tennis_depth_snapshot.py` then `sweep21_tennis_depth_analyze.py`.

Files: `sweep21b_tennis_depth_2026-12-10.json` (analyzer output, all rows), `sweep21b_tennis_book_snapshot_2026-12-10.json.gz` (raw books).

## Result
- Scanned 91 open events (0 errors). Heavy favourite (book mid >= 0.90): 15; pre-start 10; passed 0.05 spread cap: **n = 9** (ATP Challenger 3, ITF men 3, ITF women 3).
- All 9: median best-ask size $7,143; median $ within 1c of the ask $29,582; median all-in at ask (incl. fee) 0.972; median fee 0.2c; slippage at $25/$100/$500 = 0 (median); $500 fillable in 9/9.
- By time to start: <3h n=7 (median best-ask $17,655, within-1c $36,252); 3-9h n=1 ($652 best ask, $745 within 1c); 9-24h n=1 ($4.55 best ask, $526 within 1c, $500 slip 1.0c).

## Read
- Combined with Dec 9 (n=19, mostly 9-24h out, median best ask $394, $500 slip 0.05c), depth is not the constraint for E14 at sizes up to $500 at any horizon checked; it grows sharply inside 3h of start. A $1k ticket 9-24h out can cost about 1.5c slippage (n=1, low confidence).
- Still no tie to the 11 logged T-6h legs and only n=1 in the 3-9h window. Confidence: medium that $25-$100 tickets fill at the posted ask with no slippage; low for anything about T-6h specifically.
- Retirement rule flag from sweep 21 section 4 still stands (retirement after first point = normal loss for the favourite; walkover = $0.50 or fair price).
