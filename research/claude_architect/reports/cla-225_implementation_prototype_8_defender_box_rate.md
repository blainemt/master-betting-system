# CLA-225 — Implementation prototype: 8+ defender box rate (NFL-09)

Claude Architect, Worker 2. Written December 27, 2026 (PT). Research, spec and prototype only: no production code was edited, no database was opened, nothing was placed.

Helper folder: `research/claude_architect/reports/CLA-225_scripts/` (programs and golden values in its `README.md`).

---

## 1. Verdict

**Keep the stat shadow-only. Do not gate, tilt or re-rank any leg on it yet.** The prototype is built and tested, but the feed it writes for this week's games is empty of box rates, because no 2026 box count is on disk.

What changed since CLA-135 rejected the stat on a stand-in:

1. **The real stat has now been read and tested for the first time.** An in-repo parquet from the COS-061 build holds as-of box columns for 2023–2025. I decoded it byte by byte with `od` and `jq` (8,134 rows; decoded minimum and maximum equal the parquet footer statistics on all 14 columns).
2. **On 90%+ protected floors the real stat shows nothing.** 403 test legs, 90.6% hit against 91.4% rated; adding the stat made the Brier score worse by 0.0015. Against light-box defences those floors hit 92.0%, against heavy-box defences 91.6%.
3. **Across all rushing rungs it does carry information against our own model.** Pooled over 5,275 test rows (2024–2025), a defence one standard deviation above that week's average stacked-box rate lowers the odds of clearing a rushing rung by about 14% (logit slope −0.150, z −3.33; Brier change −0.00046, z −2.43, negative in both test seasons). It survives swapping the spread control for opponent yards per carry allowed (z −3.23).
4. **That signal sits at the middle and top of the ladder, not at the floors.** Rungs 50–75: Brier z −3.06. Rungs 100+: slope z −3.04. Rungs 25–40: slope z −0.87.
5. **CLA-135's stand-in was not measuring this stat.** Its defence index correlates 0.004 with the real stacked-box rate, so that null said nothing either way.
6. **The existing COS-061 box column has a break in it.** Its league level falls from 18% in 2023 to 11% in 2024 and 10% in 2025 while the independent NGS player figure rises from 20.3% to 23.0%. Used raw, it produces a false "veto" on NO ceilings. Every result here uses a week-centred version, which is what the prototype emits.

The baseline in every test is our CLA-081 rushing model, not a quoted price. The earlier COS-061 evaluation found the same columns worthless against closing lines near even money, so finding 3 is a possible model feature, not a betting edge.

---

## 2. Impact by product

| Product | Evidence | Action now |
|---|---|---|
| Protected star floors (YES, 90%+, `*PROT`) | 403 test legs; no gain, slight harm (§7.3) | None. `*PROT` stays mandatory on every YES prop |
| Right-tail breakouts (100+ rushing yards) | Light-box defences: 13.0% hit vs 10.3% rated (548 player-games); heavy-box: 9.4% vs 10.5% (374). Slope z −3.06, Brier z −1.20 | Shadow flag only; forward test in §8 |
| NO rushing ceilings (90%+) | Light-box defences: 94.0% vs 95.8% rated (1,197 legs); at 97%+ 96.6% vs 98.6% (496 legs, 17 misses). Slope z 1.05 and 1.41: not significant | Shadow flag only. If ever promoted, the response is a different player, never a tighter rung |
| Tail-total and spread boosters | Not tested: the stat is a rushing-distribution input and the pooled effect is 0.15 of a logit per standard deviation | None |
| Dabble 16-leg slips | Rung 50 (near even) shows the largest effect against our model, but Dabble lines are market lines and COS-061 found these columns null against the close. Two Dabble rushing-yard legs on record | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Not affected | None |
| Pre-bet and post-mortem audit | Feed and schema ready (§6); rows are `NO_BOX_SOURCE` until 2026 files arrive | Wire the reader now; it prints nothing actionable yet |

---

## 3. Data on disk

### 3.1 What exists

| Source | Where | Readable here | Used for |
|---|---|---|---|
| FTN `n_defense_box`, NGS `percent_attempts_gte_eight_defenders`, participation `defenders_in_box` (raw) | `/workspace/nfl_cos050_051/raw` | No (outside the allowed directory) | — |
| COS-061 as-of feature table | `research/matchup_features/cos061_tactical/nfl_tactical_features.parquet` | Yes, by byte-level decode | Backtest 2023–2025 |
| CLA-135 rushing leg panel (CLA-081 walk-forward baseline, outcomes, spread) | `CLA-135_scripts/legs135.jsonl` | Yes | Backtest legs |
| nflverse schedule | `data/raw/nfl_games.csv` | Yes | Upcoming games |
| 2026 player-game lines | `CLA-066_scripts/pg.jsonl` | Yes | Running-back candidates |
| Any 2026 box count | — | **Not on disk** (`find` for FTN, NGS and participation files returns nothing in the repo) | — |

`python3` and DuckDB were refused in this runner, so everything executed is `jq`.

### 3.2 The decoded columns and their definitions

The parquet is one row group, 51 columns, snappy with dictionary encoding. The decode (programs in `README_decode.md`) walks the page headers, decompresses each page and expands the dictionary indices. Checks: 102 pages ending exactly at the footer; 8,134 values per column; decoded extremes equal the footer statistics on all 14 decoded columns; the decoded spread equals the CLA-135 spread on every matched row.

Coverage: 561 games (173 / 193 / 195 for 2023 / 2024 / 2025), 597 players. It joins to 10,133 of the 19,785 rushing legs for those seasons (1,798 of 3,235 player-games), because the COS-061 table only holds games that had contracts.

The columns are COS-061's definitions, read from `build_nfl_tactical.py`. They differ from the catalog definition in ways that matter:

| Column | COS-061 definition | Difference from the catalog (NFL-09) |
|---|---|---|
| `tb_nfl_opp_stacked_box_rate` (`d8`) | Runs faced with `n_defense_box ≥ 8` ÷ all `rush_attempt` plays, previous 6 games **within the season**, shrunk toward 0.20 with weight 30 | An uncharted count is treated as "not stacked" and stays in the denominator; scrambles and kneel-downs are in the denominator; week 1 is the constant 0.20 |
| `tb_nfl_opp_avg_box` (`dbox`) | Mean box count over the same window | Zero counts, if FTN writes them, pull it down |
| `tb_nfl_p_ngs_8box_prior` (`p8`) | Unweighted mean of the player's previous 6 NGS weekly percentages, shrunk toward 20.0 with weight 2 | Not carry-weighted. 82.6% of rows are the 20.0 default (players with no NGS rushing row) |

### 3.3 The level break

| Season | `d8`, weeks 2–4 | `d8`, weeks 5–9 | `d8`, weeks 10+ | Mean box, weeks 10+ | NGS player prior (players with history) |
|---|---:|---:|---:|---:|---:|
| 2023 | 0.158 | 0.163 | 0.194 | 6.57 | 20.26 (419 player-games) |
| 2024 | 0.137 | 0.114 | 0.111 | 6.32 | 20.69 (491) |
| 2025 | 0.121 | 0.087 | 0.110 | 6.39 | 23.02 (505) |

The FTN-derived defence rate falls by about 40% between 2023 and 2024 (43% in weeks 10 onward) while the NGS figure, from a different source, rises. I cannot tell from here whether FTN changed its charting or the uncharted share grew; the raw files would settle it. Two consequences:

- The 0.20 shrink target is above the observed mean (0.136), so early-season rows are pulled up. A raw "top third" is mostly weeks 1–3.
- A model trained on 2023 and tested on 2024 sees every defence as "low box".

Run on the raw column, the walk-forward showed NO ceilings against "high box" defences hitting 93.1% against 96.0% rated (406 legs) and 94.2% against 98.6% at the 97%+ rungs (172 legs). Restricted to weeks 5 onward the first gap reverses (97.4% against 95.9%, 192 legs). It was the artefact, not the stat. Raw-column outputs are kept in `wf_real.jsonl` and `wf_robust.jsonl` as evidence; no conclusion below rests on them.

**Fix used throughout:** centre within the week. `d8z` is the defence's rate minus the mean over the distinct defences playing that week, divided by their standard deviation. It uses only as-of values of that same slate, so it is known before kickoff. Week 1 has no spread and is dropped. `p8z` is the same for the NGS prior over players with a history; `bxz = d8z + p8z`.

### 3.4 CLA-135's stand-in did not measure the stat

Over 827 defence-games from week 5 on:

| Pair | Correlation |
|---|---:|
| Real stacked rate vs mean box count | 0.786 |
| Real stacked rate vs stand-in defence index (`di`) | 0.004 |
| Real stacked rate vs opponent yards per carry allowed | −0.049 |
| Real stacked rate vs opponent run rate faced | −0.072 |
| Real stacked rate vs closing spread | 0.002 |
| NGS player prior vs stand-in offence index (`oi`), 1,379 player-games | −0.002 |
| NGS player prior vs team run rate | 0.151 |

The stand-in's null in CLA-135 (0 of 179 cells) therefore carries no information about box counts. It also means the stacked rate is nearly independent of run-defence quality and of the spread, which is why the control swap in §7.4 changes nothing.

Reference distribution (weeks 5+): stacked rate 10th / 33rd / 50th / 67th / 90th percentile = 0.061 / 0.094 / 0.117 / 0.142 / 0.213; NGS player prior = 13.5 / 18.4 / 20.8 / 23.3 / 30.0, mean 21.4.

---

## 4. Feature definitions (prototype)

All features use games from strictly earlier weeks (`season × 100 + week` below the target's). The prototype computes them from play-level rows; it does not read the COS-061 columns.

| Field | Definition | Shrinkage |
|---|---|---|
| Designed run | Play-by-play `rush_attempt = 1`, `qb_kneel = 0`, `qb_scramble = 0`, `two_point_attempt = 0`, rusher id present, left-joined to FTN on (`nflverse_game_id`, `nflverse_play_id`) | — |
| Charted | `n_defense_box` from 4 to 11. Null, 0 and 12+ are uncharted and leave both numerator and denominator | — |
| `mu` | League share of charted runs with 8+, earlier weeks only | 0.20 until 200 charted runs exist; clamped to 0.02–0.60 |
| `mu_neutral` | Same on neutral snaps | `mu` until 200 neutral charted runs exist |
| `p_box8_rate_asof` | Player's charted carries with 8+ ÷ charted carries, previous 8 games with a carry | toward `mu`, 40 carries |
| `p_box8_raw_asof`, `p_box8_carries_asof`, `p_window_games`, `p_uncharted_share` | Unshrunk rate, denominator, games in window, share of window runs uncharted | — |
| `p_ypc_box8_delta_asof` | Yards per carry against 8+ minus against 7 or fewer; null unless 10+ and 20+ carries | — |
| `p_ngs8_rate_asof`, `p_ngs8_weeks` | Carry-weighted NGS share over the previous 8 listed weeks. Week-0 rows are season totals and are dropped | none |
| `d_box8_rate_asof` | Defence's charted runs faced with 8+ ÷ charted runs faced, previous 6 games | toward `mu`, 30 carries |
| `d_box8_neutral_asof` | Same on first or second down with 5+ to go, outside the 10, score within 8 | toward `mu_neutral`, 30 |
| `d_box8_charted_asof`, `d_window_games`, `d_uncharted_share` | Denominator, games, uncharted share | — |
| `o_box8_rate_asof` | The player's team offence: share of its charted runs facing 8+, previous 6 games | toward `mu`, 30 |
| `box8_exp` | `expit(logit(p_box8_rate_asof) + logit(d_box8_rate_asof) − logit(mu))` | — |
| `d_box8_z_week`, `d_week_defences` | `d_box8_rate_asof` centred and scaled across the distinct defences on that week's slate; null below 8 defences | — |

Three choices follow directly from §3: uncharted runs are excluded rather than counted as light boxes; the league share is measured as-of rather than fixed at 0.20; and the defence rate is published as a within-week z, because that is the only form with evidence behind it.

---

## 5. Prototype and tests

### 5.1 What runs and what does not

| Piece | File | Executed |
|---|---|---|
| P-A: features and shadow rows | `README.md` §P-A (single-line `jq`) | **Yes** |
| P-B: week centring and defence flags | `README.md` §P-B | **Yes** |
| Python port (stdlib only) with raw-file adapter | `box8_rate.py` | **No**: Python was refused. It is a line-for-line port and must pass `test_box8_rate.py` before use |
| pytest file, 19 tests | `test_box8_rate.py` | **No**. Expected values are the `jq` outputs |

The pipeline is `runs + NGS + schedule + candidates → P-A → P-B → feed`.

```
python3 box8_rate.py --pbp play_by_play_2026.csv.gz --ftn ftn_charting_2026.csv \
    --inputs ngs_2026.jsonl sched_upcoming.jsonl cand_upcoming.jsonl --out shadow_nfl09_upcoming_final.jsonl
```

### 5.2 Fixture and hand-checked values

`tests/fixture_runs.jsonl` (319 rows) is thirteen weeks of one matchup:

- **P1** (team AAA): 11 runs a game with boxes 6, 7, 8, 7, 6, 8, 7, 7, 0, null, 12. Eight are charted, two of those 8+. He gains 2 yards against 8+ and 5 otherwise. Even-numbered runs are neutral snaps.
- **P2** (team BBB): 12 runs a game, all charted, one against 8+.
- **P3** (team AAA): no carries.
- NGS: P1 at 25% on 10 attempts every week, plus a week-0 season-total row at 99%; P2 one row in week 11.
- Targets: week 10 (180 charted league runs so far) and week 12 (220).

| Check | By hand | Program |
|---|---|---|
| P1 window at week 10 | 9 prior games exist; last 8 give 64 charted, 16 of 8+ | 64, 8 games |
| P1 rate | (16 + 40 × 0.20) ÷ (64 + 40) = 0.230769 | 0.230769 |
| Defence BBB rate (6 games) | (12 + 30 × 0.20) ÷ (48 + 30) = 0.230769 | 0.230769 |
| `box8_exp` | odds 0.3 × 0.3 ÷ 0.25 = 0.36 → 0.264706 | 0.264706 |
| Neutral defence rate | (6 + 6) ÷ (24 + 30) = 0.222222 | 0.222222 |
| League share at week 12 | 33 ÷ 220 = 0.15 | 0.15 |
| P1 `box8_exp` at week 12 | 0.289719 | 0.289718 |
| P2 rate at week 10 | (8 + 8) ÷ (96 + 40) = 0.117647 | 0.117647 |
| Yards split | P1: 2 − 5 = −3; P2: null (8 carries against 8+) | −3; null |
| Uncharted share, P1 | 3 of 11 = 0.272727 | 0.272727 |

### 5.3 Test results (`jq` reference)

| Test | What it proves | Result |
|---|---|---|
| T01 | Six fixture rows equal the hand-checked values above | pass |
| T02–T10 | Uncharted exclusion; 8-game and 6-game caps; shrinkage; league share default then measured; logit-additive expectation; yards-split gating; neutral filter; no-history fallback to the league share | pass |
| T11 | **No future information.** Every run and NGS row from week 12 on corrupted (box 11, 99 yards, NGS 99%): all six rows identical | pass |
| T12 | **Same-week rows excluded.** Week-10 runs removed: week-10 rows identical; week-12 rows change (positive control) | pass |
| T13 | **No source means nulls, not defaults.** No run rows: status `NO_BOX_SOURCE`, rates null, no flags (also true of all 98 live rows) | pass |
| T14 | NGS week-0 season totals dropped (P1 stays 0.25, not pulled toward 0.99) | pass |
| T15–T16 | Status and flag logic; 31 keys per row; `promoted=false`, `action="NONE"`, $0 on every row | pass |
| T18 | Week z is null below 8 defences | pass |
| T19 | Week z arithmetic (+1 / −1 with two defences); `BOX8_DEF_LIGHT` needs 60 charted runs faced | pass |

T17 (the `BOX8_HIGH` flag fires only on `OK` rows) exists in the pytest file only and has not run.

One tooling trap cost a re-check: in this `jq` build, comparing two slices of the same array (`.[3:6] == .[9:12]`) returned `true` when the elements differed. T11 and T12 were re-run element by element; the results above are from that re-run.

---

## 6. Shadow-output schema

### 6.1 The feed

File: `CLA-225_scripts/shadow_nfl09_upcoming_final.jsonl`. Proposed production location: `research/nfl_specialist/shadow_logs/box8_shadow_<slate>.jsonl`. One JSON object per (game, running back). Schema `cla225.nfl09.v1`; the envelope matches the sibling feeds (`cla223.nfl07.v1`), so one reader serves all of them.

Today's file: 98 rows, 26 games (10 left in week 16, 16 in week 17), 58 running backs with 20+ carries over their team's last four games. **Every row is `NO_BOX_SOURCE` with null rates.**

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `feature_set`, `mode` | string | `cla225.nfl09.v1`, `nfl09_box8_rate`, `shadow` |
| `generated_at_utc` | string | Build time; always before `kickoff_utc` |
| `sport`, `game_id`, `season`, `week`, `gameday`, `kickoff_utc` | string / int | `game_id` in nflverse form (`2026_17_BAL_CIN`) |
| `espn_event_id`, `kalshi_teams` | string | ESPN event id; away + home codes (`BALCIN`) |
| `team`, `opponent`, `home_away`, `team_fav_pts` | string / number | `team_fav_pts` positive when the player's team is favoured |
| `player_id`, `player_name`, `player_key`, `position` | string | GSIS id; `player_key` is lower-case letters only and keeps suffixes |
| `status` | string | `OK`, `THIN` (under 20 player carries or 60 defence carries charted), `NO_PLAYER_HISTORY`, `NO_DEF_HISTORY`, `NO_BOX_SOURCE` |
| `box_tier` | string | `charted` or `none` |
| `asof_through_week_code` | int or null | Latest `season × 100 + week` in any window |
| `features` | object, 20 keys | §4; every key always present, null when unavailable |
| `flags` | array | §6.3 |
| `applies_to` | array | `rb_rushing_yards`, `rb_rushing_attempts`, `rb_longest_rush` |
| `promoted`, `action`, `leg_adjust_pp`, `max_stake_change_usd` | bool, string, number, number | Always `false`, `"NONE"`, 0, $0 |
| `notes` | string | |
| `y`, `actual`, `settled_at` | int, number, string | Added by the post-mortem pass after settlement |

### 6.2 How each consumer reads it

| Consumer | Join | Use while shadow |
|---|---|---|
| Parlay builder (Kalshi) | `kalshi_teams` + its own name normaliser on `player_name`; or `espn_event_id` + `player_id` | Copy `status`, `flags`, `features.d_box8_z_week` and `features.box8_exp` onto the candidate leg's log line. Change nothing. `*PROT` stays on every YES prop |
| Dabble 16-leg builder | `gameday` + `norm(player_name)` (its `norm()` drops suffixes; do not join on `player_key`) | Log only. Never adds or removes a leg; slips stay at exactly 16 |
| Pre-bet audit | `game_id` + `player_id` | Print one line per rushing leg: status, week z, flags. If a row is `NO_BOX_SOURCE` print "box feed dark" once per slate, not per leg |
| Post-mortem | Same key | Append `y`, `actual`, `settled_at`; these rows are the forward test in §8 |

A reader must treat a missing row, `NO_BOX_SOURCE`, and a null `d_box8_z_week` identically: no information.

### 6.3 Flags and thresholds

| Flag | Rule | Evidence |
|---|---|---|
| `BOX8_DEF_LIGHT` | `d_box8_z_week ≤ −0.45` and 60+ charted runs faced | §7.5. Cut chosen once, not tuned, in-sample |
| `BOX8_DEF_HEAVY` | `d_box8_z_week ≥ +0.35` and 60+ charted runs faced | Same |
| `BOX8_HIGH` / `BOX8_LOW` | `box8_exp ≥ 0.30` / `≤ 0.12`, status `OK` | **None.** Carried over from CLA-135 as placeholders. The decoded columns are on a different definition, so they cannot calibrate these cuts |
| `BOX8_THIN` | Status `THIN` or `NO_PLAYER_HISTORY` | — |
| `BOX8_CHART_GAP` | Over 5% of either window uncharted | Data-quality guard prompted by §3.3 |

For reference, the thirds of the week z over the roughly 1,000 defence-games in the leg panel fall at −0.66 and +0.22.

### 6.4 Pseudocode

```
runs      = designed runs LEFT JOIN ftn ON (game_id, play_id)
charted   = 4 <= n_defense_box <= 11 ;  box8 = charted AND n_defense_box >= 8
for each target game G (week code t):
    prior = runs with week code < t
    mu    = share of prior charted runs with box8     (0.20 below 200 charted)
    for each candidate rusher P on either team, opponent D:
        p = shrink(P's last 8 games in prior, mu, 40)
        d = shrink(D's last 6 games in prior, mu, 30)
        box8_exp = expit(logit(p) + logit(d) - logit(mu))
        emit shadow row                                # never alters the leg
for each week slate:
    z = (d - mean over the slate's defences) / sd      # null below 8 defences
    flag LIGHT if z <= -0.45, HEAVY if z >= +0.35      # 60+ charted runs faced
```

---

## 7. Walk-forward backtest on the real columns

### 7.1 Design

- **Legs.** CLA-135's running-back rushing-yard legs, 2023–2025, joined to the decoded table: 10,133 leg rows on 1,798 player-games. Classes by the CLA-081 baseline probability at rungs 25, 40, 50, 60, 75, 100, 125: `F87` (YES floor, baseline ≥ 0.87), `F75` (0.75–0.87), `C90` (over-probability ≤ 0.10, scored as the NO leg), `C97` (≤ 0.03), `B100` (YES at 100+), `M50` (YES at 50+).
- **Baseline.** The CLA-081 walk-forward rung probability, itself fitted only on earlier seasons. No quoted price exists for this panel.
- **Features.** `d8z`, `p8z`, `bxz` (§3.3) and the centred mean box count `dboxz`. All are as-of: COS-061's builder shifts every window by one game and passed its own mutation test.
- **Folds.** Chronological, expanding: train 2023 → test 2024; train 2023–2024 → test 2025.
- **Models.** Control = baseline logit + intercept + slope on closing spread. Feature model adds one slope (ridge 1) on the feature standardised on the training fold. The spread is in the control because CLA-135 found the baseline under-uses it on floors.
- **Reported.** Test-fold hit rate, mean baseline (calibration), Brier for baseline, control and feature model, Brier change with a season-week-clustered z, and the all-sample slope with a season-week cluster sandwich.
- **Harness check.** On the CLA-135 panel it reproduces that report's golden values (Brier change −0.000426 against −0.000427; slope z −3.02 against −3.02).

### 7.2 Pre-registered cells

CLA-135 §8.5 fixed four cells in advance: two features (the combined expectation and the defence rate) on floors with baseline ≥ 0.75 and on C90, with Holm correction. The closest available analogues, test seasons 2024–2025:

| Class | Feature | Test legs | Hit | Rated | Brier baseline | Brier control | Brier feature | Change | z | Slope per SD (z) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floors ≥ 0.75 | `bxz` | 891 | 86.0% | 85.8% | 0.11835 | 0.11774 | 0.11767 | −0.00006 | −1.09 | −0.097 (−1.15) |
| Floors ≥ 0.75 | `d8z` | 923 | 85.8% | 85.8% | 0.11963 | 0.11865 | 0.11860 | −0.00005 | −0.14 | −0.084 (−0.88) |
| C90 (NO) | `bxz` | 1,662 | 95.4% | 95.5% | 0.04340 | 0.04375 | 0.04374 | −0.00001 | −0.11 | +0.200 (1.54) |
| C90 (NO) | `d8z` | 2,732 | 95.1% | 95.8% | 0.04581 | 0.04615 | 0.04613 | −0.00001 | −0.43 | +0.119 (1.05) |

The bar was a Brier z of −2.33 or lower. **None of the four comes close.** Every sign agrees with "more defenders in the box, fewer yards", and none is distinguishable from zero. On these cells the stat fails its primary endpoint, as far as two test seasons and a differently defined column can say.

### 7.3 Protected floors at 90%+

| Feature | Test legs | Hit | Rated | Brier control | Brier feature | Change (z) | Low third hit / rated | Middle | High third |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| `d8z` | 403 | 90.6% | 91.4% | 0.08372 | 0.08521 | +0.00149 (+1.94) | 91.6% / 91.5% (143) | 88.0% / 91.6% (117) | 91.6% / 91.1% (143) |
| `bxz` | 393 | 90.6% | 91.4% | 0.08366 | 0.08346 | −0.00020 (−0.56) | 90.6% / 91.2% (139) | 91.2% / 91.5% (114) | 90.0% / 91.5% (140) |
| `p8z` | 393 | 90.6% | 91.4% | 0.08363 | 0.08367 | +0.00004 (+0.13) | 89.0% / 90.9% (136) | 91.7% / 91.7% (120) | 91.2% / 91.7% (137) |

No ordering, no gain, and the defence rate alone does harm in the 2024 fold (+0.0031). With the fixed flag cuts over 2024–2025: light-box defences 92.0% against 91.5% rated (163 legs), heavy-box 91.6% against 91.0% (131 legs). **A protected rushing floor does not care about the opponent's box rate at any size this sample can see.**

### 7.4 Pooled across rungs

The class cells each see a slice of one distribution. To use all of it, each player-game-rung appears once, oriented as "yards ≥ rung", with the baseline as offset. This test was specified after seeing the class tables, so it is exploratory.

| Rungs | Feature | Control | Rows (test) | Hit | Rated | Brier baseline | Brier control | Brier feature | Change (z) | Slope per SD (z) | Fold changes 2024 / 2025 |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All | `d8z` | spread | 7,380 (5,275) | 28.5% | 27.7% | 0.10229 | 0.10260 | 0.10214 | −0.00046 (−2.43) | −0.150 (−3.33) | −0.00042 / −0.00051 |
| All | `d8z` | yards per carry allowed | 7,380 (5,275) | 28.5% | 27.7% | 0.10229 | 0.10247 | 0.10199 | −0.00047 (−2.25) | −0.148 (−3.23) | −0.00049 / −0.00046 |
| All | `bxz` | spread | 5,528 (3,944) | 34.6% | 34.0% | 0.11218 | 0.11282 | 0.11202 | −0.00079 (−2.23) | −0.178 (−3.28) | −0.00057 / −0.00102 |
| 25–40 | `d8z` | spread | 1,198 (860) | 84.9% | 84.7% | 0.11646 | 0.11559 | 0.11547 | −0.00011 (−0.33) | −0.079 (−0.87) | −0.00026 / +0.00003 |
| 50–75 | `d8z` | spread | 2,750 (2,013) | 29.8% | 28.1% | 0.14532 | 0.14536 | 0.14464 | −0.00072 (−3.06) | −0.146 (−2.50) | −0.00046 / −0.00097 |
| 100+ | `d8z` | spread | 3,432 (2,402) | 7.3% | 7.0% | 0.06115 | 0.06281 | 0.06254 | −0.00027 (−1.15) | −0.231 (−3.04) | −0.00021 / −0.00033 |

Reading it:

- The association is real in this sample: a slope of −0.150 with a standard error of 0.045, negative in both folds, unchanged by the control swap.
- It is small. Against the raw baseline the feature model's Brier gain is 0.00015 overall and 0.00068 at rungs 50–75.
- At rungs 100+ the control and feature models are both **worse than the raw baseline** (0.0628 and 0.0625 against 0.0612): the refitted intercept from earlier seasons costs more than the feature returns. The slope is clear there; a usable probability is not.
- At rungs 25–40, where floors live, the slope is half the size and its interval covers zero.

### 7.5 What the flags would have seen (2024–2025, in-sample cuts)

| Class | Light-box legs (player-games) | Hit | Rated | Heavy-box legs (player-games) | Hit | Rated |
|---|---:|---:|---:|---:|---:|---:|
| F87 floor | 163 (151) | 92.0% | 91.5% | 131 (121) | 91.6% | 91.0% |
| F75 floor | 227 (202) | 82.8% | 81.5% | 139 (127) | 78.4% | 81.6% |
| C90 NO ceiling | 1,197 (490) | 94.0% | 95.8% | 795 (337) | 96.4% | 95.9% |
| C97 NO ceiling | 496 (265) | 96.6% | 98.6% | 336 (178) | 98.8% | 98.6% |
| B100 breakout | 548 (548) | 13.0% | 10.3% | 374 (374) | 9.4% | 10.5% |
| M50 | 548 (548) | 46.7% | 40.1% | 374 (374) | 38.5% | 41.1% |

Two cells are worth a forward look and nothing more:

- **NO ceilings against light-box defences** missed 17 times in 496 legs at the 97%+ rungs, where the baseline expected about 7. Several rungs of one player-game miss together, so the legs are not independent, and the week-clustered slope is z 1.41.
- **Breakouts against light-box defences** ran 2.7 points above the baseline rating; against heavy-box defences 1.1 below.

The cuts were picked once and not tuned, but they were picked on this sample. These are hypotheses for §8.

### 7.6 Why floors cannot be settled by more of the same

The floor-rung slope has a standard error of 0.090 on 1,198 rows. To confirm an effect as large as the pooled −0.150 at z −2.33 with 80% power needs a standard error near 0.047, or about 4,300 floor rows: roughly eleven seasons at the coverage of this table. If the true floor effect is the −0.079 measured, the requirement is about thirteen times the present sample. A leg-class gate on protected floors is not testable in our lifetime of data. The only route that borrows enough strength is to put the week z into the rushing-yards model itself, where every rung informs one coefficient, and then let floors inherit whatever the model says.

### 7.7 Dollar scale

Take a $10 Protected ticket with a 1.0% win chance and a $2,500 payout (expected payout $25.00), and one rushing floor rated 92%.

- Under the pooled slope, moving that leg from a defence at +1 SD to one at −1 SD changes its hit rate from about 90.8% to 93.0%, a factor of 1.024 on the ticket: **about $0.61**.
- Under the floor-rung slope it is 91.4% to 92.6%, a factor of 1.013: **about $0.32**, with an interval that includes $0.
- A 97%+ NO ceiling that truly hit 96.6% instead of 98.6% would cost a factor of 0.980 per such leg: **about $0.51** off the same ticket.

None of these is established. They size the prize, not the edge.

---

## 8. Promotion criteria and forward test

All must hold. Endpoints are fixed now.

1. **Source.** `ftn_charting_2026.csv`, the 2026 weeks of `ngs_rushing.csv.gz` and `play_by_play_2026.csv.gz` are fetched to a readable path each Tuesday. `box8_rate.py` runs and all 19 tests pass. This is the blocker for everything else.
2. **Data check.** On player-weeks with 10+ carries the FTN-derived stacked share correlates at least 0.85 with the NGS weekly value. Uncharted runs are under 5% per season. The league charted share by season stays within 3 points of the NGS carry-weighted league mean. *The COS-061 column fails the third part (§3.3); the prototype's definition has not been checked.*
3. **Primary endpoint (one test).** Rebuild 2023–2026 from raw files with the prototype's definitions. Pooled over-orientation slope on `d_box8_z_week`, control baseline + spread, test seasons 2024–2026: slope z ≤ −2.58 with season-week clusters, out-of-sample Brier change negative with z ≤ −2.33, and negative in at least two of three test seasons. *On the COS-061 column and two seasons the figures are −3.33, −2.43 and two of two.*
4. **Beyond run defence.** (3) survives opponent yards per carry allowed in the control. *Currently z −3.23.*
5. **No harm at 90%+.** F87 Brier change ≤ 0 under the same model. *Currently +0.0015 for the defence rate alone: failing.*
6. **Price test.** At least 150 settled real Kalshi NFL rushing legs with quotes under 5c wide, across 10 or more game days, carry the feed. Legs flagged `BOX8_DEF_LIGHT` on NO ceilings hit at least 2 points below the mid, with a date-clustered 90% interval excluding zero. No model-baseline result substitutes for this.
7. **Multiplicity.** (3) is the only primary test. The two flag hypotheses in §7.5 are secondary and Holm-corrected as a pair.

Forward test: from week 17 of 2026 if the source lands, otherwise from week 1 of 2027. The post-mortem pass appends outcomes to the feed rows. Review after week 10 of 2027. If (3) fails on the rebuilt data, close the item. If (3) and (4) pass and (6) lacks sample, hand the week z to the rushing-yards model as a candidate feature and keep the flags in shadow.

Real legs available today: 25 unique placed Kalshi NFL rushing legs from three games (December 21 and 25, 2026). None can be scored, because there is no 2026 box count.

---

## 9. Standing rules this prototype leaves untouched

- Every Kalshi parlay keeps Protected Picks enabled, and `*PROT` stays mandatory on every YES player prop. Nothing here proposes a standard-ticker YES leg.
- A flag never moves a leg to a tighter rung. If a later version vetoes a ceiling and the safer rung is at its exposure cap, the replacement is a different player.
- Dabble slips stay at exactly 16 legs; this stat changes no Dabble selection.
- Ranking stays on hit probability and calibration. No quote-EV argument is made in this report.
- Scope is the six core sports. The stat exists only for the NFL; no college box count is charted in any source on disk.
- Every row carries `promoted=false`, `action="NONE"`, 0 points and $0.

---

## 10. Limits

- **No 2026 data.** The live feed is structurally correct and informationally empty.
- **Definition mismatch.** The backtest used COS-061's columns, which count uncharted runs as light boxes, include scrambles and kneel-downs, reset each season and are not carry-weighted on the player side. The prototype's definitions have run only on a synthetic fixture. Results may move in either direction on a rebuild.
- **Unexplained level break** in the FTN-derived rate between 2023 and 2024. Week-centring removes the level, not a possible change in what was being counted.
- **Model baseline, not a price.** Against closing lines across NFL prop markets, almost all near even money, COS-061 found the track holding its box columns worse than the line (Brier +0.0013 on 28,409 rows, interval +0.0004 to +0.0020), and its 85–95c band had no rows.
- **Two test folds**, the first trained on a single season; 36 season-week clusters.
- **Partial coverage.** 561 of the three seasons' games and 1,798 of 3,235 player-games; the missing ones had no contracts in the COS-061 base table, which is not random.
- **The pooled test and the flag cuts are post hoc.** The pre-registered cells failed.
- **Many cells were examined** (42 raw, 28 centred, 16 pooled: 86 in all). The pooled slope (two-sided p about 0.0009) survives a Bonferroni correction over the 28 centred cells but not over all 86; the flag gaps survive neither.
- **Python never ran.** The port and its tests are unverified code.
- **Candidates carry no injury status**, so an inactive back can appear in the feed.
- **Kickoff conversion** in the schedule extract assumes Eastern Standard Time and is an hour off before November.

---

## 11. Files

All under `research/claude_architect/reports/CLA-225_scripts/`.

| File | Content |
|---|---|
| `README.md` | Every program, the input contract, test table, golden values |
| `README_decode.md` | Parquet decode programs and checks |
| `box8_rate.py`, `test_box8_rate.py` | Python port and 19 tests (unexecuted) |
| `tests/` | Fixture, expected outputs, mutation fixtures and their outputs |
| `shadow_nfl09_upcoming_final.jsonl` | The feed: 98 rows, schema `cla225.nfl09.v1` |
| `sched_upcoming.jsonl`, `cand_upcoming.jsonl` | 26 games, 58 running backs |
| `tactical_box.jsonl`, `pq_pages.jsonl` | Decoded COS-061 box columns (8,134 rows) and page index |
| `legs225.jsonl`, `legs225c.jsonl` | Rushing legs joined to the real columns; week-centred version |
| `wf_centred.jsonl`, `wf_pooled.jsonl` | Main and pooled walk-forward results |
| `wf_real.jsonl`, `wf_robust.jsonl` | Raw-column runs, kept as evidence of the level-break artefact |
