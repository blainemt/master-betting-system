# Exp 202 SPEC (exploratory, hash-locked BEFORE any tilt, tercile or R number is computed): IDEA-261 does game-level tilt (mean cal p minus mid) explain miss clustering?
Claimed Mon Dec 7 2026 (box clock; exact time in exp202_SHA256_spec.txt). Request: Ideas Bot run 93 via the parent. Paper only; TEST ONLY: no model shrink, no per-game cap, no builder change, no legs admitted; m stays 333 structural (exploratory).

## Question
Exp 198 found CBB lines with R = 2.684 [1.231, 4.734] when q = cal p, but 1.583 when q = market mid (chalk, different population), and the Codex pair audit found CBB pair joint/product about 1.0. Hypothesis: misses cluster because the model is wrong about a whole game (a game where cal p sits far above the market mid), not because outcomes are tied together. If so, miss rate minus cal-implied rises with game tilt.

## Pre-seen disclosure
Seen before this spec: the forward-tracker report_2026-12-07 headline counts (graded 6,373 of 7,319 legs, 146 seed legs / 13 games, rows logged 52,901) and the Exp 198 R values. No tilt, tercile gap, or q = mid overdispersion has been computed on the tracker.

## Data (read-only: research/forward_tracker/{log.jsonl, seed_2026-12-02.jsonl, results.jsonl}; no network, no RFQ)
Reproduce the tracker's Dec 7 10:11:50 AM PT graded set with the grader's own rules (python: group pre-tip rows by leg, last snapshot per leg; result from results.jsonl; y = result == side): the first (52,901 minus seed-row-count) lines of log.jsonl (the file is append-only, so those are the rows that existed at the grading run), plus the seed file; results.jsonl rows with fetched_at <= 2026-12-07T10:12:00-08:00. The reconstruction is checked against the report: graded must equal 6,373 (and legs 7,319). If it does not, the script stops and reports the mismatch, not a result.
PRIMARY population = graded NON-SEED legs (src_kind != seed_import; prospective Dec 3-7 games; the Dec 2 seed import is a selected post-slate YES-only pool). Sensitivity: including the seed.
Leg fields at the last pre-tip snapshot: cal_p, model_p, ask, bid; mid = (ask + bid)/2. Legs with missing cal_p, ask or bid are dropped and counted.
ONE RUNG PER PLAYER-MARKET: group key = (sport, game_id, market, player, team, side); keep one rung per group, chosen by a seeded random draw (numpy default_rng(20261207), one draw per group in sorted key order). This choice does not use y, cal_p or mid. Robustness: 200 further random draws (seeds 1..200) reporting the median and 2.5-97.5% range of the top-tercile gap; plus all-rungs as a descriptive row.

## Definitions
q_cal = 1 - cal_p, q_mid = 1 - mid; miss m = 1 - y. Game g = (sport, game_id).
- Game tilt T_g = mean over the sampled legs of game g of (cal_p - mid). Games with fewer than 3 sampled legs get no tercile (counted; sensitivity with all games).
- Terciles = equal-count terciles of games by T_g (low, mid, high). TOP = highest tilt = cal furthest above the market.
- Gap per tercile = mean over its legs of (cal_p - y) = miss rate minus cal-implied miss rate, in pp (positive = worse than cal).
- Game-clustered bootstrap: resample games with replacement, B = 2000, seed 20261207, recompute the terciles inside each draw from the resampled games' T_g (the tilt is fixed per game; the tercile boundaries move), percentile 95% CI. Also report TOP minus BOTTOM and the plain level (observed miss, cal-implied miss).
- Overdispersion R = sum_g (K_g - E_g)^2 / sum_g sum_i q_i(1 - q_i), K_g = misses, E_g = sum q; R_c centers E_g by the pooled level shift (as Exp 198). Report q = cal and q = mid on the SAME legs, pooled and by sport (ncaab, nba, nhl, any other sport with >= 10 games), game-bootstrap CI.
- Exp 58 re-find check (Ideas Bot's 'Exp 58' is the model-above-ask finding of IDEA-58, Exp 41/41b: model-above-ask legs were no worse than the rest): MAA leg = model_p - ask >= .08 (the tracker's gap8 flag); broader MAA2 = model_p > ask. Report (1) the share of MAA legs per tilt tercile and the game-level correlation of T_g with the game's MAA share; (2) the TOP-tercile gap recomputed with tilt built only from NON-MAA legs and with MAA legs removed from the gap sample; (3) the gap of MAA vs non-MAA legs overall (cal - y, game CI).
- Labels: IDEA-56 fields (n_legs, n_games, n_days from the game date in the event ticker, date_min, date_max) on every number; TOO SHORT (n_days < 14) applies (about 5 game dates); TOO THIN when the CI width exceeds 12pp.

## Bar (PRIMARY, pooled)
TOP-tercile gap >= +5pp AND its CI lower > 0 AND n_games >= 100 (all games in the sample; the TOP tercile's own games are reported). TOO SHORT regardless. A pass would only justify a model-gating test (shrink fit Dec 3-5, score Dec 6-7 per the Ideas Bot note), never a builder change here.

## Files
exp202_SPEC_exploratory.md, exp202_tilt.py, exp202_tilt_results.json, exp202_tilt_run.log, exp202_ADDENDUM_1.md, exp202_SUMMARY.txt, exp202_SHA256_spec.txt, exp202_SHA256_scripts.txt, exp202_SHA256.txt. Bookkeeping: EXPERIMENT_LOG.md, LARGE_PARLAY_EDGE.md, EXPERIMENT_CYCLE_NOTE.md. git add -N then git commit --only my files; never push; never stage exp22_scout40_results.json; no chalk_capture data committed.
