# NHL round 2

Frozen study: `research/projection/PREREG_NHL_R2.md`.

Run `python3 -m models.nhl_r2.run --dev` for training (2023–24) and
selection (2024–25) only. It cannot fit, calibrate, or score later blocks;
its JSON goes only to the ignored projection cache. Run without `--dev`
exactly once for confirmatory 2025–26 and October 2026 holdout results:
`research/projection/RESULTS_NHL_R2.md` and `data/iteration/nhl_r2.json`.
GO creates an immutable versioned model bundle under the projection cache,
with its paper angle and artifact path recorded in the result JSON.
No production forecasts, pick logs, or negative-results ledger are modified.

Uses existing box scores, PBP, shifts and ESPN files; never fetches them.
PBP caches invalidate when source metadata/code changes, including when
missing shifts arrive. Missing PBP/shift history is reported explicitly.
All performance history is strictly earlier than the target start time;
current schedule, ESPN close/current odds and target-box goalie identity
are the explicit preregistered exceptions. Equal-time games are batched.
B1 retains the preregistration's literal shot-attempt × SOG-conversion ×
projected-TOI baseline for both targets. B2 uses exposure-weighted ridge
log rates; X1 uses one fixed 300-tree, depth-4 Poisson recipe, four threads.
M1 chooses its source from earlier selection observations during selection,
then freezes the full-selection winner for confirmatory/holdout; dispersion
and blend coefficients always use earlier OOF observations.

`capture.run()` (also called from the app tick) captures public DFO team
pages and RotoWire NBA projected minutes once per Los Angeles day. It follows
robots.txt, waits at least three seconds between requests, never visits DFO
API/CMS endpoints, and records subscriber teams as paywalled. A linked NHL
minutes/ice-time page is captured only when present. IDs remain source IDs;
no NHL-ID mapping is assumed. Interrupted/failed daily attempts are recorded
and skipped until the next day, ensuring at most one run/day. Nothing is
backfilled. Raw HTML, first-seen UTC timestamps and source metadata persist
in ignored `data/raw/lineups/` and `data/lineups.db` (already gitignored).

Tests: `python3 -m unittest discover -s tests`.
