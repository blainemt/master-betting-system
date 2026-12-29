# CLA-059: NFL playoff-race, weather and injury role-shift joint model for late-season and postseason legs

**Author:** Claude (Chief Quant & Pre-Live Auditor). **Date:** 2026-12-26 PT. **Type:** research and spec only. Paper only.

## Executive summary

1. **The three factors combine additively on the logit scale; no interaction is statistically detectable.** The largest candidate, wind with a backup quarterback on passing floors, has a consistently negative extra term (logit −0.10 to −0.27 across the 150/175/200-yard rungs) but each estimate is within one standard error of zero (n = 122 team-games).
2. **The combined effect is still large, because the main effects stack.** Team passing of 175+ yards hit 82.5% with a regular QB in calm or unrecorded weather and 58.2% with a backup QB in 10+ mph wind (2020–2026). The 200+ rung fell from 71.5% to 40.2%.
3. **Receiver and running-back floors barely move.** Reception floors at half the trailing mean hit 89.7–91.4% in every wind × backup cell. Lead-back rushing floors did not change at all. The damage is in team and QB passing yards, not in individual reception floors.
4. **Rest risk is concentrated in one cell.** Teams with a clinched berth and near-zero seed leverage sat their established QB in 53.7% of final-week games (29 of 54, 2002–2025). Every other state in the last two weeks sat him 6–14% of the time, against 7.3% across all games.
5. **Eliminated teams do not "lie down" against the market.** Live favourites facing eliminated teams won 73.8% against a 74.4% moneyline price and covered only 42.1% (n = 141). Add no motivation boost.
6. **A favourite starting a backup QB against a regular QB is the one team-leg cell that missed its price:** 58.4% wins against 68.2% implied (n = 154, about −9.7pp, roughly 2.5 standard errors, not corrected for multiple cells).
7. **Against closing prop lines, nothing here is a proven edge.** On 30,968 priced legs (2023–2025) wind, backup QB, their interaction and late season all have intervals spanning zero. These are defensive filters, not sources of edge.
8. **Deliverables:** interaction tables (§3–§6), adjustment formulas (§7), nine filters for NFL core legs in protected 250x–1000x tickets (§8), a proxy state table for the current slate (§9) and tickets (§10).
9. **Main limits:** weather is observed, not forecast; the standings engine is a Monte Carlo proxy with random tiebreaks; precipitation and the postseason were not measured; no helper scripts were saved (§1).

**Evidence labels:** `[M]` measured this session. `[Q]` quoted from a prior report, not re-run. `[D]` my arithmetic on `[M]` numbers. `[H]` hypothesis or design choice. `NOT MEASURED` means no estimate exists.

---

## 1. Scope, data and what could not be done

| Item | State |
|---|---|
| Databases, production code, daemons, git state, secrets | Not touched. |
| Python | Available in this run (pandas, numpy, pyarrow). All `[M]` numbers come from five inline scripts. |
| Helper scripts | **None saved.** The run rules allow one written file (this report). A scratch directory outside the repo was refused, so the scripts ran inline and are not on disk. §11 gives the definitions needed to rebuild them. |
| Web search | Not used. No injury news, forecasts or coach statements were checked. |
| Precipitation, snow, gusts | NOT MEASURED. `data/raw/nfl_games.csv` has only `temp` and `wind`. |
| Postseason games | NOT MEASURED. All tables are regular season. Postseason guidance in §8 is by analogy and labelled `[H]`. |
| QB passing-yard prop lines | NOT MEASURED. The contracts file holds 287 pass-yard rows; they were not analysed. |

**Inputs read**

| File | Use |
|---|---|
| `data/raw/nfl_games.csv` | 2002–2025 regular season: scores, closing spread, total, moneylines, roof, wind, temp, starting QB ids. 9,374 team-games with 4+ prior team games. |
| `data/raw/nfl_week_2020..2026.csv` | Player-week stats, regular season (2026 through Week 16). |
| `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` | 44,763 prop contracts with no-vig `market_p` and outcome `y`; 30,968 book rows from 2023–2025 joined to my flags. |
| CLA-026, CLA-028, CLA-012, CLA-039, CLA-066 reports | Prior findings, quoted with `[Q]`. `CLA-027` exists only under the lower-case name `cla-027_nfl_coverage_shell__…`; I did not use it. |

**Definitions used throughout** `[M]`

- **Backup QB:** the game's starter had started fewer than half of the team's earlier games that season, with at least 4 earlier games. 20.1% of team-games qualify. This is the actual starter, so it is a label; at bet time it must come from the announced starter.
- **Wind bands:** observed wind, outdoor or open-roof games only: calm (<10 mph), 10–14, 15+. "Indoor" is dome or closed roof. "Miss" is an outdoor game with no wind value (most of 2026 after Week 4, per CLA-026 `[Q]`).
- **Implied team total:** `(total_line ± spread_line) / 2` from the closing line.
- **Standings state** (proxy): 4,000 simulations of the remaining schedule, home team wins 57%, ties broken at random, division winners seeded 1–4. `ELIM` = playoffs in 0 simulations. `LOCKED` = playoffs in all simulations and seed-value leverage below 0.03. `CLINCH_SEEDLIVE` = in all simulations, leverage 0.03 or more. `LIVE` = anything else. Leverage is the difference in expected seed value between winning and losing the team's own game, using CLA-028's seed values. **A zero count in simulation is not proof of clinching or elimination.**
- **QB sat:** an established starter (60%+ of earlier starts, started the previous game) does not start. It mixes rest, new injury and benching.

---

## 2. What earlier reports already established

| Topic | Finding | Source |
|---|---|---|
| Wind and passing | Observed wind 15+ goes with −23.2 team passing yards beyond what the line implies | CLA-026 §3.2 `[Q]` |
| Wind and prop lines | Receiving-yard unders at 15+ wind: +4.56pp vs no-vig, q = 0.13; no weather effect certified | CLA-026 §3.4 `[Q]` |
| 2026 weather inputs | `temp`/`wind` blank after Week 4 | CLA-026 §2.1 `[Q]`; confirmed `[M]`: 45 of 263 rows populated |
| Motivation flags | FBQ-702's clinch and elimination flags are wrong and its prop result was contaminated | CLA-028 §3 `[Q]` |
| Backup QB | First start after four by another QB: 0.83x passing yards (184 vs 220) | CLA-012 summary item 7 `[Q]` |
| Lead back out | Next back averaged 13.0 carries and 54 yards; 46% cleared 50 yards | CLA-012 summary item 6 `[Q]` |
| First-half exits | NFL regulars 2.03% in Weeks 1–16; 6.4% in Weeks 17–18; 10.7% in Week 18 | CLA-039 summary `[Q]` |
| Production status | NFL props excluded from tickets (`nfl_props.exclude_all = true`) | CLA-012 §1 `[Q]` |

This report adds the measured joint cells and the rest hazard by standings state, which CLA-028 listed as NOT MEASURED.

---

## 3. Interaction table A: wind × backup QB

### 3.1 Team passing, 2020–2026 `[M]`

Baseline is the team's mean over its previous 6 games (at least 4). "Ratio" is game value divided by that baseline.

| Wind group | QB | n | Pass yds | Ratio | ≥60% of baseline | 150+ | 175+ | 200+ | Carries ratio |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Calm or missing | Regular | 1,046 | 241.1 | 1.016 | 91.7% | 89.9% | 82.5% | 71.5% | 1.013 |
| Calm or missing | Backup | 304 | 215.5 | 1.000 | 89.1% | 82.9% | 72.0% | 57.2% | 1.025 |
| Indoor | Regular | 701 | 253.5 | 1.034 | 94.0% | 92.9% | 85.6% | 76.5% | 1.020 |
| Indoor | Backup | 195 | 225.9 | 1.029 | 87.7% | 85.6% | 79.0% | 64.6% | 1.030 |
| Wind 10+ | Regular | 422 | 228.8 | 0.957 | 88.6% | 86.7% | 74.9% | 62.3% | 1.011 |
| **Wind 10+** | **Backup** | **122** | **195.6** | **0.890** | **79.5%** | **76.2%** | **58.2%** | **40.2%** | **1.092** |

Finer bands:

| Band | QB | n | Ratio | 175+ | 200+ |
|---|---|---:|---:|---:|---:|
| 10–14 mph | Regular | 262 | 1.003 | 80.9% | 70.2% |
| 10–14 mph | Backup | 90 | 0.909 | 62.2% | 45.6% |
| 15+ mph | Regular | 160 | 0.882 | 65.0% | 49.4% |
| 15+ mph | Backup | 32 | 0.836 | 46.9% | 25.0% |

- At 10–14 mph regular QBs were unaffected (ratio 1.003) while backups fell to 0.909. That is where the interaction, if real, lives.
- The baseline for a backup already includes some of his own games, so the "ratio" understates the gap to the original starter.

**Regression on outdoor games with wind recorded** (n = 1,514, errors clustered by game):

| Outcome | Wind 10+ | Backup | Wind × backup |
|---|---:|---:|---:|
| Pass-yard ratio | −0.060 (0.020) | −0.016 (0.028) | −0.051 (0.045) |
| Pass yards | −13.4 (4.7) | −27.7 (5.7) | −5.5 (9.2) |
| ≥60% of baseline | −3.0pp (1.9) | −3.0pp (2.5) | −6.1pp (4.7) |
| 175+ yards | −8.1pp (2.6) | −10.8pp (3.4) | −5.9pp (6.1) |
| 15+ completions | −1.6pp (1.9) | −7.3pp (2.8) | +2.9pp (4.7) |
| Carries ratio | 0.000 (0.014) | +0.004 (0.025) | +0.077 (0.040) |

Standard errors in brackets. The interaction on passing is negative on every yardage outcome and never reaches 1.4 standard errors. The carries interaction (+7.7%, 1.9 standard errors) says teams run more only when a backup plays in wind.

**Cold** (outdoor, temp ≤ 32°F): regular QB ratio 0.959 (n = 88); backup 0.869 and 175+ at 50.0% (n = 30). Cold with wind 10+: ratio 0.882, 175+ at 55.8% (n = 52). Small cells; direction matches wind.

### 3.2 Team points against the closing line, 2002–2025 `[M]`

| Band | QB | n | Implied | Points − implied | SE | P(≤13 pts) | P(≥ implied − 7) |
|---|---|---:|---:|---:|---:|---:|---:|
| Calm | Regular | 3,312 | 22.5 | +0.76 | 0.17 | 17.8% | 79.5% |
| Calm | Backup | 860 | 19.1 | −0.27 | 0.30 | 31.2% | 77.3% |
| Indoor | Regular | 1,910 | 23.6 | +0.90 | 0.21 | 14.2% | 80.8% |
| Indoor | Backup | 464 | 19.9 | −0.00 | 0.43 | 25.6% | 77.4% |
| 10–14 | Regular | 1,199 | 22.1 | +0.21 | 0.27 | 20.0% | 77.3% |
| 10–14 | Backup | 333 | 18.9 | −0.34 | 0.51 | 34.8% | 75.7% |
| 15+ | Regular | 764 | 21.5 | −0.74 | 0.35 | 27.2% | 73.6% |
| 15+ | Backup | 168 | 18.4 | −1.46 | 0.74 | 40.5% | 68.5% |

Regression, outdoor games (n = 6,636): wind 10+ −0.92 points (0.27); backup −1.03 (0.34); interaction +0.48 (0.57). With wind 15+: −1.35 (0.38), −0.90 (0.29), +0.18 (0.88).

- Both main effects survive the closing line by about one point. The interaction does not exist in points.
- The backup shortfall sits in his first two starts of the season: −0.86 (0.29, n = 899) against +0.37 (0.30, n = 981) later. It is the same in 2002–2014 (−0.24) and 2015–2025 (−0.19).

### 3.3 Player floors, 2020–2026 `[M]`

Floors are built from the player's previous 8 appearances (at least 4). **Zero-target games are missing from the weekly file, so every hit rate here is biased upward;** compare cells, not levels.

Core receivers (WR/TE, trailing targets ≥ 5):

| Wind 10+ | Backup QB | n | Receptions ≥ half of mean | Rec yards ≥ 0.4 × mean | Target ratio |
|---|---|---:|---:|---:|---:|
| No | No | 3,690 | 91.4% | 81.1% | 0.971 |
| No | Yes | 938 | 90.4% | 80.5% | 0.953 |
| Yes | No | 867 | 90.7% | 78.3% | 0.961 |
| Yes | Yes | 224 | 89.7% | 77.7% | 0.929 |

Linear model (n = 5,719): reception floor: wind −0.7pp (1.1), backup −1.0pp (1.2), interaction 0.0pp (2.7). Yardage floor: wind −2.8pp (1.6), backup −0.7pp (1.5), interaction +0.1pp (3.7).

Lead backs (trailing carries ≥ 10):

| Wind 10+ | Backup QB | n | Rush yards ≥ half of mean | Carries ≥ 0.6 × mean | Carries ratio |
|---|---|---:|---:|---:|---:|
| No | No | 1,643 | 78.2% | 81.6% | 0.969 |
| No | Yes | 446 | 78.3% | 84.1% | 0.997 |
| Yes | No | 387 | 76.7% | 82.4% | 0.954 |
| Yes | Yes | 98 | 78.6% | 82.7% | 1.056 |

No coefficient exceeds 1.3 standard errors.

---

## 4. Interaction table B: playoff state and starter rest, 2002–2025 `[M]`

### 4.1 Final week and the week before

| Week | State | Team-games | QB sat | n for QB sat | Points − implied (SE) | Win − ML price (SE) | Cover | Under |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Final | **LOCKED** | 59 | **53.7%** | 54 | +3.09 (1.48) | −5.4pp (5.9) | 43.1% | 33.9% |
| Final | Clinched, seed live | 141 | 13.5% | 126 | +0.47 (0.81) | −1.2pp (3.6) | 55.1% | 50.4% |
| Final | Eliminated | 342 | 11.5% | 192 | +0.41 (0.49) | +0.2pp (2.5) | 52.1% | 49.3% |
| Final | Live | 226 | 11.8% | 187 | +0.17 (0.61) | +2.0pp (3.4) | 45.5% | 52.0% |
| Final −1 | LOCKED | 17 | 5.9% | 17 | −4.74 (1.45) | −9.6pp (12.5) | 31.2% | 70.6% |
| Final −1 | Clinched, seed live | 100 | 1.1% | 92 | +0.21 (1.02) | −0.8pp (4.9) | 50.5% | 54.0% |
| Final −1 | Eliminated | 261 | 7.9% | 140 | −0.43 (0.60) | +2.3pp (3.1) | 51.6% | 57.6% |
| Final −1 | Live | 388 | 6.4% | 312 | +0.79 (0.51) | −0.9pp (2.6) | 49.6% | 49.5% |

- Baseline QB-sat rate across all regular-season games: 7.3% (n = 7,468).
- LOCKED final-week rate by era: 38.2% before 2011 (n = 34), 45.9% from 2011 (n = 37), pooled over the last two weeks.
- 42.6% of eliminated teams in the last two weeks were already starting a backup QB. Their risk is mostly captured by the backup flag, not by a new rest decision.
- Final-week games involving a LOCKED team went over 66% of the time (under 33.9%, n = 59). That is about 2.6 standard errors from 50% in one cell of many. Hypothesis only.

### 4.2 QB-sat hazard by leverage, last two weeks

| Seed-value leverage | Team-games | QB sat | Win − ML price (SE) | Cover |
|---|---:|---:|---:|---:|
| ≤ 0.005 (mostly eliminated) | 671 | 13.7% | +1.3pp (1.9) | 51.3% |
| 0.005–0.03 | 110 | 19.3% | −8.1pp (4.5) | 43.9% |
| 0.03–0.10 | 207 | 14.4% | −0.3pp (3.6) | 51.7% |
| 0.10–0.25 | 449 | 6.2% | −0.4pp (2.4) | 49.0% |
| > 0.25 | 97 | 3.7% | +2.4pp (4.3) | 49.0% |

The hazard falls steadily as leverage rises. This supports CLA-028's design choice to model leverage, not calendar week.

### 4.3 Favourites (moneyline ≥ 60%) in the last two weeks

| Favourite's state | Opponent's state | n | Won | ML price | Residual | Covered |
|---|---|---:|---:|---:|---:|---:|
| Live | Eliminated | 141 | 73.8% | 74.4% | −0.6pp | 42.1% |
| Clinched, seed live | Eliminated | 92 | 81.5% | 79.2% | +2.3pp | 54.9% |
| Eliminated | Eliminated | 66 | 74.2% | 69.1% | +5.2pp | 54.8% |
| Live | Live | 69 | 63.8% | 68.0% | −4.2pp | 41.2% |
| LOCKED | Eliminated | 19 | 78.9% | 76.4% | +2.6pp | 55.6% |
| Any | LOCKED | 23 | — | — | cells of 5–9 | — |

The "must-win team against an eliminated team" spot is priced correctly on the moneyline and covered below 50%. The spread shortfall is about 1.9 standard errors in one cell and is not a proven fade.

### 4.4 When the established QB sat (last two weeks)

| State | n | Points − implied (SE) | Won | ML price | Under |
|---|---:|---:|---:|---:|---:|
| Eliminated | 33 | −3.15 (1.31) | 33.3% | 38.8% | 66.7% |
| LOCKED | 30 | +0.08 (1.75) | 26.7% | 39.2% | 43.3% |
| Live | 42 | −0.45 (1.36) | 45.2% | 45.4% | 54.8% |
| Clinched, seed live | 18 | −1.94 (2.40) | 33.3% | 45.5% | 44.4% |

Rested LOCKED teams won 26.7% against a 39.2% closing price (n = 30). Small, but it argues against treating the closing moneyline as having fully priced a rest decision.

---

## 5. Interaction table C: role shifts, 2020–2026 `[M]`

The lead receiver or lead back is the team's leader in targets or carries over its previous five weeks. "Out" means he has no stat row that week. Lead receiver out: 8.6% of team-weeks. Lead back out: 12.7%.

**Other core receivers (trailing targets ≥ 5)**

| Lead receiver | QB | n | Target ratio | Rec-yard ratio | Reception floor | Rec-yard floor |
|---|---|---:|---:|---:|---:|---:|
| Playing | Regular | 2,451 | 0.968 | 1.003 | 90.7% | 78.2% |
| Playing | Backup | 574 | 0.917 | 0.909 | 88.0% | 74.7% |
| Out | Regular | 181 | 1.078 | 1.060 | 91.2% | 83.4% |
| Out | Backup | 75 | 1.018 | 1.098 | 94.7% | 85.3% |

- Lead receiver out raises the others' targets by 10.3% (SE 2.9%), the only clearly significant role-shift term.
- A backup QB costs secondary receivers about 5% of targets and 9% of yards; their yardage floor drops 3.5pp.

**Non-lead backs (trailing 2–10 carries)**

| Lead back | n | Carries | Rush yards | 10+ carries | 50+ yards | Receptions |
|---|---:|---:|---:|---:|---:|---:|
| Playing | 2,169 | 5.0 | 21.7 | 15.0% | 12.4% | 1.3 |
| Out | 403 | 9.6 | 39.8 | 50.1% | 31.5% | 2.0 |

This pools every non-lead back, so it is lower than CLA-012's "next back" figure (13.0 carries). Both say the same thing: a NO leg on a backup RB when the lead back is out is a blow-up risk, and a committee splits the vacated work.

**Late season** (last two weeks, 2020–2025): core receiver reception floor 91.2% vs 91.0% earlier; target ratio 0.934 vs 0.970 (−3.5%, SE 1.8%). Lead-back floors unchanged (78.4% vs 78.0%).

---

## 6. Is any of this unpriced? Closing prop lines, 2023–2025 `[M]`

Outcome is `y − market_p` (hit minus no-vig over probability). 30,968 legs in receiving yards, receptions and rushing yards with a backup flag.

| Market | Regular, calm | Regular, wind 10+ | Backup, calm | Backup, wind 10+ |
|---|---:|---:|---:|---:|
| Receiving yards | +0.3pp (9,541) | −2.5pp (2,548) | −0.3pp (2,956) | −1.2pp (856) |
| Receptions | −0.2pp (4,474) | −1.9pp (1,191) | −0.2pp (1,432) | −1.5pp (403) |
| Rushing yards | −0.8pp (4,523) | −3.0pp (1,217) | −4.6pp (1,410) | +2.3pp (417) |

Legs in brackets; the wind cells span only 45–85 games.

| Model, game-clustered | Wind 10+ | Backup | Wind × backup | Last two weeks |
|---|---:|---:|---:|---:|
| All legs (30,968) | −2.4pp (1.5) | −1.2pp (1.5) | +3.4pp (2.7) | −1.6pp (1.8) |
| Floor legs, market_p ≥ 0.65 (939) | −5.1pp (4.4) | −3.7pp (3.8) | +10.8pp (8.0) | −6.4pp (4.7) |

- Nothing clears two standard errors. The wind and late-season signs agree with CLA-026: overs under-hit slightly.
- The interaction against the close is **positive**. If the market errs on wind plus backup QB, it is by over-adjusting.
- Floor legs in the last two weeks hit 65.4% against 71.0% implied (n = 78) `[D]`. Too few to conclude; worth a forward shadow.
- Lead receiver or lead back out in the previous game: no residual larger than 2.4pp between groups.
- Unexplained: the lowest-priced bucket (market_p ≤ 0.30, n = 4,302) hit 25.5% against 18.4% implied. I did not investigate it; treat `market_p` on high alt lines as suspect.

**Favourite moneylines, 2002–2025** (closing price ≥ 60%):

| Favourite QB | Opponent QB | n | Won | Price | Residual (SE) |
|---|---|---:|---:|---:|---:|
| Regular | Regular | 1,708 | 71.6% | 71.4% | +0.2pp |
| Regular | Backup | 796 | 76.2% | 74.4% | +1.7pp |
| **Backup** | **Regular** | **154** | **58.4%** | **68.2%** | **−9.7pp (about 3.9)** |
| Backup | Backup | 95 | 67.4% | 71.0% | −3.6pp |

Rows pool the wind split `[D]`. With wind 10+ the backup-favourite cell was −12.1pp (n = 38).

---

## 7. Adjustment formulas

### 7.1 Core form

```
logit p_adj = logit p0 + ρ_m · Σ_k s_k · δ_k,m · x_k

p0   = the leg's base probability (calibrated model or no-vig market)
x_k  = factor indicators or doses (below)
δ    = measured logit effect for market m at the reference rung
s_k  = shrinkage n_k / (n_k + 100)
ρ_m  = share of the effect the base has not already absorbed
```

- `ρ = 1` when `p0` comes from the player's or team's own history (as in §3).
- `ρ = 0` when `p0` is a closing no-vig line: §6 found no residual. Use `ρ = 0.25` as a sensitivity arm only.
- For an early line taken before the starter or the forecast was known, `ρ` is unknown. Do not price the leg; filter it (§8).

### 7.2 Passing-yard coefficients `[D]` from §3.1

| Rung (team or QB passing yards) | Base hit | δ wind 10+ | δ backup | Additive prediction | Observed joint | Implied interaction |
|---|---:|---:|---:|---:|---:|---:|
| 150+ | 89.9% | −0.31 | −0.61 | 78.0% | 76.2% | −0.10 |
| 175+ | 82.5% | −0.46 | −0.61 | 61.9% | 58.2% | −0.16 |
| 200+ | 71.5% | −0.42 | −0.63 | 46.8% | 40.2% | −0.27 |

- Additive logit effects reproduce the joint cell to within 2–7pp. One logit at n = 122 has a standard error near 0.18, so none of the three interaction values is distinguishable from zero.
- **Recommended:** `δ_wind = −0.40`, `δ_backup = −0.60`, `δ_wind×backup = −0.10` (the mean of −0.17 shrunk by 122/222). Run the model with the interaction at 0 as the comparison arm.
- Replace the wind step with a dose when a forecast feed exists: `x_wind = min((W − 8)+, 12) / 7`, so that 15 mph gives 1.0. CLA-026's rule holds: integrate over forecast error instead of thresholding.
- Backup tenure: multiply `δ_backup` by 1.0 for the first two starts and 0.5 after, reflecting §3.2 `[H]`.

### 7.3 Other markets (reference effects, prob scale)

| Leg | Wind 10+ | Backup QB | Interaction | Lead player out | Use |
|---|---:|---:|---:|---:|---|
| Reception floor (core WR/TE) | −0.7pp | −1.0pp | 0.0 | +1.3pp | No adjustment |
| Receiving-yard floor | −2.8pp | −0.7pp | +0.1pp | +3.7pp | Wind only: δ = −0.17 `[D]` |
| Secondary receiver yards, backup QB | — | −3.5pp | — | — | δ = −0.20 `[D]` |
| Lead-back rush yards or carries floor | −1.5pp / +0.8pp | 0.0 / +2.5pp | n.s. | — | No adjustment |
| Team points ≤ 13 (NO-side tail) | +5.0pp | +13.3pp | +0.6pp | — | Additive in probability |
| Team total vs closing line | −0.9 pts | −1.0 pts | +0.5 pts | — | Shift mean; no interaction |

### 7.4 Rest hazard and leg survival

```
h_sit(state, week)  = lookup from §4.1–4.2:
    LOCKED, final week        0.54
    leverage 0.005–0.03       0.19
    leverage ≤ 0.005 or 0.03–0.10   0.14
    leverage 0.10–0.25        0.06
    leverage > 0.25           0.04
    any state before the last two weeks   0.07

For a skill-position leg on that team:
  p_survive = (1 − h_exit) · p_adj          where DNP voids the leg
  p_survive = (1 − h_sit − h_exit) · p_adj  where DNP loses the leg
  h_exit    = 0.020 Weeks 1–16, 0.064 Weeks 17–18, 0.107 Week 18   [Q: CLA-039]
```

- `h_sit` is measured for quarterbacks only. Applying it to other positions is `[H]`; CLA-028 ticket T4 measures it from snap counts.
- How each venue settles a DNP or a one-series appearance is still unverified (CLA-028 open question 2).

### 7.5 What a hit-rate change costs a ticket `[D]`

A ticket's survival scales with each leg, so a leg falling from `p` to `p'` multiplies ticket survival by `p'/p`.

| Leg change | Survival multiplier |
|---|---:|
| Passing 175+: 82.5% → 58.2% (wind + backup) | 0.71 |
| Passing 175+: 82.5% → 74.9% (wind only) | 0.91 |
| Reception floor: 91.4% → 89.7% | 0.98 |
| Any QB leg, LOCKED team, final week, DNP loses | 0.46 before other effects |

---

## 8. Recommended filters for NFL core legs in protected 250x–1000x tickets

NFL props are excluded in production today `[Q]`. These are shadow rules for the day that changes, and live rules for game-level legs. Thresholds are mine unless a table is cited.

| # | Rule | Action | Evidence |
|---|---|---|---|
| F1 | Passing-yard, completion or team-passing YES leg, announced starter is a backup, outdoor forecast wind ≥ 10 mph | **Veto** | §3.1: 175+ at 58.2% vs 82.5% |
| F2 | Same leg with only one of the two conditions | Drop one rung (for example 175+ → 150+) or apply §7.2 | §3.1 |
| F3 | Favourite moneyline or alt-spread leg where the favourite starts a backup QB against a regular QB | **Veto** | §6: −9.7pp, n = 154 |
| F4 | Any player leg on a LOCKED team in the final week, and any leg requiring that team to win or cover | **Veto** | §4.1: QB sat 53.7%; cover 43.1% |
| F5 | Team with leverage below 0.03 in the last two weeks (clinched or eliminated) | Require a confirmed starter and active status inside 90 minutes of kickoff; otherwise exclude | §4.2 |
| F6 | "Motivation" boosts for must-win teams | **Never apply** | §4.3: −0.6pp ML, 42.1% cover |
| F7 | In wind or backup-QB spots, prefer reception floors and lead-back carries floors over passing-yard or receiving-yard floors | Substitute | §3.3 |
| F8 | NO leg on a non-lead RB when the lead back is out or doubtful | **Veto** | §5: 50.1% reach 10 carries |
| F9 | Outdoor game with no forecast value | Treat as unknown, not calm; passing legs need F2's haircut | CLA-026 D1 `[Q]`; 2026 weather blank |

**Postseason `[H]`.** No postseason game was measured. Rest states disappear, so F4–F6 do not apply. F1–F3 and F7–F9 should carry over unchanged because their mechanism is physical or role-based, but confirm on postseason rows before relying on them.

**Ticket-level cap `[H]`.** Allow at most one NFL leg per ticket that triggers F2 or F5. Two haircut legs from the same game share the weather and QB state, so their misses are correlated.

---

## 9. Current slate: proxy state as of the file on 2026-12-26 `[M]`

20,000 simulations, flat 57% home edge, random tiebreaks. Dec 26 games (CIN@IND, WAS@MIN) had no score in the file. **This is a watch list, not a clinch table.**

| Group | Teams |
|---|---|
| In the playoffs in every simulation | BUF (seed 1 in 95.9%, leverage 0.033), SF (seed 1 in 83.5%, leverage 0.097), CHI, DET, DEN, JAX |
| Out in every simulation | MIA, BAL, IND, TEN, LAC, DAL, PHI, ATL, NO, ARI |
| Below 1% | TB, NYJ, HOU, LV |
| Live | CAR, MIN, KC, NYG, CIN, SEA, PIT, NE, CLE, LA, WAS, GB |

- The eliminated list matches CLA-028's hand tally exactly. CLA-028's win-bound tally lists BUF, JAX, SF, CHI and DET as clinched; the simulation adds DEN, which remains unproven.
- **Buffalo is the F4 candidate.** One more result locks the top seed (CLA-028 §4.2 `[Q]`). If that happens before Week 18, NYJ@BUF becomes a LOCKED final-week game: veto Buffalo player legs and Buffalo win/cover legs.
- San Francisco follows the same path if it wins twice.
- Ten eliminated teams enter F5. Check each one's starter: historically 42.6% of such teams were already on a backup.
- Weather: CLA-026 §7 reports no outdoor Week 16 game above 8 mph sustained `[Q]`. No forecast for Weeks 17–18 was available here.

---

## 10. Tickets

| Pri | ID | Task | Done when |
|---|---|---|---|
| P0 | J0 | Save the five analyses as scripts and re-run them; confirm every `[M]` table | Tables reproduce within rounding |
| P0 | J1 | Publish the F4/F5 team list before each Week 17 and 18 kickoff, from an exact standings engine (CLA-028 T1), not this proxy | List dated before kickoff |
| P1 | J2 | Restore zero-target games from `data/raw/nfl_v2/snap_counts_*.csv` and redo §3.3 and §5 | Floor levels, not just cell gaps, are usable |
| P1 | J3 | Measure `h_sit` and limited-snap rates for RB, WR and TE by state from snap counts | Lookup with intervals replaces the QB-only table |
| P1 | J4 | Redo §3 with forecast wind once CLA-026 T3 delivers the vintage table | Coefficients on bet-time inputs |
| P2 | J5 | Test §6 on QB passing-yard and completion lines once the Odds API pull adds them (CLA-026 T4) | `ρ` for passing markets |
| P2 | J6 | Shadow F1–F9 on Weeks 17–18 and the postseason; log every vetoed leg and its outcome | Counterfactual ledger for vetoed legs |
| P3 | J7 | Postseason rerun of §3 and §6 on `game_type != 'REG'` rows | Table or "too few" stated |

---

## 11. Method notes for rebuilding the numbers

- **Team frame:** two rows per game from `nfl_games.csv`; `STL→LA`, `SD→LAC`, `OAK→LV`; moneylines devigged by normalising the two implied probabilities.
- **Backup flag:** cumulative starts by `(season, team, qb)` divided by cumulative team games, both counted before the game; flag if below 0.5 with 4+ games.
- **Standings proxy:** win totals plus uniform noise of 0.001 for tiebreaks; best of each division seeded 1–4; next 3 (2 before 2020) are wild cards; seed values 1.00, 0.55 (0.80 before 2020), 0.50, 0.45, 0.30, 0.28, 0.25. Random seed 59.
- **Clustered errors:** linear models with a sandwich estimator summed by `game_id`.
- **Role flags:** leader in summed targets or carries over weeks `w−5..w−1`; out if no row in week `w`.

## 12. Weak points

1. **Observed weather.** Every wind and cold number uses observed values. Forecast-based effects will be smaller.
2. **Multiplicity.** About 150 cells and coefficients were read; none is corrected. The backup-favourite cell and the LOCKED over rate are the most exposed to this.
3. **Proxy standings.** Random tiebreaks and a flat home edge misclassify some teams. LOCKED has only 76 team-games in 24 seasons.
4. **Survivor bias in floors.** Missing zero-target games inflate §3.3 and §5 levels.
5. **Labels, not forecasts.** Backup and lead-player-out flags use what happened. Rules F1, F3 and F8 need the announced status at decision time.
6. **Not re-verified:** file and line references inherited from CLA-026 and CLA-028 (for example `nfl_factors/games.py:232-238`) were not re-opened.
