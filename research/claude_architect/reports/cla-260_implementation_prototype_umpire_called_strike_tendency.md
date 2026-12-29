# CLA-260 — Implementation prototype: umpire called-strike tendency (MLB)

**Author:** Claude Architect, Worker 5 · **Date:** 2026-12-27 · **Catalog item:** MLB-06 (`research/discovery/niche_micro_stats_catalog.md:102`)
**Status:** shadow prototype built and run. Nothing here changes a probability, a stake or a leg.
**Scope:** MLB only. The other five core sports have no plate umpire; their officiating briefs are CLA-238 and CLA-246.

---

## 1. Summary

**What was built.** A four-stage pipeline that turns pitch-level data into a plate-umpire called-strike index and attaches it to parlay legs as an inert shadow field:

| Stage | Input | Output |
|---|---|---|
| A | Statcast pitches + plate-umpire table | One row per game: borderline takes and called strikes, split by count class and side of the zone edge |
| B | Game rows in date order | Per game, the umpire's index *before* that game; a state row for the next slate |
| C | State + pregame assignments + clock (+ optional public seed table) | Shadow game rows, schema `cla260.mlb_ump_cs.game.v1` (53 keys) |
| D | Shadow game rows + leg requests | Shadow leg rows, schema `cla260.mlb_ump_cs.leg.v1` (47 keys) |

**What ran.** Every number in this report came from the jq programs saved in `CLA-260_scripts/`. Python is refused in this runner, so the Python port and its unit tests (written by a helper against the jq outputs) have never been executed. Section 2 says exactly which is which.

**What the real data show.**

1. **The feature computes correctly.** Stage A reproduces an earlier independent count on the one day of pitch data on disk: 2,267 takes, 723 called, 769 borderline takes, 314 called. Stage B recovers planted umpire tendencies on a two-season synthetic fixture in the right order and stays centred (mean index −0.008 called strikes per game against a spread of 1.44).
2. **A prior-only umpire term does not improve real 2026 Kalshi strikeout legs.** I replayed stage D over 16,868 real pre-game strikeout sides (2,375 games, 184 dates), using the frozen 2023–2025 umpire term from this morning's FBQ-822 study as the index. On the 15,638 usable sides the slope of (hit − mid) on the signed umpire z-score is **−0.27 points per SD (SE 0.68)**. The Kalshi mid scores a Brier of 0.239898; mid plus the umpire shift scores 0.239917.
3. **The test cannot see an effect of the expected size.** If the umpire shift were exactly right, the slope would be +0.28 points per SD. Detecting that at z = 2.5 needs about **36 seasons** of this panel. CLA-170 reached 35 seasons by a different route.
4. **As a Dabble selector it is a coin flip.** Picking the side the umpire favours on 7,128 two-sided contracts hit 49.99%. Picking the price favourite hit 58.12%.

**Verdict.** Ship the feed as shadow logging and a printed audit line. Do not use it as a gate, a veto, a leg selector, a rung chooser or a booster rule. This agrees with CLA-170, CLA-199 and CLA-216; the new evidence here is the leg-level replay and the selector test.

**The one new unlock.** FBQ-822 left four seasons of pitch-level takes on disk (`research/freebuff_runs/fbq822_work/takes_2023..2026.parquet`). Stages A and B can run on them wherever Python runs. Those tables lack the ball-strike count, so the count split needs a re-pull or a degraded two-cell mode (ticket T2).

---

## 2. What ran and what did not

| Item | Ran? | How |
|---|---|---|
| Stage A on real pitches (2025-07-04, 15 games) | Yes | jq, inline |
| Stage B on the synthetic fixture (720 games, 24 umpires, 2 seasons) | Yes | jq, inline |
| Stage B on the real day | Yes | jq; all 15 umpires unrated, as they must be with no history |
| Stage C on fixture assignments (13 rows, seven of the eight statuses; `UNRATED_REF` is not exercised) | Yes | jq |
| Stage C on the real day with the public seed table | Yes | jq; marked `BACKFILL_ONLY`, a format demonstration only |
| Stage D on fixture legs (12 rows) | Yes | jq |
| Stage D on 16,868 real 2026 Kalshi strikeout sides | Yes | jq |
| Leg-level backtest (hit rate, slope, Brier, log loss, calibration, selector) | Yes | jq, date-clustered errors |
| Python port `mlb_ump_called_strike.py` and `test_mlb_ump_called_strike.py` | **No** | Written against the jq outputs; never executed |
| Stage A/B on 2023–2026 pitch data | **No** | The tables are zstd parquet, unreadable here |
| Any database, production file, network call, bet or RFQ | No | None touched |

Source tags used below: **[X]** computed in this session; **[F822]** FBQ-822 output files; **[R170]**, **[R216]**, **[R95]** earlier Claude Architect reports; **[A]** an assumption or literature constant, not measured here.

---

## 3. Data and coverage

| Source | What it holds | Used for |
|---|---|---|
| `CLA-070_scripts/sc_slim.jsonl` | One day (2025-07-04) of pitch-level Statcast: location, zone top and bottom, count, description | Stage A, real |
| `CLA-095_scripts/ump_games_20250704.jsonl` | Plate umpire, start time and teams for the same 15 games | Stage A join |
| `CLA-199_scripts/um_bum_ncs.jsonl` | 88 umpires from the public Umpire Metrics career table (through 2026-09-27) with a net called-strikes-per-game estimate | Season-opening seed |
| `freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv` | 16,868 real pre-game Kalshi strikeout sides from 2026 (ask 35–70c, width ≤ 5c) with mid, ask, outcome, a baseline model and the same model with a prior-only umpire term | Real-leg replay |
| `freebuff_runs/fbq822_work/takes_2023..2026.parquet` | About 370,000 takes per season with location and edge distance | Not readable here (zstd); target of ticket T1 |

Three facts about the replay index that the reader should hold onto:

- **It is prior-only.** FBQ-822 built its umpire term for 2026 from 2023–2025 pitches (91 qualified umpires) and fitted the strikeout link on those seasons [F822 `fold_diagnostics.F3`]. Nothing from 2026 enters it.
- **It is a called-strike tendency, not an accuracy grade.** The term is FBQ-822's SELL chain: called strikes on close true balls, centred on the league each season. That is the catalog definition ("prior umpire called-strike rate on borderline pitches"). Its correlation with the older zone proxy is 0.958 [F822].
- **I recovered it from the export, not from the umpire table.** Per row, the log-odds difference between the model with and without the term gives the shift. Across the 2,375 games the shift has one sign for every row of a game (2,375 of 2,375) [X], so it is a clean per-game umpire quantity. Thirty-three games have a zero shift (umpire with no prior).

MLB is out of season. There is no live slate, and Kalshi has no MLB quotes in December. The earliest forward test is spring 2027.

---

## 4. Feature definitions

Terms: a **take** is a pitch the batter does not swing at. A **borderline take** is a take within 3 inches of the edge of the strike zone. **CSAE** is called strikes above expected. The **mid** is the midpoint of Kalshi's bid and ask.

### 4.1 Takes, band and count class (`stage_a_takes.jq`)

```
take        description in {called_strike, ball, blocked_ball}; location and zone fields present
dx          |plate_x| − 0.83 ft                 (half plate plus one ball radius)
dz          max(sz_bot − 0.121 − plate_z,  plate_z − sz_top − 0.121)
dist        max(dx, dz)                          feet; negative = inside the zone
band        "in"  if −0.25 ≤ dist ≤ 0            borderline, strike side
            "out" if  0 < dist ≤ 0.25            borderline, ball side
            otherwise not borderline
count class "s2" if strikes = 2;  else "b3" if balls = 3;  else "oth"
cell        count class × band                   six cells per game
```

Two strikes is tested before three balls, so a 3-2 pitch is `s2`. The split matters: on the real day the called-strike rate on the strike side of the edge was 58.7% with two strikes, 73.7% otherwise and 89.5% with three balls [X]. A league rate without count class mis-centres any umpire whose games had an unusual count mix.

### 4.2 League expectation, as of the date (`stage_b_rater.jq`)

```
rate(cell, d, S) = w × (season S−1 final rate) + (1 − w) × (season S rate over games before d)
w                = max(0, 1 − games_so_far_in_S / 150)      0 when there is no S−1 in the state
fallback         = fixed cell defaults, used only when neither season has the cell
```

The defaults are the 2025-07-04 cell rates. They matter only on the first date of the first season ever loaded.

### 4.3 Game residual

```
exp_g  = Σ_cells n_cell × rate(cell)
csae_g = borderline called strikes − exp_g
var_g  = Σ_cells n_cell × rate × (1 − rate)           binomial noise of the game
```

### 4.4 Umpire index

```
idx_u(d) = Σ csae over the umpire's plate games before d / (n_u + 30)
```

Units are called strikes above expected per plate game. The residual is centred game by game, so the index is centred by construction (the rule CLA-216 set after two other implementations drifted).

Why 30 games. Game noise is 7.73 called strikes² on the real day [X], and the public table's between-umpire spread is 0.97 per game [X], which alone would give a shrink of 8 games. But FBQ-822's year-to-year correlation of the same quantity is only 0.43 to 0.54 [F822]. An umpire works about 27 plate games a season, and 27 / (27 + 30) = 0.47. Thirty games reproduces the forward correlation; 8 would over-trust one season.

### 4.5 Standardisation, thirds and flags

```
reference set  umpires with n ≥ 20 and a plate game in the trailing 365 days, as of d
z              idx / SD(reference set)             null unless n ≥ 20 and the set has ≥ 20 umpires
rank_pct       share of the reference set below idx
third          low < 1/3 ≤ mid < 2/3 ≤ high
UMP_WIDE       z ≥ +1.2816   (top tenth, more called strikes)
UMP_TIGHT      z ≤ −1.2816
```

### 4.6 Season-opening seed (stage C)

An umpire with fewer than 20 games in the state can borrow from the public career table:

```
seed_n = min(public plate games, 60)
idx    = (Σ csae + seed_n × public net called strikes per game) / (n + seed_n + 30)
```

`idx_src` records which path was used (`state`, `state_plus_public_seed`, `public_seed`, `none`). If the seed snapshot is dated on or after the slate, the row carries `SEED_POSTDATES_GAME`. The public table runs through 2026-09-27, so it is a valid prior for 2027 and for nothing earlier.

### 4.7 Expected shifts (information only)

```
exp_k_shift_per_starter  = idx × 0.21 × 0.30
exp_bb_shift_per_starter = idx × (−0.20) × 0.30
exp_runs_shift_game      = idx × (−0.125)
```

0.21 strikeouts and −0.20 walks per ball turned into a strike are the count-leverage values measured on the real day [R95]. 0.30 is one starter's share of a game's takes [R170]. −0.125 runs per call is a literature constant [A]; CLA-216 measured a much smaller run effect.

### 4.8 Leg sign and role (`stage_d_shadow_legs.jq`)

| Market | Sign for YES / Over / More | Evidence tag |
|---|---|---|
| `pitcher_k`, `batter_k`, `pitcher_outs` | +1 | `unconfirmed_2026` (K), `untested` (others) |
| `pitcher_bb`, `batter_bb`, `pitcher_er` | −1 | `supported_2024_2026` (walks), `untested` (others) |
| `game_total`, `team_total` | −1 | `failed_mean_shift_check` |
| anything else | 0 | `no_mechanism` |

NO, Under and Less flip the sign. `signed_z = sign × ump_z`: positive means the umpire should make the leg safer. The evidence tags come from CLA-170 and CLA-216: only the walk response passed a multiple-testing correction; the strikeout slope was zero in 2026; totals fail the check that a mean shift must move the two tails in opposite directions.

Roles: `yes_floor` (YES, ask ≥ 0.90), `no_ceiling` (NO, ask ≥ 0.90), `right_tail_yes` (YES, ask ≤ 0.35), `mid_band`, `tail_total_no_over`, `tail_total_yes_over`, `total_over_floor`, `dabble_more`, `dabble_less`.

### 4.9 Statuses

| Status | Meaning | Usable before the bet |
|---|---|---|
| `RATED` | Assignment seen before first pitch, state fresh, index available | Yes |
| `NO_ASSIGNMENT` | No plate umpire known | No |
| `ROTATION_GUESS` | Umpire inferred from crew rotation, not posted | No |
| `LATE_ASSIGNMENT` | First seen at or after first pitch, or the build ran after first pitch | No |
| `STALE_STATE` | State is more than 3 days behind the slate in the same season | No |
| `UNRATED_FEW_GAMES` | Fewer than 20 games including any seed | No |
| `UNRATED_REF` | Reference set too small to standardise | No |
| `BACKFILL_ONLY` | Umpire taken from a final box score | No |

Every non-usable status sets the leg advisory to `NONE`. An MLB leg never fails because an umpire is missing.

---

## 5. Pipeline

`R` = `research/claude_architect/reports`, `S` = `R/CLA-260_scripts`. Each `<...>` is the body of the named `.jq` file pasted between single quotes (`jq -f` is refused in this runner).

```
A.  cat R/CLA-070_scripts/sc_slim.jsonl R/CLA-095_scripts/ump_games_20250704.jsonl \
      | jq -s -c '<stage_a_takes.jq>'            > S/games_20250704.jsonl
B.  jq -s -c '<stage_b_rater.jq>' S/games_20250704.jsonl          > S/asof_20250704.jsonl
    jq -s -c '<stage_b_rater.jq>' S/tests/fixture_b_games.jsonl   > S/tests/expected_b.jsonl
C.  cat S/asof_20250704.jsonl S/seed_public_2027.jsonl S/assign_20250704.jsonl S/clock_run.json \
      | jq -s -c '<stage_c_shadow_games.jq>'     > S/shadow_ump_games_demo_20250704.jsonl
X1. jq -R -s -c '<stage_x1_fbq822_adaptor.jq>' research/freebuff_runs/fbq822_reddit_bum_umpire_skill_mlb_preds.csv \
                                                 > S/replay2026_inputs.jsonl
D.  jq -s -c '<stage_d_shadow_legs.jq>' S/replay2026_inputs.jsonl > S/shadow_ump_legs_replay2026.jsonl
```

Daily order in production shadow mode: run A on yesterday's finals, append to the game table, run B over the whole table, run C on today's posted assignments, run D on the candidate legs. The grader later fills `bt_actual`, `bc_actual`, `csae_actual` on game rows and `outcome`, `actual` on leg rows.

X1 is the adaptor that let stage D run on real legs today. It emits game rows in the stage C schema with `idx_src = "fbq822_sell_chain_frozen_2023_2025"` and `mode = "shadow_replay"`. Its z-score and third use only games on earlier dates, with a 150-game warm-up (161 games before April 8 are `UNRATED_REF_WARMUP`).

---

## 6. Shadow-output schema and consumer contract

### 6.1 Game rows: `cla260.mlb_ump_cs.game.v1` (53 keys)

Proposed path `research/officiating/shadow/mlb_ump_games_YYYY-MM-DD.jsonl`, one line per game per build.

| Group | Fields |
|---|---|
| Identity | `kind`, `schema_version`, `feature_set`, `mode`, `generated_at_utc`, `sport`, `slate_date`, `game_key`, `game_pk`, `home`, `away`, `first_pitch_utc`, `season`, `regime` |
| Umpire | `hp_id`, `hp_name`, `hp_src`, `hp_first_seen_utc`, `hp_known_pregame` |
| State | `state_asof`, `state_age_days`, `idx_src`, `shrink_k_games`, `min_ump_games`, `league_border_rate_asof` |
| Index | `ump_n`, `ump_seed_n`, `ump_idx_cs_pg`, `ext_k_logodds_shift`, `ump_z`, `ump_rank_pct`, `ump_third`, `z_ref_n`, `z_ref_mu`, `z_ref_sd` |
| Expectation | `exp_k_shift_per_starter`, `exp_bb_shift_per_starter`, `exp_runs_shift_game` |
| Decision | `status`, `rated`, `usable_prebet`, `flags`, `audit_status` |
| Inert by contract | `promoted` (false), `weight` (0), `p_shift` (0), `stake_delta_usd` (0), `action` ("NONE"), `gate_effect` ("none") |
| Grader fills | `bt_actual`, `bc_actual`, `csae_actual`, `graded_utc` |

`regime` is `abs_challenge` from 2026 and `pre_abs` before. Statcast stores the final call after a challenge, so 2026 onward the umpire's own tendency is partly overwritten.

Real example from the format demonstration (2025-07-04; not a valid pre-game row, as its status and flag say):

```json
{"game_key":"MLB:777245","hp_name":"Bill Miller","hp_src":"final_backfill","idx_src":"state_plus_public_seed",
 "ump_n":1,"ump_seed_n":60,"ump_idx_cs_pg":1.283586,"ump_z":1.989158,"ump_third":"high","z_ref_n":85,
 "exp_k_shift_per_starter":0.080866,"exp_bb_shift_per_starter":-0.077015,"status":"BACKFILL_ONLY",
 "usable_prebet":false,"flags":["UMP_WIDE","SEED_POSTDATES_GAME"],"action":"NONE","stake_delta_usd":0}
```

### 6.2 Leg rows: `cla260.mlb_ump_cs.leg.v1` (47 keys)

| Group | Fields |
|---|---|
| Identity | `schema_version`, `feature_set`, `mode`, `generated_at_utc`, `leg_key`, `ticket_id`, `platform`, `sport`, `slate_date`, `game_key`, `game_pk`, `market`, `side`, `player`, `player_id`, `rung`, `ticker` |
| Rules | `prot_required` (true on every Kalshi YES player prop) |
| Umpire | `ump_status`, `ump_usable_prebet`, `ump_z`, `ump_third`, `ump_n`, `game_flags` |
| Leg feature | `mech_sign`, `sign_evidence`, `signed_z`, `role`, `advisory`, `ump_aligned_against` |
| Quote | `p_base`, `ask`, `bid`, `width`, `quote_ts` |
| Shadow probability | `coef` (0), `cand_logodds_shift`, `p_shadow` (equals `p_base`), `p_cand` (scoring only) |
| Inert by contract | `p_shift` (0), `stake_delta_usd` (0), `promoted` (false), `action` ("NONE"), `gate_effect` ("none") |
| Audit and grading | `audit_status`, `outcome`, `actual` |

`advisory` is `INFO_UMP_FAVOURS` when `signed_z ≥ 1.2816`, `INFO_UMP_AGAINST` when `signed_z ≤ −1.2816`, otherwise `NONE`. `p_cand` is what the probability would be if a supplied candidate shift were applied in full. It exists so the grader can score the candidate; no consumer may read it as a probability.

Real example from the 2026 replay:

```json
{"leg_key":"KXMLBKS-26JUN111410TEXKC-KCMWACHA52-5|yes","platform":"kalshi","market":"pitcher_k","side":"yes",
 "rung":5,"prot_required":true,"ump_status":"RATED","ump_z":0.867286,"ump_third":"high","mech_sign":1,
 "sign_evidence":"unconfirmed_2026","signed_z":0.867286,"role":"mid_band","advisory":"NONE","p_base":0.465,
 "ask":0.47,"coef":0,"cand_logodds_shift":0.009576,"p_shadow":0.465,"p_cand":0.467383,"p_shift":0,
 "stake_delta_usd":0,"action":"NONE","outcome":0}
```

### 6.3 Consumer contract

| Consumer | Reads | Must not |
|---|---|---|
| Parlay builder (Kalshi) | `advisory`, `signed_z`, `sign_evidence`, for the log line beside each MLB leg | Change a probability, a stake or a leg. Drop *PROT from a YES player prop. Protected Picks stays on |
| Dabble 16-leg builder | `advisory` on More and Less legs, for the slip log | Change the leg count from 16. Choose or swap a leg on this field |
| Pre-bet audit | `hp_name`, `hp_src`, `hp_known_pregame`, `ump_n`, `ump_z`, `ump_third`, `flags`, `state_age_days` | Fail a ticket. The line is printed, never a block |
| Post-mortem | `signed_z`, `ump_aligned_against`, `csae_actual` | Blame one loss on an umpire outside the rule in §10 |

Rules that hold in every state, including after any later promotion:

- **Fail-open.** A missing, late, guessed, unrated or stale umpire sets `advisory` to `NONE` and blocks nothing.
- **Replacement.** If a ceiling rung is at its exposure cap, the replacement is a different player. Never a tighter rung on the same player, and never a rung chosen by this field.
- **Dollars.** `stake_delta_usd` is $0 on every row.

Pre-bet audit line:

```
MLB <away>@<home>  HP: <name> (src=<posted|rotation|unknown>, n=<games>, seed=<n>)  cs idx <±x.xx>/game  z <±x.xx>  third <low|mid|high>  [<flags>]
```

---

## 7. Does the feature compute correctly?

### 7.1 Parity on the real day [X]

| Quantity | Stage A | CLA-070 `r_umpire.json` |
|---|---:|---:|
| Takes | 2,267 | 2,267 |
| Called strikes | 723 | 723 |
| Borderline takes | 769 | 769 |
| Borderline called strikes | 314 | 314 |

All 15 games joined to a plate umpire.

### 7.2 What one real day looks like [X]

| Cell | Takes | Called | Rate |
|---|---:|---:|---:|
| Two strikes, strike side | 46 | 27 | 58.7% |
| Two strikes, ball side | 76 | 4 | 5.3% |
| Three balls, strike side | 19 | 17 | 89.5% |
| Three balls, ball side | 13 | 3 | 23.1% |
| Other counts, strike side | 293 | 216 | 73.7% |
| Other counts, ball side | 322 | 47 | 14.6% |

- 51.3 borderline takes per game. Raw borderline called-strike rate by game ran from 26.9% to 52.8%.
- After the cell adjustment the game residuals have SD 2.97 called strikes against a binomial noise SD of 2.78. The chi-square is 16.6 on 15 games. One day cannot separate umpires from noise, which is why the index needs 20 games before it is shown.
- The cell rates here were estimated on the same 15 games, so this is a description, not a test.

### 7.3 Recovery on the synthetic fixture [X]

720 games, 24 umpires, 2 seasons, five planted tendencies from −0.08 to +0.08 in called-strike rate (−4.1 to +4.1 called strikes per game). With 30 games each and a shrink of 30, the expected index is half the planted value.

| Planted (called strikes per game) | Expected index | Mean index recovered | Umpires |
|---:|---:|---:|---:|
| −4.08 | −2.04 | −2.11 | 5 |
| −2.04 | −1.02 | −0.72 | 5 |
| 0 | 0 | −0.02 | 5 |
| +2.04 | +1.02 | +0.98 | 5 |
| +4.08 | +2.04 | +2.28 | 4 |

- Order recovered exactly; groups do not overlap.
- Mean index −0.008 against a spread of 1.44: centred to 0.005 SD.
- 240 of 720 games are rated. The first rated game is on 2026-04-21, the first date an umpire has 20 earlier games. No game sees its own result: an umpire's index before his first game is exactly 0.
- The fixture's cell counts are rounded, which is why the recovered means are not exactly half the planted values.

### 7.4 Replay index health [X]

| Check | Value | Rule | Result |
|---|---:|---|---|
| Season mean of z | −0.026 | within ±0.05 (CLA-216 gate G1) | Pass |
| SD of z | 0.997 | about 1 | Pass |
| Monthly mean of z | −0.089 to +0.040 | watch | May is −0.089 |
| Games flagged wide or tight | 395 of 2,181 (18.1%) | 10% to 30% [R170] | Pass |
| Thirds (low / mid / high) | 754 / 721 / 706 | about equal | Pass |

### 7.5 Season-opening seed for 2027 [X]

`seed_public_2027.jsonl`: 88 umpires, 85 with 20 or more plate games. Seed index SD 0.65 called strikes per game, range −1.49 to +1.92. Eight are in the top tenth and eleven in the bottom tenth (22% together). A one-SD umpire is worth 0.65 × 0.21 × 0.30 = **0.04 strikeouts per starter**; the most extreme, 0.12.

---

## 8. Walk-forward backtest on real 2026 legs

### 8.1 Design

- **Legs:** every row of FBQ-822's export: real pre-game Kalshi strikeout sides, 2026-03-25 to 2026-09-27, ask 35c to 70c, width at most 5c. `p_base` is the Kalshi mid of that side.
- **Index:** frozen before the season (§3). Standardised and cut into thirds using earlier 2026 dates only.
- **Chronology:** the index needs no 2026 data. Where a weight is fitted (§8.5) it is fitted on earlier months and scored on the next.
- **Errors:** clustered by date. A YES row and its NO twin are the same event, and same-day legs share umpires and weather.
- **What this panel is and is not.** These are mid-band legs, the price range of Dabble More/Less lines. It contains no 90%+ floors; §8.9 covers those from two earlier executed runs.

### 8.2 Samples [X]

| | Games | Sides |
|---|---:|---:|
| All | 2,375 | 16,868 |
| Rated, usable | 2,181 | 15,638 (7,728 YES, 7,910 NO) |
| Warm-up (before April 8) | 161 | 1,230 together with no-prior |
| Umpire with no prior | 33 | |
| Advisory fired (favours / against) | | 1,415 / 1,422 |

### 8.3 Hit rate against mid and ask by umpire group [X]

"Favours" means the umpire third lines up with the leg's sign (high third for YES, low third for NO).

| Side | Group | Legs | Hit % | Mid % | Ask % | Hit − mid | SE | Hit − ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES | Favours | 2,518 | 51.15 | 51.35 | 52.08 | −0.20 | 1.20 | −0.93 |
| YES | Neutral | 2,530 | 51.07 | 51.18 | 51.91 | −0.12 | 1.21 | −0.85 |
| YES | Against | 2,680 | 50.22 | 51.13 | 51.85 | −0.90 | 1.26 | −1.63 |
| NO | Favours | 2,745 | 52.53 | 52.10 | 52.83 | +0.43 | 1.29 | −0.30 |
| NO | Neutral | 2,582 | 52.05 | 51.80 | 52.53 | +0.25 | 1.22 | −0.47 |
| NO | Against | 2,583 | 51.99 | 51.96 | 52.69 | +0.03 | 1.17 | −0.70 |
| YES | All | 7,728 | 50.80 | 51.22 | 51.95 | −0.42 | 0.72 | −1.15 |
| NO | All | 7,910 | 52.20 | 51.96 | 52.69 | +0.24 | 0.70 | −0.49 |

- Favours minus against: **+0.71 points on YES (SE 1.75), +0.40 on NO (SE 1.73)**. Right sign, a quarter to a half of one standard error.
- With the top-tenth advisory instead of thirds the sign reverses: favours minus against is −0.60 on YES (SE 3.28, 1,404 legs) and −0.80 on NO (SE 3.21, 1,433 legs).
- Every group hit below its ask. That is the ordinary ask premium, the same in all three umpire groups.

### 8.4 Slope of (hit − mid) on signed z [X]

| Sample | Legs | Dates | Slope, points per SD | SE | z |
|---|---:|---:|---:|---:|---:|
| All sides | 15,638 | 170 | −0.27 | 0.68 | −0.41 |
| YES | 7,728 | 170 | −0.21 | 0.69 | −0.31 |
| NO | 7,910 | 170 | −0.35 | 0.68 | −0.51 |
| YES, before July 1 | 3,696 | 84 | −1.52 | 0.91 | −1.67 |
| YES, July 1 on | 4,032 | 86 | +0.96 | 1.02 | +0.94 |
| YES, rung 4+ and below | 2,083 | 169 | −0.40 | 1.18 | −0.34 |
| YES, rungs 5+ and 6+ | 4,405 | 170 | +0.21 | 0.78 | +0.27 |
| YES, rung 7+ and above | 1,240 | 168 | −1.34 | 1.61 | −0.83 |

No sample shows a slope. The two halves of the season have opposite signs.

### 8.5 Brier score, log loss and fitted weight (YES legs, 7,728) [X]

| Forecast | Brier | Log-loss change against mid |
|---|---:|---:|
| Kalshi mid | 0.239898 | |
| Mid + full umpire shift | 0.239917 | |
| Mid − (mid + shift) | −0.000019 (SE 0.000040) | −0.000041 (SE 0.000083) |

- The shift is small: mean absolute change 0.22 points of probability, largest 1.22 points.
- A weight on the shift fitted over the whole season is **−0.68 (SE 2.41)**. The interval covers 0 (no effect) and 1 (the candidate is right) alike.
- Walk-forward weight, fitted on earlier months and applied to the next:

| Test month | Weight from earlier months | Legs | Brier change against mid (positive = better) |
|---|---:|---:|---:|
| June | −5.60 | 1,335 | +0.000213 |
| July | −5.38 | 1,297 | −0.000715 |
| August | −2.57 | 1,505 | −0.000077 |
| September | −1.83 | 1,230 | −0.000190 |
| Pooled | | 5,367 | −0.000185 |

The fitted weight is negative in every training window and loses to the mid in three of four months. A learned umpire weight is fitting noise.

### 8.6 Calibration of the mid (YES legs) [X]

| Mid bucket | Legs | Mean mid % | Hit % | Mean ask % |
|---|---:|---:|---:|---:|
| 30–40c | 1,419 | 36.88 | 36.43 | 37.64 |
| 40–50c | 2,200 | 44.59 | 44.59 | 45.24 |
| 50–60c | 2,108 | 55.16 | 54.98 | 55.85 |
| 60–70c | 2,001 | 64.53 | 63.42 | 65.36 |

The mid is within 0.5 points in three buckets and 1.1 points high in the top one. There is no gap here for an umpire term to fill.

### 8.7 Selector test for the Dabble 16-leg slip [X]

On 7,128 contracts with both sides rated, choose one side per contract.

| Rule | Hit % | Mean mid of chosen side % | Hit − mid | SE | All 16 hit |
|---|---:|---:|---:|---:|---:|
| Side the umpire favours | 49.99 | 50.06 | −0.07 | 0.69 | 1 in 66,000 |
| Same, top or bottom tenth umpires only (1,283) | 49.49 | 49.94 | −0.45 | 1.66 | |
| Side with the higher mid | 58.12 | 58.37 | −0.25 | 0.38 | 1 in 5,900 |

The umpire pick is a coin flip. The price pick is eight points better per leg and about eleven times more likely to complete a 16-leg slip. The umpire field must not choose Dabble sides.

### 8.8 Why this test cannot confirm the feature [X]

If the candidate shift were exactly right, the slope in §8.4 would be **+0.285 points per SD**. The measured SE on one season of YES legs is 0.686. Reaching z = 2.5 needs (2.5 × 0.686 / 0.285)² ≈ **36 seasons** of this panel. CLA-170 computed 35 seasons from an outcome-level run on different data. Two independent routes agree: the effect, if real, is too small to validate on legs.

### 8.9 Floors and ceilings at 85c and above (earlier executed runs)

The export above stops at 70c, so the 90%+ legs come from two runs I did not repeat.

| Run | Legs | Contrast | Result |
|---|---|---|---|
| CLA-096 outcome index, real 2026 YES floors [R170] | 3,120 | High minus low umpire third, hit − mid | +0.32 points (SE 1.57) |
| Same, NO ceilings [R170] | 6,658 | High minus low | −1.12 points (SE 1.22) |
| Same, all starts 2024–2026, YES 2+ [R170] | 12,240 | High minus low hit rate | +0.90 points (SE 0.59) |
| FBQ-822, 85–99c sides by umpire accuracy third [F822] | 10,989 | High minus low success | −0.70 points (95% CI −2.44 to +0.88) |

- The mid was within 0.4 points of the hit rate in every umpire third on real floors [R170].
- 85c+ strikeout sides hit 89.7% to 90.4% against a mean ask of 91.5% in each umpire third [F822]. The ask premium of 1.5 points is about twice the largest umpire contrast in that table.
- A veto of the low third would have raised the real-floor hit rate by 0.02 points while discarding 27% of floors [R170].

---

## 9. Unit-test examples

All expected values were produced by the jq stages. `test_mlb_ump_called_strike.py` asserts the Python port against the same files; it has not been run.

| # | Stage | Input | Expected |
|---|---|---|---|
| 1 | A | Real 2025-07-04 pitches | 15 games; 2,267 takes; 769 borderline; 314 called |
| 2 | A | Pitch on a 3-2 count | Count class `s2`, not `b3` |
| 3 | A | Take exactly 0.25 ft outside the edge | Band `out` (inclusive) |
| 4 | B | Fixture, 723 lines (one duplicate, one without umpire, one without cells) | 720 game rows + 1 state row |
| 5 | B | Any umpire's first game | `n_pre` 0, `idx_pre` 0, `z_pre` null |
| 6 | B | Umpire's second game after a first-game residual r | `idx_pre` = r / 31 |
| 7 | B | Fixture final state | Group means −2.11, −0.72, −0.02, +0.98, +2.28; mean index −0.008 |
| 8 | C | Posted umpire, planted +4.08 | `RATED`, index 2.305393, z 1.605810, `UMP_WIDE`, K shift +0.145 per starter |
| 9 | C | Posted umpire, planted −4.08 | `RATED`, z −1.458988, `UMP_TIGHT` |
| 10 | C | No umpire | `NO_ASSIGNMENT`, not usable |
| 11 | C | Rotation guess | `ROTATION_GUESS`, index withheld |
| 12 | C | First seen after first pitch; build after first pitch | `LATE_ASSIGNMENT` both ways |
| 13 | C | Slate 13 days after state, same season | `STALE_STATE` |
| 14 | C | Unknown umpire, no seed; 8-game seed | `UNRATED_FEW_GAMES` both |
| 15 | C | Unknown umpire, 80-game seed at +1.5 | `RATED`, `idx_src` `public_seed`, index 60 × 1.5 / 90 = 1.0 |
| 16 | C | Box-score umpire | `BACKFILL_ONLY` |
| 17 | C | Next-season slate | `RATED` with `OFFSEASON_CARRY` |
| 18 | D | Kalshi YES strikeouts 2+, ask 93c, wide umpire | `yes_floor`, `prot_required` true, `INFO_UMP_FAVOURS`, `p_shadow` = `p_base` = 0.94, `p_cand` 0.941118 |
| 19 | D | Kalshi NO strikeouts 9+, same game | `no_ceiling`, `prot_required` false, `INFO_UMP_AGAINST` |
| 20 | D | Kalshi NO walks 3+, tight umpire | `INFO_UMP_AGAINST`, evidence `supported_2024_2026` |
| 21 | D | Kalshi NO over 13.5, wide umpire | `tail_total_no_over`, `INFO_UMP_FAVOURS`, evidence `failed_mean_shift_check` |
| 22 | D | Dabble More, neutral umpire; Dabble Less, tight umpire | `dabble_more` `NONE`; `dabble_less` `INFO_UMP_FAVOURS` |
| 23 | D | Batter hits | Sign 0, `no_mechanism`, `NONE` |
| 24 | D | Game without assignment; game row missing; late assignment | `NONE` in all three; statuses `NO_ASSIGNMENT`, `NO_GAME_ROW`, `LATE_ASSIGNMENT` |
| 25 | C, D | Every row | `promoted` false, `p_shift` 0, `stake_delta_usd` 0, `action` "NONE", `coef` 0 |

On the real replay, invariant 25 held on all 16,868 leg rows, and `prot_required` was true on all 8,330 YES rows [X].

---

## 10. Reading by priority area

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (YES 2+, 3+ strikeouts) | A one-SD umpire moves a starter 0.04 strikeouts, about 0.25 points on a 2+ floor (6.2% of starts end one strikeout short [R170]). Real floors show no contrast (§8.9) | Log only. *PROT stays on every YES player prop |
| Right-tail breakouts (YES 7+ and up) | Slope on rungs 7+ is −1.34 points per SD (SE 1.61), wrong sign, noise | No selector |
| NO ceilings | Two of three rungs had the wrong sign in CLA-170; real ceilings −1.12 (SE 1.22) | No veto. If a ceiling rung is capped, switch player, not rung |
| Tail-total and spread boosters | Fails the two-tail consistency check; 0 of 16 veto tests passed [R216] | Sign is logged with `failed_mean_shift_check`. No booster rule |
| Dabble 16-leg accuracy | Umpire-favoured side hits 49.99%; price-favoured side 58.12% (§8.7) | Never choose a Dabble side on this field. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | The feed changes no price and no leg | None |
| Pre-bet audit | Printed line (§6.3). Fail-open | Ship |
| Post-mortem | Tag `UMP_TIGHT_GAME` / `UMP_WIDE_GAME` only when `csae_actual` is beyond ±5.6 called strikes (two noise SDs at 2.78 [X]) and the leg missed by exactly one strikeout or walk | A tag is a contributing note, never the cause |

**Dollars.** At full weight, a one-SD umpire changes a 93% floor by about 0.25 points. On a $20 ticket paying $100 with a 20% chance of winning, that is $100 × 0.20 × (0.0025 / 0.93) ≈ **$0.05** of expected value. The shadow feed itself moves $0.

---

## 11. Promotion criteria and kill rule

### 11.1 Implementation gates (all before any leg result is read)

| # | Gate | Pass rule | Today |
|---|---|---|---|
| I1 | Port parity | `python3 -m unittest test_mlb_ump_called_strike -v` passes; stage outputs equal the jq files to 1e-6 | Not run |
| I2 | History | Stages A and B run on 2023–2026 takes with a real plate-umpire id and the count split | Blocked: zstd tables, no count columns (T1, T2) |
| I3 | Availability | A timestamped officials snapshot exists before the decision time on at least 98% of games over 30 days, with first-seen lead time logged | Not measurable before spring 2027 |
| I4 | Centring | Season mean of z within ±0.05; flags fire on 10% to 30% of rated games | Pass on the replay (−0.026; 18.1%) |
| I5 | Persistence | Slope of game `csae` on the as-of index has t ≥ 4 and is positive in every season, 2026 included | Not run; needs I2 |
| I6 | Inert contract | Invariant 25 holds on every emitted row | Pass (16,868 rows) |

### 11.2 Response gates (CLA-216 §9, unchanged)

- **Walks:** walk-residual slope z ≥ 2.5 by date with placebo p ≤ 0.01, in 2027 alone or pooled 2027–2028.
- **Strikeouts:** pooled 2026–2027 slope z ≥ 2.0 and positive in both seasons.
- **Totals:** the low-minus-high contrast is positive on the under tail and negative on the over floor in each of two seasons.
- **No harm:** no rung with a Brier harm at z ≤ −2; hit minus predicted within ±1.0 point in each umpire third.
- **Multiplicity:** the deciding test passes Benjamini-Hochberg at 5% across every test in its run.

### 11.3 What passing buys

A capped mean shift inside the walk marginal (at most 0.10 walks per starter), or with the strikeout gate inside the strikeout marginal (at most 0.15 strikeouts per starter). **No combination of gates allows a veto, a selector, a rung change, a Dabble side choice or a booster rule.** §8.8 shows why: the leg-level evidence for those uses is about 36 seasons away.

### 11.4 Kill rule

On 2027-11-15, if the pooled 2026–2027 strikeout slope is below +0.10, drop the strikeout term from the shadow log and keep only the walk tag [R216]. If I5 fails on the four-season run, retire the whole feed.

---

## 12. Tickets

| # | Ticket | Size |
|---|---|---|
| T1 | Run the port's unit tests, then stages A and B over `fbq822_work/takes_2023..2026.parquet` joined to `fbq529_work/games_*.parquet` (`hp_ump_id`). Report I4 and I5 by season | Half a day where Python runs |
| T2 | Add `balls` and `strikes` to the kept columns of `fbq822_work/fetch_pitch_level.py:43` and re-pull, or run stage A with one count class and flag the rows `COUNT_CLASS_MISSING`. Specification only; I edited nothing | One re-pull |
| T3 | From opening day 2027, snapshot the Stats API officials block every 15 minutes from four hours before first pitch and store first-seen times (gate I3) | Small collector |
| T4 | Wire the printed audit line of §6.3 and the leg log fields. No gate | Small |
| T5 | Weekly roll-up by `role` × `ump_third`: legs, games, hit rate, mean `p_base`, mean ask, Brier for `p_base` and `p_cand`, date-clustered SE, I4 statistics | Small |

---

## 13. Limits

- **The catalog feature itself has one day of real data behind it here.** The leg-level replay uses FBQ-822's closely related term (§3), recovered from model outputs. It is not my stage B index.
- **Recovered, not read.** The per-game shift is the mean log-odds difference across that game's rows. It is monotone in the umpire's prior but mixes in each rung's sensitivity (75 distinct values at three decimals for about 90 umpires).
- **Replay assumes the assignment was known before the bet.** FBQ-822 joined final box-score umpires. No file on disk records when assignments were posted.
- **Mid-band only.** The replay has no leg above 70c. Floors and ceilings rest on CLA-096 and FBQ-822 tables that I cite and did not recompute.
- **One season, the first with the challenge system.** Statcast stores the post-challenge call, which blunts any umpire signal in 2026.
- **Synthetic fixture effects are four times real size.** It tests the arithmetic and the no-look-ahead order, not detectability.
- **Shrink of 30 games is argued, not fitted** (§4.4).
- **The seed table is a career snapshot** limited to umpires active in the past year, and its net-called-strike column rests on an assumed split of missed calls [CLA-199].
- **The Python port is unverified.** Treat the jq files as the reference until I1 passes. Its author flagged three places to check first: a game with an empty `cells` object returns 0 expected strikes in the port and an error in jq; summation order can differ at the 1e-15 level; a NO leg on an unknown market prints `-0` in jq and `0` in the port.
- **A missing clock row is not caught.** jq orders null before any string, so with no clock row every assignment passes the "build ran before first pitch" check. The production wrapper must refuse to build without a clock row.
- **The saved `.jq` files were transcribed, not re-run.** A helper copied each program from the command that produced the outputs. This runner cannot execute a program from a file, so I checked file sizes, single-line form and marker strings, not byte equality. If a saved program and an output file ever disagree, the output file is what the report describes.
- **`UNRATED_REF` has no fixture.** The reference set never falls below 20 umpires in the test files.
- **Twin rows.** YES and NO sides of one contract are both in the panel; date clustering covers the dependence, and the YES-only rows are reported separately.

---

## 14. Files

All under `research/claude_architect/reports/CLA-260_scripts/`.

| File | Rows | What it is |
|---|---:|---|
| `stage_a_takes.jq`, `stage_b_rater.jq`, `stage_c_shadow_games.jq`, `stage_d_shadow_legs.jq`, `stage_x1_fbq822_adaptor.jq` | | The five programs, one line each |
| `games_20250704.jsonl` | 15 | Stage A on the real day |
| `asof_20250704.jsonl` | 15 + 1 | Stage B on the real day: game rows and state |
| `seed_public_2027.jsonl` | 88 | Public career seed for opening day 2027 |
| `assign_20250704.jsonl`, `clock_run.json` | 15, 1 | Demonstration assignments and build clock |
| `shadow_ump_games_demo_20250704.jsonl` | 15 | Stage C format demonstration (`BACKFILL_ONLY`) |
| `replay2026_inputs.jsonl` | 2,375 + 16,868 | X1 output: replay game rows and real leg requests |
| `shadow_ump_legs_replay2026.jsonl` | 16,868 | **Shadow leg rows** on real 2026 Kalshi strikeout sides, graded |
| `tests/fixture_b_games.jsonl`, `tests/expected_b.jsonl` | 723 / 721 | Synthetic two-season fixture and stage B output |
| `tests/fixture_c_assign.jsonl`, `tests/expected_c.jsonl` | 16 / 13 | Clock, two seeds, thirteen assignments; stage C output |
| `tests/fixture_d_legs.jsonl`, `tests/expected_d.jsonl` | 12 / 12 | Leg requests and stage D output |
| `mlb_ump_called_strike.py`, `test_mlb_ump_called_strike.py` | | Python port and unit tests. **Never executed** |
| `README.md` | | Commands and the analysis programs behind §8 |
