# E3 pre-registration (written 2026-12-08 15:23 PST before any lag/edge numbers were computed)
- Split: IN-SAMPLE (IS) = book-move events with t_post (UTC) before 2026-12-01T00:00Z (Oct 21 - Nov 30); OUT-OF-SAMPLE (OOS) = 2026-12-01T00:00Z onward (through Dec 8). Fixed now; no threshold tuning on OOS.
- Book sharp move: same book/event/player/market/line, consecutive coherent over/under pairs, |delta no-vig p_over| >= 3pp (primary; 5pp sensitivity). Reference book for verdict: Pinnacle. FanDuel/Bovada reported as secondary.
- Kalshi caught up: first Kalshi snapshot after the book move with yes-mid change in the same direction and >= 50% of the book's delta, baseline = last Kalshi snapshot <= book t_pre.
- Edge: book post-move no-vig fair prob of the side minus Kalshi ask of that side minus Kalshi taker fee ceil(0.07*C*P*(1-P)*100)/100 per contract (C=1). Two variants: (a) stale upper bound = last Kalshi quote at or before t_post; (b) first Kalshi quote after t_post.
- Control: non-move book intervals (|delta| < 1pp) through the identical pipeline.
- Grades/outcomes are NOT used; edge is expected value vs book fair, not realized P&L.

## Addendum (Dec 8 2026, still before computing any lag/edge numbers)
- Primary sample additionally requires: book interval (t_post - t_pre) <= 60 min, Kalshi baseline snapshot age (t_pre - t_kalshi0) <= 60 min, same exact line (x.5 only, so Kalshi 'yes' = over), Kalshi follow window capped at 3 h after t_post. Unrestricted versions reported as sensitivity.
- Control sample: up to 5x as many non-move intervals, random seed 7, same filters.
