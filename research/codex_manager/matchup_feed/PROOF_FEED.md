# Byte-identical proof, matchup feature feed (Tue Dec 8 2026, ~6:58 PM PT)

One process, live tree, read-only master.db (mode=ro, pick_log id <= 370957, 24051 pre-tip rows since Dec 6), network disabled. Configs run back to back:
- A = BEFORE: engine/matchup_terms.py exactly as in 690308293 (`git show`, monkeypatched in; no worktree, no checkout)
- B = AFTER, shipped flags (all terms live:false): feed never called (0 calls)
- C = AFTER with the feed FORCED ON (`any_live` -> True), every term still live:false: 27876 ctx builds called the feed, 7421 of them got at least one of f_ewm3/b2b/opp_b2b
- A2 = BEFORE again (drift control; identical to A, so no data drift during the run)

Outputs compared as canonical JSON (sort_keys, indent=1) sha256, like matchup_terms_wiring/PROOF.md (calibrated values included: unders_list/best20/daily_plan rows, dabble_less_slips.pool, capture_probabilities.freeze incl. cal_p and the capture_probabilities block, and cal_blend.cal_prob grid called with ctx=ctx_from_row(row)).

| output | n | sha256 (A = B = C = A2) | identical |
|---|---|---|---|
| unders_list.build.2026-12-07 | 0 | 5c5430c7296308577bd875c022a9ac0d5624a9e5de61a42778f09a13b6ea9674 | yes |
| best20.build.2026-12-07 | 0 | 81fe5a6b4bad6d05b8db66bd1935c509a8b780f7a23e254ccd515542804c515f | yes |
| daily_plan.list_b.2026-12-07 | 64 | 46ba1f97d430809233cd30f17a8eaadbcdc6fb7eb6499f487eb070b1070205af | yes |
| dabble_less_slips.pool.2026-12-07 | 2 | 6ee04b8a23151e724fd44c9ecb6b47a632e3339b4d9f64510f4baa3c22bc76e7 | yes |
| unders_list.build.2026-12-08 | 20 | eb877bdbbd7fd52fba8f14285ae8cd63d2ab94ccdd707d24323b41a1e4931598 | yes |
| best20.build.2026-12-08 | 0 | a8492c4ddc71d5d3ea3a56f72ef878adfd185518d086d2b604d3ded856a5084e | yes |
| daily_plan.list_b.2026-12-08 | 61 | 92179cddcdf6f1e8ac92805a1da5e9a2133ce082d8825c0afbc2f5285d12c5a7 | yes |
| dabble_less_slips.pool.2026-12-08 | 2 | 3521652b57b6e1032598522167332fd614bcf02ba695193cd89e1c6773c52b80 | yes |
| capture_probabilities.freeze.pick_log_dec6_8 | 24051 | b52e2357acfc91bcce46fe0a53430493fac0b782ad48184063f664a1fe8d8ba9 | yes |
| cal_blend.cal_prob_ctx_from_row | 24051 | 1bb6488886c7f418183c20f62e56181adc47f27379864b2300c81444f4c66647 | yes |

Notes: best20.build returns 0 rows on both dates and unders_list.build 2026-12-07 returns 0 (same as the earlier proof). dabble_less_slips.recommend() is skipped (pre-existing ROOT bug); pool() is tested directly.
Script: proof_feed.py; raw run: proof_feed_run.txt; result: proof_feed_result.json.
