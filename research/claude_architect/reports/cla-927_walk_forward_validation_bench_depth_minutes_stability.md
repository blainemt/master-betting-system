# CLA-927 — Walk-forward validation, pass 4: bench-depth minutes stability

Claude Architect Worker 6 · written 2026-12-30, 5:30–6:05 AM PT · catalog row NCAAB-03 (`research/discovery/niche_micro_stats_catalog.md:88`) and its NBA twin.

Research, specification and shadow prototype only. No bet, RFQ, production edit, daemon restart, commit or push. No SQLite database or `-wal`/`-shm` file was opened. No result for a game dated December 27, 2026 or later was read: the extract drops any 2026-27 summary whose header date is at or after `2026-12-27T08:00Z` before it touches a play, and the newest graded leg used is December 25. Stake change proposed: **$0**.

`python3 -c` needed approval in this runner, so every number below comes from single-line `jq` programs (saved in `CLA-927_scripts/PROGRAMS.md`). The Python prototype in the scripts folder has **never been executed**. No heavy compute was needed, so nothing was sent to Runpod.

Personas: Devon built the season-forward panel and the tests. Maya's objections are in §9 and are reflected in every verdict.

---

## 1. Verdict

**Reject, again, and now on two seasons.** Bench-depth and minutes-stability features do not improve hit rate, calibration or Brier score on 90%+ legs, protected floors, NO ceilings or tail boosters. Pass 4 adds a second, independent NBA season (2025-26: 1,231 games, 26,673 player-games) that no earlier pass on this row had. Two leads that were still open are closed, one is explained, and nothing is promoted.

| Item | Status before pass 4 | Pass 4 evidence | Verdict |
|---|---|---|---|
| Team bench SD, rotation count, rotation overlap as a probability input | Rejected on 2026-27 (CLA-161) | Persistence r = 0.06 on 2,312 team-games of 2025-26 (0.09 in 2026-27). No arm lowers walk-forward Brier in both designs (§5.5) | **Reject. Closed** |
| Deep-rotation flag on YES floors (team averages 9.6+ players at 10+ minutes) | Logged lead, −4.5 pp on the tracker panel | Box floors for stars: 82.5% flagged against 82.5% unflagged on 9,332 legs of 2025-26. On priced legs its walk-forward arm is worse than the raw mid (t +1.3) | **Retire** |
| Starter-change rate protects total floors ("never 20 under the close", 50 of 50) | Logged lead, awaiting 150 priced legs | Rebuilt cell reproduces at 58 of 58. In 2025-26 it is 85.8% against 83.8% (z 0.9) and it **reverses** in the same October–December window (78.1% against 85.8%) | **Retire as a booster filter** |
| Volatile-minutes starter flag on NO ceilings | Shadow; holds on the panel, neutral on placed legs | Mechanism replicates on both seasons (+8-minute nights 9.9% against 4.1%). It is a variance effect: zero gap on ceilings set from the player's own window, +3.6 pp exceedance on mean-scaled ceilings (z 4.2). The priced shortfall (−5.2 ± 1.7 pp) is spread across all rung depths and is fading (−7.6 early, −3.2 late) | **Stay shadow.** Not promotable; Kalshi player NO ceilings stay banned anyway |
| Stable ("role-locked") minutes make a star floor safer | Rejected on 424 priced legs (CLA-346) | Opposite sign on both seasons: at the window low, stable-minutes stars hit 93.1% against 95.2% for volatile-minutes stars (z −3.0; 92.5% against 96.8% in 2026-27) | **Reject. Add a one-line audit note** |
| Own-window rung depth on priced legs (new) | — | YES 90¢+ floors with 2+ of the last 12 games under the strike: 88.6% against a 91.0¢ mid (−2.3 ± 1.9, 264 legs). Walk-forward arm does not beat the mid | **Log only**, criteria fixed in §8 |
| Starter changes and favourite blowouts on alt-spread NO boosters (new) | — | 2025-26: favourite won by 20+ in 25.2% of high-change games against 16.7% (z −3.2). No closing spread on disk for that season, and the 2026-27 line-relative table was flat | **Log only** |
| Dabble 16-leg ranks | No change | Median-line hit rate identical by class in 2025-26 (43.4% against 43.2%) | **No change. Slips stay at exactly 16 legs** |

Nothing here reaches the promotion bar (forward t ≥ 3.0 on priced legs). Every shadow field carries `p_shift = 0`, `stake_delta_usd = 0` and an empty `blocks` list.

---

## 2. What pass 4 adds

Earlier passes on this row (CLA-161, 251, 346, 440, 532, 625) all drew on one sample: 344 NBA games of 2026-27 and the December tracker panel. Most of their intermediate leg and state extracts are no longer on disk; CLA-625's joined leg table is. Pass 4 does three things they could not.

1. **A second season.** The 2025-26 season sits in `data/nba_factors/summary_slim` as play-by-play with no box score. I rebuilt minutes and starters from substitution plays (§3) and checked the method against the 2026-27 box. That gives 8 times the team-games and 5 times the starter-games of any earlier pass.
2. **A distribution-free leg test.** A rung set at an order statistic of a player's last 12 games has a known hit rate when his games are exchangeable: 11/13 = 84.6% for the second-lowest or second-highest, 12/13 = 92.3% for the lowest or highest (ties push both up). Any class gap against that benchmark measures drift or regime change in that class, with no model in the way.
3. **A bridge to priced legs.** Each real December leg was joined to the player's own prior stat history, so the volatile-starter shortfall could be split by where the strike sits in his own window. Three hypotheses were written down before that pass ran (§5.6).

Not repeated: the slope tests, placed-ticket counterfactuals, steam and injury-news interactions and the cross-sport transfer from the earlier briefs. Their conclusions are quoted where needed and marked [C].

---

## 3. Data, rebuild and validation

| Input (read-only) | Rows | Role |
|---|---:|---|
| `data/nba_factors/summary_slim/*.json` | 1,237 files → 1,231 games after dropping four All-Star ids and two stray October 2026 games | 2025-26 play-by-play (season **A**), Oct 21, 2025 – Apr 12, 2026 |
| `data/raw/nba_v2/summary/*.json` | 344 games through the Dec 25 slate | 2026-27 play-by-play (season **B**) and closing total/spread |
| `CLA-909_scripts/pgA.jsonl`, `pgB.jsonl` | 1,237 + 344 games | Points, rebounds, assists per player from play text (98.7–99.5% equal to the box in 2026-27) |
| `CLA-912_scripts/stage_a_pg.jsonl` | 7,578 player-games | 2026-27 box minutes and starter flag, used only to validate the rebuild |
| `CLA-625_scripts/j625.jsonl` | 13,215 tracked Kalshi NBA legs, Dec 3–25 | Real legs: ask, last pre-tip mid `ml`, width, outcome, minutes state |

**Minutes rebuild.** Walk the substitution plays in order. A player whose first substitution event is an exit was on court from tip-off if that exit is in the first quarter or he has any first-quarter play; otherwise he entered silently at the start of that period. Two entries in a row mean he left at the previous period break; two exits in a row mean he entered at the period start. A player with no substitution event and three or more plays is credited the whole game. Overtime periods count 300 seconds.

| Check | Result |
|---|---|
| 2025-26 team-games with exactly five starters | 2,469 of 2,474 |
| 2025-26 team-games whose player seconds sum to within 2% of 5 × game length | 2,465 of 2,474 |
| 2026-27: rebuilt starter flag equals the box | 7,577 of 7,578 (99.99%) |
| 2026-27: rebuilt minutes against the box | mean absolute error 0.28 min; within 1 minute on 99.5%, within 2 on 99.6%; bias +0.01 |
| 2026-27 team persistence table against CLA-161 §4 | 0.090 / 0.162 / 0.036 / 0.213 / 0.405 / 0.432 / 0.513 here against 0.093 / 0.162 / 0.040 / 0.201 / 0.411 / 0.425 / 0.516 there |

The last row matters: CLA-161's intermediate files are gone, and this confirms the rebuilt pipeline measures the same thing.

**Point-in-time rule.** Every feature for a game uses only that team's or player's earlier games in the same season. Rungs are set from the 12 games before the one being scored. Tonight's minutes, margin and stat line are outcomes only.

**"Star" has two cuts.** The minutes table in §5.2 and the cross-check at the end of §5.4 use starters averaging 30+ minutes. The floor tables in §5.4 and the "stars" arms in §5.5 use 28+. Each table names its cut.

**Standard errors.** Box tests are clustered by slate date; real-leg tests by game. About 300 cell contrasts were looked at, so a Bonferroni cut at 5% is |z| ≥ 3.8.

---

## 4. Feature definitions

Team features use the team's last 10 games (at least 5). Player features use the player's last 10 appearances (at least 5). These are CLA-161's definitions, unchanged.

| Field | Definition |
|---|---|
| `bm`, `bmm`, `bsd` | Bench minutes in a game (sum over non-starters); window mean; window sample SD |
| `bsdnb` | `bsd` over window games decided by under 15 (needs 4) |
| `n10m`, `n10sd` | Window mean and SD of the count of players with 10+ minutes |
| `jac` | Mean Jaccard overlap of the 10+ minute sets of consecutive window games |
| `stchg` | Mean number of starters not in the previous game's starting five |
| `pn`, `psr`, `pmm`, `pmsd` | Player's appearances in the window, share started, mean minutes, sample SD of minutes |
| `flag_vol_starter` | `pn ≥ 5` and `psr ≥ 0.5` and `pmsd ≥ 6.0` (cut frozen in CLA-161) |
| `flag_deep_rot` | `n10m ≥ 9.6` (cut frozen in CLA-161) |
| `em` | Expected margin proxy: (team points for − against) − (opponent points for − against), season to date with 8+ games, +2.5 at home. Season A has no closing spread on disk |
| `E` | Expected total proxy: half the sum of both teams' season-to-date points for and against |

New in pass 4:

| Field | Definition |
|---|---|
| Box floor rungs `F2`, `F1`, `F0` | Stat ≥ second-lowest of the last 12; ≥ lowest; ≥ lowest − 2 (points) or − 1 (rebounds, assists) |
| Box ceiling rungs `C2`, `C1`, `C0` | Stat ≤ second-highest of the last 12; ≤ highest; ≤ highest + 2 or + 1 |
| Mean-scaled ceiling `X16` | Stat > 1.6 × the 12-game mean (also 1.4 and 1.8) |
| `win12`, `n12` | For a priced leg: how many of the player's last 12 prior games would have won this leg at this strike |
| `depth_class` | `deep` = `win12 == n12`; `one` = one loss in the window; `tight` = two or more |
| `own_hist_rate` | (wins over all prior games + 8 × mid) / (prior games + 8) |

---

## 5. Results

### 5.1 Team bench volatility is even less of a trait over a full season

| Earlier-window value against tonight | 2025-26 (2,312 team-games) | 2026-27 (538) |
|---|---:|---:|
| `bsd` vs absolute bench-minutes deviation | **r = 0.060** (halves 0.006, 0.057) | 0.090 (0.087, 0.091) |
| … tonight not a blowout | 0.104 | 0.162 |
| `bsdnb` vs absolute deviation | 0.058 | 0.036 |
| `jac` vs tonight's overlap | 0.190 | 0.213 |
| `stchg` vs tonight's starter changes | 0.293 | 0.187 |
| `n10m` vs tonight's count | 0.405 | 0.405 |
| `bmm` vs tonight's bench minutes | 0.367 | 0.432 |
| Signed deviation vs tonight's absolute margin | 0.448 | 0.513 |
| `n10m` vs `bmm` | 0.779 | 0.852 |
| Mean signed deviation: non-blowout, blowout (15+) | −4.9, +8.4 min | −5.5, +10.1 min |

The reading from CLA-161 holds and tightens. Rotation size and bench load persist (r about 0.4). Night-to-night bench volatility does not (0.4% of variance). Tonight's margin sets bench minutes.

### 5.2 The minutes mechanism replicates exactly

Starters (`psr ≥ 0.5`), tonight's minutes against their own 10-game mean.

| Last-10 minutes SD | n (2025-26) | +8 min or more | −8 min or more | n (2026-27) | +8 | −8 |
|---|---:|---:|---:|---:|---:|---:|
| under 3.0 | 1,244 | 2.3% | 8.4% | 317 | 2.5% | 8.2% |
| 3.0–4.5 | 3,644 | 3.5% | 7.8% | 855 | 3.4% | 6.8% |
| 4.5–6.0 | 3,350 | 5.3% | 8.7% | 792 | 4.8% | 5.9% |
| 6.0–8.0 | 1,807 | 8.4% | 11.7% | 363 | 8.5% | 9.4% |
| 8.0+ | 799 | 13.3% | 13.1% | 131 | 10.7% | 18.3% |
| **Flag on (6.0+)** | 2,606 | **9.9%** | 12.1% | 494 | **9.1%** | 11.7% |
| **Flag off** | 8,238 | **4.1%** | 8.3% | 1,964 | **3.8%** | 6.7% |

CLA-346 measured 9.9% against 2.5–5.5% on 2026-27 alone. A year earlier, on five times the sample, the figure is the same. The flag marks players with wider minutes on both sides, not only upside.

Stars (mean 30+ minutes), short nights of 8+ minutes under the mean, 2025-26: 9.2% stable (SD under 3.5, n 1,524), 8.2% middle (3,028), 13.2% volatile (729). By expected-margin proxy: 8.0% under 4 points, 8.6% at 4–8, 9.0% at 8–12, 12.9% at 12+ (n 1,708 / 1,400 / 969 / 966). CLA-346's "blowout risk is a spread fact" holds in direction on the second season. Section 5.4 shows it does not carry through to floor hit rates.

### 5.3 NO ceilings: the flag is a variance effect, and own-window rungs absorb it

**Own-window ceilings** (stat ≤ second-highest of the last 12; rung at least 12 points, 5 rebounds or 4 assists; starters). Exchangeable benchmark 84.6% plus ties.

| Cell | n (2025-26) | NO hit | n (2026-27) | NO hit |
|---|---:|---:|---:|---:|
| Flag on | 6,481 | 88.6 ± 0.4% | 626 | 87.5 ± 1.2% |
| Flag off | 21,023 | 88.4 ± 0.2% | 3,181 | 87.2 ± 0.4% |
| **Gap** | | **+0.2 ± 0.45 pp** | | +0.3 ± 1.3 pp |
| Points only: on / off | 2,193 / 7,141 | 86.7 / 87.1% | 207 / 1,073 | 87.4 / 84.2% |
| Rebounds: on / off | 2,276 / 7,106 | 89.1 / 88.3% | 215 / 1,081 | 88.8 / 88.4% |
| Assists: on / off | 2,012 / 6,776 | 89.9 / 89.8% | 204 / 1,027 | 86.3 / 89.1% |
| SD under 3 / 3–4.5 / 4.5–6 / 6–8 / 8+ | 2,956 / 9,398 / 8,646 / 4,589 / 1,915 | 88.5 / 88.3 / 88.4 / 88.2 / 89.5% | | |
| Bench players, SD 6+ / under 6 | 6,806 / 9,720 | 88.9 / 88.0% | 784 / 1,369 | 90.6 / 89.9% |

**Mean-scaled ceilings** (starters with a 12-game mean of at least 8 points, 4 rebounds or 3 assists).

| Exceedance rate | Flag on (2025-26, n 4,285) | Flag off (16,116) | Flag on (2026-27, 398) | Flag off (2,366) |
|---|---:|---:|---:|---:|
| Stat > 1.4 × mean | 19.5 ± 0.7% | 17.0 ± 0.3% | 25.4 ± 2.2% | 17.8 ± 0.6% |
| Stat > 1.6 × mean | **11.6 ± 0.5%** | **9.4 ± 0.3%** | 12.8 ± 1.3% | 10.1 ± 0.5% |
| Stat > 1.8 × mean | 6.8 ± 0.5% | 5.1 ± 0.2% | 7.3 ± 0.9% | 5.1 ± 0.4% |
| Points > 1.6 × mean | **12.1 ± 0.8%** (1,907) | **8.5 ± 0.3%** (6,843) | 13.8 ± 2.0% (174) | 9.5 ± 0.8% (1,004) |
| Stat > mean + 1.5 own SD | 8.2 ± 0.5% | 8.7 ± 0.3% | 7.8 ± 1.3% | 9.3 ± 0.6% |

Readings:

- **At a ceiling set from the player's own recent games, the flag does nothing** (+0.2 ± 0.45 pp on 27,504 legs). No dose-response across five SD bins.
- **At a ceiling set as a multiple of his mean, flagged starters go over 2.2 pp more often** (z 3.8), and 3.6 pp more often on points (z 4.2, the one contrast in this brief that clears the Bonferroni cut). CLA-346 saw 15.4% against 13.1% at z 1.6; the second season confirms it.
- Scaled by his own SD the gap vanishes (8.2% against 8.7%).

So the flag marks a wide stat distribution. A price built from the mean with a pooled spread would be too high on the NO side for these players. A price built from the player's own spread would not. This is the cleanest explanation yet of why the tracker panel shows a shortfall and why it shrank through December (§5.6).

### 5.4 Protected star floors: stability does not make a floor safe; bench depth does nothing

**Rung-depth table.** Starters with 12+ earlier games; hit rate by how deep the rung sits in the last-12 window.

| Class | n (2025-26) | Floor at 2nd-lowest | Floor at lowest | One step under lowest | Ceiling at 2nd-highest | Ceiling at highest | One step over highest |
|---|---:|---:|---:|---:|---:|---:|---:|
| All starters | 20,401 | 86.6% | 93.9% | 97.4% | 88.3% | 94.3% | 96.6% |
| Stars (28+ min) | 15,118 | 86.2% | 93.6% | 97.1% | 88.5% | 94.4% | 96.7% |
| … stable minutes (SD under 3.5) | 3,729 | 85.4 ± 0.6% | **93.1 ± 0.5%** | **96.4 ± 0.3%** | 89.3% | 94.5% | 96.9% |
| … middle | 8,922 | 85.8% | 93.4% | 97.2% | 88.3% | 94.4% | 96.7% |
| … volatile minutes (SD 6+) | 2,467 | 88.9 ± 0.8% | **95.2 ± 0.5%** | **98.0 ± 0.4%** | 88.3% | 94.4% | 96.7% |
| 2026-27, all starters | 2,764 | 88.3% | 94.2% | 97.5% | 86.9% | 93.9% | 96.7% |
| 2026-27, stable stars | 573 | 85.7% | 92.5 ± 1.2% | 95.6 ± 0.8% | 88.8% | 95.1% | 97.4% |
| 2026-27, volatile stars | 217 | 91.2% | 96.8 ± 1.2% | 99.5 ± 0.4% | 90.8% | 95.4% | 96.8% |

- **Calibration by depth is stable across seasons.** A floor at the window low is a 94% leg; one step under it is 97%. A ceiling at the window high is 94%; one step over is 97%. A rung at the second-lowest or second-highest is an 86–88% leg, not a 90%+ one.
- **"Role-locked" stars are slightly less safe at the same depth,** not more: 93.1% against 95.2% at the window low (z −3.0), 96.4% against 98.0% one step under (z −3.2), same sign in 2026-27 (92.5 against 96.8; 95.6 against 99.5). A stable player's window holds no bad night, so its low understates his real downside. His rate of games 1.5 own-SDs under his mean is 10.5% against 6.2% for volatile stars (10.8% against 3.7% in 2026-27).
- Ceilings do not differ by class at any depth.

**Bench depth and expected margin** (stars, floor at the second-lowest of 12 with a rung of at least 8 points, 3 rebounds or 3 assists).

| Cell | n (2025-26) | YES hit | n (2026-27) | YES hit |
|---|---:|---:|---:|---:|
| All | 9,332 | 82.5 ± 0.4% | 1,400 | 84.1 ± 1.0% |
| Deep rotation (`n10m ≥ 9.6`) | 1,733 | **82.5 ± 1.0%** | 385 | 82.9 ± 1.7% |
| Not deep | 7,599 | **82.5 ± 0.5%** | 1,015 | 84.6 ± 1.1% |
| Team `bsd` tercile low / mid / high | 3,099 / 3,115 / 3,118 | 82.4 / 81.8 / 83.2% | 628 / 419 / 353 | 85.2 / 81.6 / 85.3% |
| Rotation overlap low / high | 2,932 / 2,736 | 81.3 / 82.9% | 430 / 389 | 85.8 / 82.0% |
| Expected margin under 4 / 4–8 / 8–12 / 12+ | 3,217 / 2,654 / 1,820 / 1,641 | 81.7 / 81.8 / 83.4 / 84.1% | 366 / 387 / 271 / 376 | 82.2 / 82.4 / 87.8 / 85.1% |
| Favourite by 12+ / underdog by 12+ | 1,035 / 606 | 85.3 / 82.0% | 223 / 153 | 89.7 / 78.4% |

- The deep-rotation gap is **0.0 ± 1.1 pp** on the full season. The −4.5 pp panel cell (CLA-161) and −4.8 pp placed cell (CLA-440) have no box-level counterpart.
- Team bench SD and rotation overlap sort nothing.
- Stars' minutes do fall more often in lopsided games (§5.2), but their floors do not miss more: big favourites' stars hit more (85.3%, 89.7%). Only stars on 12-point underdogs lag, and only in 2026-27 (78.4% on 153 legs; 82.0% on 606 a year earlier). The "wide-spread star floor" lead (CLA-346 L1) is not supported on the season scale; the proxy is not the closing spread, so it stays logged, not closed.

**Cross-check for the sibling brief.** CLA-926 (bench depth and continuity, written the same morning) froze a shadow arm, S926-1: a bench-share offset on points and rebounds floors of 30+ minute stars, at t about 2 on the December panel. The nearest box version here uses last-10 bench share (`bmm` / 240) in place of its season-to-date competitive share. At a share of 0.38+ those floors hit 81.5 ± 0.9% (2,488 legs) against 82.9 ± 0.9% under 0.35 in 2025-26 (−1.4 ± 1.3 pp), and 83.7% against 82.5% in 2026-27 (343 legs each). That is no independent support. It does not replace S926-1's own forward read, which uses prices and a different share definition.

### 5.5 Walk-forward Brier on box legs: no arm helps in both designs

Base arm: history rate plus the training-window average miss. Feature arm: history rate plus a class shift shrunk with 50 pseudo-legs toward that average. "Within 2025-26": expanding window, test months December through April. "Season-forward": fitted on all of 2025-26, scored on 2026-27. Δ is feature Brier minus base Brier (negative helps); t is date-clustered.

| Legs | Class arm | Within 2025-26: n, Δ ×10⁴, t | Season-forward: n, Δ ×10⁴, t |
|---|---|---|---|
| Ceilings, starters (base Brier 0.0992 / 0.1112) | volatile-starter flag | 24,899, +0.21, +1.2 | 3,807, +0.26, +1.1 |
| | minutes-SD, five bins | +0.67, +2.4 | −0.17, −0.6 |
| | deep rotation | +0.26, +1.0 | +0.89, +3.0 |
| | team bench SD, three bins | +0.01, +0.0 | +0.49, +1.0 |
| Floors, stars (0.1417 / 0.1333) | volatile-starter flag | 8,391, −0.19, −0.5 | 1,400, −1.37, −1.2 |
| | minutes-SD, five bins | −0.90, −1.2 | −0.89, −0.4 |
| | deep rotation | +2.04, +1.7 | +0.37, +1.2 |
| | expected-margin bins | +0.48, +0.4 | −1.49, −1.0 |
| | team bench SD | +2.94, +2.3 | −1.64, −1.7 |
| Floors, all starters 20+ min (0.1408 / 0.1352) | deep rotation | 10,145, +0.48, +0.9 | 1,556, +0.57, +1.0 |
| | minutes-SD, five bins | −0.38, −0.5 | −0.04, −0.0 |
| Median line, "more" (0.2406 / 0.2398) | volatile-starter flag | 32,683, +0.40, +1.8 | 4,823, −0.28, −4.1 |

Of 24 results, none is negative with |t| ≥ 2 in both designs. The team arms (deep rotation, bench SD) are positive, meaning worse, in 9 of 10. The one large t (median line, season-forward) is a Brier change of 0.00003 on 0.24 and has the opposite sign within 2025-26.

### 5.6 Real priced legs: where does the volatile-starter shortfall sit?

9,488 tracked Kalshi legs (points, rebounds, assists; Dec 3–25; 109 games) joined to 8+ of the player's own earlier games. Threes are excluded because the history table has none. Filter as in CLA-161: ask ≥ 80¢, quote under 5¢ wide. Price is the last pre-tip mid. Cells show n (games), hit, mid, gap ± game-clustered SE.

Hypotheses fixed before the pass:

- **H-927-1.** The flag's NO shortfall sits in tight rungs (strike inside the player's own top two of 12) and is absent on deep rungs.
- **H-927-2.** A shrunk own-history rate 3+ points under the mid marks mispriced NO legs, flag or no flag.
- **H-927-3.** YES floors with 2+ of the last 12 under the strike fall short of the mid; floors with none do not.

**NO legs, ask ≥ 80¢**

| Cell | n (games) | Hit | Mid | Gap |
|---|---:|---:|---:|---:|
| All | 3,853 (109) | 87.9% | 88.4¢ | −0.4 ± 0.6 |
| Flag on | 491 (89) | 83.1% | 88.3¢ | **−5.2 ± 1.7** |
| Flag off | 3,362 (109) | 88.6% | 88.4¢ | +0.3 ± 0.6 |
| Flag off, starters only | 2,337 (109) | 88.1% | 88.1¢ | 0.0 ± 0.8 |
| Deep (strike over the window high) | 1,136 | 91.4% | 91.5¢ | −0.1 ± 0.8 |
| One (one window game at or over the strike) | 1,308 | 88.8% | 88.6¢ | +0.3 ± 0.9 |
| Tight (two or more) | 1,409 | 84.3% | 85.7¢ | −1.3 ± 1.0 |
| Flag on × deep / one / tight | 127 / 148 / 216 | 87.4 / 82.4 / 81.0% | 91.3 / 88.6 / 86.3¢ | −3.9 ± 3.1 / −6.2 ± 3.0 / −5.2 ± 2.8 |
| Flag off × deep / one / tight | 1,009 / 1,160 / 1,193 | 91.9 / 89.7 / 84.9% | 91.5 / 88.6 / 85.6¢ | +0.4 ± 0.9 / +1.1 ± 0.9 / −0.6 ± 1.1 |
| Own-history rate under / near / over the mid | 811 / 1,656 / 1,386 | 87.3 / 89.1 / 86.9% | 87.5 / 89.8 / 87.1¢ | −0.2 / −0.7 / −0.2 |
| Flag on × history under / near / over | 127 / 209 / 155 | 85.0 / 84.2 / 80.0% | | −2.6 ± 3.0 / −5.6 ± 2.5 / −6.7 ± 3.3 |
| Flag on, Dec 3–14 / Dec 15–25 | 220 / 271 | 80.5 / 85.2% | 88.1 / 88.4¢ | **−7.6 ± 2.8 / −3.2 ± 2.0** |
| Ask ≥ 90¢: deep / one / tight | 839 / 667 / 361 | 94.4 / 92.8 / 90.3% | 93.7 / 92.6 / 91.6¢ | +0.7 ± 0.8 / +0.2 ± 1.0 / −1.3 ± 1.4 |

- **H-927-1 rejected.** The flagged shortfall is about the same at every depth (−3.9, −6.2, −5.2). It is not confined to tight rungs.
- **H-927-2 rejected.** The own-history rate adds nothing to the mid (−0.2, −0.7, −0.2), with or without the flag. This matches the house finding that the mid is the leg probability.
- The flag's shortfall reproduces on this subset (−5.2 ± 1.7; CLA-625 had −5.5 ± 1.7 with threes) and halves from early to late December. A market learning a variance effect would look like this, but two half-months cannot show that.

**YES legs, ask ≥ 80¢**

| Cell | n (games) | Hit | Mid | Gap |
|---|---:|---:|---:|---:|
| All | 2,101 (109) | 86.9% | 87.1¢ | −0.2 ± 0.8 |
| Deep (no window game under the strike) | 514 | 89.5% | 89.3¢ | +0.2 ± 1.3 |
| One | 589 | 89.6% | 88.1¢ | +1.6 ± 1.3 |
| Tight (two or more under) | 998 | 83.9% | 85.4¢ | −1.5 ± 1.2 |
| Ask ≥ 90¢: deep / one / tight | 301 / 276 / 264 | 92.4 / 93.8 / 88.6% | 92.6 / 91.9 / 91.0¢ | −0.2 ± 1.5 / +1.9 ± 1.6 / **−2.3 ± 1.9** |
| Starters: stable / middle / volatile minutes | 401 / 1,085 / 258 | 86.5 / 87.9 / 86.4% | 87.6 / 87.3 / 87.1¢ | −1.1 ± 2.0 / +0.6 ± 1.2 / −0.7 ± 2.1 |
| Deep rotation / not | 824 / 1,277 | 85.4 / 87.8% | 86.9 / 87.2¢ | −1.5 ± 1.2 / +0.6 ± 1.0 |
| Ask ≥ 90¢: deep rotation / not | 333 (71) / 508 (93) | 88.0 / 94.1% | 91.6 / 92.0¢ | −3.7 ± 1.9 / +2.1 ± 1.2 |

- **H-927-3: right sign, not significant.** Tight floors at 90¢+ run −2.3 ± 1.9 (z −1.2). Logged with fixed criteria (§8).
- Minutes stability does not sort priced YES floors (−1.1, +0.6, −0.7), as CLA-346 found.
- The deep-rotation cell reappears (−3.7 ± 1.9) because this is the same panel CLA-161 found it on. It is not new evidence; §5.4 and the walk-forward below are.

**Walk-forward against the mid** (13 test dates; first four dates train only; daily expanding window; class shift shrunk with 50 pseudo-legs).

| Side | Class arm | n | Brier: mid / base / feature | Δ vs base ×10⁴ (t) | Δ vs raw mid ×10⁴ (t) |
|---|---|---:|---|---:|---:|
| NO | volatile-starter flag | 3,337 | 0.10151 / 0.10163 / 0.10134 | −2.9 (−2.0) | −1.7 (−0.9) |
| NO | own-window depth | | … / … / 0.10170 | +0.7 (+0.5) | +1.9 (+0.9) |
| NO | flag × depth | | … / … / 0.10149 | −1.4 (−0.9) | −0.2 (−0.1) |
| NO | own-history class | | … / … / 0.10173 | +1.0 (+2.1) | +2.2 (+1.6) |
| NO | deep rotation | | … / … / 0.10169 | +0.6 (+0.9) | +1.8 (+1.7) |
| YES | own-window depth | 1,843 | 0.11668 / 0.11735 / 0.11738 | +0.3 (+0.2) | +7.0 (+1.3) |
| YES | minutes-SD, three bins | | … / … / 0.11793 | +5.8 (+1.7) | +12.4 (+2.7) |
| YES | deep rotation | | … / … / 0.11740 | +0.5 (+0.3) | +7.2 (+1.3) |

**No arm beats the raw Kalshi mid.** The best is the volatile-starter flag on NO legs at t −0.9. The base arm (mid plus trailing average miss) is itself worse than the raw mid on both sides. On YES legs, every arm is worse than the mid.

### 5.7 Tail-total boosters: the starter-change cell does not replicate

CLA-161 §6.5: games between two teams averaging 0.89+ starter changes "never fell 20 under the close" (50 of 50), logged pending priced legs.

| Sample | Reference | High starter change (0.89+) | Rest | Gap |
|---|---|---:|---:|---:|
| 2026-27, rebuilt (220 games) | Closing total − 20 | **58 of 58 (100%)** | 146 of 162 (90.1%) | +9.9 pp |
| 2026-27 | Proxy `E` − 20 | 55 of 58 (94.8%) | 134 of 162 (82.7%) | +12.1 pp |
| **2025-26 (1,107 games)** | Proxy `E` − 20 | **303 of 353 (85.8%)** | **632 of 754 (83.8%)** | **+2.0 pp (z 0.9)** |
| 2025-26, through Dec 25 (same calendar window) | Proxy `E` − 20 | 50 of 64 (78.1%) | 224 of 261 (85.8%) | **−7.7 pp** |
| 2025-26, before Feb 1 / from Feb 1 | Proxy `E` − 20 | 106 of 132 (80.3%) / 197 of 221 (89.1%) | 393 of 474 (82.9%) / 239 of 280 (85.4%) | −2.6 / +3.7 pp |
| 2025-26, NO over `E` + 20 | | 304 of 353 (86.1%) | 652 of 754 (86.5%) | −0.4 pp |

The cell reproduces on its home sample and disappears a year earlier. In the same October–December window it has the opposite sign. The proxy is noisier than a close (residual SD 19.3 points against 16.8 for the 2026-27 close), which blunts the test, but a real "never" would not show 50 misses in 353. Team bench SD terciles are flat on the same rungs (83.5 / 84.0 / 85.9% on the floor; 84.8 / 88.6 / 85.6% on the ceiling). **Retire as a booster filter.** Boosters stay with goalie, expected-goals and referee filters for NHL and the existing price rules elsewhere.

### 5.8 Alt-spread boosters: a risk note, not a rule

"NO favourite by 20+" by the same starter-change class, favourite taken from the proxy `em`.

| Sample | High starter change | Rest | Gap |
|---|---:|---:|---:|
| 2025-26, all games | 264 of 353 (74.8%) | 628 of 754 (83.3%) | **−8.5 pp (z −3.2)** |
| … expected margin under 6 | 112 of 132 (84.8%) | 346 of 403 (85.9%) | −1.1 pp |
| … expected margin 6+ | 152 of 221 (68.8%) | 282 of 351 (80.3%) | −11.5 pp (z −3.1) |
| … before Feb 1 / from Feb 1 | 108 of 132 (81.8%) / 156 of 221 (70.6%) | 408 of 474 (86.1%) / 220 of 280 (78.6%) | −4.3 / −8.0 pp |
| 2026-27 | 49 of 58 (84.5%) | 143 of 162 (88.3%) | −3.8 pp |

When both lineups are in flux and the matchup is already lopsided, the favourite won by 20+ in 31% of games against 20%. The likely cause is plain: season-to-date scoring is stale for a depleted underdog, so the proxy understates the true spread. The closing spread should carry that, and CLA-161's line-relative 2026-27 table was flat (46/49, 46/48, 45/50). With no 2025-26 closing spread on disk this cannot be priced. **Log `stchg_game` on every alt-spread NO booster; no veto.** The other team features are weaker on the same rung. A game-mean rotation count of 9.5+ shows −1.7 pp in 2025-26 and −12.0 pp on 72 games in 2026-27. Game-mean bench SD of 16+ (a fixed cut, not a tercile) shows −5.1 pp in 2025-26 (243 of 316 against 649 of 791, z −1.9) and −3.5 pp on 52 games in 2026-27. Bench SD mostly counts blowouts a team has already played (§5.1), so this is the same stale-strength story, not a separate signal.

### 5.9 Dabble 16-leg accuracy

Median-line proxy (line = 12-game median rounded down, plus 0.5; players averaging 15+ minutes).

| Cell | n (2025-26) | "More" hit | n (2026-27) | "More" hit |
|---|---:|---:|---:|---:|
| Volatile-minutes starters | 5,445 | 43.4 ± 0.7% | 515 | 48.7 ± 1.9% |
| Other starters | 19,411 | 43.2 ± 0.4% | 2,895 | 44.2 ± 0.9% |
| Bench | 11,144 | 42.1 ± 0.6% | 1,413 | 38.1 ± 1.4% |

Flat on the full season. The 2026-27 difference (+4.5 pp, z 2.1) is one early-season sample. A history-based "Less" pick does 3.7 pp worse on volatile-minutes starters than on other starters in 2025-26 (61.7% of 2,125 against 65.4% of 7,241) and 6.6 pp worse in 2026-27 (126 and 650 legs), but that comes from stale long-run history for players whose role changed, not from the line: the unconditional rates above are equal. Use for our own projections: weight the recent window, not the season, for a flagged player. **No Dabble rank change.** CLA-161 and CLA-440 found 476 graded Dabble NBA legs flat by minutes class [C]. Slips stay at exactly 16 legs.

---

## 6. What this means for each product

| Product | Conclusion |
|---|---|
| **Protected star floors (`*PROT` YES)** | No bench or stability input. Keep the price rule: anchor = `*PROT` YES at 96¢+ [C]. New audit note: a "role-locked" star is not safer at a given rung; his window low is a 93% leg against 95% for a volatile-minutes star |
| **90%+ legs generally** | Own-window depth calibrates cleanly on two seasons (window low 94%, one step under 97%; second-lowest only 86–88%). Useful as a pre-bet sanity field, not as a probability: on priced legs the mid already holds it (deep 92.4% against 92.6¢) |
| **NO ceilings / right-tail breakouts** | The volatile-starter flag is real as a variance marker and unproven as a priced edge. Kalshi player NO ceilings stay banned by standing order. If one were ever proposed, the rule stands: switch to a different player, never a tighter rung on the same one |
| **Tail-total boosters** | No bench-depth or starter-change filter. The one lead is retired |
| **Alt-spread boosters** | Log starter-change rate; no rule |
| **Dabble 16** | No rank change. Exactly 16 legs |
| **Combo multiplier efficiency** | None of these flags changes a leg probability, so none changes a ticket's fair multiple. Used as selectors they would only cut supply: a deep-rotation veto would remove 333 of 841 YES legs at 90¢+ (40%) for an effect the second season does not show |
| **Pre-bet audit** | Add three log-only fields (`win12`, `depth_class`, `flag_vol_starter`). No block |
| **Post-mortem** | Tag every missed player leg with realised minutes against `pmm` and with `depth_class`. CLA-440 showed 40% of missed YES legs came with 4+ fewer minutes [C]; the tag lets later reviews separate minutes events from stat events without rebuilding this panel |

---

## 7. Shadow specification

Schema `cla927_minutes_stability_shadow_v1`, one JSON line per candidate NBA player leg (and one per NBA alt-spread booster with the player fields null).

| Field | Type | Notes |
|---|---|---|
| `schema`, `built_ts`, `slate_date`, `leg_key` | string | `leg_key` = ticker + ":" + side |
| `sport`, `market`, `side`, `strike` | | NBA; points, rebounds or assists |
| `ask`, `mid`, `width` | number | Production quote at build time |
| `player_id`, `team_id`, `n_hist` | | ESPN ids; prior games this season |
| `pn`, `psr`, `pmm`, `pmsd` | number | Last 10 appearances |
| `flag_vol_starter` | bool | `pn ≥ 5`, `psr ≥ 0.5`, `pmsd ≥ 6.0` |
| `win12`, `n12`, `depth_class` | int, int, string | Own-window depth: `deep`, `one`, `tight` |
| `own_hist_rate` | number | Shrunk toward the mid with weight 8 |
| `team_bsd`, `team_n10m`, `team_jac`, `team_stchg`, `flag_deep_rot` | | Kept for post-mortems only |
| `stchg_game` | number | Mean of both teams' `stchg`; for alt-spread boosters |
| `audit_notes` | list | From `VS_NO_SHADOW`, `TIGHT_OWN_WINDOW`, `STABLE_STAR_FLOOR_AT_WINDOW_LOW`, `DEEP_ROT_LOG`, `STCHG_GAME_LOG` |
| `p_shift`, `stake_delta_usd`, `blocks` | 0.0, 0.0, `[]` | Constants. The module never changes a probability, stake or ticket |

Pseudocode:

```
for leg in candidate_nba_player_legs(slate):          # pre-bet fields only
    hist = prior_games(leg.player_id, before=slate)    # same season, strictly earlier
    w10  = hist[-10:]
    pn, psr = len(w10), mean(g.started for g in w10)
    pmm, pmsd = mean(g.min for g in w10), sample_sd(g.min for g in w10)
    vs = pn >= 5 and psr >= 0.5 and pmsd >= 6.0

    w12  = hist[-12:]
    wins = count(g for g in w12 if leg_would_win(g.stat[leg.market], leg.strike, leg.side))
    depth = "deep" if wins == len(w12) else "one" if wins == len(w12) - 1 else "tight"

    notes = []
    if vs and leg.side == "no":                         notes.append("VS_NO_SHADOW")
    if depth == "tight" and leg.ask >= 0.90:            notes.append("TIGHT_OWN_WINDOW")
    if leg.side == "yes" and pmm >= 28 and pmsd < 3.5 and wins == len(w12) \
       and leg.strike >= min(g.stat[leg.market] for g in w12):
                                                        notes.append("STABLE_STAR_FLOOR_AT_WINDOW_LOW")
    emit(row(..., p_shift=0.0, stake_delta_usd=0.0, blocks=[]))
```

Prototype: `CLA-927_scripts/cla927_minutes_stability_shadow.py` (standard library only; not executed). It would attach where CLA-161's shadow row does, beside the pre-bet audit snapshot. No production file was touched.

---

## 8. Promotion criteria and current status

**Volatile-minutes starter flag on NO legs.** CLA-161 §11.1 stands unchanged. Status on data through December 25:

| # | Criterion | Now |
|---|---|---|
| 1 | 12+ new slate dates, 300+ flagged legs, 60+ placed | 0 unsealed dates beyond the single Dec 26 day (7 of 8) [C] |
| 2 | Flagged hit minus ask ≤ −3.0 pp, date-clustered z ≤ −2.0 | Panel only: −5.2 ± 1.7 against the mid, falling to −3.2 ± 2.0 in the later half |
| 5 | Placed flagged NO legs 2.0+ pp under placed unflagged | Fails: −0.6 ± 2.9 on 150 placed legs [C] |
| 6 | Walk-forward Brier no higher than the mid's | Met numerically (Δ −1.7 ×10⁻⁴, t −0.9); no evidence of gain |

Pass 4 adds one retirement trigger: if the flagged gap on the first 300 forward legs is above −1.5 pp, retire it and record the December panel result as a variance effect the market has since priced.

**Own-window depth (`TIGHT_OWN_WINDOW`), new.** Sample: forward shadow rows only, YES legs at ask ≥ 90¢ with `depth_class = tight`, quote under 5¢ wide. Promote to an advisory "prefer a deeper rung on a different player" only if all hold: 300+ legs on 12+ slates; hit minus mid ≤ −3.0 pp with game-clustered z ≤ −2.5; the same sign on 100+ `*PROT` legs; walk-forward Brier of the shifted probability below the raw mid's with t ≤ −3.0. Retire at 300 legs otherwise. Today: −2.3 ± 1.9 on 264 legs, walk-forward t +1.3 (worse than the mid).

**Retired, no criteria:** team bench SD, rotation count and overlap as inputs; the deep-rotation YES flag; the starter-change total-floor filter (this replaces CLA-161 §11.2 and §11.4).

**Log only, no criteria:** `stchg_game` on alt-spread NO boosters. Revisit only when 150 priced "favourite by 20+" NO legs with a closing spread are on disk.

No research change goes into a live parlay, Dabble slip or live model without Blaine's sign-off. Nothing here asks for one.

---

## 9. Limits (Maya)

1. **2025-26 has no prices.** Season A tests are box-level. They show whether an effect exists in outcomes, not whether Kalshi misprices it. Only §5.6 uses prices, and that is the same December panel earlier passes used.
2. **2025-26 is earlier, not later.** It is an independent sample, not a forward one. The forward claims are the fits on 2025-26 scored on 2026-27 (§5.5) and the daily walk-forward on priced legs (§5.6).
3. **Proxies.** Expected total and margin are season-to-date scoring averages. They are noisier than a close (residual SD 19.3 against 16.8) and stale for depleted teams. §5.7 and §5.8 lean on them; §5.8 is labelled unpriced for that reason.
4. **Own-window rungs are not market rungs.** They isolate drift, which is the question, but hit rates at those rungs are not prices.
5. **Stat lines come from play text.** Points match the box on 98.7% of 2026-27 player-games; team points sum to the final score on 93% of 2025-26 team-games. Minutes are rebuilt, with 0.28 minutes mean error.
6. **Absences are not modelled.** The 2025-26 files carry only a fetch-time injury list, which is not point-in-time, so it was not used.
7. **Multiple testing.** About 300 contrasts; Bonferroni |z| ≥ 3.8. Only the points mean-scaled ceiling contrast (z 4.2) clears it, and it is a mechanism, not a priced edge.
8. **Scope.** NBA only in this pass. NCAAB stays rejected on CLA-161's 1,557-game result [C]; its parquet history is unreadable in this runner and NCAAB legs are excluded from live tickets. NFL, NHL, NCAAF and MLB rotation twins were null in CLA-532 [C] and were not re-run.
9. **Threes** are missing from the priced-leg join.
10. **The Python prototype was never run.**

---

## 10. Files

All under `research/claude_architect/reports/CLA-927_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `s1_2526.jsonl`, `s1_2627.jsonl` | 1,237 / 344 | Per game: rebuilt seconds on court and starter flag per player |
| `pg927.jsonl` | 34,281 | Flat player-game table, both seasons (minutes, start, points, rebounds, assists, margin, total, close where present) |
| `t927.jsonl` | 2,850 | As-of team bench state and tonight's outcomes |
| `p927.jsonl`, `pj927.jsonl` | 29,067 | As-of player minutes state with box rungs; the same joined to team state |
| `legs927.jsonl` | 105,665 | Box floor, ceiling and median legs with history rate |
| `rd927.jsonl` | 23,165 | Starter rung-depth rows (window low, high, mean, SD) |
| `b927.jsonl` | 9,488 | Real Kalshi legs joined to own-window depth and history rate |
| `out_p2_mech.json` … `out_p9_benchshare_floor.json` | | Result tables behind §5.2–§5.9 (the §5.1 table was printed, not saved; its program is in `PROGRAMS.md`) |
| `PROGRAMS.md`, `P9_benchshare_floor.md` | | Every `jq` program body, in run order, with a list of labelling defects found while copying them (none changes a number quoted here) |
| `cla927_minutes_stability_shadow.py` | | Log-only prototype, not executed |
| `multiple_testing_ledger.jsonl` | 1 | Ledger entry for this brief |
