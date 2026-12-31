# Model / patch release ledger (RELEASES.md)

Maintained by Bugs (release tracking, charter 10.x). Lists every patch, model or calibration change that is prepared but not live, plus recently
applied/rejected ones for the record. Append new dated status lines; do not rewrite old ones.
Status values: pending, applied, rejected, expired. "Landed?" = checked with `git apply --check` / `git apply --reverse --check` against HEAD **8f5665a62**
(Wed Dec 9 2026 1:04 AM PT), plus reading the target files. Times PT.

## Summary (as of Dec 9 2026 1:04 AM PT)
| ID | Item | Applies to | Owner who applies | Status |
|---|---|---|---|---|
| R-01 | Issues sched-tick Row.get fix (657525c74) | :8787 scheduler / models/nba_event_forecasts.py | Grok Bot | pending: :8787 restart |
| R-02 | Issues hard 60% quote floor, pp3/pp4 (425e97d6c) | Bet Placer pp3/pp4 | Bet Placer | rejected (Dec 9 ~12:40 AM) |
| R-03 | Issues log-only pct_of_posted (e80a19f53) | pp3/pp4 | Bet Placer | applied (ced37bd5e, 12:39 AM Dec 9) |
| R-04 | Issues NFL leg_floor calibrated-p gate (1ab057682), CoS-028 | engine/leg_floor.py (imported by :8787 and Bet Placer) | Grok Bot | pending: bundle B-1 |
| R-05 | Matchup Engineer phase-3 terms promotion (66a1028dd) | engine/matchup_terms.py + data/iteration/matchup_terms_v1.json | Grok Bot (live model/calibration) | code applied OFF (690308293); live flip pending forward gate |
| R-06 | model_floor default 0.85 went live (612a54d46) | pp3/pp4 leg logging | Bet Placer | applied 12:06 AM, reverted 12:24 AM (bdccf4659) |
| R-07 | Bugs per-leg model_floor None on unpriced legs (7a5cdeb65) | pp3/pp4 leg logging | Bet Placer (code already committed) | applied (committed; used on next pp3/pp4 run) |
| R-08 | Bugs BUG-003 :8787 NFL via gate (app_v2_nfl_gated.patch) | app.py run_v2_predictions | Grok Bot | pending: bundle B-1 |
| R-09 | Bugs BUG-006a NFL snap name-join fix (nfl_core_snap_name_fallback.patch) | models/v2/nfl/core.py (model in use) | Grok Bot | pending: bundle B-1 |
| R-10 | Bugs/Model Researcher BUG-006b retrain gate | NFL v2 artifacts (new non-overwriting path) | Grok Bot (after retrain comparison) | pending: retrain + holdout result |
| R-11 | Issues predict_daily in-process input gate (449e604c3) | models/v2/nfl/predict_daily.py | Grok Bot (live model) | pending; overlaps R-08/gated wrapper |
| R-12 | Issues 0.5 unknown_neutral placeholder fix (73a6955b1) | engine/leg_floor.py, engine/parlay_rules.py | Grok Bot | pending |
| R-13 | Codex Manager interim preblend gate (9452a5464) | build5.py | Bet Placer | pending / likely superseded by GATE2 (stale) |
| R-14 | Codex Manager snapshots rollover support (e15ee29e7) | recorder + readers | Grok Bot (recorder) | pending; ops (Backup/Issues lane) |
| R-15 | Codex Manager forever2 limit-check patch (1a43b0057, staged on disk Dec 7) | forever2.sh | Grok Bot (protected) | applied on disk (string present) |

## Bundle B-1: next :8787 restart (NFL fix bundle)
- Members: R-08 (BUG-003 app.py gated NFL), R-09 (BUG-006a snap name-join), R-04 (Issues NFL leg_floor calibrated p). R-01 (sched-tick fix) and R-12 (0.5 placeholder) also touch :8787-loaded code and can ride the same restart.
- Status: **pending, Dec 9 1:04 AM PT.** Waits on Blaine's go-ahead through Grok Bot for the :8787 restart (CoS OPEN_ITEMS: "The CoS-028 fix waits on the :8787 go-ahead from Blaine"). NFL props stay banned from tickets until then. Next NFL slate: **Dec 13**.
- Correction to earlier plan: Grok Bot is NOT applying BUG-006 now; it is bundled with BUG-003 and Issues' NFL leg_floor patch for that restart.
- `git apply --check` against HEAD 8f5665a62 (1:04 AM PT Dec 9): R-09 OK, R-08 OK, R-04 OK. None regenerated.
- Order inside the bundle: apply R-09 (join fix) as-is first; R-10 (retrain) decides only whether retrained weights replace the current weights.
- Rollback of the bundle: `git apply -R` each patch in reverse order; NFL props stay off tickets until verified.

## Entries

### R-01 Issues 657525c74: scheduler tick "'sqlite3.Row' object has no attribute 'get'" (Dec 8 6:07 PM)
- Patch: research/issues_bot/sched_tick_fix/nba_event_forecasts_row_get.patch (one line `event = dict(event)` in lock_set).
- Owner: Grok Bot (:8787 loads the module at startup).
- Test: research/issues_bot/sched_tick_fix/probe_tick_steps.py / run_lock_forecasts_fixed.py (out-of-process).
- Shadow vs live: none yet.
- Rollback: `git apply -R` the patch, restart.
- Status: **pending (Dec 9 1:04 AM PT)**, not landed (`git apply --check` OK). Waits on the :8787 restart. :8787 is down since the Dec 8 7:33 PM OOM; data/logs/app.log has 162 tick-error lines with this message.

### R-02 Issues 425e97d6c: pp3/pp4 hard minimum-quote floor (60% of posted, all-in, no env override) (Dec 9 12:16 AM)
- Patch: research/issues_bot/pp_quote_floor/pp_quote_floor.patch.
- Owner: Bet Placer (owns placers).
- Test: research/issues_bot/pp_quote_floor/test_quote_floor.py (dry run on FW1-3/FX1-3: would have refused FW1-FW3, FX1, FX2; kept FX3).
- Shadow vs live: replay only (above).
- Rollback: n/a (not applied).
- Status: **rejected (Dec 9 ~12:40 AM PT)**. Bet Placer declined: Blaine's Dec 3 instruction to take the best real fill and never skip a placement because of the posted fraction (pp_quote_floor/README.md UPDATE). CoS 1:12 AM: "No hard quote floor; requote toward 0.85 fill/fair instead". The patch no longer applies cleanly against HEAD (conflicts with ced37bd5e logging); regenerate only if revived.

### R-03 Issues e80a19f53: pp3/pp4 log-only all-in pct_of_posted + pre_accept row (Dec 9 12:38 AM)
- Owner: Bet Placer.
- Test: research/issues_bot/pp_quote_floor/test_pct_logging.py (selection identical in 12/12 saved quote rounds).
- Shadow vs live: replay (identical selection).
- Rollback: revert ced37bd5e (logging only).
- Status: **applied (ced37bd5e, Dec 9 12:39 AM PT)**. Patch reverse-check shows LANDED.

### R-04 Issues 1ab057682: NFL props calibrated-p gate in engine/leg_floor.py (CoS-028) (Dec 9 12:36 AM)
- Patch: research/issues_bot/nfl_prop_calib_fix/leg_floor_nfl_props.patch: NFL player props count only with `nfl_props_fixed_p` from scripts/nfl_props_fixed.py; fail closed otherwise.
- Owner: Grok Bot (engine/leg_floor.py is tracked and imported by :8787 and Bet Placer).
- Test: research/issues_bot/nfl_prop_calib_fix (calib_eval: the 176 Brier .3344 served -> .2420 fixed; market .2415).
- Shadow vs live: offline rescore only (walk-forward); no live shadow.
- Rollback: `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**, not landed, `git apply --check` OK. Bundle B-1; waits on Blaine's :8787 go-ahead via Grok Bot.

### R-05 Matchup Engineer 66a1028dd: phase-3 matchup terms promotion package (Dec 8 3:33 PM)
- Patch: research/matchup_features/promotion_patch.diff.
- Owner: Grok Bot / Codex (engine source, calibration layer).
- Test: tests/test_matchup_terms_wiring.py; research/codex_manager/matchup_terms_wiring/PROOF.md (byte-identical with terms off).
- Shadow vs live: retro gate 0/4 pass; forward scoring from Dec 8 (phase3_forward.json rows 0 as of Dec 9 12:57 AM).
- Rollback: set `live:false` in data/iteration/matchup_terms_v1.json, or `git apply -R`.
- Status: **code applied OFF (690308293, Dec 8 5:33 PM PT; feed d3179f06a)**; all four terms `live:false`. Live flip **pending** the forward gate (>= 7 nights of Dec 8+ data). The original .diff no longer applies because it is already in.

### R-06 model_floor default 0.85: live 12:06 AM, reverted 12:24 AM Dec 9
- Live: **612a54d46** (Dec 9 12:06 AM PT) "leg_log_fields: default model_floor 0.85 (standing ask floor) so every leg logs it".
- Revert: **bdccf4659** (Dec 9 12:24 AM PT) "leg_log_fields: model_floor None unless MODEL_FLOOR set; log ask_floor + model_floor_source separately (Blindspots pass 90)".
- Owner: Bet Placer (leg_log_fields.py).
- Test: tests/test_leg_log_fields_model_floor.py (Bugs, 7a5cdeb65).
- Shadow vs live: no ticket placed with the 0.85 default (Blindspots pass 90).
- Rollback: already reverted.
- Status: **applied then reverted (Dec 9 12:06 -> 12:24 AM PT)**.

### R-07 Bugs 7a5cdeb65: per-leg model_floor None on unpriced legs even with MODEL_FLOOR set (Dec 9 12:42 AM)
- Owner: Bet Placer.
- Test: tests/test_leg_log_fields_model_floor.py (2 pass).
- Shadow vs live: none yet (next pp3/pp4 receipt).
- Rollback: revert 7a5cdeb65.
- Status: **applied in repo (Dec 9 12:42 AM PT)**; logging only.

### R-08 Bugs BUG-003 d51576071: :8787 run_v2_predictions runs NFL through the gated wrapper
- Patch: research/bugs/app_v2_nfl_gated.patch (app.py: NFL -> scripts/nfl_predict_gated.py --no-refresh).
- Owner: Grok Bot (:8787).
- Test: same routing tested for weekend slate in tests/test_weekend_slate_nfl_gated.py (a54ac03b6); gate dry run Dec 13 PASS.
- Shadow vs live: none yet.
- Rollback: `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**, `git apply --check` OK. Bundle B-1.

### R-09 Bugs BUG-006a d51576071: NFL snap-count name-join fallback (join fix)
- Patch: research/bugs/nfl_core_snap_name_fallback.patch (models/v2/nfl/core.py: fill rows the full-name join missed via game_id+team+"F.Last" when unique).
- Owner: Grok Bot (protected: model in use). Apply as-is, per Model Researcher's decision (Dec 9 ~1:01 AM).
- Test: research/bugs/check_nfl_snap_name_join.py (read-only). Reconciled counts, active rows 36,606: 361 missing-to-0 before, 23 after, 338 recovered (~0.9%); 357 = total rows changed including 19 inactive rows (see BUG_LOG correction).
- Shadow vs live: Model Researcher built patched/unpatched feature copies under research/model_release/nfl_bug006/ (Dec 9 1:03 AM); results pending.
- Rollback: `git apply -R research/bugs/nfl_core_snap_name_fallback.patch`.
- Affected legs: research/bugs/feature_bug_affected_legs.jsonl (16 graded legs: Dabble 10, Kalshi 6; Gainwell/Knight).
- Status: **pending (Dec 9 1:04 AM PT)**, `git apply --check` OK. Bundle B-1 (next :8787 restart; waits on Blaine via Grok Bot). NFL props banned until then.

### R-10 BUG-006b: retrain NFL v2 on corrected snap join, gated by holdout
- Plan (Model Researcher decision, Dec 9 ~1:01 AM): after R-09 is applied, retrain on the corrected data. Swap in retrained weights only if they beat the current ones on the 2026 holdout: lower log loss on the yardage/receptions legs AND upper bound of a game-clustered bootstrap CI below 0. Otherwise keep current weights with the fixed join.
- Owner: Model Researcher retrains; Grok Bot swaps (live model).
- Test: 2026 holdout log loss, yardage/receptions legs, game-clustered bootstrap CI (to be produced by Model Researcher).
- Shadow vs live: Model Researcher may retrain now on a copy at a non-overwriting model path so the comparison is ready at swap time.
- Rollback: keep / restore current artifacts (retrain writes a new path, so current weights are untouched).
- **Result (Model Researcher, Dec 9 ~1:30 AM PT): SWAP FAILS, KEEP current weights.** Retrain on patched join (model path research/model_release/nfl_bug006/model_patched/, not for swap) vs live on 2026 weeks 7-13 holdout (4,050 rows, 100 games): pooled log loss B-A +0.00048 [-0.00018, +0.00124]; fails the CI-upper<0 gate. Reproduction of live holdout metrics within 0.0004 per market. Current weights fed the fixed join (C-A): -0.00000 [-0.00020, +0.00019]: neutral, only 10 holdout rows change (Knight/Gainwell rush yds, mean +3.9 yds). Affected players B-A +0.00002 [-0.037, +0.041] (22 rows). Real book lines 2025: B-U -0.00013 [-0.00067, +0.00045]. 16 tagged legs scored with and without: see REPORT.md (fix raises p on the lost Kalshi Knight over 9.5 legs .806->.873; no evidence it would have avoided them). Side note: live pbp_teams.csv now covers 2025-26 only; retraining on it does not reproduce live weights. Report: research/model_release/nfl_bug006/REPORT.md.
- Status: **resolved: KEEP weights; apply R-09 join fix at inference with bundle B-1 (neutral, correctness fix).**

### R-11 Issues 449e604c3: predict_daily in-process input gate (Dec 8 4:22 PM)
- Patch: research/issues_bot/nfl_rec_rootcause/predict_daily_input_gate.patch (adds refresh + gate inside models/v2/nfl/predict_daily.py).
- Owner: Grok Bot (live model file).
- Test: none dedicated; wrapper scripts/nfl_predict_gated.py (73a6955b1) does the same checks outside.
- Shadow vs live: none.
- Rollback: `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**, not landed. Overlaps the gated wrapper approach; decide whether it is still wanted before applying (possible **stale** duplicate).

### R-12 Issues 73a6955b1: 0.5 'unknown_neutral' placeholder must be MISSING (Dec 8 4:33 PM)
- Patch: research/issues_bot/nfl_placeholder_audit/unknown_neutral_missing.patch (engine/leg_floor.py, engine/parlay_rules.py).
- Owner: Grok Bot (engine used by :8787 / builders).
- Test: research/issues_bot/nfl_placeholder_audit/test_placeholder_missing.py (OVERLAY run: patched engine returns None).
- Shadow vs live: none.
- Rollback: `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**, not landed. Could ride bundle B-1.

### R-13 Codex Manager 9452a5464: interim preblend gate in build5 (Dec 8 4:31 PM)
- Patches: build5_blend_gate_preblend.patch (conflicts with current build5), build5_blend_gate_preblend_on_worktree_gate2.patch (applies).
- Owner: Bet Placer.
- Test: research/codex_manager/blend_offset_refit (refit NO-SHIP).
- Shadow vs live: none.
- Rollback: `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**. build5 now has opt-in GATE2 (7036a973c) that applies the same preblend >= ask+fee test, and GATE3 market_rank_model_veto. Likely **stale/superseded**; Bet Placer to confirm.

### R-14 Codex Manager e15ee29e7: snapshots.db rollover recorder/reader gate (Dec 8 6:54 PM)
- Patch: research/codex_manager/snapshots_rollover/patches/rollover_support.patch.
- Owner: Grok Bot (recorder is protected).
- Test: 46 synthetic pytest tests.
- Shadow vs live: dry-run estimates only.
- Rollback: rollover.py --restore; `git apply -R`.
- Status: **pending (Dec 9 1:04 AM PT)**, not landed. Ops lane (Backup/Issues); needs Blaine's words for live DB changes.

### R-15 Codex Manager 1a43b0057: forever2 usage-limit check (Dec 7 9:15 PM)
- Owner: Grok Bot (forever2 protected).
- Test: bash -n OK (per Codex log).
- Rollback: research/codex_manager/backups/forever2.sh.pre-2026-12-07-2115.
- Status: **applied on disk** (forever2.sh contains "hit your usage limit"); takes effect at the next forever2 restart.

## Older patches (before Dec 6) not reviewed
Dec 1-4 Codex Manager build5 / cbbpool / place2 guard patches target dec03_hp builders and mostly conflict with current files; likely superseded. Not entered; review on request.


## Update Dec 9 2026 3:10 AM PT (Bugs pass, HEAD 6e677d69c before this commit)
- Bundle B-1 re-checked: R-08, R-09, R-04 still apply cleanly (git apply --check OK), not landed. Status unchanged: **pending** Blaine's :8787 go-ahead via Grok Bot.
- R-16 Issues 1ca4f5429 exec_log_fields receipt-fields patch (received_ts, requote_rule_active, pct_filled, source_game_id, tip_time_utc): **applied** c37c7619b (Dec 9 1:11 AM PT), log-only. Owner Bet Placer. Rollback: git revert c37c7619b.
- R-17 Bet Placer 26eb79af6 + 4b25037d9 (build5 RANK_ASK ask-only ranking, lowest ask first in band; guards.py firm-avoid): **applied** in repo Dec 9 1:20 / 1:33 AM PT (placer code, Bet Placer applies). Kill switches RANK_ASK=0, CORR_FIRM_AVOID=0. Open: NMAX default 70 (Blindspots QA-0150).
- R-18 fwpool 6581f1650 (NCAAB market anchor before MOD; drop market_fallback / live_ingame without live_p): **applied** Dec 9 1:38 AM PT. Kill switches NCAAB_MKT_ANCHOR=0, ALLOW_MKT_FALLBACK=1.
- R-19 Strategy Lab 2cbd4f349 leg_log_fields unpriced-leg label: **applied** 2:16 AM; label amended by Bugs BUG-014 (cal_source 'none').
- R-20 Bugs BUG-012/013/014 (slate_of.py receipt slate_date; pp4 share() slate; CBB anchor flag; unpriced label): **applied in repo** Dec 9 ~3:10 AM PT, takes effect on the next build5/pp3/pp4 run. Owner Bet Placer (placer files). Tests: tests/test_receipt_slate_date.py, tests/test_leg_log_fields_bug013_014.py. Shadow vs live: Dec 8 receipts replay to the same slate_date; selection untouched. Rollback: git revert of the Bugs commit.
- Model Continuous be384a302 (Dec 9 calibration candidates frozen + forward gates): paper prereg only, nothing to apply yet; track when a candidate passes its gate.

## Update Dec 9 2026 6:12 AM PT (Bugs pass, HEAD fb0c038de before this commit)
- Bundle B-1 re-checked: R-08 (app_v2_nfl_gated.patch), R-09 (nfl_core_snap_name_fallback.patch) and R-04 (research/issues_bot/nfl_prop_calib_fix/leg_floor_nfl_props.patch) still pass `git apply --check` and have not landed. Status unchanged: **pending** Blaine's :8787 go-ahead via Grok Bot. The next NFL slate is Dec 13.
- R-21 Bet Placer 4172d4647 (ASK_CEIL=0.95; CBB totals YES excluded; slate date taken from SLATE_DATE/--date/today PT; fwpool discovers games from Kalshi; NMAX 70->40, pp3/pp4 MAXLEGS 99->40): **applied** in repo Dec 9 5:20 AM PT. Owner Bet Placer. Kill switches: ASK_CEIL=1, CBB_TOTALS_YES_EXCLUDE=0, NMAX/MAXLEGS env. Rollback: git revert 4172d4647. Open items: Blindspots QA-0553 (ceiling level) and pass 95 (assembly order, R-25).
- R-22 NHL Specialist 81803a6af (fwpool rr_p NHL team-code normalisation): **applied** Dec 9 5:25 AM PT. Blindspots PASS.
- R-23 7fc2bbe52 / 8ddd3a1c0 (dry/run4 and dry6_env NMAX 60->40): **applied** Dec 9 5:22 AM PT (placer env, Bet Placer).
- R-24 Bugs BUG-015 a8bd59cab (fwpool NBA Kalshi/ESPN team-code join) and BUG-016 fb0c038de (pp3 share cap on non-Dec-8 slates): **applied in repo** Dec 9 ~6:08 AM PT. Each takes effect on the next fwpool/pp3 run. Owner Bet Placer (placer files). Tests: tests/test_fwpool_rr_teams_nba_codes.py, tests/test_pp3_share_cap_slate.py. Shadow vs live: Dec 10 NBA games matched 13/13 vs 8/13. Dec 8 share rule replays the same. Rollback: git revert a8bd59cab / fb0c038de.
- R-25 Bugs BUG-017 research/bugs/pp3_pp4_assembly_asc_band.patch (pp3/pp4 default assembly order = >=0.825 band first, then lowest ask; SORTDESC=1 escape; sort_order logged): **pending**. Bet Placer to decide and apply; does not touch :8787. Test: DRY pp4 TARGET 10 should give about 20 legs or fewer (30 now). Shadow: Dec 8 pool 10x 30 -> 20 legs, 20x 35 -> 29. Rollback: git apply -R or SORTDESC=1. Expires if not applied by Dec 12.
- 4f023e919 (Codex Manager MODEL_FLOOR-unset regression test): test only, nothing to apply.

## Update Dec 9 2026 9:08 AM PT (Bugs pass, HEAD eba9d79fa before this commit)
- Bundle B-1 re-checked: R-08, R-09 and R-04 still pass `git apply --check` and have not landed (the reverse check fails). Status unchanged: **pending** Blaine's :8787 go-ahead through Grok Bot. Next NFL slate Dec 13.
- R-10 (NFL BUG-006b retrain swap): summary table corrected to **rejected Dec 9 ~1:30 AM PT**. The swap failed the holdout gate (76f31df8b), so current weights stay. R-09's join fix still rides B-1.
- R-25 BUG-017 (pp3_pp4_assembly_asc_band.patch): still **pending** with Bet Placer. It applies cleanly, has not landed, and pp3/pp4 have been unchanged since fb0c038de (6:00 AM). Expires Dec 12.
- R-26 Bugs BUG-018 166457b76 (Forward Tracker grader stores Kalshi scalar as final void, kept out of hit-rate denominators): **applied** Dec 9 7:56 AM PT. Research grader only, owned by Bugs; no placer or model effect. Rollback: git revert 166457b76.
- R-27 Bugs BUG-019 40c9b4522 (scalar = DNP fair-price settle: stores settlement_value, sidecar results_scalar_sv.jsonl, reports scalar-leg P&L): **applied** Dec 9 9:00 AM PT. Research grader only. Test: tests/test_forward_tracker_scalar_sv.py. Shadow vs live: graded segments are identical; reported P&L total goes from -$168.70 to -$171.65 once scalar legs are included (-$2.95 over 92 legs). Rollback: git revert 40c9b4522. The sidecar is append-only and can be ignored.
- R-28 Bugs BUG-020 eba9d79fa (research/strategy_lab/claim_exp.py atomic experiment-number claim): **applied in repo** Dec 9 9:01 AM PT. It takes effect only once Strategy Lab calls it before writing exp<N> files (handoff to Strategy Lab). Test: tests/test_strategy_lab_claim_exp.py. Rollback: stop calling it.
- No new prepared model or calibration patches found since 6:12 AM PT. Checked git log for added .patch files, research/*/*.patch newer than 6 AM, and commits to pp3/pp4, app.py, engine and models/v2. Scout-245 (calibrators overshoot on big moves) and R&G 216bde99c are exploratory or paper only, with nothing to apply.

## Update Dec 9 2026 12:15 PM PT (Bugs pass, HEAD 73886d91c before this commit)
- Bundle B-1 re-checked: R-08 (app_v2_nfl_gated.patch), R-09 (nfl_core_snap_name_fallback.patch) and R-04 (leg_floor_nfl_props.patch) still pass `git apply --check` and have not landed (reverse check fails). Status unchanged: **pending** Blaine's :8787 go-ahead through Grok Bot. Next NFL slate Dec 13.
- R-25 BUG-017 (pp3_pp4_assembly_asc_band.patch): still **pending** with Bet Placer. Applies cleanly, not landed; pp3/pp4 unchanged since fb0c038de (6:00 AM). Blindspots pass 101: apply it or set SORTASC=1 before the first Dec 9 pp3/pp4 wave. Expires Dec 12.
- R-28 BUG-020 claim_exp.py: **adopted**. research/strategy_lab/exp_claims.jsonl holds claims 244-248 (11:01 AM and 11:55 AM PT); Blindspots pass 100 confirmed 240-243 went through it.
- R-29 Issues a05b7974b research/issues_bot/empty_lists/feed_cadence_vs_quote_age.patch (feeds/__init__.py idle Dabble/book capture cadence 10800s -> 5400s so it stays under the builders' 2h DABBLE_MAX_AGE_H; adds tests/test_feed_cadence_vs_quote_age.py, which fails on current code): **pending**. feeds.scheduler_loop runs inside :8787, so Grok Bot applies it, only with Blaine's go-ahead and on the next :8787 restart (can ride bundle B-1). `git apply --check` OK at 73886d91c, not landed. Shadow vs live: Dec 8 morning had Dabble capture gaps at 15/17/18 UTC and 164 props50 exclusions for "Dabble quote older than 2h". Note: it does not unblock the daily lists by itself; the calibration-registry gate (no certificate, valid_until Nov 7) rejects every row first. Rollback: git apply -R.
- R-30 Issues 159eb6a8a Dec 10 NBA/NHL events sidecar (data/events_seed_2026-12-10.json, research/issues_bot/events_seed/merge_events_sidecar.py): **pending**. Merging writes master.db events, so Grok Bot runs it, only after :8787 is back or Blaine approves. Check: check_predictions_vs_sidecar.py. Expires after the Dec 10 slate once the app has refreshed events itself.
- R-31 Issues 4db838395 + 53b897cbd pick_log Dec 8+ result sidecar (data/pick_log_results_backfill_20261208plus.jsonl: 5,274 rows = 2,742 win / 2,248 loss / 284 void; merge_sidecar_into_pick_log.py, dry run by default, --apply backs up master.db then updates only rows WHERE result IS NULL): **pending**. Writes master.db, so Grok Bot runs --apply only with Blaine's approval. Bugs check: 'void' is an existing pick_log result (14,104 rows) that models/iterate.py, models/real_entries.py and pick_tracking hit-rate paths already exclude, so merged voids will not count as losses. Blindspots pass 101 independently re-checked the 284 voids (all Dabble/Underdog, none Kalshi). Rollback: restore from the backup the script writes.
- No new model or calibration patches found since 9:08 AM PT. Checked commits to research/live_snipe, engine, models/v2, app.py, scripts, feeds and recorder (none since 6:00 AM), new .patch files, and the Codex/Strategy Lab/Model Continuous batches (paper or exploratory only; MR-44 recert audit could issue no certificate, nothing to apply).


## Update Dec 9 2026 2:58 PM PT (Bugs pass, HEAD f1d27d99c before this commit)
- R-25 BUG-017 (pp3_pp4_assembly_asc_band): **applied** by Bet Placer in 034f3e237 (Dec 9 12:05 PM PT), carried into dec09_hp/pp4.py. Live check: DEC09A receipt (data/real_bets/dec09_DEC09A_receipt.json, 2:23 PM PT) logs sort_order='asc_band_0.825'. The .patch file no longer applies because it has landed in a different form. Rollback: SORTDESC=1.
- Bundle B-1 re-checked: R-08, R-09, R-04 still pass `git apply --check` and have not landed. **Pending** Blaine's :8787 go-ahead through Grok Bot. Next NFL slate Dec 13.
- R-29 feed_cadence_vs_quote_age.patch: still applies, not landed. **Pending** (Grok Bot, :8787 restart).
- R-32 Bugs BUG-021 (dec09_hp/pp3.py qlist() skips quotes missing no_contracts_fp): **applied in repo** Dec 9 2:58 PM PT. Placer crash guard only, no selection change. Test: tests/test_pp_quote_contracts_guard.py. Rollback: git revert.
- No new model or calibration patches since 12:15 PM PT: no new .patch/.diff files; no commits to app.py, engine, models/v2, feeds, scripts or recorder. Leg-provenance rules 2026-12-09.2 (0bddd3ea1, 9d93bbfd8) are report-only labels, nothing to apply.


## Update Dec 9 2026 3:05 PM PT (Bugs: Strategy Lab leads, settle cap + exp217 LG)
- R-33 Bugs BUG-022 research/bugs/settle_status.py (status-aware settle helper; new file, no frozen exp edited): **available, not wired in**. Owner to adopt: Strategy Lab (call it from new addendum scripts, or prewarm before default-cap scorers run tonight). Test: tests/test_settle_status_bug022.py (4 pass). Rollback: stop calling it; delete the new sidecar research/bugs/settle_status_cache.jsonl. No model, placer or protected process involved.
- R-34 Bugs BUG-023 exp217 LG arm: no patch. Addendum note only (research/bugs/BUG-023_exp217_LG_leg_grades_note.md); Strategy Lab decides on an LG-clean arm.

## Update Dec 9 2026 6:05 PM PT (Bugs pass, HEAD d3e3a2009 before this commit)
- R-35 Bugs BUG-024 (dec09_hp leg_log_fields.script_name + build5 rfq-log source stop stamping dec08_hp): **applied in repo** Dec 9 6:05 PM PT. Logging only. Test: tests/test_dec09_receipt_source_bug024.py. Rollback: git revert.
- R-33 BUG-022 settle_status.py: **adopted** by Strategy Lab (exp267_book_agree.py and exp270_idea327.py import it; Exp 269 prewarm ran with no cap).
- Bundle B-1 re-checked: R-08, R-09 and R-04 still pass `git apply --check` and have not landed. **Pending** Blaine's :8787 go-ahead through Grok Bot. Next NFL slate Dec 13. R-29 feed_cadence patch still applies and has not landed: **pending**.
- No new model or calibration patches since 3:05 PM PT: no new .patch/.diff files, and no commits to app.py, engine, models/v2, feeds, scripts or research/live_snipe. The Edge Scout oos_grade.py and bullbear_grade.py changes are research graders, with nothing to apply.

## Update Dec 9 2026 9:05 PM PT (Bugs pass, HEAD d8836c008 before this commit)
- R-36 Bugs BUG-026 (dec09_hp fwpool carries the raw CBB model p; leg_log_fields adds model_p_raw and model_p_kind): **applied in repo** Dec 9 9:05 PM PT. Logging only; takes effect on the next fwpool/pp3/pp4 run. Owner Bet Placer (placer files). Test: tests/test_cbb_model_p_raw_bug026.py. Shadow vs live: selection and pricing are identical (no change to pre); receipts gain 2 fields. Rollback: git revert.
- Bundle B-1 re-checked: R-08 (app_v2_nfl_gated.patch), R-09 and R-04 still pass `git apply --check` and have not landed. :8787 was restarted at about 1:31 PM PT Dec 9 without them (app.py v2-predict still runs models/v2/nfl/predict_daily.py ungated). **Pending** Blaine's go-ahead through Grok Bot. Next NFL games: MIN@NE Dec 10 (forecast made ungated at 5:13 PM; inputs reach week 13 per the gate log, so the lag rule would pass), then Dec 13.
- R-29 feed_cadence_vs_quote_age.patch: still applies, not landed. **Pending**.
- R-30 Dec 10 NBA/NHL events sidecar: **expired (not needed)**. Data Guardian's 6 PM pass shows master.db has Dec 10 events matching ESPN (NBA 13, NHL 11), so the merge is no longer needed.
- No new model or calibration patches since 6:05 PM PT: no new .patch/.diff files and no commits to app.py, engine, models/v2, feeds, scripts, recorder or research/live_snipe.


## Update Dec 10 2026 12:05 AM PT (Bugs pass, HEAD 414f48a38 before this commit)
- Bundle B-1 re-checked: R-08, R-09 and R-04 still pass `git apply --check` and have not landed. Status unchanged: **pending** Blaine's :8787 go-ahead through Grok Bot.
- New **R-37**: research/bugs/stall_watchdog_singleton.patch (BUG-028, flock singleton guard for research/stall_watchdog.sh). Applies to protected stall_watchdog, so the Grok Bot agent applies it. Test: tests/test_stall_watchdog_singleton_bug028.py plus check_stall_watchdog_singleton.py, which should exit 0 after the duplicate is stopped. Shadow vs live: no model or ticket effect; the watchdog logic is unchanged. Rollback: `git apply -R` the patch, then relaunch. Status: **pending (Dec 10 12:05 AM PT)**. It needs no :8787 restart.
- No other new prepared patches since 9:05 PM PT. The Grok rounds, MR-46..50 and Exps 278-293 are paper/forward ledgers with nothing to deploy. Per Blindspots QA-2146, frozen_refits (freeze_calibration_v2) is not wired into placement, so it gets no release entry.

## Update Dec 10 2026 3:10 AM PT (Bugs pass, HEAD 28a773132 before this commit)
- Bundle B-1 re-checked: R-08, R-09 and R-04 still pass git apply --check and have not landed (reverse check fails). Status unchanged: **pending** Blaine's :8787 go-ahead through Grok Bot.
- R-37 (stall_watchdog_singleton.patch, BUG-028): still **pending**, not landed (git apply --check OK); check_stall_watchdog_singleton.py still exits 2 (two loops). Grok Bot applies.
- BUG-029 (cbbpool slate date) is a committed fix in Bet Placer's dec09_hp folder, used on the next cbbpool run; carries forward if dec10_hp is copied from dec09_hp. Not a release item (no model or calibration change).
- No new prepared patches found in the bots' commits since 12:05 AM PT (nightly 2026-12-10 promoted nothing; CALIBRATION_PREREG_V3 is a frozen prereg, not a live change).

## Update Dec 10 2026 6:10 AM PT (Bugs pass, HEAD 5c0c37861 before this commit)
- New **R-38**: research/bugs/nhl_incumbent_rollback_guard.patch (BUG-030). It guards models/nhl_split_toi.prediction_view so that NHL_SPLIT_TOI_FALLBACK=0 cannot swap in the collapsed model_incumbent (ratio 0.094 on Dec 10). It touches the runtime path read by :8787, so it waits for Blaine's go-ahead through Grok Bot, who applies it. Test: tests/test_nhl_incumbent_rollback_bug030.py plus tests/test_nhl_split_toi_fallback.py (22 pass). Shadow vs live: with the switch unset (live), output is identical. With the switch set, served SOG mean is 1.383 vs 0.130 at HEAD. Rollback: git apply -R. Status: **pending (Dec 10 6:10 AM PT)**.
- R-37 (stall_watchdog_singleton.patch): still **pending**, not landed; check_stall_watchdog_singleton.py still exits 2.
- Bundle B-1 (app_v2_nfl_gated, leg_floor_nfl_props, nfl_core_snap_name_fallback): see check output in this pass; status unchanged unless noted.
- No commits to app.py, engine, models/v2, feeds or scripts since 3:10 AM PT. No other new prepared patches.

## Update Dec 10 2026 9:00 AM PT (Bugs pass, HEAD ee7f89ac9 before this commit)
- Re-checked R-08, R-09, R-04 (bundle B-1), R-37 and R-38: all still pass git apply --check and have not landed (reverse check fails). Status unchanged: **pending**. R-37 check still exits 2 (stall_watchdog pids 439744 and 2353398 both running).
- No new prepared patches or landings in git log since the 6:10 AM PT pass (Grok Bot's matchup build_context.py commits are research-only, not a release item).
## Update Dec 10 2026 12:10 PM PT (Bugs pass, HEAD c8836c25c before this commit)
- Re-checked R-37 and R-38: both still pass git apply --check and have not landed (reverse check fails). Status unchanged: **pending**. Blindspots QA-1150 still sees 2 stall_watchdog instances.
- No new prepared patches or landings since the 9:00 AM PT pass. dec10_hp (30983a1e0) is a Bet Placer research copy with new pool filters (CBB alt-spread NO non-raw-edge rule, CBB one-line cap default on), not a protected release item.

## Update Dec 10 2026 2:58 PM PT (Bugs pass, HEAD 355d094a6 before this commit)
- Re-checked R-37 and R-38, plus bundle B-1 patches R-08 (app_v2_nfl_gated) and R-09 (nfl_core_snap_name_fallback): all still pass git apply --check and have not landed. Status unchanged: **pending**. R-37 check still exits 2 (two stall_watchdog loops).
- dec10_hp fee screen + CBB V3 cert (0af8b41a8, Grok Bot, 2:11 PM PT) is a placer-folder rule in Bet Placer's research copy, not a model or calibration change. BUG-031 fixes its build5 path (see BUG_LOG); pp3/pp4 behaviour unchanged.
- No commits to app.py, engine, models/, feeds or scripts and no new .patch files since the 12:10 PM PT pass.

## Update Dec 10 2026 5:30 PM PT (Bugs pass, HEAD 20ddf0377 before this commit; Blindspots passes 130/131, BUG-032..034)
- New **R-39** research/bugs/gb_ladder_fee_screen_no_padding.patch (BUG-033): the GB ladder builder (research/live_snipe/dec10_gb_fun/build.py, provenance snapshot of /workspace/gb_fun/build.py) builds rungs only from legs with raw p - ask > 0.07*ask*(1-ask) and skips a rung it cannot fill instead of padding; LADDER_PAD_NEG=1 is a labelled override. Owner: **Grok Bot** (built and ran the ladder), with Bet Placer informed. Test: tests/test_dec10_gb_ladder_bug032_034.py (17 pass). Shadow vs live: on the 271 legs actually placed only 84 pass the screen (GB50 36/47, GB100 30/39, GB250 16/53, GB500 2/71, GB1000 0/61); live ladder places nothing new until the patch is copied to /workspace/gb_fun. Policy call for Grok Bot: this makes 250x+ rungs mostly unbuildable at asks 0.85-0.95. Rollback: do not apply / revert the patch. `git apply --check`: OK. Status: **pending**.
- New **R-40** research/bugs/gb_ladder_one_order_receipts.patch (BUG-032): place.py quote ceiling $3.00 -> $1.10, refuses if the combo already has a fill, receipt lists every order/fill, writes its own jsonl row (side_ask, model_floor, target_multiple, slate_date), refuses skipped rungs and fee-failing legs. Owner: **Grok Bot**. Same test file. Rollback: revert patch. `git apply --check`: OK. Status: **pending**. Not run end-to-end (no orders allowed); only compiled and unit-tested through ladder_rules.
- New **R-41** research/bugs/pp3_pp4_realized_model_floor.patch (BUG-034): 2 logging-only lines per file; pp3/pp4 call leg_log_fields.finalize_ticket_floor(rec) so model_floor = min(model_p), source 'realized_min', when MODEL_FLOOR is unset. The helper itself is **applied in repo** (leg_log_fields.py, new functions only). Owner: **Bet Placer** (placer files). Test: same file. Shadow vs live: selection, pricing and quotes unchanged; DEC10B would log 0.8407 instead of None. Rollback: revert the 2 lines. `git apply --check`: OK. Status: **pending**.
- Applied in repo (logging/provenance only): research/bugs/reconcile_receipt_orders.py + data/real_bets/dec10_GB*_receipt_orders.json sidecars (every order and fill from read-only API fills); research/live_snipe/dec10_gb_fun/ (snapshot of the unmodified GB build/place scripts + ladder_rules.py, imported by nothing live).
- R-37, R-38 and bundle B-1 (R-04, R-08, R-09): not re-checked in this pass beyond the entries above; see the 12:10 PM and 2:58 PM PT updates (unchanged: pending).

## Update Dec 10 2026 6:15 PM PT (Bugs pass, HEAD efa040ff8 before this commit)
- No new prepared patches or landings since the 5:30 PM PT pass. R-37..R-41 and B-1 are still **pending**, with the same appliers. Blindspots QA-1746 confirms the BUG-034 helper is not wired yet and the pp3/pp4 and GB patches are unapplied. Bet Placer applies them into the dec11 placer copy before the first Dec 11 ticket.
- BUG-035 (cluster_overlap EV unknown vs 0) is a research-readout fix in research/risk, applied. It is not a release item.

## Update Dec 10 2026 5:55 PM PT (Bugs, Grok Bot decision on GB ladder)
- Grok Bot asked that **R-39** and the refusal parts of **R-40** (the $1.10 ceiling and refusing a second order on a combo) **not be applied**. Its reason: Blaine asked for these fun high-multiple tickets, and he said he doubled down on some himself, so skipping rungs or refusing a second order would go against that. Status: **held, do not apply** unless Blaine says otherwise. Nothing was applied.
- The logging-only parts are still open: R-40's receipt listing of every order and fill, and **R-41** model_floor logging. Owner of R-40 logging: Grok Bot. Owner of R-41: Bet Placer, in the dec11 placer copy. The sidecars data/real_bets/dec10_GB*_receipt_orders.json already list every order.
- Grok Bot says to leave the three open quote requests on GB500, GB1000 and GB100 as they are.

## Update Dec 10 2026 9:10 PM PT (Bugs pass)
- **R-01** (Issues sched-tick Row.get fix, nba_event_forecasts_row_get.patch): still **pending**, and git apply --check still passes. It matters more than the summary row says. The bulk tick crash has meant 0 NBA app forecasts locked on every day from Nov 23 to Dec 8 (197 on Dec 9), and grading is skipped on each crashed tick (BUG-036). :8787 is down now (curl 000, 9:05 PM PT), so the cheapest moment to apply it is before the restore. Owner: Grok Bot, with Blaine's go-ahead. Test: tests/test_nba_lock_set_sqlite_row_bug036.py (xfail now, 2 pass with the patch). Shadow vs live: only adds NBA lock rows and lets the rest of tick() run; no model or probability change. Rollback: git checkout models/nba_event_forecasts.py, then restart.
- No other new prepared patches or landings since 6:15 PM PT. R-37..R-41 and B-1: unchanged (pending or held as before).

## Update Dec 10 2026 9:40 PM PT (Bugs)
- **R-01** (BUG-036, nba_event_forecasts_row_get.patch): Grok Bot asked that it stay unapplied, since models/nba_event_forecasts.py is protected model source and :8787 must not be restarted without Blaine's explicit words. Status: **held, unapplied**. The patch and test stay committed locally. If Blaine authorizes the restart himself, flag R-01 to Grok Bot then.
- BUG-025: fixed as a sidecar (research/bugs/bullbear_dabble_prop_grade.py). No release item, because the frozen grader is unchanged.

## Update Dec 10 2026 11:58 PM PT (Bugs pass, HEAD e30b9ebf4 before this commit)
- Re-checked R-01 (nba_event_forecasts_row_get), R-08, R-09, R-04 (bundle B-1), R-37 (stall_watchdog singleton), R-38 (nhl incumbent guard) and R-41 (pp3/pp4 realized model_floor): all still pass git apply --check and have not landed (reverse check fails). Status unchanged: **pending**. :8787 is still down (curl 000). There are still 2 stall_watchdog.sh processes (R-37).
- New **R-42** research/bugs/kalshi_refresh_loop_async_rebuild.patch (BUG-037): runs rebuild_freezes in the background under its own flock so it no longer blocks the Kalshi refresh loop. Who applies: the Grok Bot agent or Issues (capture loop; apply, then restart the loop, never edit the running script in place). Test: tests/test_rebuild_freezes_duration_bug037.py. Shadow-vs-live: check_rebuild_freezes_duration.py exits 2 now (168 min max, 6 runs over 20 min in 24 h). After the patch, loop refresh lines should be no more than ~2.5 min apart while a rebuild runs. Rollback: git apply -R and restart the loop. Status: **pending (Dec 10 11:58 PM PT)**.

## Update Dec 11 2026 3:10 AM PT (Bugs pass, HEAD 320fd2ccd before this commit)
- Re-checked R-01, R-04, R-08, R-09 (B-1), R-37, R-38, R-39, R-40, R-41 and R-42: all still pass git apply --check and none has landed. Statuses unchanged (pending, or held for R-01/R-39/R-40 refusal parts). :8787 still down (curl 000). 2 stall_watchdog.sh processes (R-37). R-41 is still unwired with the Dec 11 wave ahead (Bet Placer).
- BUG-038 (scripts/nfl_pool JAX/LA alias) is a research pool-builder join fix, applied in repo; not a release item (no live model or placer change; NFL props stay banned until B-1).

## Update Dec 11 2026 3:05 AM PT (Bugs)
- **R-42** (BUG-037, kalshi_refresh_loop_async_rebuild.patch): Grok Bot asked that it stay prepared but not applied. scripts/kalshi_refresh_loop.sh is git-tracked source in the protected recorder, so neither the script nor the loop (pid 161940) gets patched or restarted. Status: **held, unapplied**, alongside R-01.
- BUG-038 (nfl_pool JAX/JAC and LA/LAR aliases) is applied in scripts/nfl_pool.py, commit f96a62a7f. Codex Manager's research/codex_manager/nfl_served_haircut/forward/capture_pool.py imports canon from scripts/nfl_pool, so it picks up the same aliases.

## Update Dec 11 2026 6:05 AM PT (Bugs pass, HEAD 39a4119b4 before this commit)
- Re-checked all 16 patch files named here: 14 still apply cleanly and none has landed; R-02 pp_quote_floor and the R-25 file conflict as already recorded (R-25 landed in another form, 034f3e237). Statuses unchanged. :8787 still down (curl 000). No new prepared patches in the bots' folders since 3:10 AM PT; no expiries due today.
- Checked this pass, nothing new: Grok round 010 runner (side/ask/bid join, pre-tip filter), live_gauss_ncaab_v1 code (Blindspots already owns the team-strength finding), forward_tracker logger (idle 9 PM-6 AM by cron, as designed), overnight scheduler_errors (RotoWire morning misses and two 429s only). Codex Manager's NFL capture_pool NO_LEGS is a missing week-15 predictions file (newest data/predictions/nfl_2026-12-10.json), not a join bug; NFL props stay banned until B-1.

## Update Dec 11 2026 3:05 PM PT (Bugs pass, HEAD f07151a8e before this commit)
- New **R-43** research/bugs/pp4_ev_gate_cal_use_bug040.patch (BUG-040): the pp4 EV gate reads calibrated p through dec11_hp/ev_gate_cal.gate_cal_p instead of the raw pool leg's missing cal_use. Who applies: Bet Placer (placer file). Test: tests/test_pp4_ev_gate_cal_bug040.py (the xfail turns into a pass once applied). Shadow vs live: legs passing the gate on dec09/dec10/dec11 pools go from 0/0/0 to 33/5/0. Raw NBA and market_fallback stay refused, so the gate can only get looser for calibrated CBB legs. Rollback: git apply -R. Status: **pending (Dec 11 3:05 PM PT)**.
- **R-41** (BUG-034 realized model_floor): **applied in another form** on Dec 11 at 2:14 PM PT in d44d7fee0. dec11_hp pp3.py:261 and pp4.py:315 call finalize_ticket_floor(rec). The dec10_hp patch file still applies to dec10_hp, but it is superseded. Nothing more to do.
- Re-checked the other patch files: app_v2_nfl_gated, gb_ladder_fee_screen_no_padding, gb_ladder_one_order_receipts, kalshi_refresh_loop_async_rebuild (R-42), nfl_core_snap_name_fallback, nhl_incumbent_rollback_guard (R-38), stall_watchdog_singleton (R-37) and nba_event_forecasts_row_get (R-01) all still apply and none has landed. pp3_pp4_assembly_asc_band conflicts, as already recorded. :8787 returns HTTP 200 again (3:05 PM PT). R-01 is still held, since the restart already happened without it.

## Update Dec 11 2026 9:05 PM PT (Bugs pass, HEAD e278abda1 before this commit)
- R-43 (pp4 EV gate, BUG-040): still **pending**. The patch applies, but it has not landed: pp4.py does not call gate_cal_p yet (CoS 8:45 PM also lists it as unapplied). Bet Placer applies it before the next pp4 run.
- Re-checked R-08 (app_v2_nfl_gated), R-09 (nfl_core_snap_name_fallback), R-37 (stall_watchdog_singleton) and R-38 (nhl_incumbent_rollback_guard): they still apply and none has landed. Statuses unchanged. :8787 returned curl 000 at 9:00 PM PT.
- BUG-041 (leg_grades ask-fallback count) is a Results & Grading writer fix, applied in repo. It is not a release item: no model, placer or :8787 change.

- New **R-44** BUG-042 gap_scan close path (gap_scan.py + new gap_close.py; patch copy research/bugs/gap_scan_close_details_bug042.patch). Owner: Bugs. Test: tests/test_gap_scan_line_snapshot_index_bug042.py (3 pass) + tests/test_gap_scan.py (13 pass). Shadow vs live: live code on disk, not loaded by running app pid 3582030; takes effect only at the next app restart (Blaine's call). Before/after: one event load >240 s -> 151 close lookups over 14 events in 1.85 s. Rollback: git checkout gap_scan.py, delete gap_close.py. Status: **on disk, awaiting next restart (Dec 11 ~9:20 PM PT)**.

- New **R-45** BUG-043 RotoWire NBA lineup abbreviation aliases. Owner: Bugs (prepared) / Grok Bot (apply; recorder code is protected). Patch: research/bugs/rotowire_nba_abbr_bug043.patch (git apply --check passes). Test: tests/test_rotowire_nba_abbr_bug043.py (xfail until applied; 2 pass with patch). Shadow vs live: live recorder parse; takes effect at the recorder's next load of recorder/sources.py. Before/after: SAS@BOS Dec 11 0 -> 10 starters. Rollback: git checkout recorder/sources.py. Status: **prepared, handed to Grok Bot Dec 11 ~10 PM PT; wanted before Dec 12 2:00 PM PT NBA slate**.
- New **R-46** BUG-044 NHL predictions post-puck overwrite guard. Owner: Bugs (prepared) / Grok Bot (apply). Files: new models/v2/nhl/started_guard.py (committed, inert) + patch research/bugs/nhl_predict_started_guard_bug044.patch. Test: tests/test_nhl_started_guard_bug044.py (4 pass). Shadow vs live: write-path only, no model change; predict_daily runs as a subprocess so applies on next run, no restart. Rollback: git checkout models/v2/nhl/predict_daily.py. Status: **prepared, handed to Grok Bot Dec 11 ~10 PM PT**.

## Update Dec 15 2026 ~9:15 PM PT (Bugs pass after the ~8:27 PM PT box restore, HEAD cfe20b6a7 before this commit)
- Patch re-check (`git apply --check` / `--reverse --check` against the working tree): app_v2_nfl_gated (R-08), nfl_core_snap_name_fallback (R-09), nhl_incumbent_rollback_guard, nhl_predict_started_guard_bug044 (R-46), rotowire_nba_abbr_bug043 (R-45), pp4_ev_gate_cal_use_bug040 (R-43), pp3_pp4_realized_model_floor, gb_ladder_fee_screen_no_padding, gb_ladder_one_order_receipts, kalshi_refresh_loop_async_rebuild, stall_watchdog_singleton all still apply and have not landed. gap_scan_close_details_bug042 (R-44) is landed on disk (reverse check passes). pp3_pp4_assembly_asc_band (R-25) still conflicts. No new prepared patches found in other bots' research folders since Dec 11 (no patch file newer than the restore).
- :8787 still down after the restore. Bundle B-1 (R-08, R-09, R-04), R-01, R-12, R-45 and R-46 stay **pending**; nothing touching :8787 was applied. The Dec 13 NFL slate has passed.
- BUG-045 (live tracker post-check threes + team codes) and BUG-046 (truncated jsonl tails) are research/tracker code fixes applied in repo. They are not release items: no model, placer or :8787 change.

## Update Dec 15/16 2026 ~midnight PT (Bugs pass, HEAD 98d49dda8 before this commit)
- Patch re-check (`git apply --check` / `--reverse --check` against the working tree): app_v2_nfl_gated (R-08), nfl_core_snap_name_fallback (R-09), nhl_incumbent_rollback_guard (R-38), nhl_predict_started_guard_bug044 (R-46), rotowire_nba_abbr_bug043 (R-45), pp4_ev_gate_cal_use_bug040 (R-43), pp3_pp4_realized_model_floor (R-41), gb_ladder_fee_screen_no_padding, gb_ladder_one_order_receipts, kalshi_refresh_loop_async_rebuild (R-42), stall_watchdog_singleton (R-37) still apply and have not landed. gap_scan_close_details_bug042 (R-44) is still landed (reverse check passes). pp3_pp4_assembly_asc_band (R-25) still conflicts, as already recorded.
- Other patches named here: nba_event_forecasts_row_get (R-01), leg_floor_nfl_props (R-04), unknown_neutral_missing (R-12), rollover_support (R-14), predict_daily_input_gate (R-11), feed_cadence_vs_quote_age (R-29) still apply and have not landed. pp_quote_floor (R-02, rejected) and matchup promotion_patch.diff (R-05, code applied OFF) still conflict, as already recorded.
- No new prepared patches in other bots' research folders since 9:20 PM PT Dec 15, and none landed.
- New **R-47** BUG-047 live tracker cash-outs booked as losses. Patch: research/bugs/live_tracker_cashout_bug047.patch against the working-tree research/live_tracker/compute.py, which has the Live Tracker bot's uncommitted changes. It applies cleanly now. Test: tests/test_live_tracker_cashout_bug047.py (5 pass). Research/tracker code only; not :8787. Rollback: git apply -R on the same patch. Status: **prepared, handed to the Live Tracker bot / Grok Bot**; not applied by Bugs because the target file has another bot's uncommitted work.
- BUG-048 (grader results.jsonl newline guard) and BUG-049 (scaleup_tracker cash-outs) are research code fixes applied in repo. They are not release items.
- :8787 bundle B-1 (R-08, R-09, R-04), R-01, R-12, R-45 and R-46 stay **pending**. Nothing touching :8787 was applied.

## Update Dec 16 2026 ~3:05 AM PT (Bugs pass, HEAD ebfc8c8cc before this commit)
- **R-47** BUG-047 live tracker cash-outs: **landed in the working tree** (applied by the Live Tracker bot, compute.py mtime 12:12 AM PT, noted in research/live_tracker/IMPROVEMENTS.md at 12:15 AM PT). `git apply --reverse --check` passes; tests/test_live_tracker_cashout_bug047.py 5 pass. Not committed yet, because research/live_tracker/compute.py is still uncommitted Live Tracker work; the Live Tracker bot commits it. Research/tracker code only, not :8787.
- Patch re-check (`git apply --check` / `--reverse --check` against the working tree): app_v2_nfl_gated (R-08), nfl_core_snap_name_fallback (R-09), leg_floor_nfl_props (R-04), nba_event_forecasts_row_get (R-01), unknown_neutral_missing (R-12), rollover_support (R-14), predict_daily_input_gate (R-11), feed_cadence_vs_quote_age (R-29), stall_watchdog_singleton (R-37), nhl_incumbent_rollback_guard (R-38), gb_ladder_fee_screen_no_padding (R-39), gb_ladder_one_order_receipts (R-40), pp3_pp4_realized_model_floor (R-41), kalshi_refresh_loop_async_rebuild (R-42), pp4_ev_gate_cal_use_bug040 (R-43), rotowire_nba_abbr_bug043 (R-45), nhl_predict_started_guard_bug044 (R-46), build5_blend_gate_preblend_on_worktree_gate2 all still apply and have not landed. gap_scan_close_details_bug042 (R-44) is still landed. pp3_pp4_assembly_asc_band (R-25), pp_quote_floor (R-02), matchup promotion_patch.diff (R-05) and build5_blend_gate_preblend still conflict, as already recorded.
- No new prepared patches in other bots' research folders since ~12:10 AM PT Dec 16 (tracked or untracked .patch/.diff).
- :8787 bundle B-1 (R-08, R-09, R-04), R-01, R-12, R-45 and R-46 stay **pending**. :8787 returns 000. Nothing touching :8787 was applied.

## Update Dec 16 2026 ~6 AM PT (Bugs pass, HEAD 24b872821 before this commit)
- **R-47** BUG-047 live tracker cash-outs: still **landed in the working tree, not committed**. `git apply --reverse --check` passes on research/live_tracker/compute.py; `git apply --check` fails (already applied). compute.py is still ` M` (Live Tracker uncommitted work, last commit ddb9107fb Dec 8); the Live Tracker bot commits it. Dec 15 recompute with the current code into a scratch LT_OUT: day_pnl +58.50, 3 sold (+11.16 / +18.18 / +31.80). last.json (Dec 15 11:57 PM PT) is a stale Page-routine copy and is not written by compute.py.
- Patch re-check (`git apply --check` / `--reverse --check` against the working tree): app_v2_nfl_gated (R-08), nfl_core_snap_name_fallback (R-09), leg_floor_nfl_props (R-04), nba_event_forecasts_row_get (R-01), unknown_neutral_missing (R-12), rollover_support (R-14), predict_daily_input_gate (R-11), feed_cadence_vs_quote_age (R-29), stall_watchdog_singleton (R-37), nhl_incumbent_rollback_guard (R-38), gb_ladder_fee_screen_no_padding (R-39), gb_ladder_one_order_receipts (R-40), pp3_pp4_realized_model_floor (R-41), kalshi_refresh_loop_async_rebuild (R-42), pp4_ev_gate_cal_use_bug040 (R-43), rotowire_nba_abbr_bug043 (R-45), nhl_predict_started_guard_bug044 (R-46) and build5_blend_gate_preblend_on_worktree_gate2 all still apply and have not landed. gap_scan_close_details_bug042 (R-44) is still landed. pp3_pp4_assembly_asc_band (R-25), pp_quote_floor (R-02), matchup promotion_patch.diff (R-05) and build5_blend_gate_preblend still conflict, as already recorded.
- No new prepared .patch/.diff files (tracked or untracked) in research/ since ~3:00 AM PT Dec 16.
- No status changes. :8787 bundle B-1 (R-08, R-09, R-04), R-01, R-12, R-45 and R-46 stay **pending**. Nothing touching :8787 was applied.

## Update Dec 16 2026 ~9:05 AM PT (Bugs, CoS-034)
- **R-48** CoS-034 Dabble `norm_market` feed-key aliases (research/bugs/dabble_shots_market_cos034.patch): **applied** to working tree research/dabble_tracking/common.py (was clean vs HEAD; +8 lines). Not committed (shared file; commit left to its owner/Grok Bot). tests/test_dabble_shots_market_cos034.py 7 pass. Sidecar grader available meanwhile.

## Update Dec 16 2026 ~9:15 AM PT (Bugs pass)
- **R-48** CoS-034 / BUG-050 Dabble `norm_market` feed-key aliases (research/bugs/dabble_shots_market_cos034.patch): **committed** Dec 16 9:05 AM PT in fd60d1958 (research/dabble_tracking/common.py +8 lines). The 9:05 AM entry above still said "not committed"; that is superseded. tests/test_dabble_shots_market_cos034.py 7 pass. Nightly grader rerun to a scratch dir: rc=0.
- **R-47** BUG-047 live tracker cash-outs: still **landed in the working tree, not committed** (compute.py ` M`, last commit ddb9107fb Dec 8; reverse check passes). Live Tracker bot's work.
- Patch re-check: R-08, R-09, R-38, R-46, R-45, R-43, R-37, R-42, R-39, R-40, R-41 still apply and have not landed. R-44 still landed.
- No other new prepared .patch/.diff files since ~6 AM PT. :8787 bundle B-1, R-01, R-12, R-45, R-46 stay **pending**. :8787 returns 200 now. Nothing touching :8787 was applied.

## Update Dec 16 2026 ~12:00 PM PT (Bugs pass)
- New **R-49** BUG-051 NHL name collision in models/v2/nhl/predict_daily.py: research/bugs/nhl_predict_name_collision_bug051.patch. Prepared, **not applied**. Owner to apply: Grok Bot agent (NHL model generator in use). Test: tests/test_nhl_name_collision_bug051.py (9 pass) plus the sandbox reruns in BUG_LOG (Dec 16/12 split the Petterssons; Dec 11/17 unchanged). Checker: research/bugs/check_nhl_name_collision_bug051.py. Rollback: `git apply -R` the patch. Applies together with R-46 in either order. Until consumers join on athlete_id/jersey, both Petterssons stay unmodeled.
- New **R-50** BUG-051 planner guard: research/bugs/slate_planner_nhl_name_collision_guard_bug051.patch. **Applied and committed locally Dec 16 ~12:10 PM PT** (Grok Bot decision; Slate Planner notified). Shadow vs live: live planner filter. Owner to apply: Grok Bot agent / Slate Planner. Sandbox: Dec 16 pool 67 -> 66 rows, only VANEPETTERSSON40-1 NO removed; cell pools -15 rows. Rollback: `git apply -R`. Verified on the 11:42 AM PT snapshot: base vs patched pool 67 -> 66, cells 1,385 -> 1,370, only PETTERSSON40 lines removed; meta excluded_nhl_name_collision 6. R-49 (generator) stays prepared, not applied (model in use).
- **R-47** BUG-047 live tracker cash-outs: still **landed in the working tree, not committed** (compute.py ` M`, last commit ddb9107fb; reverse check passes). Live Tracker bot's work.
- **R-48** CoS-034: committed (fd60d1958), unchanged.
- Patch re-check: R-08, R-09, R-37, R-38, R-39, R-40, R-41, R-42, R-43, R-45, R-46 still apply and have not landed. R-44 and R-47 (working tree) still landed. No other new .patch files since 9:15 AM PT. :8787 bundle B-1, R-01, R-12, R-45, R-46 stay **pending**.

## Update Dec 16 2026 ~3:05 PM PT (Bugs pass)
- **R-49** BUG-051 NHL generator name-collision fix (research/bugs/nhl_predict_name_collision_bug051.patch): still **prepared, not applied** (`git apply --check` OK, reverse check fails). Held for Grok Bot; models/v2/nhl/predict_daily.py is the NHL generator in use.
- **R-50** BUG-051 planner guard: still **applied** (96c3966f7). BUG-052 (06b6f91c8) changed its two call sites to `nhl_collision_blocked(...)`, so `git apply -R` of the R-50 patch no longer reverses cleanly. To roll back both, use git revert of 06b6f91c8 and then 96c3966f7.
- New **R-51** BUG-052 residual NHL name-collision consumers: research/bugs/nhl_collision_residual_consumers_bug052.patch. It covers research/model_continuous/quote_time_log/snapshot_quote_log.py (NHL prop rows for a shared name, or all NHL prop rows when the guard is inactive, are logged as no_served_model with the reason) and models/v2/runtime.py (p_over / mean / probabilities return None / rejected for a shared NHL name; fails closed). **Prepared, not applied.** Owner to apply: Grok Bot. runtime.py is model-serving code loaded by :8787, and the quote log feeds the planner's NHL model_p. It depends on the new scripts/nhl_name_collision.py (committed in 06b6f91c8). `git apply --check` OK. Test: sandbox runs in BUG_LOG BUG-052. Quote log: scratch runs of the live script vs the patched copy gave 10,996 rows each. Only the 6 VANEPETTERSSON40 rows changed (model_p 0.8552 NO -> NaN, no_served_model); NBA rows are identical. NCAAB/NFL differences came from the sandbox copy missing research inputs, not from the patch. runtime: Elias Pettersson p_over 0.1448 -> None; Granlund and NBA unchanged. Rollback: `git apply -R`. Limit: app_picks.py iterates runtime.players() directly and is not covered.
- Planner fail-closed change and Leg Provenance Checker guard (BUG-052) were applied directly in 06b6f91c8. They are filter/checker code, not a model, placer or :8787 change, so they are not release items.
- **R-47** BUG-047 live tracker cash-outs: still **landed in the working tree, not committed**. research/live_tracker/compute.py is ` M`, last commit ddb9107fb Dec 8; reverse check of research/bugs/live_tracker_cashout_bug047.patch passes. The Live Tracker bot commits it.
- **R-48** CoS-034: committed (fd60d1958), unchanged.
- Patch re-check (`git apply --check` / `--reverse --check`): R-08, R-09, R-01, R-04, R-11, R-12, R-14, R-29, R-37, R-38, R-39, R-40, R-41, R-42, R-43, R-45, R-46 still apply and have not landed. R-44 landed. R-02, R-05 and R-25 still conflict, as already recorded. No new prepared .patch/.diff files from other bots since ~12:00 PM PT.
- :8787 bundle B-1 (R-08, R-09, R-04), R-01, R-12, R-45, R-46 and R-49 stay **pending**. :8787 returned 200. Nothing touching :8787 was applied.

## Update Dec 16 2026 ~3:15 PM PT (Bugs, BUG-053)
- **R-52** BUG-053: scripts/place_combo.py market-label fix (Kalshi series props -> alt_ladder 'PROP' family; unknown label refused, not scored as the ask) and scripts/leg_provenance_check.py (planner cal_status=family_table_shrink counts as calibrated). Applied directly and committed locally; these are placer-gate and checker code, not a model, calibrator artifact or :8787 change. engine/alt_ladder.py and data/engine/alt_ladder_v1.json unchanged. Owner: Bugs. Test: tests/test_bug053_cal_market_and_cal_status.py (12 pass) + place_combo/alt_ladder/provenance tests (77 pass total), checker selftest 58/58. Shadow vs live: live for future place_combo calls and provenance runs; today's placed tickets and wave files are not rewritten. Evidence: pool cal_p == ask 383/383 -> 0/383; planner 1500 pool provenance 0/838 -> 838/838 allowed. Rollback: git revert of the BUG-053 commit. Status Dec 16 ~3:15 PM PT: applied.
- R-49 and R-51 stay prepared, not applied. R-47 still uncommitted (Live Tracker).

## Update Dec 23 2026 ~9:18 AM PT (Bugs, CoS-054 / CoS-039 / CoS-048)
- **R-53** BUG-054 (`fdc0b84be`): `research/bugs/settle_status.py` tolerant JSONL readers + `research/forward_tracker/` locked newline-safe appends (`ft_common.append_jsonl_locked`, `grader.py`, `logger.py`). Owner: Bugs. Test: `tests/test_cos054_forward_tracker_jsonl.py` + existing suites (32 passed). Shadow vs live: live on next R&G / settle_status run; frozen `exp221_forward.py` untouched. Rollback: `git revert fdc0b84be`. Status Dec 23 ~9:18 AM PT: applied.
- **R-54** BUG-055 (`732895e0a`): new `scripts/kalshi_order_validator.py` wired into `scripts/place_combo.py` and `scripts/leg_provenance_check.py` (requires `model_p`/`side_ask`/`model_floor`, bans `KXNCAAMB*`, caps uncertified/paper-only models at 2 legs unless waived, enforces fill/fair >= 0.85, no upper target-multiple cap). Owner: Bugs. Test: `tests/test_kalshi_order_validator_cos039.py` + related (96 passed), provenance (15 passed), selftest 58/58. Shadow vs live: live for future `place_combo.py` and provenance runs; no model or :8787 touched. Rollback: `git revert 732895e0a`. Status Dec 23 ~9:18 AM PT: applied.
- **R-55** BUG-056 (`e3c3d4ed0`): `scripts/results_grading/append_leg_grades.py` (4-worker paced Session + market cache + budget/deferral), `research/freebuff_runs/opencode_cron.py` (lock-held rc=2 clean skip), `scripts/dabble_1q_capture.py` (Cloudflare 403 exponential backoff, structured JSON status/alert, pause file). Owner: Bugs. Test: `tests/test_cos048_timeouts_cron_dabble.py` (17 passed) + existing suites (17 passed). Shadow vs live: live for `append_leg_grades.py`; running `opencode_cron.py` (pid 2475304) and `dabble_1q_capture.py --loop` (pid 3112790) take effect on next restart (none restarted). Rollback: `git revert e3c3d4ed0`. Status Dec 23 ~9:18 AM PT: applied (pending daemon restart for cron/dabble).

## Update Dec 23 2026 ~9:45 AM PT (Bugs, BUG-057 / Blindspots Pass 174)
- **R-56** BUG-057: `scripts/place_combo.py` (live calls require `combo_row` and `cash_before`, receipt schema checked before any RFQ/accept, `side_ask`/`ask_at_place` read as asks), `research/live_snipe/preplacement_gate.py` (`leg_side_ask` reads `ask_at_place`), `scripts/kalshi_order_validator.py` (reject `model_p`/`side_ask` outside (0,1) and `model_p` below `model_floor`). Owner: Bugs. Test: `python3 -m pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py tests/test_bug053_cal_market_and_cal_status.py tests/test_wave_f_provenance.py tests/test_preplacement_gate.py` (218 passed), provenance selftest 58/58. Shadow vs live: live for future `place_combo` calls; live callers must now pass `combo_row` and `cash_before`. No model, calibrator or :8787 touched. Rollback: `git revert` the commit that added this R-56 entry (`git log --oneline -- research/model_release/RELEASES.md`). Status Dec 23 ~9:45 AM PT: applied.
- **R-57** BUG-058: `scripts/place_combo.py`: Protected Picks `*PROT` series map to their underlying prop series for alt_ladder calibration (`PROP:<SERIES>`) and log `protected_picks: true`; new `owner_requested=False` parameter and dry-run CLI `--owner-requested` that relax only the per-leg `p_lt_ask_plus_fee_plus_margin` refusal and log `owner_requested: true`; new leg injury-status and spread < 10c refusal when the leg carries those fields; `append_combo_row` refuses the default real ledger under pytest. Tests: `tests/test_place_combo.py` (BUG-058 cases, live calls use `combos_path=tmp_path`), `tests/test_kalshi_order_validator_cos039.py` (`live_place` uses `combos_path`). Owner: Bugs. Test: `python3 -m pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py tests/test_bug053_cal_market_and_cal_status.py tests/test_wave_f_provenance.py tests/test_preplacement_gate.py` (278 passed), provenance selftest 58/58. Shadow vs live: live for future `place_combo` calls; default `owner_requested=False` keeps autonomous runs fully gated. No model, calibrator or :8787 touched. Rollback: `git revert` the commit that added this R-57 entry. Status Dec 23 ~2:40 PM PT: applied.
- **R-58** BUG-059: `scripts/place_combo.py`: `owner_requested=True` only: same-day forecast fetched at/after 1:00 PM PT no longer fails the 90-min rule; `quote_ev_below_min` relaxed (logged); tiered fill/fair floor 0.80 (< 100x) / 0.50 (>= 100x) by receipt `target_multiple`, else posted multiplier. All calls: $1.00 all-in floor tolerates all-in >= $0.99. Owner: Bugs. Test: `python3 -m pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py tests/test_bug053_cal_market_and_cal_status.py tests/test_wave_f_provenance.py tests/test_preplacement_gate.py` (290 passed), provenance selftest 58/58. Shadow vs live: live for future `place_combo` calls; default `owner_requested=False` unchanged apart from the rounding tolerance. Rollback: `git revert` the commit that added this R-58 entry. Status Dec 23 ~3:15 PM PT: applied.
- **R-58 addendum** (BUG-059, Grok Bot `ask-c7sh4y`, Dec 23 ~3:10 PM PT): `scripts/place_combo.py` relaxes `preplacement_gate` `cal_joint_not_above_price_paid` only when `owner_requested=True`, logged in notes; default strict. Test: related run 292 passed. Rollback: `git revert` the addendum commit.

- **R-59** BUG-060 / CoS-063 (`2ed4520b6`): prepared patch `research/bugs/nba_event_forecasts_sqlite_row_cos063.patch` fixing `sqlite3.Row.get()` in `models/nba_event_forecasts.py` lines 32 & 93. Owner: Bugs (prepared) / Grok Bot approved apply after tonight's 6 tickets + `:8787` restart coordinated with Issues. Test: `tests/test_nba_event_forecasts_sqlite_row_cos063.py` (5 passed). Shadow vs live: prepared, not applied yet. Rollback: `git apply -R research/bugs/nba_event_forecasts_sqlite_row_cos063.patch`. Status Dec 23 ~3:08 PM PT: prepared, held until post-placement window.

- **R-59 update** (`4fead0b00`, Dec 23 ~3:37 PM PT): CoS-063 patch applied to `models/nba_event_forecasts.py` (5/5 CoS-063 + 24/24 BUG-036/registry tests passed); handed to Issues for `:8787` restart. Rollback: `git revert 4fead0b00`.
- **R-60** BUG-061 (`fed2e0c1a`): `scripts/place_combo.py:1456` accepts HTTP `204` No Content from Kalshi RFQ quote `/accept` + 6 regression tests in `tests/test_place_combo.py`. Owner: Bugs (requested by Bet Placer). Test: `pytest tests/test_place_combo.py` (100/100 passed) + `leg_provenance_check.py --selftest` (58/58 passed); `data/real_kalshi_combos.jsonl` md5 unchanged. Shadow vs live: live on disk for next placement. Rollback: `git revert fed2e0c1a`. Status Dec 23 ~3:37 PM PT: live locally (not pushed).

- **R-61** BUG-062 (`23b771fd4`): `scripts/place_combo.py` `--best-effort-fill` flag (only active with `owner_requested=True`, relaxes `pct_of_posted_below_40` only) + 7 regression tests. Owner: Bugs (requested by Bet Placer). Test: `pytest tests/test_place_combo.py` (107/107) + `tests/test_place_combo_bp59_logging.py` (6/6) + selftest (58/58). Shadow vs live: live locally (not pushed). Rollback: `git revert 23b771fd4`. Status Dec 25 12:22 AM PT: live locally.
- **R-62** BUG-063 / CoS-070 (`bfa1e4b90`): `scripts/closed_loop_harness.py` Stage 3 `invalid_stamp()` + `stage3_ledger()` reconciliation + 21 regression tests (`tests/test_cos070_closed_loop_harness_stage3.py`). Owner: Bugs. Test: 21/21 passed (FBQ-402/351/335/336 retire cleanly in memory). Shadow vs live: live locally on next `--mode run` (not pushed). Rollback: `git revert bfa1e4b90`. Status Dec 25 12:22 AM PT: live locally.
- **R-63** BUG-064 / CoS-066 (`84038d859`): canonical `leg_side_ask()` in `run_analysis.py:592`, `diag_overlap.py:88`, and `audit_hidden_locks.py:706` + 18 regression tests (`tests/test_cos066_no_leg_side_ask_readers.py`). Owner: Bugs. Test: 18/18 passed (NCAAB `cal_p>=0.95` ROI `+58.67%` -> `-6.08%`). Shadow vs live: live locally (not pushed). Rollback: `git revert 84038d859`. Status Dec 25 12:22 AM PT: live locally.

- **R-64** BUG-065 / CoS-083a (`ae71ca6e9`): `feeds/dabble_board.py:25` UA `Mozilla/5.0` -> `curl/8.5.0`. Owner: Bugs (restarted by Issues `pid 2587388`). Test: 45 passed + live HTTP 200 (196 rows captured). Shadow vs live: live. Rollback: `git revert ae71ca6e9`. Status Dec 25 5:09 PM PT: live.
- **R-65** BUG-066 / Pass 178 (`961903414`): `blind_recompute.py` `REPRO_OK_NO_EDGE` when `brier_skill <= 0` + new `deployable_fix_gate.py`. Owner: Bugs. Test: 16/16 + 21/21 passed. Shadow vs live: `blind_recompute` live locally; `deployable_fix_gate.py` ready to wire into verifiers. Rollback: `git revert 961903414`. Status Dec 25 5:09 PM PT: live locally.
- **R-66** BUG-067 / CoS-086 (`23ea36c20` + `c48405079`): cross-wave `<=2/leg` cap, zero-model live-leg block, live-mix/`"live"` detection, and receipt `p_cal`/`fill_over_fair`. Owner: Bugs. Test: 374/374 pytest + 58/58 selftest passed. Shadow vs live: live locally ahead of `DEN@GS`. Rollback: `git revert c48405079`. Status Dec 25 5:09 PM PT: live locally.
- **R-67** BUG-068 / CoS-083b (`6c04fb8df`): prepared patch `research/bugs/app_py_grader_lock_cos083.patch` (NFL pass TDs/attempts grader + `slog` retries + quiet disconnects). Owner: Bugs (awaiting Grok Bot approval to apply + Issues `:8787` restart). Test: 10/10 + 6/6 passed (`git apply --check` clean). Shadow vs live: prepared, not applied. Rollback: `git apply -R research/bugs/app_py_grader_lock_cos083.patch`. Status Dec 25 5:09 PM PT: prepared, awaiting approval.

- **R-68** BUG-069 / CLA-004 (`c7790124d`): `FBQ-702` NFL home-cover sign fix + `label_sanity.py` wired into `blind_recompute`, `frozen_evaluator` v1.0.1, `deployable_fix_gate`, `FBQ-702`. Owner: Bugs. Test: 36/36 + 16/16 passed. Shadow vs live: live locally. Rollback: `git revert c7790124d`. Status Dec 26 11:03 AM PT: live locally.
- **R-69** BUG-070 / CoS-099 (`8b1cad601`): `dabble_1q_capture.py` 24/7 20m loop + `exp179_v122b_ledger_addendum1.py` `KeyError` fix. Owner: Bugs (restarted by Issues `pid 444192`, 1,526 rows live). Test: 47/47 passed + `exp179` `rc=0`. Shadow vs live: live. Rollback: `git revert 8b1cad601`. Status Dec 26 11:03 AM PT: live.
- **R-70** BUG-071 / P0 CoS-101 (`ad7d8655d`): `place_combo.py` real `alt_ladder.cal_prob` + 60% fill/fair floor + `QUOTE_EV_MIN >= 1.05`; `preplacement_gate.py` `<0.85` OOS tier + Pass 179 G3. Owner: Bugs. Test: 423/423 + 58/58 selftest. Shadow vs live: live locally. Rollback: `git revert ad7d8655d`. Status Dec 26 11:03 AM PT: live locally.
- **R-71** BUG-072 / CoS-099 (`41ebfd89a`): daily list empty-reason diagnostic fix (root cause: shared calibration registry expired Nov 6, 2026 4:00 PM PT, 0 operational certs). Owner: Bugs. Test: 7/7 passed. Shadow vs live: live locally; restoring certified rows needs audited registry release. Rollback: `git revert 41ebfd89a`. Status Dec 26 11:03 AM PT: live locally.
- **R-72** BUG-073 (`2126e61b4`): recorder `SERIES['nba']` + 5 NBA `*PROT` series. Owner: Bugs (restart by Issues, `pid 1858472`). Test: 95 passed, 1 skipped. Shadow vs live: live. Rollback: `git revert 2126e61b4` + Issues recorder restart. Status Dec 30 9:55 AM PT: live.
- **R-73** BUG-074 (`38aa37427`): `scripts/app_watchdog.py` flags foreign/HTTP 426 listener on `:8787`, exits nonzero (detection only). Owner: Bugs. Test: 21/21. Shadow vs live: live (next 5-min `ensure_running.sh` run). Rollback: `git revert 38aa37427`. Status Dec 30 9:55 AM PT: live.
- **R-74** BUG-075 (`744d89174`): `fast_parlay_placer.py` default audit BLOCK/UNVERIFIED refusal (`--allow-audit-block` override), cross-rung dedupe, fill attribution + stake guard, rung multiple check. Owner: Bugs. Test: 19/19 + 27/27 + 58/58 selftest. Shadow vs live: live (CLI, next invocation). Rollback: `git revert 744d89174`. Status Dec 30 9:55 AM PT: live.
- **R-75** BUG-076 (`1eda5023d`): DAEX daemon persistent cooldown for lanes refusing for missing OpenCode key. Owner: Bugs (restart by Issues). Test: `tests/test_daex_lane_key_refusal.py` 13/13 passed. Shadow vs live: committed on disk, live after daemon restart. Rollback: `git revert 1eda5023d` + Issues DAEX daemon restart. Status Dec 30 7:04 PM PT: awaiting restart.

- **R-76** BUG-077 (Durant D30 injury miss): `research/availability/auto_pass.py` checks placed `combo_fill` tickets and prewarm planned legs. The previously untracked script is now tracked. Owner: Bugs. Test: `tests/test_injury_auto_pass_dec30.py` 16/16; 66/66 with existing injury tests. Shadow vs live: live (next auto-pass invocation; no restart needed). Rollback: `git apply -R research/bugs/injury_auto_pass_durant_dec30.patch`. Status Dec 30 2026, 7:05 PM PT: live locally, not pushed.
- **R-77** BUG-078 (`17d6d3306`): align prewarm, requote and news-latency leg floors to 0.85. Owner: Bugs. Test: `tests/test_floor_085_alignment.py` 26/26; overall 129 passed, 5 pre-existing failures. Shadow vs live: live code for next invocation; running news-latency shadow loop still needs restart by Issues. Rollback: `git revert 17d6d3306`. Status Dec 30 7:05 PM PT: committed locally, no processes restarted.
- **R-78** BUG-079 (`a844929f9`): `scripts/kalshi_order_validator.py` allows NCAAB and NCAAF spreads/totals by default; explicit exclusions preserved. Owner: Bugs. Test: `tests/test_kalshi_order_validator_ncaab.py` 64/64; provenance selftest 83/83; related suite 780 passed, 57 pre-existing failures, 1 skipped. Shadow vs live: live and dry-run place_combo, next invocation. Rollback: `git revert a844929f9`. Status Dec 30, 2026 7:09 PM PT: committed locally, not pushed.

- **R-79** BUG-080 / RT-20261230-04 (79f6ec61d): DAEX daemon returns reports from saved cloud transcripts to research/daex_cloud/outputs/<task>/report.md and logs REPORT MISSING; adds local Claude Duet inbox research/ops/duet_dispatch.py for Claude Bridge. Owner: Bugs. Test: tests/test_daex_report_return.py and tests/test_daex_lane_key_refusal.py, 32/32 passed. Shadow vs live: committed research-daemon code, live after Issues restart; Duet CLI available now as a manual local mailbox. Rollback: git revert 79f6ec61d + Issues DAEX daemon restart. Status Dec 31, 2026 12:16 AM PT: partial, not pushed, no processes restarted.
- **R-80** BUG-081 (`429d48a4f`): recorder NCAAB (Action Network) + MLB (StatsAPI) injury feeds, 2h sweep. Owner: Bugs (Data Guardian patch; Grok Bot approved; restart by Issues `pid 1103782`). Test: 19/19. Shadow vs live: live (NCAAB 168 rows first cycle). Rollback: `git revert 429d48a4f` + recorder restart. Status Dec 31 12:20 AM PT: live.
- **R-81** BUG-082 (`ace57316b`): `ui_product.placed_bets` accepts list `tag`. Owner: Bugs (restart by Issues). Test: 1/1 + live ledger 1494 rows. Shadow vs live: live after app.py restart. Rollback: `git revert ace57316b`. Status Dec 31 12:20 AM PT: pending Issues restart.
