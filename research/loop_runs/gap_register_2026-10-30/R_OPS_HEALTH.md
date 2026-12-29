# Capture and routine health — Wave R

Observed 2026-10-30 18:08–18:13 PT. Read-only SQLite queries saved in R_DATA_HEALTH.json; schema in R_DB_SCHEMA.json; raw files in R_RAW_INVENTORY.json. Snapshot is not a continuous SLA proof. Timestamp cutoffs are explicit UTC; PT-date conversion, not naive UTC day grouping, is required for future monitoring.

| Existing loop / routine | Process and expected cadence | Useful-row/log evidence | Health / closure owner |
|---|---|---|---|
| app.py | PID583845, running7h18; scheduler default20min; direct-feed thread1min | master events NBA01:06:34Z/NHL01:06:40Z; direct Dabble00:51:40Z; forecasts lock23:40Z; v2 generation09:16Z | Running; some source route failures below. Scheduler last useful table rows matter more than empty app.log. H/LATER |
| recorder.run --loop | PID103032, running22h51; loop checks slots, discovery15min; T-6h,T-2h,T-60m,T-15m,T-3m plus morning injury | ESPN scoreboards01:05Z, Dabble NBA01:02:30Z, Kalshi ladders00:59Z, news01:09Z | Running with useful records; capture=ok means attempted sources, not complete coverage. K |
| Kalshi refresh shell | PID161940, running21h12; candidate-points budget8 every120s, full budget60 plus rebuild_freezes every900s | log mtime01:08:28Z; NHL source181ok/6errors today, recent01:08Z; newest refresh quotes0 | Running; zero quotes late after relevant puck drops is not alone failure; verify future expected contracts separately. K |
| tip_window_watchdog | PID158149, running21h16; every30s | current heartbeat but date/tip defaults Oct28; latest payload EMPTY_AFTER_TIP, confirmed0, capture_atOct29 00:08Z | **P0 obsolete slate monitor**, not healthy current coverage. Do not kill/restart. LATER/operator |
| dabble_1q_capture --loop | PID789338; every20min, PT10:00–19:30; no reboot self-start | last log00:56:55Z; raw288 snapshot rows,98 last-pregame rows at inspection; last-pregame partitions include tomorrow20rows | Running/useful research capture; P0 prediction target-date mismatch; raw is captured-day inventory. K/LATER |
| nba_1q.grade --poll --commit-final | PID790573;10min until23:30PT | grade log00:58:20Z, games in progress;18ad-hoc rows pending/unmatched | Running; final-game wait expected, name/fixture mismatch unresolved. Protected external process includes local-commit option; R never invokes commit. LATER |
| NHL R2 capture | app.tick launches daemon thread; no separate permanent process required | data/raw/lineups/runs/Oct30; DFO21:04:43Z, RW minutes21:04:50Z | Capture exists but R2 richer features not selected live. Source freshness/confirmed coverage insufficient for tonight by itself. K |
| Published NHL lines / goalies through recorder | same recorder process |240projected RW,194unknown roster,18unknown goalies today; zero confirmed. RW last17:00PT error no matched skaters | **P0 confirmation gap**; never relabel projected/unknown as confirmed. K |
| DraftKings recorder source | same recorder process |29errors today, blocked source, zero rows; master DraftKings route still fresh | **P0 route failure**, sportsbook route cannot prove Predictions inventory. Respect block; no bypass. K |
| NBA lineup/injury recorder | same recorder process |205confirmed starter records23:59Z,1905projected01:07Z; PDF11ok/6errors latest01:02Z | Running partial coverage; counts repeated snapshots, not unique players/games. K/H |
| NFL official injuries | recorder morning routine | latest15:08:13Z,297rows; Friday report does not satisfy Sunday same-date injury gate | Capture working; future game-day evidence still required. K |
| capture_game_lines.py | no independent process found | data/raw/game_lines_capture763files; latest23:02:44Z (16:02PT); game_lines.db mtime16:02PT | One-shot capture exists; no verified continuous routine. **P0 expected pretip capture absent** until scheduled coverage evidence exists. K/LATER |
| weekend_football_slate.py | documented one-shot, no persistent process expected |946raw files latest00:43:30Z; final prior S board25CFB+13NFL,5003research sides,0eligible | Generator works; Saturday routine suggested, installation not verified. No routine edits. LATER |
| nfl_alt_paper | no matching live process found | log staleOct28 16:04Z, repeated0 | No active supported capture evidence; treat as inactive research, not current football certification. K/LATER |
| PrizePicks | no running capture identified in ps; no snapshot line source | isolated prior public attempts403 in slips wave; fallback Dabble lines/Goblins hypothetical | **P0 no verified PP inventory**. Respect denied access. K |
| External Codex routines / OS cron | not inspected/changed; no repository routines directory | Repository source alone cannot certify external scheduling, last success or reboot durability | Unknown external deployment; operator-owned read-only inventory needed. LATER |

No process restarted/killed and no routines/cron edited. Historical logs and already-running paid/auth-capable routines are observations, not authorization for this wave to invoke them. All health counts are snapshots and may change during concurrent waves.

## Final reconciliation — K/H/I summaries reviewed around18:33PT

This section supersedes initial missing-capture findings where explicitly stated. Exact health at final review is retained in R_K_HEALTH_REVIEW.json and process evidence in R_K_PROCESS_REVIEW.txt.

| New or refined capture | Actual running / latest useful receipt | Final gap status |
|---|---|---|
| K supervisor | PID835639 alive, started18:29PT; Dabble success01:29:22Z,12,618side/strike records across NBA/NHL/NFL/CFB | Capture started; no multiplier inference or model promotion |
| Isolated game lines | PID826404 alive,5min target; useful NBA01:27:06Z108quotes/6games, NHL01:27:08Z180quotes/10games | Initial absent-loop gap now capture started in NEW data/raw/gap_capture/game_lines.sqlite3. Original game_lines.db untouched |
| Football scoreboard/summary | Latest successful sweep01:32:10Z,266rows across12NFL/26CFB games | Capture started; actual lines/receipts; final outcomes still future |
| NHL PP/goalies |01:29:26Z,218rows/10Oct31games,198PP memberships+20goalies | Capture started; PP projected, goalie label separate from skater confirmation. Full forward/Dpair source paywalled, blocked |
| NFL depth charts/status |69QBdepthchartrows/12Nov1games, last01:23:04Z;320official injury rows, last01:26:41Z | Capture started; projected QB is not announced; official inactive list still unavailable |
| Supplemental Kalshi football |10,643rawmarkets at final health snapshot01:23:44Z (K summary earlier10,601) | Raw capture started; missing scheduled-start joins rejected by loader. No claimed verified CFB player-prop offering |
| PrizePicks |403 at01:11Z;6hourbackoff | Blocked;0successfulrows, no auth/bypass |
| DK recorder route / old watchdog | No reported fix | Blocked source and obsolete Oct28 monitor remainP0; protected processes preserved |

K source schedules are target cadences plus request duration/backoff. Two new workers make at most two concurrent requests, reuse existing allowed raw capture and keep shared DBs mode=ro. No durable reboot/routine installation is verified. H receipts change future builds only; running imported modules were not reloaded. I exact payout and prospective grader APIs are paper/offline; shared hook remains unapplied. No capture count is an effective outcome sample or proof of calibration.

Final source follow-up around18:43PT: concurrent M fixed daily_top50.grade calibration output root and added Q1 event-date filtering/counters in models/v2/nba_1q/predict.py. tests/test_gap_m_hooks.py covers both. These supersede R's two proposed hunks; do not apply historical R_SHARED_HOOK.diff again. No R reload/restart was performed. Existing report contamination needs authoritative refresh; date filtering does not certify Q1 projection or roster identity. R reran full suite because these source changes appeared after its first pass.

Final P0 observations: R final rerun4failed/1795passed after concurrent builder wiring (lock guard rejection and3selection/render expectations). Existing133protectedfile monitor was clean after first suite, but later cumulative review detected24existing data/lists artifact changes at01:42–01:43Z; no real-bet changes. Writer attribution unproven; no file restoration or protected process action. R_REGRESSIONS.md and R_PROTECTED_INVENTORY_AFTER.json are exact receipts. Initial healthy/closed statements do not override these findings.
