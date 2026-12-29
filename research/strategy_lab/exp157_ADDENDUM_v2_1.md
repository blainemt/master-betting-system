# Exp 157 ADDENDUM v2.1 — scorer of record skips leg_grades rows (written 12:07 AM PT Dec 9 2026)
Frozen and NOT edited: exp157_floor_tier_score_v2.py, exp151_floor_tier_score.py, exp157_floor_tier_spec_addendum.md.
## Problem
Since 9:56 PM PT Dec 8, data/real_kalshi_combos.jsonl carries row_type == "leg_grades" rows from Results & Grading (350 rows; first at line index 801). Each has a grading timestamp (graded_at) but no ticket result. In v2, bundle() picks the settlement as the row with the latest graded_at or settled_time, and a row counts as a settlement if event == "settlement" or result is set or graded_at is set. So the leg_grades row becomes the ticket's "settlement", it has no result/won, and the ticket drops out of the settled count. v2 report run 12:07 AM PT Dec 9: HEADLINE n_tix=46 settled=9 pending=0 (should be settled=46). The coverage block still said n_settled 53, because it uses a different path.
## Change (v2.1 = v2 + two lines + output paths)
1. bundle(): "if r.get('row_type') == 'leg_grades': continue" at the top of the row loop, so leg_grades rows are never the fill, the legs source or the settlement.
2. Outputs go to exp157_floor_tier_results_v2_1.json, exp157_floor_tier_SUMMARY_v2_1.txt and exp157_floor_tier_data_v2_1/, so the frozen v2 summary files are not overwritten. Nothing else differs from v2 (see diff in the commit).
## Verification plan (run after hashing this file and the script)
- v2.1 report: HEADLINE settled = 46 of 46 scoreable, win = 0, tickets since Dec 3 = 53 of 53.
- Truncate a copy of the combos file before the first leg_grades row (line index 801); run v2 and v2.1 in separate sandboxes on that copy; the results JSON and SUMMARY must be identical apart from generated_at and paths.
- CHECKLIST.md / EXPERIMENT_CYCLE_NOTE.md: point the scorer of record to v2.1.

## Verification results (12:09 AM PT Dec 9 2026)
- v2.1 report (12:07 AM PT): HEADLINE n_tix=46 settled=46 pending=0, win=0.0; COVERAGE n_in_window_dec3plus 53, n_settled 53. CONFIRMED 46/46 settled, 0 won, 53/53 since Dec 3. The v2 run at 12:07 AM PT gave settled=9.
- Truncated copy (first 801 lines of the combos file, before the first leg_grades row), run in two separate sandboxes under /workspace/exp157_v21: v2 vs v2.1 SUMMARY identical and results JSON identical (ignoring generated_at). Both give settled=46.
- The v2 summary and results files that my v2 report run overwrote were restored from git (last committed by c963fc3c9, 9:58 PM PT Dec 8).

## Bet Placer model_floor note (12:09 AM PT Dec 9 2026)
Commit 612a54d46 (12:06 AM PT Dec 9, research/live_snipe/dec08_hp/leg_log_fields.py) makes Bet Placer log model_floor on every pp3/pp4 leg. It defaults to 0.85 and can be overridden with MODEL_FLOOR. The Dec 8 tickets stay null. This is a logging change only. It does not change the v2.1 settlement logic. Tickets logged from now on will carry a construction floor, so the construction-floor tables in the scorer will start filling. Until then the Dec 8 tickets count as missing construction floor. Six of the 7 unscoreable tickets are missing cal or ask.

## Other strategy_lab scripts reading combos rows: same exposure? (12:10 AM PT Dec 9 2026)
Scope: rg over research/strategy_lab --glob '!*.db*', 92 python files read data/real_kalshi_combos.jsonl. leg_grades rows have no "event" key, no "result", no "won"; they do have graded_at, order_id (341 of 350), ticker and legs.
- EXPOSED, same bug (bundle() treats a row with graded_at as the settlement): exp151_floor_tier_score.py (frozen predecessor; same bundle code). Frozen, so no patch: it is superseded by v2.1 and the cycle note already says not to call it. No addendum needed beyond this list.
- EXPOSED via v2.run(): exp157_v147a_tagger.py calls e157.run() (v2). Tested in a sandbox on the current file vs a copy truncated before the first leg_grades row: identical after sorting per_ticket (only the list order differs). Not exposed in output so far because it uses the legs/tickets, not the settled flag. Frozen: no patch.
- Other v2 importers use v2.ask_of only (leg-level ask), not bundle(): exp177_mc_cap_v122a_v227a, exp173_samegame_diffleg_dependence, exp176_forward_look, exp174_ladder_runway_nested, exp177_idea226_logger, exp183_v176b_ledger, exp164_nhl_game_factor, exp163_samegame_ksubset, exp167_idea217_concentration, exp158_idea171_offset_ev_v2, exp154_exp151_addendum. Not exposed.
- NOT EXPOSED, filter on event == 'settlement' / 'accept_fill' / 'missed_legs_final_regrade', which leg_grades never matches: exp87, exp89, exp92, exp101, exp107, exp123, backtest, exp184_partA_typed_rescore, exp214_dec08_settlement_check, exp215_ticket_calib, exp211_freeze_gap8 (its pool also requires slate_date, which leg_grades lack).
- NOT EXPOSED, reads leg_grades on purpose: exp217_lib (and exp218/219 libs built on it) select row_type == 'leg_grades' explicitly.
- LATENT, treat rows with no 'event' key as placement/order rows, so leg_grades rows enter the order list: exp67_idea104_whole_book_scoreboard (adds them as orders; leg_grades have no stake/cost, so sums are unaffected as far as the fields go), exp81_idea116_inplay (checks in_game/source/note, none on leg_grades), exp130_idea166_win_autopsy and exp147_struct_build (only read placed_at, absent on leg_grades), exp147_struct_analyze (needs fees/cost/contracts). Not run; low risk but worth excluding row_type == 'leg_grades' if any of these is rerun. Not patched.
