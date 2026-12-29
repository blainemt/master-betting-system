# Round 74 preregistration — broaden the NHL player-shot replay

Paper only; frozen before acquiring or scoring the extra games. This is a separately defined exploratory replay on previously exposed seasons, not a fresh blind test or promotion. Do not read the sealed 2026–27 season, H_SPREAD or PREREG_R18F_NFL_QBREC. The round 73 protocol and its original shortfall remain unchanged.

## Hypothesis and fixed sample

A prior-season, team-adjusted and shrunk rink shot-credit factor can improve **or worsen** visiting skaters' 2+ or 3+ shot forecasts relative to the same player-history baseline. The factor can reflect playing style, player mix or measurement practices; it does not establish scorer causation. The cohort is conditional on appearing, because public boxscore players are selected after the game. No same-game minutes enter the forecast.

Begin with round 73's 120 fixed season-wide games in each 2021–22 through 2025–26 season. From the round-4 regular-season game manifest, sort each season by date and ID, remove round 73's selected IDs, and add exactly 60 games at positions floor(i*(N-1)/59), i=0..59, in the remaining sequence. No replacements. Download the boxscore and play-by-play using the round-73 collector's same identity, final-state, player-shot, team-shot, non-shootout, goalie-shot and uniqueness checks. Record failures. The 300 added games can change histories for previously sampled games, so this is a new replay, not completion or retroactive amendment of round 73's test. Retain compact compressed derived rows, and do not overwrite round 73.

## Splits and model

Discovery is the 2021–22 to 2023–24 history plus the 2024–25 replay; validation is 2025–26. For each replay, estimate the rink factor using the round-73 algorithm on earlier seasons only (team-season leave-target-rink-out rate, center and empirical-Bayes shrink). Keep its prior-period modal-venue label check unchanged, report exclusions and acknowledge that name identity does not prove physical-rink identity. For each appearing visiting skater with at least three earlier sampled appearances, use Poisson mean (prior shots + 3.6)/(prior appearances + 2); multiply by 1+rink factor for challenger. Update histories after all games on each date. Clip probabilities to [0.005,0.995].

## Metrics and fixed tests

Compute four two-sided threshold-year comparisons: 2+ and 3+ in both 2024–25 and 2025–26. Report skater appearances, distinct games, hits, mean predictions, baseline/challenger log loss and Brier; improvement is baseline loss minus challenger loss. Bootstrap paired differences 5,000 times by physical game, seed 740074; report 95% percentile intervals and centered, two-sided bootstrap p with +1 correction. Apply BH and BY across the two validation thresholds (family size 2, unavailable tests p=1); count all four comparisons. Game-only resampling does not resolve repeated-player, team, date or arena dependence.

For a *descriptive historical lead*, require >=1,000 appearances and >=100 games in each year, positive primary 2+ log-loss gain in both years, validation 95% interval above zero and BY q<0.10. If minimums fail: NEEDS_FORWARD_DATA (with historical data shortfall stated). If minimums pass but gain conditions fail: NOT_GO for this fixed replay. Passing is still only an exposed historical lead, never promotion. Current 2026–27 remains sealed until a separately approved final OOS design. Promotion also requires independently frozen future-game forecasts, matched native executable asks and valid settlement.

## Prices, existing forward paper tests and parlay goal

This historical player replay has no presumed native asks; model-versus-ask log loss, calibration, ROI, fees and +1c stress remain unknown. If separately verified prices exist, charge 0.07*p*(1-p), increase ask by one cent for stress and cluster games; do not substitute sportsbook prices or midpoint for native asks. Original W1/W1e/W1a2/W1m gates remain >=40 windy games per sport with all other prereg conditions; S1L/S1P >=150 legs plus complete conditions; N1b 100 and N1c 60 signals. Forward data from Nov 25 are paper and distinct from using the current season as a historical validation set. Refresh the collector report in a local read-only sandbox and describe last round's public settlement reconciliation as overlapping and exposed unless a new complete reconciliation is actually performed. CLV requires authenticated timed follow-ups.

No order, RFQ or ticket will be placed. Track any paper 750x+ construction, maker prices and hits truthfully. Gross before-fee joint break-even is 0.133333% at 750x and 0.100000% at 1000x; actual payout, haircut and calibrated joint chance are unknown without evidence.
