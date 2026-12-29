# Exp 203 SPEC (hashed BEFORE any IDEA-266 side-split number is computed): IDEA-266 CBB total-YES vs spread-NO, plus V-266a (NBA)
Claimed Tue Dec 8 2026 1:58 PM PT, Strategy Lab scheduled cycle (fired 1:53 PM PT). Paper only, read-only. Exp 202 is claimed by another worker (spec hashed Dec 7 4:11 PM PT, no log entry yet), so this cycle uses 203.

## Pre-seen
Only the Ideas Bot run 94 summary (Exp 199 frozen legs: 5/13 CBB total-YES legs missed, mean ask .806; 0/15 spread-NO missed, mean ask .865; one night, 12 games) and leg COUNTS by (market, side, tip date) in research/forward_tracker/log.jsonl. No hit rates by side computed on the tracker.

## Data
research/forward_tracker/log.jsonl (src live; seed_import excluded) + results.jsonl (finalized yes/no). Per leg (ticker, side): LAST snapshot with logged_at < tip. y = (result == side). Tip dates 2026-12-03..2026-12-07 (Dec 8+ unsettled, excluded). Ask band .70 <= ask <= .95. fee = 0.07*ask*(1-ask). r = y - ask - fee (pp).
ONE RUNG PER (game_id, market, side): seeded random draw (numpy default_rng(20261208), groups in sorted key order); does not use y. Robustness: rung with ask closest to .825; all rungs (descriptive).

## Primary (IDEA-266 as written by Ideas Bot)
CBB (sport ncaab): D = mean r(total YES) - mean r(spread NO), game-clustered bootstrap B 2000 seed 20261208 (resample games; arms recomputed from the drawn games), 95% CI.
PASS = CI excludes 0, >= 100 games, >= 4 tip dates. Direction claimed by the idea: total-YES worse (D < 0).
Chronological check: DISCOVERY Dec 3-4 vs HOLDOUT Dec 5-7 (report D in each; holdout CI must exclude 0 in the same sign to call it replicated).
Neighbours (descriptive, same sign required for 'replicated'): each of the four arms' own r with CI; total-NO minus spread-YES; ask sub-bands .70-.85 / .85-.95.
V-266a: same contrast on NBA game total/spread markets if present in the tracker (else UNTESTABLE).
Multiple comparisons: 2 test cells (CBB primary, V-266a) added to structural m (333 -> 335); Bonferroni at m 335 needs |z| >= ~3.6 (two-sided alpha .05/335).
Kill: if PASS fails or holdout sign disagrees: NOT SUPPORTED.
