You are Codex working in /workspace/master-betting. Paper only. Implement and score the already-committed preregs in research/quant_models_2026-11-30/. The preregs were written and committed (0323aebb8) BEFORE this scoring run. Do not rewrite the preregs. Do not change the declared windows, models, grids, seeds, or kill rules.

## Goal
Score all five preregistered models against REAL timed Kalshi prices, write research/quant_models_2026-11-30/REPORT.md plus results JSON, and commit only those new files.

Priority (stop a model if its data do not exist and mark blocked-no-data):
1. Joint copula (PREREG_joint_copula.md) — also RECOMPUTE the Strategy Lab 1.465 dispersion claim yourself from files, excluding Nov 28-29.
2. Shrinkage (PREREG_shrinkage.md)
3. Kelly paper shadow (PREREG_kelly.md) — no sizing change anywhere
4. Hierarchical minutes (PREREG_minutes.md)
5. Ensemble (PREREG_ensemble.md) — overlaps shrinkage; do not double-count a survivor

Read first: the five PREREG_*.md files, OVERLAP.md, SAMPLE_INVENTORY.md, BLAINE_STANDING_ORDERS.md, engine/alt_ladder.py, data/engine/alt_ladder_v1.json. Follow the preregs exactly.

## Hard rules
- No bets, no RFQs, no production promote. Do not change R_prod, FITTED_MARKUP, Bet Placer, sizing, live daemons, live DBs, supervisor.sh, engine/alt_ladder.py, data/engine/alt_ladder_v1.json.
- Do not open Nov 28-29 paper-trial leg_grades or Nov 29 live ticket settlements to fit or choose a rule. Drop k_legs rows with day in {2026-11-28, 2026-11-29} before any y aggregate used for fitting or choosing. You may list that those files exist.
- Strategy Lab caches may be read-only reused only with the same date filter (exclude Nov 28-29). Do not run, edit, or adopt research/strategy_lab/exp47_samegame_copula_calib.py (its test window includes Nov 28-29).
- Do not rewrite frozen PREREGs (holdout_2026-11-29/PREREG.md, live_clock_2026-11-29/PREREG.md). Do not rewrite data/cbb/*.
- Stay out of research/form_matchup_2026-11-30/, research/alt_factors_2026-11-30/, research/cbb_track_2026-11-30/. Do not duplicate those families.
- Never push, never git add -A, never amend, never stage or restore another lane's files. Commit with:
  git add -- <paths>
  git commit --only -m "..." -- <paths>
  Check git diff --cached --name-only first. Other lanes may have staged files; leave them alone.
- Write Python to files, run from files, then grep new Python files for " ind" (allow independent, index, individual). Tooling can corrupt digits in heredocs (v[0] -> v[ ind0], 1.0 -> 1. ind0).
- Any network call needs a timeout. Prefer zero network. Never leave an unbounded live fetch running.
- Verify every number from files. Never fabricate. State confidence (high/moderate/low). Be blunt: expect most models to fail. Promotion requires OOS winners vs the ask with n_ask > 0; in-sample, untimed, or unpriced is non-evidence and must be labelled so. Eval is only 6 days (2026-11-22..2026-11-27), so n_days < 14 and NOTHING is promoted this round even if it statistically "survives".

## Windows (locked)
- Train: day 2026-11-06 through 2026-11-21 inclusive
- Eval: day 2026-11-22 through 2026-11-27 inclusive
- Barred: 2026-11-28 and 2026-11-29
- There is no 2021+ Kalshi prop-ask history on disk. Say so.

Primary sample: research/mass_search/data/k_legs.parquet (59,874 complete priced+graded timed legs excluding barred, 261 games, ask max 0.90).

## Deliverables (all under research/quant_models_2026-11-30/)
- scripts/ for analysis (no production hooks)
- results/ JSON for each model, including the recomputed dispersion ratio with sample definition, n, D, null 5-95, p-value, and whether Nov 28-29 were excluded
- REPORT.md with:
  - commit hashes (prereg commit 0323aebb8 and this results commit)
  - verified key numbers, including the recomputed same-game vs independent dispersion ratio and its sample
  - a table of every model with status (survived / failed / blocked-no-data / non-evidence), n_ask, and CI for any survivor
  - a blunt recommendation
  - variant counts and multiplicity
  - confidence tags
- Then commit ONLY those new/changed files in this folder (do not recommit the already-committed preregs unless a typo fix is required; prefer not to touch preregs).

If a script fails, fix it and rerun. If data are missing, mark blocked-no-data and continue to the next model. Finish with REPORT.md even if some models are blocked.
