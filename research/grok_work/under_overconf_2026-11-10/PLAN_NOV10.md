# Pre-tip freeze (2026-11-10 ~11:50 PT, before first tip ~4 PM PT) — Nov 10 grading plan for the 10:00 and 10:30 tests
Input: research/overnight_nov3/props_round_28/evidence/nov10_pending_evaluation/grades.jsonl.gz
sha256 c00089cbe7ca11799c09b796ec2eca474e0c7a2f191ea76201c762f9cd606c06 (539 rows, 2 games: 285 yes / 252 no unselected; only 1 selected yes + 1 selected no).
1. Mid-range gap (tail_calib rule): yes side, one row per ticker, model p in (0.15, 0.85) vs no-vig market, log loss, game-clustered. Replicates if model LL > market LL again.
   Tails (p≥0.85/≤0.15) rule unchanged. Same code as research/grok_work/tail_calib_2026-11-10/run.py with this file.
2. Selected-under rule: this file has only 1 selected under → UNDERPOWERED, will be reported as "no test" (not as a pass). A third date needs ≥30 selected unders; source to be the Nov 10 Dabble/paper selections only if they were frozen pre-tip with model p.
No new selections, no bets.
