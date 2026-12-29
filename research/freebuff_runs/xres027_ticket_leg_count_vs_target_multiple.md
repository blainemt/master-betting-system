# XRES-027: Leg count vs target multiple — hit-probability frontier

**Verdict: NO EDGE**

## Hypothesis and preregistration
At a fixed target multiple, high-probability legs and lower leg counts can trade off differently from many legs. The frozen baseline is the product of each leg's fair probability. The challenger is a train-only, 100-pseudo-ticket beta-shrunk empirical ticket hit rate conditional on target multiple and leg count. Training seasons choose the count with the highest shrunk hit rate per target only when the train cell has at least 100 candidate tickets; ties favor fewer legs. Candidate counts are 4, 6, 8, 10, 12, 16 and 18 (only when the target-root ask is inside the observed range); targets are 25x, 100x and 1000x. Each date/target/count cell receives two seeded candidate draws. Test proper-score comparisons use identical candidate tickets.

## Data and coverage
- Historical source: `fs_parlay_legs.parquet` (894,045 eligible unique leg rows; price sources: book_contract, book_game_contract, consensus_main, translated_main_fair).
- Forward panel: `fs_parlay_forward_legs.parquet` (52,346 eligible unique rows; 2026-10-28 through 2026-12-16; price sources: kalshi_ask).
- Outcomes are real settled individual leg outcomes; tickets are synthetic within-date combinations. No SQLite, live models, network, orders or RFQs were accessed. 2026-11-28/29 are excluded from fitting and reported only as a flagged F3 test slice.
- RFQ markup availability: no historical season-matched ticket-level fill/fair labels exist in these panels. The recent RFQ data summarized by XRES-021 is not a walk-forward historical markup model. Accordingly, no future markup was applied to the primary folds.

## Fixed folds and results
Paired differences are challenger minus baseline (negative is better); bootstrap B=1,000. For proper scores, `p` is the one-sided bootstrap probability that the difference is nonnegative; for fee-adjusted proxy ROI, the test is ROI > 0. Pooled is the concatenation of the three held-out panels.

| Slice | n | dates | hit rate | baseline Brier | challenger Brier | Δ Brier | game CI | date CI | baseline log loss | challenger log loss | Δ log loss | game CI | date CI | one-contract proxy ROI | game CI | date CI |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|---|---|
| F1_2024-25 | 451 | 199 | 0.00665188 | 0.00659059 | 0.00661648 | 2.58952e-05 | [-5.86708e-05, 0.000132498] | [-5.95109e-05, 0.000142064] | 0.0386694 | 0.0404824 | 0.00181293 | [-0.0045376, 0.00940987] | [-0.00451504, 0.0103688] | -0.700056 | [-1, -0.375965] | [-1, -0.298186] |
| F2_2025-26 | 448 | 198 | 0.00892857 | 0.00884167 | 0.00883945 | -2.22069e-06 | [-6.83577e-06, 2.40839e-06] | [-6.55032e-06, 2.93169e-06] | 0.050112 | 0.0499817 | -0.000130226 | [-0.000375001, 0.000145288] | [-0.000394576, 0.000144145] | -0.592993 | [-0.902393, -0.178229] | [-0.899257, -0.172549] |
| F3_2026-27_YTD | 107 | 43 | 0.00934579 | 0.00931971 | 0.00929578 | -2.39333e-05 | [-7.93973e-05, 2.59893e-05] | [-8.49184e-05, 3.89684e-05] | 0.0537261 | 0.0532431 | -0.000482981 | [-0.00316371, 0.00166553] | [-0.0030845, 0.00199039] | -0.545411 | [-1, 0.553636] | [-1, 0.71599] |
| pooled | 1,006 | 440 | 0.00795229 | 0.00788333 | 0.00789141 | 8.07455e-06 | [-2.89628e-05, 5.92668e-05] | [-3.00979e-05, 5.2722e-05] | 0.0453666 | 0.04607 | 0.000703389 | [-0.00216159, 0.00454572] | [-0.00213499, 0.00450452] | -0.636851 | [-0.865339, -0.363054] | [-0.865078, -0.366186] |

### Fold integrity

- F1_2024-25: train 2023-24 (legs n=265,923, candidate tickets n=442, 2023-09-07..2024-04-18); test 2024-25 (legs n=317,322, candidate tickets n=451, 2024-09-05..2025-04-17); gid overlap=0.
- F2_2025-26: train 2023-24, 2024-25 (legs n=583,245, candidate tickets n=894, 2023-09-07..2025-04-17); test 2025-26 (legs n=310,800, candidate tickets n=448, 2025-09-04..2026-04-16); gid overlap=0.
- F3_2026-27_YTD: train 2023-24, 2024-25, 2025-26 (legs n=894,045, candidate tickets n=1,337, 2023-09-07..2026-04-16); test 2026-27 YTD (legs n=52,346, candidate tickets n=107, 2026-10-28..2026-12-16); gid overlap=0.

## Test-season leg-count policy frontier

The following table reports held-out survival by target/count. A training-selected count is chosen using only that fold's training candidate tickets; the fixed-count comparator is K=12 where eligible. These are synthetic ticket outcomes and do not establish executable returns.

| Fold | Target | train-selected K | train shrunk hit rate | OOS n selected | OOS hit rate selected | K=12 OOS n | K=12 OOS hit rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| F1_2024-25 | 25x | — | — | 0 | — | 0 | — |
| F1_2024-25 | 100x | 6 | 0.0040483 | 392 | 0.0076531 | 0 | — |
| F1_2024-25 | 1000x | — | — | 0 | — | 0 | — |
| F2_2025-26 | 25x | — | — | 0 | — | 0 | — |
| F2_2025-26 | 100x | 6 | 0.0091431 | 388 | 0.010309 | 0 | — |
| F2_2025-26 | 1000x | — | — | 0 | — | 0 | — |
| F3_2026-27_YTD | 25x | — | — | 0 | — | 0 | — |
| F3_2026-27_YTD | 100x | 6 | 0.011108 | 82 | 0.012195 | 2 | 0 |
| F3_2026-27_YTD | 1000x | 10 | 0.00027215 | 2 | 0 | 0 | — |

## 2026-27 YTD / December real-ask check

F3 uses the forward panel as a zero-refit YTD check. The Dec 1–16 slice has n=43 synthetic candidate tickets; it is secondary only. The flagged Nov 28–29 test slice has n=4. Individual legs have real Kalshi asks, but simulated multi-leg combinations do not have observed combo RFQ asks or fills. Thus this cannot satisfy the executable-price EDGE gate.

## Correlation, markup and fee treatment

Settled outcomes are drawn from the actual same-date/game legs, so within-game dependence is present in realized ticket outcomes. The challenger learns train-only joint survival by target and leg count. This is a reduced-form correlation capture; it does not estimate a parametric copula.
Historical combo markup cannot be estimated for F1/F2/F3: matched ticket-level historical RFQ fill/fair labels are absent. The closest local proxy is XRES-021's 2026 filled-ticket median fill/fair ratios: 1–5 legs 0.969 (n=4), 6–15 0.827 (n=29), 16–30 0.585 (n=64), 31–50 0.533 (n=70), and 51+ 0.446 (n=36). These selected, recent fills are descriptive only and were not applied to earlier test folds or the forward synthetic combos. Flat ticket-contract ROI summaries use the product of leg asks and exact per-contract fee `ceil(7*a*(1-a))/100`; historical ask products are non-executable proxies and the synthetic ROI figures are not EDGE evidence.

## Multiplicity and evaluator checks

The global family has 40 tests: final Brier/log-loss and fee-adjusted proxy ROI × game/date cluster × F1/F2/F3/pooled, plus all 16 score tests from the initial exploratory sampler pass. The final candidate generator was revised after that first pass to improve feasible-cell coverage; the earlier look is disclosed and included in BH/Holm. Frozen evaluator ran baseline and challenger on each fixed fold and pooled candidate set (8 evaluations), with one-contract stake matching the requested `sum(y-a-fee)/sum(a+fee)` definition. Blind recomputation result: **PROMOTE_OK**.

## Verdict and limitations

**NO EDGE.** DEPLOYABLE FIX requires improvement in both proper scores in every fold and pooled, game- and date-clustered CI upper bounds below zero, and BH q≤0.05. EDGE additionally requires positive fee-adjusted ROI with a positive lower CI on executable ticket prices, n≥50, BH q≤0.05 and blind recompute PROMOTE_OK. The historical combo RFQ price/markup requirement is absent; no EDGE can be claimed.

Target coverage is uneven: held-out candidate counts total 17 at 25x, 890 at 100x and 99 at 1000x; 25x and 1000x policy/frontier cells are too sparse for a stable count recommendation. Although pooled n is 1,006, that aggregate does not cure the target-specific coverage gap.

### Why it worked/failed:
The train-only shrinkage improved F2/F3 point estimates slightly but worsened both proper scores in F1 and pooled (pooled ΔBrier 8.07455e-06, Δlog-loss 0.000703389); every paired 95% score interval includes zero in F1/F2/pooled, and no registered test survives BH. The F3 signal is small and not stable after multiplicity. Candidate tickets are concentrated near 100x (mean achieved multiples are reported in JSON), while 25x and 1000x coverage is sparse. Exact fees further leave the synthetic product-ask ticket ROI negative; ticket-level RFQ markup remains unavailable.

Limitations: synthetic ticket construction is not a replay of actual RFQ selection or acceptance; sample distributions differ by season; two candidate draws per cell/date are retained; train-count selection can be noisy; the game cluster is the first sampled game ID; historical asks are proxy prices; recent 2026 RFQ summaries cannot substitute for prior-only seasonal estimates.

### Why it missed:
The available datasets have settled legs but no historical ticket-level RFQ ask/fill/markup records. That prevents a genuine after-markup seasonal frontier, while outcome rarity and synthetic ticket selection add sampling noise. The probability challenger is not promoted unless all preregistered fold, cluster and multiplicity gates pass.

### Next hypothesis:
Build a historical matched combo panel with leg IDs, ticket target multiple, per-leg executable asks, actual RFQ ask/fill and ticket settlement; then repeat the same fixed folds and estimate markup by leg-count/probability mix using only prior-season fills.

## Five-line summary
1. XRES-027 used 1,006 fixed-fold held-out synthetic tickets from season legs, with train-only target/count selection.
2. Pooled candidate-ticket n=1,006; ΔBrier=8.07454934115153e-06; Δlog-loss=0.0007033890700163011 (challenger minus product-fair baseline).
3. Paired inference: 0 of 40 all-run tests survive BH q≤0.05; see per-fold clustered CIs above and JSON.
4. Verdict NO EDGE; synthetic historical ask products are proxies, and real ticket-level RFQ markup/executable combo prices are unavailable.
5. Blind recompute: PROMOTE_OK; artifacts: `xres027_ticket_leg_count_vs_target_multiple.py`, `.json`, `.md`, `_preds.csv`.
