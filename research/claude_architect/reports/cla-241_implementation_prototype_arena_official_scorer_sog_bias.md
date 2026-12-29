# CLA-241 — Implementation Prototype: Arena official-scorer SOG bias (NHL-03)

Worker 7, 2026-12-27. Prototype and research only: nothing was placed, no production file was edited, no database was opened, nothing was committed.

## 1. Summary

**The prototype is built and runs. It is a logging feed, not a pricing change. The arena idea stays rejected as a probability adjustment and as a selection rule; stake impact is $0.**

What now exists beside this report, in `CLA-241_scripts/`:

- A four-stage pipeline that turns the league files on disk into (1) a three-season game shot table, (2) an as-of rink state for any cutoff date, (3) a pre-game shadow feed with one row per skater on the slate, and (4) a post-mortem file that grades every 90%+ shots-on-goal (SOG) leg and says how much of each miss the rink term could explain.
- The feed for tonight (Dec 27, 323 skaters, 7 games) and for Dec 26 (491 skaters, 11 games), plus the Dec 26 post-mortem.
- Fixtures with golden outputs for every stage, and a Python port with a unittest file that asserts equality with those goldens.

What ran: the four stages ran as inline `jq` programs on the real files and on the fixtures. **The Python port and its tests were written but not executed**, because this runner refuses every `python3` form. Section 8 says how to run them.

Results that matter for betting:

| Question | Result | Sample |
|---|---|---|
| Does the pipeline reproduce the CLA-151 specification? | Yes. Game table identical on 3,224 of 3,224 games; rink factors identical to the last printed digit on 32 of 32 rinks; floor Brier change +0.000093 ± 0.000043, the same as CLA-151 | 3 seasons |
| Does tilting the production SOG distribution help 90%+ legs? | No. Floors get worse (+0.000026 ± 0.000022 with the feed's tilt), ceilings improve in the sixth decimal | 1,039 floors, 36,797 ceilings, 49 slates |
| Does the one shadow flag from CLA-151 (NO ceilings at 90–95% in "high-arena" contexts) survive a chronological walk-forward? | The hit-rate gap persists in every third of the season (−3.1, −2.1, −2.7 points), but applying it as an expanding haircut changes Brier by −0.00016 ± 0.00017 (z = −0.9) | 1,544 flagged legs, 39 test slates |
| Unseen day, Dec 26 | No gap: flagged legs hit 90.8%, low-bucket legs 90.9% (−0.1 ± 2.4 points) | 65 and 44 legs |
| Is the flag about tonight's rink at all? | Mostly not. It is 72% road skaters; for them the skater's own home rink matters as much as the host rink, and the host rink does not move shots measurably (+0.20 ± 0.85) | 6,380 road skater-games |
| Could the rink explain any Dec 26 miss? | No. Across 35 missed 90%+ legs the rink term covers at most 4.1% of the miss margin | 35 misses |

On the 49 earlier slates, 36% of skater-games come from a forecast file stamped at or after their game's start. The rows above use all of them for comparability with CLA-151; every headline holds on the strictly pre-game subset (section 9.7).

Recommendation: run the feed and the grader in shadow on every NHL slate so the forward criteria in section 11 can be judged at the end of the regular season. This brief schedules nothing; the programs sit beside the report until someone wires them in. No leg, rung, stake or slip changes.

## 2. What this prototype is for

Catalog row NHL-03 (`research/discovery/niche_micro_stats_catalog.md:73`) proposes that each rink's official scorer counts shots more or less generously. CLA-151 tested it over three seasons and rejected it for pricing and selection, leaving one shadow column and a list of forward promotion criteria (its section 11). Those criteria cannot be judged unless something writes the column every slate and grades it afterwards. This brief builds that.

Standing rules are untouched. NHL is one of the six core sports and nothing else was examined. Every Kalshi parlay keeps Protected Picks enabled and *PROT on every YES player prop; each feed row carries `prot_required_on_yes: true`. Dabble slips stay at exactly 16 legs: the feed never adds or removes a leg. If this flag is ever promoted and a flagged ceiling has to be replaced, the replacement is a different player, not a tighter rung on the same player. Hit probability and calibration decide everything here; no quote value was used.

## 3. Data on disk and what is missing

| Source | Used for | Rows |
|---|---|---|
| `research/nhl/goalie_features_cache/goalie_games_2024/2025/2026*.json` | Team shots per game (goalie-charged), three seasons | 3,224 games to Dec 22 |
| `data/raw/nhl_box/*.json` | Games newer than the goalie log; skater SOG and ice time for grading | 11 games of Dec 26 added; 493 boxes in all |
| `data/raw/nhl_v2/schedule/*.json` | Home and away teams, start time, venue, neutral-site flag | 30 files |
| `data/predictions/nhl_<date>.json` | Production v3 SOG distribution per skater (the baseline) | 52 slates; Dec 26, 27, 28 are new |
| `CLA-151_scripts/sk.jsonl` | 49 scored slates, Oct 21 to Dec 21 (production distribution plus outcome) | 12,861 skater-games |

Limits that shape the build:

- **Shots are goalie-charged** in the game table (a team's SOG is the opposing goalies' shots against). For Dec 26 only the box team totals exist. The two definitions differ by a shot in some games.
- **No venue field before 2026-27**, so neutral-site games can only be removed for this season. Six are listed in `neutral_sites.json`, including the Dec 31 outdoor game (Colorado at Utah) that the schedule already flags.
- **No Kalshi SOG series.** All 35,532 NHL lines in the forward tracker are `KXNHLPTS`. SOG legs reach us only through Dabble, at near-even lines. Every 90%+ result below is relative to the production model, not to a price.
- **No score-state or strength control**, no multi-season play-by-play, no NHL Edge files. These were limits in CLA-151 and still are.
- **The scorer cannot be identified.** A rink effect also absorbs how the home team plays at home.

## 4. Feature definitions

For a game *g* at home team H's rink against visitor A, with state cutoff date *c* (the slate date):

```
T_g      = home SOG + away SOG
Over non-neutral regular-season games with date < c, seasons 2024-25 onward, equal weight:
  nH, HT = count and sum of T over X's home games
  nR, RT = count and sum of T over X's road games
raw_X    = ln( (HT/nH) / (RT/nR) )          null if nH < 5 or nR < 5
n_X      = 2·nH·nR / (nH + nR)
e_X(K)   = raw_X · n_X / (n_X + K)          0 when raw_X is null

arena_e_home, arena_e_away   = e_H(200), e_A(200)
arena_v_matchup              = 0.5·(e_H(200) − e_A(200))            used for the shadow tilt
arena_v_own                  = 0.5·e_H(200)            home skater
                             = e_H(200) − 0.5·e_A(200) road skater
arena_v_matchup_k82, arena_v_own_k82 = the same with K = 82
arena_bucket = "low"  if arena_v_own_k82 ≤ −0.008
               "high" if arena_v_own_k82 ≥ +0.008
               "mid"  otherwise;  "na" when the feature is suppressed
```

Leg quantities, from the production distribution `pmf` of a skater's SOG:

```
p_yes(k)      = 1 − Σ_{x<k} pmf(x)                      k = 1..6, k < length(pmf)
tilt(pmf, v)  = pmf(x)·exp(v·x) · Σpmf / Σ(pmf·exp(v·x))   (total mass preserved)
p_yes_tilt(k) = p_yes under tilt(pmf, arena_v_matchup)
class         = "floor"   if p_yes ≥ 0.90   (YES k+)
                "ceiling" if p_yes ≤ 0.10   (NO k+)
band          = 90-95 / 95-98 / 98+ on the probability of the leg as bet
shadow_flag   = "ARENA_CEILING_HIGH" if class = ceiling, band = 90-95, bucket = high
```

Using both teams' shots in `T_g` cancels the home team's own quality. Shrinkage constants come from CLA-151: K = 82 from 2024-25 alone, K = 200 from the cross-season covariance.

**Three corrections to the CLA-151 specification** were needed to make it implementable:

1. *Which K the bucket uses.* CLA-151 section 11.1 defines the factor with K = 200 and the bucket cut at ±0.008, but every bucket result it reports was computed at K = 82. The two are not interchangeable: on the 49 scored slates the outer buckets hold 5,855 skater-games at K = 82 and 3,182 at K = 200. The prototype puts the bucket on the K = 82 own form, the one that was tested, and the tilt on the K = 200 matchup form, the one whose team-level slope was closest to 1.
2. *Tilt normalisation.* The production distribution is truncated and sums to slightly less than 1. The tilt here preserves that total, so a zero arena term returns the production probability exactly. CLA-151 normalised to 1.
3. *Suppressed rows.* Neutral-site rows get bucket `na`, not `mid`, so they cannot enter a low-versus-high comparison by accident.

## 5. Pipeline

| Stage | Program | Input | Output |
|---|---|---|---|
| 1 | `stage1_games.jq` | Three goalie game logs + box files | `g241.jsonl`: one row per game (`g`, `s`, `d`, `H`, `A`, `sh`, `sa`, `src`) |
| 2 | `stage2_state.jq` | `g241.jsonl` + `neutral_sites.json` + a one-line cutoff file | `state241_<cutoff>.jsonl`: one `league` row, one `rink` row per team |
| 3 | `stage3_shadow.jq` | State + forecast file + schedule files + `neutral_sites.json` | `shadow_nhl03_<slate>.jsonl`: one row per skater with a SOG distribution |
| 4 | `stage4_postmortem.jq` | State + shadow feed + box files of the settled games | `postmortem_nhl03_<slate>.jsonl` |

Pseudocode:

```
games   = goalie-log games (home SOG = road goalies' shots against, and the reverse)
          + finished box games not in the goalie log
state   = for each team: (nH, HT, nR, RT) over games with date < cutoff, neutral games skipped
for each skater on the slate with a production SOG distribution:
    game    = schedule[event_id]                      # home, away, start, neutral flag
    status  = NO_SCHEDULE | LEAK_GUARD | TEAM_MISMATCH | NEUTRAL_SITE | THIN_STATE | OK
    e_H,e_A = shrunk rink effects (0 unless status is OK or THIN_STATE)
    v terms, bucket, rungs 1+..6+ with production and tilted probabilities
    write one row; applied = false; stake_usd_change = 0
after the games:
    for each row: actual SOG and ice time from the box
    for each 90%+ leg: hit or miss, miss margin in shots,
        arena_share_of_miss = shots the rink term moved toward the miss / miss margin
```

Guards built into stage 3:

- **Leak guard.** If the state cutoff is later than the slate date, every row gets status `LEAK_GUARD`, all arena terms 0 and bucket `na`. The state only ever contains games dated before its cutoff.
- **Forecast time.** `ARENA_FORECAST_AFTER_START` is set when the forecast file was generated at or after the game's start time. No row on Dec 26 or Dec 27 has it (forecasts generated 03:33 and 08:00 UTC; first puck drops 23:00 and 20:00 UTC).
- **Stale state.** `team_games_missing` and `opp_games_missing` count scheduled, non-postponed games between a team's last game in the state and the slate date. Both are 0 for every row on both slates.
- **Thin state.** A team with fewer than 5 home or 5 road games has factor 0 and the row is marked `THIN_STATE`.

## 6. Shadow-output schema

### 6.1 Feed row, schema `cla241.nhl03.v1` (41 keys)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `generated_at_utc` | string | Version and write time |
| `forecast_generated_utc` | string | When the production forecast was generated; the prediction timestamp |
| `slate_date`, `game_id`, `start_utc`, `venue`, `home`, `away` | string | Game identity from the schedule |
| `neutral_site` | bool | True suppresses the feature |
| `athlete_id`, `player`, `player_key`, `team`, `opp`, `is_home` | string, bool | Player identity; `player_key` is the forecast's lower-case name key |
| `status` | string | `OK`, `THIN_STATE`, `NEUTRAL_SITE`, `TEAM_MISMATCH`, `LEAK_GUARD`, `NO_SCHEDULE` |
| `flags` | string[] | `ARENA_NEUTRAL_SITE`, `ARENA_THIN_STATE`, `ARENA_STALE_STATE`, `ARENA_FORECAST_AFTER_START`, `ARENA_SIGN_NOT_STEADY`, `ARENA_CEILING_HIGH` |
| `state_cutoff`, `state_last_game_d` | string | Only games before the cutoff feed the row |
| `home_rink`, `away_rink` | object | `nh`, `nr`, `raw`, `e200`, `e82`, `seasons_same_sign`, `seasons_rated` |
| `arena_e_home`, `arena_e_away` | float | Shrunk log effects, K = 200 |
| `arena_v_matchup`, `arena_v_own` | float | Section 4, K = 200 |
| `arena_v_matchup_k82`, `arena_v_own_k82` | float | Section 4, K = 82 |
| `arena_bucket` | string | `low` / `mid` / `high` / `na` |
| `team_games_missing`, `opp_games_missing` | int or null | Staleness counts |
| `stat` | string | `shots_on_goal` |
| `model_family`, `prod_flags` | string, string[] | Copied from the forecast |
| `sog_mean_prod`, `sog_mean_tilt` | float | Expected SOG, production and tilted |
| `rungs` | object[] | One per k = 1..6: `k`, `dabble_line` (k − 0.5), `p_yes`, `p_no`, `p_yes_tilt`, `p_yes_tilt_own82`, `class`, `band`, `tilt_cross_90`, `shadow_flag` |
| `kalshi_sog_series_seen` | bool | False until a Kalshi SOG series appears in our records |
| `prot_required_on_yes` | bool | Always true |
| `applied` | bool | Always false |
| `stake_usd_change` | number | Always 0 |

### 6.2 State rows, schema `cla241.state.v1`

- `league`: `cutoff`, `season`, `n_games`, `n_neutral_excluded`, `first_d`, `last_d`, `mean_T`, `K`, `K_alt`, `min_games`, `bucket_cut`, `n_rinks`, `sd_e200`, `sd_e82`.
- `rink`: `team`, `nh`, `nr`, `home_mean`, `road_mean`, `raw`, `n_eff`, `e200`, `e82`, `thin`, `raw_by_season`, `seasons_same_sign`, `seasons_rated`, `last_d`, `cur_games`.

### 6.3 Post-mortem row, schema `cla241.nhl03.pm.v1`

`status` (`GRADED`, `DNP`, `NO_BOX`), `grade_feed` (`league_box`), `actual_sog`, `toi_sec`, `arena_shift_shots` and `arena_shift_shots_k82` (expected SOG × (exp(v) − 1)), `game_sog_total`, `league_mean_total`, `game_total_dev_shots`, `arena_expected_total_shift_shots`, counts of floor and ceiling legs and misses, and per rung: `yes_hit`, `leg_hit`, `miss_margin_shots`, `arena_share_of_miss`, `arena_verdict` (`ARENA_NOT_MATERIAL` below 10% of the miss margin, `ARENA_MINOR` below 25%, `ARENA_POSSIBLE` otherwise).

### 6.4 How each consumer reads it

| Consumer | Join key | What to read | What it must not do |
|---|---|---|---|
| Kalshi parlay builder | `athlete_id` + `game_id` + `rungs[].k` | Nothing today: `kalshi_sog_series_seen` is false. If a SOG series lists, log `arena_bucket` and `shadow_flag` beside the leg; YES legs stay *PROT | Change a probability, rung or stake |
| Dabble 16-leg builder | `athlete_id` (or `player_key`) + `game_id` + `rungs[].dabble_line` | More at line k − 0.5 is YES k+; Less is NO k+. Log `arena_bucket`, `p_yes`, `p_yes_tilt` on each SOG leg | Drop or swap a leg; the slip stays at 16 |
| Pre-bet audit | same | Print `status`, `flags`, bucket and the tilt's shift; warn on any status other than `OK` and on `ARENA_STALE_STATE` or `ARENA_FORECAST_AFTER_START` | Block a slip on an arena field |
| Post-mortem | `athlete_id` + `game_id` | Stage 4 rows: `leg_hit`, `miss_margin_shots`, `arena_verdict` | Attribute a miss to the rink unless the verdict is `ARENA_POSSIBLE` |

## 7. Tonight's feed and the current rink table

State at cutoff Dec 27: 3,230 games (5 neutral games excluded), mean both-team SOG 55.50 per game, rink-factor SD 1.53% at K = 82 and 0.93% at K = 200.

| Rink | Home / road games | Both-team SOG home / road | Raw | K = 82 | K = 200 | Seasons with the pooled sign |
|---|---|---|---|---|---|---|
| CAR | 99 / 100 | 54.28 / 58.00 | −6.6% | −3.6% | −2.2% | 3 of 3 |
| VAN | 100 / 104 | 52.32 / 54.41 | −3.9% | −2.2% | −1.3% | 3 of 3 |
| NSH | 101 / 101 | 55.93 / 58.09 | −3.8% | −2.1% | −1.3% | 3 of 3 |
| CHI | 99 / 99 | 53.36 / 55.25 | −3.5% | −1.9% | −1.2% | 1 of 3 |
| NJD | 103 / 100 | 54.70 / 56.53 | −3.3% | −1.8% | −1.1% | 3 of 3 |
| … 22 rinks between −2.7% and +2.8% raw … | | | | | | |
| UTA | 98 / 106 | 55.51 / 53.74 | +3.2% | +1.8% | +1.1% | 3 of 3 |
| BUF | 100 / 102 | 57.04 / 55.09 | +3.5% | +1.9% | +1.2% | 2 of 3 |
| TBL | 101 / 101 | 55.94 / 53.86 | +3.8% | +2.1% | +1.3% | 3 of 3 |
| EDM | 101 / 102 | 57.50 / 55.07 | +4.3% | +2.4% | +1.5% | 3 of 3 |
| FLA | 98 / 104 | 57.44 / 53.99 | +6.2% | +3.4% | +2.1% | 3 of 3 |

Eleven of 32 rinks have the same sign in all three seasons. With no rink effect at all, 8 would be expected (sampling SD 2.4), so the sign count alone is not evidence of persistence. The feed sets `ARENA_SIGN_NOT_STEADY` on a row whose home rink is not one of the eleven.

Dec 27 slate (`shadow_nhl03_20261227.jsonl`): 323 rows, all status `OK`.

- Buckets: 184 mid, 113 low, 26 high.
- 90%+ legs: 18 floors (14 at 90–95%, 4 at 95–98%) and 975 ceilings (194, 224 and 557 in the three bands).
- The tilt moves a 90%+ leg by 0.03 points on average and 0.21 points at most. It moves three legs across the 90% line (two ceilings in, one out).
- A preliminary feed for Dec 28 built on the same state (`shadow_nhl03_20261228_prelim.jsonl`, 309 rows) shows the staleness guard working on real data: Edmonton plays tonight and tomorrow, so all 46 rows of the Edmonton at Washington game carry `ARENA_STALE_STATE`. Regenerate that file after tonight's games.
- `ARENA_CEILING_HIGH` is on 18 ceiling legs, and all 18 belong to New York Rangers skaters visiting St. Louis (own-form term +0.86%). St. Louis's rink is only +0.4% at K = 82; more than half of the term comes from the Rangers' own home rink being low (−0.94%, and of that sign in only two of three seasons). Section 9.4 explains why that matters.

## 8. Tests

### 8.1 Unit-test examples (fixtures in `CLA-241_scripts/tests/`)

A synthetic league has three full teams and one thin team: rink AAA adds 3 shots per side at home, BBB subtracts 3, CCC is neutral, DDD has 3 home games. The jq stages produced these goldens:

| Case | Input | Expected output |
|---|---|---|
| Goalie-log game | Home goalies faced 10 and 15 shots, road goalie 31 | `sh` 31, `sa` 25, `src` `goalie_log` |
| Game in both sources | Goalie log says 24 / 28, box says 24 / 29 | Goalie log wins: 24 / 28 |
| Box-only game | Finished box, not in the goalie log | 33 / 30, `src` `box` |
| Preseason row | Game id with type `01` | Dropped |
| Rink state, AAA | 22 home and 21 road games | `raw` 0.158698, `e82` 0.032952, `e200` 0.015397 |
| Rink state, BBB | mirror image | `raw` −0.159186, `e82` −0.033053 |
| Thin team DDD | 3 home games | `raw` null, both factors 0, `thin` true |
| Neutral game and a game dated on the cutoff | In the game file | Neither enters the sums (`n_neutral_excluded` 1; cutoff is strict) |
| Home skater at AAA | Floor distribution | `arena_v_own_k82` 0.016476 (half of AAA's factor), bucket `high`; 1+ is a floor at 95%; NO 6+ at 91% carries `ARENA_CEILING_HIGH` |
| Road skater at AAA from BBB | Low-volume distribution | `arena_v_own_k82` 0.049479 (0.032952 + 0.5 × 0.033053), NO 3+ at 93% flagged |
| Neutral-site game | Schedule flag true | Status `NEUTRAL_SITE`, all terms 0, bucket `na` |
| Thin home rink | DDD at home | Status `THIN_STATE`, own term 0, bucket `mid` |
| Game missing from the schedule | Unknown event id | Status `NO_SCHEDULE`, home and away null |
| Player's team not in the game | | Status `TEAM_MISMATCH`, terms 0 |
| Player without a SOG distribution | | No row (9 rows from 10 players) |
| Forecast generated after puck drop | Start 07:00, forecast 08:00 | Flag `ARENA_FORECAST_AFTER_START` |
| Unlogged earlier game | Scheduled game after the team's last state game | `team_games_missing` 1, flag `ARENA_STALE_STATE`; a postponed game is not counted |
| Leak guard | Cutoff one day after the slate | 8 rows `LEAK_GUARD`, every arena term 0, no flag |
| Floor miss | 0 shots in 18:30 against a 1+ floor | `miss_margin_shots` 1; rink shift is upward, so `arena_share_of_miss` 0 |
| Ceiling miss | 3 shots against NO 3+ | Margin 1, share 0.047, verdict `ARENA_NOT_MATERIAL` |
| Did not play | Ice time 00:00 | Status `DNP`, results null |
| No box on disk | | Status `NO_BOX` |

### 8.2 Parity with CLA-151 on real data (ran)

| Check | Result |
|---|---|
| Stage 1 game table against `CLA-151_scripts/g3.jsonl` | 0 mismatches in date, teams and both shot counts over 3,224 games |
| Stage 2 at cutoff Dec 23 against `arena_table_asof_2026-12-22.json` | Maximum absolute difference 0 in `e82` and `e200`, home and road counts equal, 32 of 32 rinks |
| Tilt on the 49 scored slates, own form at K = 82 | Floors 1,039 legs, hit 93.26%, Brier change +0.000093 ± 0.000043; CLA-151 reported the same figures |
| Leg counts | 36,797 ceilings and 77,162 rungs here against 36,801 and 77,166 in CLA-151. The four missing legs are 6+ rungs on distributions shorter than seven entries, which this prototype does not emit |

### 8.3 Python port (written, not executed)

`arena_sog_shadow.py` (854 lines, standard library only) mirrors the four stages with subcommands `games`, `state`, `shadow` and `postmortem`. `test_arena_sog_shadow.py` (623 lines, 38 test methods) asserts equality with the jq goldens for every stage, for the leak-guard variant and for the whole chain from raw fixtures, and adds direct tests of the tilt (identity at zero, monotonicity, mass preservation), the shrinkage formula on hand values, the thin rule, the strict cutoff, the inclusive bucket thresholds, the status table and the post-mortem facts in section 8.1. Neither file has been run; both were checked by reading them against the jq bodies and the goldens. Before any other use:

```
cd research/claude_architect/reports/CLA-241_scripts
python3 -m unittest test_arena_sog_shadow -v
```

Until that passes, the jq stages are the reference implementation. Places where the port could differ from the jq, to look at first if a test fails:

- **Last-digit float parity.** The port sums left to right as jq does, but a probability sitting exactly on 0.90, 0.95 or 0.98 could fall in a different band on another platform. The comparer allows 1e-9.
- **Tilt at zero.** Exactly the production value only when the distribution sums to exactly 1; otherwise within one rounding step.
- **Error handling.** The port raises on an empty game set, treats a box without skater lists as empty, and falls back to a bucket cut of 0.008 if the state row lacks one. The jq programs fail in all three cases.
- **Per-season key order.** `raw_by_season` is emitted in first-seen order, which is chronological for a date-sorted game table.

## 9. Walk-forward results

Every arena term for a game uses only games dated before it. The baseline is the production v3 SOG distribution from that slate's forecast file. Not every file was stamped before puck drop: 4,601 of the 12,861 skater-games on the 49 earlier slates come from a file stamped at or after their game's start (the sibling brief CLA-239 found the same count and reports that the model's features are dated before the slate in every file). Sections 9.1 to 9.4 use all 49 slates so that they can be compared with CLA-151; section 9.7 repeats the headline numbers on the strictly pre-game subset, and they hold. The Dec 26 and Dec 27 feeds are strictly pre-game. Standard errors are clustered by slate date unless stated. "Claimed" is the mean production probability of the leg as bet.

### 9.1 Tilt on 90%+ legs, 49 slates (Oct 21 to Dec 21)

| Leg class | Legs | Slates | Hit rate | Claimed | Brier, production | Change, own form K = 82 | Change, feed tilt (matchup, K = 200) |
|---|---|---|---|---|---|---|---|
| Floors, YES 1+ at ≥ 90% | 1,039 | 48 | 93.26% | 92.79% | 0.06223 | +0.000093 ± 0.000043 | +0.000026 ± 0.000022 |
| Ceilings, NO k+ at ≥ 90% | 36,797 | 49 | 96.85% | 97.26% | 0.02962 | −0.000011 ± 0.000004 | −0.000003 ± 0.000002 |
| All rungs 1+ to 6+ | 77,162 | 49 | 25.33% | 24.53% | 0.11222 | +0.000002 ± 0.000021 | −0.000008 ± 0.000010 |

A positive change is worse. The feed's tilt is the mildest form and still does not help floors. Calibration is unchanged to the second decimal of a point: floors are claimed at 92.79% and at 92.78% after the tilt. The tilt stays a logged column.

### 9.2 The ceiling flag, walk-forward

Legs: NO k+ with a production probability of 90–95%, neutral sites excluded. Bucket by the K = 82 own form.

| Bucket | Legs | Hit rate | Claimed |
|---|---|---|---|
| High (flagged) | 1,796 | 90.87% | 92.70% |
| Mid | 4,293 | 91.59% | 92.68% |
| Low | 1,813 | 93.44% | 92.68% |

High-minus-low gap by period, with Dec 26 added:

| Period | Flagged / low legs | Gap ± SE (points) |
|---|---|---|
| Oct 21 – Nov 10 | 431 / 527 | −3.06 ± 1.12 |
| Nov 11 – Nov 30 | 739 / 735 | −2.13 ± 1.24 |
| Dec 1 – Dec 21 | 626 / 551 | −2.73 ± 1.31 |
| Dec 26 (unseen by CLA-151) | 65 / 44 | −0.14 ± 2.44 |
| All 50 slates | 1,861 / 1,857 | −2.51 ± 0.69 (date clusters), ± 0.85 (rink clusters) |

**Expanding haircut.** For each slate from Nov 6 on (the first date with 300 flagged and 300 unflagged earlier legs), the haircut is the earlier flagged legs' mean of hit minus claimed, less the same for earlier unflagged legs. It is added to the production probability of that slate's flagged legs. Nothing from the slate or later is used.

| Test legs, 39 slates | Legs | Hit rate | Claimed | After haircut | Brier, production | Brier, haircut | Change ± SE |
|---|---|---|---|---|---|---|---|
| Flagged | 1,544 | 91.06% | 92.67% | 91.22% | 0.081197 | 0.081034 | −0.000163 ± 0.000174 |
| Unflagged | 4,940 | 92.17% | 92.69% | unchanged | 0.072128 | — | — |
| All | 6,484 | | | | | | −0.000039 ± 0.000042 |

The haircut ranged from −0.7 to −2.2 points (mean −1.45) and fixed the flagged legs' average calibration (91.2% claimed against 91.1% realised). The Brier gain is 0.9 standard errors from zero. A 1.5-point correction on a 92% leg cannot move Brier by more than about 0.0002, so even a real effect of this size would be hard to confirm this way and worth little if confirmed.

**Skip rule.** Dropping flagged legs over the same 39 slates lifts the kept set from 91.90% to 92.17% and discards 24% of the legs. Unflagged legs still hit 0.5 points under their claim. Production's general overconfidence on SOG ceilings is a larger issue than the arena split.

By rung, flagged legs: NO 3+ 684 legs at 90.4% (claimed 92.5%), NO 4+ 592 at 90.9% (92.7%), NO 5+ 387 at 89.9% (92.9%), NO 6+ 173 at 94.2% (93.0%).

### 9.3 Robustness of the flag

| Variant | Flagged / low legs | Gap ± SE (points) |
|---|---|---|
| Base: own form, K = 82, 49 slates | 1,796 / 1,813 | −2.57 ± 0.71 |
| Road skaters only | 1,294 / 1,246 | −3.01 ± 0.83 |
| Home skaters only | 502 / 567 | −1.51 ± 1.42 |
| Bucket by matchup form, K = 82 | 1,904 / 1,747 | −1.25 ± 0.74 |
| Bucket by own form, K = 200 (CLA-151's text) | 1,019 / 944 | −2.24 |
| One rung per player-game | 1,796 / 1,813 | −2.57 ± 0.71 |

No player-game has two rungs in the 90–95% band, so stacked rungs are not inflating the count. The gap is concentrated in road skaters, who make up 72% of the flagged bucket and 69% of the low bucket but 33% of the middle. It halves under the matchup form.

### 9.4 Host rink or own rink?

The own form for a road skater is `e_H − 0.5·e_A`: the host rink plus half of the skater's own home rink with the sign reversed. The two parts mean different things. The host part is the arena idea: tonight's scorer. The own part says only that a skater whose home rink records fewer shots has season numbers that understate him on the road. Separating them, with date-clustered errors:

| Outcome | Skaters | n | Host rink `e_H` | Own home rink `e_A` |
|---|---|---|---|---|
| Hit minus claimed, NO ceilings 90–95%, per +1% of rink effect | Road | 3,944 legs | −0.42 ± 0.23 points | +0.53 ± 0.25 points |
| same | Home | 3,958 legs | −0.13 ± 0.27 points | (same rink) |
| Elasticity of actual minus expected SOG | Road | 6,380 skater-games | +0.20 ± 0.85 | −1.33 ± 0.74 |
| same | Home | 6,373 skater-games | +0.47 ± 0.84 | opponent's rink −0.73 ± 0.78 |

Reading:

- Nothing here is beyond about two standard errors.
- **Tonight's rink does not measurably move a skater's shots**: elasticity +0.20 ± 0.85 for road skaters and +0.47 ± 0.84 for home skaters. An arena effect that acts on everyone in the building would show near +1 for both.
- The largest term is the road skater's own home rink (−1.33 ± 0.74 on shots, +0.53 ± 0.25 points on ceilings). That is a statement about how the baseline was estimated, not about tonight's official scorer.
- For home skaters, where host rink and own rink are the same building, the ceiling effect is nil (−0.13 ± 0.27).

So the flag is better described as "road skater from a low-count home rink" than as "generous rink tonight". Tonight's 18 flagged Rangers legs are exactly that case. The feed logs `is_home`, `home_rink` and `away_rink` so the forward review can test the two parts separately.

### 9.5 Forward day, Dec 26

State cutoff Dec 26 (games through Dec 22); forecast generated 03:33 UTC, 19 hours before the first puck drop. 491 feed rows; 395 skaters played and were graded, 96 did not dress. Actual SOG 606 against 593.6 expected (ratio 1.021).

| Leg class | Legs | Hit rate | Claimed | Tilted | Brier, production | Brier, tilted |
|---|---|---|---|---|---|---|
| Floors, YES 1+ at ≥ 90% | 41 | 90.24% | 92.27% | 92.29% | 0.08705 | 0.08717 |
| Ceilings, all 90%+ | 1,115 | 97.22% | 97.24% | 97.23% | 0.025704 | 0.025702 |
| Ceilings 90–95% | 242 | 90.91% | 92.70% | 92.69% | 0.08230 | 0.08229 |
| — flagged (high) | 65 | 90.77% | 92.68% | | 0.08309 | 0.08296 |
| — mid | 133 | 90.98% | 92.69% | | | |
| — low | 44 | 90.91% | 92.75% | | | |
| Floors, high / mid / low | 13 / 20 / 8 | 84.6% / 90.0% / 100% | | | | |

One slate settles nothing. It shows the feed and the grader working end to end on data no earlier brief saw, and it shows no gap between flagged and low-bucket ceilings (−0.1 ± 2.4 points, 11 games as clusters). Floors again lean the wrong way for the arena idea, as in CLA-151.

### 9.6 Post-mortem attribution, Dec 26

Of 1,156 graded 90%+ legs, 35 missed (31 ceilings, 4 floors). The rink term's expected shift was at most 4.1% of the miss margin, so all 35 carry `ARENA_NOT_MATERIAL`. At game level the expected rink shift ran from −0.78 shots (Pittsburgh at Carolina) to +0.65 (New Jersey at Buffalo), while actual totals differed from the league mean by −8.5 to +5.5 shots. The Carolina game did come in low (47 shots), but one game is one game: the single-game SD of a total is about 8 shots.

The practical use of stage 4 is negative: it gives the post-mortem a number with which to decline the "it was the building" explanation for a missed SOG leg.

### 9.7 Sensitivity: strictly pre-game forecasts only

Keeping only skater-games whose forecast file was stamped before that game's puck drop leaves 8,260 of 12,861 skater-games on 34 of the 49 slates.

| Quantity | All 49 slates | Strictly pre-game subset |
|---|---|---|
| Floors: legs, hit rate, claimed | 1,039, 93.26%, 92.79% | 654, 94.04%, 92.85% |
| Floors: Brier change, own form K = 82 | +0.000093 ± 0.000043 | +0.000111 ± 0.000049 |
| Floors: Brier change, feed tilt | +0.000026 ± 0.000022 | +0.000051 ± 0.000027 |
| Ceilings: legs, hit rate, claimed | 36,797, 96.85%, 97.26% | 23,792, 96.75%, 97.28% |
| Ceilings: Brier change, feed tilt | −0.000003 ± 0.000002 | −0.000006 ± 0.000003 |
| Flag: hit rate high / mid / low, 90–95% ceilings | 90.87% / 91.59% / 93.44% | 90.74% / 91.30% / 93.71% |
| Flag: high-minus-low gap | −2.57 ± 0.71 | −2.96 ± 0.76 (1,188 and 1,112 legs) |

Nothing changes sign or size. On the rows stamped after puck drop the flag gap is −1.89 ± 1.27, so the late-stamped files are not what produces it.

## 10. Effect on each priority

| Priority | Finding |
|---|---|
| Protected star floors | No Kalshi SOG series exists, so there is no *PROT SOG floor to improve. On production distributions the tilt makes 90%+ floors slightly worse on 49 slates and on Dec 26. No change. |
| Right-tail breakouts | The rink term moves expected shots by about ±1% and a 90%+ leg by 0.03 points on average. Not a breakout signal. |
| Extreme tail-total and spread boosters | Not re-tested; CLA-151 found arena buckets worse than the base rate on three total markets. The feed carries no booster field. |
| Dabble 16-leg accuracy | Dabble SOG lines are near even; the feed maps them (`dabble_line`) and logs the bucket. No leg is dropped or swapped; slips stay at 16. |
| Combo multiplier efficiency | Not applicable: no SOG leg enters a Kalshi combo. |
| Pre-bet and post-mortem audit | This is where the prototype adds something: a pre-game row per skater with status, staleness and leak guards, and a graded post-mortem row with a miss attribution. |

## 11. Promotion criteria

Unchanged in substance from CLA-151 section 11.4, restated against the fields the feed now writes, with two additions (6 and 7) that follow from section 9.4. Forward rows are slates after Dec 21, 2026.

Promote the **ceiling flag** (skip, or replace with a different player's leg, a NO SOG ceiling carrying `ARENA_CEILING_HIGH`) only if all hold:

| # | Criterion | Status after one forward slate |
|---|---|---|
| 1 | At least 1,500 graded 90–95% ceiling legs in each of the low and high buckets over at least 80 forward slates | 44 and 65 legs, 1 slate. At about 37 flagged legs per slate the leg count is met after roughly 40 slates, so the 80-slate condition binds: about the end of the regular season |
| 2 | High-minus-low hit-rate gap of −1.5 points or more negative, rink-clustered z of −2.5 or beyond, forward rows only | −0.1 ± 2.4 |
| 3 | YES 1+ floors in the high bucket hit no worse than 1 standard error below the low bucket | 13 and 8 floors; not assessable |
| 4 | Slope of actual-over-expected shots on `arena_v_own` between 0.5 and 1.5 with z ≥ 2 (may pool the 49 earlier slates) | Not met on the earlier slates |
| 5 | The gap is negative in each half of the forward window | Pending |
| 6 | New: the gap has the same sign for home and road skaters, each at least 1 standard error from zero | Earlier slates: road −3.0 ± 0.8, home −1.5 ± 1.4 |
| 7 | New: the host-rink coefficient of section 9.4 is negative with z of −2 or beyond on forward rows. If only the own-rink coefficient is, close NHL-03 and open the flag as a baseline-contamination item instead | Earlier slates: host −0.42 ± 0.23, own +0.53 ± 0.25 |

Promote the **tilt** only if, in addition, tilted Brier on 90%+ legs beats production with a date-clustered z of −2 or beyond and the legs it adds to the 90%+ set hit at least as often as the legs it removes (at least 100 of each).

Applying anything to **real slips** needs at least 300 graded real SOG legs (Dabble, or a Kalshi SOG series if one lists) with a favourable-minus-unfavourable hit-rate gap of +3 points or more.

**Stop logging and close the item** if, at that review, the forward gap is inside ±1 point and the shot slope's z is below 1.

Until then: `applied` is false on every row and the dollar effect on every slip is $0.

## 12. Limitations

- **The Python port has not been executed.** It was written against the jq stages and desk-checked. Treat the jq programs and their goldens as the reference until the unittest file passes.
- **One forward slate.** Dec 26 has 65 flagged legs; the standard error of its gap is 2.4 points.
- **Forecast file stamps.** 36% of the earlier skater-games come from forecast files stamped at or after puck drop. I did not read the forecast code to confirm that such files hold only pre-game information; section 9.7 shows the conclusions do not depend on them. The feed itself flags any such row (`ARENA_FORECAST_AFTER_START`), and forward criteria should count only rows without that flag.
- **Model-relative, not price-relative.** No SOG price history exists for 90%+ legs, so nothing here says whether a market already prices any of this.
- **Mixed shot definitions.** Goalie-charged shots for games through Dec 22, box team totals for Dec 26. The grader uses box skater SOG; CLA-112 found ESPN and the league box disagree on a skater's SOG in 1.39% of skater-games, and Dabble's grading feed is not recorded here.
- **Prior seasons keep their neutral-site games** in the home samples, because those files have no venue field.
- **The flag was found by looking.** CLA-151 examined about twenty cells; this brief added six robustness cuts. A pooled z near −3 should be read with that in mind.
- **Forecast rows include players who do not dress** (96 of 491 on Dec 26). The grader marks them `DNP` and they are excluded from hit rates, as the forecast is conditional on ice time.
- **Sign steadiness is a blunt diagnostic.** Florida's 2026-27 effect changed sign after a single game on Dec 26.

## 13. Files

All under `research/claude_architect/reports/CLA-241_scripts/` (see its `README.md` for commands):

| File | Content |
|---|---|
| `stage1_games.jq`, `stage2_state.jq`, `stage3_shadow.jq`, `stage4_postmortem.jq` | The four programs, one line each; these ran |
| `arena_sog_shadow.py`, `test_arena_sog_shadow.py` | Python port and tests; **not executed** |
| `g241.jsonl` | 3,235 games, 2024-25 to Dec 26, 2026 |
| `neutral_sites.json` | Six neutral-site game ids of 2026-27 |
| `state241_20261223.jsonl`, `state241_20261226.jsonl`, `state241_20261227.jsonl` | Rink state at three cutoffs |
| `shadow_nhl03_20261227.jsonl` | Tonight's feed, 323 rows |
| `shadow_nhl03_20261226.jsonl`, `postmortem_nhl03_20261226.jsonl` | Dec 26 feed (491 rows) and its graded post-mortem |
| `shadow_nhl03_20261228_prelim.jsonl` | Dec 28 feed on the Dec 27 state (309 rows, 46 flagged stale); a demonstration, to be regenerated |
| `res_parity_49slates.json`, `res_flag_walkforward.json`, `res_flag_robustness.json`, `res_host_vs_own_rink.json`, `res_fwd_dec26.json`, `res_pregame_only.json` | Outputs behind sections 8.2 and 9 |
| `forecast_gen_times.jsonl`, `game_start_times.jsonl` | Forecast file stamps (52 slates) and start times (600 games) used in section 9.7 |
| `an_*.jq` | The analysis programs that produced the `res_*.json` files |
| `tests/` | Fixtures (`fixture_*`), jq goldens (`expected_*`) and cutoff files |
