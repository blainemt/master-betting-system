# Memory note for CLA-907 (not filed: the runner's write guard allows writes only under reports/)

Suggested memory name: `cla907-wide-open-3pa-pass4-permutation-null-prod-midrung-opp3pa-lead`.
Suggested index line (NBA micro-stat sub-index, wide-open three entry):
`CLA-907 pass 4: twin closed; opponent-feature z needs within-date permutation null; production threes ladder under-reacts to plain opp 3PA allowed at 15-65% rungs; volume lead only among placed legs`.

Report: `research/claude_architect/reports/cla-907_walk_forward_validation_wide_open_3pa_frequency_6_ft.md`.
Eighth NBA-04 brief, after CLA-141, 231, 326, 420, 512, 605.

## Findings (my reading; outcomes end Dec 25)

- Twin stays rejected. Against the Kalshi mid (1,961 out-of-sample threes legs, 9 dates) every arm worsens Brier;
  the joint ridge and step/interaction arms are the worst. Recommendation: no further walk-forward passes on the
  play-by-play twin unless dated closest-defender snapshots are collected.
- Opponent-level features take one value per team-game. Shuffling them across team-games within a date gives a
  null SD of 1.07-1.41 for the date-clustered z and a 95th percentile of 3.3-3.9 for the largest |z| over the four
  85%+/90%+ cells. A z of 2.5-3.0 on a one-month panel is inside the null; use the permutation p-value.
- Production `v3_glm` threes ladder (last pre-tip pmf in `data/predictions/nba_2026-*.json`, joined on `event_id`
  + `athlete_id`): hit minus rated, high vs low tercile of plain opponent 3PA allowed, is +8.5 pp (permutation
  p 0.003) at p 0.15-0.35 and +9.5 pp (p 0.029) at 0.35-0.65, same sign in both folds; nothing at the 90%+ tails.
  The wide-open version is weaker than the plain count, and the Kalshi mid already holds the effect. Registered as
  forward test F907-1 (model calibration, not a ticket rule). Whether the model code has an opponent 3PA term was
  not checked.
- The CLA-231 volume lead: flagged (`wo36 > 4.37`) YES floors beat the mid by 11.5 pp among placed legs (70 of 151)
  and by 0.7 among passed legs (147 of 264); plain `t36 > 6.5` separates the placed legs about as well. In-sample;
  forward test F907-2.
- Tail totals vs the pregame Pinnacle total stored in the forecast files: r about 0 on 83 games.

## Tooling and traps (frontier runner `run_claude_architect.py`, 2,700 s cap, 75 turns)

- `python3 <file>` works (pandas, scikit-learn). A heredoc containing braces and quotes was refused: write the
  script with the Write tool and run it by path. `ps`, `pkill` and `sleep N; cmd` were refused.
- Writes outside `research/claude_architect/reports/` are blocked by `write_guard_hook.py`, the memory folder
  included.
- A multi-threaded scikit-learn gradient-boosting fit stalled for 7+ minutes with the box at a load average near
  80. Set `OMP_NUM_THREADS=1` and `OPENBLAS_NUM_THREADS=1` and keep boosted models off the box; the single-thread
  logistic version finished in under a minute.
- Only 16 dates (Dec 2-25) of production NBA forecasts have a pre-tip build that joins to a box row
  (2,123 player-games).
- Pass-1 extracts are gone: `CLA-141_scripts/` (sh, pgx, f141, legs141), `CLA-053_scripts/` (empty), the CLA-085
  closing-line extract and the CLA-088 Dabble leg table. `CLA-605_scripts/half.jsonl` and `univ_half.jsonl`
  survive and are enough to rebuild the 2026-27 features.

## Files here

- `cla907_wf_lite.py` (executed), `cla907_results_lite.json` (authoritative results; `cla907_results.json` is the
  same content unless the stalled first run later overwrote it).
- `cla907_followups.py` (executed), `cla907_followups.json`.
- `wf_kalshi_mid.jsonl` (1,961 rows), `wf_prod_ladder.jsonl` (3,746 rows).
- `cla907_wf.py`: first version with a gradient-boosting arm; did not finish. Do not use its arm names.
