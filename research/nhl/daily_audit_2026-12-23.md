# NHL Specialist daily audit — Wednesday 2026-12-23 (PT)

Run 11:54 AM–12:15 PM PT. Zero DB: no master.db, snapshots.db, odds_hist.db, pm.db or dabble_board.db was opened. :8787 and protected processes were not touched, and predict_daily.py was not run. All sources were free plain fetches (api-web.nhle.com, DailyFaceoff, ESPN). No Firecrawl. Raw pulls are in `research/nhl/pregame_2026-12-23/`.

## ACTIONABLE summary
1. **No NHL games today.** api-web `schedule/2026-12-23` lists 0 games, and so do Dec 24 and Dec 25 (holiday break). The ESPN NHL scoreboard for 20261223 also has 0 events. Play resumes **Sat Dec 26** with 11 games (first puck TBL @ FLA 3:00 PM PT), then 7 on Dec 27. The slate planner's `research/slate_planner/2026-12-23.md` says the same ("NHL: 0 games on Dec 23").
2. **No NHL legs to grade today.** There is no `data/predictions/nhl_2026-12-23.json`. The Dec 23 slate-planner leg pools contain no NHL rows (calibrated pool 0 rows; uncalibrated pool 78 NCAAB rows). `data/real_kalshi_combos.jsonl` has no KXNHL ticker dated Dec 23 or later. There are no Dabble slips for Dec 22 or Dec 23 (the Dabble feed returns HTTP 403 from this box, per `research/dabble_tracking/slips/2026-12-23_capture_blocker.md`). Grades KEEP/DEMOTE/DROP: **none applicable (0 legs)**.
3. **Refresh OK.** `refresh_forward.py --since 2026-12-22` exited 0. The goalie and skater caches now run through **2026-12-22**, which closes the Dec 17 → Dec 22 gap.
4. **Forecast staleness watch for Dec 26 (not a bug in this lane):** the last NHL forecast, `data/predictions/nhl_2026-12-21.json`, has `features_asof` 2026-12-15 on every row. The Dec 18 file was mostly 2026-12-15 as well (632 of 726 market rows; 94 were 2026-12-14). The model's feature inputs look frozen at Dec 15 even though the forward caches now hold results through Dec 22. The OOS staleness test below did **not** show that stale features calibrate worse, so this is a data-freshness flag only. Check `features_asof` on the Dec 26 file when it is generated.
5. **OOS checkpoint:** none of the three tests is promoted (details in section 4). The Dec 17 points-NO overconfidence candidate did **not** replicate on the forward slates (Dec 17/18/21: +0.04 pts, CI −3.4 to +2.9).

No verified actionable betting edge today.

## 1. Post-slate refresh
- Before running, I read `refresh_forward.py` and checked `goalie_flags.py`. Neither touches a DB. They read the NHL APIs and `research/nhl/goalie_features_cache/`, and write only to that cache directory, which is git-ignored. I backed up the caches and the previous lastrun to `goalie_features_cache/_bak_20261223/` first.
- `python3 research/nhl/refresh_forward.py --since 2026-12-22`: **exit 0**, no stderr. Run at 11:55:05 AM PT (`pregame_2026-12-23/refresh_run_1223.json`).
  - Window Dec 12–23, 87 completed games. Source: `boxscore_fallback (stats REST HTTP 400)`. The stats REST per-game endpoints still return 400, as they did on Dec 17.
  - Goalie cache: 1164 → 1272 rows, 550 → 600 games, max date 2026-12-16 → **2026-12-22**. No completed game is missing goalie rows. Each date from Dec 17 to Dec 22 has exactly 2 starters per game.
  - nhl_games cache: 19799 → 21599 rows, 600 games, max **2026-12-22**. Dates added: Dec 17, 18, 19, 20, 21, 22. Points coverage is 1.0 on every date.
  - team_goalie_flags: 6448 team-games, 3224 games, max 2026-12-22.
  - Caveat, unchanged: boxscore rows have no EV/PP TOI split, so `ev`, `pp`, `pp_share` and `ev_rank` are NaN for all rows from Dec 9 to Dec 22. They are left missing, not imputed.

## 2. Yesterday (Dec 22) review
Slate results (api-web score + boxscores, `pregame_2026-12-23/box_*.json`): STL 2 @ TBL 1 (SO), BOS 2 @ NYI 5, NJD 2 @ NYR 3, BUF 4 @ PIT 3, MTL 3 @ CBJ 4 (OT), TOR 3 @ DET 6, WPG 3 @ NSH 2 (SO), CGY 2 @ DAL 5, LAK 9 @ MIN 3, VGK 1 @ ANA 3, SJS 5 @ SEA 2. All 11 are OFF.
- **Forecasts:** there is no `data/predictions/nhl_2026-12-22.json`, so no model forecast existed for Dec 22. The near-tip sidecar for Dec 22 (`research/nhl/near_tip/nhl_near_tip_2026-12-22.md`, 7:40 PM PT) lists goalies and B2B teams (CBJ, STL, TOR, VGK) but has 0 player verdicts, because the predictions file was missing.
- **Pregame model NHL legs: none.** No placed leg on Dec 22 carries a model p.
- **Bot live tickets** (all legs live, placed 8:22–8:27 PM PT by `/workspace/dec22_kalshi`; cal_p = side_ask on every leg, no raw_model_p). Per-leg grades come from the Results & Grading leg_grades rows and the Dec 23 morning final regrade:
  | Ticket | NHL legs | Hit | Miss |
  |---|---|---|---|
  | D22_TODAY_100 | 12 | 10 | 2 |
  | D22_TODAY_250 | 13 | 11 | 2 |
  | D22_TODAY_500 | 26 | 24 | 2 |
  | D22_TODAY_1000 | 24 | 22 | 2 |
  Across the four tickets that is 75 NHL leg instances, 67 hits (0.893), mean ask 0.921. There were 30 unique NHL legs, 28 hits, mean ask 0.919. By market (unique legs): 1+ goal NO 17/18 (mean ask 0.930), 1+ assist NO 3/4 (0.892), 1+ point NO 3/3 (0.833), Stephenson 2+ pts YES 1/1, spread NO 2/2, totals YES 2/2.
  - **The same two NHL legs lost on all four tickets:**
    - **Cutter Gauthier 1+ assists NO** (ANA, ask 0.85). Gauthier had 2 G, 1 A and 3 points in 21:25, and his assist came on ANA's third goal in a 3–1 win. He is a top-line scorer, so a live NO at 0.85 was thin. This is variance plus a questionable live price, not a model error.
    - **Will Smith 1+ goals NO** (SJS, ask 0.84–0.87). Smith scored 1 G and added 1 A in 19:14 in SJS's 5–2 win. He is a top-six forward, so again a thin live NO.
  - Both misses are in games that SJS and ANA won comfortably. Dec 16 live review also flagged live "1+ assist NO" / "1+ point NO" on skill players (Gauthier 1+ ast NO lost on Dec 16 too). Two nights is not enough to test. An OOS test of live legs would need quote time and game clock logged at placement, which these receipts do not carry per leg.
- **Untracked reconstructed fills** (placer unknown, from portfolio fills; no ask or model fields logged):
  - U_FISOFCWG2 (3:27 PM PT, pregame): NHL 15/20, all 1+ point YES. Misses: Boldy, Eichel, Forsberg, Josi, Stamkos, all 0 points. Forsberg, Josi and Stamkos were all in WPG 3 @ NSH 2 (SO), where NSH scored only 2.
  - U_FSDGARKGS (4:56 PM PT): NHL 8/13. Misses: MIN ML, NSH ML, Boldy 1+ pt, Eichel 1+ pt, ANA −1.5 NO (ANA won 3–1, a 2-goal margin).
  - U_S7SVMUUQQ (5:04 PM PT): NHL 3/5 moneylines. Misses: MIN ML (lost 3–9) and NSH ML (lost 2–3 in the SO).
  - These are untracked tickets with no model inputs, so they say nothing about model calibration. LAK 9–3 MIN and the NSH shootout loss were the upsets.
- **Dabble:** no Dec 22 NHL slips found (`research/dabble_tracking/slips/` has only the Dec 23 capture blocker for Dec 20–23).
- **Selection misses / fix warranted?** No. There were no model-priced NHL legs, and the two live misses are single events on skill players. No OOS-testable fix is warranted from Dec 22 alone.

## 3. Today's pre-slate audit (pulled 11:56–11:57 AM PT)
- **Schedule:** 0 NHL games on Dec 23, 24 and 25 (api-web; ESPN scoreboard 0 events). **B2B flags: none applicable**, because no team plays today. After the 3-day break, no team on Dec 26 is on a B2B either.
- **DailyFaceoff** `starting-goalies/2026-12-23`: HTTP 200, `data` empty (0 games). For reference, DFO for Dec 26 lists 11 games with projected goalies but **no status** (Confirmed/Likely/Unconfirmed all null): TBL Vasilevskiy @ FLA Markstrom; WPG Skinner @ MIN Wallstedt; DET Postava @ NSH Saros; NJD Hellebuyck @ BUF Ellis; TOR Stolarz @ MTL Dobes; PIT Murashov @ CAR Kochetkov; NYI Varlamov @ BOS Swayman; CBJ Greaves @ WSH Thompson; VGK Hart @ SJS Nedeljkovic; UTA Vejmelka @ LAK Forsberg; VAN Merilainen @ CGY Wolf. These are projections only.
- **ESPN injuries** (11:57 AM PT, 114 players, 83 IR / 23 DTD / 8 Out; raw `espn_inj_1223.json`). Updates since Dec 21 PT include: Pettersson (VAN) Out; Michkov (PHI) DTD; Hagel (TBL) IR, Seguin (DAL) IR, Tippett (PHI) IR, Bauer (WPG) IR; Robertson (DAL), Misa (SJS), Evans (SEA), Voronkov (CBJ) DTD; Terry (ANA) Out; Knight (CHI, G) DTD; and a batch of DTD entries time-stamped Dec 23 4:24 AM PT (Borgen BOS, Kulich and Luukkonen BUF, Parekh CGY, Fantilli CBJ, Chiarot DET, Fiala LAK, Demidov MTL, Sorokin NYI, Malkin and Girard PIT, Stenberg SJS, Andersson and Olofsson VGK, Daws and Salomonsson WPG). None matters today because there are no games. Re-check them for Dec 26.
- **Predictions:** `data/predictions/nhl_2026-12-23.json` does not exist (expected, no games). The latest NHL forecast is `nhl_2026-12-21.json` (generated Dec 21 2:12 PM PT, features_asof 2026-12-15).
- **Leg grades:** no active or candidate NHL legs for Dec 23. KEEP 0 / DEMOTE 0 / DROP 0.

## 4. Research checkpoint: `research/nhl/oos_ptsno_sog_stale_2026-12-23/`
Script `run.py`, results `results.json`, band rows `points_no_band_rows.csv`. Hypotheses, periods and promotion rules are in the script docstring, written before outcomes were computed. Data: 49 canonical prediction slates (Oct 21–Dec 21), 102,887 player-line rows for players who played, joined to the refreshed `nhl_games.pkl`. Periods: discovery Oct 21–Nov 30, holdout Dec 1–16, **forward Dec 17, 18, 21** (the only later dates with canonical prediction files; there are none for Dec 19, 20 or 22). Bootstrap CIs are clustered by game, 1000 reps, seed 23.

**A. Forward check of the Dec 17 points-NO overconfidence candidate** (raw model p 0.80–0.97):
| Period | n (games) | hit | mean p | bias pts | 95% CI |
|---|---|---|---|---|---|
| discovery | 8630 (245) | 0.8889 | 0.9046 | −1.57 | −2.52 to −0.68 |
| holdout | 3359 (95) | 0.8863 | 0.9064 | −2.01 | −3.49 to −0.66 |
| forward | 744 (21) | 0.9099 | 0.9095 | **+0.04** | −3.42 to +2.87 |
After the planner shrink (×0.9863), the residual for p_cal < 0.88 is −1.25 (discovery), −2.38 (holdout) and **+1.58** (forward, CI −4.27 to +6.83). The forward period does not confirm the candidate. **NOT PROMOTED.** The Dec 17 advice (treat NO legs with p_cal < 0.88 and edge under ~2.5 pts as no-edge) stays a caution only. Re-test after Dec 26–31 adds forward slates.

**B. SOG calibration** (P(SOG ≤ line), lines 0.5–4.5). Bias = under hit rate − mean model under p:
| Under-p band | discovery | holdout | forward |
|---|---|---|---|
| 0.05–0.20 | −1.23 | −0.23 | −1.11 |
| 0.20–0.40 | +0.19 | −2.21 | −2.19 |
| 0.40–0.60 | −1.21 | −0.63 | −3.97 |
| 0.60–0.80 | −0.62 | −3.24 | −3.30 |
| 0.80–0.97 | −0.83 (CI −1.44 to −0.22) | −1.66 (CI −2.69 to −0.71) | −1.55 (CI −4.30 to +1.19) |
| all | −0.66 | −1.46 | −1.78 |
| line 1.5 | −1.38 | −2.94 | −2.81 (CI −5.57 to −0.20) |
The model leans slightly high on SOG unders in every period. Line 1.5 unders and the 0.80–0.97 band have the same sign throughout, but discovery is under 2 pts and the forward CIs are wide. **NOT PROMOTED.** Watch item: SOG under / NO legs may be ~1–2 pts overconfident.

**C. Feature staleness** (points-NO band; stale = features_asof ≥ 3 days before the slate): stale minus fresh bias is +0.36 (discovery), +2.35 (holdout) and −5.97 (forward, CI −12.0 to −0.84). The sign flips, so **NOT PROMOTED**. Staleness is not shown to hurt calibration, but the forward stale sample is only Dec 18 and Dec 21.

Nothing is promoted. No production source was changed.

## Files (this commit)
research/nhl/daily_audit_2026-12-23.md, research/nhl/refresh_forward_lastrun.json (refreshed by hand from today's run output, because refresh_forward.py only prints its report and does not write this file), research/nhl/pregame_2026-12-23/* (schedules Dec 21–27, scores, Dec 22 boxscores, DFO Dec 23 and Dec 26, ESPN injuries and scoreboard, refresh log, backup of previous lastrun, Dec 22 NHL leg grades, small helper scripts), research/nhl/oos_ptsno_sog_stale_2026-12-23/*. The cache backup `goalie_features_cache/_bak_20261223/` is git-ignored.
