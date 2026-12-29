# Edge R17 preregistration — Kalshi GAME-LINE ladders vs book-anchored / finals-rating prices (2026-11-15 ~8:45 AM PT, Grok Bot, no Codex)

Committed BEFORE any R17 feature construction, fit or outcome comparison. Zero Odds API, zero orders; data on disk only
(read-only sqlite). Paper only: no frozen lists, bet files, H_SPREAD prereg/watchers, Hunt A/B watchers or live files touched.

## Why this is new (precheck: research/edge_lab/r17/precheck_grep.txt)
* R16 (book median vs Kalshi) used **player props only** at the exact strike; game lines were not in it.
  Its "do not retest" line is scoped to props data.
* Hunt B (Nov 14) scanned the last Kalshi SPREAD/TOTAL quote by price bucket, rung **relative to Kalshi's own
  50% rung**, fav/dog, age and width. It never used an external anchor. So "favorite-longshot by price bucket on game
  lines" and "NHL total by distance from Kalshi's center" are already covered, and R17 does not retest them.
  The Kalshi game **moneyline** (line_snapshot source='Kalshi', market='ML') was not in Hunt B (ladder table has
  no ML), and grep for Kalshi ML/KXNBAGAME/KXNHLGAME in NEGATIVE_RESULTS returns 0 lines.
* F2/F4 (Oct 29–30) tested a C1 Normal/Poisson/Skellam *model-shrink* on 55 games and graded loss only. They did not
  compare against the Kalshi ask with a book-anchored ladder, and they had no bet endpoint.
* NBA/NHL team-rating (Elo/logistic) game models were **untestable vs market** (NEGATIVE_RESULTS line 17: free
  archive ends 2022). This season's Kalshi ladder + finals make the first market-holdout test possible.
* Not retested: rest/travel/schedule on game lines (G-family, NFL situ, NS1), pace on props (R-PACE, R1),
  CLV-from-model (grok ledger), Kalshi momentum/open-move/ladder residual (R15), H_SPREAD (own prereg).

## Universe
Kalshi KX{NBA,NHL}SPREAD / KX{NBA,NHL}TOTAL ladder tickers, last pregame quote per ticker (kalshi_ladder_snapshot,
fetched_at < start). Kalshi ML: last pregame line_snapshot source='Kalshi' market='ML' (American price → ask prob;
no bid is stored, so the width rule does not apply to ML). Games Oct 21 – Nov 14 PT with ESPN finals in
master.db `events`. Outcome computed from final scores (TOTAL: home+away > strike; SPREAD: named team margin >
strike; ML: winner). This is cross-checked against cached Kalshi settlements (hunt_b_settlements.json) where they overlap.
A mismatch rate > 1% aborts the run.

## Anchors (as-of; timestamp-safe)
Book state per event = the latest fetch per book (Pinnacle, FanDuel, Bovada) with fetched_at ≤ the event's earliest
last-Kalshi-quote time and < start. Per book, de-vig multiplicatively. Main total/spread = the two-sided pair with
no-vig closest to .5. The median across available books is taken (≥1 book required; ≥2 is reported as a count).
* NBA TOTAL: μ_T = L + σ_T·Φ⁻¹(p_over). P(total > k) = 1 − Φ((k − μ_T)/σ_T).
* NBA SPREAD: home-margin mean μ_M = −L_home + σ_M·Φ⁻¹(p_home_cover). P(team margin > k) via Normal(σ_M).
* NBA/NHL ML (book): median no-vig home win prob.
* NHL TOTAL: λ from P(Poisson(λ) > L) = p_over. NHL SPREAD: Skellam(μh, μa), μh+μa = λ, split solved so that
  P(S>0)+½P(S=0) = book ML no-vig home. P(team wins by > k) = P(±S ≥ k+½).
* σ_T, σ_M walk-forward = sqrt((n·s² + 20·prior²)/(n+20)), with s the residual SD of earlier-PT-date games vs the
  median book μ. Priors are fixed a priori: σ_T 18, σ_M 13.
* Ratings (R17-07/08): ridge on completed games with PT date < d only:
  pts_home = μ + h + o_H − d_A and pts_away = μ + o_A − d_H, penalty 10 on each o/d (NBA points, NHL goals).
  The resulting μ_T/μ_M (NBA Normal, same σ) or μh/μa (NHL Skellam/Poisson) price every SPREAD/TOTAL/ML contract.

Feature g = logit(p_anchor) − logit(mid), where mid = Kalshi YES mid (ML: ask_yes-implied, de-vigged across both sides).
Clip all probabilities to [.01,.99].

## Models (walk-forward by PT date, d = Oct 28 … Nov 14)
Fit on all rows of that sport/market family with PT date < d (minimum 200 rows, else the date is skipped).
* Baseline B: logit P(YES) = a + b·logit(mid).
* Candidate C: B + c·g. Same rows (g non-NA). Live incumbent for Kalshi legs = the market (model weight ≈ 0 in the LOGO
  blends; Nov 13–14 real-leg blend weight 0), so B is the incumbent comparator.

## Bets (real executable prices)
Per ticker, buy YES if p_C − yes_ask − fee(yes_ask) > .02, else buy NO if (1−p_C) − no_ask − fee(no_ask) > .02.
Requires ask ∈ [.05,.95]. Ladders also require ask−bid ≤ .06. fee = ceil(7·p·(1−p))/100.
ROI = Σ(payoff − ask − fee)/Σ(ask + fee). The control uses p_B (reported, not tested).

## Hypotheses / endpoints (ONE BH family, q = .10, 17 endpoints)
| ID | family | rows |
|---|---|---|
| R17-01 | NBA TOTAL, book-anchored Normal g | ladder |
| R17-02 | NBA SPREAD, book-anchored Normal g | ladder |
| R17-03 | NHL TOTAL, book-anchored Poisson g | ladder |
| R17-04 | NHL SPREAD, book ML+total Skellam g | ladder |
| R17-05 | NBA ML, Kalshi vs book median no-vig g | ML |
| R17-06 | NHL ML, Kalshi vs book median no-vig g | ML |
| R17-07 | NBA finals-ridge rating g (SPREAD+TOTAL+ML pooled) | all |
| R17-08 | NHL finals-ridge rating g (pooled) | all |
Each has (a) an incremental OOS log loss endpoint, C vs B (one-sided, C better), and (b) bet ROI > 0 (one-sided).
* R17-09 (single endpoint): Kalshi ML favorite-longshot, NBA+NHL. Buy the YES side with ask ∈ [.65,.95] at ask+fee,
  no model. ROI > 0 one-sided. (Bürgi/Deng/Whelan predict > 70¢ contracts earn a small positive.)
Game-clustered bootstrap (resample games), 4,000 reps, numpy seed 17. p = share of reps ≤ 0; 95% percentile CI.

## GO rule (promotion)
GO iff, for one hypothesis, (a) and (b) both have q ≤ .10, both 95% CIs exclude 0 in the favorable direction, there are
≥ 200 bets and ≥ 60 games, and Brier for C vs B is also favorable. R17-09 can only become a *paper* angle: it has no model to
promote, and it needs q ≤ .10, a CI excluding 0, and ≥ 100 games. Anything else is NOT_GO and is logged in
NEGATIVE_RESULTS. No retuning of priors, penalties, thresholds or windows after seeing outcomes.
