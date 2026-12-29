# CLA-067 — NBA Tracking Micro-Process Backtest: Rebound Chances, Potential Assists & Wide-Open Shot Creation

Claude Architect, Worker 7 · written 2026-12-26 (PT) · research/spec only. No database, daemon, production file, order or push was touched. All numbers marked **[V]** were computed in this session from local files; **[R]** comes from repo notes; **[U]** is unverified.

## 1. Decision

**No catalog feature NBA-01 … NBA-11 is promoted. Nothing here changes a pick today.**

1. **True tracking data is not on disk.** `data/raw/nba_tracking/` holds only an archive notice (14 files, 0.4 MB, now on Drive) [V]. Those files include the W56 acquisition evidence of a collection that stopped on timeouts; they are not a tracking history [R]. Rebound chances, contested rebounds, potential assists, wide-open 3PA, drives and paint touches therefore could **not** be backtested. No result for them is invented below.
2. **What was tested instead:** free play-by-play (PBP) proxies for each catalog item, built from the 344 local 2026-27 ESPN summaries, strictly from games before each prediction date.
3. **Against the production calibrated probability on 8,281 real Kalshi legs (11 test dates, Dec 2026), no proxy improved Brier score or log loss.** Best cell: points × foul rate, ΔBrier −0.0007 ± 0.0016. Every primary cell is inside its date-clustered interval around zero (§5). Fitting ceilings and floors separately gives the same answer: 0 of 120 cells improve at z ≤ −2, 11 worsen (§5.3).
4. **Against a simple box-rate baseline, role proxies look helpful** (unassisted-make share, drives, non-pull-up 3PA share, rim attempts, offensive-rebound share). That gain disappears against production, so it measures the weakness of the simple baseline, not new information.
5. **The noise floor is symmetric.** Of 180 tested cells, 11 improved log loss at z ≤ −2 and 16 worsened it at z ≥ +2 [V]. Nothing clears a multiplicity-adjusted bar.
6. **The paid creation grades are largely recoverable for free.** On 250 matched players, unassisted-make share correlates 0.91 with Basketball Index `Overall Shot Creation`, and drives per 36 correlate 0.82 with `Rim Shot Creation` [V] (§5.5). Expect the paid grades to add little over what the free proxies already failed to add.
7. **Opponent "chance pools" are too flat to matter.** Expected rebound-chance pool varies by 2.6% (1 SD) game to game and expected teammate-make pool by 3.8% [V]. A matchup adjustment of that size cannot move a 90% floor.

Verdict by catalog item:

| ID | Feature | True data local? | Proxy tested | Verdict |
|---|---|---|---|---|
| NBA-01 | Rebound-chance conversion | No | `rebpool` (opponent/own miss pool) | **Reject the proxy.** True feature untested |
| NBA-02 | Contested vs uncontested rebounds | No | `orebsh` (offensive-rebound share) | Hold. Gain vs simple baseline only; zero vs production |
| NBA-03 | Potential assists, assists per pass | No | `ipa` (implied potential assists), `astpool` | **Reject both proxies.** True feature untested |
| NBA-04 | Wide-open 3PA frequency | No | `cs3` (non-pull-up 3PA share) | Reject for threes. Untested as defined |
| NBA-05 | Opponent corner / non-corner 3 allowance | Paid snapshot only (one date) | `x3zone` vs `x3flat` from shot coordinates | **Reject.** Zone weighting adds nothing over flat allowance |
| NBA-06 | Drives, paint touches | No | `drive36`, `rim36` | Hold. Zero vs production |
| NBA-07/08 | Self-created shots | Paid snapshot only | `uast` (unassisted-make share) | Hold. Zero vs production |
| NBA-09 | Foul-trouble rate | Yes (box, PBP) | `pf36`, `early` | **Reject** (agrees with CLA-021 §11 item 6) |
| NBA-10 | Opponent FT rate, CTG usage | FT rate yes; CTG usage one date | `oppftr`, `pfxftr` | **Reject** FT-rate modifiers. CTG usage: forward only |
| NBA-11 | Referee whistle rate | Yes (officials in summaries) | `ref` | **Reject** (agrees with CLA-021 §11 item 4, CLA-022) |

## 2. Data inventory

### 2.1 Restorable or local tracking data

| Item | State | Evidence |
|---|---|---|
| `data/raw/nba_tracking/` | Archive notice only. 14 files, 0.4 MB, offloaded 2026-11-22 | `data/raw/ARCHIVED_TO_DRIVE.md:515` [V] |
| What those 14 files are | They include `W56_SOURCE_UNAVAILABLE.json` and `W56_acquisition.jsonl`; the rest are presumably the sample pulls [U]. Sample `leaguedashptstats` Passing/Rebounding/Possessions queries worked for 2023-24, 2024-25 and October 2026; the required daily historical snapshots timed out at a 30-second socket limit | `research/NEGATIVE_RESULTS.md:2229` [R] |
| Restoring them | Possible from the Drive cold archive, but it yields season-level samples, not point-in-time daily tracking. It would not make a backtest possible. Not restored (no web or Drive access was used) | [R] |
| Repo-wide search for tracking fields (`reboundChances`, `POTENTIAL_AST`, `boxscoreplayertrack`, `leaguehustle`, `PtMeasureType`) | Found only in specs, prompts and FBQ-662. No data file | grep [V] |
| `nba_api` | Not installed | catalog [R] |

### 2.2 Local data actually used

| Source | Content | Coverage |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN summaries: box score, PBP with shot type, shot coordinates, assists, fouls, officials | 344 final games, 2026-10-20 to 2026-12-25 ET, 49 dates [V]. About 75% of games played (344 of 457 [R]) |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi legs with last pre-tip ask, production model `mp`, calibrated `cp`, and graded result | 13,215 legs, 17 dates, Dec 3–25 [V] |
| `data/_guardian_paid_feeds/{bball_index,cleaning_the_glass}/2026-12-26/` | One snapshot. Used only for a same-date cross-sectional validity check (§5.5), never as a feature for a past game (CLA-047 rule A8) | 505 player rows; 30 teams [V] |
| `data/nba_factors/summary_slim/` | 2025-26 PBP text (1,237 games), no coordinates | Not used here (time). Queued in J3 |

Not available locally: any Dec 26 box score or settlement for CHA@ATL (§6), the odds parquet (unreadable in this runner), true tracking of any kind.

### 2.3 Proxy quality checks [V]

- PBP field goals made equal box field goals made exactly (27,714). PBP assists 18,082 vs box 18,085. PBP 3PA 26,206 vs box 25,878 (+1.3%).
- Corner-three share from ESPN coordinates (`y ≤ 12`) is 30.5%. CTG's league table implies 27.5% (10.9 / 39.7). The proxy over-counts corners by about 3 points; tighten to `y ≤ 10` before any reuse.
- Unassisted share of makes 34.8%; pull-up or step-back share of 3PA 26.0%.

## 3. Method

### 3.1 Baseline B0 (in-report)

For player *i*, stat *S* ∈ {points, rebounds, assists, threes made}, using only games before the slate date:

```
proj_min  = 0.5 * mean(last 5 played minutes) + 0.5 * season minutes per game
rate_S    = (sum_S + 100 * league_rate_S) / (sum_min + 100)        # 100-minute prior
mu_S      = rate_S * proj_min
P_pois    = P(Poisson(mu_S) >= k)
p0        = sigmoid(a + b * logit(P_pois))                          # a, b refit on training dates only
```

Eligibility: ≥ 8 prior games, `proj_min ≥ 18`, both teams ≥ 5 prior games, and the player logged minutes (DNP rows are excluded; see §9). 2,927 player-games, 35 dates, 284 players. Mean prediction vs mean outcome: points 13.35 vs 13.58, rebounds 4.91 vs 4.81, assists 3.07 vs 3.14, threes 1.56 vs 1.59 [V].

### 3.2 Legs

| Region | Legs | Threshold reported |
|---|---|---|
| `lo` — protected floors | YES on Kalshi-style rungs (points 5-step, rebounds/assists 2-step, threes 1-step) with `p0 ≥ 0.75` | `p ≥ 0.90` |
| `hi` — ceilings | NO on the same rungs with `p0 ≤ 0.25`. A miss is a blow-up | NO probability `≥ 0.90` |
| `mid` — Dabble More/Less | Line `floor(mu) + 0.5`, side with the higher probability | confidence `≥ 0.58` |

These are synthetic rungs priced by B0, not market prices. Real legs are in Tier 2.

### 3.3 Walk-forward and inference

- Dates split into five chronological blocks. Block 0 trains only; blocks 1–4 are each scored by a model fit on all earlier blocks. 28 test dates, 2,459 test player-games per stat.
- Ablation: one feature at a time, `p1 = sigmoid(logit(p0) + c * z)`, `z` standardised on training dates, `c` by ridge-penalised Newton steps (penalty 1) on training legs of the same region.
- Tier 2 uses `logit(cp)` as the offset, three test blocks (11 dates), and signs `z` by leg side (YES +, NO −).
- Intervals are date-clustered: `SE = sqrt(D/(D−1) · Σ_d (S_d − n_d·m)²) / N`. Quoted ± values are `t × SE` with t = 2.05 (27 df) or 2.23 (10 df).
- Everything ran in `jq` (Python and DuckDB were not permitted in this runner). There is no bootstrap and no permutation test.

### 3.4 Feature formulas (free PBP proxies, all strictly prior-game)

`A` = player's team, `B` = opponent, `L` = league per team-game, `tpg(x) = (Σx + 5·L_x)/(games + 5)`.

| Name | Catalog | Formula |
|---|---|---|
| `rebpool` | NBA-01 | `rd = (tpg(B miss) + tpg(A opp miss) − L miss)/tpg(A opp miss)`; `ro` likewise for own misses; `log(((dreb+0.7)·rd + (oreb+0.3)·ro)/(reb+1))` |
| `orebsh` | NBA-02 | `(oreb + 5)/(reb + 20)` |
| `ipa` | NBA-03 | `(a3/0.36 + a_rim/0.65 + a_other/0.42 + 21)/(assists + 10)` — implied potential assists per assist |
| `astpool` | NBA-03 | `log((tpg(A FGM) + tpg(B opp FGM) − L FGM)/tpg(A FGM))` |
| `cs3` | NBA-04 | `1 − (pullup_or_stepback_3PA + 4.5)/(3PA + 15)` |
| `x3zone` | NBA-05 | `cs = (corner3A + 4.4)/(3PA + 20)`; `log(cs·rc + (1−cs)·rn)` with `rc`, `rn` = B's corner / non-corner 3PA allowed over league |
| `x3flat` | NBA-05 control | `log(tpg(B 3PA allowed)/L 3PA)` |
| `drive36`, `rim36` | NBA-06 | attempts with play type containing "Driving" (or Layup/Dunk/Tip/Hook) per 36 |
| `uast` | NBA-07/08 | `(unassisted FGM + 6)/(FGM + 15)` |
| `pf36`, `early` | NBA-09 | fouls per 36 with a 100-minute prior; `(games with 2 fouls in Q1 or 3 by half + 1)/(games + 10)` |
| `oppftr`, `pfxftr` | NBA-10 | `log(B FTA/FGA over league)`; `pf36 × oppftr` |
| `ref` | NBA-11 | mean over the crew of `(Σ game fouls + 10·L)/(games + 10) − L` |

## 4. Tier 1 results: against the box-rate baseline B0 [V]

### 4.1 Baseline accuracy and calibration

| Stat | Leg set | n legs | Coverage (legs per player-game) | Hit rate | 95% CI | Mean predicted | Brier / log loss (region) |
|---|---|---:|---:|---:|---|---:|---|
| Rebounds | Floors ≥ 0.90 | 890 | 0.36 | 0.9326 | 0.916–0.949 | 0.9377 | 0.1023 / 0.3506 |
| Assists | Floors ≥ 0.90 | 506 | 0.21 | 0.9545 | 0.936–0.973 | 0.9466 | 0.0984 / 0.3353 |
| Threes | Floors ≥ 0.90 | 224 | 0.09 | 0.9375 | 0.908–0.967 | 0.9305 | 0.1237 / 0.4089 |
| Points | Floors ≥ 0.90 | 34 | 0.01 | 0.9706 | 0.911–1.000 | 0.9019 | 0.1305 / 0.4274 |
| Rebounds | Ceilings NO ≥ 0.90 | 2,887 | 1.17 | 0.9432 | 0.935–0.952 | 0.9484 | 0.0895 / 0.3137 |
| Assists | Ceilings NO ≥ 0.90 | 2,398 | 0.98 | 0.9433 | 0.935–0.951 | 0.9504 | 0.0864 / 0.3038 |
| Threes | Ceilings NO ≥ 0.90 | 3,259 | 1.33 | 0.9469 | 0.938–0.956 | 0.9493 | 0.0830 / 0.2960 |
| Points | Ceilings NO ≥ 0.90 | 239 | 0.10 | 0.8703 | 0.824–0.917 | 0.9064 | 0.1355 / 0.4407 |
| Rebounds | Dabble conf ≥ 0.58 | 1,207 | 0.49 | 0.6247 | 0.591–0.658 | 0.6190 | 0.2426 / 0.6782 |
| Assists | Dabble conf ≥ 0.58 | 803 | 0.33 | 0.6189 | 0.587–0.651 | 0.6099 | 0.2437 / 0.6805 |
| Threes | Dabble conf ≥ 0.58 | 1,612 | 0.66 | 0.6600 | 0.627–0.693 | 0.6716 | 0.2263 / 0.6430 |

Upper-tail miss (blow-up) rate at NO ≥ 0.90: rebounds 5.7% (5.2% predicted), assists 5.7% (5.0%), threes 5.3% (5.1%), **points 13.0% (9.4%)**. B0's points tail is too thin; do not read points ceilings from B0.

Floor calibration by predicted bin (n, predicted, hit):

| Stat | 0.90–0.93 | 0.93–0.96 | 0.96–1.00 |
|---|---|---|---|
| Rebounds | 349, 0.915, 0.903 | 344, 0.945, 0.933 | 197, 0.967, 0.985 |
| Assists | 135, 0.915, 0.904 | 212, 0.947, 0.972 | 159, 0.974, 0.975 |
| Threes | 110, 0.914, 0.946 | 92, 0.942, 0.924 | 22, 0.966, 0.955 |

### 4.2 Ablation, pre-specified feature × stat pairs

ΔBrier and Δlog loss are feature minus baseline (negative is better), SE in brackets. "Set" is the ≥ 0.90 leg set (or ≥ 0.58 for Dabble) before → after; veto = legs dropped by the feature; promo = legs added.

| Stat / region | Feature | c | ΔBrier (SE) | Δlog loss (SE) | Set n, hit: base → feature | Veto n, hit | Promo n, hit |
|---|---|---:|---|---|---|---|---|
| Reb floors | `rebpool` | −0.06 | −0.0000 (0.0001) | −0.0001 (0.0004) | 890, 0.933 → 892, 0.935 | 23, 0.783 | 25, 0.880 |
| Reb floors | `orebsh` | +0.13 | −0.0003 (0.0002) | −0.0012 (0.0008) | → 888, 0.936 | 73, 0.932 | 71, 0.972 |
| Reb floors | `rim36` | +0.17 | −0.0007 (0.0002) | −0.0025 (0.0010) | → 914, 0.939 | 59, 0.848 | 83, 0.940 |
| Reb ceilings | `rebpool` | −0.04 | 0.0000 (0.0000) | 0.0000 (0.0001) | 2,887, 0.943 → 2,882, 0.943 | 28, 0.964 | 23, 0.913 |
| Reb ceilings | `orebsh` | +0.31 | −0.0006 (0.0003) | −0.0022 (0.0015) | → 2,819, 0.944 | 284, 0.898 | 216, 0.894 |
| Reb ceilings | `rim36` | +0.16 | −0.0004 (0.0002) | −0.0019 (0.0006) | → 2,889, 0.944 | 110, 0.873 | 112, 0.902 |
| Reb Dabble | `orebsh` | +0.22 | −0.0016 (0.0009) | −0.0034 (0.0019) | 1,207, 0.625 → 1,233, 0.623 | 326, 0.564 | 352, 0.560 |
| Ast floors | `ipa` | +0.01 | −0.0001 (0.0001) | −0.0002 (0.0003) | 506, 0.955 → 510, 0.955 | 2, 1.000 | 6, 1.000 |
| Ast floors | `astpool` | +0.21 | +0.0003 (0.0005) | +0.0014 (0.0013) | → 521, 0.950 | 39, 0.949 | 54, 0.907 |
| Ast floors | `drive36` | +0.06 | −0.0003 (0.0002) | −0.0015 (0.0007) | → 522, 0.952 | 8, 1.000 | 24, 0.917 |
| Ast ceilings | `uast` | +0.27 | −0.0008 (0.0004) | −0.0032 (0.0016) | 2,398, 0.943 → 2,506, 0.948 | 106, 0.859 | 214, 0.953 |
| Ast ceilings | `drive36` | +0.21 | −0.0004 (0.0002) | −0.0020 (0.0011) | → 2,430, 0.947 | 75, 0.840 | 107, 0.944 |
| Ast ceilings | `ipa` | −0.03 | +0.0001 (0.0001) | +0.0003 (0.0002) | → 2,394, 0.943 | 23, 0.957 | 19, 0.947 |
| Ast Dabble | `cs3` | −0.15 | −0.0019 (0.0006) | −0.0039 (0.0013) | 803, 0.619 → 978, 0.636 | 108, 0.454 | 283, 0.615 |
| Ast Dabble | `uast` | +0.13 | −0.0017 (0.0006) | −0.0035 (0.0012) | → 945, 0.643 | 112, 0.500 | 254, 0.658 |
| Ast Dabble | `ipa` | +0.04 | +0.0004 (0.0003) | +0.0008 (0.0007) | → 791, 0.621 | 76, 0.513 | 64, 0.516 |
| 3PM floors | `x3zone` | −0.08 | +0.0002 (0.0002) | +0.0008 (0.0007) | 224, 0.938 → 230, 0.926 | 10, 1.000 | 16, 0.813 |
| 3PM floors | `x3flat` | −0.09 | +0.0003 (0.0003) | +0.0013 (0.0010) | → 235, 0.928 | 14, 1.000 | 25, 0.880 |
| 3PM floors | `cs3` | −0.14 | 0.0000 (0.0003) | +0.0001 (0.0012) | → 295, 0.922 | 5, 0.800 | 76, 0.868 |
| 3PM ceilings | `x3zone` | +0.05 | −0.0001 (0.0001) | −0.0005 (0.0003) | 3,259, 0.947 → 3,255, 0.947 | 70, 0.929 | 66, 0.924 |
| 3PM Dabble | `x3zone` | +0.02 | −0.0002 (0.0001) | −0.0003 (0.0002) | 1,612, 0.660 → 1,600, 0.664 | 26, 0.462 | 14, 0.714 |
| Pts ceilings | `uast` | +0.15 | −0.0008 (0.0004) | −0.0022 (0.0014) | 239, 0.870 → 272, 0.882 | 66, 0.924 | 99, 0.939 |
| Pts Dabble | `cs3` | −0.18 | −0.0016 (0.0005) | −0.0031 (0.0011) | 15, 0.533 → 549, 0.556 | 3, 0.333 | 537, 0.555 |

Modifiers (foul trouble, opponent FT rate, referees), floors only:

| Feature | Rebounds | Assists | Threes | Points |
|---|---|---|---|---|
| `pf36` | −0.0000 (0.0004) | −0.0001 (0.0003) | +0.0002 (0.0003) | −0.0008 (0.0006) |
| `early` | −0.0003 (0.0004) | +0.0002 (0.0003) | +0.0006 (0.0003) | −0.0001 (0.0003) |
| `oppftr` | 0.0000 (0.0001) | −0.0000 (0.0002) | +0.0003 (0.0003) | +0.0004 (0.0003) |
| `pfxftr` | 0.0000 (0.0001) | −0.0001 (0.0002) | +0.0003 (0.0003) | +0.0003 (0.0003) |
| `ref` | +0.0001 (0.0002) | +0.0007 (0.0005) | +0.0008 (0.0010) | +0.0002 (0.0001) |

### 4.3 Reading Tier 1

1. **The catalog's headline proxies do nothing.** `rebpool`, `ipa`, `astpool`, `x3zone`, `x3flat` are flat or slightly harmful in every region.
2. **Role proxies help B0** for rebounds (`rim36`, `orebsh`) and for assists and points (`uast`, `drive36`, `cs3`). Fitted coefficients keep one sign across all four folds (for example assists-ceiling `uast`: 0.24, 0.28, 0.29, 0.27). Folds share training data, so this is weaker evidence than it looks.
3. **Why they help B0:** B0 shrinks every player toward one league-wide per-minute rate. Role proxies repair that. They are a position/role prior, not opportunity quality.
4. **Promoted legs can be worse than the bar.** Points Dabble with `cs3`: 537 legs promoted to ≥ 0.58 confidence, hit rate 0.555. Brier improved while the selected set stayed below its own threshold.
5. **Multiplicity.** 180 cells; on log loss 11 improve at z ≤ −2 and 16 worsen at z ≥ +2; the extremes are −3.2 (rebounds ceilings `rim36`) and +3.3 (rebounds floors `x3zone`). Under a true null about 8 cells in total would pass ±2; 27 did. The clustered SE is therefore too small (fold-level fitted `c` is shared across dates), and no cell would survive a Bonferroni bar of |z| ≥ 3.6.

## 5. Tier 2 results: against the production calibrated probability on real legs [V]

Panel: 13,215 graded legs, Dec 3–25. 9,886 join to a feature row (88 of 109 games, 15 of 17 dates). Test rows after the training block: 8,281 over 11 dates.

### 5.1 The existing baseline on these legs

| Set (whole panel) | n | Hit rate | Mean `cp` | Mean ask |
|---|---:|---:|---:|---:|
| YES floors, `cp ≥ 0.90` | 866 | 0.9261 | 0.9274 | 0.9323 |
| NO ceilings, `cp ≥ 0.90` | 2,571 | 0.9331 | 0.9377 | 0.9425 |
| NO ceilings, `cp ≥ 0.85` | 4,302 | 0.9082 | 0.9129 | 0.9174 |

Production `cp` is calibrated to within half a point and is slightly sharper than the ask (Brier, test rows: rebounds 0.1291 vs 0.1298, assists 0.1285 vs 0.1294, threes 0.1341 vs 0.1346, points 0.1433 vs 0.1439). Hit rates sit 0.6–0.9 points **below the ask** in all three sets: these legs lost money on average at the ask, before fees.

By market, test rows:

| Market | YES floors ≥ 0.90: n, hit, `cp`, ask | NO ≥ 0.85: n, hit, `cp`, ask |
|---|---|---|
| Rebounds | 228, 0.939, 0.928, 0.931 | 653, 0.930, 0.913, 0.918 |
| Assists | 156, 0.930, 0.936, 0.942 | 576, 0.915, 0.918, 0.924 |
| Threes | 85, 0.918, 0.918, 0.921 | 784, 0.916, 0.913, 0.917 |
| Points | 89, 0.888, 0.917, 0.923 | 683, 0.911, 0.908, 0.913 |

### 5.2 Ablation over `logit(cp)`

| Market (n test) | Feature | c by fold | ΔBrier (SE) | Δlog loss (SE) |
|---|---|---|---|---|
| Rebounds (2,318) | `rebpool` | −0.23 / −0.13 / −0.11 | +0.0001 (0.0004) | +0.0005 (0.0010) |
| | `orebsh` | 0.05 / 0.01 / 0.00 | 0.0000 (0.0000) | +0.0001 (0.0001) |
| | `rim36` | 0.21 / 0.06 / 0.08 | +0.0002 (0.0005) | +0.0007 (0.0017) |
| Assists (1,651) | `ipa` | 0.02 / 0.09 / 0.08 | −0.0001 (0.0002) | −0.0003 (0.0007) |
| | `astpool` | 0.01 / 0.15 / 0.01 | +0.0004 (0.0003) | +0.0016 (0.0010) |
| | `cs3` | −0.17 / −0.07 / −0.24 | 0.0000 (0.0004) | −0.0001 (0.0014) |
| | `uast` | 0.21 / 0.01 / 0.19 | +0.0005 (0.0005) | +0.0015 (0.0013) |
| | `drive36` | −0.20 / −0.11 / 0.06 | +0.0005 (0.0005) | +0.0020 (0.0014) |
| Threes (2,171) | `x3zone` | 0.13 / −0.00 / 0.01 | +0.0003 (0.0002) | +0.0007 (0.0006) |
| | `x3flat` | 0.16 / 0.02 / 0.01 | +0.0004 (0.0003) | +0.0010 (0.0008) |
| | `cs3` | −0.11 / −0.05 / −0.09 | −0.0000 (0.0002) | +0.0001 (0.0007) |
| Points (2,141) | `cs3` | −0.16 / −0.08 / −0.17 | −0.0001 (0.0003) | −0.0003 (0.0011) |
| | `uast` | 0.23 / 0.07 / 0.06 | +0.0005 (0.0003) | +0.0014 (0.0010) |
| | `pf36` | −0.27 / −0.23 / −0.18 | −0.0007 (0.0007) | −0.0011 (0.0021) |
| All four | `ref` | — | +0.0004, +0.0001, **+0.0014 (0.0006)**, +0.0002 | — |
| Rebounds | `oppftr`, `pfxftr` | 0.40→0.09 | +0.0013 (0.0012), +0.0018 (0.0013) | — |

No cell improves on production beyond one SE. The referee feature makes threes worse. Leg-set effects are small and mixed (rebounds floors with `rim36`: 228 legs at 0.939 → 247 at 0.939; assists floors with `cs3`: 156 at 0.930 → 175 at 0.909).

### 5.3 Ceilings and floors fitted separately (blow-up and floor misses)

Same test, but the coefficient is fitted on NO legs only or YES legs only, so a feature may act on one tail without acting on the other. 120 cells (2 sides × 4 markets × 15 features): **none improves log loss at z ≤ −2; 11 worsen at z ≥ +2.** Best cell: points NO × `cs3`, ΔBrier −0.0007 (0.0004).

Baseline blow-up rates on real NO ceilings with `cp ≥ 0.90` (test rows): rebounds 4.9% (390 legs, `cp` 0.938, ask 0.944), assists 6.3% (367, 0.943, 0.948), threes 5.6% (481, 0.936, 0.940), points 6.4% (373, 0.935, 0.939).

| Side / market | Feature | c by fold | ΔBrier (SE) | ≥ 0.90 set: base → feature | Veto n, hit | Promo n, hit |
|---|---|---|---|---|---|---|
| NO rebounds | `orebsh` | −0.27 / −0.05 / −0.05 | +0.0007 (0.0006) | 390, 0.951 → 381, 0.948 | 27, 1.000 | 18, 0.944 |
| NO rebounds | `rim36` | −0.23 / −0.03 / −0.08 | +0.0004 (0.0008) | → 388, 0.951 | 16, 1.000 | 14, 1.000 |
| NO assists | `uast` | −0.26 / −0.06 / −0.25 | +0.0008 (0.0008) | 367, 0.937 → 372, 0.933 | 23, 0.957 | 28, 0.893 |
| NO assists | `ipa` | −0.10 / −0.06 / −0.08 | −0.0001 (0.0002) | → 360, 0.944 | 14, 0.786 | 7, 1.000 |
| NO threes | `x3zone` | −0.07 / 0.02 / −0.05 | +0.0001 (0.0002) | 481, 0.944 → 486, 0.949 | 14, 0.857 | 19, 1.000 |
| NO points | `cs3` | 0.06 / 0.12 / 0.18 | −0.0007 (0.0004) | 373, 0.936 → 383, 0.927 | 23, 0.913 | 33, 0.818 |
| YES rebounds | `rim36` | 0.14 / 0.09 / 0.07 | 0.0000 (0.0002) | 228, 0.939 → 241, 0.942 | 9, 0.889 | 22, 0.955 |
| YES rebounds | `orebsh` | −0.28 / −0.04 / −0.06 | +0.0013 (0.0010) | → 228, 0.930 | 20, 0.950 | 20, 0.850 |
| YES assists | `drive36` | −0.35 / −0.19 / 0.01 | +0.0014 (0.0011) | 156, 0.930 → 158, 0.937 | 13, 0.923 | 15, 1.000 |
| YES threes | `x3zone` | 0.24 / 0.04 / −0.08 | +0.0016 (0.0007) | 85, 0.918 → 91, 0.945 | 8, 0.750 | 14, 1.000 |
| YES points | `cs3` | −0.34 / −0.02 / −0.15 | +0.0020 (0.0010) | 89, 0.888 → 102, 0.882 | 5, 1.000 | 18, 0.889 |

The offensive-rebound-share veto on real rebound ceilings removed 27 legs at the 0.90 bar and **all 27 won**. At the 0.85 bar it removed 36 legs that hit 0.833 and added 18 that hit 0.722. That is not a usable veto.

### 5.4 Real Dabble NBA legs (baseline only)

`research/freebuff_runs/dabble_hedge_legs.csv` holds 321 graded NBA legs on 16 dates (Oct 21 – Dec 11) [V].

| Slice | n | Hit rate | Mean model p |
|---|---:|---:|---:|
| All NBA legs | 321 | 0.586 | 0.625 |
| Less | 274 | 0.580 | 0.628 |
| More | 47 | 0.617 | 0.607 |
| Threes | 178 | **0.551** | 0.639 |
| Assists | 42 | 0.548 | 0.620 |
| Points + rebounds + assists | 45 | 0.622 | 0.607 |
| p in 0.60–0.70 | 210 | 0.590 | 0.646 |
| p below 0.60 | 96 | 0.542 | 0.563 |

Real Dabble NBA legs ran 3.9 points under the model, and threes legs 8.8 points under (binomial SE about 3.7 points for threes; not date-clustered). Only 78 of the 321 legs join to a feature row, too few to fit anything. The Tier-1 threes Dabble cells (§4.2) show no proxy that would have closed this gap.

### 5.5 Proxy validity against the paid snapshot (same-date cross-section, not a backtest)

250 of 256 players with ≥ 300 local minutes matched to Basketball Index by name:

| Free PBP proxy | Paid column | Pearson r |
|---|---|---:|
| `uast` | `Overall Shot Creation` | 0.912 |
| `drive36` | `Rim Shot Creation` | 0.821 |
| `cs3` | `Overall Shot Creation` | −0.826 |
| assists per 36 | `Passing Creation Volume` | 0.939 |
| implied potential assists per 36 | `Passing Creation Volume` | 0.943 |
| `uast` | `On-Ball Gravity` | 0.627 |
| `rim36` | `Rim Shot Creation` | 0.391 |

Plain assists per 36 already tracks paid passing volume at 0.94; the potential-assist proxy adds 0.004. The free proxies are close stand-ins for the paid creation grades, and those stand-ins added nothing over production.

## 6. Retrospective: today's Dyson Daniels and Naz Reid ceilings

Local data supports a pregame view only. There is no Dec 26 box score or settlement for CHA@ATL in the files I could read, so the busts themselves are taken from the brief, not verified. Local history ends Dec 20 (ATL) and Dec 21 (CHA), 23 games each. Legs: Daniels REB 12+ NO (ask 0.85, pool `cal` 0.872, on 8 tickets), Reid REB 14+ NO (ask 0.89, pool `cal` 0.890, on 2 tickets) [V from `research/nba_specialist/audit_2026-12-26/`].

| | Daniels 12+ | Reid 14+ |
|---|---:|---:|
| Projected minutes / baseline mean rebounds | 31.8 / 7.81 | 34.4 / 8.95 |
| B0 probability of the ceiling being hit | 0.128 | 0.099 |
| Production pool probability (1 − `cal`) | 0.128 | 0.110 |
| Season frequency in local games | 2 of 23 (0.087) | 3 of 23 (0.130) |
| Last 10 local games | 1 of 10 | **3 of 10** |
| Last-10 minutes vs season | 33.1 vs 31.8 | **36.3 vs 32.6** (43 and 37 in the last two) |
| Offensive-rebound share (z) | **0.388 (+1.8)** | 0.152 (−1.4) |
| B0 with the Tier-1 `orebsh` coefficient | 0.193 | 0.071 |

- **Daniels.** The only flag is his offensive-rebound share (75 of 186 rebounds). Applying the Tier-1 coefficient lifts the hit probability from 0.128 to 0.193, which would put the NO at 0.807, below its 0.85 ask. Against production the effect shrinks to almost nothing: with the coefficient fitted on real NO rebound legs (latest fold, −0.05 per SD) his NO moves only from 0.872 to about 0.862 (hand arithmetic; the calculator call was blocked), still above the 0.85 bar. The vetoes that the real-leg ceiling fit did issue at the 0.90 bar were 27 legs that all won (§5.3). Not a veto.
- **Reid.** The tracking proxies point the wrong way (low offensive-rebound share says "safer"). What stood out was role drift: minutes up 3.7 per game over ten games and three 14+ games in that span, against a price implying about 11%. That is a minutes and recency signal (CLA-011 territory), not opportunity quality.
- Two legs are an anecdote. Neither justifies a rule.

## 7. True tracking features: formulas for when data exists

All windows end the day before the slate (`DateTo = slate_date_et − 1`). Field names follow the catalog and `nba_api` docs [R]; validate headers on the first successful pull.

| ID | Feature | Formula |
|---|---|---|
| NBA-01 | `reb_chance36` | `36 · Σ REB_CHANCES / Σ MIN` |
| NBA-01 | `reb_conv` | `(Σ REB + k·conv_pos) / (Σ REB_CHANCES + k)`, k = 60 chances, `conv_pos` = position mean as of date |
| NBA-01 | `x_reb` | `proj_min/36 · reb_chance36 · reb_conv`; residual feature `log(x_reb / mu_reb)` |
| NBA-02 | `uncontested_share` | `Σ uncontested REB / Σ REB`, shrunk with k = 40 rebounds; separate offensive and defensive |
| NBA-03 | `pa36`, `ast_per_pa` | `36 · Σ POTENTIAL_AST / Σ MIN`; `(Σ AST + k·league) / (Σ POTENTIAL_AST + k)`, k = 80 |
| NBA-03 | `ast_per_pass` | `Σ AST / Σ PASSES_MADE`, k = 400 passes |
| NBA-03 | `ast_luck` | `ast_per_pa(last 10) − ast_per_pa(season)`; expect mean reversion, test sign |
| NBA-04 | `wo3a36`, `wo_share` | `36 · Σ FG3A(6+ ft) / Σ MIN`; `Σ FG3A(6+ ft) / Σ FG3A`, k = 40 attempts |
| NBA-05 | `opp_zone_3a` | as `x3zone`, with CTG `Corner Three` / `Non Corner` frequencies from the latest eligible snapshot (forward only) |
| NBA-06 | `drives36`, `paint_touch36`, `drive_fta` | per-36 rates; `Σ DRIVE_FTA / Σ DRIVES`, k = 100 drives |
| NBA-07 | `bbi_creation` | BBI `Overall Shot Creation`, `Rim Shot Creation`, `Self-Created Shot Making Efficiency` under CLA-047 rules A1–A12 (forward only) |
| NBA-10 | `ctg_usage` | CTG `Usage`, `AST%`, `AST:Usg` under the CLA-048 as-of loader (forward only) |

Keep missing values missing. Store numerator, denominator, source tier and capture time with every value.

## 8. Resilient collector specification

Web access was withheld in this session, so endpoint behaviour is from repo notes [R], not a live call.

**Design, driven by the W56 failure (long historical windows timed out; short samples worked):**

1. **One date per request.** `leaguedashptstats` with `DateFrom = DateTo = d`, `PerMode=Totals`, `PlayerOrTeam=Player`, for `PtMeasureType` ∈ {Rebounding, Passing, Drives, Possessions, CatchShoot, PullUpShot}. Six calls per date; about 1,000 calls per season. Never request a season-to-date window for a past date.
2. **Second route per game:** `boxscoreplayertrackv3?GameID=` (touches, passes, rebound chances) and `boxscoresummaryv2` (officials). Reconcile the two routes; disagreement above 1% blocks the date.
3. **Not derivable per date:** `leaguedashplayerptshot` (closest-defender ranges) and `leaguehustlestatsplayer` are fetched with the same single-date window. If the endpoint ignores the date window [U], snapshot cumulative totals daily and difference consecutive snapshots.
4. **Transport:** one connection, sequential, 2.5 s between calls plus jitter; connect timeout 5 s, read timeout 45 s; retries at 5, 20, 60, 180 s; circuit breaker after three consecutive failures (sleep 20 minutes, then resume); hard budget of 40 minutes per run.
5. **Ledger:** append-only `manifest.jsonl` with params, status, bytes, sha256, `fetched_at_utc`, attempt count. Bodies are content-addressed and never overwritten. A run resumes from the manifest.
6. **Validation:** assert `resultSets[0].headers` against a pinned list per measure; row count ≥ players who logged minutes that date; Σ rebounds equals the box score.
7. **Point-in-time rule:** a row for date *d* is usable for slates on *d + 1* or later, and only if `fetched_at_utc` is before the decision time. Backfilled rows carry `backfilled = 1`.

**Fallback ladder (each row carries `source_tier` and `is_proxy`):**

| Tier | Source | Gives | Label |
|---|---|---|---|
| T0 | NBA Stats tracking (above) | True NBA-01…04, 06 | `is_proxy = 0` |
| T1 | NBA liveData PBP JSON per game [U] | Shot distance, coordinates, assist and rebound actors, substitutions for on-court sets | `PBP_PROXY` |
| T2 | ESPN summary (local, verified here) | Everything in §3.4 | `PBP_PROXY` |
| T3 | SportsDataverse `espn_nba_pbp` releases [R] | Same as T2 for 2023–25 | `PBP_PROXY`, `backfilled = 1` |

A proxy never fills a true-tracking column. If T0 is missing, the T0 columns stay null.

## 9. Proposed shadow-output schema

One row per `slate_date_et × event_id × player_id × market × threshold × side`, append-only, written to `research/nba_tracking/shadow/cla067_shadow_{date}.jsonl`. Nothing reads it for selection.

| Field | Type | Note |
|---|---|---|
| `schema_version` | str | `cla067.v1` |
| `decision_ts_utc`, `slate_date_et`, `event_id`, `player_id`, `player`, `team`, `opp` | | keys |
| `market`, `threshold`, `side`, `ticker` | | leg |
| `ask`, `model_p`, `cal_p` | float | existing baseline at decision time |
| `source_tier`, `is_proxy`, `through_date`, `fetched_at_utc`, `backfilled` | | provenance |
| `f_*` (one per §3.4 / §7 feature), `n_*`, `d_*` | float | value, numerator, denominator |
| `z_*`, `coef_version`, `p_shadow` | float | standardised value, frozen coefficient set, adjusted probability |
| `flag_floor_veto`, `flag_ceiling_veto`, `flag_reason` | bool, str | `p_shadow` crosses the tier bar while `cal_p` does not |
| `tail_rate_l10`, `min_l10_minus_season` | float | recency diagnostics (§6) |
| `protected_picks_on`, `slip_legs` | bool, int | must be `true` and `16` where applicable |
| `result`, `actual`, `graded_at_utc` | | filled after settlement |

## 10. Freebuff backtest jobs

| Job | Scope | Gate |
|---|---|---|
| **J1 Collector** | Build §8. Backfill 2026-27 by single-date windows, then 2025-26. Deliver manifest, header assertions, reconciliation report | ≥ 95% of dates complete; box reconciliation within 1% |
| **J2 True-tracking backtest** | §7 features vs production `cp` and vs closing market. Folds: train 2025-26 → test 2026-27 to date; plus expanding monthly folds inside 2026-27. Primary cells fixed in advance: rebounds × `reb_conv`, assists × `ast_per_pa`, threes × `wo3a36` | §11 criteria. Use a market baseline with a verified gradient; the Student-t fitter in 18 `fbq*.py` files has a sign error (CLA-032 §2) |
| **J3 On-court rebound chances from PBP** | Reconstruct on-court sets from substitutions (infer period-start lineups), count misses while on court, on `summary_slim` 2025-26 and 2026-27 | Same as J2; stop if lineup reconstruction fails on > 5% of periods |
| **J4 Re-score this report in Python** | Reproduce §4–§5 from `feat.jsonl`; add a date-block bootstrap and a permutation placebo (shuffle feature within date); extend the real-leg panel as dates accrue | Confirms or overturns the nulls; no promotion from J4 alone |
| **J5 Paid-feed forward test** | Daily CTG and BBI snapshots under CLA-047 A1–A12 and the CLA-048 loader; evaluate `opp_zone_3a`, `bbi_creation`, `ctg_usage` | ≥ 30 slate dates of snapshots before any scoring |
| **J6 Ceiling recency diagnostic** | `tail_rate_l10`, `min_l10_minus_season` on NO ceilings in the real-leg panel | Diagnostic only; coordinate with CLA-011 to avoid a duplicate |

Do not re-test: referee-crew multipliers, pregame foul-trouble risk, opponent FT-rate modifiers (CLA-021 §11, CLA-022, and §4–§5 here), and FBQ-662's box-proxy grid.

## 11. Promotion and rejection criteria

**Promote a feature from shadow to a selection input only if all hold, on real legs against production `cp`:**

1. ≥ 30 forward slate dates and ≥ 1,500 graded legs in the target market, collected after the coefficient was frozen.
2. ΔBrier and Δlog loss both negative with a date-block bootstrap 95% interval excluding zero, and Benjamini–Hochberg q ≤ 0.05 across every cell tested.
3. A permutation placebo (feature shuffled within date) loses the gain.
4. For floors: the vetoed legs hit at least 3 points below the kept legs, and the kept ≥ 0.90 set hits ≥ 0.90 with its interval's lower bound ≥ 0.88.
5. For ceilings: the vetoed legs' blow-up rate is at least 1.5× the kept legs'.
6. For Dabble: hit rate of the selected legs rises by ≥ 2 points at equal or larger volume, and promoted legs hit at or above the confidence bar.
7. True-tracking columns only from tier T0 with `is_proxy = 0`.

**Reject (stop collecting evidence) if any holds:** the interval for ΔBrier excludes an improvement of 0.0005 after 30 dates; the sign of `c` flips between consecutive monthly folds; promoted legs hit below the bar (as in §4.3 item 4); or coverage of the feature is under 70% of legs.

**Already rejected on today's evidence:** `rebpool`, `ipa`, `astpool`, `x3zone`, `x3flat`, `pf36`, `early`, `oppftr`, `pfxftr`, `ref`.

## 12. Text-only wiring diffs for OpenCode

Not applied. Line anchors marked [V] were read this session; everything else must be located by OpenCode.

```diff
--- a/research/ideas/data_dig/collect_feeds.py
+++ b/research/ideas/data_dig/collect_feeds.py
@@ def collect_nba_stats_pbp(start: str, end: str) ...      # [V] line 509
+PT_MEASURES = ["Rebounding", "Passing", "Drives", "Possessions", "CatchShoot", "PullUpShot"]
+PT_HEADERS_PIN = RAW / "nba_stats" / "tracking" / "headers_pin.json"
+
+def collect_nba_tracking(start: str, end: str) -> pd.DataFrame:
+    """Single-date leaguedashptstats pulls. Append-only, resumable, header-pinned."""
+    rows = []
+    done = load_manifest(RAW / "nba_stats" / "tracking" / "manifest.jsonl")
+    breaker = CircuitBreaker(max_fail=3, cool_off_s=1200, budget_s=2400)
+    for d in daterange(start, end):
+        for m in PT_MEASURES:
+            key = f"{d.isoformat()}|{m}"
+            if key in done or not breaker.allow():
+                continue
+            url = ("https://stats.nba.com/stats/leaguedashptstats?"
+                   f"DateFrom={d:%m/%d/%Y}&DateTo={d:%m/%d/%Y}&PtMeasureType={m}"
+                   "&PlayerOrTeam=Player&PerMode=Totals&Season=2026-27"
+                   "&SeasonType=Regular+Season&LeagueID=00&LastNGames=0&Month=0"
+                   "&OpponentTeamID=0&PORound=0&TeamID=0")
+            try:
+                status, body = http_get(url, headers=NBA_STATS_HEADERS, timeout=45)
+                blob = json.loads(body)
+                assert_headers(blob, m, PT_HEADERS_PIN)          # fail closed on drift
+                save_bytes(RAW / "nba_stats" / "tracking" / m / f"{d.isoformat()}.json", body)
+                append_manifest(key, url, status, body)          # sha256, bytes, fetched_at_utc
+                rows += flatten_result_set(blob, date=d, measure=m)
+                breaker.ok()
+            except Exception as e:
+                log({"ok": False, "kind": "nba_tracking", "key": key, "error": f"{type(e).__name__}: {e}"})
+                breaker.fail()
+            time.sleep(2.5 + random.random())
+    return pd.DataFrame(rows)
@@ def main():                                               # [V] line 639
-                    choices=["all", "injuries", "scoreboards", "nba_pbp", "ncaab_pbp", "nfl_espn", "nhl", "nba_stats", "nflverse"])
+                    choices=["all", "injuries", "scoreboards", "nba_pbp", "ncaab_pbp", "nfl_espn", "nhl", "nba_stats", "nba_tracking", "nflverse"])
+    if args.stage == "nba_tracking":                          # never part of "all"
+        write_df(collect_nba_tracking(args.start, args.end), f"nba_tracking_{args.start}_{args.end}.parquet")
```

```diff
--- /dev/null
+++ b/research/nba_tracking/build_tracking_features.py
+"""CLA-067 features. Research only. Reads parquet/JSON; never a database."""
+def asof_features(player_id, slate_date_et, decision_ts_utc, ledger):
+    rows = ledger[(ledger.date < slate_date_et) & (ledger.fetched_at_utc <= decision_ts_utc)]
+    # §7 formulas; return value, numerator, denominator, source_tier, is_proxy, through_date
+def write_shadow(rows, slate_date_et):
+    # append-only JSONL per §9; refuse to write if protected_picks_on is False for any Kalshi row
+    # or if slip_legs != 16 for any Dabble row
```

```diff
--- a/research/freebuff_runs/ext007_free_sources_pipeline.py
+++ b/research/freebuff_runs/ext007_free_sources_pipeline.py
@@ def probe_nba_stats():                                     # [V] line 158
-        r = requests.get(url, headers=headers, timeout=25)
+        r = requests.get(url, headers=headers, timeout=(5, 45))   # connect, read
+        # probe one single-date leaguedashptstats window as well; record latency and headers hash
```

Production hook (location not verified): after the daily pool is built, call `write_shadow` with the pool rows. It must not return anything to the selector.

## 13. Operating constraints kept

- **Protected Picks stay on for every Kalshi parlay.** The shadow writer refuses a Kalshi row with `protected_picks_on = false`.
- **Dabble slips stay at exactly 16 legs.** A shadow veto never shortens a slip; it nominates a replacement leg.
- **If a safer ceiling rung is capped, switch players.** Never move to a tighter rung on the same player. Example: if Daniels REB 14+ NO is at its exposure cap, the next leg comes from another player, not from Daniels REB 12+ NO.
- No feature in this report alters selection, sizing or pricing.

## 14. What is not established

1. The true tracking features are untested. A null for a PBP proxy is not a null for `REB_CHANCES` or `POTENTIAL_AST`.
2. Local summaries cover about 75% of games, so "prior games" state is incomplete and features are noisier than a full history would give.
3. Rows are conditioned on the player logging minutes. DNP and early-exit risk for YES floors is outside this test.
4. Tier 2 has 11 test dates. Its intervals are wide enough to hide an effect of about ±0.001 Brier.
5. Clustered SEs here under-cover (§4.3 item 5). Treat every z-score as optimistic; J4 replaces them with a bootstrap and a placebo.
6. Tier 1 rungs are priced by B0, not by a market. B0's points tail is miscalibrated.
7. Shrinkage constants and the conversion rates inside `ipa` (0.36, 0.65, 0.42) are assumptions, not estimates.
8. NBA Stats endpoint behaviour, the single-date window on shot-defender and hustle endpoints, and the liveData PBP route are unverified in this session.
9. The Dec 26 outcomes for Daniels and Reid were not verified locally.

## Appendix — artifacts

All under `research/claude_architect/reports/CLA-067_scripts/`:

| File | Content |
|---|---|
| `pg.jsonl` | 344 games: box lines plus PBP proxy counts per player and team |
| `feat.jsonl` | 2,927 eligible player-games: baseline means, actuals, 15 features |
| `res_reb.jsonl`, `res_ast.jsonl`, `res_tpm.jsonl`, `res_pts.jsonl` | Tier 1: one row per region × feature, with fold coefficients and calibration bins |
| `res_tier2_real_legs.jsonl` | Tier 2: one row per market × feature |
| `res_tier2_by_side.jsonl` | §5.3: one row per side × market × feature (`q04` with a side filter and unsigned `z`) |
| `q01`–`q04` `*.jq`, `reproduce.sh` | The jq programs and the order they were run in |

Reproducibility caveat: the runner blocks `jq -f`, so the programs were run as inline one-liners. The `q01`–`q04` files are copies typed after the runs and were **not executed from file**; `reproduce.sh` was not executed either. If a re-run from those files differs from the stored `res_*.jsonl`, trust the stored results and diff the program text. The §5.4 Dabble profile, the §5.5 correlations and the §6 player numbers came from one-off inline queries that are not saved.
