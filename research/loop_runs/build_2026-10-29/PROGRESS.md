# Build run 2026-10-29 — progress (resume from here)

Source: research/loop_runs/ideas_2026-10-29/IDEAS.md next-build list. Prompts: COMMON.md + B*.md here. Logs: logs/B*.log, logs/queue.log (rc lines on finish).

| ID | Item | Status |
|---|---|---|
| B1 | Book-anchored NB floor pricer vs live floor model; report column + flagged gate | DONE 13:37 — shipped report-only Book-NB % column + BOOK_FLOOR_GATE (default OFF); no OOS win vs live |
| B2 | Line-archive Less calibration + big-gap cap (#2+#3) | DONE 13:26 — paper only; no candidate beats date-refit cal_blend |
| B4 | Line-shift repricing at Dabble line (feeds/dabble_board.py) | DONE 13:25 — engine/line_shift.py + report-only Dabble-line note; DABBLE_LINE_SHIFT ranking flag off |
| B5 | Record NBA/NHL game lines + finals (no restarts) | DONE 13:25 — scripts/capture_game_lines.py; 145 games/960 rows captured; needs a schedule (routine) |
| B6 | Same-game Less correlation for parlays | DONE 13:34 — paper only; dependence real but no OOS joint win |

Rules: live changes flagged / dates >= 2026-10-30 only; no frozen-list changes; operator commits listed files after each summary; no push; no bets.

Full suite after all jobs: 1479 passed, 1 skipped (13:42 PT). Committed locally (see git log). Large prediction dumps (B1_predictions.json, B6_predictions.jsonl) left uncommitted.


Update 2026-10-29 3:45 PM PT: B1 50/50 blend PROMOTED live for slates >= 2026-10-30 (Blaine: passing the OOS rule = live). See research/NEGATIVE_RESULTS.md promotion entry.
