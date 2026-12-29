# Sweep 21: shadow-logger book-lead study — v2 analyzer and IS night-1 check (Dec 9 2026)

Prereg: research/line_movement/shadow_logger/PREREG.md (Dec 8) plus addendum prereg_2026-12-09_sweep21_shadow_booklead_addendum.md (written before any OOS night). In-sample only. No P&L claim.

## What I found
- The v1 stub reported 3 IS events on Dec 8, all -5.0c after fees. Two of them were the same game counted twice (both team tickers). v1 also missed DraftKings rows (abbreviated team names) and would have mixed in FanDuel's tagged non-NBA rows such as "Brooklyn Nets (HORROR)".
- v2 with fixed linkage: **1 tradeable IS event on Dec 8** (KXNHLGAME-26DEC08COLSTL, DraftKings moved 1.5 pts; the Kalshi entry was 0.52 and the exit 0.51, for -5.0c net after two fees). Skips: no book move of 1.5 pts or more in ±15 min 12, too few Kalshi quotes 5, duplicate windows 6, no book quotes 1, no entry or exit 1.
- **Dec 8 is a partial night.** The logger started at about 3:47 PM PT, so the 4 PM PT tips got only about 16 minutes of Kalshi capture. That caused all 5 thin-Kalshi skips. Night 1 can't measure the yield.
- **The fee hurdle is large.** A round trip at about 50c costs 2c in fees (1c each way, rounded up) plus the spread. A 1.5-pt book move barely covers that even if Kalshi lags fully. The Dec 8 E3 result (Pinnacle-ref net -1.1c IS, -1.6c OOS, CIs below 0) points the same way.

## Confidence
None yet. n=1, in-sample.

## Next (owner: Kalshi Market Scout)
- After Dec 10, re-run v2 on IS nights 2-3 (Dec 9-10, full nights). If the yield is under about 4.3 team-linked events per night, the OOS bar (n >= 30 over Dec 15-21) can't be met. In that case, before Dec 15, extend Kalshi polling for window games back to the window start (now T-3h only) and add spreads and totals as linked markets. Record that in a second addendum before OOS starts.
- The final OOS score runs once, after Dec 21.
