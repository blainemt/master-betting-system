# F2 fixed protocol — 2026-10-29, before F2 outcome evaluation

Prior-art search: research/NEGATIVE_RESULTS.md, data/iteration/CHANGELOG.md,
research/loop_runs/*/*_SUMMARY.md, terms no-goal/anytime, alt spread/total,
blowout/garbage, per-leg, max-leg/combo selection. W29 price bands, W36
blowout mixture and W44 correlation/caps are measured failures; do not retune.
Distinct tests: actual two-way goal-book NO forecasts and fixed prior-date
residual shrink by leg type against the current B1 50/50 floor incumbent.

Exclude all PT event dates >=2026-10-29. One pregame forecast per contract.
Use cached FINAL ESPN boxes; no DNP loss imputation. No network required.
Databases strictly URI mode=ro. Preserve protected files and all live artifacts.

No-goal incumbent: C2 arithmetic mean of Pinnacle/DraftKings paired no-vig
P(no goal), plus FanDuel's one-way over implied /1.07, minimum 2 books.
Audit a stricter synchronized two-way-only estimate separately; never label
FanDuel's assumed 7% hold as genuine two-way no-vig. Same-book/same-time
pairs only. Latest pregame quote per book, no quotes at/after start.
Fixed reporting cohorts: defensemen, last-five prior-game mean TOI <16
(minimum 3 earlier-date boxes), underdog team (paired pregame ML <.50),
Model >=.85. Position comes from earlier-date boxes when available;
unknowns excluded from position/TOI cohorts. Compare each with own stated P.

Candidate per-type shrink: expanding earlier-PT-date mean residual y-p,
shrunk by G/(G+20), clipped to [-.10,+.10], added to p then clipped
[.001,.999]; minimum 5 earlier games, otherwise identity. No holdout tuning.
Floor incumbent = .5*(current_live + book) on B1 NBA rows, or saved Model
blend with book for recorded floor rows. Literal current floor parameters
may contain holdout dates: label retrospective and prohibit promotion from
that panel. W29 past-only model+book panel is a separate diagnostic, never
substituted for current incumbent.

Alt game-line diagnostics: C1 fixed Normal SD NBA spread 13 / total 17;
NFL spread/total 13.5. Use latest paired non-Kalshi main lines before
contract quote and before tip; median modal main line; exclude pushes.
NHL alt totals Poisson anchored to paired main total; NHL spreads require
pregame ML split and Skellam. Keep reconstruction versus certified served
forecasts distinct. Do not import/run select/place/finalize scripts.

Floor risk: fixed |spread| >=8, >=10.5 and expected minutes <28, <30;
minutes use strictly earlier PT dates only. Report miss residual y-p;
no final minutes/margin as pregame feature. Fixed earlier-only shrink above
also evaluated within risk strata, no fitted threshold search.

Selection diagnostics: top min(20, available) unique players per date,
rank Model descending then stable identity; compare fixed game caps 1/2/3,
team cap 2, Model >=.85, defensemen and low-TOI (NHL), and prior-date
per-type residual >=-.03. Always report availability and selected hit.
Combo sizes 2/3/4/5/10/20, one/player, game caps 1/2/3; report product
marginals, all-hit, ask-product and haircut 2.460746537486523 (diagnostic,
not a historical executable quote). Only earlier dates can choose size:
maximize prior mean realized gross return, minimum 2 earlier slates, then
highest hit rate, then fewer legs. No claim of identified optimum from
four slates. Cross-game independence is an assumption; no validated joint
calibrator exists. Multi-game stack intervals resample connected event
components (whole slate if overlap connects games), not legs or tickets.

4,000 paired whole-event bootstrap draws, seed 102902, 95% percentile CI,
positive gain means incumbent loss minus candidate loss. Selection hit-rate
CIs pair event sums across both selected pools, retaining dropped events.
Promotion requires both score-gain lower bounds >0 on affected cohort,
valid earlier-only parameter provenance, and selection top-N hit no worse.
All retrospective/short-slate simulations remain paper-only. No October 29
outcomes enter fits, metrics, threshold choice, or selection replay.

Implementation audit (before reading F2 results): same-time multiple non-Kalshi
strikes choose the pair closest to .5 within book, then smaller absolute
strike; goals restrict to .5 before choosing latest. This prevents alternate
ladders from displacing the anytime-goal quote. Add last pregame Kalshi NO
ask solely for historical stack-price diagnostics. No fitted choice changed.

Technical correction after first diagnostic output: game-line families must
be keyed by event and SPREAD/TOTAL, rather than treating the string
"TOTAL:under" as one player across every game. This corrects deduplication;
no thresholds, fit formula, or outcome-based choice changes. Initial outputs
are superseded. Best20 replay remains a probability-ranked diagnostic and
cannot represent historical eligibility or the EV-ranked live builder.

Coverage completion: use existing `data/raw/nhl_box` ESPN finals and native
NHL boxes plus the existing player-ID/full-name map for the preregistered
last-five prior-date TOI and prior position features. Native boxes only
supply earlier history; target grades still require exact-name ESPN finals.
Deduplicate player/date before constructing features. Thresholds unchanged.

Additional labeled price simulation: alongside the >=.85 safe-leg panel,
replay the C1/C2 documented incumbent >=.75 Model threshold. This threshold
comes directly from the source builders inspected before any F2 metrics;
it is not selected from outcome results. Report both; neither simulation
has the original morning quote/eligibility state or executable combo price.

Price encoding correction: master quotes store Kalshi prop prices as dollar
probabilities (e.g. .74), while legacy game-line prices use American odds.
Decode by representation before computing historical price products. This
only corrects price diagnostics; probabilities, grades and fits are unchanged.

Feasibility safeguard: label assumed fills >$1 infeasible and exclude them
from prior-date size choice. Keep their probability-only rows visible in the
size tables, since hitting a short stack does not establish executable payout.
