# Round 134 preregistration — assists/rebounds joint dependence

Commit this and coaching prompts before reading or scoring the target rows. Paper research only; no orders, RFQs, tickets, protected services, sealed data or model promotion. This tests a previously untested pair, not round 80's marginal cross-stat feature. All seasons have been exposed to research, so this is a developmental chronological replay, not independent OOS evidence. Novelty across the whole adaptive program is not assured.

## Source and split

Use only `../round_37/selected_slice.csv.gz` and select `player_assists` and `player_rebounds`. Discovery fit: 2023-10-24 to 2024-04-14. Frozen validation replays: 2024-10-22 to 2025-04-13 and 2025-10-21 to 2026-04-12. Do not open 2026–27, H_SPREAD forward pool, PREREG_R18F_NFL_QBREC or other sealed pools. The future independent validation and final holdout will be separately preregistered and prospectively collected after this round; their exact date boundaries must be frozen before enrollment and neither will be opened now. Do not falsely treat them as existing cohorts. Quote batch times are not authenticated book clocks, and source selection is conditioned on played, graded players.

## Selection and forecasts

Use round 133's fixed checks: nonempty event ID, game ID, name and date; parseable UTC batch; binary y; finite positive half-integer line; peer and low-margin-book probabilities strictly between 0 and 1. Exclude all duplicated `(event_id,market,name,line)` keys and all ambiguous `(gid,name,market)` groups. Match assists and rebounds on `(gid,name,UTC batch)` one-to-one and require the same event ID and split. Record every exclusion.

Fit separate `LogisticRegression(C=1,solver=lbfgs,max_iter=2000)` discovery OVER marginals using own `logit(p_peers)` and `(p_low-p_peers)/.05`; fail on convergence warning. Compute outcome odds ratio OR=n11*n00/(n10*n01) from discovery only. Any empty training cell fails the test. Freeze models and OR. Solve the fixed-marginal 2x2 joint using 60 bisections for `x*(1-p-q+x)=OR*(p-x)*(q-x)` on the Fréchet bounds. The baseline uses independent product of the same marginals. Evaluate OO, OU, UO and UU separately (assists first), allowing either association sign and either score direction. Clip marginal predictions to [1e-6,1-1e-6], joint values only for scoring to [1e-9,1-1e-9].

## Inference and gates

For each joint outcome, primary effect is mean baseline-minus-challenger binary log loss over pooled replays; positive favors dependence. Report individual replays, n, games, dates, observed event rate, mean forecasts, calibration and Brier. Resample games and dates separately, 3,000 draws, with game seed 1342026+2*cell index and date seed 1342027+2*index. Row-weighted cluster bootstrap 95% percentile intervals, conditional on discovery fits. Two-sided centered game bootstrap p=(1+count(|draw−observed|≥|observed|))/3001. Every split must contain ≥100 pairs, ≥50 games, ≥20 dates and both marginal outcomes; nonzero bootstrap variance required. Non-estimable p=1.

Four predictive and four economic comparisons form the **eight planned test slots**; run all feasible slots and include unavailable tests as p=1 in local BH and BY correction. This correction does not cover the enormous adaptive research history. A developmental lead requires positive pooled gain and both seasonal gains, game/date 95% lower bounds >0, BY q<.10, and challenger Brier no worse. An estimable miss is NOT_GO; an unestimable comparison is NEEDS_FORWARD_DATA. No result can be promoted without a separately frozen truly prospective OOS cohort.

## Economics and 750x scoreboard

The four economic cells require native simultaneous prequote-custodied forecasts, maker offer price, size and status, source and receipt times, compatible rules, complete pregame universe and independent settlement. An offer is an observed offer, not a guaranteed fill; no offer, price or fill is fabricated. For authenticated price P, binary y, fee proxy is `0.07*P*(1-P)`, P&L `y-P-fee`, ROI sum P&L / sum(P+fee); stress price +1 cent and recompute fee, rejecting P>=1. Use game/date clustering and full-family BH/BY. Report unavailable tests as unavailable. A product of single-leg prices is not a maker combo price.

Report model and ask log loss, calibration and fee-adjusted paper ROI by market where authentically available; counts of independent 75–<85% / 85–<95% legs and this round's ≥750x constructs, authenticated maker prices, positive-EV proofs, settlements and hits. Whole-day values are unknown without complete records. Gross 750x/1000x breakeven is 1/750 and 1/1000 before fees; gap to an independently validated actual-fill joint probability is unknown.

## Original future claim

[OURS, OPEN] Shared court time may make assist/rebound over outcomes dependent even after calibrating each marginal, but role competition or a maker's dependence pricing may reverse or remove any advantage. A separately frozen prospective, schedule-complete study including DNP/void rules, original timestamps, actual sized native maker offers, game/date clusters, both directions, all four cells and cost stress can falsify practical improvement if its 95% date-cluster interval for gain lies inside ±.002 log-loss units, with no positive fee-and-stress economic result after BY correction. Require a separately sealed final cohort before promotion; this historical replay establishes no causal mechanism or execution.
