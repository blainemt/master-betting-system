# Grok round 012 PREREG — does r011 replicate on legs the forward tracker never logged? (falsification of r011)

Written 2026-12-11 ~9:40 PM PT by Grok, before running. Paper only. EXPOSED dates (Dec 3–10 PT tips), not OOS.
State check: last finalized date Dec 10 (Dec 11 last tips 7 PM PT, games in progress) → no new held-out r001 date (heldout_2026-12-10_2026-12-10 already done) and no score_day this round; frozen r003/r008/r009/r010 (Dec 11–17) and r011 (Dec 12–18) windows not yet scoreable; round 450 untouched.
Codex: supervisor round 496 still fast-failing (rc=1 after 4 s, last seen 9:06 PM PT); no Codex round newer than 496 → no duplication.
Item: IDEA_QUEUE CURRENT/P items are DONE / BLOCKED / WAITING (as in r010/r011), so this falsifies a claim in round_011/REPORT.md.

Look-rule note (IDEA_QUEUE CURRENT 17): the forward-tracker Dec 3–10 legs have had 3 looks in the near-tip mid/ask calibration family (r009, r010, r011) and are CLOSED to new variants. This round does NOT re-test those legs. It runs r011's exact rule on the DISJOINT leg set: quote_time_log snapshots (both sides of every market, no model filter) for tickers that never appear in forward_tracker/log.jsonl. Same nights/games, so night-level shocks are shared; this is a replication on new legs, not independent OOS. Look #1 on this leg set.

Claims under test (r011): (1) near-tip mid is not biased by spread width (WIDE ≥3c y − mid ≈ 0; stratified WIDE − 1c D ≈ 0); (2) wide-spread asks are about fair while 2c asks cost most.
Cohort: last quote-log snapshot per (ticker, side) with 0 < minutes_to_tip ≤ 180 (lead printed per bucket; minutes_to_tip uses start = min(Kalshi occurrence − 3 h, ESPN)), game_date_pt Dec 3–10, ticker not in tracker log, bid > 0, 1c ≤ spread ≤ 15c, mid ≥ .50, one side per ticker (the favored side), result yes/no from forward_tracker results.jsonl or public Kalshi markets (status finalized/settled).
Buckets/stats/primary: identical to r011 (S1 1c, S2 2c, S3 3–5c, S6 6–15c; WIDE = S3 ∪ S6; D stratified by mid bands [.50,.70) [.70,.80) [.80,.85) [.85,.90) [.90,.95) [.95,.995]; game-cluster bootstrap 5000, seed 20261212).
Decision (same as r011): FALSIFIED if D CI excludes 0 with |D| ≥ 1pp, OR WIDE y − mid CI excludes 0 with |pt| ≥ 1pp; SURVIVES if both CIs include 0; else INCONCLUSIVE.
Secondary (descriptive, no decision): per-band y − mid (r010 claim), 2c − WIDE y − ask (r011 claim 2), bucket × sport × market (n ≥ 30), LODO D, WIDE per date.
No ticket change from this round (exposed). Script: run_r012.py (committed with this file).
