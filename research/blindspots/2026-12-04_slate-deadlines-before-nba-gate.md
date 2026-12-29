# Dec 4 slate plan: every grid deadline falls before NBA legs can be legal (Blindspots pass 78, Dec 4 2026 10:20 AM PT)

## Claim
research/slate_planner/2026-12-04.md (887527713, 9:37 AM PT) schedules the 20-cell floor grid with target place times of 10:15-11:45 AM PT and a hard deadline of 12:45 PM PT (first tip: NCAAB JVCU@PV at 1:00 PM PT). The same plan blocks all 20 cells: "NBA legs blocked: forecast generated 7:17:31 PM PT is before the 1:00 PM PT game-day cutoff" (grid_status.py:204). The only process that issues a fresh NBA forecast today is nba_injury_scheduler.py (pid 491416). It runs predict_daily at tip minus 75 min: **2:45 PM PT** for PHI@ATL (4:00 PM) and **5:15 PM PT** for SA@DAL (6:30 PM). Its log at 10:20 AM PT shows both as status=waiting. No cron or other loop produces an NBA forecast. So the plan's own deadlines fall 2 hours before any NBA leg can pass its own gate. The plan's deadline table is unexecutable as written for any ticket that carries NBA legs.

## Evidence
- Slate plan rows: every cell is BLOCKED by the same NBA freshness reason. The deadline table gives target times of 10:15-11:45 and a hard deadline of 12:45 PM.
- scripts/slate_planner.py:680-703: the forecast counts as fresh only if generated at or after 1:00 PM PT on game day. The message text still says "before the 2:45 PM hard deadline", which is a hardcoded deadline from a different slate shape. Today's computed deadline is 12:45 PM.
- research/codex_manager/logs/nba_injury_scheduler.log, 10:20 AM PT: `2026-12-04 tips 2026-12-05T00:00Z run_at=2026-12-04T22:45Z status=waiting` and `tips 2026-12-05T02:30Z run_at=2026-12-05T01:15Z status=waiting`.
- data/predictions has only nba_2026-12-04.json and _1917 (generated Dec 3 7:17 PM PT). crontab has no NBA forecast job.

## What goes wrong in practice
Bet Placer follows the deadline table and hits one of three failures. (a) It places nothing by 12:45 and gives up, which violates Blaine's Dec 3 "keep retrying until tips" order. (b) It fills cells with NBA-free tickets: NHL plus NCAAB, where NCAAB is an uncalibrated paper model capped at 2 legs per ticket, so cells fail their floor or multiple. (c) It overrides the gate and uses the stale 7:17 PM forecast, which defeats the injury-report rule the gate exists for.

## Money at stake
Low in dollars today (cash about $0.65 per this morning's calibration report), but it covers the whole Dec 4 grid (20 cells) and today's sample for the floor test. The same mismatch comes back on any day with an early NCAAB tip and evening NBA.

## Confidence
High (all three sources read directly; scheduler log is live).

## Concrete test / fix
1. Slate planner (Strategy Lab / Bet Placer): compute NBA-leg ticket windows as [scheduler run_at, earliest leg tip - 15 min]. Today that is 2:45-3:45 PM PT for PHI@ATL and 5:15-6:15 PM PT for SA@DAL. Tickets that skip the 1:00 and 3:00-3:30 PM NCAAB games use the planner's own pro-only floor (3:45 PM). Drop the hardcoded "2:45 PM hard deadline" string.
2. Regression check: on today's inputs, grid_status must show NBA cells as "WAITING until 2:45 PM PT", not "BLOCKED", and no target place time may be earlier than the first fresh NBA run_at for cells that need NBA legs.
3. Bet Placer: do not place the stale 7:17 PM NBA forecast. Retry the NBA cells after 2:45 PM.

Responsible: Bet Placer (today's placement timing), Strategy Lab / slate_planner owner (deadline logic), Codex Manager (scheduler-to-planner wiring).
