# Exp 205 SPEC (exploratory, hash-locked BEFORE any road/home hit-minus-ask number is computed): IDEA-268 road vs home on NBA over-side legs at cal p >= .80
Claimed Tue Dec 8 2026 (exact time in exp205_SHA256_spec.txt). Paper only; read-only; no builder change; m stays 333 structural.
## Pre-seen disclosure
Counts only (no outcomes): the Dec 8 10:02 AM PT tracker set has 2,455 non-seed NBA player-prop graded legs (860 YES, 1,595 NO); at cal p >= .80, YES legs by tip date Dec 3/4/5/6/7 = 78/59/55/162/119 (Dec 4+ = 395), NO = 188/129/129/376/254 (Dec 4+ = 888); road legs are about half. No hit, ask or road-minus-home number was computed.
## Data (read-only)
Same reconstruction as Exp 202 (exp202_tilt.build on report_2026-12-08.json; must give 7,280 graded). Population: non-seed graded legs, sport nba, market startswith 'player_', side yes (OVER; NBA prop YES = player at or above threshold), cal_p >= 0.80, tip date (PT) >= 2026-12-04. Road = the leg's team is the first (away) team of 'teams' (AWAY@HOME); home otherwise. Placebo: same filters with side no (cal_p >= .80).
Statistic per leg: u = y - ask - fee (fee = the logged taker fee at ask; equals the per-contract P&L of buying at the last pre-tip ask). Cell mean = mean u. Road minus home = mean(u | road) - mean(u | home), in pp.
PRIMARY = all rungs (the idea does not ask for one rung); game-clustered bootstrap B=2000, seed 20261208, resample games (sport:game_id) with replacement, percentile CIs at 95% and 90%. SENSITIVITY: one rung per (game, player, market, side) by seeded draw (seed 20261207, as Exp 202); and cal p >= .85.
Also reported: raw hit minus ask (no fee) road/home; cell n; n_games; per-date legs; difference-in-difference (over road-minus-home minus placebo road-minus-home) with CI; the share of home/road by market.
## Bar (idea text, as briefed)
Road minus home <= -2pp AND the CI upper < 0 (95% CI; 90% also shown) AND n_legs >= 300 AND n_days >= 5 AND n_games >= 40; and the placebo NO side not the same sign and size (here: placebo road-minus-home not <= -1pp with CI upper < 0). IDEA-56 fields and TOO SHORT (n_days < 14) / TOO THIN (CI width > 12pp) on every number.
## Files
exp205_spec..., exp205_road_home.py, exp205_road_home_results.json, exp205_road_home_run.log, SHA files; bookkeeping. git add -N then git commit --only; never push; never stage exp22_scout40_results.json.
