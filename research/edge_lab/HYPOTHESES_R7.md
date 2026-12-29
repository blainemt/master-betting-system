# Edge R7 preregistration — 2026-10-30

Commit this file as `Edge R7: pre-register hypotheses` before any R7 feature,
fit or outcome comparison. Six hypotheses, exactly 24 endpoints; one BH family.
Cached/free local inputs only; no network or Odds API calls and zero spend.

## Prior evidence and novelty

Reviewed README; R1–R6 registrations/results including R5_SURVIVOR; negative
ledger; Oct29 plan, iteration changelog and REBUILD; DEEP/F3 summaries; news_lag,
outside_models and paper go rules. R5-03 is independently frozen in dae5989:
run its unmodified idempotent grader, never refit/backfill. Current paper ledger
is empty. Numeric gap-scan GO lacks verified payouts/close receipts; news lag
has no verified consumption/qualifying selections; outside models has no forward
GO. No existing paper signal authorizes promotion.

Do not repeat D1 schedule/travel, R3 referee/goalie, NBA-factor schedule studies,
W31/49/57 injury/lineup proxies, W37/X4/DEEP movement, F3 geometry, R5/R6
same-player cross-stat ratios, R-ROLE exposure or book-agreement selectors.
The new family measures **other offered players in the same game and same stat**,
using quotes only, without a teammate/position/injury label. It tests market-menu
allocation/context, not current-game box production, own-player composition,
player identity effects, or a synthetic total betting market. Prior registrations
and negative ledger have no exact leave-one-player-out menu sum/HHI/count model.
A menu sum is not a team total or expected game production; incomplete coverage
and sportsbook menu selection are material confounders. Different target markets
below represent scoring depth, rebound competition, creation concentration,
perimeter depth, hockey scoring depth and shot-volume concentration respectively.
These are six fixed market hypotheses, not independent mechanism discoveries.

## Registry

| ID | Sport | Target | Mechanism |
|---|---|---|---|
| R7-01 | basketball_nba | player_points | Offered scoring depth |
| R7-02 | basketball_nba | player_rebounds | Offered rebounding competition |
| R7-03 | basketball_nba | player_assists | Offered creation concentration |
| R7-04 | basketball_nba | player_threes | Offered perimeter depth |
| R7-05 | icehockey_nhl | player_points | Offered hockey scoring depth |
| R7-06 | icehockey_nhl | player_shots_on_goal | Offered shooting concentration |

## Population and feature definition

Inherit R5 target modal-contract/outcome/regular-season logic (`r5_run.panel` with
no auxiliary), latest-safe quotes >=5 min prestart, >=2 valid sportsbook books,
half-integer target strikes, unambiguous played joins. Missing/DNP/uncertified
regular games abstain. Read odds_hist.db with mode=ro, explicit read transaction;
raw boxes are outcomes only. Train once on season-start 2023/2024, test completed
season-start 2025 only (July boundary); no October 2026 tests. All these seasons
are previously exposed: chronological OOS, never blind confirmation.

For each retained target book quote at its own exact snapshot timestamp, build
the same-event/same-market menu from raw prop_lines at **that book and timestamp**.
Exclude every source name equal to target normalized name. Do not require any
other player's outcome, identity, team, played status, or grade. For another name
with multiple offered strikes at this exact time, choose strike with paired
multiplicative no-vig probability closest to .5, tie lower strike. Reject invalid
prices/venues/timestamps as R5 does, and nonfinite/negative strikes. Exactly one
strike per normalized name. Let weights w_j=line_j+.5, n=number of other names,
S=sum(w_j), H=sum((w_j/S)^2). Require n>=4 at each retained book. Books failing
this requirement abstain; require >=2 remaining books, then recompute target
median no-vig and actual median prices on precisely these books. Each candidate
has three extra features: median_book(log S), median_book(H), median_book(log n).
No cross-book union pretending simultaneous menus; exact per-book timestamps
only. Other menus cannot depend on which outcomes can be joined. Save counts,
menu receipts, and all target prices/timestamps; record exclusions before fitting.

Prices: lower observed median actual decimal independently for Over and Under,
alphabetical book tie-break, vig retained. p0=median paired multiplicative no-vig
Over. Preserve R5 pre-outcome modal target strike; no remodal after exclusions.

Base: logit(p0) unit offset + intercept + standardized log(target_line+.5).
Candidate: same base plus the three menu features above. Fixed ridge20 including
intercept; summed binary LL +10*sum(beta^2), R5 L-BFGS-B settings unchanged.
Train-only means/scales, floor1e-6, z clipped +/-5, p clipped [1e-6,1-1e-6].
Minimum train500 rows/50 games. Failed fit means unavailable p=1, no rescue tuning.
No player effects, season refits, threshold/feature sweeps or replacement tests.

## Exact endpoints and decisions

For each ID, A=LL(p0)-LL(candidate), B=LL(base)-LL(candidate), D=Brier(base)-
Brier(candidate) on every eligible OOS row, and C=flat-unit median-price net ROI.
Policy: choose highest candidate p_side*d_side-1, ties Over; select iff EV>=.03
AND abs(candidate-p0)>=.03. One modal player/game/market bet per test. Half strikes
exclude pushes; void/missing excluded, never losses. Report W/L, N/games, all
three forecast scores, cohort dates, coverage, coefficients and hashes.

Whole-game (sport,event_id) clustered bootstrap, sorted IDs, PCG64 9,999 draws,
seed=20261030+100*h+e (h=1..6; e A1/B2/C3/D4). Resample all game rows together,
ratio sampled sums/counts, percentile95% CI. One-sided centered p=(1+number of
(draw_mean-observed)>=observed)/10000. Empty/failed/<30 games/constant contributions
p=1 and remain in family. ONE BH q=.10 over all24 A/B/C/D endpoints, no separate
market or endpoint families. CIs marginal; fixed-fit bootstrap omits parameter
uncertainty. No secondary significance searches.

Write R7_SURVIVOR.md for any positive C with BH q<=.10, even if not GO.
GO requires >=200 selected bets AND >=100 selected games, A/B/C/D q<=.10 and
all lower95% bounds>0, including incremental LL/Brier versus calibration.
Promotion additionally requires timestamp-safe paired **current live** OOS
forecasts with positive LL/Brier improvement lower CIs, corrected in this round;
missing incumbent receipts fail the gate. No hindsight reconstruction. Any
new live-comparison inferential endpoints require preregistration before testing
and recomputation of whole-round BH; none assumed available here. A historical
GO without live superiority remains research/paper. No independent later closes
in this source: no measured CLV claim. No default-OFF hook merely for discovery.
Only a qualifying promotion may alter next-slate live behavior; never frozen
lists/real bets. Append every non-GO with measured versus unavailable distinction.
