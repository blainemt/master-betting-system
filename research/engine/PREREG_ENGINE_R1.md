# Pre-registration: Engine R1 (MODEL_V2 core evaluation)

Registered 2026-10-21 ~12:55 PT, **before** any computation of the outcomes below. Frozen; amendments need a dated addendum.
Author: MODEL_V2 architecture worker. Zero Odds API credits; offline only (`data/odds_hist.db`, cached box scores, `data/projection_cache`).

## Common protocol
- Contracts: `odds_hist.eval.contracts(..., include_quotes=True)` (latest quote per book <= start-5min, outcome-joined, pushes excluded).
- Season label: NBA/NHL `year - (month<7)`; NFL game_id season. Report every test overall and **2025+ separately**; the primary population is stated per test.
- Inference: one-sided p = share of 5000 game-clustered (event_id) bootstrap draws with mean profit <= 0, seed 20261021. One BH family over all **primary** tests in this file, q = 0.10.
- Go (survivor) rule: N >= 200 bets, BH q <= 0.10, ROI 95% CI lower bound > 0 at the stated price, and same sign in 2025+ alone. Survivors become forward paper angles only (pregame, `edge_log.log_legs`), never direct Top-list promotion without forward evidence.
- No threshold, book list, or market list changes after outcomes are seen.

## E3 OUTLIER — leave-one-out consensus vs one book (venue layer)
Group = (event, market, player, line) with >= 4 books two-sided at that identical line. For each book b in the group: LOO fair p_s = median over other books of proportional no-vig p(side s). Edge_b,s = p_s * dec_b,s - 1. Bet b's side s if edge >= tau. At most one bet per (event, market, player): the max-edge (book, side) across the group; ties -> book name order.
Price = **that book's actual decimal price** (this is the hypothesis: the outlier book is mispriced). Control (reported, not tested): same selections at median-book price.
Tests (primary population = all seasons, all sports pooled per sport): tau in {0.03, 0.05, 0.08} x sport {nba, nhl, nfl} = 9 primary tests.

## E4 OFFSTRIKE — consensus distribution priced at a different book strike (alt-line interpolation)
For (event, market, player) where the modal line (most books, then nearest 50%) has >= 3 books and another book quotes a different line L' with |L'-L| <= 3 (count units): fair at L' = `models.lab.kalshi_alt.fair_probability` (frozen Addendum A NB, dispersion artifact fit on 2023-24 seasons) anchored to modal median no-vig. Bet the side with edge = fair * dec - 1 >= tau at that book's price; one bet per (event, market, player), max edge.
Population: NBA four markets and NHL two markets, **seasons >= 2025 only** (artifact trained 2023-24). tau in {0.03, 0.05, 0.08} x {nba, nhl} = 6 primary tests.

## E1 GAPCAL — north-star gap calibration of existing forecasts (does a big model-vs-market gap ever mean a big true gap?)
Forecasts: frozen v4 columns in `data/projection_cache/*_scored.pkl` (`C1` = projection NB, `C2` = market-anchored logistic), modal rows, block primary. Side = model side; gap = p_model(side) - p_market(side). Buckets [0.03,0.06), [0.06,0.10), [0.10,0.20), >= 0.20. Reported: N, mean model p, realized hit, mean market p, ROI at median price. Primary tests: C1 gap >= 0.10 bet at median price, per sport (nba, nhl, nfl) = 3 tests. Expectation stated in advance: realized hit ~ market p (trust ~ 0).

## E2 TRUST — learned trust weight per gap bucket (line-as-prior blend)
logit p = logit m + w_k * (logit C1 - logit m), w_k >= 0 fit by max likelihood per (sport, stat, gap bucket k) on **secondary block only** (earlier season), applied unchanged to primary. Then beta calibration (Kull) fit on secondary. Reported: fitted w_k and primary Δlogloss vs market with game-clustered CI. Primary test (ROI): bet when blended p(side) - market p(side) >= 0.02 at median price, per sport = 3 tests.

## E5 AGREE — outlier signal confirmed by independent projection
Subset of E3 tau=0.03 bets (NBA, NHL, NFL rows that join to v4 `C1` in projection_cache on event_id/market/pid/line) where C1 picks the same side. Price = outlier book. 3 primary tests (per sport). Population: rows with v4 primary/secondary block predictions only.

## E7 MOVE — line-move velocity beyond the latest price
Events with >= 2 pre-start snapshots: per (event, market, player, book) with identical line in earliest and latest snapshot, move = no-vig(latest) - no-vig(earliest). Bet the direction of the move when |median move across books| >= 0.03 at latest median price. Pooled over sports (1 primary test). Expected underpowered.

## Descriptive only (not in BH)
E6 JOINT: simulator coherence (same-player and teammate pairs) using parlay lab rho; reported as joint log loss vs independence on 2025+ if computed.

Total primary tests: 9 + 6 + 3 + 3 + 3 + 1 = **25**.
