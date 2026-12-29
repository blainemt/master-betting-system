# Edge R18 preregistration — Kalshi CROSS-MARKET SUM COHERENCE (2026-11-15 ~11:40 AM PT, Grok Bot, no Codex)

Committed BEFORE any R18 feature construction, fit or outcome comparison. Zero Odds API, zero orders, zero network.
Read-only on cached files. Paper only: no frozen lists, bet files, live configs, H_SPREAD / Hunt A / Hunt B watchers or
preregs touched.

## Why this and not the suggested candidates (precheck: research/edge_lab/r18/precheck_grep.txt)
* **H_SPREAD forward test**: its own prereg (grok_work/daily_panel/PREREG_SPREAD_2026-11-14.md) fixes the test set as pooled
  Nov 14+15+16 captures and needs ≥30 games. Nov 14 is graded (35 legs/11 games, −15.6pp [−26.5, +3.7]). Nov 15/16 games have
  not been played (and today's slate settles tonight), so running it now would be an early peek. Left to its own prereg.
* **Leg-category mispricing** (Hunt B) and **news lag** (Hunt A) already ran Nov 14 with their own forward preregs (Nov 14–20 and
  Nov 14–Dec 5). Re-running them as R18 would double-dip. Not retested.
* Do-not-retest list honoured: R15 own-price momentum/open-move/adjacent-rung residual, R16 book-median vs Kalshi on props,
  R17 book-anchored game ladders/finals ratings/Kalshi ML favorites, Hunt B category cells, R2 R-LADDER (cross-BOOK strike
  inconsistency), pace/rest/schedule families.
* **New here**: no prior round used *sum constraints across different Kalshi markets for the same game*. Means add whatever the
  correlation: E[PRA] = E[P]+E[R]+E[A]; team expected points = Σ player expected points; QB passing yards = Σ receivers'
  receiving yards; NHL game goals = Σ skater goals. Kalshi lists these as separate ladders with separate books, so they can
  disagree. Grep for coherence/sum-of-components/PRA-vs-components/team-share returns no prior test.

## Data (frozen before this commit)
* Ladder: research/edge_lab/cache/r18/ladder_last.json = copy of /tmp/hunt_b_last.json (Hunt B extract, last pregame quote per
  Kalshi ladder ticker, read-only scan of snapshots.db on Nov 14 ~10:25 AM PT), sha256 4120d4fb…a999fa.
* Outcomes: research/grok_work/edge_hunts_2026-11-14/hunt_b_settlements.json (cached public Kalshi settlements), sha256
  e501be9a…a958. Rows settled 'scalar' (DNP/void) are dropped (no binary outcome; Kalshi returns fair value).
* Universe: NBA/NHL/NFL games with PT date Oct 21 – Nov 13 that have settlements. COMBO tickers excluded.

## Ladder centre μ (all from Kalshi YES mid = (bid+ask)/2, clipped [.01,.99])
* Multi-rung ladder (≥2 rungs, sorted by line): μ = line where logit(mid) crosses 0, linear interpolation in logit between the
  bracketing rungs. If no rung pair brackets .5, extrapolate from the two nearest rungs only if the slope is negative and the
  extrapolation is ≤ one rung spacing; otherwise μ = NA.
* NHL player goals: λ = −ln(1 − mid) from the 0.5 rung (Poisson mean).
* NHL TOTAL: λ_tot solves P(Poisson(λ) > k) = mid at the rung with mid closest to .5.
* Team identity: player ticker part prefix = team code from the event code (away+home); spread ticker suffix = team code.
* NBA team expected points: T = TOTAL centre; M_t = centre of team t's SPREAD ladder if interpolated (not extrapolated), else
  −M of the opponent if that one is interpolated, else NA. μ_t = (T + M_t)/2.

## Coherence features (raw gaps; then walk-forward residualised)
* g_A (NBA, player-game): μ_PRA − (μ_P + μ_R + μ_A); needs all four ladders. Used raw (no residualisation; theory says 0).
* g_B (NBA, team-game): S_t − μ_t with S_t = Σ μ_P over the team's listed players (n_t of them).
* g_C (NHL, game): Σ λ_goals over listed skaters (both teams, n_g of them) − λ_tot.
* g_D (NFL, team-game): μ_PASSYDS(team QB; if >1 listed QB use the highest) − Σ μ_RECYDS over listed team receivers (n_t).
* g_B, g_C, g_D are incomplete sums, so for each test date d they are replaced by the residual of an OLS fit on unit-rows
  (team-games / games) with PT date < d: gap ~ 1 + anchor + n_listed (anchor = μ_t, λ_tot, μ_PASSYDS). The residual is
  computed for every row ≤ d with that fit. Minimum 30 earlier unit-rows, else date skipped.

## Models (walk-forward by PT date, test d = Oct 28 … Nov 13, fit only on rows with PT date < d, min 200 rows)
* Baseline B (incumbent; live model weight on Kalshi legs ≈ 0 so the market is the incumbent): logit P(YES)=a+b·logit(mid).
* Candidate C: B + c·g (g in the market's natural units: points / goals / yards; same rows).

## Hypotheses / endpoints (ONE BH family, q = .10, 16 endpoints)
| ID | rows priced | feature |
|---|---|---|
| R18-01 | NBA PRA rungs | g_A |
| R18-02 | NBA points/rebounds/assists rungs of players with g_A | g_A |
| R18-03 | NBA player points rungs | g_B (player's team) |
| R18-04 | NBA TOTAL rungs | g_B home + g_B away |
| R18-05 | NHL player goals rungs | g_C |
| R18-06 | NHL TOTAL rungs | g_C |
| R18-07 | NFL passing-yards rungs | g_D (player's team) |
| R18-08 | NFL receiving-yards rungs | g_D (player's team) |
Each has (a) incremental OOS log loss C vs B (mean per row, one-sided, C better) and (b) bet ROI > 0 (one-sided).

## Bets (real executable prices)
Per ticker: buy YES if p_C − yes_ask − fee(yes_ask) > .02, else buy NO if (1−p_C) − no_ask − fee(no_ask) > .02. Ask ∈ [.05,.95],
ask − bid ≤ .06. fee = ceil(7·p·(1−p))/100. ROI = Σ(payoff − ask − fee)/Σ(ask + fee). Control with p_B reported, not tested.
Game-clustered bootstrap (resample games), 4,000 reps, numpy seed 18; p = share of reps ≤ 0; 95% percentile CI. BH over 16.

## GO rule (promotion)
GO iff for one hypothesis (a) and (b) both have q ≤ .10, both 95% CIs exclude 0 favourably, ≥ 200 bets and ≥ 60 bet games,
and Brier C vs B is favourable. R18-07/08 (NFL, ~40 games expected) cannot reach 60 games: they can only be PAPER_LEAD
(same q/CI conditions without the size floor) → forward capture, never promotion. Otherwise NOT_GO, logged in NEGATIVE_RESULTS.
No retuning of extrapolation rule, residualisation, thresholds, windows or cohorts after seeing outcomes.
Descriptive (not tested): the fitted c sign by date, and the share of player-games with |g_A| > 3.
