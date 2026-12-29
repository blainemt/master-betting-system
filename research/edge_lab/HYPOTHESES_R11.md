# Edge R11 preregistration — 2026-10-31

Commit this file before constructing features, fitting or testing R11. Six hypotheses,
24 inferential endpoints, one BH family. Offline local cached sources only; zero
network/Odds API calls/spend. Research only; all proposed flags OFF.

## Review and novelty

Reviewed R5–R10 registrations, R9/R10 results, R5/R7/R8/R10 survivors,
NEGATIVE_RESULTS, projection registrations/results, iteration scorecard/changelog,
Oct31 paper-angle review, news_lag/outside_models, plans, matchup Oct30 FINAL_REPORT
and gap register. Current blend refit and NHL split-TOI fallback are live; neither
is our historical comparator. No new paper GO. R10-05 repeats the exposed 66/47
NHL points family. Audit the frozen forward ledger separately without refit/backfill.

Do not repeat menus/cross-stat, margin-grid, clock/weekdays, form/table-stakes
increments, schedule/travel, lineup proxies, early-clinch, calibration stacking,
Kalshi floor/book comparisons or player residual dispersion. R2 R-DIST explicitly
excluded zero inflation; W39 estimates NB dispersion, W43 estimates exact-strike
hit rates. None tests an explicit zero hurdle conditional on the same NB projection.
Here a player's frequency of a **played zero-stat game** modifies only the zero mass
and rescales the unchanged positive NB tail. No DNP/absence is a statistical zero.
This is one distribution mechanism across six markets, not six independent ideas.
No causal role/participation interpretation. The hurdle changes the unconditional
mean as well as zero mass; no claim of a mean-preserving distribution comparison.

## Six hypotheses and data

R11-01 NBA player_points; R11-02 NBA player_rebounds; R11-03 NBA player_assists;
R11-04 NBA player_threes; R11-05 NHL player_points; R11-06 NHL player_shots_on_goal.
Hypothesis: the hurdle correction adds forecast and executable-price value beyond
an otherwise identical NB-augmented market model.

Reuse r5_run.panel (no auxiliary), safe_outcomes, regular_games, quote validation:
certified regular played games, unambiguous identities, original pre-outcome modal
half-integer strike, >=2 valid sportsbooks, latest safe quotes >=5 minutes prestart.
Price per side is lower observed median actual decimal, alphabetical book tie;
p0 is median paired multiplicative no-vig Over. Retain exact quote receipts.
Use URI mode=ro databases and short read snapshots; no shared output writes.

Fit seasons starting 2023/2024 only, test completed 2025 season only (July boundary).
No October2026 fitting/testing. Previously exposed history: chronological OOS,
not blind confirmation. Training priors use certified regular box appearances
from 2023-07-01 through 2025-06-30 only, requiring >=500 rows. For each market
L=training-box mean; alpha=max(.0001,(training-box population variance-L)/L^2).
No player-specific dispersion fit, alternate source or hyperparameter sweep.
For EVERY train/test contract, history is last25 certified regular appearances
of the player with box UTC date STRICTLY earlier than earliest retained quote's
UTC date. At least10 appearances, including earlier test-season appearances as
features only. Training priors must additionally precede the entire test season;
training-feature priors are fit on the training seasons (standard joint training,
not claimed to be training-row OOF). All fitting and priors exclude test labels.
Require nonnegative integer actuals in history; missing stats/ambiguous duplicates
abstain, never impute zero. History uses full boxes, not just quoted players.

mu=(sum(history)+10*L)/(n+10). NB size=1/alpha, success=size/(size+mu).
zNB=P_NB(X=0), pNB=P_NB(X>line).
zH=(count(history==0)+25*zNB)/(n+25).
pH=(1-zH)*pNB/(1-zNB). Clip probabilities to [1e-6,1-1e-6].
Base predictors: log(line+.5), logit(pNB)-logit(p0).
Candidate adds logit(pH)-logit(pNB). Both use unit logit(p0) offset plus intercept;
ridge20 all coefficients, train-only standardization floor1e-6, z clipped +/-5,
L-BFGS-B r5 settings. Minimum500 train contracts/50 games. Failures abstain, p=1.
No player intercepts or refits. Raw box retrieval vintage is uncertified: outcomes
of strictly earlier games treated as historically public, no news-vintage claim.

## Endpoints, inference and decision

A=LL(p0)-LL(candidate); B=LL(base)-LL(candidate); D=Brier(base)-Brier(candidate),
all identical eligible OOS contracts. C=flat-unit actual median-price ROI of fixed
policy: choose maximum candidate p_side*decimal-1, ties Over, EV>=.03 AND
abs(candidate-p0)>=.03. One bet/player/game/market/test. No side-only restriction,
threshold search, substitute tests or best-book sensitivity.

9999 PCG64 WHOLE-game bootstrap draws retaining every contract in sampled games;
ratio sampled sums/counts, percentile marginal95%CI, centered one-sided
p=(1+count(draw_mean-observed>=observed))/10000. Seed=20261101+100*h+endpoint_number
(h=1..6; A=1,B=2,C=3,D=4). Empty/<30games/constant endpoints p=1. One BH q=.10
across ALL24 endpoints, including unavailable placeholders. Fixed-fit bootstrap
omits training uncertainty. Persist prices, history IDs/dates/values, priors,
coefficients, exclusions, source hashes, predictions, all24 p/q and split bounds.

Report any positive FDR endpoint; write R11_SURVIVOR for any positive median-price
C q<=.10, even if underpowered. Existing GO: >=200 bets AND >=100 selected games,
all A/B/C/D q<=.10 and all lower95%CIs>0, plus prospective frozen replication.
Promotion additionally needs paired timestamp-safe CURRENT LIVE forecasts with
both LL/Brier gain CIs>0, nonworsening calibration/selector evidence. Missing live
archives fail promotion, never reconstruct incumbent with hindsight. No independent
later close here: closing proxy only, no measured entry-to-close CLV. Any survivor
is research/paper until all gates pass. Otherwise log all six negatives, flags OFF.
Run full pytest at end, commit own files only, no push; never alter frozen picks,
real bets, placement paths or scheduled outputs.
