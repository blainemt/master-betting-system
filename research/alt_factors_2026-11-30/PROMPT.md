You are running a paper-only research job in /workspace/master-betting.

Work ONLY under research/alt_factors_2026-11-30/. Do not write or modify any other path except git commits of files in that directory.

## Already done (do not redo, do not rewrite the PREREG)
- Standing orders and backlog were read.
- Overlap and Kalshi price inventory are in DATA_AUDIT.md.
- PREREG.md is committed at c8dfe0fec921cbeb32fd166991e9b56323204ec7, BEFORE any new 2026-27 holdout outcome scoring. Follow it exactly. Do not amend that commit. Do not rewrite PREREG.md except to fix a typo that does not change the design.
- Nov 23 baseline was already recomputed from research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet and recorded in DATA_AUDIT.md: NBA game TEST ask>=0.75, n=559, games=27, hit=0.806798, mean ask=0.868912. Re-verify if you wish; do not change the number unless the file disagrees, and if so say so.

## Your job
Implement the PREREG, fit models, score OOS, and write REPORT.md with scored results only.

1. Build leak-free pregame features from data/nba_factors/team_games.pkl (and player_features if needed for minutes load) using only information strictly before tip.
2. Fit B0 (plain ratings/baseline) and B0+family models on the training window (2023-24 through 2025-26 only). No 2026-27 outcomes in any fit or any choice.
3. Score Q-A (is it real?) in-sample and on 2026-27 OOS primary dates (exclude PT 2026-11-28 and 2026-11-29 from fits, choices, and primary CIs).
4. Score Q-B (is it priced in?) only on 2026-27 Kalshi alt SPREAD and TOTAL rungs with a last ask >=15 minutes before start and implied price in (0.03, 0.97), one row per pick_log leg_key. Frozen R_prod for nba|game is w=0 (R_prod=ask) in data/engine/alt_ladder_v1.json; do not modify that file.
5. Mark blocked-no-data families as specified in the PREREG (team totals; timeout habits; clock-specific late-game fouling; NFL/NHL for these factor families; 2026-27 trailing-box families if leak-free boxes cannot be built).
6. Game-clustered bootstrap CIs. Report n games, n_ask, effective n. Do not treat rungs in the same game as independent.
7. Do not use research/strategy_lab/exp43_cache (props, dates include Nov 28-30). Do not open Nov 28-29 paper-trial leg_grades or Nov 29 live ticket settlements. Do not touch research/cbb_track_2026-11-30/, data/cbb/*, R_prod, FITTED_MARKUP, Bet Placer, live daemons, live DBs, supervisor.sh, or frozen PREREGs.
8. Paper only. No bets, RFQs, production promote, push, git add -A, or amend.

## Tooling
- Write Python to files under research/alt_factors_2026-11-30/. Run from files. Never put numeric literals next to identifiers in shell heredocs (they can corrupt into " ind"). After writing Python, grep new files for " ind" (allow independent, index, individual).
- Any network call must have a timeout. Prefer local files; you should not need a network fetch.
- Verify every number from output files. No fabricated counts. Confidence: high / moderate / low.

## Deliverables (commit these)
- Scripts and intermediate JSON/parquet results under research/alt_factors_2026-11-30/
- REPORT.md answering, for each family: blocked or tested; Q-A in-sample and OOS effect + CI and incremental score vs B0 + CI; Q-B n_ask, Brier/log loss vs ask and vs R_prod, hit minus ask, residual CI, priced-in label; 75%+ band as descriptive only; blunt recommendation (promote nothing unless the PREREG gate hits).

Git: check `git diff --cached --name-only` first. Stage only your paths: `git add -- <paths>`. Commit with `git commit --only <paths> -m ...`. Never stage or restore another lane's files. Another lane may already have files staged; leave them alone.

When finished, REPORT.md must exist and be committed.
