# Exp 200 SPEC (exploratory, post-look, hash-locked BEFORE the script runs): IDEA-253 follow-up on TEST days, rung-distance and model-p views
Claimed Mon Dec 7 2026 ~4:12 PM PT (box clock; exact time in exp200_SHA256_spec.txt). Exp 201 (the concurrent cycle worker) skipped 200 because my scratch dir exp200_work existed; I use 200 for this experiment. Paper only; descriptive; nothing admitted; no live change; m stays 333 structural (exploratory, no new hypothesis tests counted).

## Context and disclosure
The IDEA-253 ledger (exp194_ledger.py) took its one look at 4:03 PM PT today on TEST game dates 2026-12-04, -05, -06 (pooled NBA+NHL wide legs: 2,828 legs, 32 games, 3 days; cap(c_frozen) gap +2.00pp [-0.58, 4.95], mid -7.52 [-10.85, -3.80], ask -32.63 [-38.20, -26.30], bid +17.59 [15.51, 19.82]; frozen bar |gap| <= 3pp, n >= 500, days >= 3 met = PASS flag true). The spec (exp194_SPEC_exploratory.md) said the rung-distance and model-p views would be recomputed on TEST; the ledger does not do it (exp194_ADDENDUM_1.md point 2). This experiment does that. The TEST gap numbers above are seen; no rung-distance or model-p number on TEST has been computed before this spec.

## Population
exp195_lib.load_legs() (read-only; report rule: per (ticker, side) the snapshot nearest 5 h to occurrence, ask >= .90, ticker settled) restricted to game dates in {2026-12-04, 2026-12-05, 2026-12-06} (the settled-complete dates from exp194_lib.settled_complete_dates()), sport NBA or NHL, mtype PROP, binary settlement only (result yes/no; scalar rows counted and dropped). wide = spread > .05, tight = spread <= .02 (the middle band is in neither group). Identical definitions to exp194_partA.py (which ran on Dec 2-3).

## Views (each wide-vs-tight, per bin: difference in mean (y - ask), game-clustered bootstrap B = 2000, seed 20261204, percentile 95% CI; plus the wide-n-weighted average of the bin differences)
- A, model rung distance d = |strike - mean| / predictive_sd from models.v2.runtime.players(lg, gamedate) (the last forecast issuance for the game date; same as exp194 partA). Bins d < .5, .5-1, 1-1.5, >= 1.5.
- B, Kalshi-only ladder distance = |threshold - median threshold of that (series, gamedate, player) ladder of captured legs| in steps of the ladder's own median spacing, rounded; bins 0, 1, 2+. Reported pooled and by sport.
Reading rule (descriptive, from the Exp 194 spec): if the wide-minus-tight difference stays negative with CI upper < 0 inside the bins, spread is not just rung distance.

## Model-p view (NBA and NHL props with a forecast p; legs without p are counted as 'no model p')
- p_last: models.v2.runtime.probabilities(lg, gamedate, name, market, line): over for YES, 1 - over for NO (the Exp 194 definition; last issuance, can post-date the 5 h snapshot).
- p_strict (NBA only, the Exp 195 standard): exp195_lib.p_model(row, strict=True) = latest issuance generated strictly before the snapshot fetch_ts. NHL has no per-issuance files, so NHL has no strict p (reported as such).
For wide legs and tight legs, pooled and by sport: n, coverage, mean p, mean ask, mean bid, hit, hit - p with game CI, corr(p, ask) vs corr(p, bid), mean |p - ask| vs mean |p - bid|, and the 'inherits the dead ask' flag exactly as the Exp 194 spec (|mean p - ask| < |mean p - hit| and corr(p, ask) > corr(p, bid)). On the same wide legs: cap (c = frozen .3103), mid, and p_last / p_strict gaps side by side.

## Labels
IDEA-56 fields (n_legs, n_games, n_days, date_min, date_max) on every number. TOO SHORT (n_days < 14) applies to all (3 days); TOO THIN when the CI width exceeds 12pp (gaps) or the bin has < 30 wide or < 30 tight legs (bins reported 'pending' without CI). No pass bar; no admission; verdict = descriptive reading only.

## Files
exp200_SPEC_exploratory.md, exp200_testviews.py, exp200_testviews_results.json, exp200_testviews_run.log, exp200_ADDENDUM_1.md, exp200_SUMMARY.txt, exp200_SHA256_spec.txt, exp200_SHA256_scripts.txt, exp200_SHA256.txt. The scratch dir exp200_work/ holds the raw stdout of today's ledger runs (kept, committed as small text files). I also commit the ledger LOOK files (exp194_LOOK1.json, exp195_LOOK_V253c.json) and the appended ledger log rows, as they are my runs' outputs; frozen scripts are untouched. Bookkeeping: EXPERIMENT_LOG.md, LARGE_PARLAY_EDGE.md, EXPERIMENT_CYCLE_NOTE.md. git add -N then git commit --only my files; never push; never stage exp22_scout40_results.json; no chalk_capture data committed.
