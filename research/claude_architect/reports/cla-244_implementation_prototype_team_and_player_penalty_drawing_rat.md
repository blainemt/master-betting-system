# CLA-244 — Implementation prototype: team and player penalty-drawing rate

Catalog row NHL-06 (`research/discovery/niche_micro_stats_catalog.md:76`). Written 2026-12-27, about 7:35 AM PT. Worker 2. Builds on the validation brief CLA-154, which rejected this statistic as a betting input.

## 1. Summary

The prototype is built, runs end to end on the files on disk, and writes a shadow feed for tonight's slate. It changes no probability, no gate decision and no stake. Every row carries `action: "LOG_ONLY"` and `stake_change_usd: 0.0`.

**What ran.** All six stages ran in this session as inline `jq` on real data and on hand-built fixtures. The Python port (`penalty_draw_rate.py`) and its unittest file were written against the jq outputs but **were not executed**: `python3` is refused in the research runner. Run `python3 penalty_draw_rate.py --selftest` before trusting the port.

**What the new evidence says.** The one flag CLA-154 left on a shadow log got its first forward day (Dec 26), and the day went against it.

| Question | Result |
|---|---|
| Does the feed rebuild the CLA-154 numbers? | Yes. 600 games, 3,559 net power-play chances, 4,543 penalties: identical |
| Can it run on dates with no NHL play-by-play on disk? | Yes. A second adapter reads ESPN summaries. It matches ESPN's official power-play opportunities on 609 of 634 team-games and the play-by-play adapter on 609 of 612 |
| Does any future game leak into a feature? | No. A state rebuilt with a Dec 26 cutoff reproduces all Dec 26 features exactly |
| Do expected chances forecast realised chances? | Weakly, as before: r = 0.144 on 948 team-games. A rolling league level removes most of the level error (mean 2.96 expected against 2.87 realised, down from 3.12) |
| Are the player draw and take probabilities calibrated? | Not with the CLA-154 shrinkage (top bin 26.1% predicted, 19.8% realised). With 48,000 seconds of shrinkage chosen on earlier dates, and the rolling level, they are: 12.6% predicted against 12.3% realised on 6,660 later skater-games, Brier 0.1071 against 0.1083 for ice time alone (z = −5.2) |
| Does the pre-registered flag move real Kalshi NO legs? | No. Dec 26 forward day: flagged legs hit 92.5% (53 legs) against 81.9% unflagged (227), the opposite of the hypothesis. All 15 dates: gap −1.5 points, standard error 3.0. Forward Brier with flag offsets is worse than without (0.12139 against 0.12074) |

**Recommendation.** Keep the feed at $0.00 of stake as a shadow log and a post-mortem tagger. Do not wire any field into a gate, a probability or a ranking. The flag stands at 15 of the 60 dates its promotion test needs; at about 155 eligible legs per date it cannot resolve an effect of the expected size (about 1 point) this season, so expect the 30-date kill rule to end it.

Standing rules are untouched: Protected Picks stay enabled on every Kalshi parlay, *PROT stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player, not a tighter rung.

## 2. Scope, data and limits

- **Sport.** The statistic is an NHL one. The basketball analogues have their own briefs (foul trouble CLA-146/236, free-throw allowance CLA-147/237, referee whistle CLA-148). Nothing outside the six core sports was touched.
- **Tools.** `python3`, DuckDB, `jq -f` and `jq --arg` are refused in this runner. All numbers below came from inline `jq` over JSON and JSONL. No SQLite database, parquet file or network source was opened. No production file was edited.
- **Timing rule.** A feature for a game uses only games dated before it. All games of one date are scored from the state at the start of that date. Realised penalty fields appear only in section 6.6 and are labelled.
- **Errors.** Standard errors are clustered by slate date unless stated. z = estimate / standard error.

| Source | Coverage | Used for |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29 – Dec 22 2026 | Penalty events with committed-by and drawn-by ids (adapter A1) |
| `data/raw/grading/espn_nhl_*.json` | 317 final games, Oct 28 – Dec 26 | Penalty events with player names, official power-play opportunities (adapter A2) |
| `…/phys/box/*.json`, `data/raw/nhl_box/*.json` | 611 games through Dec 26 | Skater ice time, points, PIM; name-to-id map for A2 |
| `data/raw/nhl_v2/schedule/2026-12-27.json` | Tonight, 7 games | Slate |
| `CLA-154_scripts/kl154.jsonl` | 2,136 graded Kalshi NHL points legs, Dec 3 – 21 (14 dates) | Earlier leg panel |
| `CLA-240_scripts/ft_dec26.jsonl` | 299 Kalshi NHL points legs, Dec 26, last pre-game quote | Forward day |
| `CLA-239_scripts/targets_slate_2026-12-27.jsonl`, `trk_pts_2026-12-27.jsonl` | 323 skaters, 108 legs | Tonight's candidates |

Limits that bound the conclusions:

- One season. Real legs cover 15 dates, and the forward test is one of them.
- The tracker holds Kalshi NHL **points** markets only (NO 1+, 2+, 3+ and a few YES 1+). No NHL *PROT ticker appears in it, so protected floors could not be tested on real legs.
- `data/raw/nhl_pbp` is archived off disk. From Dec 26 on, penalties come from ESPN summaries. Player-level counts from ESPN miss about 2.6% of events (section 6.1).
- Dec 26 legs were graded here from box-score points, because tracker results for that date were not yet written. Six legs whose skater did not play are ungraded.

## 3. Feature definitions

### 3.1 Power-play chance units

One penalty carries `u` chance units:

| Penalty | NHL play-by-play | ESPN summary | Units |
|---|---|---|---:|
| Minor | `typeCode MIN`, duration 2 | `penaltyType "Minor"` | 1 |
| Double minor | `MIN`, duration 4 | `"Double Minor"` | 2 |
| Bench minor | `BEN` | `"Bench"` | 1 |
| Major (not fighting), match | `MAJ`, `MAT` | `"Major"` | 1 |
| Fighting major | `descKey "fighting"` | `type.text "Fighting"` | 0 |
| Misconduct, game misconduct, penalty shot | other codes | `"Misconduct"`, `"Game"`, `"PS"` | 0 |

Penalties in the shootout are dropped. Penalties are grouped by second of game time. A group gives the home side `max(0, away units − home units)` chances and the away side the mirror. A penalty is **coincidental** when both sides have units in its group; coincidental penalties are left out of player draw and take counts.

### 3.2 Team features (strictly earlier dates)

```
lo    = league net chances per team-game, all earlier games   (3.0 until 40 team-games)
lo_r  = the same over the 150 most recent games               (lo until 60 games)
dr_T  = (chances drawn by T + 10·lo) / (games of T + 10)
tk_T  = (chances conceded by T + 10·lo) / (games of T + 10)
xo_home = dr_home · tk_away / lo          xo_away = dr_away · tk_home / lo
xo_idx  = xo_own / lo                     xk_idx  = xo_opponent / lo
xo_cal  = xo_own · lo_r / lo              (level-corrected expected chances)
```

### 3.3 Player features (strictly earlier dates)

```
dr60      = (penalties drawn + 12000·ldr) / (ice seconds + 12000) · 3600     CLA-154 parity field
dr60_k48  = (penalties drawn + 48000·ldr) / (ice seconds + 48000) · 3600     calibrated field
p_draw_1plus = 1 − exp(−dr60_k48 · mean ice seconds per game / 3600 · lo_r / lo)
```

`tk60`, `tk60_k48` and `p_take_1plus` are the same with penalties taken. `ldr` and `ltk` are the league rates per skater-second from earlier games (priors 0.000147 and 0.000155 until 2,000,000 skater-seconds). The 48,000-second constant was chosen on dates before Nov 28 and tested on later dates (section 6.3).

### 3.4 Labels

| Label | Rule | Use |
|---|---|---|
| `PP_CHANCES_HIGH` | `xo_idx ≥ 1.08`, both teams with 8+ games | The one pre-registered flag, read on NO points legs only |
| `PP_CHANCES_LOW` | `xo_idx ≤ 0.93` | Logged |
| `SHORTHANDED_HIGH` | `xk_idx ≥ 1.08` | Logged; also the placebo for the flag |
| `THIN_TEAM_HISTORY` | either team under 8 games | Suppresses the three labels above |
| `THIN_PLAYER_HISTORY` | skater under 10 games | Logged |
| `NO_FEATURE_ROW` | leg not matched to a skater row | Logged |

The cuts 1.08 and 0.93 are the CLA-154 values, kept unchanged so the promotion test stays pre-registered. On 948 team-games they label 23.0% high and 27.6% low.

## 4. Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| A1 | `stage_a1_nhl_pbp.jq` | NHL play-by-play game | One penalty-table row per game |
| A2 | `stage_a2_espn.jq` | ESPN summary | Same shape, names in place of ids, plus official opportunities |
| box | `stage_a_box.jq` | NHL boxscore | Skater rows |
| B | `stage_b_state.jq` | A1 + A2 + box rows, cutoff date | As-of game and skater rows; state as of the cutoff |
| C | `stage_c_shadow.jq` | State, schedule, skater targets, candidate legs | Shadow rows: game, player, leg |
| D | `stage_d_postmortem.jq` | Graded legs | Post-mortem rows with tags |

Stage B prefers the play-by-play row when both adapters cover a game. For an ESPN game it maps `initial + surname` name keys to NHL player ids through that game's box.

```
build_state(cutoff):
    games = A1 rows ∪ (A2 rows with no A1 row), date < cutoff, box present
    for each date in order:
        lo, lo_r, ldr, ltk = league values from the state        # start of date
        for each game of the date: emit as-of game row and skater rows
        for each game of the date: update team, skater, league, rolling queue
    return rows, state

shadow(state, slate):
    for each scheduled game: xo_home, xo_away, indices, labels
    for each candidate skater: rates, probabilities, labels, pp_cluster = game|team
    for each candidate leg: join on team + letters-only name; copy features
        flag_applies = side == "no" and market == "player_points" and PP_CHANCES_HIGH
        action = "LOG_ONLY"; stake_change_usd = 0.0
```

Daily run: append new A2 and box rows after games go final, rerun B with the cutoff set to the slate date (it rebuilds from scratch; 611 games ran in the foreground without a noticeable wait), run C once the candidate list exists and again from the last pre-game quotes, run D after grading. Stage A1 over 600 play-by-play files ran as a background job; it was not timed.

## 5. Unit tests

Fixtures live in `CLA-244_scripts/tests/`. The play-by-play fixture is one game built to hit every rule:

| Time | Penalty | Committing side | Units | Coincidental | Effect |
|---|---|---|---:|---|---|
| P1 2:00 | Minor | away | 1 | no | home chance +1 |
| P1 10:00 | Minor on each side | both | 1 + 1 | yes | none |
| P2 5:00 | Fighting major on each side | both | 0 + 0 | no | none |
| P2 8:00 | Double minor | home | 2 | no | away chances +2 |
| P2 15:00 | Bench minor | home | 1 | no | away chance +1; no player id |
| P3 3:00 | Misconduct | away | 0 | no | none |
| P3 6:00 | Double minor against a minor, same second | both | 2 + 1 | yes | home chance +1 |
| P3 12:00 | Major (boarding) | away | 1 | no | home chance +1 |
| P3 15:00 | Penalty shot | home | 0 | no | none |
| OT 1:00 | Minor | away | 1 | no | home chance +1 |
| Shootout | Minor | home | dropped | | none |

Hand-derived expectations and what the jq run returned:

| Check | Expected by hand | jq result |
|---|---|---|
| Net chances, home / away | 4 / 3 | 4 / 3 |
| Penalties, units, coincidental units | 13, 11, 5 | 13, 11, 5 |
| Power-play seconds, home / away | 120 / 240 | 120 / 240 |
| ESPN version of the same game | same events, official 4 / 3 | identical event list |
| ESPN start 2026-10-13 00:00 UTC | game date 2026-10-12 | 2026-10-12 |
| Game 2 `xo_home` = (34/11)·(34/11)/3 | 3.184573 | 3.1845730027548207 |
| Game 2 `xo_away` = 3·3/3 | 3.0 | 3 |
| Skater 101 `dr60` = (2 + 12000·0.000147)/13200·3600 | 1.026545 | 1.0265454545454546 |
| Skater 101 `tk60` = (1 + 1.86)/13200·3600 | 0.78 | 0.78 |
| ESPN-only game: names resolve to ids; one unknown name | 5 counts, `unres` 1 | as expected |
| State after two games, home team | 2 games, drew 6, conceded 4 | as expected |
| Stage C `xo_home` = (110/30)·(110/30)/3 | 4.4815, index 1.4938, `PP_CHANCES_HIGH` | as expected |
| Stage C `dr60_k48` = (10 + 7.056)/72000·3600 | 0.8528 | 0.8528 |
| Stage C `p_draw_1plus` = 1 − exp(−0.8528·1200/3600·0.9) | 0.2257 | 0.2257 |
| `flag_applies` for NO flagged / YES flagged / NO unflagged / unmatched | true, false, false, false | as expected |
| Any row with an action or a dollar change | none | none |
| Stage D tags | `PP_CHANCE_GAME`; none; `MISCONDUCT_EXIT` + `SHORTHANDED_GAME`; none | as expected |

All 25 jq assertions pass (`tests/assertions_result.json`). `test_penalty_draw_rate.py` holds 24 unittest methods: the hand values above, a cutoff test, the exposure helper, and equality of every Python stage with the jq outputs. It was not executed.

Checks on real data:

| Check | Result |
|---|---|
| A1 against CLA-154 | Same 4,543 penalties, 4,111 units, 604 coincidental units, 3,559 chances, 371,877 power-play seconds |
| B against CLA-154 features | 21,599 of 21,599 skater rows with identical prior counts and realised values |
| By-date fix | On the 463 games with 8 earlier games per team, expected chances move by at most 0.011 per side. CLA-154 let later games of a date see earlier ones; the only large case is Oct 2 (league mean 3.00 against 3.55) |
| Leak test | State with a Dec 26 cutoff (600 games, last game Dec 22) reproduces all 11 Dec 26 game rows and 396 skater rows; largest difference 0 |
| One league mean per date | True on 84 of 84 dates |

## 6. Validation

### 6.1 Source parity

| Comparison | Sample | Result |
|---|---|---|
| ESPN rule against ESPN official opportunities | 634 team-games | Exact 609 (96.1%), within one 632; totals 1,788 against 1,785 |
| ESPN adapter against play-by-play adapter, team chances | 612 team-games | Equal on 609; totals 1,721 against 1,720 |
| Play-by-play rule against ESPN official | 612 team-games | Exact 591 (96.6%) |
| Skater penalties drawn, ESPN against play-by-play | 11,016 skater-games | Equal on 10,981 (99.7%); 1,491 of 1,531 events recovered (97.4%) |
| Skater penalties taken | 11,016 skater-games | Equal on 10,985 (99.7%); 1,573 of 1,616 events (97.3%) |
| Dec 26, ESPN only | 22 team-games | 21 exact against official (one game 11 against 12); 2 names unresolved |

Team chances from ESPN are as good as from the play-by-play. Player counts lose about 2.6% of events to missing participants and name mismatches, which biases `dr60` and `tk60` down slightly for dates that rely on ESPN.

### 6.2 Team forecast of power-play chances

Team-games with 8 earlier games for both teams, Oct 21 to Dec 26:

| Forecast | n | Mean forecast | Mean realised | r | Squared error |
|---|---:|---:|---:|---:|---:|
| League mean `lo` | 948 | 3.118 | 2.874 | 0.084 | 2.2242 |
| Rolling league mean `lo_r` | 948 | 2.963 | 2.874 | 0.078 | 2.1807 |
| `xo` (CLA-154) | 948 | 3.116 | 2.874 | 0.144 | 2.2180 |
| `xo_cal` (this brief) | 948 | 2.962 | 2.874 | 0.149 | 2.1694 |

| Month | Team-games | Realised | `xo` | `xo_cal` |
|---|---:|---:|---:|---:|
| October | 178 | 3.05 | 3.24 | 3.21 |
| November | 418 | 2.91 | 3.16 | 3.05 |
| December | 352 | 2.74 | 3.00 | 2.73 |

Chances fall through the season, so a cumulative league mean runs high. The rolling level fixes December. Matchup information adds little beyond the level: squared error 2.1694 against 2.1807. By label, realised chances were 3.06 (high), 2.94 (middle) and 2.60 (low). Dec 26 alone: 22 team-games realised 3.05 against 2.68 expected, driven by one game with 11 and 8 chances.

### 6.3 Player draw and take probabilities

Skaters with 10 earlier games, both teams with 8: 14,423 skater-games on 64 dates. Event = at least one non-coincidental penalty drawn (or taken).

With the CLA-154 shrinkage (12,000 seconds) the formula is over-dispersed:

| Predicted bin | n | Predicted draw | Realised draw | Predicted take | Realised take |
|---|---:|---:|---:|---:|---:|
| under 8% | 2,055 | 6.5% | 9.3% | 6.5% | 9.5% |
| 8–12% | 3,798 | 10.1% | 10.7% | 10.2% | 12.1% |
| 12–16% | 3,700 | 13.9% | 13.5% | 13.9% | 13.2% |
| 16–22% | 3,453 | 18.6% | 15.6% | 18.6% | 16.0% |
| 22% and over | 1,417 | 26.1% | 19.8% | 26.1% | 20.1% |

(The n column is for the draw bins; take bins hold 1,585, 3,410, 4,086, 3,843 and 1,499.)

Walk-forward choice of the shrinkage constant. Train: dates before Nov 28 (7,763 rows). Test: 26 later dates (6,660 rows).

| Shrinkage (seconds) | Train Brier, draw | Train Brier, take | Test Brier minus train base rate, draw | Same, take |
|---:|---:|---:|---:|---:|
| 12,000 | 0.12101 | 0.12519 | −0.00083 (0.00042) | −0.00039 (0.00050) |
| 24,000 | 0.12047 | 0.12449 | −0.00119 (0.00034) | −0.00084 (0.00043) |
| **48,000** | **0.12047** | **0.12425** | −0.00121 (0.00028) | −0.00103 (0.00037) |
| 96,000 | 0.12076 | 0.12430 | −0.00094 (0.00025) | −0.00097 (0.00032) |
| 192,000 | 0.12107 | 0.12444 | −0.00058 (0.00025) | −0.00080 (0.00029) |

48,000 seconds is lowest on the training dates for takes and tied lowest for draws. Final fields on the test dates, with the rolling level applied:

| | Predicted | Realised | Brier | Brier, ice time only | Difference (SE) | z |
|---|---:|---:|---:|---:|---:|---:|
| Draw 1+ | 12.62% | 12.34% | 0.10710 | 0.10834 | −0.00124 (0.00024) | −5.2 |
| Take 1+ | 13.22% | 13.15% | 0.11326 | 0.11383 | −0.00057 (0.00018) | −3.2 |

"Ice time only" is the league rate times the skater's mean ice time at the same level, so the difference isolates the skater's own rate.

| Test bin | n (draw) | Predicted draw | Realised draw | n (take) | Predicted take | Realised take |
|---|---:|---:|---:|---:|---:|---:|
| under 10% | 1,589 | 8.6% | 9.3% | 1,242 | 8.7% | 9.3% |
| 10–13% | 2,304 | 11.5% | 10.5% | 2,212 | 11.6% | 11.8% |
| 13–16% | 1,746 | 14.4% | 14.4% | 1,882 | 14.4% | 13.5% |
| 16% and over | 1,021 | 18.5% | 17.6% | 1,324 | 18.6% | 18.4% |

Dec 26 alone (382 skaters, ESPN-sourced outcomes): draw 12.4% predicted against 13.1% realised, Brier 0.1124 against 0.1141 for ice time only; take 12.9% against 14.4%, Brier 0.1239 against 0.1238. Top fifth by draw probability: 17.7% predicted, 19.7% realised.

Two cautions. The rolling-level factor was a design choice checked only on the test dates, not chosen on the training dates. And these are probabilities of a penalty, which no market we trade prices; they are context, not a leg.

### 6.4 The pre-registered flag on real Kalshi legs

Panel: NO points legs with a bid, a quote under 5¢ wide, and 8 earlier games for both teams. Flag = `PP_CHANCES_HIGH` for the skater's team. Residual = win − ask. The hypothesis from CLA-154 is that flagged legs lose more often than their ask implies.

| Sample | Flagged legs | Hit | Ask | Unflagged legs | Hit | Ask | Gap in residual (SE) | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 3 – 21, 14 dates | 531 | 80.6% | 82.7% | 1,509 | 83.6% | 83.2% | −2.6 (3.1) | −0.8 |
| **Dec 26, forward day** | 53 | 92.5% | 84.8% | 227 | 81.9% | 83.0% | **+8.8 (7.3)** | +1.2 |
| All 15 dates | 584 | 81.7% | 82.9% | 1,736 | 83.4% | 83.1% | −1.5 (3.0) | −0.5 |
| All dates, ask 90¢ and over | 167 | 90.4% | 92.4% | 529 | 93.0% | 92.6% | −2.3 (2.8) | −0.8 |
| All dates, NO 2+ only | 427 | 83.1% | 83.7% | 1,296 | 85.7% | 84.5% | −1.8 (2.7) | −0.7 |
| Placebo `SHORTHANDED_HIGH`, all dates | 608 | 82.7% | 82.5% | 1,712 | 83.1% | 83.3% | +0.5 (2.3) | +0.2 |

The Dec 26 standard error is clustered by game (11 games); the others by date. The earlier-dates row uses the fixed index cut on 14 dates, so it differs slightly from the CLA-154 figure (−3.75 on 13 dates with a walk-forward tercile cut).

By thirds of the dates: +0.1 (Dec 3–7), −4.0 (Dec 8–12), +1.4 (Dec 16–26). The sign is not stable.

Forward Brier on Dec 26 (280 legs), offsets learned on the 14 earlier dates (flagged −1.8 points, unflagged +0.5, global −0.2, each shrunk by 100 legs):

| Probability | Brier |
|---|---:|
| Ask | 0.12072 |
| Ask + global offset | 0.12074 |
| Ask + flag offsets | 0.12139 |

The flag offsets made the forecast worse. The Dec 26 legs hit 83.9% against a mean ask of 83.4%: the ask alone was calibrated.

### 6.5 Uses not re-tested here

Tail totals, spread tails, skater ladders against a model baseline, and Dabble legs were all tested in CLA-154 and CLA-155 and were null (Over 9.5 at 6.3% / 8.1% / 7.4% by expected-chance tercile over 3,241 games; 56 ladder cells with no repeatable gain; nothing on Dabble). One new date cannot change those, and no new graded Dabble NHL legs are on disk. The feed logs `game_idx` and the labels for those consumers and nothing more.

### 6.6 Post-mortem on Dec 26 (realised values, never features)

293 graded legs, 286 of them NO, 45 NO losses.

| Own-team chances in the game | NO legs (quote under 5¢) | Hit | Ask | NO losses, all quotes |
|---|---:|---:|---:|---:|
| 0–2 | 159 | 87.4% | 83.1% | 20 |
| 3 | 71 | 78.9% | 83.5% | 15 |
| 4 or more | 50 | 80.0% | 84.0% | 10 (tagged `PP_CHANCE_GAME`) |

Legs in games with two or fewer chances beat their ask by 4 points; legs in games with three or more fell short by about 4. That matches CLA-154, where one realised chance cost a NO points leg priced 90¢ or higher about 2.3 points. On the 100 legs priced 90¢ and over the pattern did not show (98.1% / 92.9% / 100% on 54 / 28 / 18 legs): too few legs.

Same-game pairs of NO 2+ legs on Dec 26 (179 legs): residual correlation 0.090 for same-team pairs (675 pairs) and −0.033 for opposing-team pairs (712 pairs). CLA-154 found 0.155 and 0.00 on 13 dates. Same-team NO ceilings share risk; opposing-team ones do not.

## 7. Shadow-output schema

One JSONL file per slate, `shadow_nhl06_<slate>.jsonl`, three row types. All rows carry `schema_version`, `row_type`, `feed: "NHL-06"`, `sport: "nhl"`, `shadow_only: true`, `slate_date`, `action: "LOG_ONLY"`, `stake_change_usd: 0.0`.

**Game row** (`cla244.nhl06.v1`, `row_type: "game"`), key `event_id` (NHL game id):

| Field | Type | Meaning |
|---|---|---|
| `event_id`, `start_utc`, `home`, `away` | string | Game |
| `state_cutoff`, `state_last_game_d`, `state_games` | string, string, int | What the state contains |
| `leak_ok` | bool | Last game in the state is before the slate date |
| `league_ppo`, `league_ppo_recent` | number | `lo`, `lo_r` |
| `home_games`, `away_games` | int | Team history depth |
| `home_draw_pg`, `home_take_pg`, `away_draw_pg`, `away_take_pg` | number | Shrunk chances drawn and conceded per game |
| `xo_home`, `xo_away`, `xo_home_cal`, `xo_away_cal` | number | Expected chances, raw and level-corrected |
| `xo_idx_home`, `xo_idx_away`, `game_idx` | number | Indices against the league mean |
| `flags_home`, `flags_away` | list | Section 3.4 labels |
| `prob_adjustment` | number | Always 0 |

**Player row** (`row_type: "player"`), key `player_id` or `team` + `player_key`:

| Field | Type | Meaning |
|---|---|---|
| `event_id`, `team`, `opponent`, `home_away` | string | Game context |
| `player_id`, `player_name`, `player_key` | string | NHL id; `player_key` is the lower-case letters of the full name |
| `team_games`, `opp_games`, `player_games`, `player_toi_sec` | int | History depth |
| `pen_drawn`, `pen_taken` | int | Non-coincidental penalties to date |
| `dr60`, `tk60`, `dr60_k48`, `tk60_k48` | number | Rates per 60 minutes |
| `p_draw_1plus`, `p_take_1plus` | number | Calibrated probabilities (section 6.3) |
| `xo`, `xk`, `xo_cal`, `xk_cal`, `xo_idx`, `xk_idx` | number | Own expected chances and expected times short-handed |
| `flags` | list | Labels |
| `pp_cluster` | string | `event_id|team`: legs sharing one power play |

**Leg row** (`cla244.nhl06.leg.v1`, `row_type: "leg"`), key `ticker` + `side`:

| Field | Type | Meaning |
|---|---|---|
| `ticker`, `series`, `market`, `side`, `rung`, `player_name`, `team` | | Leg identity |
| `tip_local`, `quote_logged_at`, `quote_before_tip` | string, string, bool | Quote timing |
| `ask`, `bid`, `width`, `cal_p`, `model_p` | number | Quote and production probabilities, copied through |
| `is_prot` | bool | Ticker contains `PROT` |
| `joined` | bool | Matched to a player row |
| feature fields | | Copied from the player row |
| `flag_applies` | bool | NO points leg with `PP_CHANCES_HIGH`. Never true for a YES leg |
| `promoted`, `gate_decision_changed`, `leg_adjust_pp` | false, false, 0.0 | Fixed while in shadow |
| `result`, `own_ppo`, `own_pko`, `player_drawn`, `player_taken` | null | Filled by the grader |

**Post-mortem row** (`cla244.nhl06.pm.v1`): leg identity, quote, `xo_idx`, `xk_idx`, `pre_flags`, `result`, `points`, `own_ppo`, `own_pko`, `player_drawn`, `player_taken`, `pim`, `tags`, `pp_cluster`. Tags: `PP_CHANCE_GAME` (lost NO points leg, own team had 4+ chances), `MISCONDUCT_EXIT` (lost YES leg, skater PIM ≥ 10), `SHORTHANDED_GAME` (lost YES leg, own team short-handed 5+ times).

How each consumer reads it:

| Consumer | Rows and key | Reads | May do today | May do if promoted |
|---|---|---|---|---|
| Kalshi parlay builder | Leg rows by `ticker` + `side` | `flag_applies`, `xo_idx`, `pp_cluster`, `quote_before_tip` | Nothing; log the row beside the candidate | Tiebreak between two otherwise equal NO ceilings (prefer the unflagged player). Never a veto. Never applied to a YES leg; *PROT stays mandatory on YES props |
| Dabble 16-leg builder | Player rows by `team` + `player_key` | `flags`, `xo_idx`, `p_draw_1plus`, `p_take_1plus`, `pp_cluster` | Nothing; log | Same tiebreak on Less-points legs. The slip stays at exactly 16 legs; the feed never removes a leg |
| Pre-bet audit | Leg rows; game rows | `leak_ok`, `state_last_game_d`, `joined`, `quote_before_tip`, `xo_idx`, `flags` | Print `xo_idx` and labels beside NHL NO points legs. No blocker, no warning | Unchanged |
| Post-mortem | Post-mortem rows | `tags`, `own_ppo`, `pim` | Tag losses | Unchanged |
| Exposure check | `ticket_pp_exposure(leg rows)` | NO points legs per `pp_cluster` | Report `DIVERSIFY_PP_CLUSTER` when a ticket holds more than two; information only | Input to the existing rule: when a ceiling rung is at its cap, the replacement player comes from a different cluster |

## 8. Tonight's shadow file

`CLA-244_scripts/shadow_nhl06_2026-12-27.jsonl`: state through Dec 26 (611 games), league mean 2.967, rolling 2.753.

| Game | Expected chances, away / home | Level-corrected | Index, away / home | Labels |
|---|---|---|---|---|
| PHI @ CHI | 3.19 / 2.69 | 2.96 / 2.50 | 1.076 / 0.907 | CHI low |
| NYR @ STL | 2.83 / 2.88 | 2.63 / 2.67 | 0.955 / 0.971 | none |
| EDM @ CBJ | 2.79 / 2.56 | 2.59 / 2.38 | 0.942 / 0.863 | CBJ low |
| DAL @ MTL | 3.05 / 3.11 | 2.83 / 2.88 | 1.026 / 1.047 | none |
| BOS @ NJD | 2.61 / 3.43 | 2.42 / 3.18 | 0.879 / 1.155 | NJD high; BOS low, short-handed high |
| OTT @ NYI | 3.19 / 2.86 | 2.96 / 2.66 | 1.076 / 0.965 | none |
| COL @ ANA | 3.41 / 2.93 | 3.17 / 2.72 | 1.151 / 0.988 | COL high; ANA short-handed high |

- 323 skater rows (27 with thin history). Highest draw probabilities: Connor McDavid 32.8%, Ridly Greig 29.0%, Jack Hughes 22.2%. Highest take probabilities: Charlie McAvoy 26.5%, Damon Severson 25.4%, Nikita Zadorov 24.4%.
- 108 Kalshi legs (105 NO, 3 YES), all matched, none a *PROT ticker. The flag applies to 20 NO legs: 11 New Jersey, 9 Colorado. NO legs fall into 14 clusters; the largest holds 12 candidate legs.
- Quotes are from 6:08 AM PT. The rows should be re-emitted from the last pre-game quotes before they are graded.
- Stake changed by this file: $0.00.

## 9. Promotion criteria

**Flag `PP_CHANCES_HIGH` on NO points legs.** The CLA-154 criteria stand unchanged:

| # | Criterion | Status after 15 dates |
|---|---|---|
| 1 | 60 slate dates and 2,000 flagged legs | 15 dates, 584 legs |
| 2 | Gap of −2.0 points or worse, date-clustered z ≤ −2.5 | −1.5, z −0.5 |
| 3 | Same sign in each third of the dates | +0.1, −4.0, +1.4: fails |
| 4 | `ask + flag offset` beats `ask + global offset` on walk-forward Brier, z ≤ −2 | Worse on the one forward day |
| 5 | Placebo (`SHORTHANDED_HIGH`) shows no gap | +0.5 (2.3): passes |
| 6 | Owner approval | Not requested |

Kill the log at 30 dates if the gap is positive or |z| is under 1. If promoted, it is a selection tiebreak only: it changes which player is chosen, not the dollars staked.

**Player probabilities `p_draw_1plus`, `p_take_1plus`.** These pass a calibration test but have no leg use. Offer them to a model as context only after 60 logged forward dates with Brier below the ice-time-only baseline at z ≤ −2.5 and top-fifth and bottom-fifth realised rates within 2 points of predicted. Any leg-level use needs its own walk-forward test against the ask.

**Cluster hint `pp_cluster`.** Use it in the exposure rule only if same-team NO pairs show residual correlation of 0.10 or more with a date-clustered lower bound above 0.05 over 40 dates, and a replay of placed tickets shows fewer two-miss tickets without a lower leg hit rate.

**Post-mortem tags.** No criteria; they describe outcomes and can be switched on now.

## 10. Verdict by use

| Use | Verdict | Basis |
|---|---|---|
| Protected star floors (YES *PROT) | No use | No NHL *PROT legs on disk; the flag is never applied to YES legs; CLA-154 found nothing on model-baseline floors |
| Right-tail breakouts, NO ceilings | Shadow log only | Flag gap −1.5 (3.0) on 15 dates; forward day opposite in sign |
| Tail-total and spread boosters | No use | Null over 3,241 games in CLA-154; `game_idx` logged only |
| Dabble 16-leg accuracy | No use | Null in CLA-154 and CLA-155; no new graded legs |
| Combo multiplier efficiency | Information only | Same-team NO pairs correlate 0.09 to 0.155; cluster hint logged |
| Pre-bet audit | Print only | No blocker, no warning |
| Post-mortem | Adopt the tags | Realised chances sort Dec 26 NO legs 87.4% / 78.9% / 80.0% against asks near 83.5% |

## 11. Limits

- The Python port and its tests were not executed. The saved `.jq` files are copies of the programs that ran; they could not be run from file.
- One forward date. Its +8.8-point gap has a standard error of 7.3 and is not evidence that the flag works in reverse.
- Dec 26 results were graded here from box scores, not from the tracker's settlement file.
- Tonight's candidate list and quotes came from a sibling brief's extracts, taken at 6:08 AM PT.
- ESPN-sourced dates under-count player events by about 2.6%.
- No closing moneyline or puck line was readable, so expected chances are not adjusted for team strength.
- The shrinkage constant was chosen among five values on 38 training dates of one season.

## 12. Files

Everything is under `research/claude_architect/reports/CLA-244_scripts/`; `README.md` there has the run order, field guides and the checks table.

| File | Purpose |
|---|---|
| `stage_a1_nhl_pbp.jq`, `stage_a2_espn.jq`, `stage_a_box.jq`, `stage_b_state.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq` | The programs that ran |
| `penalty_draw_rate.py`, `test_penalty_draw_rate.py` | Python port and tests (not executed) |
| `tests/` | Fixtures, jq outputs on them, `assertions_result.json` |
| `stage_a1_pen.jsonl`, `stage_a2_espn.jsonl`, `stage_a_box.jsonl`, `stage_b_asof.jsonl` | Stage outputs on real data |
| `state244_2026-12-27.json`, `state244_2026-12-26.json` | States for tonight and for the leak test |
| `shadow_nhl06_2026-12-27.jsonl` | Tonight's shadow feed |
| `fwd26_legs.jsonl`, `postmortem_nhl06_2026-12-26.jsonl` | Forward-day legs and post-mortem rows |
