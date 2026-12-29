# Exp 157 addendum v2.2 — floor-provenance rule (Blindspots pass 90)

Written at the `date '+%-I:%M %p'` stamp recorded in EXPERIMENT_LOG.md, Exp 221 entry. Paper only. v2 and v2.1 are NOT edited.

## What changed vs v2.1 (ONE rule)
A ticket counts in a `construction_floor_{0.70..0.85}` tier only if
1. its model floor came from the `MODEL_FLOOR` env (`model_floor_source == 'env'`), AND
2. at least 80% of its legs are model-priced (`p_source` starts with `model`).
Otherwise `model_floor` is set to None at `ticket_status()` and the ticket lands in `construction_floor_MISSING`
(all derived tables that key on `t["model_floor"]` follow). Nothing else changes: bootstrap, tiers, windows, `leg_grades` skip, scoreability rules all as v2.1.
Outputs: `exp157_floor_tier_results_v2_2.json`, `exp157_floor_tier_SUMMARY_v2_2.txt`, `exp157_floor_tier_data_v2_2/`.

## Real field names (checked in code and receipts, not assumed)
Bet Placer fixed the 0.85 default before I started: `bdccf4659` (model_floor None unless MODEL_FLOOR set; adds `model_floor_source` and `ask_floor`) and `7a5cdeb65` (per-leg `model_floor` None and `model_floor_source='unpriced_leg'` on legs with no model p). Current `leg_log_fields.leg_fields()` writes per leg:
- `model_floor_source`: `'env'` (model-priced leg, MODEL_FLOOR set), `'none'` (model-priced leg, MODEL_FLOOR unset), `'unpriced_leg'` (market_fallback / live_ingame).
- `p_source` (written by pp3/pp4 itself, = pool `src`) and `model_source` (same value). Values seen in `fw_pool.json`: `model`, `model_rerun_*`, `market_fallback`; pp4 also emits `live_ingame`.
- Ticket-level: `model_floor` only. There is NO ticket-level `model_floor_source` in the current receipts.
Choices (documented deviations from the literal wording):
- Ticket source is `rec['model_floor_source']` if present, else derived from the legs: `'env'` iff every non-`unpriced_leg` leg source is `'env'` (and there is at least one). A ticket with legs that are all `unpriced_leg` is `unpriced_leg` (fails).
- "p_source == 'model'" is implemented as `p_source` startswith `model`, the builder's own definition of model-priced (`leg_fields.is_model`), so `model_rerun_*` NBA/NHL prop legs count as model. The strict `== 'model'` share is also computed (`share_strict`) and stored on each ticket for sensitivity; it is not used for the gate.
- Legs missing `p_source` fall back to `model_source`.

## Legacy tickets (the 46 construction-floor tickets) — grandfathering, disclosed
The 46 Dec 3–8 tickets in a tier get their floor from `research/bankroll_scaling/ticket_meta.jsonl`; none has a `p_source` or `model_floor_source` on any leg (only some carry a `model_source` label such as `blend50(model,book_nb)`). Applying the new rule literally would demote all 46 and zero the test. Rule used: a ticket with NO provenance fields anywhere (no ticket `model_floor_source`, no leg `model_floor_source`, no leg `p_source`) is `legacy_grandfathered` if its timestamp is before Bet Placer commit `612a54d46` (2026-12-09 00:06:57 PT), else it fails (`legacy_no_provenance_after_cutoff`). Consequence: the 80%-model-legs check is NOT applied to the 46 legacy tickets because it cannot be (no per-leg source). The legacy tiers therefore remain unverified for model-leg share. This is a known hole, not a pass.

## Regression test
`exp157_v2_2_regression_test.py` builds pp4-style receipts by hand from `fw_pool.json` using the real `leg_fields()` (imported read-only, bytecode off) and writes only to `/tmp/exp157_v22_test/`. pp4.py `DRY=1` was not used: it prints the selected legs and exits before any receipt exists, after running the live pregame/state check. Scored with v2.1 and v2.2 by diffing tier counts against a baseline run. Cases: T1 MODEL_FLOOR unset as built, T1b same with test-only `cal_use`, T2 MODEL_FLOOR=0.85 with mostly market_fallback legs, T3 MODEL_FLOOR=0.75 all model legs (positive control), T4 the 612a54d46 bug shape (0.85 on every leg, no source), T5 80% model legs (boundary, passes), T6 60% (fails).
Finding to relay: pp3/pp4 legs carry no `cal_use`/`cal_p` (`p_cal` is the builder's name and only for CBB model legs), so v2.x marks every fresh pp3/pp4 ticket `missing_cal_or_ask` = unscoreable, and such a ticket appears in NO tier table, not even MISSING. T1 shows this as built; T1b adds `cal_use` (test-only) to show the MISSING routing.

## Hashes (computed BEFORE running; see exp157_v2_2_SHA256.txt)
cb705d156687d821df700e028025da9fb8ea4820ec73659d1439a69ba17feda7  exp157_floor_tier_score_v2_2.py
db80f77e3ea33d7199f1a5a0f66f3aa9076fd2275b637e596cb7b77a54c7b384  exp157_v2_2_regression_test.py
a242b06d211900a62237fb7eb924a3335a816fea06e22db48ef117a7488d203e  exp157_ADDENDUM_v2_2.md
a9a411c18df7de5981704c931a5f5a19ea214f29cbd82b587512cc9fd85dd0aa  exp157_floor_tier_score_v2_1.py
6d06adcd837d3df5d5a6885fb95bd7eaf2b199d1370482fd161ee185b275a739  exp157_floor_tier_score_v2.py
