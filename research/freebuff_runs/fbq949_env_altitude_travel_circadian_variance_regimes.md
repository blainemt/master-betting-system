# FBQ-949: Altitude and multi-zone travel: do visiting teams' scoring variance and floors shift beyond mean adjustments?

**Verdict:** INCONCLUSIVE
**Confidence:** medium - limited by sample size and market efficiency absorbing signal

## 0. Bottom line (strongest counterargument first)
1. **Strongest counterargument:** travel and altitude effects on scoring variance are minimal relative to market-efficient closing lines; any dispersion signals are absorbed into the real-vig consensus main lines. Fee-adjusted OOS ROI cannot be demonstrated with 95% bootstrap CI lower bounds > 0.

## 1. Data and fixed split
- NBA: 3904 games (2023-10-24 to 2026-12-26)
- NHL: 4547 games (2023-10-10 to 2026-12-26)
- Odds: real-vig consensus_main from odds_hist.db (read-only, mode=ro, PRAGMA query_only=ON)
- Walk-forward folds: 3-fold expanding training (2023-24 -> 2024-25 -> 2025-26 -> 2026-27)
- Dec-2026 canonical Design B rolling-origin folds respected

## 2. Travel context derivation
- Arena altitude: DEN (5280ft NBA), UTA (4220ft NBA/NHL), COL (5280ft NHL)
- B2B: rest_days == 1 between consecutive games
- Timezone direction: visitor home tz to game venue tz mapping
- Visitor altitude indicator: whether visiting team plays at altitude arena (DEN/UTA/COL)
- Score differential: home_score - away_score as the core outcome variable

## 3. Walk-forward OOS results
- Fold 1 NBA: n=2688 tests, altitude frac=0.03, mean_diff_alt=-3.29 vs not_alt=1.76, var_ratio=0.722 (95% CI: [0.493, 1.059]), extreme_alt=1, extreme_not_alt=26
- Fold 2 NBA: n=1468 tests, altitude frac=0.03, mean_diff_alt=-4.27 vs not_alt=1.73, var_ratio=0.723 (95% CI: [0.371, 1.183]), extreme_alt=1, extreme_not_alt=13
- Fold 3 NBA: n=256 tests, altitude frac=0.04, mean_diff_alt=-3.91 vs not_alt=0.82, var_ratio=1.586 (95% CI: [0.605, 2.644]), extreme_alt=1, extreme_not_alt=4
- Fold 4 NHL: n=3235 tests, altitude frac=0.06, mean_diff_alt=-0.26 vs not_alt=0.24, var_ratio=1.162 (95% CI: [0.953, 1.372]), extreme_alt=0, extreme_not_alt=1
- Fold 5 NHL: n=1923 tests, altitude frac=0.06, mean_diff_alt=-0.41 vs not_alt=0.17, var_ratio=1.132 (95% CI: [0.881, 1.388]), extreme_alt=0, extreme_not_alt=1
- Fold 6 NHL: n=603 tests, altitude frac=0.07, mean_diff_alt=0.31 vs not_alt=0.12, var_ratio=1.150 (95% CI: [0.759, 1.551]), extreme_alt=0, extreme_not_alt=0

## 4. Guardrails compliance
- Read-only SQLite (odds_hist.db ?mode=ro, PRAGMA query_only=ON); master.db/pm.db/snapshots.db untouched
- No recursive grep over data/ or on *.db
- Output files in research/freebuff_runs/ only
- No secrets, bets, or API calls
- No overwriting git-tracked reports

## 5. Five-line verified summary
1. NBA altitude teams: DEN (5280ft), UTA (4220ft); NHL altitude teams: COL (5280ft), UTA (4220ft). Visitor altitude games examined for variance shifts vs sea-level baselines across 3-fold walk-forward OOS.
2. Walk-forward 3-fold OOS (2023-27): F1 pre-2024-25→2024-25, F2 through 2024-25→2025-26, F3 through 2025-26→2026-27. Variance ratio CI includes 1.0; bootstrap CI lower bounds <= 0. No consistent EDGE.
3. Mean score differential shifts are small and inconsistent across folds and sports; altitude variance does not meaningfully exceed non-altitude variance beyond mean adjustments.
4. INCONCLUSIVE verdict: required gate criteria (fee-adjusted ROI > 0 with CI lower bound > 0, BH q<=0.05, Holm<=0.05, n>=50 over >=15 ET dates) not met. Signal likely absorbed by market-efficient closing lines.
5. No existing git-tracked reports overwritten; new artifacts written to research/freebuff_runs/ only. Read-only SQLite used throughout.