# NHL Specialist daily audit — Thursday 2026-12-17 (PT)

Run 11:55 AM–12:05 PM PT. Zero DB: no master.db, snapshots.db, odds_hist.db or pm.db was opened. :8787 and protected processes were not touched, and predict_daily.py was not run. All sources were free plain fetches (api-web.nhle.com, api.nhle.com, DailyFaceoff, ESPN). No Firecrawl. Raw pulls are in `research/nhl/pregame_2026-12-17/`.

## ACTIONABLE summary
1. **Bug fixed in our lane:** the `api.nhle.com/stats/rest` per-game endpoints (goalie/summary, skater/timeonice, skater/summary) now return HTTP 400 "Unsupported request (GAME_OR_PLAYER_ID / SEASON / GAME_TYPE / SORT / GAME_DATE)" for every filtered query. Because of this, `refresh_forward.py` crashed, and the forward caches had been stuck at 2026-12-08. I added a boxscore fallback (api-web `gamecenter/<id>/boxscore`). The caches now run through 2026-12-16. Caveat: boxscores have no EV/PP time-on-ice split, so `ev`, `pp`, `pp_share` and `ev_rank` are NaN for the Dec 9–16 skater rows. Any PP/TOI-share consumer that reads `research/nhl/goalie_features_cache/nhl_games.pkl` will see missing values for those dates. They are left missing, not imputed. Other lanes that call the stats REST per-game endpoints will hit the same 400.
2. **Calibration finding (candidate, not promoted):** served NHL points-NO legs are overconfident. With raw model p from 0.80 to 0.97, the hit rate came in 1.6 pts below model p on discovery (Oct 21–Nov 30; CI −2.5 to −0.5) and 2.0 pts below on holdout (Dec 1–16; CI −3.5 to −0.5). The slate planner's `family_table_shrink` (p_cal = 0.9863 × model_p) removes only about 1.2 pts. After that shrink, a residual of −1.2 to −2.6 pts remains, with the same sign in both periods, in the p_cal 0.78–0.88 band. The CIs include 0, so this is **not a verified fix**. Recommendation: treat NO legs with p_cal < 0.88 whose edge over the ask is under about 2.5 pts as no-edge.
3. **Today's leg grades:** no Kalshi or Dabble NHL legs have been placed for Dec 17 so far. I graded the 121-leg slate-planner candidate pool (`research/slate_planner/2026-12-17_leg_pool.csv`, all points NO): **KEEP 71 / DEMOTE 50 / DROP 0**. No pool player is out.
4. **Forecast freshness:** `data/predictions/nhl_2026-12-17.json` was generated 2026-12-16 7:36 AM PT (`features_asof` 2026-12-15). That is about 32 h before the first puck. No team on today's slate played Dec 16, so no game results are missing from the features. The file still has no goalie, lineup or injury inputs.

No verified actionable betting edge today.

## 1. Post-slate refresh
- `python3 research/nhl/refresh_forward.py --since 2026-12-16`: I read the script and `goalie_flags.py` first. They touch no DB. Their only inputs are the NHL APIs and `research/nhl/goalie_features_cache/` plus a read of `research/matchup_features/scratch_nhl_games.pkl`, which is used only when the cache is missing. They write only to `research/nhl/goalie_features_cache/`, which is git-ignored. Nothing is written outside research/nhl.
- First run: crashed on HTTP 400 (see above). Before patching, I backed up the caches to `goalie_features_cache/_bak_20261217/`.
- Patched run (12:02 PM PT, `pregame_2026-12-17/refresh_run_1217.json`): window Dec 6–17, 75 completed games, source `boxscore_fallback (stats REST HTTP 400)`.
  - goalie cache: 1044 → 1164 rows, 495 → 550 games, max date 2026-12-08 → **2026-12-16**. No completed game is missing goalie rows, and every one of the 110 new team-games has exactly 1 starter.
  - nhl_games cache: 17819 → 19799 rows, dates 12-09…12-16 added, points coverage 1.0 on every date.
  - team_goalie_flags: 6348 team-games, 3174 games, max 2026-12-16.
  - The fallback never overwrites rows that already came from stats REST. Goalie full names come from api-web rosters.

## 2. Yesterday (Dec 16) review
Slate results (api-web boxscores): NYR 2 @ PHI 4, NYI 3 @ COL 5, VAN 2 @ ANA 4, SJS 4 @ VGK 3 (shootout). Grades are in `pregame_2026-12-17/dec16_nhl_legs_graded.json`.
- 68 unique NHL Kalshi legs across 13 placed tickets (receipts in `data/real_bets/dec16_*`). There were no Dabble NHL slips.
- **Pregame model legs (points NO, with model_p): 28/29 won.** Mean model_p was 0.924, mean p_cal 0.911, mean ask 0.907, and the realized hit rate was 0.966. That is no sign of overconfidence, though the sample is small. The one loss was **Nicolas Roy 2+ pts NO** (COL, model_p 0.946, ask 0.90). Roy is a bottom-six C who scored 3 points in 11:48 TOI in a 5–3 game. That looks like ordinary variance, not a selection error. It went 1 leg deep in D16_NBANCAAB_1000 and R2. No fix is warranted.
- **Live in-game legs (no model p, placed at your request, unmodeled): 30/39 won (0.769) against a mean ask of 0.827**, about 6 pts under price. The NHL busts were Sennecke 1+ ast NO, Gauthier 1+ goal NO, Sherwood, Toffoli, Barbashev and Solberg 1+ pt NO, ANA −1.5 NO, NYI@COL total 8+ NO, and VGK ML (lost in the shootout). By market: live 1+ point NO went 5/9 against a mean ask of 0.816, and live 1+ goal NO went 15/16. D16_LIVE_1000 and D16_LIVE_500 each had 7 NHL losses, D16_LIVE_40P had 7 and D16_LIVE_HI had 1. D16_LIVE_HI2, MIX85_500, R1, D16_250 and D16_500 had no NHL losses.
  - Takeaway (not OOS-tested): in-game "1+ point NO" legs at asks around 0.73–0.82 were the weak spot. n=9 and the legs are correlated within games, so this is not testable yet. Logging these live legs with their quote time and game clock would make a later test possible.
- Settlement note: `KXNHLTOTAL-26DEC16SJVGK-7` (Over 6.5, YES) was graded WIN on the official 4–3 final. The game was 3–3 after OT, so the result depends on whether Kalshi counts the shootout goal.
- Dec 16 near-tip sidecar: it ran only once, at 8:38 PM PT with `--force`, after every game had started. DFO and ESPN were not captured, and all 184 players are "not evaluated". So no pregame gate output exists for Dec 16. The T-90/T-30 window runs did not produce a Dec 16 file before puck drop.
- Ticker parse note: the number in a Kalshi player code is not always the sweater number. For example, NYIVEKLUND73 is Eklund #38 and ANAAWAHLBERG92 is Wahlberg #24. My grader matched these 2 by name; both were 0 points, so both legs won.

## 3. Today's pre-slate audit (pulled 11:56 AM PT)
### Schedule (api-web), with goalies (DFO 11:56 AM PT) and B2B
| Game (PT) | Away G | Home G | Notes |
|---|---|---|---|
| STL @ BOS 4:00 | Joel Hofer (no status; 13-9-3, .918) | Jeremy Swayman **Confirmed** (.891; .870 over his last 16) | BOS: **Pastrnak activated from IR**, H. Lindholm to IR today. STL: Robert Thomas DTD (may play) |
| CGY @ TBL 4:00 | Dustin Wolf **Confirmed** (.878) | **Dennis Hildeby Confirmed** (backup; .867, 5-3-1) | **Vasilevskiy OUT** (injured last game). **Kucherov game-time decision** |
| LAK @ PIT 4:00 | Darcy Kuemper **Likely** (.890; 3–4 GA in each of his last 6) | **Sergei Murashov Confirmed** (rookie; .957 over a 3-game win streak) | PIT: Lizotte OUT, Pickering OUT |
| DET @ WSH 4:00 | Michal Postava **Confirmed** (recalled; shutout in his last start) | Logan Thompson **Likely** (.923 over his last 7) | WSH: **Boone Jenner OUT**. DET: Rasmussen OUT, Gibson DTD, Montembeault conditioning |
| SEA @ CBJ 4:00 | Philipp Grubauer (no status; .899) | **Cam Talbot Confirmed** (over Greaves) | — |
| TOR @ NJD 4:30 | Anthony Stolarz (no status; .909) | Connor Hellebuyck **Likely** (15-2-0, .911) | — |
| DAL @ EDM 5:00 | **Casey DeSmith Confirmed** (backup; .875, 2-4-1, 1 game in 3 weeks) | Devon Levi **Confirmed** (.901) | DAL Oettinger not starting; Myers OUT |
| CAR @ UTA 6:00 | Brandon Bussi **Likely** (7 straight wins, .936) | Karel Vejmelka **Likely** (.940 over his last 3) | UTA: Sergachev game-time decision (ESPN status still IR) |

- **B2B:** none. The Dec 16 teams (NYR, PHI, NYI, COL, VAN, ANA, SJS, VGK) are not on today's slate.
- **Goalie changes since the 8:40 PM PT Dec 16 sidecar:** TBL Vasilevskiy → Hildeby, PIT Silovs → Murashov, CBJ Greaves → Talbot, DAL Oettinger → DeSmith. All four were known by morning skate and are not late flips.
- **ESPN injuries** (104 players league-wide, raw `espn_inj_1156.json`): the slate-relevant OUT and IR players are in the sidecar DROP list (39). DTD: Robert Thomas (STL), Kucherov (TBL), Gibson (DET G).
- Sidecar check: Sergachev is DROPped because ESPN still lists him as "Injured Reserve", but the ESPN note says he is a game-time decision. He is not in the leg pool, so no leg is affected.
- **Near-tip sidecar:** I read `near_tip_sidecar.py` before running it. It is zero-DB: it reads only the predictions JSON and writes atomically to research/nhl/near_tip. I ran it with `--date 2026-12-17 --force` at 11:57 AM PT. Result: 8/8 games refreshed, DFO ok, ESPN ok, players DROP 39 / DEMOTE 2 (Thomas and Kucherov, DTD) / KEEP 326. A copy is in `pregame_2026-12-17/sidecar_nhl_near_tip_2026-12-17_1157.*`. It needs a fresh run inside T-90 and T-30 (first pucks at 4:00 PM PT).
- **Predictions file:** `data/predictions/nhl_2026-12-17.json` was generated 2026-12-16T15:36:18Z (7:36 AM PT Dec 16), model `nhl-p0-cv-selected`, 367 players across 16 teams. Every market row carries the flag "vacated: snapshots missing/stale (>12h)", and all `vacated_adj` values are 0. It has roster candidates only and no confirmed lineups.
- **Line, PP1 and TOI shifts:** PP TOI is not available this round, because the stats REST outage removes the EV/PP split. The qualitative shifts that matter are Pastrnak back (BOS PP1/top-six usage moves to him; BOS NO legs slightly worse for linemates who gain from his assists, better for players he bumps down), Jenner out (WSH C depth moves up), Rasmussen out (DET), Lizotte out (PIT), and a possible Kucherov return (TBL PP1).
- **Alt lines:** the pool's quotes are from 9:03 AM PT. There is no fresh Kalshi pull in this lane, so alt-line edges are not re-priced here.

### Leg grades: 121-leg slate-planner pool (none placed yet)
Full per-leg table: `oos_goalie_ptsno_2026-12-17/today_pool_recheck.json` (fields `grade`, `edge_pts`, `adj_edge_pts`, `context`, `last10_no_rate`).
- **DROP 0.** No pool player is OUT, IR or DTD on ESPN, and the sidecar marked all 121 KEEP.
- **DEMOTE 50.**
  - 48 legs whose edge over the 9:03 AM ask turns ≤ 0 after the holdout residual calibration (section 4). Examples: Nemec, Lindell, Lohrei, Luke Hughes, Matt Roy, Trevor Moore, Montour, Seider, Evangelista, Rodrigues, Girgensons. Many of these were already negative before the adjustment.
  - Plus **Cole Hutson (WSH 1.5 NO)**: he had 2+ points in 5 of his last 10 games, against p_cal 0.858 and an ask of 0.72.
  - Plus **Ryan Leonard (WSH 1.5 NO)**: last-10 NO rate 0.6, against p_cal 0.875 and an ask of 0.80.
  - For both, recent form and the market point the same way, against the model.
- **KEEP 71.** These are the legs with positive edge after adjustment, mostly CAR@UTA, WSH, PIT, TOR/NJD and SEA@CBJ. Largest gap: Victor Hedman 0.5 NO (p_cal 0.837, ask 0.62, 0 points in his last 10), but a Kucherov return would raise his PP role. Confirm Kucherov's status before using it.
- **Goalie context (informational only; the OOS test below found no differential effect):** CGY skaters face Hildeby, EDM skaters face DeSmith, SEA face Talbot, LAK face Murashov. Under the current rules this is not a reason to DEMOTE.
- The Nov 28 cap (1 NHL points-NO leg per ticket) still applies.

## 4. Research checkpoint: OOS points-NO calibration and goalie context
Script `oos_goalie_ptsno_2026-12-17/run.py`, results in `results.json`. Hypotheses, periods and the promotion rule were written into the script docstring before outcomes were read.
- Data: 46 canonical prediction files (Oct 21–Dec 16, all `nhl-p0-cv-selected`, training cutoff Oct 19, so every slate is out of sample). 36,321 player-line rows where the player played, joined to boxscore outcomes and goalie flags. In the 0.80–0.97 band, n = 11,989 (340 games). Bootstrap CIs are clustered by game.
- Raw calibration by band (all periods): 0.80–0.85 −2.8 pts (CI −4.5 to −1.1), 0.85–0.90 −2.7 (CI −4.4 to −1.2), 0.90–0.95 −1.2 (CI −2.3 to −0.2), 0.95–0.97 −0.7 (CI −1.5 to +0.1). Line 2.5 on holdout: −3.0 (CI −5.9 to −0.3).
- After the planner's ×0.9863 shrink, residual by p_cal band:

  | p_cal band | Discovery | Holdout |
  |---|---|---|
  | 0.78–0.84 | −1.2 | −2.2 |
  | 0.84–0.88 | −1.3 | −2.6 |
  | 0.88–0.92 | −0.7 | +0.6 |
  | 0.92–0.96 | +0.7 | 0.0 |

  All CIs include 0. **Candidate only:** a band-specific recalibration below 0.88 needs about 2–3 more weeks of holdout before it can be promoted.
- H1, opposing starter is a backup: −1.31 pts on holdout vs −2.43 for the control. **NO EDGE.** This repeats the Dec 8 result.
- H2, opposing goalie in the bottom tercile for quality: discovery −3.51 vs control −0.57, but holdout −1.91 vs control −2.06. **NO EDGE**, because it did not replicate.
- H3, own team on a B2B: **NO EDGE**.
- Nothing is promoted. No production source was changed.

## Files (this commit)
research/nhl/daily_audit_2026-12-17.md, research/nhl/refresh_forward.py (boxscore fallback), research/nhl/refresh_forward_lastrun.json, research/nhl/pregame_2026-12-17/* (schedule, DFO, ESPN, boxscores, refresh log, Dec 16 leg grades, sidecar copy), research/nhl/oos_goalie_ptsno_2026-12-17/*.
