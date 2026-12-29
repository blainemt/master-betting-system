# Exp 157 addendum v2.3 — cal_source guard (raw / none = uncalibrated). Paper only. v2, v2.1, v2.2 are NOT edited.

## Why
Bet Placer `26eb79af6` (on Bugs `1caf3f7d5`) adds `cal_use`, `cal_p`, `cal_source` to every pp3/pp4 leg. `cal_source` values: `cal_use`, `p_cal`, `anchored`, `cbb_reliability_regular` (calibrated) and `raw`, `none` (not calibrated). For NBA/NHL rerun legs with no real calibration, `cal_p` equals the raw model p with `cal_source='raw'`. The scorer's `cal_of()` reads `cal_use`, else `cal_p`, so v2.2 would treat that raw p as a calibrated value: it would feed implied-floor tiers and the leg `cal >= F` tables.

## The ONE change vs v2.2
`cal_of(leg)` returns None when `leg['cal_source']` is `raw` or `none`, whatever `cal_p`/`cal_use` hold. Legs with no `cal_source` field (the 46 legacy tier tickets and anything before 26eb79af6) are read exactly as before. Outputs go to `*_v2_3` files.

## How uncalibrated legs show up (choice, documented)
- Scoreability: an uncalibrated leg does NOT make a ticket unscoreable. In v2.2 a missing cal on any leg did (`missing_cal_or_ask`), which would have dropped every fresh pp3/pp4 ticket from every table, even MISSING. Now: no ask on a leg, or a leg with no cal and no cal_source, is unscoreable as before; a raw/none leg is scoreable with reason `uncalibrated_leg_raw` / `uncalibrated_leg_none`.
- Construction-floor tiers and `construction_floor_MISSING`: unchanged logic (v2.2 provenance rule on `model_floor`); an uncalibrated ticket lands where its model floor puts it.
- Implied-floor tables (`implied_floor_*`, `implied_and_*`): a ticket with any uncalibrated leg has implied floor None and sits in none of them. New table `implied_floor_uncalibrated` lists those tickets (any raw/none leg).
- Leg-level `legs_cal_ge_F` tables: uncalibrated legs have cal None and are excluded, as before for missing cal.
- Coverage adds `n_tickets_with_uncalibrated_legs_v2_3`, `n_uncalibrated_legs_v2_3`, `cal_source_counts_legs_v2_3` (the existing 53 settled tickets show `absent` for every leg).

## Regression test (`exp157_v2_3_regression_test.py`, scratch /tmp/exp157_v23_test only)
Eight hand-built pp4-style receipts using the real current `leg_fields()`: K1 raw (NBA rerun, MODEL_FLOOR 0.75), K2 none + raw mix (floor unset), K3 none-heavy with floor set, K4 `cbb_reliability_regular`, K5 `cal_use`, K6 `p_cal`, K7 `anchored`, K8 four `cal_use` + one raw. Scored by v2.2 and v2.3, diffing tier counts vs a baseline. Unlike the v2.2 test, no test-only `cal_use` is injected: pp3/pp4 legs now carry the fields themselves.

## Hashes (computed BEFORE running; see exp157_v2_3_SHA256.txt)
e46df6d2a62646dcf13fe938750bd7711ace71db0df5f4c669f9725f6505b5f4  exp157_floor_tier_score_v2_3.py
9fc4648979ed55526d635ddc119ac46df8151b67f6ba3d074276b7847e96507e  exp157_v2_3_regression_test.py
03ad7dbfb3aecf48e816d6497238892f849d816bb2b7da8bec7b3894d74e3570  exp157_ADDENDUM_v2_3.md
cb705d156687d821df700e028025da9fb8ea4820ec73659d1439a69ba17feda7  exp157_floor_tier_score_v2_2.py
