# CLA-256: Implementation prototype — pitch-type chase vs opponent O-swing % (MLB-02)

Worker 8, 2026-12-27. Scope: MLB only (one of the six core sports). Research and prototype only; nothing here places, sizes, gates or vetoes a leg.

## 1. Summary

- **What was built.** A five-stage shadow pipeline for catalog row MLB-02 (`research/discovery/niche_micro_stats_catalog.md:98`): pitch classification, as-of state, expected chase of a starter against a lineup by pitch family and count, a leg tagger, and a post-mortem tagger. Files are in `research/claude_architect/reports/CLA-256_scripts/`.
- **What ran.** The jq stages ran on the only pitch-level data on disk (one day, 2025-07-04, 4,424 pitches) and on 28,034 real 2026 Kalshi strikeout legs. The Python port (`mlb02_chase.py`) and its unit tests were **not executed**: the runner refused every `python3` form. The tests assert against goldens the jq run produced.
- **Verdict: shadow only, no promotion.** The feature computes correctly and reproduces earlier counts, but it does not improve any leg decision:
  - On real 2026 strikeout legs, a five-fold monthly walk-forward tilt on the Kalshi mid changed Brier by +0.45e-4 against a recalibrated mid (SE 0.59e-4). The fitted slope was negative in all five folds, the opposite of the hypothesis.
  - YES floors at 90c+ in the high chase-match third hit 92.2% against a 91.6c mid; the low third hit 92.5% against 91.3c. Difference −0.5 point (SE 1.5).
  - NO ceilings at 90c+: high third 92.9%, low third 92.5%. A "blow-up veto" on high chase match would remove the best-hitting third.
- **What does work.** The count-and-family cell table is the useful part. On a strictly chronological within-day test it cut per-pitch Brier from 0.2203 to 0.2153 (z −1.6 on 12 games). Pitcher and batter terms added nothing after shrinkage on one day of history.
- **One new observation, unrelated to chase.** NO strikeout ceilings quoted in the first week of 2026 (Mar 25–Apr 1) hit 83.2% on 95 legs against a 93.5c NO mid. Small sample, one season.
- **Owed.** A pitch-level Statcast pull for 2024–2026. Without it the pitch-type and lineup-weighted parts cannot be walk-forward tested across days. MLB is out of season; the first live slate is late March 2027.

Labels: **[M]** measured by a command in this session, **[P]** taken from an earlier report, **[H]** my reading, **[U]** not verified.

## 2. Scope, data and constraints

| Item | Status |
|---|---|
| Pitch-level rows with type, zone, count, batter | One day only: `research/claude_architect/reports/CLA-070_scripts/sc_slim.jsonl` (from `research/mlb_specialist/samples/sc.csv`) [M] |
| Game start times for that day | `research/freebuff_runs/fbq530_work/raw/sched_2025.json` [M] |
| Real Kalshi strikeout legs, 2026 | `CLA-166_scripts/kalshi_k_legs_2026_c.parquet`, decoded here to `k_legs_2026.jsonl` with `od` + jq; 28,034 rows, all CLA-166 check values matched [M] |
| Multi-season pitcher-game counts | zstd parquet, unreadable here; CLA-166 read them with Python and built the aggregate "twin" [P] |
| Priced pitcher-walks market | None found on disk [U] |
| Python | Refused (`python3 -c "print(1)"` needs approval) [M] |

Consequences:

1. The pitch-level feature is exercised on one day. It cannot be walk-forward tested across days.
2. The real-leg replay uses CLA-166's twin features (`f_pch`, `f_och`, `ch_sum`), which are pitcher-level and team-level, not pitch-type or lineup-weighted.
3. No database was opened, no network call was made, no production file was touched.

## 3. Feature definitions

### 3.1 Pitch classification (stage A)

| Field | Rule |
|---|---|
| Family `f` | `fb` = FF, SI, FC. `br` = SL, ST, CU, SV, KC, CS. `os` = CH, FS, FO, SC, KN. Anything else `xx` (EP, FA, PO, blank) and excluded |
| Two-strike `k2` | 1 when `strikes` = 2 |
| Cell | `f` + `2` or `x`: `fb2 fbx br2 brx os2 osx` |
| Out of zone | `zone` in 11–14 |
| Swing | `swinging_strike`, `swinging_strike_blocked`, `foul`, `foul_tip`, `hit_into_play` |
| Whiff | `swinging_strike`, `swinging_strike_blocked` (foul tips excluded) |
| Chase opportunity `opp` | tracked, family not `xx`, not a bunt attempt (`foul_bunt`, `missed_bunt`, `bunt_foul_tip`), not a pitchout, out of zone |
| Chase `ch` | `opp` and swing. `owh` = `opp` and whiff |

Three families, not CLA-070's six, because one day cannot fill twelve cells. `FAMILY` is a config map; switch to six once seasons of data exist.

### 3.2 As-of state (stage B)

Only events dated **before** the as-of date enter. Season weights 1, 0.5, 0.25 for the current season and the two before.

- League cells `lg[c]` = (opportunities, chases, whiffs).
- League mix by batter side `lgmix[stand][c]`.
- Pitcher cells `p[id].c[c]` and mix by batter side `p[id].mix[stand][c]`.
- Batter cells by pitcher hand `b[id][p_throws][c]`.

### 3.3 Expected chase (stages C1, C2)

```
shr(x, n; q, m) = clip((x + m·q) / (n + m), 0.005, 0.995)
q(c)            = shr(lg chases, lg opps; flat league rate, 25)
δp(c)           = logit shr(pitcher chases, opps; q(c), 150) − logit q(c)
δb(c | hand)    = logit shr(batter chases, opps vs that hand; q(c), 100) − logit q(c)
u(c | stand)    = (pitcher opps in c vs that side + 100 · league share) / (pitcher opps vs that side + 100)

per batter b:
  base  = Σc u · q(c)
  full  = Σc u · logistic(logit q(c) + δp(c) + δb(c))
  ponly = Σc u · logistic(logit q(c) + δp(c))
  bonly = Σc u · logistic(logit q(c) + δb(c))

per starter (weights ω = slot plate appearances 4.65 … 3.77, SLOT_PA in asof_common.py):
  chase_base  = Σ ω·base / Σ ω         chase_x     = Σ ω·full / Σ ω
  chase_x_rel = chase_x − chase_base   pit_part    = Σ ω·ponly / Σ ω − chase_base
  lu_part     = Σ ω·bonly / Σ ω − chase_base
  mix_part    = chase_base − (same sum at the league mix)
  oz_whiff_x, oz_whiff_x_rel = same construction with whiffs
```

`chase_x_rel` is the headline number: expected chase above what a league pitcher with this mix would get from a league lineup. `mix_part` isolates pitch mix and two-strike share, which is mostly a restatement of strikeout rate (CLA-070 §4.2) [P].

### 3.4 Status, tag and thresholds

| Field | Rule |
|---|---|
| `status` | `REFUSED_ASOF` if the slate date is before the state as-of date. `NO_PRIOR` if pitcher and lineup have no history. `THIN_PITCHER` if weighted pitcher opportunities < 150. `THIN_LINEUP` if fewer than 6 of 9 batters have 60+ opportunities against that hand. Else `OK` |
| `tag` | `lo` / `mid` / `hi` by as-of thirds of the match score over starts on earlier dates of the season; `warmup` until 150 earlier starts exist |
| `tilt_logit_k` | Fixed at 0. The measured slope is not different from zero (§6.3) |
| `tilt_logit_bb` | null until a priced walks market is joined |
| `action` | Always `none` |
| Post-mortem `pm_tag` | `CHASE_SHORTFALL` if z ≤ −1.645, `CHASE_SURPLUS` if z ≥ +1.645, else `CHASE_IN_RANGE`; z = (chases − expected) / √Σ q(1−q) |

## 4. Pipeline and files

| Stage | File | Input → output | Ran in jq? |
|---|---|---|---|
| A | `stage_a_classify.jq` | pitch rows → `stage_a_events.jsonl` (4,424) | Yes |
| T | `stage_t_targets.jq` | events → starter + first nine batters (backtests only) → `targets_20250704.jsonl` (30) | Yes |
| B | `stage_b_state.jq` | events + as-of date → `state_20250705.json` | Yes |
| C1 | `stage_c1_batters.jq` | state + targets → `stage_c1_demo_20250705.jsonl` (300 rows) | Yes |
| C2a | `stage_c2a_aggregate.jq` | batter rows → starter rows, numeric fields → `stage_c2a_demo_20250705.jsonl` | Yes |
| C2b | `stage_c2b_decorate.jq` | adds `schema`, `src`, `status`, `tag`, tilt fields, `action` | **No** (see below) |
| D | `stage_d_leg_tags.jq` | priced legs → as-of thirds → `shadow_legs_twin_2026.jsonl` (28,034) | Yes |
| E | `stage_e_postmortem.jq` | events + targets → `postmortem_demo_20250704.jsonl` (30) | Yes |
| Port | `mlb02_chase.py`, `test_mlb02_chase.py` | all stages | **No** |

Two things did not run, stated plainly:

- **Python.** Neither the port nor its 22 tests were executed. They were written against the jq and the jq goldens.
- **Stage C2b.** The runner refused the command that writes the `status` / `tag` / tilt fields (a one-row probe containing those field names was refused; the cause was not identified and I did not work around it). The executed C2a rows carry every numeric field and the three inputs `status` is derived from. The full schema row is produced by the Python port only.

### 4.1 Parity checks [M]

| Check | Earlier value | This run |
|---|---|---|
| Rows, tracked | 4,424 / 4,401 (CLA-070) | 4,424 / 4,401 |
| Out-of-zone pitches, swings counting bunts | 2,127 / 611 (CLA-070, CLA-166) | 2,127 / 608 + 3 foul bunts = 611 |
| Modelled opportunities, chases | — | 2,091 / 603 = 28.84% (drops 30 EP, 2 FA, 1 PO, 3 bunts) |
| Cells `br2`, `brx`, `fb2`, `os2` | 40.71%, 28.86%, 37.58%, 46.79% | identical |
| Cells `fbx`, `osx` | 17.78%, 24.34% | 17.48%, 25.64% (exclusions above) |
| Expected chase range across 30 starters, own pitches left out | 23.3–33.8%, SD 2.6, r with actual 0.15 | 23.1–33.9%, SD 2.5, r 0.16 |
| Kalshi legs: rows, floors, ceilings | 28,034; 2,072 at 92.1%; 5,552 at 92.1% | identical |

League cell table for the day (opportunities, chase, whiff):

| Cell | Opps | Chase | Whiff |
|---|---|---|---|
| `fb2` | 298 | 37.6% | 9.7% |
| `fbx` | 715 | 17.5% | 6.6% |
| `br2` | 280 | 40.7% | 21.4% |
| `brx` | 447 | 28.9% | 19.2% |
| `os2` | 156 | 46.8% | 16.7% |
| `osx` | 195 | 25.6% | 11.3% |

## 5. Shadow-output schemas

### 5.1 Starter row: `cla256.mlb02.v1` (one per probable starter per slate)

| Field | Type | Note |
|---|---|---|
| `schema`, `src` | string | `src` = `pitch_level_v1`; `twin_v1` if only aggregate counts exist |
| `asof`, `slate_date` | date | state uses events before `asof`; `slate_date` ≥ `asof` |
| `game_pk`, `pitcher_id`, `p_throws`, `team`, `opp_team` | ids | join keys |
| `lineup_src`, `n_lineup`, `n_lu_known` | string, int, int | `projected` or `confirmed` (confirmed only with a posting time before the decision) |
| `oz_p`, `oz_lu` | float | weighted prior opportunities: pitcher, lineup total |
| `q_flat`, `chase_p_raw` | float | league rate; pitcher's raw prior chase |
| `chase_base`, `chase_x`, `chase_x_rel` | float | §3.3 |
| `pit_part`, `lu_part`, `mix_part` | float | decomposition |
| `whiff_base`, `oz_whiff_x`, `oz_whiff_x_rel` | float | out-of-zone whiff version |
| `k2_share`, `fam_mix{fb,br,os}` | float | expected two-strike share and family mix of his out-of-zone pitches |
| `batters[]` | list | `bat`, `slot`, `st`, `w`, `oz_b`, `q_hat` (expected chase vs this starter), `d_b` |
| `status`, `tag` | string | §3.4 |
| `tilt_logit_k`, `tilt_logit_bb`, `action` | 0, null, `none` | logged, never applied |

### 5.2 Leg row: `cla256.mlb02.leg.v1`

Leg id fields as supplied (`date`, `game_pk`, `pitcher`, `rung`, `bid`, `ask`, `mid`) plus `ch_sum` or `chase_x_rel`, `n_prior`, `cut[lo,hi]`, `tag`.

### 5.3 Post-mortem row: `cla256.mlb02.pm.v1`

`slate_date`, `game_pk`, `pitcher_id`, `opp_team`, `oz`, `osw`, `chase_act`, `chase_exp`, `z_chase`, `bf`, `k`, `bb`, `pm_tag`.

### 5.4 How each consumer reads it

| Consumer | Reads | May do | May not do |
|---|---|---|---|
| Kalshi parlay builder | starter row by `game_pk` + `pitcher_id` | attach `tag`, `status` to the candidate log | change selection, rung, price floor or size. Protected Picks stay on; *PROT stays on every YES player prop |
| Dabble 16-leg builder | starter row and `batters[]` | attach `q_hat` and `tag` to MLB legs in the slip log | change the 16 legs or their order. Slips stay at exactly 16 legs |
| Pre-bet audit | starter row | print one line per MLB pitcher leg: `status`, `chase_x_rel`, `tag` | block a ticket |
| Post-mortem | pm row | tag a missed strikeout or walks leg with `pm_tag` | feed back into pricing |

If a ceiling rung is at its exposure cap, the builder switches to a different player. Nothing in this feed changes that rule.

## 6. Validation results

### 6.1 Chronological within-day test of the pitch-level terms [M]

Design. For each target game, the state holds (i) every pitch of games that started at least 3.5 hours earlier and (ii) innings 1–3 of the target game. Scored rows are out-of-zone pitches thrown by the starter in innings 4 and later. That gives 12 games, 22 starters, 461 pitches; states held 181 to 863 opportunities from 1 to 6 earlier games. Standard errors are a jackknife over games.

| Model | Mean prediction | Brier | Log loss |
|---|---|---|---|
| F0 flat league rate | 27.6% | 0.22025 | 0.6332 |
| F1 cell table (family × two-strike) | 27.4% | 0.21533 | 0.6221 |
| F2 F1 + pitcher term | 27.5% | 0.21506 | 0.6214 |
| F3 F2 + batter term | 27.5% | 0.21512 | 0.6215 |
| Realised swing rate | 32.1% | | |

| Step | ΔBrier | SE | z |
|---|---|---|---|
| F1 − F0 | −0.00492 | 0.00306 | −1.6 |
| F2 − F1 | −0.00027 | 0.00027 | −1.0 |
| F3 − F2 | +0.00006 | 0.00020 | +0.3 |

Calibration of F3 by thirds: predicted 16.9% / 27.2% / 38.4%, realised 21.6% / 32.5% / 42.2% (153, 154, 154 pitches). Ranking is right; the level is 4 to 5 points low because later innings on this day drew more chases than the earlier state. By count: two strikes predicted 37.9%, realised 44.9% (158); other counts 21.9% against 25.4% (303).

Reading [H]: the cell table carries the information. Pitcher and batter terms, shrunk at 150 and 100 opportunities from three innings of history, move a prediction by 0.05 and 0.02 logit (SD) and cannot be judged on one day. This is a pipeline exercise, not evidence for or against the full feature.

### 6.2 Feed demonstration on the one day [M]

State as of 2025-07-05 (the whole day), targets = the same 30 starters against the same lineups dated 2025-07-05. This has no outcomes and is not a backtest. It shows what the feed emits from one start of history.

| Quantity | Value |
|---|---|
| Rows | 30 scored, 30 refused (the same targets dated 2025-07-04, before the as-of date) |
| `status` inputs | all 30 have 26–50 pitcher opportunities (mean 42.3) and 0 known batters, so all would be `THIN_PITCHER` |
| Raw prior chase, SD across starters | 7.7 points |
| `chase_x`, mean and SD | 28.8%, 0.69 point |
| `chase_x_rel`, SD and range | 0.57 point; −0.81 to +1.50 |
| `pit_part` / `lu_part` / `mix_part`, SD | 0.47 / 0.11 / 0.46 point |

The shrinkage does its job: a 7.7-point raw spread, which CLA-070 measured as about 83% noise, becomes a 0.6-point feature.

### 6.3 Real 2026 Kalshi strikeout legs, twin source [M]

28,034 legs with pre-game bid and ask, width 5c or less, 184 dates. Tag = as-of third of `ch_sum` over starts on earlier dates (stage D). First tagged date 2026-04-02; 517 legs fall in warm-up.

**Tag balance.** Tagged starts split 1,842 high / 1,321 middle / 1,086 low (43% / 31% / 26%). An as-of third should hold a third. The level of the twin drifts upward inside 2026 faster than the expanding cut follows it, which is the same level shift CLA-166 §2.4 found between seasons [P]. The feed therefore needs a drift check (§8, gate G0).

**YES floors, ask 90c or more**

| Tag | n | Ask | Mid | Hit | Hit − mid (SE) | Brier of mid |
|---|---|---|---|---|---|---|
| All | 2,072 | 92.6 | 91.5 | 92.1% | +0.7 (0.6) | 0.0723 |
| High | 976 | 92.7 | 91.6 | 92.2% | +0.7 (0.9) | 0.0716 |
| Middle | 618 | 92.6 | 91.4 | 91.6% | +0.2 (1.1) | 0.0767 |
| Low | 467 | 92.5 | 91.3 | 92.5% | +1.2 (1.1) | 0.0696 |

High minus low: −0.5 point (SE 1.5). By half-season the sign flips: +1.7 (SE 2.2) through June, −2.5 (SE 1.9) from July.

**NO ceilings, NO ask 90c or more**

| Tag | n | NO ask | NO mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|---|
| All | 5,552 | 94.2 | 93.2 | 92.15% | −1.0 (0.4) |
| High | 2,476 | 94.2 | 93.2 | 92.9% | −0.2 (0.6) |
| Middle | 1,656 | 94.2 | 93.2 | 91.2% | −1.9 (0.8) |
| Low | 1,325 | 94.1 | 93.1 | 92.5% | −0.7 (0.8) |
| Warm-up (Mar 25–Apr 1) | 95 | 95.3 | 93.5 | 83.2% | −10.4 (3.7) |

High minus low: +0.4 point (SE 1.0). The high chase-match third is the best-hitting third of NO ceilings, so a blow-up veto there would cost accuracy.

**Right tail, YES at 8+ strikeouts**

| Tag | n | Mid | Hit | Hit − mid (SE) |
|---|---|---|---|---|
| High | 4,124 | 14.4% | 14.7% | +0.3 (0.8) |
| Middle | 2,153 | 11.8% | 13.7% | +1.8 (1.0) |
| Low | 1,374 | 10.0% | 11.5% | +1.6 (1.2) |

The market already prices the gradient (14.4c against 10.0c). No breakout tilt.

**Monthly walk-forward tilt.** For each test month May to September, fit `logit p = logit(mid) + a + b·z(ch_sum)` on all earlier legs and score the month. Comparison arm: intercept only (a recalibrated mid). Date-clustered SE.

| Test month | Train legs | Test legs | Slope b | Tilt − recalibrated mid, ΔBrier (z) |
|---|---|---|---|---|
| May | 4,136 | 4,678 | −0.063 | +3.01e-4 (1.2) |
| June | 8,814 | 4,921 | −0.025 | +0.35e-4 (0.3) |
| July | 13,735 | 4,654 | −0.013 | +0.12e-4 (0.2) |
| August | 18,389 | 5,471 | −0.008 | −0.33e-4 (−1.2) |
| September | 23,860 | 4,174 | −0.020 | −0.95e-4 (−0.9) |

| Pool | n | Brier of mid | Tilt − mid | Tilt − recalibrated mid |
|---|---|---|---|---|
| All legs | 23,898 | 0.16048 | +0.92e-4 (SE 0.75e-4) | +0.45e-4 (SE 0.59e-4) |
| YES floors | 1,874 | 0.07393 | −0.61e-4 (SE 0.46e-4) | −0.08e-4 (SE 0.35e-4) |
| NO ceilings | 4,620 | 0.07232 | +0.02e-4 (SE 0.30e-4) | +0.13e-4 (SE 0.22e-4) |

No gain anywhere. The slope is negative in every fold: more chase match went with slightly fewer strikeouts than the mid implied. This agrees with CLA-166 §5, which used one split; five folds give the same answer.

### 6.4 Post-mortem tagger on the one day [M]

30 starts, 42.3 opportunities each. 26 in range, 1 shortfall, 3 surplus (3 expected by chance at these cut-offs).

| Relation across 30 starts (same game, not predictive) | r |
|---|---|
| Chase z-score with strikeouts per batter faced | +0.11 |
| Chase z-score with walks per batter faced | −0.36 (about z −2.0) |
| Raw chase with strikeouts per batter faced | +0.04 |

Surplus starts walked 2 of 65 batters; in-range starts 38 of 607. This matches the one positive result in CLA-166 (chase helps walk ladders, Brier −3.4e-4, z −4.0) [P] and gives the post-mortem tag a use: a missed walks leg with `CHASE_SHORTFALL` is a process miss, a missed strikeout leg is not explained by chase.

## 7. Unit tests and goldens

`test_mlb02_chase.py` holds 22 tests in seven classes. **Not executed.** The goldens were produced by the jq stages on a synthetic fixture (`tests/fixture_events.jsonl`: 24 rows over three dates).

| Test | Checks | Hand value |
|---|---|---|
| Stage A, six cases | two-strike slider chase, out-of-zone take, in-zone swing, foul tip (chase, not whiff), exclusions (EP, FA, bunt, pitchout, untracked), raw Statcast column names | — |
| State equals jq golden | `tests/golden_state.json` | league `fbx` = [7, 2, 0] |
| Same-day rows excluded | ten chases dated on the as-of date must not enter | `fbx` stays [7, 2, 0]; [17, 12, 0] one day later |
| Previous season half weight | 2 rows of 2024 count as 1 | batter 12 `fbx` = [3, 1, 0] |
| Hand values | flat = 6/13 = 0.461538; q(`fbx`) = (2 + 25·6/13)/32 = 0.423077; q(`os2`) = 0.464387 | verified against the jq output [M] |
| Batter rows equal jq golden | `tests/golden_stage_c1.jsonl` | league base for a right-handed batter 0.6·0.423077 + 0.4·0.464387 = 0.439601 [M] |
| Refusal | slate date before as-of date → `REFUSED_ASOF`, no features | — |
| Unknown batter / pitcher | lineup term zero; `NO_PRIOR` | `bonly` = `base` [M] |
| Tagger | warm-up below the minimum, cut points from earlier starts, one value per start | cut [2, 4] |
| Real-day parity | 4,424 / 2,127 / 2,091 / 603 / 270, six cells, 30 targets | §4.1 |

## 8. What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | Floors hit the same in every chase-match third | No change |
| Right-tail breakouts | Gradient exists and is in the price | No tilt |
| Tail-total and spread boosters | CLA-166 §6: no Brier gain over the close [P]; not retested | No input |
| Dabble 16-leg accuracy | No per-leg gain. At 94% per leg a 16-leg slip survives 37.2%; this feed moves that by nothing measurable | Log only |
| Combo multiplier efficiency | No leg-probability gain, so none | No change |
| Pre-bet and post-mortem audit | Descriptive line per pitcher leg; `pm_tag` separates process misses on walks legs | Shadow |

Stakes: this feed puts $0 at risk and changes no stake. If every gate in §9 passes, the first live use is a tie-break between two legs that already pass, with ticket stakes unchanged, for 30 slates.

## 9. Promotion criteria

| Gate | Requirement | Pass chance if the true effect is zero |
|---|---|---|
| G0 data | Pitch-level Statcast for 2024–2026 on disk; stage A parity on 2025-07-04 reproduces §4.1; tagged thirds each hold 28–39% of starts over any 30-day window | — |
| G1 mechanism | Out-of-sample per-pitch Brier of F3 below F1 by 0.0005 or more in each of three test seasons | under 2% |
| G2 ladders | Strikeout ladder Brier at least 1.0e-4 better than CLA-166's B1 baseline in every test season; floor and ceiling hit rates not lower | under 1% |
| G3 price | On 1,500+ priced legs at 90c+ over 150+ dates, slope against the mid positive with z ≥ 2.5 and the same sign in both halves | about 0.6% |
| G4 selection | Selected 90%+ legs hit at least 1.0 point above unselected legs at the same ask, date-clustered z ≥ 2 | about 2% |
| Walks arm only | Same G3 and G4 on a priced pitcher-walks market; none is on disk today | — |

Retire the feed on 2027-07-15 if G1 has not passed by then. Evidence so far points to failure of G3 for strikeouts: three seasons of the twin and one season of real quotes all show a zero or negative slope.

## 10. Limits

- The pitch-level feature rests on one day. §6.1 is a pipeline exercise; §6.2 has no outcomes.
- The real-leg replay uses the aggregate twin, not this prototype's pitch-level feature.
- The Python port and tests have not run. Stage C2b has not run in jq.
- The fixture golden for C2a was made before the grouping key gained the slate date; fixture game ids are distinct, so the output is the same.
- Bunts put in play are indistinguishable from swings in the slim extract (`hit_into_play` only).
- No platoon term in the league cells (one day: same side 28.0%, opposite 29.2%) [P].
- Lineups in the tests are the first nine batters who actually appeared. Production must use projected lineups stamped before the decision.
- Kalshi prices are pre-game candle fields; depth and fill size are unknown.
- The first-week NO ceiling result is 95 legs over eight dates in one season.

## Appendix A. Reference pseudocode

```
events  = [classify_pitch(r) for r in statcast_rows]                 # stage A
state   = build_state(events, asof=slate_date)                       # stage B, events before asof only
targets = projected starters and lineups with a pre-decision stamp   # production input
for T in targets:
    rows = batter_rows(state, T)                                     # stage C1, refuses T.dt < state.asof
    emit shadow_row(rows)                                            # stage C2, action = "none"
legs    = tag_legs_asof(priced_legs, key="chase_x_rel")              # stage D, log only
after settlement: emit postmortem(events_of_slate, targets)          # stage E
```

Run (once Python is available):

```
python3 -m unittest test_mlb02_chase -v
python3 mlb02_chase.py --events stage_a_events.jsonl --targets targets_demo_20250705.jsonl --asof 2025-07-05
```

## Appendix B. Files

All under `research/claude_architect/reports/CLA-256_scripts/`.

| File | Content |
|---|---|
| `README.md` | How each stage was run, analysis programs, known refusals |
| `stage_*.jq` | Stage programs (one line each; pasted inline to run) |
| `mlb02_chase.py`, `test_mlb02_chase.py` | Python port and tests, not executed |
| `tests/` | Synthetic fixture and jq goldens |
| `stage_a_events.jsonl`, `targets_20250704.jsonl`, `games_20250704.jsonl` | One-day events, targets, start times |
| `state_20250705.json`, `stage_c1_demo_20250705.jsonl`, `stage_c2a_demo_20250705.jsonl` | Feed demonstration |
| `wf_day_rows.jsonl` | 461 scored pitches of §6.1 |
| `k_legs_2026.jsonl`, `README_parquet_decode.md` | Decoded Kalshi legs and the decode command |
| `shadow_legs_twin_2026.jsonl`, `res_wf_tilt_2026.json` | Tagged legs and the monthly walk-forward of §6.3 |
| `postmortem_demo_20250704.jsonl` | 30 post-mortem rows of §6.4 |
