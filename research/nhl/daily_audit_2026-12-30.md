# Daily NHL Specialist Audit — Wednesday, 2026-12-30 (PT)

Run: 2026-12-30 ~11:56 AM–12:15 PM PT (first puck drop WSH @ NYI 1:00 PM PT).
Hard rules: no live DB access, no protected process / `:8787` touches, no edits outside `research/nhl/`, no recursive scans over `data/` or `*.db`.
Gap note: no daily audit files for Dec 27–29; this run caught the caches up over Dec 26–29.

## Executive Summary
1. **Cache incident found and fixed.** `refresh_forward.py --since 2026-12-26` first **crashed** (`FileNotFoundError goalie_games_20242025.json`). The git-ignored `goalie_features_cache/` had lost the 2024-25 and 2025-26 goalie season files (`_bak_*` dirs are stamped 04:37 today, so a cleanup pass probably ran then). Because the 2026-27 file was also missing, that run re-seeded it with only the 10-day window (193 rows). `team_goalie_flags.pkl` was frozen at Dec 22.
   - **Fix:** new `research/nhl/rebuild_goalie_season.py` rebuilds season files from api-web boxscores (stats REST still returns HTTP 400 "Unsupported request (SEASON)"). Rebuilt: 20242025 = 1,312 games / 2,764 rows; 20252026 = 1,312 / 2,768; 20262027 = 636 / 1,348 (through Dec 29; the season opened Sep 29).
   - Re-ran the refresh: exit 0. Goalie cache 636 games, skater cache 22,895 rows / 636 games, `team_goalie_flags.pkl` 6,520 team-games, **all through 2026-12-29**.
   - **Parity vs the Dec 26 flags** (6,448 overlapping rows, 0 missing): starter / b2b / team_b2b match 100%; g_sv_reg / g_q max diff 0.0015 (mean 2e-5); g_shots_prior mean diff 1.2 shots (boxscore vs stats-REST shot counts); start_share max 0.067. starter_name differs on 33% of rows because prior-season boxscore names come from the short default name (playerId is unchanged). For the Strategy Lab exp209 consumers this is effectively the same, but they will now see Dec 23–29 rows.
2. **Post-slate (Dec 29, 11 games, 69 goals = 6.3/gm).** No Kalshi or Dabble NHL legs were active Dec 29 (Kalshi combos ledger has no NHL legs that day; no NHL lines in today's Dabble grading log). Calibration of `nhl_2026-12-29.json` vs actuals (n=390 skaters with TOI):
   - SOG mean 1.475 predicted vs 1.559 actual. SOG o1.5: 40.8% predicted vs 43.6% actual. o2.5: 19.8% vs 21.0%. o3.5: 8.8% vs 9.5%.
   - Points o0.5: **33.3% predicted vs 43.6% actual (+10.3 pt)**. Points o1.5: 7.7% vs 9.5%.
   - **Forward Dec 26–29 (4 slates, n=1,284):** points o0.5 **+4.3 pt under-predicted** (Dec 26 +1.0, Dec 27 −1.8, Dec 28 +6.0, Dec 29 +10.3). SOG o1.5 +1.1 pt, o2.5 +1.3 pt.
   - Read: the miss is driven by two high-scoring nights, not a structural break. Watch item, nothing to act on yet: hold points-NO legs to the stricter gates. Do not add new points-NO exposure based on the model alone until the forward gap is back under ±3 pt over 6+ slates.
3. **Today's slate (5 games).**
   | Time PT | Game | Away G (DFO) | Home G (DFO) | B2B |
   |---|---|---|---|---|
   | 1:00 PM | WSH @ NYI | Logan Thompson **Confirmed** (.893) | Ilya Sorokin **Confirmed** (.918), back from injury | — |
   | 4:00 PM | BUF @ FLA | Ukko-Pekka Luukkonen **Confirmed** (.888), back from injury | Jacob Markstrom **Confirmed** (.902) | — |
   | 4:30 PM | EDM @ BOS | Devon Levi Likely (.905) | Michael DiPietro **Confirmed** (.924) | — |
   | 6:30 PM | SEA @ VAN | Joey Daccord Unconfirmed (.874) | Leevi Merilainen Likely (.882) | **SEA 2nd night** (Grubauer started Dec 29 vs PHI) |
   | 7:00 PM | TOR @ LAK | Sergei Bobrovsky Unconfirmed (.881) | Anton Forsberg **Confirmed** (.907) | **TOR 2nd night** (Stolarz started Dec 29 at ANA) |
   - ESPN injuries for today's teams: **BUF RW Jack Quinn OUT (new today)**, **BUF C Josh Norris OUT (Dec 29)**, BUF D Mattias Samuelsson IR. **EDM D Shakir Mukhamadullin IR (new today)**; EDM Zach Hyman and G Frederik Andersen remain IR. **VAN C Elias Pettersson IR (Dec 27)**, Jake DeBrusk and Filip Chytil IR, LW Arshdeep Bains DTD. **WSH RW Jordan Kyrou DTD**. LAK D Mikey Anderson IR, G Darcy Kuemper IR. NYI Bo Horvat IR. SEA D Ryker Evans IR.
   - **Forecast freshness:** `nhl_2026-12-30.json` generated 4:01 AM PT, 234 players, features_asof Dec 28 (280 market rows) / Dec 29 (188). `split_toi_fallback_used` on 452/468 rows (PP TOI still NaN, known). Model note: the v3 goalie prior defaults to .900 when it has no cached pregame confirmation, so Sorokin (.918) and DiPietro (.924) are under-credited and Luukkonen / Daccord / Bobrovsky are over-credited. This is a known model limit; nothing to change today.
4. **Active NHL legs (Kalshi):** one unique leg, **EDM team total NO over 5.5** (`KXNHLTEAMTOTAL-26DEC30EDMBOS-EDM6`, side no), across 4 filled tickets: D30_GB214_LIVE_500X, D30_GB214_LIVE_1000X, D30_GB214_LIVE_RETRY_250X, D30_TRUEMAX_1000X (~$2.50 each).
   - **KEEP.** EDM 2026-27: 3.27 GF/gm (excluding empty-net goals), 6+ in 4.9% of 41 games, L10 = 3,5,3,1,1,4,3,3,4,2. Hyman is out. Confirmed BOS starter DiPietro is .924 with 1 GA on 34 shots Dec 27. No late goalie or lineup change hurts this leg. No Dabble NHL legs today.
5. **OOS research checkpoint:** the cache rebuild plus the Dec 26–29 forward calibration slice (`pregame_2026-12-30/calib_fwd.json`). **Nothing promoted.** Next: with the goalie flags current again, test whether swapping the .900 default goalie prior for the shrunk `g_sv_reg` of the DFO-confirmed starter improves points/SOG log-loss out of sample (Dec holdout + forward).

## Actionable flags
- Live-leg flag: none (the one live NHL leg is KEEP).
- Bug, fixed in my lane: lost goalie season caches, rebuilt and verified as above. Upstream still open: `api.nhle.com` stats REST returns HTTP 400 for every filtered query, so the boxscore fallback stays required (no EV/PP TOI split, so `pp_share` stays NaN).

## Artifacts
- `research/nhl/rebuild_goalie_season.py` (new)
- `research/nhl/pregame_2026-12-30/`: DFO html, ESPN injuries, Dec 29 scores, refresh logs (1230 crash, 1230b, 1230c), rebuild logs, `flags_rebuild_parity.txt`, `calib_1229.{py,json}`, `calib_fwd.{py,json}`
- `research/nhl/refresh_forward_lastrun.json` (updated)
