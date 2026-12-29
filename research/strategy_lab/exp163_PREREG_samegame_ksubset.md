# Exp 163 PREREG: does the Exp 162 pair-covariance ~0 scale to k-leg same-game stacks? (Blindspots pass 52, SL-3)
Written Dec 3 2026 ~8:35 AM PT, BEFORE any k-subset joint outcome was computed. Paper/offline, read-only. Only leg counts and marginal ask/hit levels were looked at to size the universe.
Script: research/strategy_lab/exp163_samegame_ksubset.py (written after this file is hashed; the hash is in exp163_PREREG_SHA256.txt).

## NBA universe (Exp 162's, same loader line)
research/mass_search/data/k_legs.parquet; league nba, side yes, model_p >= .80, y in {0,1}. Player code = ticker part 3. Ask = k_legs `ask` (Kalshi YES ask at capture).
Primary window Nov 6-27 2026 (1,426 legs, 125 games before the distinct-player rule). Early Nov 6-16, late Nov 17-27 (by leg day). Nov 28-29 barred: computed, show-only. Print IDEA-56 date_min/date_max/n_days/n_games on every verdict (n_days < 14 = TOO SHORT; halves are 11 days each and are therefore flagged TOO SHORT by that rule even when the primary is not).

## Subset scheme (fixed, seed 163)
For k in {4, 6, 8, 10}. A game is ELIGIBLE at k if it has >= k distinct player codes among its legs (distinct players only: that is what Exp 162's different-player C~0 claim covers; same-player legs are a separate known +0.0187 effect and are excluded here; a same-player-allowed variant is descriptive only).
Per eligible game draw exactly CAP = 300 subsets (with replacement of draws): choose k distinct players uniformly from the game's distinct players, then one leg uniformly per chosen player. Every eligible game therefore gets the same draw count and equal weight (big games do not dominate).
Per game g: J_g = mean over draws of prod(y); A_g = mean prod(ask); H_g = mean prod(h_hat(leg)).
h_hat = pooled hit rate by ask bucket, buckets by ask edges [0, .70, .80, .85, .90, 1.01), computed on the primary-window universe leave-one-game-out (the target game's legs are excluded from its own bucket rates). This is a pooled bucket rate (not a model-calibrated per-leg rate); it keeps the ratio a pure dependence measure net of the known h<1 calibration miss.
Statistics (ratio of game means): R_h = sum_g J_g / sum_g H_g  [PRIMARY: pure dependence]; R_a = sum_g J_g / sum_g A_g  [descriptive: dependence + calibration miss]. 95% CI: game-clustered bootstrap, B = 4000, seed 163, percentile. Monte-Carlo noise from the subset draw is checked by re-drawing with seed 1163 (point estimate only).
Exact k = 2 enumeration (all different-player leg pairs per game, game-equal weight) is run as a descriptive sanity check against Exp 162 (uncounted).

## Decision rules (NBA)
- Per k (primary window), n_games = eligible games. TOO THIN if n_games < 20 (halves are likewise marked).
- Exp 162 CANNOT PRICE > 8-leg same-game tickets if, for k = 8 or k = 10 (primary, not TOO THIN), the R_h 95% CI lies partly outside [0.75, 1.25] (i.e. CI lo < 0.75 or hi > 1.25: "wider than +-25%"). If k = 10 is TOO THIN the rule is applied to k = 8 only and says so.
- Per-k label: NEAR-INDEPENDENT if CI within [0.75, 1.25]; DEPENDENT-POS if CI lo > 1; DEPENDENT-NEG if CI hi < 1; otherwise WIDE (contains 1 but exceeds +-25%) or WIDE-EXCLUDES-1 if it exceeds the band and excludes 1. An edge/pricing claim needs the same sign early and late and the primary CI to exclude 1; halves are descriptive.
- Reference point (not a test): Blindspots multiplier for a k-leg same-game stack from Exp 162's pair C is about exp(C(k,2) * C_avg / p^2); the compared quantity is R_h.

## NHL player-points NO test
Universe: k_legs league nhl, family player_points, side no, model_p >= .80, y in {0,1}, Nov 6-27 primary (1,110 legs, 121 games before the distinct-player rule); Nov 28-29 show-only. In k_legs the NO-leg `ask` is already the NO-side price (checked on marginals: mean ask .852, mean y .857, mean model .869; the YES row of the same ticker carries the complementary price). Same scheme (seed 163, CAP 300, k = 4, 6, distinct players, equal game weight, LOGO bucket h_hat, B = 4000). k = 2 is ALL different-player pairs per game, exact, game-equal (no sampling); same-team vs opposing-team split by ticker team prefix is descriptive. Same TOO THIN (< 20 games) and CI-label rules; the +-25% rule is stated for k = 6 only (no k >= 8 attempted; NHL has 1 prop family only).
Exp 157 v2 NO-ask rule (side_ask, else NO: 1 - bid_at_place, ask, live_ask, no_ask; never ask_at_place) is used for the Dec 2 receipt legs only (below); not needed for k_legs.

## Realized LLa-like check (descriptive, in-sample, 1 PT day = TOO SHORT by IDEA-56)
Dec 2 receipts research/live_snipe/dec02_hp/placed_*.json (dedupe identical leg sets), results from exp152_data/dec02_leg_results.json (hit = result == leg side; scalar/DNP is neither and is reported separately). Per (ticket, game) cell with >= 4 legs: actual all-hit (binary legs only) vs product of the v2 ask. Pooled actual all-hit count vs sum of product-of-ask expectation, plus LLa's per-game leg-level hit counts vs expected. Legs repeat across tickets, so cells are not independent; no CI claimed.

## Counting
Counted tests (non-grid m 241 -> 248): NBA R_h at k = 4, 6, 8, 10 (4); NHL R_h at k = 2, 4, 6 (3). Everything else (R_a, halves, barred, same-player variant, k = 2 NBA sanity, same/opposing split, realized ticket check, seed re-draw) is descriptive and uncounted. Grid m unchanged.
Nothing here is a pricing edge by itself: Kalshi combo pricing of same-game legs is not observed in this data.
