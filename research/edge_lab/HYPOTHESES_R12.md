# Edge R12 preregistration — 2026-10-31 PT

Commit this file BEFORE constructing R12 predictors, fitting, or computing any
R12 outcome comparison. Six hypotheses / 24 endpoints, one BH family. Zero
network and zero Odds API spend; archived local sources only. All flags OFF.
Part A infrastructure is separate from these statistical tests.

## Review and choice

Reviewed R5–R11 registrations, R10/R11 results and all survivors; negative ledger;
projection protocols/results; iteration scorecards/changelog; paper-angle go/no-go,
news_lag/outside-model reports; plans; matchup FINAL_REPORT and GAP_REGISTER.
No paper GO authorizes promotion. The NHL 66-bet/47-game family is exposed,
repeated evidence, not independent confirmation. Part A now captures that EXACT
R7-05 family into a separate forward ledger; the preexisting R5 freeze is intact.

Novelty search includes compound/convolution/per-play empirical distribution,
marked-play, and binomial thinning in NEGATIVE_RESULTS and prior registrations.
R2 R-DIST used player **game-total** empirical yardage CDFs; NFL v1 uses GLM means
and empirical total residual quantiles. P/P2 used play-type/context regressors,
not a convolution of individual play yardages. R12 instead tests a **compound
play-level projection** against its own identical-mean, identical-variance Gaussian
approximation. This isolates distribution shape beyond two moments, with no
zero-mass/hurdle or dispersion fit. No menu/cross-stat price, margin/grid, clock,
weekday, form-audit or table-stakes feature increment is tested. This is ONE
mechanism across six prespecified football populations, not six independent ideas.

Historical NFL quotes cover >500 games across seasons. Receiving WR/TE and RB
rushing offer a realistic 200-bet/100-game opportunity; sparse RB receiving or QB
rushing may fail size gates. Do not substitute a new hypothesis if they do.
All historical years are exposed: chronological OOS, never blind confirmation.

## Six fixed hypotheses

| ID | Market | Position cohort | Per-opportunity mark |
|---|---|---|---|
| R12-01 | player_reception_yds | WR | Receiving yards per recorded target, including incomplete=0 |
| R12-02 | player_reception_yds | TE | Same |
| R12-03 | player_reception_yds | RB | Same |
| R12-04 | player_rush_yds | RB | Rushing yards per recorded rush, including negative gains |
| R12-05 | player_rush_yds | QB | Same; no invented kneel exclusions |
| R12-06 | player_receptions | WR/TE/RB combined | Completed-catch indicator per recorded target |

## Sources and timing

Read-only `data/odds_hist.db`; R5 safe modal target/outcome/actual observed median
price conventions. NFL regular weeks1–18 only; GSIS player IDs/positions/gameday
from cached weekly NFL tables; unique name/date played-outcome join from
`odds_hist.eval.contracts`. Half-integer targets, >=2 valid sportsbook books,
latest per-book snapshot <=start−5min; actual lower observed median decimal per
side, alphabetical book ties. p0 = median paired multiplicative no-vig Over.
Original modal chosen before outcomes, no remodal after filtering. Exclude ambiguous
IDs, conflicting dates, missing exact historical players, unsafe quotes, missing
played outcomes; absent players are never statistical zeros.

Play data: already-cached nflverse `play_by_play_2020..2025.csv.gz` bodies identified
by URL metadata in `data/raw/nfl_v2/sources/`; no source fetch or cache overwrite.
Only season_type REG, valid GSIS actor IDs, non-null integer gain; target plays
require receiver_player_id, pass_attempt=1 and two_point_attempt!=1; rushes require
rusher_player_id and rush_attempt=1, two_point_attempt!=1. Exclude no-play penalties
(`play_type=no_play`), missing actor/gain/complete indicator as applicable. Retain
negative yardage, genuine zero gains and recorded kneels. Never use current-game
PBP or box features. Validate aggregated receiving yards/receptions/rushing yards
against weekly official totals; mismatches exclude that historical game from
feature histories, never silently repair or scale. A zero-target game can supply
zero opportunity only if weekly played record exists and PBP aggregate agrees.

For each quoted player, use **last25 earlier-day eligible weekly appearances**
(min10), same target position as quoted row, completed regular games only.
Position is the weekly recorded position; no contemporaneous roster certification
is claimed. Historical source revisions/availability vintage are uncertified.
The latest source game date must be strictly earlier than target gameday and
all target quote dates; if a quote predates a history game, exclude that history.
No current-game participation, actual attempts, injury or future survival filters.

Pool all per-opportunity marks from that history (min30 marks). Opportunity count
m = max(1, floor(mean(history opportunity counts)+.5)); no tuning or sampling of
count uncertainty. Require m<=80 and |marks|<=150; otherwise abstain, no truncation.
One empirical discrete PMF (integer marks) supplies m iid play marks. Candidate
raw tail P(sum of m marks > line) is computed by exact finite convolution (FFT
polynomial power permitted with zero-padding to full support, tiny numerical
negatives set0 then normalize). Reception marks are0/1: same convolution gives
an empirical-binomial law. This is a thinning model, not a fitted zero hurdle.

Comparator raw tail: Normal(mean=m*mean(mark), variance=m*populationVar(mark)),
continuity boundary floor(line)+.5. If variance=0, use the exact point-mass tail
for BOTH forecasts. Thus candidate and comparator use EXACTLY the same
opportunity count, marks, mean and variance; no dispersion advantage is credited.
Clip tails [1e-6,1−1e-6]. Independence across plays, fixed projected opportunities,
unmodeled target-depth/game-script changes and sparse tails are explicit limits.

## Frozen fits, policy and inference

Train once on NFL season2023/2024; test2025 REG only. Earlier2020–2022 histories
may supply predictors, never test outcomes. No Oct2026 fitting/testing, no within
holdout refit or tuning. Fit on min500 earlier training contracts/50 games;
otherwise all endpoints unavailable p=1, no rescue population pooling.

Both forecasts: unit logit(p0) offset plus fixed ridge20 intercept and standardized
log(line+.5), plus ONE standardized raw distribution logit contrast
logit(raw_tail)−logit(p0). Base uses Normal tail, candidate uses convolution tail.
Same train-only scaling floor1e-6, z clipped[-5,5], summed LL +10*||beta||²,
L-BFGS-B settings R5. No player effects; no feature/threshold/penalty sweep.
Fits may use all earlier training seasons; all predictor histories are strictly
prior-day. Training rows are not OOF claims.

Policy: side maximizing candidate p_side*actual_median_decimal−1, tie Over;
EV>=.03 AND |candidate−p0|>=.03. One original modal bet/player/game/hypothesis.
No synthetic payout, best-book or alternate line optimization. Real vig retained.

Four endpoints per hypothesis, positive favors candidate:
A = LL(p0)−LL(candidate), all eligible test rows;
B = LL(moment-matched-base)−LL(candidate), same rows;
C = selected flat-unit net median-price ROI;
D = Brier(moment-matched-base)−Brier(candidate), same rows.
Save raw proper scores, W/L, dates/counts, coefficients/scales, exclusions,
source fingerprints, full quote/history and prediction receipts. Report candidate
vs Normal raw tail moments as engineering checks, not new inference.

9,999 PCG64 draws of WHOLE event_id games (sport is always NFL), sorted game IDs,
retain every within-game row; sampled sum gains/profits divided by sampled counts.
Seed20261101+100*h+e (h1..6, e A1/B2/C3/D4). Percentile marginal95%CIs, centered
one-sided p=(1+count(draw_mean−observed>=observed))/10000. Empty, failed,
<30-game or constant endpoints p=1. Exactly ONE BH q=.10 over all24 endpoints,
including unavailable placeholders. Fixed-fit bootstrap omits fit uncertainty.

A positive C with q<=.10 gets R12_SURVIVOR.md, even if NOT_GO. GO requires
>=200 selected bets AND >=100 games, all A/B/C/D q<=.10 with lower95%CIs>0.
No NHL target exists in this round, so any R12 finding is not the recurring NHL
points family (but exposed historical NFL data still need prospective validation).
Promotion additionally requires paired timestamp-safe CURRENT LIVE OOS forecasts
with positive incremental LL/Brier CIs and nonworsening calibration/selector evidence.
Such archived live forecasts are not assumed available: missing means no promotion.
No reconstruction with hindsight. Single pregame snapshots are closing proxies,
not measured entry-to-close CLV. Log every non-GO with flags OFF. No betting paths,
frozen picks or scheduled outputs changed. No replacement/extra tests after results.
