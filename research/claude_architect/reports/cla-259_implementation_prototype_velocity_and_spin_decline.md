# CLA-259: Implementation prototype — velocity and spin decline (MLB-05)

Claude Architect, Worker 2. Written 2026-12-27. Research and prototype only: no production code, database, bet, RFQ, daemon or git action was touched. Everything written is under `research/claude_architect/reports/` (this report and `CLA-259_scripts/`).

## Executive summary

- **A working prototype exists and ran on real data.** Four `jq` stages turn pitch or per-start velocity into as-of features, flags and a shadow feed. They ran on 19,174 starts (2023–2026) and on 28,034 real 2026 Kalshi strikeout quotes. This is the single-feature test that CLA-169 specified and could not run.
- **What ran and what did not.** The `jq` stages ran and produced every number here. The Python port (`velo_spin_decline.py`) and its unit tests were written against the `jq` outputs and **never executed**: this runner refuses `python3`.
- **The velocity change is real and it persists.** A starter's last-three-start fastball velocity, measured against his previous eight starts, predicts his next start's velocity with correlation 0.56 (slope 0.74). Flagged decliners (average −1.2 mph) were still −0.9 mph down in the flagged start.
- **It moves strikeouts, not innings.** Flagged decliners struck out 1.3 points fewer batters than their as-of rate (date-clustered z −3.6, four seasons). Batters faced did not move (+0.2 against +0.2 for unflagged). The catalog's "early removal" claim is not supported; its "reduced strikeouts" claim is.
- **Against the Kalshi mid it adds information in the middle of the ladder.** A tilt frozen on 2023–2025 outcomes lowered Brier on 24,339 real 2026 legs from 0.16088 to 0.16036 (date-clustered z −3.5, both halves of the season). The fitted slope is +0.26 log-odds per mph (z 4.9 clustered by date or by pitcher; a within-date placebo gives z 0.9).
- **It does nothing measurable for the legs we buy.** On 90%+ YES floors the tilt changed Brier by −0.00002 (z −0.2). Flagged floors hit 92.2% against a 92.5c ask on 77 legs; unflagged floors hit 92.2% against 92.6c. Using the tilt to demote floors would have discarded 166 floors that hit 94.0%.
- **One candidate veto, not yet proven:** NO ceilings on starters whose velocity is up. In 2026 they hit 88.2% against a 94.1c NO ask (161 legs, z −2.1); 2023–2025 outcomes show the same sign at a tenth of the size or less.
- **Verdict.** No gate, veto or probability change is promoted. The feed ships as shadow output for the pre-bet audit and post-mortem. Section 9 fixes the 2027 forward gates. Stakes at this stage: $0.

Standing rules are untouched: Protected Picks stay on, `*PROT` stays on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped ceiling rung means a different player, not a tighter rung.

Labels: **[V]** computed in this session from files on disk; **[F]** read from an earlier study's stored result; **[H]** reading or assumption; **[U]** could not verify.

---

## 1. What was built

All paths are under `research/claude_architect/reports/CLA-259_scripts/`.

| File | What it is | State |
|---|---|---|
| `stage_a_pitch_to_pv.jq` | Pitch rows → one row per game × pitcher × pitch type (counts, velocity and spin sums, first-half and last-half sums) | Ran on the one pitch-level day (4,424 pitches → 462 rows) |
| `stage_b_asof.jq` | Start rows → as-of features, league drift, z-scores, flags | Ran on the fixture and on all 19,174 starts |
| `stage_c_shadow.jq` | Features + candidate legs → shadow rows (`cla259.mlb05.velo_spin.shadow.v1`) | Ran on the fixture and on the 2026 replay (4,423 starter rows, 33,586 legs) |
| `velo_spin_decline.py`, `test_velo_spin_decline.py` | Python port of stages A–D and its unit tests | **Never executed** (`python3` refused) |
| `decode_stage1_zstd.jq`, `decode_stage2_layer.jq`, `README_decode.md` | zstd parquet decoder used to read the per-start velocity column | Ran; checked (section 2) |
| `pg_velo_2023..2026.jsonl` | Decoded pitcher-game rows: velocity, pitches, batters, strikeouts | 82,990 rows |
| `starts_slim.jsonl`, `starts_pooled.jsonl`, `features_pooled.jsonl`, `ev.jsonl` | Starts with outcomes and as-of priors; stage B input; stage B output; features joined to outcomes | 19,174 rows each |
| `legs259.jsonl` | 28,034 real 2026 Kalshi strikeout quotes joined to the features | |
| `shadow_mlb05_2026_replay.jsonl` | Graded shadow feed for every 2026 starter with quotes | 4,423 rows |
| `res_g1_g2.json`, `res_outcome_tails.json`, `res_legs_cells.json`, `res_legs_tilt.json`, `res_legs_robust.json` | Result files behind sections 5 to 7 | |
| `tests/fixture_starts.jsonl`, `tests/fixture_targets.jsonl`, `tests/golden_stage_b.jsonl`, `tests/golden_stage_c_shadow.jsonl` | Synthetic fixture (116 starts, nine pitchers) and the `jq` outputs the Python tests assert against | |
| `README.md`, `eval_programs.md` | Commands, inputs, evaluation definitions and the evaluation programs | Programs re-typed from the executed commands |

---

## 2. Data

| Need | Source | Note |
|---|---|---|
| Per-start fastball velocity, 2023–2026 | `research/freebuff_runs/fbq529_work/sc_agg/pg_*.parquet`, column `velo_fb` | zstd parquet. A fork decoded it with the CLA-255 `od` + `jq` zstd decoder. All 24 pages per file decompress to the header size; row counts match the footer. Rebuilt independently from the one pitch-level day, all 118 pitcher-games match to 4e-14 mph [V] |
| Starts, outcomes, as-of priors | `CLA-258_scripts/out/qh_starts.jsonl` (a sibling's Python output) | 19,174 starts. Priors are career-to-date in the window, shrunk: strikeouts per batter (50 batters), batters, outs and pitches per start (3 starts) [F, `qh3_index.py:228-231`] |
| Real Kalshi strikeout quotes, 2026 | `CLA-256_scripts/k_legs_2026.jsonl` (decoded from CLA-166's table) | 28,034 legs, 184 dates, 273 pitchers; bid and ask a median 15 minutes before first pitch; widths 5c or less; CLA-166 baseline model probability `B0` per leg [F] |
| Pitch-level velocity and spin by pitch type | `CLA-070_scripts/sc_slim.jsonl` | One day only (2025-07-04) |

Two limits carry through the whole report:

1. **`velo_fb` pools four-seamers and sinkers.** A pitch-mix shift moves it by 0.1 to 0.4 mph with no change in either pitch [F, CLA-169]. The clean per-pitch-type definition is implemented (stage A, `v_source: "pv"`) but has one day of data.
2. **Spin has no multi-season data.** The spin fields and the `SPIN_DOWN` flag are implemented and unit-tested, and have no validation of any kind.

Join quality [V]: 19,171 of 19,174 starts match a velocity row; strikeouts agree on every matched start; 570 starts have no usable velocity (null, or under 30 pitches).

---

## 3. Feature definitions

Unit of work: one probable starter on one slate date `D`. Every input is a start by the same pitcher on a date strictly before `D`. Relief outings are not starts and never enter. Missing stays missing.

| Field | Definition |
|---|---|
| `primary_fb_type` | Most-thrown of FF, SI, FC over the previous 11 starts (ties: FF, then SI, then FC). `FB` when only the pooled column exists |
| `v_start` | Mean release speed of that type in one start; missing under 12 such pitches (pooled source: missing under 30 total pitches) |
| `v_last` | `v_start` of the previous start, if it was within 60 days |
| `v_l3` | Mean `v_start` over the previous three starts that fall within 60 days; needs two |
| `v_base` | Mean `v_start` over starts 4 to 11 back, none older than 400 days; needs three |
| `d_l3_raw`, `d_last_raw` | `v_l3 − v_base`; `v_last −` mean of starts 2 to 9 back |
| `league_drift`, `league_drift_last` | Sum of the same raw change over all starters' starts on the previous 21 days, divided by (count + 60) |
| `d_l3`, `d_last` | Raw change minus league drift |
| `own_sd` | SD of the pitcher's `v_start` over the previous 11 starts, shrunk to 0.65 mph with weight 8 |
| `z_l3`, `z_last` | `d_l3 / (own_sd·√(1/n_recent + 1/n_base))`; `d_last / (own_sd·√(1 + 1/n_base))` |
| `spin_d_l3` | Same construction on mean spin rate, minus its own league drift |
| `bu_d_l3` | Same on spin ÷ velocity (separates a grip change from arm speed) |
| `fade_last` | First-half minus last-half mean velocity of the primary type in the previous start (up to 15 pitches each side, at least 8) |
| `fb_share_shift` | Primary type's share of FF + SI + FC pitches, recent window minus baseline |
| `days_rest` | Days since the previous start |

The 60-day rule means a pitcher has no reading at his first start of a season, a one-start reading at his second and a three-start reading from his third. That is deliberate: without it "last three starts" in April is last September.

Flags (thresholds are CLA-169's, fixed before any run):

| Flag | Rule |
|---|---|
| `VELO_DOWN` | (`d_l3` ≤ −1.0 mph and `z_l3` ≤ −2) or (`d_last` ≤ −1.5 mph and `z_last` ≤ −2) |
| `VELO_UP` | `d_l3` ≥ +1.0 mph and `z_l3` ≥ +2 |
| `SPIN_DOWN` | `spin_d_l3` ≤ −100 rpm and \|`d_l3`\| < 0.5 mph |
| `MISSING` | Neither change is computable. `missing_reason`: `NO_PRIOR_START`, `NO_FASTBALL_TYPE`, `FEW_RECENT`, `FEW_BASE` |
| `NONE` | Otherwise |

Two constants were measured here rather than assumed [V]:

- **Start-to-start SD of a starter's velocity:** median 0.64 mph (quartiles 0.51 and 0.75) over 205 pitchers with eight or more 2023 starts. From consecutive differences alone it is 0.50 mph. The 0.65 shrink target stands. CLA-169 could not measure this.
- **Calendar drift:** the raw three-start change averages −0.21 to −0.30 mph in April and +0.07 to +0.15 in June. After centring, April is −0.06 to −0.09. So about a quarter of the April effect survives, because the 21-day window is thin early (flag `THIN_DRIFT_WINDOW`).

Shadow tilt (strikeout legs only):

```
tilt_lo  = 0.25 × clamp(d_l3, −2.0, +2.0)          # log-odds per mph; 0 when d_l3 is missing
p_shadow = sigmoid(log_odds(p_base) + tilt_lo)      # YES legs; NO legs use − tilt_lo
p_gate   = min(p_base, p_shadow)                    # display only; see section 7.4
```

0.25 is the 2026 leg-level slope (0.263) rounded down. It is frozen for 2027.

---

## 4. Pipeline and pseudocode

```
Stage A   pitch rows                -> pv rows: game × pitcher × pitch type
Stage A2  pv rows (or pooled velo)  -> start rows {g, p, d, src, types: {FF: {n, v, spin, f, l}, ...}}
Stage B   start rows                -> feature rows (section 3) with flag
Stage C   feature rows + targets    -> shadow rows (section 8)
Stage D   shadow rows + box lines   -> graded shadow rows (result, per-leg hit, post-mortem tag)
```

```
for each probable starter P on slate date D (run when probables post; rerun 90 minutes before first pitch):
    prev   = P's starts with date < D, newest first
    type   = most-thrown of {FF, SI, FC} in prev[0:11]           # "FB" for the pooled column
    v[i]   = mean speed of `type` in prev[i], missing under 12 pitches
    recent = v[0:3] within 60 days of D;  base = v[3:11] within 400 days
    if count(recent) < 2 or count(base) < 3:  flag = MISSING (unless the one-start read exists)
    d_l3   = mean(recent) − mean(base) − league_drift(D)          # drift: previous 21 days, 60 pseudo-starts at zero
    own_sd = shrink(sd(v[0:11]), 0.65, weight 8)
    z_l3   = d_l3 / (own_sd × sqrt(1/n_recent + 1/n_base))
    flag   = VELO_DOWN / VELO_UP / SPIN_DOWN / NONE
    for each candidate leg on P:
        class  = YES_FLOOR (YES, p_base ≥ 0.90) | NO_CEILING (NO, p_base ≥ 0.90) | RIGHT_TAIL_YES (YES, p_base ≤ 0.25) | OTHER
        tag    = FLOOR_RISK (VELO_DOWN × YES_FLOOR) | CEILING_RISK (VELO_UP × NO_CEILING) | FLOOR_WATCH (SPIN_DOWN × YES_FLOOR)
        p_shadow, p_gate as in section 3 (strikeout legs only)
    write shadow row; action = "none_shadow_only"; stake_usd = 0
```

If a tag is ever promoted, the tagged leg is replaced by a leg on a different player. It is never replaced by a tighter rung on the same pitcher.

---

## 5. Walk-forward results: does the change exist and does it matter?

Every feature uses only starts before the game date, so the whole panel is out of sample by construction. Flags use thresholds fixed in CLA-169. Standard errors are clustered by date unless stated.

### 5.1 Coverage [V]

| Season | Starts | With a three-start reading | `VELO_DOWN` | `VELO_UP` | `MISSING` |
|---|---|---|---|---|---|
| 2023 | 4,782 | 2,977 | 119 | 96 | 1,319 |
| 2024 | 4,790 | 3,661 | 177 | 139 | 753 |
| 2025 | 4,800 | 3,730 | 211 | 142 | 716 |
| 2026 | 4,802 | 3,729 | 171 | 119 | 738 |
| All | 19,174 | 14,097 | 678 (3.5%) | 496 (2.6%) | 3,526 (18.4%) |

2023 has more missing rows because no earlier season is on disk. SD of `d_l3` is 0.57 to 0.62 mph in every season.

### 5.2 Persistence (CLA-169 gate G1: pass at 0.30, kill below 0.15) [V]

| Test | 2023–2025 | 2026 |
|---|---|---|
| Last start's change → this start's change, same baseline | r 0.445, slope 0.46 (11,469 starts) | r 0.412, slope 0.43 (4,018) |
| Three-start change → this start's change, same baseline | r 0.562, slope 0.75 (10,298) | r 0.539, slope 0.72 (3,701) |
| `VELO_DOWN` starts: flagged change → change in the flagged start | −1.22 → −0.88 mph (463) | −1.18 → −0.77 mph (160) |
| Share of `VELO_DOWN` starts still 0.5 mph or more down | 67% | 66% |
| `VELO_UP` starts | +1.39 → +1.13 mph (373) | +1.32 → +0.89 mph (118) |

**G1 passes.** About three quarters of a three-start change shows up in the next start.

### 5.3 Mechanism (gate G2) [V]

Residuals are against the as-of priors of section 2: strikeouts minus prior rate × actual batters; batters faced, outs and pitches minus the pitcher's prior means.

Slope per mph of `d_l3`:

| Period | Starts | Strikeouts per start | Batters faced | Outs | Pitches |
|---|---|---|---|---|---|
| 2023–2025 | 10,368 | +0.193 (z 5.0) | +0.05 (z 0.9) | +0.19 (z 3.0) | +0.50 (z 2.3) |
| 2025 | 3,730 | +0.134 (z 2.3) | +0.02 (z 0.2) | +0.16 (z 1.7) | +0.30 (z 0.8) |
| 2026 | 3,729 | +0.389 (z 6.3) | +0.12 (z 1.0) | +0.35 (z 2.8) | +1.26 (z 3.0) |
| All | 14,097 | +0.241 (z 7.3) | +0.07 (z 1.3) | +0.23 (z 4.0) | +0.69 (z 3.5) |

0.241 strikeouts on 22.8 batters is 1.06 points of strikeout rate per mph. That matches the public rule of thumb CLA-169 could not verify.

Cells (strikeout-rate residual in points; batters faced and outs in units):

| Cell | Period | Starts | Strikeout rate | Batters faced | Outs | Under 10 outs | Under 2 strikeouts |
|---|---|---|---|---|---|---|---|
| `d_l3` ≤ −1.0 | 2023–2025 | 450 | −1.52 (SE 0.42) | +0.15 | −0.21 | 6.7% | 8.7% |
| `d_l3` ≤ −1.0 | 2025 | 187 | −1.01 (0.66) | +0.27 | −0.02 | 5.3% | 8.6% |
| `d_l3` ≤ −1.0 | 2026 | 150 | −2.32 (0.75) | +0.20 | −0.06 | 6.0% | 6.7% |
| `d_l3` ≤ −1.0 | All | 600 | −1.72 (0.37) | +0.16 | −0.18 | 6.5% | 8.2% |
| \|`d_l3`\| < 0.5 | All | 9,016 | −0.06 (0.10) | +0.20 | +0.11 | 5.8% | 5.8% |
| `d_l3` ≥ +1.0 | All | 628 | +0.57 (0.38) | +0.26 | +0.37 | — | — |
| `VELO_DOWN` flag | All | 678 | −1.46 (0.37) | +0.21 | −0.08 | 6.6% | 6.6% |
| `NONE` | All | 14,474 | −0.13 (0.08) | +0.16 | +0.08 | 6.3% | 6.3% |

**G2 passes on the strikeout arm** (−1.5 points or lower, z −3.6, same sign in 2025 and 2026) **and fails on the batters-faced arm** (the gate wanted −0.75; the result is +0.2). Starts under 10 outs are as common after a flagged decline as otherwise. A velocity decline is a strikeout-rate signal, not an early-hook signal.

Caution [H]: the prior is a slow career rate. A residual against it is not the same as information the market lacks. Section 6 tests that directly.

### 5.4 Floors and tails by flag, all starts [V]

Baseline: Poisson with mean = as-of strikeout rate × as-of batters faced. It is cruder than a production model and under-states variance for everyone, so read the flagged row against the `NONE` row.

| Leg | Flag | Legs | Hit | Baseline | Hit minus baseline | Flagged minus `NONE` |
|---|---|---|---|---|---|---|
| YES 2+, baseline ≥ 90% | `VELO_DOWN` | 597 | 94.14% | 95.80% | −1.66 (SE 0.93) | **−0.70 (SE 0.95)** |
| | `NONE` | 12,685 | 94.81% | 95.77% | −0.96 (0.20) | |
| YES 3+, baseline ≥ 85% | `VELO_DOWN` | 403 | 91.07% | 91.07% | 0.00 (1.35) | +1.57 (1.39) |
| | `NONE` | 8,272 | 89.77% | 91.34% | −1.57 (0.33) | |
| 8+ strikeouts | `VELO_DOWN` | 678 | 11.95% | 15.32% | −3.38 (1.24) | −4.01 (z −3.1) |
| | `VELO_UP` | 496 | 16.73% | 14.91% | +1.83 (1.45) | +1.20 (z 0.8) |
| | `NONE` | 14,474 | 15.72% | 15.10% | +0.63 (0.30) | |
| 9+ strikeouts | `VELO_DOWN` | 678 | 6.78% | 8.74% | −1.96 (0.95) | −2.37 (z −2.4) |
| | `VELO_UP` | 496 | 11.49% | 8.51% | +2.99 (1.32) | +2.58 (z 1.9) |
| 10+ strikeouts | `VELO_UP` | 496 | 6.65% | 4.56% | +2.09 (1.05) | +2.16 (z 2.0) |

- **Floors: nothing.** The flagged-minus-unflagged gap on 2+ floors is −0.70 point with a standard error of 0.95, and on 3+ floors it has the other sign. CLA-169's gate G4 kills a floor veto when the residual is inside ±0.75 point. **G4: kill**, on this baseline.
- **Right tail: thinner after a decline** (8+ down 4.0 points, z −3.1), and fatter after a gain, but the gain side is a 2026 result: 9+ was +1.2 points (SE 1.5) in 2023–2025 and +8.6 (SE 2.8) in 2026.

---

## 6. Real 2026 Kalshi strikeout legs

28,034 quotes joined to the as-of flag of the same pitcher and game [V].

### 6.1 Hit rate and calibration by flag

| Flag | Legs | Pitcher-games | Hit | Mid | Hit minus mid | Brier, mid | Brier, CLA-166 model |
|---|---|---|---|---|---|---|---|
| `NONE` | 24,163 | 3,711 | 43.10% | 42.61c | +0.49 (SE 0.48) | 0.1606 | 0.1664 |
| `VELO_DOWN` | 1,044 | 168 | 38.98% | 42.06c | −3.08 (2.24) | 0.1572 | 0.1624 |
| `VELO_UP` | 770 | 117 | 44.68% | 42.34c | +2.34 (2.61) | 0.1669 | 0.1732 |
| `MISSING` | 2,057 | 427 | 38.70% | 40.13c | −1.44 (1.39) | 0.1690 | 0.1864 |

The model's residuals by flag are larger than the mid's (−4.8 points down, +4.2 up), so the market already prices part of the change and the model less.

### 6.2 The leg classes we buy

| Class | Flag | Legs | Hit | Ask | Hit minus ask |
|---|---|---|---|---|---|
| YES floor, ask ≥ 90c | `NONE` | 1,824 | 92.16% | 92.63c | −0.47 (SE 0.63) |
| | `VELO_DOWN` | 77 | 92.21% | 92.49c | −0.29 (3.13) |
| | `VELO_UP` | 57 | 92.98% | 93.14c | −0.16 (3.25) |
| | `MISSING` | 114 | 91.23% | 92.27c | −1.04 (2.79) |
| NO ceiling, NO ask ≥ 90c | `NONE` | 4,759 | 92.41% | 94.16c | **−1.75 (0.46)** |
| | `VELO_DOWN` | 209 | 91.87% | 94.38c | −2.52 (2.46) |
| | `VELO_UP` | 161 | 88.20% | 94.06c | **−5.86 (2.78)** |
| | `MISSING` | 423 | 90.78% | 94.35c | −3.57 (1.66) |
| YES at rungs 8+ | `NONE` | 6,863 | 13.65% | 13.85c | −0.20 (0.59) |
| | `VELO_DOWN` | 311 | 12.54% | 15.49c | −2.95 (2.95) |
| | `VELO_UP` | 245 | 24.90% | 15.86c | **+9.04 (3.62)** |

- **Floors:** no difference by flag. 77 flagged legs cannot show anything under about six points; CLA-169's gate G5 needs 400.
- **NO ceilings as a class ran 1.75 points under their ask in 2026** (z −3.8), flag or no flag. A velocity decline did not rescue them (−2.5).
- **Velocity gainers:** NO ceilings hit 5.9 points under the ask (z −2.1), and YES at 8+ hit 9.0 points over it (z 2.5; 93 pitcher-games). These are the same event seen from both sides. About 30 cells were examined, so z 2.5 to 2.8 does not survive a correction (it would need 3.1), and 2023–2025 outcomes show a tenth of the size or less (9+ strikeouts: +0.7 point against unflagged, where 2026 shows +8.4). Shadow tag `CEILING_RISK`.
- **`MISSING` is informative for model-rated floors.** Legs the CLA-166 model rated 90%+ on pitchers with no velocity reading hit 82.8% against a model 92.6% and a mid of 87.9% (99 legs, SE 4.1). Pitchers without three recent starts are returns and call-ups. The audit note says to rate those floors off the mid.

### 6.3 Does a velocity tilt beat the mid? Three forward tests [V]

**Test 1: coefficient frozen on other seasons.** The 2023–2025 slope (0.193 strikeouts per mph on a mean of 5.0) is a rate multiplier of exp(0.0385 × `d_l3`). Applied to the mid of every 2026 leg through a conditional Poisson:

| Legs | n | Brier, mid | Brier, tilted | Change (date-clustered z) | Log-loss change (z) |
|---|---|---|---|---|---|
| All with a reading | 24,339 | 0.16088 | 0.16036 | −0.00052 (−3.5) | −0.00137 (−3.4) |
| Before July 1 | 11,346 | 0.15870 | 0.15813 | −0.00057 (−2.4) | −0.00146 (−2.2) |
| July 1 on | 12,993 | 0.16278 | 0.16231 | −0.00048 (−2.6) | −0.00129 (−2.6) |
| Rungs 2–4 | 6,939 | 0.15470 | 0.15412 | −0.00058 (−3.5) | −0.00155 (−3.3) |
| Rungs 5–7 | 10,358 | 0.19797 | 0.19741 | −0.00056 (−2.5) | −0.00130 (−2.5) |
| Rungs 8+ | 7,042 | 0.11242 | 0.11201 | −0.00041 (−2.3) | −0.00130 (−2.2) |
| **YES floors, ask ≥ 90c** | 1,867 | 0.07236 | 0.07234 | **−0.00002 (−0.2)** | −0.00042 (−0.7) |
| **NO ceilings, NO ask ≥ 90c** | 4,785 | 0.07135 | 0.07129 | **−0.00007 (−1.0)** | −0.00040 (−0.8) |

**Test 2: monthly expanding fit inside 2026.** Fit `log_odds(hit) = log_odds(mid) + a + b·d_l3` on all earlier months, score the next month (May to September; `b` by fold 0.17, 0.24, 0.25, 0.25, 0.29):

| Legs | n | Brier, mid | Brier, walk-forward | z by date | z by pitcher |
|---|---|---|---|---|---|
| All | 21,617 | 0.16111 | 0.16063 | −2.1 | −1.9 |
| YES floors | 1,722 | 0.07312 | 0.07303 | −0.6 | −0.7 |
| NO ceilings | 4,147 | 0.07396 | 0.07390 | −0.6 | −0.6 |
| Everything else | 15,748 | 0.19369 | 0.19305 | −2.1 | −1.9 |
| Flagged-down floors | 63 | 0.07449 | 0.07572 | +0.8 | +0.8 |

On the 63 flagged-down floors the tilt said 89.4%, the mid said 91.5%, and 92.1% hit. The tilt was wrong there.

**Test 3: the slope and a placebo (in-sample significance, not a forecast).**

| Legs | n | Slope per mph | z by date | z by pitcher |
|---|---|---|---|---|
| All | 24,339 | +0.263 | 4.9 | 4.9 |
| Mid 50–90c | 8,031 | +0.278 | 4.3 | 4.2 |
| Mid 10–50c | 9,656 | +0.263 | 4.6 | 4.5 |
| YES floors, ask ≥ 90c | 1,867 | +0.236 | 1.5 | 1.6 |
| NO ceilings | 4,785 | +0.174 | 1.6 | 1.5 |
| Placebo: each starter given another same-day starter's `d_l3` | 24,339 | +0.054 | 0.9 | 0.9 |

**Reading.** The mid under-reacts to a recent velocity change by about a quarter of a log-odds unit per mph. The result holds across seasons, within the season and by pitcher cluster, and the placebo is null. It is a mid-ladder result. At the 90%+ ends the point estimate is similar but nothing is distinguishable from zero, and the one direct floor check went the wrong way.

In probability terms, at 0.25 per mph: a flagged starter (−1.2 mph) moves a 60% leg to 52.6% and a 93% floor to 90.8%. The first is measured. The second is an extrapolation that the floor data neither confirm nor exclude.

---

## 7. Replay of the shadow feed and the impact by leg class

### 7.1 Replay, 2026 [V]

`shadow_mlb05_2026_replay.jsonl`: 4,423 starter rows (3,711 `NONE`, 168 `VELO_DOWN`, 117 `VELO_UP`, 427 `MISSING`), 33,586 legs, every row graded. `p_base` is the mid. The 0.25 coefficient was chosen from these same legs, so this table shows what the feed would have said; it is not a forecast test.

| Leg class | Legs | Hit | `p_base` | `p_shadow` | Brier base | Brier shadow |
|---|---|---|---|---|---|---|
| `YES_FLOOR` | 1,627 | 92.87% | 92.11% | 92.09% | 0.0663 | 0.0661 |
| `NO_CEILING` | 4,986 | 92.50% | 93.62% | 93.57% | 0.0690 | 0.0690 |
| `RIGHT_TAIL_YES` | 10,563 | 12.58% | 11.92% | 12.00% | 0.1067 | 0.1064 |
| `OTHER` | 16,410 | 58.66% | 58.70% | 58.72% | 0.2037 | 0.2029 |

| Tag | Legs | Hit | `p_base` | `p_shadow` |
|---|---|---|---|---|
| `FLOOR_RISK` | 58 | 89.66% | 92.16% | 89.83% |
| `CEILING_RISK` | 145 | 90.34% | 93.42% | 91.13% |

`FLOOR_RISK` shows how little 58 legs can say: with floors defined by mid ≥ 90c they hit 2.5 points under the mid; defined by ask ≥ 90c (77 legs, section 6.2) they hit 0.8 point over it.

### 7.2 Post-mortem tag [V]

Stage D compares the velocity actually thrown with the baseline. Among 2026 starters carrying a YES floor:

| Velocity in the game against baseline | Starters | With a missed floor |
|---|---|---|
| 1 mph or more below | 128 | 13 (10.2%) |
| Within 1 mph | 1,211 | 87 (7.2%) |
| 1 mph or more above | 122 | 1 (0.8%) |
| No reading | 154 | 15 (9.7%) |

This is post-game information and so is only a post-mortem label today. A full-game mean is partly a result of the outing (a short start is not the same sample of pitches), so it is not evidence for a pre-game rule.

### 7.3 Decisions by leg class

| Leg class | Evidence | Decision |
|---|---|---|
| Protected star floors (YES 2+/3+, `*PROT`) | All-starts floors: flagged minus unflagged −0.70 point (SE 0.95). Real floors: 92.2% against a 92.5c ask on 77 legs. Tilt Brier change −0.00002 | **No veto, no probability change.** Audit display only |
| Right-tail breakouts | Velocity gainers: 9+ strikeouts 11.5% against 8.5% expected (four seasons, z 1.9 against unflagged); YES 8+ on real legs 24.9% against 15.9c (one season, post hoc) | Shadow tag. No YES tail leg is added |
| NO ceilings | Class ran 1.75 points under ask. After a decline: no better (−2.5). After a gain: −5.9 (z −2.1) | **Never a reason to add a NO leg.** `CEILING_RISK` is the one veto candidate (gate P2) |
| Tail-total and spread boosters | Runs allowed after a flagged decline +0.12 (SE 0.08) over four seasons. Not tested against closing totals | No use |
| Dabble 16-leg accuracy | The slope is measured where Dabble strikeout picks sit (mid-ladder, z 3.8 to 4.6). A flagged starter moves a 60% pick about 7 points | Shadow rank input for strikeout picks (gate P1). Slip stays at exactly 16 legs |
| Combo multiplier efficiency | A veto swaps one leg for another player's leg at a similar price | No change |
| Pre-bet audit | One row per starter with flag, sizes and note | Ship as shadow |
| Post-mortem | In-game velocity label per starter | Ship as shadow |

### 7.4 A warning about `p_gate`

`p_gate = min(p_base, p_shadow)` is in the feed for the audit screen. It must not be read as a floor gate. In the replay it pushed 166 YES floors under 90%, and those hit 94.0%. It pushed 260 NO ceilings under 90%, and those hit 87.7% against a 90.7% mid, which is the right direction but within noise (about one standard error from the rest).

---

## 8. Shadow-output schema

One JSON line per starter per slate. Daily path: `research/shadow/mlb_velo_decline/<slate_date>.jsonl`. Key names shared with the sibling MLB feeds (`schema`, `sport`, `slate_date`, `game_pk`, `pitcher_id`, `pitcher_name`, `player_norm`, `asof`, `action`, `result`) are kept identical so one reader serves all of them.

```
{
  "schema": "cla259.mlb05.velo_spin.shadow.v1", "sport": "MLB",
  "slate_date": "2027-04-14", "game_pk": 0, "pitcher_id": 0, "pitcher_name": "", "player_norm": "", "team": "", "opp": "",
  "built_at_utc": "", "first_pitch_utc": "", "minutes_before_first_pitch": 0, "capture_ok": true, "asof": "prior_dates_only",
  "v_source": "pv | pooled", "primary_fb_type": "FF | SI | FC | FB",
  "flag": "VELO_DOWN | VELO_UP | SPIN_DOWN | NONE | MISSING",
  "flags": ["VELO_DOWN", "POOLED_FB", "THIN_DRIFT_WINDOW", "PROT_MISSING_ON_YES_PROP", "LATE_CAPTURE"],
  "missing_reason": null,
  "features": {"n_prev_starts": 0, "days_rest": 0, "n_fb_last": 0, "n_recent_starts": 0, "n_base_starts": 0, "n_base_last": 0,
               "v_last": null, "v_l3": null, "v_base": null, "d_l3_raw": null, "d_last_raw": null,
               "league_drift": null, "league_drift_last": null, "league_drift_n": 0, "d_l3": null, "d_last": null,
               "own_sd": null, "z_l3": null, "z_last": null, "spin_l3": null, "spin_base": null, "spin_d_l3": null,
               "bu_d_l3": null, "fade_last": null, "fb_share_shift": null},
  "audit": {"level": "info | watch", "note": ""},
  "tilt": {"b_lo_per_mph": 0.25, "d_cap_mph": 2.0, "k_tilt_lo": 0, "applies_to": "K legs only"},
  "legs": [{"venue": "kalshi | dabble", "market": "K | OUTS", "rung": 0, "side": "YES | NO", "prot": true, "ticker": "",
            "yes_bid": null, "yes_ask": null, "width": null, "quote_ok": true, "prot_ok": true,
            "p_base": null, "leg_class": "YES_FLOOR | NO_CEILING | RIGHT_TAIL_YES | OTHER | UNRATED",
            "shadow_tag": "FLOOR_RISK | CEILING_RISK | FLOOR_WATCH | null", "would_veto_if_promoted": false,
            "tilt_lo": 0, "p_shadow": null, "p_gate": null, "hit": null}],
  "action": "none_shadow_only", "stake_usd": 0,
  "rules": {"protected_picks": true, "prot_on_every_yes_prop": true, "dabble_slip_legs": 16, "capped_ceiling_rung": "switch_player"},
  "result": {"k": null, "outs": null, "bf": null, "pitches": null, "v_actual": null, "v_actual_minus_base": null, "graded_ts_utc": null},
  "postmortem": {"n_legs": 0, "n_miss": 0, "floor_miss": 0, "in_game_velo": "DOWN_1MPH | NORMAL | UP_1MPH | UNKNOWN"}
}
```

How each consumer reads it:

| Consumer | Join key | Reads | Does with it today |
|---|---|---|---|
| Parlay builder | `sport`, `slate_date`, `player_norm`, `legs[].market/rung/side` | `flag`, `legs[].shadow_tag`, `legs[].prot_ok` | Logs only. `action` is always `none_shadow_only`. A `prot_ok: false` on a Kalshi YES prop is a rule breach to fix regardless of this feed |
| Dabble 16-leg builder | `sport`, `slate_date`, `player_norm`, `market` | `legs[].p_shadow` where `venue` is `dabble` | Logs the rank it would have given. Slip stays at 16 legs |
| Pre-bet audit | `game_pk` + `pitcher_id` | `audit.level`, `audit.note`, `flags`, `capture_ok` | Shows the note beside any pitcher leg. `LATE_CAPTURE` (under 60 minutes) voids the row for forward scoring |
| Post-mortem | same | `result`, `legs[].hit`, `postmortem` | Labels missed pitcher legs with the in-game velocity class |

`prot` is `null` in the 2026 replay rows (single-market quotes, not our tickets); `prot_ok` is then `null`, not `false`.

---

## 9. Gate scorecard and promotion criteria

### 9.1 CLA-169's pre-registered gates

| Gate | Result | Status |
|---|---|---|
| G1 persistence (≥ 0.30) | 0.445 last start, 0.562 three starts (2023–2025) | **Pass** |
| G2 mechanism | Strikeout residual −1.5 points, z −3.6, same sign 2025 and 2026. Batters faced +0.2 | **Pass on strikeouts; early-removal arm fails** |
| G3 ladder | Strikeouts on real 2026 legs against the mid: log loss lower, z −3.4, both halves. Not run: 2025 (no quotes), outs ladder, model baseline | **Partial** |
| G4 lock zone | Flagged minus unflagged floor residual −0.70 (2+), +1.57 (3+), about 1,000 flagged legs, crude baseline | **Kill for a floor veto** |
| G5 real asks | 77 flagged floors, −0.3 point against ask | Under 400 legs: stays in shadow |
| G6 forward shadow | 2027 season | Not started |

Promotion to a floor veto needed G1 to G4 and G6. It stops at G4.

### 9.2 Gates for 2027 (fixed now)

| Gate | Use it would unlock | Pass | Kill |
|---|---|---|---|
| P0 capture | Any scoring | Row built 60+ minutes before first pitch, quote width ≤ 5c | Rows failing either are excluded, never repaired |
| P1 tilt | `p_shadow` as the rating for strikeout legs priced 10c to 90c (Dabble pick ranking; any mid-ladder Kalshi leg) | Frozen 0.25 per mph: Brier and log loss below the mid on 10,000+ legs, pitcher-clustered z ≤ −2.0, negative in both halves, refit slope's 95% interval above 0.10 | Brier change ≥ 0 on 8,000+ legs by July 15, 2027 |
| P2 `CEILING_RISK` | Veto of NO ceilings on `VELO_UP` starters (replace with another player's leg) | 300+ tagged legs on 200+ pitcher-games: NO hit minus NO ask ≤ −3.0 points, 2+ points worse than untagged, pitcher-clustered z ≤ −2.0 | Tagged minus untagged ≥ 0 at 300 legs. At 2026's rate (161 legs) this takes about two seasons |
| P3 `FLOOR_RISK` | Floor veto | CLA-169 G5: 400+ flagged floors at ≤ 5c, hit minus ask ≤ −3 points | At about 77 legs a season this is five seasons. Treat as closed unless P4 changes the picture |
| P4 clean inputs | Switch `v_source` to `pv` | Per-pitch-type table collected from Opening Day 2027. Switch if the primary-type `d_l3` correlates under 0.85 with the pooled one, or its P1 slope is 25%+ larger | — |
| P5 spin | Any use of `SPIN_DOWN` | Needs one full season of spin first; then G1 and G2 on spin | No persistence (r under 0.15) closes it |

Dollars: every stage above is $0. P2, if it passes, only removes or swaps legs. P1 changes a rating, not a stake. Nothing here adds dollars to a ticket.

---

## 10. Unit tests

`test_velo_spin_decline.py` (standard-library `unittest`; **not executed here**). The expected values are the `jq` outputs in `tests/`, which did run.

| Test | Example | Expected |
|---|---|---|
| Golden parity, stage B | All 116 fixture starts | Every key of `golden_stage_b.jsonl`, to 1e-4 |
| Golden parity, stage C | Nine fixture targets, 45 legs | Every key of `golden_stage_c_shadow.jsonl` |
| Three-start decline | Pitcher 101: 95.0 mph baseline, last three at 93.4 | `d_l3` −1.6786, `z_l3` −3.3797, `VELO_DOWN` |
| One-start decline | Pitcher 103: last start −2.0 mph | `d_l3` −0.6464 (no flag alone), `d_last` −2.0799, `z_last` −3.0186, `VELO_DOWN` |
| Gain | Pitcher 104 (sinker primary): last three +1.3 | `d_l3` +1.3279, `VELO_UP` |
| Spin only | Pitcher 105: velocity flat, spin −130 rpm | `spin_d_l3` −128.56, `SPIN_DOWN` |
| Short history | Pitcher 106: four starts | `MISSING`, `FEW_BASE` |
| New season | Pitcher 107: first 2026 start after ten 2025 starts | `MISSING`, `FEW_RECENT`; second start has `d_last` −0.8 only; third has `d_l3` −0.65 |
| Same-day start | Two starts by one pitcher on one date | Neither counts as prior to the other |
| No feature row | A target with no matching start | `MISSING`, `NO_FEATURE_ROW`, every tilt 0 |
| Primary type | Pitcher 108: 40 sinkers and 15 four-seamers a start, four-seamer falling | `primary_fb_type` SI, `NONE` |
| Small sample | Pitcher 109: one recent start with 8 fastballs | That start dropped; `n_recent_starts` 2 |
| No look-ahead | Change the velocity of a pitcher's last start | Features of every earlier row unchanged |
| Order independence | Shuffle the input rows | Identical output |
| Shrink formula | Three starts at 94, 95, 96 | `own_sd` = √((2·1 + 8·0.65²)/10) = 0.7335 |
| Tilt | `d_l3` −1.6786 on a 0.94 YES leg and a 0.95 NO leg | `tilt_lo` −0.4197; `p_shadow` 0.9115 and 0.9666; `p_gate` 0.9115 and 0.95 |
| Tilt cap | `d_l3` −3.0 | `tilt_lo` −0.5 |
| Outs legs | Any flag | `tilt_lo` 0, `p_shadow` = `p_base` |
| `*PROT` check | Kalshi YES prop with `prot: false` | `prot_ok` false, flag `PROT_MISSING_ON_YES_PROP` |
| Late capture | Built 30 minutes before first pitch | `capture_ok` false, flag `LATE_CAPTURE` |
| Stage A | Six hand-written pitches, two types | Counts and sums by type; missing speed excluded |
| Grading | 5 strikeouts on YES 3+, YES 6+, NO 9+ | hit true, false, true |

---

## 11. Limits

- **Pooled velocity.** Every multi-season number uses four-seamers and sinkers together. A mix change can fake or hide a change. The clean definition has one day of data.
- **Spin is untested.** No multi-season spin exists on disk.
- **One season of prices.** All market evidence is 2026: 219 pitchers with a reading, 184 dates. The cross-season part of test 1 is the coefficient, not the prices.
- **Quote timing.** The mid is a median 15 minutes before first pitch. Our parlays are built earlier, when the mid may price less of the change. The direction of that bias is unknown [U].
- **The 0.25 coefficient was chosen on 2026 legs.** Section 7.1 is therefore in-sample. The forward evidence is tests 1 and 2 of section 6.3.
- **Crude baseline in section 5.4.** Poisson on a career rate. The G4 kill is on that baseline, not on the CLA-166 model, whose per-start rows for 2023–2025 are still in unread parquet.
- **Multiple comparisons.** About 30 leg-level cells were examined. The all-legs slope (z 4.9) survives any correction. The `VELO_UP` cells (z 2.1 to 2.8) do not.
- **No outs or earned-run prices.** The outs slope (+0.23 per mph against the prior) has no market test.
- **Strikeout legs have never been placed by us.** No ticket in the ledger carries one [F, CLA-165], so nothing here was checked against our own fills.
- **Decode.** The velocity column came through a hand-built zstd decoder. It was verified exactly on one day (118 pitcher-games) and by page sizes and row counts on all four files; it was not verified row by row elsewhere.
- **Sibling inputs were read, not recomputed:** the starts table and its priors (CLA-258), the leg table and `B0` (CLA-256, CLA-166).
- **The Python port has never run.** Expect small fixes on first execution; the tests are there to find them.

## 12. Reproduction

`CLA-259_scripts/README.md` lists every command. In short: paste the body of a stage file as a one-line `jq -s -c` program (the runner refuses `jq -f`).

```
od … pg_<season>.parquet            -> decode_stage1_zstd.jq -> decode_stage2_layer.jq -> pg_velo_<season>.jsonl
starts_slim.jsonl + pg_velo_*.jsonl -> starts_pooled.jsonl          (README, adapter)
starts_pooled.jsonl                 -> stage_b_asof.jq   -> features_pooled.jsonl
features + targets                  -> stage_c_shadow.jq -> shadow rows -> grade -> shadow_mlb05_2026_replay.jsonl
```
