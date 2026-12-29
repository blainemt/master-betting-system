# PREREG — NCAAB miss fixes (Dec 8 2026, written before any arm was scored)

Owner: Model Researcher. Paper first. No live change unless the pass rule below is met. Commit hash of this file = the lock.

## What failed (context, not evidence)
Dec 8 settled tickets all died on NCAAB legs: Bucknell@UMBC total 100 (alt OVERs 119.5-122.5 priced model .96-.97; DK main 142.5; model mean 151.4, sd 16.8); Bethune-Cookman@Virginia total 112 (main 153.5); favorite-wins-by-N NO legs where the favorite covered (Syracuse by 24, Hofstra by 10, Evansville). Earlier: Dec 4 six CBB overs; MR-39: CBB overs -9.2pp vs unders, CBB ML -10.9pp vs own p.

## Disclosure of contamination
I (the researcher) was told the Dec 3-8 failure examples before writing this. So **Dec 6-8 is NOT a blind holdout**; it is a confirmatory check only. The blind test is **L1** (historical games: fit seasons 2024-2026, score the 2026-27 season through Nov 28 2026, n~1,500 games). L1 residual RMSEs were already published (cbb_track REPORT) but none of the arms below were scored on it.

## Model being repaired (documented, read-only)
Shadow forecaster `research/cbb_track_2026-11-30/shadow_capture.py` -> `forecasts.jsonl`: per game mean_margin, mean_total (v2 opponent-adjusted ridge, no odds), sd_margin, sd_total. Live shadow uses constant sd_total 16.8 and sd_margin 11.8 for teams with 9+ games (17.8 / 15.5 for younger teams). Leg p (`model_p`): normal, continuity-corrected `gt_probability(mean, sd, strike)`; total YES p = P(T > floor(X)+.5); spread YES p = P(M > X) with ties removed. NO = 1 - YES. `research/live_snipe/dec0X_hp/cbbpool.py` then maps model_p through the regular-season reliability table (`research/cbb/regular_cohort.py`) -> p_cal; `build5.py` sets CBB cal_use = min(ask, p_cal) (- 0.02 for spread/total in the dated builder) and gates CBB on cal_use >= floor; NBA/NHL gate on p_adj.

## Data
- L1 historical: `research/cbb_track_2026-11-30/data/forecasts.parquet` (finals, v2 means incl. travel adj = new_mean_*; per-game sd). Fit: seasons 2024, 2025, 2026. Score: season 2027 (Nov 1-28). Closing lines for arm (f): `data/cbb/closing_lines.parquet` (priority-1 close per game).
- L2 live tracked panel: last shadow quote >= 30 min before tip, every total (YES=Over, NO=Under) and spread (YES=team wins by over X, NO) and ML rung, PT dates Dec 3-8, finals from ESPN public scoreboard. Built by `build_panel.py`.
- L3 placed tickets: `accept_fill` events in `data/real_kalshi_combos.jsonl`, Dec 3-8, graded by Kalshi result cache else ESPN final; pooled all-sport legs for arm (d) use the same results caches.
- Games not final at scoring time are excluded (Dec 8 evening games are partly unfinished; all numbers are as of the run time printed in results).

## Arms (all fit on fit data only; parameters frozen in results.json)
(a) Fat tails: standardized residual z=(final - mean)/sd, fit location 0 and a scale s with Student-t df nu in {4,6,10,20,inf} by max likelihood, separately for total and margin; also a plain inflated-sd normal (nu=inf). The arm with best fit-set log likelihood is the candidate. p uses t CDF at (X'-mean)/(s*sd).
(b) Tail cap by distance: miss-probability multiplier m (>=1) so side p = 1 - min(1, m*(1-p_model)) for p_model >= .75, m fit by max likelihood on the fit set separately for total and margin sides. Equivalent to capping p as a function of distance d=|X-mean|/sd.
(c) Over/under asymmetry: mean shift delta applied to total-OVER legs (delta_o) and to total-UNDER legs (delta_u), and to favorite-covers spread legs (delta_s), each fit by max likelihood; legs on the other side keep the baseline.
(d) Gate: keep a leg only if p_cal > side ask (variant: p_cal > ask + taker fee). L2 tracked NCAAB legs with p_cal >= .75, and pooled across NBA/NHL/NCAAB placed legs Dec 3-8 (cal_use as logged vs ask).
(e) Ticket cap: at most k tickets containing the same college game, processed in fill-time order on placed tickets, primary k=2 (descriptive k=1,3,5).
(f) Extra (declared before scoring): market-anchored mean: mean' = line + w*(model_mean - line) with line = closing total (or -home_spread for margin), w and a fresh sd fit on fit seasons. Motivated by Bucknell: model 151.4 vs book 142.5.
Residual sd report: true residual sd of final - mean (and of final - closing line) by season/month vs the sd the model uses, kurtosis, and tail frequencies z < -2, -2.5, -3 vs normal.

## Metrics
S75 = legs whose baseline p >= .75 (L1: p_model; L2/L3: p_cal). Per arm: hit minus p by band [.75,.85), [.85,.92), [.92,.96), [.96,1]; log loss and Brier delta vs baseline on S75 and on all rung-sides; on L3 placed legs, share of misses vs share of hits removed and survivor hit rate. L1 baseline = served normal (per-game sd); L2/L3 baseline = p_cal and arm composition is p_final = min(p_cal, p_arm(model)) (arms can only lower p; a gate drops legs).
Game-clustered bootstrap (resample games), 2000 draws, seed 20261203. Holm over each family: Family 1 = {a, b, c, f} on L1 S75 delta log loss; Family 2 = {d_NCAAB, d_pooled, e_k2} on survivor-hit-rate minus baseline-hit-rate (placed legs) / removed-miss share minus removed-hit share.
Day splits: L2 params from L1 fit (primary) and from Dec 3-5 (secondary); score Dec 6-8; also leave-one-day-out over Dec 3-8 (params fit on the other days).

## Pass rule (promotion)
Arm passes only if ALL: (1) L1 2027 S75 delta log loss 95% CI upper < 0 and Holm-adjusted p < .05; (2) L2 Dec 6-8 delta log loss point estimate < 0 and S75 survivors hit rate >= baseline hit rate; (3) no p band moves farther from calibration (|hit - p| in band not worse by > 2pp) on L1. Gates (d, e) pass if survivors hit more with CI lower bound > 0 after Holm AND removed legs' miss share > removed hit share. Otherwise: report, no promotion. Anything promoted: env kill switch, tests, commit with audit fields, note file.

## Counter-arguments stated up front
- Historical residual sd (16-17 total) is close to the served 16.8, kurtosis small: Bucknell may just be a ~3 sigma draw, in which case no distribution fix helps and the right answer is fewer simultaneous deep-rung overs (arm e) and market anchoring (f).
- L2 has ~200 games and ~6 days; clustering by game still leaves day effects. Expect arms to be underpowered; L1 is the real test.
- p_cal already shrinks .96 to ~.86-.88 (MR logs), so remaining errors may be correlation (many rungs of one game) rather than marginal calibration.
