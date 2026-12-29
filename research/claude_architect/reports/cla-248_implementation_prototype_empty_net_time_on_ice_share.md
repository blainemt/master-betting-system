# CLA-248 — Implementation Prototype: Empty-Net Time-on-Ice Share (NHL-10)

**Author:** Claude Architect, Worker 6 · **Run:** 2026-12-27, 7:17–7:50 AM PT · **Scope:** NHL only (the topic does not exist in NBA, NFL, NCAAB, NCAAF or MLB) · **Status:** research prototype and shadow feed. Nothing in production was touched, no bet or RFQ was placed, and no SQLite database was opened.

---

## 1. Summary

**What was built.** An eight-program pipeline that turns NHL play-by-play, box scores, ESPN game summaries, the production forecast file and the pre-game moneyline into three shadow files: one row per skater, one row per priced leg, and one row per settled leg. Every program ran in this session on data on disk. Feeds exist for Dec 21 (parity check), Dec 26 (forward day) and Dec 27 (today's slate).

**What it is for.** CLA-158 rejected this feature as a probability input. This prototype therefore ships it as a **zero-weight log plus two audit tools**:

1. a pre-bet annotation for every NHL points leg (state freshness, late forecast, moneyline context, role flags);
2. a post-mortem "pulled-goalie flip" tag that separates variance from model fault.

**What the new evidence says.** The forward day (Dec 26, 11 games, forecast stamped the evening before) agrees with the rejection.

| Test | Result | n |
|---|---|---:|
| Tilt Brier change, all 90%+ legs, Dec 26 | +0.000004 ± 0.000023 (nothing) | 1,387 legs, 11 games |
| Tilt Brier change, points ceilings 90%+ | −0.000011 ± 0.000027 | 650 |
| Kalshi NO points legs, high minus low exposure bucket, Dec 26 | +2.4 pp (was −6.0 pp on Dec 3–21) | 102 vs 88 legs |
| Same contrast by date block | −8.6, −4.7, −0.4, **+2.4** pp | 4 blocks |
| Favourite's skaters, NO legs vs ask, by date block | −9.5, −5.4, **+8.5, +2.5** pp | 934 legs |
| As-of context vs realised empty-net seconds | r = 0.12 | 770 team-games |
| Pre-game moneyline vs realised seconds / empty-net goals | r = 0.08 / 0.18 | 300 team-games |

**Four things this run adds to CLA-158:**

- **A flip tag that works without NHL play-by-play.** NHL play-by-play on disk stops at Dec 22. ESPN summaries label empty-net goals; against play-by-play they agree on 609 of 612 team-games. On Dec 26 the ESPN path resolved all 45 missed NO legs: 2 confirmed flips, 1 possible, 42 ordinary misses.
- **A box-only measurement of the state.** Pulled-goalie seconds equal game length minus goalie time on ice, and empty-net goals equal skater goals minus the opposing goalies' goals against. Against play-by-play on 1,200 team-games the seconds correlate 0.970 and the empty-net goals agree on 1,200 of 1,200. The team half of the feature no longer needs play-by-play.
- **The moneyline as context.** It predicts empty-net goals a little (0.32 per game for a 65%+ favourite, 0.09 for its opponent) and seconds barely. The matching leg signal (favourites' NO legs under-hit) reverses after Dec 12, so it is logged, not used.
- **Guards the earlier spec lacked:** stale-state count, forecast-after-start flag, missing-line flag, leak guard, thin-state status.

**Decision:** keep weight at 0. Dollar impact: **$0** moved, $0 at risk. No ticket, rung, stake or gate changes.

## 2. Scope, data and constraints

- **Sources (JSON only):**
  - play-by-play, 600 games, 2026-09-29 to 2026-12-22: `research/nhl/cos050_cos051_2026-12-22/phys/pbp/`;
  - box scores, 611 games to Dec 26: `…/phys/box/` plus `data/raw/nhl_box/2026020601..611.json`;
  - production v3 forecasts: `data/predictions/nhl_<date>.json`;
  - schedule and start times: `data/raw/nhl_v2/schedule/<date>.json`;
  - DraftKings moneyline as captured by ESPN: `data/raw/nhl_v2/espn/<date>.json` and `CLA-073_scripts/nhl_espn_odds.jsonl` (150 games, Nov 27–Dec 26);
  - tracked Kalshi points legs: `CLA-240_scripts/kl240.jsonl` (2,435 legs, 15 dates, Dec 26 graded from the box);
  - ESPN game summaries with goal plays: `data/raw/grading/espn_nhl_*.json` (317 final games, Oct 28–Dec 26; not every game is present).
- **No shift charts are on disk.** `data/raw/nhl_v2/complete_stats/new_timeonice_*.json` was checked: 39 games with even-strength, power-play and short-handed seconds per skater, but no empty-net split. The player share stays a **proxy from event involvement**, as in CLA-158.
- **NHL play-by-play for Dec 26 is not on disk.** That slate is graded from the box, flips are tagged from ESPN goal plays, and the Dec 27 feed marks 8 teams' player state as stale.
- **Tools.** `python3` and `jq -f` are refused in this runner. All numbers come from inline `jq`. The `.jq` files in `CLA-248_scripts/` are the programs that ran. The Python port beside them has **not been executed**.
- **Kalshi coverage.** The tracker holds NHL points legs only (`KXNHLPTS`). There is no priced shots-on-goal leg, so shots results are model-relative.
- **pp** means percentage points. "Points" means hockey points (goals plus assists). Evidence labels: [M] measured here, [P] taken from an earlier report.

## 3. Feature definitions

All sums use games on **strictly earlier dates** than the slate (`game date < cutoff`, and `cutoff ≤ slate date` is enforced).

### 3.1 States

`situationCode` is four digits: away goalie, away skaters, home skaters, home goalie. For a skater on team T:

| State | Condition | Game situation |
|---|---|---|
| **EN-for** | opposing goalie digit is 0 | T leads late and can score into an empty net |
| **Six-on-five** | T's own goalie digit is 0 | T trails late with the extra attacker |

Shootouts are excluded.

### 3.2 Two measurements of team seconds

| Name | Definition | Availability |
|---|---|---|
| Play-by-play seconds (`seo`, `sxo`) | each event's code held until the next event in the period | needs play-by-play |
| **Box seconds** (`bseo`, `bsxo`) | `game length − Σ own goalies' TOI`, with `game length = max(3600, home goalie TOI sum, away goalie TOI sum)` | box score only |
| **Box empty-net goals** (`beng`) | `Σ own skater goals − Σ opposing goalies' goals against` | box score only |

### 3.3 Player share (proxy for on-ice time)

A player is involved in an event when named in it (faceoff, hit, shot, block, giveaway, takeaway, goal, assist, penalty).

| Field | Definition |
|---|---|
| `evsh` | player involvements ÷ team involvements, in games the player dressed |
| `toish` | player box TOI ÷ team skater TOI, same games |
| `reo` | `((eo + 20·evsh) / (teo + 20)) / evsh`; `eo`, `teo` are player and team EN-for involvements |
| `rxo` | the same with six-on-five involvements |
| `on_ice_share_en_for` | `min(1, 5·toish·reo)`; `on_ice_share_6v5 = min(1, 6·toish·rxo)` |
| `eos`, `xos` | share × the team's historical play-by-play seconds per game |
| `ents`, `xnts` | **the catalog's empty-net TOI share:** `eos` (or `xos`) ÷ player TOI per game |

### 3.4 Game context

With `ls` = league play-by-play seconds per team-game and `lsb` = league box seconds per team-game (38.8 on Dec 27):

- `ceo = ((T.seo + 10·ls)/(T.n + 10)) · ((O.sxo + 10·ls)/(O.n + 10)) / ls²`; `cxo` mirrors it.
- `ceo_box`, `cxo_box`: the same with box seconds and box game counts.
- `sdif` = team minus opponent goal differential per game, each shrunk with 10 games.
- `exp_team_sec_en_for = lsb · ceo_box`; `est_sec_en_for = on_ice_share_en_for · exp_team_sec_en_for` (six-on-five likewise).
- **Moneyline:** two-sided de-vigged win probability `p` from the DraftKings home and away prices, used only when ESPN shows the game as scheduled.
  - `exp_team_sec_en_for_ml = lsb + 33.0·(p − 0.5)`
  - `exp_team_eng_for_ml = 0.17 + 0.51·(p − 0.5)`
  - Both slopes are least-squares fits on 300 team-games (§6.2); they are descriptive.

### 3.5 Exposure and tilt (logged, never applied)

- `xeo = reo·ceo`, `xxo = rxo·cxo`.
- `Fp = 1 + 0.0454·reo·(ceo − 1) + 0.0339·rxo·(cxo − 1)` (points).
- `Fs = 1 + 0.0061·reo·(ceo − 1) + 0.0256·rxo·(cxo − 1)` (shots on goal).
- Tilted pmf: `p'(x) ∝ p(x)·F^x` on the normalised production pmf.
- The four constants are CLA-158's frozen pre-November state shares. Prior weights are 20 events and 10 games.

### 3.6 Status, flags and thresholds

Status, first match wins:

| Status | Condition |
|---|---|
| `NO_SCHEDULE` | forecast game id not in the schedule file |
| `TEAM_MISMATCH` | forecast team is neither side of that game |
| `LEAK_GUARD` | state cutoff is later than the slate date |
| `NO_PLAYER_STATE` | no prior involvement or TOI for the player |
| `THIN_STATE` | player has fewer than 10 prior games, or either team fewer than 5 |
| `OK` | otherwise |

Indices and tilt are computed only for `OK`; every other status gets `f = null` and `F = 1`.

| Flag | Rule | Meaning for the reader |
|---|---|---|
| `EN_STALE_STATE` | team or opponent has a box game with no play-by-play before the slate | player share is behind by that many games |
| `EN_FORECAST_AFTER_START` | forecast file stamped at or after puck drop | not a pre-game row; exclude from backtests |
| `EN_NO_PREGAME_LINE` | no two-sided line with scheduled status | moneyline fields are null |
| `EN_6V5_ROLE` | `rxo ≥ 1.5` and 8+ six-on-five involvements | persistent extra-attacker role |
| `EN_FOR_ROLE` | `reo ≥ 1.5` and 5+ EN-for involvements | weakly identified closer role |
| `EN_HEAVY_FAV` / `EN_HEAVY_DOG` | `p ≥ 0.65` / `p ≤ 0.35` | the only context with a visible state effect |
| `EN_NO3_WATCH` (leg level) | NO 3+ points leg | CLA-158 forward-watch family |

Tercile buckets (`low`, `mid`, `high`) for `xeo`, `xxo`, `reo`, `rxo`, `sdif`, `Fp` use cutpoints frozen from the 14 days before Dec 23 (`cuts_20261223.json`, 3,587 rows).

## 4. Pipeline

| Stage | Program | Does | Output rows |
|---|---|---|---:|
| 1 | `stage1_states.jq` | play-by-play → seconds by side, score at 55:00, per-skater involvement and goal / assist / shot parts by state | 600 games |
| 1b | `stage1b_box_states.jq` | box → box seconds, box empty-net goals, skater lines | 611 games |
| 2 | `stage2_asof.jq` | stages 1 + 1b + cutoff → league, team and player sums before the cutoff | about 865 per cutoff |
| 3 | `stage3_shadow.jq` | state + forecast + schedule + moneyline + cuts → skater rows | 222 / 491 / 323 |
| 4a | `stage4a_legs.jq` | skater rows + priced legs → leg rows | 96 / 299 |
| 4b | `stage4b_postmortem.jq` | leg rows + stage 1 + stage 1b → flip tags | 96 / 299 |
| 1c | `stage1c_espn_goals.jq` | ESPN summaries → goal list per game: period, second, side, empty-net label, deficit before the goal, scorer and assist name keys | 317 games |
| 4c | `stage4c_postmortem_espn.jq` | stage 4b rows + stage 1c + stage 1b → flip tags for legs with no NHL play-by-play | 299 |

Run times: stage 1 about two minutes for 600 games; stage 1c under a minute for 317 summaries; every other stage under five seconds.

**Nightly order for a production port:**

1. After the last final: stage 1b on new box scores, stage 1 on new play-by-play.
2. Morning of the slate: stage 2 with `cutoff = slate date`.
3. After the forecast file and the line capture exist, and before the first puck drop: stage 3.
4. When the leg universe is built: stage 4a. After settlement: stage 4b, then stage 1c and 4c for any game still without NHL play-by-play.

### 4.1 Parity and acceptance checks [M]

| Check | Result |
|---|---|
| Stage 1 output vs CLA-158 `en_games.jsonl` | byte-identical (same md5) |
| Stage 2 at cutoff Nov 28, CLA-158 golden player | `ev 306, eo 7, xo 15, teo 63, txo 122, tev 5223`; league `seo 25563, n 828`: all equal |
| Stage 3 on Dec 21 vs CLA-158 `en_lab.jsonl` | 175 of 176 rows joined; maximum absolute difference **0** on all 15 indices |
| Stage 4b recount vs tracked grade | 96 of 96 (Dec 21); 292 of 292 (Dec 26) |
| Stage 4b flips on Dec 21 vs CLA-158 point parts | the same 4 legs |
| Stage 1c goal counts vs play-by-play | equal on 611 of 612 team-games |
| Stage 1c empty-net goals vs play-by-play | equal on 609 of 612 team-games (115 against 116 goals) |
| Stage 4c points from ESPN names vs box points, Dec 26 | 291 of 292 legs |

The one unjoined Dec 21 row is a dressed skater who is absent from the forecast file.

## 5. Shadow-output schemas

All files are JSON lines. Proposed production paths (not created here): `research/shadow/nhl_en_share/nhl_en_share_<date>.jsonl`, `…/nhl_en_legs_<date>.jsonl`, `…/nhl_en_flip_<date>.jsonl`.

### 5.1 Skater row: `cla248.nhl10.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema`, `generated_at_utc`, `forecast_generated_utc` | string | versions and stamps |
| `slate_date`, `game_id`, `start_utc`, `home`, `away` | string | game keys |
| `athlete_id`, `player`, `player_key`, `team`, `opp`, `is_home`, `pos` | | join keys; `player_key` is the forecast file's key |
| `status`, `flags` | string, list | §3.6 |
| `state_cutoff`, `state_last_pbp_d`, `state_last_box_d` | string | provenance of the as-of state |
| `team_games_missing_pbp`, `opp_games_missing_pbp` | int | box games not yet in the player state |
| `n_prior_games`, `inv` | int, object | sample behind the share: `all`, `en_for`, `six_on_five`, `pts`, `pts_en_for`, `pts_6v5` |
| `f` | object or null | `evsh, toish, reo, rxo, ceo, cxo, ceo_box, cxo_box, xeo, xxo, sdif, eos, xos, on_ice_share_en_for, on_ice_share_6v5, ents, xnts, exp_team_sec_en_for, exp_team_sec_6v5, est_sec_en_for, est_sec_6v5, Fp, Fs` |
| `buckets` | object or null | tercile labels |
| `ml` | object or null | `home_win_prob, team_win_prob, details, total, exp_team_sec_en_for_ml, exp_team_eng_for_ml` |
| `markets.points`, `markets.shots_on_goal` | object or null | `F, mean_prod, mean_tilt, features_asof, rungs[]` |
| `rungs[]` | list | `k, dabble_line (k − 0.5), p_yes, p_no, p_yes_tilt, move_pp, class (floor / ceiling / mid), band (90-95, 95-98, 98+)`; points rungs 1–3, shots rungs 1–6 |
| `prot_required_on_yes` | bool | always `true` |
| `applied`, `weight`, `stake_usd_change` | | always `false`, `0`, `0` |

Abbreviated real row (Dec 27, shots market omitted):

```json
{"schema":"cla248.nhl10.v1","slate_date":"2026-12-27","game_id":"2026020612","home":"CHI","away":"PHI",
 "athlete_id":"8483493","player":"Frank Nazar","team":"CHI","opp":"PHI","status":"OK","flags":["EN_6V5_ROLE"],
 "state_cutoff":"2026-12-27","state_last_pbp_d":"2026-12-22","state_last_box_d":"2026-12-26",
 "team_games_missing_pbp":0,"n_prior_games":34,"inv":{"all":675,"en_for":11,"six_on_five":25,"pts":20,"pts_en_for":2,"pts_6v5":1},
 "f":{"reo":1.4093,"rxo":1.9184,"ceo":0.8164,"cxo":0.8191,"ceo_box":0.8752,"xeo":1.1505,"xxo":1.5713,"sdif":-0.7156,
      "ents":0.0087,"xnts":0.0186,"est_sec_en_for":15.0,"est_sec_6v5":24.0,"Fp":0.9765,"Fs":0.9895},
 "buckets":{"xeo":"high","xxo":"high","sdif":"low","Fp":"low"},
 "ml":{"team_win_prob":0.4170,"details":"PHI -155","exp_team_sec_en_for_ml":36.0,"exp_team_eng_for_ml":0.128},
 "markets":{"points":{"F":0.9765,"mean_prod":0.6008,"mean_tilt":0.5867,
   "rungs":[{"k":3,"dabble_line":2.5,"p_yes":0.0232,"p_no":0.9768,"p_yes_tilt":0.0218,"move_pp":-0.138,"class":"ceiling","band":"95-98"}]}},
 "prot_required_on_yes":true,"applied":false,"weight":0,"stake_usd_change":0}
```

### 5.2 Leg row: `cla248.nhl10.leg.v1`

`schema, slate_date, ticker, market, side, threshold, player, team, opp, athlete_id, game_id, join (OK / NO_SHADOW_ROW), ask, bid, mid, cal_p, p_prod_side, p_tilt_side, move_pp, status, flags, buckets, f {reo, rxo, ceo, cxo, xeo, xxo, sdif, Fp}, team_win_prob, flip_base_rate, watch, prot_required, action ("none"), applied (false), weight (0), stake_usd_change (0), result`

- `flip_base_rate` is the measured share of that leg type decided by a pulled-goalie point [P, CLA-158]: NO 1+ 1.45%, NO 2+ 1.57%, NO 3+ 3.31%; YES 1+ 3.9% of hits. It is **information, not a haircut**: the ask already contains it.
- `prot_required` is `true` for every YES leg.

### 5.3 Post-mortem row: `cla248.nhl10.pm.v1`

`schema, slate_date, ticker, market, side, threshold, player, team, athlete_id, game_id, src (pbp / box), stat_total, stat_en_for, stat_6v5, flip_status, lost_to_flip, saved_by_flip, team_sec_en_for_box, team_sec_6v5_box, team_eng_for_box, result, recount_hit, grade_agrees, ask, mid, buckets, flags, team_win_prob`

| `flip_status` | Rule |
|---|---|
| `DNP` | player in neither the box nor the play-by-play roster |
| `NO_FLIP` | `stat_total < k`, or play-by-play shows `stat_total − stat_en_for − stat_6v5 ≥ k` |
| `FLIP` | play-by-play shows `stat_total ≥ k` and `stat_total − stat_en_for − stat_6v5 < k` |
| `FLIP_IMPOSSIBLE_BOX` | no play-by-play; team has 0 box empty-net goals and 0 own-goalie-pulled seconds |
| `UNKNOWN_NO_PBP` | no play-by-play and the box cannot rule a flip out |

Stage 4c replaces the last two when an ESPN summary exists (`src` becomes `espn`) and adds `stat_6v5_likely`, `stat_6v5_possible`, `espn_points`, `points_agree_espn_box`:

| `flip_status` (ESPN path) | Rule |
|---|---|
| `NO_FLIP` | `stat_total < k`, or the leg stands after removing every labelled and candidate state point |
| `UNKNOWN_NAME_JOIN` | points found under the player's name in ESPN goal plays differ from box points |
| `FLIP` | removing points on ESPN-labelled **empty-net** goals takes the stat below `k` |
| `FLIP_LIKELY_6V5` | it also takes removing points on goals in the last 3 minutes of period 3 while trailing by 1–3, with own-goalie-pulled box seconds above 0 |
| `FLIP_POSSIBLE_6V5` | the same with the last 7 minutes |

ESPN names join on a letters-only key, or on first initial plus surname (on Dec 26 this recovered "Jake" against "Jacob" Middleton).

`lost_to_flip` is a NO leg with `FLIP`; `saved_by_flip` is a YES leg with `FLIP`. The six-on-five tiers never set either field.

### 5.4 How each consumer reads it

| Consumer | Reads | Uses | Must not |
|---|---|---|---|
| **Kalshi parlay builder** | leg rows by `ticker` + `side` | logs `flags`, `buckets`, `watch`, `team_win_prob` beside the leg; asserts `prot_required` on YES legs | change a probability, rung or stake; drop Protected Picks |
| **Dabble 16-leg builder** | skater rows by `player_key` + market + `dabble_line` | `p_yes` for More, `p_no` for Less (production values passed through); logs `p_yes_tilt` | change the slip size (always exactly 16) or subtract a flip haircut from an anchored leg |
| **Pre-bet audit** | skater and leg rows | prints one line per NHL leg: status, stale count, late-forecast flag, moneyline bucket, role flags, `flip_base_rate` | block a ticket on any of these |
| **Post-mortem** | pm rows | counts `lost_to_flip`, `saved_by_flip`, tickets carrying each flipped leg | treat `UNKNOWN_NO_PBP` as a flip |

The only hard stops a consumer should honour are data-integrity ones: skip rows with `status` of `LEAK_GUARD`, `TEAM_MISMATCH` or `NO_SCHEDULE`, and exclude `EN_FORECAST_AFTER_START` rows from any backtest.

## 6. Validation results

### 6.1 Box-only state measurement [M]

1,200 team-games (600 games with both sources).

| Quantity | Value |
|---|---:|
| Mean own-goalie-pulled seconds, play-by-play | 30.5 |
| Mean own-goalie-pulled seconds, box | 38.9 |
| Correlation | 0.970 (regulation games 0.972) |
| Box minus play-by-play | +8.4 s |
| Mean absolute difference | 8.7 s |
| Within 5 s / within 15 s | 63.5% / 79.2% |
| Agreement on "pulled 20+ s" | 92.3% |
| Empty-net goals for, box vs play-by-play | equal on **1,200 of 1,200** (213 goals each) |

- The play-by-play method holds each code until the next event, so it starts every pull late. Official goalie time on ice gives 28% more pulled-goalie time than CLA-158 reported (38.9 s per team-game against 30.5 s).
- Six team-games differ by 80 s or more. The cause is not resolved here (a long stretch with no event after the pull, or a goalie off the ice for another reason).
- Consequence: team seconds and empty-net goals can be updated from the box the same night. Only the player share needs play-by-play.

**ESPN goal adapter (stage 1c).** 306 games have both an ESPN summary and NHL play-by-play (612 team-games, Oct 28–Dec 22).

| Label | ESPN | Play-by-play | Both | Precision | Recall |
|---|---:|---:|---:|---:|---:|
| Goals per team-game | | | equal on 611 of 612 | | |
| Empty-net goal (ESPN `strength` = Empty Net) | 115 | 116 | 114 | 99.1% | 98.3% |
| Six-on-five goal, "likely" rule (last 3 minutes) | 40 | 53 | 35 | 87.5% | 66.0% |
| Six-on-five goal, "possible" rule (last 7 minutes) | 74 | 53 | 45 | 60.8% | 84.9% |

- ESPN has no label for a goal scored with the scorer's own goalie pulled, so that state is inferred from the clock, the score and the box seconds. It is a candidate list, not a measurement.
- Four of the 53 six-on-five goals came in team-games whose box shows zero own-goalie-pulled seconds, so the box-seconds condition costs about 8% of recall.
- Consequence: the empty-net half of the flip tag is safe on ESPN alone. The six-on-five half is reported as "likely" or "possible" and never counted as a confirmed flip.

### 6.2 Can the state be forecast? [M]

**As-of context, walk-forward.** 770 team-games on 51 dates, Nov 1–Dec 26; both teams 5+ prior games; target = box seconds attacking an empty net (mean 38.6, SD 57.6). No parameter is fitted.

| Predictor | r with seconds | r with empty-net goals for |
|---|---:|---:|
| `ceo` (play-by-play history) | 0.114 | 0.066 |
| `ceo_box` (box history) | 0.120 | 0.074 |
| `sdif` (goal differential) | 0.080 | 0.097 |

| Tercile | n | `ceo_box` mean | Seconds | Empty-net goals for |
|---|---:|---:|---:|---:|
| `ceo_box` low | 256 | 0.64 | 34.4 | 0.160 |
| `ceo_box` mid | 257 | 0.94 | 34.0 | 0.156 |
| `ceo_box` high | 257 | 1.42 | 47.3 | 0.233 |
| `sdif` low / mid / high | 256 / 257 / 257 | | 30.7 / 38.2 / 46.7 | 0.129 / 0.191 / 0.230 |

By half (Nov 1–28, Nov 29–Dec 26): `ceo` 0.126 and 0.100; `ceo_box` 0.139 and 0.099. The two forms correlate 0.983 with each other, so the box form can replace the play-by-play form.

**Moneyline.** 150 games with a scheduled-status DraftKings line, Nov 27–Dec 26 (300 team-games; favourite's implied probability includes the vig).

| Team's implied win probability | n | Seconds attacking an empty net | Empty-net goals for |
|---|---:|---:|---:|
| under 0.35 | 47 | 27.9 | 0.085 |
| 0.35–0.45 | 79 | 39.5 | 0.114 |
| 0.45–0.55 | 48 | 44.5 | 0.208 |
| 0.55–0.65 | 79 | 39.0 | 0.165 |
| 0.65 and over | 47 | 48.0 | 0.319 |

- Slope: 33.0 seconds and 0.51 empty-net goals per unit of win probability. Correlation 0.081 (seconds) and 0.177 (goals).
- Split by date: a slope fitted on the first 150 team-games (35.3) lowers squared error on the last 150 by 0.6% (3,153 against 3,173). The test-half correlation is 0.080.

**Forward day, Dec 26** (22 team-games): mean realised 32.5 s. Correlation with `ceo` 0.12, `ceo_box` 0.12, moneyline 0.07 (0.21 with empty-net goals). Mean absolute error: league mean 40.7 s, box context 38.9 s, moneyline 40.3 s. Favourites attacked an empty net for 29.7 s and underdogs for 35.2 s; three empty-net goals in 11 games.

Reading: pulled-goalie time is close to unforecastable before the game (r about 0.1 by any route). The moneyline says something about who scores the empty-netter, and nothing a points price would not already hold.

### 6.3 Forward day, model side [M]

Dec 26: 491 forecast rows, 461 with `OK` status, 381 of them dressed (396 skaters dressed; 96.2% coverage). Outcomes from the box. Standard errors are clustered by game (11 games). Difference = tilted minus production; negative is better.

| Leg set | n | Claimed | Hit | Production Brier | Tilt change |
|---|---:|---:|---:|---:|---:|
| All rungs (points 1–3, shots 1–5) | 3,048 | | | 0.121295 | +0.000046 ± 0.000113 |
| **All 90%+ legs** | 1,387 | 96.76% | 96.83% | 0.029494 | +0.000004 ± 0.000023 |
| Points ceilings 90%+ | 650 | 97.33% | 97.69% | 0.022011 | −0.000011 ± 0.000027 |
| Shots ceilings 90%+ | 696 | 96.49% | 96.41% | 0.033092 | +0.000015 ± 0.000057 |
| Shots floors 90%+ (YES 1+) | 41 | 92.27% | 90.24% | 0.087054 | +0.000056 ± 0.000225 |

Points ceilings 90%+ by frozen bucket:

| Split | Bucket | n | Claimed | Hit | Gap (pp) |
|---|---|---:|---:|---:|---:|
| EN-for exposure `xeo` | low | 239 | 97.57% | 98.33% | +0.76 |
| | mid | 193 | 97.35% | 97.41% | +0.06 |
| | high | 218 | 97.04% | 97.25% | +0.21 |
| Team strength `sdif` | low | 245 | 97.57% | 97.55% | −0.02 |
| | mid | 177 | 97.22% | 98.31% | +1.09 |
| | high | 228 | 97.14% | 97.37% | +0.23 |

- The tilt does nothing on the unseen slate, as in CLA-158's 43 slates (−0.000003 ± 0.000006 [P]).
- High-minus-low `xeo` is −0.55 pp with a binomial standard error near 1.4 pp. CLA-158 measured −0.89 ± 0.36 [P]. One slate cannot confirm or refute it.
- No points floor reaches 90% in production, so there is no protected-floor test on this side.

### 6.4 Forward day, tracked Kalshi points legs [M]

299 legs; 7 did not dress; 292 graded (recount equals the tracked grade on all 292). 285 are NO legs. Three NO legs have `THIN_STATE` and no bucket.

| Set | n | Ask | Mid | Hit | Hit − ask (pp) |
|---|---:|---:|---:|---:|---:|
| NO, all | 285 | 83.26c | 82.24c | 84.21% | +0.95 |
| NO, ask 90c+ | 100 | 93.08c | 91.92c | 97.00% | +3.92 |
| NO 3+ (`EN_NO3_WATCH`) | 36 | 93.06c | 92.10c | 97.22% | +4.16 |
| `xeo` low / mid / high | 88 / 92 / 102 | 83.10 / 83.80 / 82.99c | | 82.95 / 84.78 / 85.29% | −0.15 / +0.98 / +2.30 |
| `sdif` low / mid / high | 101 / 75 / 106 | 82.68 / 84.71 / 82.87c | | 82.18 / 85.33 / 85.85% | −0.50 / +0.63 / +2.98 |
| `Fp` low / mid / high | 88 / 98 / 96 | 82.92 / 82.77 / 84.17c | | 84.09 / 84.69 / 84.38% | +1.17 / +1.93 / +0.21 |
| De-vigged win probability ≤ 0.42 / middle / ≥ 0.58 | 76 / 130 / 79 | 82.87 / 84.20 / 82.10c | | 82.89 / 86.92 / 81.01% | +0.03 / +2.72 / −1.09 |
| `EN_6V5_ROLE` flagged / not | 101 / 184 | 84.15 / 82.78c | | 86.14 / 83.15% | +1.99 / +0.37 |

- **High-minus-low `xeo` is +2.4 pp** (binomial standard error about 5.3 pp). The block series is now −8.6, −4.7, −0.4 [P], **+2.4** pp. The CLA-158 gap has not returned.
- The team-strength split has also turned: CLA-158 had weaker teams' NO legs at +4.9 pp and stronger at −2.7 pp [P]; on Dec 26 they are −0.5 and +3.0.
- Seven YES legs is too few to say anything about protected star floors.

### 6.5 Moneyline split on tracked NO legs, Dec 3–26 [M]

2,196 of 2,367 graded NO legs joined to a scheduled-status line (14 dates). Buckets use the favourite's vig-inclusive implied probability (0.58 is about −138). Standard errors are date-clustered.

| Skater's team | n | Ask | Hit | Hit − ask (pp) | Hit − mid (pp) | Team empty-net goals per leg |
|---|---:|---:|---:|---:|---:|---:|
| Underdog (≤ 0.42) | 691 | 84.02c | 87.26% | +3.24 ± 1.79 | +4.34 | 0.068 |
| Middle | 571 | 83.65c | 84.24% | +0.59 ± 2.68 | +1.70 | 0.212 |
| Favourite (≥ 0.58) | 934 | 82.19c | 77.52% | −4.68 ± 2.11 | −3.49 | 0.208 |
| Favourite, ask 90c+ | 278 | 92.53c | 87.77% | −4.76 ± 2.47 | −2.77 | 0.187 |
| Favourite, NO 3+ | 150 | 90.04c | 87.33% | −2.71 ± 2.21 | −1.98 | 0.193 |

By date block (hit − ask, pp):

| Block | Favourite | n | Underdog | n |
|---|---:|---:|---:|---:|
| Dec 3–8 | −9.53 ± 2.13 | 437 | +4.10 ± 2.60 | 317 |
| Dec 9–12 | −5.37 ± 1.84 | 272 | +6.32 ± 2.27 | 190 |
| Dec 16–21 | **+8.48 ± 1.01** | 117 | −2.61 ± 9.81 | 82 |
| Dec 26 | **+2.48** | 108 | −0.44 | 102 |

- Pooled, favourites' skaters lose 4.7 pp against the ask (z −2.2). That looks like a veto.
- **It is two early blocks.** The sign flips in both later blocks. This is the fading opponent-strength pattern that CLA-120, CLA-150 and CLA-158 each found with a different proxy [P].
- Favourites' legs sit in games with a team empty-net goal three times as often as underdogs' legs (0.21 against 0.07). The mechanism is real. The leg-level edge is not stable.
- **No moneyline veto.** The flag is logged so the next test starts with clean, pre-registered buckets.

### 6.6 Post-mortem tagger [M]

| Slate | Path | Legs | Recount agrees | Lost NO legs | `FLIP` | Six-on-five likely / possible | Ordinary miss | Unresolved |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | play-by-play (4b) | 96 | 96 of 96 | 20 | **4** | | 16 | 0 |
| Dec 26 | box only (4b) | 299 (7 DNP) | 292 of 292 | 45 | | | 8 cleared | 37 |
| Dec 26 | ESPN (4c) | 299 (7 DNP) | 292 of 292 | 45 | **2** | 0 / 1 | 42 | 0 |

- Dec 21 flips: Marner NO 2+ (76c), Monahan NO 1+ (63c, a six-on-five point), McMichael NO 2+ (93c), Rossi NO 2+ (85c). They are the same four legs CLA-158's point parts imply. Four of 20 misses on that slate were pure pulled-goalie variance.
- The box-only rule clears 8 of 45 misses (18%) and cannot confirm a flip. It is a last resort.
- **The ESPN path resolves the slate.** Two confirmed flips, both on the Kings' empty-net goal: Kempe NO 2+ (78c) and Panarin NO 2+ (72c). One possible six-on-five flip: Kent Johnson NO 2+ (85c), a goal with 6:51 left while down two; Columbus's goalie was off for only 60 seconds in total, so it is probably an ordinary goal.
- Confirmed flips are 2 of 285 graded NO legs (0.7%) on Dec 26 and 4 of 96 (4.2%) on Dec 21. CLA-158's rate on 2,047 legs was 1.76% [P]. Slate-to-slate swings of this size are what a 1–2% event produces.
- The one missed NO 3+ leg on Dec 26 (Tage Thompson) is an ordinary miss.
- Forward-watch count for NO 3+ legs: 8 confirmed flips in 242 legs to Dec 21 [P], plus 0 in 36 on Dec 26. Running total 8 of 278 (2.9%).
- ESPN name join: points summed from ESPN goal plays equal box points on 291 of 292 legs. The exception (Maccelli NO 2+: 1 box point, 0 found in ESPN goal text) was below its threshold, so no tag depended on it; a miss of that kind on a leg at its threshold is reported as `UNKNOWN_NAME_JOIN`.

### 6.7 Today's feed, Dec 27 [M]

| Item | Value |
|---|---:|
| Rows / `OK` / `THIN_STATE` / `NO_PLAYER_STATE` | 323 / 296 / 20 / 7 |
| Games | 7 |
| Rows flagged `EN_STALE_STATE` | 185 (8 teams played Dec 26) |
| De-vigged win probability range | 0.355–0.645 (no heavy favourite) |
| `EN_6V5_ROLE` / `EN_FOR_ROLE` rows | 52 / 41 |
| 90%+ rungs: points ceilings / shots ceilings / shots floors | 504 / 880 / 18 |
| Mean absolute tilt move on those | 0.056 / 0.055 / 0.255 pp |
| Largest tilt move on a 90%+ rung | 1.08 pp |
| Rungs that would cross the 90% line under the tilt | 8 of 2,664 |
| `Fp` 5th / 50th / 95th percentile | 0.972 / 0.997 / 1.028 |
| Estimated EN-for seconds, median / 95th | 8.0 / 26.6 |
| Estimated six-on-five seconds, median / 95th | 7.5 / 36.4 |
| Empty-net TOI share `ents`, median / 95th | 0.65% / 2.2% |
| Mean row size | 3.5 KB |

Largest estimated six-on-five roles today: Kent Johnson (CBJ, 58 s), Cale Makar (COL, 55 s), Gabriel Landeskog (COL, 49 s), Artturi Lehkonen (COL, 46 s), Matthew Schaefer (NYI, 43 s). These are role descriptions. They are not bet signals.

## 7. Unit tests and goldens

**What ran (jq).** The parity checks in §4.1, plus the fixtures in `CLA-248_scripts/tests/`:

| File | Content |
|---|---|
| `fixture_pbp_game.json`, `expected_stage1_fixture.json` | synthetic game with a late away-goalie pull, an empty-net goal with one assist, a six-on-five goal, shots in each state and a shootout play that must be ignored; expected stage 1 output produced by running the program |
| `fixture_box_game.json`, `expected_stage1b_fixture.json` | synthetic box score and its stage 1b output |
| `golden_state_20261128.jsonl` | league, player and team rows behind the CLA-158 golden index values |
| `golden_shadow_20261221.jsonl`, `golden_shadow_inputs_20261221.jsonl` | real skater rows and the minimal inputs that reproduce them |
| `assertions.jq`, `res_assertions.json` | 46 named boolean checks; **46 of 46 pass** (golden counts and indices, tilt identity and direction, moneyline conversion and de-vig, six flip-rule cases, bucket edges, status precedence, box seconds in regulation and overtime, fixture seconds and state parts, shootout ignored, box equals play-by-play on the fixture, team-code map) |
| `fixture_notes.md` | what each expected fixture number is and why |

**Unit-test examples** (each value below came out of a stage run in this session):

| Case | Input | Expected |
|---|---|---|
| Golden indices | player 8481542 as of Nov 28: `ev 306, tev 5223, eo 7, teo 63, xo 15, txo 122`; team `n 25, seo 550, sxo 1327`; opponent `n 25, seo 970, sxo 453`; league `seo 25563, n 828` | `evsh 0.058587, reo 1.680487, rxo 1.943869, ceo 0.560223, cxo 1.791400, Fp 1.018599` |
| Box seconds | game 2026020601: home goalies 58:20 + 0:00, away 60:00 | `len 3600, hp 100, ap 0, heng 0, aeng 0` |
| Overtime length | game 2026020604: longest goalie sum 62:44 | `len 3764`, away pulled 35 s |
| Moneyline | home +130, away −155 | raw 0.434783 and 0.607843; de-vigged home 0.417007 |
| Tilt | points pmf with `Fp 0.976486`, rung 3 | `p_yes 0.023195 → 0.021820`, move −0.1375 pp |
| Leg annotation | Fantilli NO 2+, Dec 26, ask 88c, bid 85c | `p_prod_side 0.877475, p_tilt_side 0.878483, mid 0.865, flip_base_rate 0.0157, prot_required false` |
| Flip, NO leg | McMichael NO 2+, Dec 21: points 2, EN-for 1, six-on-five 0 | `FLIP`, `lost_to_flip true` |
| Flip, box fallback | lost NO leg, team box empty-net goals 0, own-goalie seconds 0 | `FLIP_IMPOSSIBLE_BOX` |
| Status precedence | cutoff later than slate date | `LEAK_GUARD`, `f null`, `F 1` |
| Tilt identity | any pmf, `F = 1` | unchanged; sum stays 1 |

**Python port.** `en_toi_share.py` (standard library only; stages 1, 1b, 2, 3, 4a and 4b with an `argparse` CLI) and `test_en_toi_share.py` (loads the fixtures and goldens above and asserts equality with the jq outputs to 1e-9). **Neither has been executed.** Three caveats on the port:

- Stages 1, 1b, 2 and 3 were ported from the programs that ran. `annotate_leg` and `postmortem_leg` were written from a prose specification, and `postmortem_leg` was then edited by hand to match the stage 4b precedence (`NO_BOX`, `DNP`, stat below threshold, play-by-play rule, box rule). That edit is unexecuted too.
- The ESPN adapter (stages 1c and 4c) was added after the port was specified and exists only as jq.
- The saved stage 1, 1b, 2 and 3 `.jq` files have the same md5 as the text that was executed, and re-running stages 2 and 3 from the saved text reproduced `state248_20261128.jsonl` and the Dec 21 feed byte for byte (after removing `generated_at_utc`). The stage 1c, 4a, 4b, 4c and `an_*.jq` files were typed from the executed commands and not re-run. First command for whoever picks this up: `python3 -m unittest test_en_toi_share.py` from the scripts folder. If any test fails, the jq output is the reference.

## 8. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | No points floor reaches 90% in production. 3.9% of star 1+ point hits needed a pulled-goalie point [P]; the feed cannot say which. | None. Protected Picks stay enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. |
| Right-tail breakouts | Pulled-goalie states hold 4.5% + 3.4% of skater points [P]. Role flags persist (six-on-five r 0.40 [P]) but add nothing to a priced leg. | None. No breakout flag. |
| Tail-total and spread boosters | Empty-net goals are forecastable only through the moneyline (0.32 vs 0.09 per game at the extremes), which every spread price already uses. NO Over 9.5 is unaffected even in hindsight [P]. | None. |
| Dabble 16-leg accuracy | Feed exposes `dabble_line`, `p_yes`, `p_no` per rung. The tilt moves a 90%+ rung by 0.06 pp on average. | Slips stay at exactly 16 legs. No haircut on anchored legs. |
| Combo multiplier efficiency | No change in any leg probability. | None. |
| Pre-bet audit | Four data-quality flags plus the moneyline bucket per NHL leg. On Dec 21, 46 of 222 forecast rows were stamped after a puck drop; on Dec 27, 185 of 323 rows have a stale player state. | Adopt as a printed line. It blocks nothing. |
| Post-mortem audit | Flip tag recount matched 388 of 388 legs on two slates. 4 of 20 misses on Dec 21 and 2 of 45 on Dec 26 were confirmed flips. The ESPN path works with no NHL play-by-play. | Adopt under the gate in §9. |

**Exposure rule.** CLA-158 found 9 flipped legs spread over 36 tickets through reuse [P]. The flip is rare and cannot be forecast, so its cost scales with how many tickets carry the leg. That supports the standing rule: when a safer ceiling rung is at its exposure cap, switch to a different player; do not drop to a tighter rung and do not stack the same leg further. For scale only, with an illustrative $10 ticket: a NO 2+ leg at a 1.57% flip rate costs $0.16 of expected stake on one ticket and $0.79 on five, and all five lose together.

## 9. Promotion criteria

**A. Post-mortem flip tag (descriptive; no decision uses it).** Turn on when all hold:

1. a play source (NHL play-by-play or an ESPN summary) for at least 95% of a slate's games is on disk by 6:00 AM PT the next morning, on 7 consecutive slates;
2. recount agrees with the ledger grade on at least 99% of rows (388 of 388 here; 1,561 of 1,561 in CLA-158);
3. `UNKNOWN_NO_PBP` plus `UNKNOWN_NAME_JOIN` is under 5% of missed legs (0 of 45 on Dec 26 through ESPN);
4. on any slate with both sources, ESPN empty-net goals equal play-by-play on at least 98% of team-games (99.5% here).

Only `FLIP` counts as variance in the loss autopsy. `FLIP_LIKELY_6V5` and `FLIP_POSSIBLE_6V5` are listed for a human to check.

**B. Shadow feed logging (weight 0).** Turn on when all hold over 14 consecutive slates:

1. `OK` status on at least 90% of dressed skaters (96.2% on Dec 26);
2. zero `LEAK_GUARD`, `TEAM_MISMATCH` or `NO_SCHEDULE` rows;
3. the Python port passes its unit tests and reproduces one jq slate file exactly after `generated_at_utc` is removed.

**C. Tilt with weight above 0.** Stays rejected. CLA-158's reopen conditions stand, all required:

1. true shift-overlap seconds by state for two full seasons, and the proxy correlates at least 0.6 with them;
2. forecast vs realised team seconds correlate at least 0.30 out of sample (0.12 here);
3. at least 5,000 legs at 90%+ on 60+ slates with a Brier change of −0.0002 or better, date-clustered z at or below −2, same sign in 4 of 5 folds;
4. at least 1,500 real Kalshi legs on 30+ dates with a flagged-minus-unflagged gap against the **mid** of 2 pp or more that survives the team-strength double sort and does not shrink across three date blocks;
5. no loss on `*PROT` YES floors.

**D. Moneyline bucket as a NO-leg veto.** Rejected today. Reopen only if, on legs dated after Dec 26:

1. at least 1,500 NO legs on 30+ dates;
2. favourite-minus-underdog gap against the mid of −2 pp or worse, date-clustered z at or below −2;
3. same sign in at least 3 of 4 consecutive date blocks (2 of 4 now, and the two most recent are the wrong sign);
4. the gap remains after applying the standing `min(model, mid)` anchor.

**E. Box-only team state.** Accepted for the shadow feed: correlation with play-by-play seconds at least 0.95 (0.970) and empty-net goals equal on at least 99.5% of team-games (100%).

**Kill rule.** Stop writing the skater feed if, after 60 logged slates, the high-minus-low `xeo` contrast on Kalshi NO legs is inside ±2 pp with a standard error under 1.5 pp. Keep the flip tag regardless.

**Forward watch (no action).** Share of NO 3+ points legs lost only to a pulled-goalie point. Review at 1,000 tagged legs. Act only if the rate stays above 2.5% **and** those legs under-hit the mid by 2 pp or more.

## 10. Limits

- **Proxy, not ice time.** No shift charts are on disk. EN-for involvement is thin (3,003 events in 600 games).
- **One forward slate.** Dec 26 has 11 games; bucket gaps there carry standard errors of 1.4 pp (production ceilings) to 5 pp (Kalshi legs). It can fail to contradict CLA-158; it cannot confirm anything.
- **No NHL play-by-play for Dec 26.** The post-mortem on that slate rests on ESPN goal plays: exact for empty-net goals, inferred for six-on-five goals (precision 61–88%, recall 66–85%). The Dec 27 player state is one game behind for 8 teams.
- **ESPN coverage is partial.** 317 summaries are on disk against 413 games played in the same window (Oct 28–Dec 26). No ESPN summary exists for the Dec 21 slate, so the ESPN path could not be checked leg by leg against play-by-play flips; the check is at team-game level (§6.1).
- **Model-relative shots results.** There is no Kalshi shots-on-goal series on disk.
- **Moneyline sample.** 150 games from Nov 27; the walk-forward check is a single split. §6.5 uses a vig-inclusive one-sided price; the feed uses a two-sided de-vigged price, so bucket counts differ slightly (79 against 108 favourite legs on Dec 26).
- **Tracked legs use the ask and mid as logged.** Quote width was not filtered; CLA-125 showed wide quotes distort ask-relative gaps [P].
- **The 8.4-second gap** between box and play-by-play seconds is explained only in part; six team-games differ by 80 s or more.
- **Bucket cutpoints** are frozen from Dec 9–22 and should be refreshed every 14 days in a production port.
- **Multiplicity.** About ten splits were read on the forward day. None is significant, which is the expected result under the null.
- **Python was unavailable.** The port and its tests are unexecuted; a fork subagent wrote them alongside this run.

## Appendix A. Reference pseudocode

```
# stage 1b: box-only state
goalie_sec[t] = sum(mmss(g.toi) for g in box[t].goalies)
game_len      = max(3600, goalie_sec[home], goalie_sec[away])
own_pulled[t] = game_len - goalie_sec[t]             # six-on-five seconds for t, EN-for seconds for the opponent
en_goals[t]   = sum(skater goals of t) - sum(goalsAgainst of opponent goalies)

# stage 2: as-of sums (only games with date < cutoff; assert cutoff <= slate date)
player: n, toi, ev, eo, xo, pts, pe, px, and team sums in games dressed: tev, teo, txo, ttoi
team:   n, seo, sxo, gf, ga (play-by-play games); nb, bseo, bsxo, beng (box games)
league: n, seo (play-by-play); nb, bsec (box)

# stage 3: indices for an OK row
evsh  = ev / tev;  toish = toi / ttoi
reo   = ((eo + 20*evsh) / (teo + 20)) / evsh
rxo   = ((xo + 20*evsh) / (txo + 20)) / evsh
ls    = league.seo / league.n;  lsb = league.bsec / league.nb
ceo   = ((T.seo + 10*ls)/(T.n + 10)) * ((O.sxo + 10*ls)/(O.n + 10)) / ls**2
cxo   = ((T.sxo + 10*ls)/(T.n + 10)) * ((O.seo + 10*ls)/(O.n + 10)) / ls**2
ceo_box, cxo_box: same with bseo, bsxo, nb, lsb
Fp    = 1 + 0.0454*reo*(ceo - 1) + 0.0339*rxo*(cxo - 1)        # logged, weight 0
Fs    = 1 + 0.0061*reo*(ceo - 1) + 0.0256*rxo*(cxo - 1)
p_tilt(x) = p(x) * F**x / Z
p_home = imp(ml_home) / (imp(ml_home) + imp(ml_away))          # only if status is scheduled
exp_team_sec_en_for_ml = lsb + 33.0*(p_team - 0.5)

# stage 4b: flip tag for a leg with threshold k
if no box and no play-by-play: NO_BOX
elif player absent:            DNP
elif stat < k:                 NO_FLIP
elif play-by-play:             FLIP if stat - stat_en_for - stat_6v5 < k else NO_FLIP
elif en_goals[team] == 0 and own_pulled[team] == 0: FLIP_IMPOSSIBLE_BOX
else:                          UNKNOWN_NO_PBP

# stage 4c: ESPN path for a leg with no NHL play-by-play
mine     = ESPN goals by the player's side that name the player (scorer or assist)
pe       = count(mine where strength == "Empty Net")
late(m)  = period 3, trailing by 1..3 before the goal, own_pulled[team] > 0, m minutes or less remaining
px_likely, px_possible = count(mine not empty-net where late(3)), count(... late(7))
if stat < k:                       NO_FLIP
elif len(mine) != stat:            UNKNOWN_NAME_JOIN
elif stat - pe < k:                FLIP
elif stat - pe - px_likely < k:    FLIP_LIKELY_6V5
elif stat - pe - px_possible < k:  FLIP_POSSIBLE_6V5
else:                              NO_FLIP
```

## Appendix B. Files

All under `research/claude_architect/reports/CLA-248_scripts/` (the README there has the run commands and file table).

| File | Content |
|---|---|
| `stage1_states.jq`, `stage1b_box_states.jq`, `stage1c_espn_goals.jq`, `stage2_asof.jq`, `stage3_shadow.jq`, `stage4a_legs.jq`, `stage4b_postmortem.jq`, `stage4c_postmortem_espn.jq` | the eight programs that ran |
| `an_*.jq` | the six analysis programs behind §6 |
| `stage1_games.jsonl`, `stage1b_box_states.jsonl`, `stage1c_espn_goals.jsonl` | per-game state extracts (600, 611 and 317 games) |
| `postmortem_nhl10_20261226_espn.jsonl`, `res_espn_adapter_validation.json` | ESPN-path flip tags for Dec 26; adapter validation (§6.1) |
| `state248_<cutoff>.jsonl` | as-of states for Nov 28, Dec 21, Dec 26, Dec 27 |
| `cuts_20261223.json` | frozen bucket cutpoints and moneyline constants |
| `shadow_nhl10_<date>.jsonl` | skater feeds for Dec 21, Dec 26, Dec 27 |
| `legs_nhl10_<date>.jsonl`, `postmortem_nhl10_<date>.jsonl` | leg and flip rows for Dec 21 and Dec 26 |
| `res_fwd_dec26_model.json` | §6.2 forward day, §6.3 |
| `res_fwd_dec26_kalshi.json` | §6.4, §6.6 |
| `res_kalshi_no_by_moneyline.json` | §6.5 |
| `res_context_walkforward.json` | §6.2 |
| `en_toi_share.py`, `test_en_toi_share.py` | unexecuted Python port and unit tests |
| `tests/` | fixtures, goldens, jq assertions |
