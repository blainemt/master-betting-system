# CLA-257: Implementation prototype for barrel % and pull-air-ball % against park and wind (catalog item MLB-03)

Claude Architect, Worker 6. Written 2026-12-27 (Pacific). Research, specification and prototype only: no production code was edited, no bet or RFQ was placed, no SQLite database was opened, nothing was committed or pushed.

## Executive summary

**The prototype exists and its logic ran, but only as `jq`; the Python port beside it has not been executed.** `python3` is refused in this runner. The five stages (batted-ball counts, as-of batter rates, wind projection, shadow feed, leg annotation) were run as inline `jq` programs on the data that is readable here, and a Python port with 20 unit tests was written against those outputs. Someone with Python has to run the tests before the port is trusted.

**Nothing in this feed earns a change to any leg, probability or dollar.** The feed is log-only: every row carries `action: "none"`, `p_adjust: 0` and `stake_impact_usd: 0`. CLA-167 rejected this topic for promotion this morning; the new runs here agree.

What the new runs show, on 3,993 test games (2024 and 2025 through Aug 16), walk-forward against the CLA-121 market-only model:

| Question | Result |
|---|---|
| Does the prototype's wind stage reproduce the earlier study? | Yes. 6,352 games joined with 0 mismatches on signed wind, roof and speed; both stored baseline means reproduced to eight digits |
| YES Over floor legs with wind blowing in at 10+ mph | 552 legs on 184 games hit 92.75% against 94.61% predicted (z 1.2). Unflagged floors hit 94.71% against 94.13%. The shadow tilt improves Brier by 18 ± 13 millionths. Not significant; 2025 carries it |
| NO Over ceiling legs with wind blowing out at 10+ mph | 1,836 legs on 459 games hit 91.88% against 93.24% predicted (z 1.2), same sign both seasons. A linear tilt gives no Brier gain (0 ± 28) |
| Does wind toward the left-field or right-field side matter for totals? (the team-level trace of a pull-side effect) | No. The signed sideways component made ceiling predictions worse (+111 ± 47 millionths) with an unstable coefficient |
| One day of real batter-games (2025-07-04, 265 batters with 3+ plate appearances) | Batters with 4+ mph of wind toward their pull field homered in 5 of 52 games; batters with little wind in 26 of 148. Wrong direction, no information |

Two findings change the design rather than the verdict:

1. **Wind toward a batter's pull field is mostly the centre-field wind.** It equals 0.866 × (wind toward centre) ∓ 0.5 × (wind toward the right-field side). The batter model already holds the first term. The only new information is batting side × sideways wind, and it separates left- from right-handed batters in about half of the flagged games (§7.7).
2. **The pull-air flag is rarer than CLA-167 assumed.** Wind of 8+ mph toward a given hand's pull field occurs in 10.9% of open-air games, 9.0% of all games. With the top third of hitters that is about 780 flagged NO-home-run legs a season, not 1,300. The archived 2023–2026 seasons can detect a 1.5-point effect and cannot detect a 1.0-point one (§9.3).

**What is still missing before the feed can produce a real flag:** season-scale pitch-level Statcast with spray coordinates (one day is readable), a wind forecast with bearings, a park-orientation table (the prototype can fit one, §3.4), and a park home-run factor by batting side. MLB has no games until late March 2027, so no leg is affected today.

## 1. What ran and what did not

| Tag | Meaning |
|---|---|
| **[R]** | Run in this session with inline `jq` on real data from disk |
| **[W]** | As [R], and a chronological walk-forward: fitted on earlier seasons, scored on a later one |
| **[S]** | One day of pitch-level Statcast (2025-07-04, 15 games); descriptive only |
| **[F]** | Run with `jq` on a small synthetic fixture to produce golden values for the tests |
| **[N]** | Written, not executed |

| Piece | Status |
|---|---|
| Stage A, batter-game batted-ball counts | [R] on the one readable day: 324 rows, 797 batted balls, 85 barrels, 140 pulled air balls, 48 home runs. Equal to CLA-070's totals |
| Stage C, wind projections | [R] on 7,289 games, 2023–2025 |
| Stages B and D, as-of state and shadow feed | [R] for the 2025-07-05 slate from the 2025-07-04 state: 307 rows, 0 flags |
| Walk-forward scoreboard for the two total-leg flags and five wind tilts | [W] 15,972 ceiling legs and 11,979 floor legs |
| One-day batter-game replay | [S] |
| Azimuth fit, floor tilt, shrink formula | [F] golden values only |
| `mlb03_pull_air_wind.py` and its 20 tests | [N]. `python3 -c "print(1)"` returned "This command requires approval" |
| Forecast mode, park home-run factor term, post-mortem row | [N]; no input data on disk |
| Walk-forward test of the batter flags | Not possible here. No batter-game table beyond one day is readable |

Programs, golden values and the differences between the `jq` stages and the port are in `CLA-257_scripts/README.md`.

## 2. Scope and relation to CLA-167

CLA-167 validated the catalog entry and rejected it for promotion. It left an unexecuted Python sketch and one open test: pulled-air rate × wind toward the pull field on batter NO legs. This brief turns the sketch into staged logic that ran, fixes two things in the specification, and re-scores the total-leg flags through the new code path.

Changes against the CLA-167 specification:

- **Interaction terms are centred.** CLA-167 wrote `pull_air_b × w_pull`. That term repeats the plain wind effect for every batter. Here `x_pa_pull = (pull_air_b / league − 1) × w_pull / 10`, which is zero for an average hitter.
- **Wind is projected, not classed.** CLA-167's signed wind gives full speed to any "Out To" label. The prototype keeps that variable (`so_class`) for the two total-leg flags, because that is what was tested, and adds the projected components.
- **The park-orientation table is fitted, not looked up** (§3.4).
- **The flag is split in two** (`…_WIND_OUT`, `…_WIND_IN`) so the audit can see both tails.

Scope is MLB only, one of the six core sports. No other sport is touched.

## 3. Feature definitions

`shr(num, den; μ, m)` = (num + m·μ) / (den + m). Every sum uses dates strictly before the slate date.

### 3.1 Batted ball (from pitch-level Statcast rows with `type == "X"`)

| Name | Definition |
|---|---|
| spray angle | degrees(atan2(`hc_x` − 125.42, 198.27 − `hc_y`)); negative = left field |
| pulled | right-handed batter and spray < −15°, or left-handed batter and spray > +15° |
| air ball | `bb_type` is `fly_ball` or `line_drive` (pop-ups excluded) |
| barrel | `launch_speed_angle == 6` |
| pulled air ball | pulled and air ball, counted only when coordinates exist |

Stage A emits one row per game, batter and batting side: `pa`, `bbe`, `bbe_xy`, `brl`, `air`, `pull_air`, `hr`, `tb`. Switch hitters get one row per side.

### 3.2 As-of batter rates

| Name | Definition | Constant |
|---|---|---|
| `lg_barrel` | shr(Σ barrels, Σ batted balls; 0.085, 2,000) over all earlier rows | Seed 0.085 is an assumption |
| `lg_pull_air` (by side) | shr(Σ pulled air, Σ batted balls with coordinates; 0.168, 2,000) | Seed 0.168 is an assumption |
| `barrel_b` | shr(batter barrels, batter batted balls; `lg_barrel`, 100) | 100 from CLA-167 |
| `pull_air_b` | shr(pulled air, batted balls with coordinates on the side used; `lg_pull_air`, 120) | 120 from CLA-167 |
| side used | the side with more plate appearances in the state; switch hitters are flagged | – |
| `pull_air_cut` | 67th percentile of `pull_air_b` among batter-sides with 60+ batted balls, once 150 qualify; before that 1.15 × `lg_pull_air` | – |

The one real day gives 10.7% barrels and 17.6% pulled air per batted ball (18.8% left, 16.6% right). It was a heavy home-run day, so the seeds were not taken from it. All four constants (two seeds, two shrink weights) must be re-estimated from the restored table (§9.1, gate G3).

### 3.3 Wind

The wind's travel direction `t` is measured in degrees clockwise from the home-plate-to-centre-field line; negative means toward left field. Under a closed roof or dome every component is 0.

| Name | Definition |
|---|---|
| `w_cf` | speed × cos t (toward centre field) |
| `w_lat` | speed × sin t (toward the right-field side) |
| `w_pull_R` | speed × cos(t + 30°): along a line 30° left of centre, a right-handed batter's pull line |
| `w_pull_L` | speed × cos(t − 30°) |
| `so_class` | CLA-167 variable: +speed for any "Out To" label, −speed for any "In From" label, else 0 |

Identity: `w_pull_R = 0.866·w_cf − 0.5·w_lat` and `w_pull_L = 0.866·w_cf + 0.5·w_lat`.

Two input modes:

- **Label mode (grading only).** The Stats API first-pitch string is already field-relative. Out To CF, RF, LF map to t = 0°, +45°, −45°; L To R to +90°; R To L to −90°; In From LF, CF, RF to +135°, 180°, −135° (the label names where the wind comes from). This is an observation at first pitch, so it may grade a flag and may never make one.
- **Forecast mode (the only mode allowed pre-game).** t = wrap(wind-from bearing + 180° − park azimuth), where the azimuth is the compass bearing from home plate to centre field.

### 3.4 Park azimuth, fitted

No orientation table is on disk and I did not type one from memory. The prototype fits it: every past game that has both a meteorological wind bearing and a first-pitch label gives one estimate, azimuth = bearing + 180° − t(label). The park's value is the circular mean; the mean resultant length R measures agreement. A park passes with 30+ games at 5+ mph and R ≥ 0.85. Label rounding alone (±22.5°) gives R = 0.974, so 0.85 leaves room for forecast error. The label side exists for 7,289 games; the bearing side needs an archive weather pull that is not on disk (web access is withheld in this runner). [F] check: five synthetic games with estimates 37°, 37°, 60°, 20°, 0° return 30.85° and R 0.940.

### 3.5 Batter interaction terms and flags

| Name | Definition |
|---|---|
| `x_pa_pull` | (`pull_air_b` / `lg_pull_air` − 1) × `w_pull` / 10, with `w_pull` taken for the side used |
| `x_brl_cf` | (`barrel_b` / `lg_barrel` − 1) × `w_cf` / 10 |
| `x_brl_park` | (`barrel_b` / `lg_barrel` − 1) × log park home-run factor for the venue and side, prior seasons only. Null today: no such table is on disk |

| Flag | Applies to | Fires when | Shadow effect |
|---|---|---|---|
| `MLB03_PULLAIR_WIND_OUT` | NO home run; NO total bases 4+ | `pull_air_b` ≥ `pull_air_cut` and `w_pull` ≥ 8 mph, open air | Annotation. Untested |
| `MLB03_PULLAIR_WIND_IN` | same legs | `pull_air_b` ≥ `pull_air_cut` and `w_pull` ≤ −8 mph | Annotation. Untested |
| `MLB03_WIND_IN_FLOOR` | YES Over a rung 4.5+ runs under the closing total | `so_class` ≤ −10 | Shadow probability only: miss logit + 0.126 × min(mph in, 15) / 10 |
| `MLB03_WIND_OUT_CEIL` | NO Over a rung 6+ runs above the closing total | `so_class` ≥ 10 | Annotation, no tilt |

The 0.126 is the walk-forward coefficient fitted on 2023–2024 (§7.3). It replaces CLA-167's 0.16 and is not promoted.

## 4. Prototype walkthrough

| Stage | Input | Output | Real run |
|---|---|---|---|
| A `batter_game_counts` | Pitch rows (`CLA-070_scripts/sc_slim.jsonl`) | `bg_20250704.jsonl` | 324 rows, 307 batters, 15 games, 1,161 plate appearances |
| B `build_state` | Stage A rows, slate date | League rates, batter sums, tercile cut | State as of 2025-07-05: `lg_barrel` 0.0912, `lg_pull_air` 0.1676 (R) and 0.1710 (L); no cut yet (0 qualified hitters) |
| C `game_wind` | Wind speed plus label, or bearing plus azimuth | `gw.jsonl` | 7,289 games: roof 1,273, out 2,354, in 1,385, cross 1,931, calm/none/varies 346 |
| D `feed_rows` | State, slate games, team ids, wind rows | `shadow_mlb03_example_20250705.jsonl` | 307 batter rows on 15 games and 30 teams; 48 rows with `w_pull` ≥ 8 mph, 12 with ≤ −8; 0 flags |
| E `annotate_total_leg`, `annotate_batter_leg`, `postmortem_row` | A leg plus its feed row | One shadow row per leg | [N]; golden values [F] |

Zero flags on the example is the correct answer: after one day no hitter has more than a handful of batted balls, the shrunk rate cannot reach 1.15 × league (the largest index is 1.109), and every row carries `LOW_BBE_UNDER_40`. The example also uses the slate day's own first-pitch wind, which a pre-game feed would not have, so every row carries `WX_OBSERVED_NOT_FORECAST` and none may be scored.

Worked row (Target Field, 2025-07-04, 15 mph "Out To LF"): t = −45°, `w_cf` 10.607, `w_lat` −10.607, `w_pull_R` 14.489, `w_pull_L` 3.882. A right-handed pull hitter gets the full wind; a left-handed one gets a quarter of it. The class variable calls both "out, 15 mph".

Command line of the port (unexecuted):

```
python3 mlb03_pull_air_wind.py bg   --pitches <pitch rows.jsonl> --out bg.jsonl
python3 mlb03_pull_air_wind.py gw   --wx <wx.jsonl> --out gw.jsonl
python3 mlb03_pull_air_wind.py feed --bg bg.jsonl --gw gw.jsonl --games <games.jsonl> --date 2025-07-05 --out shadow.jsonl
```

## 5. Unit tests

`test_mlb03_pull_air_wind.py`, 20 tests, not executed. Each golden number came from a `jq` run.

| Class | Tests | What it pins |
|---|---:|---|
| `TestPure` | 8 | Spray angle and pull rule; `shr`; all eight labels round-trip; bearing-to-field conversion; projections (including the Target Field row); the 0.866 / 0.5 identity; roof beats a stale label; forecast mode equals label mode for the same wind |
| `TestAzimuthFit` | 2 | Golden fit (30.854°, R 0.940); the 30-game gate; "Varies" and sub-5-mph games dropped |
| `TestAsOf` | 4 | Rows dated on the slate day are excluded; changing them leaves the state byte-identical; feed row values and `LOW_BBE`; tercile cut on 150 synthetic hitters, with exactly the top 50 flagged under an out wind, the same 50 under an in wind and none under a roof |
| `TestLegs` | 3 | Floor tilt 0.05 → 0.057691 at 12 mph and 0.059780 at the 15 mph cap; no tilt at 9 mph or under a dome; ceiling flag carries no tilt and ignores a rung 5.0 above the close; `*PROT` required on YES batter legs; replacement rule; stale state gives UNVERIFIED |
| `TestStageAReal`, `TestStageCReal`, `TestFeedReal` | 3 | Row-for-row equality with `bg_20250704.jsonl`, `gw.jsonl` and the example feed; skipped if the inputs are absent |

## 6. Shadow-output schema (`cla257.mlb03.v1`)

One JSONL file per slate, `shadow_mlb03_<YYYYMMDD>.jsonl`, written before the first pitch. Three row types share a tail.

### 6.1 Common tail (every row)

| Key | Type | Value |
|---|---|---|
| `schema`, `row_type`, `sport` | string | `cla257.mlb03.v1`; `batter`, `total_leg` or `batter_leg`; `mlb` |
| `flags` | array | Flag names from §3.5 |
| `consumer` | object | §6.4 |
| `shadow_only`, `p_adjust`, `stake_impact_usd`, `action` | bool, number, number, string | Always `true`, `0`, `0`, `"none"` |

To add at wiring (not in the example file): `generated_at_utc`, `feature_version`.

### 6.2 Batter row

`slate_date`, `game_pk`, `first_pitch_utc`, `batter_id`, `team`, `is_home`, `stand_used`, `asof_max_game_date`, `n_bbe`, `n_bbe_xy_stand`, `barrel_b`, `pull_air_b`, `lg_barrel`, `lg_pull_air`, `pull_air_idx`, `barrel_idx`, `pull_air_cut`, `pull_air_cut_source`, `roof`, `wx_source`, `w_cf_mph`, `w_lat_mph`, `w_pull_mph`, `x_pa_pull`, `x_brl_cf`, `pf_hr_log`, `x_brl_park`, `audit{asof_ok, flags}`, `graded`.

Real example (largest `x_pa_pull` on the 2025-07-05 slate):

```json
{"schema":"cla257.mlb03.v1","row_type":"batter","sport":"mlb","slate_date":"2025-07-05",
 "game_pk":777229,"first_pitch_utc":"2025-07-05T18:20:00Z","batter_id":664023,"team":"CHC",
 "is_home":true,"stand_used":"L","asof_max_game_date":"2025-07-04","n_bbe":4,"n_bbe_xy_stand":4,
 "barrel_b":0.0877,"pull_air_b":0.1897,"lg_barrel":0.0912,"lg_pull_air":0.171,
 "pull_air_idx":1.1092,"barrel_idx":0.9615,"pull_air_cut":0.1966,
 "pull_air_cut_source":"fallback_1.15x_league","roof":false,
 "wx_source":"observed_first_pitch_label","w_cf_mph":14,"w_lat_mph":0,"w_pull_mph":12.124,
 "x_pa_pull":0.1324,"x_brl_cf":-0.0538,"pf_hr_log":null,"x_brl_park":null,"flags":[],
 "audit":{"asof_ok":true,"flags":["LOW_BBE_UNDER_40","WX_OBSERVED_NOT_FORECAST",
          "PARK_HR_FACTOR_MISSING","PULL_AIR_CUT_FALLBACK"]},
 "consumer":{"parlay_builder":{"use":"log_only","veto":false,"prot_required_on_yes":true,
                               "protected_picks_required":true},
             "dabble_16":{"use":"log_only","leg_count_required":16},
             "prebet_audit":{"use":"log_only","veto":false}},
 "shadow_only":true,"p_adjust":0,"stake_impact_usd":0,"action":"none","graded":null}
```

### 6.3 Leg rows

- **`total_leg`:** `leg_id`, `game_pk`, `side` (`YES_OVER` or `NO_OVER`), `rung`, `close_total`, `gap`, `roof`, `wx_source`, `wind_label`, `wind_speed_mph`, `so_class_mph`, `w_cf_mph`, `w_lat_mph`, `p_market_fail`, `p_shadow_fail`.
- **`batter_leg`:** `leg_id`, `game_pk`, `batter_id`, `market`, `rung`, `side`, `prot_required` (true on every YES leg), `protected_picks_required` (always true), `yes_floor_eligible` (always false: no MLB batter YES leg reaches 90%), `replacement_rule` (`DIFFERENT_PLAYER_NOT_TIGHTER_RUNG`), `pull_air_b`, `barrel_b`, `pull_air_idx`, `w_pull_mph`, `x_pa_pull`, `audit_status`, `audit_flags`.
- **Post-mortem (`cla257.mlb03.pm.v1`):** per graded batter row, the feed's `w_pull_mph` beside the observed one, realized `pa`, `bbe`, `pull_air`, `brl`, `hr`, `tb`, `no_hr_leg_hit`, and tags `HR_GAME_WITH_PULLED_AIR_BALL` and `WIND_FORECAST_MISS_5MPH`.

### 6.4 Audit flags

| Flag | Raised when | Audit status |
|---|---|---|
| `LOW_BBE_UNDER_40` | Fewer than 40 earlier batted balls | PASS (the shrinkage already handles it) |
| `SWITCH_HITTER_STAND_ASSUMED` | Both batting sides in the state | PASS |
| `WX_OBSERVED_NOT_FORECAST` | Wind came from the first-pitch label | PASS for logging; the row is barred from promotion scoring |
| `WX_MISSING` | No wind row for the game | UNVERIFIED |
| `PARK_HR_FACTOR_MISSING` | No park factor for venue and side | PASS |
| `PULL_AIR_CUT_FALLBACK` | Fewer than 150 qualified hitters | PASS |
| `asof_ok: false` | State holds a game dated on or after the slate | UNVERIFIED, and the row must not be scored later |

No flag maps to BLOCK. The feed never vetoes a leg.

### 6.5 How each reader uses it

| Reader | Join | Reads | May do |
|---|---|---|---|
| Kalshi parlay builder (`research/live_snipe/select_combo.py`, `tail_total_boosters.py`) | `game_pk`; `batter_id` for props | `flags`, `consumer.parlay_builder`, `p_shadow_fail` | Copy into the ticket's shadow log. No change to legs, probabilities or dollars. Protected Picks stays enabled; `*PROT` stays on every YES player prop. Neither file mentions MLB today (0 matches for `mlb` or `baseball` in either), so there is nothing to wire before the season |
| Dabble 16-leg builder (`research/dabble16_daily/`) | `batter_id` + `slate_date` | `pull_air_idx`, `barrel_idx`, `w_pull_mph`, `flags` | Copy beside each MLB batter leg. The slip stays exactly 16 legs; `leg_count_required: 16` is echoed so the builder can assert it |
| Pre-bet audit (`research/preflight/prebet_audit.py`) | `game_pk` | `audit.asof_ok`, `audit.flags`, `wx_source` | Record UNVERIFIED on `WX_MISSING` or a failed as-of check, PASS otherwise. Never BLOCK on this feed |
| Post-mortem | `game_pk` + `batter_id` | Whole row | `postmortem_row` |

Rung-cap rule, unchanged: if a safer ceiling rung is at its exposure cap, switch to a different player. The feed lists every batter in a game, so alternates are in the same file. It gives no reason to take a tighter rung.

## 7. Backtest

### 7.1 Design

- **Legs.** For every game, NO Over ceiling legs at offsets 6, 7, 8, 9 (bust when the total exceeds floor(close + k)) and YES Over floor legs at offsets 5, 6, 7 (miss when the total is at or under floor(close − k)). These are synthetic line-relative legs. No MLB Kalshi or Dabble leg exists on disk.
- **Baseline `M0`.** CLA-121's market-only model: rung, closing total, half-run close, six-book no-vig over price.
- **Folds.** Train 2023 → test 2024 (2,344 games); train 2023–2024 → test 2025 through Aug 16 (1,649 games). Features use the first-pitch wind label, so every wind result is an upper bound on what a forecast could deliver.
- **Scores.** Hit rate, predicted hit rate, Brier, and z of the excess failures clustered by date. Tilts are one-parameter: logit p = logit p_M0 + γ·x, with γ fitted on the training seasons and frozen.
- **Unit.** Three or four legs of one game move together. Game counts are given beside leg counts and should be read as the sample size.

### 7.2 Parity with the earlier studies [W]

| Check | Result |
|---|---|
| Games joined (`gw.jsonl` to CLA-121 `feat.jsonl`) | 6,352 |
| Mismatches on signed wind, roof, speed | 0, 0, 0 |
| Mean predicted bust, ceilings 2024 | 0.06652084 (stored: 0.06652084) |
| Mean predicted miss, floors 2024 | 0.06076423 (stored: 0.06076423) |
| Wind-in tilt on floors | −27 ± 29 millionths (CLA-167: −27 ± 29) |
| Overall hit rate | Ceilings 93.36%, floors 94.62% (CLA-167: the same) |

### 7.3 One-parameter wind tilts [W]

Brier change against `M0` in millionths; negative is better. ± is one date-clustered standard error.

| Feature (per 10 mph) | Ceilings: γ 2024 / 2025 | Ceilings: change | Floors: γ 2024 / 2025 | Floors: change (2024, 2025) |
|---|---|---:|---|---:|
| `so_class` (CLA-167 signed wind) | +0.082 / +0.071 | 0 ± 28 | −0.092 / −0.092 | −42 ± 26 (−21, −73) |
| Wind in only | −0.079 / −0.088 | +3 ± 14 | +0.153 / +0.169 | −27 ± 29 (+22, −97) |
| `w_cf` (projected, new) | +0.102 / +0.090 | −3 ± 28 | −0.104 / −0.127 | −50 ± 26 (−27, −83) |
| `w_lat` (sideways, new) | −0.235 / −0.062 | **+111 ± 47** | +0.156 / +0.067 | +29 ± 34 (+47, +4) |
| Floor flag tilt (in 10+ mph, capped at 15) | +0.072 / −0.027 | +5 ± 6 | +0.080 / +0.126 | −18 ± 13 (+4, −49) |

Reading:

- Nothing reaches two standard errors in the helpful direction. The best is the projected centre-field wind on floors (z −1.9, better in both seasons). It edges the class variable, which is the reason the feed carries `w_cf`.
- The sideways component, the only place a pull-side effect could show at team level without lineups, made ceilings worse and its coefficient fell by three quarters between folds. At the league mix of batting sides it should carry almost no weight (§7.7), and it does not.

### 7.4 Flag scoreboards [W]

**`MLB03_WIND_IN_FLOOR` on YES Over floors**

| Cell | Legs (games) | Hit rate | `M0` predicted | Shadow predicted | Brier `M0` → shadow | z of excess misses |
|---|---:|---:|---:|---:|---|---:|
| Flagged, both seasons | 552 (184) | 92.75% | 94.61% | 94.01% | 0.06508 → 0.06469 | 1.2 |
| Unflagged, both seasons | 11,427 (3,809) | 94.71% | 94.13% | 94.13% | 0.04873 → 0.04873 | −1.8 |
| Flagged 2024 | 306 (102) | 94.77% | 94.17% | 93.64% | 0.04780 → 0.04788 | −0.3 |
| Unflagged 2024 | 6,726 (2,242) | 95.36% | 93.91% | 93.91% | 0.04304 | −3.7 |
| Flagged 2025 | 246 (82) | 90.24% | 95.17% | 94.46% | 0.08657 → 0.08559 | 1.9 |
| Unflagged 2025 | 4,701 (1,567) | 93.77% | 94.45% | 94.45% | 0.05685 | 1.3 |

`M0` ran 1.4 points too pessimistic on floors in 2024 and 0.9 too optimistic in 2025, so the fair comparison is flagged against unflagged within a season: flagged floors missed 0.85 point more than unflagged ones in 2024 and 4.25 points more in 2025, 2.44 pooled. On 184 games that is about 1.2 standard errors. Across all 11,979 floor legs the shadow probability scores 0.04947 against 0.04948. The tilt was slightly harmful in 2024 and helpful in 2025.

**`MLB03_WIND_OUT_CEIL` on NO Over ceilings (annotation, no tilt)**

| Cell | Legs (games) | Hit rate | `M0` predicted | Brier | z of excess busts |
|---|---:|---:|---:|---:|---:|
| Flagged, both seasons | 1,836 (459) | 91.88% | 93.24% | 0.07333 | 1.2 |
| Unflagged, both seasons | 14,136 (3,534) | 93.55% | 93.38% | 0.05967 | −0.4 |
| Flagged 2024 | 1,084 (271) | 91.79% | 93.24% | 0.07450 | 1.0 |
| Flagged 2025 | 752 (188) | 92.02% | 93.24% | 0.07163 | 0.7 |

Flagged ceilings hit 1.5 points less than unflagged ones relative to prediction, with the same sign in both seasons, and still short of two standard errors. A linear tilt on the same variable returns no Brier gain. This is CLA-167's result reproduced through the new code path, not new evidence.

### 7.5 Calibration of the baseline and the shadow probability [W]

Predicted against realized hit rate by predicted band, both test seasons.

| Predicted hit band | Ceilings: legs | Predicted | Realized | Floors: legs | Predicted (`M0` / shadow) | Realized |
|---|---:|---:|---:|---:|---:|---:|
| Under 90% | 2,342 | 87.88% | 88.64% | 1,845 | 87.03% / 86.98% | 87.75% |
| 90–93% | 3,958 | 91.70% | 91.54% | 2,094 | 91.83% / 91.79% | 91.50% |
| 93–95% | 3,851 | 94.09% | 93.69% | 1,977 | 93.86% / 93.82% | 94.99% |
| 95–97% | 4,750 | 95.98% | 96.11% | 2,348 | 96.01% / 95.98% | 96.42% |
| 97% and up | 1,071 | 97.38% | 97.01% | 3,715 | 98.00% / 97.99% | 98.44% |

Ceilings are within 0.8 point in every band. Floors run 0.4 to 1.1 points safer than predicted above 93%, which is the 2024 season offset. The shadow tilt moves no band by more than 0.05 point, so it cannot repair or damage calibration at this scale.

### 7.6 One day of real batter-games [S]

2025-07-04, batters with 3+ plate appearances, wind projected onto each batter's pull line from the first-pitch label.

| Wind toward the pull field | Batter-games | With a home run | NO home run hit rate | Pulled air / batted balls | Home runs |
|---|---:|---:|---:|---:|---:|
| 4+ mph toward | 52 | 5 | 90.4% | 28 / 145 | 6 |
| Under 4 mph either way | 148 | 26 | 82.4% | 73 / 421 | 32 |
| 4+ mph against | 29 | 3 | 89.7% | 20 / 87 | 3 |
| Roof closed | 36 | 5 | 86.1% | 15 / 108 | 6 |
| All | 265 | 39 | 85.3% | 136 / 761 | 47 |

At the flag's own 8 mph threshold there were 10 batter-games with wind toward the pull field (one homered) and none against. The 4 mph contrast points the wrong way (9.6% against 17.6%), is about 1.5 standard errors before allowing for 15 games, and says nothing either way. Its use is as a fixture: the replay runs end to end on real rows.

### 7.7 How often the flags can fire, and what handedness adds [R]

Over 6,016 open-air games (1,273 of 7,289 were under a roof or dome):

| Event | Share of open-air games |
|---|---:|
| 8+ mph toward a right-handed batter's pull field | 10.85% |
| 8+ mph toward a left-handed batter's pull field | 10.89% |
| 8+ mph toward exactly one side's pull field | 11.17% (5.57% right only, 5.60% left only) |
| 8+ mph toward both | 5.29% |
| 8+ mph against the pull field | 5.59% right, 4.14% left |
| CLA-167 class: out at 10+ mph / in at 10+ mph | 12.85% / 5.50% |

Two consequences.

- **Frequency.** A given batter meets the out-wind condition in 10.9% of open-air games, 9.0% of all games. With the top third of hitters that is 3.0% of batter legs. CLA-167 assumed 5%.
- **What is new.** In 51% of the games where a right-handed batter has 8+ mph toward his pull field, a left-handed batter in the same game does not (5.57 of 10.85). That half is the whole information content of "pull side" beyond a centre-field wind term. By the identity in §3.3, the specialist batter model needs two terms to capture it: batting side × signed `w_lat`, and `pull_air_b` × that. Its current `wind_cross` is unsigned (`asof_common.py:19`), so it cannot.

### 7.8 Tally

About 36 cells were scored (10 tilts, 12 flag rows, 10 calibration bins, 4 one-day cells). Cells at |z| ≥ 2: the sideways wind on ceilings (2.4, harmful), unflagged floors in 2024 (−3.7) and two floor calibration bands (−2.2, −2.1). The last three are the known 2024 offset of the floor baseline. No flag cell reaches 2.

## 8. What this means for each priority

| Priority | Finding | Effect on hit rate |
|---|---|---|
| Protected star floors (YES, `*PROT`) | No MLB batter YES leg reaches 90% (home run about 10%, 2+ total bases about 33%, per CLA-167). The feed sets `yes_floor_eligible: false` and echoes `prot_required` on every YES leg | None |
| Right-tail breakouts | No support for a "pull hitter, wind out" YES pick: the one-day replay points the wrong way and CLA-167 found the richer batter model worse on home runs | None; the flag is not offered on YES legs |
| NO ceilings on batter props | The flag exists and cannot fire until the Statcast table is restored. Untested | Unknown |
| Independent tail-total boosters | Wind-out ceilings hit 1.5 points under unflagged ones (z 1.2). Annotation only. The booster module has no MLB branch | None claimed |
| Dabble 16-leg accuracy | At 94.62% a leg, sixteen legs hit together 41.28% of the time. If the wind-in floor result were real, a slip holding one flagged floor would sit at 40.47%. That is the size of the question, not a result | At most +0.8 point of slip probability per flagged floor avoided, unproven |
| Combo multiplier efficiency | On a $100 floor leg bought at 94 cents, a 1.86-point lower hit rate is $1.98 of expected payout. Too small and too uncertain to move leg choice | Negligible |
| Pre-bet and post-mortem audit | This is where the feed earns its keep: wind source, as-of check and both tails are logged on every MLB leg at no cost | Diagnostic |

Stake guidance: **$0** behind every flag. If a flag is ever promoted to a veto, the replacement is a different game or player, never a tighter rung.

## 9. Promotion criteria

### 9.1 Gates for switching the shadow log on (no dollars at stake)

| Gate | Requirement |
|---|---|
| G0 | The 20 unit tests pass under Python, including the three real-data parity tests |
| G1 | Pitch-level Statcast for 2023–2026 restored with `hc_x`, `hc_y`, `stand`, `bb_type`, `launch_speed_angle`. Stage A league rates per season within 0.3 point of the published league barrel rate |
| G2 | Park azimuth fitted for every open-air park (30+ games, R ≥ 0.85). Forecast-derived label within one sector of the first-pitch label in at least 80% of games at 8+ mph |
| G3 | Seeds and shrink weights re-estimated from the restored table: weight m = μ(1 − μ)/σ² − 1, with σ² the between-hitter variance of the true rate. Report both constants and the change in `pull_air_cut` |
| G4 | Feed discipline over the first 14 slates: 100% of rows `asof_ok`, written before first pitch, `wx_source: forecast` |

### 9.2 Statistical gates for any use beyond logging

**Batter flags** (`MLB03_PULLAIR_WIND_OUT` / `_IN`), first on the restored 2023–2026 seasons, then forward:

- Baseline: the specialist projected-lineup model. Challenger: baseline plus batting side × signed `w_lat` and `x_pa_pull`. Two terms, no others.
- Folds: train through season T − 1, test T, for T = 2024, 2025, 2026.
- Primary cell, fixed now: NO home run legs rated 90%+ by the baseline with the out flag.
- Pass: flagged legs hit at least 1.5 points below the baseline's prediction, date-clustered z ≥ 3 pooled, same sign in at least two of three seasons, the in flag showing the opposite sign, and the challenger's Brier in the 90%+ NO zone no worse than the baseline in every season. Four tests in the family; apply Holm.
- Forward check before any live use: one month of 2027 rows against real Kalshi asks at quote width under 5 cents. Flagged NO legs must hit below their ask, not merely below the model.
- Fail: anything else. Then drop both terms and keep barrel rate where it already is, inside the base model.

**Total-leg flags.** Unchanged from CLA-167 §8.1: promote the wind-in floor flag only at 300+ flagged games on forecast-sourced rows, 1.5+ points of excess misses against unflagged floors of the same season, z ≥ 2.5, positive in two seasons and a Brier gain in both. Kill at 200 flagged games with an excess under 0.5 point. The wind-out ceiling flag has no promotion path.

### 9.3 Power and timeline

- About 26,000 NO home run legs a season sit in the 90%+ zone (CLA-167). At 3.0% flagged that is about 780 a season, fewer if pull hitters are under-represented in that zone.
- At a 6.35% home-run rate, z = 3 needs 2,379 flagged legs for a 1.5-point effect and 5,352 for a 1.0-point effect (CLA-167's arithmetic). That is 3.1 and 6.9 seasons.
- The four archived seasons give about 3,100 flagged legs: enough for 1.5 points, not for 1.0. A true effect under about 1.3 points will be reported as a fail, and that is the right outcome for a selector.
- Wind-in floors: about 100 flagged games a full season (102 in 2024, 82 in 2025 through Aug 16). The kill test is reachable after 2028; promotion is not reachable before 2029.

## 10. Verified, not verified, limits

**Verified in this session**

- Stage A totals against CLA-070; stage C against CLA-121's `wo` on 6,352 games; baseline means and the wind-in tilt against stored values.
- Reader paths exist; `select_combo.py` and `tail_total_boosters.py` contain no MLB reference.
- The specialist's `wind_out` and `wind_cross` definitions (`research/mlb_specialist/features/asof_common.py:18-19`).

**Not verified**

- The Python port and its tests: not executed. One wrong test expectation was caught by reading and fixed; others may remain.
- Forecast mode, the azimuth fit on real bearings, the park home-run factor term and the post-mortem row have no real input on disk.
- The seeds 0.085 and 0.168 and the shrink weights 100 and 120 are assumptions.
- No batter flag has ever fired on real data, and no batter flag has been scored.

**Limits**

- Legs are synthetic, scored against a model fitted on a six-book retail consensus. No Kalshi ask, fee or quote width.
- Wind is the first-pitch observation; a forecast will be noisier, and every wind effect here would shrink.
- Two test seasons; 2025 ends on Aug 16 in the closing-line cache.
- The example feed is built from one day of history and proves the plumbing, not the feature.
- The side used for a switch hitter is his more frequent side, not the side opposite the day's starter; pitcher hand is not in the game table used here.
- A sibling brief this morning (CLA-256) decoded real 2026 Kalshi strikeout legs from a snappy parquet. Those are pitcher legs. I found no batter-leg or batter-game table in a readable format; the season batter aggregates are zstd parquet and carry no spray fields (CLA-167 §0), and I did not attempt a byte-level decode of them.

## 11. Files

All under `research/claude_architect/reports/`.

| File | Content |
|---|---|
| `cla-257_implementation_prototype_barrel_and_pull_air_ball_vs_park_an.md` | This report |
| `CLA-257_scripts/README.md` | What ran, golden values, the six `jq` programs, port differences, traps |
| `CLA-257_scripts/mlb03_pull_air_wind.py` | Python port of the stages, leg annotators, azimuth fit, post-mortem (not executed) |
| `CLA-257_scripts/test_mlb03_pull_air_wind.py` | 20 unit tests (not executed) |
| `CLA-257_scripts/bg_20250704.jsonl` | Stage A output, 324 rows |
| `CLA-257_scripts/gw.jsonl` | Stage C output, 7,289 games |
| `CLA-257_scripts/wf257.jsonl` | Walk-forward scoreboard, 35 rows |
| `CLA-257_scripts/shadow_mlb03_example_20250705.jsonl` | Example shadow feed, 307 rows |
| `CLA-257_scripts/fixtures/golden_small.json` | Golden values for the tests |

Read, not modified: `research/discovery/niche_micro_stats_catalog.md`; the CLA-167 report and `CLA-167_scripts/wx.jsonl`; `CLA-070_scripts/sc_slim.jsonl` and `r_pull_air.json`; `CLA-063_scripts/games_pp.jsonl`; `CLA-121_scripts/feat.jsonl`, `wf_ceiling.json`, `wf_floor.json`; `research/mlb_specialist/features/*.py`.
