# fwpool NHL Dec 9 no-model-p check (NHL Specialist, 2026-12-09 ~5:40 AM PT)

Code: research/live_snipe/dec08_hp/fwpool.py (owner: Bet Placer / dec08_hp).
- NHL series scanned: KXNHLGAME, KXNHLSPREAD, KXNHLTOTAL, KXNHLGOAL, KXNHLAST, KXNHLPTS.
- Model p for NHL comes ONLY from the rerun/predictions file (lines 96-111): data/predictions/nhl_<SLATE>_rerun.json else nhl_<SLATE>.json -> d['players'][name_lower] with v['team'], v['markets']['player_points']['pmf'], and only for KXNHLPTS (RRMK). Match key = player name from yes_sub_title "Name: N+", and v['team'] must be in rr_teams(game) = ESPN scoreboard abbreviations (NJ, SJ, LA).
- The pool.json/MOD route is disabled by default (STALE_NBANHL=1 loads cbbpool.json only), and pool.json NHL rows are KXNHLPTS only anyway.
- fwpool has NO path at all for NHL GAME/SPREAD/TOTAL, GOAL, or AST model p. Default ALLOW_MKT_FALLBACK=0 drops those as "no model p".

File: data/predictions/nhl_2026-12-09.json = byte-identical copy of nhl_2026-12-09_rerun.json (Issues Bot standalone run, generated 2026-12-08 18:03 PT). 137 players, 6 teams (DET 21, NJD 23, TOR 26, DAL 24, SJS 22, LAK 21), markets only player_shots_on_goal + player_points. Props-only. No game lines, goals, assists.

Real causes of the 42 drops:
1. GOAL/AST ladders: no model market exists (file has SOG + points only) -> ~all of the no-model legs (DET@NJ, TOR@DAL).
2. GAME/SPREAD/TOTAL: no served NHL game-line model. game_model.py says NHL v2 game forecasts retired; models/gamelines_certified.py probability() needs data/snapshots.db + data/master.db (live DBs) via history_freshness_nhl, and research/gamelines_certified_buckets.json has every nhl cell certified=False and expired 2026-11-06. There is no per-day game-line output file and no scheduled job for it.
3. Secondary bug (real, not the 42): team-abbr mismatch. Prediction file uses NJD/SJS/LAK; fwpool compares to ESPN NJ/SJ/LA. Only the Dec 8 SEASJ game was hand-aliased (RRTEAM). So NJD/SJS/LAK players' KXNHLPTS legs never match.
   One-line fix (code owner): in rr_p, change `v.get('team') not in rr_teams(lg,g)` to compare after normalising, e.g. `{'NJ':'NJD','SJ':'SJS','LA':'LAK','TB':'TBL'}`-mapped on both sides.
4. SJ@LA has no KXNHLPTS/GOAL/AST markets open yet at 5:40 AM PT (only GAME/SPREAD/TOTAL).

legs_match.py (read-only, public Kalshi GETs, no creds, no orders) emulates the fwpool filters with live asks: 56 no-model legs now (not 42; asks moved), KEPT with model p = 0 both as-is and with alias fix. The alias fix adds 45 PTS legs to "has model p" (DETNJ NJD side) but all are ask<0.78 (below floor) or PTS-NO (dropped by rule), so zero extra qualifying legs today.
