# Round 135 preregistration v1 — unstable attendance × role shocks

Commit this preregistration and COACH_PROMPTS.md before computing outcomes. Paper only. These seasons and source data were repeatedly exposed; this is a developmental replay, never an independent prospective validation or promotion test. Never access the sealed 2026–27 season, H_SPREAD, PREREG_R18F_NFL_QBREC, or real-bet data.

## Mechanism and exact features

Conditional on a player's recent intermittent prior-team appearance, a change in their previous recorded minutes or points relative to their prior-history mean may add predictive information about appearing for that same team in its next game; it could also harm predictions, or provide none. Previous-box roster membership and positive-minutes appearance are proxies, not listed player status or contract settlement; trades, zero-clock entries and incomplete rosters can mislabel outcomes. The feature source is the existing round_126/features.csv.gz, checked against the SHA-256 in round_133/results.json; its construction and existing frozen model have been previously inspected and analyzed. No retrospective quote, ROI or execution claim is allowed.

Use the exact frozen round_133 concentration-only model: baseline standardized seven variables plus concentration, coefficients, means and standard deviations without refit. Add one interaction at a time in a challenger model with the baseline logit as fixed offset, intercept and one standardized interaction fitted only on the 2022–23 and 2023–24 rows with a 0.0001 coefficient-squared penalty excluding intercept. Standardize each interaction using training-only mean and standard deviation. Two fixed tests, both directions:

- B135-1: `(lastminutes - meanminutes) * (1 - recentappearance)`.
- B135-2: `(lastpoints - meanpoints) * (1 - recentappearance)`.

No feature selection or extra data-driven cutoffs. Predictions clipped to [.001,.999]. Evaluate 2024–25 (chronological validation) and 2025–26 (chronological developmental OOS), and pool them; all have been exposed. Final 2026–27 is sealed and must not be opened. The interaction measures dependence of role shocks on recorded attendance; it cannot identify actual injury or coaching intent.

## Metrics and inference

For each season and pooled: player-game rows, distinct games and dates, mean observed outcome, baseline/challenger log loss and Brier, baseline/challenger mean probability minus observed, and baseline-minus-challenger log loss (positive favors challenger). Use 10,000 date-cluster bootstrap draws for each gain CI (seed 135100 + 10*feature index + period index), and a 20,000-draw two-sided date-cluster Rademacher sign-flip on pooled row-level log-loss gains (seed 135500 + feature index, +1 correction). Date clusters contain all games and players on each date. Sign-flip inference assumes symmetric null cluster sums; date clustering does not resolve repeated-player dependence across dates or training-fit uncertainty. Require at least 1,000 rows, 100 games and 30 dates each season. Local LEAD requires both seasonal gains strictly positive, pooled 95% CI above zero, and BY q < .10. Otherwise NULL if minimums met; UNTESTABLE if not. A negative significant gain in both seasons is LEAD for baseline, not an edge. NULL does not establish equivalence.

Seven preregistered family slots: two actual two-sided endpoint tests and five unavailable candidates below represented as p=1. Apply BH and BY to all seven and report each q. Prior scored tests lower bound 433,543 from round 134, plus actual scored tests this round; concurrent lanes may increase it. As the historical p-value ledger is not available, cumulative BH/BY cannot be calculated: report count-only Bonferroni sensitivity and never mislabel it cumulative BH/BY. Discovery of a historical lead does not authorize promotion; promotion requires a new freeze before the games and independently scored later games.

## Other new blind-spot candidates (both directions, no historical test without data)

- B135-3: reserve return status reflected first in minutes-limit markets vs player-stat ladders, or stat ladders move first; need timestamped news and synchronized sized asks.
- B135-4: commercial-feed synchronization amplifies stale replacement-player prices across books, or shared feeds reduce disagreement; need vendor/event-time provenance and executable quotes.
- B135-5: fine-grained appearance-rule disclosures reduce scalar-vs-binary contradictions more in deep markets, or thin markets respond faster; need timestamped rule revisions and quotes.
- B135-6: delayed practice travel reports widen same-game appearance dependence, or confirmations reduce it; need timestamped rosters, actions and pricing.
- B135-7: shallow team-total orders disappear faster after rotation news than player ladders, or the reverse; need public news time, full sized book and market timestamps.

## Forward predictions: prospective exact tests

F135-1: wider distribution of cheap public role feeds reduces the difference in quote response time to minutes-limit news between high-handle and reserve markets; differentiated feeds could widen it. F135-2: shared vendor dependencies raise same-direction book repricing errors during status corrections; independent monitoring could reduce co-movement. F135-3: thin market costs preserve longer recovery of displayed executable depth after lineup news than on main team lines; automated market making could reverse or erase it. These are mechanisms, not established facts. For each later experiment preregister the exact source, signal, timestamps, quote side/size and measurement window before observations, at least 150 distinct eligible events/games, independent later evaluation, both directions, game/date clustering, local BH/BY and full cumulative correction if the p-value ledger exists. Remain OPEN until a mature qualifying nonsealed prospective cohort exists. Do not inspect sealed data to establish availability. Regrade F1/P1–P3, B18/C8.7, B25, F12 and earlier predictions only using mature qualifying nonsealed data.

## Economic and parlay gates

Future matched-contract analysis must freeze model probabilities before quotes, match settlement terms, use timestamped native sized ask P, actual settlement and fee proxy 0.07*P*(1-P); report the opposite side where available and stress ask by +.01 with recomputed fee, excluding invalid stressed asks rather than capping them. ROI is sum(payout - ask - fee) / sum(ask + fee); actual venue fee rounding can differ. Price alone does not prove execution. Date/game cluster uncertainty, matched market log loss/Brier/calibration, real-fill haircut, joint dependence and authenticated maker price are required. Gross break-even chance = 1/750 or 1/1000. No tickets, orders or RFQs.

Round-only scope takes precedence over shared book-evolution/playbook edits, feature-universe writes and Firecrawl scripts that mutate shared paths. Save proposals locally and note omissions. Commit only this round's own files with `git commit --only`; no pushes or deletions.
