# CLA-253 — Implementation prototype: possession length and transition frequency

Worker 4, 2026-12-27. Research, spec and prototype only. Nothing was wired, placed, committed or pushed. No SQLite file was opened. No production file was read for editing or changed.

## 0. Read this first

**Verdict: the prototype works and stays shadow-only at $0.** It rebuilds possessions from ESPN play-by-play for the NBA and NCAAB, produces leak-free as-of features for tonight's slate, and writes shadow rows that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. It reproduces the validation brief (CLA-163) to machine precision. It changes no leg probability, rung, gate or stake, because the leg-level tests below give no reason to.

| Question | Answer |
|---|---|
| Does the feed measure the right thing? | Yes. Reconstructed points equal the final score in 688 of 688 NBA team-games and 5,488 of 5,494 NCAAB team-games |
| Does it predict the process out of sample? | Yes. Walk-forward Brier beats climatology on both events in both sports (NCAAB 0.184 vs 0.235 on pace) |
| Does it improve any leg's hit probability or calibration? | No. A flag-learned shift does not beat the Kalshi mid on any NBA market (points: Brier 0.14396 vs 0.14407, z = −0.4) |
| Did the two CLA-163 shadow leads confirm on new data? | No. Dec 26 points legs: +6.1 points, z = 0.6 on 34 legs. The NCAAB flag in walk-forward form is z = 0.05 at one leg per game |
| Do possession tags explain 90¢+ misses? | No. Misses carry an adverse tag no more often than hits do |
| Dollars at risk | $0 |

**What ran.** Five stages, all as inline `jq` (Python, DuckDB and `jq -f` are refused in this runner). 32 of 32 fixture assertions pass. The Python port and its unit-test file beside the report were written here and **never executed**. The saved `stage_*.jq` files hold the program text that ran inline; they could **not be re-run from disk** in this runner (command substitution is refused as well), so check them against `tests/out_stage_*.jsonl` before use (commands in the README).

**What did not run, and why.**

| Not run | Reason |
|---|---|
| NFL, NHL, NCAAF, MLB | Possession length and transition frequency are basketball quantities (catalog row NCAAB-05). The leg annotator returns `NOT_APPLICABLE` for those four sports so readers can tell "no feed by design" from "feed failed" |
| NBA slates Dec 22, 23, 24, 26 as history | No summaries on disk. 22 of tonight's 24 NBA game-side rows are marked `OK_STALE` |
| NCAAB forward legs | No graded NCAAB total legs exist after Dec 23 (holiday break) |
| The Python port and its unit tests | Python is refused here. The tests compare the port with the `jq` outputs in `tests/` |
| True tracking or charted transition data | Not on disk for any sport (CLA-164) |

Labels: [M] measured in this session; [C] computed from measured values; [V] read from another report.

## 1. Bottom line

1. **Working pipeline, two sports, one code path.** One reconstruction program handles both sports through a config row (period length, transition window, steal convention). NBA: 344 games, 688 team-games, 7,221 player-games. NCAAB: 2,747 games, 5,494 team-games [M].
2. **Exact parity with earlier work.** NBA stage A equals CLA-163's team-game table on every field in 688 of 688 rows. NCAAB stage A equals CLA-069's on 5,493 of 5,493 shared rows. Stage B equals CLA-163's leg features on 13,174 of 13,174 legs (largest gap 1e-14) [M].
3. **The features forecast the process.** NBA as-of expected transition share correlates 0.35 with the realised share and expected possession length 0.47; NCAAB 0.50 and 0.60 [M].
4. **The market already holds it.** No walk-forward gain on NBA points, rebounds, assists or threes legs. At 90%+ the mid's selections hit 92.3% against a stated 92.9%; the flag-shifted selections hit 92.7% against 93.0% on 17 fewer legs [M].
5. **First forward day does not confirm the NBA points lead.** 34 points legs on Dec 26: same sign, z = 0.6 [M].
6. **The NCAAB low-transition flag fades in walk-forward form.** 941 NO Over legs at 90¢+: flagged legs hit 91.2% against kept legs' 94.6% (z = −1.5 by game). With one leg per game the gap is +0.1 points (z = 0.05) [M].
7. **One new in-sample observation on protected legs, not confirmed forward.** `*PROT` YES legs against opponents ranked 1–10 for transition allowed beat their ask by 3.6 points; the rest missed it by 7.6 (z = 2.9, 55 games, 4 dates). On Dec 26 the same split was +2.6 points, z = 0.3 [M]. Logged, not used.
8. **Post-mortem tags are context, not causes.** 27.6% of NO misses at 90¢+ carry an adverse possession tag; 30.3% of NO hits do too [M].
9. **Pre-bet audit works as a standing-rule check.** On 265 graded Dec 26 NBA legs it flags 26 YES player props without `*PROT` [M].
10. **Decision.** Keep the feed as a shadow log and a post-mortem column. No probability change. Criteria to revisit are fixed in §9.

## 2. What was built

All files are under `research/claude_architect/reports/CLA-253_scripts/`.

| Stage | Program | Input | Output | Ran here |
|---|---|---|---|---|
| A. Possessions | `stage_a_possessions.jq` | ESPN summaries (`data/raw/nba_v2/summary`, `data/cbb/summaries`) | `stage_a_nba.jsonl` (7,909 rows), `stage_a_ncaab.jsonl` (5,494) | Yes |
| B. As-of features | `stage_b_asof.jq` | stage A rows + slate targets | `stage_b_nba.jsonl`, `stage_b_ncaab.jsonl` | Yes |
| C. Shadow rows | `stage_c_shadow.jq` | stage B rows | `shadow_poss_nba_2026-12-27.jsonl` (448), `shadow_poss_nba_2026-12-26.jsonl` (16), `shadow_poss_ncaab_2026-12-27.jsonl` (8), `shadow_poss_ncaab_2026-12-28.jsonl` (72) | Yes |
| D. Leg join and post-mortem | `stage_d_leg_join.jq`, `stage_d_postmortem.jq` | stage B rows + graded legs | `legs253.jsonl` (13,174), `pm253.jsonl` (13,174) | Yes |
| E. Pre-bet leg annotator | `stage_e_leg_annotate.jq` | shadow rows + candidate legs | `leg_audit_nba_2026-12-26.jsonl` (265) | Yes |
| Python port | `poss_transition.py`, `test_poss_transition.py` | same | same schemas | **No** |
| Fixtures | `tests/` | two synthetic games, 1,494 synthetic rows, 31 synthetic legs | goldens `out_stage_a` … `out_stage_e` | Yes, 32 of 32 assertions |

Slate targets come from `data/raw/nba_v2/scoreboard/<date>.json`, `data/predictions/nba_<date>.json` (players, injury status, projected minutes) and `data/cbb/scoreboard_<yyyymmdd>.json`.

## 3. Feature definitions

### 3.1 Play classes

| Class | NBA rule | NCAAB rule |
|---|---|---|
| F | type contains `Free Throw` | type contains `FreeThrow` (makes are rows with `scoringPlay` true) |
| S | `shootingPlay` true, not F | type contains `Shot`, not `Block Shot` |
| T | type contains `Turnover`, or type is `Traveling` | type contains `Turnover` |
| O | `Offensive Rebound` | same |
| D | `Defensive Rebound` by a player | `Defensive Rebound` |
| d | `Defensive Rebound` whose text contains `team rebound` | not used (`Dead Ball Rebound` is ignored) |
| L | none; a steal is a T whose text contains `steals` | a separate `Steal` play by the stealing team. If it precedes its `Turnover` at the same clock, the two are swapped |
| ignored | fouls, substitutions, timeouts, reviews, jump balls | same |

Elapsed seconds: `(period − 1)·P + P − clock` in regulation, `R·P + (period − R − 1)·300 + 300 − clock` in overtime; `P` = 720 and `R` = 4 (NBA), 1,200 and 2 (NCAAB).

### 3.2 Possessions

A possession is a maximal run of consecutive classed plays by one team inside one period.

| Start type | Rule | Start time |
|---|---|---|
| P | first run of a period | period start |
| D | run opens with a player defensive rebound | the rebound |
| d | run opens with a team rebound (NBA) | the rebound |
| L | run opens with a `Steal` (NCAAB), or the previous run ended on a stolen turnover (NBA) | the steal |
| M | previous run ended on a made shot or free throw | that make |
| X | anything else | previous run's last play |

- `first_action` = seconds from start to the run's first S, F or T.
- Possession length = seconds from start to the run's last play, kept when 0–60.
- **Transition possession:** start type D or L and `first_action ≤ W`, with `W` = 8 s (NBA) and 10 s (NCAAB). Counts at 6, 8 and 10 s are stored for both sports.
- Player transition points and attempts (NBA only): shots and free throws inside a transition possession, credited to `participants[0]`.
- Slate date: tip time minus 8 hours (NBA), minus 5 hours (NCAAB).

### 3.3 As-of rates

Sums run over games on **strictly earlier slate dates** in the current season with 40+ possessions per side. `sh(num, den, k, L) = (num + k·L)/(den + k)`.

| Feature | Formula | k |
|---|---|---|
| `L.tr`, `L.apl` | league transition share and mean possession length over the same earlier games | — |
| `L.ppg` | league possessions per team-game | — |
| `tr_o`, `tr_d` | `sh(Σ transition, Σ possessions, k, L.tr)` for the team's offence; same on opponents' possessions for its defence | 300 NBA, 150 NCAAB |
| `apl_o`, `apl_d` | `sh(Σ seconds, Σ timed possessions, k, L.apl)` | 300 / 150 |
| `ptr` (player, NBA) | `sh(Σ transition points, Σ points, 100, L.ptr)` | 100 |
| `tfs` (player, NBA) | `sh(Σ transition FGA, Σ FGA, 80, L.tfs)` | 80 |

### 3.4 Matchup terms (team S against opponent O)

| Field | Formula |
|---|---|
| `tr_exp` | `tr_o(S)·tr_d(O)/L.tr` |
| `apl_exp` | `apl_o(S) + apl_d(O) − L.apl` |
| `tr_g`, `apl_g` | `tr_exp(S) + tr_exp(O)`; mean of the two `apl_exp` |
| `tr_gap`, `apl_gap` | absolute gaps in `tr_o` and `apl_o` |
| `poss_exp` | `L.ppg·L.apl/apl_g` (expected possessions per team) |
| `opp_trd_rank` | rank of `tr_d(O)` among all teams in the state, 1 = most transition allowed |
| `tr_g_pct`, `apl_g_pct` | share of earlier lined games (both teams 3+ games) with a smaller `tr_g` / `apl_g` |
| `ptr_x` | `ptr·tr_d(O)/L.tr` |

## 4. Flags and thresholds

The first three rules are CLA-163 §10.2, frozen on 2026-12-27 and not re-tuned here. The rest are new context or data-quality flags. No flag changes a probability.

| Flag | Rule | Scope |
|---|---|---|
| `NBA_PTS_OPP_TRANSITION_HI` | `opp_trd_rank ≤ 10` with 30 teams ranked | NBA points legs |
| `NBA_PTS_OPP_TRANSITION_LO` | `opp_trd_rank ≥ 21` | NBA points legs |
| `NCAAB_NO_OVER_LOW_TRANSITION` | `tr_g_pct < 1/3` with 150+ earlier lined games | NCAAB NO Over legs at ask ≥ 0.90 |
| `PACE_FAST`, `PACE_SLOW` | `apl_g_pct ≤ 0.20`, `≥ 0.80` with 100+ earlier games | context |
| `TRANSITION_GAME_HI`, `TRANSITION_GAME_LO` | `tr_g_pct ≥ 0.80`, `≤ 0.20` | context |
| `TRANSITION_SCORER`, `HALFCOURT_SCORER` | `ptr ≥ 0.26`, `≤ 0.10` with 10+ games (the 90th and 10th percentiles in CLA-163) | NBA points legs |
| `THIN_HISTORY` | either team under 5 games (NBA) or 6 (NCAAB), or absent | data quality |
| `STALE_TEAM_WINDOW`, `STALE_OPP_WINDOW` | latest game in the state more than 4 days (NBA) or 10 days (NCAAB) before tip | data quality |
| `THIN_PLAYER`, `TEAM_CHANGED`, `LISTED_OUT` | under 10 games; latest team differs from tonight's; forecast file lists the player out | data quality |

Status: `NO_HISTORY`, `THIN_HISTORY`, `OK_STALE`, `OK` (players add `THIN_PLAYER`). Flagged-thin rows are excluded from scoring.

## 5. Shadow-output schema

### 5.1 `cla253.poss.v1` — one file per sport and slate

Two row types. Every row carries `shadow_only: true`, `prob_adjustment: 0` and a leak guard.

Game-side row (real row for tonight, Houston at home to Oklahoma City) [M]:

```json
{"schema":"cla253.poss.v1","row":"game_side","feed":"POSS-TRANS","catalog_row":"NCAAB-05","sport":"NBA",
 "shadow_only":true,"slate":"2026-12-27","game_id":"401910195","tip_utc":"2026-12-27T20:30Z",
 "built_at_utc":"2026-12-27T15:50:45Z","source_max_game_utc":"2026-12-26T01:00Z","leak_ok":true,
 "team":"HOU","team_id":"10","opp":"OKC","opp_id":"25","home_away":"home",
 "status":"OK_STALE","flags":["NBA_PTS_OPP_TRANSITION_LO","PACE_SLOW","TRANSITION_GAME_LO","STALE_TEAM_WINDOW"],
 "prob_adjustment":0,
 "league":{"tr":0.1587,"apl":14.4624,"poss_per_team_game":99.1381,"n_poss":68207},
 "team_rates":{"n_games":23,"tr_o":0.1548,"tr_d":0.1649,"apl_o":15.2913,"apl_d":13.9026},
 "opp_rates":{"n_games":22,"tr_o":0.1445,"tr_d":0.141,"apl_o":14.571,"apl_d":14.5861},
 "matchup":{"tr_exp":0.1376,"opp_tr_exp":0.1502,"apl_exp":15.4151,"opp_apl_exp":14.0112,"tr_g":0.2877,"apl_g":14.7131,"tr_gap":0.0103,"apl_gap":0.7203,"poss_exp":97.4484},
 "rank":{"opp_trd_rank":27,"n_ranked":30,"tr_g_pct":0.1892,"apl_g_pct":0.8446,"n_hist":296},
 "market":{"total":218.5,"spread":-16.5},"days_since_team":7,"days_since_opp":1.8125,
 "consumer":{"parlay_builder":"ignore","dabble_builder":"ignore","prebet_audit":"log","postmortem":"tag"}}
```

Player row (NBA) adds `player_id`, `player`, `name_key`, `inj_status`, `proj_min`, `forecast_asof_utc`, `features {n_games, ptr, tfs, ptr_x, ptr_league, tfs_league}` and `side {tr_exp, apl_exp, poss_exp, opp_trd, opp_trd_rank, n_ranked}`; its `flags` are the side's flags plus the player flags.

Join keys: `sport + game_id + team` (game side), `sport + game_id + player_id` (player). `name_key` is lower-case ASCII letters only, so accented names lose letters; join on `player_id` where one exists.

### 5.2 `cla253.poss.leg.v1` — one row per candidate leg (stage E)

| Field | Meaning |
|---|---|
| `leg_key`, `engine`, `slip_id` | Kalshi ticker plus side, or Dabble leg id; `kalshi` or `dabble16` |
| `sport`, `slate`, `game_id`, `team`, `player_id`, `market`, `side`, `rung`, `ask`, `protected` | copied from the leg |
| `feed_status` | the row's status, `NO_FEED_ROW`, or `NOT_APPLICABLE` (NFL, NHL, NCAAF, MLB) |
| `flags` | only flags in scope for this leg: points-only flags are dropped from other markets; the NCAAB flag appears only on NO total legs at ask ≥ 0.90 |
| `ctx` | `opp_trd_rank, tr_exp, apl_g, poss_exp, tr_g_pct, apl_g_pct, ptr, ptr_x` |
| `prob_adjustment` | always 0 |
| `audit` | `PROT_REQUIRED_MISSING`, `DABBLE_SLIP_NOT_16`, `PLAYER_LISTED_OUT`, `STALE_FEED`, `THIN_FEED`, `NO_FEED_ROW`, `FEED_NOT_APPLICABLE` |
| `audit_result` | `FAIL_STANDING_RULE` (the first two codes), `WARN` (listed out), else `LOG_ONLY` |

### 5.3 `cla253.poss.pm.v1` — one row per graded leg (stage D)

`pre {opp_trd_rank, tr_exp, apl_g, poss_exp, ptr}`, `realised {poss, tr_share, apl_game, overtime, player_tr_pts}`, `tags`, `against_leg`, `verdict` (`HIT`, `MISS_POSSESSION_CONTEXT`, `MISS_NOT_POSSESSION`, `NO_BOX`, `UNGRADED`).

| Tag | Rule (thresholds are one residual SD, measured in §7.1) |
|---|---|
| `PACE_SHORTFALL` / `PACE_SURPLUS` | realised game possession length minus `apl_g` ≥ +0.6 s / ≤ −0.6 s |
| `OVERTIME` | timed seconds of both teams above 3,000 |
| `TRANSITION_SHORTFALL` / `TRANSITION_SURPLUS` | realised team transition share minus `tr_exp` ≤ −0.045 / ≥ +0.045 |
| `PLAYER_TRANSITION_DRY` | points leg, 10+ games, `ptr ≥ 0.20`, zero transition points |
| `PLAYER_TRANSITION_SPIKE` | points leg, 8+ transition points |

A tag counts against a YES (over) leg when it is a shortfall or dry tag, and against a NO leg when it is a surplus, overtime or spike tag.

### 5.4 Reader contract

| Reader | What it does with the feed |
|---|---|
| Parlay builder | Reads nothing for a decision (`ignore`). May copy `flags` into its own log. `prob_adjustment` is 0 by construction |
| Dabble 16-leg builder | `ignore`. Stage E fails any slip whose leg count is not exactly 16; a flag is never a reason to shorten a slip |
| Pre-bet audit | Logs `flags`, `ctx` and `feed_status` per leg. Hard fails only on the two standing rules: a Kalshi YES player prop without `*PROT`, and a Dabble slip that is not 16 legs |
| Post-mortem | Adds `tags`, `against_leg` and `verdict` as columns |

A missing file, a `NO_FEED_ROW` or a `leak_ok: false` must be treated as "no information", never as a block.

## 6. Does the prototype compute the right numbers?

### 6.1 Parity with earlier briefs [M]

| Check | Result |
|---|---|
| NBA stage A vs `CLA-163_scripts/nba_tg.jsonl` | 688 of 688 rows equal on possessions, transition at 8 s and 10 s, transition points, seconds, live starts, slate date |
| NBA reconstructed points equal the final score | 688 of 688 |
| NBA means | 99.14 possessions, 15.87% transition, 14.46 s |
| NCAAB stage A vs `CLA-069_scripts/pbp_game_2027.jsonl` | 5,493 of 5,493 shared rows equal on possessions, transition at 10 s, seconds |
| NCAAB reconstructed points equal the final score | 5,488 of 5,494 |
| NCAAB means | 70.35 possessions, 24.69% transition, 16.01 s |
| Stage B vs CLA-163 leg features | 13,174 of 13,174 legs joined; largest gap 1e-14 on `tr_exp`, `apl_exp`, `tr_g`, `apl_g`, `opp_trd`, `ptr`, `ptr_x`, `tfs`, league rates |
| NCAAB `tr_g` vs CLA-163 `tr_sum` | r = 1.000 on 6,122 legs |
| Leak guard on shadow rows | 0 failures in 544 rows |

### 6.2 Unit-test examples [M]

`tests/fixture_summary_nba.json` and `tests/fixture_summary_ncaab.json` are synthetic games built so every branch has a known answer.

| Fixture case | Expected | Got |
|---|---|---|
| NBA home team: 8 possessions, 90 s, 3 transition (2 inside 6 s), 6 transition points, 3 live starts, 1 steal start, 1 early offence after a make, 13 points | as listed | equal |
| NBA away team: 9 possessions, 127 s, 0 transition at 8 s, 1 at 10 s, 10 points | as listed | equal |
| Defensive rebound, shot 5 s later | transition | yes |
| Defensive rebound, shot 9 s later | not at 8 s, yes at 10 s | yes |
| Team rebound start | not a live start | yes |
| Same team scores across a period break | two possessions | yes |
| Overtime play at 4:50 | elapsed 2,890 s | yes |
| NCAAB `Steal` logged before its `Turnover` | swapped; next shot 9 s later is transition | yes |
| NCAAB missed free throw typed `MadeFreeThrow` | no point | yes |
| Slate date for a 03:00 UTC tip | previous calendar day | yes |

Stages B to E: `tests/fixture_rows.jsonl` (30 NBA teams over 12 slates, 20 NCAAB teams over 20 slates, 8 game-side and 6 player targets) and 31 legs.

| Assertion group | Count | Pass |
|---|---|---|
| Stage A values, score identity, mirrored opponent fields | 13 | 13 |
| Stage B: league rate, `tr_o`, opponent `tr_d`, `tr_exp` and rank recomputed independently from raw fixture rows; every history row's game count equals its strictly-earlier games | 8 | 8 |
| Stage C: statuses, flags, `prob_adjustment` 0, leak guard, name key | 6 | 6 |
| Stage D: verdicts | 1 | 1 |
| Stage E: `*PROT` failure, 15-leg and 16-leg Dabble slips, listed-out warning, other-sport and missing-game rows, points-only flag scope | 4 | 4 |

Branches the fixtures do not reach: `NBA_PTS_OPP_TRANSITION_LO`, `NCAAB_NO_OVER_LOW_TRANSITION`, `HALFCOURT_SCORER`, `TRANSITION_GAME_LO`, and every post-mortem tag other than none. All fire on real data (§7, §8).

## 7. Walk-forward results

All features use strictly earlier slate dates. Standard errors are clustered by date or by game as stated.

### 7.1 Process forecasts [M]

| | NBA | NCAAB |
|---|---|---|
| Team-games with both teams past the minimum | 532 (39 dates) | 2,418 (34 dates) |
| Correlation, `tr_exp` with realised transition share | 0.355 | 0.503 |
| Correlation, `apl_exp` with realised possession length | 0.469 | 0.599 |
| RMSE, transition share: feature vs league rate | 0.0443 vs 0.0473 | 0.0613 vs 0.0718 |
| RMSE, possession length (s) | 0.911 vs 1.033 | 1.631 vs 2.080 |
| `poss_exp`, regulation games: n, realised, expected | 510, 97.95, 100.00 | 2,312, 68.37, 69.79 |
| `poss_exp`: r, RMSE vs league mean | 0.419, 4.36 vs 4.74 | 0.572, 4.82 vs 6.00 |
| Residual SD: game possession length; team transition share | 0.615 s; 0.0442 | — |

`poss_exp` runs 2.0 possessions high in the NBA and 1.4 high in NCAAB, partly because the league mean it scales from includes overtime games. Use it for ranking, not as a level.

Event forecasts: expanding-window tercile model on the as-of feature, tested on later dates only.

| Event | Sport | Test rows (dates) | Brier, model | Brier, climatology | z | Stated → realised by third |
|---|---|---|---|---|---|---|
| Transition share ≥ league | NBA | 380 (29) | 0.2410 | 0.2548 | −2.0 | 26.6→36.5, 42.6→59.3, 58.8→69.4 |
| Possession length ≤ league | NBA | 380 (29) | 0.2333 | 0.2516 | −3.0 | 60.4→69.4, 38.5→50.4, 27.0→31.0 |
| Transition share ≥ league | NCAAB | 1,762 (22) | 0.2096 | 0.2391 | −4.4 | 19.6→19.4, 33.6→37.3, 57.8→61.7 |
| Possession length ≤ league | NCAAB | 1,762 (22) | 0.1840 | 0.2350 | −6.1 | 63.5→68.6, 31.4→33.0, 12.9→13.6 |

The NBA model ranks well and is about 10 points low in level. Cause: the league got faster. NBA transition share was 15.0% in November (242 team-games) and 16.7% in December (268), against a season-to-date league rate of 15.4% [M]. A threshold tied to the season-to-date rate drifts; NCAAB shows no such drift.

### 7.2 NBA real legs, Dec 3–25 (the panel the leads were found on) [M]

12,154 narrow-quote legs (ask − bid under 5¢), 17 dates. Signed residual = `hit − mid`, sign flipped for NO legs. High = opponent rank 1–10, low = rank 21–30.

| Market | High legs | Low legs | High − low (points) | z, date | z, game | Same contrast at mid ≥ 0.90 |
|---|---|---|---|---|---|---|
| Points | 1,000 | 1,161 | +4.4 | 2.7 | 2.5 | +3.5, z 1.6 (207 vs 256) |
| Rebounds | 1,107 | 1,205 | +0.2 | 0.1 | 0.1 | +3.1, z 1.4 |
| Assists | 774 | 829 | +2.5 | 1.4 | 1.3 | −1.4, z −0.6 |
| Threes | 1,041 | 1,124 | +0.5 | 0.4 | 0.2 | −0.6, z −0.5 |

Points legs by cell:

| Cell | Legs | Hit | Mean mid | At mid ≥ 0.90: legs, hit, mid |
|---|---|---|---|---|
| YES, high | 343 | 82.8% | 80.2% | 31, 90.3%, 91.7% |
| YES, low | 404 | 77.0% | 80.3% | 37, 89.2%, 91.8% |
| NO, high | 657 | 81.1% | 82.4% | 176, 90.9%, 93.0% |
| NO, low | 757 | 85.3% | 82.9% | 219, 95.0%, 93.1% |

This repeats CLA-163 §8.2 in flag form on the same legs. It is not new evidence.

**Walk-forward shift rule.** For each date, each flag-by-side cell with 100+ earlier legs gets a logit shift equal to its earlier hit rate minus its earlier mean mid; unflagged legs keep the mid.

| Market | Legs | Brier, shifted | Brier, mid | z (17 dates) |
|---|---|---|---|---|
| Points | 3,185 | 0.14396 | 0.14407 | −0.4 |
| Rebounds | 3,404 | 0.13223 | 0.13177 | +1.7 |
| Assists | 2,376 | 0.12733 | 0.12713 | +0.6 |
| Threes | 3,189 | 0.13134 | 0.13112 | +1.1 |

Points legs selected at 90%+: by the mid, 663 legs hit 92.31% against a stated 92.94%; by the shifted probability, 646 legs hit 92.72% against 93.04%. The difference is 0.4 points on 17 fewer legs.

### 7.3 Forward day: Dec 26, graded legs not in any earlier panel [M]

248 graded legs matched to a player and a game (8 games), from the `leg_grades` extract of CLA-236. Baseline is the ask (no bid on file). All legs: hit 86.3%, mean ask 88.1%, Brier at the ask 0.1133.

| Points legs | High | Low | Middle |
|---|---|---|---|
| `KXNBAPTS` NO: legs, hit, ask | 8, 100%, 86.3% | 9, 88.9%, 82.6% | 12, 83.3%, 83.4% |
| `KXNBAPTSPROT` YES: legs, hit, ask | 8, 87.5%, 88.4% | 9, 66.7%, 87.1% | 17, 88.2%, 88.5% |

Signed high-minus-low on points legs: +6.1 points, z = 0.6 (16 vs 18 legs, 7 game clusters). Other markets: −0.2 points, z = 0.0. The NO legs moved against the lead (high-flag NO legs went 8 for 8).

### 7.4 Protected YES legs [M]

351 graded `*PROT` legs, Dec 21–25, 55 opponent-games.

| Split | Legs | Hit | Mean ask |
|---|---|---|---|
| Points, high | 31 | 87.1% | 87.2% |
| Points, low | 31 | 74.2% | 85.6% |
| Points, middle | 29 | 65.5% | 86.9% |
| Other markets, high | 90 | 94.4% | 89.6% |
| Other markets, low | 88 | 86.4% | 90.1% |
| Other markets, middle | 82 | 84.1% | 89.5% |

High against the rest, on `hit − ask`: +11.1 points, z = 2.9 by game (121 vs 230 legs). Points only: +16.2, z = 2.1. By date the high legs led on Dec 21 (90.8% vs 77.9%), Dec 23 (97.4% vs 82.2%) and Dec 25 (100% vs 88.9%) and trailed on Dec 22 (77.8% vs 100%, 17 legs).

Why this is not used: four dates; the flag was defined for points legs and this split extends it to every market after seeing the data; CLA-163 measured the continuous version at z = 1.1. **Forward check, Dec 26:** high 33 legs hit 90.9% (ask 92.2%), low 47 legs 78.7% (90.9%), middle 64 legs 92.2% (90.0%); high against the rest +2.6 points, z = 0.3. Not confirmed.

### 7.5 NCAAB NO Over boosters [M]

6,122 real Kalshi total legs joined by game. NO Over legs with mid ≥ 0.90, half-spread under 2.5¢, both teams 6+ games and 150+ earlier lined games: 941 legs, 465 games, 17 dates. The flag here is the walk-forward percentile rule of §4, not in-sample thirds.

| | Legs | Games | Hit | Mean mid | Brier at mid |
|---|---|---|---|---|---|
| Flagged (low transition) | 479 | 216 | 91.2% | 93.4% | 0.0807 |
| Kept | 462 | 249 | 94.6% | 92.8% | 0.0503 |

| Test | Result |
|---|---|
| Flagged minus kept, `hit − mid` | −3.9 points, z = −1.5 by game |
| One leg per game (the 90¢+ rung nearest the money), 465 legs | flagged 92.1% (mid 91.4%), kept 92.0% (mid 91.4%); +0.1 points, z = 0.05 |
| Dates on which kept legs beat flagged legs | 10 of 17, 2 ties |
| YES Over legs at 90¢+, 1,033 legs | +1.2 points, z = 0.5 |

The whole effect sits in extra rungs of the same games. The flag also fires on 46% of games, not the intended third, because `tr_g` drifts down against its own trailing distribution. Tonight's four NCAAB games are all `THIN_HISTORY`; tomorrow's 36 games give 13 scoreable games, 4 flagged.

### 7.6 Dabble [M]

476 graded NBA legs with an event id; 295 join to a game on disk. Points legs: 31 in total (Less: high 5 of 7, low 2 of 7, middle 5 of 8). Other markets, Less: high 60 legs 58.3% (slip probability 63.6%), low 70 legs 51.4% (57.6%), middle 68 legs 63.2% (61.9%). Nothing separates. A 16-leg slip gains nothing from this feed today.

### 7.7 Post-mortem tags [M]

13,174 legs: 8,671 hits, 1,305 misses without an adverse tag, 514 misses with one, 2,681 with no box score on disk, 3 ungraded.

Narrow-quote legs at ask ≥ 0.90 with a box score:

| Side | Legs | Misses | Miss rate, adverse tag | Miss rate, no adverse tag | z (game) | Misses tagged | Hits tagged |
|---|---|---|---|---|---|---|---|
| NO | 2,156 | 145 | 6.2% (649 legs) | 7.0% (1,507) | −0.7 | 27.6% | 30.3% |
| YES | 801 | 66 | 7.3% (150 legs) | 8.4% (651) | −0.4 | 16.7% | 18.9% |

Single tags on NO legs: a transition-points spike by the player (19 legs) missed 36.8% against 6.5% (z = 2.8), which restates that the player scored; overtime (40 legs) 12.5% against 6.6% (z = 0.8); a slower game than expected 9.4% against 6.3% (z = 1.7, the wrong direction for a pace story). Protected legs with a box: 207 legs, 34 misses, only 5 legs tagged (4 missed).

Reading: game pace and transition volume relative to expectation do not explain why 90¢+ legs miss. A reviewer should not write "slow game" on a floor miss as a cause; the same tag sits on a fifth of the hits.

### 7.8 Pre-bet audit on real legs [M]

Stage E on the 265 Dec 26 legs: every row `OK_STALE` (no summaries after Dec 25); 239 `LOG_ONLY`; 26 `FAIL_STANDING_RULE`, all YES player props without `*PROT` (14 threes, 11 rebounds, 1 assist). Those rows come from graded combo legs in `data/real_kalshi_combos.jsonl`, which may include tracked quotes as well as placed tickets; the count shows the check works, not that 26 unprotected legs were bought. The 144 protected YES legs hit 87.5% against a 90.8% ask.

## 8. What it means for each use

| Use | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | In-sample split z = 2.9 on 4 dates; forward day z = 0.3 | Log the flag. No probability change. `*PROT` stays mandatory on every YES player prop; stage E fails a leg without it |
| Right-tail breakouts and NO ceilings | NO points legs at 90¢+: high 90.9% vs mid 93.0%, low 95.0% vs 93.1% in sample; Dec 26 went the other way (8 of 8) | No ceiling veto. If a safer ceiling rung is at its exposure cap, switch to a different player; no possession feature marks a tighter rung as safe |
| Tail-total and spread boosters | NCAAB flag z = 0.05 at one leg per game | No veto. Keep logging on every NO Over leg at 90¢+ |
| Dabble 16-leg | 31 points legs; null | Ignore. Slips stay exactly 16 legs; stage E fails any other count |
| Combo multiplier | A veto would not reprice the remaining legs, so any real gain would pass straight to expected return. On NBA points legs the shifted 90%+ set hit 92.72% against 92.31%: a $1.00 ticket holding one such leg would return 0.4% more in expectation (0.9272 / 0.9231) [C], inside noise | $0 change |
| Pre-bet audit | Works as a standing-rule check and a context log | Read `cla253.poss.leg.v1`; hard-fail only on the two standing rules |
| Post-mortem | Tags are no more common on misses than on hits | Keep as columns; do not cite as a cause |

Protected Picks stays enabled on every Kalshi parlay. Leg hit probability and calibration, not quote EV, were the yardstick throughout: the mid on a narrow quote remains the calibrated number.

## 9. Promotion criteria, fixed in advance

Scored only on legs graded after 2026-12-26. CLA-163 §11 criteria A1–A6 and B1–B6 stand unchanged. Status after this brief:

| Lead | Evidence to date | Needed to promote to an advisory input |
|---|---|---|
| `NBA_PTS_OPP_TRANSITION_HI/LO`, points legs | In sample +4.4 points (z 2.7); forward 34 legs, z 0.6 | 3,000+ new narrow points legs on 30+ dates; high-minus-low ≥ +3.0 points with game-clustered z ≥ 3.1; same sign at mid ≥ 0.90 with z ≥ 2; walk-forward Brier ≤ −0.0005 on points YES and not worse on NO; rebounds, assists, threes inside \|z\| < 2 |
| Same flag on `*PROT` YES legs (new here) | In sample +11.1 points (z 2.9, 4 dates); forward +2.6 (z 0.3) | 1,500+ new protected legs on 20+ dates; high-minus-rest ≥ +4.0 points with game-clustered z ≥ 3; high legs hit at least their ask; holds on points legs alone with z ≥ 2 |
| `NCAAB_NO_OVER_LOW_TRANSITION` | −3.9 points by leg (z −1.5); +0.1 at one leg per game | 1,000+ new games on 30+ dates; one-leg-per-game contrast ≤ −2.0 points with z ≤ −2; kept beats flagged on 65%+ of dates; keeps half its size with closing total, rung distance and spread as controls |

**Stop logging a lead** if at those sample sizes the sign flips, \|z\| < 1.5, or a placebo market lights up.

**Engineering gates before any reader is wired, even for logging:**

| Gate | Pass condition |
|---|---|
| Python port | `python3 poss_transition.py --selftest tests` and `python3 -m unittest test_poss_transition -v` pass, including equality with the `jq` goldens |
| Golden values | 344 NBA games give 99.14 possessions, 15.87% transition, 14.46 s; points equal the score in every team-game |
| Leak guard | `leak_ok` true on every row for 14 consecutive slates |
| Freshness | Under 20% of NBA game-side rows `OK_STALE` (tonight: 22 of 24) once the summary collector covers every slate |
| Failure isolation | The step is default-off and a failure never blocks the nightly collector or a builder |

## 10. Limits

1. One season; real NBA legs span 17 dates, protected legs 4, the forward day is one slate of 8 games.
2. The NBA summary folder holds about 75% of games played and nothing for Dec 22–24 or Dec 26, so tonight's state is stale for most teams.
3. Transition is inferred from clock times at one-second resolution, not charted. Team transition share has split-half reliability 0.60 (NBA) [V].
4. `poss_exp` is biased high (§7.1). The NBA event thresholds drift with league pace.
5. The NCAAB flag is tested on Kalshi legs from Dec 3–23 only; NCAAB player transition features are not built.
6. The Dec 26 legs have an ask and no bid, so that day is scored against the ask, which runs about 1 point above the mid [V].
7. `legs253.jsonl` rows for the no-box slates carry features but no post-mortem tags.
8. The protected-leg split in §7.4 was found in this session on legs CLA-163 had already examined; it carries the multiplicity of both briefs.
9. The Python port has never run. Until it does, the `jq` programs are the only executed implementation.
10. `name_key` drops non-ASCII letters; two players can collide. Joins in this report use ESPN athlete ids.

## Appendix: reproduce

Run from the repo root; paste each `.jq` file's body inside single quotes (`jq -f` is refused in the runner).

```
cat data/raw/nba_v2/summary/*.json | jq -c '<stage_a_possessions.jq>' > $OUT/stage_a_nba.jsonl
cat data/cbb/summaries/*.json     | jq -c '<stage_a_possessions.jq>' > $OUT/stage_a_ncaab.jsonl
cat $OUT/stage_a_nba.jsonl $OUT/targets_nba.jsonl | jq -s -c '<stage_b_asof.jq>' > $OUT/stage_b_nba.jsonl
jq -s -c '<stage_c_shadow.jq>' $OUT/stage_b_nba.jsonl > $OUT/shadow_poss_nba_all.jsonl
cat $OUT/stage_b_nba.jsonl <legs> | jq -c -n '<stage_d leg join>' > $OUT/legs253.jsonl
cat $OUT/stage_b_nba.jsonl $OUT/legs253.jsonl | jq -c -n '<stage_d_postmortem.jq>' > $OUT/pm253.jsonl
cat <shadow file> <legs in the §5.2 input shape> | jq -s -c '<stage_e_leg_annotate.jq>'
```

`README.md` in the scripts folder lists every file, the run order, the target row shape, the golden re-check commands and what was and was not run.
