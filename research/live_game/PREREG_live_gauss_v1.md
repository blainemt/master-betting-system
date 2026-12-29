# Preregistration (DESIGN ONLY, not implemented, not graded): live_gauss_v1 / live_pois_v1

**Written:** 2026-12-09 ~1:10 AM PT, Live-Game Model. **Status:** design registered so the build cannot be tuned to results. No artifact exists yet.
**Why:** 205 of 205 live_ingame legs in the Dec 8 pools were UNMODELED by `clock_emp_v1`: NCAAB 140 (spread 52, total 80, ML 8), NHL 59, NBA team totals 6.
The frozen NBA model covers zero of them. These legs need their own clock models.

## Rule ids (each frozen separately; each gets a freeze timestamp and artifact sha256 in `live_p/RULES.json` before use)

- `live_gauss_ncaab_v1`: NCAAB ML, SPREAD, TOTAL, TEAMTOTAL (regulation 2 x 20 min, OT periods 5 min).
- `live_gauss_nba_tt_v1`: NBA TEAMTOTAL only (same family, NBA clock 4 x 12). Does not touch `clock_emp_v1`.
- `live_pois_nhl_v1`: NHL ML, SPREAD, TOTAL (3 x 20 min; OT and shootout handled below).

## Specification (fixed before fitting)

State used: seconds remaining `t`, current score of each team, period. No pregame ratings, no fouls/possessions in v1 of these rules.
1. **Gaussian families (NCAAB, NBA team totals).** For team i, remaining points `R_i ~ Normal(r*t, a*t)` with pace `r` and variance rate `a` fit pooled on
   training snapshots (one snapshot per game per game-minute; least squares through the origin of `R_i` on `t`, and of squared residuals on `t`).
   Home/away share `r, a` except a home offset on `r` fit the same way. Remaining margin and total follow from the two teams with the empirical
   correlation of `R_home` and `R_away` fit on training data. No margin-bin tables.
   TOTAL: `P(final total > N-0.5)`. SPREAD: `P(team margin > N-0.5)`. ML: `P(final margin > 0)` (NCAAB ties go to OT, so treat the final-regulation tie
   by simulating OT from the same family with t = 300 s). TEAMTOTAL: `P(team final > N-0.5)`.
2. **NHL (Poisson).** Remaining goals per team `~ Poisson(lambda_i * t)` with `lambda` fit pooled (home offset allowed). ML = win including OT/SO;
   P(tie after regulation) resolved with the fitted home OT/SO win rate from training. SPREAD and TOTAL use final goals as Kalshi settles them (Codex must read
   the actual Kalshi contract rules and state whether shootout goals and OT goals count BEFORE freezing; if that cannot be verified from a primary source, the
   rule stays unfrozen).
3. **Training data:** games that ended before the cutoff in the artifact (NCAAB: `data/cbb/summaries/*.json`, 2,069 files with play-by-play on disk at
   writing; NBA: `data/raw/nba_v2/summary`; NHL: public ESPN summaries 2026-27 fetched by Codex, since `data/raw/nhl_pbp` is only an archive stub).
   Cutoff = last full day before the freeze. A refit later is a NEW rule id.
4. **Validation allowed before freeze:** only a chronological holdout inside the training window to check the code works and the fit is sane.
   Its numbers are development evidence, never promotion evidence.
5. **Grading:** only legs considered after the rule's freeze timestamp, under `PREREG_live_p_scoring_v1.md` (same cells, interval and gate).
   A leg already considered before the freeze is never re-scored under the new rule.
6. **Out of scope until proven:** favorite-underconfidence "fix" for `clock_emp_v1`. If wanted, it needs its own id (for example `clock_emp_v1b`), its own
   PREREG file and a freeze timestamp. None is registered as of this writing.

## Build route

Heavy build and fitting go through Codex (queue entry 2026-12-09 in `research/codex_manager/CODEX_WORK_QUEUE.md`). Codex writes code and artifacts under
`research/live_game/live_gauss/` and must not run any grading. The publisher then loads the frozen artifact.
