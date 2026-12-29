# CLA-167: Walk-forward validation of barrel % and pull-air-ball % against park and wind (catalog item MLB-03)

Claude Architect, Worker 6. Written 2026-12-27 (Pacific). Research and specification only: no production code was edited, no bet or RFQ was placed, no SQLite database was opened, nothing was committed or pushed.

Catalog entry under test (`research/discovery/niche_micro_stats_catalog.md:99`): barrels per batted ball and pulled fly balls plus line drives per batted ball, crossed with park factors and with wind projected onto the centre-field axis and the batter's pull side, zeroed under a closed roof. The catalog lists it for 90%+ protected YES floors, the blow-up veto and Dabble 16-leg props.

## 0. Status: what was run and what was not

Every number carries one of these tags.

| Tag | Meaning |
|---|---|
| **[W]** | Fresh chronological walk-forward run in this session on row-level data (train on earlier seasons, score a later season) |
| **[I]** | Fitted on all three seasons at once; in-sample, reported for effect size only |
| **[V]** | Read from an existing result file on disk and checked for internal consistency; not re-run |
| **[S]** | One day of pitch-level Statcast (2025-07-04, 15 games); descriptive |
| **[P]** | Proposed; not run |

Three facts shape the whole report.

1. **The true features cannot be rebuilt in this runner.** Barrel % and pull-air % need pitch-level Statcast (`launch_speed_angle`, `hc_x`, `hc_y`, `stand`, `bb_type`). One day is readable (`research/mlb_specialist/samples/sc.csv`). The three seasons of aggregates sit in zstd parquet (`research/freebuff_runs/fbq530_work/sc_*_2023..2025.parquet`), and Python and DuckDB are both refused here. The existing aggregates also drop the spray fields, so pull-air % has never existed on disk beyond that one day.
2. **The park and wind half is fully testable.** The cached Stats API schedules for 2023–2025 carry a field-relative wind string for every game ("12 mph, Out To LF"), so no park-orientation table is needed to test direction. Joined to the CLA-121 game table this gives 6,352 games with a clean six-book closing total.
3. **MLB is out of season.** There are no MLB Kalshi or Dabble legs on disk for totals or batter props (FBQ-530 and FBQ-833 both count zero). Every leg below is a synthetic line-relative leg (a rung at a fixed distance from the closing total) scored against a market-only probability model, not against a Kalshi ask.

The work was done with single-line `jq` programs. The Python prototype in §7.2 has **not been executed**.

## 1. Verdict

**Reject for promotion.** Nothing in this topic improves the hit rate or calibration of 90%+ legs by an amount distinguishable from zero, and the barrel interactions are null wherever they could be measured. One wind annotation is worth logging in shadow at zero stake.

| Component | Evidence | Result | Decision |
|---|---|---|---|
| Barrel rate (true, team level) on game totals beyond the close | [V] FBQ-530 fitted coefficients | +0.02 to +0.04 run per training SD for the two-team 10-game barrel rate; about 0.2 point on a 93% ceiling leg and 0.35 point on a 94.5% floor leg at 2 SD | **Reject** as a selector or veto |
| Barrel × wind-out (true barrel) on totals | [V] FBQ-530 | +0.009 and +0.024 run per SD; the reported "gain" belongs to a mis-fitted baseline (CLA-032 §2) | **Reject** |
| Barrel × park, weather, wind and fly-ball-pitcher terms on batter home-run and total-bases legs | [V] FBQ-833 | The 35-feature model that adds them is worse than the 17-feature base on home runs in 2025 (Brier 0.09327 against 0.09284) and collapsed in 2024 | **Reject** |
| Power proxy × wind-out, power proxy × park factor (this session's stand-in for barrel rate) | [W] 15,972 ceiling legs, 11,979 floor legs | Interaction with wind: Brier change +4 ± 22 and 0 ± 2 (millionths). With park: +178 ± 66 on ceilings (worse), −5 ± 35 on floors | **Reject** |
| Wind class and direction on NO Over ceilings | [W] 3,993 games | No class reaches z = 2. Out at 10+ mph: bust 8.12% against 6.76% predicted (+1.35 points, z 1.2, same sign both years) | **Reject** as a veto; log only |
| Park-specific wind response | [W] | A park's own wind slope from earlier seasons predicts the next season with calibration slope 0.14 (SE 0.27) and 0.49 (SE 0.45); no tail signal by predicted effect | **Reject** |
| Wind in on YES Over floors | [W] + [I] | Walk-forward tilt improves Brier by 27 ± 29 millionths (z −0.9); the three-season coefficient is +0.285 logit per 10 mph (z 2.4); flagged floors missed 7.04% against 5.44% predicted (289 games, z 1.4, same sign in all three seasons) | **Shadow annotation only**, $0 stake |
| Pull-air % × wind toward the pull field on batter NO legs | [S] one day; otherwise untested | 36 pulled air balls with a tail wind of 4+ mph: 22% home runs against 29% with no wind component. No information | **Untested**; job specified in §8.3 |

What this means for the standing priorities:

- **Protected star floors (YES, \*PROT):** no effect. MLB batter props have no 90% YES floor to protect, and the pitcher floors are not touched by this feature.
- **NO ceilings and tail-total boosters:** no veto earned. A wind-out veto would move ceiling hit rate from 93.36% to 93.55% in this sample, a difference inside one standard error.
- **Dabble 16-leg accuracy:** at most +0.08 point of slip probability if two of the sixteen legs were MLB total floors and the wind-in flag were real.
- **Pre-bet and post-mortem audit:** the two wind annotations and the park factor on floors belong in the audit row; they cost nothing and settle the question over two seasons.

## 2. Data and constraints

### 2.1 How the work was run

`python3 -c` and `duckdb -c` both returned "This command requires approval". All analysis used inline `jq` (Newton fits, date-clustered standard errors). Extracts and the exact programs are in `research/claude_architect/reports/CLA-167_scripts/`.

### 2.2 Sources

| Source | Rows | Use |
|---|---|---|
| `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` | 7,303 rows, 7,289 unique final regular-season games | Wind speed and field-relative direction, roof condition, temperature (extract: `CLA-167_scripts/wx.jsonl`) |
| `reports/CLA-121_scripts/feat.jsonl` | 6,352 games, 2023 to 2025-08-16 | Six-book closing total `tl`, no-vig over price `tp`, final total, shrunk as-of park factor `pf`, as-of scoring form |
| `reports/CLA-121_scripts/wf_ceiling.json`, `wf_floor.json` | per-fold coefficients | Market-only baseline `M0` for ceiling and floor legs |
| `reports/CLA-121_scripts/ls.jsonl` | 7,289 games | Runs and hits by team, for the power proxy (extract: `CLA-167_scripts/pwr.jsonl`) |
| `research/freebuff_runs/fbq530_*.json`, `fbq833_*.json` | result files | True-barrel walk-forward results [V] |
| `research/mlb_specialist/backtests/batter_results_proj.json` | 155,411 batter-games, 2024–2026 | Home-run model calibration by band [V] |
| `reports/CLA-070_scripts/sc_slim.jsonl` | 796 batted balls with coordinates and distance | One-day pull-air and wind check [S] |

Wind labels across 7,303 games: None 1,227 (roofs and domes), L To R 1,084, Out To CF 862, R To L 851, Out To LF 773, Out To RF 733, In From LF 552, In From RF 463, In From CF 383, Varies 221, Calm 154.

### 2.3 What could not be built, and the stand-in

- **Barrel %, pull-air %, handedness and spray at season scale.** Not readable (§0). Player-game batter tables are also absent, so no batter-level leg could be scored fresh.
- **Home runs per team-game.** The schedule line score has runs, hits and errors only.
- **Stand-in used: a power proxy `PWR`.** Season-to-date runs per hit for each team, strictly before the game date, shrunk with 252 prior hits (about 30 games) toward a prior that is half last season's team rate and half the league rate 0.535. Game value `pwz` = (home + away − 1.07) / 0.05. Mean team value 0.539, SD 0.035. Runs per hit rises with home-run and walk rate, which is why it was chosen, but **its correlation with barrel rate could not be measured on disk**. A null on `PWR` is therefore weak evidence about barrel rate; the stronger evidence is the true-barrel result in §5.1.
- **Forecast weather.** The wind string is the first-pitch observation. Using it is an upper bound on what a pre-game forecast could deliver (CLA-032 made the same point). Every wind effect below would shrink with a forecast.

## 3. Feature definitions

### 3.1 The catalog features (specification; not computable here)

These follow CLA-070 §6.3 and CLA-032 §5.2, restated so this report stands alone. `shr(num, den; μ, m)` = (num + m·μ) / (den + m). All sums use dates strictly before the game date.

```
spray        = degrees(atan2(hc_x − 125.42, 198.27 − hc_y))          # negative = left field
pull         = (stand == R and spray < −15) or (stand == L and spray > +15)
air          = bb_type in {fly_ball, line_drive}
barrel_b     = shr(Σ [launch_speed_angle == 6], Σ BBE; μ = league rate, m = 100 batted balls)
pull_air_b   = shr(Σ pull·air, Σ BBE with coordinates; μ = league rate by stand, m = 120)
team value   = Σ over the projected nine of (expected PA share × batter value)
w_pull(b, g) = wind speed × cos(angle between the wind's travel direction and the batter's pull line),
               pull line = 30° left of centre for a right-handed batter, 30° right for a left-handed one; 0 under a closed roof
x_pa_wind    = pull_air_b × w_pull(b, g)
x_brl_park   = barrel_b × log PF_HR(venue, stand)                    # park factor from prior seasons only
```

### 3.2 What was tested here

| Name | Definition | As-of? |
|---|---|---|
| `so` | Signed wind along the out axis in mph: +speed for "Out To LF/CF/RF", −speed for "In From LF/CF/RF", 0 for cross winds, calm, "Varies" and any roofed game | First-pitch observation |
| wind class | out / in / cross / calm / roof, each split at 10 mph; direction kept as LF, CF, RF | Same |
| `cr` | Cross-wind speed (L To R or R To L), 0 otherwise | Same |
| `ep` | Park-specific wind effect in runs: `b_v × so`, where `b_v` = (Σ so·res + 3000·b₀) / (Σ so² + 3000) over the park's earlier-season outdoor games, `res` = total − close, `b₀` = pooled slope from the same earlier seasons. The constant 3000 mph² is about one season of home games | Slope from earlier seasons only |
| `pf` | CLA-121 shrunk log park factor (runs at this venue with this home team over the team's road games, earlier games only) | Yes |
| `pwz` | Power proxy, §2.3 | Yes |
| `hot` | Two-team season-to-date runs per game above league (CLA-121 `offh + offa − 2·lR`) | Yes |
| interactions | `pwz × so/10`, `pwz × pf×10`, `hot × so/10` | Mixed |

## 4. Test design

**Legs.** For every game, NO Over ceiling legs at offsets k = 6, 7, 8, 9 (bust when total > floor(close + k)) and YES Over floor legs at k = 5, 6, 7 (miss when total ≤ floor(close − k)). These are the 90%+ tail-total legs: predicted hit rate runs from about 89% to 97% on ceilings and 89% to 98% on floors.

**Baseline.** CLA-121's market-only model `M0`: rung dummies, closing total, half-run-close dummy and the no-vig over price. Its per-fold coefficients were re-applied here; the reconstruction reproduces the stored fold means to every printed digit (ceilings 2024: 0.06652084; floors 2024: 0.06076423).

**Folds.** Train 2023 → test 2024 (2,344 games). Train 2023–24 → test 2025 through Aug 16 (1,649 games). Test totals: 15,972 ceiling legs and 11,979 floor legs on 3,993 games.

**Three tests per candidate.**

1. *Class tables:* realized rate against the `M0` prediction inside each wind class; z = Σ(y − p) / √Σ_dates(Σ_date(y − p))², clustered by date. Floor tables are also centred on each season's overall gap, because `M0` over-predicted floor misses by 1.41 points in 2024 and under-predicted by 0.89 in 2025.
2. *One-parameter tilt:* logit p = logit p_M0 + γ·x. γ is fitted on the training seasons by Newton steps and frozen; the test score is the Brier change against `M0`, clustered by date. This is the direct test of "does adding the feature improve calibration of these legs".
3. *Persistence:* for wind, the slope of (total − close) on the predicted effect in the test season.

**Multiple testing.** About 120 cells and fits were examined (30 ceiling class cells, 19 floor class cells, 22 walk-forward tilts, 8 three-season fits, 14 park-wind and hot-offence cells, 12 robustness cuts, 15 one-day cells). At a 5% rate six would pass |z| ≥ 2 by chance. Eight did, listed in §5.9.

## 5. Results

### 5.1 The earlier true-barrel studies, audited [V]

**FBQ-530 (team barrel rate × park × wind × bullpen on totals, 2023–2025).** Its verdict was NO EDGE. Two things in it need care.

- CLA-032 §2 showed that its market baseline has a sign error in the degrees-of-freedom gradient, and that fixing only the baseline reproduces 90–94% of the reported gain. The result file shows the symptom: every one of the 22 candidates, whatever its coefficient, ends at the same residual shape (σ 4.353–4.358 and 20.6–21.1 degrees of freedom in fold 1, against the baseline's σ 4.05 and 7.6; σ 4.173–4.177 and 15.8–16.0 in fold 2, against 3.93 and 7.6). The Brier changes all sit in a band of ±0.0002 in fold 1 and −0.0005 to +0.0001 in fold 2, positive and negative coefficients alike.
- The fitted coefficients are still usable as effect sizes, because they are estimated on the training fold on top of the closing total. Candidates are standardized on the training fold (`fbq530_...py:817-818`).

| Candidate (true Statcast) | Runs per training SD, fold 1 | Fold 2 |
|---|---:|---:|
| Composite index (barrel, park, weather, bullpen) | −0.026 | −0.034 |
| `barrel10_both` (10-game barrel %, both teams) | +0.020 | +0.038 |
| `barrel15_home` / `barrel15_away` | +0.122 / +0.028 | +0.052 / +0.083 |
| `hr_pa15_both` | +0.042 | +0.073 |
| `barrel_x_windout` | +0.009 | +0.024 |
| `barrel_x_temp` | +0.073 | +0.089 |
| `wind_out_mph` | +0.018 | +0.016 |
| `park_factor` | −0.044 | −0.132 |

Converted with the CLA-121 tail slopes (−0.355 logit per run of gap on ceilings, −0.91 on floors): a game 2 SD high on `barrel10_both` (0.076 run at the fold-2 value) raises a 6.6% ceiling bust to 6.77% (+0.17 point) and lowers a 5.5% floor miss to 5.15% (−0.35 point). The barrel × wind interaction is a quarter to two thirds of that. **The closing total already carries team power.**

**FBQ-833 (batter home runs and total bases, test 2024 and 2025).** `BAT_CEILING` adds 18 features to the 17 of `BAT_BASE`, including barrel × park-weather, barrel × wind-out, barrel × temperature and barrel × fly-ball pitcher.

| Fold | Leg | Hit rate | `BAT_BASE` mean p / Brier / slope | `BAT_CEILING` mean p / Brier / slope |
|---|---|---:|---|---|
| 2024 (48,116) | HR 1+ | 10.52% | 10.99% / 0.09240 / 0.85 | 41.91% / 0.21426 / 0.20 |
| 2025 (36,489) | HR 1+ | 10.61% | 11.10% / 0.09284 / 0.91 | 12.23% / 0.09327 / 0.74 |
| 2025 | TB 4+ | 13.29% | 10.88% / 0.11361 / 1.06 | 11.92% / 0.11312 / 0.90 |
| 2025 | TB 5+ | 6.33% | 6.29% / 0.05856 / 0.84 | 7.09% / 0.05873 / 0.69 |

The richer model failed outright in 2024 and was worse on home runs in 2025. Its sweep table marks all seven barrel interactions as passing with a Brier gain of 0.00181–0.00185. That number is the base model's own gain over the prior on total-bases rungs 3, 4 and 5 (0.00321, 0.00146, 0.00080; mean 0.00182), so each candidate adds about zero. **That sweep is not evidence for any barrel interaction.**

**Specialist batter model (`batter_results_proj.json`).** Its feature list already holds season barrel rate, exit velocity, park home-run index, effective temperature, `wind_out` and `wind_cross` (`features/batter_features.py:89-90`); barrel rate is the third-largest home-run feature (0.118 of importance), the park index is eighth (0.051), and no wind term is in the top twelve. There is no directional term.

| Season | Batter-games | NO home run rated 90%+: legs | Predicted hit | Realized hit | HR band 20–30%: predicted / realized |
|---|---:|---:|---:|---:|---|
| 2024 | 51,447 | 25,578 | 93.56% | 93.73% | 23.15% / 22.03% |
| 2025 | 51,637 | 25,426 | 93.71% | 93.76% | 22.97% / 20.27% |
| 2026 | 52,327 | 27,209 | 93.69% | 93.47% | 22.94% / 21.02% |
| Pooled | 155,411 | 78,213 | 93.65% | 93.65% | |

The NO zone is calibrated to within 0.22 point each season. The upper bands, where a barrel-and-wind "breakout" pick would live, are over-predicted by 1.1 to 2.7 points. Any new term has to re-sort legs, not fix calibration, and the right tail already runs hot.

### 5.2 Wind class on NO Over ceilings [W]

Test seasons 2024 and 2025: 15,972 legs, 3,993 games, bust 6.64% against 6.63% predicted, Brier 0.0612.

| Wind class | Legs | Games | Bust | Predicted | Excess (pp) | z | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Out, 10+ mph | 1,836 | 459 | 8.12% | 6.76% | +1.35 | 1.19 | +1.45 | +1.21 |
| Out, under 10 | 3,428 | 857 | 5.69% | 6.76% | −1.08 | −1.58 | −1.91 | +0.17 |
| In, 10+ mph | 736 | 184 | 6.52% | 6.41% | +0.11 | 0.07 | −1.09 | +1.60 |
| In, under 10 | 2,364 | 591 | 6.56% | 6.57% | −0.01 | −0.01 | −0.68 | +0.75 |
| Cross, 10+ mph | 1,372 | 343 | 5.10% | 6.66% | −1.55 | −1.40 | −1.13 | −2.26 |
| Cross, under 10 | 2,792 | 698 | 6.52% | 6.64% | −0.13 | −0.14 | −0.57 | +0.39 |
| Calm / none / varies (outdoor) | 604 | 151 | 8.28% | 6.57% | +1.70 | 0.89 | −0.75 | +6.37 |
| Roof or dome | 2,840 | 710 | 7.46% | 6.49% | +0.97 | 1.07 | +2.52 | −1.67 |

By direction at 10+ mph:

| Direction | Legs | Games | Bust | Predicted | Excess (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Out To LF | 528 | 132 | 9.66% | 7.14% | +2.52 | 1.13 |
| Out To CF | 792 | 198 | 7.83% | 6.57% | +1.25 | 0.75 |
| Out To RF | 516 | 129 | 6.98% | 6.66% | +0.32 | 0.15 |
| In From LF | 368 | 92 | 6.52% | 6.45% | +0.07 | 0.03 |
| In From CF | 144 | 36 | 6.25% | 6.74% | −0.49 | −0.15 |
| In From RF | 224 | 56 | 6.70% | 6.15% | +0.55 | 0.18 |
| L To R | 680 | 170 | 5.15% | 6.57% | −1.42 | −1.02 |
| R To L | 692 | 173 | 5.06% | 6.74% | −1.68 | −1.15 |

At 15+ mph out: 488 legs on 122 games, 8.61% against 6.78% (+1.83, z 0.75), with opposite signs in the two years (+5.11, −2.30).

Reading: strong out winds carry the physical sign in both years, and no cell is distinguishable from zero. Light out winds show the opposite sign at a similar size, which is a fair picture of the noise floor (about ±1 point per class). Dropping every out-10+ game would have moved the ceiling hit rate from 93.36% to 93.55%.

### 5.3 Wind class on YES Over floors [W]

11,979 legs on the same 3,993 games; miss 5.38% against 5.84% predicted; Brier 0.0495. "Centred" removes each season's overall gap.

| Wind class | Legs | Games | Miss | Predicted | Raw excess (pp) | Centred excess (pp) | Centred z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Out, any speed | 3,948 | 1,316 | 4.86% | 6.09% | −1.23 | −0.75 | −1.56 |
| Out, 10+ mph | 1,377 | 459 | 5.30% | 5.86% | −0.56 | −0.09 | −0.12 |
| In, any speed | 2,325 | 775 | 6.28% | 5.64% | +0.64 | +0.99 | 1.42 |
| In, 10+ mph | 552 | 184 | 7.25% | 5.39% | +1.86 | +2.24 | 1.46 |
| Cross, any speed | 3,123 | 1,041 | 5.60% | 5.95% | −0.35 | +0.08 | 0.13 |
| Cross, 10+ mph | 1,029 | 343 | 6.32% | 5.89% | +0.43 | +0.99 | 0.96 |
| Calm / none / varies | 453 | 151 | 6.18% | 5.62% | +0.56 | +1.18 | 0.77 |
| Roof or dome | 2,130 | 710 | 4.88% | 5.50% | −0.62 | −0.06 | −0.09 |

By direction at 10+ mph (raw): Out To CF 3.54% against 5.82% (594 legs, −2.29 points, z −2.29, negative in both years); In From RF 10.12% against 5.36% (168 legs, +4.76, z 1.48); L To R 7.84% against 5.47% (510 legs, +2.37, z 1.41); the other five directions are inside ±1.5 points. At 15+ mph in there are 25 games.

Reading: floors show the physical sign on both sides (wind in, more misses; wind out, fewer). The size is about one point on a 94.5% leg. The out-wind effect sits in light winds, not strong ones, which argues against a dose response.

### 5.4 One-parameter walk-forward tilts [W]

γ is fitted on the training seasons and frozen. Brier change is in millionths (negative is better); `M0` Brier is 61,200 on ceilings and 49,500 on floors.

**NO Over ceilings (15,972 test legs)**

| Feature | γ fold 2024 | γ fold 2025 | Brier change | SE | z | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Signed wind out / 10 | +0.082 | +0.071 | 0 | 28 | 0.0 | −5 | +7 |
| Wind out only / 10 | +0.083 | +0.064 | −1 | 24 | 0.0 | +5 | −11 |
| Wind in only / 10 | −0.079 | −0.088 | +3 | 14 | +0.2 | −10 | +23 |
| Cross wind / 10 | −0.200 | −0.164 | −24 | 40 | −0.6 | −28 | −18 |
| Power proxy `pwz` | +0.061 | +0.044 | −27 | 26 | −1.0 | +13 | −83 |
| **`pwz` × wind out** | −0.084 | −0.044 | +4 | 22 | +0.2 | −5 | +17 |
| Park factor × 10 | +0.447 | +0.227 | +86 | 68 | +1.3 | +87 | +84 |
| **`pwz` × park factor** | +0.673 | +0.117 | +178 | 66 | +2.7 | +257 | +67 |
| Scoring form `hot` | +0.230 | +0.172 | −64 | 58 | −1.1 | +5 | −163 |
| `hot` × wind out | −0.160 | −0.100 | +16 | 29 | +0.6 | −6 | +48 |
| Temperature / 10°F | +0.021 | −0.003 | +4 | 8 | +0.5 | +6 | +3 |

**YES Over floors (11,979 test legs)**

| Feature | γ fold 2024 | γ fold 2025 | Brier change | SE | z | 2024 | 2025 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Signed wind out / 10 | −0.092 | −0.092 | −42 | 26 | −1.6 | −21 | −73 |
| Wind out only / 10 | −0.057 | −0.053 | −18 | 12 | −1.5 | −21 | −13 |
| Wind in only / 10 | +0.153 | +0.169 | −27 | 29 | −0.9 | +22 | −97 |
| Cross wind / 10 | −0.043 | −0.008 | −3 | 7 | −0.4 | −8 | +3 |
| Power proxy `pwz` | +0.013 | +0.024 | +18 | 8 | +2.2 | +5 | +37 |
| **`pwz` × wind out** | −0.002 | +0.012 | 0 | 2 | 0.0 | 0 | +1 |
| Park factor × 10 | +0.512 | +0.529 | −115 | 117 | −1.0 | −159 | −53 |
| **`pwz` × park factor** | +0.011 | +0.242 | −5 | 35 | −0.1 | −3 | −7 |
| Scoring form `hot` | +0.051 | +0.028 | +11 | 10 | +1.1 | 0 | +26 |
| `hot` × wind out | −0.036 | +0.028 | +1 | 4 | +0.3 | +2 | −2 |
| Temperature / 10°F | 0.000 | −0.028 | −2 | 10 | −0.2 | 0 | −4 |

- **Both interaction terms the catalog asks for are null.** Power × wind does nothing on either leg type and carries the wrong sign on ceilings (a high-power game with the wind out was fitted as *less* likely to bust). Power × park made ceilings measurably worse.
- **Signed wind on floors is the only feature with a stable coefficient and the same sign of gain in both folds.** The gain is 0.085% of the floor Brier and 1.6 standard errors from zero.
- Park factor on floors has a stable, large coefficient (+0.51, +0.53) and repeats CLA-121's finding; it is noisy in Brier terms here because a single parameter is added to a model fitted without it.

### 5.5 Does each park have its own wind response? [W]

Slope of (total − close) on signed wind out, outdoor games:

| Fold | Pooled slope on training seasons (runs per mph) | Same slope measured in the test season | Calibration slope of the pooled prediction | Calibration slope of the park-specific prediction |
|---|---:|---:|---:|---:|
| Test 2024 (1,896 outdoor games) | 0.0202 | 0.0109 (SE 0.0158) | 0.54 (SE 0.78) | 0.14 (SE 0.27) |
| Test 2025 (1,387) | 0.0219 | 0.0125 (SE 0.0181) | 0.57 (SE 0.83) | 0.49 (SE 0.45) |

About half of the pooled wind slope survives into the next season, with a standard error larger than the estimate. Giving each park its own slope does not help: its predictions are no better calibrated than the pooled ones. The parks ranked most wind-sensitive after 2023 were Angel Stadium, Dodger Stadium, Progressive Field, Camden Yards and PNC Park; none is a park known for wind, which is what noise looks like.

Ceiling legs by the park-specific predicted wind effect `ep` (test seasons):

| Predicted effect (runs) | Legs | Games | Bust | Predicted | Excess (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| ≥ +0.20 | 3,364 | 841 | 6.54% | 6.83% | −0.29 | −0.39 |
| +0.05 to +0.20 | 1,072 | 268 | 7.28% | 6.73% | +0.55 | 0.36 |
| −0.05 to +0.05 | 8,252 | 2,063 | 6.63% | 6.56% | +0.06 | 0.12 |
| −0.20 to −0.05 | 1,440 | 360 | 7.15% | 6.43% | +0.72 | 0.57 |
| ≤ −0.20 | 1,844 | 461 | 6.13% | 6.68% | −0.55 | −0.58 |

Mean (total − close) by park in strong winds, 2023–2025 [I], shows how fully the close moves and how little is left:

| Park | Out 10+: games / mean close / mean residual | In 10+: games / mean close / mean residual | Other outdoor: games / close / residual |
|---|---|---|---|
| Wrigley Field | 25 / 10.00 / +1.64 | 47 / 7.50 / −0.42 | 145 / 8.29 / +0.29 |
| Oracle Park | 129 / 7.82 / +0.06 | 1 / — / — | 86 / 7.81 / +0.30 |
| Oakland Coliseum | 73 / 8.14 / +0.25 | 0 | 85 / 8.13 / +0.67 |
| Citizens Bank Park | 44 / 8.97 / −0.19 | 23 / 8.28 / −0.50 | 144 / 8.58 / +0.89 |
| Yankee Stadium | 35 / 8.50 / +1.50 | 25 / 7.92 / +1.96 | 156 / 8.49 / +0.01 |
| PNC Park | 53 / 8.36 / +0.51 | 3 / — / — | 165 / 8.39 / +0.12 |
| Target Field | 33 / 8.30 / +0.73 | 19 / 7.90 / +2.47 | 164 / 8.17 / +0.86 |
| Comerica Park | 26 / 8.31 / +0.04 | 25 / 8.10 / +0.74 | 154 / 8.21 / +0.52 |
| Busch Stadium | 35 / 8.46 / +0.20 | 11 / 8.68 / +2.86 | 164 / 8.33 / +0.56 |

The Wrigley close moves 2.5 runs between out and in winds. With a 4.4-run residual SD, 25 games give a standard error of 0.88 run, so even the +1.64 at Wrigley is under two standard errors. Of the six listed parks with at least 11 strong in-wind games, four (Yankee Stadium, Target Field, Comerica Park, Busch Stadium) saw those games go *over* the close by more than the park's other games. There is no park where a wind rule is supported. The table lists parks with at least 150 outdoor games and 40 strong-wind games.

### 5.6 Power or hot offence together with wind out [W]

| Cell (ceiling legs, test seasons) | Legs | Games | Bust | Predicted | Excess (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Hot offences (form ≥ +0.6 run, the top 9% of legs), wind not out at 10+ | 1,312 | 328 | 9.53% | 6.69% | +2.83 | 2.01 |
| Hot offences and wind out at 10+ | 128 | 32 | 10.16% | 7.36% | +2.80 | 0.57 |
| Not hot, wind out at 10+ | 1,708 | 427 | 7.96% | 6.72% | +1.25 | 1.07 |

The hot-offence excess (CLA-121's one surviving ceiling flag) is the same with and without a strong out wind: +2.80 against +2.83. Wind adds nothing on top of offence quality, which is the opposite of what the interaction hypothesis needs.

### 5.7 The one lead: wind in on floors [W] and [I]

All three seasons, with the 2023 rows scored by a baseline fitted on data that includes them:

| Cut (floor legs at k = 5, 6, 7) | Legs | Games | Miss | Predicted | Centred excess (pp) | z by date | z by park |
|---|---:|---:|---:|---:|---:|---:|---:|
| In 10+ mph, all | 867 | 289 | 7.04% | 5.44% | +1.63 | 1.39 | 1.35 |
| 2023 | 315 | 105 | 6.67% | 5.52% | +0.54 | 0.31 | 0.32 |
| 2024 | 306 | 102 | 5.23% | 5.83% | +0.81 | 0.44 | 0.41 |
| 2025 | 246 | 82 | 9.76% | 4.83% | +4.03 | 1.57 | 1.54 |
| In 10+ mph, Wrigley removed | 726 | 242 | 7.02% | 5.65% | +1.41 | 1.09 | 1.06 |
| In 10+ mph, Wrigley only | 141 | 47 | 7.09% | 4.33% | +2.71 | 0.89 | 1.00 |
| In, any speed | 3,531 | 1,177 | 6.63% | 5.81% | +0.84 | 1.39 | 1.48 |
| In 10+ at k = 5 / 6 / 7 | 289 each | 289 | 12.11% / 6.92% / 2.08% | 9.35% / 4.98% / 1.98% | +2.79 / +1.97 / +0.12 | 1.49 / 1.38 / 0.15 | |

Three-season tilt coefficients [I]:

| Leg type | Feature | γ | SE (date-clustered) | z |
|---|---|---:|---:|---:|
| Floors | Signed wind out / 10 | −0.145 | 0.076 | −1.90 |
| Floors | Wind in only / 10 | +0.285 | 0.117 | 2.43 |
| Floors | Wind out only / 10 | −0.064 | 0.085 | −0.76 |
| Floors | Park factor × 10 | +0.531 | 0.146 | 3.63 |
| Ceilings | Signed wind out / 10 | +0.050 | 0.070 | 0.71 |
| Ceilings | Wind out only / 10 | +0.069 | 0.081 | 0.86 |
| Ceilings | Wind in only / 10 | −0.002 | 0.124 | −0.02 |
| Ceilings | Park factor × 10 | +0.015 | 0.171 | 0.08 |

What supports the lead: the sign is the same in all three seasons, it survives removing Wrigley, it is not one park (clustering by park gives the same z), and it grows toward the rung nearest the close. What argues against it: z is 1.4 on the class table and 2.4 on one of eight in-sample fits; 2025 supplies most of it; the walk-forward Brier gain is under one standard error; and the by-park mean residuals in §5.5 do not show totals falling short of the close when the wind blows in. It uses observed wind, so a forecast version would be weaker.

At the walk-forward coefficient (+0.16 per 10 mph) a 10 mph in wind moves a 5.5% floor miss to 6.4%, and 15 mph to 6.9%. Dropping every in-10+ game in the test seasons would have moved the floor hit rate from 94.62% to 94.71%.

Side observation for whoever owns the CLA-121 floor model: at closes of 7.5 and under, floors outside the in-wind class missed 2.39% against 3.80% predicted (3,846 legs, 1,282 games, centred z −3.6). The linear closing-total term is too pessimistic at low totals.

### 5.8 One day of pitch-level data: pull-air and wind direction [S]

2025-07-04, 15 games, 796 batted balls with coordinates and distance. For each ball the wind was projected onto the ball's own spray direction ("tail" ≥ +4 mph along the ball's path, "head" ≤ −4 mph).

| Group | Head wind: balls / HR / rate | No component: balls / HR / rate | Tail wind: balls / HR / rate |
|---|---|---|---|
| All air balls | 39 / 2 / 5.1% | 290 / 34 / 11.7% | 99 / 12 / 12.1% |
| Fly balls | 21 / 2 / 9.5% | 162 / 33 / 20.4% | 55 / 11 / 20.0% |
| Barrels | 4 / 0 / 0% | 56 / 29 / 51.8% | 25 / 11 / 44.0% |
| Pulled air balls | 19 / 1 / 5.3% | 85 / 25 / 29.4% | 36 / 8 / 22.2% |
| Hard fly balls (95+ mph, 20–38°) | 6 / 1 / 16.7% | 69 / 33 / 47.8% | 21 / 11 / 52.4% |

Mean distance of hard fly balls: 356 ft into a head wind, 381 ft with none, 378 ft with a tail wind. Tail-wind balls did not travel farther or leave the park more often. Head-wind air balls left the park less often (5.1% against 11.7%, z about −1.6), but they were also hit 3 mph softer. CLA-070's finding from the same day stands (pulled air balls are where home runs come from: 24.3% against 4.9% for other air balls); what one day cannot show is that wind toward the pull field changes it.

### 5.9 Tally

Cells and fits at |z| ≥ 2 out of about 120 examined (six expected by chance):

| Cell | z | Comment |
|---|---:|---|
| Park factor on floors [I] | 3.6 | Known from CLA-121; not a wind or barrel result |
| Low-close floors outside in-wind [I] | −3.6 | Baseline miscalibration, §5.7 |
| Floors, out under 10 mph, raw | −2.7 | −1.1 points once centred; no dose response |
| `pwz` × park on ceilings | +2.7 | Feature makes Brier worse |
| Floors, wind in only, three-season γ | 2.4 | The lead in §5.7 |
| Floors, Out To CF at 10+ | −2.3 | One of nine directions |
| `pwz` on floors | +2.2 | Feature makes Brier worse |
| Ceilings, hot offences with wind not out | +2.0 | CLA-121's scoring-form flag; not a wind result |

The only entries pointing toward a usable rule are the floor wind cells, and none of them holds at z ≥ 2 in the pre-specified walk-forward tilt.

## 6. Impact by priority area

| Priority | Finding | Effect on hit rate |
|---|---|---|
| Protected star floors (YES, \*PROT) | Batter YES legs do not reach 90% (home run base rate about 10%, 2+ total bases about 33%). Pitcher strikeout and outs floors are outside this feature. Nothing to change; \*PROT stays mandatory on every YES player prop | None |
| Right-tail breakouts | The home-run model's upper bands are over-predicted by 1.1–2.7 points and the barrel-interaction model was worse. A "barrel bat, wind out" YES pick has no support | None; do not add |
| NO ceilings on batter props | NO home run rated 90%+ is calibrated (93.65% both ways on 78,213 legs). The directional term is untested | Unknown; test specified in §8.3 |
| Independent tail-total and spread boosters | No wind, park-wind or power-wind veto earned on NO Over ceilings. BP-88's booster module has no MLB branch today, so there is nothing to change before April | 93.36% → 93.55% at best, inside noise |
| Dabble 16-leg accuracy | At 94.62% a leg, sixteen legs hit together 41.28% of the time. If two of the sixteen were MLB total floors and both gained the 0.09 point from the wind-in filter, the slip moves to 41.36%. No MLB Dabble legs exist on disk to test on | +0.08 point of slip probability at most |
| Combo multiplier efficiency | No leg here is re-priced by enough to change which legs a combo should hold. On a $100 leg bought at 94 cents, +0.09 point of hit probability is worth about $0.10 of expected return | Negligible |
| Pre-bet and post-mortem audit | Log wind class, signed wind, park factor and both flags on every MLB total leg. This is the cheapest way to settle §5.7 | Diagnostic only |

Stake guidance in dollars: **$0** behind any flag in this report. The flags do not change leg selection, rung choice or size. If a flag is ever promoted to a veto, the replacement follows the standing rule: move to a different game or player, never to a tighter rung.

## 7. Implementation spec (shadow only)

### 7.1 Thresholds

| Flag | Applies to | Fires when | Shadow action |
|---|---|---|---|
| `MLB03_WIND_IN_FLOOR` | YES Over a rung 4.5 or more runs under the closing total | Outdoor (roof probability under 0.5) and forecast wind component toward home plate ≥ 10 mph | Annotate; shadow probability = logit⁻¹(logit p_market_miss + 0.16 × min(in_mph, 15) / 10) |
| `MLB03_WIND_OUT_CEIL` | NO Over a rung 6 or more runs above the closing total | Outdoor and forecast wind component toward the outfield ≥ 10 mph | Annotate only; no tilt (γ not distinguishable from 0) |
| `MLB03_PULLAIR_WIND` | NO home run, NO total bases 4+ or 5+ on a batter | Batter `pull_air_b` in the top third of qualified hitters, wind toward his pull field ≥ 8 mph, outdoor | Annotate only; untested |
| `MLB03_PF_FLOOR` (owned by CLA-121) | YES Over floors | Shrunk log park factor ≥ +0.08 | Annotate; tilt +0.52 × pf × 10 on the miss logit |

The wind component for the two total flags comes from a forecast issued before the decision time, projected with the park azimuth (CLA-032 §5.2). Until that table is validated, the field-relative string may be used for post-game grading of the flag only, never for a pre-game decision.

### 7.2 Prototype (not executed)

```python
# cla167_mlb03_shadow.py -- prototype, NOT EXECUTED (python is refused in the research runner).
# Reads nothing but the dicts passed in; writes one JSON line per leg. No database, no network.
import json, math

OUT = {"Out To LF": -45.0, "Out To CF": 0.0, "Out To RF": 45.0}
IN_ = {"In From LF": -45.0, "In From CF": 0.0, "In From RF": 45.0}
ROOF = {"Dome", "Roof Closed"}

def parse_wind(text):
    """'12 mph, Out To LF' -> (12.0, 'Out To LF'). Field-relative string; grading use only."""
    if not text or " mph, " not in text:
        return 0.0, "None"
    spd, lab = text.split(" mph, ", 1)
    return float(spd), lab.strip()

def signed_out(speed, label, roof_closed):
    """+mph blowing out, -mph blowing in, 0 for cross, calm, varies or a closed roof."""
    if roof_closed:
        return 0.0
    if label in OUT:
        return speed
    if label in IN_:
        return -speed
    return 0.0

def tail_component(speed, label, spray_deg, roof_closed):
    """Wind along a ball hit at spray_deg (negative = left field)."""
    if roof_closed:
        return 0.0
    if label in OUT:
        return speed * math.cos(math.radians(spray_deg - OUT[label]))
    if label in IN_:
        return -speed * math.cos(math.radians(spray_deg - IN_[label]))
    if label == "L To R":
        return speed * math.sin(math.radians(spray_deg))
    if label == "R To L":
        return -speed * math.sin(math.radians(spray_deg))
    return 0.0

def w_pull(speed, label, stand, roof_closed):
    """Wind toward the batter's pull line: 30 degrees left of centre for R, right for L."""
    return tail_component(speed, label, -30.0 if stand == "R" else 30.0, roof_closed)

def shr(num, den, mu, m):
    return (num + m * mu) / (den + m)

def logit(p):
    return math.log(p / (1.0 - p))

def inv_logit(x):
    return 1.0 / (1.0 + math.exp(-x))

def score_total_leg(leg, wx):
    """leg: {leg_id, game_pk, side ('YES_OVER'|'NO_OVER'), rung, close_total, p_market_fail}
       wx:  {speed_mph, label, roof_closed, source ('forecast'|'observed'), issued_utc}"""
    so = signed_out(wx["speed_mph"], wx["label"], wx["roof_closed"])
    gap = leg["rung"] - leg["close_total"]
    flags, p_shadow = [], leg["p_market_fail"]
    if leg["side"] == "YES_OVER" and gap <= -4.5 and so <= -10.0:
        flags.append("MLB03_WIND_IN_FLOOR")
        p_shadow = inv_logit(logit(leg["p_market_fail"]) + 0.16 * min(-so, 15.0) / 10.0)
    if leg["side"] == "NO_OVER" and gap >= 6.0 and so >= 10.0:
        flags.append("MLB03_WIND_OUT_CEIL")          # annotate only, no tilt
    return {"leg_id": leg["leg_id"], "game_pk": leg["game_pk"], "side": leg["side"],
            "rung": leg["rung"], "close_total": leg["close_total"], "gap": gap,
            "wind_speed_mph": wx["speed_mph"], "wind_label": wx["label"],
            "roof_closed": wx["roof_closed"], "wind_signed_out_mph": so,
            "wx_source": wx["source"], "wx_issued_utc": wx["issued_utc"],
            "p_market_fail": leg["p_market_fail"], "p_shadow_fail": p_shadow,
            "flags": flags, "action": "SHADOW_ONLY", "stake_usd": 0.0,
            "model_version": "cla167_mlb03_v0"}

def score_batter_leg(leg, bat, wx):
    """leg: {leg_id, game_pk, batter_id, market ('HR'|'TB'), rung, side ('NO'), p_model_fail}
       bat: {stand, pull_air_num, pull_air_den, barrel_num, barrel_den, lg_pull_air, lg_barrel,
             pull_air_top_third_cut}   # all counts from dates strictly before the game date"""
    pa = shr(bat["pull_air_num"], bat["pull_air_den"], bat["lg_pull_air"], 120.0)
    br = shr(bat["barrel_num"], bat["barrel_den"], bat["lg_barrel"], 100.0)
    wp = w_pull(wx["speed_mph"], wx["label"], bat["stand"], wx["roof_closed"])
    flags = []
    if leg["side"] == "NO" and pa >= bat["pull_air_top_third_cut"] and wp >= 8.0:
        flags.append("MLB03_PULLAIR_WIND")
    return {"leg_id": leg["leg_id"], "game_pk": leg["game_pk"], "batter_id": leg["batter_id"],
            "market": leg["market"], "rung": leg["rung"], "side": leg["side"],
            "pull_air_b": pa, "barrel_b": br, "w_pull_mph": wp, "x_pa_wind": pa * wp,
            "p_model_fail": leg["p_model_fail"], "p_shadow_fail": leg["p_model_fail"],
            "flags": flags, "action": "SHADOW_ONLY", "stake_usd": 0.0,
            "wx_source": wx["source"], "model_version": "cla167_mlb03_v0"}

def write_rows(rows, path):
    with open(path, "a") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
```

### 7.3 Shadow-output schema

One JSON line per leg per decision time, appended to `research/claude_architect/shadow/mlb03_shadow.jsonl` (a new research file; no production table).

| Field | Type | Notes |
|---|---|---|
| `ts_decision_utc` | string | When the row was written; must precede first pitch |
| `leg_id`, `game_pk`, `venue_id` | string / int | Join keys |
| `leg_class` | string | `TOTAL_YES_OVER_FLOOR`, `TOTAL_NO_OVER_CEIL`, `BAT_NO_HR`, `BAT_NO_TB` |
| `rung`, `close_total`, `gap` | number | `gap` = rung − closing total at decision time |
| `p_market_fail` | number | Market-only probability the leg fails (CLA-121 gap, parity and price model, or the ask-implied value when a Kalshi quote exists) |
| `ask_cents`, `bid_cents`, `quote_width_cents` | number or null | From the Kalshi quote when one exists; rows 5 cents or wider are excluded from scoring (CLA-125) |
| `wx_source`, `wx_issued_utc` | string | `forecast` rows only may be scored for promotion |
| `wind_speed_mph`, `wind_from_deg`, `wind_label`, `roof_prob` | number / string | Forecast inputs |
| `wind_signed_out_mph`, `w_pull_mph` | number | Projections in §7.2 |
| `pf_log`, `pull_air_b`, `barrel_b`, `stand` | number / string | As-of features; null when the Statcast table is not restored |
| `flags` | array of string | Flag names from §7.1 |
| `p_shadow_fail` | number | Tilted probability; equals `p_market_fail` when no tilt applies |
| `action`, `stake_usd` | string / number | Always `SHADOW_ONLY` and `0.0` |
| `protected_picks`, `prot_required` | bool | Copied from the ticket: Protected Picks on for every Kalshi parlay, \*PROT on every YES player prop |
| `result`, `final_total`, `observed_wind_label`, `graded_utc` | filled after the game | For grading and for the forecast-against-observed audit |
| `model_version` | string | `cla167_mlb03_v0` |

### 7.4 Cautions for whoever wires this

1. **Observed against forecast.** Everything in §5 used the first-pitch string. Log both; score promotion only on the forecast. The share of forecast "in 10+" calls that the first-pitch string confirms is itself a number worth having after a month.
2. **Compare within season.** The market-only floor model was 1.41 points too pessimistic in 2024 and 0.89 too optimistic in 2025. A flag's excess must be measured against unflagged legs of the same season, not against the model alone.
3. **Do not reuse the two Freebuff sweeps as evidence.** FBQ-530's candidate table and FBQ-833's batter sweep both report gains that belong to the baseline, not the candidate (§5.1).
4. **Sign convention.** Spray is negative toward left field; a right-handed batter pulls to left. In `jq`, test the roof before the wind label, or roofed games with a stale label leak into the wind classes.

## 8. Promotion and kill criteria

### 8.1 Wind-in floor flag (`MLB03_WIND_IN_FLOOR`)

Scored on forecast-sourced shadow rows, outdoor games, one row per game-rung, 2027 season onward.

- **Promote to a veto** (replace the leg with a floor in a different game, never a tighter rung) only if all hold: at least 300 flagged games; flagged legs miss at least 1.5 points more than unflagged legs of the same season and gap; date-clustered z ≥ 2.5; the excess is positive in each of two seasons; and the tilted probability beats the market-only probability on Brier in both seasons.
- **Kill** at 200 flagged games if the excess is under +0.5 point or z is under 0.5, or at any season end where the excess is negative.
- **Expected timeline:** about 95 flagged games a season (289 in 2023–2025, the last of them a partial season). The kill test is reachable after the 2028 season. Promotion is not reachable before 2029, and at the measured effect (+1.6 points) it needs roughly 600 flagged games for z = 3 even if a game's three rungs were independent, which they are not. Plainly: this flag will most likely stay an annotation.

### 8.2 Wind-out ceiling flag and every barrel or power interaction on totals

No promotion path. Keep `MLB03_WIND_OUT_CEIL` as an audit annotation. Do not build a barrel × park × wind composite against the closing total; this is the third study to find nothing there (FBQ-530, CLA-032, this one).

### 8.3 Pull-air × wind on batter NO legs: the test that has not been run [P]

Preconditions: restore pitch-level Statcast for 2023–2026 with `hc_x`, `hc_y`, `stand`, `bb_type`, `launch_speed_angle`; save row-level out-of-sample predictions from `backtests/batter_walkforward.py` (today only band summaries exist).

- **Baseline B0:** the current projected-lineup model, which already holds `barrel_s`, `index_hr`, `temp_eff`, `wind_out`, `wind_cross`.
- **Challenger:** B0 plus `x_pa_wind` and `x_pa_park` (§3.1). Two terms, no others.
- **Folds:** train through season T − 1, test T, for T = 2024, 2025, 2026. Park azimuth and shielding fitted on seasons before T.
- **Primary cell, fixed in advance:** NO home run legs rated 90%+ by B0 where `pull_air_b` is in the top third and `w_pull` ≥ 8 mph. Secondary: NO total bases 4+.
- **Pass:** flagged legs hit at least 1.0 point below B0's prediction with date-clustered z ≥ 3 pooled, the same sign in at least two of three seasons, and the challenger's Brier in the 90%+ NO zone no worse than B0 in every season. Four tests in the family (two markets × flag and Brier); apply Holm.
- **Power:** at a 6.35% home-run rate, z = 3 needs 2,379 flagged legs for a 1.5-point effect and 5,352 for a 1.0-point effect. The 90%+ NO zone holds about 26,000 legs a season; a flag that fires on 5% of them gives 1,300 a season, so three seasons can detect 1.5 points and cannot detect 1.0.
- **Fail:** anything else. Then drop the directional term for good and keep barrel rate where it already is, inside the base model.
- **Forward check before any live use:** one month of 2027 shadow rows against real Kalshi asks at quote width under 5 cents. The flag must make NO legs hit below their ask, not merely below the model.

## 9. Limits

- **No true barrel or pull-air series was computed in this session.** The barrel evidence is second-hand [V] from two Freebuff result files, one of which has a known baseline fault. Coefficients were used; significance claims from those files were not.
- **The power proxy's fidelity is unknown.** Runs per hit is a stand-in chosen for availability. Its nulls should be read as "no sign of an offence-quality × wind effect", not as a test of barrel rate.
- **Legs are synthetic.** Rungs at fixed distance from the close, scored against a market-only model fitted on a six-book retail consensus. No Kalshi ask, no fee, no quote width. MLB legs on Kalshi may be priced differently from this model.
- **Weather is observed, not forecast**, and the 2025 season ends on Aug 16 in the closing-line cache, so September and cold-weather games are under-represented in the second test fold.
- **Two test seasons.** Date-clustered errors treat days as independent; a season-level shock (2024 floors ran 1.4 points safe) is not captured, which is why floor tables are centred by season.
- **Handedness could not be used at game level.** Lineup handedness and pitcher hand are not in the schedule cache, so "wind toward the pull side" was only examined on the one-day sample.
- **About 120 cells were examined** with no formal correction; §5.9 lists everything that crossed |z| = 2.
- **The prototype is unexecuted** and the shadow file does not exist yet.

## 10. Files

Written by this brief, all under `research/claude_architect/reports/`:

| File | Content |
|---|---|
| `cla-167_walk_forward_validation_barrel_and_pull_air_ball_vs_park_and.md` | This report |
| `CLA-167_scripts/wx.jsonl` | 7,303 games: `pk`, date, venue, roof condition, temperature, wind speed `ws`, field-relative direction `wd` |
| `CLA-167_scripts/pwr.jsonl` | 7,289 games: as-of shrunk runs-per-hit power proxy for home and away, games played so far |
| `CLA-167_scripts/wf_tilt.jsonl` | Output of the walk-forward tilt pass: baseline check, fold-centred class tables, 22 tilt rows |
| `CLA-167_scripts/README.md` | Field guide and the exact `jq` programs |

Read but not modified: `research/discovery/niche_micro_stats_catalog.md`, the CLA-032, CLA-070, CLA-086 and CLA-121 reports and extracts, `research/freebuff_runs/fbq530_*` and `fbq833_*`, `research/mlb_specialist/backtests/batter_results_proj.json`, `research/mlb_specialist/features/batter_features.py`, `research/live_snipe/tail_total_boosters.py`.
