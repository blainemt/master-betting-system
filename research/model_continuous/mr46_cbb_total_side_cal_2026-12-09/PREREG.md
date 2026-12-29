# MR-46 PREREG: side-asymmetric calibrator for Kalshi CBB total legs (IDEA-284 revived, Ideas run 125)
Written Dec 9 2026 ~9:15 PM PT, BEFORE any outcome-level scoring. Only leg counts and dates of the forward-tracker log were looked at. Paper only.

## Question
Do separate over (YES) and under (NO) logit offsets on the current CBB-total calibrator improve out-of-sample Brier and log loss, beat the Kalshi near-tip mid, and make money at the ask?
Counterargument registered up front: any gain is just movement toward the Kalshi mid (scout: over hit-mid -4.4pp, under +3.3pp; cal_p 2.8pp above mid on overs, 1.7pp below on unders). That removes bad legs but creates no edge at the ask. Only 6 days of data (tip dates Dec 3-9), about 240+ games, so the test is low powered and the discovery window is also the test window.

## Data (frozen definition)
- `research/forward_tracker/log.jsonl`: sport ncaab, market total (KXNCAAMBTOTAL), both sides, source live, model cbb_track_travel_v1_2026-11-30@b7605f8c. Per (ticker, side) the LAST snapshot with logged_at < tip (so the last pregame quote; staleness = tip - logged_at is reported). The log only keeps legs with max(model_p, cal_p) >= 0.70, so the universe is conditional on that.
- Outcomes: `research/forward_tracker/results.jsonl` plus a fresh read-only public Kalshi GET for tip-date Dec 9 and Dec 10 CBB total events not yet in the cache (written only into this folder). Only result yes/no; scalar/void, unfinalized and unsettled legs excluded. leg_grades rows in data/real_kalshi_combos.jsonl are NOT used (they carry no bid, only placed legs, and are not settlements); only used for a coverage cross-check if time allows.
- Test unit: leg. Cluster: game = event ticker. Fee-adjusted return per $1 contract = y - ask - 0.07*ask*(1-ask).
- mid = (bid+ask)/2 of the same side as logged; legs with bid <= 0 or ask >= 1 have no mid and are dropped from every mid comparison (n stated).
- Current calibrator C = logged cal_p (reliability-bucket of model_p, cbb_rel:synthetic_alt_total).
- MR-40 anchored baseline A = min(cal_p, p_anchor) using research/cbb/market_anchor.anchored_side_p (production params w=0.1, sd=16.5318). Approximation: production takes the line from where the ladder mids cross .5; the tracker log has only legs >= .70 so there is usually no crossing. Here the line per game = mean over that game's last-pregame YES-mids m in [0.05, 0.95] of (floor(X)+0.5 - 16.5318*ppf(1-m)) (mid of YES side = m for yes legs, 1-m for no legs). Games with no usable point: A = C. This is not exactly the production anchor; stated in the report.

## Side calibrator S (offset form)
logit(p_S) = logit(clip(C, .001, .999)) + delta_side, one scalar per side (over=YES, under=NO), shrunk toward 0 (NOT toward the mid) by a Normal(0, 0.5^2) prior on delta. Fit: minimize game-weighted log loss + delta^2/(2*0.25) with each training leg weight 1/(number of training fit legs of that game and side) so one game-side counts once; |delta| <= 1.5; fit set = training legs with C >= .75. If fewer than 150 fit legs in a side, delta = 0.
S2 = same offset form applied on top of A (fit on A, fit set A >= .75). S2 is the decision-relevant variant because live already runs A.
Offsets are applied to all test legs of that side (any C), but the primary scored set is defined by the ORIGINAL C >= .75.

## Walk-forward
Tip date d (PT) in {Dec 5, 6, 7, 8, 9}: fit on all settled legs with tip date < d, score tip date d. Daily refit (the requested weekly refit is degenerate because all data is one week). Dec 3-4 are train-only. Legs from each test day pooled.
Primary set P: test legs with C >= .75. Secondary: all test legs; also by side and by C band [.70,.75), [.75,.80), [.80,.85), [.85,.90), [.90,.95), [.95,1].

## Metrics
Per-leg Brier and log loss (p clipped to [.001,.999]). Paired differences S - C, S2 - A, S - A, S - M (M = mid), C - M, A - M, on the subset with a defined mid when M is involved. Game-clustered bootstrap, 2000 draws, seed 20261203 (resample games, ratio of sums), 95% percentile CI. Holm across the 4 primary tests (S-C Brier, S-C logloss, S2-A Brier, S2-A logloss). Descriptive: hit rate minus mean C, mean mid by side/band (replicates scout #271 on the settled, last-pregame set).
Betting set: floor rule min(p, ask) >= .80 and ask >= .825 evaluated with p = C, A, S, S2. Report n legs/games, hit rate, mean fee-adjusted return at the ask with game-clustered CI, plus the subsets S removes and S adds relative to C.

## Pass / kill rules
- PROMOTE-CANDIDATE (forward shadow only, never live from this test): S beats C on Brier AND log loss with CI upper < 0 on set P (Holm-adjusted p < .05), AND S2 beats A on Brier and log loss point estimates with CI upper < 0, AND S not worse than mid (S-M point estimate <= 0 on Brier and log loss), AND any betting claim needs mean fee-adjusted return at the ask >= 0 on the S-qualified set (CI lower bound reported).
- KILL if S-C CI contains 0 or S-M point estimate > 0. If S beats C but S - M >= 0 and returns at the ask are negative, call it "moves toward the mid, no edge": no promote.
- Any result is low confidence by construction (6 days); a pass would require a forward re-check on Dec 10-22 data before use. Round 450, IDEA-211 and the MR-4 sealed shadow look are not touched.
