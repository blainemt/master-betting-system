# CLA-252 — Implementation Prototype: Tempo Suppression and Pace Control (NCAAB-04)

Claude Architect, Worker 5 · written 2026-12-27 (07:37–08:25 PT) · research only: nothing placed, no production file touched, no database opened

## 1. Summary

**What was built.** A four-stage pipeline that turns the raw ESPN college basketball summaries on disk into a daily shadow file for catalog entry NCAAB-04. It computes every tempo, suppression and pace-control feature strictly from games on earlier dates, emits one row per game for the parlay builder, the Dabble 16-leg builder and the pre-bet audit, and grades those rows after the games finish.

**What it does to a bet today: nothing.** The validation brief (CLA-162) rejected tempo suppression and pace control as inputs to leg selection or calibration, and this prototype's own backtest agrees. The feed therefore carries a probability adjustment of zero for every consumer. Its one active output is a logged-only veto flag on a narrow class of Kalshi game-total legs, which CLA-162 sent to a forward test. The prototype exists so that test can run from Dec 28 with frozen definitions.

**What ran.** Python is refused in this runner. All four stages ran as inline `jq` programs and produced every number in this report. A Python port (691 lines) and 26 unit tests are saved beside it; they have **not been executed**. The tests assert equality with the `jq` outputs.

| Item | Result |
|---|---|
| Games processed | 2,757 final games (Nov 1–Dec 23, 2026); 2,234 between two Division I teams; 2,224 have full play-by-play and box counts and enter the team state |
| Match with the validation brief's table | Flag input identical on all 2,224 shared games; flag agrees on 2,224 of 2,224 |
| Leak check | State rebuilt from games before Dec 22 reproduces that date's walk-forward features to six decimals on 75 of 75 games |
| Walk-forward, flagged against unflagged games, YES Over at 20 points below the close | 85.1% (362 games) against 90.8% (621); z −2.3; lower in 4 of 4 folds |
| Same, as a probability | Brier 0.10007 against 0.10035 for the pooled rate (change −0.00028, z −0.7): no measurable gain |
| Real Kalshi legs, the forward-test leg definition (Dec 3–23) | Flagged 83.8% at a 90.5¢ ask (228 legs); unflagged 89.8% at 90.4¢ (383); difference −6.0 points, z −1.9 |
| Tempo, suppression and pace-control fields | Informational only; no effect on any 90%+ leg class (CLA-162) |
| First forward slate (Dec 28) | 11 lined Division I games, 6 flagged; shadow rows written |

**Caveat on the evidence.** The backtests here use the same November and December games as CLA-162. They show the prototype reproduces that brief; they are not a second confirmation of the flag. The first independent evidence will be the Dec 28 slate onward.

**Recommendation.** Run the shadow feed daily, change no production behaviour, and judge the flag only by the pre-registered test in section 12.

## 2. Scope

The catalog entry (`research/discovery/niche_micro_stats_catalog.md:89`) reads: compare raw and adjusted tempo and estimate how much the opponent suppresses possessions, especially against fast teams, with steal and non-steal turnover rates as supporting columns. Its suggested uses are protected YES floors, a blow-up veto and Dabble prop edge.

CLA-162 tested those uses and found:

- Defensive suppression is real but additive, and already inside the closing total and the market-implied team total.
- No tempo or pace-control feature improves any tail-total, spread, moneyline or player leg at 90%+, in college basketball or in the NBA, NFL or college football.
- One turnover column showed a lead: games where both offences are expected to be stripped often finished under the total.

This prototype implements all of the entry's features so the audit can display them, and implements the one lead as a shadow flag. It covers college basketball only. For the other five core sports there is nothing to emit: NBA, NFL and college football pace were measured as priced, NHL shot volume was already rejected by earlier briefs, and MLB has no possession clock.

Terms used below:

- **Close**: the DraftKings closing total stored in the ESPN summary.
- **YES Over − k**: a YES leg on "total over (close minus k points)". It hits when the game finishes no more than k points under the close.
- **Expected steal rate**: the flag's input, defined in section 4.2.
- **Flagged game**: both teams have four or more earlier games and the expected steal rate is at or above 0.10333.
- **In-scope leg**: a YES Over leg whose threshold sits 15.0 to 24.5 points below the close.
- **z**: an estimate divided by its standard error, clustered by date.

## 3. Data, runner limits and leak control

| Use | File | Rows |
|---|---|---:|
| Raw games, box scores, play-by-play, DraftKings open and close | `data/cbb/summaries/*.json` | 2,757 |
| Forward slate and current lines | `data/cbb/scoreboard_20261228.json` | 36 games, 11 lined |
| Real Kalshi total legs with last pre-tip ask, mid and calibrated probability | `CLA-119_scripts/kal_tot2.jsonl` | 6,137 (Dec 3–23) |
| Parity reference | `CLA-162_scripts/ts_feat.jsonl` | 2,224 games |

**Runner limits.** `python3`, `duckdb` and `jq -f` were each refused when tried. Every program ran as a single-line inline `jq` call. The saved `.jq` files are copies of those program bodies; they could not be re-run from file.

**No new games since the validation brief.** The summaries folder ends on Dec 23. The Dec 24–26 scoreboards are empty and Dec 27 holds four unlined games against non-Division I opponents. No Kalshi college total legs dated after Dec 23 exist in `data/real_kalshi_combos.jsonl` or the forward tracker. A forward holdout is therefore not yet possible.

**Leak control.** Three mechanisms, each tested:

1. Stage B writes a date's features before that date's games are appended to the team state. A unit test changes every result on the last fixture date and asserts that date's features do not move.
2. The paid KenPom file is not read. It is a single snapshot dated Dec 26; CLA-119 measured a spurious 0.49 correlation when it is joined to earlier games. The rebuilt columns match it at 0.996 or better (CLA-162, section 3.2).
3. Stage C refuses to flag a game whose date is earlier than the state's date (`leak_guard: "state_newer_than_slate"`).

## 4. The prototype

### 4.1 Stages

| Stage | Input | Output | Run time |
|---|---|---|---|
| A. Game rows | ESPN summaries | One row per final game: teams, Division I marks, score, periods, DraftKings open and close, box counts, play-by-play possession counts | About 2 minutes for the season |
| B. As-of features | Stage A rows | One feature row per Division I game, and one team-state object valid for the next date | About 1 minute |
| C. Shadow rows | State, slate, optional Kalshi legs, optional config | One row per slate game (section 10) | Seconds |
| D. Post-mortem | Shadow rows, final scores | The same rows with results, miss tags and counts | Seconds |

Programs: `CLA-252_scripts/stage_a_games.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq`. Python port: `tempo_suppression.py` with functions `extract_game`, `build_asof`, `emit_shadow`, `grade` and a command line (`extract`, `asof`, `shadow`, `grade`).

### 4.2 Feature definitions

All are computed from games on earlier Eastern dates only.

**From play-by-play (stage A).** Plays are reduced to shots, free throws, turnovers, rebounds and steals. A possession ends when the other team records the next such play or the period ends. Its length is the time from its start (the defensive rebound, the steal, the previous possession's last play, or the period start) to its last play. Only lengths of 0 to 60 seconds are timed. ESPN lists a steal before the turnover it caused; the two are swapped so the steal opens the stealing team's possession.

**Per team, as of a date:**

| Field | Definition | Shrinkage |
|---|---|---|
| Tempo effect `T` | Possessions per 40 minutes above the league mean, net of opponents. Possessions = FGA − ORB + TOV + 0.475 × FTA, averaged over both teams | 2.5 games |
| Offensive possession-length effect `O` | Seconds this offence adds to a possession against an average defence | 3 games |
| Defensive possession-length effect `D` (suppression) | Seconds this defence adds to an average opponent's possession | 3 games |
| Pace-control slope `c` | Slope of the team's past pace surprises on its tempo gap to the opponent; positive means games drift toward its own pace | Ridge 20 |
| Steals forced, steals allowed | Steals per opponent possession; steals suffered per own possession | 700 possessions of league rate |
| Non-steal turnovers forced, allowed | Same construction | 700 possessions |
| Raw minus adjusted tempo | Mean raw pace minus (league mean + `T`) | none |

`T`, `O` and `D` are solved jointly for all teams by Gauss-Seidel sweeps until the largest change is below 1e-9. CLA-162 used four sweeps per date; solving to convergence makes the state for a date independent of how the history was batched, which the leak check in section 5 relies on. It took 21 sweeps on average and 36 at most.

**Per game:**

| Shadow field | Definition |
|---|---|
| `exp_pace` | League pace + `T_home` + `T_away` |
| `exp_apl_home`, `exp_apl_away` | League possession length + own `O` + opponent `D` |
| `def_suppression_sum` | `D_home + D_away` |
| `pace_control_term` | `(c_home − c_away) × (T_home − T_away) / 2` |
| `exp_steal_rate` | `(forced_home + allowed_away + forced_away + allowed_home) / 2 − league steal rate` |
| `exp_nonsteal_tov_rate` | Same for non-steal turnovers |
| `steal_under_flag` | Both teams have 4+ earlier games and `exp_steal_rate ≥ 0.10333` |

### 4.3 Thresholds

All are carried from CLA-162 unchanged, held in one config object and overridable by a `cfg` input row.

| Item | Value | Source |
|---|---|---|
| Minimum earlier games, each team | 4 | CLA-162 feature-set rule |
| Expected steal rate cut | 0.10333 | 67th percentile of games before Dec 3 (CLA-162) |
| In-scope distance below the close | 15.0 inclusive to 25.0 exclusive | No effect measured at 25+ |
| Side | YES Over only | The NO side did not hold |
| Tight quote | Ask minus bid under 5¢ | Wide quotes overstate hit rates (CLA-125) |
| Shadow haircut on a vetoed leg's mid | 3.3 points | Fitted on Dec 3–13 by CLA-162 |
| State marked stale | Older than 7 days | Operational |

### 4.4 Pseudocode

```
STAGE B (walk-forward by Eastern date)
state: per team, a log of earlier games; league running sums; effects T, O, D
for each date in order:
    league means from the state (defaults 16.5 s, 0.095, 0.08, 68.5 before any game)
    sweep until max change < 1e-9:
        O[i] = sum(own_len − mean − D[opp]) / (n_i + 3)
        D[i] = sum(opp_len − mean − O[opp]) / (n_i + 3)
        T[i] = sum(pace − mean_pace − T[opp]) / (n_i + 2.5)
    for each Division I game on the date: write the feature row
    then append the date's games (both Division I, play-by-play present) to the logs

STAGE C (per slate game)
features_ok = both teams in the state with 4+ games, and slate date >= state date
flag        = features_ok and exp_steal_rate >= 0.10333
for each Kalshi leg on the game:
    dist       = close − threshold
    in_scope   = side is YES and 15 <= dist < 25
    would_veto = flag and in_scope
    p_shadow   = mid − 0.033 if would_veto else mid        # logged, never used for sizing
mark at most one forward_test_leg: in scope, tight quote, nearest to 20 below the close

STAGE D
hit = total > threshold (YES) or total < threshold (NO); tag each miss; count vetoed and kept legs
```

### 4.5 Daily run order

1. Morning: stage A on new summaries, then stage B, giving `state252_asof_<date>.json`.
2. At each pre-game quote pull: build the slate from the scoreboard file, attach Kalshi total legs from the tracker, run stage C.
3. Next morning: stage D against the finals.

## 5. Verification

| Check | Sample | Result |
|---|---|---|
| Stage A inputs against CLA-162's table | 2,224 shared games | Possession length, steals, turnovers, pace and date: zero differences |
| Expected steal rate and non-steal turnover rate | 2,224 | Identical |
| Flag | 2,224 | 516 flagged in both; no disagreement |
| `O`, `D` | 2,224 | Largest difference 0.0014 s; correlation above 0.9999999 |
| Tempo effect, expected pace, pace-control term | 2,224 | Correlation 0.9995, 0.9997, 0.9995; largest tempo difference 1.3 possessions |
| Leak check: state from games before Dec 22, through stage C, against the walk-forward rows for Dec 22 | 75 games | Largest difference 5e-7 (the six-decimal rounding); flags and prior-game counts identical |
| Stage D results against the source table's results | 751 legs | 751 agree |
| Hand derivation of a 17-play fixture | 1 game | Home: 4 possessions, 83 s over 3 timed. Away: 4 possessions, 92 s over 4, one begun by a steal. Matches |

The tempo fields differ slightly from CLA-162 because that brief took them from an earlier table built with a fixed number of sweeps. None of them feeds the flag.

Play-by-play steals equal the box-score steals on 2,122 of 2,224 home sides (95.4%). The flag uses the play-by-play count, as CLA-162 did.

## 6. Backtest on the prototype's output

### 6.1 Design

- **Feature set:** 1,421 lined Division I games (Nov 15–Dec 23) where both teams had four or more earlier games; 491 in November, 930 in December.
- **Folds:** test weeks start Nov 29, Dec 6, Dec 13 and Dec 20. Training is every earlier feature-set game (438, 760, 1,009, 1,256). Test games: 322, 249, 247, 165, 983 in total.
- **Walk-forward flag:** a test game is flagged when its expected steal rate is at or above the 67th percentile of the training games (0.10350, 0.10327, 0.10353, 0.10398). 362 test games flagged.
- **Probabilities compared:** the pooled training hit rate of a rung, against the training hit rate of the game's own flag group.

### 6.2 Hit rate, Brier score and sample sizes

| Rung | Flagged hit (362) | Unflagged hit (621) | Difference | z | Folds with flagged lower | Brier, pooled | Brier, by flag group | Change (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| YES Over − 10 | 66.6% | 74.9% | −8.3 | −2.5 | 4 of 4 | 0.20270 | 0.20344 | +0.00074 (1.2) |
| YES Over − 15 | 77.9% | 83.1% | −5.2 | −1.7 | 4 of 4 | 0.15295 | 0.15267 | −0.00027 (−0.7) |
| YES Over − 20 | 85.1% | 90.8% | −5.7 | −2.3 | 4 of 4 | 0.10035 | 0.10007 | −0.00028 (−0.7) |
| YES Over − 25 | 93.4% | 94.0% | −0.7 | −0.4 | 2 of 4 | 0.05827 | 0.05842 | +0.00014 (1.8) |
| NO Over + 15 | 86.5% | 81.6% | +4.8 | 2.0 | 0 of 4 | 0.13905 | 0.13929 | +0.00024 (1.0) |
| NO Over + 20 | 89.8% | 89.7% | +0.1 | 0.0 | 1 of 4 | 0.09313 | 0.09355 | +0.00042 (1.5) |
| NO Over + 25 | 95.0% | 92.8% | +2.3 | 1.9 | 1 of 4 | 0.06030 | 0.06070 | +0.00040 (2.5) |

The hit-rate columns reproduce CLA-162's section 7.3 (85.1% against 90.8% at 20 points, z −2.3). The Brier columns say the same thing that brief said: as a probability, the flag earns nothing measurable. At 10 points the flag-group probability is worse than the pooled rate even though flagged games hit less in every fold, because the earliest training fold carried the opposite sign.

### 6.3 Calibration

Predicted against observed hit rate on the 983 test games.

| Rung | Group | Pooled rate predicted | Flag-group rate predicted | Observed |
|---|---|---:|---:|---:|
| YES Over − 15 | Flagged | 82.1% | 81.1% | 77.9% |
| YES Over − 15 | Unflagged | 82.2% | 82.6% | 83.1% |
| YES Over − 20 | Flagged | 89.5% | 87.9% | 85.1% |
| YES Over − 20 | Unflagged | 89.6% | 90.3% | 90.8% |
| YES Over − 25 | Flagged | 94.1% | 94.3% | 93.4% |
| YES Over − 25 | Unflagged | 94.1% | 93.9% | 94.0% |

At 20 points the flag-group rate closes the flagged games' calibration gap from 4.4 points to 2.8 and the unflagged games' from 1.2 to 0.5. That is the right direction and too small to show in the Brier score.

### 6.4 Frozen cut, games after the cut was set

The production cut (0.10333) was set on games before Dec 3. On the 815 feature-set games from Dec 3 onward (317 flagged):

| Rung | Flagged | Unflagged | Difference | z |
|---|---:|---:|---:|---:|
| YES Over − 10 | 65.9% | 75.7% | −9.8 | −2.8 |
| YES Over − 15 | 78.2% | 83.1% | −4.9 | −1.4 |
| YES Over − 20 | 85.8% | 90.2% | −4.4 | −1.7 |
| YES Over − 25 | 93.7% | 93.4% | +0.3 | 0.2 |
| NO Over + 15 | 86.4% | 82.3% | +4.1 | 1.5 |
| NO Over + 25 | 95.3% | 92.8% | +2.5 | 1.9 |

### 6.5 By size of the spread

Weak teams give up steals, so flagged games lean toward mismatches. All 1,421 feature-set games, frozen cut, YES Over − 20:

| Closing spread | Games | Flagged | Flagged hit | Unflagged hit | Difference |
|---|---:|---:|---:|---:|---:|
| Under 7 | 705 | 218 (31%) | 88.5% | 92.0% | −3.5 |
| 7 to 14.5 | 353 | 128 (36%) | 82.8% | 88.0% | −5.2 |
| 15 or more | 363 | 170 (47%) | 87.6% | 89.6% | −2.0 |

The sign holds in each band. The gap is smallest in the largest-spread band, which is where most of the Dec 28 slate sits (section 9).

## 7. Real Kalshi legs

Legs are the last pre-tip quote per contract from CLA-119's table, Dec 3–23, joined to the prototype's features by ESPN game id (6,129 legs join).

### 7.1 Legs with an ask of 90¢ or more, one per game and side

| Side | Group | Legs | Hit | Mean ask | Mean mid | Hit minus ask (z) | Brier of the mid |
|---|---|---:|---:|---:|---:|---:|---:|
| YES Over | Flagged | 223 | 87.0% | 92.0¢ | 90.8¢ | −5.1 (−1.6) | 0.1143 |
| YES Over | Unflagged | 378 | 91.0% | 92.2¢ | 90.9¢ | −1.2 (−0.9) | 0.0824 |
| NO Over | Flagged | 212 | 92.0% | 91.8¢ | 90.4¢ | +0.2 (0.1) | 0.0738 |
| NO Over | Unflagged | 347 | 89.6% | 91.5¢ | 90.1¢ | −1.9 (−1.2) | 0.0929 |

Hit rates, asks and counts match CLA-162's section 7.4. The z on the first row is −1.6 here against −1.9 there; this report clusters by date throughout.

### 7.2 The forward-test leg definition

CLA-162 pre-registered one leg per game: the in-scope YES Over rung nearest 20 points below the close, with a quote under 5¢ wide. Stage C marks that leg (`forward_test_leg`). Its in-sample baseline:

| Window | Flagged: legs, hit, ask | Unflagged: legs, hit, ask | Difference (z) |
|---|---|---|---:|
| Dec 3–23 | 228, 83.8%, 90.5¢ | 383, 89.8%, 90.4¢ | −6.0 (−1.9) |
| Dec 3–13 | 144, 83.3%, 90.4¢ | 260, 88.8%, 90.6¢ | −5.5 (−1.4) |
| Dec 14–23 | 84, 84.5%, 90.7¢ | 123, 91.9%, 90.0¢ | −7.3 (−1.4) |

Flagged legs fell 6.8 points short of their ask (z −1.7); unflagged legs 0.6 points (z −0.4). Kalshi charged the same price for both groups.

Calibration by the leg's mid:

| Mid | Flagged: legs, hit, mean mid | Unflagged: legs, hit, mean mid |
|---|---|---|
| 75–85.5¢ | 19, 84.2%, 84.7¢ | 29, 93.1%, 83.8¢ |
| 86–89.5¢ | 93, 83.9%, 88.0¢ | 169, 87.0%, 87.9¢ |
| 90–93¢ | 113, 83.2%, 91.1¢ | 182, 91.8%, 91.1¢ |
| 93.5–94¢ | 3, 100%, 93.7¢ | 3, 100%, 93.7¢ |

### 7.3 Brier score of candidate probabilities

Dec 14–23 only (207 legs), so the 3.3-point haircut, fitted on Dec 3–13, is scored out of sample.

| Probability | Brier |
|---|---:|
| Ask | 0.09889 |
| Mid | 0.09901 |
| Mid, minus 3.3 points on flagged legs | 0.09807 |
| Production calibrated probability | 0.10323 |
| Lower of calibrated probability and mid | 0.10035 |
| Lower of the two, minus 3.3 points on flagged legs | 0.09966 |

The haircut improves the mid by 0.0009 on 207 legs, which is inside the noise. Two things follow. The stage C `p_shadow` field is built on the mid, since the lower-of-two rule scored worse than the mid on this leg class. And the haircut stays a logged field, not a calibration input.

## 8. End-to-end replay of one day

Dec 22 was replayed as a live day would run: state from games before Dec 22, the 75 Division I games as the slate, 751 real Kalshi legs attached, then stage D against the finals. This day is inside the sample above. It demonstrates the pipeline; it is not new evidence.

| Measure | Flagged games (23) | Unflagged games (52) |
|---|---:|---:|
| Mean final total minus close | −5.4 | −0.4 |
| Finished under the close | 65.2% | 50.0% |
| YES Over − 15 would have hit | 65.2% | 82.7% |
| YES Over − 20 would have hit | 69.6% | 88.5% |
| Forward-test legs: count, hit, mean ask | 22, 68.2%, 90.5¢ | 48, 87.5%, 90.1¢ |

Of the 181 in-scope legs, stage C would have vetoed 59; 16 of those missed (72.9% hit). The 122 it kept missed 10 times (91.8% hit). Stage D tagged 16 misses as flagged in-scope, 10 as unflagged in-scope and 92 as out of scope.

Dec 22 was an unusually bad day for flagged games. One day of 23 games says nothing about the flag's size.

## 9. First forward slate: Dec 28

State as of Dec 24 (2,224 games; four days old, with no Division I game played since). Lines are the DraftKings numbers in the scoreboard file at capture, not closes. No Kalshi college total quotes for Dec 28 are on disk, so the rows carry no legs yet.

Of 36 games, 25 involve a team outside the state (non-Division I opponents; unlined). The 11 lined games all have features.

| Game | Total | Home spread | Expected steal rate | Flag | Veto window for YES Over thresholds |
|---|---:|---:|---:|---|---|
| Jackson State at Ole Miss | 142.5 | −34.5 | 0.1316 | **Yes** | above 117.5, up to 127.5 |
| Miss. Valley State at Texas Tech | 135.5 | −36.5 | 0.1224 | **Yes** | above 110.5, up to 120.5 |
| UL Monroe at Oklahoma | 144.5 | −25.5 | 0.1150 | **Yes** | above 119.5, up to 129.5 |
| Washington State at LSU | 152.5 | −20.5 | 0.1098 | **Yes** | above 127.5, up to 137.5 |
| West Florida at Tarleton | 143.5 | −7.5 | 0.1084 | **Yes** | above 118.5, up to 128.5 |
| Stetson at Central Arkansas | 156.5 | −13.5 | 0.1050 | **Yes** | above 131.5, up to 141.5 |
| Incarnate Word at Arizona | 150.5 | −36.5 | 0.1028 | No | |
| Gardner-Webb at Kentucky | 147.5 | −30.5 | 0.1011 | No | |
| Cornell at Washington | 159.5 | −13.5 | 0.1000 | No | |
| Charleston Southern at Old Dominion | 144.5 | −13.5 | 0.0993 | No | |
| Campbell at Mississippi State | 153.5 | −16.5 | 0.0968 | No | |

Team names are read from ESPN abbreviations. Six of 11 flag, above the usual third, because the slate is mismatches: seven of the 11 spreads are 15 or more, the band where the in-sample gap was smallest (section 6.5). These rows are logged only. They are the first entries of the forward test.

## 10. Shadow-output schema

One JSON object per game per pre-game snapshot, schema `cla252.tempo_shadow.v1`. Files: `shadow_ncaab04_<date>.jsonl`. Nothing in production reads it back.

```json
{
  "schema": "cla252.tempo_shadow.v1", "catalog_id": "NCAAB-04", "sport": "ncaab",
  "state_asof_day": "2026-12-24", "state_asof_dayn": 20811, "state_games": 2224,
  "state_age_days": 4, "leak_guard": "ok", "stale_state": false,
  "event_id": "401921041", "tip_utc": "2026-12-29T00:00Z", "slate_dayn": 20815,
  "home_id": "145", "away_id": "2296", "home_ab": "MISS", "away_ab": "JKST", "neutral": false,
  "n_prior_home": 13, "n_prior_away": 13, "features_ok": true,
  "mu_tempo": 69.049102, "tempo_eff_home": -0.034782, "tempo_eff_away": 1.331642, "exp_pace": 70.345961,
  "apl_league": 16.417566, "apl_off_home": -0.811384, "apl_def_home": 1.029175,
  "apl_off_away": 0.499615, "apl_def_away": -1.225991,
  "exp_apl_home": 14.380191, "exp_apl_away": 17.946356, "def_suppression_sum": -0.196816,
  "pace_control_home": 0.123116, "pace_control_away": -0.318954, "pace_control_term": -0.302028,
  "raw_minus_adj_tempo_home": 1.050104, "raw_minus_adj_tempo_away": 1.107611,
  "stl_forced_home": 0.140367, "stl_allowed_home": 0.08733,
  "stl_forced_away": 0.12086, "stl_allowed_away": 0.116796,
  "exp_steal_rate": 0.131637, "exp_nonsteal_tov_rate": 0.081891,
  "steal_cut": 0.10333, "steal_under_flag": true,
  "close_total": 142.5, "open_total": 142.5, "home_spread": -34.5, "line_provider": "DraftKings",
  "veto_window": {"market": "KXNCAAMBTOTAL", "side": "yes", "thr_min_excl": 117.5, "thr_max_incl": 127.5},
  "action": "shadow_only",
  "consumers": {
    "parlay_builder": {"p_adjust": 0, "shadow_veto": true, "veto_reason": "NCAAB04_STEAL_UNDER",
                       "replacement_rule": "different_game_never_tighter_rung",
                       "applies_to_player_props": false},
    "dabble16": {"p_adjust": 0, "action": "none"},
    "prebet_audit": {"line": "NCAAB-04 MISS v JKST sx=0.131637 cut=0.10333 FLAG yes-over window (117.5,127.5]",
                     "legs_in_flagged_game": 0}
  },
  "legs": [
    {"ticker": "...", "side": "yes", "thr": 122.5, "dist_from_close": 20.0,
     "ask": 0.92, "bid": 0.90, "mid": 0.91, "width": 0.02, "tight_quote": true,
     "cal_p": 0.93, "quote_utc": "...",
     "in_scope": true, "would_veto": true, "veto_reason": "NCAAB04_STEAL_UNDER",
     "p_anchor": 0.91, "p_shadow": 0.877, "replacement_rule": "different_game",
     "placed": false, "forward_test_leg": true}
  ],
  "graded": {"final_total": null, "graded_utc": null}
}
```

The game-level fields are the real Dec 28 row for Jackson State at Ole Miss. The leg is illustrative, because no Kalshi quote for that game is on disk yet.

Stage D replaces `graded` with `final_total`, `resid_vs_close`, `finished_under`, `ref_yes_m15_hit`, `ref_yes_m20_hit`; adds `hit` and `miss_tag` to each leg; and adds a `postmortem` object (`vetoed`, `vetoed_missed`, `in_scope_kept`, `in_scope_kept_missed`, `test_leg`).

**How each consumer reads it.**

| Consumer | Reads | Does |
|---|---|---|
| Parlay builder | `consumers.parlay_builder`, `veto_window`, `legs[].would_veto` | Applies `p_adjust` (zero). In shadow, records whether a chosen leg sits in a veto window and which leg from a **different game** would replace it. Never moves to a tighter rung on the same game. Protected Picks stays on for every Kalshi parlay |
| Dabble 16-leg builder | `consumers.dabble16` | Nothing (`action: "none"`). The slip stays at exactly 16 legs |
| Pre-bet audit | `consumers.prebet_audit.line`, `legs_in_flagged_game`, `leak_guard`, `stale_state` | Prints one line per college total leg and the count of a ticket's legs that share a flagged game |
| Post-mortem | Stage D output | Tags every missed in-scope leg as flagged or unflagged |

`applies_to_player_props` is false on every row. The feed touches no player prop, so the rule that every YES player prop carries *PROT is unaffected.

## 11. Unit tests

`test_tempo_suppression.py` holds 26 tests in four classes. Expected outputs under `tests/` came from the `jq` stages. **The tests have not been run.**

| Class | Tests | Examples |
|---|---:|---|
| Stage A | 6 | Equality with the `jq` row; the hand-derived possession counts; the steal-before-turnover swap; blocks and substitutions ignored; a game that is not final returns nothing |
| Stage B | 7 | Equality with 19 `jq` feature rows and the state; a non-Division I game is dropped; a game without play-by-play is scored but never learned from; first-date games have no history; changing a date's results leaves that date's features unchanged; a truncated history reproduces the walk-forward features; shrinkage by hand (10 steals on 70 possessions gives 0.09935) |
| Stage C | 10 | Equality with the `jq` rows; a rung exactly 15 below is in scope and exactly 25 below is not; NO legs are never vetoed; an unflagged game never vetoes; the haircut sits on the mid and `p_adjust` is zero; a one-sided quote yields no probability; at most one forward-test leg per game; unknown teams and unlined games; the leak guard; the default cut is 0.10333; a replacement comes from another game and skips candidates at their exposure cap |
| Stage D | 3 | Equality with the `jq` rows; a 128-point final against a 146.5 close grades each rung and tags two flagged misses; an ungraded game stays null |

First step in any environment with Python: `python3 -m unittest test_tempo_suppression -v` from the scripts folder. One place where the port could differ from `jq` is the text of the audit line, which depends on how each language prints a number.

## 12. Promotion criteria

**The flag.** CLA-162's section 10.4 stands unchanged; this prototype supplies its leg marker and grader.

- Leg: one per game, `forward_test_leg` true.
- Window: games from Dec 28, 2026 until 400 flagged and 700 unflagged games are graded (late January 2027 at December's rate).
- Promote to a hard veto on in-scope legs only if all three hold:
  1. Flagged hit rate minus mean ask is −3.0 points or worse, z at or below −2.0.
  2. Flagged minus unflagged hit rate is −3.0 points or worse, z at or below −2.0.
  3. The flagged group is lower in at least four of the first six calendar weeks.
- Retire if, at 400 flagged games, the flagged-minus-unflagged difference is better than −1.5 points.
- Never use the flag to add NO Over legs.

**The haircut.** Promote `p_shadow` into calibration only if, on at least 600 forward-test legs, it lowers the Brier score of the mid by 0.001 or more with z at or below −2.0. Otherwise the flag, if it passes, acts as a veto and changes no probability.

**The pipeline, before any of the above counts.**

1. All 26 Python tests pass.
2. Python and `jq` agree on the full season: expected steal rate within 1e-6 and identical flags on all 2,234 rows.
3. Shadow rows exist for at least 95% of lined Division I games on each slate, with the state no more than two days old.
4. A second season of summaries, when readable, is run through stages A and B and the section 6.2 table is repeated on it.

**Tempo, suppression, pace control.** Rejected. They stay in the file for display and need no forward test.

## 13. Effect by parlay type

| Area | Effect |
|---|---|
| Protected star floors | None. Opponent suppression added nothing to college or NBA floors once the implied team total was in the baseline (CLA-162) |
| Right-tail breakouts | None. NBA ceilings showed a slope of 0.00 on opponent pace |
| Extreme tail-total and spread boosters | None at 25+ points from the close: 93.4% against 94.0% walk-forward. The flag's window stops at 24.5 |
| Dabble 16-leg accuracy | None; the feed emits `action: "none"` |
| Combo multiplier efficiency | If the flag is real, swapping a flagged in-scope leg for an unflagged one from another game costs no multiplier, since Kalshi prices both alike |
| Pre-bet audit | One new line per college total leg and a same-game flagged-leg count |
| Post-mortem | A miss tag on every in-scope leg |

A worked example of the combo row, as arithmetic on an unconfirmed gap. Forward-test legs hit 83.8% when flagged and 89.8% when not, at the same ask. Replacing one flagged leg multiplies a ticket's win chance by 0.898 / 0.838 = 1.07. A $2.00 ticket paying 6.0× with a 15% win chance has an expected return of $1.80; with the swap, $1.93. No stake is moved by this prototype.

## 14. Limits

- **No independent evidence yet.** Every backtest here shares its games with CLA-162. The reproduction is exact; it does not strengthen the case for the flag.
- **One season.** Nov 15–Dec 23, 2026. Earlier seasons are in parquet or gzip files this runner cannot read.
- **Multiple testing.** The flag was one of 27 residual tests in CLA-162 and is absent in November.
- **Python unexecuted.** The port and tests were written against `jq` outputs and never run. The saved `.jq` files could not be re-run from file either.
- **Replay legs lack tickers.** The Kalshi table used for the replay stores game id, side and threshold; tickers are synthetic keys and bids are rebuilt from mid and ask.
- **Forward lines are not closes.** The Dec 28 windows will shift if the totals move; stage C must be re-run at each quote pull.
- **Time zone.** Dates use a fixed UTC−5 offset, which is an hour off during daylight time (before Nov 1, after Mar 14).
- **Mismatch-heavy slates.** Late-December slates are dominated by large spreads, where the measured gap was smallest.
- **State freshness.** If summaries stop arriving, the state ages silently; `stale_state` turns true after seven days.

## 15. Files

All under `research/claude_architect/reports/CLA-252_scripts/`.

| File | Content |
|---|---|
| `README.md` | Commands, field notes, checks, traps |
| `stage_a_games.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq` | The four programs (single-line bodies, pasted inline to run) |
| `tempo_suppression.py`, `test_tempo_suppression.py` | Python port and 26 unit tests; not executed |
| `stage_a_games.jsonl` | 2,757 game rows |
| `stage_b_asof.jsonl` | 2,234 as-of feature rows |
| `state252_asof_2026-12-24.json`, `state252_asof_2026-12-22.json` | Team state for the forward slate and for the replay day |
| `slate_2026-12-28.jsonl`, `shadow_ncaab04_2026-12-28.jsonl` | Forward slate and its 36 shadow rows |
| `slate_2026-12-22.jsonl`, `legs_2026-12-22.jsonl`, `shadow_ncaab04_2026-12-22.jsonl`, `postmortem_ncaab04_2026-12-22.jsonl` | Replay day inputs, shadow rows and graded rows |
| `res_walkforward_flag.json`, `res_kalshi_legs.json` | Backtest results behind sections 6 and 7 |
| `tests/` | Fixtures and expected outputs for all four stages |
