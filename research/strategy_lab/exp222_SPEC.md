# Exp 222 exploratory spec (hash-locked before running; no new formal prereg). PAPER ONLY, read-only.
Written 2:01 AM PT Dec 9 2026 by Strategy Lab.

New data: the forward tracker grader ran at 1:15 AM PT Dec 9 (Data Guardian cron, BUG-011) and graded 1,389 Dec 8 tracker legs
(ncaab total/spread/moneyline, nba points/rebounds/threes/assists, nhl player_points). Exp 220 had no tracker pool for Dec 8 and used the
CBB-only scout cache, so 194 Dec 8 picked legs (NBA/NHL props) were outside the pool.

A (IDEA-289 replication on a new pool; primary): exp220_idea289_matched.py definitions unchanged (prep/lift/block; same-date stratum =
legdate x series x side x .05 ask band; >=1 picked and >=3 skipped; e = y - ask - 0.07a(1-a); game-clustered bootstrap from exp217_retro.cellboot).
  A1 = Dec 8 tracker pool only (scout_dec8=False). A1p = A1 restricted to NBA/NHL props (cat not CBB). A13 = Dec 3-7 tracker + Dec 8 tracker.
  Reading rule: A1 lift point < 0 -> agrees in sign with Exp 220 R12 (-4.49pp); A1 CI95 lower > 0 -> contradicts. No pass possible (dates < 10, trigger 300/10).
  Integrity check: Dec 8 tickers present in both the tracker results and the scout cache: count and share with identical result.
B (IDEA-283 on Dec 8 tracker; secondary): exp217_retro tot283 definition (ncaab total, cal_p >= .80, deepest rung per game-side, NO minus YES contrast).
  Agrees with IDEA-283 if contrast > 0. Single slate, descriptive.
C (V-292a feasibility): count NHL puck-line / spread legs in tracker log and leg_grades; NOT TESTABLE if none.
No other cuts. Calibration caveat: tracker cal_p is the logged value; pick_log cal_p == raw model_prob since Nov 30 (cal_blend_v1 off).
