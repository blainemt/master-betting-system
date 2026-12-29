# CLA-032: MLB park factor, air density, wind vector and bullpen fatigue model for totals and batter props (2027 pre-build)

**Worker:** Claude Architect (Worker 7). **Date:** 2026-12-26 (PT). **Type:** research and specification only. No production file was edited, no SQLite database was opened, nothing was restarted, committed or pushed, and no network call was made.

**Evidence tags.** **[V]** read from a repo file in this session. **[E]** computed in this session with `jq` from cached repo JSON (commands in `CLA-032_scripts/repro.md`). **[H]** design proposal. **[P]** prior to be estimated from data. **[U]** outside fact from memory, not verified.

**Relation to earlier reports.** CLA-014 specifies the MLB data pipeline and plate-appearance (PA) simulator. CLA-031 specifies the starter hook, third time through the order and umpire. This report specifies only the environment and bullpen layer that plugs into them, and audits the one prior study of that layer (FBQ-530).

---

## 1. Verdict

1. **The one prior study of this exact idea has a fitting bug that produces most of its reported gain.** FBQ-530's market baseline uses an analytic gradient with a sign error. Correcting only the baseline reproduces about 90–94% of the "improvement" FBQ-530 credited to barrel, park, wind and bullpen features (§2). The same expression text is in 18 scripts under `research/freebuff_runs/`.
2. **Weather moves MLB scoring a lot, and the closing total already carries most of it.** Within park, outdoor games: +0.34 runs per 10°F and +0.28 runs per 10 mph blowing out; the closing line moves +0.23 and +0.20. The remainder at the close is not established (temperature t = 1.9, wind t = 0.8) (§3.2).
3. **The opening total under-weights weather.** The open-to-close move loads on temperature (t = 8.7) and wind (t = 9.2). This is a timing hypothesis, tested here with *observed* game weather, so it is an upper bound on what a forecast could capture (§3.3).
4. **The effect is small in price terms.** A 15 mph out wind moved the line about +0.14 runs after opening, roughly 1.3 probability points on the main total. That alone does not cover fee plus spread. Build the environment layer for **calibration and player allocation**, not as a standalone taker strategy.
5. **Total runs are lumpy.** 59.1% of games finish on an odd total; P(7) = 11.2%, P(8) = 7.2%, P(9) = 10.0%. A smooth symmetric residual distribution is the wrong object for alt rungs. Use a discrete pmf from the PA simulation (§5.7).
6. **No MLB edge is claimed and nothing is deployable.** There are no MLB quotes for this season's forward log, and every season used here is now development data.

**Recommendation:** do T01 (fix the fitter and re-score) and T05 (one pre-registered temperature test on 2018–2022) before writing any new MLB environment feature code.

---

## 2. Audit: the FBQ-530 baseline is not a maximum-likelihood fit

### 2.1 The defect [V]

`research/freebuff_runs/fbq530_mlb_custom_barrel_park_wind_bullpen_fatigue_totals.py:546-573` fits the baseline `B1_market_close` (Student-t residual, zero location) with `jac=True`. The degrees-of-freedom derivative at line 564 is

```python
ddf = np.sum(0.5 * digamma((df + 1.0) / 2.0) - 0.5 * digamma(df / 2.0) - 0.5 / df      # sign flipped
             + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
```

For per-row negative log likelihood `log s + (v+1)/2 · log(1+z²/v) + lnΓ(v/2) − lnΓ((v+1)/2) + ½ log(vπ)`, the first three terms must be `+0.5·ψ(v/2) − 0.5·ψ((v+1)/2) + 0.5/v`.

The challenger fitter (`fit_shift_t`, line 582) uses finite differences, so it converges correctly. The comparison is therefore **mis-fitted baseline against properly fitted challenger**. Its fingerprint was visible in the report: baseline df 7.6 against challenger df 15.9–20.8, and many unrelated candidates all "significant" in the same fold with similar Brier gains.

### 2.2 Reproduction [E]

The panel rebuilt from FBQ-530's cached raw JSON matches its row counts exactly (2,383 / 2,382 / 1,690 games with lines; 18,392 and 13,016 rung rows; 2025 over rate 0.4714).

| Fold | Reported B1 (σ, df) | Train NLL | Grid optimum (σ, df) | Train NLL | Excess NLL |
|---|---|---:|---|---:|---:|
| F1 (train 2023) | 4.051, 7.58 | 6808.94 | 4.34, 20 | 6798.18 | 10.8 |
| F2 (train 2023–24) | 3.930, 7.56 | 13445.18 | 4.18, 16 | 13430.36 | 14.8 |

Out-of-sample effect of correcting **only** the baseline (no features, β = 0):

| Fold | ΔBrier from baseline fix | ΔBrier FBQ-530 reported | Left for the features | Δlog loss from fix | Δlog loss reported | Left |
|---|---:|---:|---:|---:|---:|---:|
| F1 (test 2024) | −0.000074 | −0.00008 | about −0.000006 | −0.000219 | −0.00024 | about −0.00002 |
| F2 (test 2025) | −0.000253 | −0.00028 | about −0.000027 | −0.000657 | −0.00070 | about −0.00004 |

(Reported values are rounded to five decimals, so the "left" columns carry about ±0.000005.)

**Conclusion.** FBQ-530's NO EDGE verdict stands, more strongly. Its F2 significance, its alt-over calibration "gain" and its 22-candidate sweep were all scored against the broken baseline and should not be cited as evidence that park, wind or bullpen terms add signal.

### 2.3 Fix and blast radius

```python
ddf = np.sum(0.5 * digamma(df / 2.0) - 0.5 * digamma((df + 1.0) / 2.0) + 0.5 / df
             + 0.5 * np.log1p(z2 / df) - 0.5 * (df + 1.0) * (z2 / (df * df)) / (1.0 + z2 / df))
```

Add to every fitter: `scipy.optimize.check_grad` below 1e-4 at three points, and an assertion that the baseline NLL is not above the challenger's NLL with β fixed at 0.

Files containing the same expression text [V] (each needs its own check; some contain more than one fitter): `fbq457, fbq460, fbq461, fbq465, fbq469, fbq471, fbq474, fbq484, fbq494, fbq498, fbq530, fbq531, fbq538, fbq553, fbq554, fbq577, fbq578, fbq600`. **FBQ-474 and FBQ-494 carry DEPLOYABLE FIX verdicts** in `MASTER_FINDINGS.md`; re-score those first. I did not verify that their conclusions change.

---

## 3. What the 2023–2025 data says [E]

**Panel.** Regular-season games from the cached Stats API schedules (7,289), joined to the SBR consensus closing total (median of books; 6,455 games; 2025 lines end 2025-08-16). Weather is the schedule record, which is **observed game weather, not a forecast**.

### 3.1 Raw cells

`res` = runs − closing total. `over − p` = over indicator (pushes dropped) minus no-vig over probability at the consensus line.

| Cell | n | Runs | Line | res (SE) | over − p (SE) | Open→close |
|---|---:|---:|---:|---|---|---:|
| Out, ≥10 mph | 693 | 9.01 | 8.45 | 0.56 (0.17) | −0.010 (0.020) | +0.06 |
| Out, <10 mph | 1,384 | 9.21 | 8.71 | 0.50 (0.12) | −0.003 (0.015) | −0.01 |
| In, <10 mph | 903 | 8.77 | 8.45 | 0.32 (0.15) | −0.027 (0.018) | −0.12 |
| In, ≥10 mph | 298 | 8.79 | 8.19 | 0.60 (0.26) | +0.009 (0.032) | −0.11 |
| Cross | 1,714 | 8.86 | 8.56 | 0.31 (0.10) | −0.018 (0.013) | −0.05 |
| Calm or varies | 296 | 8.97 | 8.50 | 0.48 (0.26) | −0.063 (0.031) | −0.03 |
| Roof closed or dome | 1,167 | 8.84 | 8.23 | 0.61 (0.13) | 0.000 (0.016) | −0.08 |
| Under 55°F | 325 | 8.38 | 7.98 | 0.40 (0.23) | −0.010 (0.030) | −0.21 |
| 55–64°F | 823 | 8.36 | 8.11 | 0.25 (0.14) | −0.036 (0.019) | −0.11 |
| 65–74°F | 1,522 | 8.72 | 8.37 | 0.35 (0.11) | −0.025 (0.014) | −0.07 |
| 75–84°F | 1,835 | 9.24 | 8.74 | 0.51 (0.11) | −0.002 (0.013) | +0.03 |
| 85°F and up | 783 | 9.64 | 9.11 | 0.53 (0.17) | −0.008 (0.020) | +0.02 |

`res` is positive everywhere because runs are right-skewed and the line sits near a median. Compare cells with each other, not with zero. No `over − p` cell survives multiplicity.

### 3.2 Within-park slopes (outdoor games, venue fixed effects, n = 5,288, 504 date clusters)

| Outcome | per +10°F (SE) | per +10 mph out (SE) |
|---|---|---|
| Runs | **+0.342** (0.057) | **+0.281** (0.104) |
| Closing line | +0.232 (0.009 iid) | +0.200 (0.015 iid) |
| Runs − close | +0.110 (0.057) | +0.081 (0.103) |
| Runs − open | +0.174 (0.057) | +0.175 (0.104) |
| Close − open | **+0.065** (0.007) | **+0.093** (0.010) |

SEs are date-clustered except the closing-line row. The temperature residual at the close has the same sign in each season (2023 +0.06, 2024 +0.19, 2025 +0.07; season SEs about 0.10).

### 3.3 Reading

- **Level at the close:** treat as priced. A +0.11 run residual per 10°F is about 1 point of over probability, is borderline, and was one of several looks.
- **Open:** the opener trails weather and the market corrects before first pitch. A forecast made at open time might earn closing-line value (hypothesis H3, §7). Forecast error will shrink the effect.
- **Physics targets:** +3.8% runs per 10°F and +3.2% per 10 mph out are the sanity checks the simulator must reproduce.

### 3.4 Bullpen workload, proxy only

Pitch counts are not on the box, so this uses innings played over the prior three days and extra innings yesterday.

| Cell | n | res (SE) | over − p (SE) |
|---|---:|---|---|
| No extra-inning game yesterday | 5,862 | 0.45 (0.06) | −0.012 (0.007) |
| Two team-games of extras or more | 362 | 0.49 (0.23) | −0.024 (0.028) |
| Under 45 combined innings, prior 3 days | 1,928 | 0.50 (0.10) | −0.006 (0.012) |
| 54 or more | 3,184 | 0.40 (0.08) | −0.016 (0.010) |

No signal. This does not test the reliever-level availability model in §5.5. It does say that team-level workload is not worth another pass.

### 3.5 Total-runs distribution and alt rungs (all 7,289 games)

Mean 8.97. pmf for totals 5–13: .099, .072, .112, .072, .100, .066, .074, .051, .058. P(≥20) = .023.

P(total > `floor(close) + 0.5 + d`):

| Closing line | n | d=−3 | −2 | −1 | 0 | +1 | +2 | +3 | +4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ≤7.5 | 1,397 | .810 | .687 | .603 | .482 | .410 | .320 | .250 | .189 |
| 7.75–8.5 | 2,879 | .745 | .669 | .559 | .488 | .382 | .317 | .240 | .192 |
| 8.75–9.5 | 1,678 | .743 | .635 | .552 | .449 | .381 | .297 | .247 | .180 |
| >9.5 | 501 | .709 | .645 | .547 | .483 | .425 | .365 | .273 | .214 |

Within ±4 rungs of the main line, neither side reaches 85%. MLB game totals will supply few lock legs; deeper rungs need their own certification and have thin books.

### 3.6 Venue notes

Mean totals run from 7.78 (T-Mobile Park) to 11.47 (Coors Field); closing lines run 7.43 to 11.17, so the market tracks park level. Oracle Park accounts for about 132 of the 693 strong-out-wind games, so pooled wind cells confound park with wind; always use park effects. The data contain two temporary homes in 2025 (Sutter Health Park and George M. Steinbrenner Field, 81 games each). Park factors keyed on team rather than venue will be wrong for them.

---

## 4. Architecture [H]

```
forecast vintage ─┐
park geometry  ───┼─> environment vector (ρ, wind by spray sector, roof prob)
park factors   ───┘            │
batter / pitcher skill, platoon├─> PA outcome model ─> game simulation (CLA-014 §3)
starter hook (CLA-031)         │                         │
reliever availability ─────────┘                         ├─> batter H / TB / HR pmfs
                                                         └─> total-runs pmf
market main line ──> one-scalar mean anchor ─────────────> alt rungs
```

**Rule of separation.** The market sets the *level* of the game total. The environment layer sets the *shape* of the distribution and the *allocation* across players. An environment level adjustment is added on top of the market only if it passes H1 or H2.

---

## 5. Formulas

### 5.1 Air density

With temperature `C` (°C), station pressure `P` (hPa, Open-Meteo `surface_pressure`, already includes elevation) and relative humidity `RH`:

```
e_s = 6.1121 · exp( (18.678 − C/234.5) · C / (257.14 + C) )            # hPa
p_v = e_s · RH/100
ρ   = 100·(P − p_v) / (287.058·(C+273.15)) + 100·p_v / (461.495·(C+273.15))     # kg/m³
```

Do not feed sea-level-corrected pressure. Illustrative values relative to 70°F, 1013.25 hPa, 50% RH (ρ = 1.194) [E; the pressure inputs are assumed]:

| Condition | ρ | Ratio |
|---|---:|---:|
| 45°F, 1020 hPa | 1.265 | 1.059 |
| 95°F, 1008 hPa, 30% | 1.132 | 0.948 |
| 85°F, 1012 hPa, 50% → 90% RH | 1.156 → 1.149 | 0.968 → 0.962 |
| 80°F, 975 hPa | 1.125 | 0.942 |
| 80°F, 835 hPa (Denver-like) | 0.965 | 0.808 |

Humidity is minor. Temperature and altitude carry the signal. Humidor storage changes ball behaviour separately [U]; absorb it with a park-season intercept.

### 5.2 Wind vector by stadium orientation

`β` = compass azimuth from home plate to centre field. `θ` = meteorological direction the wind comes **from**. `V` = 10 m wind speed (mph). `κ_v` = park shielding factor.

```
w_out(β_s) = − κ_v · V · cos(θ − β_s)          # positive = blowing out
w_LtoR(β)  = − κ_v · V · sin(θ − β)            # positive = toward right field
sectors: β_LF = β − 30°,  β_CF = β,  β_RF = β + 30°
```

Unit tests: β = 0, θ = 180 gives `w_out = +V`; β = 0, θ = 270 gives `w_LtoR = +V`.

Batter exposure uses his own air-ball spray shares `π_{b,s}` (shrunk, prior dates; pull side is LF for a right-handed batter and RF for a left-handed one):

```
W_b = Σ_s π_{b,s} · w_out(β_s)
```

**Orientation and shielding.** Stats API venue location may expose an azimuth field [U]. Verify it per park: the schedule's observed wind string ("Out To CF") is already field-relative, so fit `(β_v, κ_v)` to best reproduce observed direction and speed from Open-Meteo direction and speed on 2018–2022. Accept a park only if the in/out sign agrees on at least 75% of games with observed speed ≥ 8 mph; otherwise set `W = 0` for it.

**Roof.** Closed: `W = 0`, indoor temperature 72°F [P]. Retractable and unannounced: price as a mixture with `P(closed | forecast temp, precipitation, month, park)` fitted on prior seasons.

### 5.3 Park factors without double counting

A park factor already contains the park's usual weather and altitude. So:

```
x̃ = x − E[x | venue, month]           # for ρ, W, temperature; climatology from prior seasons only
PF_raw(v,h,o) = rate of outcome o by side-h batters in games at v
              / rate for the same teams' games away from v      (weights 5/4/3, prior seasons only)
PF(v,h,o)     = (n·PF_raw + K_o) / (n + K_o)
```

`h` ∈ {L, R}; `o` ∈ {1B, 2B, 3B, HR, K, BB}. Estimate `K_o` by split-half reliability; expect it to be large for triples and HR-by-hand. New venue or moved fences: reset to 1.0 and widen the parameter draws. FBQ-530 used shrunk raw venue runs, which mixes in team quality; do not reuse it.

### 5.4 Platoon splits

```
δ_{b,o} = n_split/(n_split + K_plat) · δ_obs + K_plat/(n_split + K_plat) · δ_league(stand, o)
```

`δ` is the batter's logit gap between vs-LHP and vs-RHP. Starting priors for `K_plat`: about 1,000 PA for left-handed and 2,200 for right-handed batters [U][P]; re-estimate. Pitcher splits use the same form with batters faced. Switch hitters are separate stand-by-hand cells.

### 5.5 Three-day bullpen fatigue as reliever availability

Team pitch totals hide who is unavailable. Model each reliever `r` for date `d`:

```
logit A_{r,d} = a0 + a1·P1/25 + a2·P2/25 + a3·P3/25 + a4·B2B + a5·THREE_IN_FOUR + role_r
Q_fresh = Σ ℓ_r q_r / Σ ℓ_r
Q_d     = Σ ℓ_r A_{r,d} q_r / Σ ℓ_r A_{r,d}
BFI     = Q_d − Q_fresh            # per outcome class; positive = worse pitchers likely
```

`P1..P3` = pitches thrown on d−1..d−3; `q_r` = shrunk per-PA outcome rates; `ℓ_r` = prior-30-day leverage-weighted usage share. Target: did `r` appear on `d`, from `box_pit`. In simulation, draw availability, then assign relievers by inning and score state. Innings reached by the bullpen depend on the CLA-031 hook model, so sample starter exit first.

### 5.6 PA outcome model

For outcome `o` ∈ {K, BB+HBP, 1B, 2B, 3B, HR} against "other out":

```
η_o = α_{o,season} + u_{b,o} + v_{p,o} + plat_o(b,p) + tto_o + log PF(v, h, o)
      + γ_{ρ,o}·ρ̃ + γ_{w,o}·W̃_b + γ_{T,o}·T̃⊥ + φ_o·fatigue_p
P(o) = exp(η_o) / (1 + Σ_j exp(η_j))
```

`T̃⊥` is temperature residualised on density. Fix `γ_w` and `γ_ρ` to zero for K and BB unless data say otherwise.

**Batted-ball carry sub-model** (gives a physics check on `γ`): on Statcast air balls,

```
distance = s(EV, LA) + spray + b_ρ·(ρ − ρ0) + b_w·w_out(spray) + park FE + e
```

Identify `b_ρ`, `b_w` within park, then check that they predict Coors Field distances out of sample.

**Props from PA.** With PA-count pmf by lineup slot, team and home/away:

```
P(HR ≥ 1) = 1 − Σ_n P(PA=n) · (1 − p_HR)^n
P(H ≥ k)  = Σ_n P(PA=n) · P(Binomial(n, p_H) ≥ k)
P(TB ≥ k) = Σ_n P(PA=n) · P(sum of n draws from {0,1,2,3,4} ≥ k)
```

These closed forms are for unit tests. The simulator changes `p` by pitcher faced, so production reads the draw matrix. Sensitivity for scale: at 3.3% HR per PA and 4.2 PA, P(no HR) = .869; ±25% on the rate gives .838 to .900.

### 5.7 Total pmf, market anchor and alt rungs

1. Simulate at least 100k games per priced game (blueprint rule), sampling parameter uncertainty.
2. Solve one scalar `δ` added to all on-base logits so that `P(X > L*) / (1 − P(X = L*))` equals the de-vigged market over probability at main line `L*`.
3. Read `p_k = P(X > k)` for every rung from the same draws. Parity atoms and skew carry through.
4. Only if H1 or H2 passes: shift the anchored mean by `β̂_T·T̃ + β̂_w·W̃` with `β̂` from training folds, and re-read.

---

## 6. Schemas [H]

Zstd parquet under `research/mlb_engine/data/`. Every row used by a forecast carries `available_ts`.

```sql
CREATE TABLE park_env_dim (
  venue_id BIGINT, valid_from DATE, valid_to DATE,
  lat DOUBLE, lon DOUBLE, elevation_ft DOUBLE, cf_azimuth_deg DOUBLE, kappa_wind DOUBLE,
  azimuth_source VARCHAR, sign_agreement DOUBLE, roof_type VARCHAR);  -- open | retractable | fixed

CREATE TABLE weather_forecast (
  game_pk BIGINT, venue_id BIGINT, issue_ts TIMESTAMPTZ, available_ts TIMESTAMPTZ,
  valid_ts TIMESTAMPTZ, source VARCHAR, temp_f DOUBLE, rh_pct DOUBLE, surface_hpa DOUBLE,
  wind_mph DOUBLE, wind_from_deg DOUBLE, precip_prob DOUBLE);

CREATE TABLE weather_observed (            -- LABEL AND ORACLE ARM ONLY
  game_pk BIGINT, temp_f DOUBLE, wind_text VARCHAR, condition VARCHAR);

CREATE TABLE park_factor_asof (
  venue_id BIGINT, season INT, bat_side VARCHAR, outcome VARCHAR,
  pf DOUBLE, n_pa BIGINT, k_shrink DOUBLE, last_input_date DATE);

CREATE TABLE reliever_avail (
  game_pk BIGINT, team_id BIGINT, pitcher_id BIGINT, decision_ts TIMESTAMPTZ,
  p1 INT, p2 INT, p3 INT, b2b BOOLEAN, three_in_four BOOLEAN,
  leverage_w DOUBLE, p_avail DOUBLE, last_input_date DATE);

CREATE TABLE game_env_forecast (
  game_pk BIGINT, decision_ts TIMESTAMPTZ, model_version VARCHAR, weather_issue_ts TIMESTAMPTZ,
  rho DOUBLE, rho_anom DOUBLE, w_out_lf DOUBLE, w_out_cf DOUBLE, w_out_rf DOUBLE, p_roof_closed DOUBLE,
  market_line DOUBLE, market_p_over DOUBLE, market_ts TIMESTAMPTZ, anchor_delta DOUBLE);

CREATE TABLE rung_forecast (
  game_pk BIGINT, decision_ts TIMESTAMPTZ, market VARCHAR, player_id BIGINT, threshold INT,
  side VARCHAR, p_model DOUBLE, p_market DOUBLE, bid DOUBLE, ask DOUBLE, quote_ts TIMESTAMPTZ,
  result INT, settle_value DOUBLE, confirmed_lineup BOOLEAN);
```

---

## 7. Leak-free walk-forward test design

### 7.1 Leak rules (assert in code; fail closed)

| # | Rule |
|---|---|
| L1 | `available_ts ≤ decision_ts < first_pitch_ts` for every input |
| L2 | Observed weather never enters a feature. It may define the labelled **oracle arm**, which can never be promoted. Today's feature code does use it (`features/asof_common.py:17-21`; CLA-014 A1) |
| L3 | Park factors, climatology, platoon priors and league means use strictly earlier dates; doubleheader game 1 never feeds game 2 |
| L4 | No realised lineup, starter, umpire or roof state unless time-stamped before `decision_ts` |
| L5 | Market anchor is the quote at or before `decision_ts`. A closing line is allowed only when the decision is the close |
| L6 | Scalers, shrink constants and coefficients are fit on training folds only |

### 7.2 What is already exposed

| Data | Status |
|---|---|
| Totals residuals 2023–2025 | Exposed (FBQ-530 and §3 here). Development only |
| Batter and pitcher outcomes 2024–2026, Kalshi 2026 | Exposed (CLA-014 A7; FBQ-529). Development only |
| Totals residual against weather, 2018, 2019, 2021, 2022 | Not examined by either study as far as I found. Closing lines exist (SBR/ESPN, specialist data, now on Drive). **One-look confirmation set** |
| 2027 season | Forward confirmation |

2020 is excluded (short season, neutral sites).

### 7.3 Folds

Train through `T−1`, test `T`, for `T` = 2022, 2023, 2024, 2025, 2026 (training starts 2018; forecast-based features start where an archived forecast exists). In 2027, refit monthly on an expanding window. Report oracle-weather and forecast-weather arms side by side; their gap is the cost of forecast error.

Forecast vintage: find an archive that returns the forecast as issued at a given lead time (Open-Meteo has historical and previous-run forecast products [U]; verify fields and start date). If none reaches back far enough, H3–H5 are forward-only.

Decision times: `open` (first captured total), `T−3h`, `T−60m` (lineups posted).

### 7.4 Arms

| Arm | Content |
|---|---|
| B0 | League pmf by season |
| B1 | Market only: simulator anchored to the line, neutral environment. **Must be a correct maximum-likelihood fit** |
| B2 | B1 + park factor |
| M1 | B2 + density and wind vector |
| M2 | M1 + spray × wind and handedness × park |
| M3 | M2 + reliever availability |

For batter props with no historical prices, B0–B2 are built from the simulator itself.

### 7.5 Pre-registered family (Holm across six; one-sided; write and hash before loading data)

| ID | Hypothesis | Data | Pass rule |
|---|---|---|---|
| H1 | Temperature slope of (runs − close) within park is positive | 2018, 2019, 2021, 2022 outdoor | β > 0 at Holm 0.05, date-clustered |
| H2 | Wind-out slope of (runs − close) is positive | Same | Same |
| H3 | Forecast-vintage environment at open predicts close − open | 2027 (or archive years) | Positive slope **and** mean executable CLV above fee plus half-spread |
| H4 | M1 beats B2 on HR and TB log loss | 2027 forward | Paired date-clustered bootstrap |
| H5 | M2 beats M1 on HR log loss | 2027 forward | Same |
| H6 | M3 beats M2 on runs after the starter exits | 2027 forward | Same, ranked probability score |

**Power.** H1's effect size in development is 0.110 with SE 0.057 on 5,288 games. Four confirmation seasons give roughly 7,600 outdoor games [P], SE about 0.048, so power is about 60% at one-sided 0.025 (lower at the first Holm step). A miss will not prove zero; report the interval. For profit claims, detecting 2c on a 50c contract at 80% power needs about 4,900 independent bets, two full seasons of game totals. One season cannot settle it.

### 7.6 Metrics and promotion

- Log loss, Brier, ranked probability score on the total pmf, reliability by market × side × bucket.
- Cluster by date and by game; rungs of one game are one cluster.
- Price tests use real bid and ask with the venue's fee, DNP and void rules applied.
- A bucket is certified only if the out-of-sample Wilson lower bound is at least the claimed p minus 2 points (blueprint). No bucket goes live on backtest alone: positive 2027 CLV and a positive post-fee ROI interval are both required.

---

## 8. Implementation tickets

Size: S = one script or a small change; M = a module with tests; L = several modules. Changes to tracked app code need owner approval.

| Pri | ID | Owner | Size | Task | Acceptance |
|---|---|---|---|---|---|
| **P0** | T01 | Freebuff | S | Fix the df gradient in the 18 scripts; re-score FBQ-474, 494 first, then 530; append corrections to `MASTER_FINDINGS.md` | `check_grad` < 1e-4; baseline NLL ≤ β=0 challenger NLL; before/after table per verdict |
| **P0** | T02 | OpenCode | S | Shared tested `fit_student_t()` helper; new studies import it | Unit test recovers known (σ, df) from 100k synthetic draws |
| **P0** | T03 | Backup Bot | S | Restore `research/mlb_specialist/data` from Drive (CLA-014 B1) | Hashes match the manifest |
| **P0** | T04 | OpenCode | S | Start forward capture definitions: forecast snapshots at open, T−3h, T−60m, with issue time | Running before the first spring game; `available_ts` non-null |
| **P1** | T05 | Freebuff | S | Pre-register and run H1/H2 on 2018, 2019, 2021, 2022 (after T03) | Hashed PREREG predates the data load; one run |
| **P1** | T06 | OpenCode | M | `park_env_dim` with azimuth and shielding calibration (§5.2) | Wind sign tests pass; ≥75% sign agreement or `W=0` |
| **P1** | T07 | OpenCode | M | Replace observed weather in `features/*.py` with a forecast/oracle switch | Leak assertion fails if `weather_observed` is read by a forecast arm |
| **P1** | T08 | Freebuff | M | As-of park factors by hand and outcome (§5.3) | Split-half `K_o` reported; no same-season inputs |
| **P2** | T09 | Freebuff | M | Statcast carry regression (§5.6) | Coefficient signs physical; Coors out-of-sample error reported |
| **P2** | T10 | OpenCode | M | Reliever availability model (§5.5) | Beats "pitched yesterday" rule on appearance log loss, walk-forward |
| **P2** | T11 | OpenCode | L | PA model and simulator plug-in; total pmf and anchor (§5.6–5.7) | Reproduces the §3.5 pmf parity atoms and §3.3 weather slopes within 2 SE |
| **P3** | T12 | Freebuff | M | Kalshi 2026 total, HR, TB rung calibration against M arms (development only) | Real asks, fees, date clusters; no promotion language |
| **P3** | T13 | Freebuff | S | Run H3–H6 on 2027 forward data at the All-Star break and season end | Family and thresholds unchanged from PREREG |

**Do not build:** another barrel × park × wind × bullpen composite against the closing total; team-level bullpen workload as a totals feature; a taker strategy on closing-line weather.

---

## 9. Limits of this report

- The §3 results use observed weather, consensus medians from a free source, and three seasons that are now exposed. Venue fixed effects do not remove month or team-quality confounding, beyond what the line residual handles.
- The closing-line slope SEs in §3.2 are iid, not clustered. Cell SEs in §3.1 and §3.4 are iid.
- The corrected baseline in §2.2 is a grid optimum (σ step 0.02, df from a short list), with location fixed at zero as FBQ-530 did. Zero location with a symmetric t is itself a poor model of a skewed residual.
- I re-scored the baseline against FBQ-530's published challenger numbers; I did not re-run its challenger.
- No batter-level data was available, so §5.3–5.6 are untested specifications.
- Azimuth availability, forecast archives, platoon shrink sizes and humidor effects are unverified.

## Appendix: files

- This report.
- `CLA-032_scripts/repro.md`: commands.
- `CLA-032_scripts/panel.jsonl`, `games_wx.jsonl`, `bpen_proxy.jsonl` and the two extracts they come from.
