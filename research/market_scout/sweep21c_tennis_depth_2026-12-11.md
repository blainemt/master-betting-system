# Sweep 21c: tennis heavy-favourite depth, third prospective snapshot (Dec 11 2026, ~1:50 AM PT)

Kalshi Market Scout, data supply for Edge Scout E14 (research/edge_scout/new_markets/TENNIS_HEAVYFAV_PREREG.md). Descriptive only, no outcomes used, no verdict. Public read-only GETs; no orders, no RFQs. Same scripts as sweeps 21/21b, unchanged. Timed overnight to fill the thin 3-9h (around T-6h) window.

Files: sweep21c_tennis_depth_2026-12-11.json (analyzer output, all rows), sweep21c_tennis_book_snapshot_2026-12-11.json.gz (raw books).

## Result
- Scanned 82 open events (0 errors). Heavy favourite (book mid >= 0.90): 6; pre-start 4; passed the 0.05 spread cap: **n = 3**, all ITF women.
- All 3: median ask 0.91, spread 0.02, best-ask size $356, $1,363 within 1c, all-in at ask 0.916 (fee 0.6c). $25/$100 fill with zero slippage 3/3; $500 slip 0.3c; $1,000 slip 0.7c.
- By time to start: <3h n=1 ($440 best ask, $657 within 1c, $1k slip 1.5c); 3-9h n=2 ($340 best ask, $1,475 within 1c, $500 slip 0.3c, $1k slip 0.7c).

## Read
- 3-9h window is now n=3 across sweeps 21b+21c (was n=1). Overnight ITF women books are roughly 20x thinner than the daytime Challenger/ITF books in 21b, but $25-$100 still fills at the ask with no slippage in every snapshot so far.
- Confidence: medium that $25-$100 E14 tickets fill at the posted ask at any horizon checked; low that $500+ fills under 0.5c slip overnight (n=3).
- Still no tie to the logged T-6h legs. Retirement/walkover rule flag from sweep 21 section 4 still stands.
