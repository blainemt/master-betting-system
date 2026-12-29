# CLA-022: NBA Referee and Crew Behavioral Graph (whistle rate, pace, FTA, foul-out skew)

Claude Architect, Worker 2. Date: 2026-12-26. Status: **research and spec only**. No production code was edited, no SQLite database was opened, nothing was pushed.

**How the numbers were obtained.** No new queries were run: both Python and the DuckDB CLI required approval in this session. Every empirical figure comes from an artifact already on disk (cited). Figures marked **[derived]** are my hand arithmetic on those artifacts. Figures marked **[assumption]** are not measured.

---

## 1. Decision

1. **Do not add a crew alpha feature to totals or props.** The repo has tested this repeatedly and found no edge (section 2). The measured effect is too small to pay costs (section 3.3).
2. **Do build a small, fail-closed officiating module** with three jobs: collect timestamped pregame assignments (the one input the repo has never had), supply a heavily shrunk crew adjustment that defaults to zero, and test the few questions still open.
3. **Fix league-level FTA drift first.** It appears to be several times larger than any referee effect (section 3.4).
4. **Do not estimate referee pair, referee-team or referee-player effects.** The sample cannot support them (section 4.1).

| Requested measurement | Current evidence | Action |
|---|---|---|
| Per-referee foul and FTA rates | Real but very weakly persistent | Shrunk, team-adjusted rating (REF-04) |
| Home/road whistle bias | **Not found in the artifacts reviewed** | Test once (H2) |
| Pace inflation | No signal | Re-test only with play-by-play possessions; expect null |
| Star FTA shift | About 0.06 FTA per player-game per 1 SD | No standalone feature |
| Foul trouble / foul-out skew | Unstable sign; no crew-specific gain | One tail test (H3), gated |
| Totals and prop tails | No edge | Bound by section 3.3; forward test only |

---

## 2. Prior evidence

| Study | What it tested | Result |
|---|---|---|
| `research/nba_factors` X1-X3 | As-of crew index x FT-heavy or foul-prone players | X1 ROI -9.0% [-16.4, -1.7]; X2 -1.6% [-9.7, 6.5]; X3 n=21. No survivor |
| `research/context/ref_history` | Crew validity, offset logit on points, 8 bet rules, unpriced FTA | No logit variant has a holdout gain CI above zero; rule ROIs are zero or negative |
| `web_scout/scout264_nba_ref_persist` | Season-to-season persistence | Net FTA correlation +0.12 and +0.07; net points -0.04 and -0.13 |
| PPA-003 | Crew to minutes and points (V1-V5) | NO EDGE. V1 helps in 2024-25 (dBrier -0.00117) and hurts in 2025-26 (+0.00034) |
| FBQ-085 | Crew as same-game common shock | NO EDGE |
| FBQ-170 | Foul-proneness plus crew on prop lower tails | NO EDGE (dBrier +0.000055) |
| FBQ-298 | Player PF/36 x crew, same-player NO parlays | NO EDGE |
| FBQ-364 | Foul-state Markov cascade with crew multiplier | NO EDGE; correlation of predicted lost minutes with bench residual 0.0007 and 0.054 |
| FBQ-377 / 524 / 663 / 689 | Cascade, physicality x whistle, micro-contexts, bonus surge | NO EDGE |

Seasons 2024-25 and 2025-26 have been reused by many of these studies. **Any further result on them is exploratory.** Only forward 2026-27 data with pregame assignments can confirm anything.

---

## 3. Quantitative analysis

### 3.1 How persistent is a referee tendency?

As-of crew index (K=30 pseudo-games) against same-game deviation (`nba_ref_results.json`):

| Metric | Train slope (SE), corr | 2025-26 holdout slope (SE), corr | Holdout effect per 1 SD of index |
|---|---|---|---|
| Fouls per 100 poss | 2.03 (0.35), 0.121 | 0.91 (0.49), 0.054 | +0.35 (game SD 6.47) |
| FTA per 100 poss | 1.36 (0.39), 0.072 | 0.83 (0.56), 0.043 | +0.46 (game SD 10.80) |
| Pace per 48 | 0.13 (0.43), 0.006 | -0.36 (0.74), -0.014 | none |
| Total points | -0.08 (0.43), -0.004 | 0.37 (0.69), 0.015 | +0.30 (game SD 19.9), not distinguishable from 0 |

The standard errors are not date-clustered, so treat them as optimistic.

**Shrinkage is far too light.** **[derived]** If official effects add, a perfectly calibrated *mean of three* ratings has slope 3 against the game outcome. So the calibration factor on individual ratings is about slope/3:

- Fouls: 0.68 in train and 0.30 in holdout.
- scout264 prior-season crew score to next-season net FTA: slopes 0.34 and 0.27, giving a reliability of about 0.11 and 0.09. This agrees with the direct year-to-year correlations (0.12, 0.07).

With roughly 57 games per official-season **[derived: 1,225 x 3 / ~65]**, reliability r = n/(n+K) near 0.1 implies **K of about 500**. For the as-of index, assuming a typical prior n of 120 **[assumption]**, the fouls calibration implies K of about 100 (train) to 400 (holdout). The holdout factor's approximate 95% range is 0 to 0.6. Tune K inside training folds over {100, 200, 400, 800}, with 300 as the default.

Better shrinkage fixes the scale and the weighting of low-sample officials. It will not by itself reverse the earlier null results, because a fitted coefficient already absorbs scale.

### 3.2 Pooling across seasons manufactures correlation

PPA-003 crew-to-game correlations:

| Metric | 2024-25 | 2025-26 | 2026-27 | n-weighted within-fold **[derived]** | Reported pooled |
|---|---|---|---|---|---|
| Fouls/100 | 0.117 | 0.016 | -0.039 | **0.055** | 0.230 |
| FTA/100 | 0.096 | -0.017 | 0.000 | **0.035** | 0.151 |

The pooled value exceeds every fold, which points to between-season level shifts in raw rolling rates. PPA-003 itself reports smaller within-season slopes. **Rule: every rating is built from residuals against a same-period league baseline, and every validation is reported within season.**

### 3.3 Economic ceiling

**[derived]** Shift in P(over) is about phi(z) x delta / sigma, with sigma = 19.9 and delta = 0.36 points per 1 SD of crew (0.46 extra FTA at about 0.78 FT%; this ignores displaced field-goal attempts, so it is generous).

| Total-points rung | z | 1 SD crew | 2 SD crew |
|---|---|---|---|
| Main line | 0 | 0.72 pp | 1.44 pp |
| ~10% tail | 1.28 | 0.32 pp | 0.64 pp |
| ~5% tail | 1.645 | 0.19 pp | 0.37 pp |

For players, the unpriced-FTA slope is 0.048 FTA per player-game per 1 SD (0.062 for FT-heavy players), roughly 0.04-0.05 points. With a player points SD near 7 **[assumption]**, that is about 0.2-0.3 pp.

The Kalshi taker fee, `ceil(0.07*p*(1-p)*100)/100`, is 2c on a single contract at 50c, before spread. Even if the market ignored officials entirely, the main-line effect would not cover it.

### 3.4 League drift matters more than the referee

In `nba_ref_results.json`, the player FTA residual (actual minus lagged per-minute rate x minutes) averages **0.0002 in train and 0.226 in the 2025-26 holdout**. That is about **4.7 times** the 1 SD crew effect (0.048) **[derived]**. The expanding player rate evidently lags a league-wide level change. A trailing league FTA factor (REF-03) is the better use of effort.

### 3.5 Statistical power

**[derived]**, 80% power, two-sided 5%, independent observations (clustering only raises these):

| Target | Required sample |
|---|---|
| Game-level correlation 0.05 | ~3,100 games (2.5 seasons) |
| Game-level correlation 0.035 | ~6,400 games |
| 2 pp edge at p=0.5 | ~4,900 bets |
| 1 pp edge at p=0.5 | ~19,600 bets |
| Foul-out rate 3.0% vs 3.6% **[assumed base rate]** | ~13,900 player-games per group |

One season (about 1,230 games) cannot settle these. Fold-to-fold sign flips are expected, for example the PPA-003 high-foul-crew minutes effect for bigs: -0.64 [-2.38, 1.19] in 2024-25 and +1.35 [0.09, 2.51] in 2025-26.

### 3.6 Data defects to fix before any new test

1. **One official is split in two.** `J.D. Ralls` (45 games) and `JD Ralls` (43 games) are separate rows in `nba_official_index.csv`.
2. **Pace is contaminated by free throws.** `build_nba_ref_games.py` uses `FGA + 0.44*FTA - OREB + TOV`. One extra FTA in a game adds 0.22 to estimated possessions, so "crew pace" partly restates crew FTA.
3. **PPA-003 pace is not per 48** (`poss/2`), so overtime inflates it.
4. **PPA-003 features were noisy**: raw, unadjusted EWMAs with spans 10-40 games, against an indicated K in the hundreds.
5. **Historical officials are post-game lists.** They proxy for assignments and are wrong when an alternate works. ESPN labels all three `Referee` with `order` 1-3, so crew chief cannot be identified from that position field.
6. **No pregame assignment snapshots exist** (`cos061` section 1.5, Dec 23; no capture code found today).
7. Play-by-play has foul types (`Shooting Foul`, `Personal Foul`, `Loose Ball Foul`, `Offensive Foul`, `Offensive Foul Turnover`), but the officials block is game-level and I saw no per-call official in the fields inspected. Offensive fouls appear as two event types, so de-duplicate them.

---

## 4. Module design

### 4.1 What the "graph" can and cannot identify

The data form a hypergraph: each game is one edge joining three officials, two teams and the players. **[derived]** from about 3,675 games and about 80 regular officials:

| Effect | Cells | Average games per cell | Verdict |
|---|---|---|---|
| Official | ~80 | ~135 | Estimable with strong shrinkage |
| Official pair | ~3,160 | ~3.5 | **Exclude** |
| Official x team | ~2,400 | ~9 (FTA SE about 3.4 per cell) | **Exclude** |
| Official x star player | thousands | lower still | **Exclude** |

So the graph is used only to **separate co-working officials and team strength**, through a joint ridge fit.

### 4.2 Formulas

For game g on date d, metric y, using only games with date < d:

**Possessions** (preferred): count possession ends from play-by-play. Fallback: `poss = FGA - OREB + TOV + FT_trips`. Do not use `0.44*FTA` for pace.

**Metrics:**

```
pf100   = 100 * (PF_h + PF_a) / poss
fta100  = 100 * (FTA_h + FTA_a) / poss
pace48  = 48 * poss / game_minutes
dpf     = PF_a - PF_h          # positive favours home
dfta    = FTA_h - FTA_a
```

**Baseline** (no officials):

```
yhat_g = L(d) + T_home(d) + T_away(d)
L(d)   = league mean of y over the trailing 300 games before d
T_t(d) = n_t/(n_t + 20) * mean(y - L) over team t's prior games this season
```

(For `dpf` and `dfta`, use `T_home(d) - T_away(d)`.)

**Residual and additive official model:**

```
e_g = y_g - yhat_g = sum_{i in crew(g)} a_i + eps_g
a_hat(d) = argmin  sum_{g: date<d} w_g (e_g - X_g a)^2 + lambda ||a||^2
lambda   = sigma^2 / tau^2
w_g      = 0.5 ^ (seasons_ago)
```

**Crew feature** (sum, not mean; unknown or debut official contributes 0):

```
C_y(g)  = sum_i a_hat_i
se_C    = sqrt( sigma^2 * x_g' (X'WX + lambda I)^-1 x_g )    # ridge posterior approximation
cz_y    = C_y / sd_train(C_y)
```

**Home whistle:** the same fit with y = `dpf` and `dfta`.

**Star FTA** (diagnostic):

```
mu_FTA = min * f_p * LF(d) * (1 + beta * C_fta / L_fta(d))
LF(d)  = trailing 30-day league FTA per minute / the same quantity over the window behind f_p
```

Prior beta = 1 (proportional pass-through), shrunk in training. `f_p` is the player's lagged FTA per minute.

**Foul tail** (hazard conditional on minutes):

```
mu_PF = r_p * m * (1 + gamma * C_pf / L_pf(d))
PF | m ~ NegBin(mu_PF, phi)
P(PF >= k) = sum_m P(minutes = m) * [1 - F_NB(k-1; mu_PF(m), phi)],   k in {5, 6}
```

`r_p` is a lagged, shrunk fouls-per-minute rate. The minutes distribution must be pregame. Observed minutes are already truncated by foul trouble, so fit r_p and phi with exposure as an offset and check calibration within pregame minutes bands, never within realized ones.

**Simulation use (only after a pass):** draw `a ~ N(a_hat, se^2)` once per simulated game and apply the same draw to both teams' foul and FTA rates, so parameter uncertainty and same-game coupling carry through.

### 4.3 Schemas (parquet, append-only, under `research/officiating/`)

```
official_dim(official_id STRING PK, canonical_name, alias, source)

assignment_snapshot(
  game_id, official_id, slot SMALLINT, role,              -- crew_chief|referee|umpire|alternate
  captured_at_utc TIMESTAMP, source_url, source_sha256,
  scheduled_tip_utc, is_latest_pre_tip BOOLEAN)

game_officiating_fact(
  game_id PK, game_date_et, season, home, away, final_at_utc,
  official_ids LIST, officials_source,                    -- assigned|postgame_proxy
  poss, poss_method, minutes, pf_h, pf_a, fta_h, fta_a,
  shooting_fouls, offensive_fouls, technicals, pts_h, pts_a, pbp_ok)

official_rating_asof(
  asof_date, official_id, metric, a_hat, se, n_games, lambda, model_version)

crew_feature(
  game_id, feature_asof_utc, assignment_captured_at_utc, metric,
  C, se, cz, n_min_official, n_known SMALLINT,
  assignment_certified BOOLEAN, model_version)
```

### 4.4 Interface and fail-closed rules

`crew_features(game_id, freeze_ts) -> dict`, following the `CrewState` add/feature pattern in `engine/matchup/nhl_O2_referees.py`.

- Return all zeros with `assignment_certified=False` unless a snapshot exists with `captured_at_utc <= freeze_ts < scheduled_tip_utc`.
- Ignore alternates.
- Return zeros if `n_known < 2`.
- A rating for date d reads only games with `game_date_et < d` and `final_at_utc < freeze_ts`.
- Exclude Nov 28-29 2026 rows, following the repo convention.
- Default flag is OFF. No list, selector or sizing code reads it.

Assignments post about 9:00 AM ET on game day (`cos061`), so earlier freezes get neutral values.

---

## 5. Walk-forward out-of-sample design

**Folds**

| Fold | Train | Test | Officials | Weight |
|---|---|---|---|---|
| F1 | 2023-24 | 2024-25 | post-game proxy | exploratory |
| F2 | 2023-24, 2024-25 | 2025-26 | post-game proxy | exploratory |
| F3 | all prior | 2026-27 from the first captured snapshot | **assigned, timestamped** | confirmatory |

Ratings update daily in date blocks, so same-day games never inform each other. K, beta, gamma and phi are chosen inside training data only.

**Pre-registered hypotheses (five; adding more needs a new registration)**

| ID | Claim | Baseline | Metric |
|---|---|---|---|
| H1 | C_pf and C_fta improve game PF/100 and FTA/100 | team + league | MSE difference |
| H2 | Crew home-whistle rating predicts `dpf` and `dfta` | team difference + league | MSE difference |
| H3 | C_pf improves P(PF>=5) and P(PF>=6) | player rate + minutes | log loss, tail calibration |
| H4 | C improves total-points probability over the no-vig close | market offset only | log loss, Brier |
| H5 | C_fta improves FTA-heavy player points probability | market offset only | log loss, Brier |

**Inference:** paired bootstrap, 5,000 draws, clustered by date and separately by game. Benjamini-Hochberg q <= 0.05 across all hypothesis x fold x metric cells. Report within-season results first; pooled results are secondary.

**Negative controls, all required**

1. Permute crews across games within a season, 1,000 times; the real gain must exceed the 95th percentile.
2. Placebo: assign each game the crew from another date; the gain must vanish.
3. Lookahead canary: including the target game in the fit must visibly inflate the gain, which proves the as-of filter matters.
4. Perturbation: altering outcomes on or after date d must leave ratings at d identical.

**Gates**

- **G1 (physics):** H1 has positive gain with CI above zero in both F1 and F2, and passes control 1. If it fails, stop: skip H3-H5 and keep only snapshot capture.
- **G2 (usefulness):** H3, H4 or H5 passes in both folds against its baseline.
- **G3 (promotion):** F3 confirms on at least 600 games with certified assignments, positive CLV, and post-fee ROI CI above zero on executable asks. Section 3.5 implies 2026-27 alone will probably not be enough; say so rather than relax the gate.
- **Kill:** if F3 shows a non-positive H1 gain at 600 games, archive the module.

**Harness:** write predictions with `date, gid, outcome, p_model, p_market, split` (translate the folds into train/test labels), then run `research/freebuff_runs/frozen_evaluator.py evaluate --preds ... --study-id ... --variant-id ...`, its `check-split` command, and `blind_recompute.py --preds ... --claimed ...`. These score probabilities, so H1 and H2 need their own MSE bootstrap.

---

## 6. Implementation tickets (Freebuff / OpenCode)

All work stays under `research/`. None of these touches production code, live databases or daemons.

| Pri | ID | Ticket | Depends on | Effort (rough) |
|---|---|---|---|---|
| **Owner** | REF-00 | Decide whether to poll `official.nba.com/referee-assignments/` | - | decision |
| **P0** | REF-01 | Assignment snapshot capture | REF-00 | small |
| **P0** | REF-02 | Officiating fact table and data fixes | - | small-medium |
| **P1** | REF-03 | League FTA/foul drift factor | REF-02 | small |
| **P1** | REF-04 | As-of additive ratings, H1/H2, controls | REF-02 | medium |
| **P2** | REF-05 | Foul tail model, H3 | G1 | medium |
| **P2** | REF-06 | Market-offset tests, H4/H5 | G1 | medium |
| **P3** | REF-07 | Forward ledger and F3 review | REF-01, REF-04 | small, then waits |

**REF-00: source terms.** The repo records that NBA.com terms limit downloads to personal noncommercial use and restrict redistribution (`scripts/game_lines/report_data.py`), and `research/nba_factors/FEATURES.md` advises staying on ESPN for automated collection. The page returned 200 on Dec 23 and robots was 200. The owner should decide. The alternative is to check whether ESPN pregame summaries list officials before tip (unverified).

**REF-01: capture.** A script that fetches once after 9:05 AM ET and once about 60 minutes before the first tip, appends `assignment_snapshot` rows with a content hash, and stops on 403/429. Scheduling it is a new recurring process and needs owner sign-off.
*Accept:* every slate game has 3 non-alternate rows or an explicit `missing` row; reruns add no duplicates; no row is ever rewritten.
*Start early:* every day without capture is F3 data lost.

**REF-02: facts.** Build `official_dim` and `game_officiating_fact` from `research/context/ref_history/nba_games_refs.csv` and the cached ESPN summaries.
*Accept:* Ralls aliases merge to one ID; possessions carry `poss_method`; a test shows FTA changes alone do not move play-by-play pace; games without 3 officials are flagged, not dropped silently.

**REF-03: drift.** Add the `LF(d)` factor in a research replay of the player FTA baseline.
*Accept:* 2025-26 mean FTA residual moves materially toward zero from 0.226, with no rise in 2024-25 MAE; strictly lagged.

**REF-04: ratings.** Implement section 4.2 and run H1/H2 with all four controls.
*Accept:* a synthetic test recovers planted official effects under confounded assignments; perturbation invariance passes; K grid is reported; the verdict states G1 pass or fail.

**REF-05: foul tails.** *Accept:* calibration table for P(PF>=5) and P(PF>=6) by pregame-minutes band; no realized minutes, starter status or in-game fouls among inputs.

**REF-06: market tests.** *Accept:* quotes stamped after the assignment capture time for F3 (F1/F2 state that this cannot be verified); real prices and exact fees; no synthetic asks in ROI.

**REF-07: forward ledger.** Append frozen predictions before tip, grade after. No interim significance claims before 600 games.

**Do not build:** pair, referee-team or referee-player effects; crew-based parlay sizing or leg selection; any live wiring before G3.

---

## 7. Limits of this report

- No new data analysis was executed. Home/road bias, the drift fix and the ridge ratings are unmeasured.
- Effect sizes come from a K=30, non-team-adjusted index. A team-adjusted fit could differ in either direction.
- The additive slope/3 argument assumes independent, additive official effects.
- The SD of the home/away foul difference was not measured, so no power figure is given for H2. REF-04 should report it first.
- A small effect can still matter for correlation in same-game pricing. FBQ-085 tested crew as a common shock and found no edge.
