# Edge R21 preregistration — NHL deployment/goalie news (DailyFaceoff) and NBA projected minutes (RotoWire) vs Kalshi ladder prices; ladder steepness
(2026-11-15 ~8:45 PM PT, Grok Bot, no Codex). Committed BEFORE any R21 feature is joined to outcomes or any model is fit.
Zero Odds API spend, zero network, zero orders. Paper only: no frozen lists, real bet files, live configs, H_SPREAD / Hunt A / Hunt B /
R18F watchers or preregs touched. H_SPREAD (needs Nov 14–16 pooled, ≥30 games) and R18F (games ≥ Nov 16) are not scoreable and not scored.

## Why these (new data source; not in any earlier round)
R5–R20 and NEGATIVE_RESULTS never used data/lineups.db. Earlier goalie features (starting_goalie_quality, goalie_confirmation,
opponent_goalie_b2b, 2026-10-21 battery) were all n=0 "untestable — missing timestamp-safe input". DailyFaceoff (dfo_lines: NHL projected
lines f1–f4/d1–d3, PP units pp1/pp2, goalies g1/g2, ~2 PM PT daily capture) and RotoWire projected minutes (rw_proj_minutes, NBA, same capture)
are timestamped (captured_at UTC) and now cover Oct 21–Nov 15. Question: does Kalshi's last-pregame ladder price under-react to lineup /
deployment / starting-goalie / projected-minutes information published hours before puck drop / tip? Plus one market-structure test not in
R15 (adjacent-rung residual) or Hunt B (static price/rung cells): whether the calibration slope depends on how steep the whole ladder is.

## Data (frozen before this commit)
* Ladder: research/edge_lab/cache/r18/ladder_last.json (sha256 4120d4fb…c999fa). Outcomes: grok_work/edge_hunts_2026-11-14/
  hunt_b_settlements.json (sha256 e501be9a…a958); void/'scalar' rows dropped. NBA/NHL, PT dates Oct 21–Nov 13; test dates Oct 28…Nov 13 (17),
  fits on strictly earlier PT dates only, ≥ 200 training rows. Kalshi kind map, rows_of, TEAMS split and centre() exactly as R20.
* Lineups: research/edge_lab/cache/r21_lineups.json (sha256 365a8e19…e335; dfo_lines + rw_proj_minutes rows with snapshot_day ≤ Nov 13,
  copied from data/lineups.db sha256 0b26dcce…bae).
* Timestamp safety: the "current" snapshot for a game is, per team, the latest captured_at < Kalshi start_utc whose captured_at PT date equals the
  game's PT date (else NA → row dropped). "Prior" snapshots = that team's/player's snapshots with snapshot_day < game PT date (latest captured_at
  per snapshot_day).
* Names: lowercase, accents stripped, punctuation removed, trailing jr/sr/ii/iii/iv removed; Kalshi player = ladder pn. Kalshi NHL team codes →
  DFO: LA→LAK, NJ→NJD, SJ→SJS, TB→TBL, others identical. A player's team = the DFO team in whose current snapshot the name appears; it must be
  one of the game's two TEAMS, else dropped. Opponent = the other team.

## Common model (identical to R18–R20)
B: logit P(YES) = a + b·logit(mid), mid=(yes_bid+yes_ask)/2 clipped .01–.99. C: B + c·f. Logistic, ridge 1e-6, identical rows.
Bets: YES if p_C − yes_ask − fee(yes_ask) > .02, else NO if (1−p_C) − no_ask − fee(no_ask) > .02; ask ∈ [.05,.95], ask−bid ≤ .06;
fee = ceil(7p(1−p))/100; ROI = Σ(payoff−ask−fee)/Σ(ask+fee). Game-clustered bootstrap 4,000 reps, numpy seed 21; p = share of reps ≤ 0;
95% percentile CI. One BH family q = .10 over all 16 endpoints (a: ΔLL C−B per row > 0; b: bet ROI > 0).

## Hypotheses
| ID | Rows | feature f (row dropped if NA) |
|---|---|---|
| R21-01 | NHL player G/P rungs | PP1 flag: 1 if the player is in his team's current DFO pp1 unit, 0 if he appears in the current snapshot but not in pp1 |
| R21-02 | NHL player G/P rungs, forwards | line promotion: (forward line number f1..f4 in the team's latest PRIOR snapshot) − (line number in the current snapshot); player must be a forward line member in both |
| R21-03 | NHL player G/P rungs | opponent backup goalie: 1 if the opponent's current g1 ≠ the opponent's modal g1 over its prior snapshot days (≥ 2 prior days; ties → most recent), else 0 |
| R21-04 | NHL TOTAL rungs | number of the two teams whose current g1 is a backup (same definition; both teams need ≥ 2 prior days), 0–2 |
| R21-05 | NBA player P/R/A/T3 rungs | RotoWire projected-minutes change: current proj minutes − mean of the player's prior-day proj minutes (≥ 1 prior day); paywalled/NULL minutes excluded |
| R21-06 | NBA player P/R/A/T3 rungs | teammate minutes vacated: Σ prior-mean proj minutes of the player's RW team-mates (team = RW team label of the player's current row) who had ≥ 20 proj min in the team's latest prior snapshot and are absent from the current team list; current team list must have ≥ 10 non-NULL rows; units: minutes/10 |
| R21-07 | NBA player P/R/A/T3 rungs | ladder steepness × price: f = logit(mid) · k, k = log(−s·sqrt(max(M, 0.5))), s = OLS slope of logit(mid) on threshold x over all quoted rungs of the same ladder (≥ 3 rungs), M = R20 centre(); dropped if s ≥ 0 or M is None |
| R21-08 | NHL player G/P rungs | same as R21-07 |
Directional expectations (not used for testing; tests are two-sided only through the CI rule): c > 0 for R21-01/02/05/06 (Kalshi under-reacts),
c > 0 for R21-03/04 on YES-over rungs, c < 0 for R21-07/08 (steep ladders over-confident). Not tested: per-kind splits, other thresholds or
lookbacks, DFO injuryStatus / gameTimeDecision (descriptive counts only).

## GO rule (promotion) — unchanged from R19/R20
GO iff (a) and (b) both q ≤ .10, both 95% CIs exclude 0 favourably, ≥ 200 bets and ≥ 60 bet games, and ΔBrier C vs B favourable.
Passing q/CI but missing size floors = PAPER_LEAD (forward prereg only, never promoted). Otherwise NOT_GO; 0-row joins = EMPTY.
Coverage note (stated before testing): DFO/RW snapshot days are Oct 21, 28, 29(1 team), 30, 31(13 teams), Nov 2–6, 9–13; several test dates have no
same-day snapshot, so R21-01…06 are expected to be size-limited (walk-forward still needs ≥ 200 earlier training rows with the feature).
No change to features, thresholds, joins, cohorts after seeing outcomes. GO → flag-gated live use on the next slate plus NEGATIVE_RESULTS,
data/iteration/CHANGELOG.md, docs/REBUILD.md entries and the full test suite.
