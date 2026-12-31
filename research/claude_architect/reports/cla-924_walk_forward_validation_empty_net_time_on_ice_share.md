# CLA-924 — Walk-Forward Validation, Pass 4: Empty-Net Time-on-Ice Share (NHL-10)

**Author:** Claude Architect, Worker 4 (Devon builds; Maya audits in §10) · **Run:** December 30, 2026, 5:04–5:55 AM PT
**Scope:** NHL only. The mechanism does not exist in the other five core sports (CLA-529 covered the cross-sport analogues).
**Status:** research and shadow spec. No bets, RFQs, production edits, daemon restarts, SQLite opens, commits or pushes.
**Holdout:** every game dated December 27, 2026 or later was dropped inside the extraction filter before any field was printed. No December 27+ result was read.
**Scripts and extracts:** `research/claude_architect/reports/CLA-924_scripts/`.

Evidence labels: **[M]** measured in this run, **[C]** computed from measured values, **[P]** taken from an earlier report. "pp" means percentage points. "Points" means hockey points (goals plus assists).

---

## 1. Verdict

**Reject again.** Team-level empty-net exposure, built from strictly earlier games, does not improve hit rate or calibration for 90%+ legs, protected floors, NO ceilings, spread boosters or tail-total boosters. It loses to the Kalshi pre-game mid on player legs and to the DraftKings close on game lines. Nothing is promoted. Stake impact: **$0**.

This pass ran five tests that earlier NHL-10 briefs had not run. About 150 cells were examined and none passed.

| Test | Result | n |
|---|---|---:|
| T1. Can prior exposure forecast tonight's empty-net time? | Barely. r = 0.08 for seconds, 0.10 for goals. A plain goal-differential split separates empty-net goals better (14.8% → 24.0%) than the exposure index does (18.1% → 19.8%) | 650 team-games |
| T2. Expanding walk-forward with the pre-game mid as offset, Kalshi points legs | Every exposure arm is worse than the mid in every band. NO 90c+: Brier +3.8 to +6.2 ×10⁻⁴ (t 0.6 to 1.1, wrong direction) | 1,665 out-of-fold legs, 11 dates |
| T3. Walk-forward against the DraftKings close: favourite margin 2+/3+, totals 8+/9+/10+ | The exposure term makes 5 of 6 outcomes worse and 1 flat (−2.5 ×10⁻⁴, t −0.2) | 206 out-of-fold games, 27 dates |
| T4. Placed NHL legs by exposure tercile (cuts frozen before December 1) | Player NO legs: high minus low = −3.3 ± 4.4 pp against the ask (z −0.75). NO spreads and NO totals: no gradient | 853 unique legs (1,918 ticket-leg rows) |
| T5. Dabble NHL legs by exposure tercile | Less: 70.5% / 64.9% / 70.1%. More: 65.6% / 70.0% / 57.5%. No usable ordering | 556 legs |

One post-hoc cell is logged for forward tracking and nothing else (§5.4): NO points legs at 85c+ on teams that rarely pull their own goalie went 234 of 246 against an 89.5c mean mid (game-clustered z 3.1 for the cell, 2.4 against the other terciles). It is one of 12 cells in its table and about 150 in the run, the four December dates before the test window pointed the other way, and it is absent on placed legs.

**Recommendation:** close the NHL-10 walk-forward line. Do not queue another brief on it unless new data arrives: shift charts, or Blaine opening December 27+ results.

---

## 2. What this pass adds, and its limits

Earlier briefs on this catalog row: CLA-068 (first backtest), CLA-158 (walk-forward against the production model: rejected), CLA-248 (prototype), CLA-343 (leg rules), CLA-437 (post-mortem), CLA-529 (cross-sport), CLA-622 (live and sharp-market). None of them tested the feature against the **market**: CLA-158 scored it against our own pmfs.

New in this pass:

1. **An independent source.** Pulled-goalie seconds and empty-net goals rebuilt from box scores (goalie ice time and goals against), not play-by-play.
2. **Market baselines.** The Kalshi pre-game mid for player legs (T2) and the DraftKings close for game lines (T3).
3. **Later dates.** Games through December 26. CLA-158 stopped at December 22.
4. **Placed and Dabble legs** scored with cuts frozen before the first scored date (T4, T5).

Limits, stated plainly:

- **The player-level share was not re-tested.** The play-by-play folder CLA-158 used (`research/nhl/cos050_cos051_2026-12-22/phys/pbp`) is now empty, the CLA-158 extracts are gone, and there are still no shift charts on disk. Only the team-context half of the feature could be rebuilt. For the player half this report relies on CLA-158 [P]: the share identifies who is on the ice, yet moved a 90%+ leg by 0.10 pp and did not improve Brier.
- **Box seconds are a coarser measure.** They include delayed-penalty and end-of-period pulls. They average 39.1 s per team-game here [M]; CLA-158 measured about 61 s per game from play-by-play events [P].
- **Left truncation.** `data/raw/nhl_box` starts on October 16 (game 119). Prior sums miss each team's first few games. This shortens history; it does not leak.
- **One season, one December of market legs.** 11 out-of-fold dates for T2.
- **Tools.** Python was refused in this runner. Every number comes from inline `jq`. The Python in §11 is an unexecuted prototype.
- **No heavy compute.** Each pass ran in seconds on the box, so nothing was sent to Runpod.

---

## 3. Feature definitions

### 3.1 Per-game states from the box score

For each final game with `gameDate < 2026-12-27` (493 games, October 16 – December 26):

| Field | Definition |
|---|---|
| `L` | game length in seconds = max(3600, home goalies' ice time, away goalies' ice time) |
| `pull_T` | seconds team T played with its own goalie off the ice = `L` − sum of T's goalies' ice time |
| `enfs_T` | empty-net-for seconds of T = `pull` of T's opponent |
| `engf_T` | empty-net goals for T = T's goals − goals against charged to the opponent's goalies, minus 1 if T won a shootout (`L` ≥ 3900) |
| `enga_T` | empty-net goals against T = `engf` of the opponent |

**Check against play-by-play [M].** 482 of these games also sit in CLA-622's play-by-play state panel. Empty-net goals match exactly in 475. I inspected five of the seven differences: each is an overtime winner not charged to a goalie (game lengths 3,877–3,893 s), which the play-by-play panel leaves out because it stops at 60:00. Totals: 187 empty-net goals in 493 games; 173 games (35.1%) had at least one.

### 3.2 Strictly prior exposure indices

All sums use games on **earlier dates** only. `ls` is the league mean pulled seconds per team-game to date and `le` the league mean empty-net goals per team-game to date. Shrinkage weight is 10 games.

```
t_enfs = (T.enfs + 10*ls) / (T.n + 10)      o_pull = (O.pull + 10*ls) / (O.n + 10)
t_pull = (T.pull + 10*ls) / (T.n + 10)      o_enfs = (O.enfs + 10*ls) / (O.n + 10)
xenf = t_enfs * o_pull / ls^2     # T expected to attack an empty net (T leads late)
xsix = t_pull * o_enfs / ls^2     # T expected to play six-on-five (T trails late)
xgf  = shrunk(T.engf) * shrunk(O.enga) / le^2     # goal-based version of xenf
sdif = (T.gf - T.ga)/(T.n + 10) - (O.gf - O.ga)/(O.n + 10)   # team-strength control
```

`xenf` of a team equals `xsix` of its opponent by construction. A value of 1.0 is league average. Output: `asof924.jsonl`, 950 team-game rows; 650 have at least 10 prior games for both teams.

---

## 4. T1 — Can prior exposure forecast tonight's empty-net state? [M]

650 team-games with 10+ prior games on both sides.

| Pair | r, all | to Nov 24 (198) | Nov 25–Dec 10 (248) | Dec 11–26 (204) |
|---|---:|---:|---:|---:|
| `xenf` vs tonight's empty-net-for seconds | 0.082 | 0.149 | 0.024 | 0.076 |
| `xgf` vs tonight's empty-net goals for | 0.102 | 0.101 | 0.099 | 0.105 |
| `sdif` vs tonight's empty-net-for seconds | 0.066 | 0.125 | 0.106 | −0.027 |
| `sdif` vs tonight's empty-net goals for | 0.076 | 0.041 | 0.159 | 0.004 |
| `xenf` vs `sdif` | 0.552 | 0.602 | 0.542 | 0.536 |

| Tercile | n | Mean index | Empty-net-for seconds | Team scores an empty-net goal | Team wins |
|---|---:|---:|---:|---:|---:|
| `xenf` low | 216 | 0.61 | 35.5 | 18.1% | 46.8% |
| `xenf` middle | 217 | 0.95 | 39.3 | 17.5% | 53.5% |
| `xenf` high | 217 | 1.45 | 44.8 | 19.8% | 49.8% |
| `sdif` low | 216 | −0.80 | 33.6 | 14.8% | 39.4% |
| `sdif` middle | 217 | 0.00 | 38.6 | 16.6% | 49.8% |
| `sdif` high | 217 | +0.79 | 47.3 | 24.0% | 60.8% |

League mean: 39.9 s and 18.5%. These terciles are pooled (descriptive); the index itself uses only earlier games.

Reading:

- The index explains under 1% of the variance in tonight's empty-net time. CLA-158 found r = 0.11 from play-by-play [P]; the box-score rebuild gives 0.08.
- Half of the index is team strength (r = 0.55 with goal differential), and goal differential alone sorts empty-net goals better: a 9.2 pp spread against 1.7 pp.
- So the empty-net term has almost nothing of its own to add once a market price already holds team strength. T2 and T3 test exactly that.

---

## 5. T2 — Mid-offset expanding walk-forward on Kalshi points legs [M]

### 5.1 Design

- **Legs:** CLA-916's panel `nhl916.jsonl`: 2,400 tracked `KXNHLPTS` legs on 15 dates (December 3–26), each with the pre-game mid `m` (taken 30 minutes before the start, per that brief [P]) and the settled result. 2,339 are NO legs and 61 are YES legs. All 2,400 joined to an exposure row on date + team.
- **Model:** for the event "player reaches the threshold", `log-odds(p) = log-odds(mid) + a + b·z`. Five arms: intercept only (`a0`), `z = ln xenf`, `ln xsix`, `ln xgf`, `sdif`. Ridge 0.1 on `b`, 8 Newton steps.
- **Folds:** for each date from the fifth onward, fit on all earlier dates and predict that date. 11 test dates (December 7–26), 1,665 out-of-fold legs.
- **Score:** Brier of the arm minus Brier of the mid, in units of 10⁻⁴. **Positive is worse than the mid.** The t-statistic is clustered by date.

### 5.2 Brier against the mid

| Band (side, mid) | n | Hit | Mean mid | `a0` | `xenf` | `xsix` | `xgf` | `sdif` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO, 90c+ | 360 | 94.4% | 92.3c | −1.0 (t −0.6) | +6.2 (0.8) | +4.2 (1.1) | +3.8 (0.6) | +4.8 (0.8) |
| NO, 85–90c | 374 | 89.6% | 87.5c | +4.5 (2.0) | +6.6 (0.5) | +8.4 (2.6) | +17.3 (1.6) | +1.5 (0.2) |
| NO, under 85c | 883 | 76.7% | 75.3c | +1.3 (0.3) | +12.6 (0.5) | +1.1 (0.1) | +5.0 (0.2) | +14.6 (0.7) |
| YES (all prices) | 48 | 68.8% | 67.8c | +15.7 (1.7) | +130.1 (1.6) | +68.5 (2.3) | +17.4 (0.2) | +47.9 (0.6) |
| All | 1,665 | 83.2% | 81.5c | +1.9 (0.7) | +13.2 (0.7) | +5.3 (0.9) | +7.9 (0.4) | +10.5 (0.7) |

All 20 exposure cells are positive, meaning worse than the mid. The only negative cell in the table is the intercept-only arm at 90c+, which has no empty-net term.

### 5.3 Coefficient path

Fitted `b` by test date (December 7 → 26):

| Arm | Path |
|---|---|
| `ln xenf` | 0.78, 0.96, 0.88, 1.02, 0.64, 0.66, 0.48, 0.43, 0.41, 0.42, 0.43 |
| `ln xsix` | −0.27, −0.40, −0.26, −0.41, −0.23, −0.19, −0.14, −0.14, −0.04, −0.05, −0.01 |
| `ln xgf` | 0.74, 0.93, 0.67, 0.78, 0.61, 0.60, 0.52, 0.47, 0.43, 0.44, 0.42 |
| `sdif` | 0.36, 0.43, 0.32, 0.41, 0.41, 0.35, 0.34, 0.32, 0.25, 0.25, 0.19 |

The signs are stable in training: more empty-net-for exposure and more team strength go with more points than the mid implies. But every path decays toward zero as data accrues, and the out-of-fold score is worse than the mid. That is the pattern of an early-sample effect that later dates do not repeat. CLA-158 saw the same fade in its last date block [P], and CLA-916 saw it for the block index [P].

### 5.4 Bucket tables (NO legs at 85c+, tercile cuts from earlier dates only)

By `xenf` (the team's chance to attack an empty net):

| Band | Tercile | n | Hit | Mean mid | Hit − mid |
|---|---|---:|---:|---:|---:|
| 90c+ | low | 156 | 94.2% | 92.4c | +1.8 pp |
| 90c+ | middle | 112 | 92.9% | 92.2c | +0.7 pp |
| 90c+ | high | 92 | 96.7% | 92.3c | +4.4 pp |
| 85–90c | low | 143 | 88.1% | 87.6c | +0.5 pp |
| 85–90c | middle | 104 | 91.3% | 87.5c | +3.9 pp |
| 85–90c | high | 127 | 89.8% | 87.4c | +2.4 pp |

By `xsix` (the team's chance to play six-on-five):

| Band | Tercile | n | Hit | Mean mid | Hit − mid |
|---|---|---:|---:|---:|---:|
| 90c+ | low | 104 | 98.1% | 92.2c | +5.9 pp |
| 90c+ | middle | 132 | 93.9% | 92.3c | +1.7 pp |
| 90c+ | high | 124 | 91.9% | 92.5c | −0.5 pp |
| 85–90c | low | 142 | 93.0% | 87.4c | +5.5 pp |
| 85–90c | middle | 131 | 85.5% | 87.7c | −2.2 pp |
| 85–90c | high | 101 | 90.1% | 87.3c | +2.8 pp |

Reading:

- **The out-of-fold sign contradicts the fit.** The training coefficient says high `xenf` means more points, so NO ceilings should hit less. Out of fold, the high-`xenf` 90c+ cell hit *more* (96.7%). A veto built on the fitted sign would have removed the best cell.
- **The low-`xsix` cell is the only one that stands out.** Pooled across both bands it went 234 of 246 (95.1%) in 50 games against an 89.5c mean mid: +5.7 pp, game-clustered z 3.07 [M]. The other two terciles went 441 of 488 in 74 games against 90.1c: +0.3 pp, z 0.19 [M]. Low minus rest is +5.4 pp, game-clustered z 2.38 [M]. The cell beat its mid on 9 of 11 test dates [M].
- **Why it is still only a lead.** It is 1 of 12 cells in these two tables, so the adjusted p-value is about 0.03 for the cell and about 0.2 for the contrast [C]; across the roughly 150 cells of the whole run, a z near 3 somewhere has about a one-in-three chance of appearing with no real effect [C]. Its direction is opposite to the fitted `xsix` coefficient: the four dates before the test window (December 3–6) pointed the other way, and the coefficient fitted on all 14 dates before December 26 is −0.01, which means no linear effect over the full sample. It is not monotone in the 85–90c band (middle −2.2 pp, high +2.8 pp), and placed legs do not show it (§7).
- **How the z-values were computed.** The date-clustered t-values the first run printed for these cells (4.4 and 4.5) are inflated, because a sample standard error collapses when a cell is close to 100% hits. The figures above use game-clustered residual sums: z = (sum over games of the game's summed `hit − mid`) ÷ √(sum of those game sums squared).
- It is logged as shadow lead **S924-1** with a frozen definition (§12) and is not a rule.

---

## 6. T3 — Spread and tail-total boosters against the DraftKings close [M]

### 6.1 Design

- **Games:** 310 games (November 12 – December 26) with a DraftKings close from CLA-622's `g622.jsonl` and an exposure row for both teams.
- **Base model per outcome:** logistic on the close alone. Favourite-margin outcomes use the log-odds of the no-vig closing favourite probability. Total outcomes use the closing total plus 5 × (no-vig over probability − 0.5).
- **Arm:** base log-odds as offset plus `a + b·z`. `z` is `ln xenf` of the favourite for margins, the log of the game mean of `xenf` and `xsix` for totals, and `ln xgf` for the empty-net goal itself.
- **Folds:** expanding by date once 100 earlier games exist. 27 test dates from November 15, 206 out-of-fold games.

### 6.2 Results

| Outcome | Rate | NO-side hit | Brier, close only | Brier, + exposure | Change ×10⁻⁴ (t) | Last `b` |
|---|---:|---:|---:|---:|---:|---:|
| Favourite wins by 2+ | 39.3% | 60.7% (NO over 1.5) | 0.2360 | 0.2392 | +32.4 (1.5) | 0.18 |
| Favourite wins by 3+ | 26.7% | 73.3% (NO over 2.5) | 0.1941 | 0.1966 | +24.5 (0.9) | 0.30 |
| Total 8+ | 27.2% | 72.8% (NO Over 7.5) | 0.1982 | 0.1988 | +5.5 (0.4) | 0.76 |
| Total 9+ | 19.4% | 80.6% (NO Over 8.5) | 0.1564 | 0.1561 | −2.5 (−0.2) | 1.03 |
| Total 10+ | 10.2% | 89.8% (NO Over 9.5) | 0.0936 | 0.0941 | +5.1 (1.7) | 0.53 |
| Favourite scores an empty-net goal | 23.3% | — | 0.1799 | 0.1815 | +16.3 (1.3) | 0.19 |

Five of six are worse with the exposure term; one is flat. Even the empty-net goal itself is not forecast better once the closing moneyline is in the model.

Descriptive terciles over the 310 games (pooled cuts):

| Favourite `xenf` | n | Closing favourite prob. | Wins by 2+ | Wins by 3+ | Favourite empty-net goal | NO over 2.5 hits |
|---|---:|---:|---:|---:|---:|---:|
| low | 103 | 57.7% | 35.0% | 22.3% | 23.3% | 77.7% |
| middle | 103 | 59.4% | 38.8% | 25.2% | 22.3% | 74.8% |
| high | 104 | 60.0% | 42.3% | 29.8% | 22.1% | 70.2% |

| Game index | n | Closing total | Total 9+ | Total 10+ | Any empty-net goal | NO Over 9.5 hits |
|---|---:|---:|---:|---:|---:|---:|
| low | 103 | 6.17 | 18.4% | 8.7% | 44.7% | 91.3% |
| middle | 103 | 6.27 | 16.5% | 9.7% | 33.0% | 90.3% |
| high | 104 | 6.22 | 24.0% | 7.7% | 29.8% | 92.3% |

Reading:

- High-index favourites do win by more, but their empty-net goal rate is flat (23.3% → 22.1%) and their closing price is already higher. The margin gradient is team strength, and it does not survive the walk-forward.
- At game level the index is *inversely* related to empty-net goals (44.7% → 29.8%). A filter that skipped "empty-net-prone" games would be sorting on noise.
- NO Over 9.5 hits 90–92% in every tercile, in line with CLA-158's 91.2% vs 91.0% split [P].

---

## 7. T4 — Placed NHL legs [M]

**Sample:** 1,932 placed NHL ticket-leg rows in `research/loss_autopsy/legs_all.jsonl`, December 1–26, sealed tickers removed by date token. 1,918 joined; 853 unique legs. Tercile cuts were frozen from team-games before December 1 (0.774 and 1.132 for both indices). "Hit − ask" uses legs with an ask; the standard error is clustered by game.

| Class | Tercile | Unique legs | Ticket-leg rows | Hit | Hit − ask (± SE) |
|---|---|---:|---:|---:|---:|
| Player NO (points, goals, assists) by `xenf` | low | 208 | 499 | 88.5% | +1.5 ± 2.5 pp |
| | middle | 270 | 657 | 85.9% | +0.6 ± 3.0 pp |
| | high | 223 | 485 | 84.8% | −1.8 ± 3.6 pp |
| Player NO by `xsix` | low | 240 | 540 | 86.3% | +0.2 ± 2.9 pp |
| | middle | 260 | 584 | 86.9% | +1.4 ± 3.1 pp |
| | high | 201 | 517 | 85.6% | −1.6 ± 3.2 pp |
| Points NO by `xenf` | low / middle / high | 121 / 158 / 133 | 252 / 311 / 209 | 86.8% / 82.9% / 82.7% | +2.4 ± 2.9 / +0.1 ± 4.3 / −1.6 ± 5.4 |
| Goals NO by `xenf` | low / middle / high | 59 / 65 / 65 | 181 / 225 / 206 | 91.5% / 95.4% / 87.7% | +2.0 ± 2.7 / +6.2 ± 2.7 / −1.1 ± 4.1 |
| NO spread by the spread team's `xenf` | low / middle / high | 15 / 16 / 13 | 35 / 28 / 25 | 80.0% / 68.8% / 84.6% | −6.7 ± 13.9 / −13.1 ± 10.9 / +2.9 ± 9.8 |
| NO total by game index | low / middle / high | 17 / 13 / 11 | 30 / 25 / 30 | 88.2% / 92.3% / 90.9% | +6.5 ± 6.2 / +6.7 ± 6.9 / +4.2 ± 10.7 |

NO spread by rung (unique legs): over 1.5: 11 of 17 (64.7%, −12.6 ± 9.4 pp); over 2.5: 13 of 17 (76.5%, −8.2 ± 11.1 pp); over 3.5: 7 of 7; over 4.5 and 5.5: 3 of 3.

Reading:

- Player NO legs: high minus low on `xenf` is −3.3 ± 4.4 pp (z −0.75) [C]. This is the direction the fitted coefficient predicts and the opposite of the out-of-fold cell in §5.4. Two samples, two signs, neither significant.
- S924-1 does not appear here: low-`xsix` placed NO legs sit at +0.2 pp against the ask.
- NO spreads: the rung matters and the exposure index does not, which repeats CLA-437 [P]. Looser rungs (over 3.5 and up) went 10 of 10.
- **Protected floors:** there are no placed NHL `*PROT` YES floors in the ledger. Only 25 unique NHL points YES legs were placed (hit 16), and 48 tracked YES legs sit in T2, where every arm was worse than the mid. This pass cannot support any NHL floor adjustment, and CLA-437 showed empty-net points help floors rather than hurt them [P].

---

## 8. T5 — Dabble NHL legs [M]

**Sample:** 562 graded Dabble NHL legs from CLA-918's `d918.jsonl` (October 28 – December 26); 556 joined on date + team. Same frozen cuts.

| Side | Tercile (`xenf`) | n | Hit | Tercile (`xsix`) | n | Hit |
|---|---|---:|---:|---|---:|---:|
| Less | low | 132 | 70.5% | low | 160 | 70.6% |
| Less | middle | 148 | 64.9% | middle | 156 | 67.9% |
| Less | high | 144 | 70.1% | high | 108 | 65.7% |
| More | low | 32 | 65.6% | low | 45 | 57.8% |
| More | middle | 60 | 70.0% | middle | 47 | 74.5% |
| More | high | 40 | 57.5% | high | 40 | 62.5% |

By market on `xenf`: assists Less 80.8% / 80.4% / 80.4% (n 52 / 51 / 51); shots-on-goal Less 52.3% / 57.4% / 60.9% (44 / 54 / 46); shots-on-goal More 61.5% / 63.6% / 60.0% (13 / 22 / 15); points Less 71.4% / 40.0% / 61.1% (21 / 30 / 36); points More 75.0% / 74.2% / 50.0% (16 / 31 / 18). December only: Less 72.9% / 57.8% / 58.0% (48 / 64 / 69); More 63.6% / 66.0% / 61.1% (22 / 50 / 36).

No ordering holds across sides, markets or months. The largest gaps sit on cells of 16–36 legs. Nothing here would raise 16-leg slip accuracy.

---

## 9. Impact on the priorities in the brief

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | No placed NHL `*PROT` floors exist; 48 tracked YES legs lose to the mid under every arm | None. Do not haircut floors for empty-net exposure |
| Right-tail breakouts / NO ceilings | Exposure arms lose to the mid at 90c+ and 85–90c; cell signs flip between tracked and placed legs | None. Player NO ceilings stay banned by standing order |
| Spread boosters | Exposure term worsens Brier against the close for margins of 2+ and 3+; the rung is what matters | Keep CLA-343/437 guidance: avoid NO over 1.5, prefer over 3.5 or looser |
| Tail-total boosters | NO Over 9.5 hits 90–92% in every tercile; exposure term flat or worse | None. Keep the goalie, xG and referee filters already in the standing orders |
| Dabble 16-leg accuracy | No ordering across 556 legs | None |
| Combo multiplier efficiency | No leg is re-rated, so no multiplier changes | None |
| Pre-bet and post-mortem auditing | The box-score state table is a cheap, play-by-play-free way to tag pulled-goalie games after the fact | Optional: log `cla924.en_ctx.v1` rows (§11); keep CLA-437's post-mortem tagger |

---

## 10. Maya's red-team notes

1. **Leakage.** Features use earlier dates only; tercile cuts in T2 come from the training folds; T4 and T5 cuts were frozen before December 1. T5 legs dated before December 1 fall inside the cut window, so the December-only row is the clean one. T1 and the T3 tercile tables use pooled cuts and are labelled descriptive.
2. **Holdout.** `data/raw/nhl_box` now contains sealed games. The extraction filtered `gameDate < "2026-12-27"` before selecting any field. Placed legs were filtered by ticker date token, not by slate date.
3. **Borrowed panels.** T2 rests on CLA-916's leg panel and its mid; T3 on CLA-622's close table; T5 on CLA-918's Dabble table. I did not rebuild them. Their team codes and dates joined at 100%, 98% (310 of 317) and 99%.
4. **Clustering.** T2 and T3 cluster by date, T4 by game. Near-100% cells were re-scored with the mid-implied variance.
5. **Multiple testing.** About 150 cells: T1 about 38, T2 37, T3 about 12, T4 about 30, T5 about 36. Zero promotions. At a 5% level about 7 false positives are expected; the run shows one cell at z 3.1 against the mid (2.4 as a contrast with the other terciles).
6. **Could the box measure hide a real effect?** It is noisier than play-by-play seconds, and that would weaken a true signal. But CLA-158 already gave the model *perfect foresight* of tonight's empty-net seconds and Brier got worse [P]. A better forecast of the state cannot beat knowing it.
7. **What this pass did not test.** The player share (§2), live states (CLA-622 covered them), and anything from December 27 on.
8. **Fee and price.** No value claim is made, so no fee model is needed. Hit rates are compared with the mid or the ask, never with a model edge.

---

## 11. Shadow output and prototype

### 11.1 Schema (log only; no production wiring)

`research/claude_architect/reports/CLA-924_scripts/` style JSONL, one row per team per game, written before the start:

```json
{"schema": "cla924.en_ctx.v1", "asof_date": "2026-12-26", "game_id": "2026020610",
 "team": "LAK", "opp": "UTA", "n_team": 34, "n_opp": 35,
 "lg_pull_s": 39.1, "xenf": 1.21, "xsix": 0.78, "xgf": 1.34, "sdif": 0.41,
 "six_tercile": 0, "cuts_version": "frozen_2026-12-26", "tags": ["S924_LOW_SIX"],
 "action": "LOG_ONLY", "source": "nhl_box"}
```

(Values in the example are illustrative.) A leg-level row adds `leg`, `side`, `mid`, `band` (`no90`, `no85`) and copies `tags`. `action` is always `LOG_ONLY`.

### 11.2 Pseudocode

```
for each final game before the slate date, in date order:
    L      = max(3600, home goalie seconds, away goalie seconds)
    pull_h = L - home goalie seconds ; pull_a = L - away goalie seconds
    eng_h  = home goals - away goalies' GA - (1 if shootout and home won)
    eng_a  = away goals - home goalies' GA - (1 if shootout and away won)
    add to each team's running sums: n, pull, enfs (= opponent pull), engf, enga, gf, ga
    add to league sums: n += 2, pull += pull_h + pull_a, eng += eng_h + eng_a
for each game on the slate (sums frozen at the previous date):
    compute xenf, xsix, xgf, sdif as in section 3.2 for both teams
    six_tercile = 0 if xsix < 0.800 else 1 if xsix < 1.101 else 2
    write one cla924.en_ctx.v1 row per team
```

### 11.3 Prototype Python (not executed in this run)

```python
import json, math, collections

K = 10.0  # shrinkage games
CUTS_SIX = (0.800372, 1.101101)  # frozen from 650 team-games through 2026-12-26

def sec(mmss):
    m, s = mmss.split(":")
    return int(m) * 60 + int(s)

def game_states(box):
    """box: one NHL boxscore dict. Returns per-side pulled seconds and empty-net goals."""
    hs, as_ = box["homeTeam"]["score"], box["awayTeam"]["score"]
    gh = box["playerByGameStats"]["homeTeam"]["goalies"]
    ga = box["playerByGameStats"]["awayTeam"]["goalies"]
    th, ta = sum(sec(g["toi"]) for g in gh), sum(sec(g["toi"]) for g in ga)
    L = max(3600, th, ta)
    so = L >= 3900
    eh = hs - sum(g["goalsAgainst"] for g in ga) - (1 if so and hs > as_ else 0)
    ea = as_ - sum(g["goalsAgainst"] for g in gh) - (1 if so and as_ > hs else 0)
    return {"h": box["homeTeam"]["abbrev"], "a": box["awayTeam"]["abbrev"],
            "H": hs, "A": as_, "ph": L - th, "pa": L - ta, "eh": eh, "ea": ea}

def asof_rows(games_by_date, slate):
    """games_by_date: {date: [game_states...]} for dates < slate date only.
    slate: [(game_id, home, away)]. Returns cla924.en_ctx.v1 rows."""
    tm = collections.defaultdict(lambda: collections.Counter())
    lg = collections.Counter()
    for d in sorted(games_by_date):
        for g in games_by_date[d]:
            tm[g["h"]].update(n=1, pull=g["ph"], enfs=g["pa"], engf=g["eh"], enga=g["ea"], gf=g["H"], ga=g["A"])
            tm[g["a"]].update(n=1, pull=g["pa"], enfs=g["ph"], engf=g["ea"], enga=g["eh"], gf=g["A"], ga=g["H"])
            lg.update(n=2, pull=g["ph"] + g["pa"], eng=g["eh"] + g["ea"])
    ls, le = lg["pull"] / lg["n"], lg["eng"] / lg["n"]
    sh = lambda c, k, m: (c[k] + K * m) / (c["n"] + K)
    out = []
    for gid, home, away in slate:
        for t, o in ((home, away), (away, home)):
            T, O = tm[t], tm[o]
            xsix = sh(T, "pull", ls) * sh(O, "enfs", ls) / ls ** 2
            row = {"schema": "cla924.en_ctx.v1", "game_id": gid, "team": t, "opp": o,
                   "n_team": T["n"], "n_opp": O["n"], "lg_pull_s": round(ls, 1),
                   "xenf": sh(T, "enfs", ls) * sh(O, "pull", ls) / ls ** 2, "xsix": xsix,
                   "xgf": sh(T, "engf", le) * sh(O, "enga", le) / le ** 2,
                   "sdif": (T["gf"] - T["ga"]) / (T["n"] + K) - (O["gf"] - O["ga"]) / (O["n"] + K),
                   "six_tercile": 0 if xsix < CUTS_SIX[0] else 1 if xsix < CUTS_SIX[1] else 2,
                   "action": "LOG_ONLY", "source": "nhl_box"}
            row["tags"] = ["S924_LOW_SIX"] if row["six_tercile"] == 0 else []
            out.append(row)
    return out
```

The caller must pass only games dated before the slate and must never pass a sealed game.

---

## 12. Promotion criteria and forward registration

**The feature (`xenf`, `xsix`, `xgf` as a probability offset, veto or booster filter): rejected.** It would need all of the following to reopen:

1. New data: shift charts for a true player share, or forward results opened by Blaine.
2. An out-of-fold Brier gain against the pre-game mid with a date-clustered **t ≥ 3.0** on at least 20 dates, in the 90c+ band specifically.
3. The same sign on placed legs against the ask.
4. Paper tracking on single contracts first, every tested version counted in the multiple-testing ledger, and Blaine's sign-off before any live use.

**Shadow lead S924-1 (frozen today, log only):**

- Definition: `KXNHLPTS` NO leg, pre-game mid ≥ 0.85, player's team `xsix` < 0.800 (lowest-tercile cut from the 650 team-games through December 26).
- Seen so far: 234 of 246 in 50 games against an 89.5c mean mid (+5.7 pp, game-clustered z 3.07; low minus rest +5.4 pp, z 2.38; 1 of 12 cells; 9 of 11 dates above the mid).
- Forward test: at least 300 legs in the cell across at least 12 slates and 60 team-games. Pass needs hit − mid ≥ +3 pp with a game-clustered t ≥ 3.0, **and** a low-minus-rest contrast with t ≥ 3.0. Fail closes it for good.
- Even a pass would not reopen player NO ceilings, which the December 27 standing orders ban. Its only possible use is as a calibration tag.

**Multiple-testing ledger entry:** CLA-924, about 150 cells, 0 promoted, 1 shadow lead (S924-1).

---

## 13. Files

| File | Rows | Content |
|---|---:|---|
| `CLA-924_scripts/box_raw924.jsonl` | 493 | First-pass box extract (goalie ice time and goals against); superseded by `tg924b` |
| `CLA-924_scripts/tg924b.jsonl` | 493 | Per game: teams, final score, `L`, pulled seconds `ph`/`pa`, empty-net goals `eh`/`ea`, shootout flag |
| `CLA-924_scripts/asof924.jsonl` | 950 | Per team-game: strictly prior `xenf`, `xsix`, `xgf`, `sdif`, prior game counts, and tonight's realised values in `y` |
| `CLA-924_scripts/placed924.jsonl` | 1,932 | Placed NHL ticket-leg rows through December 26 with parsed teams, rung, ask and result |
| `CLA-924_scripts/README.md` | | Programs and golden values |

Inputs reused from sibling folders (copy them before relying on them; sibling extracts have been deleted between sessions): `CLA-916_scripts/nhl916.jsonl`, `CLA-622_scripts/g622.jsonl` and `st622.jsonl`, `CLA-918_scripts/d918.jsonl`.
