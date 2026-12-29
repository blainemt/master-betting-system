# matchup_terms promotion + ctx wiring: byte-identical proof (Tue Dec 8 2026, ~5:35 PM PT)

Patch: research/matchup_features/promotion_patch.diff (git apply --check OK; applied). Adds engine/matchup_terms.py,
data/iteration/matchup_terms_v1.json (all 4 terms live:false) and optional ctx= on engine.cal_blend.cal_prob.

Wiring (ctx=matchup_terms.ctx_from_row(row) passed into cal_blend.cal_prob):
- models/capture_probabilities.py (capture-time freeze, used by edge_log / daily_top50)
- unders_list.py (unders board, :8787 ui_unders)
- scripts/best20.py (dabble_rows)
- scripts/daily_plan.py (list_b)
- engine/dabble_less_slips.py (pool)
New helper engine/matchup_terms.ctx_from_row(row): copies market, projected_stat, f_ewm3, b2b, opp_b2b when present; returns None if none present.
Note: pick rows do not carry f_ewm3 / b2b / opp_b2b today, so before any term is flipped live a feature feed is still needed.

## Proof A: same live tree, pre-wiring code vs wired code
out_before/ = live tree with HEAD engine/cal_blend.py loaded (before the promotion patch), callers unwired.
out_wired/  = live tree with promotion patch + ctx wiring.
| output | before sha256 (prefix) | wired sha256 (prefix) | same |
|---|---|---|---|
| unders_list.build 2026-12-07 (diagnostic) | 5c5430c729630857 | 5c5430c729630857 | yes |
| unders_list.build 2026-12-08 (diagnostic, 14 rows) | 3e7155dd6de1c552 | 3e7155dd6de1c552 | yes |
| best20.build 2026-12-07 | 81fe5a6b4bad6d05 | 81fe5a6b4bad6d05 | yes |
| best20.build 2026-12-08 | a8492c4ddc71d5d3 | a8492c4ddc71d5d3 | yes |
| capture_probabilities.freeze, top-level cal_p/raw/market on 23,521 common ids | 9e2a3f4d75266271fa5fe76dafb90e3e6dda5efccad8d363a8454a28a2eba15f | 9e2a3f4d75266271...2eba15f | yes (0 differ) |
| cal_blend.cal_prob grid on common ids | - | - | yes (0 differ) |

## Proof B: HEAD worktree (/tmp/cm_head_wt_matchup) vs wired live tree, same master.db (ro), same cal_blend_v1.json
| output | HEAD sha256 (prefix) | wired sha256 (prefix) | same |
|---|---|---|---|
| capture_probabilities.freeze, 23,636 rows incl. capture_probabilities block | 7cedfe2291474fedf5b66f733caa0555420045fe89336d023e74762d54270f98 | 7cedfe2291474fed...54270f98 | yes |
| cal_blend.cal_prob grid 23,636 rows | 54ad78cbae4199ef | 54ad78cbae4199ef | yes |
| unders_list / daily_plan.list_b / dabble_less_slips.pool | differ | differ | no: injury-feed and blowout/b2b annotations come from side files the worktree checkout lacks (e.g. "injury feed stale/missing" vs "injury: Day-To-Day"). Calibrated values per leg: 0 differ (daily_plan 64/64 and 59/59 legs, unders 14 common legs). |

## Proof C: direct cal_prob, ctx vs no ctx (wired code, all terms off), 23,650 pick_log rows (all carry a ctx)
no ctx : 94f47baff11509cd9258f0f28cf606f6268b147ca7a6999b967dae9eead9172e
with ctx: 94f47baff11509cd9258f0f28cf606f6268b147ca7a6999b967dae9eead9172e

dabble_less_slips.recommend() cannot run: pre-existing bug, ROOT = parents[3] resolves to '/'. Tested pool() directly instead.
