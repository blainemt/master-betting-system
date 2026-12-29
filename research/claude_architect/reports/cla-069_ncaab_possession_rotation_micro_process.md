# CLA-069 — NCAAB possession and rotation micro-process backtest: transition frequency, foul matchups and bench stability

Worker 4, 2026-12-26. Research and spec only. Nothing here was wired, placed, committed or pushed.

## 0. Read this first

**What was run.** A real offline backtest on the 2026-27 season: 2,757 ESPN game summaries on disk (`data/cbb/summaries/`, Nov 1 to Dec 23, 2026), their play-by-play, player box scores and DraftKings closing lines. Every feature is built from games on strictly earlier days. Test folds are chronological, five weekly blocks from Nov 23 to Dec 23.

**What was not run, and why.**

| Not run | Reason |
|---|---|
| Multi-season walk-forward on `data/cbb/participation.parquet` and `player_box_2023..2027.parquet` | This worker has no Python or DuckDB (both refused). The parquet files could not be opened. The same player-box fields were taken from the ESPN summaries for 2026-27 only. Job F01 (§11) covers the other seasons |
| Possession reconstruction for 2022-23 to 2025-26 | No play-by-play for those seasons is on disk. `research/cbb/collect.py` fetches schedule, team box, player box and rosters, not play-by-play. Job F02 covers it |
| Any backtest that uses the KenPom feed | It is one snapshot captured 2026-12-26 17:25 UTC. It was used once, as a cross-sectional measurement check (§3.3), never as a pregame feature |
| Tests against real prop or ladder prices | No NCAAB player-prop lines or readable Kalshi NCAAB ladders are on disk. Legs are fixed rungs around the DraftKings close or around a player's own prior mean. Results measure hit rate and calibration, not edge against a price |
| CLA-061 | Still queued, so there is nothing to extend. This report extends CLA-025, CLA-044 and CLA-051 |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report or file; [H] hypothesis.

**Tooling.** Everything was computed with inline `jq`. Program text and outputs are in `research/claude_architect/reports/CLA-069_scripts/` (§Appendix).

## 1. Bottom line

1. **Free play-by-play reconstructs possessions well enough.** Reconstructed possessions match the box-score formula with r = 0.932 and a mean gap of 0.19 possessions; reconstructed points equal the final score in 99.9% of team-games [M]. Team possession length tracks KenPom Tempo at r = −0.93 and free-throw rates track KenPom at r = 0.95 [M].
2. **A charted-transition scraper is not justified.** The free transition measure has split-half reliability 0.70 at 13.6 games per team, the same as free-throw rate, and barely moves between an 8-second and a 10-second rule (r = 0.957) [M]. Transition share also correlates −0.82 with offensive possession length at team level [M], so a cleaner label adds little that tempo does not carry.
3. **No feature in NCAAB-01 to NCAAB-05 improves leg probabilities out of sample.** Across 151 feature-by-leg-family ablations, none lowered the Brier score by more than one standard error; 97 raised it by more than two [M]. With all features added to a linear baseline, the Brier score was worse in 11 of 13 leg families [M].
4. **The fast-offence versus tempo-suppressor interaction is real but tiny.** It explains 0.26% of the variance in realised transition share and shows no effect on any of 13 leg families (all |z| < 2) [M].
5. **Foul matchups are additive and weak.** Offence and opponent free-throw rates combine to r = 0.33 with the realised rate, about 7% of its variance; multiplicative and additive forms are indistinguishable [M]. One lead survives as a lead only: team-total floors hit 0.9 pp more per SD of free-throw matchup (z = 2.3), consistent with CLA-025's finding that free throws lower variance.
6. **Bench instability does not persist; bench depth matters.** A team's rolling SD of bench share predicts the next game's deviation at r = 0.14 [M]. Rotation overlap and starter changes predict nothing. But the count of players averaging 10+ minutes raises a starter's minutes-floor hit rate by 1.6 pp per SD (z = 4.8, passes a Bonferroni cut) [M].
7. **Blowouts drive bench minutes.** Bench share deviation correlates 0.41 with final margin and 0.26 with the pregame spread [M]. The pregame spread already captures this: the top spread tercile hits the minutes floor 89.1% against 93.4–93.9% elsewhere [M].
8. **One apparent finding was an artefact, and the report shows how it was caught.** Expected transition share looked like a strong veto on player points floors (z = 4.3, then 5.4). With the spread as a continuous control it fell to z = 1.5 (§8). Tercile controls leave residual confounding with favourite status.
9. **Protected floors: the baseline is already calibrated at 90%, and these features create false 95s.** Baseline 90–95% cells realised 92.1% against 92.4% stated on player points floors. Feature cells stated at 95%+ realised 1.8 pp below their label on average, in 99 of 110 cases [M].
10. **Decision.** Ship a shadow table with five columns (§10). Reject the interaction term, rolling bench SD, rotation overlap, starter changes and the transition feature as probability inputs. No change to any live rung, gate or stake.

## 2. Data

### 2.1 Sources actually read [M]

| Source | Use | Rows |
|---|---|---|
| `data/cbb/summaries/*.json` | Play-by-play (`plays`), team box, player box | 2,757 final games; 10 have no plays |
| `reports/CLA-044_scripts/analysis_2027.jsonl` | Day, D1 flag, DraftKings closing spread and total, final score | 2,757 games, 2,233 lined D1 |
| `reports/CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` | Cross-sectional check only | 365 teams |
| `research/discovery/niche_micro_stats_catalog.md` | Catalog NCAAB-01 to NCAAB-06 | — |

### 2.2 Sample

| Stage | Count |
|---|---|
| Games with play-by-play for both teams and a row in the game table | 2,746 |
| Days | 53 |
| D1 lined games where both teams have 3+ prior games | 1,730 (first on Nov 9) |
| Test-window games (Nov 23 to Dec 23, 31 days) | 1,283 |
| Qualifying player-games (prior mean 24+ minutes, 8+ points, started 60%+, 5+ prior games) | 7,590; 6,810 in the test window |

### 2.3 Unavailable locally

Historical play-by-play before 2026-27; historical KenPom; NCAAB player-prop lines; Dabble NCAAB legs (`research/freebuff_runs/dabble_hedge_legs.csv` has none); Barttorvik or Synergy charted possession types. No result below depends on any of them.

## 3. Possession reconstruction

### 3.1 Algorithm

Each ESPN play is classed by `type.text`:

| Class | Types |
|---|---|
| S (shot) | `JumpShot`, `LayUpShot`, `DunkShot`, `TipShot` |
| F (free throw) | any type containing `FreeThrow` |
| T (turnover) | any type containing `Turnover` |
| O, D | `Offensive Rebound`, `Defensive Rebound` |
| L | `Steal` |
| ignored | `Block Shot`, fouls, substitutions, timeouts, jump balls, `Dead Ball Rebound` |

Elapsed time is `(period − 1)·1200 + 1200 − clock` in regulation and `2400 + (period − 3)·300 + 300 − clock` in overtime. When a steal precedes its turnover at the same clock, the two are swapped.

A **possession** is a maximal run of consecutive classed plays by one team inside one period. Its start type and start time:

| Start type | Rule | Start time |
|---|---|---|
| P | first possession of a period | period start |
| D | run opens with a defensive rebound | that rebound |
| L | run opens with a steal | that steal |
| M | previous run ended in a made shot or made free throw | that make |
| X | anything else (dead-ball turnover, missing rebound) | previous run's last play |

`first_action` is the time from start to the first shot, free throw or turnover. Possession length is the time from start to the run's last play, kept when between 0 and 60 seconds.

**Transition possession:** start type D or L and `first_action ≤ 10` seconds. An 8-second variant and an early-offence-after-make count (start M, `first_action ≤ 7`) are also stored.

### 3.2 Validation against the box score [M]

| Check | Value |
|---|---|
| Team-games | 5,492 (5,256 without overtime) |
| Mean reconstructed possessions | 70.06 |
| Mean box formula `FGA − ORB + TOV + 0.475·FTA` | 70.25 |
| Gap: mean, SD | −0.19, 2.35 |
| Correlation | 0.932 |
| Reconstructed points equal final score | 99.91% of team-games |
| Transition share, 10 s rule: mean, SD across team-games | 24.6%, 8.5 pp |
| Transition share, 8 s rule | 20.8% |
| Game-level correlation of the 8 s and 10 s shares | 0.957 |
| Live-ball starts (D or L) | 45.1% of possessions |
| Early offence after a make | 2.6% of possessions |
| Mean possession length, SD | 16.10 s, 2.16 s |
| Points per possession: transition, other | 1.169, 1.036 |

### 3.3 Cross-check against the KenPom snapshot [M]

Each team's last as-of value (through its final game before Dec 24) against the Dec 26 snapshot, 365 teams. This checks the measurement. It is not a backtest.

| Reconstructed | KenPom column | r |
|---|---|---|
| Mean of offensive and defensive possession length | `Tempo` | −0.929 |
| Offensive possession length | `Tempo` | −0.819 |
| Defensive possession length | `Tempo` | −0.374 |
| Transition share | `Tempo` | +0.597 |
| Offensive FTA/FGA | `off_FTRate` | 0.949 |
| Defensive FTA/FGA | `def_FTRate` | 0.945 |
| Bench share of minutes | `Bench` | 0.793 |

The snapshot has no possession-length or transition column, so NCAAB-05 cannot come from this feed at all. Team-level transition share and offensive possession length correlate −0.819: they are largely one construct.

### 3.4 Reliability [M]

Odd-game mean against even-game mean, 367 teams with 8+ games (13.6 on average). SB is the Spearman-Brown full-sample value.

| Team rate | Split-half r | SB |
|---|---|---|
| Offensive possession length | 0.751 | 0.858 |
| Bench share of minutes | 0.654 | 0.791 |
| Transition share allowed | 0.578 | 0.733 |
| Transition share, 8 s | 0.561 | 0.718 |
| Transition share, 10 s | 0.534 | 0.696 |
| Defensive possession length | 0.504 | 0.670 |
| FTA/FGA | 0.500 | 0.667 |
| Fouls per opponent possession | 0.428 | 0.599 |

Transition share is as reliable as free-throw rate, a box-score statistic nobody proposes to chart.

## 4. Feature formulas

All sums run over the team's games on strictly earlier days in the current season. `L.x` is the league rate over all team-games on earlier days. Shrinkage is `sh(num, den, k, L) = (num + k·L) / (den + k)`. A team needs 3 prior games.

### 4.1 Team as-of rates

| Feature | Formula |
|---|---|
| `tr_o` | `sh(Σ transition poss, Σ own poss, 150, L.tr)` |
| `tr_d` | `sh(Σ opp transition poss, Σ opp poss, 150, L.tr)` |
| `apl_o` | `sh(Σ own poss seconds, Σ own timed poss, 150, L.apl)` |
| `apl_d` | `sh(Σ opp poss seconds, Σ opp timed poss, 150, L.apl)` |
| `ftr_o` | `sh(Σ FTA, Σ FGA, 120, L.ftr)` |
| `ftr_d` | `sh(Σ opp FTA, Σ opp FGA, 120, L.ftr)` |
| `pfr` | `sh(Σ fouls committed, Σ opp poss, 150, L.pfr)` |
| `dfr` | `sh(Σ opp fouls, Σ own poss, 150, L.pfr)` |
| `bsh` | mean over prior games of `non-starter minutes / team minutes` |
| `bsd` | sample SD of that share over the last 6 prior games (3 needed) |
| `bsd_nb` | same, using only prior games with final margin under 20 |
| `n10m` | mean count of players with 10+ minutes |
| `jac` | mean over the last 5 consecutive-game pairs of `|R_g ∩ R_{g−1}| / |R_g ∪ R_{g−1}|`, `R` = players with 10+ minutes |
| `stc` | mean over the last 5 pairs of the number of starters not in the previous starting five |

### 4.2 Matchup features (team S against opponent O)

| Catalog | Feature | Formula |
|---|---|---|
| NCAAB-05 | `tr_exp` | `tr_o(S) · tr_d(O) / L.tr` |
| NCAAB-05 | `apl_exp` | `apl_o(S) + apl_d(O) − L.apl` |
| NCAAB-04 × 05 | `inter` | `(tr_o(S) − L.tr) · (apl_d(O) − L.apl)` |
| NCAAB-01 | `ft_mult` | `ftr_o(S) · ftr_d(O) / L.ftr` |
| NCAAB-01 | `opp_pfr` | `pfr(O)` |
| NCAAB-03 | `bsd`, `bsd_nb`, `jac`, `n10`, `bsh`, `stc` | team S values |
| NCAAB-03 | `cvmin` | player prior SD of minutes / prior mean minutes |

Game-level versions sum the two sides (`tr_sum`, `inter`, `ft_mult`, `pfr_sum`, `bsd_sum`, `n10_sum`, `bsh_sum`), average them (`apl_exp`), or take the minimum (`jac_min`). `apl_gap = |apl_o(home) − apl_o(away)|`.

### 4.3 Baseline controls

| Control | Formula |
|---|---|
| `fav` | minus the team's closing spread |
| `abs_spread` | absolute closing spread |
| `ou` | closing total |
| `imp_rel` | `ou/2 − spread/2` minus the team's prior mean points |
| `b` | leg-specific score: closing total (game legs), implied team total (team legs), `(mean − rung)/max(SD, 2)` (points floor), prior mean (other player legs) |

## 5. Process results

### 5.1 Do as-of rates predict the realised game? [M]

3,458 D1 team-games where both teams have 3+ prior games.

| Realised quantity | r, own rate | r, opponent rate | r, additive | r, multiplicative | RMSE, league mean | RMSE, additive | Variance explained [C] |
|---|---|---|---|---|---|---|---|
| Transition share | 0.372 | 0.268 | 0.462 | 0.461 | 0.072 | 0.063 | 23% |
| Possession length (s) | 0.559 | 0.227 | 0.588 | — | 2.091 | 1.663 | 37% |
| FTA/FGA | 0.234 | 0.234 | 0.325 | 0.330 | 0.159 | 0.153 | 7% |
| Fouls drawn per possession | 0.242 | 0.229 | 0.326 | 0.327 | 0.061 | 0.059 | 6% |

Offence controls pace more than defence does (0.559 against 0.227). For fouls the two sides contribute equally. The multiplicative form the catalog proposes for NCAAB-01 is no better than the additive one.

### 5.2 Fast offence against a tempo suppressor [M]

Correlation of the residual from the additive expectation with the interaction product:

| Residual | Product | r |
|---|---|---|
| Transition share | `(tr_o − L)(apl_d(opp) − L)` | −0.051 |
| Possession length | same | −0.017 |
| Transition share | `(tr_o − L)(tr_d(opp) − L)` | +0.055 |
| FTA/FGA | `(ftr_o − L)(ftr_d(opp) − L)` | +0.028 |

With 3,458 rows the unclustered standard error is 0.017, so −0.051 is about three standard errors. The sign says the suppressor wins slightly more than additivity predicts. The size is r² = 0.26%: about 0.2 transition possessions per game for a one-SD pairing (0.051 × residual SD 0.063 × 70 possessions) [C].

### 5.3 Does the market already hold it? [M]

Team points minus the implied team total, 3,456 lined team-games (mean +0.18):

| Feature | r with residual |
|---|---|
| `tr_exp` | +0.013 |
| `apl_exp` | −0.009 |
| `inter` | −0.004 |
| `ft_mult` | +0.019 |
| `opp_pfr` | +0.020 |

All inside ±0.02. The closing line carries the mean effect of every feature tested.

### 5.4 Bench minutes stability [M]

3,458 team-games; 972 ended with a margin of 20 or more.

| Measure | Value |
|---|---|
| Prior mean bench share against realised | r = 0.418 |
| Mean absolute deviation from the prior mean | 7.2 pp (7.4 non-blowout, 6.7 blowout) |
| Signed deviation: non-blowout, blowout | −5.2 pp, +2.1 pp |
| Signed deviation against final margin | r = 0.408 |
| Signed deviation against pregame absolute spread | r = 0.264 |
| Absolute deviation against prior SD (`bsd`) | r = 0.135 (0.185 in non-blowout games) |
| Absolute deviation against `bsd_nb` | r = 0.121 |
| Absolute deviation against rotation overlap | r = −0.080 |
| Absolute deviation against starter changes | r = 0.057 |
| Prior mean 10+ minute count against realised | r = 0.338 |
| `bsd` against `bsd_nb`; `bsd` against `jac` | 0.424; −0.403 |

Three readings. Bench share has a stable level per team. Its volatility is mostly not a team trait: last month's swings predict about 2% of this game's swing. And the prior mean is biased upward by November blowouts: bench share runs 5.2 pp under it in competitive games. Any feature built on a raw prior mean inherits that bias (§7.5).

## 6. Leg backtest design

### 6.1 Legs

| Family | Hit when | Role |
|---|---|---|
| `G_TOT_FL22`, `G_TOT_FL28` | total ≥ close − 22, − 28 | 90%+ and 95%+ protected floor |
| `G_TOT_CE22`, `G_TOT_CE28` | total ≤ close + 22, + 28 | ceiling; a miss is an upper-tail blow-up |
| `G_TOT_MORE` | total > close (pushes dropped) | Dabble-style More/Less |
| `T_PTS_FL14`, `T_PTS_CE14` | team points ≥ implied − 14; ≤ implied + 14 | team floor and ceiling |
| `T_PTS_MORE` | team points > implied | More/Less |
| `P_PTS_FL40` | points ≥ floor(0.4 × prior mean) | player protected floor |
| `P_PTS_CE15` | points ≤ ceil(prior mean + 1.5 × max(prior SD, 3)) | player ceiling |
| `P_PTS_MORE` | points > prior mean rounded to 0.5 | More/Less on a synthetic line |
| `P_MIN_FL8` | minutes ≥ prior mean − 8 | rotation target |
| `P_REB_FL50` | rebounds ≥ floor(0.5 × prior mean), prior mean 5+ | player floor |

Player legs exist only for players who appeared, which matches how a did-not-play leg voids. Starter status uses the prior start fraction, not the game's lineup.

### 6.2 Two baselines, two ablations

**Cell model.** Baseline cell = tercile or quintile of `b` × tercile of the spread control (cut points from the training window). Rate = cell hits shrunk toward the overall training rate with weight 30. Feature model = baseline cell × feature tercile, shrunk toward the baseline cell rate with weight 30.

**Linear model.** Ordinary least squares on the hit indicator with standardised regressors. Baseline regressors: `b, abs_spread` (game), `b, fav, abs_spread` (team), `b, fav, imp_rel, abs_spread, ou` (player). Each feature is added alone, then all together. Predictions are clipped to [0.02, 0.98].

### 6.3 Folds and inference

Train on all legs before the fold start; test on the next seven days. Fold starts: Nov 23, Nov 30, Dec 7, Dec 14, Dec 21. Every standard error is clustered by date (31 test days): for a mean of per-leg values `d`, `SE = sqrt(G/(G−1) · Σ_day (Σ_{legs in day} (d − d̄)/N)²)`. Linear-model coefficients are fit on the whole window from Nov 9 and their errors use the cluster sandwich over its game days (about 45).

Multiple testing: 151 cell ablations and 135 single-feature linear tests. A Bonferroni cut at 5% is |z| ≥ 3.6.

## 7. Leg results

### 7.1 Base rates in the test window [M]

| Family | Legs | Hit rate | Date-clustered 95% CI |
|---|---|---|---|
| `G_TOT_FL22` | 1,283 | 91.7% | 90.3 – 93.1 |
| `G_TOT_FL28` | 1,283 | 95.9% | 95.0 – 96.7 |
| `G_TOT_CE22` | 1,283 | 90.7% | 88.9 – 92.5 |
| `G_TOT_CE28` | 1,283 | 95.3% | 93.9 – 96.6 |
| `G_TOT_MORE` | 1,283 | 49.3% | 46.5 – 52.0 |
| `T_PTS_FL14` | 2,566 | 92.1% | 91.2 – 92.9 |
| `T_PTS_CE14` | 2,566 | 92.6% | 91.5 – 93.7 |
| `T_PTS_MORE` | 2,513 | 49.6% | 47.3 – 51.8 |
| `P_PTS_FL40` | 6,810 | 91.0% | 90.5 – 91.6 |
| `P_PTS_CE15` | 6,810 | 92.6% | 92.3 – 93.0 |
| `P_PTS_MORE` | 6,625 | 44.0% | 42.6 – 45.3 |
| `P_MIN_FL8` | 6,810 | 91.8% | 91.3 – 92.3 |
| `P_REB_FL50` | 2,434 | 90.6% | 89.4 – 91.8 |

Residual of the total against the close over all 1,730 games: mean +0.26, SD 16.8; 5th and 95th percentiles −26.5 and +26.5. Team residual SD 10.3. The upper tail is slightly fatter than the lower: a 22-point ceiling fails 9.3% of the time, a 22-point floor 8.3%.

### 7.2 Cell ablation, all 151 tests [M]

| Outcome | Count |
|---|---|
| Feature lowers Brier | 4 |
| … by more than one SE | 0 |
| Feature raises Brier by more than two SE | 97 |
| Feature lowers log loss | 2 |
| Feature raises log loss by more than two SE | 99 |
| Median Brier change | +0.00049 |
| Mean log-loss change | +0.0035 |
| Legs selected at 90%+: mean change in hit rate, feature against baseline | +0.06 pp (58 up, 58 down of 116) |
| Cells stated at 95%+ (100+ legs): realised minus stated | −1.8 pp on average; below stated in 99 of 110 |

### 7.3 Linear ablation, one feature at a time [M]

Coefficient in percentage points of hit rate per SD of the feature, with its date-clustered z. Only rows with |z| ≥ 1.85 are listed; the other 124 of 135 are smaller.

| Family | Feature | pp per SD | z | Walk-forward Brier change ± SE |
|---|---|---|---|---|
| `P_PTS_MORE` | `n10` | +2.20 | 5.08 | −0.0005 ± 0.0002 |
| `P_MIN_FL8` | `n10` | +1.64 | 4.80 | −0.0002 ± 0.0001 |
| `P_PTS_MORE` | `bsh` | +2.12 | 4.31 | −0.0005 ± 0.0002 |
| `P_PTS_MORE` | `bsd` | +2.00 | 3.39 | −0.0003 ± 0.0002 |
| `P_MIN_FL8` | `bsh` | +1.08 | 3.17 | −0.0001 ± 0.0000 |
| `P_PTS_CE15` | `bsd` | −0.74 | −2.75 | 0.0000 ± 0.0001 |
| `T_PTS_FL14` | `ft_mult` | +0.87 | 2.30 | −0.0001 ± 0.0001 |
| `G_TOT_CE22` | `apl_exp` | +2.18 | 2.03 | 0.0000 ± 0.0003 |
| `G_TOT_MORE` | `apl_exp` | −3.46 | −1.97 | −0.0003 ± 0.0011 |
| `P_MIN_FL8` | `bsd` | +0.75 | 1.93 | 0.0000 ± 0.0001 |
| `P_PTS_MORE` | `tr_exp` | +1.21 | 1.85 | 0.0000 ± 0.0002 |

Eight of 135 reach |z| ≥ 2 against about six expected by chance. Three pass the Bonferroni cut, all on bench depth.

Baseline coefficients for scale: on `P_PTS_FL40`, `fav` is +2.48 pp per SD (z = 6.6) and `abs_spread` −1.39 (z = −3.1). On `P_MIN_FL8`, `abs_spread` is −2.19 (z = −6.9). The spread is the strongest pregame variable in every player family.

### 7.4 Linear ablation, all features together [M]

| Family | Baseline Brier | Change with all features ± SE | Log-loss change ± SE |
|---|---|---|---|
| `G_TOT_FL22` | 0.0760 | +0.0008 ± 0.0003 | +0.0071 ± 0.0025 |
| `G_TOT_FL28` | 0.0397 | +0.0003 ± 0.0001 | +0.0031 ± 0.0019 |
| `G_TOT_CE22` | 0.0847 | +0.0010 ± 0.0005 | +0.0066 ± 0.0034 |
| `G_TOT_CE28` | 0.0453 | +0.0002 ± 0.0002 | +0.0025 ± 0.0025 |
| `G_TOT_MORE` | 0.2530 | +0.0037 ± 0.0016 | +0.0080 ± 0.0033 |
| `T_PTS_FL14` | 0.0734 | +0.0003 ± 0.0001 | +0.0028 ± 0.0011 |
| `T_PTS_CE14` | 0.0687 | +0.0008 ± 0.0002 | +0.0059 ± 0.0017 |
| `T_PTS_MORE` | 0.2519 | +0.0021 ± 0.0007 | +0.0044 ± 0.0013 |
| `P_PTS_FL40` | 0.0807 | +0.0004 ± 0.0001 | +0.0024 ± 0.0007 |
| `P_PTS_CE15` | 0.0680 | +0.0002 ± 0.0001 | +0.0012 ± 0.0008 |
| `P_PTS_MORE` | 0.2434 | −0.0002 ± 0.0005 | −0.0003 ± 0.0010 |
| `P_MIN_FL8` | 0.0749 | 0.0000 ± 0.0002 | +0.0015 ± 0.0016 |
| `P_REB_FL50` | 0.0857 | +0.0013 ± 0.0004 | +0.0096 ± 0.0025 |

Worse in 11 of 13, unchanged in one, better but inside one SE in one.

### 7.5 Reading the bench-depth result

`n10` and `bsh` are the only features that pass a strict cut, and only on two families: the minutes floor and More/Less against the player's own prior mean. Both families use a raw prior mean as their reference. §5.4 shows that prior means are distorted by November blowouts, and deep-bench teams are the ones whose starters sat most in those games. So the likely mechanism is a biased reference, not new information about tonight [H]. On `P_PTS_FL40`, where the rung is far from the mean, `n10` is +0.15 pp (z = 0.5).

That makes bench depth a correction for our own projection, to be tested against a blowout-adjusted mean (job F03), and not a factor to price against a market line.

### 7.6 Protected floors at 90%+ [M]

Walk-forward linear model. "Selected" means the model's probability is at least the threshold.

| Family | Baseline ≥ 0.90: legs, hit | All features ≥ 0.90: legs, hit | Baseline ≥ 0.95: legs, hit | All features ≥ 0.95: legs, hit |
|---|---|---|---|---|
| `P_PTS_FL40` | 5,222, 92.3% | 4,578, 92.3% | 168, 92.3% | 457, 94.5% |
| `P_MIN_FL8` | 5,602, 92.7% | 4,939, 93.3% | 350, 95.1% | 1,040, 94.1% |
| `P_REB_FL50` | 1,606, 91.3% | 1,411, 90.8% | 163, 88.3% | 343, 89.8% |
| `T_PTS_FL14` | 2,325, 92.2% | 2,175, 92.1% | 247, 94.3% | 471, 93.0% |
| `G_TOT_FL22` | 1,272, 91.7% | 1,155, 91.6% | 2, — | 151, 88.1% |
| `G_TOT_FL28` | 1,282, 95.9% | 1,278, 95.8% | 1,015, 96.0% | 987, 95.6% |

Coverage falls by 0 to 12% of legs and the hit rate moves by −0.6 to +0.6 pp. The features do not make the 90% set safer. At the 95% line the feature model selects more legs in five of six families, and its selected sets realise 88–96%, below the 95% label in five of six.

Calibration of the cell baseline on `P_PTS_FL40`: stated 88.3% realised 88.0% (1,768 legs); stated 92.4% realised 92.1% (4,843); stated 95.1% realised 94.3% (70). With `tr_exp` cells added: stated 96.0% realised 91.9% (530 legs).

On game totals even the baseline's top cell is overconfident: stated 96.0%, realised 91.0% (210 legs). No pregame split of a 22-point total floor is safely above 92%. A 95% floor needs the 28-point rung.

### 7.7 Blow-up and upper-tail misses [M]

| Family | Miss rate | Largest single-feature effect | z |
|---|---|---|---|
| `G_TOT_CE22` | 9.3% | `apl_exp` +2.18 pp per SD (longer possessions, fewer blow-ups) | 2.0 |
| `G_TOT_CE28` | 4.7% | `n10_sum` −0.83 | −1.5 |
| `T_PTS_CE14` | 7.4% | `bsh` −0.92 | −1.6 |
| `P_PTS_CE15` | 7.4% | `bsd` −0.74 (unstable bench, more blow-ups) | −2.8 |

Neither survives multiplicity, and neither improves the walk-forward Brier score. The control that does matter for player ceilings is already in the baseline: `imp_rel` −1.64 pp per SD (z = −4.6). A team implied to score well above its average produces more individual blow-ups.

### 7.8 Dabble More/Less [M]

Picks take the side with cell probability above 0.5.

| Family | Baseline pick hit rate | Range across feature models | Best feature, gap ± SE |
|---|---|---|---|
| `G_TOT_MORE` | 49.9% | 47.6% – 51.8% | `n10_sum` +1.9 pp ± 1.0 |
| `T_PTS_MORE` | 49.9% | 47.4% – 49.9% | none above baseline by more than 0.1 pp |
| `P_PTS_MORE` | 55.3% | 54.0% – 55.1% | none above baseline |

Against a real closing total, no feature picks sides better than a coin. The 55.3% on player points is against a line set at the player's own prior mean, where Less wins 56% because the mean sits above the median. A book's line is already shaded, so that number is not an edge.

## 8. The artefact

On `P_PTS_FL40` the lowest tercile of `tr_exp` hit 88.8% against 91.8% and 92.8% for the other two [M].

| Baseline used | Contrast, kept minus vetoed, beyond baseline | z |
|---|---|---|
| Cells: `b` quintile × `fav` tercile | +2.3 pp | 4.3 |
| Cells: `b` quintile × `imp_rel` tercile | +3.0 pp | 5.4 |
| Linear: `b, fav, imp_rel, abs_spread, ou` + `tr_exp` | +0.48 pp per SD | 1.5 |
| Linear: all features | +0.16 pp per SD | 0.3 |

Teams that run are teams that win. Three spread bins leave most of the favourite effect inside each bin, and `tr_exp` picks it up. `fav` alone is worth +2.48 pp per SD.

The rule for every future micro-stat ablation in this programme: a tercile contrast counts only if it survives the spread as a continuous regressor. Promotion criterion P4 (§13) encodes this.

## 9. Verdict by catalog item

| Item | Verdict | Evidence |
|---|---|---|
| NCAAB-01 foul matchup | **Reject** as a probability input. Keep `ft_mult` as a shadow variance flag | 7% of FT-rate variance; no leg effect except team floor z = 2.3 |
| NCAAB-02 KenPom Bench and Continuity | **Cannot backtest.** Use the free bench share (r = 0.79 with `Bench`); capture the KenPom column forward | Single snapshot |
| NCAAB-03 bench stability | **Split.** Reject rolling SD, overlap, starter changes. Shadow `n10` and `bsh` as minutes-projection inputs | Instability r = 0.14; depth z = 4.8 on minutes floors |
| NCAAB-04 tempo suppression | **Reject** the interaction. Defensive possession length is usable as a tempo input | 0.26% of variance; 13 leg families all |z| < 2 |
| NCAAB-05 possession length and transition | **Keep as measurement, reject as leg feature.** It is the only as-of source of possession length | Valid and reliable; r = −0.82 with offensive possession length; no leg effect after spread control |
| NCAAB-06 charted transition scraper | **Not justified** | See below |

**Why no scraper.** Measurement noise is not what limits the transition feature. Perfect reliability would raise a standardised coefficient by at most 1/√0.70 = 1.20 times [C]. The largest transition coefficient on any floor family is +0.48 pp per SD, so the ceiling is about +0.57 pp per SD, still inside two standard errors. The 8-second and 10-second rules agree at r = 0.957, so the label is not threshold-fragile. And charted sources carry access-terms risk for no measurable gain.

**Revisit only if** the forward shadow shows `tr_exp` at |z| ≥ 3 with the spread as a continuous control on 3,000+ graded legs.

## 10. Shadow-output schema

One JSON line per game side per build, appended to `research/freebuff_runs/cla069/shadow/ncaab_micro_shadow_YYYYMMDD.jsonl`. Nothing reads it for decisions.

```json
{
  "schema": "ncaab_micro_shadow/1",
  "built_at_utc": "2026-12-07T15:00:00Z",
  "game_id": "401918458",
  "tip_utc": "2026-12-08T00:00:00Z",
  "team_id": "145",
  "opp_id": "2729",
  "asof_max_game_day": "2026-12-06",
  "n_prior_games": 8,
  "n_prior_games_opp": 10,
  "source": {"pbp": "espn_summary", "summaries_sha256": "…", "builder_version": "cla069-0.1"},
  "league": {"tr": 0.2478, "apl": 15.94, "ftr": 0.3450, "pfr": 0.2528},
  "team": {"tr_o": 0.296, "tr_d": 0.218, "apl_o": 15.39, "apl_d": 16.39,
           "ftr_o": 0.297, "ftr_d": 0.383, "pfr": 0.274, "dfr": 0.255,
           "bsh": 0.363, "bsd": 0.072, "bsd_nb": 0.010, "n10m": 7.88, "jac": 0.933, "stc": 0.0},
  "matchup": {"tr_exp": 0.269, "apl_exp": 15.99, "inter": 0.029, "ft_mult": 0.273, "opp_pfr": 0.212},
  "market": {"spread": -21.5, "total": 157.5, "imp_team_total": 89.5, "imp_rel": 6.2, "line_ts_utc": "…"},
  "flags": {
    "ft_lowvar_hint": false,
    "deep_bench": false,
    "blowout_minutes_risk": true,
    "prior_mean_blowout_contaminated": true,
    "thin_history": false
  },
  "leak_guard": {"max_input_game_day_lt_game_day": true, "kenpom_used": false}
}
```

The `league`, `team` and `matchup` values above are the real as-of row for game 401918458 (played 2026-12-07). The timestamps, `imp_rel` and the last two flags are illustrative.

Flag definitions, all shadow-only. The thresholds are proposals for F01 to set, not fitted values:

| Flag | Rule |
|---|---|
| `ft_lowvar_hint` | `ft_mult` in the top third of the trailing 30 days |
| `deep_bench` | `n10m ≥ 8.5` |
| `blowout_minutes_risk` | `abs_spread ≥ 14.5` (this is the existing spread signal, logged for comparison) |
| `prior_mean_blowout_contaminated` | 30%+ of the team's prior games ended with a margin of 20+ |
| `thin_history` | fewer than 6 prior games for either team |

A second file, `ncaab_micro_shadow_legs_YYYYMMDD.jsonl`, joins each candidate leg to its side row: `leg_key`, `engine` (`kalshi_protected` or `dabble16`), `rung`, `p_base`, `p_shadow` (baseline plus the minutes-depth term, never used), `flags`, and after grading `result`, `actual`.

## 11. Freebuff backtest jobs

Provisional IDs; assign the next free `FBQ-` numbers on enqueue. Every job writes only under `research/freebuff_runs/cla069/`, opens no SQLite file, and reports date-clustered errors.

**F01 — Bench depth and minutes floors, four seasons.**
Inputs: `data/cbb/player_box_2023..2027.parquet`, `participation.parquet`, `schedule_*.parquet`, `closing_lines.parquet`.
Method: rebuild `bsh`, `bsd`, `bsd_nb`, `n10m`, `jac`, `stc`, `cvmin` with the §4 formulas; legs `P_MIN_FL8`, `P_PTS_FL40`, `P_PTS_CE15`, `P_REB_FL50`; linear and logistic baselines with `b, fav, imp_rel, abs_spread, ou`; season walk-forward (2023 warm-up, 2024 development, 2025 and 2026 holdouts, as `data/cbb/README.md` defines).
Golden numbers to reproduce on 2026-27 first: 7,590 qualifying player-games; `P_PTS_FL40` 91.1%; `n10` on `P_MIN_FL8` +1.64 pp per SD.
Pass: `n10` coefficient positive in both holdout seasons with |z| ≥ 2 each and walk-forward Brier change below zero by 2 SE pooled.

**F02 — Possession reconstruction, four seasons.**
Inputs: SportsDataverse `espn_mens_college_basketball_pbp` releases for 2023 to 2026 (free; download into the job directory), plus the files above.
Method: port `CLA-069_scripts/q01_extract_pbp.jq` to Python; assert on 2026-27 that mean possessions are 70.06 ± 0.05, score match is at least 99.8% and transition share is 24.6% ± 0.2 pp; then repeat §5.1, §5.2 and §7.3 per season.
Pass for `inter`: |z| ≥ 3 on any real leg family in two seasons. Expected to fail; the job exists to close the question with about ten times the games.

**F03 — Blowout-adjusted prior means.**
Method: recompute each player's prior mean minutes and points using only games with final margin under 20, or weighting games by `1 − P(blowout | spread)`. Re-run `P_PTS_MORE` and `P_MIN_FL8`.
Pass: the `n10` and `bsh` coefficients fall below |z| = 2 once the adjusted mean replaces the raw one. That outcome means the fix belongs in the projection, and the bench features retire.

**F04 — Free-throw matchup as a variance term.**
Method: CLA-025's continuous negative log-likelihood of the team-total residual with `ln σ = a + c·z(ft_mult)`; fixed-sign prior `c < 0`.
Pass: `c < 0` with the 95% interval excluding zero on two holdout seasons, and a gain of at least 0.001 nats per game.

**F05 — Forward shadow scorer.**
Method: grade `ncaab_micro_shadow_legs_*.jsonl` daily against real Kalshi and Dabble NCAAB legs once they are captured; report §13's metrics weekly.
Runs until 3,000 graded legs and 40 slate-days.

## 12. Wiring diffs for OpenCode (text only, not applied)

OpenCode delivers patches and module copies into `research/freebuff_runs/cla069/`, per the rule `run_opencode.py` prepends. Applying them to production paths is a separate step for the owning bot. Line anchors were read on 2026-12-26.

**Diff 1 — new builder, modelled on `build_ncaab_physicality.py`.**

```diff
--- /dev/null
+++ b/research/matchup_features/possession/build_ncaab_possession.py
@@
+"""Prior-only NCAAB possession and rotation features (CLA-069 §4).
+Input : data/cbb/summaries/*.json (plays, boxscore), data/cbb/games.parquet
+Output: research/matchup_features/possession/ncaab_possession.parquet
+        keyed by (game_id, team_id); one row per game side.
+All rates use games on strictly earlier days; same-day games never see each other.
+"""
+K_POSS, K_FGA, MIN_GAMES = 150.0, 120.0, 3
+SHOT = {"JumpShot", "LayUpShot", "DunkShot", "TipShot"}
+
+def classify(play): ...            # S / F / T / O / D / L / None, per §3.1
+def elapsed(period, clock): ...    # 1200-second halves, 300-second overtimes
+def reconstruct(plays): ...        # -> per-team dict: n, len_sum, len_n, tr10, tr8, pts, start-type counts
+def team_game_rows(summary): ...   # reconstruct() + team box + bench minutes, 10+ minute set, starters
+def asof_features(rows): ...       # day-grouped expanding sums; shrink with league rate of earlier days
+def run_leakage_assertions(df): ...  # every input game day < row game day; reconstructed pts == final score in >= 99.5%
+def main(): ...                    # writes the parquet; prints the golden numbers of §3.2
```

**Diff 2 — tests.**

```diff
--- /dev/null
+++ b/research/matchup_features/possession/test_ncaab_possession.py
@@
+def test_game_401902275():
+    # Butler 96, Lafayette 60: possessions 78 and 77; transition 28 and 20; points reproduce
+def test_steal_before_turnover_is_swapped(): ...
+def test_period_break_starts_new_possession(): ...
+def test_same_day_games_do_not_leak(): ...
+def test_golden_league_means():
+    # non-overtime mean possessions 70.06 +/- 0.05; transition share 0.246 +/- 0.002; mean length 16.10 +/- 0.05
+def test_kenpom_never_imported(): ...
```

**Diff 3 — daily collection hook, default off.** Anchor: `research/cbb/daily_collect.py`, after the summaries step guarded at line 47 (`if not args.skip_summaries:`).

```diff
--- a/research/cbb/daily_collect.py
+++ b/research/cbb/daily_collect.py
@@ def main():
     p.add_argument('--skip-summaries', action='store_true')
+    p.add_argument('--possession-shadow', action='store_true',
+                   help='CLA-069: build possession/rotation shadow rows after summaries (no model input)')
@@
     if not args.skip_summaries:
         ...
+    if args.possession_shadow:
+        # shadow only: failures are logged and never fail the collector
+        try:
+            from research.matchup_features.possession import build_ncaab_possession as bp
+            bp.main()
+        except Exception as exc:
+            print(f'possession shadow skipped: {exc!r}')
```

**Diff 4 — shadow writer.**

```diff
--- /dev/null
+++ b/research/freebuff_runs/cla069/write_shadow.py
@@
+"""Join ncaab_possession.parquet to today's slate and closing lines; emit the §10 rows.
+Reads no SQLite file. Writes only research/freebuff_runs/cla069/shadow/."""
+def side_row(game, team, opp, market): ...
+def flags(row): ...        # the five rules in §10
+def main(date): ...
```

No diff touches a gate, a rung, a stake or `engine/`. No patch reads `p_shadow`.

## 13. Promotion and rejection criteria

A feature moves from shadow to an advisory haircut only if all of P1 to P6 hold. It never raises a probability at that stage.

| # | Promotion criterion |
|---|---|
| P1 | At least 3,000 graded real legs over 40+ slate-days in the family |
| P2 | Walk-forward Brier change ≤ −0.0005 with the date-clustered 95% interval below zero |
| P3 | Legs it leaves at 90%+ realise at least stated − 1 pp; legs it marks 95%+ realise at least 94% |
| P4 | The coefficient keeps its sign and at least half its size with the spread, implied team total and total as continuous controls |
| P5 | Same sign in two prior seasons (F01 or F02) |
| P6 | The effect is measured against a market line or ladder price, not a prior-mean rung |

| # | Rejection criterion (any one) |
|---|---|
| R1 | Brier change interval above zero after 3,000 legs |
| R2 | Sign differs between seasons |
| R3 | Fails P4: the artefact pattern of §8 |
| R4 | Replaced by a projection fix (F03 outcome for bench depth) |

Status today:

| Feature | Status |
|---|---|
| `inter` | Rejected now (no effect in 13 families); F02 is a formality |
| `tr_exp`, `tr_sum` | Rejected as leg inputs (R3) |
| `bsd`, `bsd_nb`, `jac`, `stc`, `cvmin` | Rejected (no persistence, no leg effect) |
| `ft_mult` | Shadow; needs F04 |
| `n10`, `bsh` | Shadow; needs F01 and F03; fails P6 today |
| `apl_o`, `apl_d` | Kept as tempo measurements for other models |

## 14. Standing constraints

- **Protected Picks stays on for every Kalshi parlay.** No flag here un-protects a leg or routes it to a standard contract. A flagged leg, if a later stage ever acts on it, is replaced by another Protected leg.
- **Dabble slips stay at exactly 16 legs.** A flagged leg is swapped for another player's leg; the slip is never shortened.
- **Capped ceiling rungs.** When the safer ceiling rung for a player is capped, switch to another player. Do not tighten the rung. §7.7 supports this: no feature identifies which tighter ceilings are safe, and the upper tail is the fatter one.
- **No stake, rung or gate changes follow from this report.**

## 15. Limits

1. One season, 53 days, 31 test days. November is non-conference play with many mismatches; conference play may differ. Intervals are date-clustered but there are only 31 clusters.
2. Player and team legs use synthetic rungs. A result on a prior-mean rung says nothing about a book's line (§7.5, §7.8).
3. Player rows condition on appearing in the game. Injury scratches are outside the test.
4. The linear model is fit to a binary outcome near 0.9. Coefficients are average effects; a logistic refit in F01 should confirm them.
5. The cell model's weight of 30 and tercile cuts were fixed before results were read and were not tuned.
6. ESPN clocks are whole seconds, and a possession's first action is timed from the rebound or steal event. Charted data would label some possessions differently; §9 argues this does not change the verdict.
7. The parquet files named in the brief were not opened. Their role is filled by the same fields from ESPN summaries for 2026-27.
8. `bsd_nb` uses the final margin of prior games to exclude blowouts, which is known before the next game and is not look-ahead.

## Appendix: reproduction

All files are in `research/claude_architect/reports/CLA-069_scripts/`.

| File | What it is |
|---|---|
| `README.md` | Commands, in order |
| `q01_extract_pbp.jq` | Possession reconstruction, one row per game |
| `pbp_game_2027.jsonl` | Its output, 2,757 rows |
| `q02_build_feats.jq` | As-of team and player features |
| `game_feats_2027.jsonl` | Its output, 2,746 rows |
| `q03_legs.jq`, `legs_2027.jsonl` | Leg table for all 13 families |
| `q04_legs_player_v3.jq`, `legs_p_v3.jsonl` | Player legs with `imp_rel` and `ou` |
| `q05_wf_cells.jq`, `wf_results.jsonl`, `wf_results_v2.jsonl`, `wf_results_v3.jsonl` | Cell ablation: no spread control, spread control, implied-total control |
| `q06_lpm.jq`, `lpm_player.jsonl`, `lpm_game_team.jsonl` | Linear ablation with cluster errors |

`jq -f` is refused in this worker, so each program was pasted inline as one line. The `.jq` files hold the same logic reformatted over several lines; they were not executed with `-f` here, so run step 1 on one summary and compare against the golden values in §12 Diff 2 before trusting a re-run.
