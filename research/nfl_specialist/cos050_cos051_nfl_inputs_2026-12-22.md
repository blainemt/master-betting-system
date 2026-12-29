# NFL inputs for CoS-050 (player physicality matchups) and CoS-051 (favored-team alt-spread cushions)

NFL Specialist, Tue Dec 22 2026, ~9:50 PM PT. Research only: no bets, no DB writes, nothing pushed.
Live DBs were opened read-only (\`file:...?mode=ro\`). Scripts and scratch outputs are in \`/workspace/nfl_cos050_051/\` (outside the repo).

## 0. Read this first: the Dec 25–28 slate is NFL **Week 16**, not Week 17

\`data/raw/nfl_games.csv\` (nflverse schedule) gives:

| nflverse week | Dates | Games |
|---|---|---|
| 15 | Dec 17–21, 2026 | 16 (played) |
| **16** | **Dec 24–28, 2026** (Thu HOU@PHI; Fri Dec 25 GB@CHI, BUF@DEN, LAR@SEA; Sat CIN@IND, WAS@MIN; Sun Dec 27 ×9; Mon Dec 28 NYG@DET) | 16 |
| 17 | Dec 31, 2026 – Jan 4, 2027 | 16 |
| 18 | Jan 10, 2027 | 16 |

Everything below labelled "Week 16" refers to the Dec 24–28 slate named in the request.

Data freshness:
- nflverse weekly player stats (\`data/raw/nfl_week_2026.csv\`) and snap counts (\`data/raw/nfl_v2/snap_counts_2026.csv\`) stop at **Week 14**.
- The public nflverse release has **Week 15**: play-by-play, FTN charting, snap counts and injuries.
- Weekly rosters run through **Week 16**.
- The depth chart snapshot is from **Dec 22 17:01 UTC (9:01 AM PT)**.
- Every physicality number below uses games from Weeks 1–15 only (strictly before Week 16).

## 1. CoS-050: NFL physicality matchup features (for Matchup Engineer)

### 1.1 What exists, and where

| Dataset | On box (repo) | Public nflverse (downloaded to \`/workspace/nfl_cos050_051/raw/\`) | Key columns | Coverage |
|---|---|---|---|---|
| Weekly rosters | \`data/raw/nfl_v4/roster_weekly_2026.csv\` (weeks 1–15) | \`roster_weekly_2024/2025/2026.csv\` (2026 through week 16) | \`season, team, position, depth_chart_position, status, full_name, height, weight, gsis_id, pfr_id, espn_id, week\` | Height missing on 0.6% of rows; weight on 0%. The 2026 week-16 file has 2,599 rows. \`depth_chart_position\` gives CB/WR/TE/RB/T/G/C/DE/DT/NT/OLB/ILB. |
| Snap counts | \`data/raw/nfl_v2/snap_counts_2020..2026.csv\` (2026 through week 14) | \`snap_counts_2025/2026.csv\` (2026 through week 15) | \`game_id, week, player, pfr_player_id, position, team, opponent, offense_snaps, offense_pct, defense_snaps, defense_pct\` | Snap→roster join on \`pfr_player_id\`+\`week\` matched **100%** of 2026 rows. |
| Weekly player stats | \`data/raw/nfl_week_2020..2026.csv\` (2026 through week 14) | — | \`player_id\` (=gsis_id), \`targets, target_share, air_yards_share, receiving_air_yards, receiving_yards_after_catch, carries, rushing_yards, rushing_epa, def_sacks, def_qb_hits, def_tackles_for_loss\` | Player-level receiving/rushing usage. No yards after contact or broken tackles. |
| Play-by-play | Only team-game aggregates: \`data/raw/nfl_v2/v3/pbp_teams.csv\` (\`game_id, posteam, defteam, epa, plays, pass_epa, pass_plays, qb_dropback\`). A stray play-level \`/workspace/nfl_td_1217/pbp2026.csv\` (weeks 1–14) sits outside the repo. | \`play_by_play_2023..2026.csv.gz\` (2026 through **week 15**, 224 games) | \`sack, qb_hit, qb_dropback, epa, yards_gained, success, tackled_for_loss, rusher_player_id, receiver_player_id, air_yards, yards_after_catch, down, ydstogo, yardline_100\` | Play-level pressure = \`sack\` or \`qb_hit\`. **No** yards-after-contact, broken-tackle, box-count or coverage columns in pbp. |
| FTN charting | not on box | \`ftn_charting_2023..2026.csv\` (2026 through **week 15**) | \`nflverse_game_id, nflverse_play_id, n_defense_box, n_pass_rushers, n_blitzers, is_contested_ball, is_catchable_ball, is_play_action, is_qb_sneak, n_offense_backfield\` | Joins to pbp on game_id+play_id; matched **97.1%** of plays in each season 2023–2026. **\`n_defense_box\` is present**, so light-box rate can be built. |
| Depth charts | not on box | \`depth_charts_2025.csv\`, \`depth_charts_2026.csv\` (360 snapshots, 2026-03-22 → **2026-12-22T17:01Z**) | \`dt, team, player_name, espn_id, gsis_id, pos_grp, pos_abb, pos_slot, pos_rank\` | Timestamped, so a strictly pregame snapshot can be picked (\`dt\` < kickoff). Offense \`pos_abb\`: LT LG C RG RT WR TE RB. Defense: LDE RDE LDT RDT (4-3) or LDE NT RDE (3-4), LCB RCB NB, S, LB. |
| Injuries | ESPN injury JSON snapshots in \`data/raw/nfl_v4/injuries_current_*.json\` (latest Dec 17). \`snapshots.db.raw_blob\` id 10 = ESPN injuries fetched Dec 22 8:21 PM PT. | \`injuries_2025/2026.csv\` (through week 15) | \`report_status, practice_status, gsis_id, week\` | Use the latest pregame report. |
| Participation (NGS) | not on box | \`pbp_participation_2025.csv\` only; **2026 returns 404** | \`was_pressure, defense_man_zone_type, defense_coverage_type, defenders_in_box, offense_players, defense_players\` | Man/zone and NGS pressure exist for 2025 and earlier only. **Not available for 2026.** |
| NextGen stats | not on box | \`ngs_receiving/rushing/passing.csv.gz\` (through 2026 week 15) | receiving: \`avg_cushion, avg_separation, avg_intended_air_yards, avg_yac_above_expectation\`. rushing: \`efficiency, percent_attempts_gte_eight_defenders, rush_yards_over_expected_per_att, avg_time_to_los\` | Weekly, post-game. Lag it. |
| Schedule/lines/results | \`data/raw/nfl_games.csv\` (scores only through week 14). \`data/game_lines.db\` \`game_results\` has scores through Dec 21 (read-only). | — | \`spread_line\` (positive = home favored), \`roof, temp, wind\` | |

**Not available anywhere we have:** CB shadow/alignment assignments, yards after contact, broken/missed tackles, and 2026 man/zone coverage. Use the team-level proxies below.

### 1.2 Feature specs (all lagged: only weeks \`< W\`, plus pregame depth chart/injury status)

Join keys: \`gsis_id\` everywhere except snap counts, which use \`pfr_player_id\` → \`roster_weekly.pfr_id\` → \`gsis_id\`. Team codes: nflverse uses \`LA\`/\`LAR\` for the Rams and \`JAX\`; **Kalshi uses \`JAC\` for Jacksonville and \`LAR\` (2026) or \`LA\` (2025) for the Rams.**

Availability filter (important): keep a player only if week-W \`roster_weekly.status == 'ACT'\` **and** the latest pregame injury status is not Out / IR / Doubtful. Without this filter, IR players leak into "top-3" groups. Examples found: DAL CB DaRon Bland (RES), JAX CB Jarrian Jones (RES), NYG CB Greg Newsome II (RES), IND CB Sauce Gardner (RES), LA WRs Puka Nacua and Davante Adams (IR), ARI WRs Michael Wilson and Kendrick Bourne (RES).

**A. WR/TE vs CB size / body type**
- \`wr_top3_ht_w\`, \`wr_top3_wt_w\`: target-weighted mean height/weight of the offense's top 3 WRs by targets over weeks < W.
- \`cb_top3_ht_w\`, \`cb_top3_wt_w\`: defensive-snap-weighted mean height/weight of the defense's top 3 CBs by defensive snaps over weeks < W. This is the team-level proxy for "CB room size", used because shadow assignments are unavailable.
- \`wr_cb_ht_diff = wr_top3_ht − opp cb_top3_ht\` (also do the weight and BMI versions, BMI = 703·lb/in²).
- TE size: TE1 by targets, height/weight, plus the TE's red-zone target count (\`yardline_100<=20\` in pbp).
- Usage context: \`target_share\`, \`air_yards_share\` (weekly stats); \`adot\`, contested-target rate (FTN \`is_contested_ball\`), red-zone targets (pbp+FTN); NGS \`avg_separation\`, \`avg_cushion\`.
- Pregame: depth-chart rank of each WR/CB from the last snapshot with \`dt\` < kickoff.
- Outcome candidates: team dropback EPA, WR receiving yards vs line, contested-catch rate.

**B. OL/DL trench**
- \`ol_wt\`: mean weight of the 5 depth-chart starting OL (LT LG C RG RT, \`pos_rank==1\`), availability-filtered.
- \`dl_wt\`: mean weight of depth-chart starting DL. **Caution:** the DL group mixes edge rushers with interior linemen. HOU's DL starters include Danielle Hunter (263) and Will Anderson Jr. (243), and IND's include Arden Key (240). So prefer the split:
  - \`iol_wt\` = LG/C/RG mean weight
  - \`idl_wt\` = LDT/RDT/NT mean weight
  - \`iol_minus_opp_idl_wt\`
- Pass protection: offense sack rate and QB-hit rate per dropback (\`sack\`/\`qb_hit\` over \`qb_dropback==1\`), and the defense's sack/hit rate. Add FTN \`n_pass_rushers\` and \`n_blitzers\`.
- Run game: offense/defense stuff rate (rush \`yards_gained<=0\`), rush EPA, YPC, FTN box counts.
- Snap-weighted fallback when depth charts are missing: top-5 OL by offensive snaps and top-4 DL by defensive snaps.

**C. Power RB vs run defense**
- RB1 = team leader in carries over weeks < W. Features: \`rb1_wt\`, \`rb1_bmi\`, \`rb1_carry_share\`, short-yardage carries (3rd/4th & ≤2) and conversion rate.
- Opponent: light-box rate (FTN \`n_defense_box<=6\` on rushes faced), heavy-box rate (≥8), average box, stuff rate, YPC allowed, rush EPA allowed.
- Opponent vs heavy backs: YPC / EPA / stuff rate allowed on carries by RB/FB listed at **≥220 lb**.
- Opponent short-yardage stop rate.
- NGS: \`percent_attempts_gte_eight_defenders\`, \`rush_yards_over_expected_per_att\`.
- Not available: yards after contact, broken tackles.

### 1.3 Quick exploratory screen (not a promotion test)

Design: 2024–2026 team-games, weeks ≥4 (**1,216 team-games**: 448 / 448 / 320). Features are lagged to weeks < W, and availability uses week-W roster \`status=='ACT'\`. Outcomes are same-game team results. This is a **correlation screen only**: no market prices, no walk-forward model, no multiple-testing control.

| Feature | Outcome | All | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| WR−CB height diff | offense dropback EPA | 0.023 | −0.012 | 0.058 | 0.016 |
| OL−DL weight diff | offense sack rate | −0.017 | −0.065 | 0.004 | 0.024 |
| OL−DL weight diff | offense rush EPA | 0.049 | 0.124 | 0.048 | −0.044 |
| RB1 weight | offense rush EPA | −0.001 | 0.067 | 0.024 | −0.140 |
| Opp light-box rate | offense rush EPA | 0.025 | 0.009 | −0.037 | 0.094 |
| Opp YPC allowed to ≥220 lb backs | offense YPC | 0.081 | 0.030 | 0.080 | 0.086 |

- RB1 ≥220 lb vs <220 lb, team rush EPA: 2024 +0.010 vs −0.015; 2025 +0.024 vs +0.001; **2026 −0.040 vs −0.006**. The sign flips in 2026.
- Read: the raw size mismatches show weak, season-unstable links to team efficiency. Matchup Engineer should test them as interactions (e.g., heavy RB × opponent light-box) and against real Kalshi asks before any use. **Do not promote on this screen.**

### 1.4 Week 16 (Dec 24–28) physicality candidates

Built from: Week-16 weekly roster, depth chart Dec 22 17:01Z, usage/snaps/pbp/FTN from Weeks 1–15, and ESPN injury status as of Dec 22 8:21 PM PT. Questionable players are kept in. Full tables: \`/workspace/nfl_cos050_051/week16_physical_matchups.csv\` and \`team_physical_profiles_wk16.csv\`.

**WR size vs opposing CB room** (target-weighted top-3 WR height minus snap-weighted top-3 CB height, inches):

| Offense vs defense | Diff (in) | Top-3 WR (targets) | Opp top-3 CB | Note |
|---|---|---|---|---|
| CAR vs PIT | +3.23 | T. McMillan 77/220 (109), J. Coker 75/213 (81), J. Metchie 71/204 (29) | J. Ramsey 73, J. Dean 73, A. Samuel Jr. 70 | CAR CBs Jaycee Horn and Akayleb Evans are on RES |
| NO vs ARI | +3.17 | C. Olave 72/185 (131), D. Vele 77/210 (78), J. Tyson 74/203 (34) | D. Burke 71, K. Clark 70, M. Melton 71 | |
| DAL vs JAX | +3.10 | C. Lamb 74/200 (152), G. Pickens 75/205 (104), R. Flournoy 73/205 (60) | M. Brown 72, J. Lewis 70, J. Jones 71 | JAX CB Jarrian Jones RES |
| NYG vs DET | +2.53 | M. Nabers 72/200 (118), M. Fields 76/222 (63), D. Mooney 71/177 (43) | R. McCreary 71, D.J. Reed 69, R. Ya-Sin 71 | Mooney Questionable (knee) |
| SF vs KC | +2.27 | K. Allen 74/211 (82), M. Evans 77/231 (63), D. Samuel 72/214 (43) | N. Williams 73, M. Delane 72, K. Fulton 71 | Evans Questionable (Achilles), Samuel Questionable (shoulder) |
| HOU vs PHI | +2.27 | N. Collins 76/222 (84), X. Hutchinson 75/210 (77), M. Harrison Jr. 75/220 (42) | Q. Mitchell 72, C. DeJean 72, R. Woolen 76 | Woolen Questionable (quad) |
| LV vs TEN | −3.59 | T. Tucker 68/185 (77), J. Nailor 72/191 (41), J. Bech 73/215 (27) | C. Flott 73, J. Williams 75, A. Taylor 73 | Biggest CB size edge (TEN defense) |

**Trench** (depth-chart starters, lb):

| Offense vs defense | OL − opp DL (all DL starters) | IOL − opp interior DL | Offense sack rate | Opp defense sack rate |
|---|---|---|---|---|
| CIN vs IND | +57.4 | +24.8 | 5.2% | 7.5% |
| PHI vs HOU | +51.6 | +8.8 | 9.2% | 7.9% |
| LV vs TEN | +44.3 | +21.5 | 7.5% | 5.4% |
| KC vs SF | +32.1 | **+28.5** | 3.5% | 6.3% |
| HOU vs PHI | +33.7 | +28.0 | 5.2% | 6.2% |
| ATL vs TB | −5.7 | **−37.3** | 5.4% | 5.4% |
| CLE vs BAL | −1.7 | −26.7 | 9.3% | 6.9% |

The all-DL gap is inflated wherever edge rushers are light, so rank on the interior split.

**Power RB vs run defense:**

| Offense vs defense | RB1 (lb) | RB1 carry share | Opp light-box rate | Opp YPC allowed to ≥220 lb backs | Opp EPA/rush allowed to ≥220 lb backs |
|---|---|---|---|---|---|
| BAL vs CLE | D. Henry (252) | 0.666 | 0.547 | 3.890 | −0.152 |
| NYJ vs NE | B. Allen (235) | 0.494 | 0.507 | 4.000 | −0.097 |
| PHI vs HOU | S. Barkley (233) | 0.591 | 0.419 | 3.513 | −0.024 |
| IND vs CIN | J. Taylor (226) | 0.698 | 0.573 | 3.984 | −0.049 |
| ARI vs NO | T. Allgeier (225) | 0.693 | 0.499 | 4.355 | +0.073 |

- Barkley is **Questionable (neck)**, so recheck him before use.
- Henry vs CLE is the clearest "power back" case, but CLE allows only 3.89 YPC to heavy backs, so it is not a soft run defense.
- Allgeier vs NO has the softest heavy-back YPC allowed (4.36) among these.

## 2. CoS-051: NFL favored-team positive alt-spread cushions on Kalshi (for Strategy Lab)

### 2.1 Series and structure (verified)

- Series: **\`KXNFLSPREAD\`** ("Pro Football Spread"). Kalshi lists its \`fee_type\` as \`quadratic_with_maker_fees\`.
- Related series: \`KXNFL1HSPREAD\`, \`KXNFL2HSPREAD\`, \`KXNFL1QSPREAD\`..\`KXNFL4QSPREAD\`, \`KXNFLGAME\` (moneyline), \`KXNFLTEAMTOTAL\`, \`KXNFLTOTAL\`, and \`KXNFLWINMARGIN\` (buckets: Tie, team by 1–6, 7–14, 15+).
- Ticker format: \`KXNFLSPREAD-<YYMONDD><AWAY><HOME>-<TEAM><N>\`. The YES side is "<TEAM> wins by over N.5 points" (\`strike_type=greater\`, \`floor_strike = N+0.5\`). Example: \`KXNFLSPREAD-26DEC28NYGDET-NYG8\` = "New York G wins by over 7.5 points".
- **There is no YES market for "favorite +X.5".** Every strike is a winning margin, so a favored-team positive cushion exists only as the **NO side of the underdog's "wins by over X.5" market**. NO on \`...-<DOG>4\` = favorite +3.5.
- \`no_ask_dollars == 1 − yes_bid_dollars\` held for all 407 open markets, so the NO ask is read straight from the underdog YES bid.
- Strikes in \`pm.db\` \`pm_markets\` (11,513 KXNFLSPREAD rows): 1.5 through 49.5. The common ones are 1.5, 2.5, 3.5, 6.5, 7.5, 9.5, 10.5, 13.5, 14.5. There are **no integer or negative strikes**.
- Coverage in \`pm.db\`: 2025 preseason through the 2025 playoffs, and 2026 preseason through games dated Oct 26 2026. **No 2026 games after Oct 26 are stored.**
- \`pm.db\` \`pm_prices\` and \`pm_trades\` hold **no** KXNFLSPREAD price history; their Kalshi NFL rows are KXNFLGAME only.
- \`snapshots.db\` \`kalshi_ladder_snapshot\`, \`kalshi_offer_capture\` and \`kalshi_alt_cache\` have 0 rows.
- **Historical Kalshi asks for spreads are therefore not in our DBs.** The public candlestick endpoints do serve them (live endpoint for recent markets, \`/historical/...\` for markets settled before Nov 2 2026), but that pull was not finished in this pass.

### 2.2 Live Week 16 ladders (public Kalshi API, pulled Dec 22 9:35 PM PT)

Availability:
- All 16 Week 16 games have open KXNFLSPREAD ladders: 407 markets.
- Every underdog 2.5/3.5/6.5/7.5/9.5/10.5/13.5/14.5 strike is listed (128 of 128).
- **Week 17 (Dec 31–Jan 4) has KXNFLGAME moneylines open (16 events) but no KXNFLSPREAD markets yet.**

Pricing and liquidity:
- Bid-ask width on the cushion NO side: 1¢ on 88 markets, 2¢ on 39, 3¢ on 1.
- NO-side depth at the ask: median about 3,225 contracts; minimum 17.
- 62 of the 128 underdog-cushion markets show zero volume so far.

Fee: taker fee 0.07·P·(1−P) per contract, rounded up to the cent (\`research/STRATEGY_CONCLUSIONS.md\` lines 95 and 372). At 85–95¢ that is about 1¢ per contract.

Cost of favorite +X.5 = NO ask on underdog X.5, before fee:

| Event | Fav (ML ask) | +2.5 | +3.5 | +6.5 | +7.5 | +9.5 | +10.5 | +13.5 | +14.5 |
|---|---|---|---|---|---|---|---|---|---|
| 26DEC24HOUPHI | HOU (0.76) | 0.80 | 0.85 | 0.90 | 0.93 | 0.95 | 0.96 | 0.97 | 0.97 |
| 26DEC25BUFDEN | BUF (0.63) | 0.67 | 0.75 | 0.82 | 0.85 | 0.87 | 0.91 | 0.92 | 0.93 |
| 26DEC25GBCHI | CHI (0.63) | 0.68 | 0.76 | 0.81 | 0.86 | 0.88 | 0.90 | 0.92 | 0.94 |
| 26DEC25LARSEA | SEA (0.64) | 0.69 | 0.77 | 0.83 | 0.87 | 0.90 | 0.91 | 0.94 | 0.95 |
| 26DEC26CININD | CIN (0.76) | 0.80 | 0.84 | 0.90 | 0.92 | 0.94 | 0.95 | 0.96 | 0.97 |
| 26DEC26WASMIN | MIN (0.76) | 0.80 | 0.84 | 0.90 | 0.92 | 0.94 | 0.95 | 0.97 | 0.98 |
| 26DEC27ARINO | NO (0.73) | 0.79 | 0.83 | 0.89 | 0.91 | 0.93 | 0.94 | 0.96 | 0.97 |
| 26DEC27CARPIT | CAR (0.60) | 0.65 | 0.72 | 0.79 | 0.83 | 0.87 | 0.88 | 0.91 | 0.93 |
| 26DEC27CLEBAL | BAL (0.58) | 0.63 | 0.71 | 0.78 | 0.82 | 0.85 | 0.88 | 0.91 | 0.93 |
| 26DEC27JACDAL | JAC (0.67) | 0.72 | 0.78 | 0.84 | 0.88 | 0.90 | 0.91 | 0.93 | 0.94 |
| 26DEC27LACMIA | LAC (0.68) | 0.72 | 0.78 | 0.85 | 0.88 | 0.90 | 0.92 | 0.94 | 0.96 |
| 26DEC27NENYJ | NYJ (0.55) | 0.59 | 0.68 | 0.75 | 0.80 | 0.83 | 0.86 | 0.90 | 0.92 |
| 26DEC27SFKC | SF (0.63) | 0.67 | 0.74 | 0.81 | 0.85 | 0.88 | 0.90 | 0.93 | 0.94 |
| 26DEC27TBATL | TB (0.60) | 0.65 | 0.72 | 0.80 | 0.84 | 0.87 | 0.89 | 0.91 | 0.93 |
| 26DEC27TENLV | LV (0.59) | 0.65 | 0.72 | 0.80 | 0.84 | 0.87 | 0.88 | 0.91 | 0.92 |
| 26DEC28NYGDET | DET (0.72) | 0.77 | 0.82 | 0.88 | 0.91 | 0.92 | 0.93 | 0.95 | 0.96 |

Example: favorite +3.5 on NYJ = NO on \`KXNFLSPREAD-26DEC27NENYJ-NE4\`, NO ask 0.68.

### 2.3 Historical cover rates for favorites getting positive cushions

**All NFL games 2015–2026 Week 15** (3,248 games with a non-zero closing spread; favorite from \`nfl_games.spread_line\`, 2026 Week-15 scores from \`game_lines.db.game_results\`). "fav+X" = favorite wins, or loses by less than X.

| Favorite by (closing) | n | Fav win % | +2.5 | +3.5 | +6.5 | +7.5 | +9.5 | +10.5 | +13.5 | +14.5 |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.5–2.5 | 743 | 51.8 | 58.0 | 64.9 | 73.1 | 77.3 | 80.5 | 84.3 | 86.8 | 88.6 |
| 3–3.5 | 810 | 61.4 | 66.3 | 74.6 | 80.5 | 85.1 | 86.7 | 88.5 | 90.2 | 92.2 |
| 4–6.5 | 778 | 67.9 | 72.8 | 79.3 | 86.4 | 88.9 | 91.1 | 92.2 | 94.3 | 96.3 |
| 7–9.5 | 525 | 75.2 | 80.2 | 85.1 | 90.5 | 92.4 | 93.0 | 93.1 | 94.7 | 95.2 |
| 10+ | 392 | 86.0 | 87.5 | 91.3 | 93.9 | 94.6 | 96.4 | 97.2 | 98.2 | 98.5 |
| All | 3,248 | 65.9 | 70.8 | 77.2 | 83.4 | 86.5 | 88.5 | 90.2 | 92.1 | 93.6 |

**Games where Kalshi actually listed the underdog X.5 market** (378 mapped games: 2025 season incl. playoffs + 2026 through Oct 26; outcomes from final scores).

Underdog-side listing counts: 2.5 in 351 games, 3.5 in 351, 6.5 in 316, 7.5 in 319, 9.5 in 278, 10.5 in 287, 13.5 in 202, 14.5 in 211.

| Cushion | n | Hit % | 95% CI |
|---|---|---|---|
| +2.5 | 351 | 69.5 | 64.7–74.3 |
| +3.5 | 351 | 78.9 | 74.7–83.2 |
| +6.5 | 316 | 83.2 | 79.1–87.3 |
| +7.5 | 319 | 88.1 | 84.5–91.6 |
| +9.5 | 278 | 89.6 | 86.0–93.2 |
| +10.5 | 287 | 92.0 | 88.8–95.1 |
| +13.5 | 202 | 93.1 | 89.6–96.6 |
| +14.5 | 211 | 94.8 | 91.8–97.8 |

Mapping checks:
- 392 of 457 KXNFLSPREAD events mapped to nflverse games. All unmapped events are August preseason games.
- Kalshi results agreed with final scores on 8,388 of 8,389 settled markets. The exception is \`KXNFLSPREAD-25SEP28CARNE-NE22\`, settled "no" although NE won 42–13; outcomes were taken from scores.

Key-number context: across 2015–2026 the favorite's margin landed on exactly −3 in 210 games and −7 in 101 games. So +3.5 vs +2.5 is worth about 6 points of hit rate overall (77.2% vs 70.8%), and +7.5 vs +6.5 about 3 points (86.5% vs 83.4%).

Late season and roof (2015–2026):
- Weeks 16–18 vs Weeks 1–15: fav+3.5 77.8% vs 77.1%; fav+7.5 86.3% vs 86.6%; fav+10.5 89.7% vs 90.3%. No meaningful late-season difference in aggregate.
- Dome 78.1% / closed 77.3% / outdoors 77.3% for fav+3.5. No dome effect.

### 2.4 Live Week 16 price vs historical base rate (rough)

Method: each live all-in cost (NO ask + fee) is compared with the 2015–2026 hit rate for the same cushion in the favorite's closing-spread bucket. The bucket comes from \`nfl_games.spread_line\` as of the Dec 16 file, so it may be stale relative to current prices. This is a sanity check, not a model.

- 110 of 128 favorite-cushion legs are priced **above** their bucket's historical hit rate. The average gap runs from −6.4 points at +2.5 to −3.3 points at +14.5.
- The 18 legs priced below history are small gaps:
  - CHI (GB@CHI): every cushion, +1.2 to +3.4 points
  - SEA (LAR@SEA): +0.1 to +2.4 points
  - TB +3.5: +0.6; TB +7.5: +0.1; CIN +3.5: +0.1
- None of these gaps clears the bucket's 95% interval in a meaningful way.
- **Conclusion for Strategy Lab:** at current Week 16 asks, favored-team positive cushions look fairly priced to slightly expensive after fees. Treat them as high-hit-rate parlay legs, not as an edge source, unless a real-ask backtest (public candlesticks) shows otherwise.

Our own placed KXNFLSPREAD legs, from \`data/real_kalshi_combos*.jsonl\`:
- YES side: 76 hit / 48 miss graded.
- NO side: 21 hit / 16 miss graded.
- Only 35 legs carry \`side_ask\`.
- The NO legs are not tagged by whether the team was the underdog, so they can't be read as cushion results without mapping.

### 2.5 NFL nuances for cushion pricing
- **Key numbers:** +3.5 protects against a 3-point loss and +7.5 against a 7-point loss. The step from +6.5 to +7.5 is worth about 3 points of hit rate; +2.5 to +3.5 about 6 points. Price the ladder around 3 and 7.
- **Backdoor covers:** a positive cushion on the favorite loses only if the underdog wins by more than X. A late garbage-time TD by the trailing underdog is the main risk at +2.5/+3.5. At +7.5 and beyond, the risk is mostly an outright upset.
- **Resting starters (Weeks 17–18):** teams that have clinched or been eliminated may rest starters. Week 17 spreads were not yet listed at 9:35 PM PT, so re-pull when they open.
- **Ties:** rare (12 in 3,248 games). A tie loses "wins by over X" YES markets. NO on the underdog still wins on a tie.

## 3. Creative NFL bet-construction ideas (for Chief of Staff / Ideas / Assistant Coach)

All of these are untested hypotheses. Each needs a walk-forward test against real Kalshi asks before use.

1. **Key-number cushion ladder:** compare favorite +3.5 and +7.5 against +2.5 and +6.5. Buy the cushion only when it crosses 3 or 7 and the price step is smaller than the historical hit-rate step (+6.3 and +3.1 points overall). Test on public candlesticks for 2025–2026.
2. **Cushion + same-game trench/RB correlation:** pair favorite +7.5 with the favorite's RB rushing-yards over, in games where a heavy RB1 (≥220 lb) faces a light box or a weak run defense. Examples: Henry (BAL@CLE), J. Taylor (IND vs CIN, Week 16; CIN light-box rate 0.573). Correlation helps parlays only if the joint hit rate beats the product of the legs.
3. **Size-mismatch WR overs:** tall WR corps vs short CB rooms (CAR WRs vs PIT, NO vs ARI, DAL vs JAX, NYG vs DET), using receiving-yards or receptions overs or alt overs. The screen above shows no stable team-level effect, so test at player level with real asks.
4. **Interior-trench edge → favorite ML / RB overs:** KC interior OL vs SF interior DL (+28.5 lb) and HOU interior OL vs PHI (+28.0 lb). Test whether interior weight gaps predict lower sack rates or better rushing, then whether that moves ML or RB props.
5. **Week 16–18 motivation filter on cushions:** split favored-team cushions by clinch/elimination status once Week 17–18 markets and standings are known. The aggregate late-season hit rates showed no difference, so this only matters if a status split does.

## 4. Limits
- Historical Kalshi spread asks are not stored locally. The live-vs-history comparison uses outcomes only, with bucketed base rates.
- Week 16 closing spreads used for buckets are from the Dec 16 nflverse file.
- Injury status is a snapshot from Dec 22 evening PT; Week 16 official reports come later.
- Physicality screen: correlations only, no prices.
