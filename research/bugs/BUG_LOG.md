# Bugs bot: bug log (append-only; newest at bottom). Times PT.

Owner: Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27). Code and pipeline defects: reproduce, root cause, smallest fix, test, report to Grok Bot.
Protected items (master.db, pm.db, odds_hist.db, :8787/app.py, recorder, stall_watchdog, forever2.sh, models in use) get a patch under research/bugs/ only.

## BUG-001: per-leg model_floor stamped on legs no model priced (pp3/pp4 receipts)
- Date: 2026-12-09 12:42 AM PT
- Symptom: with MODEL_FLOOR set, research/live_snipe/dec08_hp/leg_log_fields.py wrote model_floor=<env> on every leg, including market_fallback and live_ingame legs whose model_p is None. (612a54d46 had defaulted it to 0.85; Blindspots pass 90 / bdccf4659 fixed the unset-env default but not the per-leg stamp.)
- Evidence: MODEL_FLOOR=0.85, leg src=market_fallback: old code model_floor=0.85, new code None. Dec 8 FW/FX tickets were 12/34 to 39/42 market_fallback legs (Blindspots 2026-12-09 finding), so most legs on a ticket would carry a false model floor.
- Root cause: leg_fields() used ticket_model_floor() for every leg without checking is_model.
- Fix: model_floor = env floor only when src starts with "model"; else None, model_floor_source="unpriced_leg". ask_floor already a separate field. Ticket-level model_floor unchanged. Existing receipts not rewritten.
- Commit: 7a5cdeb65. Test: tests/test_leg_log_fields_model_floor.py (2 pass).

## BUG-002: weekend football slate ran NFL predict_daily directly, bypassing the freshness gate
- Date: 2026-12-09 12:44 AM PT
- Symptom: scripts/weekend_football_slate.py prediction() ran models/v2/nfl/predict_daily.py when no fresh file existed. predict_daily/core.py fill missing snaps with 0 (the Nov 12-22 stale-snap bug, Issues 73a6955b1 / 1ab057682).
- Root cause: caller never moved to scripts/nfl_predict_gated.py.
- Fix: for league nfl run scripts/nfl_predict_gated.py --date D --no-refresh (cron refreshes inputs every 4h; a stale input aborts rc 3 and the slate abstains). CFB unchanged.
- Commit: a54ac03b6. Test: tests/test_weekend_slate_nfl_gated.py (2 pass) + existing tests/test_weekend_football_slate.py (22 pass).
- Gate today: `nfl_predict_gated.py --date 2026-12-13 --dry-run --no-refresh` PASS (slate wk 14; snaps 13, stats 13, roster 14).

## BUG-003: :8787 run_v2_predictions runs NFL predict_daily ungated (PROTECTED, patch only)
- Date: 2026-12-09 12:44 AM PT
- Symptom: app.py:917 loops nhl/nba/nfl/games and runs each predict_daily.py directly; this is the main serving path for NFL forecasts.
- Fix prepared: research/bugs/app_v2_nfl_gated.patch (NFL uses scripts/nfl_predict_gated.py --no-refresh; `git apply --check` OK; patched file compiles). NOT applied: app.py is :8787. Needs Grok Bot (applies on the next :8787 restart only).
- Commit (patch file): d51576071.
- Other caller: research/codex_nov5_best_mix/future_nfl.py (Nov 5 research one-off, runpy) left as is.

## BUG-004: four old Strategy Lab scorers count row_type=leg_grades rows as orders
- Date: 2026-12-09 12:48 AM PT
- Symptom: exp67_idea104_whole_book_scoreboard, exp81_idea116_inplay, exp130_idea166_win_autopsy, exp147_struct_build treat any row without 'event' as an order/placement row. Since Dec 8 9:56 PM PT the combos log has 350 leg_grades rows (no 'event', but they carry stake, pnl, legs, ticker).
- Evidence (exp67 replica on current file): ticket count 351 either way, order rows 635 before vs 285 after; leg_grades stake would be added into the stake fallback for unsettled tickets. Strategy Lab's 12:10 AM note called these "low risk, no stake"; leg_grades rows do have stake.
- Fix: one guard line right after each script's combos load: drop row_type == 'leg_grades'. exp147_struct_analyze reads exp147_struct_build output, so it is covered. exp151 (frozen, superseded by v2.1) not touched.
- Commit: 5a0466d1a. Test: tests/test_strategy_lab_leg_grades_guard.py (2 pass).

## BUG-005: Firecrawl backfill and video collectors crash on every run since Nov 25 (IntegrityError), no pick ever linked to a game
- Date: 2026-12-09 12:50 AM PT
- Symptom: research/firecrawl_sources/logs/runner.log has 732 "UNIQUE constraint failed: picks.doc_id, picks.game_key, ..." tracebacks since 2026-11-25 00:03 PT (145 in the last 600 lines: every backfill_<sport>, backfill_<sport>_am and video_<sport> run).
- Evidence: fc_signals.db (read-only) picks 14,062 rows, 13,466 with game_key NULL; backfill_done stops at nba 2026-11-23 and has no other sport. Because the video part raises before backfill_done is marked, each hourly backfill re-scrapes the same newest day (credits spent, about 30-50 per run per sport) and news/social backfill never run.
- Root cause: collect_video.link_picks() UPDATEs game_key on an unlinked row whose (doc_id, game_key, market, selection, picker) already exists as a linked row, violating the primary key. The exception aborts the loop before c.commit(), so no links are saved and the caller dies.
- Fix: `update or ignore picks ...` (the duplicate stays unlinked; all other rows link and commit). Takes effect on the next run_once pass (fresh python each 10 min); no process restarted.
- Commit: 96ea032c9. Test: tests/test_fc_link_picks_dup.py (old code raises IntegrityError, new passes).

## BUG-006: NFL snap-count join misses players whose snap name differs (snap=0 every game) (PROTECTED model input, patch only)
- Date: 2026-12-09 12:52 AM PT
- Symptom: models/v2/nfl/core.py load() joins snap counts on (game_id, team, norm_name(full name)) then fillna(0). Snap file says "Kenneth Gainwell"/"Zonovan Knight", weekly stats say "Kenny Gainwell"/"Bam Knight".
- Evidence: 2026: 21 active rows miss (Gainwell 11 of 11 games snap 0, true mean 0.368; Knight 8 of 8, true 0.315). All seasons 2020-2026: 357 rows changed. 9 graded Dabble legs in Issues' legs_scored.csv are these two players.
- Fix prepared: research/bugs/nfl_core_snap_name_fallback.patch: for rows the full-name join missed, match game_id+team+"F.Last" (nflverse player_name) when unique. Sandbox run on a copy: same 40,894 rows and keys, 357 snap values filled, 0 others changed. NOT applied (model in use; artifacts were trained with the miss, so Model Researcher should decide on retrain/parity). Check: research/bugs/check_nfl_snap_name_join.py (read-only; exit 1 if 2026 misses remain after fallback).
- Commit: d51576071.

## Correction to BUG-004 (12:52 AM PT Dec 9)
leg_grades rows have stake and pnl keys but both are null in all 350 rows, so the stake sums were not inflated (Strategy Lab's "no stake" note was right on values). What the guard fixes: rows counted as orders (635 vs 285 in the exp67 replica, i.e. n_order_rows per ticket inflated) and leg_grades rows entering the order lists of exp81/exp130/exp147_build.

## BUG-007: Risk scaleup_tracker last-writer loses placement legs once leg_grades rows exist
- Date: 2026-12-09 12:55 AM PT
- Symptom: research/risk/scaleup_tracker.py iterates the combos jsonl and keeps the last row with a legs list for each ticker. The 350 leg_grades rows (no slate_date, legs keyed market_ticker, side_ask only) sit after the placement rows, so every graded ticket resolved to its grading row.
- Evidence (--since 2026-12-04, offline, no-legs): before, tickets.placed 24, legs_with_prices 0; after, same 24 tickets, legs_with_prices 835 (matches the Dec 8 8:24 PM PT run before leg_grades existed). Tier progress that needs graded legs was stuck at 0.
- Root cause: no row_type filter.
- Fix: skip row_type == "leg_grades" before assigning rows[tk]. Existing latest.json not rewritten (next run will).
- Commit: b84660b16. Test: tests/test_scaleup_tracker_leg_grades.py (2 pass).

## BUG-008: leg_grades ticket_result is the Kalshi market result, not ticket win/loss (misleading for NO singles)
- Date: 2026-12-09 12:56 AM PT
- Symptom: scripts/results_grading/append_leg_grades.py stamped ticket_result = combo[t]['result'] (market yes/no). For a single-market NO ticket, market result 'yes' means the ticket LOST. 6 of 350 current rows: 5 ticket_result='yes' with n_miss=1, 1 ticket_result='no' with n_hit=1. Per-leg outcome fields are correct.
- Fix going forward: new rows also get ticket_won (True/False from leg outcomes; None while any leg is unfinalized). Existing 350 rows untouched. Consumers that need win/loss should use ticket_won (or n_miss/n_hit).
- Commit: eff4912d5. Test: tests/test_append_leg_grades_ticket_won.py (1 pass).

## Open quote-floor (Blindspots pass 84 / CoS packet) — ownership / status
- Blindspots 2026-12-08_pp3-no-quote-floor-6pm-wave.md and ...pp4-no-quote-floor-fx2-41pct.md: pp3/pp4 accept quotes with no minimum all-in pct of posted (FX2 accepted 41%).
- Issues prepared a hard 60% floor patch (425e97d6c) and a log-only pct_of_posted / pre_accept row (e80a19f53 / landed as ced37bd5e). Bet Placer declined the hard floor (standing order: never skip a placement on the posted fraction).
- Bugs: leave selection alone. Logging already landed. No further Bugs change; any selection gate remains Bet Placer's call.

## Handoffs
- Issues (ops): (a) ops_watchdog: scheduler and direct-feeds no completed tick for ~6h (stage=tick); (b) :8787 down since Dec 8 7:33 PM OOM (Blindspots open item 1; restart is a hard limit for Grok Bot/Blaine); (c) two data/edge_watch/run_loop.sh copies (pids 298125, 387229) — flock on news_watch.db.lock makes the second a no-op, Issues to confirm one owner.
- Model Researcher / CoS-028: NFL core snap name-join fallback patch prepared (BUG-006); do not apply until they decide on retrain/parity with artifacts trained under the miss.
- Grok Bot (protected): research/bugs/app_v2_nfl_gated.patch for :8787 run_v2_predictions (BUG-003).
- Blindspots: re-verify BUG-001 (model_floor), BUG-004/007 (leg_grades guards), BUG-005 (firecrawl link_picks) after the next pp3/pp4 placement / scaleup run / firecrawl pass.

## Correction to BUG-006 row counts (Dec 9 1:05 AM PT)
Model Researcher re-ran research/bugs/check_nfl_snap_name_join.py: 361 missing-to-0 rows before, 23 still missing after, 338 recovered.
Re-ran it myself (same script, unchanged since d51576071): per season before/after = 27/0, 46/0, 83/6, 56/0, 57/6, 71/11, 21/0 = **361 before, 23 after, 338 recovered**. Active rows (targets+carries+attempts > 0) = 36,606, so 338 is ~0.9%.
My "357" was a different measurement: patched vs original core.load() on a sandbox copy, counting every row whose snap value changed, and that includes **19 inactive rows**, so 338 + 19 = 357. Model Researcher's 361/23/338 (active rows) is the right figure for BUG-006. The "9 graded Dabble legs" was also wrong: legs_scored.csv has 9 Gainwell/Knight rows, but they are 8 Dabble + 1 Kalshi, all Bam Knight. legs_fresh.csv has 16 graded legs: Dabble 10 (Gainwell 2, Knight 8) and Kalshi 6 (Knight). All 16 are annotated in research/bugs/feature_bug_affected_legs.jsonl.
Also: at ~1:01 AM PT a stray `git apply` of my own in this shell briefly put the BUG-006 patch into the working-tree models/v2/nfl/core.py (uncommitted). I restored the file from HEAD right after; git status shows no change to core.py. The fix is still NOT applied.

## BUG-009: pick_log.cal_p is raw while cal_blend_v1 is off, and nothing on the row says so
- Date: 2026-12-09 1:05 AM PT
- Symptom: since Nov 30 12:00 AM PT (read-only master.db): 65,660 pick_log rows, 26,888 with cal_p, 0 where cal_p <> model_prob. data/iteration/cal_blend_v1.json live=false (gate failed). Readers treat cal_p as calibrated.
- Writer: edge_log.log_legs -> models/capture_probabilities.freeze() computes cal_p = engine.cal_blend.cal_prob(...). cal_prob returns raw p when params live=false. The receipt capture_probabilities already had calibration.live=false, but no explicit label.
- Fix (additive, new rows only, no DB schema change, master.db not written): new engine/cal_source.py describe() mirrors cal_prob's branch order and returns (cal_source, cal_applied): "raw"/False when no calibrator applied; "cal_blend_v1" (blend), "cal_blend_v1_platt", or "matchup_terms_v1:<term>" when one is live. freeze() adds cal_source/cal_applied inside entry_snapshot_json.capture_probabilities of new rows. Rows with no cal_p get cal_source="none"; a caller-supplied cal_p that differs from raw while no calibrator is live gets "unknown_supplied".
- pick_id dedupe: entry_snapshot_json is part of the pick_id hash, so edge_log hashes the snapshot with the two labels removed (_snapshot_without_cal_labels). Verified byte-identical on 5,000 existing snapshots, and on 3,000 recent rows re-labelled in memory.
- Before/after (pick_log id 370957, 2026-12-09 02:24 UTC = Dec 8 6:24 PM PT, NBA Cedric Coward rebounds over): model_prob 0.5552, cal_p 0.5552, receipt keys [..., cal_field, calibration{live:false}] -> same model_prob/cal_p, plus cal_source="raw", cal_applied=false.
- Commit: 755b33a77. Test: tests/test_cal_source_label.py (4 pass) + related 85 pass.
- Caveat: long-running processes that imported capture_probabilities before the commit keep old code until they restart on their own; fresh-python scheduled writers pick it up.

## BUG-010: pp3/pp4 ticket receipts log no calibrated p on most FW/FX legs (Correlation Analyst "261 legs")
- Date: 2026-12-09 1:13 AM PT
- Count confirmed read-only (data/real_kalshi_combos.jsonl): FW1-3 + FX1-3 = 270 legs.
  - leg_grades rows: 9 legs with cal (FW 3+3+3), 261 without -> the 261.
  - placement rows (source dec08_hp/pp3.py, backfilled 10:16 PM PT Dec 8): 10 legs with p_cal (the 9 FW CBB + 1 FX1 CBB), 260 without.
- Breakdown of the 260 placement legs without p_cal: 173 market_fallback + 80 live_ingame (no model p at all; ask only) + 7 FX1 NBA rerun model legs (model_p logged, p_cal deliberately None).
- Root causes: (a) research/live_snipe/dec08_hp/leg_log_fields.py set p_cal = pre only for CBB model legs ("NBA/NHL rerun pmf p is uncalibrated -> None"); (b) market_fallback/live_ingame legs have no model probability, so there is no raw value to fall back to; (c) the extra 1 in 261: leg_grades for FX1 (graded 9:56 PM PT) was built before Bet Placer's 10:16 PM backfill, and the highest-priority source placed_FX1.json (6:21 PM) has no model_p/p_cal, so the FX1 CBB leg's p sits only in placement_p_alt.
- Fix (logging only, leg_log_fields.py only; pp3/pp4 untouched): new cal_label() adds cal_p, cal_source, cal_applied to every leg leg_fields() returns. CBB model leg: cal_p = p_cal, cal_source="cbb_reliability_regular", cal_applied=true. Other model leg (NBA/NHL rerun): cal_p = raw model p, cal_source="raw", cal_applied=false. Unpriced leg: cal_p=None, cal_source="none", cal_applied=false (ask is never copied into cal_p). Existing p_cal/model_p unchanged.
- Replay on the 270 FW/FX placement legs: before 10 with p_cal / 260 missing; after 10 calibrated + 7 raw + 253 unpriced (cal_source none).
- Commit: 1caf3f7d5. Test: tests/test_leg_log_fields_cal_label.py (4) + tests/test_leg_log_fields_model_floor.py (2) = 6 pass.
- Old receipts/jsonl not rewritten.

## BUG-011: Forward Tracker results.jsonl stale since Dec 8 ~2:10 AM PT (grader not scheduled after merge) (OPS, no code defect)
- Reported: Dec 9 ~1:11 AM PT by Grok Bot, from Correlation Analyst ("stale since about 10 AM PT Dec 8").
- Files: research/forward_tracker/grader.py writes results.jsonl (append-only Kalshi yes/no cache) + report_<date>.{json,csv,md}; logger.py writes log.jsonl/runs.jsonl. The live folder is research/forward_tracker (POINTER.md: keep running from here after the merge into Results & Grading).
- Staleness confirmed: before the catch-up, results.jsonl had 7,258 rows, mtime Dec 8 2:10:31 AM PT, last row fetched_at 2026-12-08T02:10:31-08:00. Last report: report_2026-12-08 at 10:03 AM PT (graded 7,280, pending 1,415, results_fetched_now 0). The logger kept running (hourly 6 AM–7 PM + 9 PM Dec 8, manual run Dec 9 1:13 AM).
- Root cause: scheduling/ops. The grader was never a box cron job or :8787 job. It was a Forward Tracker bot routine (README: ~2 AM and ~10 AM). It last appended results at 2:10 AM Dec 8 (and 16 at 10 AM Dec 7), and there was no later grader run until a manual run at Dec 9 1:13–1:16 AM. That fits the merge of Forward Tracker into Results & Grading (approved 3:34 PM Dec 8, files handed off 12:07 AM Dec 9), after which the grader routine was not recreated. At ~1:13 AM Dec 9 Data Guardian added box crontab entries (eccb83827): logger hourly 6 AM–7 PM + 9:05 PM, grader daily 6:20 AM PT; cron daemon is running.
- Ruled out: :8787 (the tracker is not wired into app.py, and :8787 went down ~6:26 PM Dec 8, after the gap began); a crash (no error output; the manual grader run succeeded); leg_grades (grader never reads real_kalshi_combos.jsonl); schema change (no grader.py commit since Dec 3 37a26df11, no commits 8:30 AM–12:30 PM Dec 8); lock (no lock code in grader/logger/ft_common); stale input (Kalshi public GETs returned finalized results for the due events).
- Before/after (catch-up by Data Guardian's manual grader run, append-only, 1:13–1:16 AM PT Dec 9): results.jsonl 7,258 -> 8,647 rows (+1,389, 0 duplicate tickers); latest fetched_at 2026-12-08T02:10:31-08:00 -> 2026-12-09T01:15:15-08:00. Report: graded 7,280 -> 8,669; pending 1,415 -> 785. Offline --no-fetch regrade to /tmp confirms 8,669 / 785.
- Remaining pending: 693 ncaab not yet tipped; 92 tipped (75 NBA, 17 NHL) that Kalshi finalized with result 'scalar' (void/non-binary). grader.fetch_results only caches result in (yes,no), so scalar markets stay pending forever and get re-fetched every run. Minor design gap, not fixed here (no owner decision on how to score voids).
- Bugs addition: read-only freshness check research/bugs/forward_tracker_freshness_check.py (results last fetched_at age, default max 14 h; newest report age, default max 26 h; exit 1 if stale), test tests/test_forward_tracker_freshness_check.py (4 pass). No change to grader.py/logger.py.
- Owner: ops = Issues / Data Guardian (confirm the new 6:20 AM cron grader fires). Scalar-void handling = Results & Grading decision.


## BUG-012: dec08_hp receipts hard-code slate_date='2026-12-08' (Blindspots QA-2026-12-09-0150 finding 1 + pass 92 coupled trap)
- Date: 2026-12-09 3:10 AM PT
- Symptom: build5.py:279, pp3.py:166, pp4.py:184 wrote slate_date='2026-12-08' into every receipt appended to data/real_kalshi_combos.jsonl. A Dec 9 ticket would land in the Dec 8 floor-test grid (slate_planner/grid_status.py filters on slate_date) and be misfiled by exp157, scaleup_tracker, overlap. pp4.py share() also filtered jsonl rows on the literal '2026-12-08'. No Dec 9 placement yet (jsonl still 1,167 lines), so no row is mis-stamped today.
- Root cause: dates copied in from the Dec 8 wave; build5 already had _SLATE but used it only for leg diagnostics.
- Fix: new research/live_snipe/dec08_hp/slate_of.py receipt_slate(tickers, default): SLATE_DATE env, else the most common game date in the placed leg tickers ('-26DEC09...' segment), else default. build5 receipt uses receipt_slate(sel tickers, _SLATE); pp3/pp4 receipts use receipt_slate(sel tickers, '2026-12-08'); pp4 share() filters on POOL_SLATE = receipt_slate(pool tickers) so it matches the receipts (fixed together, per Blindspots). Selection, gates and pricing unchanged. pp.py left as is (it only keeps 26DEC08 tickers, so 2026-12-08 is right there).
- Before/after: all 16 placed_*.json Dec 8 receipts and fw_pool.json / fw_pool_live3.json resolve to 2026-12-08 (unchanged); Dec 9 tickers resolve to 2026-12-09 (was 2026-12-08).
- Test: tests/test_receipt_slate_date.py (3 pass).
- Note for whoever runs pp3/pp4 on a new slate: they still hard-code Dec 8 TIPS/ESPN scoreboard dates (pre_games dates=20261208) and fwpool queries 26DEC08 events, so they are Dec 8 scripts; build5 is the multi-slate path.

## BUG-013: fwpool CBB legs are market-anchored but logged as plain reliability p (cal_source='cbb_reliability_regular')
- Date: 2026-12-09 3:10 AM PT
- Symptom: since 6581f1650 (1:38 AM) fwpool lowers cbbpool p_cal in memory with research/cbb/market_anchor before building legs, so a CBB model leg's 'pre' can be the anchored p. leg_log_fields still labels it cbb_reliability_regular with no sign it was anchored, and the unanchored value is lost from the receipt.
- Evidence (replay of market_anchor.apply on a copy of cbbpool.json, no file write): 1,746 legs, 1,330 anchored, 668 lowered. Of 1,359 CBB model candidates, 668 (49%) would log an anchored p labelled as reliability p.
- Fix (logging only, additive): leg_fields adds p_cal_preanchor (from the leg, else the on-disk unanchored cbbpool.json row) and cal_mkt_anchored (True when the logged p is below it; None for non-CBB/unpriced legs). cal_source value unchanged so exp157 v2.3 (hashed, prereg) reads it as before.
- Test: tests/test_leg_log_fields_bug013_014.py::test_cbb_anchor_flag.

## BUG-014: 2cbd4f349 labels unpriced legs cal_source='market_fallback'/'live_ingame', which makes exp157 v2.3 drop those tickets as unscoreable
- Date: 2026-12-09 3:10 AM PT
- Symptom: exp157 v2.3 treats only cal_source in ('raw','none') as uncalibrated-but-scoreable; any other label with no cal is 'missing_cal_or_ask' and the ticket is unscoreable (the v2.3 addendum says this is the outcome v2.3 exists to avoid). 2cbd4f349 (2:16 AM) set cal_source=<src> on market_fallback/live_ingame legs. Strategy Lab's own exp157_v2_3_regression_test.py: K2 and K3 (fallback-heavy pp4-style tickets) went PASS -> FAIL, scoreable False, srcs ['market_fallback','raw']. tests/test_leg_log_fields_cal_label.py also failed.
- Fix: keep 2cbd4f349's intent (unpriced legs never look calibrated: cal_p/cal_use None, cal_applied False) but label cal_source='none'. The source is already logged per leg in model_source.
- Before/after (regression test, real leg_fields): K2/K3 scoreable False -> True (srcs none+raw); K1/K4/K5/K8 PASS unchanged. K6/K7 (test injects p_cal/anchor onto market_fallback legs) still FAIL by design of 2cbd4f349, now scoreable as uncalibrated: Strategy Lab should update those two expectations, not the code.
- Tests: tests/test_leg_log_fields_bug013_014.py (2 pass), tests/test_leg_log_fields_cal_label.py (4 pass again), tests/test_leg_log_fields_model_floor.py (2 pass).

## BUG-015: fwpool rr_p never matches NBA games whose Kalshi codes differ from ESPN (NYK/GSW/SAS/NOP/UTA/WAS), so their props get no model p
- Date: 2026-12-09 6:05 AM PT
- Symptom: since 4172d4647 (5:20 AM), fwpool's rr_teams() splits the Kalshi game code using the slate's ESPN abbreviations. Only the Dec 8 SASMEM/SEASJ games had hand aliases (RRTEAM). Kalshi NBA codes use NYK/GSW/SAS/NOP/UTA/WAS, but ESPN and data/predictions/nba_*.json use NY/GS/SA/NO/UTAH/WSH. So rr_teams() returns () and every NBA prop in those games has no model p. With ALLOW_MKT_FALLBACK=0 they are then dropped as "no model p", and nothing reports why. This is the NBA version of the NHL issue NHL Specialist fixed in 81803a6af; that fix normalised NHL codes only.
- Evidence: research/bugs/bug015/repro_rr_teams_nba.py 20261210 (live public Kalshi + ESPN GETs). Before: 5 of 13 Dec 10 NBA games (NYKCHA, INDWAS, NOPBKN, DENGSW, UTALAL; 10 teams) had rr_teams=() and 0 matched. After: 0 of 13 unmatched. Dec 9 has no NBA slate, so the next affected run is Dec 10.
- Fix: for nba only, rr_teams adds the Kalshi forms of the ESPN abbreviations, and _tn(team, lg) maps both sides with an NBA alias table. The NHL path is unchanged (NHL keeps WSH/UTA as Kalshi and ESPN both use them).
- Commit: a8bd59cab. Test: tests/test_fwpool_rr_teams_nba_codes.py (2 pass; the NBA test fails on the pre-fix file, the NHL test passes on both).

## BUG-016: pp3 share() MAXSHARE=3 leg-share cap was a no-op on Dec 9 daytime waves
- Date: 2026-12-09 6:08 AM PT
- Symptom: pp3 counts a leg's prior tickets only from placed_*.json with ts_pt time >= CAP_SINCE (default '16:30', the Dec 8 evening wave). It has no date check. 4172d4647 made pp3 multi-slate, so on a 10 AM Dec 9 wave every Dec 9 receipt (10:xx < 16:30) was ignored, and one leg could go into every ticket. pp4 was fixed in BUG-012 (slate filter on combos log + all placed files), so only pp3 was affected.
- Evidence: tests/test_pp3_share_cap_slate.py::test_daytime_wave_counts on the pre-fix share(): two Dec 9 10:05/10:20 receipts sharing ticker X gave count 0 (expected 2).
- Fix: on slates other than 2026-12-08, count every receipt whose slate_date (else ts_pt date) equals SLATE, from 00:00. An explicit CAP_SINCE env still applies. The Dec 8 rule is unchanged.
- Commit: fb0c038de. Test: tests/test_pp3_share_cap_slate.py (3 pass; the old code fails the daytime test).

## BUG-017: pp3/pp4 assemble highest-ask-first by default (Blindspots pass 95). Patch prepared for Bet Placer, not applied
- Date: 2026-12-09 6:10 AM PT
- Symptom: pp3.py:136 / pp4.py:149 `lad.sort(-ask)` unless SORTASC. This contradicts the 10-50x "fewest legs" intent (Blaine Dec 8 7:19 PM) and build5's pass-91 order.
- Independent check (Dec 8 fw_pool.json, after the new pool_filter, cap loop + one total per game, no pregame/share filters): 10x desc 30 legs vs asc_band 20; 20x 35 vs 29; 50x 40 vs 40 (NMAX). Blindspots' fuller replica got 27 vs 13 at 10x.
- Patch: research/bugs/pp3_pp4_assembly_asc_band.patch. The default becomes (ask<0.825, ask) ascending, the same as build5 RANK_ASK. The rung choice inside each ladder stays highest ask. SORTDESC=1 restores the old order, and SORTASC=1 still gives plain ascending. The receipt gets sort_order. `git apply --check` OK, both files compile.
- Why not applied: this changes ticket selection in the live placers, so it is Bet Placer's call (same stance as the quote-floor item). It does not touch :8787. Needs Bet Placer to apply before the next pp3/pp4 wave if they agree.
- Test after apply: DRY pp4 on fw_pool.json with TARGET 10 should pick about 20 legs or fewer (30 now), and the receipt should carry sort_order='asc_band_0.825'.

## BUG-018: Forward Tracker grader left Kalshi `scalar` (void) legs pending forever and re-fetched them every run
- Requested: Dec 9 ~7:46 AM PT by Grok Bot, after Results & Grading decided voids: Kalshi `result == 'scalar'` = void, stored as final status `void`, excluded from hit-rate and calibration denominators, counted separately (same as leg_grades, see results_grading/LEG_GRADES.md "Voids").
- Root cause: research/forward_tracker/grader.py line 41 (before fix) `if m.get('result') in ('yes', 'no') and m.get('status') in (...)` only cached yes/no, so a finalized scalar market was never written to results.jsonl. Line 140 `if not res: pending += 1` then counted it pending, and the `due` set (line ~134) kept its event, so it was re-fetched on every grader run.
- Fix (commit below): grader.py fetch_results now also caches a finalized `scalar` market as `{"result":"scalar","status":"void","kalshi_status":<kalshi status>,...}` (append-only, same write path). New `is_void(res)`; the grading loop skips void legs into a separate `voids` list, so they are in no segment denominator. Report json gets `void` and `void_by_sport`; report md header shows `void N (sport k, ...)`. yes/no handling unchanged.
- Backfill: ran the live grader once through its normal write path at 7:54 AM PT (under the cron's own flock, no cron change). results.jsonl 8,647 -> 8,739 rows (+92 void rows, all result=scalar/status=void; the first 8,647 rows byte-identical). Second run fetched 0 (voids not re-fetched).
- Before/after (live): legs 9,545; graded 8,669 -> 8,669; pending 876 -> 784; void 0 -> 92 (NBA 75, NHL 17). All 58 report segments identical before/after: all hit 0.8340, mean cal_p 0.8420; NBA 0.8241, NCAAB 0.8454, NHL 0.8078. Voids were never in the graded set (they sat in pending), so excluding them changes no rate. For reference, counting the 92 voids as misses would give 0.8252.
- Freshness check research/bugs/forward_tracker_freshness_check.py now prints settled_yes_no and void counts from results.jsonl and graded/pending/void from the newest report. Live: rows=8739 settled_yes_no=8647 void=92; report graded=8669 pending=784 void=92; exit 0.
- Tests: tests/test_forward_tracker_grader_void.py (4: scalar becomes void, void not re-fetched, void not in denominators, is_void helper). All 4 fail on the old grader, pass on the new one. Freshness tests 4 pass.
- Reader note: research/correlation/build_legs2.py lines 45-46 loads results.jsonl without filtering to yes/no and computes hit=int(result==side), so the 92 void rows would count as misses there. Other readers (edge_scout/edge_lib.py, bullbear_grade.py, loss_autopsy/analyze.py, model_upgrades join_results.py) filter result in (yes,no). Not changed (Correlation Analyst's file); flagged for them.
- Cron: Data Guardian grader cron (6:20 AM PT) needs no change; it runs this grader.py.

## BUG-019: Forward Tracker treated Kalshi `scalar` as a refund and dropped DNP fair-price P&L (BUG-018 follow-up, Blindspots pass 98)
- Date: 2026-12-09 9:05 AM PT
- Symptom: BUG-018 stored `result: scalar` as `status: void` with no settlement value, so the 92 scalar legs had zero P&L in every report. Kalshi settles DNP props at a fair price (`settlement_value_dollars`), not a refund. Live GET: KXNBA3PT-26DEC05MEMPOR-PORJHOLIDAY5-1 is scalar, 0.9200, "Confirmed DNP".
- Root cause: fetch_results kept only result/status for scalar markets, and the grading loop skipped voids with no P&L.
- Fix: new scalar rows now store `settle_kind='scalar_fair_price'`, `settlement_value` and `expiration_value`. Older rows get backfilled once through `GET /markets/<ticker>` into a new sidecar, research/forward_tracker/results_scalar_sv.jsonl. results.jsonl is untouched and stays one row per ticker. Each void leg is valued at (side value - ask - fee), where side value = sv for yes and 1 - sv for no. The report json/md gains void_with_sv, void_missing_sv, void_pnl_total, void_pnl_per_leg, pnl_total_graded, pnl_total_incl_void and sv_fetched_now. Hit-rate and calibration denominators still exclude voids, and status stays 'void' so readers that filter on it keep working. The freshness check prints void_with_sv and void_pnl_total. LEG_GRADES.md gets a reader note: void is not a refund, and no simulator may drop a DNP leg from a parlay.
- Before/after (live, grader run under the cron flock at 8:57 AM PT): before, void P&L was not stored (0). After, void_with_sv 92/92 and void_pnl_total -$2.9469 per contract (-3.2c per leg), matching Blindspots' -$2.95. Graded P&L total is -$168.70, or -$171.65 with scalar legs. Graded stayed 8,669 and every segment is unchanged. results.jsonl md5 is identical before and after (e1a9733b...). The sidecar has 92 rows, and a second run fetches 0.
- Tests: tests/test_forward_tracker_scalar_sv.py (3: new rows keep sv and P&L; pre-fix rows backfilled through the sidecar with results.jsonl unchanged and no re-fetch; --no-fetch reports missing sv). The BUG-018 tests were updated to stub the sv GET. Forward-tracker tests: 11 pass.
- Not changed: scripts/results_grading/append_leg_grades.py still labels scalar as leg `void`. That is fine for leg hit counts, and ticket P&L there comes from fills.

## BUG-020: Strategy Lab experiment numbers have no atomic claim, so concurrent runs collide (Blindspots passes 94-98)
- Date: 2026-12-09 9:10 AM PT
- Symptom: concurrent Strategy Lab runs picked the same next number. Exp 225/226 collided on IDEA-295: 5300154fd overwrote Exp 226's locked spec and hash, and one hypothesis ended up with two forward arms. Exp 228 was taken twice (6:05 and 6:09 AM, renumbered to 229). Exp 232 was taken again at 8:01 (3ce424849: "232 already taken"). The workaround was stub commits, which are not a lock.
- Root cause: each run read max(N) and wrote files with no mutual exclusion.
- Fix: new research/strategy_lab/claim_exp.py (flock on .exp_claims.lock, then an O_EXCL marker .exp_claims/<N>, then append to exp_claims.jsonl). Next number = 1 + max(exp<N>* files, "Exp N" in EXPERIMENT_LOG.md, prior claims). Today it would hand out 235. No existing experiment is renumbered or edited. .exp_claims/ and the lock file are gitignored; exp_claims.jsonl is meant to be committed.
- Tests: tests/test_strategy_lab_claim_exp.py (2 pass: picks the next number past files, log and claims; 24 concurrent claimers across 8 processes get 24 unique numbers).
- Handoff: Strategy Lab must call `python3 research/strategy_lab/claim_exp.py --owner <run> --title <t>` before writing exp<N> files. Until it does, collisions can still happen.

## BUG-021: dec09_hp pp3 qlist() crashes with KeyError on a Kalshi quote that has no no_contracts_fp (pp4 was fixed, pp3 was not)
- Date: 2026-12-09 2:58 PM PT
- Symptom: Bet Placer's DEC09A first attempt (research/live_snipe/dec09_hp/PA_DEC09A.log) died at pp4.py:218 `n=float(x['no_contracts_fp'])` with KeyError after the RFQ was already created. A quote can be open with no_bid_dollars set but no no_contracts_fp. Bet Placer guarded pp4.py in the dec09 copy (6e28012d8) and the retry filled. dec09_hp/pp3.py:204 has the same unguarded line, so the next pp3 wave would crash the same way on such a quote and skip the placement.
- Fix: dec09_hp/pp3.py qlist() skips quotes with no_contracts_fp None, the same condition pp4 uses. No selection or pricing change; quotes with contracts are handled exactly as before.
- Test: tests/test_pp_quote_contracts_guard.py (2 pass): every qlist() in dec09_hp pp3/pp4 that reads x['no_contracts_fp'] has the guard; the guard keeps the quote with contracts and drops the one without. On HEAD before the fix pp3 had no guard.
- Not changed: older day copies (dec08_hp pp.py/pp3.py/pp4.py/place2.py) keep the unguarded line; they are not the current placer. Copy the guard forward if a dec10 copy is made from dec08.


## BUG-022: exp221 settle_public stops silently at 400 GETs, and never caches scalar results (Strategy Lab lead, exp237_SHA256.txt)
- Date: 2026-12-09 3:05 PM PT
- Symptom: `exp221_forward.settle_public(..., max_get=400)` breaks after 400 successful public GETs and returns only the GET count. Exp 237's first score run settled 394 of 3,611 priced legs, and exp237_backfill.py:120 labelled the rest `void_scalar_or_unfinalized`. Finalized `scalar` results are never cached, so they are re-fetched every run.
- Default-cap callers: exp221_forward.py:119/:169, exp223_idea292b.py:47, exp223_twins.py:174, exp224_tworegime.py:193, exp224_v293c.py:79, exp225_drift_dose.py:139 (also used by exp237 and exp233).
- Reproduction (offline audit, 3:01 PM PT): need lists 86 / 41 / 41 / 0 / 146 / 0 / 1, all under 400 now. Forward risk tonight: exp221 pool 792 Dec 9 + 848 Dec 10 tickers, exp224 636 + 275.
- Affected results: none. Exp 237 final (after prewarm): the 33 dropped legs are 33/33 finalized scalar (public GET). Exp 225 retro: the 30 missing are 30/30 finalized scalar. Forward callers: all NO LOOK so far.
- Fix: new research/bugs/settle_status.py separates settled_yes/no, void_scalar, unfinalized, fetch_error, not_checked_budget; no 400 default; warns on cap hit; scalar sidecar research/bugs/settle_status_cache.jsonl (63 seeded), never written into `res` (callers would score it as a miss). Frozen exp files unchanged (hashes verified). Note: research/bugs/BUG-022_settle_cap_note.md.
- Test: tests/test_settle_status_bug022.py (4 pass).

## BUG-023: exp217 forward ledger LG arm is the leg_grades arm by spec; 0 forward legs; TR arm blind to the shared results cache
- Date: 2026-12-09 3:05 PM PT
- Finding: exp217_SPEC.md defines LG = latest row_type leg_grades row per ticker, so the LG arm is intentional. 350 leg_grades rows, all graded Dec 8 9:56-10:19 PM PT; LG legs dated >= Dec 9: 0; ledger log LG n_legs 0 on all runs. Strategy Lab Exp 257: leg_grades outcomes match public results 8,947/8,947; side_ask differs on 254 shared legs.
- Decision: no skip-leg_grades addendum (it would remove the spec'd placed-ticket arm). Recommend Strategy Lab add a parallel LG-clean arm from exp258_noLG_loader in a new addendum file. Check: research/bugs/exp217_lg_arm_check.py (exit 2 if LG has forward legs).
- Side finding: exp217 TR arm uses FT results.jsonl only (no Dec 9 tickers): TR forward settled 0 vs 38 with pools/results_public_cache.jsonl. Frozen; left for Strategy Lab / Results & Grading. Note: research/bugs/BUG-023_exp217_LG_leg_grades_note.md.

## BUG-024: dec09_hp receipts name the dec08_hp script as their source (hardcoded path in leg_log_fields.script_name)
- Date: 2026-12-09 6:05 PM PT
- Symptom: data/real_bets/dec09_DEC09A_receipt.json and research/live_snipe/dec09_hp/placed_DEC09A.json say `source: research/live_snipe/dec08_hp/pp4.py`. DEC09A was actually placed by dec09_hp/pp4.py (PA_DEC09A_2.log, pool_file dec09_hp/fw_pool_g.json). The two files differ: only dec09 has the no_contracts_fp guard (6e28012d8) and the asc_band order (034f3e237). Anyone tracing a ticket back to its code would read the wrong placer.
- Root cause: dec09_hp/leg_log_fields.py `script_name(path)` returned `'research/live_snipe/dec08_hp/' + basename(path)`, a constant carried over when the folder was copied. dec09_hp/build5.py:288 also stamped `source='dec08_hp'` on every rfq_variant log row.
- Fix: script_name now returns the real path relative to the repo, taken from abspath. It falls back to research/live_snipe/<dir>/<file> outside the repo. build5's rfq log source is now the folder the script runs from. Logging only: no change to selection, pricing or orders.
- Before/after: script_name('pp4.py') run from dec09_hp gave research/live_snipe/dec08_hp/pp4.py before and gives research/live_snipe/dec09_hp/pp4.py after.
- Test: tests/test_dec09_receipt_source_bug024.py (3 pass; the no-hardcode test fails on HEAD d3e3a2009).
- Not changed: the DEC09A receipt files already written (historical, left as is; read its source as dec09_hp/pp4.py). receipts.py in dec09_hp still hardcodes D=dec08_hp and a "Dec 8" LEDGER header. It looks unused for DEC09A (that receipt has no evs_dec03 field), so it was not touched. When a dec10 folder is copied, copy it from dec09_hp, not dec08_hp, so this fix carries forward.

## BUG-025 (finding, no change): Edge Scout bullbear_grade grades 0 of 32 Dabble legs because it joins only within the logged slip
- Date: 2026-12-09 6:05 PM PT
- Evidence: bullbear_grade_summary.json (5:38 PM) shows by_source dabble logged 32, graded 0. The Dec 8 bull/bear log scored the 1:50 PM slips (2026-12-08_dabbleA/B_1350, placed_status 'NOT placed'). The Dec 8 graded ledger (builders/2026-12-09_dabble/grade_2026-12-08) only has the 3:30 PM placed slips. grade_row matches only on the same slip_id, so every Dabble leg comes back ungraded and E7 is effectively Kalshi only.
- Check: matching on the same date, player, line, side and market across Dabble ledgers grades 14 of the 32 legs with an unambiguous result. One name match (De'Aaron Fox threes vs steals) is a different market and has to be excluded.
- Not changed: E7 is a frozen test, and which legs it includes is Edge Scout's call. Suggestion for Edge Scout: grade Dabble legs by prop outcome (date, player, stat, line, side), not by slip, or log only placed slips. Kalshi side is fine: 184 of 185 graded.

## BUG-026: CBB receipts log the calibrated p_cal as model_p, and the raw model p is lost (dec09_hp fwpool / leg_log_fields)
- Date: 2026-12-09 9:05 PM PT
- Symptom: on data/real_bets/dec09_DEC09A_receipt.json all 7 CBB legs have model_p == p_cal (for example GONZ58, XAV49 and MURR68 are all exactly 0.9571118, the top isotonic bin; MARQ50 0.9291 is market-anchored). The raw model p in research/live_snipe/dec09_hp/cbbpool.json for those legs is 0.9934 / 0.9993 / 0.9751 / 0.9840 (CSN11 0.9111, BYU21 0.9827, UTAH32 0.9665), and it appears nowhere on the receipt. R&G leg_grades copied the same values as model_p. Blindspots QA-1549 then read model_p as "raw p (UNCALIBRATED)", which is the wrong way round: the field holds the calibrated value. Any reader that treats receipt model_p as raw (model-vs-ask, raw-vs-cal Brier, floor-tier work) gets the calibrated number instead.
- Root cause: fwpool.py builds MOD with pre = cbbpool p_cal (then anchored) and never carries cbbpool's model_p. leg_log_fields.leg_fields logs model_p = pre.
- Fix (logging only, no selection, pricing or gating change): fwpool MOD and pool rows carry p_raw (cbbpool model_p, CBB only). leg_fields adds model_p_raw (CBB: p_raw; NBA/NHL rerun: same as model_p; unpriced: None) and model_p_kind ('cbb_p_cal' / 'raw' / None). model_p keeps its existing meaning so no reader breaks.
- Before/after: leg_fields on the GONZ58 leg gave model_p 0.9571 with no raw field before; after it gives model_p 0.9571, model_p_raw 0.9934, model_p_kind 'cbb_p_cal'.
- Test: tests/test_cbb_model_p_raw_bug026.py (3 pass; all 3 fail on HEAD).
- Not changed: the receipts already written (DEC09A). Read their model_p as calibrated/anchored; the raw values are in cbbpool.json. When a dec10 placer folder is made, copy it from dec09_hp so this carries forward.
- Reader note: R&G leg_grades 'model_p' for CBB legs is the same calibrated value, so it should be labelled as p_cal there.

## BUG-027 (own check): forward_tracker_freshness_check flagged a healthy results cache STALE every night
- Date: 2026-12-09 9:05 PM PT
- Cause: the default 14 h limit assumed grader batches land around 2 AM. The only grader cron runs daily at 6:20 AM PT, so fetched_at lands at about 6:20-8 AM (7:55 AM today), and a healthy cache passes 14 h around 10 PM and stays over it until the next run.
- Fix: default --max-results-age-h 26. A run missed for a whole day is still flagged by mid-morning the next day.
- Before/after: at 11 PM PT tonight the old default says STALE (age 15.1 h); the new default says OK. Live now: OK, age 13.0 h.
- Test: tests/test_forward_tracker_freshness_check.py (5 pass). The BUG-011 repro now passes 14 explicitly, and a new test covers the overnight case.


## BUG-028: two stall_watchdog.sh loops running (no singleton guard); patch prepared, protected
- Date: 2026-12-10 12:05 AM PT
- Evidence: `ps` shows pid 2353398 `bash research/stall_watchdog.sh` (up since Nov 23 3:17 AM PT) and pid 439744 `/bin/bash research/stall_watchdog.sh` (started Dec 9 1:27:57 AM PT from an agent shell). Blindspots has flagged it on every machinery pass since Dec 9 (QA-1952, QA-2146, QA-2346) as Bugs-owned.
- Root cause: stall_watchdog.sh has no lock, so any manual relaunch adds a second loop. Impact today is low: research/overnight_nov3/supervisor.log shows 5 stops on Dec 8-9 with no double-stop line (a second loop finds the run already gone). But each loop scans and may kill on its own clock, and every relaunch would add another.
- Fix (prepared, NOT applied, since stall_watchdog is protected): research/bugs/stall_watchdog_singleton.patch adds `exec 9>/tmp/stall_watchdog.lock; flock -n 9 || exit 0` after the L= line. Demo on a copy: a second launch exits 0 at once and the first keeps running. Grok Bot applies it, then stops the newer duplicate (pid 439744) and keeps pid 2353398. Neither running loop holds the lock until one is relaunched from the patched file.
- Check: research/bugs/check_stall_watchdog_singleton.py (reads ps only; exit 2 on duplicates; it exits 2 now). Test: tests/test_stall_watchdog_singleton_bug028.py (4 pass).
- Also checked this pass with nothing found: grok_rounds/score_day.py (sides are lowercase yes/no, matching Kalshi result; tips are PT offsets; last pre-tip snapshot only). forward_tracker log Dec 9 after 1 PM: 8,569 rows, no null model_p/cal_p/ask/bid/floor, all src=live. The cron runs 6-19 plus 21:05, so no 8 PM slot by design.

## BUG-029: dec09_hp/cbbpool.py picks forecasts for a hard-coded 2026-12-09 slate, so any later run without SLATE_DATE builds an empty CBB pool
- Date: 2026-12-10 3:10 AM PT
- Symptom: cbbpool.py line 14 filtered forecasts on pacific_date == os.environ.get('SLATE_DATE','2026-12-09'), but it fetches Kalshi NCAAMB markets for slate_of.kalshi_token() (today PT), as fwpool/pp3/pp4/livegate do since the Dec 9 slate_of change. If the folder is copied for Dec 10 (or rerun) without SLATE_DATE, F holds only Dec 9 games, all already tipped, so F = [] and the script prints "events matched 0", writes an empty cbbpool.json, and every CBB leg drops out of fwpool/build5 with no error.
- Reproduction (3:05 AM PT, latest forecast run 2026-12-10T05): F with the old default = 0 games; F with slate_date() = 19 Dec 10 games.
- Root cause: when dec08_hp was copied to dec09_hp the hard-coded '2026-12-08' was replaced by an env default '2026-12-09' instead of the slate_of helper the other scripts use.
- Fix: cbbpool.py now sets SLATE_CBB = slate_of.slate_date() (--date / SLATE_DATE / today PT) and filters on it; prints a stderr WARNING when 0 forecast games match. With SLATE_DATE set the behaviour is unchanged. No selection, pricing or calibration change.
- Test: tests/test_cbbpool_slate_bug029.py (4 pass; the hard-code test fails on HEAD 28a773132).
- Note for Bet Placer: when making dec10_hp, copy from dec09_hp (this fix, BUG-024, BUG-026 carry forward). guards.team_of_default still falls back to data/predictions/{nba,nhl}_2026-12-08.json when the slate file is missing (no nba_2026-12-09.json exists); that only feeds the injury-guard team map, so it was left alone.

## BUG-030: NHL split-TOI kill switch rolls back to a collapsed incumbent (all NHL prop p near 0); guard prepared, protected
- Date: 2026-12-10 6:10 AM PT. Lead: Blindspots pass 119 (5b5bf3e6a) asked Bugs to find the model_incumbent writer.
- Writer: models/v2/nhl/predict_daily.py lines 51-80 build a second feature set with state.incumbent (the pre-Wave-E model, no split-TOI fallback) and store it per market as model_incumbent. models/nhl_split_toi.prediction_view swaps every repaired market for model_incumbent when NHL_SPLIT_TOI_FALLBACK=0. That is the documented rollback (form_audit_2026-10-30/E_SUMMARY.md).
- Evidence: the incumbent/v3 SOG mean ratio across daily files was 0.68 (Nov 3), 0.59 (Nov 7), 0.40 (Nov 21), 0.13 (Dec 1), and 0.094 on Dec 10 (v3 1.383, incumbent 0.130; points 0.404 vs 0.050). 485 of 504 skaters use the fallback now, versus 439 of 496 on Nov 3. As the season goes on, more skaters lack split TOI, and the legacy model reads them as near-zero TOI. The incumbent is not a writer bug. It is the old split-TOI hole, growing. But it means the rollback target is now unusable.
- Impact: none live today. The kill switch is not set anywhere in the repo or in running envs. If anyone flips it, every NHL SOG/points p collapses (SOG mean 1.38 -> 0.13) with no error, and every Over looks dead while every Under looks like a lock. Any v3-vs-incumbent comparison from these files is also meaningless.
- Fix (prepared, NOT applied, because models/ feeds :8787 runtime.py): research/bugs/nhl_incumbent_rollback_guard.patch. prediction_view refuses the swap and warns on stderr when the summed incumbent/v3 mean ratio is outside [0.5, 2]. Before/after on nhl_2026-12-10.json with NHL_SPLIT_TOI_FALLBACK=0: SOG mean in the served view is 0.13 at HEAD and 1.383 patched. The normal path (switch unset) is unchanged: 18 existing split-TOI tests pass.
- Check: research/bugs/check_nhl_incumbent_rollback.py (reads one predictions file; exit 2 if the ratio is out of [0.5, 2] or the switch is set; exits 2 for Dec 10 now, 0 for Nov 3). Test: tests/test_nhl_incumbent_rollback_bug030.py (4 pass).
- Routing: Grok Bot applies the patch with the next :8787 go-ahead bundle (not urgent). Until then: do NOT use NHL_SPLIT_TOI_FALLBACK=0 as a rollback. Codex Manager owns the question of whether to drop or rebuild the incumbent. Blindspots' other pass-119 items (goalie default, day-ahead refresh) stay with Issues and Strategy Lab.

## BUG-031: dec10_hp fee screen drops every build5 leg as "no model p" (guards._model_p read only p_cal / pre)
- Date: 2026-12-10 2:58 PM PT
- Symptom: the 2:11 PM PT fee-aware screen (0af8b41a8, guards.pool_filter_reason) takes model p from p_cal, else pre. fw_pool rows (pp3/pp4/gate09) carry both, but build5 builds its own rows with model_p / p_adj / cal_p / cal_use and no p_cal or pre. So build5's guards.pool_filter dropped every NBA, NHL and CBB leg (other than live_ingame, which build5 doesn't make) as "fee screen: no model p", and build5 would print an empty pool with no error. The README lists build5 pool_filter as a path the Dec 10 rules apply to.
- Reproduction: build5-shaped NBA row (ask 0.80, p_adj/cal_p 0.91) at HEAD 355d094a6 -> 'fee screen: no model p'. Same for a CBB total NO row.
- Fix: _model_p falls back to cal_p, then p_adj, after p_cal and pre. fw_pool rows have no cal_p/p_adj keys (checked fw_pool_dryrun_0950.json, 420 legs), so pp3/pp4/gate09 results are unchanged. build5 uses cal_p (= p_adj for props, p_cal for CBB), not cal_use (which is at most the ask and would fail every leg).
- Before/after: that NBA row gives 'fee screen: no model p' before and passes after; a row with p 0.805 at ask 0.80 is still dropped by the fee screen; a build5 CBB ML row still fails the V3 cert.
- Test: tests/test_dec10_build5_fee_screen_bug031.py (5 pass; the build5-row tests fail on HEAD). tests/test_dec10_hp_rules.py still passes (17 total).

## BUG-032: Dec 10 GB ladder repeat orders were NOT a placer loop (Blaine's own app buys); receipts and risk numbers still missed them
- Date: 2026-12-10 5:30 PM PT (Blindspots pass 130)
- What placed GB50-GB1000: /workspace/gb_fun/place.py (outside the repo until now; snapshot at research/live_snipe/dec10_gb_fun/), run once per tag by the Grok Bot session 3:54-3:59 PM PT, legs from /workspace/gb_fun/build.py -> gb_tickets.json. build.py is a copy of dec10_hp/fun2_build.py (Bet Placer 3:52 PM). dec10_hp/fun_build.py, fun_assemble.py and fund.py were NOT involved (fund.py only moved shard money).
- What caused the repeat orders (evidence): place.py accepts exactly one quote per tag and then DELETEs its RFQ (place_log.jsonl: one filled row per tag; each RFQ has exactly one executed quote). The extra fills (GB250 +3, GB500 +2, GB1000 +1) came from 20+ OTHER RFQs on the same combo tickers (GET /communications/rfqs?market_ticker=...), created on the same account at 23:55-00:03 UTC in a pattern consistent with manual use (target costs $10 -> $1 -> $0.6 -> $0.5 and contract-count RFQs of 300, 585.71, 1011.02 (the running position), none of which place.py can create). No script, loop or process on the box submitted them. Blaine told Grok Bot at 4:02:53 PM PT "yes I dooubled down on some" (Grok Bot transcript), which covers it. So Blindspots' "loops until a payout target" hypothesis is refuted for the placer; the ~$1,000 payout totals (1,011 / 1,037) match Blaine topping up toward a $1,000 payout by hand.
- Real defects found: (a) receipts list only the placer's first order and the placer never wrote a jsonl row (Grok Bot reconstructed rows at 5:11 PM, e10722675); (b) place.py accepted quotes up to $3.00 all-in on a "$1" ticket (0.50 <= allin <= 3.00); (c) no check for an existing position on the combo; (d) the receipt/jsonl had no model_floor / target_multiple (see BUG-034).
- Verified numbers (Kalshi fills, read-only): GB50 1 order $1.0440; GB100 1 order $1.0480; GB250 4 orders $3.5803 (300 + 285.71 + 263.15 + 162.16 = 1,011.02 contracts); GB500 3 orders $2.2923 (477.27 + 521.73 + 38.46 = 1,037.46); GB1000 2 orders $1.9741 (1,050 + 1,000 = 2,050). Total $9.9387 vs $5.17 for five $1 tickets. All match Blindspots.
- Fix (applied): research/bugs/reconcile_receipt_orders.py (read-only GET fills; writes a NEW sidecar <receipt>_orders.json listing every order and fill and the unlisted ones; exits 2 on >1 order or >$1.10). Ran it: data/real_bets/dec10_GB{50,100,250,500,1000}_receipt_orders.json (GB250/500/1000 flag 3/2/1 unlisted orders). Receipts untouched.
- Fix (prepared, patch for Grok Bot/Bet Placer): research/bugs/gb_ladder_one_order_receipts.patch (place.py: quote ceiling 3.00 -> $1.10, refuse if the combo already has any fill, receipt lists every order via order_summary, writes its own jsonl row with side_ask/model_floor/target_multiple/slate_date, refuses skipped rungs and fee-failing legs). It cannot stop an order Blaine places in the Kalshi app; that is why the sidecar and API-fill accounting matter.
- Tests: tests/test_dec10_gb_ladder_bug032_034.py (second order on one ticket, GB250-shaped 4 orders $3.58, over-budget single order, order_summary).

## BUG-033: GB ladder rungs were padded with negative-edge legs (fee screen never ran); the builder is /workspace/gb_fun/build.py
- Date: 2026-12-10 5:30 PM PT (Blindspots pass 131)
- Cause: build.py only vetoed pre < 0.80, then walked rungs GB50 -> GB1000 taking legs sorted (pre <= ask, -ask, -(pre - ask)) with each leg used once across rungs. Positive-edge legs were consumed by the small rungs; the big rungs were filled with whatever was left, and if the target was never reached the last cap's partial list was still used. guards.pool_filter / the dec10_hp fee screen (0af8b41a8) was never called. fun_build.py (pre >= ask - 0.03) is a different, unused script.
- Verified (data/real_bets/dec10_GB*_receipt.json, raw 'pre' vs ask): negative-edge legs GB50 0/47, GB100 0/39, GB250 27/53, GB500 69/71, GB1000 61/61; legs failing raw p - ask > 0.07*ask*(1-ask): 11, 9, 37, 69, 61 (so 36, 30, 16, 2, 0 pass). Prod(raw p) vs prod(ask): 0.04498/0.01773, 0.02075/0.00882, 0.00337/0.00354, 0.00045/0.00168, 0.00025/0.00086. All match Blindspots; the rungs share no legs (271 unique). Only 84 of the 271 placed legs pass the screen.
- Fix (prepared): research/bugs/gb_ladder_fee_screen_no_padding.patch + research/live_snipe/dec10_gb_fun/ladder_rules.py (applied, unused until the patch lands): build_rung uses fee-passing legs only and SKIPS a rung it cannot fill (status skipped_pool_exhausted); LADDER_PAD_NEG=1 is an explicit, labelled owner override (status padded_negative_edge). Policy note for Grok Bot: Blaine asked for 50x-1000x rungs; with this screen at asks 0.85-0.95 the 250x+ rungs mostly cannot be built, so those rungs would be skipped unless the override is used.
- Tests: legacy-algorithm reproduction pads with fee-failing legs, the new builder skips; rung built after the positive-edge pool ran out is skipped; legs unique across rungs; leg with edge <= fee rejected (tests/test_dec10_gb_ladder_bug032_034.py, 17 pass).

## BUG-034: model_floor None on DEC10B and all five GB receipts / rows (QA-1550)
- Date: 2026-12-10 5:30 PM PT
- Cause: pp3/pp4 log model_floor = ticket_model_floor(), which reads only the MODEL_FLOOR env, so every ticket placed without it logs None (DEC10B pp4 row: model_floor None, source None; legs 'none'). The GB placer wrote no floor at all.
- Fix (applied, commit below): leg_log_fields.realized_ticket_floor / finalize_ticket_floor (new functions, nothing existing changed): env if set, else min(model_p) over model legs with source 'realized_min'; also fills model-priced legs' model_floor; never raises. Wiring into pp3/pp4 is a 2-line logging-only patch (research/bugs/pp3_pp4_realized_model_floor.patch) for Bet Placer. For GB: ladder_rules.finalize_floor + assert_receipt_complete used by the place.py patch.
- Before/after: DEC10B (15 model legs) None -> 0.8407 'realized_min'. GB receipts would log min p 0.901 / 0.873 / 0.850 / 0.857 / 0.826.
- Tests: receipt with model_floor None is a problem then fixed; assert raises; env floor wins; existing floor never overwritten; helper never raises.

## BUG-035: cluster_overlap.py printed policy EV $0.00 for every Dec 9 and Dec 10 ticket (missing cal_joint_p counted as 0)
- Date: 2026-12-10 6:15 PM PT
- Symptom: `research/risk/cluster_overlap.py 2026-12-10` printed "policy_EV $0.00 on $10.99 all-in = 0% of stake, policy P&L $-10.99", with policy_EV=$0.00 on all 6 tickets (DEC10B, GB50-GB1000). Dec 9 printed $0.00 for DEC09A. Risk & Bankroll's readouts use these numbers.
- Root cause: the loaders set cal_joint = float(row cal_joint_p or 0). Since the dec09/dec10 placers, rows carry no cal_joint_p, and the GB rows reconstructed at 5:11 PM PT (290396799) use _pc(legs) over p_cal, which is None on every GB leg. So "unknown" became 0. That is a fake value, not a real EV.
- Fix (applied, research-only): new research/risk/ticket_ev.py. cluster_overlap.py now rebuilds cal_joint from leg p_cal (or cal_p only when cal_applied is True and model_p_kind is not raw) for tickets whose row has none. Tickets with no calibrated p are flagged: a WARNING line, a headline "[EXCLUDES n uncalibrated ticket(s), EV UNKNOWN not 0]", and "(EV UNKNOWN: uncalibrated)" on their clusters. Their raw-model EV is printed separately and labelled raw. Raw p is never counted as calibrated: DEC10B legs have cal_p == model_p with cal_applied False. Also, the reconstructed-row receipt join now prefers this date's file (dec10_GB50_receipt.json) and accepts a wildcard match only when exactly one exists, so a future dec11_GB50 cannot be joined to Dec 10 legs. overlap.py (shared with the placer) is untouched.
- Before/after: Dec 10: $0.00 (0% of stake) -> the same calibrated sum, but now flagged "6/6 NO calibrated joint p", with raw-model EV $10.65 on $10.99 labelled not calibrated. Dec 9: DEC09A $0.00 -> $1.28 on $1.05 (from leg p_cal). Dec 8: $2.82 unchanged, plus a flag on FW1-3/FX1-3 (6 tickets, $10.24, no leg p). Dec 3: $9.36 unchanged.
- Test: tests/test_cluster_overlap_ev_unknown_bug035.py (6 pass).
- Note for Risk & Bankroll: the Dec 10 report's calibrated EV for the GB ladder and DEC10B is unknown, not 0. No calibrated p exists for those legs.
- Also checked this pass, nothing found: Grok r007 (sides and results join correct). The forward tracker NBA counts for Dec 3-9 (3/2/2/7/4/2/0 games) match ESPN, so the "no NBA on Dec 9" note is the real schedule, not a capture gap.

## BUG-036: :8787 bulk tick has crashed in lock_forecasts on most NBA game days since Nov 23 (sqlite3.Row .get); no NBA app forecasts locked Nov 23 - Dec 8 (= R-01, still unapplied)
- Date: 2026-12-10 9:10 PM PT. Re-raised after Blindspots QA-1952 asked Bugs for a regression test. Root cause and patch are Issues' work from Dec 8 (657525c74, research/issues_bot/sched_tick_fix/); this entry adds impact, a test and the timing.
- Evidence: data/ops/scheduler_errors.jsonl, 2026-12-11 01:57 UTC (5:57 PM PT): app.py:974 tick -> lock_forecasts -> registry.lock_set -> v2_lock_set -> nba_event_forecasts.lock_set -> player_for_event: event.get('home_abbr') -> AttributeError 'sqlite3.Row' object has no attribute 'get'. The same traceback appears on 60+ ticks from Nov 23 to Dec 10, on most NBA days.
- Impact (read-only query of forecasts, source='app'): NBA rows locked per day were 1484 / 1032 / 1660 on Nov 20-22, then **0 on every day from Nov 23 to Dec 8**, and 197 on Dec 9. The crash also aborts the rest of tick(): grade_forecasts, grade_tickets, cappers.grade, outside_models, nhl_r2 capture, iterate, update_data and v2 predict. The lock transaction is a 'with db()' block, so NHL/NFL locks made earlier in the same pass are probably rolled back too. NHL app locks were sparse over the same span.
- Root cause: app.lock_forecasts passes sqlite3.Row events (row_factory = sqlite3.Row). nba_event_forecasts.lock_set/player_for_event/participation_block call event.get(). Introduced in 591749990 (Nov 10).
- Fix (protected, NOT applied, :8787 imports it): research/issues_bot/sched_tick_fix/nba_event_forecasts_row_get.patch, one line 'event = dict(event)' at the top of lock_set. git apply --check passes at HEAD. :8787 is down now (curl 000 at 9:05 PM PT), so applying it before Issues restarts the app costs no extra restart.
- Test: tests/test_nba_lock_set_sqlite_row_bug036.py. Before: 1 pass, 1 xfail (Row raises the exact AttributeError). After the patch (checked on a temp copy of models/): 2 pass.

## BUG-025 update (fixed as a sidecar, Dec 10 9:40 PM PT): bull/bear Dabble legs now graded by prop outcome
- Root cause confirmed: grade_row in research/edge_scout/bullbear_grade.py only looks inside the logged slip_id. The Dec 8 bull/bear log scored the 1:50 PM slips 2026-12-08_dabbleA/B_1350. Those slips were superseded at 3:11 PM PT and are marked exclude_from_grading, so no graded ledger holds them, and all 32 Dabble legs came back ungraded.
- Fix: new research/bugs/bullbear_dabble_prop_grade.py. It grades each Dabble leg from the saved ESPN box score of that leg's own game (event_id from the slip file), using the Dabble grader's own stat_value and DNP check. It also cross-checks against any graded ledger row with the same date, player, stat, line and side, so a different market for the same player (De'Aaron Fox steals vs threes) is not matched. Output: research/bugs/bullbear_dabble_prop_grades.csv.
- Before/after: Dabble graded 0 of 32 before, 32 of 32 after (23 wins, 9 losses). All 14 legs that also appear in a graded ledger agree with it.
- The frozen E7 grader and its outputs are unchanged. Whether E7 should include these superseded, exclude_from_grading slips is Edge Scout's call. The sidecar gives them the per-leg results either way.
- Test: tests/test_bullbear_dabble_prop_grade_bug025.py (5 pass).

## BUG-037: rebuild_freezes runs inline in kalshi_refresh_loop.sh, so a slow or lock-blocked rebuild stops all loop refreshes (168 min on Dec 10, 3:29-6:17 PM PT)
- Date: 2026-12-10 11:58 PM PT (answers Blindspots QA-2352's rebuild_freezes timing test).
- Cause: scripts/kalshi_refresh_loop.sh runs candidate-points refresh -> budget-60 refresh -> `SCHEDULER=0 python3 -m scripts.rebuild_freezes` in series. While the rebuild runs, the loop does no Kalshi refresh at all. The rebuild has no time limit. Its master.db reads go through sqlite_support.retry_busy, so when another writer holds the lock, the rebuild waits.
- Evidence (data/kalshi_refresh_loop.log; the gap is from the full refresh before a rebuild's result line to the next refresh): the median rebuild time in the last 24 h is 15 min. Six runs went over 20 min. The worst started Dec 10 at 3:29 PM PT and ran **168 min**, with no loop refresh until 6:17 PM PT. That covers the NBA/NHL pre-tip window and matches both the 3:29-5:14 PM gap that the live-game diagnosis 04294b4bd could not explain and :8787 tick #43 holding the scheduler from 3:44 to 5:57 PM. On Dec 9, rebuilds took 20-38 min on every pass from 11:30 AM to 8:30 PM PT. At 11:55 PM PT, py-spy showed the running rebuild (pid 2199137, 19 min old, state D) waiting in retry_busy under daily_top50.candidates.
- Impact (bounded): the recorder's own Kalshi ladder capture kept going through the stall. snapshots.db kalshi_ladder_snapshot logged 2k-19k rows per 10 min between 3:00 and 7:00 PM PT on Dec 10. So general ladders did not go stale. What was lost is this loop's own coverage: the NHL candidate-points series and the budget-60 refresh, plus fresh freezes and lists.
- Fix (prepared, NOT applied: a capture loop, and in-place edits to a running bash script are unsafe): research/bugs/kalshi_refresh_loop_async_rebuild.patch. The rebuild runs in the background under its own singleton flock (data/rebuild_freezes.lock), with the loop's lifetime lock fd 8 closed in the child, and logs "rebuild_freezes start/end" timestamps. Refresh cadence no longer depends on rebuild time. git apply --check OK at e30b9ebf4; bash -n OK on the patched copy. To apply: patch, then restart the loop (Grok Bot / Issues).
- Check: research/bugs/check_rebuild_freezes_duration.py (reads the log tail only; exit 2 if any rebuild in the last 24 h took > 20 min; it uses the start/end stamps once the patch lands). It exits 2 now. Test: tests/test_rebuild_freezes_duration_bug037.py (3 pass).
- Also checked, nothing new: "nba/nhl runtime unavailable" lines in the loop log are all from Nov 23 (old). Pending patches R-01, R-08, R-09, R-04, R-37, R-38 and R-41 all still pass git apply --check and have not landed.

## BUG-038: scripts/nfl_pool.build_pool silently dropped every Jaguars and Rams leg (team-code join JAX/LA vs Kalshi JAC/LAR)
- Date: 2026-12-11 3:10 AM PT
- Symptom: Kalshi NFL tickers use JAC (Jaguars) and LAR (Rams). nfl_pool joined on canon(), which mapped only WSH->WAS. nflverse event_ids in data/predictions/nfl_*.json use JAX and LA (e.g. 2026_12_TEN_JAX on Nov 29), and the ESPN games file uses JAX. So every Jaguars and Rams player prop and Jaguars ML was skipped with no message (the "if not v: continue" path). Other code already knew these aliases (engine/projection_guard.py, models/real_kalshi.py, scripts/weekend_football_slate.py).
- Evidence (live public reads, 3:00 AM PT): of 30 open KXNFLGAME events, 26DEC14PITJAC (Monday night) and 26DEC20JACHOU did not match the ESPN 'pre' set in Codex Manager's new research/codex_manager/nfl_served_haircut/forward/capture_pool.py, so its pre-tip filter would drop the whole PIT@JAC game; LAR@SF players (event_id ..._LA_SF) would also miss in build_pool. After the fix: 0 of 30 unmatched.
- Impact: NFL pools from build_pool (served-haircut look, Codex Manager capture, dry runs) were missing 1-2 games per week with no warning. NFL props are still banned from live tickets until bundle B-1, so no placed ticket was affected.
- Fix (applied): ABBR in scripts/nfl_pool.py now {'WSH':'WAS','JAX':'JAC','LA':'LAR'} (one line plus comment). Model math unchanged.
- Test: tests/test_nfl_pool_team_alias_bug038.py: 4 fail at HEAD, 4 pass after. research/issues_bot/nfl_placeholder_audit tests: same 3 pre-existing failures before and after (they wait on R-12); test_score_look passes.
- Also checked, nothing new: leg_prob and chronos sidecars (idle overnight, normal), live_p publish, nfl inputs gate (snap coverage 0.99+, latest week 13), RotoWire "no starters" errors at 2-3 AM (expected, none published). Pending patches R-01, R-04, R-08, R-09, R-37, R-38, R-39, R-40, R-41 and R-42 all still pass git apply --check and have not landed.

## BUG-039: Dec 11 daily certified lists all empty; `--list legacy --sport X` crashed (KeyError 'legacy')

Found 2026-12-11 ~1:45 PM PT (Bugs), asked by Grok Bot before 4 PM PT puck drop.

Root cause, two parts:
1. **Empty certified Props 50 / All 100 (not a code bug — expired gate).** Every candidate that survives quote/model eligibility is rejected by `research/calibration_registry` with `registry_expired_or_evaluation_not_started`. Active registry `honest-selected-20261105-v3` is a zero-certificate release with `valid_until` 2026-11-07T00:00Z, so the certified lists have been empty every day since Nov 7 by design (Dec 8–10 certified files are all ~906 bytes). Read-only rebuild Dec 11: NBA props50 6 rejected / all100 10; NHL props50 24 / all100 40, all for that one reason. The "missing_candidate_pool" note was from an earlier render; the 1:41 PM render had 127 NBA / 178 NHL Dabble candidates. Not touched: publishing/extending a registry is a model-certification decision, not a bug fix.
2. **Code bug:** `daily_top50.py main` sent `--list legacy --sport X` into `per_sport`, which calls `top_lists.build(kind='legacy')` -> `LISTS['legacy']` KeyError. Fix: argparse usage error telling the caller to drop `--sport` (legacy is the all-sport Top 50).

Delivered instead: uncertified diagnostic lists via read-only `diagnostic_lists.py` (`data/lists/diagnostic/*_2026-12-11.*`): NBA all100 10, props50 6, alt50 50, unders 20; NHL all100 40, props50 24, alt50 0, unders 15. All labeled UNCERTIFIED.

Side notes: `diagnostic_lists.write` overwrites `summary_<date>.json` per sport run (only last sport listed). alt50 certified list empty because ladders were not re-verified within its 5-minute window (Kalshi live verify), upstream of this code; :8787 is down. NBA diag props list has Mitchell Robinson in SAS@BOS — roster/event mapping worth a check.

Test: tests/test_daily_top50_legacy_sport_bug039.py (2 pass). tests/test_daily_top50.py has 2 pre-existing failures (test_rules, test_freeze_versions_grade_and_page) unchanged by this fix.

## BUG-040: pp4 EV gate (d44d7fee0) read cal_use from raw pool legs, so every pp4 ticket was refused at accept, CBB calibrated legs included
- Date: 2026-12-11 3:05 PM PT. Flagged by Blindspots pass 148 (5584a3965); reproduced and fixed here.
- Evidence: research/live_snipe/dec11_hp/pp4.py line 275 '_cal=[c.get('cal_use') for c in sel]'. Legs in sel are raw fw_pool legs. Count of legs with cal_use set: dec11_hp/fw_pool.json 0/33, dec10_hp/fw_pool.json 0/509, dec09_hp/fw_pool.json 0/33. So every ticket would create an RFQ, pass the spend guard, then exit 22 'EV gate: leg without calibrated p'. The receipt's leg_fields() computes cal_use/cal_p/cal_applied via _merge_cal, but only into the logged dict, never back onto the leg.
- Root cause: the gate read the wrong object (pool leg instead of the calibrated fields). For CBB model legs, the calibrated value lives in cal_p with cal_applied True (reliability p_cal), not in cal_use. So even a correct-field read of cal_use alone would refuse CBB.
- Fix (prepared; placer file, Bet Placer applies): new research/live_snipe/dec11_hp/ev_gate_cal.py gate_cal_p(c) = _merge_cal cal_use, else cal_p only when cal_applied is True. It returns None for raw model p (NBA/NHL rerun pmf), market_fallback, live_ingame, values outside (0,1), and any value equal to the ask (cal_prob's missing-model fallback, Blindspots 146). Never raises. Patch: research/bugs/pp4_ev_gate_cal_use_bug040.patch (2 lines at line 275; git apply --check OK at f07151a8e; py_compile OK on a patched copy).
- Before/after (legs that can pass the gate): dec09_hp/fw_pool 0 -> 33 of 33 (all CBB model); dec10_hp/fw_pool 0 -> 5 of 509 (the 5 CBB; 504 NBA raw still refused); dec11_hp/fw_pool 0 -> 0 of 33.
- Important for tonight: today's fw_pool (2:11 PM build) is 33 NBA raw-model legs from SASBOS only; fwpool dropped every CBB leg on its own filters (veto/ask band/totals). NBA rerun p is uncalibrated, so the EV gate correctly refuses those legs even after this fix. A pp4 ticket can pass only if it is all calibrated (CBB model) legs. Whether Step A should accept raw NBA p is a policy call for Grok Bot / Bet Placer, not a bug.
- Test: tests/test_pp4_ev_gate_cal_bug040.py: 5 pass now, plus 1 xfail that becomes a pass once the patch is applied (checks pp4 calls gate_cal_p).

## BUG-041: leg_grades counted the ask fallback (p_cal == side_ask) as model data
- Date: 2026-12-11 9:05 PM PT. Flagged by Blindspots pass 149 (40bb47f9d); reproduced and fixed here.
- Evidence: Dec 11 leg_grades rows (18 tickets, 876 legs): 677 legs counted in n_legs_with_model_fields, but only 61 have a model_p (model_source != market_fallback). All 677 have p_cal exactly equal to side_ask. That is cal_prob's missing-model fallback, copied from the placement row's cal_p. So "model fields" and any p_cal-based calibration scored the market ask as a model prediction.
- Root cause: scripts/results_grading/append_leg_grades.py join_model copies p_cal/cal_p without checking it against side_ask. n_model and summarize() count any non-null p_cal.
- Fix (applied in repo, writer only; existing rows untouched): new helpers p_cal_is_ask and has_model_fields. On new rows, a p_cal that equals side_ask moves to its own field, p_cal_ask_fallback, and p_cal becomes None. n_legs_with_model_fields and the summary count no longer include the ask fallback. There is a new row field, n_legs_with_model_p (model_p present and not market_fallback). signature() only uses ticker/side/outcome, so this does not re-version old rows.
- Before/after on the Dec 11 rows: 677 -> 61 legs counted as model fields (61 = true model_p legs).
- Consumers: old rows (Dec 11 and earlier) still carry p_cal == ask. Strategy Lab / Model Researcher scripts reading p_cal from leg_grades should drop legs where p_cal == side_ask, or use has_model_fields. Upstream, the placement receipts still stamp cal_p = ask on fallback (Blindspots 146; ev_gate_cal already rejects it).
- Test: tests/test_append_leg_grades_ask_fallback_bug041.py (2 pass). test_append_leg_grades_ticket_won still passes.


## BUG-043: NBA pregame starters never captured for SA/GS/NO/NY/UTAH/WSH games (RotoWire vs ESPN abbreviations)
- Found Dec 11 (Data Guardian report: "no matched published pregame starters" on SAS@BOS night). recorder/sources.py nba_lineups compares RotoWire `lineup__abbr` (SAS, GSW, NOP, NYK, UTA, WAS) directly with events.away_abbr/home_abbr (ESPN: SA, GS, NO, NY, UTAH, WSH). Those games drop silently every day; on a slate of only such games capture raises.
- Fix (protected recorder code, so prepared not applied): research/bugs/rotowire_nba_abbr_bug043.patch adds ROTOWIRE_NBA_ABBR alias map and normalizes the parsed abbreviations. Test: tests/test_rotowire_nba_abbr_bug043.py with saved Dec 11 page fixture. Before: 0 starters for event 401909456 (SAS@BOS). After (patched copy): 10 starters, both teams. Release R-45. Handed to Grok Bot.

## BUG-044: NHL predictions canonical file overwritten after puck drop
- Dec 11 7:08 PM PT app v2-predict run rewrote data/predictions/nhl_2026-12-11.json (first puck 4:00 PM PT), replacing the 10:53 AM pregame file (preserved copy in backups/preserve/2026-12-11). models/v2/nhl/predict_daily.py writes unconditionally; NBA writer already carries/protects started games.
- Fix: new models/v2/nhl/started_guard.py (inert until wired) + prepared patch research/bugs/nhl_predict_started_guard_bug044.patch (2 lines in predict_daily.py, model code in use so not applied in place). After first puck with an existing canonical file, output goes to nhl_<day>_after_puck_HHMM.json. Test: tests/test_nhl_started_guard_bug044.py (4 pass). Release R-46. Takes effect on next subprocess run once applied (no app restart needed).

## BUG-042: app bulk tick stuck in gap_scan.close_details — Nov 25 index fix had been reverted, and the close path ran the Underdog raw_blob pass

Found 2026-12-11 (reported by Data Guardian / Issues 3:10 PM PT; fixed ~9:20 PM PT, Bugs).

Cause:
1. Commit 30294a0f9 (Nov 25 11:02, "daily best Dabble 16 slip") accidentally reverted 7e0b1d585: gap_scan.load went back to `line_snapshot WHERE event_id IN (...)`, which EXPLAIN shows as `SCAN line_snapshot` (46.8 GB snapshots.db), and back to a per-stamp `SCAN raw_blob` in _clean_underdog.
2. Even with that fix restored, load() still runs the once-per-process Underdog raw_blob scan + reparse (stack dump: >60 s inside _underdog_keep_from_body), plus Kalshi ladder and news reads. close_details only needs REFS (Pinnacle/FanDuel/Bovada) quotes, via index_refs. It ran once per uncached past event.
App pid 3582030 had read ~6.05 TB (rchar) by 9 PM PT.

Fix (on disk; takes effect only at the next app restart, which needs Blaine — not restarted):
- Restored the 7e0b1d585 league+event_id line_snapshot lookup and once-per-process Underdog blob fill.
- New gap_close.load_close_refs(event_id, start): reads only REFS rows from master.quotes (event_id index) and line_snapshot (league, event_id index); close_details now uses it.
Before/after: one event load did not finish in 240 s before; close_details over 151 real Dec 9–10 gap rows (14 events) now 1.85 s total, 151/151 captured. Equivalence: load_close_refs == index_refs(_latest(REFS rows)) on NHL 401892891 (90 keys).
Test: tests/test_gap_scan_line_snapshot_index_bug042.py (3 pass); tests/test_gap_scan.py 13 pass.
Patch copy: research/bugs/gap_scan_close_details_bug042.patch. Rollback: git checkout gap_scan.py and remove gap_close.py.
sqlite3.Row .get: models/nba_event_forecasts.py still lacks `event = dict(event)`; patch 657525c74 still applies cleanly = R-01, held.

## BUG-045: live tracker box-score post-check never evaluated NBA threes legs, and never matched SAS/GSW/NYK/NOP/UTA/WAS (NBA) or NJ (NHL) games
- Date: 2026-12-15 ~9:10 PM PT (Bugs). Target: research/live_tracker/postcheck/stat_check.py (new Dec 15 8:49 PM PT, run by betting-streamlit/tracker_loop.sh before each publish).
- Symptom 1 (threes): ESPN NBA box scores write 3PT as made-attempted ('3-7'). stat_check.num() did float('3-7'), which fails, so stat_val returned None and every KXNBA3PT leg was skipped with no detail. compute.py num() already takes the made part (split('-')[0]).
- Symptom 2 (team codes): AB mapped ESPN codes to Kalshi codes (e.g. 'NJ':'NJD', 'SA':'SAS'), but find() applies it to the Kalshi code and compares with ESPN. So Kalshi NJ became NJD (ESPN says NJ), and Kalshi SAS/GSW/NYK/NOP/WAS/UTA were never mapped to ESPN SA/GS/NY/NO/WSH/UTAH. Every leg in those games was skipped silently.
- Evidence (read-only ESPN, Dec 15): SAS@CLE final and NYR@NJ final. Old code: KXNBA3PT SASSCASTLE 5+ NO, SASVWEMBANYAMA 4+ YES, KXNBAPTS SASVWEMBANYAMA 35+ NO, KXNHLAST NJLHUGHES 2+ NO all returned (None, ''). New code: Castle threes 3 vs 5+ (final) won; Wembanyama threes 2 vs 4+ (final) lost; Wembanyama points 39 vs 35+ (final) lost; Hughes assists 0 vs 2+ (final) won. Control DEN@POR (DeRozan points) evaluated the same before and after.
- Impact: a self-placed ticket with a threes leg, or any leg in those games, that was already lost on the box score stayed ALIVE until Kalshi settled it. That is the failure the post-check was added to stop. No open ticket tonight had such a decided leg when checked (~9:00 PM PT).
- Fix (applied in repo; the loop starts a new python process each minute, so no restart): num() takes the made part; AB now maps Kalshi to ESPN {'SAS':'SA','GSW':'GS','NYK':'NY','NOP':'NO','WAS':'WSH'}, plus NBA-only {'UTA':'UTAH'} (NHL Utah is UTA on both).
- Test: tests/test_postcheck_threes_bug045.py (6 pass; the threes and alias tests fail on the old code).
- Note: compute.py KMARKET still lacks KXNHLAST/KXNHLGOAL etc. for logged tickets; the post-check covers those series.

## BUG-046: Dec 15 restore left jsonl files cut mid-line; forward tracker log appends would glue onto the tail, and the CBB shadow capture / logger aborted on a bad line
- Date: 2026-12-15 ~9:10 PM PT (Bugs).
- Evidence: 12 uncompressed .jsonl files end without a newline, and every one has a size that is a multiple of 4096 bytes. 11 of them end in a truncated JSON line: research/forward_tracker/log.jsonl (100,888,576 B = 24,631 x 4096; line 140869 cut at `"leg":"KXNCAAM`), data/leg_prob_sidecar.jsonl, research/strategy_lab/chalk_capture/data/settled.jsonl, research/codex_manager/builds/2026-12-11_quant_eq_r2_capture/data/2026-12-14.jsonl, data/ops/scheduler_errors.jsonl, research/edge_scout/new_markets/tennis_heavyfav_legs.jsonl, data/_guardian_close_capture/{nba,ncaab}/2026-12-14.jsonl, research/live_game/capture/2026-12-14.jsonl and 2026-12-15.jsonl. The live_game files also have 3 corrupt lines in the middle of each file, with spliced records such as `{"schema":"liv{"schema":...`. research/cbb_track_2026-11-30/shadow/forecasts.jsonl was cut at line 18306 (saved as .truncated_20261215.bak plus truncated_tail_line18306.txt). Someone repaired it at ~8:55 PM PT by dropping that partial line, and the 8:56 PM PT run 2026-12-16T04 then wrote 71 forecasts with 0 bad lines.
- Failures seen: shadow/capture.log has 2 JSONDecodeError tracebacks at append_jsonl (8:53 and 8:54 PM PT). forward_tracker/cron_logger.log ends with logger.py cbb() JSONDecodeError. cron_grader.log ends mid-traceback.
- Code defect: ft_common.append_rows opens log.jsonl in append mode. With no trailing newline, the first new row is glued onto the truncated tail, so both become one unreadable line and read_jsonl drops it silently. shadow_capture.append_jsonl and logger cbb() call json.loads on every existing line, so one bad line stops the whole run.
- Fix (applied in repo):
  - ft_common.append_rows writes a newline first when the file ends mid-line, and says so on stderr.
  - shadow_capture.append_jsonl skips unreadable existing lines (dedupe only), reports them, and starts a new line after a truncated tail.
  - logger cbb() skips unreadable forecast lines and reports the count in skips.
  - No data file was edited. The truncated files stay as they are for their owners (Issues / Data Guardian) to repair or restore.
- Before/after: I ran `logger.py --dates 2026-12-15,2026-12-16 --out /workspace/bugs_dec15/ft/log_copy.jsonl` on a copy of the truncated log. It printed the mid-line warning, appended 790 CBB rows, and afterwards the only bad line was the old 140869; all 790 new rows parse. The real log.jsonl was not touched. That test run also wrote a heartbeat line to runs.jsonl, because logger always writes heartbeats there; I removed that one line right away.
- Test: tests/test_forward_tracker_truncated_tail_bug046.py (4 pass).
- Side note: the same logger run found no NBA or NHL prediction files for Dec 15 or Dec 16 in data/predictions (latest NBA Dec 13, latest NHL Dec 12), so forward logging is CBB-only until predictions resume. :8787 is down. This is ops, not a code defect.

- BUG-046 data repair (Dec 15 ~9:20 PM PT, Bugs, at Grok Bot's request): repaired 10 files in place with research/bugs/repair_bug046/repair_truncated_jsonl.py (same inode, aborts if the file changed mid-repair). Each file was backed up first to research/bugs/repair_bug046/backups/ (gitignored), and the isolated fragments are in *.isolated_lines.txt.
  - research/forward_tracker/log.jsonl: isolated line 140869, 141,665 valid rows kept.
  - data/leg_prob_sidecar.jsonl: isolated the truncated tail line 174016, 174,015 kept.
  - chalk_capture settled.jsonl: isolated 34947, 34,946 kept.
  - quant_eq_r2_capture 2026-12-14.jsonl: isolated 4346, 4,345 kept.
  - data/ops/scheduler_errors.jsonl: isolated 3405, 3,404 kept.
  - tennis_heavyfav_legs.jsonl: isolated 86, 85 kept.
  - guardian close nba and ncaab 2026-12-14: isolated line 8 in each, 7 kept each.
  - live_game 2026-12-14: isolated 7, 26, 28, 55 and kept the 3 valid spliced suffixes, so 51 -> 54 valid rows.
  - live_game 2026-12-15: isolated 17, 23, 29, 36 and kept the 4 valid spliced suffixes, so 53 -> 57. The capture loop kept appending afterwards (59 rows, 0 bad).
  - After the repair every file has 0 unreadable lines and ends with a newline. cbb shadow forecasts.jsonl had already been repaired by someone else and has 0 bad lines.

## BUG-047: live tracker booked the Dec 15 cash-outs as losses once the markets settled (day P&L shown -$83.85, real +$58.50)
- Date: 2026-12-16 ~12:05 AM PT (Bugs). Reported by Blindspots pass 154 (cb520bbc4) as a code defect in research/live_tracker/compute.py.
- Symptom: latest.json / last.json (23:57 PM PT) and the published tracker_data/live_tracker.json (11:23 PM PT) show U15_352PKOKQD, U15_EF3OT736F and U15_W2OOXWOEE as "lost" with pnl -$2.84, -$13.73 and -$64.64, stake 2.84 / 13.73 / 64.64 and contracts 28 / 63.82 / 192.88. Summary: kalshi_settled 5 lost, day_pnl -$83.85. Real result: sold early for +$11.16, +$18.18, +$31.80 (stake $0.9993, $1.4980, $4.6842); day +$58.50 with the two real losers (-$1.64, -$1.00).
- Root cause: closed_row() takes the Kalshi settlement record first. A YES position sold early is booked by Kalshi as NO contracts, so the settlement shows yes_count = no_count, revenue_dollars 0, and yes+no costs. The code used pnl = revenue - yes_cost - no_cost - fees and marked it lost. kalshi_settled() (the settled list and day P&L) used the same formula, so the day total was wrong too. Also, the `elif res in ('yes','no')` branch (market decided, settlement record not posted yet) ignored sell fills.
- Fix (PREPARED, NOT APPLIED): research/bugs/live_tracker_cashout_bug047.patch. compute.py holds the Live Tracker bot's uncommitted work (uncommitted since before this pass), so Bugs did not edit or commit it.
  - New cashout_settlement(sx): if min(yes_count, no_count) > 0, pnl = revenue + min(yes, no) - yes_cost - no_cost - fees.
  - closed_row: such a ticket is status "sold", keeps the buy stake and bought contracts, revenue = sell proceeds after sell fees, detail adds "market later settled YES/NO". Sold tickets whose market is decided but have no settlement record yet are "sold" too.
  - kalshi_settled: same tickets get cash-out pnl, buy stake all-in and proceeds from fills, sold_early true, won = pnl > 0.
  - day_pnl: a sold row already counted in today's settled list is not added again.
- Before/after (LT_OUT copies, Dec 15): day_pnl -83.85 -> +58.50; the three rows lost -> sold, pnl +11.16 / +18.18 / +31.80, stake 0.9993 / 1.4980 / 4.6842, contracts 14 / 31.91 / 96.44. Held losers VMKJSAQWU -1.64 and XBAD4OJFS -1.00 unchanged. Nov 28 (four older cash-outs, two of them settled NO): day_pnl -25,669.99 -> -30.46; sold_early rows match ledger close rows 120, 121, 122 and 125 (+0.88, -0.22, -1.40, +40.18).
- Test: tests/test_live_tracker_cashout_bug047.py (5 pass; applies the patch to a temp copy of compute.py). Old code on the same fixtures: lost, -2.84 / -13.73 / -64.64.
- Handoff: Live Tracker bot / Grok Bot apply with `git apply research/bugs/live_tracker_cashout_bug047.patch` (applies to the working-tree compute.py; re-check if compute.py changes). The loop starts a new python process each run, so no restart is needed. Research code only, not :8787.

## BUG-048: forward tracker results.jsonl lost its trailing newline in the Dec 15 restore; the next grader append would glue its first new row onto the last row
- Date: 2026-12-16 ~12:05 AM PT (Bugs). Follow-on to BUG-046, which repaired files cut mid-line but did not list this one.
- Evidence: research/forward_tracker/results.jsonl is 2,859,008 bytes (= 698 x 4096), ends with `...-08:00"}` and no newline. The last row is complete JSON and all 17,187 rows parse; HEAD's 7,258 lines are an exact prefix. mtime 8:32 PM PT (restore).
- Risk: grader.fetch_results appends with open(RES, 'a') and no newline guard. The first new row would be glued onto the last row, and C.read_jsonl skips the unreadable line, so the last cached result and the first new one are both lost (re-fetched later, but readers that call json.loads directly, e.g. edge_scout edge_lib and e1_score_copy, raise JSONDecodeError). The grader has not run since the restore (cron logs stop at 8:37 PM PT).
- Fix (applied in repo): grader.fetch_results writes a newline first when results.jsonl does not end with one, and says so on stderr. The data file was not edited.
- Test: tests/test_forward_tracker_results_newline_bug048.py (2 tests: the missing-newline test fails on the old grader, both pass after); BUG-046 tests still pass (4).

## BUG-049: risk scaleup_tracker counted cash-outs as $0-revenue misses (graded P&L -$49.10 and a false DE-SCALE flag)
- Date: 2026-12-16 ~12:05 AM PT (Bugs).
- Symptom: `scaleup_tracker.py --offline --no-legs --no-write` (cache pulled 12:04 AM PT Dec 16), since Dec 9: "graded all-in $49.10, revenue $0.00, P&L $-49.10", hits 0, "FLAGS: DE-SCALE: drawdown 39%".
- Root cause: revenue = settlement revenue_dollars and hit = revenue > 0. For the three Dec 15 cash-outs revenue_dollars is 0 because the sale is booked as NO contracts, so +$68.32 of sale proceeds was dropped and three combos that settled YES counted as misses.
- Fix (applied in repo): when min(yes_count, no_count) > 0, realized revenue = buy stake all-in + (revenue + min - yes_cost - no_cost - fees); hit = market_result == 'yes'. New field sold_early. Held tickets unchanged.
- Before/after: revenue $0.00 -> $68.32; P&L -$49.10 -> +$19.22; hits 0 -> 3; drawdown 39% -> 0%, DE-SCALE flag gone. Current tier still 0.
- Test: tests/test_scaleup_tracker_cashout_bug049.py (3 pass); tests/test_scaleup_tracker_leg_grades.py still passes.
- Note: scaleup_tracker_latest.json is still the Dec 11 12:08 PM PT output; it was not rewritten.

## Checked this pass, no defect found (Dec 16 ~12:05 AM PT)
- Results & Grading 36020b30d / 7127ac4d1: close rows 1310, 1315, 1316 carry the cash-out P&L (+11.1582, +18.1821, +31.7963). Settlement rows 1317-1319 have pnl 0 and cashed_out_before_settlement true. No double count and no loss booking. Leg_grades rows have null stake/pnl. The ledger cash checks match the API.
- idea_tree quick_checks.py dedupes leg_grades by settlement_ref_id (later versions win). Duplicate v2 rows 1313-1314 do not double count there.
- execution_audit.py (c04a2b761) change only fills in top-level quote fields. The untracked U15 tickets are not in CUMULATIVE.
- Dec 16 prep build_nba_nhl_legs.py: raw model p is labelled as such, missing asks are dropped, not filled with 0.
- Repaired jsonl files from BUG-046 still have 0 bad lines. scheduler_errors.jsonl has no entries after the restore (last lines are Dec 14 disk-full errors).
- Postcheck skips closed rows, so it does not touch the cash-out rows.

## Bugs pass Dec 16 2026 ~3:05 AM PT (HEAD ebfc8c8cc before this commit): no new code defect fixed
- R-47 / BUG-047: **landed in the working tree**. The Live Tracker bot applied research/bugs/live_tracker_cashout_bug047.patch to research/live_tracker/compute.py (file mtime 12:12 AM PT; research/live_tracker/IMPROVEMENTS.md "Dec 16 12:15 AM PT"). `git apply --reverse --check` passes on the working tree; `git apply --check` fails because it is already applied. HEAD's compute.py still lacks it, because compute.py is still uncommitted Live Tracker work. tests/test_live_tracker_cashout_bug047.py: 5 pass. latest.json is now the Dec 16 day (2:53 AM PT, 0 tickets).
- Checked, no defect:
  - quant_eq_r2 join_settlement.py (ab0ac575a): model_p_asof is side-relative (yes + no = 1 on 1,706 of 1,706 contract pairs), asks are side asks (yes+no median 1.01), no missing asks. `outcome` is the market result by design; the side-relative conversion is still listed as open work in that folder's STATUS.md before the first look. Nothing scored yet.
  - risk cluster_overlap.py (fb115e329): Dec 14 prints 1 ticket, Dec 15 prints 5 (U15_*), Dec 10 prints 6. Read-only run.
  - Nightly deep 2026-12-16 scripts: research diagnostics only; placed_reliability skips legs with missing p/ask/outcome instead of filling 0.
  - Cash-out pattern (yes_count = no_count) in other scorers: scripts/jsonl_vs_api_coverage.py is fill-based and books all 10 cash-outs correctly (Dec 15 +11.16 / +18.18 / +31.80). scaleup_tracker (BUG-049 fix) latest output at 12:22 AM PT shows revenue $68.32, P&L +$19.22. scripts/weekly_scorecard.py and research/kalshi_postmortem/history.py use revenue - yes cost - no cost, but they read old data/iteration settlement exports and are not on a live path.
  - Latent, no current impact: research/strategy_lab/exp157_floor_tier_score_v2_3.py join_rows takes payout from the settlement row, which is revenue 0 for a cashed-out ticket, so ev_realized = -1.0 for U15_EF3OT736F, U15_352PKOKQD and U15_W2OOXWOEE. All three are unscoreable (reconstructed legs have no model_p/side_ask), so no table uses them. Frozen Strategy Lab scorer; not edited. Strategy Lab should use the close-row proceeds if those tickets ever become scoreable.
  - Ledger model_floor: no ticket row or receipt stamps model_floor on a ticket with unpriced legs.
  - Forward tracker: results.jsonl now ends with a newline and has 0 bad lines (17,389 rows); log.jsonl has 0 bad lines.
  - Capture loops: no duplicate loops running. The quant_eq_r2 archiver's "archived 0" since ~11 PM PT Dec 15 is expected (no tips within 90 min overnight); its earlier JSONDecodeError lines are from the BUG-046 truncated file, which is repaired.
- Blindspots QA-2026-12-16-0153 items routed to Bugs:
  - SBR capture (exp270/exp280): still HTTP 200 with empty oddsTables. A fresh plain GET at ~3:00 AM PT gives regionCode "ca", countryCode "us", region California; the box egress geolocates to San Francisco, so this is California, not a non-US egress. Cookies region=nj / regionCode=nj did not change it. Capture/ops, frozen experiment scripts; not changed.
  - gap8 list: exp211_freeze_gap8.py selects only event == 'accept_fill'. Dec 10-15 tickets are logged as placed rows (Dec 11, Dec 12) or accept_fill_reconstructed (Dec 10, 14, 15), and the Dec 14/15 reconstructed legs carry model_p null and side_ask null, so even a corrected pool gives no gap8 legs for Dec 14/15. Side effect: while checking this I ran `exp211_freeze_gap8.py --slate 2026-12-15`, which wrote an empty research/strategy_lab/exp211_IDEA281_dec15_gap8_list.json (0 filled tickets). I moved it out right away to /workspace/bugs_dec16_0300/ so it cannot block a real freeze.

## Bugs pass Dec 16 2026 ~6 AM PT (HEAD 24b872821 before this commit): no new code defect fixed
- Code changed since ~3:00 AM PT: only research/strategy_lab/exp302_oos_pairs.py (untracked, 5:55 AM), grok rounds round_042..round_058 scripts, and web_scout scout367-372 (paper NFL research). No other .py/.sh outside data/ was committed or modified since 3 AM.
  - exp302_oos_pairs.py: read-only availability check. Run at ~6:00 AM PT: 1 UTC day scanned (the 3 Dec 16 snapshots), 0 days with KXNHLPTS and KXNHLAST, gate REFUSED. Its SHA256 matches exp302_SHA256.txt. Paper only; no defect.
  - grok rounds 055 t3_real.py and 056 t2_t3.py read data/real_kalshi_combos.jsonl. Both treat cash-outs as sold, using the close-row pnl (sold_profit 6 before Dec 15, plus the 3 Dec 15 cash-outs at +18.18 / +11.16 / +31.80). No misread of close, settlement or accept_fill_reconstructed rows. The other round scripts are paper simulations. All compile.
- scripts/daily_model_reliability_20261115.py uncommitted change (mtime Dec 15 8:27 PM PT, restore time): adds require_seal_safe_sources(), which raises RuntimeError in load() and main(), so the monitor exits 1 with "Reliability monitor disabled...". This is a deliberate fail-closed guard, not a silent failure: the daily pipeline and daily_grading_run.sh record the non-zero rc per stage and continue. Not a defect. Left untouched (not our work).
- BUG-047 / R-47 (Blindspots 158-160, QA-0550 open item "BUG-047 on the regenerated last.json"):
  - The R-47 fix is still applied: `git apply --reverse --check research/bugs/live_tracker_cashout_bug047.patch` passes on the working-tree compute.py (mtime 12:12 AM PT). tests/test_live_tracker_cashout_bug047.py + BUG-049 tests: 8 pass.
  - compute.py is still NOT committed (` M`, +260/-19 vs HEAD ddb9107fb). It is Live Tracker work, so Bugs did not commit it.
  - last.json is still the Dec 15 11:57 PM PT snapshot (day_pnl -83.85, the three cash-outs "lost"). compute.py does not write last.json. The README says the Page routine copies latest.json to last.json after each run, and that routine has not written since 11:57 PM Dec 15. It is a stale copy, not tracker output.
  - The tracker itself is regenerating: latest.json at 5:55 AM PT Dec 16 (0 tickets today, day_pnl 0), history snapshots every ~9 min, and the published betting-streamlit tracker_data/live_tracker.json is Dec 16 5:18 AM PT.
  - Verification: re-ran `LT_OUT=/workspace/bugs_dec16_0600/lt python3 research/live_tracker/compute.py --date 2026-12-15` with the current working-tree code. day_pnl +58.50, kalshi_sold_n 3; U15_352PKOKQD / EF3OT736F / W2OOXWOEE "sold" +11.16 / +18.18 / +31.80; VMKJSAQWU -1.64 and XBAD4OJFS -1.00 unchanged. BUG-047 fix confirmed on the Dec 15 records.
- "won-flag convention" open item: the ledger is inconsistent. Close rows 120 and 125 (Nov 28) have won False with pnl +0.88 / +40.18; backfilled close rows 219, 543, 558, 567 have won True. Settlement rows after older cash-outs have won False; the Dec 15 ones (1317-1319) have won True. Not a live code defect right now: execution_audit.py derives P&L from settlement won, but all 11 cash-out placement rows have posted_mult None, so it lists them as ungradable and leaves them out of P&L. exp67 excludes closed_early tickets. jsonl_vs_api_coverage.py is fill-based (won = pnl > 0). Live tracker uses the R-47 cash-out logic. Round 055/056 use close-row pnl. No fix made; scorers that count wins should use pnl or exclude close rows.
- Receipts: data/real_kalshi_combos.jsonl unchanged since 11:49 PM PT Dec 15 (1,324 rows, 0 bad lines). No leg has model_floor set while its model p is missing.
- Capture loops: no duplicate loops (each capture/loop process appears once; the two capture_game_lines loops use different DBs/sports).
- Blindspots 159: NHL PTS+AST forward capture missing. This is a capture/ops item for Codex Manager and Issues; no code defect routed to Bugs. Blindspots 160: fee round-up understates cost, routed to Strategy Lab and Bet Placer; tennis leak check passed. QA-0550: ops items (recorder, :8787), none for Bugs.

## BUG-050 / CoS-034: Dabble nightly grader rc=1, unknown market 'shots' (Dec 16 2026 ~9:05 AM PT)
- Cause: Dec 11 slips 1142_A/1142_B use the stat schema with Dabble feed keys `shots` (NHL shots on goal) and `three-made`; norm_market raised ValueError and aborted the run. `assists_points`/`assists_rebounds` silently mapped to assists/rebounds.
- Fix: research/bugs/dabble_shots_market_cos034.patch (applied to working tree common.py, +8 alias lines; common.py was clean vs HEAD). Sidecar research/bugs/cos034_dabble/nightly_dabble_grade_cos034.py (scratch evidence cache). Test tests/test_dabble_shots_market_cos034.py: 4 fail before, 7 pass after.
- Regrade: A 10/16, B 8/16, 1059 7/16 (Byfield unresolved, did not play). Output under research/bugs/cos034_dabble/. See NOTE.md there.

## Bugs pass Dec 16 2026 ~9:15 AM PT (HEAD fd60d1958 before this commit): no new code defect fixed by this pass; CoS-034 verified (fixed by the parallel Bugs run, 9a00bc119 / fd60d1958)
- CoS-034 / BUG-050 (Dabble nightly grader rc=1, unknown market 'shots'): a parallel Bugs run worked on this from ~8:55 AM PT and committed it (9a00bc119 at 9:04 AM PT: patch, sidecar, test, regrade, NOTE; fd60d1958 at 9:05 AM PT: research/dabble_tracking/common.py +8 alias lines, "Grok Bot approved local commit"). This pass did not redo or recommit it. Independent checks:
  - Cause confirmed. The crash is not on 2026-12-11_dabble16_1059 (that slip graded 6/16, 3 unresolved). It is on the next file, slips/2026-12-11_dabble16_1142_A.json. 1142_A/B use the stat schema, so the grader builds 'PROP:player_' + stat. Feed keys: 'shots' (22 NHL legs, every one with stat_label "shots on goal"; picks_log has only shots_on_goal), 'three-made' (2 NBA legs), 'assists_points', 'assists_rebounds'. With HEAD common.py: 'shots' and 'three-made' raise ValueError; 'assists_points' -> assists and 'assists_rebounds' -> rebounds (wrong single stat). No other slip market fails to normalize.
  - Mapping is safe: shots -> shots_on_goal is graded from ESPN column S (shotsTotal). The column labelled SOG is shootoutGoals (0 for skaters). three-made -> threes; assists_points -> points_assists; assists_rebounds -> rebounds_assists.
  - Before/after: the Dec 16 7:43 AM PT nightly run crashed (rc=1) after printing 1059. With the fix, the nightly grader (scripts/daily_dabble_20261115.py, same args, output to /workspace/bugs_dec16_0900/) runs rc=0: 1142_A 9/16 L (5 L, 2 unresolved), 1142_B 4/16 L (8 L, 4 unresolved). The unresolved legs are all LA@SJ 401892908, whose final box is not in the grader cache. The parallel run's sidecar supplied that saved ESPN box: 1142_A 10/16, 1142_B 8/16, 1059 7/16 (Byfield unresolved). I checked every 1142 leg against the ESPN boxes (shots, threes, points+assists 16, rebounds+assists 8, and the LA@SJ box fetched read-only from ESPN): all correct. Compared with the Dec 11 output, 53 legs went from unresolved to decided (31 win, 22 loss) because boxes landed later. No already-decided leg changed.
  - tests/test_dabble_shots_market_cos034.py: 7 passed (run twice).
  - Grader writes: the nightly grader writes its ledger/summary to --output-dir (nightly uses data/iteration/dabble_<run date>, which does not exist for Dec 16 because of the crash). It also fills its evidence cache data/iteration/dabble_2026-11-15/evidence (adds final boxes, updates manifest.json). That is its own cache, not a protected DB, and not research/dabble_tracking (the nightly grader reads slips/ there and does not write it). research/dabble_tracking/results_ledger.csv is written by the live tracker, not by this grader.
- Code changed since 6 AM PT:
  - research/ncaab/capture/build_event_map.py (3794dc872, accent folding): only 2 schedule names change key ('San José State', 'San José State Spartans'). event_game_map before/after: exactly the 4 SJSU events went from unmapped to mapped, each to the right opponent and date (SEA, LBSU, SUU, STAN). 26DEC19GASOARST changed only start_utc (schedule data). No mapped event's home/away disagrees with games.parquet. No wrong-game mapping.
  - research/calibration/calib_kalshi_2026-12-16.py: the "model" column uses p_cal when present, else raw model_p. 30d: 1,158 legs have p_cal and 1,003 of those differ from model_p; 1,694 legs fall back to raw. The mean is 83.8% mixed vs 82.0% p_cal-only. It is labelled "model", so it is not presented as calibrated, but it is a mixed figure. Report script only; left for Results & Grading. Cash-outs: Dec 15 realized +58.50 and 7d +19.22 are correct. The 30d realized -$206.27 leaves out 7 older cash-outs (Nov 22 and Nov 28; close-row pnl sums to +$75.39) whose settlement rows have pnl 0 and no cashed_out_before_settlement flag. Corrected 30d is about -$130.88. The report already flags this caveat ("moderate" confidence). Booked as $0, not as losses.
  - calib_picklog_2026-12-16.py: uses raw model_prob. In the 30d window cal_p equals model_prob on all 25,243 rows, so there is no mix-up.
  - research/bankroll_scaling/dec16_9090 funnel.py / raw_match.py: funnel counts only. A missing ask becomes 0, which only excludes the side from ask>=0.90. raw_match uses the raw pmf, as labelled. Spot-checked 425 matched legs: names agree (the 22 flagged differ only by Jr./III suffixes). No defect.
  - research/live_game/ncaab_forward/* and forward/ladder_2026-12-15/*: paper only. The two games with two candidate Kalshi codes (SELAHAW, MURRSCU, Dec 12 vs Dec 13) resolve to the one code that has markets. Team sides come from ESPN abbreviations/names, not code order. new_games_only.py has an empty date loop (no-op, harmless). join_ladder mapping.json is valid again (44 entries, 8:05 AM PT), but it is still written non-atomically (live_game note).
  - round_059 scripts and web_scout 373-378: paper research, compile, no defect found.
- Receipts: data/real_kalshi_combos.jsonl 1,324 rows, 0 bad lines, no rows stamped Dec 16. No row has model_floor set while a leg lacks a model p.
- Capture loops (ps only): no duplicates. Each capture/loop appears once; the two capture_game_lines loops use different DBs/sports. recorder.run, kalshi_refresh_loop and watchdog running since 7:34 AM PT; not touched. Note: processes started at 8:55 AM PT were running `PRAGMA quick_check` on data/snapshots.db read-only. That is not this pass, and this pass did not open snapshots.db.
- R-47 / BUG-047: still applied in working-tree compute.py (reverse check passes) and still uncommitted (` M`, last commit ddb9107fb). Live Tracker work, not committed by Bugs. Coaching repeat miss #3 is still open.

## BUG-051: NHL predictions keyed by name merge the two Vancouver Elias Petterssons; #40 (F, 8480012) is priced off D #25 (8483678)
- Date: 2026-12-16 ~12:00 PM PT (Bugs). Routed by Blindspots pass 166 (dfc42503c, research/blindspots/2026-12-16_nhl-elias-pettersson-name-collision.md).
- Reproduced: data/predictions/nhl_2026-12-16.json (generated 7:36 AM PT) `players['elias pettersson']` has athlete_id 8480012, points mean 0.1564, pmf[0] 0.8552, SOG mean 0.851. NHL API season stats: F #40 8480012 has 25 points in 26 GP (0.96/game); D #25 8483678 has 5 points in 35 GP (0.143/game). The Dec 16 prep mirror run (9:18 AM PT) has the same entry.
- Generator: models/v2/nhl/predict_daily.py (the standalone run named in the prep drafts' model_src). Features are built per playerId, so each skater's distribution is computed correctly. The defect is in the output assembly, line 73: `normalized=norm_name(r['display']); entry=out.setdefault(normalized, dict(..., athlete_id=str(r['pid']), ...))`. The roster loop goes through forwards and then defensemen, so the forward creates the entry and stamps 8480012. The defenseman, processed later, finds the same key and overwrites `markets` with his own distributions. Result: the forward's id with the defenseman's numbers.
- Downstream joins are also by name and drop the jersey: quote_time_log/snapshot_quote_log.py builds its index from `norm_name(display)` and strips "(#40)" from the Kalshi title. research/prep/2026-12-16/build_nba_nhl_legs.py does the same. models/v2/runtime.py looks players up by norm_name. So KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-* gets the merged entry.
- Not new: every NHL prediction file in which VAN played, from Oct 22 through Dec 16, has this entry with a defenseman-level points mean (0.10-0.23).
- League-wide: all 32 current NHL rosters (727 skaters, NHL API) were checked, plus the latest cached roster per team in data/raw/nhl_v2/rosters. The only full-name duplicate among skaters is the VAN Elias Pettersson pair. Sebastian Aho appears only once (CAR F 8478427); there is no NYI Aho on the current roster. Last-name-only pairs (e.g. the two BOS Lindholms) have different first names, so the full-name key keeps them apart. No athlete_id appears twice in any file, and no name maps to more than one athlete_id across files.
- Exposure:
  - Placed tickets: none. data/real_kalshi_combos.jsonl has 1,324 rows and 0 "EPETTERSSON" tickers. Its 47 "elias pettersson" mentions are all inside injury-report snapshots.
  - Today's candidates: the leg is still there. research/slate_planner/2026-12-16_leg_pool.csv (10:50 AM PT) row 56 has KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1 NO at cal 0.8435 vs ask 0.48. research/prep/2026-12-16/candidate_pool_combined_draft.json and nba_nhl_legs_draft.json have the #40 1+/2+/3+ NO legs (1+ NO model_p 0.8552). No Dabble slip from Dec 10-16 mentions Pettersson. Until a fix lands, exclude VAN Pettersson points/SOG legs (Blindspots asked Bet Placer to do this).
- Deliverables (committed; nothing applied to models or the planner):
  - Checker: research/bugs/check_nhl_name_collision_bug051.py. Read-only. It uses cached rosters and cached box scores (data/raw/nhl_box) from before the slate date. It flags name collisions, collisions where the distribution is closer to the other same-name skater, duplicate or missing athlete_id, and NHL legs whose ticker jersey belongs to a different same-name skater than the one the distribution matches. It understands the patched output format. `--all`: 24 of 52 files flagged, exactly the files where VAN played and the Pettersson entry exists; Oct 22 is flagged as a collision only, because there were too few games by then to compare rates. Today it flags the pool leg and the six prep-draft legs. No other player is flagged.
  - Test: tests/test_nhl_name_collision_bug051.py, 9 passed.
  - R-49, generator fix (prepared, NOT applied): research/bugs/nhl_predict_name_collision_bug051.patch. When a normalized name belongs to 2+ skaters on the slate rosters, the shared key becomes a marker with no markets, so every name-keyed consumer treats it as unmodeled (fails closed). Each skater's own distribution is written under "<name>#<athlete_id>", with sweater_number and position added. Names that are not shared are unchanged. The feature frame is untouched. The patch applies cleanly to the current file and together with R-46 in either order.
    - Sandbox copy under /workspace/bugs_1216/sim (writes only inside the sandbox). The baseline run reproduced the canonical Dec 16 file exactly (0 of 184 players differ). With the patch, Dec 16 gives: "elias pettersson" marker with no markets; #8480012 (jersey 40, C) points mean 0.747, SOG 1.481; #8483678 (jersey 25, D) points 0.156, SOG 0.851, the same as the old merged entry. Dec 12 gives #40 points 0.809 and #25 points 0.115. Dec 11 and Dec 17 (VAN not playing) are identical to baseline, 0 differing keys. The checker passes on the patched outputs.
    - Limit: failing closed means neither Pettersson gets priced until consumers join on athlete_id/jersey (ticker suffix) and read the "<name>#<id>" entries. Pricing them correctly needs that follow-up in the quote-log join, the prep builder and runtime.
  - R-50, planner guard (prepared, NOT applied): research/bugs/slate_planner_nhl_name_collision_guard_bug051.patch. It drops NHL legs whose normalized player name is shared by 2+ rostered skaters, in both build_listed_pool and the pre-list NHL section, and counts them in meta `excluded_nhl_name_collision`. A guard on the ticker jersey against the stamped athlete_id would NOT catch this bug, because the stamped id 8480012 is #40 and matches the ticker.
    - Sandbox planner runs for Dec 16 (latest snapshot 11:42 AM PT): the pool goes from 67 to 66 rows, and the only removed row is VANEPETTERSSON40-1 NO. Cell pools go from 1,385 to 1,370 rows (that leg in 15 cells). The uncalibrated file is unchanged. meta shows excluded_nhl_name_collision 6.
  - Who applies: the Grok Bot agent. predict_daily.py is the NHL model generator in use. scripts/slate_planner.py belongs to the Slate Planner and was changed today (CoS-037). Apply R-50 if legs should be excluded before the generator fix lands. Applying R-49 changes only future runs; the existing Dec 16 file stays as it is.

## Checked this pass, no defect found (Dec 16 ~12:00 PM PT)
- CoS-037 slate planner change (f501a689a, scripts/slate_planner.py): before it, the pool had 409 rows (343 NCAAB UNCALIBRATED_paper_model + 66 NHL family_table_shrink). After it, the pool has 66 NHL rows, all calibrated, minimum model_p_cal 0.8037, tiers A85 51 / B80 15. The uncalibrated file has 343 NCAAB rows, all with blank model_p_cal and tier *-paper-UNCALIBRATED. No calibrated leg was dropped or relabelled: every row removed from the pool was UNCALIBRATED. is_calibrated requires a non-blank model_p_cal and a cal_status without UNCALIBRATED, and calibrated_p never falls back to raw. Cell pools filter with is_calibrated. Consumers read the exact file name <date>_leg_pool.csv (scripts/leg_provenance_check.py, research/availability/auto_pass.py), so none picks up the *_uncalibrated.csv file. A sandbox rerun now gives 67 calibrated rows and 344 uncalibrated rows, because of the newer 11:42 AM PT quote snapshot. The Pettersson leg is a separate issue (BUG-051), not a CoS-037 defect.
- Code changed since 9:08 AM PT: the Dabble builders in research/dabble_tracking/builders/2026-12-16_dabble (c1d946697) are one-off paper scripts. The Dec 11 grades written into the slips match the ledger: 1059 is 7-8 with 1 unresolved, 1142_A is 10-6, 1142_B is 8-8. research/market_scout/h10b_forward_score.py and scout #379-384 are paper research. Later commits (bef2a68e9 NCAAB map, 110f29b51 Blindspots QA, 3e8b90044 scout) change no pipeline code.
- Uncommitted working-tree code not touched: scripts/daily_model_reliability_20261115.py adds a fail-closed seal guard (intentional), and research/ops/share_package.py adds one makedirs line.
- Receipts: data/real_kalshi_combos.jsonl still has 1,324 rows, 0 bad lines, mtime Dec 15 11:49 PM PT. No rows stamped Dec 16. No row has model_floor set while a leg lacks a model p.
- Processes (ps only): no duplicate capture loops. The two capture_game_lines loops use different DBs/sports. app.py, recorder.run, kalshi_refresh_loop and research/ops/watchdog.py have been running since 7:34 AM PT and were not touched. stall_watchdog and forever2 are not running, same as earlier passes. :8787 returned 200 in 4.3 s at about 11:52 AM PT. Blindspots QA-1148 had reported it timing out.

- Dec 16 ~12:10 PM PT: R-50 (BUG-051 planner guard) applied to scripts/slate_planner.py and committed locally per Grok Bot. Base vs patched planner on the same 11:42 AM PT snapshot (scratch outputs /workspace/bugs_1216/r50): pool 67 -> 66 rows, only KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1 NO removed; cell pools 1,385 -> 1,370, all 15 removed lines are that leg; meta excluded_nhl_name_collision 6. Canonical research/slate_planner/2026-12-16_leg_pool.csv not rewritten by Bugs (Slate Planner's output). R-49 stays prepared, not applied. Rollback: git apply -R research/bugs/slate_planner_nhl_name_collision_guard_bug051.patch.

## BUG-052: BUG-051 follow-up (Blindspots pass 167): planner NHL name-collision guard failed open; Leg Provenance Checker had no collision check (Dec 16 2026 ~3:05 PM PT)
- Routed by Blindspots pass 167 (8b81db03e, research/blindspots/2026-12-16_bug051-residual-unguarded-consumers.md): "residual unguarded consumers + fail-open guard".
- Fail-open confirmed. `nhl_duplicate_names()` in scripts/slate_planner.py returned {} when no roster file was readable, and neither call site recorded that. Reproduction: sandbox repo copy /workspace/bugs_1216_1500/failrepo with data/raw/nhl_v2/rosters empty, Dec 16, latest quote snapshot. The pre-fix planner wrote 68 NHL rows including KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1 NO, and meta had no guard field. With only the VAN rosters removed (269 other roster files present) the result was the same: 68 NHL rows, Pettersson #40 included. The pre-list `build_pool` path behaved the same way (102 NHL rows, 1 Pettersson).
- Fix (applied, committed 06b6f91c8): new `nhl_collision_guard_state(date)` returns ACTIVE only if at least one roster was read and every team in nhl_<date>.json has a readable roster. New `nhl_collision_blocked(date, name, meta)` is used by both pool builders. It drops the shared-name legs as before. When the guard is INACTIVE it drops every NHL leg, sets meta `nhl_collision_guard` = "INACTIVE: <reason>", counts `excluded_nhl_collision_guard_inactive`, and adds a note. When ACTIVE, meta records "ACTIVE: ...".
  - After, empty roster cache: 750 NBA rows, 0 NHL, meta "INACTIVE: no readable NHL roster cache", excluded_nhl_collision_guard_inactive 502. After, VAN rosters missing: 0 NHL, "INACTIVE: no readable roster for slate teams VAN".
  - Real roster cache: patched vs pre-fix planner output is byte-identical (pool 817 rows = 750 NBA + 67 NHL, uncalibrated 353, cell pools 18,815). meta "ACTIVE: 32 team rosters read; all 8 slate teams covered", excluded_nhl_name_collision 6. 0 Pettersson rows.
  - Test: tests/test_slate_planner_nhl_guard_failclosed_bug052.py. 6 fail on the pre-fix planner, 6 pass after. tests/test_nhl_name_collision_bug051.py (9) and tests/test_slate_planner_nba_windows.py still pass.
  - Rollback: `git revert 06b6f91c8` (or restore scripts/slate_planner.py from 96c3966f7). Note: `git apply -R` of the R-50 patch no longer reverses cleanly, because BUG-052 rewrote the two call sites. R-50 itself is still in place.
- Residual consumers of name-keyed NHL predictions, checked:
  - research/model_continuous/quote_time_log/snapshot_quote_log.py (joins by name, line ~342). Confirmed unguarded. Today's snapshots, including snap_20261216T2230Z (2:40 PM PT), log the six VANEPETTERSSON40 rows with model_status ok; the 1+ NO side has model_p 0.8552. This is the source of the planner's NHL model_p, and the planner guard filters it. quote_time_log/score_quote_log.py and research/nightly_deep_2026-12-04/score_snapshots.py score these rows (paper scoring only). Prepared, NOT applied: R-51.
  - models/v2/runtime.py (p_over / mean / probabilities look up by norm_name). Confirmed: `p_over('nhl','2026-12-16','Elias Pettersson','player_points',0.5)` = 0.1448, the D #25 distribution. app_picks.py (loaded by :8787) iterates `runtime.players()`, so it also shows the merged entry. Prepared, NOT applied: R-51 (runtime is model-serving code loaded by :8787). The patch does not cover the app_picks iteration over players.
  - scripts/leg_provenance_check.py does not read nhl_<date>.json. Blindspots said it does. It judges the p values carried on candidate legs, and it had no collision check. Before the fix, three prep-draft Pettersson legs given calibrated p_cal 0.86 were ALLOWED, along with 67 clean NHL legs from the 1500 pool. Fix (applied, 06b6f91c8): new shared helper scripts/nhl_name_collision.py (same roster rule as the planner, fails closed). NHL legs whose player name (from `player`, or parsed from the description) is shared by 2+ rostered skaters get reason UNMODELED / NHL_NAME_COLLISION. If the guard is INACTIVE, every NHL leg gets that reason. After the fix, the same synthetic input gives 67 allowed and the 3 Pettersson legs excluded. Replay of the w2 inputs (prep drafts + uncalibrated pool): the 3 Pettersson legs now carry NHL_NAME_COLLISION. Current dec16_bp/pool_live.json (383 legs) and the Dabble slip give the same allow/exclude lists as the pre-fix checker. Selftest 58/58. Test tests/test_nhl_name_collision_consumers_bug052.py: 7 pass; the provenance test fails on the pre-fix checker. The provenance checker gates placement (Bet Placer cites w5 on the D16 receipts). The change only adds exclusions, and the next run picks it up.
  - scripts/grade_plan.py does NOT read nhl_<date>.json (Blindspots said it does). It grades NHL legs from box scores by name (line ~50). If both Petterssons dress, it takes the first match in the box score, so a graded Pettersson leg could be scored against the other skater. No placed or Dabble leg involves Pettersson, so nothing is affected. Not changed; low priority, grading only.
  - research/dabble_tracking/builders/2026-12-16_dabble/select_new.py line 47 and research/prep/2026-12-16/build_nba_nhl_legs.py join by name and are unguarded. Both are dated one-off scripts for today's drafts. cands.json still has Pettersson points under at model_p 0.8552. Slip 2026-12-16_dabble16_1101 has no Pettersson leg. These are Dabble Picks / prep working files and were not modified. Future Dabble builders copied from select_new.py would inherit the gap. The provenance checker now catches it for Dabble slips too, since Dabble legs are checked by player name.
- Exposure today: the planner 1500 pool (2:53 PM PT), dec16_bp/pool_live.json, provenance w5 (383/383 allowed) and the placed D16_250 / D16_500 receipts have 0 Pettersson legs. Bet Placer's build_pool.py also drops any "pettersson" by name.

## Checked this pass, no defect found (Dec 16 ~3:05 PM PT)
- NBA forecast staleness (Slate Planner 1:45 PM note "NBA forecast still 7:36 AM PT"): data/predictions/nba_2026-12-16.json was regenerated at 2:45 PM PT (generated 22:45:08Z, injuries_asof 22:45:04Z). The 7:36 AM PT version is kept as nba_2026-12-16_0736.json and archive/nba_2026-12-16_1536.json. Between the two, 9 players changed distribution, all newly Out and zeroed: Derrick White, Stephen Curry, Tobi Lawal, PJ Washington, Tobias Harris, Luke Kornet, Nate Ament, Joan Beringer, Terrence Shannon Jr. 13 other status changes (Day-To-Day to Not listed and similar) left the pmf unchanged. So the 7:36 AM file was materially stale, but it was not used for tickets. research/slate_planner/2026-12-16_leg_pool_1500.csv (2:53 PM PT) has 771 NBA legs. All 771 raw model_p values match the 2:45 PM file's pmf, and 0 rows belong to players who are Out in that file. The placed D16_250 (3:02 PM PT) and D16_500 (3:04 PM PT) receipts name pred_source "nba_2026-12-16.json (2:45 PM PT ...) via slate_planner pool 2026-12-16_leg_pool_1500.csv". Every NBA leg's model_p matches the 2:45 PM file. No leg is on a player newly Out. Ops freshness only, already resolved by the 2:45 PM run. Not a code defect.
- Receipts: data/real_kalshi_combos.jsonl changed at 3:04 PM PT, from 1,324 to 1,326 rows, 0 bad lines. The new rows are D16_250 (67 legs, filled 274.9x, cost $2.46) and D16_500 (61 legs, filled 491.9x, cost $2.42). Both have model_floor = realized min p_cal (0.8896 and 0.829), model_floor_source realized_min, side_ask on every leg, p_cal on every leg, target_multiple and slate_date 2026-12-16. Both carry 1 NHL leg (Bunting, Granlund), neither Pettersson. Provenance w5: 383 candidates, 383 allowed, 0 Pettersson. Both receipts log ladder_override true: family joint EV at posted is 0.83 (D16_250) and 0.16 (D16_500). That is a logged Bet Placer ladder decision, not a logging defect; noted only.
- Code changed since ~11:50 AM PT: scripts/slate_planner.py (R-50, 96c3966f7) is covered above. The other committed code is scout/NCAAB research scripts. Uncommitted tracked code: research/live_tracker/compute.py (Live Tracker, R-47 landed, not committed), scripts/daily_model_reliability_20261115.py and research/ops/share_package.py, all other bots' work and not touched. New untracked code: research/live_snipe/dec16_bp/*.py (Bet Placer, in use for today's tickets). It reads the guarded 1500 pool and drops "pettersson" by name.
- Processes (ps only): no duplicate capture loops. The two capture_game_lines loops use different DBs/sports. :8787 returned 200 in 4.8 s at about 3:05 PM PT. Nothing was restarted.

## BUG-053: place_combo scored every Kalshi-series prop as a game line (cal_p = ask), and the Leg Provenance Checker read planner cal_status=family_table_shrink legs as raw (Dec 16 2026 ~3:15 PM PT)
- Reported by the Grok Bot agent from Bet Placer's ledger (research/bankroll_scaling/LEDGER.md, Dec 16 ~3:05 PM PT): (1) alt_ladder.cal_prob returned cal_p == ask on every pool leg, so place_combo's EV gate (>= 1.05) could not pass and the regular round R1-R7 was skipped; (2) provenance kalshi_w3 allowed 0 of 374 legs because the pool JSON had cal_status but no cal_source; Bet Placer tagged cal_source=cal_status and w4/w5 allowed all.
- Root cause 1: scripts/place_combo.py `enrich_cal_p` (HEAD line 554) passed `market` straight to `cal_prob`. engine/alt_ladder.py line 33 `family()` returns 'prop' only when the label starts with 'PROP' (pick_log labels are 'PROP:player_points'; tests/test_place_combo.py uses 'PROP:player_points'). Bet Placer's legs carry the Kalshi series ('KXNBAPTS', 'KXNBAREB', 'KXNBA3PT', 'KXNBAAST', 'KXNHLPTS'; build_pool.py sets market=ticker series). Those were scored as '<sport>|game', and every game cell in data/engine/alt_ladder_v1.json leg_prob has w=0, so cal_prob (alt_ladder.py line 54, `w <= 0: return ask`) returned the ask. The calibrator file is present and unchanged (last commit 80c0080bc, Dec 2); model_p was present on all legs. It is a label-vocabulary mismatch, not a missing calibrator or a raw/calibrated mixup. Known since at least Dec 11 (research/live_snipe/dec11_gb/build_dec11.py logged 'cal_p_as_wired' with the series vs 'cal_p_prop_family' with 'PROP').
- Root cause 2: scripts/leg_provenance_check.py `classify_p_cal` (HEAD lines 170-183) only accepted cal_source / cal_applied, and used cal_status only to mark UNCALIBRATED. scripts/slate_planner.py writes the calibrator name in `cal_status` ('family_table_shrink', the reliability_075_095 family shrink table) and has no cal_source column (planner pools Dec 3-16). Any copy of planner legs without a cal_source tag was read as raw while cal_blend_v1 is not live.
- Fix (applied, not a model/calibrator change): 
  - place_combo.py: new `alt_ladder_market(leg)` maps known prop series / stat words / ticker series to 'PROP:<label>', keeps PROP:* and game-line labels (ML/SPREAD/TOTAL, KX*GAME/SPREAD/TOTAL/TEAMTOTAL) as they are, and returns None for an unknown label. `enrich_cal_p` uses it; an unknown label with no stored alt_ladder cal_p is refused with "market not recognized as a prop or game line, not scored as the ask" instead of silently getting the ask. engine/alt_ladder.py and alt_ladder_v1.json are unchanged.
  - leg_provenance_check.py: cal_status 'family_table_shrink' (and no cal_source) counts as calibrated. UNCALIBRATED_* statuses, explicit cal_source='raw' and cal_applied=false still read as raw; legs with no cal_source and no planner status are unchanged.
- Before/after (today's inputs):
  - dec16_bp/pool_live.json, 383 legs: cal_p == ask on 383 before, 0 after.
  - D16_250 legs (67): alt-ladder EV at posted 1.0000 before, 1.0596 after; EV at the fill 0.8437 before (matches the receipt's alt_ladder_ev 0.8437), 0.8940 after.
  - D16_500 legs (61): EV at posted 1.0000 before, 0.8809 after; EV at the fill 0.7155 before (receipt 0.7155), 0.6303 after.
  - Unknown label 'KXMYSTERY': cal_p 0.86 (the ask) before; refused after.
  - Legacy labels (PROP:*, ML/SPREAD/TOTAL, KXNBATOTAL): 120 combinations compared, 0 differ.
  - Provenance, reconstructed w3 input (current pool minus cal_source): 0/383 allowed before, 383/383 after. Current pool (tagged): 383/383 before and after; allowlist equals w5. Planner 2026-12-16_leg_pool_1500.csv: 0/838 before, 838/838 after, 0 Pettersson. Planner 1500 uncalibrated file: 0/353 before and after. Scratch outputs: /workspace/bugs_1216/bug053/.
  - Note: the fix lets the gate judge real calibrated values. It does not make tickets pass: at the actual fills both ladder tickets stay below 1.05.
- Test: tests/test_bug053_cal_market_and_cal_status.py, 12 pass. On the HEAD snapshot (/workspace/bugs_1216/bug053/prefix) it fails at collection (helper missing); HEAD behaviour above shows the old results. tests/test_place_combo.py + test_alt_ladder.py + test_wave_f_provenance.py + test_nhl_name_collision_consumers_bug052.py: 77 pass together. leg_provenance_check --selftest 58/58.
- Residual, not changed: callers that pass the series straight to engine.alt_ladder.cal_prob (e.g. the 'as_wired' logging in older builders) still get the ask for props. Placed receipts and provenance wave files were not rewritten. research/live_snipe/dec16_bp/* is Bet Placer's and was not modified.
- Rollback: `git revert <BUG-053 commit>` or restore the two scripts from 69ca6a96e.

## BUG-054 (CoS-054, Dec 23 ~8:52 AM PT) — `settle_status.py` JSONL crash & `forward_tracker` unlocked appends
- Status: fixed and committed locally (`fdc0b84be`, not pushed).
- Findings: R&G had already quarantined the 4 truncated Dec 18 lines (`0871b477e`); `log.jsonl` (198,583 lines) and `results.jsonl` (28,643 lines) have 0 bad lines and `settle_status.py prewarm` exits 0.
- Cause: `settle_status.py` read via frozen `exp221_forward.log_rows()` (unguarded `json.loads`), and `forward_tracker` writers (`ft_common.append_rows`, `grader.py`, `logger.py`) used plain unlocked `'a'` appends.
- Fix: tolerant JSONL readers in `research/bugs/settle_status.py` (skip/warn malformed lines; verified rc=1 -> rc=0 on pre-repair backup copies); new `ft_common.append_jsonl_locked` (`fcntl.flock`, full-batch newline-safe write, `fsync`, truncate rollback on partial failure) wired into `append_rows`, `grader.py`, and `logger.py`. Frozen `exp221_forward.py` untouched.
- Tests: `tests/test_cos054_forward_tracker_jsonl.py` + existing suites: 32 passed.
- Rollback: `git revert fdc0b84be`.

## BUG-055 (CoS-039 / Blindspots QA-0750 #1 / Pass 172 & 173, Dec 23 ~8:55 AM PT) — Shared Kalshi pre-placement validator
- Status: fixed and committed locally (`732895e0a`, not pushed).
- Fix: new `scripts/kalshi_order_validator.py` (`KalshiOrderValidationError`) wired into `scripts/place_combo.py` (pre-API submission + skips quotes with fill/fair < 0.85) and `scripts/leg_provenance_check.py`.
  - Rejects legs missing `model_p`, `side_ask`, or `model_floor`.
  - Rejects excluded `KXNCAAMB*` legs (CoS-037).
  - Enforces standing 2-leg cap on uncertified/paper-only models (`cbb_track_travel_v1` etc.) unless explicit paper-cap waiver is passed.
  - Enforces fill/fair >= 0.85 and has no upper target-multiple cap (Pass 173).
- Pass 172 replay (read-only): 100% of over-cap tickets fail (48/48 Dec 3-16 `placed=true`, 52/52 including no `placed` flag, 57/57 Dec 2-16 `placed=true`).
- Note: one-off `research/live_snipe/dec16_live/place.py` left untouched; ad-hoc scripts calling Kalshi directly still bypass `place_combo.py` unless routed through the validator.
- Tests: `tests/test_kalshi_order_validator_cos039.py` + `place_combo`/BUG-053/NHL-collision: 96 passed; provenance tests: 15 passed; checker selftest: 58/58.
- Rollback: `git revert 732895e0a`.

## BUG-056 (CoS-048 / Blindspots QA-0750 #2, Dec 23 ~9:17 AM PT) — `append_leg_grades.py` timeouts, `opencode_cron.py` lock-held rc=2, `dabble_1q_capture.py` 403 loop
- Status: fixed and committed locally (`e3c3d4ed0`, not pushed). Note: running `opencode_cron.py` (pid 2475304) and `dabble_1q_capture.py --loop` (pid 3112790) still run old code until restarted; nothing was restarted.
- `scripts/results_grading/append_leg_grades.py`: 4-worker pool with shared `requests.Session`, 15s timeout, 5 RPS pacer + shared Retry-After 429 pause, 900s budget, settled-combo market cache, and `deferred_fetch_failed` deferral. Cold 480-ticket run: 7m20s -> ~4m50s (3m12s cached), 480/480 rows identical.
- `research/freebuff_runs/opencode_cron.py`: `game_lines_capture` rc=2 treated as clean skip (rc=0, `skipped-lock-held`) only when stderr confirms lock held AND `/proc/locks` shows a live `capture_game_lines.py --loop` (verified live on pid 3112787).
- `scripts/dabble_1q_capture.py`: confirmed 31 consecutive Cloudflare 403s in `data/logs/dabble_1q_capture.log` since Dec 19 (HTTP/2 403 Cloudflare block). Added 20m..6h exponential backoff, structured JSON status/alert logging, `data/nba_1q/capture_status.json`, `data/nba_1q/capture.pause` flag, and one-shot rc=3 on 403.
- Tests: `tests/test_cos048_timeouts_cron_dabble.py` (17 passed) + existing suites (17 passed).
- Rollback: `git revert e3c3d4ed0`.

## Audited, no code bug (Dec 23 ~8:51 AM PT) — NBA Specialist Dec 22 relay (`ask-jc2lul`)
- Clingan 10+ REB (Dec 17) & Doncic 8+ REB (Dec 18): no `>=` vs `>` bug. Kalshi settled on `expiration_value` 9 and 7 (`floor_strike` 9.5/7.5, inclusive N+), while ESPN box scores show 10 and 8. Across 509 settled prop legs, Kalshi matched `>=` 509/509 times. Our graders already use `>=`.
- Dec 21 Reaves mislabel: ad-hoc `/tmp/rg22/legs.py` used `yes_sub_title` ("Austin Reaves: 1+") without stat name, causing manual `LEDGER.md:2120` mislabel (corrected at line 2164; receipts and `leg_grades` are correct).

## BUG-057 (CoS-039 / Blindspots Pass 174 `8f93e6be6`, Dec 23 ~9:45 AM PT) — validator loopholes: live no-receipt/cash bypass, side_ask alias mismatch, out-of-range / below-floor values
- Status: fixed and committed locally (not pushed). Pass 174 finding 4 (0% live placer adoption; ad-hoc `/workspace/*` placers bypass `place_combo`) is not a code defect in these files and stays with Bet Placer / Chief of Staff.
- `scripts/place_combo.py`: `live=True` with `combo_row=None` / `cash_before=None` accepted (`PUT .../accept`) with no receipt schema check, no JSONL receipt and no cash floor (`require_cash=_pp_cash is not None`). Now a live call refuses `live_missing_combo_row` / `live_missing_cash_before` before any client call (cash on `combo_row.cash_before`/`balance_before` counts), live pregame gate runs with `require_cash=True`, and the receipt schema is validated before any RFQ/accept (after the existing ticker guard). Dry runs unchanged. Before: `decision='accepted', placed=True, writes=['PUT accept 200']`; after: `refuse`, `writes=[]`, mock client calls `[]`.
- side_ask aliases: `place_combo` `ASK_FIELDS` now `('side_ask', 'fill_ask', 'market_ask', 'ask', 'ask_now', 'live_ask', 'price', 'ask_at_place')`; legs carrying only `side_ask`/`ask_at_place` get an `ask` copy so `scripts/placer_gate.py` (unchanged) sees it. `research/live_snipe/preplacement_gate.py` `leg_side_ask` adds `ask_at_place`. Before: side_ask-only legs -> `missing_cal_p` / `per_leg_gate missing_ask`; after: `dry_run_accept`.
- `scripts/kalshi_order_validator.py`: rejects `model_p` or `side_ask` outside (0, 1) (`OUT_OF_RANGE_FIELD`) and `model_p < model_floor - 1e-9` (`MODEL_P_BELOW_FLOOR`, leg floor else ticket floor). Before: `model_p` 0.0/-0.5/1.5, `side_ask` 0.0, `model_p` 0.40 < floor 0.85 all `ok=True`; after: all refused; `model_p == model_floor` still passes.
- Tests: `tests/test_place_combo.py` + `tests/test_kalshi_order_validator_cos039.py` new Pass 174 cases; full related run (place_combo, validator, bug053, wave_f provenance, preplacement_gate) 218 passed; provenance selftest 58/58. Existing live `place_combo` tests now pass a receipt row + `cash_before`.
- Cash floor value: Pass 174 says $2.00, but `preplacement_gate.HARD_CASH_FLOOR` is $1.00 (warn below $3.00). Not changed here; flag for CoS/Bet Placer.

## BUG-058 (Grok Bot request, Dec 23 ~2:24 PM PT) — `place_combo` rejects Protected Picks `*PROT` legs with `missing_cal_p`; no owner-requested path; tests appended `KXMVE-TEST` rows to the real ledger
- Status: fixed and committed locally (not pushed). No bet placed, no Kalshi call, no model/calibrator/:8787 touched.
- Cause 1: `alt_ladder_market()` (BUG-053 map) only knew the plain prop series (`KXNBAPTS`, ...). `KXNBAPTSPROT` / `KXNBAREBPROT` / `KXNBAASTPROT` / `KXNBA3PTPROT` (and NFL `*PROT`) were unclassified, so `enrich_cal_p` returned no cal_p and the ticket failed `missing_cal_p`. Before: all `*PROT` -> None. After: `KXNBAPTSPROT` -> `PROP:KXNBAPTS` (cal_p 0.8104, same as `KXNBAPTS`, model_p 0.88 / ask 0.80); `KXNBA2DPROT` (no known underlying prop series) stays unclassified.
- Fix 1: `prot_underlying_series()` / `is_protected_pick_leg()`; `<SERIES>PROT` maps to `PROP:<SERIES>` when `<SERIES>` is a known prop series. PROT legs get `protected_picks: true`; a PROT leg with no sport infers nba/nhl/nfl from its series. Result (`to_dict`) and the appended receipt row carry `protected_picks: true`. No earlier `protected_picks` convention existed in `place_combo`, `preplacement_gate` or the receipts.
- Fix 2: `place_combo(..., owner_requested: bool = False)` plus a dry-run CLI `python3 -m scripts.place_combo --legs-json F [--owner-requested]` (never live; logs to a temp refusal ledger). With `owner_requested=True` only a `placer_gate` refusal whose failing legs are ALL `p_lt_ask_plus_fee_plus_margin` is relaxed (logged in notes and `owner_requested_relaxed_legs`; receipt row gets `owner_requested: true`). Still enforced: validator (required fields, ranges, `model_p >= model_floor`, `KXNCAAMB*`), preplacement_gate (incl. `unmodeled_prot_yes_filler`, cash floor), other placer_gate reasons (missing/invalid p or ask, safe same-game), NBA injury prechecks, ticket `quote_ev_below_min` 1.05, fill/fair >= 0.85, quote freshness / 40% posted / all-in floor, live `combo_row` + `cash_before`, receipt schema incl. `slate_date`.
- Added gate: `place_combo` had no leg injury-status or bid/ask-spread check. New `check_leg_status_and_spread()` refuses (on every call) legs whose `injury_status`/`injury_effective_status`/`player_status`/`availability_status` is Out/Doubtful/Questionable/GTD/Day-To-Day/etc., and legs whose side bid/ask spread is >= 10c. Legs without those fields are not judged.
- Cause 3: `test_live_accepts_only_with_mock_and_records_the_put` (and `live_place()` in `tests/test_kalshi_order_validator_cos039.py`) ran `live=True` with a `KXMVE-TEST` receipt row and no `combos_path`, so each passing run appended to `data/real_kalshi_combos.jsonl` (last write 2:20 PM PT today; 9 `KXMVE-TEST` rows present). Those rows were left in place (real ledger not edited).
- Fix 3: every live test call now passes `combos_path=tmp_path/...`; `append_combo_row` refuses to write the default real ledger when `PYTEST_CURRENT_TEST` is set; a module fixture asserts the real ledger's size/md5/KXMVE-TEST count is unchanged.
- Side effect found: the new CLI test first wrote 4 `ticket_id: cli` refusal rows to `research/bankroll_scaling/placer_refusals.jsonl` (untracked file); the CLI now logs to a temp ledger.
- Tests: related run 278 passed; provenance selftest 58/58. `tests/test_check_placers_use_gate.py::test_real_repo_nov30_is_grandfathered_and_check_passes` fails the same way on HEAD's `place_combo.py` (pre-existing, unrelated).
- Rollback: `git revert` the BUG-058 commit.

## BUG-059 (Grok Bot `ask-zjfahy`, Dec 23 ~3:02 PM PT) — owner-requested placements blocked by the 90-min forecast rule, quote EV >= 1.05 and fill/fair >= 0.85; $1.00 stakes refused at all-in $0.9998
- Status: fixed and committed locally (not pushed). No bet placed, no Kalshi call, no model/calibrator/:8787 touched. Default `owner_requested=False` behaviour unchanged except the $1.00 rounding tolerance below.
- 1. Forecast freshness (`owner_requested=True` only): `nba_forecast_older_than_90min_before_tip` is downgraded to a warning only when the forecast was fetched on the PT date of every NBA leg's tip, at/after 1:00 PM PT (e.g. the 2:45 PM PT refresh). Prior-day or pre-1:00 PM PT forecasts still refuse; a forecast fetched after tip still refuses; `owner_requested=False` keeps the 90-min rule strict. New helper `owner_same_day_post_cutoff_forecast()`; new `check_leg_prechecks(owner_same_day_forecast_ok=False)`.
- 2a. Quote EV (`owner_requested=True` only): `quote_ev_below_min` (cal EV >= 1.05) is dropped from the quote's reasons and logged (`owner_requested: true; quote_ev_below_min relaxed (cal_ev/quote_ev=...)`). `preplacement_gate`'s separate `cal_joint_not_above_price_paid` (cal EV > 1.00) is NOT relaxed. The BUG-058 test asserting owner_requested kept quote EV was updated to the new spec.
- 2b. fill/fair (`owner_requested=True` only): tiered floor via `owner_fill_fair_floor()`. Multiple = receipt `combo_row.target_multiple` when present, else posted multiplier 1/prod(leg side asks). < 100x -> >= 0.80; >= 100x -> >= 0.50. Applied to `fill_fair_below_min` and to `preplacement_gate`'s `fill_to_fair_below_floor` (same tier passed as `min_fill_to_fair`). Default stays >= 0.85. A caller-raised `min_fill_fair` above 0.85 is kept.
- 3. $1.00 rounding tolerance (all calls): `all_in_below_floor` now fires only when all-in < $0.99. When $0.99 <= all-in < $1.00, `all_in_tick_buffer_below_floor` is also not raised (the 5-tick buffer is always below the quote). Quotes with all-in >= $1.00 keep the tick-buffer rule unchanged (existing test: 1.0039 with buffer 0.9964 still refused). $0.9998 and $0.99 pass; $0.95 fails.
- Still enforced under `owner_requested=True`: injury status / spread < 10c (`check_leg_status_and_spread`), KXNCAAMB* ban, PROT calibration + `protected_picks`, live combo_row/cash_before, receipt schema incl. slate_date, cash floor, model_p/side_ask/model_floor ranges and floor, stale quote, 40% of posted, foreign RFQ.
- Tests: related run 290 passed; provenance selftest 58/58. `data/real_kalshi_combos.jsonl` md5 unchanged across the runs.
- Rollback: `git revert` the BUG-059 commit.
- BUG-059 addendum (Grok Bot `ask-c7sh4y`, Dec 23 ~3:06 PM PT): `owner_requested=True` also drops `preplacement_gate:cal_joint_not_above_price_paid` from the RFQ quote refusal reasons and logs `owner_requested: true; preplacement_gate cal_joint_not_above_price_paid relaxed (...)` in notes. `owner_requested=False` unchanged. All other preplacement RFQ reasons and safety gates still refuse. Tests: related run 292 passed; provenance selftest 58/58.

## BUG-060 (CoS-063, Dec 23 ~3:06 PM PT) — `models/nba_event_forecasts.py` `sqlite3.Row` `.get()` crash on `:8787` bulk tick
- Status: patch prepared and committed locally (`2ed4520b6`, not pushed; `models/nba_event_forecasts.py` untouched). Approved by Grok Bot to apply after Bet Placer finishes tonight's 6 tickets (and coordinate `:8787` restart with Issues).
- Cause: `app.lock_forecasts` (`app.py:816`) passes `sqlite3.Row` events to `nba_event_forecasts.lock_set`; `player_for_event` (line 32) and `participation_block` (line 93) call `event.get(...)`, raising `AttributeError` on every bulk tick since 1:34 PM PT.
- Patch: `research/bugs/nba_event_forecasts_sqlite_row_cos063.patch` (`git apply --check` passes).
- Tests: `tests/test_nba_event_forecasts_sqlite_row_cos063.py` (5 passed).
- Rollback once applied: `git apply -R research/bugs/nba_event_forecasts_sqlite_row_cos063.patch`.

### BUG-060 update (Dec 23 ~3:37 PM PT)
- Applied `research/bugs/nba_event_forecasts_sqlite_row_cos063.patch` to `models/nba_event_forecasts.py` in local commit `4fead0b00` (after Grok Bot cleared post-`91dcfbac4` apply). Tests: 5/5 CoS-063 + 24/24 BUG-036/registry identity passed; `py_compile` clean. `:8787` restart handed to Issues at priority. Rollback: `git revert 4fead0b00`.

## BUG-061 (Dec 23 ~3:36 PM PT) — `scripts/place_combo.py:1456` rejected Kalshi RFQ `/accept` HTTP 204 No Content
- Status: fixed and committed locally (`fed2e0c1a`, not pushed).
- Cause: Kalshi `PUT .../communications/rfqs/{rfq}/quotes/{qid}/accept` returns HTTP `204` on success, but `scripts/place_combo.py:1456` checked `if status not in (200, 201):`, returning `accept_failed` and skipping `append_combo_row` even when Kalshi accepted & filled the quote.
- Fix: accept `(200, 201, 204)` on line 1456 (`kq.py:21` normalizes empty 204 to `{}`; downstream code ignores `body`, so `{}` and `None` are both safe; all strict gates unchanged).
- Tests: 6 new regression cases in `tests/test_place_combo.py` (204 `{}` / 204 `None` / 200 / 201 / 400 / 500) -> 100/100 passed; `leg_provenance_check.py --selftest` 58/58 passed; `data/real_kalshi_combos.jsonl` md5 unchanged (`96c5304a6bb5783490642c217ae696c2`).
- Rollback: `git revert fed2e0c1a`.

### BUG-060 verified live (Dec 23 3:39 PM PT)
- Issues confirmed clean `:8787` restart on `4fead0b00` (`pid 2180875`, HTTP 200 in 4.25s, zero `'sqlite3.Row' object has no attribute 'get'` errors in `app.log` or `scheduler_errors.jsonl`).

## BUG-062 (Dec 25 12:18 AM PT) — `scripts/place_combo.py` `--best-effort-fill` flag for owner-requested steep maker haircuts
- Status: implemented and committed locally (`23b771fd4`, not pushed).
- Cause: Under `owner_requested=True`, `evaluate_quote` still blocked steep-haircut requested rungs (e.g. `D23L_500`, `D23L_1000`) on hardcoded `pct_of_posted_below_40`, forcing fallback accepts outside `place_combo.py`.
- Fix: Added `best_effort_fill: bool = False` / `--best-effort-fill` in `scripts/place_combo.py`. Relaxes `pct_of_posted_below_40` ONLY when both `owner_requested=True` and `best_effort_fill=True` (logged in notes). Stays 100% strict when `owner_requested=False` or `best_effort_fill=False`. Fill/fair floor and all safety/injury/spread/Protected Picks/ledger gates remain strict.
- Tests: `tests/test_place_combo.py` 107/107 passed (7 new cases); `tests/test_place_combo_bp59_logging.py` 6/6 passed; `leg_provenance_check.py --selftest` 58/58 passed; `data/real_kalshi_combos.jsonl` md5 unchanged.
- Rollback: `git revert 23b771fd4`.

## BUG-063 (CoS-070, Dec 25 12:20 AM PT) — `scripts/closed_loop_harness.py` Stage 3 ignored RETRACTED/SMOKE-ONLY and never retired removed entries
- Status: fixed and committed locally (`bfa1e4b90`, not pushed).
- Cause: `parse_findings()` ignored `RETRACTED`/`SMOKE-ONLY` stamps (`FBQ-402`, `FBQ-351`) and `stage3_ledger()` never retired entries removed/downgraded from `MASTER_FINDINGS.md` (`FBQ-335`, `FBQ-336`), leaving all 4 stuck as `UNWIRED | EDGE=Y`.
- Fix: Added `invalid_stamp()` in `parse_findings()` (handles case/markdown/hyphen/space/underscore forms; ignores mentions of other studies' retractions) and reconciliation in `stage3_ledger()` moving dropped `UNWIRED`/`SHADOW_PAPER` entries to `RETIRED` with cleared DF/EDGE flags (preserving `LIVE_DEPLOYED` and explicit `--set-stage`).
- Before/after (in-memory check on live files; live `state.json`/`PROMOTION_LEDGER.md` untouched until next `--mode run`): `FBQ-402`, `FBQ-351`, `FBQ-335`, `FBQ-336` all move `UNWIRED -> RETIRED` (UNWIRED 50->46, RETIRED 2->6).
- Tests: `tests/test_cos070_closed_loop_harness_stage3.py` 21/21 passed (14/21 fail on old code).
- Rollback: `git revert bfa1e4b90`.

## BUG-064 (CoS-066, Dec 25 12:21 AM PT) — NO-leg combo readers used YES-quote `ask_at_place` instead of `side_ask`
- Status: fixed and committed locally (`84038d859`, not pushed).
- Cause: `data/real_kalshi_combos.jsonl` is clean (`263/263` `side_ask == 1 - yes_bid_at_place`), while `ask_at_place` stores YES-quote convention on all legs. Three active readers preferred raw `ask_at_place` over `side_ask` on NO legs: `research/ncaab/cos065_ncaab_fattail_spec/run_analysis.py:592`, `diag_overlap.py:88`, and `research/model_researcher/hidden_lock_detector_2026-12-23/audit_hidden_locks.py:706`.
- Fix: Added canonical `leg_side_ask()` matching `fc_common.ask_of` (`side_ask` -> `1 - bid_at_place` / `1 - yes_bid_at_place` on NO legs -> `ask`/`live_ask`/`no_ask`; never raw `ask_at_place` on NO legs). Audited all other readers outside `results_grading/` and `calibration/`.
- Before/after on NCAAB unique legs (`cal_p >= 0.95`, n=46): mean ask `0.5378` / ROI `+58.67%` -> mean ask `0.9159` / ROI `-6.08%` (matches R&G audit `1022c26ef`).
- Tests: `tests/test_cos066_no_leg_side_ask_readers.py` 18/18 passed.
- Rollback: `git revert 84038d859`.

## BUG-065 (CoS-083a, Dec 25 5:02 PM PT) — Dabble Cloudflare HTTP 403 from hardcoded `User-Agent: Mozilla/5.0`
- Status: fixed and committed locally (`ae71ca6e9`, not pushed); live daemon restarted by Issues (`pid 2587388`, 196 rows captured live).
- Cause: `feeds/dabble_board.py:25` (imported by `scripts/dabble_1q_capture.py`) sent `User-Agent: Mozilla/5.0`, which Cloudflare rejects with HTTP 403 (per Dabble Picks `182a6d940`).
- Fix: switched UA to `curl/8.5.0`. Live check: `Mozilla/5.0` -> HTTP 403; updated helper -> HTTP 200 (13 competitions, 4 NBA fixtures).
- Tests: 45 passed. Rollback: `git revert ae71ca6e9`.

## BUG-066 (Blindspots Pass 178, Dec 25 5:02 PM PT) — `blind_recompute.py` false `PROMOTE_OK` on `brier_skill <= 0` & missing shared `DEPLOYABLE_FIX` gate
- Status: fixed and committed locally (`961903414`, not pushed).
- Cause: `research/freebuff_runs/blind_recompute.py` (which emits `frozen_evaluator.blind`'s `PROMOTE_OK`) only checked reproduction/n/split without checking `brier_skill_vs_market > 0`. Separately, `DEPLOYABLE_FIX` had no shared gate, allowing `FBQ-561/569/SLQ-061/FBQ-462/517` to stamp `True` despite losing to Kalshi mid on F3 or beating only `B1_cont_GLM`.
- Fix: `blind_recompute.py:327-341` now returns `REPRO_OK_NO_EDGE` (`promotion_edge="FAIL"`) when `brier_skill_vs_market <= 0`; added shared `research/freebuff_runs/deployable_fix_gate.py` (rejects all 5 Pass 178 studies; wiring into verifiers/harness is next follow-up).
- Tests: `tests/test_blindspots_pass178_evaluator_gates.py` 16/16 + `tests/test_cos070_closed_loop_harness_stage3.py` 21/21 passed. Rollback: `git revert 961903414`.

## BUG-067 (P0 CoS-086 + QA-1356, Dec 25 5:08 PM PT) — Cross-wave `<=2/leg` bypass, zero-model live legs, live-mix detection, and receipt `p_cal`/`fill_over_fair`
- Status: fixed and committed locally (`23ea36c20` `preplacement_gate.py` + `c48405079` `scripts/place_combo.py` & `tests/test_cos086_guardrails.py`, not pushed).
- Cause: `load_wave_history_tickets` filtered to a single `wave_id` (letting `D25W3L` reset `D25W3` counts), `/tmp/...` scratch `combos_path` bypassed real ledger history, Guardrail 2 allowed `model_p == p_cal == side_ask` zero-model live legs, `all(l.get("is_live"))` missed live-mix & `"live": true`, and `build_combo_fill_row` dropped `p_cal` / `fill_over_fair`.
- Fix: cross-wave open same-slate `<=2/leg` cap + real-ledger read on live placements; `is_zero_model_ask_echo_leg` hard block even under `is_live`/`owner_requested`; `ticket_has_live_legs` for live-mix & `"live"`; `p_cal`/`fill_over_fair` populated on receipts + `target_mult` alias for BP-64 min-multiple abort. Replay blocks `D25W3L_250`/`500`/`D25W3_1000`.
- Tests: 374/374 pytest + 58/58 selftest passed. Rollback: `git revert c48405079` (and gate hunks in `23ea36c20`).

## BUG-068 (CoS-083b, Dec 25 5:09 PM PT) — `app.py` NFL pick-log grader mappings, `slog` retries, and disconnect tracebacks
- Status: patch prepared and committed locally (`6c04fb8df`, not pushed; `app.py` untouched; `master.db` read-only; `:8787` not restarted). Awaiting Grok Bot approval to apply + restart `:8787`.
- Diagnosis: `HOU@PHI` (`401873140`) was NOT skipped — daily 7:43 AM PT run already graded 429/592 (including all `SPREAD`/`TOTAL`/`ML`); 163 ungraded are 84 unmapped NFL markets + 79 missing box rows. `app.py:666` `database is locked` was from stale Dec 15 `server.log`. `app.py:1492/1529` are client disconnects.
- Patch: `research/bugs/app_py_grader_lock_cos083.patch` (`git apply --check` passes) adds NFL passing TDs + pass attempts mappings (+12 `HOU@PHI` rows -> 441/592), fresh-connection retries in `slog`, and quiet disconnect handling.
- Tests: `tests/test_app_py_cos083.py` 10/10 + 6/6 existing grading tests passed. Rollback once applied: `git apply -R research/bugs/app_py_grader_lock_cos083.patch`.

### BUG-068 verified live (Dec 26 12:59 AM PT)
- Issues confirmed clean `:8787` restart on `13a9a2ed5` (`pid 3495448`, HTTP 200 in 4.54s, zero new errors in `app.log`).

## BUG-069 (CoS-099 / CLA-004, Dec 26 10:58 AM PT) — `FBQ-702` inverted NFL home-cover sign + evaluator label-sanity gate
- Status: fixed and committed locally (`c7790124d`, not pushed).
- Cause: `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.py:537` computed `(home_margin + spread_line > 0)` instead of subtracting `spread_line` (positive `spread_line` in `nfl_games.csv` means home favored). T2 NFL spreads (n=205) dropped from BSS `+0.0919` to `-0.0244`; combined (n=410) dropped from `+0.0291` to `-0.0288` (`REPRO_OK_NO_EDGE`).
- Fix: added `nfl_home_cover()` (subtracts `spread_line`, marks pushes void) and shared `research/freebuff_runs/label_sanity.py` (market-prob sign check + independent spread label re-derivation) wired into `blind_recompute.py`, `frozen_evaluator.py` (v1.0.1), `deployable_fix_gate.py`, and `FBQ-702`.
- Tests: `tests/test_cla004_fbq702_and_label_sanity.py` 36/36 + `tests/test_blindspots_pass178_evaluator_gates.py` 16/16 passed. Rollback: `git revert c7790124d`.

## BUG-070 (CoS-099 / QA-0750, Dec 26 10:58 AM PT) — `dabble_1q_capture.py` >12h overnight silence & `exp179_v122b_ledger_addendum1.py` `KeyError: 'stake_allin'`
- Status: fixed and committed locally (`8b1cad601`, not pushed); Issues restarted `dabble_1q_capture` (`pid 444192`, `capture_ok`, 1,526 rows in `data/nba_1q/lines/2026-12-26.jsonl`).
- Cause: `dabble_1q_capture.py` had a hardcoded `10:00 AM - 7:30 PM PT` capture window that silently skipped overnight cycles; `exp179_v122b_ledger_addendum1.py` assumed every ledger row had `'stake_allin'`.
- Fix: `dabble_1q_capture.py` now captures every 20m around the clock; `exp179_v122b_ledger_addendum1.py` handles alternate cost/stake field names (`rc=0`).
- Tests: 47/47 passed. Rollback: `git revert 8b1cad601`.

## BUG-071 (P0 CoS-101, Dec 26 11:01 AM PT) — `place_combo.py` `alt_ladder` cal_p provenance, 60% fill/fair floor, and `preplacement_gate.py` `<0.85` OOS tier coverage
- Status: fixed and committed locally (`ad7d8655d`, not pushed).
- Cause: Dec 26 morning wave stamped flat `family_table_shrink` into `alt_ladder_cal_p`, allowed silent fill/fair relaxation below 60%, and `_leg_implied_oos_tier` returned `None` for all `side_ask < 0.85` legs (letting `nba|no|0.80-0.85`, `-6.99%` ROI, pass unchecked).
- Fix: enforced real `engine.alt_ladder.cal_prob` provenance, `fill/fair >= 60%` floor + `QUOTE_EV_MIN >= 1.05`, and `<0.85` OOS tier coverage + Pass 179 Guardrail 3 per-leg checks (`side_ask >= 0.85`, `nba|PROT|yes` hard-deny, 4c spread cap).
- Tests: 423/423 pytest (57 new) + 58/58 selftest passed; real combo ledger md5 unchanged. Rollback: `git revert ad7d8655d`.

## BUG-072 (CoS-099, Dec 26 11:02 AM PT) — Empty certified daily lists (`data/lists/*2026-12-25*` / `2026-12-26*`)
- Status: diagnostic fix committed locally (`41ebfd89a`, not pushed).
- Cause: Fresh Kalshi ladders and frozen pregame picks ARE present, but the shared calibration registry expired on Nov 6, 2026 at 4:00 PM PT and has 0 operational certificates.
- Fix: `41ebfd89a` makes daily lists report the real empty reason (instead of stale "No fresh Kalshi ladders") and stops the final rebuild step from restoring stale Alt 50 explanations. Restoring certified rows requires a separately audited calibration registry release.
- Tests: 7/7 regression tests passed. Rollback: `git revert 41ebfd89a`.

## BUG-073 (Dec 26) — Recorder missed NBA `*PROT` (protected) player-prop series
- Status: fixed and committed locally (`2126e61b4`, not pushed); Issues restarted `recorder.run --loop` cleanly (`pid 1858472`).
- Cause: `SERIES['nba']` in `recorder/kalshi_alt.py` lacked `KXNBAPTSPROT`, `KXNBAREBPROT`, `KXNBAASTPROT`, `KXNBA3PTPROT`, `KXNBAPRAPROT`, so protected ladders were never captured.
- Fix: added the 5 series mapped to `player_*_protected` (Grok Bot-approved protected diff).
- Tests: 95 passed, 1 skipped. Rollback: `git revert 2126e61b4` + recorder restart by Issues.

## BUG-074 (Issues ask-lprgf4, Dec 30 9:38 AM PT) — `:8787` watchdog logged `rc=0` while a foreign listener (`ade serve`, HTTP 426) held the port
- Status: fixed and committed locally (`38aa37427`, not pushed).
- Cause: `scripts/app_watchdog.py` treated any response on `:8787` as healthy.
- Fix: flags HTTP 426 or a non-`app.py` listener on `:8787` and exits nonzero (detection only; no restarts).
- Tests: 21/21 passed. Rollback: `git revert 38aa37427`.

## BUG-075 (Issues ask-wwj7gw, Dec 30 9:48 AM PT) — `fast_parlay_placer.py`: audit BLOCK not enforced, cross-rung duplicate combos, mis-attributed fills, rung label vs posted multiple
- Status: fixed and committed locally (`744d89174`, not pushed), ahead of the Dec 30 3:25 PM PT ladder.
- Cause: (1) `prebet_audit.verdict == BLOCK` refused only behind opt-in `--enforce-audit-pass`; UNVERIFIED never refused (9 BLOCK + 6 UNVERIFIED rungs placed Dec 30). (2) No cross-rung/cross-run dedupe (`D30_MAX_100X/500X/1000X` bought the same combo). (3) Fills poll summed earlier tickets' fills on the same combo market, so `D30_MAX_1000X` logged `stake=4.998` vs `2.5` (balance fell only $2.499). (4) Nothing compared posted multiple to rung target (`D30_AM_500X` posted 1.44x).
- Fix: live refuses BLOCK/UNVERIFIED by default (skipped/missing audit = UNVERIFIED; override `--allow-audit-block "REASON"`, loudly logged, stamped on receipt); `ComboRegistry` refuses duplicate leg sets / market_tickers in-run and vs open same-day ledger rows (read-only); fill ids snapshotted pre-accept, one accept per rung, no requote after accept, `stake_guard`; refuse posted < 0.5x target for targets >= 25x; receipts carry `target_mult`/`posted_mult`.
- Tests: `tests/test_fast_parlay_placer_dec30.py` 19/19, `research/live_snipe/test_fast_parlay_placer.py` 27/27, selftest 58/58; 29 pre-existing failures identical on pre-fix HEAD; ledger md5 unchanged. Rollback: `git revert 744d89174`.

## BUG-076 (BUG-36, Dec 30 7:04 PM PT) — DAEX daemon repeatedly woke lanes refusing for a missing OpenCode key
- Owner: Bugs.
- Status: fixed and committed locally (`1eda5023d`, not pushed); pending Issues restart of the DAEX daemon.
- Cause: explicit OpenCode Console key refusals on `lane4-32gb-claude` and `lane5-32gb-opencode` were treated as uncertain deliveries; the daemon repeatedly woke both paid lanes and retried.
- Fix: persist a 4-hour lane cooldown in `research/daex_cloud/daex_247_key_cooldowns.json` (`DAEX_KEY_REFUSAL_COOLDOWN_SECONDS` overrides), skip those lanes, and immediately return refused specs to the shared queue. First start recovers recent refusals from existing daemon logs.
- Tests: `tests/test_daex_lane_key_refusal.py` 13/13 passed; 12 failed and 1 passed on the previous daemon. Rollback: `git revert 1eda5023d` + Issues restart of the DAEX daemon.

## BUG-077 (BUG-35 / Grok Bot ask-pvdzym, Dec 30 2026) — Auto injury pass missed Kevin Durant OUT on D30_RERUN tickets
- Status: Dec 30 2026, 7:05 PM PT, fixed and live locally on the next auto-pass invocation (not pushed). Owner: Bugs.
- Cause: the 2:01 PM PT pass read the correct official 05_00PM ET report and recorded Durant as Out, but `research/availability/auto_pass.py` read only ledger rows with event `accept_fill`. Current placed tickets are `combo_fill`. Planned legs came only from the slate-planner CSV, excluding the prewarm pool and rungs.
- Fix: reads all placed-ticket event formats and the current prewarm pool and rungs; falls back to market titles and NBA player tickers; skips past-dated legs; logs coverage and warns about placed tickets without legs.
- Tests: `tests/test_injury_auto_pass_dec30.py` 16/16 passed (14 failed on the previous script); 66/66 including existing injury tests. Dec 30 replay: 0 -> 5 D30_RERUN Durant hits. Ledger md5 unchanged.
- Rollback: `git apply -R research/bugs/injury_auto_pass_durant_dec30.patch` (the script was previously untracked; reverting its initial commit would delete it).

## BUG-078 (BUG-34, Dec 30) — Prewarm, requote and news-latency scripts retained stale leg floors
- Status: fixed and committed locally (`17d6d3306`, not pushed); owner: Bugs.
- Cause: GB-212 moved the placer and gates to Blaine's 85% floor, but `prewarm_pool.py`, `scripts/requote_loop.py`, `news_latency_shadow.py` and `news_latency_trigger.py` retained older floors.
- Fix: aligned those floors to 0.85; live_snipe modules now read `mandatory_model_gate.DEFAULT_FLOOR`. Running news-latency shadow loop needs an Issues restart to pick this up.
- Tests: `tests/test_floor_085_alignment.py` 26/26 passed (14 failed before fix); overall 129 passed, 5 pre-existing failures; ledger md5 unchanged. Rollback: `git revert 17d6d3306`.

## BUG-079 (BUG-37, Dec 30) — Kalshi order validator retained the old NCAAB exclusion
- Status: fixed and committed locally (`a844929f9`, not pushed), Dec 30, 2026 7:09 PM PT; owner: Bugs. Live and dry-run `scripts/place_combo.py` pick it up on next invocation.
- Cause: `scripts/kalshi_order_validator.py` still excluded KXNCAAMB series and NCAAB sport labels by default after NCAAB was allowed.
- Fix: default exclusions are empty. NCAAB and NCAAF spreads/totals/team totals pass this validator; downstream gates and paper cap remain. Explicit exclusions still work, including in place_combo. NFL props remain blocked by leg_provenance_check and leg_policy_v2.
- Tests: `tests/test_kalshi_order_validator_ncaab.py` 64/64 passed; provenance selftest 83/83. Related suite: 779 passed, 58 failed, 1 skipped; the one new failure was an outdated NCAAB test, then updated and passed (780 passed, 57 pre-existing failures). Ledger md5 unchanged. Rollback: `git revert a844929f9`.

## BUG-080 (BUG-39 / RT-20261230-04, Dec 31) — DAEX finished tasks returned no local reports; Claude Duet had no local inbox
- Owner: Bugs.
- Status: partial; committed locally (79f6ec61d, not pushed), Dec 31, 2026 12:16 AM PT. DAEX change awaits Issues restart of daex_247_daemon.py. Duet local inbox is available immediately but still needs Claude Bridge to hand briefs to Duet.
- Cause: check_lane() treated every idle chat as finished and never retrieved outputs. Lanes 1-3 were actually failing within seconds: saved Copilot transcripts show "Session was not created with authentication info or custom provider". The daemon logged these as "finished ... after 2 minutes".
- Fix: new DAEX prompts require the complete final report in the final response; the daemon reads saved cloud transcripts without waking computers and saves research/daex_cloud/outputs/<task>/report.md without overwriting existing files. Missing reports are recorded as missing_report, logged at ERROR, and retried up to 3 attempts unless terminal. Backoff now applies to missing reports. Key-refusal cooldown from 1eda5023d is unchanged. research/ops/duet_dispatch.py adds research/ops/duet/ for Claude Bridge; direct sending refuses because Duet has no local API or CLI.
- Tests: tests/test_daex_report_return.py 19 passed; tests/test_daex_lane_key_refusal.py 13 passed (32 total), mocked CLI. Offline replay: 18 recent lane 1-3 turns logged as provider failures; three historical complete reports recovered.
- Remaining: DAEX cloud computers still need a working model provider to produce reports. Duet delivery remains through Claude Bridge.
- Rollback: git revert 79f6ec61d + Issues restart of DAEX daemon.

## BUG-081 (Data Guardian ask-wc7gyq, Dec 31 12:06 AM PT) — `injury_snapshot` had 0 NCAAB and 0 MLB rows
- Status: fixed and committed locally (`429d48a4f`, not pushed; Grok Bot approved protected recorder change). Issues restarted `recorder.run --loop` 12:10 AM PT (`pid 1103782`).
- Cause: recorder had no NCAAB or MLB injury source (ESPN NCAAB injury endpoints return empty).
- Fix: Data Guardian's `proposed_injury_pipeline.patch` (`b50e3dea1`): `Sources.ncaab_injuries()` (Action Network `__NEXT_DATA__`), `Sources.mlb_injuries()` (StatsAPI transactions, as-of capped at announcement), 2-hour `injury:` sweep in `recorder/run.py`, each inside `isolated()`.
- Before/after: 0 -> first cycle `injury:2026-12-31:H00` wrote NCAAB 168 rows, MLB 1 row (offseason).
- Tests: `tests/test_recorder.py` 19/19. Rollback: `git revert 429d48a4f` + Issues recorder restart.

## BUG-082 (Issues ask-jkvqob, Dec 31 12:12 AM PT) — `:8787` home HTTP 500; watchdog SIGTERMing `app.py` every cycle
- Status: fixed and committed locally (`ace57316b`, not pushed); Issues restarting `app.py`.
- Cause: `ui_product.placed_bets()` did `(legs_file or tag).split('/')`; six new shared-position close/correction ledger rows carry `tag` as a list -> `AttributeError`.
- Fix: join list tag/legs_file with `+` before splitting.
- Before/after: placed_bets() raised on live ledger -> returns 1494 rows. Test: `tests/test_ui_product_list_tag.py` 1/1. Rollback: `git revert ace57316b` + Issues app.py restart.
