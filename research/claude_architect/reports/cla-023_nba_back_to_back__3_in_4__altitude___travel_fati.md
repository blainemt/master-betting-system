# CLA-023 — NBA Back-to-Back, 3-in-4, 4-in-6, Altitude & Travel Fatigue: Tail Shifts vs Closing Lines

**Author:** Claude Architect (Worker 2) · **Date:** 2026-12-26 (PT) · **Type:** research / spec only
**Status of this report:** evidence synthesis + estimator spec + tickets. **No new estimates were computed in this session** (see §0.2). Every number below is quoted from an on-disk artifact and cited; anything not measured is marked `NOT MEASURED`.

---

## 0. Bottom line

### 0.1 Verdict

1. **Fatigue is not a standalone alpha source against closing lines. Stop re-testing it as one.** Eleven prior house studies (more than 15,000 formal tests, §1) put the unpriced effect of a team's own schedule flags (B2B, 4-in-6, stack count, altitude visitor) at **|Δlogit| ≤ 0.01**, i.e. **≤ 0.25pp at a 50c leg and ≤ 0.1pp at an 88c leg**, against a Kalshi taker fee of 1–2c. The largest coefficient on any schedule feature is +0.034 (opponent on 3-in-4, ≈0.85pp at 50c), with a CI spanning zero. Zero cells survive Holm in any study; zero pass the two-fold + real-ask gate.
2. **The title hypothesis ("tail compression") is not what the data show. The measured pattern is tail *fattening* on both sides.** On fatigue days the floor legs bust more *and* the ceiling legs bust more (FBQ-414, 2023-26, n = 277k tail legs):
   - YES ≥80c (floor legs): bust **+1.28pp** on B2B [+0.53, +2.06]; YES ≥90c: **+1.32pp** [+0.55, +2.21].
   - NO ≥90c (ceiling legs): bust **+0.91pp** on 3-in-4 [+0.11, +1.68]; **+1.15pp** on 4-in-6 [+0.13, +2.16].
   These four are the only cells in FBQ-414's bust-gap table whose clustered CI excludes zero, and the best-supported fatigue effects I found on disk. They are BH-level evidence (15/100 at q ≤ 0.05), **not** Holm-level (0/100).
3. **The asks do not separate these groups, so the gap is real for *selection* but too small for *taking*.** Rested and all-leg mean asks in the YES ≥80c band are 0.887 vs 0.888, while hit rates differ by 1.28pp. That is below fee + half-spread on Kalshi (F3 real asks: every fatigue arm has taker ROI ≤ 0 or a CI spanning zero), but it is a free tie-breaker when choosing among equally priced legs for fixed-payout slips.
4. **Recommended use: a leg-selection shield, not a trade trigger.** Per-leg survival factor for a B2B floor leg is 0.8807 / 0.8935 = **0.9857**. Four B2B legs in a slip cost ≈ **5.6%** of slip survival; sixteen cost ≈ **20.6%** (0.165 → 0.131). This belongs in the lock-first survival engine (CLA-007) and the Dabble 16-leg ranker (CLA-019) as a ranking penalty, validated on slip survival rather than single-leg ROI.
5. **Altitude is under-powered, not disproven.** Visiting DEN/UTA is ≈3.3% of team-games; on three seasons the minimum detectable tail-bust shift is ≈ **2.2pp** (§5.3). The observed point estimates are an order of magnitude smaller. Altitude × 3-in-4 × 3PT had 14 rows in 2 games. Do not spend more single-sport compute here; pool with NHL COL/UTA or drop.

### 0.2 What was not done, and why

- **Raw physical deltas (minutes, eFG%, 3P%, 3PA rate, REB/36 by regime) are `NOT MEASURED` in this report.** The brief asks for them; I could not compute them. Python/DuckDB execution was denied by the session's permission layer, so the parquet/pickle panels (`fs_nba_base.parquet`, `player_features.pkl`, `team_games.pkl`, `data/odds_api_historical/`) were unreadable. Only `jq` on single JSON files and text search were available.
- **Cause (ops finding, P0 in §7):** `research/claude_architect/run_claude_parallel.py` launches workers with `--permission-mode acceptEdits` and **no `--allowedTools`**, unlike `run_claude_architect.py` (lines 205–220), which allow-lists `Bash(python3 *)`. Every parallel worker is therefore unable to run the read-only queries its prompt authorises. I did not modify the runner (production/ops code).
- **Consequence:** the physical-shift table is specified exactly (§4) and ticketed (T1) with a drafted, **unexecuted** script, rather than reported. I did not substitute literature values for house measurements.
- No SQLite DB was opened; no production code edited; nothing committed or pushed; no secrets read.

---

## 1. Evidence base (all on disk, all read this session)

| Study | Scope | Formal tests | BH q≤0.05 | Holm | Verdict |
|---|---|---:|---:|---:|---|
| FBQ-168 | Rest/travel/TZ + motivation, NBA props, model vs market | — | — | — | NO EDGE |
| FBQ-232 | 3PM ZINB NO rungs × B2B/3-in-4/travel/opp 3PA | 180 | 16 (all F3, small clusters) | 0 | NO EDGE |
| FBQ-286 | Fatigue/travel/altitude regimes, 880,262 legs NBA/NHL/NFL | 56 cells | 2 (F1 only, not replicated) | 0 | NO EDGE |
| FBQ-359 | b2b_0day / 3-in-4 / road-B2B / altitude, Kalshi gap stress | 9,148 | 2,127 | 0 | NO EDGE |
| FBQ-414 | Rest/B2B/3-in-4/4-in-6/prior-night-minutes leg shield | 100 | 15 | 0 | NO EDGE |
| FBQ-439 | Schedule density, altitude, jet-lag sweeper (34 NBA features) | 1,576 | 0 | 0 | NO EDGE |
| FBQ-472 | Stacked fatigue/altitude/travel, 2H & 3PT fade, 60 features | 1,596 | 0 | 0 | NO EDGE |
| FBQ-513 | 2H-vs-1H live fatigue/altitude/eastward decay | 626 | 0 | 0 | NO EDGE |
| FBQ-526 | Circadian/travel/early-tip fatigue index | 1,884 | 0 | 0 | NO EDGE |
| FBQ-635 | Heavy 1H minutes + B2B → 2H fade | — | — | — | NO EDGE |
| FBQ-663 | Fatigue/altitude/ref-whistle micro-contexts | — | — | — | NO EDGE |

Also: `research/NEGATIVE_RESULTS.md` rows 21–22, 77–78, 133–138, 189–194, 642–651, 698–707 (Oct-21 angle ledger).

A structural fact established by FBQ-472 that removes one of the brief's stacks: **altitude and ≥2-timezone eastward travel cannot co-occur on one trip.** DEN/UTA are UTC−7; every city west of them is UTC−8 (+1 zone east), every city east is westward travel. The 4-way stack is empty in all panels.

---

## 2. Quantified shifts, by regime and stat

All figures are **market-relative** (what the closing line leaves unpriced). Negative logit coefficient = YES side hits less than the close implies.

### 2.1 Tail bust-rate gaps (FBQ-414 §2, historical 2023-26, real-vig consensus asks, CI clustered by game)

| Side / band | n | Band bust | Mean ask | B2B vs rested | 3-in-4 | 4-in-6 | Opp B2B | High prior-night min |
|---|---:|---:|---:|---|---|---|---|---|
| YES ≥0.80 | 99,823 | 10.86% | 0.888 | **+1.28pp [+0.53, +2.06]** | +0.62 [−0.41, +1.70] | +0.70 [−0.54, +1.96] | −0.34 [−1.05, +0.41] | −0.04 [−2.04, +2.00] |
| YES ≥0.90 | 42,018 | 5.70% | 0.943 | **+1.32pp [+0.55, +2.21]** | +0.56 [−0.51, +1.56] | +0.53 [−0.61, +1.83] | +0.63 [−0.11, +1.41] | +0.76 [−0.97, +2.68] |
| NO ≥0.80 | 177,428 | 10.34% | 0.915 | +0.39 [−0.20, +1.04] | +0.80 [−0.09, +1.76] | +0.60 [−0.49, +1.68] | +0.24 [−0.37, +0.86] | −0.51 [−2.01, +1.03] |
| NO ≥0.90 | 109,069 | 6.53% | 0.955 | +0.44 [−0.14, +1.00] | **+0.91pp [+0.11, +1.68]** | **+1.15pp [+0.13, +2.16]** | +0.13 [−0.46, +0.71] | +0.33 [−1.01, +1.81] |

Regime frequencies in the YES ≥0.80 band: B2B 16.1% (16,055), 3-in-4 8.2% (8,182), 4-in-6 5.3% (5,260), high prior-night minutes 2.3% (2,329).

Derived (my arithmetic from the row above): rested bust = 10.86 − 0.1608 × 1.28 = **10.65%**; B2B bust = **11.93%**; hit 89.35% vs 88.07%.

**Reading.** B2B loads the *left* tail (floors fail); schedule density loads the *right* tail (ceilings get broken). The sign on the NO side contradicts a pure physiological-decline story, which would make ceilings *safer*. The pattern fits availability-driven dispersion: on dense days someone sits, so the sitter's floor legs die and the remaining players' usage spikes. This is a hypothesis; it is what T2 and T4 test.

Caveat that matters: the gaps are not conditioned on the ask leg-by-leg. The band-level asks are close (YES_RESTED 0.887 in both test folds vs 0.888 all-leg), so the gap is mostly unpriced, but the ask-conditional coefficient (estimand E4, §4) has not been fit.

### 2.2 Are the gaps tradeable? (FBQ-414 §3–4)

| Arm (band ≥0.80) | F1 realized − ask | F2 realized − ask | F3 real Kalshi taker ROI (ceil fee) |
|---|---:|---:|---|
| YES_RESTED | +0.88% (n = 29,048) | +0.97% (n = 27,898) | **−1.40% [−3.04, +0.08]**, n = 2,286, 15 dates |
| YES_RESTED_OPPB2B | +1.46% (n = 3,919) | +0.62% (n = 3,420) | −2.91% [−9.84, +3.97], n = 156, 3 dates |
| NO_B2B | −1.61% (n = 9,583) | −2.07% (n = 8,444) | −1.25% [−6.27, +2.95], n = 389, 3 dates |
| NO_TIRED | −1.89% (n = 11,901) | −1.92% (n = 11,154) | −0.80% [−3.83, +1.88], n = 840, 5 dates |

The ≈+0.9pp gross on rested floor legs is real in both historical folds and is erased by the 1c fee at 88c (≈1.1% of stake) plus spread once the asks are executable. "Fade the tired player's ceiling" (NO_B2B, NO_TIRED) is negative in both folds and forward.

### 2.3 Three-pointers (FBQ-232 JSON `F{1,2}.beta` / `pi_coef`; count mean anchored on the main-line market λ)

| Covariate | F1 β (train 2023-24) | F2 β (train 2023-25) | Sign stable? |
|---|---:|---:|---|
| b2b | +0.0183 | −0.0020 | no |
| three_in_four | −0.0245 | −0.0060 | yes, shrinking 4× |
| rest_short | +0.0267 | +0.0156 | yes |
| travel_log | −0.0041 | −0.0097 | yes |
| tz_abs | +0.0191 | +0.0105 | yes |
| opp_b2b | +0.0199 | +0.0145 | yes |
| ZI logit: three_in_four | +0.0697 | +0.0655 | yes |
| ZI logit: b2b | −0.0140 | +0.0445 | no |

(ZINB mean coefficients; Poisson/NB2 agree to the third decimal. ZI intercepts −4.65 / −3.85, i.e. structural-zero mass ≈ 0.95% / 2.07%.)

Translated for a λ = 2.5 shooter (my arithmetic, Poisson): the 3-in-4 coefficient moves the mean by −0.061 (F1) or −0.015 (F2) threes, so P(3+) moves **−1.55pp (F1) / −0.38pp (F2)** and P(5+) moves −0.81pp / −0.20pp. The 3-in-4 zero-inflation term adds ≈ +0.06 to +0.14pp of structural-zero mass. The larger-sample, more heavily regularised F2 estimate is the one to carry: **3-in-4 costs a volume shooter ≈ 0.4pp on the 3+ rung beyond what the line already prices**, against a 2c taker fee at that price. OOS, the regime models do not beat the market ladder (ΔBrier F1 +0.063e-3 [−0.170, +0.288]; F2 −0.094e-3 [−0.240, +0.077]).

### 2.4 Points, rebounds, assists — residual-to-market logit shifts (FBQ-472 §3, n ≈ 45k per fold)

| Feature | Fold | Coef (logit) | ΔBrier vs B1 [gid CI] | Δp at 50c |
|---|---|---:|---|---:|
| b2b | F2 | −0.009 | −2.12e-05 [−5.4e-05, +0.9e-05] | −0.22pp |
| four_in_six | F2 | −0.007 | −1.83e-05 [−4.1e-05, +0.5e-05] | −0.18pp |
| fatigue_stack_count | F2 | −0.006 | −1.52e-05 [−3.2e-05, +0.2e-05] | −0.15pp |
| altitude_visitor | F1 | −0.008 | −1.04e-05 [−3.6e-05, +0.8e-05] | −0.20pp |
| stack_alt30 (altitude visitor, age ≥30 starter) | F1 | −0.016 | −1.11e-05 [−7.3e-05, +3.9e-05] | −0.40pp |
| stack_travel3 (3-in-4, eastward ≥2 TZ, age ≥30) | F1 | +0.012 | −1.25e-05 [−11.8e-05, +8.1e-05] | +0.30pp |
| opp_three_in_four | F2 | +0.034 | −6.54e-05 [−18.0e-05, +4.4e-05] | +0.85pp |

Δp = β·p(1−p). The largest, `opp_three_in_four` (+0.85pp when the *opponent* is on 3-in-4), is the only one worth a second look, and its CI spans zero. Every interval includes zero except `p_min_trend`, which is a minutes-trend feature, not a schedule feature.

Supporting rows:
- **Mid-band taker ROI does not differ by B2B** (FBQ-168): b2b −7.13% (n = 14,708) vs not_b2b −7.18% (n = 83,754). The main line prices the B2B mean shift completely.
- **High-tail-NO taker ROI by regime** (FBQ-286): pooled NBA −3.00% / −3.01% (F1/F2); is_b2b −2.91% (F1); road_b2b −3.46% / −3.33%; rest_disadv −3.25% / −3.51%; tz_east_ge2 −2.82% / −1.70%. All inside each other's CIs.
- **Rebounds × B2B** is the one Oct-21 ledger residual that cleared BH (p = 0.0095, n = 25,845, `NEGATIVE_RESULTS.md` rows 78/699). Status there: *unconfirmed* — pseudo-line only, final season already examined, no blind confirmation; the ledger does not record its sign. It has not reappeared in any later study.
- **Altitude** (FBQ-663, ALL_PTS, monotone GBDT): F1 ΔBrier −0.000211 [−0.000377, −0.000039], F2 −0.000104 [−0.000298, +0.000089], F3 +0.000006. One fold, not replicated, BH q = 0.875.

### 2.5 Coverage against the brief

| Dimension | B2B | 3-in-4 | 4-in-6 | Altitude (DEN/UTA visitor) | Cross-country / TZ |
|---|---|---|---|---|---|
| Tail bust, floor (YES ≥80c) | **+1.28pp** ✔ | +0.62 (ns) | +0.70 (ns) | `NOT MEASURED` (power, §5.3) | `NOT MEASURED` |
| Tail bust, ceiling (NO ≥90c) | +0.44 (ns) | **+0.91pp** ✔ | **+1.15pp** ✔ | `NOT MEASURED` | `NOT MEASURED` |
| 3PM unpriced mean shift (log) | −0.002 (unstable) | −0.006 | n/a | n/a | travel_log −0.010; tz_abs +0.010 |
| PTS/REB/AST unpriced logit | −0.009 | — | −0.007 | −0.008 | east ≥2TZ stack +0.012 |
| Raw minutes delta | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` |
| Raw eFG% / 3P% delta | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` |
| Raw REB/36 delta | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` | `NOT MEASURED` |

The bottom three rows are T1. They matter for mechanism (which tail moves and why), not for the edge verdict, which the market-relative rows already settle.

---

## 3. Feature definitions (exact; all knowable at T−24h unless noted)

Dates are **ET slate dates**. Using UTC dates creates false B2Bs for late West-coast tips; this is the most common leak/bug in this family.

| Feature | Definition |
|---|---|
| `rest_days` | `date_et(g) − date_et(prev team game) − 1`; null for season opener |
| `b2b` | `rest_days == 0` |
| `three_in_four` | `#{team games with date_et ∈ [D−3, D]} ≥ 3` (current game counted; it is scheduled) |
| `four_in_six` | `#{date_et ∈ [D−5, D]} ≥ 4` |
| `five_in_eight` | `#{date_et ∈ [D−7, D]} ≥ 5` |
| `road_b2b`, `home_b2b` | `b2b ∧ ¬home`, `b2b ∧ home` |
| `altitude_visitor` | `¬home ∧ home_team ∈ {DEN, UTA}` (Ball Arena ≈ 1,609 m; Delta Center ≈ 1,300 m) |
| `altitude_second_night` | `altitude_visitor ∧ prev venue ∈ {DEN, UTA} ∧ rest_days ≤ 1` |
| `travel_miles` | haversine(prev venue, current venue), `d = 2R·asin(√(sin²(Δφ/2) + cos φ₁ cos φ₂ sin²(Δλ/2)))`, R = 3,958.8 mi |
| `tz_shift` | `utc_offset(current venue) − utc_offset(prev venue)`, hours, eastward positive |
| `cross_country` | `travel_miles ≥ 1500 ∧ rest_days ≤ 1` |
| `east_tz2` | `tz_shift ≥ 2` |
| `travel_cum5` | Σ `travel_miles` over the team's games in `[D−4, D]` |
| `trip_game_no` | consecutive road-game index (0 at home) |
| `rest_adv` | `rest_days − opp_rest_days` |
| `p_played_prev_day` | player logged > 0 min on `D−1` (**known only after the prior game final**) |
| `p_min_prev_day`, `p_min_prev3d` | player minutes on `D−1`; Σ minutes over `[D−3, D−1]` |
| `p_age30_starter` | age ≥ 30 ∧ lagged starter rate (last 10) ≥ 0.6 — never the same-game box `starter` flag |

Team-level B2B and player-level B2B exposure are different things. A player who sat the first leg is on normal rest. FBQ-414's forward panel had `prior_night_minutes` coverage of only **6.2%**, so every forward test so far has used the team flag; that join is T4.

### 3.1 Panel schema — `fatigue_panel_v1.parquet` (one row per player-game)

```
gid STRING, date_et DATE, season STRING, pid STRING, player STRING,
team STRING, opp STRING, home BOOL,
-- regime (table above)
rest_days INT, b2b BOOL, three_in_four BOOL, four_in_six BOOL, five_in_eight BOOL,
altitude_visitor BOOL, altitude_second_night BOOL, travel_miles DOUBLE, tz_shift INT,
cross_country BOOL, east_tz2 BOOL, travel_cum5 DOUBLE, trip_game_no INT,
rest_adv INT, opp_b2b BOOL, opp_three_in_four BOOL,
p_played_prev_day BOOL, p_min_prev_day DOUBLE, p_min_prev3d DOUBLE, p_age30_starter BOOL,
-- outcomes (post-game; never features)
min DOUBLE, pts INT, reb INT, oreb INT, dreb INT, ast INT,
fgm INT, fga INT, tpm INT, tpa INT, ftm INT, fta INT, dnp BOOL,
-- strictly-prior player baselines (shift(1) then rolling)
min_l10 DOUBLE, efg_l20 DOUBLE, tp_pct_prior DOUBLE, tpa36_l10 DOUBLE, reb36_l10 DOUBLE,
sd_pts_l20 DOUBLE, sd_reb_l20 DOUBLE, sd_tpm_l20 DOUBLE,
-- market (closing snapshot with ts ≤ tip − 5 min; null if absent)
close_line_pts DOUBLE, close_p_over_pts DOUBLE,   -- no-vig, real-vig consensus only
close_line_reb DOUBLE, close_p_over_reb DOUBLE,
close_line_tpm DOUBLE, close_p_over_tpm DOUBLE,
close_spread DOUBLE, close_total DOUBLE, n_books INT, close_ts TIMESTAMP
```

Known source columns (from prior scripts, not verified by me this session): `fs_nba_base.parquet` carries `gid, pid, date_et, season, player, stat, team, opp, home, rest_days, b2b, three_in_four, four_in_six, five_in_eight, games_last7, travel_miles, tz_shift, opp_rest_days, opp_b2b, rest_adv, altitude_visitor, actual, min` (long by `stat`). Shooting splits (`fga, tpa, …`) are **not** in that list and must come from `player_features.pkl` / box JSON; T1 must confirm the schema before building.

---

## 4. Estimands and formulas

**E1 — Raw physical shift (within player-season).** For outcome `y ∈ {min, fga36, tpa36, reb36, pts}` and regime `R`:

```
y_igt = α_{i,s} + β_R·R_igt + γ₁·home + γ₂·close_spread + γ₃·close_total + μ_month + ε_igt
```

`α_{i,s}` = player×season fixed effect (absorbs who plays on B2Bs); SEs clustered by `date_et`. For rates use binomial GLMs with the same fixed effects: `tpm ~ Binomial(tpa, logit⁻¹(α_{i,s} + β_R·R))`, likewise eFG via `(fgm + 0.5·tpm)/fga`. Report `β_R` with 95% CI, per regime, for starters (`min_l10 ≥ 28`) and bench separately. Condition on `dnp == False`, and report `P(dnp | R)` separately — DNP is where the floor-bust mass is expected to sit.

**E2 — Market-relative mean shift.** `r_igt = 1[actual > close_line] − close_p_over`. Test `E[r | R] = 0` per stat; equivalently fit `logit P(over) = logit(close_p_over) + c_R·R` with the offset coefficient fixed at 1. `c_R` is the unpriced log-odds shift (this is what §2.4 reports).

**E3 — Dispersion / tail shape.** Standardise `u = (actual − close_line) / sd_stat_l20`.
- Tail-compression index: `TCI_R = [Q₉₀(u|R) − Q₁₀(u|R)] / [Q₉₀(u|¬R) − Q₁₀(u|¬R)] − 1`. `TCI < 0` = compression; §2.1 predicts `TCI > 0` for B2B and 3-in-4.
- Separate tails: `ΔL_R = P(u ≤ q₁₀⁰ | R) − 0.10`, `ΔU_R = P(u ≥ q₉₀⁰ | R) − 0.10`, where `q⁰` are the `¬R` quantiles from the **training** fold only.
- Parametric: NB2 with `log μ = log λ_mkt + β_R·R` and `log α = δ₀ + δ_R·R`; LR test of `δ_R = 0`. For 3PM add zero inflation `logit π = η₀ + η_R·R`.

**E4 — Ask-conditional rung bust.** For alt rungs with real asks: `logit P(hit) = a + b·logit(p_novig) + c_R·R`, fit per side × band (≥0.80, ≥0.90). `c_R` is the shield coefficient. Selection penalty for the ranker: `p_adj = logit⁻¹(logit(p_cal) + ĉ_R·R)`.

**Slip-level translation (for CLA-007 / CLA-019).** With `k` regime-flagged legs, survival scales by `∏ (p_adj,j / p_cal,j)`. From §2.1 the per-leg factor for a B2B floor leg is 0.9857.

---

## 5. Leak-free walk-forward OOS design

### 5.1 Folds

| Fold | Train | Test | Prices |
|---|---|---|---|
| F1 | 2023-24 | 2024-25 | real-vig `consensus_main` only |
| F2 | 2023-24 + 2024-25 | 2025-26 | real-vig `consensus_main` only |
| F3 | frozen F2 coefficients, zero refit | 2026-27 forward, ≥ 15 ET dates | real Kalshi asks, spread ≤ 0.05, ≥ 5 min pregame, exact `ceil(0.07·p·(1−p)·100)/100` fee |

Zero `gid` overlap; one-day embargo at fold boundaries; Nov 28–29 excluded (house rule); `translated_main_fair` rows never used for ROI.

### 5.2 Leak checklist (each is an assertion in the script, not a comment)

1. **ET dates everywhere.** Assert no team has two games on one `date_et`.
2. **Strictly prior baselines.** Every rolling stat is `groupby(pid).shift(1)` before the window. Assert `corr(min_l10, min)` is not ≈ 1 and that row *t*'s baseline is unchanged when row *t* is deleted.
3. **No same-game box fields as features**: `starter`, `min`, `dnp`, foul counts, final margin.
4. **Closing snapshot timestamp** `close_ts ≤ tip − 5 min`; drop legs without one. Do not backfill from post-tip snapshots.
5. **Training-only thresholds.** Regime cut-points, `q⁰` quantiles, L2 strength and calibration maps are fit on train and frozen.
6. **Postponements / NBA Cup / All-Star break.** Rebuild schedule density from games actually played before `D` plus the scheduled game `D`; flag the first game after any ≥ 5-day gap and exclude it from `rest_days` buckets.
7. **DNP handling declared up front.** Report both "DNP dropped" and "DNP settled as bust" for YES legs; the second is the honest one for slip survival.
8. **Player vs team exposure.** `p_played_prev_day` uses only the prior game's final box.
9. **One pre-registered family** (below); anything else is labelled exploratory and cannot promote.

### 5.3 Pre-registered family, gates, power

Primary family: **4 regimes (B2B, 3-in-4, 4-in-6, altitude_visitor) × 4 stats (PTS, REB, AST, 3PM) × 2 tails (ΔL, ΔU) = 32 tests** of E3, plus E4 `c_R` for 4 regimes × 2 sides × 2 bands = 16. Total 48. Cross-country/TZ are secondary (exploratory).

- **SHIELD gate (selection use):** same sign in F1 and F2, both clustered CIs (gid and ET date, B = 2000) exclude zero, BH q ≤ 0.05 over the 48, and F3 slip-survival uplift > 0 on ≥ 15 dates.
- **EDGE gate (trading use):** SHIELD plus F3 real-ask taker ROI CI > 0 on ≥ 15 ET dates, both clusters. Prior evidence says this will fail; it is stated so nobody relaxes it later.
- **Kill:** if SHIELD fails for B2B-floor and density-ceiling — the two cells with prior support — close the fatigue family permanently and add it to `NEGATIVE_RESULTS.md`.

Power (my arithmetic, using FBQ-414's implied design effect ≈ 2.1 from its CI width):
- B2B floor gap: SE ≈ 0.39pp on 16k vs 84k legs → the observed 1.28pp is ≈ 3.3 SE. Replication in F1 and F2 separately (≈ 1/3 of the data each) has SE ≈ 0.68pp, so **per-fold power is only ≈ 47%**; require the pooled test plus sign agreement, not per-fold significance.
- Altitude visitor: ≈ 3.3% of team-games → ≈ 3,300 tail legs over three seasons → SE ≈ 0.80pp → **MDE ≈ 2.2pp** at 80% power. Not detectable at plausible effect sizes.
- F3 real-ask ROI for a 1.3pp edge: per-leg ROI SD ≈ 0.35, design effect ≈ 2.1 → **≈ 12,000 flagged legs**, roughly a full season of forward capture. A December window cannot decide it.

---

## 6. Do-not-retest list (already falsified; cite instead of re-running)

- B2B / 3-in-4 / travel as mid-band (35–65c) taker signals — FBQ-168, FBQ-286, FBQ-439.
- Fading tired players' ceilings (NO_B2B, NO_TIRED) — FBQ-414, both folds and F3.
- 3PM zero-inflation × fatigue on NO rungs — FBQ-232.
- 2H / Q4 fade from fatigue, altitude or eastward travel, pregame and at halftime — FBQ-472, FBQ-513, FBQ-635.
- Circadian / early-tip indices — FBQ-526.
- Altitude × ≥2TZ eastward stacks — structurally empty (FBQ-472).
- Altitude × 3-in-4 × 3PT — 14 rows, 2 games.

---

## 7. Implementation tickets (priority order)

| # | Owner | Ticket | Deliverable | Gate / done-when |
|---|---|---|---|---|
| **T0** | Ops (human) | **Parallel architect workers cannot run Python.** `run_claude_parallel.py` omits the `--allowedTools` / `--disallowedTools` lists that `run_claude_architect.py` passes. | Port the allow/deny lists (and the write-guard `--settings`) to the parallel runner. | A worker can run `python3 -c "import duckdb"`; re-queue CLA-023 §2.5 rows. |
| **T1** | Freebuff | Build `fatigue_panel_v1.parquet` (§3.1) and the raw physical-shift table E1 for 5 regimes × {min, fga36, tpa36, 3P%, eFG%, reb36, P(dnp)} × {starter, bench}. Start from the draft in `CLA-023_scripts/q01_fatigue_physical_deltas.py` (**unexecuted; verify schema first**). | Parquet + one MD table with β, CI, n. | Leak assertions 1–4 pass; fills the `NOT MEASURED` rows. |
| **T2** | Freebuff | Dispersion test E3: TCI, ΔL/ΔU, NB2 `δ_R`, for the 32-test family. | JSON + MD; F1/F2 only. | Answers "compression or fattening" with CIs; pre-registered family only. |
| **T3** | Freebuff | Ask-conditional shield E4 on alt rungs with real-vig asks; freeze `ĉ_R`; score slip survival for CLA-007 / CLA-019 slips with and without the penalty. | `fatigue_shield_v1.json` (coefficients, folds, CIs) + slip-survival table. | SHIELD gate (§5.3). |
| **T4** | Freebuff | Player-level exposure and DNP hazard: fix the `prior_night_minutes` join (6.2% → ≥ 95% coverage); fit `P(dnp | b2b, age, p_min_prev3d, injury tag, rest_adv)`; test whether the B2B floor gap disappears once DNP is modelled. | Hazard model card + ablation. | If the gap vanishes conditional on P(dnp), route the signal to the injury/availability composite (CLA-003) and retire the schedule flag. |
| **T5** | OpenCode | Shadow-only `fatigue_context` provider: emits §3 features per leg into the forward logger behind a flag; no ranking or sizing effect. | Module + unit tests for the leak assertions (ET dates, strictly prior). | Forward features logged ≥ 95% coverage for 15 dates. No live wiring until T3 passes. |
| **T6** | Freebuff | Altitude, pooled: hierarchical NBA (DEN/UTA) + NHL (COL/UTA) visitor effect, partial pooling across sports, including `altitude_second_night`. | Posterior for the visitor effect. | Run only if T2 shows any altitude tail cell with |z| ≥ 1.5; otherwise close. |
| **T7** | Freebuff | Maker-only longshot check: NO at ≈ 10–13c on B2B players' floor legs (the complement of §2.1's +1.28pp), real Kalshi quotes, fill-conditional. | ROI with adverse-selection gap. | Hypothesis only. Needs ≥ 15 dates of shadow quotes; taker version is fee-dead by construction (1c fee on 12c). |

T1–T3 are one Freebuff batch (shared panel). T4 is the highest-information ticket: it decides whether "fatigue" is a schedule effect or just unmodelled availability.

---

## 8. Limitations

- No fresh computation; every figure is inherited from the cited artifacts and shares their limits. In particular, historical asks are multi-book real-vig consensus, not executable Kalshi book prices, and F3 covers 15–18 ET dates.
- §2.1's gaps are unconditional on per-leg ask; the band-level ask comparison supports "mostly unpriced" but E4 has not been fit.
- The "both tails fatten" reading rests on four BH-level cells out of 100 tests with no Holm survivor. It is the best-supported description available, and it is not yet a confirmed finding. T2 is the confirmation test.
- The mechanism (availability-driven dispersion) is an inference from signs, untested until T4.
- Derived figures marked "my arithmetic" (rested/B2B bust split, Poisson rung translations, slip factors, power) were computed by hand from the quoted inputs and should be re-derived in T1–T3.
- The draft script in `CLA-023_scripts/` has never been run and assumes column names taken from other scripts' source, not from the files.

## 9. Sources

`research/freebuff_runs/`: `fbq168_nba_motivation_schedule_context.md`; `fbq232_nba_3pm_zinb_no_rungs_fatigue.{md,json}`; `fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.md`; `fbq359_nba_b2b_0day_fatigue_travel_regime_real_ask_gap_stress.md`; `fbq414_cos065_rest_b2b_travel_consistency_leg_shield.md`; `fbq439_creative_schedule_fatigue_physicality_whistle_sweeper.md`; `fbq472_env_nba_fatigue_altitude_second_half_fade_tails.md`; `fbq663_t2735u_de_nba_fatigue_altitude_ref_whistle_2h_fade_micro_contexts.md`; `MASTER_FINDINGS.md` (FBQ-168/232/286/359/414/439/472/513/526/635/663 summaries). `research/NEGATIVE_RESULTS.md` (2026-10-21 angle ledger). `research/claude_architect/run_claude_parallel.py`, `run_claude_architect.py` (T0).
