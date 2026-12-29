# CLA-026: NFL Weather, Wind-Gust, Dome-vs-Outdoor and Surface Tail-Shift Model

**Author:** Claude Architect (Worker 3). **Date:** 2026-12-26 (PT). **Type:** research and spec only.
**Status:** synthesis of on-disk results, data audit, model spec and tickets. **No new model estimates were computed.**

**Evidence labels**
- `[Q]` quoted from a committed artifact, which I read but did not re-run.
- `[C]` counted this session with `grep -c` on the CSVs.
- `[D]` hand arithmetic on `[Q]` numbers.
- `NOT MEASURED` means no study found; nothing is substituted for it.

---

## 0. Bottom line

1. **No weather, dome or surface effect is validated as a tradeable edge. Wire nothing.** The closest lead is high-wind unders on totals. It is promising but not proven with bet-time information.
2. **The current season's weather inputs are largely missing.** In `data/raw/nfl_games.csv`, 2026 has `temp`/`wind` only for weeks 1-4, and `surface` is blank on 159 of 160 games in weeks 5-15 `[C]`. Any 2026 weather feature built from this file is silently empty (§2).
3. **A "wind >= 15 mph" trigger is the wrong design.**
   - The threshold was studied mostly on *observed* wind.
   - In the short-lead forecast archive, >=15 fires on about 4% of outdoor games (41 of 1,064), against about 11% for observed wind in 2021-24 (72 of 632) `[D]`.
   - That is roughly 8-10 games a season, too few to certify forward (§5.4).
   - Use a continuous, forecast-calibrated wind term.
4. **The archived-forecast backtest is weaker than its summary suggests.** The pre-registered primary source (24 h lead) went 48.1% under in 2024. Across 2024-26 it is 73/133 = 54.9% `[D]`, against about 52.4% break-even. The headline 60.6% comes from a short-lead series whose bet-time availability is unproven (§3.3).
5. **The physics is real for passing, but whether prop lines miss it is untested.** Observed wind >=15 goes with **-23.2 team passing yards** [-32.8, -13.3] against calm, beyond what the game line implies `[Q]`. No QB passing-yard, completion or rush-attempt closing lines were available to test whether books already price it.
6. **A forward wind ledger already exists but is not being graded.** It shows 0 graded tickets in every wind arm `[Q]`. Fixing that is the cheapest new evidence available (ticket T0).

---

## 1. Scope, and what could not be done

| Item | State |
|---|---|
| Python, DuckDB, `awk` | Refused (approval required). Parquet files were unreadable; no statistics were recomputed. One stray `python3 -c` probe was also refused. |
| Web search | Refused. **No literature review was done and none is cited.** |
| SQLite | None opened. |
| Odds API NFL history on disk | Only the phase-1 pull (Dec 2026: 20 close and 20 open event files, 37 game snapshots) `[C]`. The 2024-26 NFL backfill is planned in the harvester but the manifest shows no NFL phase-2 requests yet `[Q]`. |
| NFL prop lines used by prior studies | 2023-25 receiving yards, receptions and rushing yards only. No passing yards `[Q: FBQ-006]`. |

Ops note: `run_claude_parallel.py` passes `--permission-mode acceptEdits` with no `--allowedTools`, unlike `run_claude_architect.py`. CLA-023 reported the same block. It is the likely reason parallel workers cannot run the queries their prompts authorise.

Two scripts are in `CLA-026_scripts/`. **Neither has ever been executed:** `cla026_descriptives.py` (T2) and `profile_odds.py` (parquet inventory).

---

## 2. Data audit

### 2.1 Coverage of observed weather, outdoor and open-roof rows

| Season | Outdoor/open rows | With temp and wind | Coverage |
|---|---:|---:|---:|
| 2023 | 199 | 158 | 79% |
| 2024 | 187 | 182 | 97% |
| 2025 | 193 | 189 | 98% |
| 2026 (includes unplayed) | 188 | 44, all weeks 1-4 | - |

All `[C]`. The highest wind among the 44 populated 2026 rows is 13 mph, so no 2026 game can pass a >=15 filter. Exp 324 reported zero 2026 weather rows; the file now has 44, and its held-out cell would still be empty.

### 2.2 Defects that would corrupt a model

| # | Defect | Evidence | Effect |
|---|---|---|---|
| D1 | 2026 weeks 5+ weather and surface blank | §2.1 | `wind_x`, `cold`, `turf` become NaN in `nfl_factors/games.py:234-238` |
| D2 | Upcoming retractable-roof games have blank `roof` | TB@ATL, JAX@DAL, CIN@IND rows | `games.py:232-236` then sets `dome=0` **and** `wind_x=0, cold=0, precip=0`: a silent third state |
| D3 | `temp`/`wind`/pbp weather text are observed, not forecast | Exp 324, nfl_factors | Look-ahead if used as a bet-time feature |
| D4 | `roof` = open/closed is the final state | The decision is made near kickoff | Look-ahead at early decision times |
| D5 | Forward capture geocodes the **city**, not the stadium | `offfeed_edges/wind_capture.py:25-35`; the backtest uses `nfl_factors/venues.py` | Train/serve skew |
| D6 | Live rule takes NWS first; backtest used Open-Meteo | PREREG; the sources differed by up to about 8 mph on the first capture `[Q]` | Train/serve skew at a hard threshold |
| D7 | Buffalo's 2026 stadium keeps `stadium_id` `BUF00` | 2026_15_CHI_BUF row | Old-stadium wind history pooled with the new venue |

The 0.35 Buffalo attenuation factor in `wind_attenuation.json` rests on an architect's remark in secondary media `[Q]`. Treat it as a weak prior, not a measurement.

---

## 3. Evidence

### 3.1 Game totals, closing-line residual (actual minus line, points)

**Observed wind, so not tradeable as measured. Exp 324, out of sample 2016-2025** `[Q]`

| Regime | n | Mean residual | Note |
|---|---:|---:|---|
| Outdoor wind >=15 | 204 | **-1.93** [-3.66, -0.13] | q=0.12 |
| Outdoor wind >=18 | 73 | +0.14 [-3.04, +3.53] | no dose response |
| Wind 10-14 | 416 | -1.19 [-2.30, -0.05] | |
| Calm outdoor | 369 | +0.92 | |
| Indoor | 860 | +1.45 | |
| Temp <=32 | 133 | -0.68 [-2.59, +1.51] | null |

- 80%-band alt-under with wind >=15: hit minus synthetic fair **+6.89pp** [+2.56, +10.92], q=0.023 (n=202). Only 2 of 18 cells survive correction, both priced synthetically. **0/6 executable taker cells pass.**
- The Kalshi prices were synthetic (empirical fair plus a half-spread from a single event).
- 85% band: +4.93pp [+0.93, +8.82].
- Variance: no compression found. SD difference versus calm -0.25 [-1.86, +1.29].
- FBQ-546 (wind >=12, 2016-25): residual -1.54, variance 165.5 vs 174.2; P(over by 10+) 0.176, P(under by 10+) 0.243. This is a location shift, not a squeeze `[Q]`.

**Team totals** (Exp 330): wind >=15 minus calm **-1.38 points per team** [-2.36, -0.38]. The 85%-band under is +3.97pp [+1.07, +6.74] `[Q]`.

### 3.2 Physical volume and efficiency (observed weather)

| Quantity | Contrast | Estimate | Source |
|---|---|---|---|
| Team passing yards, residual to line + prior | wind >=15 minus <10 | **-23.2** [-32.8, -13.3], 190 vs 1,078 team-games, 2021-25 | Exp 330 |
| Team carries, same baseline | wind >=15 minus <10 | +0.61 [-0.29, +1.47] | Exp 330 |
| Rush-yards floor, 80% band | wind >=15 | -4.18pp [-9.66, +1.06], wrong sign | Exp 330 |
| Pass-attempt rate (raw) | cold+wind vs rest | 0.523 vs 0.573, diff -0.050 [-0.090, -0.008] | FBQ-572 |
| Pass/rush ratio (raw) | wind >=12 vs rest | -0.083 [-0.156, -0.001] | FBQ-572 |
| FG attempts per drive | wind >=12 vs rest | -0.018 [-0.035, -0.001] | FBQ-572 |

The raw FBQ-572 contrasts do not control for game script.

### 3.3 Archived forecasts (W1h): under at the closing total, forecast wind >=10 mph

| Wind source | 2021-24 | 2025 | 2026 | Pooled `[D]` |
|---|---|---|---|---|
| 24 h lead (pre-registered primary; archive starts 2024) | **48.1%** (n=54, 2024 only) | 59.6% (52) | 59.3% (27) | 54.9% (133) |
| Short-lead historical forecast | 60.6% (165), q=0.023 | 61.9% (42) | 61.9% (21) | 61.0% (228) |
| Observed | 60.3% (229) | 55.8% (52) | 50.0% (12) | - |

Source: `offfeed_edges/results/w1h_results.csv` `[Q]`.

How to read it:
- In 2025-26 the two forecast sources agree (59.5% vs 61.9% `[D]`). The gap is in the earlier years.
- The switch from the 24 h series to the short-lead series was logged before results were read. It still replaced the primary test.
- The short-lead "Historical Forecast" series is, as I recall Open-Meteo's documentation, stitched from the first hours of successive model runs. If so, some values were not available before kickoff. **Verify this (T3).**
- The >=15 band is flat on forecasts (w24 13/24; short-lead 21/41 `[D]`).
- p-values are unclustered. The calm-outdoor control hit only 35.7% under in 2025 (n=84), which shows how large season-level swings are.

### 3.4 Player props against real closing book lines

| Market | Test | Result | Source |
|---|---|---|---|
| Receiving yards, under, wind >=15 | hit minus no-vig, n=1,263 | +4.56pp [+0.29, +8.33], q=0.13; versus calm +3.52 [-0.91, +7.91] | Exp 330 |
| Same, by season | 2023 / 2024 / 2025 | +1.76 / +0.12 / **+8.86**pp | Exp 330 |
| Same, book-odds ROI | | +2.0% [-6.1, +9.0] | Exp 330 |
| Receptions under, wind >=15 | n=581 | +0.98pp [-3.02, +4.79] | Exp 330 |
| Rushing yards over, wind >=15 | n=622 | -0.13pp [-8.45, +8.03] | Exp 330 |
| Pooled yardage over, wind >=15 | n=626 | -3.35pp [-8.5, +1.8]; wind <15 is already -1.58pp | FBQ-061 |
| Weather interaction models | n=28,409 OOS | Brier -0.00018 vs market, CI spans 0 | FBQ-179 |
| Passing yards, completions, pass attempts, rush attempts | **NOT MEASURED** | no closing lines | - |

The yardage over side loses on average regardless of weather. **Any "weather under" must beat an intercept-only under adjustment, not just the raw market.**

### 3.5 Dome, cold, precipitation, surface

| Factor | Evidence | Verdict |
|---|---|---|
| Dome vs outdoor, yardage props | over residual: dome +0.15pp, outdoor -2.43pp (FBQ-061) | Descriptive; smaller than vig. Dome ablations rejected |
| Dome team visiting harsh weather | ATS -0.25 [-2.37, +1.76]; team-total -0.28pp | Dead |
| Dome-home team in cold, rec yards | in-sample -3.5pp; bets underpowered | Unproven |
| Cold <=32 | totals -0.68 [-2.59, +1.51]; props +2.7pp over, CI spans 0 | No effect shown |
| Cold variance compression | FBQ-546 variance 147 vs 174 (n=88); Exp 324 found no mean or tail edge | Untested as a scale effect |
| Precipitation | totals in-sample -2.45pp at +2 SD; 49 bets, ROI -1.6% (nfl_factors) | Observed-text proxy. **Props and forecasts NOT MEASURED** |
| Snow | - | **NOT MEASURED** separately |
| Turf vs grass | in-sample over shift: totals +2.6pp, rec yards +2.7pp, rush yards +3.9pp at +2 SD | Fails multiplicity (207-test family, all q=1). Do not use |

Other nulls not to repeat: FBQ-490 (weather-conditioned key-number PMF, 300 tests), FBQ-572 and FBQ-546 (cold/wind to TD/FG and props).

---

## 4. Model specification

### 4.1 The central estimand: how much physics the line has not priced

For each game and market, let `M` be the line-implied median and `Δ_phys` the expected weather effect on the stat, computed from bet-time forecasts:

```
y - M = α_market + ρ_market · Δ_phys + ε
```

- `ρ = 0` means fully priced; `ρ = 1` means ignored.
- `α` absorbs the under-lean.
- Estimate by median (quantile) regression with game-clustered errors, constraining `0 <= ρ <= 1` after reporting the unconstrained value.
- **All trading adjustments use `ρ·Δ_phys`, never `Δ_phys`.** This avoids double-counting weather the book already priced.

### 4.2 Exposure and weather inputs

```
venue_state ∈ {fixed_dome, retr_closed, retr_open, retr_unknown, outdoor}
E[effect]   = P(exposed) · effect        P(exposed)=1 outdoor/open, 0 closed/dome,
                                          p_open(venue, forecast temp, precip) if unknown
f_w = mean forecast 10 m sustained wind (mph), kickoff hour .. +3 h
f_u = forecast gust   f_r = precip in/h   f_T = temp °F   f_s = snow flag
W_j = max(0, a_v · (b0 + b1·f_w + e_j)),  j = 1..J
```

- `e_j` are empirical forecast errors by lead bucket, fit only on earlier games.
- `a_v` is venue attenuation: 1.0 unless measured; new Buffalo is a prior with wide uncertainty.
- Integrating over `W_j` matters because the response is nonlinear. A forecast of 12 mph carries some probability of 18.

### 4.3 Physical response `g(·)`, fit on observed weather

Basis, per stat:

```
g = β1·min((W-8)+, 7) + β2·(W-15)+                wind
  + β3·(U - W - 10)+                              gust excess
  + β4·min(R, 0.30) + β5·snow                     precipitation
  + β6·(32 - T)+/10                               cold
  + β7·turf_outdoor                               surface (shrunk to 0; off by default)
```

- For passing efficiency constrain `β1 <= 0` and `β2 <= 0`. The 8 mph knot is a prior to be compared with a monotone spline, not a finding.
- Gust has no house evidence. `β3` stays 0 unless it improves out-of-sample loss.

### 4.4 Component model (one joint simulation per game)

```
plays    N ~ NegBin(μ_N·exp(θ_N·x), k_N)
dropbacks D ~ BetaBin(N, π),     logit π = logit π0 + θ_π·x
attempts A = D - sacks - scrambles
compl.   C ~ BetaBin(A, c),      logit c = logit c0 + (θ_c + θ_ca·(aDOT - aDOT̄))·x
pass yds Y | C ~ Gamma(k·C, ypc/k),   log ypc = log ypc0 + (θ_y + θ_ya·(aDOT - aDOT̄))·x ;  Y=0 if C=0
targets_i ~ DirichletMultinomial(A, shares);  rec_i ~ Binom(targets_i, catch_i)
rec_yds_i ~ Gamma(k_r·rec_i, ypr_i/k_r)
carries  = N - D + scrambles  (split by player shares)
```

`x` is the weather basis of §4.3. Weather is shared by every player in the draw, so same-game correlation comes from the simulation. Use at least 100k draws for any 97%+ rung (blueprint rule).

### 4.5 Market-anchored rung pricing

```
logit p_adj(x) = logit p_mkt(x) + [ logit p_sim(x | ρ·Δ_phys) - logit p_sim(x | 0) ]
```

For alt-totals the first-order form is enough: `p_adj(T > x) = F̄_mkt(x - ρ·Δ_phys)`. Keep the scale fixed at 1; no variance effect is supported.

### 4.6 What an unpriced shift is worth on a totals rung

`Δp ≈ φ(z_p)/σ · |Δμ|`, with σ = 13.2 (variance 174.3 `[Q]`), normal approximation, key numbers ignored `[D]`.

| Rung probability | 1 point | 2 points | 3 points |
|---|---:|---:|---:|
| 50% | 3.0pp | 6.0pp | 9.1pp |
| 80% | 2.1pp | 4.2pp | 6.4pp |
| 90% | 1.3pp | 2.7pp | 4.0pp |
| 95% | 0.8pp | 1.6pp | 2.3pp |

Kalshi totals break-even near 80c is about **3.0pp taker, 1.0pp maker** before adverse selection `[Q: Exp 330]`. A taker therefore needs at least **1.4 unpriced points** at that rung `[D]`. Prop break-evens are 3.5-4.0pp taker `[Q]`.

### 4.7 Schemas (parquet; no live DB)

```sql
CREATE TABLE wx_forecast_vintage (
  game_id VARCHAR, stadium_era_id VARCHAR, source VARCHAR,       -- 'om_prev_day1','om_prev_day2','om_live','nws'
  model_run_utc TIMESTAMP, available_utc TIMESTAMP,              -- required; conservative latency if unknown
  captured_utc TIMESTAMP, lead_hours DOUBLE,
  wind_mph DOUBLE, gust_mph DOUBLE, wind_dir_deg DOUBLE,
  precip_in_h DOUBLE, precip_prob DOUBLE, snow_in_h DOUBLE, temp_f DOUBLE,
  lat DOUBLE, lon DOUBLE, payload_sha256 VARCHAR);

CREATE TABLE venue_static (
  stadium_era_id VARCHAR, stadium_id VARCHAR, valid_from DATE, valid_to DATE,
  roof_type VARCHAR, surface VARCHAR, lat DOUBLE, lon DOUBLE,
  attenuation_mean DOUBLE, attenuation_sd DOUBLE, attenuation_source VARCHAR);

CREATE TABLE wx_features (
  game_id VARCHAR, decision_ts TIMESTAMP, venue_state VARCHAR, p_exposed DOUBLE,
  e_h1 DOUBLE, e_h2 DOUBLE, e_gust_x DOUBLE, e_precip DOUBLE, p_snow DOUBLE, e_cold DOUBLE,
  turf BOOLEAN, wx_missing BOOLEAN, forecast_sha256 VARCHAR);

CREATE TABLE wx_rung_scores (
  game_id VARCHAR, market VARCHAR, player_id VARCHAR, side VARCHAR, line DOUBLE,
  decision_ts TIMESTAMP, price_ts TIMESTAMP, ask DOUBLE, fee DOUBLE,
  p_mkt DOUBLE, delta_phys DOUBLE, rho DOUBLE, p_adj DOUBLE, model_hash VARCHAR,
  result TINYINT, closing_prob DOUBLE);
```

Invariants, each enforced by a test that fails the build:
- `available_utc <= decision_ts` and `price_ts <= decision_ts`.
- `wx_missing = TRUE` rows are never imputed to zero wind.
- No completed outdoor game lacks observed weather without an explicit waiver.

---

## 5. Leak-free walk-forward design

### 5.1 Decision times

| Label | Time | Historical forecast allowed | Price |
|---|---|---|---|
| D24 | kickoff - 24 h | `previous_day2` | snapshot <= D24 |
| D3 | kickoff - 3 h | `previous_day1` | snapshot <= D3 |

`previous_day1` should not be used for D24: a run issued about 24 h before the game is not yet published 24 h out. The short-lead historical series is excluded until its availability time is proven.

### 5.2 Folds

| Fold | Physics `g` (observed) | Forecast error and ρ | Test | Standing |
|---|---|---|---|---|
| F1 | 2016-2024 | 2024 | 2025 | Already seen (W1h, Exp 330) |
| F2 | 2016-2025 | 2024-2025 | 2026 to Dec 26 | Already seen (W1h) |
| **F3** | 2016-2026 | 2024 to freeze | **Games after a committed freeze** | The only blind test |

Refit weekly inside a season using completed weeks only. Freeze coefficients and code hashes before F3.

### 5.3 Comparators and gates

Nested models:
- **M0:** devigged market.
- **M1:** M0 + intercept by market and side.
- **M2:** M1 + dome/outdoor.
- **M3:** M2 + wind.
- **M4:** M3 + gust, precipitation, cold, turf.

Each step must beat the one before it. **Wind is judged as M3 against M1.**

Controls:
- Shuffle forecasts among outdoor games in the same month.
- Give dome games the local outdoor forecast (expected effect zero).
- Report calm games and both sides separately.

Promotion requires all of:
1. ΔLog-loss below 0 with game- and date-clustered 95% CI upper bounds below 0.
2. BH q <= 0.05 across one pre-registered family.
3. Positive net-of-fee ROI at real asks with CI above 0.
4. Non-negative closing-line value.
5. Blueprint Layer 3 bucket certification (Wilson lower bound at least claimed p - 2pp).

Pre-registered primary family (6 tests): totals, team totals, passing yards, completions, receiving yards, rush attempts, each M3 vs M1 at D3. Everything else is descriptive.

### 5.4 Power

| Question | Requirement `[D]` | Supply |
|---|---|---|
| Detect +6.9pp on an 80% rung (one-sided 5%, 80% power) | about 208 games | >=15 forecast: 8-10 a season. >=10: about 40-55 |
| Detect +4pp on the same rung | about 620 games | |
| Total-residual shift, 40 games, SD 13.2 | minimum detectable about 5.8 points | one season of >=10 games |

A hard-threshold forward gate cannot be met in useful time. Estimate `ρ` from **all** outdoor games with continuous `Δ_phys`, and optionally pool NCAAF with its own `ρ`. The existing W1 gate of 40 windy games is too small to separate a 60% hit rate from 52.4% (standard error about 8pp `[D]`).

---

## 6. Tickets for Freebuff / OpenCode

| ID | Pri | Task | Acceptance |
|---|---|---|---|
| **T0** | P0 | Fix settlement in `offfeed_edges/kalshi_capture.py` | STATUS shows graded tickets; a second run is idempotent |
| **T1** | P0 | Repair weather inputs (D1, D2) | 0 completed outdoor 2026 games without weather or a waiver; blank roof gives `retr_unknown`/NaN, not zeros |
| **T2** | P0 | Run and check `cla026_descriptives.py` | `out/team_contrasts.csv` with n, CI and q for completions, attempts, pass and rush yards, carries |
| **T3** | P1 | Build `wx_forecast_vintage` | Previous-runs day1/day2 for 2024-26 at stadium coordinates; forward captures exported; availability rule of the short-lead API documented; D5 and D6 closed |
| **T4** | P1 | Extend the Odds API harvest | See below |
| **T5** | P1 | Estimate `ρ` for totals and team totals (F1, F2), freeze for F3 | M3 vs M1 table, controls included |
| **T6** | P2 | Estimate `ρ` for QB and receiver props once T4 lands | Same, per market and side |
| **T7** | P2 | Single pooled test of precipitation, snow, cold and turf from forecasts | One family; drop whatever fails |
| **T8** | P3 | Add the §4.4 weather terms to the NFL sim as shadow only | Coherence tests pass; no effect on live picks |

**T0 detail (inferred from logs, verify first).**
- `kalshi.log` shows 14 successful completions, all on Nov 25, and none with a settlement.
- Loop passes run about 300 s, which matches the `timeout 300` on that script.
- `settle()` makes one request per ungraded ticker and commits only at the end, so a timeout would discard every update.
- The log also shows disk-full errors on Dec 20, and `loop.out` has 110 tracebacks across the loop's scripts.
- Suggested fix: commit per ticker, query only closed markets, and cap the work per pass. Check disk headroom (the database is 1.26 GB).

**T4 detail.**
- The harvester's NFL list lacks `player_pass_completions`, `player_pass_attempts` and `player_rush_attempts`. Confirm the key names with one probe.
- Its props phase starts at 2025-09, so add 2024-25 closes and a T-24 h snapshot.
- Cost `[D]`: up to about 24k credits for three markets on about 810 events, plus 34k for 2024-25 closes. A six-market T-24 h snapshot on the same events would add up to about 49k. The manifest shows 4.79M remaining.
- Coordinate with the running harvester and respect its lock and floor.

**Order:** T0 and T1, then T2 and T3, then T4, then T5 to T7.

**Do not do:** more threshold mining on observed wind; dome-visitor ATS; cold variance compression; rush-yard "wind substitution" floors.

---

## 7. Current slate

The Dec 26 10:33 AM PT audit found **no outdoor Week 16 game (Dec 27) above 15 mph sustained, 25 mph gusts or significant rain or snow** `[Q: nfl_specialist week16 audit]`. The highest game-window sustained wind was 8.0 mph. Nothing here calls for action on that slate. TB@ATL and JAX@DAL have unverified roof state.

## 8. What would change the conclusion

- **Upgrade:** `ρ` clearly above 0 on leak-safe forecasts in F3, with positive closing-line value and net ROI.
- **Kill the wind lead:** graded W1 tickets and F3 show under rates near 50%, or `ρ` indistinguishable from 0 after T3.
- **Weakest points of this report:** every estimate is second-hand; the passing-yard effect uses observed wind and no prop line; and the Open-Meteo availability concern is from memory.
