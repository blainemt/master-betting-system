# Pre-registration: paper:news_opp (news-conditioned opportunity layer, forward CLV)

Registered 2026-10-21 ~13:05 PT before any news_opp row was computed or frozen. Frozen; amendments need a dated addendum and a new cohort tag.

## Why
Methods M1 (342 tests) and engine R1 context: the close absorbs everything we model; edge must come from information the close
lacks *at the time we bet*. Actual minutes explain ~30% of NBA points error and ~74% of NFL receptions error, so a teammate
ruled out is the largest single opportunity shock. The vacated-usage lab already showed the redistribution improves
projections (NBA points top-2-usage-absent MAE lift 0.094 [0.069, 0.119]) but the **close** already prices it
(real-close gate failed). Hypothesis: venue prices captured *before* the news, and still unchanged after it, are stale in the
direction of the redistribution; measured by CLV against the later sharp price, not by outcomes alone.

## Trigger (frozen)
- `news_event` rows (recorder) with kind `injury_status` and new_status in {out, doubtful}, or lineup scratches already emitted by
  the detector; sport NBA first (NHL/NFL use the same code path once their opportunity coefficients exist; each sport is its own cohort).
- Event start >= now + 3 min (pregame only, enforced again by `edge_log.log_legs`).
- Absent player must be a rotation player: >=3 of last 5 team games, prior-5 mean minutes >= 15 (vacated.rotation rule).

## Opportunity model (frozen; coefficients fit on seasons 2023-24 and 2024-25 only)
- Survivors = same-team rotation players not on the out/doubtful list.
- Allocated minutes a_i = vacated.allocation(player, peers, absent, 'minutes') (conserves the absent player's prior-5 mean minutes,
  same-position weight 2), capped so own minutes <= 42.
- Pass-through beta (realized change in survivor minutes vs. their prior-5 mean, regressed on a_i, no intercept, by position group
  G/F/C) fit on earlier seasons from box scores, where the absence is a box-score DNP of a rotation player (proxy, stated).
- Stat delta d_i = beta * a_i * rate_i, rate_i = player's prior-10 per-minute stat (points, rebounds, assists, threes), EB-shrunk to
  position mean with 100 pseudo-minutes. Multiple absences: sum of allocations.
- Historical validation (descriptive, not a betting test): 2025+ survivor rows on absence games, MAE of minutes and of each stat for
  (prior-5 mean) vs (prior-5 mean + delta). Reported with game-clustered CIs.

## Pricing at news time (frozen)
- Venue quote: latest capture strictly before news first_seen_at, same event/player/market/line, and no changed capture since
  (stale). Venues: Dabble, Underdog, FanDuel, Bovada, Kalshi (ask). Pinnacle is reference, never target.
- Pre-news anchor fair p0 at the venue strike: Pinnacle exact strike, else FanDuel+Bovada median (same rules as paper:gap_scan),
  last capture before news. NB mean mu0 solved to p0 with the frozen dispersion artifact (`models/lab/artifacts/kalshi_alt_dispersion.json`).
- Updated fair p1 = P(X > L | mu0 + d_i). Side = sign(d_i). Freeze iff p1(side) - venue_break_even(side) >= 0.03 and
  |d_i| >= {points 1.0, rebounds 0.5, assists 0.5, threes 0.3}.
- Tag `paper:news_opp`, `news_event:<id>`, `venue:<name>`, delta, beta, p0, p1, quote ages.

## Evaluation and go rule
- Primary metric: CLV = sharp fair at the same strike at the last pregame capture (same method as entry) minus entry venue
  break-even; CLV win = > 0. Secondary: hit rate and per-leg ROI at venue break-even; market-move calibration slope
  (sharp fair change after news regressed on our p1 - p0).
- GO: N >= 200 settled, CLV win-rate 95% CI excludes 50% favorably, ROI CI lower > 0, >= 30 distinct news events. Stop: N >= 100
  and CLV win-rate CI upper < 50%.
- Guards carried from M1 lessons: DNP/void legs graded void (never losses), exclude survivors who themselves become out before
  start; tiny cells (< 10 games) never report p-values; bootstrap p uses (1 + #draws <= 0) / (reps + 1).
