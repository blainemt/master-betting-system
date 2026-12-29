# Round 539 — Pre-registration correction (both-sides duplication fix)

**Date:** 2026-12-26 PT
**Void sample id:** `shadow_fixes_post_dec25_residual_2026` (3 looks, first run)
**Corrected sample id:** `shadow_fixes_post_dec25_residual_yes_2026` (3 looks)

## What happened

The first pre-registered run (`PREREG.md`) built the residual Dec 25 slice from `quote_time_log` snapshots as the last valid pre-tip quote row per `(ticker, side)`. `quote_time_log` records **both sides of every contract ticker**, so the first-run cohort was **537 ticker-sides = both YES and NO rows of 269 contracts** (269 YES / 268 NO; one ticker had a single valid side).

Because each contract has exactly one winning side, counting both sides of every contract forces the pooled hit rate to ~0.5 by construction and double-counts every outcome. The first-run pooled result confirms the degeneracy: `hit = 0.499069`, `mean_p_model = 0.499088`, `mean_ask = 0.506927` on `n = 537` (269 ticker winners among 537 sides), and the three registered looks produced tiny ΔBrier values with near-zero game-cluster bootstrap SD (e.g., `gh008_astreb_p095_100` `+0.002694` CI `[+0.002490, +0.002848]`, p `1.3e-206`) that are artifacts of duplicate complementary legs and only 8 game clusters, not evidence of a real edge.

The first-run rows under `shadow_fixes_post_dec25_residual_2026` are therefore **void as registered looks** and are not reported as results. The first-run artifacts are preserved in `result_bothsides_void.json` and `score_bothsides_void.out`.

## Correction (outcome-blind side rule)

- Keep exactly **one canonical side per contract ticker**: the **YES side** (`side == 'yes'`). This is a deterministic rule based only on the contract structure, not on outcomes or prices. It leaves **269 ticker-sides / 269 tickers / 8 games / 1 date** (expected from the first-run metadata: 269 YES rows).
- No other change: same sources, same ticker exclusions (all forward-tracker `26DEC25` tickers and all round 534 tickers), same frozen `engine/shadow_fixes.py` rules and zero-refit GH-008 fit, same 3 headline looks (`fbq188_pooled_p080_099_dBrier_vs_model`, `fbq029_nba_all_dBrier_vs_model`, `gh008_astreb_p095_100_dBrier_vs_model`), same metrics, bootstrap seed (`20261222`), Holm procedure, and decision rule.
- **Disclosure:** outcomes for this slice were already opened during the void first run, so the corrected YES-only cohort is a **corrective exposed diagnostic**, not a fresh pre-registered slice. It is reported with that limitation, `exposed_n = 269`, `prospective_n = 0`, `held-out OOS = 0`, and no promotion. The corrected three looks are registered under the new sample id `shadow_fixes_post_dec25_residual_yes_2026`.

This mirrors the round 537 `_fix` and round 531 `_leakfix` precedent: an invalid first execution is voided and the corrected fixed run is registered under a new sample id, with the correction written down.
