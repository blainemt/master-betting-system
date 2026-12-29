# Edge R13 preregistration — 2026-10-31

Commit this document BEFORE constructing R13 panels, fitting or testing. Six
hypotheses; one 24-endpoint BH family. Offline caches only, zero Odds API spend.
No production hooks, placement paths, frozen lists/bets or scheduled outputs.

## Review and choice

Reviewed the complete negative-ledger index (3423 lines before R13), R5–R12
registrations, R10–R12 results, every survivor, forward protocol, projection
protocols/results, iteration scorecards/changelog, paper status, news_lag,
outside_models, plans and matchup FINAL_REPORT/GAP_REGISTER. R9–R12 add no
independent edge. R7's NHL points 66/47 family is FROZEN: never evaluate it here.
Start forward capture: 12 entries, 0 settled, 0 added.

Rejected repeats: menus/cross-stat, margin grids, clock/weekday, count hurdle /
dispersion, NFL compound shapes/intensity, form/table-stakes feature increments.
Matchup E already tested early-clinch CDF/half-safe features. Matchup N already
tested announced OUT/on-off, minutes mixtures, role/opponent archetypes and
shot location. R3/NS1 already tested arena-assist scoring and situational factors.
Thus the examples are not all new. No new absence labels are inferred from DNPs.

The untested modeling direction is a **crossed player × opposing-franchise
identity interaction**, conditional on separate player, team and opponent main
effects. R5 player identity cannot represent an interaction. R-DVP/N role-defense
and archetype-history pool players/teams by observed style; they do not fit these
specific pair coefficients. This is a relational parameterization, not another
form/pace/defense/rotation input screen. It is predictive, not a causal matchup
claim. Shared players/games mean the six hypotheses are correlated. Fixed ridge
shrinkage is essential given sparse repeated matchups. NBA targets have hundreds
of OOS games; NHL SOG is an intentionally lower-power extension. PRA may have
sparse actual quotes: preserve unavailable endpoints rather than replace it.

## Six hypotheses

| ID | Sport | Target |
|---|---|---|
| R13-01 | basketball_nba | player_points |
| R13-02 | basketball_nba | player_rebounds |
| R13-03 | basketball_nba | player_assists |
| R13-04 | basketball_nba | player_threes |
| R13-05 | basketball_nba | player_points_rebounds_assists |
| R13-06 | icehockey_nhl | player_shots_on_goal |

No NHL points panel, forecasts or historical selection overlap test is permitted.

## Population and pregame identities

Use unchanged R5 regular-season/outcome/modal quote adapter, read-only SQLite.
Train once season-start 2023/2024, test completed 2025 (July boundary); never
October 2026 outcomes. All history is exposed: chronological OOS, not blind.
Target half-integer modal strike; >=2 distinct valid sportsbooks; each latest
quote >=5min before scheduled start. p0 is median paired multiplicative no-vig;
side payouts are independently LOWER OBSERVED median decimals, alphabetical
book ties, retaining actual book/time/price. No synthetic/best-price payouts.

Own last-known franchise comes from strictly earlier completed regular-game
boxes, never the target box. Cutoff is the earliest of target UTC date and all
retained quote UTC dates; source date < cutoff. Require two latest earlier
appearances with identical franchise, latest <=14 calendar days before cutoff.
Both are prior played appearances, not inferred absences or injury reports.
Normalize team names to lowercase alphanumerics, plus explicit LA Clippers /
Los Angeles Clippers, LA Lakers / Los Angeles Lakers aliases. Prior NHL team
name = placeName + commonName. Require every retained quote to agree on home
and away; last-known team must match exactly one. Other quoted team is the
**inferred opponent**. Unmatched/ambiguous/stale/short histories abstain.

This last-known-team proxy can be wrong after a trade between the two listed
teams. It is nonetheless pregame-computable; do not consult target participation
to repair it. This and uncertified historical box revision timestamps prevent
claiming as-issued roster or current-live certification. Retain two full source
receipts for every row. No current-game minutes, stats, starter/absence information
or future membership enters predictors. Target box supplies outcome/regular
eligibility only, as in prior rounds.

## Frozen estimator and policy

Base: unit logit(p0) offset, intercept, standardized log(line+.5), home indicator,
and one-hot player ID, last-known own franchise, inferred opponent franchise.
Candidate: same terms plus one-hot (player ID, inferred opponent) pair. Admit
pair columns only with >=3 distinct earlier training games; test unseen/rare
pairs have zero interaction. All categorical dictionaries fit on TRAIN ONLY;
unseen categories zero. Line train-only std floor1e-6, z clipped[-5,5]. Joint
summed Bernoulli LL +10*sum(beta²) including intercept (ridge20) for each arm.
Fixed L-BFGS-B maxiter2000/ftol1e-12/gtol1e-7, p clip[1e-6,1-1e-6]. No player
or pair effects updated inside holdout; no penalty/rank/threshold search.
Min train500 contracts/50 games, otherwise unavailable p=1, no rescue pooling.

Policy: choose max(candidate side p * actual median decimal -1), ties Over;
EV>=.03 AND |candidate-p0|>=.03. One original modal bet/player/game/target.
No line/side subgroup optimization. Report all outcomes, counts, W/L, scores,
coefficients, exposure to seen pairs, exclusions and source fingerprints.

## Inference, GO and promotion

A=LL(p0)-LL(candidate), B=LL(base)-LL(candidate), D=Brier(base)-Brier(candidate)
on all eligible OOS rows; C=selected flat-unit median-price ROI. Positive helps.
9,999 PCG64 WHOLE-game bootstrap draws, sorted (sport,event_id), ratio of sums
to counts; seeds20261102+100*h+e (h1..6, A1/B2/C3/D4). Percentile marginal95%CIs;
centered one-sided p=(1+count(draw-observed>=observed))/10000. Empty/failed,
<30game/constant endpoints p=1. Exactly ONE BH q=.10 over all24, placeholders
included. Fixed-fit inference excludes parameter uncertainty. Independent script
must rebuild identity histories, forecasts, prices, policy, endpoints and BH.

Any positive median-price C q<=.10 gets R13_SURVIVOR.md even if NOT_GO. GO:
>=200 bets/100 games and all A/B/C/D q<=.10 with lower95%CIs>0. Report other
FDR endpoints explicitly. Findings cannot belong to the recurring NHL points
family because that target is excluded. Exposed history is not independent
prospective evidence even for a new mechanism.

Promotion additionally requires timestamp-safe CURRENT LIVE paired OOS LL and
Brier gains with CIs excluding zero and nonworsening calibration/selector. Missing
archived live predictions fail promotion; no hindsight reconstruction. A single
pregame quote is only a closing proxy, never measured entry-to-close CLV. If
promotion fails, all R13 flags OFF (research-only, no production flag created).
Append negatives. Run unchanged forward capture once more and full pytest;
write RESULTS_R13.md/results_r13.json and loop STATUS, local commits only.
