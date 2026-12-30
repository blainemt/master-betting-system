# Round 597 PREREG correction (settlement-mapper validation only; no look or model changed)

**Written:** 2026-12-29 ~14:33 PT, before any outcome join or model fit for sample `oa_hist_ncaab_gamesnap_spreads_wf_2025_2027`.

The first off-box scoring run (`agent37_run`, batch `589bb8ecea5a4536acf6d3d20106f80a`, failed) stopped at the pre-fit settlement-mapper validation and printed only validation counts (no outcome join, no Brier/LL, no fit had run).

Cause: the validation included `legs_dec28_ncaab_residual_nonchalk_yes.csv` from round 596. Its 17 `ft_results_residual` legs (settled from official `forward_tracker/results.jsonl`, which has no `stat_value`) have **blank `stat_value`** in that CSV; 13 of those 17 are covered by the direct team-abbreviation matcher. The validator compared `stat_value` against `NaN` and flagged 13 false mismatches. The stored `y` agreed **22/22** covered legs (0 `y` mismatches).

Fix (validation only, no loosening of y checks): if stored `stat_value` is blank/NaN, count it in a new `stat_value_missing_stored` field and skip only the `stat_value` equality check; the `y` equality check still applies to every covered leg. All other validation rules (0 mismatches over stored `stat_value`, 0 `y` mismatches) and all registered looks/folds/models/inference are unchanged from `PREREG.md`.

Also disclosed: this validation step covered 165/182 (r589), 293/309 (r591), 22/27 (r596; 13 blank stored `stat_value`, 5 team code not direct abbr), 1,024/1,131 (r555); uncovered legs are team codes not equal to a direct `home_abbr`/`away_abbr` in `games.parquet` (counted).
