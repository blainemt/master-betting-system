Paper only. No production change. No bets, no orders, no RFQs. Do not promote. Do not rank live legs by p_clock. Do not open Nov 29 live ticket settlements. Do not read YNQOL6IAY or any Nov 29 live ticket file to fit, choose a rule, or score this test. Do not rewrite research/model_continuous/live_clock_2026-11-29/PREREG.md or its metrics. Do not rewrite research/model_continuous/holdout_2026-11-29/PREREG.md. Do not treat round_125 Poisson rows as this test. New directory only: research/model_continuous/live_clock_pmf_2026-11-29/.

Leave the running research/model_continuous/supervisor.sh alone. Do not start a second copy. Do not kill round 126. Commit with git commit --only the files you add under this directory. Never git add -A. Never push. Never touch live daemons or live DBs. Do not apply shrink, isotonic, or Platt to production. Do not change R_prod, FITTED_MARKUP, or live ranking.

Goal
Score p_clock versus p_ignore versus y on the same PBP prefix snapshots as round 125, but:
- p_ignore is the pregame model PMF formula in research/live_snipe/nov29_live40plus/build.py (NBA branch).
- p_clock is that same predictive family on remaining mean from period+clock.
- Lines are real Kalshi rungs. Do not invent lines, PMFs, timestamps, or asks.
- If a historical rung+ask cannot be joined to the snapshot without inventing a timestamp, n_ask=0 and still score p_clock vs p_ignore vs y on the rungs.

p_ignore (copy; do not improve)
NBA series KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT map to player_points, player_rebounds, player_assists, player_threes. PRA is not in that map; do not put PRA in the primary score. You may note PRA as a non-production extra with n, but it is not this test.
pmf = player['markets'][mk]['pmf']
k = int(line+0.5) as build.py, where line is the recorded Kalshi line on that rung. Confirm k matches the ticker floor (example: ticker ending -1 with line 0.5 means k=1). If they disagree, exclude and count; do not guess.
cur = cumulative counting stat through the snapshot play.
pre = sum(pmf[k:])
pc = sum(pmf[int(cur):]) if cur>0 else 1.0
p_ignore = 1.0 if cur>=k else (pre/pc if pc>0 else 0)
build.py also skips didNotPlay or MIN<=0 on the live box. This historical prefix cannot test that. Say so.

p_clock
Do not refit anything on the score game. Use only the pregame market object.
mu = recorded mean. Cross-check sum(i*pmf[i]). If they differ by more than 0.05 relative or 0.2 absolute, exclude and count.
sd = recorded predictive_sd. Cross-check the PMF second moment. Same exclusion rule.
var = sd^2
If var <= mu: Rest family is Poisson.
Else Rest is NegBin with alpha = (var-mu)/(mu^2), n=1/alpha, p=n/(n+mu). This is the moments of the pregame PMF, not a fit to the score game. Record family string as well (v3_glm, v3_glm_empirical, etc.) but do not invent a different remaining process than this moments NB/Poisson. If you believe the empirical PMF cannot be represented this way, still use this rule, and report the PMF-vs-moments P(X>=k) gap on the pregame object (mean abs diff) as a limitation. Do not switch rules after seeing y.
remaining_reg_min from period and clock, same as round 125: NBA 4x12; OT 5 min only if the snapshot is already in OT. Q1/Q2/Q3 End Period remaining 36/24/12. Q4_last6 = first play with period 4 and 0 < clock <= 360s; remaining from that clock.
remaining_mu = mu * remaining_reg_min / 48.0
This equals (mu / projected_minutes) * (projected_minutes * remaining/48) if they play a pro-rated share of remaining minutes. Do not assume they play every remaining team minute. Do not apply an on-floor adjustment you cannot see at the snapshot. Document that.
p_clock = 1.0 if cur>=k else P(Rest >= k-cur) under that remaining distribution (same alpha, remaining_mu).
If current already >= k, both p are 1.

Pregame PMF custody (leak check, per game)
Prefer data/paper_trial_2026-11-06_to_2026-12-05/days/<date>/forecasts_frozen/nba_<date>.json when that file's generated timestamp is strictly before that game's start.
Else data/predictions/nba_<date>.json, same generated < start rule, and features_asof and training_cutoff must also be strictly before start.
Drop the game if the only available PMF file was generated at or after start, or features_asof / training_cutoff is not strictly before start. Record the reason. Do not use a file regenerated after the game. Record generated, features_asof, training_cutoff, model_version, source path for every included game.
Player must be in that file for that event_id, with a pmf for that market. Join PBP athlete id to prediction athlete_id.

PBP
data/nba_factors/summary_slim ends at 401909089 and does not cover the PMF-era games (401909091 onward). Use data/raw/nba_v2/summary/<gid>.json. Plays have period.number, clock.displayValue, participants[].athlete.id, order in the list is time order. Play wallclock is NOT required to score p vs y. Use wallclock only if you find a timestamped ask to join. Do not invent a timestamp. Do not treat missing wallclock as ineligible for p vs y.
Exclude every game with start on or after 2026-11-29 00:00 America/Los_Angeles. Exclude event 401910059 and every Nov 29 event. Exclude any game whose header status is not STATUS_FINAL.
Same four snapshots as round 125. If a game lacks all four, exclude and count.

y and inclusion
y = 1 if final stat >= k else 0. Final from the full PBP cumulative, and it must match the box for that player-stat. Exclude mismatches and count them.
Rows are conditioned on a later positive-minute box appearance. The REPORT must say that in those words, and must say this is not a test of whether the player plays.

Kalshi rungs
Primary rungs: paper-trial days/*/candidates.json.gz candidates_included, league nba, event_id in the included games, market_family in player_points, player_rebounds, player_assists, player_threes. Use the recorded line. One row per (game, player, market, k) per snapshot, not both YES and NO as two probability rows. Score P(X>=k) vs y.
You may add other already-saved recorded Kalshi NBA prop rungs for those games if the ticker, line, player, and event are recorded and not invented. Count the source.
Do not fall back to the round 125 fixed lines (pts 10+, reb 2+, ast 2+, threes 2+, PRA 15+) and do not call those Kalshi rungs.
The paper candidate ask is a pregame ask (source_fetched_at / freeze before start). It is not a live snapshot ask. Do not score it as live_ask. Search already-saved timestamped Kalshi quotes. Join a live ask only if the quote timestamp falls at that snapshot without inventing a time: at or after that play's wallclock, before the next play's wallclock, still before game end, same ticker. If you cannot do that, n_ask=0. Still score p_clock vs p_ignore vs y.

Metrics (do not change the frozen PREREG file; write these in this directory's REPORT and results.json)
n, n_games, n_dates, n_ask
hit rate, mean p_ignore, mean p_clock
Brier and log loss of p_clock minus p_ignore (negative means p_clock is better). Log loss clips p to [0.001, 0.999]. Also report absolute Brier and log loss of each p vs y, so calibration is visible, not only the difference.
Slices: all; current>=k; unresolved current<k; unresolved by Q1, Q2, Q3, Q4_last6; Fox-style current=0 and p_ignore>=0.80; by market.
Game-clustered bootstrap, 2000 draws, seed 20261129, for the all-rows and unresolved and Fox Brier/LL differences.
Do not call either p 90/90. Do not claim p_clock beats an ask unless n_ask>0 and that comparison uses only timestamped snapshot asks. This is an exposed historical diagnostic, not held-out OOS, and it does not close CURRENT 4.

If n=0, report the exclusion counts that made it zero. Do not substitute the Poisson prior-mean replay. Do not invent PMFs.

Write in this directory:
- SPEC.md (the rule above, frozen before you score y; if you must change a rule after seeing y, do not; stop and say so)
- live_clock_pmf.py
- live_clock_pmf_rows.csv.gz
- results.json
- verification.json (independent recompute of the metrics from the csv, plus the leak checks)
- REPORT.md with VERDICT_SUMMARY, the whether-the-player-plays sentence, n, n_games, n_ask, Brier/LL, Fox cell, remaining-time buckets, confidence high/moderate/low, and the explicit statement that this is not the production live p until it is this PMF formula, and that n_ask=0 cannot beat an ask.
Verify every number in REPORT.md from results.json / the csv. Never fabricate. Never push.

Commit --only those files when the REPORT is done and the verification matches.
