# Worker 4 — Calibration, CLV, paper evidence dashboards + grading classify (OWN files only)

Work in /workspace/master-betting. Local commits only; never push; no orders; no secrets; no Odds API spend.

## Exclusive edit scope
YOU MAY EDIT: ui_evidence.py, ui_status.py, ui_unders.py, ui_gaps.py, scripts/clv_report.py, scripts/model_reliability.py, scripts/void_stale_list_rows.py, research/grading/*.md, tests/test_ui_evidence*.py, tests/test_status*.py, tests/test_calibration*.py, docs/PICK_TRACKING_AUDIT.md, research/loop_runs/product_complete_2026-10-28/W4_SUMMARY.md
If calibration/paper HTML currently lives in app.py, you MAY extract/improve via ui_evidence.py and a minimal app.py import — keep changes to app.py under ~30 lines.

DO NOT EDIT: alt50.py, daily_top50.py, app_picks.py, picks_view.py, ui_games.py, research/live_snipe/*, dabble_payouts.py, ui_home.py, ui_top50.py

## Already done
/calibration /paper /status /unders pages exist; CLV report script; model reliability; MLB/NFL pending docs.

## Goals
1. Make /calibration a daily-use dashboard: 89% buckets, unders buckets, by sport/market, Wilson intervals, n, explicit "not enough data" empties. Source from existing iteration JSON / DB — never fabricate hit rates.
2. Make /paper show CLV scorecard + paper angle progress toward go rules; link to scripts.
3. Classify remaining ungraded pick_log rows: separate future/not-started vs DNP/void vs truly stuck. Write research/grading/PENDING_CLASSIFY_2026-10-28.md with counts by league. Do not mass-void. NFL Oct 23 already classified — don't redo.
4. /status already has freeze health — add any missing "what to run next" one-liners if absent.
5. Tests + commits + W4_SUMMARY.md.

Done when: evidence pages are operator-ready; pending classification written; tests pass.
