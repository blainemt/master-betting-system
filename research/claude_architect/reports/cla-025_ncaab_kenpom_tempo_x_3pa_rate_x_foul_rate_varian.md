# CLA-025: NCAAB KenPom tempo × 3PA rate × foul rate — variance and alt-line engine

- **Author:** Claude Architect (Worker 5), 2026-12-26 PT. Research and spec only.
- **Scope:** fuse tempo, 3PA rate, offensive-rebound rate and free-throw rate with NCAAB alt-spread and alt-total prices; size the effect; specify leak-free tests, promotion gates and tickets.

## 0. Read this first

**No Python or DuckDB query ran in this session.** The parallel runner starts workers without a Bash allow-list, so every `python3` call was refused (the same fault CLA-008 §0 reported). Only read-only text commands worked (`cat`, `ls`, `grep`, `head`, `cut`, `sort`). Nothing in this report is a new backtest. Every number carries one of these labels:

| Label | Meaning |
|---|---|
| **[V]** | Read directly from a file in this run (CSV, manifest, log, prior report) |
| **[C]** | Computed by hand here from [V] inputs; the arithmetic is shown or reproducible |
| **[P]** | A prior or planning assumption, to be re-estimated by a ticket |
| **[H]** | Hypothesis or design, not evidence |
| **[U]** | Outside fact from memory, not verified here |

**Verdict: no edge is identified, and none should be expected from these four factors as a taker.** What the report delivers instead:

1. An exact possession-level variance model, with every factor's effect on game dispersion computed by hand from the KenPom snapshot (§3).
2. A ledger of 18 prior NCAAB studies showing what is already ruled out and the three questions nobody has run (§2).
3. A model, schema and walk-forward design that can answer those three questions on data already on disk (§4–§6).
4. Promotion gates split into a calibration track and an edge track (§7), and 12 tickets (§8).

Two premises in the brief are not true today and change the plan:

- **The 2024–2026 Odds API NCAAB lines are not on disk.** Only Dec 15–26, 2026 is harvested (373 events). The two historical seasons are queued behind NBA, NFL and NHL and may be cut by the Phase 2 credit cap (§1.2).
- **KenPom is one snapshot (2026-12-26, season 2027 only).** It cannot be used in any backtest. Historical features must be rebuilt from our own box scores as of each game date (§1.1).

---

## 1. Bottom line

1. **Tempo is the only factor that moves game dispersion by more than 5%.** Two 10th-percentile-tempo teams give SD −4.3%; two 90th-percentile teams give +5.7% [C]. The market total already moves with tempo, so the open question is whether alt ladders widen with it.
2. **3PA rate moves a team's per-possession scoring SD by ±2.3% between the 10th and 90th percentile** [C]. On the margin that is the full ±2.3% when both teams sit at the extreme; on the total it is about ±1.4%, because only 61% of total variance is possession sampling [C]. Alt spreads are therefore the better home for this factor than alt totals.
3. **Free-throw rate lowers variance.** A 90th-percentile FT-rate offence has per-possession SD 1.0% *below* the median, because a two-shot trip is a low-variance outcome [C]. "Foul-fest means high variance" is wrong at the season-rate level. The late-game fouling tail depends on how close the game is, and three studies found it priced (FBQ-577, FBQ-600, FBQ-633).
4. **Offensive-rebound rate and turnover rate are mean factors only.** Their 10th-to-90th percentile range moves expected scoring by 5.3 and 5.7 points per game but moves SD by under 0.4% [C]. FBQ-601 found the OREB mean effect priced.
5. **The whole structural range is about ±4% of SD for a typical game and −7% to +9% at joint extremes** [C]. A Kalshi taker needs roughly 7% of SD mispricing at any rung to cover fee and half-spread [C]. So a taker edge needs both a joint-extreme pairing and a market that ignores it completely.
6. **The useful output is calibration.** A leg we call 95% in a +5% SD game is really 94.1%; 30 such legs cut parlay EV by 24% [C]. The engine should first ship as a haircut on high-variance games in the lock-alt certification step, never as a boost.
7. **Three tests decide everything and all are cheap:** does realised residual scale rise with the closing total (never run; FBQ-460 listed it as its next step); do book ladders and Kalshi ladders widen with structural variance (needs a few hundred games, not a season); does the fixed-coefficient composite improve the continuous log score (needs about 5,600 games; three complete seasons hold 16,907 lined games). See §5.
8. **Prior studies used a low-power metric.** Brier on synthetic rung grids cannot see a 3–5% change in SD (most driver-group p-values in FBQ-460 were above 0.7). The primary metric here is the continuous negative log-likelihood of the residual, which can (§6.4).
9. **One live lead exists and is weak.** Kalshi's NCAAB alt-spread ladder implied an SD of 12.62 against 11.22 realised in Dec 2026 (FBQ-471) [V]. MR-78 saw the matching +2.75 pp on favourite-side rungs through Dec 13 and −1.0 pp after Dec 16 [V]. Selecting low-variance pairings inside that band is untested (H5, prior about 10–15%).

---

## 1A. Inputs audit

### 1.1 KenPom [V]

Source: `data/_guardian_paid_feeds/kenpom/2026-12-26/` (manifest captured 2026-12-26T17:25:38Z; 6 files, 365 teams each).

| File | Fields used here |
|---|---|
| `summary27.csv` | `Tempo`, `AdjTempo`, `OE`, `AdjOE`, `DE`, `AdjDE`, `AdjEM` |
| `offense27.csv` / `defense27.csv` | `eFGPct`, `TOPct`, `ORPct`, `FTRate` (identical column names in both files; prefix at load) |
| `misc27.csv` | `FG2Pct`, `FG3Pct`, `FTPct`, `FG3Rate`, `OppFG3Rate`, `OppFG2Pct`, `OppFG3Pct` |
| `pointdist27.csv` | `Off_1/2/3`, `Def_1/2/3` (share of points by shot type) |

Quantiles over the 365 teams. Rows marked † are from CLA-010 §6.2; the rest were read in this run with `cut | sort -n` (10% = 37th value, 50% = 183rd, 90% = 329th).

| Metric | min | 10% | 50% | 90% | max |
|---|---:|---:|---:|---:|---:|
| `AdjTempo` † | 61.2 | 65.2 | 68.1 | 72.0 | 77.9 |
| `Tempo` (raw) | 61.7 | 65.6 | 68.7 | 73.1 | 78.1 |
| `FG3Rate` (3PA/FGA, %) † | 26.9 | 33.8 | 40.8 | 47.8 | 54.0 |
| `FG3Pct` † | 23.0 | 28.3 | 33.2 | 37.7 | 42.8 |
| `FG2Pct` † | 39.0 | 45.2 | 51.7 | 58.3 | 68.1 |
| `TOPct` (offence) † | 12.2 | 14.8 | 17.7 | 21.3 | 29.5 |
| `ORPct` (offence) | 19.7 | 25.3 | 31.5 | 38.2 | 44.0 |
| `FTRate` (offence, FTA/FGA %) | 16.6 | 27.2 | 35.3 | 43.7 | 58.9 |
| `FTRate` (defence) | 16.8 | 27.9 | 35.6 | 45.0 | 62.7 |
| `FTPct` | 54.8 | 65.4 | 71.3 | 76.6 | 81.7 |
| `Off_1` (FT share of points, %) | 10.4 | 15.7 | 19.7 | 23.8 | 29.2 |
| `OE` (raw) | 75.3 | 92.8 | 106.8 | 119.7 | 139.2 |

Constraints that bind the design:

| # | Fact | Consequence |
|---|---|---|
| K1 | One snapshot date. No archive, no prior seasons | No KenPom backtest is possible. The snapshot already contains every game played before Dec 26, so scoring it on those games is look-ahead |
| K2 | No games-played, date or conference column (CLA-010 S9) | Sample size and conference come from `data/cbb/schedule_2027.parquet` |
| K3 | Four factors and shot rates are raw season-to-date ratios, not opponent-adjusted | In late December schedules differ widely; matchup terms need our own opponent adjustment (§4.2) |
| K4 | `AdjTempo`, `AdjOE`, `AdjDE` are vendor-adjusted and blended with a preseason prior early in the year [U] | They cannot be reproduced exactly from box scores; treat them as a second opinion, forward only |
| K5 | A snapshot is usable only for games that tip after its `captured_at_utc` | Enforced by a hard assertion in the loader (§6.3 L5) |

### 1.2 Odds API historical, NCAAB [V]

Sources: `data/odds_api_historical/manifest.json` (12:41 PT), `research/odds_api_backfill/harvest.log` (last line 13:19 PT), `harvest_historical_odds.py`, directory listings.

| Item | State on 2026-12-26 13:45 PT |
|---|---|
| Phase 1 (Dec 15–26, 2026) | 373 events; 165 featured snapshot files; 373 close event files, 125,054 rows (about 335 per event [C]) |
| Phase 1 close markets | `alternate_spreads`, `alternate_totals`, `player_points`, `player_rebounds`, `player_assists` (`harvest_historical_odds.py:67`) |
| Phase 2 windows planned | 2024-11-01..2025-04-10, 2025-11-01..2026-04-10, 2026-11-01..2026-12-14 (`:49`) |
| Phase 2 NCAAB progress | **Not started.** Harvester is on NBA 2025-26; order is NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| Phase 2 NCAAB content | Featured snapshots (`h2h, spreads, totals`, regions `us,eu`, so Pinnacle is included) plus `close_alts` (`alternate_spreads, alternate_totals`, region `us` only) |
| Cap risk | CLA-008 §6 projects the 1.0M Phase 2 cap is reached about 270K credits into a 617K NCAAB requirement |

Consequences:

- Alt ladders will carry US books only (no Pinnacle on any rung, CLA-008 S2). The sharp anchor exists only on main lines.
- There is no T-60 snapshot for NCAAB in Phase 2 (CLA-008 S6). The historical panel supports a calibration test against the close, not a tradable entry-time test.
- "Close" is the last 5-minute snapshot 1–6 minutes before scheduled tip; rows with `snapshot_ts >= commence_time` are in-play and must be dropped (CLA-008 S7–S9).
- If the cap truncates NCAAB, the cut is by date, which is acceptable. A season enters evaluation only if its harvested date range is contiguous and at least 90% of our final lined games inside that range match an event (§7 G0).

### 1.3 Data already on disk that the tests can use [V]

| Dataset | Content | Use |
|---|---|---|
| `data/cbb/games.parquet`, `team_box_*.parquet` | Final scores, estimated possessions `FGA − OREB + TO + 0.475·FTA` (`research/cbb/prepare.py:87`), box scores 2023–2027 | As-of style features; outcomes |
| `data/cbb/closing_lines.parquet` | One provider close per game; lined finals 5,443 / 5,761 / 5,703 / 2,233 for 2023-24 to 2026-27 (FBQ-498): 16,907 in the three complete seasons, 19,140 with 2026-27 to date [C] | Market anchor for §5 tests T1 and T3 |
| Dec 2026 `quote_time_log` + `results.jsonl` | Kalshi NCAAB spread and total rungs: 12,040 settled legs, 642 games, 17 ET dates, 10,711 alt (FBQ-531) | Kalshi ladder slope test T2b; burned for edge claims (§6.1) |
| `research/ncaab/capture/` | Paper pre-tip ask capture for the served model | Forward fold F4 |

The served model `cbb_efficiency_v1` loses to the close by 0.0166–0.0214 Brier on spreads and 0.0083–0.0119 on totals over 11,476 paired games (`research/cbb/REPORT.md`) [V]. Its residual SD is constant within a season stage, so a per-game SD multiplier is a clean add-on.

---

## 2. Prior evidence

### 2.1 Ledger [V]

Eighteen studies touch these factors. None found an edge. FBQ-094 and FBQ-466 produced fixes, and FBQ-499 never finished.

| Study | What it tested | Result |
|---|---|---|
| FBQ-460 | Student-t scale and df by driver group (TEMPO, THREE, FOUL_FT, others) vs constant-scale close; 1,314 tests | 0 BH-significant. Group ΔBrier between −0.00004 and +0.00010, p 0.16–1.0 |
| FBQ-531 | Equal-weight volatility index (tempo mismatch, 3PA variance, foul variance, close-spread foul rate) → `ln σ` | Fitted slope on `ln σ`: −0.007 (total), +0.002 (spread). Passed F2 only. Kalshi taker ROI −7.3% and −5.9% |
| FBQ-677 | Possessions × PPP convolution with foul-jump and OT mixture, totals | Platt slope of the structural mean against the close +0.0082. Structural taker ROI −11.6% |
| FBQ-577 / 600 / 633 | End-game intentional-foul regime; FT% gap in close spreads; margin/total parity with foul mixture | All NO EDGE. Best ΔBrier −0.00015 in one fold |
| FBQ-601 | OREB/DREB mismatch → alt-spread YES 35–70c | NO EDGE, 0 Holm of 384 |
| FBQ-484 | OT mixture + skew-t, totals and spreads | NO EDGE; Kalshi ROI −7.6% / −5.6% |
| FBQ-498 | Far-tail 5–35c total rungs | NO EDGE; far-over YES ROI −23.8% [−37.5, −9.3] |
| FBQ-471 | Non-conference vs conference variance | NO EDGE as a trade. Spread log-variance ratio early non-conference vs conference **+0.106 and +0.140** (q = 0.033 in 2025-26); totals no difference |
| FBQ-466 | Same-night residual correlation | NCAAB ρ ≈ 0.004 (total), 0.002 (spread) in both historical folds; Dec 2026 spread 0.040 [0.011, 0.077]. Games are close to independent |
| FBQ-694 | Home-whistle and conference bias | NO EDGE, 0 of 133 |
| `cbb_alt_coeffs` | Coaching pace, foul tendency, 3-point matchup vs DK close | Pace slope +0.35 vs our own model; nothing beats the close |
| Nightly 2026-12-02 | Adjusted tempo mismatch on Kalshi totals | Inconclusive, 64 games |
| MR-78 | Alt-spread YES at ask 0.75–0.90 | Pooled +2.75 pp, ROI +1.46% [−3.18, +6.35]; Dec 16+ holdout −1.00 pp |
| MR-79 | Early vs near-tip entry | Early is worse in every cell; NCAAB −9.47% |
| FBQ-094 | Same-game tempo leak in `fs_ncaab_features` | Leak confirmed: replacing `f_tempo` with a pregame tempo removed 295% of the apparent gain |
| FBQ-499 | This brief's direct predecessor (tempo × 3PAr × FTr on alt totals) | **Never completed.** Script exists; log and work directory are empty |

### 2.2 Level facts the model must reproduce [V][C]

| Quantity | Value | Source |
|---|---|---|
| Residual about the close, total | Student-t scale 14.52, df 7.52 → SD 16.95 | FBQ-531 final fit (reported `n_train` 19,140); SD = scale·√(ν/(ν−2)) |
| Residual about the close, margin | scale 9.97, df 7.54 → SD 11.63 | same |
| Overtime rate | 5.77% observed; fitted 5.3–5.5% | FBQ-531, FBQ-677 |
| OT extra points | mean 17.45, SD 6.40 | FBQ-677 final fit |
| Kalshi implied SD vs realised, Dec 2026, totals | 17.42 vs 16.76 (ratio 0.962) | FBQ-471 §5.2, 627 games |
| Kalshi implied SD vs realised, spreads | 12.62 vs 11.22 (ratio 0.889) | same |

FBQ-677 quotes a ratio of 0.827 for totals, comparing a logit-implied SD (16.04) with an unconditional realised SD (19.39). FBQ-498 and FBQ-471 compare against the residual about the closing line and get 0.96–0.97. The residual comparison is the right one. Kalshi total ladders were about 4% wider than realised dispersion; spread ladders about 12% wider.

### 2.3 What has not been tested

| Gap | Why it matters |
|---|---|
| `ln σ` against the **level** of the closing total or expected possessions | FBQ-460 and FBQ-531 used tempo mismatch and volatility, and diluted the level in a composite. FBQ-460 names this as its next hypothesis |
| Whether **market ladders** widen with tempo and shot mix | All historical folds used synthetic rungs around the close with one fitted scale. No study had real historical alt prices; the Odds API ladders supply them |
| A **fixed-coefficient** structural term | Every study estimated free coefficients on effects of 1–3% of SD, which need 25,000–80,000 games each (§3.6). Estimating them guarantees noise |
| A **continuous** scoring rule | Rung-grid Brier has almost no power against a scale change |

---

## 3. Structural variance model

### 3.1 Possession outcome model

A possession ends in one of four ways: a made three, a made two, a trip to the line, or no points. Inputs for team A's offence against team B's defence, all as fractions:

| Symbol | Meaning | Median used below |
|---|---|---:|
| `τ` | Turnovers per possession (`TOPct`) | 0.177 |
| `ρ` | Offensive-rebound share of missed shots (`ORPct`) | 0.315 |
| `f3` | 3PA / FGA (`FG3Rate`) | 0.408 |
| `p3`, `p2` | 3P% and 2P% | 0.332, 0.517 |
| `F` | FTA / FGA (`FTRate`) | 0.353 |
| `π` | FT% | 0.713 |

The possession formula used by `research/cbb/prepare.py` and by KenPom fixes FGA per possession:

```
FG%   = f3·p3 + (1 − f3)·p2
x     = (1 − τ) / (1 − ρ·(1 − FG%) + 0.475·F)          # FGA per possession
m3    = x·f3·p3                                        # made threes per possession
m2    = x·(1 − f3)·p2                                  # made twos per possession
g     = x·F / 2                                        # two-shot trips per possession
μ_p   = 3·m3 + 2·m2 + 2π·g                             # points per possession
E2    = 9·m3 + 4·m2 + 2π(1 + π)·g                      # second moment
v_p   = E2 − μ_p²                                      # variance of points per possession
```

`2π·g` and `2π(1+π)·g` are the mean and second moment of a Binomial(2, π) trip. Simplifications: every trip is two independent shots (and-ones, one-and-ones, three-shot fouls and technicals are ignored); a possession scores at most once; rebounds of missed free throws are ignored. The mean is exact given the possession formula. The variance is slightly understated. Ticket C25-07 measures the bias against empirical per-possession variance.

At the medians [C]: `FG% = 0.44152`, `x = 0.829843`, `m3 = 0.112407`, `m2 = 0.253985`, `g = 0.146467`, **`μ_p = 1.054053`**, `E2 = 2.385384`, **`v_p = 1.274356`** (SD 1.129). The implied 105.4 points per 100 possessions sits beside the snapshot's median raw `OE` of 106.8.

### 3.2 From possessions to the game

With `N` possessions per team, sampling noise alone gives each team a score variance of `N·v_p`:

```
N = 68.7:  team variance 87.5 (SD 9.36);  margin or total under independence: variance 175.1 (SD 13.23)   [C]
```

Observed residuals about the close (§2.2) are `Var_T = 287.2` and `Var_M = 135.3` [C]. Two identities follow:

```
per-team residual variance  = (Var_T + Var_M)/4 = 105.6   (SD 10.28)
cross-team covariance       = (Var_T − Var_M)/4 = 38.0    (correlation 0.36)
κ_M = Var_M / [N(v_A + v_B)] = 135.3 / 175.1 = 0.77
π_T = N(v_A + v_B) / Var_T   = 175.1 / 287.2 = 0.61
```

- **Margin is under-dispersed relative to independent possessions (κ_M = 0.77).** The observed figure also contains the market's own error, so the true compression is stronger. The usual explanation is game state: leaders slow down and empty the bench, trailers foul and press [U]. The model does not need the cause, only that κ_M is roughly constant across games, which C25-04 checks.
- **Total is over-dispersed (ratio 1.64).** The extra 112 points² is shared between the teams: possession-count variance, overtime, whistle and end-game fouling. Overtime alone accounts for about 18 points² at a 5.5% rate (`p(1−p)·17.45² + p·6.40²`) [C]. It ranges from about 7 at a 2% OT rate to 26 at 8% [C], so game closeness moves total SD by about 3% end to end (±1.6%). That is the size of the shot-mix effect and about a third of the tempo range.

### 3.3 Sensitivities [C]

One team's offence moved to its 10th or 90th percentile with everything else at the median. `Δμ` is points per game at 68.7 possessions.

| Factor (10% / 90%) | `μ_p` | `v_p` | Per-possession SD vs median | `Δμ` per game |
|---|---|---|---|---|
| Median | 1.0541 | 1.2744 | — | — |
| 3PA rate 0.338 / 0.478 | 1.0519 / 1.0562 | 1.2158 / 1.3334 | **−2.3% / +2.3%** | −0.1 / +0.1 |
| FT rate 0.272 / 0.437 | 1.0467 / 1.0611 | 1.3006 / 1.2491 | **+1.0% / −1.0%** | −0.5 / +0.5 |
| OREB rate 0.253 / 0.382 | 1.0185 / 1.0954 | 1.2676 / 1.2791 | −0.3% / +0.2% | **−2.4 / +2.8** |
| Turnover rate 0.213 / 0.148 | 1.0079 / 1.0912 | 1.2651 / 1.2787 | −0.4% / +0.2% | **−3.2 / +2.6** |
| Tempo, both teams 65.2 / 72.0 (`N` = 62.4 / 76.1) | — | — | **−4.3% / +5.7%** on game SD | priced through the total |

Readings:

- **3PA rate is a pure variance lever.** At median accuracy a three (0.996 points per attempt) and a two (1.034) are worth almost the same, so the mean barely moves while the variance moves 4.6% each way.
- **FT rate reduces variance** and adds about half a point of mean.
- **OREB and turnovers are mean levers** worth 5–6 points per game across the 10–90 range, with no variance content. They belong in the mean model, where the close already has them.

### 3.4 The SD multiplier `k`

```
ln k_tempo = 0.5·ln(N̂ / N̄)
v_shot     = ln[ (v_AB + v_BA) / (2·v̄) ]            # v_AB: A's offence against B's defence, from §3.1
ln k_M     = ln k_tempo + 0.5·v_shot                # margin
ln k_T     = β_T·ln(N̂ / N̄) + 0.5·π_T·v_shot         # total; π_T = 0.61, β_T estimated with prior 0.5
```

Joint range [C]: fast, three-heavy, low-foul pairing `1.057 × 1.023 × 1.010 = 1.092`; slow, two-heavy, high-foul pairing `0.957 × 0.977 × 0.990 = 0.926`. Across all games the SD of `ln k_M` is about 0.031 (tempo 0.027, shot mix 0.013, FT rate 0.007, combined in quadrature) [C][P], so the 10–90 range of `k` is about ±4%.

Illustration from the snapshot [V][C]: Abilene Christian (`AdjTempo` 67.99, `FG3Rate` 44.0%) against Air Force (`AdjTempo` 76.50, `OppFG3Rate` 47.8%).

```
N̂ = 67.9928 × 76.4982 / 68.1 = 76.38                      ln k_tempo = 0.5·ln(1.1216) = +0.0574
logit f3 = logit(0.4401) + logit(0.4776) − logit(0.408) = +0.0420   →  f3 = 0.5105
v_AB at f3 = 0.5105, other inputs at median = 1.3609;  v_shot = ln[(1.3609 + 1.2744)/(2 × 1.2744)] = +0.0334
ln k_M = 0.0574 + 0.0167 = 0.0741   →   k_M = 1.077
```

A margin rung the unadjusted model calls 95% is 93.7% in that game (`Φ(1.645/1.077)`).

### 3.5 What `k` is worth at a rung [C]

For a rung at standardised distance `z` from the centre, `Δp ≈ φ(z)·(Δμ/σ − z·Δ ln σ)`. Probability change for the favoured side when SD is lower by the stated amount (the sign reverses when SD is higher):

| Rung price | `z` | `z·φ(z)` | 2.3% SD | 5% SD | 10% SD | Kalshi fee + half-spread | SD gap needed to break even |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 70c | 0.52 | 0.182 | 0.4 pp | 0.9 pp | 1.8 pp | 2.4 pp | 13% |
| 80c | 0.84 | 0.236 | 0.5 pp | 1.2 pp | 2.4 pp | 2.0 pp | 8.6% |
| 85c | 1.04 | 0.242 | 0.6 pp | 1.2 pp | 2.4 pp | 1.8 pp | 7.4% |
| 90c | 1.28 | 0.225 | 0.5 pp | 1.1 pp | 2.3 pp | 1.5 pp | 6.8% |
| 95c | 1.64 | 0.170 | 0.4 pp | 0.8 pp | 1.7 pp | 1.2 pp | 7.3% |
| 97c | 1.88 | 0.128 | 0.3 pp | 0.6 pp | 1.3 pp | 1.1 pp | 8.6% |

Cost is the taker fee `0.07·P·(1−P)` per contract plus 0.9c half-spread (near-tip spread 1.8c, MR-79) [V][C]. No single factor reaches break-even. The joint extremes (7–9%) just reach it, and only if the market's ladder ignores them entirely.

The same arithmetic applied to our own claims gives the calibration cost of ignoring `k` (`p_true = Φ(z_claim / k)`):

| Claimed p | k = 0.95 | k = 1.05 | k = 1.10 |
|---:|---:|---:|---:|
| 0.85 | 0.862 | 0.838 | 0.827 |
| 0.90 | 0.911 | 0.889 | 0.878 |
| 0.95 | 0.958 | 0.941 | 0.933 |
| 0.97 | 0.976 | 0.963 | 0.956 |
| 0.99 | 0.993 | 0.987 | 0.983 |

Thirty legs claimed at 0.95 in k = 1.05 games hit at 0.941 each: `(0.9414/0.95)^30 = 0.76`, a 24% cut in ticket EV [C]. Under Student-t tails the far-rung haircut is larger than this normal approximation.

### 3.6 Which coefficients can be estimated [C]

For a location-scale model, a standardised feature that moves `ln σ` by `b` per feature SD needs `n ≈ 3.92/b²` games for 80% power (×1.375 under Student-t with ν = 8; CLA-010 §7).

| Term | `b` | Games needed (t) | Decision |
|---|---:|---:|---|
| Tempo level, `0.5·ln N̂` | 0.027 | 7,200 | Estimate `β`; 16,907 lined games in three complete seasons |
| Shot mix on margin, `0.5·v_shot` | 0.013 | 33,000 | Fix at 0.5 |
| FT-rate share of `v_shot` | 0.007 | 110,000 | Fixed inside `v_shot` |
| OREB, turnover | < 0.002 | — | Variance term dropped; mean only |
| Composite `ln k_M` (coefficient 1 vs 0) | 0.031 | 5,600 | Testable in each historical season |

Only one new coefficient is estimated. Everything else enters at its arithmetic value, and the test is whether the composite as a whole improves the log score.

---

## 4. Feature and data specification

### 4.1 Table `ncaab_team_style_asof`

One row per team and date; built only from games that were final on a strictly earlier ET date.

| Column | Type | Definition |
|---|---|---|
| `season` | int | Ending year (2027 = 2026–27), matching `data/cbb` |
| `team_id` | int | ESPN team id (KenPom names map 365/365, CLA-010 §2) |
| `asof_date` | date | ET date; features cover games with `start_et_date < asof_date` |
| `n_games` | int | D1 games in the window |
| `tempo_raw`, `tempo_adj` | double | Possessions per 40 minutes; `tempo_adj` from the served model's ridge tempo rating |
| `r_3par_off`, `r_3par_def` | double | Σ3PA / ΣFGA, own and allowed |
| `r_ftr_off`, `r_ftr_def` | double | ΣFTA / ΣFGA |
| `r_orb_off`, `r_orb_def` | double | ΣOREB / (ΣOREB + Σopp DREB), own and allowed |
| `r_tov_off`, `r_tov_def` | double | ΣTO / Σpossessions |
| `p2_off`, `p2_def`, `p3_off`, `p3_def`, `ft_pct` | double | Shooting percentages |
| `*_post` | double | Shrunk posterior of each rate (§4.2) |
| `*_adj` | double | Opponent-adjusted posterior (§4.2) |
| `max_source_start_utc` | timestamp | Latest tip time among contributing games (leak test L1) |
| `build_sha` | string | Hash of the builder code and input file list |

Rates are ratios of sums, as KenPom computes them, not means of game ratios. Box-score column names other than the four read at `prepare.py:85` follow hoopR naming [U]; C25-02 verifies them before use.

### 4.2 Shrinkage and opponent adjustment

```
post = (n·raw + k·prior) / (n + k)
prior = league mean + r·(last season's team value − league mean)       # r = retention; unknown team → league mean
```

| Rate | `k` in games [P] | Note |
|---|---:|---|
| Tempo | 6 | Served model uses prior weight 2.0 and retention 0.65 [V] |
| 3PA rate, own | 5 | Offence controls it; stabilises fastest (CLA-010 §4.2) |
| 3PA rate allowed | 12 | |
| FT rate, OREB rate, turnover rate | 10 | Both sides contribute |
| 2P% | 15 | |
| 3P% own / allowed | 35 / 60 | Allowed 3P% is mostly noise (CLA-010) |
| FT% | 12 | |

C25-02 re-estimates each `k` from split-half reliability on odd and even games (`k = n·(1 − r)/r`), using seasons before the test season only.

Opponent adjustment uses the same daily ridge the served model already runs for efficiency: `logit(rate_g) = league + o_team + d_opp + h·home`, fit on earlier days with prior weight `k`. `*_adj` is the fitted `o` or `d` mapped back to a rate.

### 4.3 Table `ncaab_matchup_features`

One row per game and decision time.

| Column | Definition |
|---|---|
| `game_id`, `season`, `start_utc`, `et_date`, `neutral`, `conf_game`, `nonconf_early` | From `games.parquet` and schedule |
| `decision_ts` | Time the features and anchor line are frozen (forward: T-30; history: the close snapshot) |
| `n_hat` | `tempo_adj_A · tempo_adj_B / league_tempo` [U: multiplicative form] |
| `f3_AB`, `ftr_AB`, `orb_AB`, `tov_AB`, `p2_AB`, `p3_AB` | `logit(r_AB) = logit(o_A) + logit(d_B) − logit(league)`; and the `_BA` mirror |
| `mu_p_AB`, `v_p_AB`, `mu_p_BA`, `v_p_BA` | §3.1 |
| `v_shot`, `ln_k_tempo`, `ln_k_M`, `ln_k_T` | §3.4 |
| `p_ot` | `logistic(a0 + a1·|anchor_spread|)`; fitted on training seasons (FBQ-677 form) |
| `u_param` | `k_r / (min(n_games_A, n_games_B) + k_r)`, `k_r = 8` [P]; early-season uncertainty |
| `anchor_total`, `anchor_spread`, `anchor_source`, `anchor_ts` | Market line at `decision_ts`; `anchor_ts < start_utc` asserted |
| `m_total_gap`, `m_margin_gap` | `n_hat·(mu_p_AB ± mu_p_BA) − anchor` (mean channel; prior coefficient 0) |
| `kp_snapshot_date`, `kp_*` | KenPom values, null unless `captured_at_utc < decision_ts` |

### 4.4 Table `ncaab_alt_ladder` (from Odds API `close_alts`)

| Column | Definition |
|---|---|
| `event_id`, `game_id`, `match_score` | Odds API event joined to our game by normalised names and ET date |
| `snapshot_ts`, `commence_time`, `bookmaker`, `market`, `point`, `side`, `price_american` | Raw; rows with `snapshot_ts >= commence_time` dropped |
| `p_devig` | Two-sided multiplicative de-vig at the same `point` and book; null if one side is missing |
| `sigma_imp_book` | Per (game, book, market): Student-t scale fitted to `p_devig` across rungs with ν fixed at the training-fold value; requires ≥ 4 two-sided rungs spanning both sides of the centre |
| `sigma_imp` | Median across books; `n_books` recorded |

### 4.5 Table `ncaab_variance_preds` (model output, one row per game and market)

`game_id, market, decision_ts, model_version, anchor, delta_mu, sigma_scale, nu, p_ot, ln_k, fold, prereg_sha` plus `resid` and `nll` once graded. Rung probabilities are derived from these on demand, so every rung of a game comes from one distribution.

---

## 5. The three deciding tests

| ID | Question | Data | Size | Outcome that ends the edge hunt |
|---|---|---|---|---|
| **T1** | Does realised residual scale rise with the closing total, and with tempo beyond the total? | `closing_lines` + `games`, 2023-24 to 2025-26 | 16,907 games | `β_L` interval includes 0 for both markets in both folds → archive the variance engine |
| **T2a** | Do book ladders widen with `ln k`? | Odds API close ladders, Dec 15–26 now, seasons later | 373 events now | Slope within ±0.25 of the T3 realised slope → books price it |
| **T2b** | Do Kalshi ladders widen with `ln k`? | Dec 2026 quote panel, implied SD per game as in FBQ-471 §5.2 | 627 games | Same rule → Kalshi prices it; calibration use only |
| **T3** | Does the fixed-coefficient composite improve the continuous log score against a total-scaled baseline? | Same as T1, with as-of features | 5,700 per test season | Pooled ΔNLL interval includes 0 → keep tempo scaling only |

T2 is far cheaper than it looks. An implied SD is a price, not an outcome, so its noise per game is about 0.04 in logs [P]. With `SD(ln k) = 0.031` the slope's standard error is `0.04/(0.031·√n)`: 0.067 at n = 373 and 0.052 at n = 627 [C]. That separates a slope of 1 (priced) from 0 (ignored) at more than ten standard errors.

Decision tree:

- T1 fails → stop. Log the null.
- T1 passes, T2 slopes ≈ realised slope → the market prices structural variance. Ship `k` as a calibration haircut for our own model (§7 track A). No trade.
- T1 passes, a T2 slope is well below the realised slope → a wedge exists at that venue in `k`-extreme games. Pre-register H5 and run the forward fold F4.

---

## 6. Model and out-of-sample design

### 6.1 Model

```
T_g = L_T + δ_T + s_T·ε_T ,   ε_T ~ Student-t(ν_T), then OT mixture with probability p_ot
M_g = L_M + δ_M + s_M·ε_M ,   ε_M ~ Student-t(ν_M)

ln s_T = α_T + β_L,T·ln(L_T / L̄_T) + β_T·tempo_resid + 0.305·v_shot + γ_T'·state
ln s_M = α_M + β_L,M·ln(L_T / L̄_T) + β_M·tempo_resid + 0.5·v_shot   + γ_M'·state

tempo_resid = ln(n_hat) − E[ ln(n_hat) | ln L_T ]        # fitted on the training fold
state       = ( |L_M|/10 , nonconf_early , u_param , neutral )
δ_T, δ_M    = c·m_total_gap, c·m_margin_gap ;  c = 0 in the primary model
```

`0.305 = 0.5·π_T`. Rung probability: `P(T > ℓ) = 1 − F_T((ℓ − L_T − δ_T)/s_T)`; Kalshi rungs sit on half-points, so there is no push. An integer book line is graded with pushes excluded.

Baselines, in order. A model is credited only against the strongest baseline available on that data.

| Baseline | Definition |
|---|---|
| B0 | Constant-scale Student-t at the close (the `B1_market_close` of the FBQ studies) |
| B1 | B0 plus `β_L·ln(L_T/L̄_T)` and the `state` terms. Uses market inputs only |
| B2 | De-vigged book ladder at the rung (`ncaab_alt_ladder`) |
| B3 | Kalshi mid at T-30 for scoring; Kalshi ask plus exact fee for ROI |
| S | B1 plus `β·tempo_resid` and the fixed `v_shot` term |

Tempo and the closing total are strongly correlated, so tempo must be tested as `tempo_resid` on top of B1. Testing it against B0 would credit the feed with information the total already carries.

### 6.2 Folds

| Fold | Train | Test | Lined games | Status |
|---|---|---|---:|---|
| F0 | 2022-23 warm-up for ratings and priors | — | — | Never scored |
| F1 | 2023-24 | 2024-25 | 5,761 | Outcome-based tests T1, T3; ladder tests when harvested |
| F2 | 2023-24 + 2024-25 | 2025-26 | 5,703 | Same |
| F3 | through 2025-26 | 2026-11-01 to 2026-12-26 | 2,233 | **Burned.** At least 15 studies have scored the Dec 3–23 Kalshi panel. Diagnostic only; T2b is allowed because it compares prices with features, not with outcomes |
| F4 | through 2026-12-26 | 2026-12-27 onward | about 3,470 remaining [C] | Sealed. PREREG hash committed before the first scored game |

Within every fold, features for a game use only games final on an earlier ET date. Shrinkage constants, `E[ln n_hat | ln L_T]`, league means, ν and all coefficients are fitted on the training seasons and frozen. Nov 28–29, 2026 stays excluded, following the CoS-064 guardrail.

### 6.3 Leak tests (all must pass before any score is read)

| ID | Test | Pass rule |
|---|---|---|
| L1 | `max_source_start_utc < asof_date 00:00 ET` on every style row | 0 violations |
| L2 | Rebuild features for 500 random (team, date) pairs from a copy of the box scores truncated at that date | Bitwise equal |
| L3 | No same-game statistic in any feature (the FBQ-094 fault): regress each feature on the same game's actual possessions, 3PA rate and FTA after controlling for the as-of value | Partial R² < 0.001 |
| L4 | `anchor_ts < start_utc`, and every Odds API row has `snapshot_ts < commence_time` | 0 violations |
| L5 | KenPom values present only when `captured_at_utc < decision_ts` | 0 violations; the 2026-12-26 snapshot contributes to no game before 17:25:38Z that day |
| L6 | Placebo: shift each team's feature history forward by one season | Coefficients collapse to within noise of 0 |
| L7 | Train/test `game_id` overlap | 0 |

### 6.4 Metrics and inference

- **Primary:** mean negative log-likelihood of the residual (`T − L_T`, `M − L_M`) under the predicted distribution, model minus baseline. A scale error of `δ` in logs costs about `δ²` nats per game, so the expected gain from a correct `k` is about 0.001 nats per game [C]. That is detectable with about 5,600 games.
- **Secondary:** CRPS; reliability of rung probabilities by `k` tercile and price band; PIT histogram by `k` tercile.
- **Not used as a gate:** Brier on synthetic rung grids.
- **Intervals:** bootstrap clustered by ET date, 2,000 draws; reported again clustered by game for ladder rows. FBQ-466 measured same-night residual correlation near zero for NCAAB, so date clustering is conservative.
- **Multiplicity:** two primary endpoints (margin, total) for T3 with Holm. T1 and T2 slopes are estimation targets with intervals. Anything else is exploratory and labelled so.

### 6.5 Forward fold F4 and its power

| Target | Requirement | When [C] |
|---|---|---|
| T3 composite, forward | 3,470 games gives about 60% power for coefficient 1 vs 0 | End of season. The historical folds carry the claim; F4 confirms sign |
| CLA-010 composite test (`b = 0.05`) | 1,570 lined games and 20 ET dates | About early February 2027 |
| H5 taker ROI, low-`k` tercile, 75–92c | One rung per game: 1,150 games detect ≥ 3.0 pp net. Three rungs per game (design effect 2.2): ≥ 2.5 pp | Cannot confirm an effect near the structural size (about 1 pp) in one season |

ROI gates on a 1 pp effect need several seasons. The log-score and reliability gates do not, so promotion decisions this season should rest on them.

### 6.6 Hypotheses registered here [H]

| ID | Statement | Prior |
|---|---|---:|
| H1 | `β_L > 0`: residual scale rises with the closing total (totals; margin) | 85%; 60% |
| H2 | `β > 0` on `tempo_resid` given the total | 40% |
| H3 | Model S beats B1 on NLL in F1 and F2 | 35% |
| H4 | A market ladder's slope on `ln k` is at least 0.5 below the realised slope (books; Kalshi) | 10%; 25% |
| H5 | Kalshi alt-spread favourite-side rungs at 75–92c in the lowest `k` tercile return positive net ROI at T-30 | 10–15% |
| H6 | Applying `k ≥ 1` as a haircut improves reliability of our 85%+ legs in the top `k` tercile | 60% |

---

## 7. Promotion gates

Two tracks. Track A makes our own probabilities more honest and can ship early because it only removes legs. Track B claims money against a market and needs the full chain.

| Gate | Requirement | Track |
|---|---|---|
| **G0 Data** | L1–L7 pass. Odds API event match ≥ 95% (never loosen the join). Outcome agreement with final scores ≥ 99.5%. Each season's harvested range contiguous with ≥ 90% of lined finals matched. KenPom fidelity: Spearman ≥ 0.97 between our as-of raw rates and the snapshot on its capture date, for 3PA rate, FT rate, OREB rate, turnover rate and raw tempo | A, B |
| **G1 Structure** | T1: `β_L` date-clustered 95% interval above 0 in F1 and F2 for at least one market. T3: pooled F1+F2 ΔNLL (S − B1) interval below 0 and point-negative in each fold. Blind recompute matches | A, B |
| **G2 Reliability** | On F1+F2, in the top `k` tercile, haircut probabilities have lower ECE than unadjusted for the 85%+ buckets, and every certified bucket meets the Blueprint rule (Wilson lower bound ≥ claimed − 2 pp) with ≥ 300 legs in that tercile | A |
| **A-ship** | After G0–G2: `k` may enter ticket builders in shadow as a **haircut or veto only** (`k > 1`). Boosts (`k < 1`) wait for G4 | A |
| **G3 Market** | A T2 slope at a venue is below the realised slope by ≥ 0.5 with intervals that do not overlap, and Model S has lower log loss than B2 or B3 on real-priced rungs with the interval below 0 | B |
| **G4 Forward** | Sealed F4 under a PREREG committed before the first scored game: ≥ 1,570 lined games and ≥ 20 ET dates; primary endpoints as registered; Holm | B |
| **G5 Execution** | Real Kalshi asks at T-30, spread ≤ 5c, exact ceil fee: net ROI interval above 0 under both game and date clustering, ≥ 15 ET dates, mean CLV ≥ 0. Maker claims need ≥ 20 shadow dates with fill-conditional adverse selection priced | B |
| **G6 Stakes** | Blueprint Layer 6: paper → minimum stake → fractional Kelly, each step on N graded bets, interval-positive ROI and positive CLV | B |

Kill rules, each logged to `NEGATIVE_RESULTS.md` when triggered:

- T1 null on both markets in both folds → archive the engine.
- T2 slopes within ±0.25 of the realised slope at books and at Kalshi → close track B; keep track A.
- Any leak test fails after a result has been read → the result is void and the fold is burned.
- F4 primary endpoint point-estimate has the wrong sign at 1,570 games → stop track B for the season.

---

## 8. Tickets

Sizes: S under half a day, M about a day, L several days.

| P | ID | Owner | Size | Deliverable | Acceptance | Stop rule |
|---|---|---|---|---|---|---|
| P0 | C25-01 | Ops | S | Add the Bash allow-list (`Bash(python3 *)` etc.) to `run_claude_parallel.py`, as `run_claude_architect.py:201-206` has | A parallel worker runs a DuckDB query | — |
| P0 | C25-02 | Freebuff | M | `ncaab_team_style_asof.parquet` (§4.1–4.2), 2023–2027, with split-half `k` estimates | L1, L2, L3, L6 pass; column names verified against `team_box_*.parquet`; row counts per season reported | Any leak test fails → fix before anything downstream |
| P0 | C25-03 | Freebuff | S | KenPom fidelity report on the 2026-12-26 snapshot | Spearman and max absolute difference per rate. Golden rows: Abilene Christian `FG3Rate` 44.014, `FTRate` 40.845, `ORPct` 29.532, `TOPct` 16.799, `Tempo` 67.951; Air Force `FG3Rate` 41.477, `FTRate` 51.007, `ORPct` 35.654, `Tempo` 76.253 [V] | Spearman < 0.97 → find the filter difference (D1-only games, possession formula) before use |
| P0 | C25-04 | Freebuff | M | **T1.** Student-t location-scale MLE of B0 and B1 on `closing_lines` + `games`; `β_L`, state coefficients, κ_M and π_T by season and by tempo tercile | Coefficients with date-clustered intervals per fold; NLL difference B1 − B0; PREREG hash precedes the run | Kill rule 1 |
| P0 | C25-05 | Guardian | S | Daily KenPom capture kept as dated directories; loader asserts `captured_at_utc < decision_ts` (L5) | Seven consecutive daily snapshots; assertion unit test | — |
| P1 | C25-06 | Freebuff | M | **T2b.** Per-game Kalshi implied SD (FBQ-471 §5.2 method) regressed on `ln k_M`, `ln k_T` and `ln L_T` | Slopes with intervals for spread and total; implied SD from mids and from ask-side prices separately, because mids carry longshot bias in the tails | Slope within ±0.25 of realised → track B closed at Kalshi |
| P1 | C25-07 | OpenCode | M | `fusion/ncaab_variance.py`: pure functions for §3.1 and §3.4. No I/O, no production imports | Golden test at medians: `x` 0.829843, `μ_p` 1.054053, `E2` 2.385384, `v_p` 1.274356 to 1e-5. Table §3.3 to 1e-3. Empirical per-possession variance from play-by-play where available, with the model's bias reported | — |
| P1 | C25-08 | Freebuff | L | **T3.** Model S against B1 on F1 and F2 with as-of features | §6.4 primary endpoints; reliability by `k` tercile; PIT plots; frozen evaluator and blind recompute | Kill rule on T3 → drop `v_shot`, keep tempo scaling if T1 passed |
| P1 | C25-09 | Freebuff | M | **T2a.** `ncaab_alt_ladder` from Phase 1 (373 events), then per-book implied SD regressed on `ln k` | Event match ≥ 95%; slopes by book; count of two-sided rungs by price band | Match < 95% → build the alias table; never loosen the join |
| P1 | C25-10 | Owner decision | S | Protect the NCAAB Phase 2 harvest from the 1.0M cap | Decide before the harvester reaches NCAAB: raise the cap, or pull NCAAB `close_alts` plus the close-role snapshot only | — |
| P2 | C25-11 | Freebuff | M | F4 PREREG and forward logger for H5 and H6: T-30 anchor, `k`, rung asks, outcomes | PREREG committed before the first scored game; daily row counts; no scoring before the registered N | Kill rule on F4 sign |
| P2 | C25-12 | OpenCode | S | Shadow sidecar `ncaab_sigma_multiplier.json` per slate (`game_id, k_M, k_T, tercile, inputs_asof, model_version`) for ticket builders to read in shadow | Schema test; builders log what a `k > 1` veto would have removed. No live wiring until A-ship | — |

Run order: C25-01 → C25-02 and C25-04 in parallel → C25-03, C25-06, C25-09 → C25-08 → C25-11. T1 and T2b need nothing that is not already on disk.

---

## 9. Limits of this report

- **Nothing was executed.** All [C] figures are hand arithmetic on medians and quantiles. They size effects; they are not estimates from games.
- **The possession model understates variance** (no and-ones, one outcome per possession) and treats κ_M and π_T as constants. C25-04 and C25-07 measure both.
- **`SD(ln k) ≈ 0.031` assumes the factors are independent across teams.** If fast teams also shoot more threes the range is wider. C25-02 reports the correlation.
- **Quantiles marked † were taken from CLA-010**, not recomputed. The rows read here (`FTRate`, `ORPct`, `Tempo`) agree with CLA-010 where they overlap.
- **The multiplicative tempo formula and the game-state explanation for κ_M are from memory** [U].
- **Kalshi implied SD from mids is biased upward in the tails** by longshot pricing. The 0.889 spread ratio in §2.2 may overstate the wedge; C25-06 reports an ask-side version.
- **Odds API ladders are US books only.** A finding that books price `k` says nothing about Pinnacle.
- `research/claude_architect/reports/CLA-025_scripts/q00_inventory.py` is an inventory helper written before the execution block was found. It has never run and is not needed by any ticket.

## Appendix: golden numbers for C25-07 [C]

| Input set | `x` | `μ_p` | `E2` | `v_p` |
|---|---:|---:|---:|---:|
| Medians (`τ` .177, `ρ` .315, `f3` .408, `p3` .332, `p2` .517, `F` .353, `π` .713) | 0.829843 | 1.054053 | 2.385384 | 1.274356 |
| `f3` = 0.338 | 0.826444 | 1.051934 | 2.322391 | 1.215826 |
| `f3` = 0.478 | 0.833270 | 1.056192 | 2.448903 | 1.333361 |
| `f3` = 0.5105 | 0.834871 | 1.057189 | 2.478569 | 1.360920 |
| `F` = 0.272 | 0.863336 | 1.046736 | 2.396252 | 1.300596 |
| `F` = 0.437 | 0.797748 | 1.061067 | 2.374977 | 1.249114 |
| `ρ` = 0.253 | 0.801847 | 1.018495 | 2.304914 | 1.267582 |
| `ρ` = 0.382 | 0.862380 | 1.095382 | 2.478916 | 1.279054 |
| `τ` = 0.148 | 0.859084 | 1.091195 | 2.469438 | 1.278731 |
| `τ` = 0.213 | 0.793544 | 1.007946 | 2.281043 | 1.265088 |

Hand arithmetic carries about five significant figures; treat a disagreement beyond 1e-4 as a reason to recheck both sides.
