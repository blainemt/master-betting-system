# Edge Scout screen progress (written Tue Dec 8 2026 3:12 PM PST)

## Done
- `screen_all.py` builds `idea_bank.jsonl` (1,592 ideas: 1,514 testable now, 78 untestable with a stated data gap) and runs the cheap screen. Outputs are `screen_results.csv` and `screen_summary.json`. It uses `edge_lib.py` helpers, and the caches in `work/` are rebuildable and not committed.
- Datasets, all read by explicit path: NBA props are `data/engine/quotes_nba.pkl` joined with `data/nba_factors/player_features.pkl` (screen on 2023-24 and 2024-25, pseudo-OOS on 2025-26). NHL and NFL props come from `quotes_nhl.pkl` and `quotes_nfl.pkl`. NFL game lines come from `data/raw/nfl_games.csv` (screen 2006-2019, OOS 2020-2025). Kalshi legs come from the forward tracker `log.jsonl` and `results.jsonl` (screen on tips Dec 3-5, OOS on Dec 6-7). Real ticket legs come from `data/real_kalshi_combos.jsonl`.
- Prices: the Kalshi proxy for book data is no-vig p + 1c plus the taker fee 0.07·a·(1−a). Forward-tracker and real legs use the logged ask and fee. The Dabble view uses a .5345 per-leg break-even (8-pick 150x). It assumes the Dabble line equals the book modal line, which is not verified.
- BH at q = 0.10 across the 1,279 ideas with enough n. 6 survivors, BH p threshold 1.37e-7. All 6 are NBA **Dabble-view** ideas and all 6 hold in pseudo-OOS. **No survivor on Kalshi pricing.** There were 16 ideas with raw p < .05, against about 64 expected under the null.
  - Survivors: EDGE-1067/1065/1066/1064 (pick the book-favoured side at .55-.60 or .60+ no-vig; a pricing-structure effect, not a stats edge), EDGE-1058 (UNDER when the line is ≥15% above the player's last-20 average; screen n 11,006, hit .5764, OOS n 4,890, hit .5869), and EDGE-1052 (UNDER when the line was raised ≥15% from the previous game; screen hit .5644, OOS hit .5734). Exact numbers are in `screen_results.csv`.
  - Best Kalshi-proxy near miss: EDGE-0500, NBA rebounds UNDER when the line is ≥15% above the last-20 average. Screen ROI +4.8%, p .0017, BH q .32. OOS ROI +3.7%, p .07.
  - Behavioral read: NBA unders hit about 1.5-3 pts above no-vig (for example star unders +1.5 pts and national-TV unders +2.2 pts). Every one is still negative after +1c and the fee. Overs lose 7-10%.
  - Seeds verified: NO props with ask ≥75c −2.49% (`research/market_scout/sweep14_H19_findings_2026-12-07.md`). Dec 3-4 floor legs n 485, hit .8309 vs ask .8335 (`research/strategy_lab/EXPERIMENT_LOG.md` Exp 203).

## Next (5:00 PM PT slot)
1. Write `SCREEN.md` from `screen_results.csv` with these sections: method, counts, survivors split into stats/matchup, pricing and behavioral, a frozen rule for each survivor (the `frozen_rule` field is already in `idea_bank.jsonl`), the behavioral-bias section (star, national TV, recency, FLB buckets, revenge, selection drift), seed verification, clear failures, and data gaps.
2. Check whether Dabble lines match book lines before trusting the Dabble survivors. They need real Dabble board lines.
3. Optionally map the `quotes_nfl` gid to `nfl_games.csv` for the NFL wind prop ideas. The `vacated_same_pos` quantile was NaN, so those ideas returned n = 0.

## Update (Dec 8 3:2x PM PT)
- Done: SCREEN.md written (`build_screen_md.py` regenerates it from the CSV). Dabble line check: no 2026-27 sportsbook prop lines exist outside protected DBs, so a match rate is impossible; direct test on 259 settled Dabble NBA lines: EDGE-1058 rule UNDER hit .5522 on n 67 (inconclusive). vacated_same_pos rebuilt (pickle column was all NaN); NFL gid map fixed (quotes gid == nfl_games game_id); 32 NFL wind/cold/dome prop ideas added (EDGE-1593..1624). Bank is now 1,624 ideas, 1,306 tested, still 6 BH survivors (all Dabble view).
- Next: grade EDGE-1058/1052 on Dabble boards as games settle; freeze a Kalshi rule for NBA rebounds UNDER with line >= 15% above last-20 avg (EDGE-0500) and grade on games after Dec 8; re-screen when Market Scout combo data lands.
