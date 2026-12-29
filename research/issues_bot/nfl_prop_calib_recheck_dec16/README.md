# NFL prop calibration re-check for the Dec 13-15 2026 slate (Issues Bot, Wed Dec 16 2026, ~9:30 AM PT)

Read-only. master.db was only opened through `file:data/master.db?mode=ro` (extract_nfl_graded.py and the inspect_db*.py scripts).
Nothing in ../nfl_prop_calib_fix/ was modified. Heavy steps ran under `nice -n 10 ionice -c2 -n7`.

## Main finding: there are no graded NFL player-prop legs for slate dates Dec 13, 14 or 15
- The regenerated /tmp/nfl_graded.pkl (extract_nfl_graded.py, mode=ro) has prop rows through pt 2026-12-10 only. All 3,056 Dec 9 ids are
  present with identical y/model_prob/mkt_p, plus 40 new Dabble rows for pt 2026-12-10 (Thursday MIN@NE, NFL week 14).
- pick_log has no NFL rows with a PT start date of Dec 12-15. The `forecasts` table has no NFL rows after Dec 6.
- data/predictions has nfl_2026-12-10.json and nfl_2026-12-17.json, but no nfl_2026-12-13/14/15 file.
- sched_log: the last pregame-tick was 2026-12-11 00:01 UTC (Dec 10 4:01 PM PT). Nothing ran until 2026-12-16 15:34 UTC (7:34 AM PT).
  v2-predict ran Dec 10 01:13 UTC (nfl:2026-12-10 ok) and Dec 16 15:38 UTC (nfl:2026-12-17 ok), with no runs in between.
- The Dec 13 NFL lists are empty: props50_nfl_2026-12-13 "Considered 0 frozen legs ... missing_candidate_pool"; alt50_nfl_2026-12-13
  "No fresh Kalshi ladders". Leg provenance for 2026-12-13 (dabble_w1, kalshi_w1) shows status no_candidates, 0/0.
- So the Dec 13-15 re-check requested here cannot be done. The week-14 legs that do exist (Dec 10) are scored below as the nearest substitute.

## Sanity check (old weeks)
- legs_fresh.csv from the copied rescore_fresh.py matches the on-disk Dec 9 legs_fresh.csv on all 3,056 ids: p_fresh, snap3_fresh,
  model_prob, mkt_p and y are identical, mu_fresh differs by at most 7e-15, and the join status is the same.
- calib_eval.py on the rows with pt <= Dec 7 (sanity_through_dec7/) gives output identical to the committed calib_eval.out, and
  calib_results.json tables, w and walk-forward w are equal. The 176: served .3344, fresh .2724, fixed .2420. All Dabble (2,155): .2703 / .2559 / .2481.
- Run on all rows, calib_eval adds the 33 scorable Dec 10 legs (Dabble 2,188).

## Dec 10 (week 14) legs: see recheck_eval.out, recheck_metrics.csv, recheck_reliability.csv
Dec 10 scored legs (33 Dabble; 7 of the 40 had no market price and were excluded): hit rate .424.
Brier / log loss: served .2727 / .7412; fresh .2727 / .7412 (identical to served, inputs were fresh); fixed (walk-forward w = serving w
for week Dec 13) .2557 / .7051; fixed serving rule .2557 / .7051; market .2494 / .6919. No leg had served p >= .80 (max served .7851).
No fixed p reached .70. All historical Dabble serving-rule fixed >= .70: 23 legs, 13 hits (.565).

## Pipeline path
- The gate log has only one gate line: 2026-12-08 16:29:52 PST PASS date=2026-12-13 [dry-run]. Later entries are nfl_inputs_refresh JSON
  dumps, the last checked_at 2026-12-14T04:25:38Z (Dec 13 8:25 PM PT), then three "No space left on device" tracebacks.
- app.py run_v2_predictions (line 917) still calls models/v2/nfl/predict_daily.py directly. scripts/weekend_football_slate.py now uses
  nfl_predict_gated.py --no-refresh (a54ac03b6). research/codex_nov5_best_mix/future_nfl.py still runs predict_daily through runpy.
- No Dec 13-15 NFL forecast exists, so there was no forecast that could have gone through either path. scripts/nfl_props_fixed.py has no
  output dir (nfl_prop_calib_fix/out does not exist). pick_log has no fixed-p column. engine/leg_floor.py has no nfl_props_fixed_p (patch not applied).
- crontab is not installed on the box.
