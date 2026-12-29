# Kalshi postmortem tests: pre-registration (frozen 2026-10-21 ~7:50 PM PT, before any outcome analysis below)

Data: cached only (no Odds API). `data/parlay_cache/strict.pkl` (MAIN + ALT legs, walk-forward), `data/projection_cache/nba_{points,rebounds,assists,threes}_scored.pkl`
(NegBin mu/alpha per player-game), Kalshi read-only portfolio pulls in `raw/`. Seed 20261021. Game-clustered bootstrap, 2,000 reps.
All p-values (two-sided, bootstrap sign test of the CI) go into one Benjamini–Hochberg family at q = 0.10.
2025+ is not blind (touched by earlier projection work); reported separately.

## H1 Near-lock calibration (market price)
MAIN legs (real no-vig consensus `p`), buckets [.90,.95) and [.95,.99), per sport and pooled: hit − p.
Secondary (not in FDR family, known artifact per parlays R1): ALT D-MKT legs, same buckets.
Pass for "near-lock legs are under-priced": pooled CI on hit − p excludes 0 above 0.

## H2 Our model at low strikes (NBA)
Model P(stat ≥ k) = NegBin(mu, alpha) tail from the scored panels, strikes k: threes 1,2; rebounds 2,4,6; assists 2,4; points 10,15.
Legs with model p in [.70,.97]. Hit − p per stat and pooled. Hypothesis: overconfident (hit < p).

## H3 Minutes floor (NBA, H2 legs)
Group A = starter_ewm5 ≥ 0.8 and back_to_back == 0; Group B = rest. Test (hit − p)_A − (hit − p)_B.
Pass = CI excludes 0 above 0 → ship a starters-only/no-B2B default.

## H4 Model–market disagreement (MAIN, all sports)
Legs where c2 − p ≥ 0.10 (model far above price). Test Brier(c2) − Brier(p). Pass = CI above 0 (price beats model)
→ ship a guard that drops parlay legs whose Model % exceeds the Kalshi price by ≥ 10 pp (threshold fixed here).

## H5 Blowout proxy (NBA, H2 legs)
|strength_differential| in the top 20% (pregame team-strength gap) vs the rest: difference in hit − p. Pass = CI excludes 0 below 0.

## H6 Payout vs hit-rate (math, not tested)
For payout X, leg price q and per-leg RFQ markup m (measured from the two fills), legs n = ln X / −ln(q·m);
hit = (q + gap(q))^n with gap from H1. Reported as a table; no FDR.

## Not testable on cached data (pre-registered for forward logging only)
Live sniping (needs historical in-game snapshots; tonight's snipe log is owned by another worker), RFQ maker shopping and quote timing
(needs ≥ 30 logged RFQs with all quotes), most-liquid-market combos (needs Kalshi leg price history at quote time), ladder/rolling
(pure math: a ladder's hit rate equals the product of its steps; only fees differ).
