# Main-line and low-history shrink preregistration

Registered before candidate evaluation, 2026-10-28. Baseline: registry v1,
prop shrink=.85/w=.35, game shrink=.85/w=.15. No player-specific rules.

Hypothesis: main lines and rookie/low-history forecasts overuse model estimates;
reducing model weight and restoring the raw market reference improves log loss.
Here `shrink` scales market distance from .5, so higher shrink preserves more
market information; reducing w contracts the model contribution toward market.

Frozen candidate: main-line bucket has raw no-vig market probability .40–.60
(a probability-based proxy for near-standard lines, not proof of a DK main line).
Low history means explicit history_n/sample_size <10 or rookie=true; missing
history remains unknown and is never inferred from a player's name. Crossed
bucket keys: main/alt/unknown and low/established/unknown. Any main or low cell
uses shrink=.95 and half the baseline model weight; other cells retain v1.
No fitting or threshold search on evaluation outcomes.

Use graded pregame binary outcomes with recoverable fair probabilities; exclude
voids/pushes and placed_in_game. Deduplicate earliest observation per event/leg.
Chronologically order event clusters by event start; first 75% of events are
training/development, remaining 25% held out, never split a game. Report date,
cluster, metadata coverage, and per-date sample counts. v2 recheck uses every
available graded date, with a separate truly post-v2-evaluation subset.

Primary metric: paired held-out log loss versus v1. Secondary: Brier score,
89%+ selection count/hit rate and Wilson 95% interval, plus subgroup results.
Use 2,000 paired game-cluster bootstrap draws, seed 20261028, percentile 95% CI
for candidate LL minus v1 LL. Success requires lower held-out LL and upper CI
strictly below zero, >=200 held-out legs and >=2 distinct event slate dates.
Otherwise record rejected_candidate and keep v1. Even successful retrospective
results require review of metadata coverage before deployment. No external API,
orders, or regeneration of frozen predictions.

## Prospective metadata capture — 2026-10-28

Capture change only; candidate parameters and promotion gate remain frozen.
New NBA daily prediction player rows and new pick_log.entry_snapshot_json entries
carry history_n, sample_size (same count), rookie, history_status, history_source,
history_asof and history_season. The pick-log column is immutable; historical rows
and probabilities are never backfilled. No prediction regeneration was run.

history_n counts distinct locally observed positive-minute player appearances
in the season beginning August 1, with box date strictly before event UTC date.
Daily v2 uses its completed regular-season box state (nba_box + nba_v2); the
pick-log writer independently reads local data/raw/nba_box through models.nba.load.
Counts describe local coverage, not a guarantee that every league game is cached;
the source is recorded to distinguish these paths. Same-day results and prior
seasons are excluded. No observed appearances yields null, history_status=unknown,
rather than an invented zero. rookie stays null: appearances cannot establish
rookie eligibility. NFL/NHL remain explicitly unknown pending verified adapters.
Existing rolling/model sample counts are not used as season appearances.

Offline replay reads only each entry's frozen metadata and keeps unknown separate.
The 2026-10-28 replay still has 3,362 unknown-history graded observations and zero
known-history observations. A history-specific retest waits for new graded freezes
across at least two slate dates and adequate held-out sample size. Verdict remains
rejected_candidate/demoted; registry current=v1. No weights promoted.

Verified local metadata example (read-only; not a regenerated forecast):
Hugo Gonzalez, cutoff 2026-10-28: history_n=3, sample_size=3, rookie=null,
history_status=observed, history_season=2026-2027, source=data/raw/nba_box.
