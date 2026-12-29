# Pre-score neutral-site orientation clarification

The first scoring attempt stopped at the join, before any model fits or scores: in the source, neutral games have `home=0` for both teams. For these games only, orient the lexicographically first team as the nominal home team, and retain `neutral=1`; no Elo home advantage applies. This deterministic data-structure fix preserves both teams and the preregistered all-games sample. Registered before restarting the fit; no outcome-based selection.

# Multiplicity correction after the first score

The original protocol specified unadjusted 95% intervals, conflicting with the governing instruction to report only multiplicity-adjusted results. After the first score, the same seeded bootstrap is used to report 98.75% marginal percentile intervals (Bonferroni simultaneous 95% coverage for the four prespecified comparisons), alongside Holm-adjusted p-values. This conservative interval adjustment does not change the sample, model, comparisons, bootstrap draws or conclusions; it is a reporting correction, not a new analysis look. The initial console output contained the unadjusted intervals; the final artifact does not.
