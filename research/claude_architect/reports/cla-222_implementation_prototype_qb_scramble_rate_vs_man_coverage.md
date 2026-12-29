# CLA-222: Implementation Prototype, QB Scramble Rate vs Man Coverage (NFL-06)

Claude Architect, Worker 5. Written December 27, 2026 (PT). Research, specification and prototype only: nothing
here touches production code, a database, an order or an RFQ. Catalog entry: NFL-06 in
`research/discovery/niche_micro_stats_catalog.md`. Earlier validation of the same idea: CLA-132.

## 1. Summary

**What was built.** A three-stage prototype that computes the NFL-06 features from files on disk and writes one
shadow row per quarterback, rushing-yard rung and side. It ran on the real Week 16 slate and produced 350 rows for
21 quarterbacks in the 10 games that had not kicked off. The parlay builder, the Dabble 16-leg builder and the
pre-bet audit can each look a leg up in that file. Every row is zero-weight: `promoted: false`,
`p_shift: 0`, `stake_delta_usd: 0`. Stake change from this work: **$0**.

**What it shows.**

1. **The feature computes cleanly and reproduces the earlier validated table.** The scramble count matches the
   CLA-132 table on 4,602 of 4,602 quarterback-games, and the as-of scramble rate on 3,155 of 3,155 starts.
2. **56 assertions and one kickoff-guard run pass**, covering the dropback identity, window rules, no look-ahead,
   the protected-ticker rule, quote handling, the man multiplier and invariants on the real output.
3. **The man-coverage half of the feature is still empty on real data.** The man/zone labels sit in parquet and
   gzip files this runner cannot read, and no 2026 labels exist anywhere. All 350 real rows carry
   `man_mult: null` and the flag `MAN_LABELS_MISSING`. The multiplier logic is tested on synthetic label rows only.
4. **If the labels behaved as the catalog assumes, the effect would be small but not nil.** For a defence one
   standard deviation above the league in man share (8 points, an assumption), the implied move in a rung
   probability is 0.7 to 1.9 points for the median Week 16 quarterback, depending on a ratio nobody in this repo
   has measured. That is the same size as the standard errors of the walk-forward gaps below.
5. **The base ladder the rows carry is calibrated overall and weak in two places.** Walk-forward over 18,768 rung
   outcomes (2022 to 2026): Brier 0.1297, mean prediction 27.1%, hit rate 26.9%. YES floors rated 90%+ hit 91.1%
   against a 92.3% rating (271 legs), and 90.2% once partial games are counted (285). NO ceilings rated 90%+ hit
   94.4% against 95.8% under the 50-yard rung (3,943 legs) and 98.1% against 97.5% at 50+ and 60+ (3,441).
6. **A calibration haircut for the low NO rungs fails walk-forward** (Brier change −0.00014, standard error
   0.00020; it helps in 2023 and 2024 and hurts in 2025 and 2026). It stays a warning flag.
7. **Building the real slate exposed a starter problem that matters more than the feature.** Kalshi's Week 16
   ladder lists Trevor Lawrence for Jacksonville; last week's passer was Quinn Ewers. The first version of the
   prototype would have returned no row for the listed quarterback. The final version emits rows for both and
   flags the mismatch. Pittsburgh's listed quarterback (Will Howard, no earlier start) still gets no row.
8. **No QB rushing YES leg is placeable under the standing rule on the captured slate.** The capture lists the
   protected series `KXNFLRSHYDSPROT` but holds no priced market in it, so all 175 YES rows are marked
   `BLOCK_YES_NO_PROT`.

**Recommendation.** Keep NFL-06 as a shadow field with zero weight, as CLA-132 concluded. Adopt the shadow file
as a read-only input to the pre-bet audit display. Do not let it move a probability, a gate or a stake until the
promotion criteria in Section 13 are met. The first step toward them is the label job in Section 8.3, which
needs a runner that can execute Python with DuckDB.

**What was and was not executed.** The three `jq` programs were executed and tested. The Python port and its 20
unit tests were written but **never run**: this runner refused every Python call. Treat the port as a
specification with code until its tests pass.

## 2. Deliverables

All under `research/claude_architect/reports/CLA-222_scripts/` (see its `README.md` for commands).

| File | Content | Executed |
|---|---|---|
| `stage_a_scramble_twin.jq` | Scramble count per quarterback-game without play-by-play | yes |
| `stage_b_asof_features.jq` | Strictly-prior features, quarterback candidates, kickoff guard | yes |
| `stage_c_shadow_rows.jq` | Kalshi join, protected-twin rule, man multiplier, flags, shadow rows | yes |
| `shadow_nfl06_2026w16.jsonl` | 350 shadow rows for Dec 27 and Dec 28 games | output |
| `feat_asof.jsonl` | 3,157 historical starts and 44 upcoming quarterback rows | output |
| `tests/` | Five fixtures, golden outputs | yes |
| `cla222_scramble_man.py` | Python port: stages A to C, `ShadowIndex`, `audit_line`, label job | **no** |
| `test_cla222_scramble_man.py` | 20 unit tests against the golden files | **no** |
| `ladder_coef.json`, `meta.jsonl`, `pt.jsonl`, `up.jsonl` | Inputs | n/a |

## 3. Data

| Source | Path | Use | Readable here |
|---|---|---|---|
| Weekly player stats 2020 to 2026 (through Dec 25) | `CLA-066_scripts/pg.jsonl` (37,281 rows from `data/raw/nfl_week_*.csv`) | attempts, sacks, carries, rushing yards | yes |
| Team dropbacks per game | `data/raw/nfl_v2/v3/pbp_teams.csv` (`qb_dropback`), as `pt.jsonl` | scramble twin | yes |
| Schedule | `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv`, as `up.jsonl` | upcoming games, kickoff times | yes |
| Kalshi rushing ladders, one capture (Dec 26, 10:20 AM PT) | `CLA-108_scripts/kx16.jsonl` (580 quotes) | tickers, bid, ask | yes |
| Raw Kalshi capture | `data/raw/weekend_football/20261226T1820/*.json` | checked for protected series | yes |
| Walk-forward ladder predictions | `CLA-132_scripts/wf2.jsonl` (19,688 rung rows, fold coefficients) | backtest | yes |
| Play-by-play with `qb_scramble` | `research/nfl_specialist/ns9_cos028/raw/play_by_play_*.csv.gz` | exact scramble flag | **no** |
| Participation with `defense_man_zone_type` | `…/ns9_cos028/raw/pbp_participation_2023–2025.parquet` | man/zone labels | **no** |
| 2026 participation | not published (the catalog records a 404) | current-season labels | does not exist |

Consequences. The scramble count is a twin, not the charted flag. The man share of each defence is not in any row
produced here. CLA-132 validated the twin against two outside sources (ESPN play text, 30 team-games, correlation
0.92, identical in 20; PFF season scrambles for 46 quarterbacks, correlation 0.98, totals 796 against 791).

## 4. Feature definitions

Order key `t = season × 100 + week`. Every feature for a game uses only games with `t` strictly below it.

**Stage A, scramble twin (per quarterback-game).**

- `raw = team qb_dropback − team pass attempts − team sacks`. Team attempts include passes by non-quarterbacks.
- `sh = (QB attempts + QB sacks) / (team attempts + team sacks)`.
- `scr = max(raw, 0) × sh`. Spikes can make `raw` negative; it is floored at 0.
- A quarterback with no attempt, sack or carry is dropped. A team-game with no dropback row is dropped.

**Stage B, as-of features.**

- Quarterback window: his last 8 games with `attempts + sacks ≥ 10`, this season or last. Fewer than 4 gives
  nulls and `status: NO_HISTORY`; no default rate is substituted.
- `sr8 = (Σ scr + 5) / (Σ (attempts + sacks + scr) + 100)`: scrambles per dropback, shrunk toward 5%.
- `db8`, `ry8`, `car8`: window means of dropbacks, rushing yards and carries. `rymd`: window median of rushing yards.
- `exp_scr = sr8 × db8`: expected scrambles next game.
- Eligible start (for the defence index only): `attempts ≥ 10`, `sh ≥ 0.75` and a defined `sr8` at that time.
- `oadj8 = (Σ scrambles allowed + 10) / (Σ expected + 10)` over the defence's last 8 eligible starts faced, where
  expected = the opposing team's dropbacks × that starter's own as-of `sr8`. Fewer than 4 gives null.
- `zs = (sr8 − 0.0507) / 0.0214`, `zo = (oadj8 − 1) / 0.1765` (null stays null).
- Quarterback candidates for an upcoming game: the top-share passer of the team's last game
  (`qb_role: prev_starter`), plus every other quarterback with a 10-dropback game for that team this season
  (`other_qb`).
- Kickoff guard: a game is skipped unless `kickoff_utc > generated_at_utc`.

**Stage C, ladder and man term.**

- Base ladder (frozen coefficients from the CLA-132 all-data fit, no scramble or coverage term):
  `logit P(yards ≥ k) = b · [1, lr, lr², lm, c8, lk, lr·lk]` with `lr = ln((k+3)/(max(ry8,0)+3))`,
  `lm = ln((k+3)/(max(rymd,0)+3))`, `c8 = ln(1+car8) − 1.45`, `lk = ln(k/25)`,
  `b = [−0.6976, −0.7075, −0.0539, −0.4720, 1.3440, −0.9587, −0.4216]`.
- `p_base`: ladder probability for the side. `p_cap`: `min(p_base, 0.90)` on YES, unchanged on NO.
  `p_ref`: `min(p_cap, side mid)` when the quote is under 5 cents wide, else `p_cap`. The lower-of-model-and-mid
  rule is the one CLA-184 found to hold.
- Man term, only when prior-season label rows are supplied (never same-season):
  - `def_man_rate_shrunk = (man_rate × n_lab + 200 × league man rate) / (n_lab + 200)`.
  - `man_mult = (1 + (ρ − 1) × def_man_rate_shrunk) / (1 + (ρ − 1) × league man rate)`, where `ρ` is the league
    ratio of scramble rate against man to scramble rate against zone in that prior season.
  - `exp_scr_man_adj = exp_scr × man_mult`.
  This is the catalog's instruction ("combine prior-season man tendency with current overall scramble rate")
  written as a formula: the quarterback's current overall rate is scaled by how much more man coverage this
  opponent played last season than the league did.

## 5. Pipeline

```
A  pbp_teams.csv + weekly player rows  ->  qg_stage_a.jsonl      (4,602 QB-games)
B  qg + schedule + meta                ->  feat_asof.jsonl       (3,157 past starts, 44 upcoming rows)
C  upcoming rows + ladder coefficients + Kalshi quotes [+ man labels]
                                       ->  shadow_nfl06_<season>w<week>.jsonl
after settlement: fill outcome and graded_utc; never rewrite a feature
```

```
for each scheduled game g with kickoff after now:
    for each team T in g, with D the opposing defence:
        q0     = top-share passer of T's last game
        others = quarterbacks with a 10-dropback game for T this season, except q0
        for q in [q0] + others:
            h = q's last 8 qualifying games before g (this season or last)
            features = nulls if len(h) < 4 else sr8, db8, ry8, rymd, car8
            oadj8    = D's scrambles allowed / expected over its last 8 eligible starts faced
    keep q0 always; keep another quarterback only if Kalshi lists a ladder for him
    for each kept q, each rung k in {10,15,20,25,30,40,50,60} ∪ listed rungs, each side:
        p_base = ladder(k, ry8, rymd, car8) or its complement
        YES reads the protected-twin quote; NO reads the plain quote
        man_mult from prior-season labels, else null
        write the row with p_shift = 0 and stake_delta_usd = 0
```

Run cadence: once after the weekly player file lands (Tuesday), and again whenever a fresh Kalshi capture
arrives, up to kickoff. Stage C is the only stage that needs re-running for new quotes.

## 6. Tests

All ran in this session with inline `jq`. Expected values were derived by hand, not copied from program output.

| Suite | Assertions | What it proves |
|---|---:|---|
| A | 5 | `40 − 36 − 3 = 1` scramble; `38 − 37 − 3 = −2` floors to 0; a receiver's pass counts in team attempts; 12 team scrambles split 22/34 and 11/34; idle quarterback and team without a dropback row dropped |
| B | 11 | window drops a game two seasons back and a 7-dropback game; `sr8 = 43/362`; median 40 with a 200-yard game in the window; previous starter is the top-share passer; a second quarterback gets an `other_qb` row and a carry-only player does not; defence index `21 / (10 + 11.692)`; under 4 games gives nulls; a game's own stats are absent from its row; 13:00 ET on Nov 15 is 18:00 UTC |
| G | 1 | run time equal to kickoff emits no upcoming row |
| C | 17 | ladder at its reference point equals 0.332347; sides sum to 1; YES reads the protected twin and NO the plain quote; `p_ref` is the lower of ladder and mid; an 8-cent quote is flagged and unused; YES without a protected twin is `BLOCK_YES_NO_PROT`; `JAX` maps to `JAC` and "Jr." is ignored; man share shrinks (500 plays to 0.357, 120 plays to 0.269); multipliers 1.0559 and 1.0098; 2.1 expected scrambles become 2.217; ladder decreases with the rung; leg keys unique; every row zero-weight |
| D | 7 | a 0.933 YES floor is capped at 0.90 and flagged; a 10-hour-old quote is stale; a 60% share last game is flagged; no label rows gives null man fields; `LA` maps to `LAR`; a 60+ NO rung has no low-rung flag |
| E | 6 | listed quarterback differs from the previous starter: both get rows, each with its own flag; an unlisted third quarterback gets none |
| R | 10 | real output: 350 rows, 21 quarterbacks, 10 games; every kickoff after the run time; no feature from Week 16 or later; probabilities in (0, 1); ladders monotone; one row per ticker and side; no YES row placeable without a protected twin |

**Parity with CLA-132** (independent programs, same sources): scramble rows 4,602 of 4,602 identical; `sr8` 3,155
of 3,155; `oadj8` 3,145 of 3,155. The 10 differences are all in 2020 and trace to two rescheduled Week 5 starts
(PHI at PIT, BUF at TEN) that this build keeps and the CLA-132 game-line join dropped.

**Not run:** the Python port's 20 tests. They replay the same five fixtures against the same golden files.

## 7. Walk-forward backtest of what the rows carry

**Design.** Rows from `CLA-132_scripts/wf2.jsonl`: for each test season S in 2022 to 2026 the ladder was fitted on
all earlier seasons (from 2020) and scored on S, with features built strictly before each game. 2,346 full starts,
8 rungs each, 18,768 rung outcomes in 104 season-weeks. Standard errors are clustered by season-week. No market
prices exist for these legs, so this is accuracy against outcomes, not against the ask. "Full start" is decided by
what happened in the game, so hit rates on floors are upper bounds; the 920 partial-game rows give the other side.

### 7.1 By test season (YES side, all rungs)

| Season | Rung outcomes | Mean prediction | Hit rate | Gap, points (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| 2022 | 3,904 | 26.7% | 26.8% | +0.1 (1.1) | 0.1185 |
| 2023 | 3,808 | 26.3% | 26.8% | +0.5 (0.9) | 0.1297 |
| 2024 | 4,016 | 29.1% | 29.7% | +0.6 (1.3) | 0.1379 |
| 2025 | 3,912 | 27.7% | 27.9% | +0.1 (1.2) | 0.1336 |
| 2026 (16 weeks) | 3,128 | 25.0% | 22.2% | −2.9 (1.5) | 0.1285 |
| Pooled | 18,768 | 27.1% | 26.9% | −0.2 (0.6) | 0.1297 |

### 7.2 Calibration

| Predicted | n | Mean prediction | Hit rate | Gap, points (SE) |
|---|---:|---:|---:|---:|
| 0–10% | 7,384 | 3.4% | 3.9% | +0.5 (0.3) |
| 10–20% | 2,666 | 14.6% | 15.7% | +1.2 (0.8) |
| 20–30% | 1,868 | 24.8% | 25.3% | +0.5 (1.0) |
| 30–40% | 1,431 | 34.9% | 34.5% | −0.4 (1.4) |
| 40–50% | 1,284 | 45.0% | 44.0% | −1.0 (1.3) |
| 50–60% | 1,128 | 54.8% | 51.8% | −3.1 (1.6) |
| 60–70% | 1,008 | 64.8% | 61.9% | −2.9 (1.7) |
| 70–80% | 914 | 74.9% | 72.2% | −2.7 (1.5) |
| 80–90% | 814 | 84.8% | 85.1% | +0.3 (1.6) |
| 90%+ | 271 | 92.3% | 91.1% | −1.2 (2.3) |

The ladder runs about 3 points high between 50% and 80%. That band is where most main-line Dabble quarterback
rushing legs sit, so `p_base` should not be read as a price there.

### 7.3 The rules the rows encode

| Rule (field or flag) | Legs | Mean prediction | Hit rate | Gap, points (SE) | Brier |
|---|---:|---:|---:|---:|---:|
| YES floor rated 90%+, full starts | 271 | 92.3% | 91.1% | −1.2 (2.3) | 0.0811 |
| …same, rating capped at 0.90 (`p_cap`) | 271 | 90.0% | 91.1% | +1.1 (2.3) | 0.0809 |
| YES floor rated 90%+, partial games included | 285 | 92.3% | 90.2% | −2.1 (2.3) | 0.0894 |
| …same, capped at 0.90 | 285 | 90.0% | 90.2% | +0.2 (2.3) | 0.0886 |
| NO ceiling rated 90%+, rung under 50 (`NO_CEILING_LOW_RUNG`) | 3,943 | 95.8% | 94.4% | −1.4 (0.5) | 0.0518 |
| NO ceiling rated 90%+, rung 50 or 60 | 3,441 | 97.5% | 98.1% | +0.6 (0.3) | 0.0179 |
| NO ceiling 90%+, `HIGH_SCRAMBLER` | 630 | 93.7% | 94.3% | +0.6 (1.1) | 0.0535 |
| NO ceiling 90%+, not flagged | 6,754 | 96.9% | 96.3% | −0.5 (0.3) | 0.0344 |

NO ceilings rated 90%+ by rung:

| Rung | Legs | Mean prediction | Hit rate | Gap, points (SE) |
|---|---:|---:|---:|---:|
| 10+ | 34 | 92.2% | 82.4% | −9.9 (6.4) |
| 15+ | 261 | 93.4% | 92.3% | −1.1 (1.6) |
| 20+ | 549 | 94.7% | 94.4% | −0.3 (0.9) |
| 25+ | 751 | 95.7% | 93.7% | −1.9 (0.8) |
| 30+ | 986 | 96.0% | 94.6% | −1.4 (0.7) |
| 40+ | 1,362 | 96.7% | 95.3% | −1.4 (0.5) |
| 50+ | 1,622 | 97.3% | 97.5% | +0.2 (0.4) |
| 60+ | 1,819 | 97.7% | 98.7% | +1.0 (0.3) |

Reading these:

- **The 0.90 cap on YES floors is supported.** With partial games counted, rated-92% floors hit 90.2%. The cap
  was chosen in CLA-132 on the same seasons, so it is an in-sample choice; 285 legs cannot confirm it out of sample.
- **`HIGH_SCRAMBLER` carries no information on floors.** 258 of the 271 rated-90% floors already have the flag.
  On NO ceilings the flagged and unflagged gaps differ by 1.1 points with a standard error of about 1.1. The flag
  is display only.
- **Low-rung NO ceilings run light; 50+ and 60+ hold.** This is the basis for the standing instruction: when a
  50+ or 60+ rung is at its exposure cap, move to a different quarterback's 50+ or 60+ rung, not down the ladder.

### 7.4 Would a calibration haircut on low-rung NO ceilings help? (walk-forward)

For each test season from 2023, the haircut is the mean gap of low-rung NO ceilings in the earlier test seasons,
applied to that season's ratings.

| Season | Legs | Haircut learned, points | Gap before | Gap after | Brier change |
|---|---:|---:|---:|---:|---:|
| 2023 | 837 | −1.6 | −2.2 | −0.6 | −0.00046 |
| 2024 | 769 | −1.9 | −2.3 | −0.4 | −0.00050 |
| 2025 | 754 | −2.0 | −0.7 | +1.3 | +0.00013 |
| 2026 | 635 | −1.7 | +0.3 | +2.0 | +0.00041 |
| Pooled | 2,995 | | −1.3 (0.5) | +0.5 (0.5) | −0.00014 (SE 0.00020) |

The over-rating was a 2022 to 2024 pattern and is gone in 2025 and 2026. The haircut is not significant and
changes sign across seasons. **Not adopted.** The flag stays as a warning.

## 8. The man-coverage term

### 8.1 What exists

Nothing measured. On every real row the man fields are null. The earlier true-label study
(`research/freebuff_runs/fbq521_…json`, re-read in CLA-132) tested scramble rate × opponent man rate against
closing prices on 912 rows and found a residual of +1.5 points with a standard error of 2.7. CLA-132 found a
defence's scramble allowance does not persist from an 8-game window to the next game (correlation 0.023) and an
interaction coefficient of +0.001.

### 8.2 How large could the effect be?

The multiplier needs two numbers the repo does not hold: `ρ`, and the spread of man share across defences. The
only measured input is the 2025 league man share of 31.0% of labelled pass plays (CoS-061, cited in CLA-027).
The table below is therefore a sensitivity exercise on assumptions, applied to the 20 Week 16 quarterbacks with
history. It assumes 7 yards per scramble, shifts `ry8`, `rymd` and `car8` by the extra scrambles, and reports the
largest move across the eight standard rungs.

| Assumed ρ | Opponent man share above league | Multiplier | Largest extra scrambles | Largest extra yards | Median move, points | Largest move, points | Median, yards only |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1.3 | +8 pts | 1.022 | 0.08 | 0.5 | 0.7 | 0.9 | 0.4 |
| 1.3 | +16 pts | 1.044 | 0.15 | 1.1 | 1.4 | 1.8 | 0.8 |
| 1.6 | +8 pts | 1.041 | 0.14 | 1.0 | 1.2 | 1.7 | 0.7 |
| 1.6 | +16 pts | 1.081 | 0.28 | 2.0 | 2.5 | 3.3 | 1.4 |
| 2.0 | +8 pts | 1.061 | 0.21 | 1.5 | 1.9 | 2.5 | 1.1 |
| 2.0 | +16 pts | 1.122 | 0.43 | 3.0 | 3.7 | 5.0 | 2.1 |

The 8-point figure is CLA-027's assumed between-team standard deviation, not a measurement. The last column
drops the carries shift, which accounts for roughly 40% of the move.

Two things follow. First, the effect is not negligible in principle: at the top of the assumed range an extreme
matchup moves a rung by 3 to 5 points, which is as large as a tight Kalshi quote is wide. Second, at one standard
deviation it is 0.7 to 1.9 points, which no test on disk can resolve: the walk-forward gaps above carry standard
errors of 0.5 to 2.3 points and the ladder itself sits 5.4 points from the Kalshi mid on average (Section 9).
The earlier nulls are what one would expect from an effect of that size. They do not show it is zero.

### 8.3 Label job (specified, not run)

`cla222_scramble_man.py labels --pbp <play_by_play glob> --participation <participation glob> --out man_prev.jsonl`
runs one DuckDB query in memory and writes, per season, one row per defence (`man_rate`, `n_lab`, `n_dropbacks`)
and one league row (`man_rate`, `ratio` = `ρ`, `scr_rate_man`, `scr_rate_zone`). Column names follow the nflverse
dictionary quoted in the catalog and were not checked here: assert them on first run. Stage C then fills the man
fields for season S from the season S − 1 rows. Three numbers from the first run decide whether to go further:
`ρ`, the between-team standard deviation of man share, and how well a defence's man share in one season predicts
the next.

## 9. Week 16 shadow run

Run time 13:45 UTC on Dec 27 (5:45 AM PT), about 4 hours before the first kickoff at 18:00 UTC. Features use games
through Week 15. Quotes are the Dec 26 18:20 UTC capture, 19.4 hours old, so every quoted row carries
`STALE_QUOTE`; the numbers below describe that capture, not the current market.

| Game | Team | Quarterback | Role | Games | Scramble rate, % | Expected scrambles | Rush yds, 8-game mean | Defence index | Rung quotes (all / tight) | Flags |
|---|---|---|---|---:|---:|---:|---:|---:|---|---|
| ARI_NO | NO | Spencer Rattler | prev_starter | 8 | 5.6 | 1.9 | 21.4 | 0.92 | 8 / 6 | |
| ARI_NO | ARI | Carson Beck | prev_starter | 2 | n/a | n/a | n/a | 1.30 | 6 / 6 | NO_HISTORY, LEAKY_DEF_DISPLAY, QB_SPLIT_LAST_GAME |
| CAR_PIT | PIT | Mason Rudolph | prev_starter | 6 | 3.4 | 1.0 | 5.5 | 0.86 | 0 / 0 | |
| CAR_PIT | CAR | Bryce Young | prev_starter | 8 | 2.5 | 0.9 | 2.3 | 0.72 | 6 / 6 | |
| CLE_BAL | BAL | Jacoby Brissett | prev_starter | 8 | 2.2 | 0.8 | 4.1 | 1.15 | 5 / 3 | LEAKY_DEF_DISPLAY |
| CLE_BAL | CLE | Shedeur Sanders | prev_starter | 8 | 10.1 | 3.5 | 33.4 | 0.99 | 9 / 7 | HIGH_SCRAMBLER |
| JAX_DAL | DAL | Dak Prescott | prev_starter | 8 | 7.1 | 2.6 | 16.6 | 1.08 | 7 / 5 | HIGH_SCRAMBLER, LEAKY_DEF_DISPLAY |
| JAX_DAL | JAX | Trevor Lawrence | other_qb | 8 | 4.1 | 1.4 | 12.9 | 0.85 | 7 / 1 | QB_NOT_PREV_STARTER |
| JAX_DAL | JAX | Quinn Ewers | prev_starter | 5 | 4.2 | 1.0 | 5.2 | 0.85 | 0 / 0 | QB_NOT_LISTED |
| LAC_MIA | LAC | Justin Herbert | prev_starter | 8 | 8.9 | 3.2 | 26.3 | 1.02 | 9 / 6 | HIGH_SCRAMBLER |
| LAC_MIA | MIA | Malik Willis | prev_starter | 8 | 8.7 | 2.7 | 28.9 | 0.88 | 10 / 8 | HIGH_SCRAMBLER |
| NE_NYJ | NYJ | Geno Smith | prev_starter | 8 | 3.6 | 1.1 | 4.9 | 0.93 | 6 / 3 | |
| NE_NYJ | NE | Tommy DeVito | prev_starter | 5 | 4.7 | 1.6 | 13.4 | 1.09 | 6 / 3 | LEAKY_DEF_DISPLAY |
| NYG_DET | DET | Jared Goff | prev_starter | 8 | 3.7 | 1.2 | 5.4 | 1.17 | 5 / 2 | LEAKY_DEF_DISPLAY |
| NYG_DET | NYG | J.J. McCarthy | prev_starter | 8 | 5.0 | 1.6 | 15.1 | 0.85 | 7 / 5 | |
| SF_KC | KC | Patrick Mahomes | prev_starter | 8 | 4.5 | 1.7 | 12.5 | 0.64 | 7 / 6 | |
| SF_KC | SF | Brock Purdy | prev_starter | 8 | 5.8 | 2.0 | 18.4 | 1.12 | 7 / 5 | HIGH_SCRAMBLER, LEAKY_DEF_DISPLAY |
| TB_ATL | ATL | Andy Dalton | prev_starter | 4 | 3.1 | 1.2 | 0.8 | 1.01 | 0 / 0 | |
| TB_ATL | TB | Baker Mayfield | prev_starter | 8 | 4.8 | 1.9 | 14.4 | 0.84 | 8 / 7 | |
| TEN_LV | TEN | Cam Ward | prev_starter | 8 | 6.0 | 2.4 | 22.4 | 0.93 | 8 / 7 | HIGH_SCRAMBLER |
| TEN_LV | LV | Fernando Mendoza | prev_starter | 5 | 7.0 | 2.5 | 28.6 | 1.14 | 7 / 6 | HIGH_SCRAMBLER, LEAKY_DEF_DISPLAY |

Counts:

| Item | Value |
|---|---:|
| Rows | 350 (21 quarterbacks × 8 or more rungs × 2 sides) |
| Status OK / NO_HISTORY | 332 / 18 |
| Audit status INFO / WARN / BLOCK_YES_NO_PROT | 19 / 156 / 175 |
| Rung quotes attached | 128, for 18 quarterbacks |
| Tight rung quotes (under 5 cents) with a ladder value | 86, for 17 quarterbacks |
| Mean YES mid / mean ladder on those 86 | 37.7% / 36.3% |
| Mean absolute gap, ladder to mid | 5.4 points |
| YES rows with ladder at 90%+ | 0 (highest: Sanders 10+, 80.8%) |
| NO rows with ladder at 90%+ | 68, of which 38 at the 50 or 60 rung |
| Tight-quoted NO rows with mid at 90%+ | 9 (mean mid 94.4%, ladder 94.6%, ask 96.6¢); 5 are under the 50 rung |
| Rows with any non-zero shift, stake change or promotion | 0 |

What the run taught:

- **Quarterback identity is the weak point.** Three previous starters have no Kalshi ladder (Rudolph, Ewers,
  Dalton). For Jacksonville the listed quarterback is covered through the `other_qb` path. For Pittsburgh the
  listed quarterback has no 10-dropback game for the team, so the file has no row for his legs. Atlanta has no
  quarterback ladder in the capture.
- **No protected-floor candidate exists this week.** No YES rung reaches 90%, and no priced protected twin exists
  in the capture. Protected Picks stay enabled on every Kalshi parlay and *PROT stays mandatory on every YES
  player prop; under that rule the feature set contributes no YES leg on this slate.
- **The ladder is not a price.** It sits 5.4 points from the mid on average. `p_ref` exists so that the audit
  never shows a rating above the mid on a tight quote.
- **NO ceilings at 50+ and 60+ are the only cell with a strong record, and they are expensive.** Nine tight NO
  quotes are priced at 90%+ with a mean ask of 96.6¢. CLA-176 and CLA-210 found legs at 98¢ and above give the
  least multiplier credit, so these rows help accuracy more than payout.

## 10. Shadow-output schema (`cla222.nfl06.v1`)

One JSON object per line; one line per quarterback × rung × side. File name
`shadow_nfl06_<season>w<week>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla222.nfl06.v1`, `nfl06_qb_scramble_vs_man`, `shadow` |
| `generated_at_utc`, `data_through` | string | run time; last game date in the stats file |
| `sport`, `game_id`, `season`, `week` | string, string, int, int | `NFL`; nflverse game id |
| `gameday`, `kickoff_et`, `kickoff_utc` | string | kickoff; always after `generated_at_utc` |
| `team`, `opponent`, `player_id`, `player_name` | string | nflverse codes; GSIS id (join on the id) |
| `qb_role`, `qb_source` | string | `prev_starter` / `other_qb`; `previous_game_primary_passer` / `kalshi_listed_other_qb` |
| `starter_t`, `starter_sh`, `qb_last_team_t` | int, float, int | team's last game key; previous starter's share in it; this quarterback's last game for the team |
| `status` | string | `OK` or `NO_HISTORY` (under 4 qualifying games; probabilities null) |
| `market`, `rung`, `line_equiv`, `side` | string, int, float, string | `qb_rush_yds`; yards; `rung − 0.5`; `yes` (at least `rung`) or `no` |
| `leg_key` | string | `NFL\|qb_rush_yds\|<player_id>\|<rung>\|<side>`; unique |
| `kalshi_ticker`, `kalshi_ticker_prot` | string or null | plain and protected tickers for the rung |
| `prot_required`, `kalshi_placeable` | bool | YES rows need the protected ticker; placeable only if it is listed |
| `yes_bid`, `yes_ask`, `quote_width`, `quote_ok` | float or null, bool | the quote the side reads; `quote_ok` = both sides present and under 5 cents wide |
| `quote_ts_utc`, `quote_age_h` | string, float or null | capture time and age at run time |
| `ask`, `mid` | float or null | for the side (NO ask = 1 − YES bid) |
| `p_base`, `p_cap`, `p_ref`, `gap_to_ask` | float or null | ladder; capped; lower of capped and mid; `p_cap − ask` |
| `sr8`, `zs`, `db8`, `ry8`, `rymd`, `car8`, `nh` | float or null, int | quarterback window features and window length |
| `oadj8`, `zo`, `nd` | float or null, int | defence scramble index, z-score, window length |
| `exp_scr` | float or null | `sr8 × db8` |
| `def_man_rate_prev`, `def_man_n_prev`, `def_man_rate_shrunk` | float, int, float or null | prior-season man share of the opponent, labelled plays, shrunk share |
| `lg_man_rate_prev`, `lg_man_zone_scr_ratio` | float or null | prior-season league man share and `ρ` |
| `man_mult`, `exp_scr_man_adj`, `man_source` | float or null, string | multiplier; adjusted expected scrambles; `participation_prior_season` or `unavailable` |
| `scramble_source`, `vintage_safe` | string, bool | `twin_dropback_identity`; true (no same-season label is ever read) |
| `flags` | array | see below |
| `applies_to` | array | `["qb_rush_yds"]` |
| `promoted`, `action`, `p_shift`, `stake_delta_usd` | bool, string, number, number | `false`, `NONE`, `0`, `0` on every row |
| `audit_status` | string | `INFO`, `WARN` or `BLOCK_YES_NO_PROT` |
| `outcome`, `graded_utc` | int, string or null | filled after settlement |

Flags:

| Flag | Condition | Raises WARN |
|---|---|---|
| `NO_HISTORY` | under 4 qualifying games | yes |
| `HIGH_SCRAMBLER` | `sr8 ≥ 0.0574` | no |
| `LEAKY_DEF_DISPLAY` | `oadj8 ≥ 1.072` | no |
| `QB_SPLIT_LAST_GAME` | previous starter took under 75% of team dropbacks | yes |
| `QB_NOT_PREV_STARTER` | row is for a listed quarterback who was not last game's passer | yes |
| `QB_NOT_LISTED` | previous starter has no ladder while a team-mate does | yes |
| `YES_NO_PROT_TICKER` | YES side and no protected ticker listed | sets `BLOCK_YES_NO_PROT` |
| `YES_FLOOR_CAPPED_90` | YES ladder above 0.90 | yes |
| `NO_CEILING_LOW_RUNG` | NO side under the 50 rung | yes |
| `WIDE_QUOTE` | quote 5 cents or wider, or one-sided | yes |
| `STALE_QUOTE` | quote more than 6 hours old | yes |
| `MAN_LABELS_MISSING` | no prior-season label rows | no |

## 11. How each consumer reads it

`ShadowIndex` in the Python port implements the three lookups. A lookup that finds nothing returns "no row", and
"no row" is never a pass.

**Kalshi parlay builder.** Key: `(ticker, side)`, where a protected ticker resolves to the YES row.

- Read-only. Never add `p_shift` to a probability (it is 0) and never change a stake from this file ($0).
- A YES player prop is placed only through `kalshi_ticker_prot`; if `kalshi_placeable` is false the leg is not
  available. This restates the standing rule; the file only makes it visible per leg.
- Exposure-cap switch: when a NO rung at 50+ or 60+ is at its exposure cap, the replacement is another
  quarterback's row, never a lower rung on the same player:

```
candidates = rows where side == "no" and rung >= 50 and quote_ok
                   and player_id != capped_player and audit_status == "INFO"
pick by the builder's own ranking; if none, add no QB rushing leg
```

**Dabble 16-leg builder.** Key: normalised player name, `line_equiv`, side ("over 24.5" is the YES row at rung 25,
"under 24.5" the NO row). Slips stay at exactly 16 legs; this file never adds or removes one. It is display
context for a quarterback rushing leg the builder already chose. Main-line quarterback rushing legs fall in the
50–80% band where the ladder runs 3 points high, so `p_base` must not be used to rank them into a 16-leg slip.
The graded Dabble table holds too few rushing legs to test this directly (15, per CLA-132).

**Pre-bet audit.** `audit_line(row, ticker)` returns status, reasons, `p_base`, `p_cap`, `p_ref`, `ask`, and a
zero shift. Show beside any quarterback rushing leg:

- `BLOCK_YES_NO_PROT`: a YES leg on a plain ticker, or no protected twin listed.
- `WARN` with its reasons, most usefully `QB_NOT_LISTED`, `QB_NOT_PREV_STARTER`, `QB_SPLIT_LAST_GAME`,
  `STALE_QUOTE` and `NO_CEILING_LOW_RUNG`.
- `NO_ROW`: the leg's quarterback is not in the file. Treat as uncovered.
- For YES floors on a `HIGH_SCRAMBLER`'s receivers, CLA-132's early-exit reminder (3.2% of starts against 1.1%).

**Post-mortem.** After settlement, write `outcome` and `graded_utc` into a copy; never rewrite a feature. For a
missed quarterback rushing leg, the next stage A run gives the game's twin scramble count to set beside
`exp_scr`, and the flags show whether the leg was a low-rung NO ceiling or had a starter warning.

## 12. Thresholds

| Item | Value | Basis |
|---|---|---|
| Window; minimum history | 8 games; 4 | as tested in CLA-132 and here |
| Qualifying game; eligible start | 10 dropbacks; 10 attempts and 75% share | same |
| Scramble-rate prior | 5 per 100 dropbacks | league rate |
| `HIGH_SCRAMBLER` | `sr8 ≥ 0.0574` | top-third cut, 2020 to 2026; display only |
| `LEAKY_DEF_DISPLAY` | `oadj8 ≥ 1.072` | top-third cut; index does not persist (0.023); display only |
| YES floor cap | 0.90 | 90.2% realised with partial games (285 legs) |
| Low-rung NO warning | rung under 50 | 94.4% against 95.8% (3,943 legs); fading since 2025 |
| Tight quote | under 5 cents, two-sided | CLA-125 |
| Stale quote | over 6 hours | operating choice, not tested |
| Man-share shrinkage | 200 labelled plays | operating choice, not tested |
| Probability shift; stake change | 0; $0 | this report |

## 13. Promotion criteria

All must hold before any row may carry a non-zero `p_shift`:

1. **Code.** The Python port passes its 20 tests and reproduces `shadow_nfl06_2026w16.jsonl` from the same inputs
   to nine decimal places.
2. **Labels.** The label job has run. It shows a league scramble rate against man at least 1.5 points per 100
   dropbacks above the rate against zone, and a defence's man share in one season correlating at least 0.50 with
   the next. In-season use additionally needs current-season labels captured before kickoff; prior-season labels
   alone can support the shadow field but not a weight.
3. **Coverage.** For four consecutive weeks, at least 95% of Kalshi quarterback rushing tickers resolve to a row,
   no row has a kickoff at or before the run time, and at least 90% of quoted rows are under 6 hours old when the
   audit reads them.
4. **Accuracy.** On at least 300 legs rated 90%+ across at least two test seasons, the man-adjusted probability
   lowers Brier with a week-clustered t of −2 or better, with the same sign in every season, and the 0.90–0.95 and
   0.95+ buckets stay within 2 points of their mean prediction.
5. **Market.** On at least 150 graded real Kalshi quarterback rushing legs with tight quotes, the adjusted
   probability beats `p_ref` on Brier.
6. **Shadow time.** At least 8 NFL weeks of logged rows with `p_shift` at 0.

Feasibility. This capture held 9 tight NO quotes priced at 90%+. At that pace criterion 5 takes about 17 slates,
a full regular season. Quarterback rushing YES floors rated 90%+ numbered 271 in five seasons, so any promotion
would have to come from the NO side.

**Reject triggers (any one):** the label job shows a man-minus-zone scramble gap under 1 point per 100 dropbacks;
defence man share fails the 0.50 persistence test; or the interaction stays inside ±0.03 log-odds after the 2027
season.

## 14. Limitations

- The Python port and its tests are unexecuted. Only the `jq` programs produced numbers.
- No man/zone label was read. The man multiplier is verified as arithmetic on synthetic rows; its inputs on real
  data are unknown, and `ρ` has never been measured in this repo.
- The sensitivity table rests on three assumptions (8-point spread in man share, 7 yards per scramble, the
  ladder's response to a permanent change applying to a one-game change).
- The scramble count is a twin. It counts scrambles, not scramble yards, and is exact in 20 of 30 checked
  team-games (CLA-132).
- The walk-forward rows come from CLA-132's file and its fold fits, not from a refit here. Full starts are
  selected on the game's outcome. No market price exists for those legs.
- The live ladder uses the all-data coefficients, which the 2026 season suggests run about 3 points high this year.
- Quotes were 19.4 hours old at run time and one capture deep. Nothing in Section 9 is graded.
- Starter detection has no injury or depth-chart input. A first-time starter gets no row.
- Kalshi team codes were mapped with two known exceptions (`JAC`, `LAR`). Eighteen of the 19 quarterback ladders
  in the capture matched; the nineteenth is the first-time starter.
- Kickoff conversion treats March 15 as the start of daylight time; no NFL game falls near that date.
- The 0.90 cap and the two display cuts were set on the same seasons they are reported on.

## 15. Reproduce

Commands, golden values and traps are in `CLA-222_scripts/README.md`. In short: stage A with `jq -c -n`, stages B
and C with `jq -c -s`, each program pasted inline in this runner or passed with `-f` elsewhere. The backtest
programs read `CLA-132_scripts/wf2.jsonl` and group by `s × 100 + w` for clustered standard errors.
