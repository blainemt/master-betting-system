# Edge R20 preregistration — persistence of Kalshi pricing residuals (player, last-game, market-regime, team-total)
(2026-11-15 ~5:45 PM PT, Grok Bot, no Codex). Committed BEFORE any R20 feature is joined to outcomes or any model is fit.
Zero Odds API spend, zero network, zero orders. Paper only: no frozen lists, real bet files, live configs, H_SPREAD / Hunt A / Hunt B /
R18F watchers or preregs touched.

## Status of open follow-ups (checked before writing)
* H_SPREAD: prereg fixes the test set as pooled Nov 14+15+16 captures (≥30 games). Nov 16 not played → not scoreable; left alone.
* R18F (NFL QB vs receivers): covers games PT ≥ Nov 16 → none played; not scored.
* Survivors R5/R7/R8/R10/R11 are all the same 66–67 NHL points-Under historical selections; their only action is the frozen forward
  replication (r7_forward/ledger.jsonl, 24 lines; r5_paper ledger empty), far below the 200-bet/100-game review floor. Nothing to action.

## Why these (precheck: research/edge_lab/r20/precheck_grep.txt)
Every earlier round either excluded player effects explicitly (R6–R12 "no player effects") or tested book/projection features. R2 R-DVP
(opponent-allowed residual vs book close) is NOT repeated here. R15 tested a ticker's own price path, Hunt B static cells (price, rung,
role, fav/dog, quote age, width), R17 finals-only team ratings for SPREAD/ML. None asked whether **Kalshi's own past pricing errors persist**:
for the same player (identity effect), after the player's last game (overreaction/underreaction), market-wide over recent days (regime),
or for the teams' game totals.

## Data (frozen; same as R18/R19)
* Ladder: research/edge_lab/cache/r18/ladder_last.json (sha256 4120d4fb…c999fa). Outcomes: grok_work/edge_hunts_2026-11-14/
  hunt_b_settlements.json (sha256 e501be9a…a958); void/'scalar' rows dropped. NBA/NHL, PT dates Oct 21–Nov 13; test dates Oct 28…Nov 13 (17),
  fits on strictly earlier PT dates only, ≥ 200 training rows.
* Unit residual: for a (game, market kind, who) ladder with settled rungs, e = Σ_rungs (y − mid) ("rungs cleared minus rungs implied").
  Prop kinds: NBA P/R/A/T3, NHL G/P (R19 map); 'who' = the Kalshi player code (ticker part 3). TOTAL: who = ''.
* Features use only ladders whose PT date is strictly earlier than the row's own PT date (outcomes known before that slate).

## Common model (identical to R18/R19)
B: logit P(YES) = a + b·logit(mid), mid=(yes_bid+yes_ask)/2 clipped .01–.99. C: B + c·f. Logistic, ridge 1e-6, identical rows.
Bets: YES if p_C − yes_ask − fee(yes_ask) > .02, else NO if (1−p_C) − no_ask − fee(no_ask) > .02; ask ∈ [.05,.95], ask−bid ≤ .06;
fee = ceil(7p(1−p))/100; ROI = Σ(payoff−ask−fee)/Σ(ask+fee). Game-clustered bootstrap 4,000 reps, numpy seed 20; p = share of reps ≤ 0;
95% percentile CI. One BH family q = .10 over all 16 endpoints (a: ΔLL C−B per row; b: bet ROI > 0).

## Hypotheses
| ID | Rows | feature f (row dropped if NA) |
|---|---|---|
| R20-01 | NBA player prop rungs | player identity residual: Σe / (n + 3) over the same player's earlier ladders of the SAME kind (n ≥ 1) |
| R20-02 | NHL player prop rungs | same as R20-01 |
| R20-03 | NBA player prop rungs | last-game surprise: e of the player's most recent earlier ladder of the same kind |
| R20-04 | NHL player prop rungs | same as R20-03 |
| R20-05 | NBA player prop rungs | market regime: mean of (y − mid) over all settled same-sport same-kind rungs on the 3 PT dates before the row's date (≥ 100 rungs) |
| R20-06 | NHL player prop rungs | same as R20-05 |
| R20-07 | NBA TOTAL rungs | team-total residual: Σ over the two teams of [Σe_TOTAL / (n + 3)] over each team's earlier games (both teams n ≥ 1) |
| R20-08 | NHL TOTAL rungs | same as R20-07 |
Teams for R20-07/08 = R19 TEAMS split of the Kalshi event code (spread-suffix exact rule). Not tested: per-kind splits, other shrink
constants, other lookbacks (descriptive c_by_date only).

## GO rule (promotion) — unchanged from R19
GO iff (a) and (b) both q ≤ .10, both 95% CIs exclude 0 favourably, ≥ 200 bets and ≥ 60 bet games, and ΔBrier C vs B favourable.
Passing q/CI but missing size floors = PAPER_LEAD (forward prereg only, never promoted). Otherwise NOT_GO; 0-row joins = EMPTY.
No change to features, shrink constants, lookbacks, thresholds or cohorts after seeing outcomes. GO → flag-gated live use on the next
slate plus NEGATIVE_RESULTS, data/iteration/CHANGELOG.md, docs/REBUILD.md entries and the full test suite.
