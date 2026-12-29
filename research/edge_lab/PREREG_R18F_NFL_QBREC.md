# FORWARD pre-registration R18F — NFL QB passing yards vs Σ receiver yards coherence (2026-11-15 ~2:50 PM PT, Grok Bot, no Codex)

Registered BEFORE any forward NFL game is scored. NOT scored now. Paper only: no frozen list, bet file, live config or live model touched.
Origin: R18-08 (RESULTS_R18.md) — only FDR survivor of R18 (rec-yds log-loss +0.0062 [+0.0022,+0.0103], q<.001) but ROI at ask+fee flat
(−0.2% [−18.4,+15.9]) on 15 games / 3 dates, so NOT_GO. R18's own text allows only a new fixed-spec forward prereg. This is that.

## Spec (frozen = exactly R18's definitions, research/edge_lab/r18_run.py at commit f5301875; no retuning)
* Features: g_D(team-game) = μ_PASSYDS(team QB; highest centre if >1 QB listed) − Σ μ_RECYDS(listed team receivers), centres by the R18
  logit-interpolation rule on Kalshi YES mid of the LAST pregame quote per ladder ticker (kalshi_ladder_snapshot, fetched_at < start_utc).
  Residualised by walk-forward OLS gap ~ 1 + anchor(μ_PASS) + n_listed fitted on all team-game units with PT date < test date
  (R18 units Oct 28–Nov 13 are the initial training pool, then forward units as they accrue); minimum 30 earlier units.
* Rows: NFL player_reception_yds rungs (primary, "F-REC") and player_pass_yds rungs (secondary, "F-PASS", reported, not a go criterion).
* Models: B: logit P(YES)=a+b·logit(mid); C: B + c·g. Logistic fit on rows with PT date < test date (R18 rows are the initial pool; ridge 1e-6).
* TEST SET (forward only): NFL games with start_utc ≥ 2026-11-16T09:00Z (PT date ≥ Nov 16) whose last pregame Kalshi quotes exist and whose
  rungs settle yes/no. Nov 15 and earlier games are training only. Rows are scored per test date with fits from earlier dates only.
* Endpoints (2, BH q=.10 across both): (a) mean per-row log-loss gain C vs B; (b) ROI of bets: buy YES if p_C − yes_ask − fee > .02, else NO if
  (1−p_C) − no_ask − fee > .02; ask ∈ [.05,.95], ask−bid ≤ .06, fee = ceil(7p(1−p))/100; ROI = Σ(payoff−ask−fee)/Σ(ask+fee).
  Game-clustered bootstrap 4,000 reps, numpy seed 1815, one-sided p, 95% percentile CI.
* Scoring time: once ≥ 30 forward NFL games are settled, or after the Jan 3 2027 slate, whichever is first; scored ONCE (no interim peeks
  used to decide anything). If <30 forward games by then: INCONCLUSIVE, retire.
* GO (paper → promotion proposal to Blaine only): both endpoints q ≤ .10, both CIs exclude 0 favourably, ≥ 30 forward games, ≥ 150 bets,
  Brier C better than B. Anything else: NOT_GO, retire, log in NEGATIVE_RESULTS. No promotion without a separate approval.
* Capture duty: nothing new to build; existing snapshots.db kalshi_ladder_snapshot recorder must keep running through the window. If a week
  of NFL ladders is missing, record it in the result; do not backfill from other sources.
