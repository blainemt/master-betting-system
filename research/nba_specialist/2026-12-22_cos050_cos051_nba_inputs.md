# NBA inputs for CoS-050 (physicality matchups) and CoS-051 (favored-team alt-spread cushions)

NBA Specialist, Tue Dec 22 2026, written about 9:35-10:05 PM PT. Paper research only. No protected DB, recorder, :8787 app, forever2.sh or git-tracked source was opened or changed. No recursive scan of `data/` or `*.db` was run (targeted `ls` and specific file reads only). Kalshi and ESPN were read through public read-only GET endpoints. Scratch scripts and raw pulls are in `/workspace/ns4_cos/` (outside the repo).

Owners: Matchup Engineer owns CoS-050 and Strategy Lab owns CoS-051. This file is inputs only, not a model build.

---

## PART 1: CoS-050 NBA physicality matchup features (for Matchup Engineer)

### 1.0 Inventory of what is on disk (verified)

| Source | Path | Coverage (verified) | Useful fields (verified) |
|---|---|---|---|
| Player-game features (as-of) | `data/nba_factors/player_features.pkl` | 79,146 player-games, 801 pids, 2023-10-24 to 2026-10-20 (2026-27 opener only, 41 rows) | `height` (in), `weight` (lb), `pos`, `posg` (G/F/C), `arch`, `opp_pos_height`, `height_delta_pos`, `team_height_delta`, `t_team_height`, `ot_team_height`, `p_fta_rate`, `p_pf36`, `p_tpa_share`, `p_ft_long`, `crew_index`, `crew_z`, `crew_x_fta`, `ot_fta_allowed`, `ot_fta_drawn`, `ot_blk_rate`, `ot_oreb_pct`, `ot_dreb_pct`, `dvp_posg_*`, `dvp_arch_*`, `opp_vacated_min`, `reb_channel_ratio`, raw box `fta fga ftm fgm tpa oreb dreb blk pf min starter` |
| Team-game features (as-of) | `data/nba_factors/team_games.pkl` | 7,390 team-games, 2023-24 to 2026-27 opener | `team_height`, `o_team_height`, `t_team_height`, `fta`, `o_fta`, `pf`, `oreb`, `fta_allowed`, `fta_drawn`, `t_fta_allowed`, `t_fta_drawn`, `blk_rate`, `t_blk_rate`, `oreb_pct`, `dreb_pct`, `poss` |
| ESPN athlete bios | `data/nba_factors/athletes/*.json` (826 files) | static | `id`, `height`, `weight`, `dateOfBirth`, `position.abbreviation` |
| ESPN rosters (dated) | `data/raw/nba_v2/rosters/<date>/<teamid>.json` | 24 dated folders, 2026-11-25 to 2026-12-22; union = 535 players, 0 missing height/weight; covers 499 of 501 players in hist_box | `athletes[].id`, `height`, `weight`, `displayHeight`, `position.abbreviation` (G/F/C). Live equivalent: `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/{id}/roster` (checked, returns height/weight) |
| ESPN box (compact) | `data/raw/nba_v2/box/<eid>.json` | 299 games, 2026-10-20 to 2026-12-22 | player `statistics[].keys`: `minutes, points, fieldGoalsMade-fieldGoalsAttempted, threePointFieldGoalsMade-threePointFieldGoalsAttempted, freeThrowsMade-freeThrowsAttempted, rebounds, assists, turnovers, steals, blocks, offensiveRebounds, defensiveRebounds, fouls, plusMinus`; `starter`, `didNotPlay`; `athlete.position.abbreviation`; team stats incl. `pointsInPaint`, `fastBreakPoints`, `offensiveRebounds`, `fouls`, `blocks`, `freeThrowsMade-freeThrowsAttempted` |
| ESPN box (2026-27 partial) | `data/raw/nba_box/<eid>.json` | 173 games, 2026-11-19 to 2026-12-16 | same ESPN box format |
| ESPN full summaries + PBP | `data/raw/nba_v2/summary/<eid>.json` | 342 games, 2026-10-20 to 2026-12-22 | `plays[]` with `type.text`, `text`, `coordinate.x/y`, `shootingPlay`, `scoringPlay`, `pointsAttempted`, `participants[].athlete.id`, `team.id`; `boxscore.teams[].statistics` has `pointsInPaint` in 342/342; `pickcenter` (DraftKings spread) in 342/342; `officials` |
| ESPN PBP slim (prior season) | `data/nba_factors/summary_slim/<eid>.json` | 1,237 games, 2025-10-21 to 2026-10-20 | compact keys `p, c, t, x, h, a, tm, ath`; `x` is play text with shot distance ("makes 13-foot two point shot"); **no coordinates** |
| Forward logger box | `research/nba_specialist/forward_logger/data/hist_box.jsonl` | 396 games, 2026-10-20 to 2026-12-16 | only `pid, name, team, min, starter, PTS, REB, AST, 3PT`. **No FTA, BLK, PF, OREB**, so not usable for physicality; use `data/raw/nba_v2/box` instead |
| Injuries (pregame snapshots) | `data/raw/nba_v2/injuries/<date>[_T<hhmm>].json` (199 files); official NBA PDF cache `research/nba_specialist/forward_logger/cache/injury_pdf/Injury-Report_<date>_<hh>_<mm><AM/PM>.pdf`; logger `logs/<date>/injuries.jsonl` | ESPN: `injuries[].injuries[].status` (Out / Day-To-Day), athlete id only inside `athlete.links[].href` (`/_/id/<pid>/`), `details.returnDate`. Official PDF columns: Game Date, Game Time, Matchup, Team, Player Name, Current Status, Reason. Logger rows: `status`, `status_raw`, `source`, `source_stamp`, `captured_at_pt`, `minutes_to_tip` |
| Lineups (pregame snapshots) | logger `logs/<date>/lineups.jsonl` | Dec 17, 18, 21, 22 | `is_starter`, `starter_status` (expected/confirmed), `starter_source`, `nba_lineup_status`, `nba_roster_status`, `rw_is_starter`, `captured_at_pt`, `minutes_to_tip` |

Definitions from `research/nba_factors/FEATURES.md` (verified): every learned quantity uses only games strictly earlier than the target game (`shift(1)` before EWMA/cumsum). `p_fta_rate` = prior cumulative FTA/FGA, requires 200 prior minutes (`models/nba_situ/features.py` line 455). `p_pf36` = PF/36 padded with 50 games at 3.0. `opp_pos_height` = opponent minutes-weighted height in the player's position group (EWMA half-life 5). `height_delta_pos` = `height` − `opp_pos_height`. `ot_blk_rate` = opponent blocks per FGA faced. **`vacated_min` / `opp_vacated_min` are CLOSE_KNOWN** (use the target game's actual participation), so they are not valid for an open-time claim.

**Not available anywhere on disk:** wingspan / standing reach (confirmed absent from bios and rosters; `research/matchup_features/p2_size.py` says the same), defender matchup assignments, NBA.com tracking (drives, rim DFG%, touches). Position is only G/F/C in 2026-27 rosters.

**Gap to flag:** `player_features.pkl` stops at 2026-10-20. For 2026-27 games after the opener, rebuild the same as-of features from `data/raw/nba_v2/box` + `summary` + roster union, or use prior-season values carried forward. Do not treat the pkl as current.

### 1.1 Size / weight / position mismatches

| Feature | (a) Source | (b) Verified fields | (c) Props it should move most | (d) Leakage guard |
|---|---|---|---|---|
| Player height, weight | bios `data/nba_factors/athletes/<pid>.json`; current players `data/raw/nba_v2/rosters/*/<team>.json` | `height`, `weight`, `position.abbreviation` | REB, BLK, PTS (paint scorers) | static; fine |
| Position-group height gap | `player_features.pkl` | `opp_pos_height`, `height_delta_pos` (2.0% null) | REB, BLK | already as-of |
| Team height gap | `player_features.pkl`, `team_games.pkl` | `team_height_delta`, `t_team_height`, `ot_team_height` | REB, game margin | as-of |
| **Weight gap by position group (new)** | build: `weight` minus opponent minutes-weighted `weight` in same `posg` over opponent prior games | `weight` exists; no weight-delta column exists yet | REB, OREB, PF drawn | EWMA over opponent games with date < target |
| **Starting frontcourt size gap (new)** | build from pregame lineup snapshot (`lineups.jsonl` `is_starter`) + heights/weights; fallback = prior games' starters (`starter` in box, strictly prior) | `is_starter`, `starter_status`, `height`, `weight` | REB, BLK, paint PTS | only lineup snapshots captured before tip (`minutes_to_tip` > 0, `post_tip_capture` false); never the target box `starter` flag for open-time claims |
| Listed position | box `athlete.position.abbreviation`, `pos`, `posg` | verified | grouping only | use previous appearance's position (as v2 model does) |

Prior evidence: Matchup Engineer's `research/matchup_features/phase2_size.json` tested height `size_gap` on Dabble NBA props. Versus recalibrated baseline, reb/blk size term dBrier +0.00016 [-0.00017, +0.00047] fixed split and +0.00008 [-0.00012, +0.00027] walk-forward. **Height alone added nothing.** New size work should test weight and frontcourt-availability interactions, not height alone.

### 1.2 Paint physicality and rim pressure

| Feature | (a) Source | (b) Verified fields | (c) Props | (d) Leakage guard |
|---|---|---|---|---|
| Player FTr | `player_features.pkl` `p_fta_rate` (prior FTA/FGA); raw `fta`, `fga` in pkl and in `nba_v2/box` (`freeThrowsMade-freeThrowsAttempted`) | verified | PTS (FTA-driven), FTM | prior games only |
| Player FTA per 36 | build from `fta`, `min` | verified | PTS, FTM | prior games only |
| 2PA share | build: 1 − `tpa`/`fga` (`p_tpa_share` is the 3PA share) | verified | PTS | prior |
| Player rim-attempt share / rim FG% | 2026-27: `summary.plays[].coordinate` + `type.text`; 2025-26: distance parsed from slim `x` text | verified. Rim proxy used here: distance from (25, 5.25) ≤ 4 ft or "Dunk" in `type.text`. League check over 342 games: 11,748 rim attempts of 60,238 FGA (19.5%), rim FG 60.9%, 12.0% of rim attempts blocked | PTS, BLK (opponent rim protector) | prior games only |
| Team points in the paint | `nba_v2/box` / `summary` team stats `pointsInPaint` (342/342) | verified | team totals, PTS of paint scorers | prior |
| OREB% | `team_games.pkl` `oreb_pct`, `t_oreb_pct`, `ot_oreb_pct`; player `oreb` | verified | REB | as-of |
| Opponent paint points allowed, opponent OREB% allowed | mirror team fields from opponent rows (`o_*`) | `o_oreb`, `o_fta` verified; paint allowed = opponent's `pointsInPaint` in the same game, aggregated over prior games | REB, PTS | prior |
| PF drawn | not a box field. Derivable from PBP: a `Shooting Foul` play lists only the fouler in `participants`; the next `Free Throw` play lists the shooter (verified on summary 401937117) | derivable | PTS, FTM | prior |

### 1.3 Foul-drawing vs opponent foul rate

| Feature | (a) Source | (b) Verified fields | (c) Props | (d) Leakage guard |
|---|---|---|---|---|
| Player foul drawing | `p_fta_rate`; FTA/min from `fta`, `min` | verified | PTS YES on low alt lines, FTM | prior |
| Opponent FTA allowed / PF | `ot_fta_allowed` (per 100 poss), `team_games.pkl` `pf`, `fta_allowed` | verified | PTS, FTM | as-of |
| Interaction | player `p_fta_rate` × opponent `ot_fta_allowed` | both exist | PTS | as-of |
| Crew | `crew_index`, `crew_z`, `crew_x_fta`; `data/nba_factors/officials.pkl` (`gid`, `officials`) | verified | PTS, totals | crew is posted pregame, but historical assignment timing unverified; treat as close-known unless timestamped |
| Opponent rim protector / primary big foul trouble | build: share of prior games with `pf` ≥ 4 or ≥ 5, and `p_pf36`, for the opponent's starting C/PF | `pf`, `p_pf36` verified | opponent big's minutes/REB/BLK unders; opposing paint scorer PTS | prior |
| Defender-specific fouls | PBP shooting-foul plays (fouler id) | derivable | same | prior |

### 1.4 Rim-protector presence

| Feature | (a) Source | (b) Verified fields | (c) Props | (d) Leakage guard |
|---|---|---|---|---|
| Opponent rim protection rate | `ot_blk_rate` | verified | BLK, PTS at rim | as-of |
| Rim deterrence from PBP (new) | opponent rim FG% allowed and share of rim attempts blocked (computed above from `coordinate` + "blocks" in `text`; blocker is `participants[1]` on blocked shots, verified) | verified derivable for 2026-27; 2025-26 via distance text | PTS of rim attackers, BLK | prior |
| Opponent starting C/PF OUT or DTD | pregame injury snapshots: official PDF cache, `data/raw/nba_v2/injuries`, logger `injuries.jsonl`; lineup snapshot `lineups.jsonl` | verified fields above | opponent bigs' REB/BLK; opposing frontcourt REB; paint PTS | only reports/snapshots timestamped before tip; for historical tests use the archived snapshot, not final box participation |
| Thin frontcourt count (new) | number of opponent C/F rotation players (prior EWMA min ≥ 18) listed OUT in the pregame snapshot | build | REB, BLK, PTS | pregame snapshot only; do not use CLOSE_KNOWN `opp_vacated_min` for open-time claims |
| Kalshi targets | `KXNBABLK` (NBA Player Blocks) exists; 10 open markets at check time (only DAL@GSW still open tonight). `KXNBAFTM` (Player Free Throws Made) and `KXNBAPR` exist as series, 0 open at check time | verified via live `/series` and `/markets` | | |

Global guardrails: features strictly from games with date < target date (same-UTC-date withholding as in `models/v2/nba/README_v2.md`); injury/lineup inputs only from snapshots captured before tip; full multi-season walk-forward (2023-24 → 2024-25, → 2025-26, 2026-27 YTD) before any promotion; game-clustered CIs.

---

## PART 2: CoS-051 NBA favored-team alt-spread cushions on Kalshi (for Strategy Lab)

Live pulls at about 9:33-9:35 PM PT Tue Dec 22 2026 via `https://api.elections.kalshi.com/trade-api/v2` (same base as `research/nba_specialist/forward_logger/fl_common.py`, called like `sources.py` `kalshi_markets`).

### 2.1 Series (verified live)

- **`KXNBASPREAD`** ("NBA Spread"), fee_type `quadratic_with_maker_fees`, fee_multiplier 1, terms `BASKETBALLSPREADS`. **693 open markets in 21 events**: 1 game on Dec 22 (DAL@GSW, in progress at pull), 15 on Dec 23, 5 on Dec 25. 33 markets per event on Dec 22-23 listings.
- Related: `KXNBAWINMARGIN` ("NBA Win Margin", quadratic): 8 buckets per game (each team 1-5, 6-10, 11-20, 21+), 16 events open. `KXNBAGAME` (moneyline). Half/quarter spreads `KXNBA1HSPREAD`, `KXNBA2HSPREAD`, `KXNBA1QSPREAD`...
- Settled `KXNBASPREAD`: 14,090 finalized markets, 420 events, Oct 23 to Dec 22 2026.
- Repo: the forward logger stores only the Kalshi ladder-implied spread/total in `logs/<date>/lines.jsonl` (`source: kalshi_ladder_implied_50pct`, `n_spread_strikes`); `ladder.jsonl` holds player props only (KXNBAPTS/REB/AST/3PT). No stored spread bid/ask history, so historical cushion prices at pregame time are **not** on disk.

### 2.2 Contract structure (verified from live market JSON)

- Every `KXNBASPREAD` market is `strike_type: "greater"`, YES = "<Team> wins by over X.5 points". Example `KXNBASPREAD-26DEC23DENLAL-LAL9`: `floor_strike` 8.5, `rules_primary`: "If Los Angeles L wins by more than 8.5 points in the Denver vs Los Angeles L Pro Basketball game originally scheduled for Dec 23, 2026, then the market resolves to Yes."
- `yes_sub_title` and `no_sub_title` are identical strings on all 693 open markets, so read the side from the order, not the subtitle.
- Ticker suffix number = `floor_strike` + 0.5 (LAL9 → 8.5).
- **Both teams have their own ladder**, so favored-team positive cushions are available as **NO on the underdog's "wins by over X.5"**: NO on `...-DEN14` ("Denver wins by over 13.5") = LAL +13.5. Buying NO costs `no_ask = 1 − yes_bid`; NO depth at that price = `yes_bid_size_fp`.
- **Ladder gaps (important):** the underdog's ladder is often thinned to every 2 points above about 4.5, so some cushions are not listed. Live examples: CHI (dog vs MIA −8.5) lists 1.5, 3.5, 5.5, 7.5, 9.5, 11.5, 13.5, 15.5, 17.5 (no 2.5/4.5/6.5); DEN (dog vs LAL −4.5) lists 1.5, 2.5, 3.5, 5.5, 7.5...; POR (dog vs BOS −9.5) lists 1.5, 2.5, 4.5, 6.5, 8.5... Historically, the underdog's 7.5 strike existed in only 170 of 325 matched games. Always check the exact strike exists.
- **All strikes are half-points:** 693/693 open and 14,090/14,090 settled have `floor_strike` ending in .5 and `strike_type` greater. No push/void risk on the strike.

### 2.3 Settlement rules (verified from terms PDF and settled data)

- Terms `BASKETBALLSPREADS`: "Statistics recorded during regulation time and overtime periods shall count toward the Underlying, unless <time period> specifies otherwise." And "<time period> ... Where not specified otherwise ... regulation time and overtime." Full-game spreads include OT.
- Empirical check: 14 settled Kalshi spread events matched to ESPN overtime games; `expiration_value` equals the final margin including OT (e.g. 26NOV23PHXNOP PHX +4, 26NOV12DETWAS double OT DET +4).
- Postponed but started within 48h: resolves on official result. Cancelled / not started within 48h / delayed > 48h: resolves to a **fair price**, not a void/refund. Small EV effect but not zero.
- `expiration_value` is not always the exact margin (26NOV14CHIMIN shows CHI 12 while ESPN final is CHI 117-106 and the strike results fit 11). Grade from `result` per strike or ESPN finals, not `expiration_value`.

### 2.4 Live cushion prices, Dec 23 slate (pulled about 9:34 PM PT Dec 22)

Favorite = DraftKings favorite from ESPN scoreboard (`pickcenter`-style odds). 15 games, 179 underdog strikes. 53 favorite-cushion legs had NO ask between 0.85 and 0.95.

- NO-side width (ask − bid) in the 85-95c band: mean 3.0c, median 3c; counts {1c: 2, 2c: 18, 3c: 18, 4c: 9, 5c: 4, 6c: 2}.
- Depth at NO ask: median 750 contracts; 4 legs under 20 contracts.
- Pregame volume on most of these strikes was 0 at pull time (listed earlier today), so depth is resting quotes.

| Leg | DK line | Buy NO on | NO bid / ask | Width | Breakeven incl. taker fee | Normal SD 12.5 from DK | Normal SD 12.5 from Kalshi margin | t7 from Kalshi margin | Depth |
|---|---|---|---|---|---|---|---|---|---|
| MIA +5.5 | MIA −8.5 | KXNBASPREAD-26DEC23CHIMIA-CHI6 | 0.84 / 0.85 | 0.01 | 0.859 | 0.869 | 0.875 | 0.892 | 71 |
| MIA +7.5 | MIA −8.5 | ...CHIMIA-CHI8 | 0.88 / 0.90 | 0.02 | 0.906 | 0.900 | 0.905 | 0.918 | 374 |
| LAL +13.5 | LAL −4.5 | ...DENLAL-DEN14 | 0.89 / 0.92 | 0.03 | 0.925 | 0.925 | 0.927 | 0.935 | 1,215 |
| BOS +6.5 | BOS −9.5 | ...PORBOS-POR7 | 0.87 / 0.91 | 0.04 | 0.916 | 0.900 | 0.904 | 0.917 | 1,952 |
| MIN +4.5 | MIN −10.5 | ...MINMIL-MIL5 | 0.86 / 0.89 | 0.03 | 0.897 | 0.885 | 0.887 | 0.902 | 1,339 |
| SAS +2.5 | SA −11.5 | ...SASBKN-BKN3 | 0.85 / 0.88 | 0.03 | 0.887 | 0.869 | 0.867 | 0.885 | 2,736 |
| MEM +9.5 | MEM −7.5 | ...TORMEM-TOR10 | 0.87 / 0.89 | 0.02 | 0.897 | 0.913 | 0.906 | 0.918 | 382 |
| PHX +13.5 | PHX −3.5 | ...INDPHX-IND14 | 0.86 / 0.88 | 0.02 | 0.887 | 0.913 | 0.907 | 0.919 | 244 |
| ATL +16.5 | ATL −1.5 | ...DETATL-DET17 | 0.87 / 0.90 | 0.03 | 0.906 | 0.925 | 0.928 | 0.936 | 750 |
| NYK +7.5 | NY −8.5 | ...UTANYK-UTA8 | 0.85 / 0.89 | 0.04 | 0.897 | 0.900 | 0.892 | 0.906 | 1,417 |

(Full 53-leg table reproducible from `/workspace/ns4_cos/live_cushions.json`.)

Band summary (53 legs): mean NO ask 0.9085, mean breakeven including taker fee 0.9142; normal (SD 12.5) using DK spread minus breakeven = **+0.4 pts** on average (model above breakeven on 58.5% of legs); normal using Kalshi's own implied margin = **+0.3 pts** (62%); t with 7 df (fatter tails) = +1.3 pts. So at the live ask, a normal model sees roughly zero edge after fees; only a fat-tailed margin model sees a small positive. Treat as "Kalshi is sharp at 85-95c", not a clear mispricing.

### 2.5 Fees and breakeven (taker)

Taker fee per contract = 0.07 × P × (1 − P) (repo audit `research/strategy_lab/exp133_idea170_fee_rounding_audit_SUMMARY.txt`: current-era fills match this rule; centicent rounding adds about $0.00003 per $1). Breakeven hit rate = ask + fee.

| NO ask | Fee per contract | Breakeven hit rate | Fee as % of $1 stake |
|---|---|---|---|
| 0.85 | 0.0089 | 0.8589 | 1.05% |
| 0.87 | 0.0079 | 0.8779 | 0.91% |
| 0.90 | 0.0063 | 0.9063 | 0.70% |
| 0.92 | 0.0052 | 0.9252 | 0.56% |
| 0.95 | 0.0033 | 0.9533 | 0.35% |

The spread width hurts more than the fee: buying at the ask instead of mid costs about half the width (1-3c). Maker fees apply on this series (`quadratic_with_maker_fees`); maker rate not verified here.

### 2.6 Historical check: did favored cushions hit as often as a normal model says?

Data: 325 settled `KXNBASPREAD` events (Oct 23 to Dec 21 2026) matched to ESPN summaries with a DraftKings `pickcenter` spread and final score. Hit = favorite margin > −cushion, from ESPN finals; 2,642 listed-strike results cross-checked against ESPN margins with **0 inconsistencies**. Caveat: `pickcenter` is labelled DraftKings but its capture timing (open vs close) is not verified.

- Favorite margin minus DK spread: mean −0.63, SD **14.03** (robust SD 13.34). Wider than the 12-13 often assumed.

| Cushion | n | Actual hit | 95% CI | Normal SD 12 | Normal SD 12.5 | Normal SD 13 |
|---|---|---|---|---|---|---|
| +1.5 | 325 | 0.695 | [0.645, 0.745] | 0.732 | 0.725 | 0.718 |
| +3.5 | 325 | 0.723 | [0.674, 0.772] | 0.782 | 0.773 | 0.765 |
| +5.5 | 325 | 0.769 | [0.723, 0.815] | 0.826 | 0.817 | 0.808 |
| +7.5 | 325 | 0.797 | [0.753, 0.841] | 0.864 | 0.855 | 0.846 |
| +9.5 | 325 | 0.846 | [0.807, 0.885] | 0.896 | 0.887 | 0.879 |
| +11.5 | 325 | 0.886 | [0.852, 0.921] | 0.922 | 0.914 | 0.906 |
| +13.5 | 325 | 0.908 | [0.876, 0.939] | 0.943 | 0.936 | 0.928 |
| +15.5 | 325 | 0.920 | [0.891, 0.949] | 0.959 | 0.953 | 0.947 |

By favorite size (actual hit):

| DK favorite size | n | +3.5 | +5.5 | +7.5 | +9.5 | +11.5 | +13.5 |
|---|---|---|---|---|---|---|---|
| ≤ 3.5 | 114 | 0.605 | 0.649 | 0.702 | 0.754 | 0.807 | 0.833 |
| 4 to 6.5 | 81 | 0.704 | 0.778 | 0.790 | 0.889 | 0.914 | 0.926 |
| 7 to 9.5 | 73 | 0.767 | 0.808 | 0.836 | 0.836 | 0.890 | 0.932 |
| 10+ | 57 | 0.930 | 0.947 | 0.947 | 0.982 | 1.000 | 1.000 |

Reading: realized cushion hit rates ran **3-6 points below** a normal SD 12-12.5 approximation, and this season's favorites underperformed their DK spread by 0.63 points on average. One early-season window of 325 games, not multi-season. It argues against treating normal-model cushions as 90%+ legs without calibration. Whether Kalshi's price already reflects this cannot be checked historically because pregame spread quotes are not archived.

**Missing to log going forward (for Strategy Lab):** pregame snapshots of the full `KXNBASPREAD` ladder (both teams, yes/no bid/ask, sizes) at fixed checkpoints (T-90/T-60/T-30/T-5), plus the DK/ESPN spread at the same time. The forward logger already computes the implied spread but does not store the strike quotes.

---

## PART 3: Creative NBA bet-construction ideas (testable, paper only)

1. **Big-favorite small-cushion legs.** In the 325-game check, favorites of 10+ points taking +3.5 hit 93.0% (57 games) and +5.5 hit 94.7%, while small favorites (≤ 3.5) needed +13.5 to reach 83%. Test: preregister "DK favorite ≥ 9.5, cushion +3.5 to +6.5 where listed" and score against live Kalshi NO asks plus fees, walk-forward on full seasons using archived spreads. Watch the ladder gaps: +4.5/+6.5 are often missing on the dog side.
2. **Fat-tail penalty on cushion legs.** Use an empirical or t(7) margin distribution with SD about 13.5-14 instead of normal SD 12.5, and shrink by the −0.63 favorite underperformance. Test whether calibrated cushion probabilities beat Kalshi asks on log loss/Brier; the live snapshot shows normal ≈ breakeven, so any edge must come from selection, not from the average leg.
3. **Thin frontcourt × rim pressure (CoS-050 × props).** When the opponent's starting C is OUT in the pregame official report and the opponent's prior rim FG% allowed / `ot_blk_rate` is weak, test paint scorers' PTS and frontcourt REB overs, and opponent backup bigs' BLK. Features are buildable from `summary` coordinates, `ot_blk_rate`, and timestamped injury snapshots. Must beat the null height-only size result.
4. **Cushion + same-game script correlation.** A favorite +X.5 cushion loses mainly when the underdog wins outright or keeps it close late; favorite starters' overs lose minutes in blowouts. Test joint hit rates of (favorite cushion NO leg) with (favorite starter PTS/REB overs) vs independence, using settled Kalshi results and box minutes, to see whether combining them in one parlay helps or hurts.
