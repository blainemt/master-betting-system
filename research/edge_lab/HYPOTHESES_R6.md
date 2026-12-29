# Edge R6 — frozen preregistration, 2026-10-29

Commit with message `Edge R6: pre-register hypotheses` BEFORE constructing panels,
features, fitting, or reading any R6 outcome comparison. Six hypotheses / exactly 24
inferential endpoints; unavailable cells remain p=1. Research only, cached data, no
network or Odds API calls ($0). No live or frozen-list edits.

## Review and novelty

Read README, HYPOTHESES/RESULTS R1–R5, R5_SURVIVOR, NEGATIVE_RESULTS, plan_2026-10-29,
iteration CHANGELOG, REBUILD, news_lag, outside_models and paper-lead status. R5-03
suggests synchronized other-stat prices may describe player type, but did not beat
calibration. Its exact rule is separately frozen prospectively in r5_paper/PREREG.md
(commit dae5989); no new data have been seen for that replication. It is not an R6 test.
News lag has no qualifying selections or proof of model consumption; outside_models
has zero forward captures and no certified GO. Gap-scan numeric GO lacks payout/close
integrity receipts; early-SOG and other paper leads do not meet full GO. No recycled
news/capper/Under-intercept/role/form/dispersion/line-movement/book-agreement tests.

R1 O4 tested points/threes composition; R5 tested points->assists and SOG->points.
R2 distributions and R3 rebound channels used box history. W52 fitted joint Poisson
means across marginal/alt/combo markets, not the following directional main-line
binary residual estimands. None of the six exact ordered feature/target pairs below
appears in earlier registered tests. They test different role/composition mechanisms;
no claim that reversing a pair alone guarantees independent information. Do not
substitute points/threes or rerun R5's pairs. All historical seasons are exposed;
chronological OOS is not blind confirmation.

## Six fixed hypotheses

| ID | Sport | Target | Synchronized auxiliary | Mechanism |
|---|---|---|---|---|
| R6-01 | NHL | player_shots_on_goal | player_points | Points price separates playmaking from shot volume at the same shot strike. Reverse forecast direction of R5-03, distinct target. |
| R6-02 | NBA | player_assists | player_rebounds | Rebounding versus creation prices distinguish frontcourt passing tails. |
| R6-03 | NBA | player_rebounds | player_assists | Creation versus rebounding prices distinguish guard rebound tails. |
| R6-04 | NBA | player_assists | player_threes | Perimeter shooting versus creation prices distinguish catch-and-shoot from initiating roles. |
| R6-05 | NBA | player_points | player_rebounds | Rebounding versus scoring prices describe interior versus perimeter points distributions. |
| R6-06 | NBA | player_threes | player_assists | Creation versus shooting prices distinguish assisted shooting from on-ball creation. |

## Frozen population, estimator and endpoints

Inherit R5 quote/outcome/regular-season rules and r5_run.panel unchanged. Read-only
odds_hist.db and local outcome caches. Train seasons starting 2023/2024 ONLY, completed
2025 season test ONLY (July 1 boundary), no October 2026 tests. Minimum 500 train
contracts/50 games. Source hashes and coefficients retained. Half-integer target,
played unambiguous joins, certified regular season, >=2 valid sportsbook target books.
Latest per-book safe quote >=5 minutes before start; original modal strike selected
before outcomes (book count, closest no-vig to .5, lower strike). Auxiliary metadata
never requires its outcome. >=2 common target/auxiliary books at identical per-book
snapshot times; retain only common books. p0 = median paired multiplicative no-vig
Over. Price independently on each side = lower observed median decimal, alphabetical
book tie break; actual price/book/time retained. Missingness abstains and is reported.

Base: unit logit(p0) offset plus intercept and log(target_line+.5).
Candidate adds log((aux_line+.5)/(target_line+.5)) and logit(aux_p0).
Train-only standardization, scale floor 1e-6, z clipped +/-5, ridge20 including
intercept; summed binary logloss +10*sum(beta^2), fixed L-BFGS-B; clip p to
[1e-6,1-1e-6]. NO player effects, fit updates, hyperparameter search or other features.

Each hypothesis has FOUR primary endpoints, positive = improvement:
A: mean LL(p0)-LL(candidate), all eligible OOS contracts.
B: mean LL(base)-LL(candidate), identical cohort.
C: median-price flat-unit ROI of one fixed policy: choose highest candidate
p_side*d_side-1 (tie Over), require EV>=.03 AND abs(candidate-p0)>=.03.
One modal player/event/target bet/test; no post-hoc side restrictions.
D: mean (y-base)^2-(y-candidate)^2, identical all-contract cohort.
Report all three forecasts' LL/Brier, N/games, W/L, seasons, exclusions and price
receipts. No independent later closing snapshot exists: no measured CLV claim.

Inference: resample WHOLE (sport,event_id) games, sorted IDs, retain every within-game
contract. 9,999 PCG64 draws, fixed seed 20261029+100*(10+h)+endpoint_number, h=1..6,
A=1/B=2/C=3/D=4. Bootstrap ratio of sum gains/profits to sum contract/bet counts;
percentile 95% CI. Centered one-sided p=(1+count(draw_mean-observed>=observed))/10000.
Empty/failed/<30-game/constant-contribution endpoints p=1. Exactly ONE BH q=.10
across all 24 endpoints, including placeholders; no replacement tests or variants.
CIs marginal; fixed-fit bootstrap excludes training-parameter uncertainty.

Report any positive median-price C endpoint with BH q<=.10 as statistical discovery
in R6_SURVIVOR.md, even if underpowered. GO requires >=200 selected bets AND >=100
selected games, A/B/C/D BH q<=.10 and every lower CI>0 (incremental LL/Brier versus
calibration included). A proper-score discovery alone is not a betting GO.
Historical go-qualified findings still need prospective paper replication. Promotion
additionally requires a paired timestamp-safe incumbent LIVE forecast comparison
with positive LL/Brier improvement CIs on this OOS cohort. Missing archived live
forecasts fail that gate; no reconstruction with hindsight. Never promote simply
because a calibration comparator loses. No real-money orders or frozen-file changes.
Every non-GO hypothesis goes in NEGATIVE_RESULTS with measured versus unavailable
verdicts separated. No reruns with new settings after looking at results.
