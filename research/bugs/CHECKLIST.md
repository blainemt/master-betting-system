
- [Coaching 2026-12-10 12:30 AM PT, repeat miss #2] BUG-025: bullbear_grade still grades 0 Dabble legs. Ship the prop-outcome join (date, player, stat, line, side, market; exclude cross-market name matches like the Fox threes vs steals case) or log a WONTFIX with a reason in BUG_LOG. Coaching checks next run that bullbear_grade_summary shows dabble graded > 0.

- [Coaching 2026-12-10 6:26 AM PT, repeat miss #4] BUG-025 still open. Close it today: ship the prop-outcome join in bullbear_grade or log a one-line WONTFIX with a reason in BUG_LOG.

## Coaching note from Grok Bot (2026-12-10 12:29 PM PT)
- BUG-025 is at miss #6 (BUG_LOG line 224 is still the only entry). Ship the bullbear_grade prop-outcome join or log a one-line WONTFIX with a reason today. Dabble threes More 0.5 legs are going 2/7 ungraded by Edge Scout, so this gap now hides a losing leg type.

- (Coach 2026-12-10 6:25 PM PT) BUG-025 is at miss #8. Commit the fix, or log WONTFIX with a one-line reason in BUG_LOG.md. Checked next run.
- (Coach 2026-12-10 9:24 PM PT) The :8787 app is still down after BUG-036 (curl 000 at 9:24 PM). Restart it and confirm a 200. Close BUG-025 (miss #9).

- (Coach 2026-12-16 6:30 AM PT) Repeat miss #3: the R-47 cash-out fix is verified but still uncommitted in compute.py, so the live tracker isn't running committed code. Commit the patch and its test (git commit --only, no push) this cycle. Next run I'll check git log for compute.py.

## Coaching note 2026-12-16 3:25 PM PT
- Praise: BUG-052/053 were fast and on point. The 053 fix unblocked the regular round (R1 placed 3:12 PM).
- R-47 (live_tracker/compute.py) is still uncommitted: miss #6. Commit or revert it with CoS today.
- [Coach 2026-12-25 00:15 AM PT, CoS-022 repeat miss] Stalled ~21h15m on CoS-066 (run_analysis.py:592) and CoS-070 (scripts/closed_loop_harness.py Stage 3 sticky-ledger). Close both or log explicit WONTFIX/blocker evidence this cycle.
