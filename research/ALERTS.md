# ALERTS

## 2026-11-07 07:47 PT — Codex five-hour soft-pause CLEARED (allowance verified)

- CLI probe ~7:43 AM PT: `codex exec` returned `OK_PROBE` (session 01a1b6ae…; no usage-limit). Prior window resets_at **1794065940** / ~7:39 AM PT.
- Stopped MAX=0 supervisor PID **2250953**; restarted **MAX=11** PID **2321911** (`research/overnight_nov3/pids/_supervisor`).
- Queued + launched substantive Codex: `queue/megaparlay_37_finish_report_20261107_0356` PID **2321974** — finish `megaparlay_round_37/REPORT.md` from sealed prospective/handoff/recovery + panel_review + mc_summary (certified=0). Log already ~349KB+ and growing.
- Also live: `dabble16_round_71` (supervisor stream order). Limit strings in that log are from reading old 69/70 stubs, not a new hit.
- stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**. Pause flags cleared.
- **0 free banked resets** — do not buy credits. Real-money Kalshi remains paused. No orders/RFQs.

## 2026-11-07 ~3:55 AM PT — Codex five-hour usage limit (research soft-paused again)

- Symptom: live streams hit `You've hit your usage limit... try again at 7:39 AM` (coach_50, dabble16_69 stubs; gamelines_50 mid-run; calibaudit_29 early). OK_PROBE at ~3:54 AM PT confirmed same limit. All stream pid files DEAD while supervisor was still MAX=11.
- Plan context: Plus five-hour window exhausted again after ~2:39 AM resume. Prior free Monthly reset already redeemed ~08:43 AM PT Nov6; **0 free banked resets remain**. Do **not** buy credits or upgrade unattended. resets_at epoch **1794065940** (~7:39 AM PT Nov 7).
- Recovery this cycle: stopped MAX=11 supervisor PID **2220204**; restarted **MAX=0** PID **2250953**. stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**. Wrote `CODEX_PAUSE_MAX0.md` (research/ + overnight_nov3/). Updated `codex_usage_alerted.txt` → 1794065940.
- Queued (not started): `queue/megaparlay_37_finish_report_20261107_0356` to seal REPORT.md from sealed prospective/handoff/recovery tests + panel_review + mc_summary after allowance returns. Prior dabble16_63_finish remains COMPLETED.
- Substantive unfinished (no REPORT yet; leave for post-resume finish, do not offline-invent): megaparlay_37 (tests sealed), engine_15 (final_evidence_sealed), lockalts_11, dabble_25, props_19, backtest_28 (promotion=false validation), gamelines_50 (PROTOCOL+state_before). Thin stubs only: coach_50, dabble16_69, calibaudit_29.
- Sealed this post-2:39 cycle before limit: dabble16_68@03:28 (prospective Nov7–26 protocol; 0 eligible; promotion=false), coach_49 (threes null; H6/H7 blocked), calibaudit_28, dabble16_67, dabble16_63 finish, props_18, gamelines_49.
- Resume Codex streams only after verified allowance (~7:39 AM PT) or a genuinely available free reset via signed-in Usage UI (Blaine authorization). Until then keep MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs. Disk ~32G free / 76%. Quiet hours — no Blaine ping (expected recurring five-hour pause).

## 2026-11-06 10:36 PM PT — Codex five-hour usage limit (research soft-paused again)

- Symptom: live streams hit `You've hit your usage limit... try again at Nov 7th, 2026 2:24 AM` (coach_48, dabble16_63, gamelines_48, megaparlay_36, calibaudit_27, lockalts_10, props_18, engine_14). Fast-fail stubs dabble16_64/65 (~2 KB AuthRequired/transport). All stream pid files DEAD while supervisor was still MAX=11.
- Plan context: Plus five-hour window exhausted again after ~9:25 PM resume. Prior free Monthly reset already redeemed ~08:43 AM PT; **0 free banked resets remain**. Do **not** buy credits or upgrade unattended. resets_at epoch **1794047040** (~2:24 AM PT Nov 7).
- Recovery this cycle: stopped MAX=11 supervisor PID **2126531**; restarted **MAX=0** PID **2156966**. stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**. Wrote `CODEX_PAUSE_MAX0.md` (research/ + overnight_nov3/). Updated `codex_usage_alerted.txt` → 1794047040.
- Queued (not started): `queue/dabble16_63_finish_report_20261106_2236` to seal REPORT.md from sealed CAPTURE_SEAL + EVALUATION_SEAL after allowance returns. Kept prior finish `.started` (gamelines_46 / coach_46 / coach_44 / h4_h5 / blowout_*).
- Substantive unfinished (no REPORT yet; leave for post-resume finish, do not offline-invent): dabble16_63 (seals present), lockalts_10, props_18, gamelines_48, megaparlay_36, engine_14; thin stubs only: coach_48, calibaudit_27, dabble16_64/65.
- Resume Codex streams only after verified allowance (~2:24 AM PT) or a genuinely available free reset via signed-in Usage UI (Blaine authorization). Until then keep MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs. Disk note: ~26G free / 81% — do not delete research data; prefer finishing over new heavy captures.

## 2026-11-06 5:32 PM PT — Codex five-hour usage limit (research soft-paused again)

- Symptom: multiple streams hit `You've hit your usage limit... try again at 9:22 PM` (coach_46, lockalts_9, props_17, megaparlay_34). Live draining wrappers may still be mid-turn: engine_13 / gamelines_46 / backtest_26 (no REPORT yet). coach_46 sealed OWNER_HANDOFF + audit_results (all 3 dates ATTEMPT_SELECTION_UNPROVED; H6 BLOCKED_NO_FEATURE) but **no REPORT.md**.
- Plan context: Plus five-hour window exhausted again after ~4:21 PM reopen. Prior free Monthly reset already redeemed ~08:43 AM PT; **0 free banked resets remain**. Do **not** buy credits or upgrade unattended.
- Recovery this cycle: stopped MAX=11 supervisor PID **2030047**; restarted **MAX=0** PID **2060157**. stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**. Wrote `CODEX_PAUSE_MAX0.md` (research/ + overnight_nov3/). Updated `codex_usage_alerted.txt` → 1794028920 (~9:22 PM PT).
- Queued (not started): `queue/coach_46_finish_report_20261106_1732` to seal REPORT.md from existing audit artifacts after allowance returns. Kept `coach_44_finish` `.started`.
- Resume Codex streams only after verified allowance (~9:22 PM PT) or a genuinely available free reset via signed-in Usage UI (Blaine authorization). Until then keep MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs. Noon observe remains sealed 12:06 PT.


## 2026-11-06 4:23 PM PT — Codex five-hour soft-pause CLEARED (allowance verified)

- CLI probe at ~4:22 PM PT: `codex exec` returned `OK_PROBE` (session 01a1b362…; no usage-limit). Prior window was resets_at 1794010900 / ~4:21 PM PT.
- Stopped MAX=0 supervisor PID **1957264**; restarted **MAX=11** PID **2030047** (`research/overnight_nov3/pids/_supervisor`).
- Queued + launched substantive Codex (not stub): `queue/coach_44_finish_report_20261106_1623` PID **2030098** — finish `coach_round_44/REPORT.md` from sealed `RECEIPT_PROPOSAL.md` (H6 prior-box evidence contract; proposal only). Log already >200KB and growing; limit strings in log are from reading the old mid-limit coach_44 codex.log, not a new hit.
- Cleared dead stream pid files under `research/overnight_nov3/pids/` (all were stale from 12:14 pause). stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**.
- **0 free banked resets** — do not buy credits. Real-money Kalshi remains paused. No orders/RFQs. Noon observe remains sealed 12:06 PT.
- Pause flags `CODEX_PAUSE_MAX0.md` cleared (research/ + overnight_nov3/).


## 2026-11-06 12:25 PM PT — Codex five-hour usage limit (research soft-paused)

- Symptom: live streams hit `You've hit your usage limit... try again at 4:21 PM` (coach_44, calibaudit_24, backtest_24, props_16, engine_12, lockalts_8 mid-run; dabble16_57–59 ~2 KB stubs). All stream pid files DEAD; supervisor was still MAX=11 launching stubs.
- Plan context: Plus verified earlier today (11:23 AM); this is the **five-hour** window, not the Dec 6 weekly/monthly ceiling. Prior free Monthly reset already redeemed ~08:43 AM PT; **0 free resets remain**. Do **not** buy credits or upgrade unattended.
- Recovery this cycle: stopped unified_supervisor PID 1924521 (MAX=11); restarted with **MAX=0** PID **1957264**. Stall_watchdog 1510363 + recorder/:8787 + `capture_game_lines`/`dabble_1q_capture` loops **untouched**.
- Resume Codex streams only after verified allowance (~4:21 PM PT window) or a genuinely available free reset via signed-in Usage UI (Blaine authorization). Until then keep MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs. Nov6 noon `observe.py` already sealed at 12:06 PT (eligible=false, certified=false).

## 2026-11-06 11:18 AM PT — Codex usage hard limit (research soft-paused)

- Symptom: multiple live streams hit `You've hit your usage limit... try again at Dec 6th, 2026 8:44 AM` (coach_41/42, dabble16_52–54, megaparlay_30, gamelines_43, engine_10, coinflip_5, etc.). Fast-fail stub rounds dabble16_53/54 + coach_42 (~2 KB logs).
- Prior free Monthly reset already redeemed ~08:43 AM PT; **0 free resets remain**. Do **not** buy credits or upgrade unattended.
- Recovery this cycle: stopped unified_supervisor PID 1519075; restarted with **MAX=0** (new PID in `research/overnight_nov3/pids/_supervisor` / live `bash research/unified_supervisor.sh`). Stall_watchdog 1510363 + recorder/:8787 + `capture_game_lines`/`dabble_1q_capture` loops **untouched**.
- Resume Codex streams only after verified allowance or a genuinely available free reset via signed-in Usage UI (Blaine authorization). Until then keep MAX=0.
- Real-money Kalshi remains paused. No orders/RFQs. Noon gamelines `observe.py` capture still scheduled 12:00–12:15 PM PT (does not need Codex).

## Archived — 2026-11-06 8:54 AM PT — Codex usage recovered (prior hard-limit cleared)


- Prior hard-limit window ~08:34–08:40 PT (dabble16_44–47 usage-limit fast-fails; coach_36 orphaned).
- Free Monthly reset redeemed ~08:43 AM PT (journal); **0 free resets remain**. Do not buy credits. Next hard ceiling if hit again: Dec 6 2026 ~6:16 AM (per earlier CLI message) unless plan/account changes.
- Live Codex at 08:54 PT: `coach_round_38`, `dabble16_round_49`, and just-finished `megaparlay_round_25` REPORT. Supervisor 1519075 + stall_watchdog 1510363 alive. Recorder/:8787 untouched.
- H4/H5 held queue released/completed exploratory REPORT under `overnight_nov3/queue/h4_h5_feature_refresh_20261106_0840/` (underpowered n=8; promotion=false).
- Real-money Kalshi remains paused. No orders/RFQs.

## Archived — 2026-11-06 8:38–8:40 AM PT — Codex usage hard limit (research stalled)

- Symptom then: usage-limit errors; dabble16 fast-fail loop; zero live Codex PIDs.
- Resolved by verified free reset ~08:43 AM PT; see recovery note above.

## 2026-11-06 11:28 AM PT — Codex soft-pause CLEARED (Plus allowance restored)
- Parent browser-verified Plan Plus: five-hour 100% left (reset 5h), weekly 100% left (reset 7d), 0 banked resets.
- Stopped MAX=0 supervisor PID 1919301; restarted **MAX=11** PID **1924521** (`research/overnight_nov3/pids/_supervisor`).
- Verified substantive Codex (not usage stub): `coach_round_43` started 2026-11-06 11:27:45 PT and grew past 246KB; `dabble16_round_55` also launched.
- stall_watchdog 1510363 + recorder/:8787 (app.py 1299125) + capture_game_lines/dabble_1q_capture loops **untouched**. No purchase/reauth/account switch.
- `CODEX_PAUSE_MAX0.md` cleared. Money remains paused / promotion=false unless separately authorized. No bets by this recovery.


## 2026-11-06 9:25 PM PT — Codex five-hour soft-pause CLEARED (allowance verified)

- CLI probe at ~9:24 PM PT: `codex exec` returned `OK_PROBE` (session 01a1b477…; no usage-limit). Prior window was resets_at 1794028920 / ~9:22 PM PT.
- Stopped MAX=0 supervisor PID **2060157**; restarted **MAX=11** PID **2126531** (`research/overnight_nov3/pids/_supervisor`).
- Queued + launched substantive Codex (not stub): `queue/gamelines_46_finish_report_20261106_2124` PID **2126587** — finish `gamelines_round_46/REPORT.md` from sealed PROTOCOL.md + state_before.json. Log already >250KB and growing.
- Cleared dead stream pid files under `research/overnight_nov3/pids/` (stale from 5:32 pause). stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**.
- **0 free banked resets** — do not buy credits. Real-money Kalshi remains paused. No orders/RFQs. Noon observe remains sealed 12:06 PT.
- Pause flags `CODEX_PAUSE_MAX0.md` cleared (research/ + overnight_nov3/).

## 2026-11-07 ~2:39 AM PT — Codex five-hour soft-pause CLEARED (allowance verified)

- CLI probe at ~2:38–2:39 AM PT: `codex exec` returned `OK_PROBE` (session 01a1b597…; no usage-limit). Prior window was resets_at 1794047040 / ~2:24 AM PT Nov 7.
- Stopped MAX=0 supervisor PID **2156966**; restarted **MAX=11** PID **2220204** (`research/overnight_nov3/pids/_supervisor`).
- Queued + launched substantive Codex (not stub): `queue/dabble16_63_finish_report_20261106_2236` PID **2220263** — finish `dabble16_round_63/REPORT.md` from sealed CAPTURE_SEAL + EVALUATION_SEAL. Log already ~200KB and growing.
- Cleared pause flags `CODEX_PAUSE_MAX0.md` (research/ + overnight_nov3/). stall_watchdog **1510363** + recorder/:8787 (app.py **1299125**) + `capture_game_lines`/**826404** + `dabble_1q_capture`/**789338** **untouched**.
- **0 free banked resets** — do not buy credits. Real-money Kalshi remains paused. No orders/RFQs.
- Quiet-hours note: no Blaine ping; expected post-reset recovery logged for morning digest.


## 2026-11-09 08:55 AM PT — box resumed after ~48h freeze (Nov 7 08:16 → Nov 9 ~08:50 PT); routines in gap failed; supervisor resumed, backtest_round_30 launched 08:54.

## 2026-11-09 19:48 PT — repeated box suspensions (non-urgent)
Box clock lagging wall time repeatedly this evening (~17:40, ~18:00, ~18:44, ~19:40). 18:44 suspend left 5 runs silent until watchdog stopped them at 19:12; several rounds sealed only as handoff stubs. Throughput reduced; no data loss observed. Platform-side; nothing to recover on the box.

## 2026-11-10 01:53 PT — box suspension again (non-urgent)
~01:40–01:52 PT freeze; all live rounds paused mid-run at 01:39, processes intact. Watchdog left in charge; check rounds that stayed silent afterward for handoff-stub-only seals.

## 2026-11-10 05:35 PT — stale Nov 10 forecasts (non-urgent, for 11 AM runs)
dabble16_round_93: 11 of 207 saved Nov 10 players now listed Out (old export said Not listed/Day-To-Day); all saved forecasts exceed 24h freshness before tip. Today's Dabble16, paper trial, and the 11 AM one-off Kalshi ticket retry must use fresh pregame data, not the saved forecasts.

## 2026-11-10 07:57 PT — FRESH Nov 10 NBA forecasts available (Grok, no Codex)
Rebuilt at ~07:55 PT: data/predictions/nba_2026-11-10.fresh_20261110T0755PT.json (6 games, 207 players, 27 OUT zeroed). The original sealed file data/predictions/nba_2026-11-10.json was restored byte-identical so sealed tests stay valid. Today's 11 AM Dabble16, paper trial and Kalshi 3-ticket retry MUST use the .fresh_ file (re-check injuries again right before picking). Game-line history: `python3 -m models.history_freshness` prints FRESH (33 finals appended, Nov 5–9).

## 2026-11-10 10:10 PT — Nov 10 NBA injury re-check (Grok, non-urgent, for 11 AM runs)
ESPN injuries API (GET, 10:10 PT) vs data/predictions/nba_2026-11-10.fresh_20261110T0755PT.json: no new Outs. Two downgrades to Day-To-Day: Tristan da Silva (ORL, proj 29.1 min) and Kel'el Ware (MIL, proj 18.2 min). Avoid or discount their props at 11 AM; re-check again right before picking.

## 2026-11-10 10:55 PT — NEW OUT: Lauri Markkanen (UTAH) — for 11 AM runs
ESPN injuries API (GET, 10:55 PT): Lauri Markkanen (UTAH, proj 31.2 min) now OUT (was Day-To-Day in nba_2026-11-10.fresh_20261110T0755PT.json, which still projects him). 11 AM Dabble16 / paper trial / Kalshi 3-ticket retry: exclude all Markkanen legs and treat Utah teammates' minutes/usage and UTAH game lines/totals as stale (Utah also missing George, Alexander, Bufkin, Ingram). Still Day-To-Day: da Silva (ORL), Ware (MIL).

## 2026-11-11 00:55 PT — Nov 11 NBA prop forecast is STALE for back-to-back teams (Grok, non-urgent, for morning runs)
data/predictions/nba_2026-11-11.json was generated Nov 10 08:50 PT (injuries as of Nov 10 07:55 PT), before Nov 10 games. For the 7 teams on a back-to-back (BOS, MIL, NY, OKC, ORL, POR, UTAH; 121 players), history_n is identical to the Nov 10 file, so last night's game is missing, even though history_asof says 2026-11-11. Team game-line history is FRESH (`python3 -m models.history_freshness` at 00:48 PT: 30 teams, 39 finals appended). Before the 11 AM runs and the noon frozen panel: back up, then rerun `python3 models/v2/nba/predict_daily.py --date 2026-11-11` after the morning ESPN injury refresh, and freeze the panel from the fresh file. Until then, treat B2B-team props as stale.

## 2026-11-11 01:25 PT — Leg rule for 11 AM slip/ticket builders (Grok, paper, non-urgent)
Panel confirmation (Nov 5/6/7/10, 286 vs 2,906 legs, 24 games): legs the model rates ≥70% but ≥10 pts above the market hit 69.9% (model claimed 82.8%, market 67.2%); legs within 10 pts of market hit 86.9%. When choosing "safe" legs, require gap <0.10, and compute joint hit chance with market prob for any big-gap leg. research/grok_work/biggap_legs_panel/REPORT.md

## 2026-11-11 06:30 PT — NBA prop forecast train/serve DATE SKEW (Grok, non-urgent, for 11 AM builders)
Correction to the 00:55 note: the 04:50 PT regenerate did NOT fix the B2B staleness, because it is a code bug. Training dates games by UTC start date; predict_daily serves with the local slate date. So last night's games are dropped from history and rest_days is off by one: today 11 teams on 1 day of rest (CLE DEN GS HOU IND LAL MEM NO SA TOR WSH) are fed back_to_back=1, and the 7 true B2B teams (BOS MIL NY OKC ORL POR UTAH) look rested (210/299 active players mismatched; mean shifts small, PRA p90 0.8). Rerunning won't help. Treat B2B-team props as stale and avoid leaning on rest effects. Proposed fix plus evidence: research/grok_work/serving_date_skew/REPORT.md. Not applied; accuracy impact still to be graded.
Update 2026-11-11 07:05 PT: retro grade on Nov 5/6/7/10 panels shows the skew does NOT measurably hurt accuracy (LL new−old +0.0005, CI spans 0). Builders need not avoid B2B-team props on this account; still don't lean on rest effects.

## 2026-11-11 15:20 PT — Nov 11 NBA late injury changes vs 4:50 AM forecast (Grok, non-urgent, for any pre-tip builders)
ESPN injuries API: new OUTs not in forecast: Paul George (BOS, proj 17.8 pts), Ajay Mitchell (OKC, 16.2), Mikel Brown Jr. (BKN, 12.5), Myles Turner (MIL, 9.3), Bennedict Mathurin (NO, 8.4), Chris Youngblood (POR); DTD→Out: Nolan Traore (BKN), Quentin Grimes (LAL), Tobe Awaka (CHI), Trayce Jackson-Davis (TOR). Forecast had these as Out but now DTD (projected 0, so stale if they play): Tyler Herro (MIL), Tristan da Silva (ORL), Keyonte George (UTAH), Will Richard (GS). New DTD: Caleb Wilson (CHI), Jamal Cain (ORL). Treat those teams' props as stale; void legs on the Out players.

## 2026-11-12 14:40 PT — Nov 12 NBA late injury changes vs 00:55 AM forecast (Grok, non-urgent, for any pre-tip builders)
ESPN injuries API vs data/predictions/nba_2026-11-12.json: LeBron James (PHI, proj 32.1 min) Day-To-Day → OUT; Trayce Jackson-Davis (TOR, 6.9) DTD → Out. No longer on ESPN list (likely available): Moussa Diabate (CHA, DTD, 28.1) and Grant Williams (CHA, forecast Out but still projected 20.8 min). Treat PHI props (teammates' vacated minutes not in forecast) and CHA frontcourt props as stale; void legs on LeBron. Note: forecast keeps nonzero projected_minutes for some Out-tagged players (e.g. Dominick Barlow PHI 22.3), check builders zero them. Details: research/grok_work/lateout_2026-11-12/changes.json

## 2026-11-13 08:23 PT: disk 89% (15 GB free), head coach review (Grok Bot), not urgent yet
- data/master.db.bak-20261113-midloop is being written at 08:23 (3.3 GB so far, will reach ~8.5 GB; probably the 8 AM grading run). data/master.db.bak-20261112-preloop (8.2 GB, last modified 08:16) is still on disk.
- Once midloop finishes, about 9-10 GB will be free. The box's periodic snapshot copies need ~22 GB (master.db 8.5 + snapshots.db 14), which this morning pushed disk from 71% to 86%. Overlapping them risks a full disk for the recorder.
- Suggested: once midloop is verified, remove the stale 20261112-preloop backup or move it to Drive. Nothing deleted by this run.

## 2026-11-13 08:55 PT: RESOLVED, disk back to 71% (38 GB free); preloop backup removed, midloop backup complete.

## 2026-11-14 23:25 PT: WATCH (not urgent). Disk holding at 89%, 15 GB free
- The box keeps making rotating snapshot copies (master.db.box-store-snap-a9dafce2…, snapshots.db.box-store-snap-6b983cb2…). snapshots.db is 18 GB and still growing, so each copy uses most of the free space. Nothing deleted, since these are not our files. The 10 AM storage compaction should consider trimming snapshots.db or moving old rows to Drive.

## 2026-11-14 23:56 PT: RESOLVED. Disk back to 68% (41 GB free) after the box snapshot copies cleared.

## 2026-11-15 05:38 PT: WATCH (not urgent). Disk at 90%, 14 GB free, since about 05:20
- Same pattern as the box snapshot-copy swing on Nov 14 (23:25, which cleared by 23:56). Nothing deleted. Escalate if free space drops under about 8 GB or it is still here at the 10 AM compaction.

## 2026-11-15 06:02 PT: RESOLVED. Disk back to 78% (30 GB free); the box snapshot copy cleared.

## 2026-11-15 08:25 PT: WATCH (not urgent). Disk at 91%, 13 GB free again
- Looks like the same box snapshot-copy swing as 05:20-06:02. Nothing deleted. Escalate if free space drops under about 8 GB or this is still here after the 10 AM compaction.

## 2026-11-15 08:36 PT: RESOLVED. Disk back to 83% (22 GB free).

## 2026-11-16 23:12 PT: RESOLVED (informational). Box appears frozen ~08:15-23:07 PT Nov 16
- Same recorder/scheduler PIDs (started Nov 12) resumed at ~23:07 PT; heartbeats ok again. kalshi_ladder_snapshot has no rows 16:xxZ Nov 16 to 07:08Z Nov 17; kalshi_refresh_loop.log jumps 16:13Z -> 07:08Z; every routine run between showed failed. Looks like a box suspend, not a crash; nothing restarted by me.
- Lost: Nov 16 NBA panel freeze, H_SPREAD Nov 16 15:30 capture, all pregame ladder captures for Nov 16 evening games (incl. MNF; last NFL snapshot 15:xxZ = ~7 AM PT, still pregame for R18F).

