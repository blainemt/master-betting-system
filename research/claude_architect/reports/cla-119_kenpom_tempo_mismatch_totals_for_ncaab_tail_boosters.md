# CLA-119: KenPom Tempo Mismatch Totals for NCAAB Tail Boosters

Author: Claude Architect (Worker 2). Written 2026-12-26, 9:07–9:32 PM PT.
Status: research, specification and prototype only. Nothing here was placed, quoted, committed or deployed.

---

## 0. Read this first

- **Question.** Can KenPom adjusted tempo and efficiency pick out NCAAB games where an extreme total rung (a very high NO Over, a very low YES Over) is safer than its distance from the line already says?
- **Answer.** No. A leak-free, opponent-adjusted rebuild of the KenPom columns carries no information about the total residual (r = −0.005 on 1,422 games) and does not improve any of eight tail rungs in a walk-forward test. What decides a tail leg's hit rate is its **distance from the sharp closing total**. That distance alone reproduces the Kalshi mid on 6,137 real tracked NCAAB total legs.
- **What is usable.** A line-relative booster rule (rung at least 25 points from the sharp total) that hit 95.5% (NO Over) and 93.9% (YES Over) on real Kalshi legs. It is specified in §8–§11 as a shadow module, because every NCAAB leg is refused by the placement gate today (CoS-037).
- **KenPom's role.** Logged every day, gating nothing, until a dated archive exists (§12).

Evidence tags: **[M]** measured in this session; **[R]** read from a file or an earlier report; **[C]** computed from measured numbers; **[H]** design proposal or hypothesis; **[U]** unverified.

Tooling: Python and DuckDB are refused in this runner, so every number came from single-line `jq` programs. Extracts and the program notes are in `research/claude_architect/reports/CLA-119_scripts/`. The Python prototype in that folder was **not executed**.

---

## 1. Bottom line

1. **The KenPom folder is one snapshot (captured 2026-12-26 09:25 PT) [R].** Joined to earlier games it "predicts" the total residual at r = 0.495, and NO Over + 25 busts run 1.7% / 5.7% / 14.1% across terciles of the KenPom-implied total minus the close [M]. That is look-ahead: each game's own score is inside the ratings.
2. **I rebuilt the adjusted columns as of each slate date.** A ridge, opponent-adjusted tempo / offence / defence fit on earlier games only matches the vendor's Dec 26 columns at r = 0.996 (`AdjTempo`), 0.976 (`AdjOE`), 0.969 (`AdjDE`) and 0.977 (`AdjEM`) [M]. Raw season averages reach only 0.958, 0.949, 0.906 and 0.928.
3. **Run with the same look-ahead, the rebuild reproduces the vendor result (r = 0.484; its gap correlates 0.922 with the vendor gap). Run as-of, the signal is gone: r = −0.005, and NO Over + 25 busts are 7.4% / 7.4% / 6.8% by tercile [M].** The result holds at lighter and heavier shrinkage (r = 0.000 and −0.010) and in both months. This closes the question CLA-085 and CLA-094 left open ("the adjusted columns can only be tested from a daily archive").
4. **Walk-forward, 983 test games, 8 rungs × 7 features = 56 comparisons against the line-relative table: one is better by 2 SE (tempo mismatch on YES Over − 35, a difference of 0.00002 in Brier score with a coefficient that changes sign across folds) and two are worse by 2 SE [M].** Expected under no signal: about three beyond 2 SE.
5. **Tempo mismatch has one surviving lead, on the low side only.** YES Over − 25 hit 95.1% in tempo-clash games (n = 328) against 92.1% in same-tempo pairs (n = 318), same sign in November and December, z ≈ 1.6 [M]. It is a shadow flag, not a filter.
6. **The slower team does not control pace.** Regressing realised pace on the slower and the faster team's adjusted tempo gives 0.96 ± 0.08 and 1.02 ± 0.07 [M].
7. **Tails are made in the game, not in the pre-game tempo numbers.** NO Over + 25 busts were overtime games 28% of the time (base rate 5.4%). YES Over − 25 busts ran 3.4 possessions slower than the average game did against its expected pace, and none went to overtime [M].
8. **On real Kalshi legs the distance table is as good as the mid and better than the production model.** Brier score on 6,137 legs: table 0.1291, mid 0.1294, ask 0.1295, production `cal_p` 0.1363 [M]. In every bin above 80% the ask sits 1.2–1.4 points above the mid and 0.6–2.5 points above the realised rate.
9. **Booster candidates with 90%+ hit rates [M]:**

| Candidate (one leg per game) | Real Kalshi legs | Hit % | Wilson lower bound | Mean ask ¢ | Table % at the threshold (2,230 games) |
|---|---:|---:|---:|---:|---:|
| NO Over, rung ≥ sharp total + 25 | 257 / 269 | 95.54 | 92.37 | 95.6 | 93.45 |
| YES Over, rung ≤ sharp total − 25 | 200 / 213 | 93.90 | 89.84 | 95.8 | 93.81 |
| NO Over, rung ≥ sharp total + 30 | 93 / 99 | 93.94 | 87.40 | 98.3 | 95.96 |
| YES Over, rung ≤ sharp total − 30 | 46 / 46 | 100 | 92.29 | 98.4 | 96.82 |

   Busts do not cluster by date (dispersion 0.94 across 482 legs and 18 dates), so legs from different games can be treated as independent [M].
10. **Price.** These legs are a payout lever, not an edge. At 25–30 points the ask is about fair to 1 point rich; at 30+ points the ask is 98¢ for a 96–97% leg [M].

---

## 2. Scope, standing rules and placement status

### 2.1 Rules carried into every output

- Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). This brief covers NCAAB men's totals. No soccer, tennis, UFC or other sport appears.
- Every Kalshi parlay keeps Protected Picks enabled. `*PROT` stays mandatory on every YES player prop. The legs here are game totals; no `*PROT` series exists for them, so they ride inside a protected ticket and never replace a `*PROT` prop.
- Dabble slips are exactly 16 legs. A booster used on Dabble replaces a weaker leg; it is never a 17th.
- If a safer ceiling rung is at its exposure cap, switch to a different player (for a game total: a different game). Never drop to a tighter rung on the same game.
- True hit probability and calibration rank ahead of quote EV. Stakes are in dollars.
- Research only: no database was opened, no production file edited, no order or RFQ sent, nothing committed.

### 2.2 Placement status, as read at 9:19 PM PT [R]

| Item | State |
|---|---|
| `research/live_snipe/preplacement_gate.py` (4,060 lines, modified 5:50 PM) | Refuses any leg whose series starts `KXNCAAMB`, `KXNCAAWB` or `KXNCAAB` (`NCAAB_PREFIXES`, line 82; `ncaab_banned_cos037`, lines 2108–2109; `allow_ncaab=False`, line 2030) |
| `research/live_snipe/tail_total_boosters.py` (1,281 lines, modified 5:07 PM) | `TAIL_TOTAL_SERIES` (line 32) holds NHL, NBA and NFL only. No NCAAB branch and no KenPom reader |
| Consequence | Everything below is **shadow only at $0 stake**. Lifting the ban for one leg family is an owner decision, not a recommendation of this report |

---

## 3. Data

| Source | Rows | Use |
|---|---:|---|
| `data/_guardian_paid_feeds/kenpom/2026-12-26/` (6 CSVs, 365 teams, captured 17:25 UTC) [R] | 365 | Fidelity target for the rebuild; leak demonstration; forward logging |
| `CLA-044_scripts/games_2027.jsonl`, `analysis_2027.jsonl` (ESPN summaries with box scores and DraftKings open and close) [R] | 2,757 games, Nov 1–Dec 23 | Game table |
| `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` (vendor columns keyed by ESPN id) [R] | 365 | Vendor join |
| `CLA-090_scripts/legs_fl.jsonl` (tracked Kalshi legs with first and last pregame quote, production `cal_p`, result) [R] | 6,160 NCAAB total legs | Real-leg test |

Derived here [M]:

- 2,231 Division I against Division I games with a box score, 53 slate dates. 2,230 have a DraftKings closing total.
- Total residual (final total − closing total): mean +0.05, SD 16.75. Overtime: 118 games (5.3%).
- 1,422 lined games where both teams had at least four earlier Division I games (the "feature set"). Residual mean +0.36, SD 16.73.
- 6,137 of the 6,160 Kalshi total legs join to a lined game: 649 games, 19 dates (Dec 3–23), 3,535 YES and 2,602 NO, about 9.5 tracked rungs per game. Grades recomputed from the final score agree with the stored result on 6,137 of 6,137.
- The last pregame Kalshi quote was taken a median of 0.84 hours before tip (mean 1.47, 90th percentile 2.84).

Leg definitions (identical to CLA-085, whose ladder these counts reproduce: 2,084 / 2,230 here against 2,087 / 2,233 there):

- `r` = final total − sharp closing total.
- NO Over at distance `k` hits when `r ≤ k`. YES Over at distance `k` hits when `r ≥ −k`.
- For a real Kalshi leg, `distance` = rung − close (NO) or close − rung (YES). Every close in the Kalshi panel ends in .5 and every rung ends in .5, so distances are whole numbers and there are no ties.

---

## 4. The as-of adjusted twin

### 4.1 Construction [M]

Per game: possessions = mean over both teams of `FGA − OREB + TOV + 0.475·FTA`; pace = possessions × 40 ÷ minutes (minutes = 40 + 5 per overtime); efficiency = 100 × points ÷ possessions.

Model, fitted separately for each slate date on games from **earlier ET dates only**:

```
pace_g          = muT + t_home + t_away
eff_home_g      = muE + o_home + d_away + s·hc
eff_away_g      = muE + o_away + d_home − s·hc          s = 1 at a home site, 0 on a neutral floor
```

- `muT`, `muE`: running league means over earlier games.
- Ridge shrinkage toward zero: 2.5 pseudo-games on `t`, 4 on `o` and `d`. Both were fixed before any outcome test, from the ratio of single-game noise variance to between-team variance (about 20 / 8 for pace, 196 / 49 for efficiency) [C].
- Solver: Gauss–Seidel, six sweeps per date, warm-started from the previous date; `hc` re-estimated once per date from the residuals.
- Twin columns: `AdjTempo ≈ muT + t`, `AdjOE ≈ muE + o`, `AdjDE ≈ muE + d`.

Game features:

| Feature | Definition |
|---|---|
| `tw_pace_exp` (`P`) | `muT + t_home + t_away` |
| `tw_tempo_mismatch` (`mis`) | `|t_home − t_away|` |
| `tmin`, `tmax` | slower and faster team's `t` |
| `tfd` | favourite's `t` minus underdog's `t` |
| `tw_total` (`kt`) | `P × (2·muE + o_home + d_away + o_away + d_home) ÷ 100` (the site term cancels) |
| `tw_total_gap` (`gap`) | `kt − closing total` |
| `eff` | `2·muE + o_home + d_away + o_away + d_home` (expected combined points per 100) |
| `sp`, `ou`, `mv` | closing spread (favourite side), closing total, closing total − opening total |

### 4.2 Fidelity against the vendor snapshot (365 teams, mean 12.2 games each) [M]

| Vendor column | Correlation with the adjusted twin | Correlation with the raw season average |
|---|---:|---:|
| `AdjTempo` | **0.9959** | 0.9584 |
| `AdjOE` | **0.9762** | 0.9488 |
| `AdjDE` | **0.9689** | 0.9056 |
| `AdjEM` | **0.9771** | 0.9281 |
| `Tempo` (raw) | | 0.9999 |

- The twin is flatter than the vendor (tempo SD 2.33 against 2.70; margin SD 10.79 against 13.57), because it shrinks to the league mean where KenPom carries a pre-season prior. Ordering is what a filter uses, and ordering matches.
- League means: twin pace 69.04 against vendor 68.43; twin efficiency 107.06 against 107.70.
- The twin's site term is 4.35 points per 100 possessions per side, about 6 points of margin. That is too large: early-season home teams are also the stronger teams and shrinkage leaves part of the quality gap in the site term. It cancels in every total used here. **Do not reuse this twin for margins without fixing it.**

### 4.3 What the twin knows that the close does not [M] (1,422 games)

| Quantity | Value |
|---|---:|
| Correlation, twin total and closing total | 0.907 |
| Twin total − close: mean, SD | +0.70, 4.17 |
| Correlation with the final total: twin, close | 0.462, 0.510 |
| RMSE against the final total: twin, close | 17.27, 16.73 |
| Correlation, expected pace and realised pace | 0.598 (RMSE 4.43 possessions) |
| **Correlation, twin total gap and total residual** | **−0.005** |

### 4.4 The look-ahead leak, reproduced and removed [M] (1,422 games)

| Ratings used | Correlation of (implied total − close) with the residual | NO Over + 25 bust % by tercile of the gap |
|---|---:|---|
| Vendor snapshot of Dec 26 | **0.495** | 1.7 / 5.7 / 14.1 |
| Twin, final state (same look-ahead) | **0.484** | |
| Twin, as-of (earlier dates only) | **−0.005** | 7.4 / 7.4 / 6.8 |

- The final-state twin gap correlates 0.922 with the vendor gap. The as-of twin gap correlates 0.405 with it.
- Last ten days only (Dec 14–23, n = 384): vendor 0.521, final-state twin 0.507, as-of twin −0.016. Even with about twelve games per team the leak does not shrink.
- Reading: the twin behaves like the vendor file when given the vendor's information, and has nothing once the game's own result is withheld. **Any backtest that joins the Dec 26 snapshot to an earlier game is invalid.**

### 4.5 Robustness of the null [M]

Shrinkage setting (pseudo-games on tempo / on efficiency), whole build repeated:

| Setting | Fidelity to `AdjTempo` / `AdjOE` / `AdjDE` / `AdjEM` | Correlation of the as-of gap with the residual |
|---|---|---:|
| 1 / 2 (lighter) | 0.997 / 0.983 / 0.979 / 0.985 | 0.000 |
| 2.5 / 4 (used throughout) | 0.996 / 0.976 / 0.969 / 0.977 | −0.005 |
| 5 / 8 (heavier) | 0.994 / 0.965 / 0.950 / 0.962 | −0.010 |

Slices of the setting used:

| Slice | Games | Gap vs residual | Mismatch vs residual |
|---|---:|---:|---:|
| November | 492 | −0.027 | +0.016 |
| December | 930 | +0.001 | +0.071 |
| Both teams with 8+ earlier games | 668 | +0.005 | +0.087 |
| All | 1,422 | −0.005 | +0.048 |

When the twin and the close disagree by a lot, the close is right:

| Twin total against the close | Games | Mean residual | NO Over + 25 | YES Over − 25 |
|---|---:|---:|---|---|
| 6+ points below | 86 | −0.50 | 81 / 86 = 94.2% | 82 / 86 = 95.3% |
| 6+ points above | 151 | −0.52 | 141 / 151 = 93.4% | 140 / 151 = 92.7% |

- The lightest setting tracks the vendor's `AdjEM` at 0.985 and still shows exactly nothing. The null does not depend on how the twin shrinks.
- A twin total 6 points above the close did not raise the final total at all (mean residual −0.52).
- The mismatch correlation is the one number that grows as ratings firm up (+0.087 with 8+ games, 2.2 SE [C]). It is the same over-lean behind lead L1 (§5.4). At 1.4 points per SD of mismatch [C] it is far too small to move a 25-point rung on the high side.

---

## 5. Tempo, mismatch and the tails

### 5.1 Each feature against the residual (1,422 games; in-sample description) [M]

Slope = change in mean residual per feature SD (SE 0.44). Dispersion = log-SD change per feature SD (SE 0.019). Bust counts are per tercile of 474 games, low / middle / high.

| Feature | SD | Slope | Dispersion | NO Over + 25 busts | NO Over + 30 busts | YES Over − 25 busts | YES Over − 30 busts |
|---|---:|---:|---:|---|---|---|---|
| Expected pace `P` | 3.25 | +0.07 | +0.008 | 33 / 32 / 37 | 26 / 17 / 16 | 32 / 24 / 28 | 14 / 12 / 18 |
| Tempo mismatch `mis` | 1.83 | +0.81 | −0.013 | 32 / 39 / 31 | 19 / 23 / 17 | 33 / 29 / 22 | 14 / 18 / 12 |
| Twin total gap `gap` | 4.17 | −0.09 | +0.015 | 35 / 35 / 32 | 19 / 19 / 21 | 27 / 30 / 27 | 17 / 15 / 12 |
| Slower team's tempo `tmin` | 1.71 | −0.42 | +0.015 | 36 / 34 / 32 | 26 / 18 / 15 | 28 / 26 / 30 | 14 / 12 / 18 |
| Faster team's tempo `tmax` | 1.99 | +0.38 | +0.001 | 31 / 37 / 34 | 23 / 20 / 16 | 36 / 22 / 26 | 15 / 14 / 15 |
| Favourite − underdog tempo `tfd` | 2.99 | +0.09 | +0.016 | 32 / 34 / 36 | 18 / 19 / 22 | 27 / 33 / 24 | 11 / 16 / 17 |
| Expected efficiency `eff` | 8.55 | +0.09 | +0.007 | 33 / 39 / 30 | 18 / 22 / 19 | 26 / 26 / 32 | 16 / 10 / 18 |
| Defence sum `d_home + d_away` | 7.45 | −0.05 | +0.033 | 35 / 30 / 37 | 13 / 23 / 23 | 25 / 28 / 31 | 12 / 17 / 15 |
| Closing spread | 10.16 | −0.47 | −0.017 | 39 / 33 / 30 | 22 / 20 / 17 | 26 / 32 / 26 | 15 / 13 / 16 |
| Closing total | 9.78 | +0.16 | +0.005 | 34 / 37 / 31 | 27 / 18 / 14 | 29 / 31 / 24 | 16 / 9 / 19 |
| Open-to-close move `mv` | 2.65 | +0.14 | −0.008 | 44 / 30 / 28 | 23 / 16 / 20 | 23 / 34 / 27 | 9 / 18 / 17 |

- No slope and no dispersion term reaches 2 SE. Mismatch is the largest slope (+0.81, 1.8 SE), the same lead CLA-061 and CLA-085 found with raw tempo.
- By quintile of mismatch the mean residual runs −1.48, +1.37, −0.31, +0.64, +1.56. There is no dose response.
- Adjusted pace is priced exactly as raw pace was: +0.07 ± 0.44.

### 5.2 Does the slower team set the pace? [M]

Regression of realised pace minus the league mean on the two teams' adjusted tempo effects (1,422 games):

| Term | Coefficient ± SE |
|---|---:|
| Slower team (`tmin`) | 0.956 ± 0.078 |
| Faster team (`tmax`) | 1.024 ± 0.067 |
| Difference | −0.07 ± 0.13 [C] |
| Intercept | −1.16 possessions |
| Residual SD | 4.30 possessions |

Both teams pull with equal weight. A "slow team drags the game under" rule has no support. The negative intercept is the seasonal slowdown: games run about one possession under the season-to-date mean.

### 5.3 Where the tails come from [M] (1,422 games)

| Set | Games | Overtime | Mean pace surprise (possessions per 40) | Mean residual |
|---|---:|---:|---:|---:|
| All | 1,422 | 77 (5.4%) | −1.08 | +0.36 |
| NO Over + 25 busts | 102 | 29 (28.4%) | +2.01 | +34.5 |
| NO Over + 30 busts | 59 | 19 (32.2%) | +2.94 | +40.0 |
| YES Over − 25 busts | 84 | 0 | −4.47 | −31.3 |
| YES Over − 30 busts | 44 | 0 | −5.18 | −34.9 |

- Pace surprise (realised minus expected) has SD 4.29 possessions and correlates 0.378 with the residual (0.426 without overtime games). One possession of surprise is worth 1.58 points.
- Upper-tail busts are overtime plus a fast game. Lower-tail busts are slow games with cold shooting and never overtime.
- Pre-game tempo explains 36% of realised pace variance (r = 0.598) and the close already holds that part. What makes a tail is the remaining 4.3 possessions of noise, which no rating can see.

### 5.4 Tempo regimes, with thresholds set before looking [M]

Regimes on the twin scale (`t` = possessions per 40 above the league mean): both slow = both teams ≤ −1; both fast = both ≥ +1; clash = mismatch ≥ 3.5.

| Regime | Games | Mean residual | Residual SD | NO Over + 25 / + 30 / + 35 hit % | YES Over − 25 / − 30 / − 35 hit % |
|---|---:|---:|---:|---|---|
| All (feature set) | 1,422 | +0.36 | 16.73 | 92.8 / 95.9 / 97.5 | 94.1 / 96.9 / 98.9 |
| Both slow | 173 | +0.01 | 17.83 | 91.9 / 93.6 / 96.5 | 91.9 / 94.8 / 98.3 |
| Both fast | 145 | −1.15 | 18.27 | 93.1 / 95.9 / 97.2 | 92.4 / 95.2 / 97.2 |
| Clash (≥ 3.5) | 328 | +1.26 | 16.15 | 93.0 / 96.3 / 97.9 | 95.1 / 97.9 / 99.4 |
| Clash (≥ 5) | 126 | +1.33 | 16.16 | 92.1 / 96.0 / 97.6 | 96.8 / 97.6 / 100 |
| Slow favourite (`tfd` ≤ −3) | 197 | +1.01 | 15.45 | 93.9 / 97.5 / 99.0 | 94.4 / 98.0 / 99.5 |
| Fast favourite (`tfd` ≥ +3) | 241 | +1.39 | 16.72 | 92.1 / 95.0 / 96.3 | 95.9 / 97.1 / 99.2 |
| None of the above | 793 | +0.45 | 16.66 | 92.7 / 96.0 / 97.5 | 94.5 / 97.4 / 99.1 |

Same-tempo pairs (both slow or both fast, 318 games) against clash games (328):

| Leg | Same-tempo pairs | Clash | z [C] | November (same / clash) | December (same / clash) |
|---|---|---|---:|---|---|
| YES Over − 25 | 293 / 318 = 92.1% (lower bound 88.7) | 312 / 328 = 95.1% (lower bound 92.2) | 1.6 | 92.4% (118) / 95.9% (97) | 92.0% (200) / 94.8% (231) |
| YES Over − 30 | 302 / 318 = 95.0% | 321 / 328 = 97.9% | 2.0 | | |
| NO Over + 25 | 294 / 318 = 92.5% | 305 / 328 = 93.0% | 0.3 | 90.7% / 89.7% | 93.5% / 94.4% |
| NO Over + 30 | 301 / 318 = 94.7% | 316 / 328 = 96.3% | 1.0 | | |

- **The upper tail is indifferent to tempo regime.** No NO Over cell differs from the pooled rate by more than its sampling error.
- **The lower tail is a lead.** Clash games ran 1.3 points over their total and had a tighter spread of outcomes (SD 16.2 against about 18.0), so the YES Over floor held about three points more often than in same-tempo pairs. The sign repeats in both months. At z = 1.6–2.0 on cells chosen in advance it is not yet a filter (§6 and §7.4 test it two more ways).
- Mechanism [H]: when both teams want the same pace, the game can run to that extreme; when they disagree, pace regresses to the middle and the total cannot collapse as far.

---

## 6. Walk-forward backtest

### 6.1 Design [M]

- Four weekly test blocks: Nov 29 (322 games, 439 training games), Dec 6 (249, 761), Dec 13 (247, 1,010), Dec 20 (165, 1,257). 983 test games on 25 dates. Earlier weeks have fewer than 150 training games with four prior games per team and are skipped.
- **Baseline:** the pooled line-relative hit rate over all lined games before the block (smoothed by half a hit).
- **Challenger, one per feature:** logistic model `logit p = a + b·z`, `z` standardised on the training games, ridge penalty 4 on `b`, twelve Newton steps, fitted on training games only.
- Score: Brier difference (challenger − pooled rate of the same training games), SE clustered by date.

### 6.2 Baseline hit rate, calibration and Brier score (983 test games) [M]

| Rung | Realised hit % | Predicted by the table % | Difference (points) | Brier score |
|---|---:|---:|---:|---:|
| NO Over + 20 | 89.73 | 88.72 | +1.01 | 0.0924 |
| NO Over + 25 | 93.59 | 93.38 | +0.21 | 0.0600 |
| NO Over + 30 | 95.52 | 96.10 | −0.58 | 0.0428 |
| NO Over + 35 | 97.56 | 97.51 | +0.05 | 0.0238 |
| YES Over − 20 | 88.71 | 88.93 | −0.22 | 0.1002 |
| YES Over − 25 | 93.79 | 93.71 | +0.08 | 0.0582 |
| YES Over − 30 | 96.64 | 96.81 | −0.17 | 0.0325 |
| YES Over − 35 | 99.08 | 98.64 | +0.44 | 0.0091 |

The table is within 0.6 points at every rung from 25 out.

### 6.3 Challengers: Brier difference × 10⁴ ± SE (negative = better than the table) [M]

| Rung | Pace `P` | Mismatch | Twin gap | `tmin` | `tmax` | Efficiency | Spread |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO Over + 20 | +4.1 ± 2.7 | +0.1 ± 1.9 | −0.8 ± 0.9 | +2.0 ± 1.3 | +5.8 ± 3.4 | +3.3 ± 3.6 | −1.8 ± 1.2 |
| NO Over + 25 | +1.9 ± 1.1 | +0.3 ± 0.4 | +0.4 ± 0.4 | **+2.0 ± 0.9** | +2.2 ± 1.2 | +2.2 ± 2.6 | −1.6 ± 1.0 |
| NO Over + 30 | −0.3 ± 0.6 | +0.6 ± 0.5 | +0.2 ± 0.7 | −0.2 ± 0.4 | +0.1 ± 0.9 | +0.5 ± 0.3 | 0.0 ± 0.4 |
| NO Over + 35 | +0.3 ± 0.3 | +0.2 ± 0.2 | +0.2 ± 0.2 | +0.4 ± 0.4 | +0.2 ± 0.2 | +0.3 ± 0.2 | −0.2 ± 0.2 |
| YES Over − 20 | +0.5 ± 0.4 | −0.8 ± 2.0 | +0.3 ± 0.7 | +1.2 ± 1.9 | −0.1 ± 0.8 | +0.4 ± 0.9 | +1.6 ± 2.1 |
| YES Over − 25 | +0.2 ± 0.4 | −1.4 ± 1.0 | +0.1 ± 0.6 | +0.4 ± 0.4 | −0.4 ± 0.8 | +0.2 ± 0.3 | +0.6 ± 0.5 |
| YES Over − 30 | +0.7 ± 1.0 | **+0.6 ± 0.3** | 0.0 ± 0.1 | +0.1 ± 0.8 | +1.1 ± 0.9 | +0.1 ± 0.1 | +0.1 ± 0.2 |
| YES Over − 35 | +0.3 ± 0.5 | **−0.2 ± 0.1** | 0.0 ± 0.1 | 0.0 ± 0.6 | +0.4 ± 0.3 | 0.0 ± 0.1 | +0.1 ± 0.1 |

Selection view: realised hit % of the fifth of test games the challenger rated least safe / most safe (196 games each):

| Rung | Mismatch | Twin gap | Pace | Spread |
|---|---|---|---|---|
| NO Over + 25 | 92.9 / 91.3 | 94.9 / 92.3 | 95.4 / 92.3 | 92.9 / 94.9 |
| NO Over + 30 | 95.4 / 93.4 | 95.9 / 96.9 | 94.4 / 95.4 | 94.9 / 96.4 |
| YES Over − 25 | 91.3 / 95.4 | 93.4 / 92.9 | 95.9 / 94.4 | 93.4 / 93.4 |
| YES Over − 30 | 98.0 / 95.4 | 96.9 / 96.9 | 96.9 / 96.9 | 96.4 / 96.4 |

Reading:

- **The twin total gap, the feature this brief is about, never moves a rung by more than 1 SE.** Its fold coefficients are small and change sign (for NO Over + 25: +0.05, −0.02, −0.07, −0.02). The legs it rated safest for NO Over + 25 hit 92.3%; the legs it rated least safe hit 94.9%.
- **Pace makes things worse where it does anything** (NO Over + 20 and + 25).
- **Mismatch on the YES side is inconsistent across rungs:** better at − 25 (−1.4 ± 1.0; selection 91.3% → 95.4%), worse at − 30 (+0.6 ± 0.3; selection reversed), a rounding-error gain at − 35 with fold coefficients −0.05, +0.11, +0.12, +0.27. A real effect would not flip between adjacent rungs.
- **The closing spread is the only feature with a consistent sign** (NO Over coefficients +0.13 to +0.17 in every fold at + 25; −1.6 ± 1.0). That is CLA-085's "NO Over is safer at spread 25+" and it is not a KenPom field.
- Of 56 comparisons, three exceed 2 SE in either direction, the number chance alone produces.

---

## 7. Real Kalshi legs

### 7.1 Hit rate by distance from the sharp close (legs with a two-sided quote; SE clustered by date) [M]

`table` = share of **earlier-date** lined games whose residual would have cleared the same distance (walk-forward, no other input). `cal_p` = the production model probability stored with the quote.

| Side | Distance | Legs | Games | Hit % | Ask % | Mid % | Table % | `cal_p` % | Hit − ask | Hit − table |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | 10–14 | 464 | 374 | 82.3 | 78.6 | 77.5 | 78.4 | 77.3 | +3.7 ± 2.4 | +4.0 ± 2.4 |
| NO | 15–19 | 713 | 529 | 86.0 | 86.7 | 85.3 | 85.6 | 81.8 | −0.7 ± 1.5 | +0.3 ± 1.6 |
| NO | 20–24 | 792 | 539 | 90.3 | 91.7 | 90.3 | 90.5 | 86.4 | −1.4 ± 1.5 | −0.2 ± 1.6 |
| NO | 25–29 | 315 | 263 | 95.6 | 95.7 | 94.3 | 94.3 | 89.8 | −0.2 ± 1.4 | +1.3 ± 1.4 |
| NO | 30+ | 143 | 99 | 93.7 | 98.5 | 97.3 | 97.0 | 94.6 | −4.8 ± 2.3 | −3.3 ± 2.3 |
| YES | 10–14 | 757 | 586 | 77.8 | 78.4 | 77.4 | 76.3 | 82.1 | −0.6 ± 1.8 | +1.5 ± 1.7 |
| YES | 15–19 | 760 | 601 | 84.0 | 86.9 | 85.7 | 84.5 | 87.8 | −3.0 ± 1.4 | −0.6 ± 1.5 |
| YES | 20–24 | 817 | 565 | 90.8 | 92.6 | 91.3 | 91.1 | 92.6 | −1.8 ± 1.2 | −0.3 ± 1.2 |
| YES | 25–29 | 264 | 208 | 94.7 | 95.9 | 94.6 | 94.7 | 94.7 | −1.2 ± 1.6 | −0.1 ± 1.5 |
| YES | 30+ | 68 | 46 | 100 | 98.6 | 97.1 | 97.9 | 97.4 | +1.4 | +2.1 |

- **A leg reaches 90% only from about 20–22 points out and 93–95% from 25.** No leg in the panel carried an ask of 90¢ or more inside 15 points.
- **Distance from the DraftKings close, with nothing else, matches the Kalshi mid row by row.**
- NO Over at 30+ is the one soft cell: 93.7% against a 97.0% table and a 98.5¢ ask (99 games, 6 busts; 1.4 SE under the table). On the 2,230-game table the same rung hit 95.96% and in the walk-forward test 95.52% against 96.10% predicted. Treat NO Over + 30 as a 95.5% leg, not a 97% leg, until more legs settle.

### 7.2 Which probability to trust [M]

| Set | Legs | Hit % | Ask | Mid | Table | `cal_p` | Brier: ask / mid / table / `cal_p` |
|---|---:|---:|---:|---:|---:|---:|---|
| All legs | 6,137 | 83.18 | 83.93 | 82.75 | 82.49 | 84.90 | 0.1295 / 0.1294 / **0.1291** / 0.1363 |
| NO, ask ≥ 90¢ | 1,257 | 92.20 | 93.61 | 92.20 | 92.05 | 88.05 | 0.0718 / 0.0716 / 0.0717 / 0.0751 |
| YES, ask ≥ 90¢ | 1,237 | 91.84 | 93.58 | 92.26 | 91.89 | 93.38 | 0.0747 / 0.0744 / **0.0741** / 0.0753 |
| Ask ≥ 90¢, distance 15–24 | 1,704 | 90.49 | 92.24 | 90.87 | 90.45 | 89.66 | 0.0861 / 0.0859 / 0.0860 / 0.0881 |
| Ask ≥ 90¢, distance ≥ 25 | 790 | 95.32 | 96.53 | 95.17 | 95.25 | 92.94 | 0.0454 / 0.0452 / **0.0447** / 0.0473 |
| `cal_p` ≥ 0.90 | 1,887 | 90.67 | 92.45 | 91.12 | 90.68 | 94.31 | 0.0819 / 0.0817 / 0.0817 / 0.0857 |
| `cal_p` ≥ 0.90, distance < 15 | 104 | **74.04** | 79.05 | 77.91 | 76.22 | **92.80** | 0.1891 / 0.1879 / 0.1903 / 0.2260 |

Calibration of the table probability on real legs, by bin:

| Table bin | Legs | Games | Table % | Mid % | Ask % | Realised % | Realised − table ± SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80–85% | 919 | 578 | 82.47 | 82.92 | 84.14 | 82.92 | +0.45 ± 1.09 |
| 85–90% | 1,257 | 564 | 87.59 | 87.85 | 89.20 | 87.27 | −0.32 ± 0.94 |
| 90–93% | 1,036 | 550 | 91.31 | 91.18 | 92.51 | 91.12 | −0.19 ± 1.08 |
| 93–96% | 672 | 421 | 94.23 | 94.19 | 95.53 | 94.94 | +0.71 ± 0.85 |
| 96–98% | 190 | 151 | 96.91 | 96.91 | 98.27 | 95.79 | −1.12 ± 1.54 |
| 98%+ | 43 | 38 | 98.54 | 97.62 | 98.95 | 97.67 | −0.87 ± 2.44 |

- **The table is calibrated to within 1.1 points in every bin and is an independent second opinion on the mid** (it uses a different book and no Kalshi price).
- **The ask is rich in every bin above 80%:** 1.2–1.4 points above the mid and 0.6–2.5 points above the realised rate. The mid is fair.
- **The production `cal_p` is the wrong tool for this family.** It under-rates NO legs by 4 points (88.1% claimed, 92.2% realised) and badly over-rates legs near the line: the 104 legs it called 92.8% inside 15 points hit 74.0%, as the table (76.2%) said they would. CLA-103 found the same pattern through the model-minus-mid gap [R]; distance explains it.
- Disagreement between table and mid is rare: of 905 legs with table ≥ 93%, one had a mid under 90%.

### 7.3 The rule as it would have selected (one leg per game and side: the first tracked rung at or beyond the distance) [M]

| Rule | Legs = games | Dates | Hits | Hit % | Lower bound | Mean ask ¢ | Mean mid ¢ | Table % | Mean distance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NO Over, distance ≥ 20 | 558 | 17 | 499 | 89.43 | | 91.5 | 90.1 | 90.3 | 21.5 |
| **NO Over, distance ≥ 25** | 269 | 17 | 257 | **95.54** | 92.37 | 95.6 | 94.2 | 94.2 | 26.2 |
| NO Over, distance ≥ 30 | 99 | 16 | 93 | 93.94 | 87.40 | 98.3 | 97.0 | 96.6 | 31.5 |
| YES Over, distance ≥ 20 | 573 | 19 | 514 | 89.70 | | 92.3 | 91.0 | 90.8 | 21.5 |
| **YES Over, distance ≥ 25** | 213 | 18 | 200 | **93.90** | 89.84 | 95.8 | 94.5 | 94.6 | 26.0 |
| YES Over, distance ≥ 30 | 46 | 11 | 46 | 100 | 92.29 | 98.4 | 96.9 | 97.5 | 31.6 |
| Both sides, distance ≥ 25 | 482 | 18 | 457 | 94.81 | 92.46 | | | | |

By closing spread (distance ≥ 25):

| Spread | NO Over | YES Over |
|---|---|---|
| Under 7 | 121 / 127 = 95.3% | 83 / 89 = 93.3% |
| 7–24.5 | 100 / 106 = 94.3% | 91 / 96 = 94.8% |
| 25 or more | 36 / 36 = 100% (lower bound 90.4) | 26 / 28 = 92.9% |

- Of the 12 NO Over busts, 4 were overtime games and 6 had a spread under 7.
- Direction matches CLA-085: NO Over is safest with a 25+ favourite; YES Over is weakest there [R].
- Supply: 15.8 NO and 11.8 YES qualifying games per slate date at 25+ (minimum 3 and 1); 6.2 and 4.2 at 30+.
- Price at 25+: mean quoted spread 2.7¢; 406 of 790 legs were asked at 97¢ or more, 232 at 95¢ or less.

### 7.4 Independence [M]

Dispersion = variance of busts per date ÷ binomial variance (one leg per game).

| Set | Legs | Dates | Busts | Dispersion | Most busts in one date | Dates with 2+ busts |
|---|---:|---:|---:|---:|---:|---:|
| NO Over ≥ 25 | 269 | 17 | 12 | 1.23 | 2 | 2 |
| YES Over ≥ 25 | 213 | 18 | 13 | 0.87 | 4 | 4 |
| Both | 482 | 18 | 25 | 0.94 | 5 | 6 |
| NO Over ≥ 30 | 99 | 16 | 6 | 0.80 | 1 | 0 |

No same-date clustering, matching CLA-085's game-level figures of 1.055 (NO Over + 25) and 0.749 (YES Over − 25) [R]. Two tail-total legs from different games are independent to within measurement. Within one game the NO Over ceiling and the YES Over floor cannot both bust, but any other leg from that game is correlated with them, so a booster should come from a game with no other leg on the ticket.

### 7.5 The twin on real tail legs [M]

Legs at distance ≥ 15 with both teams at four prior games (3,867 legs). Terciles of the twin's view, from "riskier for this side" to "safer"; cell = hit − mid in points ± SE.

| Feature | Low | Middle | High |
|---|---:|---:|---:|
| Twin gap, signed toward safety | −1.4 ± 1.4 | +0.6 ± 1.8 | −0.2 ± 1.1 |
| Mismatch | −1.5 ± 1.1 | +0.4 ± 1.3 | +0.2 ± 1.1 |
| Closing spread | −1.3 ± 1.5 | −0.7 ± 1.2 | +1.0 ± 0.9 |

At distance ≥ 20 by side:

| Side | Feature | Low | Middle | High |
|---|---|---:|---:|---:|
| NO | Twin gap toward safety | −0.9 ± 1.7 | −1.4 ± 3.2 | +1.9 ± 1.0 |
| YES | Twin gap toward safety | +0.9 ± 1.9 | +1.4 ± 1.9 | −2.8 ± 1.8 |
| NO | Mismatch | −1.3 ± 1.4 | +0.1 ± 2.3 | +0.8 ± 2.3 |
| YES | Mismatch | −2.0 ± 2.1 | −0.2 ± 1.5 | +1.7 ± 2.2 |

- The twin gap points the right way for NO legs and the wrong way for YES legs, each under 2 SE. Together they are noise.
- Mismatch on YES legs keeps the sign of §5.4 (low mismatch −2.0, high +1.7) and stays inside 1 SE. Three views, one direction, no significance: a lead.

### 7.6 Line movement (not a KenPom field; recorded because it surfaced) [M]

| Open-to-close move | Games | NO Over + 25 | NO Over + 30 | YES Over − 25 |
|---|---:|---:|---:|---:|
| Fell 1 point or more | 961 | 92.7% | 95.6% | 94.3% |
| Within 1 point | 339 | 93.5% | 97.3% | 92.3% |
| Rose 1 point or more | 930 | 94.2% | 95.8% | 93.9% |

- NO Over + 25 after a falling total: 92.7% against 94.0% elsewhere (z = 1.2 [C]); November 92.3% against 93.8%, December 93.5% against 94.3%. On the Kalshi one-per-game set: 127 / 134 against 130 / 135 at 25+, and 45 / 49 against 48 / 50 at 30+.
- Half of the NO Over 25+ legs sit in games whose total fell (134 of 269, against 43% of all games): a rung listed around the opening total ends up further above the close when the total falls. That selection may be part of the soft NO Over 30+ cell.
- The feature-set tercile in §5.1 (44 / 30 / 28) overstates it. On all 2,230 games it is a 1.3-point lean. Logged as a flag, not a veto.

---

## 8. Booster rule (shadow) and thresholds [H, on the measurements above]

### 8.1 Probability

```
distance   = rung − sharp_total            (NO Over)
           = sharp_total − rung            (YES Over)
p_table    = lookup[side][floor(distance)]            # CLA-119_scripts/lookup_table.json
p_table_lb = Wilson 95% lower bound of the same cell
p_hit      = min(p_table, kalshi_mid)
```

Lookup (2,230 lined games, Nov 1–Dec 23) [M]:

| Distance | NO Over % (lower bound) | YES Over % (lower bound) |
|---:|---|---|
| 15 | 82.56 (80.93) | 81.35 (79.68) |
| 18 | 86.77 (85.30) | 85.70 (84.18) |
| 20 | 88.97 (87.60) | 88.92 (87.55) |
| 22 | 90.81 (89.54) | 91.57 (90.34) |
| 25 | 93.45 (92.35) | 93.81 (92.73) |
| 27 | 94.98 (93.99) | 95.34 (94.38) |
| 30 | 95.96 (95.07) | 96.82 (96.00) |
| 32 | 96.73 (95.90) | 97.67 (96.96) |
| 35 | 97.58 (96.85) | 98.79 (98.24) |
| 40 | 98.48 (97.88) | 99.37 (98.95) |

### 8.2 Admission rules

| # | Rule | Threshold | Basis |
|---|---|---|---|
| A1 | Series | `KXNCAAMBTOTAL` only; men's Division I; both teams in the ESPN crosswalk | §3 |
| A2 | Sharp total | DraftKings (or consensus) full-game total no older than 15 minutes at the quote | §3: the test used the close; quotes were a median 0.84 h before tip |
| A3 | Distance | ≥ 25 points on either side | §7.3: 95.5% and 93.9% on real legs; table lower bounds 92.35 and 92.73 |
| A4 | Probability | `p_hit ≥ 0.93` and `p_table_lb ≥ 0.92` | §6.2, §7.2 |
| A5 | Agreement | `|kalshi_mid − p_table| ≤ 0.03`; otherwise reject as a stale-line join | §7.2: disagreement beyond this was 3 legs in about 900 |
| A6 | Price | side ask ≤ `p_table + 0.02`; side spread ≤ 4¢ (existing BP-87 guardrail) | §7.2: the ask runs 1.2–1.4 points above the mid; mean spread 2.7¢ |
| A7 | NO Over + 30 cap | `p_hit` capped at 0.955 for NO Over at distance ≥ 30 | §7.1: 93.9% on 99 games against 96.6% table |
| A8 | YES Over veto | closing spread ≥ 25 | CLA-085: 93.5% against 96.8% predicted at − 30 [R]; here 26 / 28 |
| A9 | One per game | at most one tail-total leg per game; none from a game that already has a leg on the ticket | §7.4 |
| A10 | Exposure | if the qualifying rung on a game is at its cap, move to a **different game**. Never step in to a nearer rung | standing rule |
| A11 | Ticket | Protected Picks on; the leg does not replace a `*PROT` YES prop; BP-87's one ticket per NO leg per slate still applies | standing rules |

Tiers for logging:

- **Tier 1: distance 25–29.** Asked at about 95.7¢ for a 94–96% leg. The best trade of safety against price.
- **Tier 2: distance ≥ 30.** Safer by the table (96–97%) but asked at 98¢+. Worth taking only at the mid or better.

### 8.3 What KenPom does in this rule

Nothing gates. Each candidate row logs the vendor fields and the twin fields (§9) and three flags:

| Flag | Definition | Why it is logged |
|---|---|---|
| `flag_tempo_clash` | twin mismatch ≥ 3.5 possessions per 40 (vendor scale: `|AdjTempo` difference`|` ≥ 4.1 [C: 3.5 × 2.70 / 2.33]) | Lead L1: YES Over floor about 3 points safer |
| `flag_same_tempo_pair` | both twin tempo effects ≤ −1, or both ≥ +1 (vendor scale: both `AdjTempo` at least 1.16 from the league mean on the same side) | Lead L1, other side |
| `flag_line_fell` | sharp total at the quote ≤ opening total − 1 | Lead L2: NO Over about 1.3 points weaker |

### 8.4 Dollar picture [C]

- A $10 protected ticket at 100× pays $1,000. Adding one NO Over leg at 95.6¢ multiplies the payout by 1 / 0.956 = 1.046 (to about $1,046) and the hit chance by 0.955. Net effect on expected value: 1.046 × 0.955 = 0.999, a wash.
- The YES Over leg at 95.8¢ and 93.9%: 1.044 × 0.939 = 0.980, a 2% drag at the ask. It needs a fill at the mid (94.5¢) to be neutral.
- A Tier 2 leg at 98.3¢ and the table's 96.0%: 1.017 × 0.960 = 0.977. Buy at the mid or skip.
- Shadow stake is **$0.00** while CoS-037 stands.

---

## 9. Exact feature definitions for the logger

Vendor (per snapshot; league means recomputed from the 365 rows, currently `T̄` = 68.4269 and `Ē` = 107.7009 [M]):

| Field | Definition |
|---|---|
| `kp_pace_exp` | `AdjTempo_a × AdjTempo_b ÷ T̄` |
| `kp_tempo_mismatch` | `|AdjTempo_a − AdjTempo_b|` |
| `kp_total` | `kp_pace_exp × (AdjOE_a × AdjDE_b + AdjOE_b × AdjDE_a) ÷ (Ē × 100)` |
| `kp_total_gap` | `kp_total − sharp_total` |
| `kp_snapshot_eligible` | `manifest.captured_at_utc < quote_ts_utc` and `< tip_utc`. If false, all `kp_*` fields are written as null |

Join on ESPN id through `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` (rebuilt per snapshot), never on the display name: a plain name match loses 325 of 2,233 lined games [R].

Golden values for the formula (Arizona St. `AdjTempo` 65.8145, `AdjOE` 114.991, `AdjDE` 100.356; Idaho 66.7259, 107.491, 112.283) [M]: `kp_pace_exp` 64.178, `kp_tempo_mismatch` 0.911, `kp_total` 141.22 (additive form 140.87). These verify arithmetic only; that game was played before the capture. The as-of twin for the same game gave pace 65.59 and total 145.90 against a close of 143.5 and a final of 132.

Twin: §4.1. The logger should store `tw_asof_date` (the last game date in the fit) and each team's game count; write nulls when either team has fewer than four games.

---

## 10. Prototype

`CLA-119_scripts/cla119_kenpom_tail_totals_proto.py` (Python, standard library only, **not executed here**). It contains:

- `load_kenpom(snapshot_dir, crosswalk)` with the manifest-time eligibility check;
- `kp_features(home, away, league)` for §9;
- `AsOfTwin.fit(games_before)` and `.features(home_id, away_id)`, the same ridge Gauss–Seidel as §4.1;
- `p_table(side, distance)` reading `lookup_table.json`;
- `evaluate_candidate(...)` applying A1–A11 and returning a shadow row in the §11 schema;
- `selftest()` asserting the golden values of §9 and three lookup cells.

Core of the evaluator:

```python
def evaluate_candidate(leg, sharp, lookup, kp=None, twin=None, now_utc=None):
    reasons = []
    side = leg["side"]                                   # "no" or "yes" on the Over contract
    dist = (leg["rung"] - sharp["total"]) if side == "no" else (sharp["total"] - leg["rung"])
    if not leg["series"].startswith("KXNCAAMBTOTAL"):    reasons.append("A1_series")
    if (quote_ts - sharp_ts).total_seconds() > 900:       reasons.append("A2_sharp_total_stale")
    if dist < 25:                                         reasons.append("A3_distance_lt_25")
    p_tab, p_lb, n_tab = lookup.cell(side, dist)          # distance is floored to a whole point
    mid = (leg["bid"] + leg["ask"]) / 2.0
    p_hit = min(p_tab, mid)
    if side == "no" and dist >= 30:
        p_hit = min(p_hit, 0.955)                         # A7
    if p_hit < 0.93 or p_lb < 0.92:                       reasons.append("A4_probability")
    if abs(mid - p_tab) > 0.03:                           reasons.append("A5_mid_table_disagree")
    if leg["ask"] > p_tab + 0.02:                         reasons.append("A6_ask_rich")
    if leg["ask"] - leg["bid"] > 0.04:                    reasons.append("A6_spread_gt_4c")
    if side == "yes" and sharp["spread_fav"] >= 25:       reasons.append("A8_yes_over_blowout_spread")
    if leg.get("ticket_has_same_game_leg"):               reasons.append("A9_same_game")
    row = shadow_row(leg, sharp, dist, p_tab, p_lb, n_tab, mid, p_hit, kp, twin, reasons)
    row["decision"] = "shadow_pass" if not reasons else "shadow_reject"
    row["would_stake_usd"] = 0.00                         # CoS-037: NCAAB is shadow only
    return row
```

The twin fit, in full:

```python
def fit(self, games, sweeps=6, k_t=2.5, k_e=4.0):
    # games: dicts with home, away, pace40, eff_home, eff_away, site (1 home, 0 neutral); earlier dates only
    mu_t = mean(g["pace40"] for g in games)
    mu_e = mean((g["eff_home"] + g["eff_away"]) / 2 for g in games)
    by_team = defaultdict(list)
    for g in games:
        by_team[g["home"]].append((g["away"], g["pace40"], g["eff_home"], g["eff_away"],  g["site"]))
        by_team[g["away"]].append((g["home"], g["pace40"], g["eff_away"], g["eff_home"], -g["site"]))
    for _ in range(sweeps):
        for i, rows in by_team.items():
            n = len(rows)
            self.t[i] = sum(p - mu_t - self.t.get(o, 0.0) for o, p, f, a, s in rows) / (n + k_t)
            self.o[i] = sum(f - mu_e - s * self.hc - self.d.get(o, 0.0) for o, p, f, a, s in rows) / (n + k_e)
            self.d[i] = sum(a - mu_e + s * self.hc - self.o.get(o, 0.0) for o, p, f, a, s in rows) / (n + k_e)
    self.mu_t, self.mu_e = mu_t, mu_e
```

---

## 11. Shadow-output schema

One JSON line per evaluated candidate, appended to `research/claude_architect/shadow/cla119_ncaab_tail_totals.jsonl` [H]. Rows are never rewritten; settlement fields arrive in a second row type keyed by `candidate_id`.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `"cla119.v1"` |
| `candidate_id` | string | `market_ticker + "|" + side + "|" + quote_ts_utc` |
| `logged_at_utc`, `slate_date` | string | |
| `series`, `event_ticker`, `market_ticker`, `side`, `rung` | string / number | Kalshi identity; `side` is `no` or `yes` on the Over contract |
| `espn_event_id`, `home_espn_id`, `away_espn_id`, `neutral`, `tip_utc` | | Game identity |
| `quote_ts_utc`, `bid`, `ask`, `mid`, `side_spread` | number | Kalshi quote for the side |
| `sharp_book`, `sharp_total`, `sharp_total_ts_utc`, `sharp_total_open`, `total_move`, `sharp_spread_fav` | | Sharp line at the quote |
| `distance`, `tier` | number, int | §8.1; tier 1 or 2 |
| `p_table`, `p_table_lb`, `table_n`, `table_version` | | Lookup cell and its provenance |
| `p_hit` | number | `min(p_table, mid)` after A7 |
| `prod_cal_p` | number / null | Production model value, for comparison only |
| `kp_snapshot_id`, `kp_captured_at_utc`, `kp_snapshot_eligible` | | Feed provenance |
| `kp_adjt_home`, `kp_adjt_away`, `kp_pace_exp`, `kp_tempo_mismatch`, `kp_total`, `kp_total_gap` | number / null | §9 |
| `tw_asof_date`, `tw_n_home`, `tw_n_away`, `tw_pace_exp`, `tw_tempo_mismatch`, `tw_total`, `tw_total_gap` | | Twin |
| `flag_tempo_clash`, `flag_same_tempo_pair`, `flag_line_fell` | bool | §8.3 |
| `veto_reasons` | list of strings | Rule ids that failed; empty when passed |
| `decision` | string | `shadow_pass` or `shadow_reject` |
| `would_stake_usd` | number | 0.00 while the ban stands |
| Settlement row: `candidate_id`, `final_total`, `overtime`, `hit`, `graded_at_utc` | | Filled from the ESPN summary |

Example (the quote, the line and the KenPom values are made up; `p_table` and `p_table_lb` are the real lookup cell for NO Over at distance 26):

```json
{"schema_version":"cla119.v1","candidate_id":"KXNCAAMBTOTAL-27JAN03XXXYYY-172|no|2027-01-03T23:10:00Z","slate_date":"2027-01-03","series":"KXNCAAMBTOTAL","side":"no","rung":171.5,"bid":0.93,"ask":0.95,"mid":0.94,"side_spread":0.02,"sharp_book":"draftkings","sharp_total":145.5,"sharp_total_open":147.5,"total_move":-2.0,"sharp_spread_fav":6.5,"distance":26,"tier":1,"p_table":0.9404,"p_table_lb":0.9298,"table_n":2230,"p_hit":0.94,"kp_snapshot_id":"kenpom/2027-01-03","kp_snapshot_eligible":true,"kp_pace_exp":66.9,"kp_tempo_mismatch":4.6,"kp_total":146.8,"kp_total_gap":1.3,"flag_tempo_clash":true,"flag_same_tempo_pair":false,"flag_line_fell":true,"veto_reasons":[],"decision":"shadow_pass","would_stake_usd":0.0}
```

---

## 12. Promotion criteria

### 12.1 The line-relative booster (rule A1–A11)

| Stage | Requirement | Stake |
|---|---|---|
| Shadow (now) | Log every qualifying leg. Re-fit the lookup weekly on all settled lined games | $0 |
| Review gate | At least 300 settled shadow legs per side at distance ≥ 25 over at least 20 slate dates after Dec 26; hit ≥ 93% with Wilson lower bound ≥ 90%; `|hit − mean p_hit|` ≤ 2 points; date dispersion ≤ 1.5; mean ask − hit ≤ 2 points | $0 |
| Owner decision | The CoS-037 ban is lifted for `KXNCAAMBTOTAL` tail legs only, or it is not. This report does not recommend either | |
| Stage 1, if allowed | One such leg per ticket; tickets of $10 or less; at most $50 of ticket stake per slate carrying one; NO Over side first | ≤ $10 per ticket |
| Demotion | Rolling 200-leg hit rate under 90%, or two dates with three or more busts inside ten slate dates, or `hit − p_hit` under −3 points over 200 legs: back to shadow | $0 |

Pass probability of the review gate if the true rate is 94.5%: the lower-bound condition needs 281 hits in 300 (93.7%), which a 94.5% leg clears 78% of the time (exact binomial) [C]. If it fails narrowly, extend to 500 legs before judging.

### 12.2 KenPom features as filters

A `kp_*` field may gate a leg only when all of these hold:

1. A dated archive exists: at least 40 daily snapshots, each captured before that day's first tip, and at least 1,500 lined games scored with the snapshot of their own morning.
2. Against the lookup, the paired Brier improvement is at least 2 date-clustered SE on at least two of the four core rungs (NO Over + 25 and + 30, YES Over − 25 and − 30), with the same coefficient sign in every weekly fold.
3. The effect survives a finer-band check (bust rate by quintile on both sides of any cut) and a continuous control for closing spread and total.
4. It appears again on real Kalshi legs as hit − mid of at least 2 SE.

Retirement rule: after 1,500 forward games, if `|corr(kp_total_gap, residual)|` is under 0.05, drop the gap from the candidate list. With n = 1,500 the SE of a correlation is 0.026, so a true r of 0.07 would show at 2.7 SE [C].

### 12.3 Lead L1 (tempo clash protects the YES Over floor)

- Forward test: YES Over − 25 hit rate in `flag_tempo_clash` games against `flag_same_tempo_pair` games.
- Needed: about 800 games per cell to see a 3-point gap at 2.5 SE (SE = √(0.056 × 2 / 800) = 1.2 points [C]). Each cell is about 23% of lined games, so roughly 3,500 lined games: the rest of this season.
- If confirmed: use it as a tie-break between two YES Over candidates, never to admit a leg under 25 points.

### 12.4 Lead L2 (falling total weakens NO Over)

- Same test design on `flag_line_fell`. Current size 1.3 points at z = 1.2. No action until z ≥ 2.5 on forward games.

---

## 13. Tickets

| # | Ticket | Owner | Size |
|---|---|---|---|
| K1 | Keep one KenPom capture per day, timestamped before the first tip, never overwritten. Today the folder holds one date. Without this, criterion 12.2-1 can never be met (same ask as CLA-051 and CLA-085 job J1) | Guardian | Small |
| K2 | Shadow logger for §11: evaluate every `KXNCAAMBTOTAL` rung at distance ≥ 20 at each tracker pass; write pass and reject rows | Research | Medium |
| K3 | Weekly job: rebuild the twin, the lookup and the §6–§7 tables; alert when any 25+ cell moves more than 2 points | Research | Small |
| K4 | Replace the production `cal_p` for NCAAB totals with `min(mid, p_table)` in tracker displays and audits. Evidence: §7.2 (Brier 0.1363 against 0.1291; 74% realised where it claimed 93%) | Bet Placer, after owner review | Small |
| K5 | Record the opening total and the sharp total at each quote, so `total_move` and `distance` are computed from the line that existed at the quote and not from the close | Research | Small |
| K6 | Fix the twin's site term (fit it on conference games, or add a pre-season prior) before anyone uses the twin for margins | Research | Small |

---

## 14. Limits

- **One season segment.** 53 slate dates (Nov 1–Dec 23), 2,230 lined games, non-conference play. Conference play is slower, more familiar and has fewer 25-point favourites; every rate here should be re-measured in January.
- **Four walk-forward blocks, 25 test dates.** Enough to rule out a large effect, not a small one: at these sample sizes a filter worth under about 2 points of hit rate would be missed.
- **The twin is not KenPom.** It lacks the pre-season prior, the recency weighting and the vendor's possession formula. It matches the Dec 26 columns at 0.97–0.996 and reproduces the vendor's leaked result almost exactly (§4.4), which is the best available evidence that the null result transfers. Only a dated archive can prove it.
- **Distance was measured against the DraftKings close, not the line at the quote.** Quotes were a median 0.84 hours before tip and the open-to-close move has an SD of 2.65 points, small against a 25-point distance, but a live rule sees a slightly different number (ticket K5).
- **The Kalshi panel is the tracker's choice of rungs**, about 9.5 per game, 19 dates. Rungs it did not track are not represented. The 30+ cells have 99 and 46 games.
- **One sharp book.** The close is ESPN's DraftKings line. The multi-book NCAAB closes are in parquet files this runner cannot read.
- **Overtime** drives 28% of upper-tail busts and was not modelled beyond the spread bands of CLA-085.
- **No forward slate.** The four games on the Dec 27 scoreboard are Division I against non-Division I and carry no line, so no live candidate table could be produced from the legitimately as-of snapshot.
- **A flaw in the line-move table of §5.1:** it is the 1,422-game subset; the full-sample version in §7.6 is the one to quote.
- The Python prototype has not been run. Its first test is `selftest()`.

---

## Appendix A. Files written

`research/claude_architect/reports/CLA-119_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `kt_rows.jsonl` | 2,596 | 2,231 game rows (`typ: "g"`) with the as-of twin state of both teams, plus 365 final-state team rows (`typ: "team"`) |
| `feat.jsonl` | 2,230 | One row per lined game: close, final, residual `r`, overtime, spread, and the features of §4.1 |
| `wf_logit.jsonl` | 7,864 | Walk-forward test rows: 983 games × 8 rungs, baseline and seven challenger probabilities, fold coefficients |
| `kal_tot.jsonl`, `kal_tot2.jsonl` | 6,137 | Tracked Kalshi NCAAB total legs joined to the close and the twin; the second adds `soff` (distance) and the walk-forward `ptab` |
| `lookup_table.json` | 36 cells | Distance 10–45, hits, rate and Wilson lower bound for NO Over and YES Over |
| `cla119_kenpom_tail_totals_proto.py` | | Prototype, not executed |
| `README.md` | | Field guide and the program notes |
