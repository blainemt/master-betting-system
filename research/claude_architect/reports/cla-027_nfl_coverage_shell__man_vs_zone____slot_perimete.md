# CLA-027 — NFL Coverage-Shell (Man vs Zone) & Slot/Perimeter WR Target-Share Prop Model

Claude Architect (Worker 2), Sat Dec 26 2026 (PT). Research and specification only. No production code, live database, daemon, bet or git push was touched.

**Status of the numbers in this report.** Nothing was measured in this run. Python and DuckDB calls were denied by the session's permission layer (the parallel runner passes no `--allowedTools`; CLA-023 §7 T0 already reports this), so no parquet or CSV was opened. Every repo number below is quoted from an existing document and cited. Every other number is arithmetic on stated assumptions and is tagged. The only measured man/zone figures are the 2025 descriptive tables in the NFL Specialist's CoS-061 audit, quoted in §2.2 and §3.3.

Evidence tags: **[C]** cited from a repo file (path given) · **[H]** hypothesis or illustrative assumption, to be measured · **[P]** prior value for a parameter that must be fitted · **[V]** external fact recalled from memory, verify on first fetch.

---

## 1. Summary and recommendation

1. **The model in the brief cannot be backtested as written, because its inputs do not exist yet.** The only PFF capture is one season-to-date snapshot taken today (`data/_guardian_paid_feeds/pff/2026-12-26/`, five summary files). It has no season, week or date column, and man/zone splits and weekly files were not captured (CLA-010 §1.1 S1, §1.3) [C]. There is no CB shadow or WR/CB matchup data anywhere in the repo. nflverse play-level man/zone labels exist for past seasons (2022–2025 files are downloadable; the 2025 file is on disk outside the repo), but the 2026 file does not exist, because labels are published only after the postseason (`research/nfl_specialist/cos061_nfl_track_a_b_specs_2026-12-23.md` §1; `research/library/FACTORS_NFL.md:25`) [C]. `data/raw/nfl_factors/`, where the earlier man/zone feature read them (`nfl_factors/props.py:39-59`), was offloaded to Drive on Nov 22 [C]. So there is no in-season man/zone source of any kind today.

2. **The closest earlier tests were all negative, and I recommend not repeating them.**
   - `P-MANZONE` (opponent prior-season man rate × player prior-season man-minus-zone yards per target): coefficient −0.0152, t-ratio −0.76, n = 4,121; betting test −15.6% ROI [−32.8%, +1.6%], "underpowered" (`research/nfl_factors/RESULTS.md:231,406`) [C].
   - FBQ-366 (coverage and pressure latents from box/PBP/snap proxies × target depth, anchored on the closing line): worse than the close on both folds, ΔBrier +0.0003 to +0.0012, 0 of 24 tests significant [C].
   - FBQ-412 (coverage/run-funnel matchup buckets): NO EDGE; tail bands not estimable [C].

3. **The arithmetic says why the mean effect is small (§3).** A receiver's season baseline already contains the shell mix he has faced. Only the *difference* between this opponent's man rate and that mix matters, multiplied by the receiver's man-minus-zone split. A typical matchup moves the receiving-yards mean by about 1 yard (about 1 pp at the main line); an extreme one by about 4 yards (about 4 pp) [H]. The single-leg cost on Kalshi is about 2.4 pp at the main line.

4. **Player-level "YPRR vs man / vs zone" is mostly noise at one-season samples (§3.2).** For a full-time starter the sampling error of the man-minus-zone YPRR difference is about 0.57 yards per route, the same size as the differences usually quoted [H]. After correct shrinkage, 60–90% of a player's raw split is removed. The earlier `P-MANZONE` feature shrank with 10 pseudo-targets where roughly 50–200 are needed, so it tested a feature that was mostly noise. Its null result says little about the mechanism, but it does show the player-level split is not usable as is.

5. **The part worth building is the dispersion ("shape") channel, not the mean.** Man coverage lowers catch rate and raises target depth; zone does the reverse. On 2025 labels the catch rate was 59.4% against man and 70.6% against zone, with target depth 9.0 against 7.5 yards, while value per target barely differed (CoS-061 §3.3) [C]. At an almost unchanged median, a 25-point rise in opponent man rate raises game SD by about 6%, lifts a ceiling rung (100+ yards) by about 1.4 pp and lowers a floor rung (25+ yards) by about 1.1 pp in an illustrative case (§3.3) [H]. That is a twist a main-line model cannot see. It is about the size of the Kalshi tail-rung cost, so I expect a calibration improvement for the joint simulation, not a standalone edge.

6. **Recommended sequence (§6), cheapest first, with a stop after each gate:**
   - **G0–G1 (one Freebuff day):** restore nflverse participation, audit label coverage, measure how reliable each ingredient is. If the defence man rate is not stable or the shell does not change per-target variance, stop.
   - **G2–G3:** a "value of information" backtest on 2020–2024/25 outcomes using lagged in-season labels. It asks whether weekly man/zone knowledge would have helped at all. One pre-registered slope carries the test (§6.4).
   - **G4:** market test on the clean 2023–2025 panel.
   - **G5:** forward paper test on Kalshi `KXNFLREC` / `KXNFLRECYDS` ladders with weekly PFF captures, weeks 17–18 as a plumbing rehearsal and the 2027 season as the real test.

7. **My priors [P]:** standalone edge against the close, at most 5–8%. A dispersion feature that improves tail calibration of the NFL simulation, about 20%. Player-specific splits surviving the reliability gate, about 15%. CB shadow module reaching a testable sample within one season, under 10%.

8. **Nothing here changes the live posture.** NFL props stay excluded (`nfl_props.exclude_all=true`, week-16 audit, Dec 26) [C].

---

## 2. What exists today

### 2.1 Data inventory

| Item | Where | State | Consequence |
|---|---|---|---|
| PFF `receiving_summary` | `data/_guardian_paid_feeds/pff/2026-12-26/`; normalized parquet in `research/matchup_features/cos100_paid_feeds/normalized/2026-12-26/` | 496 rows, 67 columns; season to date; no season/week column [C: `RUN_2026-12-26.md:37,73`; CLA-010 S1] | Has `routes`, `targets`, `yprr`, `route_rate`, `slot_rate`/`slot_snaps`, `wide_rate`/`wide_snaps`, `inline_rate`/`inline_snaps`, `avg_depth_of_target`, contested fields [C: `csv_schema.json:651-692`]. **No man/zone split.** |
| PFF `defense_coverage_summary` | same | 809 rows, 60 columns [C] | Has `snap_counts_coverage`, `coverage_snaps_per_target`, `yards_per_coverage_snap`, `avg_depth_of_target` [C: `csv_schema.json:488-527`]. **No man/zone, no alignment, no shadow.** |
| PFF man/zone, weekly files, WR/CB matchup chart | none | Not captured (CLA-010 §1.3, §5.4) [C] | Core inputs of the brief are missing. Forward capture only. |
| PFF sample sizes | CLA-010 S4 | Targets: median 15, 75th pct 41, max 150. Routes: median 104. Coverage snaps: median 45 [C] | Half the rows are too thin for any split. |
| PFF ↔ nflverse ids | `data/raw/nfl_v4/roster_weekly_2026.csv` | 1,871 matched by PFF id, 33 by name [C: `RUN_2026-12-26.md:93`] | Crosswalk is solved. |
| nflverse participation (`defense_man_zone_type`, `defense_coverage_type`, `route`, `offense_players`, `defense_players`) | 2025: `/workspace/nfl_cos050_051/raw/pbp_participation_2025.csv` (outside the repo). 2022–2025 release assets return HTTP 200; **2026 returns 404**. The earlier copy at `data/raw/nfl_factors/participation_{y}.csv` (`props.py:44`) was offloaded to Drive on Nov 22 [C: CoS-061 §1.1–1.2] | 2025: 45,184 rows, 285 games; man/zone label present on 99.92% of pass plays; man 6,118 and zone 13,604 pass plays (31.0% man); `route` present on 90.62%. Source is NGS before 2023 and FTN from 2023, released after the postseason [C: `FACTORS_NFL.md:25`]. Earlier work used 2016–2024 [C: `FEATURES.md:5,16`] | Historical labels support a retrospective test only. There is a vendor break at 2023. |
| FTN charting | `/workspace/nfl_cos050_051/raw/ftn_charting_{2023..2026}.csv`; also via `data/raw/nfl_v2/sources/*.json` (`props.py:20-37`) | 2026 weeks 1–15 present in season; `n_blitzers`, `is_contested_ball`, `is_screen_pass` and others [C: CoS-061 §1.1] | Blitz rate is available in season and is a usable shell covariate. |
| NGS weekly receiving; depth charts | `/workspace/nfl_cos050_051/raw/ngs_receiving.csv.gz`; `depth_charts_{2025,2026}.csv` | NGS has `avg_cushion`, `avg_separation`; 2026 weeks present. Depth charts carry a timestamp `dt` (360 snapshots in 2026) with `pos_abb`, `pos_slot`, `pos_rank` [C: CoS-061 §1.1] | Free in-season proxies: cushion faced (press tendency), listed slot/outside role, CB side. |
| Weekly stats, snaps | `data/raw/nfl_week_2020..2026.csv`, `data/raw/nfl_v2/snap_counts_2020..2026.csv` | Present [C: file listing] | Targets, air yards, snaps. No routes. |
| PBP | `research/matchup_features/cos095b_impact/cache/play_by_play_{2024,2025}.parquet`; `data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz` | Present [C: file listing] | Per-target yards, air yards, pass location. |
| Historical prop panel | `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` | 41,038 contracts 2023–2025 (rec yds 21,145; rush yds 10,105; receptions 9,788) [C: FBQ-412]. Clean rebuild with 8 same-game leak columns removed [C: `OPEN_ITEMS.md:1502`] | Use only the clean file. The original stored unlagged same-game `wopr`, `target_share`, `air_yards_share`, `snap_pct`, `offense_snaps` and inflated results by +17.14 pp [C: `OPEN_ITEMS.md:1422`]. |
| Historical alt rungs (sportsbook) | same panel | Low alts available for 1.3% (R-1) and 0.0% (R-2) of NFL rows [C: FBQ-416]. Band ≥0.90 has 0 YES and 19 NO legs in three seasons; max YES ask about 0.89 [C: FBQ-412] | **Tail rungs cannot be tested against historical sportsbook prices.** |
| Kalshi NFL receiving ladders | series `KXNFLREC`, `KXNFLRECYDS` (+ `…PROT`) | 411,984 and 639,786 quote rows, Oct 28 → Dec 21 2026, 91 events, weeks 8–15, held in `master.db` [C: `fbq190_rec_recyds_edge_2026-12-22.md` §2] | The only real tail-rung prices. I may not open the DB; an export is needed (ticket C27-09). Over ask + under ask averages 1.0125 (receptions) and 1.0137 (rec yds) [C]. |
| Odds API history | `data/odds_api_historical/event_odds/sport=nfl/kind={open,close}` | Present (20 parquet files in `kind=close`) [C: file listing]. Being profiled by CLA-026 | Possible second source of ladders. Not profiled here. |

One inconsistency to resolve: FBQ-412 reports the Dec-2026 quote log has only game-level NFL series, while the NFL Specialist found the receiving ladders in `master.db` `quotes`. Both can be true if the two stores differ. The export in C27-09 settles it.

### 2.2 Earlier results that constrain this design

| Result | Finding | What I take from it |
|---|---|---|
| `P-MANZONE`, `nfl_factors` round 1 | Coef −0.0152, t −0.76, n 4,121; ROI −15.6% [−32.8%, +1.6%], underpowered [C] | Prior-season, per-target, yards only, 10 pseudo-targets. Noise-dominated (§3.2). `LITERATURE.md:7` says "do not repeat it" [C]. I do not. |
| `P-CB1` (opponent CB1 out) | rec: −0.0364 (t −1.82, n 3,217); yds: +0.0286 (t +1.43, n 3,362); betting samples 22 and 44, underpowered [C: `RESULTS.md:205-206,380-381`] | The nearest thing to a shadow test. Mixed sign, tiny bet sample. |
| `P-HEIGHT` (WR height minus opp CB height) | yds +0.0425, t +2.12, n 4,862; ROI −18.8%, underpowered [C] | A physical matchup term had the only t above 2 and still lost money. |
| Props family, 55 tests | "all rejected/underpowered" [C: `NEGATIVE_RESULTS.md:1965`] | Family-wise bar is high. |
| FBQ-366 | NFL receiving, F1 n 10,505, F2 n 10,800: three variants all worse than close; proxy ROI −4.3% to −12.9% [C] | Mean-shift matchup terms add nothing over the close. Its "next hypothesis" asks for prospectively captured man/zone charting, which is this brief. |
| FBQ-412 | 10 pre-registered coverage buckets, 96 tests, 0 significant [C] | Same. |
| NFL receptions v2 (Oct 20) | GLM, XGBoost, LightGBM, ensemble all worse than the v1 ridge [C: `NEGATIVE_RESULTS.md:11`] | Do not add model capacity. Add structure. |
| NFL WR receiving yards v1 | Ridge mean + Normal error: "badly calibrated tails"; replaced by GLM + empirical residual quantiles [C: `NEGATIVE_RESULTS.md:8`] | The tail shape is a known weak point. It is the right target. |
| NFL ≥80% raw overconfidence | 80–90% bucket: n 184, claimed 84.1%, hit 59.8% (−24.4 pp). Dabble rec-yds unders: n 24, 25.0% hit vs 84.3% claimed. 72.8% of excess misses fall in the stale-snap bug window [C: `nfl_80plus_overconfidence_fix_2026-12-23.md`] | Input freshness dominates everything. No shell feature matters until inputs are verified per slate. |
| FBQ-190 / NS-3 | Same-player receptions + receiving yards joint lift J ≈ 1.55–1.70 against single-leg prices; executability unknown [C] | The joint simulation in §4 must reproduce this dependence. It is a free validation target. |
| CLA-010 §5.4 | Compound receiving-yards variance formula; "the one market where a feed column (aDOT) can plausibly move dispersion enough"; ticket C10-13 [C] | This report extends that formula by shell and alignment. |
| CoS-061 Track B, descriptive (2025 labels, 17,478 targets) | Man: n 5,358, catch 59.4%, aDOT 9.00, deep-target share 23.9%, EPA per target 0.169. Zone: n 12,120, catch 70.6%, aDOT 7.46, deep share 19.8%, EPA 0.148. Across 32 defences, two-high rate correlates −0.558 with man rate and −0.422 with aDOT allowed. "Descriptive signals only", not tested out of sample [C: CoS-061 §3.3] | The only measured shell effects in the repo. Catch rate and depth differ clearly by shell; value per target barely does. That is the dispersion pattern of §3.3. |
| Literature notes | QB man/zone splits: "overall QB performance predicts coverage performance better than own split" (Riske 2019). WR slot rate year-over-year r = 0.75. No verified coefficient for man/zone, slot or shadow effects on receivers; "Do not manufacture precision to fill a table" [C: `FACTORS_NFL_EFFECTS.md:130,144,478`; `FACTORS_NFL.md:74,78,217`] | Supports heavy shrinkage of splits. Alignment share is a stable trait and can be used with little shrinkage. |

---

## 3. Effect-size budget

This section is arithmetic on stated assumptions. It sets expectations and thresholds before any data is touched.

### 3.1 Mean channel

Let `R` be routes, `m_g` the man share the receiver will face this game, `m̄_i` the man share he has faced to date, and `θ^M`, `θ^Z` his targets per route against man and zone. His season rate is already `θ̄_i = m̄_i·θ^M + (1 − m̄_i)·θ^Z`. The shell-driven change in expected targets is therefore

```
ΔE[T] = R · (m_g − m̄_i) · (θ^M − θ^Z)
```

| Scenario [H] | R | m_g − m̄ | θ^M − θ^Z | Δ targets | Δ receptions (×0.65) | Δ yards (×7.5) | Δp at main line, yards (SD 36) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Typical | 35 | 0.10 | 0.03 | 0.105 | 0.07 | 0.8 | 0.9 pp |
| Extreme (top few % of matchups) | 35 | 0.25 | 0.06 | 0.525 | 0.34 | 3.9 | 4.3 pp |

`Δp ≈ φ(0)·Δμ/σ = 0.399·Δμ/σ`. The cost of one Kalshi leg at p = 0.50 is the taker fee `0.07·p·(1−p)` = 1.75 pp plus half the quoted overround (0.63–0.69 pp), about 2.4 pp. Only the extreme row clears it, and that row assumes the true split is known exactly, which §3.2 shows it is not.

The league man share was 31.0% of labelled pass plays in 2025 (6,118 of 19,722) [C: CoS-061 §1.1]. The spread between teams is not reported anywhere in the repo, so the `m_g − m̄` values above are assumptions.

Check on a quoted PFF row (CLA-010 §1.2, §5.4) [C]: Lamb has 150 targets in 14 games, catch rate 0.68, 13.4 yards per reception, YPRR 2.81. That implies TPRR `2.81/(0.68·13.4) = 0.308` and 34.7 routes per game. With an assumed archetype split of +0.15 log-odds against man [H], `θ^M − θ^Z ≈ 0.308·0.692·0.15 = 0.032`. A defence 17 points more man-heavy than his mix to date adds `34.7·0.17·0.032 = 0.19` targets, about 1.7 yards on a mean of 97 with SD 54, or about 1.3 pp at the main line.

### 3.2 How noisy are player splits?

**Targets per route.** Take a starter with 120 routes against man (30 targets) and 330 against zone (70 targets). The log-odds difference is `δ = logit(0.250) − logit(0.212) = 0.214`. Its sampling variance is

```
v = 1/30.5 + 1/90.5 + 1/70.5 + 1/260.5 = 0.0619      →   SE(δ) = 0.249  (about 4.3 pp of TPRR)
```

A 3.8-point raw difference in TPRR sits 0.86 standard errors from zero. If the true between-player SD of `δ` is `τ = 0.10` [H], the empirical-Bayes weight on the raw split is `τ²/(τ² + v) = 0.14`; at `τ = 0.20` it is 0.39.

**Yards per route.** Per-route yards have SD about 5.35 (target probability 0.22, per-target second moment about 142, from §3.3) [H]. Then

```
SE(YPRR_man, 120 routes) = 0.49     SE(YPRR_zone, 330 routes) = 0.29     SE(difference) = 0.57
```

If the true between-player SD of the YPRR split is 0.25 [H], reliability is `0.0625/(0.0625 + 0.325) = 0.16`; at 0.40 it is 0.33.

**Implication for the earlier test.** `manzone_prior()` weights the raw per-target yard split by `n_man/(n_man + 10)` (`props.py:58`, which simplifies to `(ȳ_man − ȳ_zone)·n_man/(n_man+10)`; the zone mean is not shrunk). With per-target yard SD about 10.5 and a true split SD of 0.75–1.5 yards per target [H], the correct pseudo-count is `σ²/τ² ≈ 50–200`. At 30 man targets the feature used weight 0.75 where 0.13–0.38 was warranted.

**What is reliable.** The defence's man rate. After six games at about 35 coverage snaps, `SE = √(0.3·0.7/210) = 3.2 pp`. Against a between-team SD of about 8 pp [H], reliability is about 0.86. Archetype-level shell effects (all perimeter receivers, all slot receivers) pool thousands of routes and are estimable. So the usable signal is **defence shell rate × archetype shell effect**, with a heavily shrunk player deviation on top.

### 3.3 Dispersion channel

Per target, yards are `X = 0` with probability `1 − c`, otherwise a per-catch draw with mean `μ_c` and SD `σ_c`:

```
E[X]   = c·μ_c
E[X²]  = c·(σ_c² + μ_c²)
Var(Y) = E[T]·Var(X) + Var(T)·E[X]²            (CLA-010 §5.4)
```

Illustrative parameters: zone `c = 0.70, μ_c = 10.5, σ_c = 8`; man `c = 0.58, μ_c = 13.5, σ_c = 13`. The catch rates are close to the 2025 measurements (0.706 zone, 0.594 man) [C: CoS-061 §3.3]. The per-catch means and SDs by shell have not been measured and are assumptions [H]; ticket C27-05 measures them. Hold `E[T] = 8`, `Var(T) = 1.3·E[T]`.

| Man share faced | E[X] | Var(X) | Mean Y | SD Y | Median (approx.) | P(Y ≥ 25) | P(Y ≥ 100) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 (all zone) | 7.35 | 68.0 | 58.8 | 33.2 | | | |
| 0.25 | 7.47 | 86.6 | 59.8 | 35.7 | 52.8 | 85.6% | 12.8% |
| 0.50 | 7.59 | 105.2 | 60.7 | 38.0 | 53.0 | 84.5% | 14.2% |
| 1 (all man) | 7.83 | 142.4 | 62.6 | 42.2 | | | |

Tail columns use a Gamma distribution matched on mean and SD (shapes 2.805 and 2.559; incomplete-gamma series worked by hand, so treat the last digit as approximate). They are illustrations, not simulations. The pattern is the point: from 25% to 50% man, the median barely moves (52.8 → 53.0), SD rises 6.4%, the floor rung loses about 1.1 pp and the ceiling rung gains about 1.4 pp.

A general approximation, used as the pre-registered test regressor in §6.4: with the mean fixed, a change `V = Δ ln σ` moves the exceedance probability at standardized distance `z` by

```
Δp(z) ≈ φ(z) · z · V
```

It is zero at the median, peaks at `z = ±1` (0.242·V) and changes sign across the median. With `V = 0.062` the peak is 1.5 pp.

### 3.4 What this is worth

- A single Kalshi tail leg at p = 0.85 costs about 0.9 pp in fee (1 cent under the repo's per-contract `ceil` convention) plus about 0.65 pp half-overround. A 1.1–1.5 pp shape effect in an extreme matchup does not clear that alone.
- In the parlay equation of `MODEL_BLUEPRINT.md` (`EV = Π p_true/ask`), a systematic 1.2 pp overstatement on 20 floor legs is `0.988^20 = 0.79`. So the shape term matters as **calibration and as a veto** (for example: demote floor-rung YES legs on high-aDOT perimeter receivers against man-heavy defences) even when it is not an edge.

---

## 4. Model specification

The model is a per-game joint simulation in the sense of Blueprint Layer 2. It produces receptions and receiving yards for every receiver on a team from the same draws, so same-player and same-team legs are coherent.

### 4.1 Notation

| Symbol | Meaning |
|---|---|
| `i, o, d, g` | receiver, his offence, the opposing defence, the game |
| `τ` | decision timestamp; all inputs must satisfy `info_ts < τ ≤ kickoff − 60 min` |
| `s ∈ {M, Z}` | coverage shell on a dropback: man or zone |
| `a ∈ {W, S, I, B}` | alignment on a route: wide, slot, inline, backfield |
| `D_g` | team dropbacks |
| `R_i` | routes run; `ρ_i = R_i / D` |
| `T_i, C_i, Y_i` | targets, receptions, receiving yards |
| `w_i = (w_i^W, w_i^S, w_i^I)` | alignment shares, from PFF `wide_rate`, `slot_rate`, `inline_rate` |
| `post(x/n; k, π)` | beta-binomial posterior mean `(x + k·π)/(n + k)` |

### 4.2 Shell mix of the game

Lagged, exponentially weighted counts for defence `d` before week `w`:

```
N_d = Σ_{w'<w} λ^{(w−1−w')} · cov_snaps_{d,w'}          X_d = Σ_{w'<w} λ^{(w−1−w')} · man_snaps_{d,w'}
m̂_d = (X_d + k_m·m_prior,d) / (N_d + k_m)
m_prior,d = 0.5·m_{d,prev season} + 0.5·m_lg            (same carry-over rule as nfl_factors.props.ewma_by_team)
```

Start values [P]: `λ = 0.90` per week, `k_m = 120` coverage snaps. On a defensive-coordinator change, replace `m_{d,prev}` with the new coordinator's previous unit [H] or with `m_lg`.

Opponent adjustment (defences call more man against some offences):

```
logit m_g = logit m̂_d + β_o·(logit m̂faced_o − logit m_lg) + β_b·(blitz_d − blitz_lg)
```

`m̂faced_o` is the same estimator computed on the offence's dropbacks. Start `β_o = 0.5`, `β_b = 0` [P]; fit on earlier seasons only.

Game-to-game dispersion (the game plan is not the season average):

```
M_g ~ Beta(m_g·φ_g, (1 − m_g)·φ_g)
```

`φ_g` is fitted from the between-game overdispersion of man share within defence-season. It must be sampled in every simulation; fixing `M_g = m_g` understates tail width (Blueprint Layer 2, last bullet).

Receiver-level exposure: `m_{i,g} = clip(κ_i · M_g, 0, 1)`, where `κ_i` is the ratio of the receiver's man-route share to his team's, shrunk to 1 with `k = 300` routes [P]. It captures receivers who play mainly on third down.

**Fallback when no weekly feed exists (`m̃_d`).** There is no in-season man rate today (§2.1). A nowcast can be trained on label seasons and applied in season from free inputs, all lagged to weeks `< w`:

```
logit m̃_{d,w} = a_0 + a_1·logit m_{d,prev season} + a_2·blitz_d + a_3·deep_rate_allowed_d + a_4·adot_allowed_d
               + a_5·cushion_allowed_d + a_6·1[new coordinator]
```

Inputs are FTN blitz share, PBP deep-target rate and aDOT allowed, and the NGS average cushion of opposing receivers. CoS-061 reports defence-level correlations of two-high rate with aDOT allowed (−0.422) and with man rate (−0.558) for 2025 [C], so these inputs carry some shell information. Use `m̃_d` in place of `m̂_d` only if it passes the G1 rule in §6.2. Rows built from it carry `shell_source = 'nowcast'`.

### 4.3 Route volume

```
D_g ~ NegBin(mean = D̂_g, size = r_D)                       D̂_g from the existing game engine (plays × pass rate)
ρ_i ~ Beta(a_i, b_i)                                        posterior of routes / team dropbacks (PFF route_rate), widened for role risk
R_i | D_g, ρ_i ~ Binomial(D_g, ρ_i)
```

Availability is a mixture over injury states, as in Blueprint Layer 1. When a teammate is out, `ρ` of the remaining receivers is re-drawn from the "teammate out" posterior. That logic belongs to the existing vacated-share module and is not redefined here.

`R_i^M | R_i, m_{i,g} ~ Binomial(R_i, m_{i,g})`, `R_i^Z = R_i − R_i^M`.

### 4.4 Targets per route by shell

Overall rate, then a shrunk split around it.

```
θ̂_i = post(T_i / R_i; k_θ, θ_pos)                                          k_θ = 150 routes [P]

δ_i^raw = logit((T_i^M + ½)/(R_i^M + 1)) − logit((T_i^Z + ½)/(R_i^Z + 1))
v_i     = 1/(T_i^M + ½) + 1/(R_i^M − T_i^M + ½) + 1/(T_i^Z + ½) + 1/(R_i^Z − T_i^Z + ½)

δ̂_i = δ_{a(i)} + B_i·(δ_i^raw − δ_{a(i)}),      B_i = τ_a² / (τ_a² + v_i)
τ_a² = max(0, Var_a(δ^raw) − mean_a(v))          (method of moments, earlier seasons only)
```

`a(i)` is the receiver's archetype: perimeter WR (`w^W ≥ 0.6`), slot WR (`w^S ≥ 0.5`), move WR (neither), inline TE, slot TE, RB. `δ_a` is the pooled archetype split. If `τ_a² = 0` then `B_i = 0` and only the archetype effect remains. This is the expected outcome for most archetypes (§3.2).

Recover the two rates so that the season mix reproduces `θ̂_i`. Solve for `ℓ` in

```
m̄_i·σ(ℓ + δ̂_i) + (1 − m̄_i)·σ(ℓ) = θ̂_i           →  θ_i^Z = σ(ℓ),  θ_i^M = σ(ℓ + δ̂_i)
```

by bisection (first-order start `ℓ ≈ logit θ̂_i − m̄_i·δ̂_i`). This step enforces the point of §3.1: the shell changes the forecast only through `m_{i,g} − m̄_i`.

Defence allowance by shell and alignment, a shrunk log ratio:

```
η_d^{s,a} = ln( post(T_allowed_d^{s,a} / R_faced_d^{s,a}; k_η, θ_lg^{s,a}) / θ_lg^{s,a} )        k_η = 400 routes [P]
θ_{i,g}^s = σ( logit θ_i^s + Σ_a w_i^a · η_d^{s,a} )
```

When the shell-by-alignment cell is not available from the feed, drop the `s` superscript on `η` and use alignment only.

**If the feed gives only YPRR and routes by shell** (no targets or receptions by shell), fuse it through the identity `YPRR^s = θ^s·c^s·μ_W^s`:

```
Δ^raw = ln YPRR^M − ln YPRR^Z
v_Y   = σ_r²/(R^M·(YPRR^M)²) + σ_r²/(R^Z·(YPRR^Z)²)             σ_r = SD of yards per route, about 5.3 [P] (§3.2)
Δ̂     = Δ_a + B·(Δ^raw − Δ_a),      B = τ_Y² / (τ_Y² + v_Y)
Δ ln θ = f_θ·Δ̂,    Δ ln c = f_c·Δ̂,    Δ ln μ_W = f_μ·Δ̂,          f_θ + f_c + f_μ = 1
```

The loadings `f` are archetype-level regression slopes of each component's log split on the YPRR log split, fitted on label seasons from play-by-play. Start `f = (0.3, 0.4, 0.3)` [P]. A zero-yard shell (`YPRR^s = 0`) gets `B = 0`.

### 4.5 Target-share closure

Team targets must add up. For each simulation and shell, with `A^s` the team's aimed attempts under shell `s` (dropbacks under `s` × (1 − sack, scramble and throwaway rate)):

```
T_i^s = A^s · (R_i^s·θ_{i,g}^s) / Σ_j (R_j^s·θ_{j,g}^s)        drawn as Multinomial(A^s, shares)
```

The shell-conditional target share is `sh_i^s = R_i^s θ_i^s / Σ_j R_j^s θ_j^s`, and the game share is `m·sh_i^M + (1 − m)·sh_i^Z`. The testable hypothesis **H2** is that `sh^M` is more concentrated on perimeter receivers and `sh^Z` spreads toward slot, TE and RB. A Dirichlet-multinomial with concentration `φ_T` [P] supplies the overdispersion. The multinomial also gives teammates the negative dependence that independent draws would miss.

### 4.6 Catch and yards per catch

```
c_i^s  = σ( logit post(C_i/T_i; 80, c_pos) + γ_c^{s,a(i)} + b_c·(adot_i − adot_a) + ζ_d^{s} )
C_i^s ~ Binomial(T_i^s, c_i^s)
```

`γ_c^{s,a}` is the archetype shell effect on catch rate; `ζ_d^s` the defence's shrunk catch-rate allowance.

Per-catch yards `W` are a two-part mixture fitted by shell × archetype × aDOT bucket on play-by-play from earlier seasons only:

```
with prob 1 − π_x^{s}:   W = −3 + Gamma(shape α^{s}, scale β^{s})          ordinary catch
with prob π_x^{s}:       W = 20 + LogNormal(μ_x^{s}, σ_x^{s})              explosive (20+ yards)

logit π_x^{s} = e_0^{s,a} + e_1·adot_i + e_2·ln(def_expl_allowed_d / lg)
α^{s}·β^{s} − 3 = u_0^{s,a} + u_1·adot_i + player YAC term (shrunk, k = 60 receptions [P])
```

`Y_i = Σ_s Σ_{c=1}^{C_i^s} W_c`. The ordinary part of each sum is drawn in one step because a sum of `n` Gamma(α, β) draws is Gamma(nα, β). This replaces CLA-010's `σ_c = κ0 + κ1·adot` with a shell-specific version; C10-13's `κ` fit is the special case with no shell and no mixture.

### 4.7 CB shadow module (optional, lowest priority)

Shadow coverage means one cornerback follows one receiver across the formation. No public play-level source identifies it. It needs the PFF WR/CB matchup chart or equivalent [V].

```
P(shadow_{c→i,g}) = σ( s_0 + s_1·shadow_rate_c + s_2·1[i is WR1 by target share] + s_3·1[opposite CB weak] )
shadow_rate_c     = post(games with ≥ 60% of coverage snaps aligned on the opponent WR1 / games; k = 6, lg rate)
effect on i:        logit θ_i^s += q_s·P(shadow)·z(cov_quality_c),   logit c_i^s += q_c·P(shadow)·z(cov_quality_c)
redistribution:     §4.5 closure moves the targets to teammates automatically
```

`cov_quality_c` is the vendor `yards_per_coverage_snap` (use the vendor field, do not recompute: CLA-010 §1.2), shrunk with `k = 400` coverage snaps [P]. Power: perhaps 10–20% of WR1 games involve a true shadow [H], a few dozen to about a hundred per season. `P-CB1` had 22 and 44 bets. Do not build this until the capture exists and G3 has passed.

### 4.8 Simulation and outputs

- 10,000 simulations for screening; **100,000 for any rung rated ≥ 97% and any joint probability** (Blueprint). Monte Carlo SE at p = 0.97 with 100k draws is 0.054 pp.
- Each simulation draws parameters from their posteriors (`m_g`, `θ`, `c`, mixture parameters, `ρ`), then outcomes.
- Outputs per receiver: `P(C ≥ k)` for every integer `k`, `P(Y ≥ y)` on a 1-yard grid, the joint table of `(C, Y)`, and the shape index

```
V_{i,g} = ln( SD_shell(Y_i) / SD_noshell(Y_i) )
```

where the no-shell run sets `m_{i,g} = m̄_i` and removes `η` and `ζ`. `V` is the single number the tests in §6 are built on.

Analytic check for unit tests (single shell, fixed parameters): `E[Y] = E[T]·c·μ_W`, `Var(Y) = E[T]·(c·(σ_W² + μ_W²) − c²μ_W²) + Var(T)·(c·μ_W)²`. The simulator must match within Monte Carlo error.

### 4.9 Market-anchored shape variant (kept separate from the pure model)

Blueprint Layer 1 requires market prices to stay out of the pure `p`. A second, clearly labelled output takes the level from the market and only the shape from the model:

```
find a > 0 such that  P_model(a·Y_i > L_main) = p_mkt,novig(over L_main)
p_shape(k) = P_model(a·Y_i ≥ y_k)                         for every rung y_k
```

For receptions, where scaling a count is not meaningful, adjust the route intensity `ρ_i ← a·ρ_i` instead and re-simulate. This variant isolates the dispersion channel. It is the right object given that every mean-shift test against the close has failed (§2.2).

### 4.10 Calibration and certification

Per Blueprint Layer 3: out-of-time isotonic by market (receptions, receiving yards) × side × rung-distance bucket (`|z| < 0.5`, `0.5–1`, `1–1.5`, `> 1.5`). A bucket is certified when the out-of-sample Wilson 95% lower bound is at least the claimed probability minus 2 pp.

Sample needed: with a claimed 0.92 and observed 0.92, `1.96·√(0.92·0.08/n) ≤ 0.02` gives `n ≥ 707` independent legs. Rungs for the same player-game are nested and count once. With roughly 2,000 receiver player-games per season per market, one 90–95% bucket needs most of a season of forward data. Certified buckets go to `research/nfl_props_certified_buckets.json` (new file; ticket C27-12).

---

## 5. Schemas and as-of rules

All tables are append-only parquet under `research/nfl_shell/` (a new research directory, not production). Types are DuckDB types.

### 5.1 `pff_capture_manifest` (extends CLA-010 C10-01)

| Column | Type | Note |
|---|---|---|
| `source`, `dataset` | VARCHAR | `pff`; e.g. `receiving_scheme`, `defense_coverage_scheme`, `wr_cb_matchup` (export names [V]) |
| `season`, `week_from`, `week_to` | INTEGER | The filter used on the export. Missing today (CLA-010 S1) |
| `captured_at_utc` | TIMESTAMP | Wall clock of the capture. This is `first_seen_ts` for every row in the file |
| `sha256`, `n_rows`, `filters_json` | VARCHAR, INTEGER, VARCHAR | |
| `through_game_id` | VARCHAR | Latest game reflected, reconciled against our own counts (CLA-010 E2) |

### 5.2 `nfl_cov_team_week`

| Column | Type | Note |
|---|---|---|
| `season`, `week`, `team` | INTEGER, INTEGER, VARCHAR | nflverse team code |
| `game_id` | VARCHAR | |
| `cov_snaps`, `man_snaps`, `zone_snaps`, `unlabeled_snaps` | INTEGER | Dropbacks faced by label |
| `blitz_snaps` | INTEGER | FTN `n_blitzers > 0` |
| `source` | VARCHAR | `nflverse_participation` or `pff_delta` |
| `first_seen_ts` | TIMESTAMP | Publication or capture time. For nflverse history this is after the season |
| `vintage_safe` | BOOLEAN | FALSE for nflverse participation rows |

### 5.3 `nfl_wr_shell_week`

| Column | Type | Note |
|---|---|---|
| `season`, `week`, `game_id`, `gsis_id`, `pff_id`, `team`, `position` | | |
| `routes`, `routes_man`, `routes_zone` | INTEGER | From PFF weekly deltas. NULL in nflverse history (no route denominator: `PREREG.md:167`) |
| `targets_man`, `targets_zone`, `rec_man`, `rec_zone`, `yards_man`, `yards_zone`, `air_yards_man`, `air_yards_zone` | INTEGER/DOUBLE | From PBP joined to labels, or PFF deltas |
| `wide_snaps`, `slot_snaps`, `inline_snaps` | INTEGER | PFF |
| `source`, `first_seen_ts`, `vintage_safe` | | |
| `restated` | BOOLEAN | TRUE if a cumulative count fell between captures (CLA-010 E4) |

Weekly values from PFF are differences of consecutive season-to-date captures. A negative difference is clamped to 0 and logged. The first-seen value governs every backtest.

### 5.4 `nfl_cb_alignment_week` and `nfl_shadow_matchup_week` (only after capture)

`nfl_cb_alignment_week`: `season, week, game_id, pff_id, gsis_id, team, cov_snaps, cov_snaps_wide_left, cov_snaps_wide_right, cov_snaps_slot, targets, rec_allowed, yards_allowed, ypcs_vendor, first_seen_ts`.

`nfl_shadow_matchup_week`: `season, week, game_id, wr_gsis_id, cb_gsis_id, routes_vs, targets_vs, rec_vs, yards_vs, share_of_wr_routes, shadow_flag, first_seen_ts`. `shadow_flag = share_of_wr_routes ≥ 0.60` and the CB's left/right snap balance is within 35–65% [P].

### 5.5 `nfl_shell_features_asof` (feature store output)

Key: `(game_id, gsis_id, decision_ts)`.

| Group | Columns |
|---|---|
| Lineage | `info_ts` (max `first_seen_ts` of all inputs), `through_week`, `vintage_safe` (AND of inputs), `feature_version` |
| Shell | `m_hat_def`, `m_faced_off`, `m_g`, `phi_g`, `m_bar_player`, `kappa_player` |
| Receiver | `theta_hat`, `delta_raw`, `delta_var`, `B_weight`, `delta_hat`, `theta_M`, `theta_Z`, `c_M`, `c_Z`, `adot`, `w_wide`, `w_slot`, `w_inline`, `archetype` |
| Defence | `eta_M_W`, `eta_M_S`, `eta_M_I`, `eta_Z_W`, `eta_Z_S`, `eta_Z_I`, `zeta_M`, `zeta_Z`, `def_expl_allowed` |
| Shadow | `p_shadow`, `shadow_cb_id`, `cov_quality_z` (NULL until §4.7 is built) |
| Derived | `d_m = m_g − m_bar_player`, `mean_shift_tgt = R̂·d_m·(theta_M − theta_Z)`, `V_shape` |

### 5.6 `nfl_shell_forecast_log` (written at decision time, never rewritten)

`forecast_id, decision_ts, game_id, gsis_id, market, rung, side, p_pure, p_shape, p_cal, n_sims, mc_se, V_shape, model_version, venue, ticker, ask, bid, fee, overround, main_line, p_mkt_novig, vintage_safe`. Outcomes are joined later from a separate grading table.

### 5.7 As-of and leak rules

| # | Rule | Why |
|---|---|---|
| L1 | Hard assert `info_ts < decision_ts ≤ kickoff − 60 min` on every feature row | No row can use information that was not captured |
| L2 | Only weeks `< w` of the same season, plus the carried prior | Standard lag |
| L3 | **Same-game equality scan.** For every feature column, compute the share of rows equal (to 1e-9) to any same-game box-score column, and the correlation with it. Fail the build if equality share > 1% or \|corr\| > 0.98 | This is the exact signature of the FBQ-416 leak ("100% match to `nfl_week_2023.csv`") |
| L4 | **Deletion test.** Remove game `g` from every source, rebuild features for `g`, require byte-identical output. Run on 200 random games | Catches leaks the scan misses |
| L5 | nflverse participation rows carry `vintage_safe = FALSE`. Any result that uses them is labelled "value of information" and can never be reported as EDGE or DEPLOYABLE FIX | The labels were not available in season |
| L6 | PFF captures: `through_game_id` must be reconciled before use. A capture older than 8 days gets weight `exp(−(age − 1)/8)`, and zero beyond 24 days (CLA-010 E3) | Thursday games and stale pages |
| L7 | Closing team totals and spreads are not used as features unless stamped before `decision_ts` | `RESULTS.md:680` flags that implied totals used final closes |
| L8 | Market prices enter only `p_shape` and the offset tests, never `p_pure` | Blueprint Layer 1 |
| L9 | No ROI claim from synthetic or translated prices; ROI only on real asks with exact fees (CoS-064) | Repo rule |
| L10 | Nov 28–29 2026 excluded, as in every other study | Repo rule |

---

## 6. Walk-forward out-of-sample test designs

Each gate has a pre-registered pass rule. A fail ends the programme at that gate unless stated.

### 6.1 G0 — data and vintage audit (Freebuff, half a day)

- Known already: the 2025 file has man/zone labels on 99.92% of pass plays and joins to PBP on 100% of scrimmage plays; 2022–2025 release assets exist; 2026 does not (CoS-061 §1) [C].
- Restore 2016–2024 from the Drive archive or the nflverse release. Report by season and week the share of dropbacks with a non-null `defense_man_zone_type`, the man share, and the share of unlabelled plays by down and score state (non-random missingness).
- Reconcile label counts against PBP dropbacks per game. Report games with coverage < 90%.
- **Vendor break.** Labels come from NGS before 2023 and FTN from 2023 [C]. Report league man share by season and test for a level shift at 2023. If the shift exceeds 3 points, standardise man rate within season before pooling.
- **Pass:** at least four seasons with ≥ 90% label coverage on ≥ 90% of games.

### 6.2 G1 — reliability (Freebuff, one day)

For each quantity, report split-half reliability (odd vs even weeks, Spearman–Brown corrected), year-over-year correlation, and the method-of-moments `τ²`:

| Quantity | Unit | Pass rule |
|---|---|---|
| Defence man rate | team-season, and first-6-games vs rest | split-half ≥ 0.70 and first-6 vs rest correlation ≥ 0.50 |
| Game-to-game man share dispersion `φ_g` | team-game | reported, no gate |
| Archetype shell effects `δ_a`, `γ_c^{s,a}`, per-catch SD ratio man/zone | league-season | same sign in ≥ 4 of 5 seasons; per-target variance ratio man/zone ≥ 1.25 with a season-clustered 95% CI above 1.10 |
| Player TPRR split `δ_i` (targets per on-field pass play as denominator in history) | player-season | `τ_a² > 0` with bootstrap 95% CI excluding 0, and mean `B_i ≥ 0.25` for starters. **Fail ⇒ set `B_i = 0` permanently; continue with archetypes only** |
| Player per-target yard split | player-season | same rule |

If the defence man rate fails or the variance ratio fails, **stop**: there is no dispersion channel.

History has no route counts, so the TPRR split uses pass plays on the field (from `offense_players`) as the denominator [V field name]. That is a proxy for routes and is acceptable for a reliability study only.

### 6.3 G2 — structural out-of-sample fit, no prices (Freebuff, two days)

- **Panel:** all WR/TE/RB player-games with ≥ 10 expected routes, every season with labels.
- **Folds (expanding, season-forward):** fit hyperparameters and archetype effects on seasons `≤ s − 1`; build week-`w` features of season `s` from weeks `< w`; predict; advance. Report each test season separately.
- **Models:** `M0` = §4 with the shell switched off (`m_{i,g} = m̄_i`, `η = ζ = 0`). `M1` = shell mix and archetype effects. `M2` = `M1` plus player splits (only if G1 allowed). `M3` = `M2` plus alignment × defence allowance.
- **Metrics:** mean log score of the predictive distribution for receptions; CRPS for yards; rung log loss on a fixed grid of rungs at model quantiles 10/25/75/90%; PIT histogram.
- **Inference:** paired differences vs `M0`, bootstrap clustered by game and separately by week, B = 2,000.
- **Pass:** `M1` beats `M0` on yards CRPS and on tail-rung log loss (10% and 90% rungs) in at least 3 of the test seasons, pooled 95% CI below 0 under both clusterings.
- **Placebos (must fail):** (a) permute defence man rates across teams within week; (b) replace the lagged man rate with next week's. If (a) "passes", the gain is not from the shell. Placebo (b) shows the ceiling from knowing the game plan.

This is a value-of-information result (`vintage_safe = FALSE`).

### 6.4 G3 — the twist test (the primary pre-registered hypothesis)

One parameter, tested against outcomes. For each player-game and rung `k` with baseline probability `p_0k` from `M0` and standardized distance `z_k`:

```
h_k = φ(z_k)·z_k·V_{i,g} / (p_0k·(1 − p_0k))
logit P(Y_i ≥ y_k) = logit p_0k + β_V·h_k
```

`β_V = 1` means the shell-implied shape change is real and correctly sized; `β_V = 0` means no shape information. Rungs: two per player-game at `z = −1` and `z = +1` (model quantiles), so the family is one test per market.

- **Pass:** `β̂_V` 95% CI (game-clustered and week-clustered) excludes 0 and includes values in [0.5, 1.5], pooled over test seasons, for receiving yards. Receptions are secondary.
- **Power:** Fisher information per rung observation is `(φ(1)·V)² / (p(1−p)) = 0.439·V²` (p = 0.159 or 0.841 at `z = ±1`). With `SD(V) = 0.03` [H] and about 13,600 player-games over five label seasons (272 games × 2 teams × about 5 receivers × 5 seasons [H]), two rungs each: information ≈ 10.7, `SE(β_V) ≈ 0.31`, so a true `β_V = 1` gives z ≈ 3.3. This ignores within-game correlation, which the clustered bootstrap will widen. With `SD(V) = 0.02`, SE ≈ 0.46 and the test is marginal. G1 reports `SD(V)` before this runs; **if `SD(V) < 0.015`, skip G3 and stop** (the feature barely varies).

### 6.5 G4 — market test on the clean historical panel (Freebuff, two days)

- **Data:** `fs_nfl_contracts_features_clean.parquet`, receptions and receiving yards, main lines; seasons 2023–2025. Shell features from §5.5 (value-of-information vintage for labels).
- **Folds:** F1 train 2023 → test 2024; F2 train 2023–2024 → test 2025 (needs the 2025 label file; otherwise F1 only, reported as such). Zero `game_id` overlap asserted.
- **Baselines:** `B1` closing no-vig probability. `B2` line-conditional empirical ladder `P(Y ≥ y | main line L)` built from earlier seasons with a Gaussian kernel in `L` and effective sample ≥ 400, the same construction as `nfl_factors/alt_dist.py` uses for spreads and totals. `B2` is the correct no-shell tail baseline.
- **Models:** offset logistic on `logit(B1)` with (i) `mean_shift_tgt`, (ii) `h_k` from §6.4 with `p_0k := B2` at alt rungs. Ridge chosen on a train-only chronological holdout.
- **Family:** 2 markets × 2 terms × 2 metrics (Brier, log loss) × 2 folds = 16 tests, BH at q ≤ 0.05.
- **Pass (repo vocabulary):** DEPLOYABLE FIX needs both metrics better than `B1` on both folds with game- and date-clustered CI upper bounds below 0. Given FBQ-366, I expect the mean-shift term to fail. The shape term cannot be scored against historical alt prices (§2.1) and is scored against outcomes with `B2`.

### 6.6 G5 — forward test on real Kalshi ladders (paper only)

- **Inputs:** weekly PFF captures (ticket C27-01), taken Tuesday and re-taken Saturday; forecasts logged at T−60 min to `nfl_shell_forecast_log` with the live ask for every `KXNFLREC` / `KXNFLRECYDS` rung. Protected-series tickers are logged but scored separately (they settle differently on early exits, FBQ-184) [C].
- **Frozen:** all parameters fixed before the first logged week. Any refit starts a new `model_version` and a new evaluation series.
- **Rehearsal:** weeks 17–18 of 2026 and the playoffs. About 45 games. Plumbing only; no inference.
- **Test:** 2027 regular season.
- **Scoring:** rung log loss of `p_cal` and `p_shape` vs the ask-implied mid; calibration by bucket with Wilson bounds; ROI at the real ask with taker fee `ceil(0.07·p·(1−p)·100)/100` and, separately, maker fee coefficient 0.0175 with fill-conditional accounting (repo convention, FBQ-409) [C]. One rung per player-game per bucket for certification.
- **Pass for EDGE:** positive ROI at real asks with game-clustered 95% CI above 0 over ≥ 12 weeks and ≥ 300 selected legs, and positive closing-line value. **Pass for certification only:** Wilson rule of §4.10.
- **Stop:** after 8 weeks, if `p_shape` rung log loss is worse than the ask-implied mid with CI above 0, end the test.

### 6.7 Validation targets that cost nothing

- The simulator's same-player `(C, Y)` joint must reproduce the observed joint lift of about 1.55–1.70 for over/over and under/under at main lines (FBQ-190) [C]. If it does not, the per-catch model is wrong.
- Unit tests in §4.8.

---

## 7. Implementation tickets

Owners follow the README split: Freebuff for backtests and harvesting, OpenCode for implementation, humans for approvals. Sizes: S ≤ half a day, M 1–2 days, L 3+ days.

| Pri | ID | Owner | Size | Work | Acceptance | Depends |
|---|---|---|---|---|---|---|
| P0 | C27-00 | Ops (human) | S | Port `--allowedTools` / `--disallowedTools` and the write-guard `--settings` from `run_claude_architect.py` to `run_claude_parallel.py` (same as CLA-023 T0) | A parallel worker can run `python3 -c "import duckdb"`. Re-queue §3 with measured values | none |
| P0 | C27-01 | Owner + Data Guardian | M | Extend the PFF capture: man/zone receiving splits, man/zone coverage splits (player and team), slot coverage, WR/CB matchup chart. Add `season`, `week_from`, `week_to` to the manifest. Cadence Tuesday 09:00 PT and Saturday 09:00 PT. If the site allows a single-week filter, back-capture weeks 1–16 of 2026 and label them "revised-data". **Needs owner approval (account terms, extra pages)** | Manifest validates; two consecutive captures produce non-negative weekly deltas for ≥ 99% of rows; `through_game_id` reconciled | none |
| P0 | C27-02 | Freebuff | S | G0: restore nflverse participation 2016–2025 and FTN charting to `data/raw/nfl_factors/` from the Drive archive or by re-download. **External fetch needs owner approval.** Coverage audit | G0 report with the table in §6.1 | approval |
| P0 | C27-03 | Freebuff | M | G1 reliability study, including `SD(V)` under a first-pass `M1` | Table in §6.2 with CIs; explicit pass/fail per row; decision on `B_i` | C27-02 |
| P1 | C27-04 | OpenCode | M | Builder for `nfl_cov_team_week`, `nfl_wr_shell_week`, `nfl_shell_features_asof` under `research/nfl_shell/`, with L1–L7 as tests | L3 scan and L4 deletion test pass on 200 random games; schema matches §5 | C27-02 |
| P1 | C27-05 | Freebuff | M | Fit per-catch mixture (§4.6) by shell × archetype × aDOT bucket and the archetype effects, earlier seasons only. Supersedes the `κ0, κ1` fit of C10-13 | Parameter table with season-clustered CIs; held-out per-catch log score better than a single Gamma | C27-02 |
| P1 | C27-06 | OpenCode | M | Simulator `nfl_shell_sim` (research module): §4.2–4.8, 10k/100k modes, parameter draws, `V_shape`, `p_shape` | Analytic moment tests pass; 100k-draw run for one team in < 5 s; reproduces FBQ-190 joint lift within its CI | C27-05 |
| P1 | C27-07 | Freebuff | M | G2 structural test with both placebos | Report per §6.3; verdict | C27-04, C27-06 |
| P1 | C27-08 | Freebuff | S | G3 twist test | `β̂_V` with both clustered CIs; verdict | C27-07 |
| P1 | C27-09 | Data Guardian | S | Read-only export of Kalshi `KXNFLREC*` / `KXNFLRECYDS*` quotes (Oct 28 2026 onward) to parquet: last pregame snapshot per ticker and side, plus T−60. No secrets, no raw dumps in git | Parquet with `ticker, side, ts, ask, bid, event, player, rung`; row counts reconcile with 411,984 / 639,786 | none |
| P2 | C27-10 | Freebuff | M | G4 market test with the `B2` builder | Report per §6.5; BH table; verdict | C27-04, C27-08 pass |
| P2 | C27-11 | OpenCode | M | Forward paper logger writing `nfl_shell_forecast_log` at T−60. Paper only, no order path | Rehearsal weeks logged with 0 rows violating L1 | C27-01, C27-06 |
| P2 | C27-12 | Freebuff | S | Certification job and `research/nfl_props_certified_buckets.json` | File produced weekly; buckets with N < 300 marked uncertified | C27-11 |
| P3 | C27-13 | OpenCode | M | CB shadow module (§4.7) | Only after C27-01 delivers the matchup chart and G3 passes | C27-01, C27-08 |
| P3 | C27-14 | Freebuff | S | Veto rule study: floor-rung YES legs for perimeter receivers with aDOT ≥ 12 against defences with `m_g ≥ 0.40`; ceiling-rung NO legs likewise | Bust rates with Wilson bounds vs unconditional; hand to NFL Specialist's exclusion list (CoS-065) | C27-08 |

---

## 8. Risks, limits and what would change the recommendation

- **Publication vintage.** The historical test uses labels that were not public in season. It can show the information has value; it cannot show we could have had it. Only G5 answers that.
- **Label definitions differ by vendor.** nflverse labels and PFF charting will not agree play for play, and match/pattern-match zone is classified inconsistently [H]. Parameters fitted on one must be re-estimated on the other. G5 freezes the structure, not the PFF-specific scale; allow a single pre-registered rescaling of `m_g` after four weeks of overlap.
- **The market may already price it.** Sharp bettors use PFF. FBQ-366 suggests the close leaves nothing in the mean. The shape channel is less likely to be priced on thin Kalshi ladders, but that is a belief, not a measurement.
- **Game-plan variation.** If between-game man-share dispersion is large relative to between-team dispersion (small `φ_g`), the pregame signal collapses. G1 reports it.
- **Small tails.** Tail-rung certification needs about 700 independent legs per bucket. One season supports at most a few buckets.
- **Illustrative parameters.** The numbers in §3.3 are assumptions. If G1 finds the man/zone per-target variance ratio is near 1.0 rather than about 2, the dispersion channel is empty and the programme ends at G1.
- **Input freshness is a larger risk than any feature here.** 72.8% of the season's excess misses at ≥ 80% came from a stale snap-count cache. The forward logger must record the input-check result per slate.

What would raise my priors: G1 showing `B_i ≥ 0.3` for starters; G3 `β_V` near 1 with a tight interval; the Kalshi ladder export showing tail rungs priced from a single generic shape per line. What would end it early: any G0–G1 stop condition, or the permutation placebo matching the real model in G2.

---

## Appendix A — reference code (untested; nothing here was executed)

### A.1 Empirical-Bayes split (§4.4)

```python
import numpy as np

def logit(p): return np.log(p / (1 - p))
def expit(x): return 1 / (1 + np.exp(-x))

def raw_split(tM, rM, tZ, rZ):
    d = logit((tM + .5) / (rM + 1)) - logit((tZ + .5) / (rZ + 1))
    v = 1/(tM + .5) + 1/(rM - tM + .5) + 1/(tZ + .5) + 1/(rZ - tZ + .5)
    return d, v

def eb_split(d_raw, v, d_arch, tau2):
    B = tau2 / (tau2 + v) if tau2 > 0 else 0.0
    return d_arch + B * (d_raw - d_arch), B

def tau2_mom(d_raw, v):                      # per archetype, earlier seasons only
    return max(0.0, np.var(d_raw, ddof=1) - np.mean(v))

def solve_rates(theta_hat, m_bar, delta):    # season mix must reproduce theta_hat
    lo, hi = -12.0, 12.0
    for _ in range(60):
        mid = (lo + hi) / 2
        f = m_bar * expit(mid + delta) + (1 - m_bar) * expit(mid) - theta_hat
        lo, hi = (mid, hi) if f < 0 else (lo, mid)
    l = (lo + hi) / 2
    return expit(l + delta), expit(l)        # theta_M, theta_Z
```

### A.2 Simulation kernel for one receiver (§4.2–4.8; closure of §4.5 omitted for brevity)

```python
def simulate(rng, S, D_mean, D_size, rho_a, rho_b, m_g, phi_g, kappa,
             theta, phi_theta, c, pi_x, g_shape, g_scale, x_mu, x_sigma):
    """theta, c, pi_x, g_shape, g_scale, x_mu, x_sigma: dicts keyed 'M','Z'. Returns (rec, yds) arrays of length S."""
    D   = rng.negative_binomial(D_size, D_size / (D_size + D_mean), S)
    R   = rng.binomial(D, rng.beta(rho_a, rho_b, S))
    M   = np.clip(kappa * rng.beta(m_g * phi_g, (1 - m_g) * phi_g, S), 0, 1)
    Rs  = {'M': rng.binomial(R, M)}; Rs['Z'] = R - Rs['M']
    rec = np.zeros(S, dtype=np.int64); yds = np.zeros(S)
    for s in ('M', 'Z'):
        th = rng.beta(theta[s] * phi_theta, (1 - theta[s]) * phi_theta, S)
        T  = rng.binomial(Rs[s], th)
        C  = rng.binomial(T, c[s])
        X  = rng.binomial(C, pi_x[s])                      # explosive catches
        O  = C - X                                         # ordinary catches
        y  = np.where(O > 0, rng.gamma(np.maximum(O, 1) * g_shape[s], g_scale[s]) - 3.0 * O, 0.0)
        idx = np.repeat(np.arange(S), X)
        if idx.size:
            y += np.bincount(idx, weights=20.0 + rng.lognormal(x_mu[s], x_sigma[s], idx.size), minlength=S)
        rec += C; yds += y
    return rec, yds
# Parameter uncertainty: draw theta, c, pi_x, m_g from their posteriors per block of sims before calling.
```

### A.3 Twist regressor (§6.4)

```python
from scipy.stats import norm

def twist_h(p0, z, V):
    return norm.pdf(z) * z * V / (p0 * (1 - p0))

# fit: logistic regression of y on h with offset logit(p0), no intercept; cluster bootstrap by game_id and by week.
```

### A.4 As-of defence man rate (DuckDB; §4.2)

```sql
-- nfl_cov_team_week w: one row per (season, week, team). Lag strictly: only weeks < target week.
WITH tgt AS (SELECT season, week, team FROM nfl_cov_team_week),
hist AS (
  SELECT t.season, t.week, t.team,
         SUM(POW(0.90, t.week - 1 - h.week) * h.cov_snaps) AS n_eff,
         SUM(POW(0.90, t.week - 1 - h.week) * h.man_snaps) AS x_eff,
         MAX(h.first_seen_ts)                              AS info_ts
  FROM tgt t LEFT JOIN nfl_cov_team_week h
    ON h.team = t.team AND h.season = t.season AND h.week < t.week
  GROUP BY 1, 2, 3)
SELECT season, week, team, info_ts,
       (COALESCE(x_eff, 0) + 120 * m_prior) / (COALESCE(n_eff, 0) + 120) AS m_hat_def
FROM hist JOIN team_prior USING (season, team);   -- team_prior.m_prior = 0.5*prev-season rate + 0.5*league
```

### A.5 Same-game equality scan (rule L3)

```python
def same_game_leak_scan(feat, box, keys=('game_id', 'gsis_id'), tol=1e-9, eq_max=0.01, corr_max=0.98):
    j = feat.merge(box, on=list(keys), suffixes=('', '__box'))
    bad = []
    for f in [c for c in feat.columns if c not in keys and feat[c].dtype.kind in 'fi']:
        for b in [c for c in box.columns if c not in keys and box[c].dtype.kind in 'fi']:
            bb = b + '__box' if b in feat.columns else b
            ok = j[[f, bb]].dropna()
            if len(ok) < 200: continue
            eq = (abs(ok[f] - ok[bb]) < tol).mean()
            cr = abs(ok[f].corr(ok[bb]))
            if eq > eq_max or cr > corr_max: bad.append((f, b, round(eq, 4), round(cr, 4)))
    return bad      # must be empty
```

## Appendix B — evidence index

| Claim | Source |
|---|---|
| PFF capture contents, row counts, missing season/week, missing man/zone | `research/claude_architect/reports/CLA-010_five_paid_feeds_feature_fusion.md` §1.1 (lines 47–51, 62–66), §1.3 (line 100), §5.4 (lines 468–502); `research/matchup_features/cos100_paid_feeds/RUN_2026-12-26.md:33-37,69-73,93` |
| PFF column names | `research/matchup_features/cos100_paid_feeds/csv_schema.json:488-527,651-692` |
| Existing man/zone feature and its definition | `nfl_factors/props.py:39-59,160-161`; `research/nfl_factors/PREREG.md:167-170`; `research/nfl_factors/FEATURES.md:5,16,114` |
| `P-MANZONE`, `P-CB1`, `P-HEIGHT`, `P-BLITZ` results | `research/nfl_factors/RESULTS.md:205-206,209-210,229-231,380-381,385,406` |
| "Do not repeat" prior-season man/zone | `research/nfl_factors/LITERATURE.md:7` |
| Props family rejected | `research/NEGATIVE_RESULTS.md:1965`; early NFL model rows `:8,11,12` |
| FBQ-366 | `research/freebuff_runs/fbq366_trackB_nhl_line_nfl_coverage_tactical.md` §2, §3.1, §3.3, §5, §7 |
| FBQ-412, FBQ-416 | `research/freebuff_runs/MASTER_FINDINGS.md:3027-3036` |
| Feature leak and clean parquet | `research/chief_of_staff/OPEN_ITEMS.md:1422,1502` |
| Kalshi NFL receiving ladders, overround, joint lift | `research/nfl_specialist/fbq190_rec_recyds_edge_2026-12-22.md` §1–§3 |
| NFL ≥80% overconfidence | `research/nfl_specialist/nfl_80plus_overconfidence_fix_2026-12-23.md` §1–§2; `research/nfl_specialist/cos065_nfl_fattail_spec.md` §1 |
| Live posture | `research/nfl_specialist/week16_dec27_28_pregame_audit_2026-12-26.md` (header) |
| Line-conditional empirical ladder pattern | `nfl_factors/alt_dist.py` |
| Parallel-runner permission gap | `research/claude_architect/run_claude_parallel.py:70-78`; `reports/cla-023_…md:23-24,270` |

Scripts directory `reports/CLA-027_scripts/` holds one inspection script (`q00_queue_and_env.py`). It was not executed.
