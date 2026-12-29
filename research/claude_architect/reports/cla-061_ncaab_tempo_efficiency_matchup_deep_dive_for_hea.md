# CLA-061: NCAAB matchup dynamics — tempo, threes, fouls, home court and efficiency gaps for heavy-favourite and total legs

- **Author:** Claude Architect (Worker 7), 2026-12-26 PT. Research and spec only. No production code, database, daemon or order was touched.
- **Scope:** measure how tempo mismatch, three-point variance, foul rates and free-throw endgames, home court and efficiency gaps move upset risk for heavy favourites and outcomes for totals; check CLA-025's variance model against data; deliver matchup archetypes with upset rates and filters for safe legs.

## 0. Read this first

**The Odds API parquet closes were not read.** `python3` and `duckdb` were refused in this runner and the parquet data pages are zstd-compressed, so no price in `data/odds_api_historical/event_odds/sport=ncaab/` could be decoded. I did not look for another decoder. The closing line used throughout is the DraftKings close that ESPN stores in each game summary, the same 2,233-game table CLA-044 built. Everything else was computed with `jq`.

| Asked for | Delivered |
|---|---|
| Empirical checks against the KenPom files | **Done as a fidelity test.** Season-to-date sums from our box scores reproduce the snapshot's raw rates at r ≥ 0.9993 on all 365 teams (§2.3). The snapshot itself postdates every game, so it is not used as a predictor |
| Checks against historical closing odds (parquet only) | **Not possible here.** Run on the DraftKings close from ESPN summaries instead: 2,233 lined games, 2026-11-01 to 2026-12-23 |
| Tempo mismatch, three-point variance, fouls and endgames, home court, efficiency gaps | **Measured** with leak-free as-of features rebuilt from box scores (§3–§7) and with play-by-play score marks (§5, §8) |
| Matchup archetypes with upset rates | **Delivered:** 24 favourite archetypes with counts and Wilson intervals, and 17 total-leg cells with cushion survival rates (§9) |
| Filters for safe NCAAB legs | **Delivered** as shadow rules, with the measured cushion tables behind them (§10) |

New in this report, not in CLA-025, CLA-044 or CLA-051: as-of four-factor and shot-mix features for every game (those reports had as-of tempo only, or the look-ahead snapshot); play-by-play endgame and game-state tables; a month-split test of every lead; the KenPom fidelity check that ticket C25-03 asked for.

CLA-069 was written in parallel on the same 2,757 summaries. It covers possession reconstruction, transition and rotation features for player and team-total legs, and found no feature that improved leg probabilities out of sample [V]. The two reports share the games, not the features.

Labels: **[M]** measured in this run; **[V]** read from a file or prior report; **[C]** hand arithmetic on [M] or [V] inputs; **[H]** hypothesis or design; **[U]** from memory, unverified.

Terms used throughout:

- **Heavy favourite:** power-de-vigged closing moneyline probability of 0.85 or more (753 games, 40 upsets).
- **Fair:** the mean of that probability in a cell. **Gap:** hit rate minus fair, in percentage points. `z = gap / √(mean p(1−p)/n)`.
- **As-of:** built only from D1-against-D1 games on an earlier ET date, shrunk to the running league rate (§2.2).
- **Prior games:** a team's earlier D1 games this season. Style cells need both teams at 2+ (545 heavy favourites) or 4+ (405).

**Verdict.** No matchup feature beats the closing price on heavy favourites. Upsets are made by three-point make rate on the night, which no pregame feature here predicts. The safe-leg filters that hold up are market filters (price, site, opponent tier, spread), and the useful new outputs are cushion tables for alt lines, an endgame model for totals and a game-state table for live decisions. Nothing here is an edge claim, and every number is one book and 53 slate days.

---

## 1. Bottom line

1. **Our box scores reproduce KenPom's raw rates almost exactly.** Correlation 0.9993–0.9999 on 3PA rate, FT rate, OREB rate, turnover rate, tempo and shooting percentages; the two CLA-025 golden rows match to three decimals [M]. As-of versions of those fields can be built for any date and any season without the vendor. Only the adjusted ratings and the roster fields need the snapshot.
2. **An upset is a three-point night.** In the 40 heavy-favourite upsets the favourite shot 26.8% from three and the underdog 38.0%; in the 712 wins it was 36.7% and 29.8% [M]. The underdog did not take more threes (22.8 against 23.7). Three-point make surprise explains 36% of margin-residual variance and 29% of total-residual variance across all games [M].
3. **Pregame three-point volume does not identify those nights.** Heavy favourites facing a three-heavy underdog: 188 games, 10 upsets, 94.7% against 94.1% fair. Logistic slope on underdog 3PA rate: −0.01 ± 0.16 per SD [M]. The "three-heavy underdog" veto has no support.
4. **Pace and tempo mismatch do not move heavy-favourite upset risk at a given price.** Slow games 94.4% against 94.4% fair, fast games 94.5% against 94.4%, tempo clash 94.0% against 94.1% (about 180 games each) [M].
5. **CLA-025's variance model has the right signs.** Log-scale slopes per feature SD (SE 0.019): margin +0.034 on pace, +0.024 on 3PA rate, −0.015 on FT rate; total +0.006, +0.029, −0.017 [M]. All six signs match the model; none reaches 2 SE. Margin SD rises from 11.47 to 12.23 across pace terciles. Total SD does not move with pace (16.84, 16.70, 16.73).
6. **The last two minutes add up to five points, and the peak is a 6–9 point lead, not a one-possession game.** Points after the 2:00 mark: 12.5 with a 6–9 lead, 9.6 within 2, 7.6 with a 20+ lead, against 7.2–7.5 per two minutes over the whole game [M]. Free throws in that window: 8.3, 5.5 and 2.7.
7. **Overtime is what breaks under legs.** 118 games (5.3%) went to overtime and finished 19.7 points over the total on average; a 20-point under cushion survived 52.5% of them against 91.0% of the rest [M]. Overtime happens in 10% of games lined under 3.5 and 0.7% of games lined 18 or more.
8. **Home court is priced, including the whistle.** Realised home margin against the closing expectation: intercept −0.45 ± 0.38, slope 1.03 ± 0.02 (n = 1,866). At an even line the home team gets 1.1 ± 0.3 more free-throw attempts and 0.9 ± 0.15 fewer fouls [M].
9. **A leading team's free-throw percentage did not matter late.** Teams up 1–6 with 2:00 left won 79.4% when their as-of FT% was below 70.8% and 79.8% when above (330 and 331 games) [M].
10. **Two favourite-side leads, neither confirmed.** Turnover-prone favourites: 183 games, 20 upsets, 89.1% against 93.1% (z = −2.2). The whole gap sits in early-season games where a team had only 2–3 prior games (57 games, 10 upsets); with 4+ prior games it is 92.1% against 93.0%. A November-fitted adjustment did not improve December log loss (−0.015 ± 0.016 per game). Favourite FT%: slope +0.35 ± 0.15 per SD, same size in both months, positive out of sample in both directions but inside one standard error [M].
11. **The clean set is a market set.** Home favourite, fair p ≥ 0.90, low-major underdog, non-conference: 543 games, 11 upsets, 98.0% (Wilson 96.4–98.9) against 96.5% fair. Every other heavy favourite: 210 games, 29 upsets, 86.2% against 89.7% [M]. Adding the two style flags inside the clean set changes nothing (97.9% against 97.3%).
12. **Total legs need 25–30 points of cushion to be safe legs.** A 20-point cushion is an 89% leg on either side. Unders reach 95.3% at +25 and 97.0% at +30 only when the spread is 18 or more; overs reach 95.9% at −25 and 98.5% at −30 when the spread is 12–17.5 [M].
13. **A heavy favourite that trails by 6 or more at half-time is a coin flip:** 17 wins in 35. One that leads by 6 or more with 4:00 left went 646 for 646 [M]. 65% of upsets had the favourite behind at the half; only 17.5% were blown double-digit leads.
14. **About 300 cells were examined.** Of the 198 style-tercile cells, 9 are beyond |z| = 2, which is what chance gives. Treat every style finding as a hypothesis for the three prior seasons (§11).

---

## 2. Data and method

### 2.1 Sources [V][M]

| Source | Content | Use |
|---|---|---|
| `CLA-044_scripts/analysis_2027.jsonl` | 2,757 ESPN summaries; 2,233 lined D1-against-D1 games with DraftKings open and close; 2,065 with a moneyline; as-of tempo | Market fields, outcomes |
| `CLA-044_scripts/games_2027.jsonl` | Team box score per game (FG, 3P, FT, rebounds, turnovers, fouls) | As-of style features; realised box differences |
| `data/cbb/summaries/*.json` | Play-by-play with period, clock and running score | Score marks and late free throws (2,747 games; 2,225 lined games with full marks) |
| `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl` | KenPom snapshot, 365 teams, with ESPN ids | Fidelity test only |
| `data/odds_api_historical/event_odds/sport=ncaab/kind=close/` | 373 events, Dec 15–26 | **Not read** (§0) |

The "close" is ESPN's DraftKings `pickcenter` close, which `data/cbb/README.md` calls retrospective provider evidence [V]. CLA-044 §2.1 gives the reasons for treating it as a close. Sanity checks here: margin-residual SD 11.74 and total-residual SD 16.75, equal to CLA-044's [M].

### 2.2 As-of features [M]

For every game, each team's style is a ratio of its season-to-date sums over earlier D1 games, shrunk to the running league rate: `post = (g·raw + k·league)/(g + k)`. The state is updated only after a slate day is complete.

| Feature | Raw definition | k (games) |
|---|---|---:|
| 3PA rate, own / allowed | 3PA/FGA | 5 / 12 |
| FT rate, own / allowed | FTA/FGA | 10 / 10 |
| Turnover rate, own / forced | TO / possessions | 10 / 10 |
| OREB rate, own / allowed | OREB/(OREB + opponent DREB) | 10 / 10 |
| FT% | FTM/FTA | 12 |
| 3P%, own / allowed | 3PM/3PA | 35 / 60 |
| Foul rate | PF / possessions | 10 |
| Raw efficiency margin | 100·(points − points allowed)/possessions × g/(g + 6); not opponent-adjusted | |
| Expected pace, tempo of each team | CLA-044's as-of tempo; `n_hat = t_fav·t_dog/league` | 6 |

The k values are CLA-025 §4.2's priors [V]. Possessions are the mean of both teams' `FGA − OREB + TO + 0.475·FTA`. Composite "pairing" features sum the four relevant team rates (for 3PA: both offences and both defences).

### 2.3 KenPom fidelity (closes ticket C25-03) [M]

Season-to-date sums over the 2,231 D1 games with a box score (8–16 per team, median 12), against the 2026-12-26 snapshot:

| KenPom field | Pearson r | Mean abs. difference | Max abs. difference | Teams within 0.05 |
|---|---:|---:|---:|---:|
| `FG3Rate` | 0.9999 | 0.020 | 0.74 | 89.3% |
| `off_FTRate` | 0.9999 | 0.014 | 0.82 | 94.0% |
| `off_ORPct` | 0.9997 | 0.029 | 1.32 | 88.5% |
| `off_TOPct` | 0.9993 | 0.019 | 1.30 | 91.2% |
| `Tempo` (raw) | 0.9997 | 0.037 | 0.56 | 78.4% |
| `FTPct` | 0.9995 | 0.017 | 2.37 | 97.3% |
| `FG3Pct` | 0.9995 | 0.022 | 1.55 | 91.8% |
| `OppFG3Rate` | 0.9997 | 0.024 | 1.01 | 89.3% |
| `def_FTRate` | 0.9998 | 0.020 | 1.41 | 93.2% |
| `OE` (raw) | 0.9994 | 0.274 | 2.45 | 12.1% |

Golden rows: Abilene Christian `FG3Rate` 44.014, `FTRate` 40.845, `ORPct` 29.532, `TOPct` 16.799, tempo 67.948 (snapshot 67.951). Air Force 41.477, 51.007, 35.654, 16.830, 76.253. All match the snapshot to the third decimal except tempo, which is within 0.003.

Consequences:

- The snapshot's raw rates are D1-only season sums with the standard possession formula. Nothing in them is proprietary.
- The as-of features in this report are what those KenPom columns would have shown on each game date, before shrinkage.
- The few large differences (a handful of teams, up to 2.4 points) are most likely the three games without a box score or a D1-classification difference. C25-03 asked for Spearman ≥ 0.97; Pearson is reported here and the gate is met by a wide margin.

### 2.4 Statistics

- Tercile and quintile cuts are made inside the sample being described. Archetype cut-offs in §9 are the tercile boundaries of the heavy-favourite sample, so they were chosen after looking.
- Log-scale (dispersion) slope per feature SD: `b = mean(x_std·(z² − 1))/2`, where `z` is the standardised residual; SE `√(2/n)/2` under normal tails.
- Month split: a one-parameter logistic `logit(π) = logit(p_market) + b·x_std`, fitted on November and scored on December and the reverse. The log-loss difference carries a date-clustered standard error.
- Games are treated as independent; FBQ-466 and CLA-044 §8 measured same-night correlation near zero [V].

---

## 3. Tempo and tempo mismatch

### 3.1 Heavy favourites [M]

Gap in pp against fair, by tercile of the as-of feature (low / mid / high):

| Feature | 4+ prior games (n = 405, 21 upsets) | 2+ prior games (n = 545, 33 upsets) |
|---|---|---|
| Expected pace | −0.2 / −0.3 / +2.9 | +0.2 / −1.2 / +0.2 |
| Absolute tempo mismatch | +0.3 / +3.2 / −1.2 | −1.2 / +0.5 / −0.1 |
| Favourite tempo minus underdog tempo | +0.4 / −0.3 / +2.2 | −1.1 / −1.2 / +1.4 |

No cell reaches |z| = 1.6. At fixed cut-offs: slow games (pace ≤ 68.7) 177 games, 10 upsets; fast games (≥ 70.85) 182 games, 10 upsets; tempo clash (mismatch ≥ 2.17 possessions) 183 games, 11 upsets. All three sit within 0.1 pp of fair.

### 3.2 All favourites: a weak lead in the other direction [M]

Across every favourite with a moneyline and 2+ prior games (n = 1,674), the logistic slope on expected pace is **+0.10 ± 0.05 per SD**: at a given price, favourites did slightly better in faster games. November +0.08 ± 0.08, December +0.14 ± 0.09. In the 65–85% band (4+ prior games, n = 433) the slow tercile won 66.7% against 74.0% fair (n = 144, z = −2.0) and the fast tercile 76.6% against 73.9%.

CLA-051 §7.1 showed that at a fixed point spread a faster game should carry more upset risk [V]. That is arithmetic about a spread. The moneyline is a direct price for the win and already holds the book's view of variance; against it, the data give no support for a fast-game haircut and point mildly the other way. Rule U4 of CLA-051 should not be applied to a moneyline-priced leg.

### 3.3 Totals: tempo is priced; mismatch is a weak over lead [M]

Games with both teams at 4+ prior games (n = 1,424):

| Cut | n | Mean total residual | SD | Over |
|---|---:|---:|---:|---:|
| Expected pace, low / mid / high tercile | 474 / 474 / 476 | +0.39 / +0.63 / −0.04 | 16.84 / 16.70 / 16.73 | 50.0 / 49.6 / 52.5% |
| Tempo mismatch ≥ 2.27 possessions | 476 | **+1.93 ± 0.73** | 15.98 | 53.4% |
| … November / December | 141 / 335 | +3.00 ± 1.47 / +1.48 ± 0.84 | | 56.7 / 51.9% |
| … favourite faster / favourite slower | 264 / 212 | +2.13 ± 0.99 / +1.69 ± 1.09 | | |
| Mismatch below 2.27 | 948 | −0.48 ± 0.55 | 17.07 | 49.4% |
| Both teams fast (tempo ≥ 70.5) | 131 | −1.10 ± 1.56 | 17.86 | 50.4% |
| Both teams slow (tempo ≤ 68.3) | 102 | −2.24 ± 1.80 | 18.21 | 42.2% |

The mismatch cell has the same sign in both months and both directions, but by quintile the residual runs +0.76, −0.78, −1.02, +1.35, +1.34: there is no dose response. This is CLA-044's H3, still a lead with a prior near 20%.

### 3.4 Dispersion: CLA-025's model against data [M]

CLA-025 §3 predicted, by hand, how each factor scales game SD. Measured log-scale slopes per feature SD on the same 1,424 games (SE 0.019 each):

| Factor | CLA-025 prediction (margin / total) [V] | Margin, measured | Total, measured |
|---|---|---:|---:|
| Expected pace (log) | +0.027 / +0.027 | +0.034 | +0.006 |
| 3PA-rate pairing | +0.013 / +0.008 | +0.024 | +0.029 |
| FT-rate pairing | −0.007 / −0.004 | −0.015 | −0.017 |
| Closing total (log) | not predicted | +0.030 | +0.004 |
| Closing spread | not predicted | +0.024 | −0.018 |
| Tempo mismatch | not predicted | +0.041 | −0.025 |

Residual SD by tercile (low / mid / high):

| Sorted by | Margin SD | Total SD |
|---|---|---|
| Expected pace | 11.47 / 11.55 / 12.23 | 16.84 / 16.70 / 16.73 |
| 3PA-rate pairing | 11.49 / 11.61 / 12.15 | 16.02 / 17.31 / 16.90 |
| FT-rate pairing | 11.73 / 12.20 / 11.33 | 17.14 / 16.76 / 16.35 |

Readings:

- **All six predicted signs appear.** No single slope reaches 2 SE, so the sizes are not established; 1,424 games cannot resolve effects of 1–3% of SD, as CLA-025 §3.6 said.
- **Pace scales the margin, not the total.** SD of log expected pace is 0.039, so the margin exponent is 0.034/0.039 = 0.87 ± 0.49 against the √N value of 0.5; the total exponent is 0.15 ± 0.49 [C]. CLA-025 H1 gave 85% to the total and 60% to the margin; like CLA-044, this sample has it the other way round.
- **The three-point mechanism is visible at its source.** SD of three-point make surprise (§4.1) rises 9.68, 9.92, 11.09 across 3PA terciles, +14.6%, where binomial scaling on attempts (43.1 to 52.8 per game) predicts +10.7% [M][C]. The pass-through to margin SD is +5.9% (11.48 to 12.16), 1.3 SE.
- **Level constants hold.** Var(margin) 137.8 and Var(total) 280.7 give a per-team residual variance of 104.6 and a cross-team correlation of 0.34. With 69.05 possessions and CLA-025's `v_p` = 1.274: `κ_M` = 0.78 and `π_T` = 0.63, against 0.77 and 0.61 [C].
- **Overtime is a bigger share of total variance than CLA-025 assumed.** Non-overtime games have total-residual SD 15.85 against 16.75 overall, so overtime carries 29.5 points², 10.5% of the variance; CLA-025 used about 18 [M][C].

---

## 4. Three-point variance

### 4.1 Where the residual comes from [M]

"Three-point make surprise" for a team is `3·(3PM − 3PA·p3)` with `p3` its as-of shrunk percentage; the game value is favourite minus underdog. Across 2,230 games with box scores:

| Component | SD | Correlation with margin residual | Share of variance (r²) |
|---|---:|---:|---:|
| Three-point make surprise, favourite − underdog | 10.37 | 0.604 | 36% |
| Two-point points, favourite − underdog | 13.39 | 0.353 | 12% |
| Turnovers, underdog − favourite | | 0.246 | 6% |
| Free throws made, favourite − underdog | 7.83 | 0.140 | 2% |
| Offensive rebounds, favourite − underdog | | −0.047 | 0% |

| Component | SD | Correlation with total residual | Share (r²) |
|---|---:|---:|---:|
| Three-point make surprise, both teams summed | 10.15 | 0.542 | 29% |
| Pace surprise (realised − expected possessions) | 4.69 | 0.358 | 13% |
| Free-throw attempts, both teams (mean 41.5) | 12.85 | 0.336 | 11% |

The shares overlap and do not add. Tail of the margin component: the favourite-minus-underdog surprise was −10 points or worse in 12.3% of games, −15 or worse in 4.5% and −20 or worse in 1.5%.

### 4.2 Anatomy of a heavy-favourite upset [M]

| Per game | Upsets (40) | Wins (712) | Wins by 5 or fewer (45) |
|---|---:|---:|---:|
| Mean closing spread | 13.9 | 19.8 | 16.5 |
| Favourite 3P% / underdog 3P% | 26.8 / 38.0 | 36.7 / 29.8 | 32.0 / 35.9 |
| 3PA, favourite / underdog | 25.9 / 22.8 | 24.8 / 23.7 | 22.8 / 23.0 |
| Three-point make surprise (points) | −8.5 | +4.8 | −2.9 |
| Games at −9 or worse / −15 or worse | 50% / 17.5% | 6.7% / 0.7% | 15.6% / 2.2% |
| Favourite 2P% / underdog 2P% | 52.7 / 50.4 | 58.2 / 45.4 | 53.0 / 49.2 |
| FTA, favourite / underdog | 20.1 / 21.8 | 23.8 / 17.3 | 27.2 / 19.8 |
| FT%, favourite / underdog | 67.5 / 73.4 | 73.2 / 68.6 | 71.1 / 74.1 |
| Turnovers, favourite / underdog | 12.5 / 11.9 | 10.8 / 14.1 | 11.5 / 11.9 |
| Offensive rebounds, favourite / underdog | 12.3 / 10.3 | 12.3 / 10.4 | 12.6 / 10.7 |
| Realised pace against expected | 67.8 / 69.5 | 69.7 / 69.9 | 69.2 / 70.3 |
| Overtime | 10% | 1.3% | 11.1% |
| Total residual | −1.8 | −0.3 | +4.9 |

- **The swing is make rate, not shot selection.** Underdogs took slightly fewer threes in upsets. Relative to a normal win the three-point line moves 13.3 points.
- **The favourite's whistle and turnover edges vanish.** A +6.5 free-throw-attempt edge becomes −1.6; a +3.3 turnover edge becomes −0.6.
- **Offensive rebounding does not move.** It is a mean factor that the spread already holds, as CLA-025 §3.3 said.
- **Upsets are played slower than expected** (1.8 possessions under), which shrinks the favourite's per-possession edge. Expected pace does not predict them (§3.1).
- **Narrow escapes run over the total** (+4.9) because the trailing underdog fouls; §5 measures that.

### 4.3 Pregame three-point features [M]

| Heavy-favourite cell (2+ prior games) | n | Upsets | Hit | Fair | Gap |
|---|---:|---:|---:|---:|---:|
| Underdog 3PA rate ≥ 42.1% | 188 | 10 | 94.7% | 94.1% | +0.6 |
| Favourite 3PA rate ≥ 42.7% | 183 | 11 | 94.0% | 94.2% | −0.2 |
| Both | 60 | 3 | 95.0% | 93.5% | +1.5 |

By tercile the underdog's 3PA rate gives gaps of +0.6, −0.2, +1.9 (4+ prior games) and +0.1, −1.5, +0.5 (2+). The combined rate for the underdog's offence against the favourite's defence gives +0.5, +0.8, +1.0. The favourite's 3P% and the underdog's 3P% show nothing monotone.

Three-reliant favourites do have wider margins: residual SD 10.84, 11.35, 12.84 across terciles of the favourite's 3PA rate (n = 135 each). A wider margin at 94% is worth under 1 pp of upset risk (CLA-025 §3.5) [V], which 135 games cannot show. It matters for alt-spread rungs, not for the moneyline.

CLA-051's look-ahead lead on favourite 3PA rate (−2.1 pp in the top tercile) does not replicate as-of.

---

## 5. Foul rates and free-throw endgames

### 5.1 The last two minutes [M]

2,225 lined games with play-by-play marks. "Excess" is points after the 2:00 mark of regulation minus that game's average per two minutes.

| Lead at 2:00 | Games | Points after 2:00 | Excess | Points in last 1:00 | FTA after 2:00 | Overtime | Total residual |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0–2 | 298 | 9.60 | +2.4 | 6.14 | 5.5 | 22% | +1.23 |
| 3–5 | 315 | 10.91 | +3.6 | 7.21 | 6.8 | 14% | +0.74 |
| 6–9 | 367 | 12.49 | **+5.1** | 8.22 | 8.3 | 2% | +0.37 |
| 10–14 | 316 | 11.21 | +3.7 | 6.40 | 5.9 | 1% | +0.63 |
| 15–19 | 274 | 8.30 | +1.0 | 4.15 | 3.2 | 0% | −1.77 |
| 20+ | 655 | 7.59 | +0.1 | 3.68 | 2.7 | 0% | −0.72 |

The scoring peak is at a 6–9 point lead: the trailing team is far enough behind to foul on every possession and close enough to keep doing it. A 6–9 game puts 19% of its free throws into the final 5% of the clock. One-possession games score less late because possessions are played out. The same shape holds from the 4:00 mark (points after 4:00: 17.3, 18.1, 19.6, 18.5, 16.6, 15.2).

Checks on the extract: play-by-play free-throw attempts equal the box score on non-overtime games (40.97 per game both ways), final scores match on all games, and the make rate after 2:00 is 73.0%.

### 5.2 What the spread says about the endgame [M]

| Closing spread | Games | Within 5 at 2:00 | Points after 2:00 | FTA after 2:00 | Overtime | Total residual | Over |
|---|---:|---:|---:|---:|---:|---:|---:|
| Under 3.5 | 440 | 45% | 10.88 | 6.3 | 10% | +0.81 | 51% |
| 3.5–6.5 | 550 | 39% | 10.32 | 5.9 | 8% | +0.64 | 53% |
| 7–11.5 | 397 | 32% | 10.16 | 5.6 | 5% | −0.92 | 49% |
| 12–17.5 | 269 | 18% | 9.57 | 4.9 | 3% | +0.70 | 48% |
| 18–24.5 | 232 | 6% | 8.44 | 3.4 | 1% | +0.51 | 48% |
| 25+ | 337 | 2% | 7.84 | 2.9 | 0% | −2.00 | 44% |

A pick'em game carries about 3.0 more late points than a 25+ game, plus an overtime allowance of 10% × 20.8 = 2.1 points: roughly five points of structure that the closing total has to hold [C]. The residuals are flat through 24.5. At 25+ the total ran 2.00 ± 0.86 under (z = −2.3), the same lean CLA-044 reported for 20+ spreads; this is the same sample, so it is not a second confirmation.

Overtime: 118 of 2,233 games. Those games finished +19.7 against the total (SD 20.1); the rest −1.07 (SD 15.85).

### 5.3 Does free-throw shooting decide close games? [M]

661 games had a lead of 1–6 with 2:00 left. The leader won 79.6% and took 4.3 free throws in the window against 2.3 for the trailer.

| Leader | Games | Leader won |
|---|---:|---:|
| As-of FT% 64.9–70.8% | 330 | 79.4% |
| As-of FT% 70.8–76.8% | 331 | 79.8% |
| Leader was the favourite | 351 | 82.3% |
| Leader was the underdog | 310 | 76.5% |

A six-point range of season FT% is worth about a quarter of a point on four attempts, which cannot move a 3.3-point lead much [C]. Team free-throw percentage is not a late-game safety filter.

### 5.4 Pregame foul and free-throw features [M]

- **Totals mean:** slope of the total residual per feature SD (SE 0.44 points): FT-rate pairing +0.24, foul-rate pairing +0.14, FT% pairing −0.16. Nothing.
- **Totals dispersion:** SD falls 17.14, 16.76, 16.35 across FT-rate terciles. The direction is CLA-025's "free throws lower variance"; the size is 1 SE. CLA-069 reports the matching sign on team-total floors (+0.9 pp per SD of free-throw matchup, z = 2.3) on the same games [V].
- **Heavy favourites, foul rate and underdog FT rate:** gaps of +1.9, −0.2, +0.7 and +1.3, −1.5, +2.5 across terciles. Nothing.
- **Heavy favourites, favourite's own FT rate:** +2.1, −4.8 (z = −2.5), +5.0 (z = +2.6). Not monotone; noise.
- **Heavy favourites, favourite FT%:** see §7.3. It is the steadier of the two leads, with no mechanism behind it after §5.3.
- **Turnover pairing and totals:** low-turnover pairings ran +1.58 ± 0.76 over (n = 481; November +2.64, December +1.17), but the quintiles run +1.39, +1.36, −0.56, +1.25, −1.80. A lead only.

---

## 6. Home court

### 6.1 The close prices it [M]

Regression of the realised home margin on the margin the closing spread implies:

| Site | n | Intercept | Slope |
|---|---:|---:|---:|
| Home floors | 1,866 | −0.45 ± 0.38 | 1.033 ± 0.022 |
| Neutral floors (listed home team) | 363 | −0.46 ± 0.61 | 0.907 ± 0.078 |

Favourites against the spread: 48.0% covers at home (n = 1,537), 48.8% on the road (332), 44.0% on neutral floors (364; November 42.3% of 272). The size of home court cannot be read without ratings; CLA-051's in-sample 4.3 points is inflated [V].

### 6.2 The whistle [M]

Home-minus-away box differences regressed on the expected margin. The intercept is the difference at an even line; the slope is per point of expected margin.

| Difference | Home floors, intercept | Neutral floors, intercept | Slope (home floors) |
|---|---:|---:|---:|
| Free-throw attempts | +1.13 ± 0.29 | +1.39 ± 0.48 | +0.228 |
| Free throws made | +0.88 ± 0.24 | +1.13 ± 0.39 | +0.197 |
| Personal fouls | −0.86 ± 0.15 | −0.70 ± 0.25 | −0.095 |
| Turnovers | −0.36 ± 0.16 | +0.08 ± 0.29 | −0.142 |
| Three-pointers made | −0.15 ± 0.14 | −0.31 ± 0.23 | +0.102 |
| 3P% | −0.1 pp ± 0.5 | −0.4 pp ± 0.8 | +0.3 pp |

- At an even line the home team gets about one extra free-throw attempt and commits about one fewer foul. That is roughly 0.9 points, and it is inside the spread (§6.1).
- The same intercept appears for the listed home team on neutral floors, so it cannot be put down to the crowd. The listed home team at a neutral site is not random (often the nominal host or the nearer school) [U].
- Quality drives the whistle far more than site: a 20-point favourite draws about 4.6 more attempts from the slope alone [C]. That edge disappearing is one signature of an upset (§4.2).

### 6.3 Site and upset risk [M]

| Favourite | Fair p ≥ 0.85 | Fair 0.70–0.85 | Fair below 0.70 |
|---|---|---|---|
| Home | 701 games, 35 upsets: 95.0% against 94.9% | 290: 74.1% against 77.4% (z = −1.4) | 380: 54.5% against 59.8% (z = −2.1) |
| Neutral | 37, 3 upsets: 91.9% against 92.2% | 89: 77.5% against 76.6% | 236: 53.4% against 59.3% (z = −1.9) |
| Road | 15, 2 upsets: 86.7% against 89.3% | 65: 73.8% against 76.2% | 252: 55.2% against 57.9% |

Heavy favourites are 93% home teams. Road and neutral heavy favourites are priced about right but there are 52 of them, so they cannot be certified. Road favourites at 90%+ went 3 of 5. The shortfall among favourites below 70% (CLA-044 §3.4) appears at every site. Conference games: 24 heavy favourites, 3 upsets.

---

## 7. Efficiency gaps, turnovers and the two leads

### 7.1 The spread is the efficiency gap [M][C]

A closing spread is the efficiency gap per possession times expected possessions, plus site. At 69.5 possessions a home spread of 18 is a gap of about 21 points per 100 after 3.5 points of home court.

| Closing spread, favourite | Games | Favourite won | Fair (where a moneyline exists) |
|---|---:|---:|---:|
| Under 7, any site | 995 | 56.9% | |
| 7–11.5, home | 285 | 76.5% | 80.9% (z ≈ −1.9) |
| 12–17.5, home | 245 | 90.2% | 91.9% |
| 18+, home | 556 | 99.5% (3 losses; Wilson 98.4–99.8) | 98.1% on the 391 with a moneyline |

### 7.2 As-of raw efficiency margin [M]

The favourite's own raw margin per 100 possessions (not opponent-adjusted), heavy favourites with 2+ prior games: tercile gaps −1.9, −1.8, +2.8; quintile gaps +0.4, −4.6, −2.2, +2.0, +3.0. Favourites at +10.6 or better went 181 of 184 (98.4% against 95.5%). The logistic slope is +0.18 ± 0.16 per SD, and the cell overlaps the power-conference-at-home set. A raw margin adds nothing dependable to the price.

### 7.3 Turnover-prone favourites and favourite FT% [M]

"Turnover-prone" is an as-of turnover rate of 17.9% or more, the top tercile (the feature's SD among heavy favourites is 0.9 points). "Poor FT" is an as-of FT% of 70.8% or less, the bottom tercile.

| Heavy-favourite cell | n | Upsets | Hit | Fair | Gap | z |
|---|---:|---:|---:|---:|---:|---:|
| Turnover-prone, 2+ prior games | 183 | 20 | 89.1% | 93.1% | −4.0 | −2.2 |
| … both teams 4+ prior games | 126 | 10 | 92.1% | 93.0% | −1.0 | −0.4 |
| … a team with only 2–3 prior games | 57 | 10 | 82.5% | 93.3% | −10.8 | −3.3 |
| … November / December | 105 / 78 | 13 / 7 | 87.6 / 91.0% | 93.3 / 92.8% | −5.7 / −1.8 | |
| … fair 85–90% / 90–94% / 94%+ | 56 / 50 / 77 | 12 / 6 / 2 | 78.6 / 88.0 / 97.4% | 87.9 / 92.2 / 97.5% | −9.4 / −4.2 / −0.1 | −2.2 / −1.1 / −0.1 |
| Not turnover-prone, 2+ prior games | 362 | 13 | 96.4% | 94.8% | +1.6 | |
| Poor FT, 2+ prior games | 176 | 16 | 90.9% | 93.7% | −2.8 | |
| … both teams 4+ prior games | 112 | 9 | 92.0% | 93.2% | −1.2 | −0.5 |
| Turnover-prone and poor FT | 72 | 12 | 83.3% | 92.6% | −9.2 | −3.0 |
| Neither | 258 | 9 | 96.5% | 94.9% | +1.6 | |

Quintile gaps on turnover rate: +1.5, −0.4, +3.6, −0.9, −5.2. On FT%: −3.5, −0.7, −1.6, +0.8, +3.6.

For the turnover lead:

- **For:** the sign matches CLA-051's look-ahead version (−1.5 pp). Against the spread, each SD of the favourite's turnover rate cost 0.76 ± 0.31 points across all 1,424 games with 4+ prior games, with the same size in November (−0.62) and December (−0.76). Turnover-prone heavy favourites have a wider margin SD (13.24 against 11.36), so a 15-point alt-spread cushion survived 86.3% against 93.6%.
- **Against:** the upset gap is almost entirely the 57 early-season games in which the rate rests on 2–3 games. The top quintile carries the whole effect. The underdog's forced-turnover rate has an equally large slope in the "wrong" direction (+0.71 ± 0.31), which shows what chance produces among the ten or so margin slopes tried. The month split below fails.

### 7.4 Month split of every lead [M]

Logistic slope per feature SD on top of the market price. "Out of sample" is the change in log-likelihood per game when the other month's coefficient is applied; positive beats the market. Standard errors are date-clustered.

| Feature (sample) | November slope | December slope | Pooled | Nov → Dec | Dec → Nov |
|---|---:|---:|---:|---:|---:|
| Favourite turnover rate (heavy, 545) | −0.68 ± 0.22 | −0.10 ± 0.24 | −0.34 ± 0.15 | −0.0150 ± 0.0155 | +0.0039 ± 0.0021 |
| Favourite FT% (heavy) | +0.32 ± 0.24 | +0.39 ± 0.22 | +0.35 ± 0.15 | +0.0060 ± 0.0054 | +0.0036 ± 0.0055 |
| Favourite raw efficiency margin (heavy) | +0.28 ± 0.24 | +0.10 ± 0.22 | +0.18 ± 0.16 | −0.0005 ± 0.0043 | +0.0016 ± 0.0015 |
| Underdog 3PA rate (heavy) | −0.07 ± 0.27 | +0.05 ± 0.25 | −0.01 ± 0.16 | −0.0004 ± 0.0014 | −0.0003 ± 0.0004 |
| Expected pace (heavy) | +0.14 ± 0.30 | +0.19 ± 0.26 | +0.10 ± 0.16 | +0.0003 ± 0.0022 | −0.0006 ± 0.0023 |
| Expected pace (all favourites, 1,674) | +0.08 ± 0.08 | +0.14 ± 0.09 | +0.10 ± 0.05 | +0.0015 ± 0.0010 | −0.0012 ± 0.0019 |
| Favourite turnover rate (all favourites) | −0.10 ± 0.08 | −0.07 ± 0.08 | −0.07 ± 0.05 | −0.0001 ± 0.0014 | +0.0014 ± 0.0009 |
| Favourite FT% (all favourites) | +0.02 ± 0.09 | +0.01 ± 0.09 | 0.00 ± 0.05 | −0.0001 ± 0.0003 | +0.0001 ± 0.0001 |

- No feature beats the market out of sample by 2 SE in either direction.
- The turnover slope is a November result. Applying the November cut-off (18.1%) to December heavy favourites: 62 games, 6 upsets, 90.3% against 92.7% fair; the other 224 went 95.5% against 94.1%. The sign holds; the gap (−2.4 pp) is less than half of November's (−5.7 pp).
- Favourite FT% is stable across months for heavy favourites and absent for all favourites. With no late-game mechanism (§5.3) it is most likely a proxy for roster quality, or chance.

---

## 8. How heavy-favourite games unfold [M]

751 heavy favourites with play-by-play marks. Each cell is games, then the favourite's win rate.

| Favourite's lead | At half-time | With 10:00 left | With 4:00 left |
|---|---|---|---|
| −6 or worse | 35, **48.6%** | 26, 42.3% | 13, 7.7% |
| −5 to −1 | 51, 84.3% | 33, 63.6% | 32, 46.9% |
| 0 to +5 | 139, 92.8% | 87, 89.7% | 60, 81.7% |
| +6 to +10 | 142, 98.6% | 106, 96.2% | 94, 100% |
| +11 to +15 | 140, 98.6% | 144, 100% | 123, 100% |
| +16 or more | 244, 100% | 355, 100% | 429, 100% |

- **Upsets start early.** In the 40 upsets the favourite trailed at the half in 65%, with 10:00 left in 67.5% and with 4:00 left in 72.5%; its mean half-time margin was −4.0. Its largest lead reached 10 in only 17.5% of them.
- **Wins are rarely in doubt.** In the 711 wins the favourite trailed at the half in 8.4% and with 4:00 left in 2.3%. The underdog led by 5 or more at some point in 26.7% and by 10 or more in 7.2%.
- **A 6+ lead with 4:00 left was 646 for 646.** A half-time deficit of 6 or more was 17 for 35 (Wilson 33–64%) [C], from a pregame fair price of 92%.

All lined games, win rate of whichever team leads:

| Lead | Half-time | 10:00 left | 4:00 left | 2:00 left | 1:00 left |
|---|---:|---:|---:|---:|---:|
| 1–3 | 58.1% | 65.2% | 67.1% | 68.5% | 77.5% |
| 4–6 | 67.7% | 74.7% | 80.5% | 92.5% | 95.7% |
| 7–9 | 82.7% | 80.1% | 98.5% | 98.9% | 99.6% |
| 10–14 | 90.8% | 95.8% | 98.6% | 99.7% | 100% |
| 15+ | 99.3% | 99.7% | 99.8% | 99.8% | 99.8% |

Cells hold 240–945 games. These are unconditional on the pregame price; the favourite holds a 1–6 lead at 2:00 more often than the underdog does (82.3% against 76.5%).

---

## 9. Matchup archetypes

### 9.1 Favourite archetypes [M]

Heavy favourites unless a spread is named. Wilson 95% intervals. "Fair" is the mean power-de-vigged probability.

**Market archetypes (all 753 heavy favourites, or all lined games for spread rows):**

| # | Archetype | n | Upsets | Hit | Wilson 95% | Fair | Reading |
|---|---|---:|---:|---:|---|---:|---|
| A1 | **Blowout line:** home favourite, spread 18+ | 556 | 3 | 99.5% | 98.4–99.8 | 98.1% (391 with a moneyline) | Safest set; many have no moneyline posted |
| A2 | **Clean market:** home, fair p ≥ 0.90, low-major underdog, non-conference | 543 | 11 | 98.0% | 96.4–98.9 | 96.5% | +1.5 pp (z ≈ +1.9); chosen after looking |
| A3 | Power-conference home favourite, low-major underdog, p ≥ 0.90 | 322 | 3 | 99.1% | 97.3–99.7 | 97.5% | CLA-044's set S-A, reproduced |
| A4 | Mid-major home favourite, low-major underdog | 216 | 13 | 94.0% | 90.0–96.4 | 93.7% | Fair |
| A5 | Low-major home favourite, low-major underdog | 96 | 10 | 89.6% | 81.9–94.2 | 91.2% | Fair; not a safe leg |
| A6 | Thin price: fair 85–90% | 149 | 22 | 85.2% | 78.7–90.0 | 87.6% | Weakest band (CLA-044, CLA-051) |
| A7 | Home favourite, spread 12–17.5 | 245 | 24 | 90.2% | 85.8–93.3 | 91.9% | One upset in ten |
| A8 | Home favourite, spread 7–11.5 | 285 | 67 | 76.5% | 71.2–81.0 | 80.9% | Not a leg |
| A9 | Road heavy favourite | 15 | 2 | 86.7% | 62.1–96.3 | 89.3% | Too few |
| A10 | Neutral-site heavy favourite | 37 | 3 | 91.9% | 78.7–97.2 | 92.2% | Too few |
| A11 | Peer underdog (mid- or high-major conference) | 79 | 7 | 91.1% | 82.8–95.6 | 91.6% | Fair on this definition (see below) |
| A12 | Conference game | 24 | 3 | 87.5% | 69.0–95.7 | 89.4% | Too few |
| A13 | Heavy favourite outside A2 | 210 | 29 | 86.2% | 80.9–90.2 | 89.7% | −3.5 pp (z ≈ −1.7) |

**Style archetypes (545 heavy favourites with 2+ prior games; base 93.9% against 94.2%):**

| # | Archetype | n | Upsets | Hit | Wilson 95% | Fair | Reading |
|---|---|---:|---:|---:|---|---:|---|
| S1 | Turnover-prone favourite (as-of TO rate ≥ 17.9%) | 183 | 20 | 89.1% | 83.7–92.8 | 93.1% | Lead; early-season only (§7.3) |
| S2 | Poor-FT favourite (as-of FT% ≤ 70.8%) | 176 | 16 | 90.9% | 85.7–94.3 | 93.7% | Lead; no mechanism (§5.3) |
| S3 | S1 and S2 together | 72 | 12 | 83.3% | 73.1–90.2 | 92.6% | Post-hoc intersection |
| S4 | Neither S1 nor S2 | 258 | 9 | 96.5% | 93.5–98.2 | 94.9% | |
| S5 | Three-heavy underdog (3PA rate ≥ 42.1%) | 188 | 10 | 94.7% | 90.5–97.1 | 94.1% | **No effect** |
| S6 | Three-reliant favourite (3PA rate ≥ 42.7%) | 183 | 11 | 94.0% | 89.6–96.6 | 94.2% | No effect on wins; wider margins |
| S7 | Slow game (expected pace ≤ 68.7) | 177 | 10 | 94.4% | 89.9–96.9 | 94.4% | **No effect** |
| S8 | Fast game (expected pace ≥ 70.85) | 182 | 10 | 94.5% | 90.2–97.0 | 94.4% | **No effect** |
| S9 | Tempo clash (mismatch ≥ 2.17 possessions) | 183 | 11 | 94.0% | 89.6–96.6 | 94.1% | **No effect** |
| S10 | Strong as-of raw margin (≥ +10.6 per 100) | 184 | 3 | 98.4% | 95.3–99.4 | 95.5% | Overlaps A3 |
| S11 | Weak as-of raw margin (≤ +4.4 per 100) | 181 | 18 | 90.1% | 84.8–93.6 | 92.0% | |

Two cross-checks:

- **Style adds nothing inside the clean market set.** A2 with 2+ prior games is 374 games, 9 upsets (97.6% against 96.3%). Passing both style flags: 188 games, 4 upsets (97.9%). Failing either: 186 games, 5 upsets (97.3%).
- **A11 against CLA-044's R4.** CLA-044 defined heavy favourites by proportional de-vig (691 games) and found 6 losses in 59 against tier-M or tier-P underdogs, 89.8% against 93.5% [V]. On the power-de-vig definition used here the cell is 79 games with 7 losses, 91.1% against 91.6%. The 20 added games lost once. The veto does not survive the wider definition.

### 9.2 Total archetypes [M]

Residual is points minus the closing total. Cushion columns are survival rates of an over placed that many points below the close and an under that many points above it. All 2,233 lined games unless "4+" (both teams with 4+ prior games, n = 1,424).

| # | Archetype | n | Mean residual ± SE | SD | Over | Over −20 / −25 / −30 | Under +20 / +25 / +30 | OT |
|---|---|---:|---:|---:|---:|---|---|---:|
| T0 | All games | 2,233 | +0.03 ± 0.35 | 16.75 | 49.6% | 88.8 / 93.8 / 96.8 | 89.0 / 93.5 / 96.0 | 5.3% |
| T1 | Spread under 7 | 995 | +0.76 | 17.1 | 52% | 89.9 / 94.2 / 96.7 | 87.9 / 92.7 / 95.7 | 8.5% |
| T2 | Spread 7–11.5 | 398 | −0.90 ± 0.89 | 17.72 | 49.0% | 83.7 / 91.0 / 96.5 | 88.7 / 92.7 / 95.0 | 5.3% |
| T3 | Spread 12–17.5 | 270 | +0.79 ± 0.98 | 16.13 | 48.5% | 90.0 / **95.9 / 98.5** | 88.5 / 93.7 / 96.3 | 3.0% |
| T4 | Spread 18+ | 570 | −0.95 | 15.8 | 46% | 90.0 / 94.0 / 96.5 | 91.2 / **95.3 / 97.0** | 0.7% |
| T5 | Spread 25+ | 337 | −2.00 ± 0.86 | 15.78 | 44.2% | 88.4 / 92.9 / 95.0 | 92.3 / **96.4 / 97.9** | 0.3% |
| T6 | Closing total under 138 | 286 | +1.60 ± 1.01 | 17.05 | 52.8% | 89.2 / 95.1 / 97.9 | 87.4 / 91.6 / 94.1 | 7.7% |
| T7 | Closing total 154+ | 651 | −0.58 ± 0.66 | 16.90 | 47.9% | 87.9 / 93.1 / 95.5 | 89.4 / 93.4 / 96.2 | 3.2% |
| T8 | Tempo clash (4+) | 476 | +1.93 ± 0.73 | 15.98 | 53.4% | 92.2 / 95.8 / 97.9 | 87.2 / 92.9 / 95.8 | 5.0% |
| T9 | Both teams fast (4+) | 131 | −1.10 ± 1.56 | 17.86 | 50.4% | 85.5 / 91.6 / — | 90.1 / 92.4 / — | |
| T10 | Both teams slow (4+) | 102 | −2.24 ± 1.80 | 18.21 | 42.2% | 83.3 / 88.2 / — | 90.2 / 94.1 / — | |
| T11 | Low-turnover pairing (4+) | 481 | +1.58 ± 0.76 | 16.74 | 53.8% | 91.3 / 95.0 / — | 89.2 / 92.9 / — | |
| T12 | Clash and low-turnover (4+) | 169 | +3.77 ± 1.17 | 15.19 | 58.0% | 94.7 / 97.6 / — | 87.6 / 91.7 / — | |
| T13 | High / low 3PA pairing (4+) | 473 / 475 | +0.93 / −0.25 | 16.91 / 16.01 | 51.4 / 50.3% | 89.6 / 94.5 and 89.7 / 94.7 | 88.2 / 92.2 and 90.7 / 94.1 | |
| T14 | Neutral site | 364 | +1.26 ± 0.88 | 16.85 | 54.4% | 89.6 / 92.9 / 96.7 | 86.5 / 91.8 / 95.6 | 6.9% |
| T15 | Went to overtime (known only afterwards) | 118 | +19.72 ± 1.85 | 20.06 | 88.1% | 97.5 / 99.2 / — | **52.5 / 63.6** / — | 100% |
| T16 | No overtime | 2,115 | −1.07 ± 0.34 | 15.85 | 47.5% | 88.4 / 93.5 / — | 91.0 / 95.1 / — | 0% |

The mean, SD and over rate of T1 and T4 are pooled by hand from their two component spread bands (T1: +0.85 ± 0.84 at 3 or less, +0.69 ± 0.70 at 3.5–6.5; T4: +0.56 ± 1.03 at 18–24.5, −2.00 ± 0.86 at 25+) [C]. T12 is a post-hoc intersection of two weak leads.

Readings:

- **Spread sorts under-leg safety, through overtime.** Under +25 survives 92.7% below a 7-point spread and 96.4% at 25+.
- **No pregame style feature makes a total leg safe.** The best style cell (T8) moves cushion survival by 2–3 pp, the same size as its sampling error.
- **Low totals are bad for unders** (T6): +30 survives 94.1%, the worst cell with full data.
- **"Both fast" is not an over.** T9 ran 1.1 under, and its margin-residual SD (13.01) is the widest of any cell in this report.

---

## 10. Filters for safe NCAAB legs

Everything ships as shadow, veto or haircut only. Nothing raises a probability above the power-de-vigged close (CLA-044 R1) [V].

### 10.1 Moneyline legs

| # | Rule | Evidence | Status |
|---|---|---|---|
| F1 | Admit a favourite moneyline only in **A1** (home, spread 18+) or **A2** (home, fair p ≥ 0.90, low-major underdog, non-conference) | 99.5% and 98.0% in-sample; everything else among heavy favourites 86.2% against 89.7% | Shadow set; forward test H6 |
| F2 | Book the leg at its power-de-vigged close. No style boost, including for A3 or S10 | §7.2, §9.1 | Adopt |
| F3 | **Drop** the three-heavy-underdog, slow-pace and tempo-clash vetoes from any builder | S5, S7, S8, S9: all within 0.6 pp of fair | Adopt |
| F4 | Downgrade CLA-044 R4 (peer-underdog veto) to a logged flag | A11: 91.1% against 91.6% | Log only |
| F5 | Do not apply CLA-051 U4 (pace haircut) to a leg priced off the moneyline | §3.2 | Adopt |
| F6 | Log, do not act on: favourite as-of turnover rate, favourite as-of FT%, fewer prior games of the two teams, expected pace | §7.3, §7.4 | Shadow log for H1–H3 |

### 10.2 Alt-spread legs on favourites [M]

| Set | n | Wins | Covers spread − 10 | − 15 | − 20 |
|---|---:|---:|---:|---:|---:|
| A2 (clean market) | 543 | 98.0% | 84.0% | 93.0% | 97.2% |
| A1 (home, spread 18+) | 556 | 99.5% | 80.2% | 91.5% | 96.2% |
| All heavy favourites | 753 | 94.7% | 83.3% | 91.8% | |
| Turnover-prone heavy favourites | 183 | 89.1% | 79.8% | 86.3% | |
| Other heavy favourites (2+ prior games) | 362 | 96.4% | 84.5% | 93.6% | |

A1 by fixed winning margin: by 5 or more 97.7%, by 8 or more 95.1%, by 10 or more 91.5%, by 12 or more 89.4%. Home favourites at 12–17.5: by 3 or more 87.8%, by 5 or more 84.1%.

| # | Rule | Status |
|---|---|---|
| F7 | A favourite alt-spread leg needs 20 points of cushion below the closing spread to reach 96–97%. Fifteen points is a 91–93% leg | Shadow |
| F8 | For A1 games a "wins by 8+" rung is a 95% leg; "wins by 10+" is not (91.5%) | Shadow |
| F9 | Scale margin SD with pace when pricing rungs: `σ·(n_hat/league)^0.5`. Measured exponent 0.87 ± 0.49; keep 0.5 until three seasons are fitted | Shadow (CLA-025 track A) |
| F10 | Flag turnover-prone and three-reliant favourites as wide-margin games for alt-spread rungs (SD 13.2 and 12.8 against about 11.4) | Log; haircut only after H1b |

### 10.3 Total legs

| # | Rule | Evidence | Status |
|---|---|---|---|
| F11 | **Unders:** spread 18+ and at least 25 points above the close | 95.3% at +25, 97.0% at +30 (n = 570); 96.4% and 97.9% at spread 25+ | Shadow set; forward test H7 |
| F12 | No under leg when the spread is under 7 or the closing total is under 138 | Overtime 8.5% and 7.7%; +30 survives 95.7% and 94.1% | Veto in shadow |
| F13 | **Overs:** spread 12–17.5 and at least 25 points below the close | 95.9% at −25, 98.5% at −30 (n = 270). Thin; the 7–11.5 band next to it is the worst over cell (83.7% at −20), so treat as unproven | Log; forward test |
| F14 | No over leg at spread 25+ | 44.2% over; −30 survives 95.0% | Veto in shadow |
| F15 | A 20-point cushion is an 89% leg on either side in every archetype. Do not book it above 0.89 | T0–T14 | Adopt |
| F16 | Keep total SD flat in pace and total (16.75; 15.85 excluding overtime). Add overtime as a separate mixture: probability 10%, 8%, 5%, 3%, 1%, 0% by the spread bands of §5.2, mean +20.8 | §3.4, §5.2 | Shadow |
| F17 | Same-game pairing: a favourite moneyline with an under is coherent at spread 18+; with an over it is negatively selected at 25+ | T5; CLA-044 §9.4 | Shadow |

### 10.4 Live decisions

| # | Rule | Evidence | Status |
|---|---|---|---|
| F18 | A heavy favourite trailing by 6+ at half-time is worth about 0.49, not its pregame 0.92. Use as a cash-out or hedge trigger in the paper simulator | 17 of 35 (Wilson 33–64%) | Paper only (CLA-064) |
| F19 | A heavy favourite leading by 6+ with 4:00 left needs no hedge | 646 of 646 | Paper only |
| F20 | A live over is helped most when the lead is 6–9 with 2:00 left (+5.1 points of excess); a live under is hurt most there and in tied games (overtime 22%) | §5.1 | Paper only |

### 10.5 Parlay arithmetic [C]

- Four A2 legs at the in-sample 98.0% carry 92.2% together; at their fair 96.5% they carry 86.7%. The honest figure to book is the second.
- One turnover-prone 85–90% favourite booked at 87.9% and landing at 78.6% cuts a ticket by 10.6% relative. That cell is 56 games; it is the reason to log F6, not a reason to trust the number.
- An under +20 leg in a spread-under-7 game survives 87.9%; the same cushion at spread 18+ survives 91.2%. Over six such legs that is 46% against 58%.

---

## 11. Hypotheses, tests and tickets

### 11.1 Hypotheses registered here [H]

All are to be tested on `closing_lines.parquet` and `team_box_*.parquet` for 2023-24 to 2025-26 (16,907 lined games) [V], with the as-of features of §2.2 and a pre-registration hash committed before the run.

| ID | Statement | Prior |
|---|---|---:|
| H1 | Heavy favourites in the top tercile of as-of turnover rate under-deliver by at least 2 pp | 20% |
| H1b | The favourite's as-of turnover rate has a slope of −0.3 points or worse per SD against the spread | 30% |
| H2 | The logistic slope on favourite FT% is above 0 among heavy favourites | 25% |
| H3 | The logistic slope on expected pace is above 0 across all favourites | 30% |
| H4 | The top tercile of tempo mismatch goes over by at least 1 point (CLA-044 H3) | 20% |
| H5 | Totals at spreads of 25+ finish at least 1 point under | 35% |
| H6 | A2 hits at or above its power-de-vigged probability on 300 forward legs | 60% |
| H7 | Under +25 at spread 18+ survives at least 94% on 300 forward legs | 65% |
| H8 | Margin residual scale rises with expected pace and with the 3PA pairing; total scale falls with the FT pairing | 60% / 55% / 45% |
| H9 | Heavy favourites trailing by 6+ at half-time win between 40% and 60% | 70% |

H5 and the 80–90% band weakness are already reported by CLA-044 on these same games. Agreement between the reports is not replication.

Power [C]: three seasons hold about 5,300 heavy favourites, which detects a 1.5 pp tercile shift at 80% power (CLA-051 §10.4) [V]. H1's in-sample gap is −4.0 pp, so three seasons settle it. The dispersion slopes of H8 have SE 0.019 at 1,424 games and about 0.0055 at 16,907, enough to resolve the 0.013–0.034 values in §3.4.

### 11.2 Tickets

| P | ID | Owner | Size | Deliverable | Acceptance | Stop rule |
|---|---|---|---|---|---|---|
| P0 | C61-01 | Ops | S | Bash allow-list for the parallel runner (repeats C25-01, C44-01, C51-05) | A parallel worker reads one NCAAB close parquet | — |
| P0 | C61-02 | Freebuff | M | Port `CLA-061_scripts/q01_build_feat.jq` to Python over `team_box_2023..2027`; table `ncaab_team_style_asof` as CLA-025 §4.1 specifies | Row-for-row equal to `feat.jsonl` on 2026-27; KenPom fidelity r ≥ 0.999 on the capture date | Any mismatch above 1e-9 → fix before use |
| P0 | C61-03 | Freebuff | M | H1–H5 and H8 on three seasons. Holm across the primary endpoints | Estimate, date-clustered interval and per-season sign for each | Wrong sign in two of three seasons → close and log to `NEGATIVE_RESULTS.md` |
| P0 | C61-04 | Freebuff | M | Re-run §3–§9 on the Odds API close for Dec 15–26 (373 events): median book and Pinnacle | Event match per CLA-044 Appendix A; A1 and A2 hit against each close | Agreement with the ESPN close under 90% within 0.5 points → this report's market columns are re-derived |
| P1 | C61-05 | Freebuff | M | Port `q02_pbp_marks.jq` to earlier seasons if summaries or play-by-play exist; refit §5.1, §5.2 and §8 | Tables with intervals; overtime probability as a logistic in spread | No play-by-play before 2026-27 → forward only |
| P1 | C61-06 | OpenCode | S | Shadow sidecar `ncaab_matchup_archetype.json` per slate: `game_id`, A1/A2 membership, total-leg class T1–T5, `p_ot`, cushion survival from §9.2 and §10.2, logged flags of F6 | Schema test; builders log what F1, F11–F14 would have removed. No live wiring | — |
| P1 | C61-07 | Freebuff | S | Forward pre-registration for H6 and H7 from the first slate after commit | Hash precedes the first scored game; no read before 300 legs each | Wilson lower bound below claim − 2 pp at 300 → set not certified |
| P2 | C61-08 | Freebuff | S | Feed the §8 state table to the paper cash-out simulator (CLA-064) as a prior for NCAAB heavy favourites | Simulator reports H9 on forward games | — |
| P2 | C61-09 | Guardian | S | Daily KenPom capture (repeats C25-05, C51-01). After §2.3 only the adjusted ratings and roster fields are needed from it | Seven consecutive dated snapshots | — |

### 11.3 Gates

| Gate | Requirement |
|---|---|
| G0 | C61-02 reproduces `feat.jsonl`; leak test: no feature for a game changes when later games are removed |
| G1 (flag → haircut) | The hypothesis clears Holm on three seasons with the same sign in each, and the forward 2026-27 sample from Dec 27 has the same sign |
| G2 (set certification) | 300 forward legs with a Wilson lower bound no more than 2 pp under the claimed probability (Blueprint rule) [V] |
| Kill | A style flag with the wrong sign in two of three seasons is removed from the sidecar |

No rule in §10 may raise a probability, add a leg or change a stake before G2.

---

## 12. Limits

- **One book, 53 slate days, one season to date.** The close is DraftKings as ESPN reports it afterwards. Whether it matches the Odds API five-minute close is still untested (CLA-044 C44-02, C61-04).
- **The parquet closes in the brief were not read.** No consensus, Pinnacle or alt-ladder price is behind any number here.
- **The same 2,233 games underlie CLA-044, CLA-051, CLA-069 and this report.** Findings they share are one observation.
- **Multiplicity.** About 300 cells. Nine of 198 style-tercile cells exceed |z| = 2; chance predicts about nine. The two leads in §7.3 were found, not predicted.
- **Archetype cut-offs were chosen on this sample.** A1–A3 and the cushion sets are in-sample descriptions until H6 and H7 run.
- **As-of rates are raw.** They are not opponent-adjusted, and schedules in November and December differ widely. The raw efficiency margin in §7.2 is the weakest feature for that reason.
- **Early-season features are mostly prior.** With 2–3 prior games and k = 10, a shrunk rate sits near the league mean; the turnover lead lives exactly there.
- **Prices and costs are out of scope.** Nothing here compares a leg with a Kalshi ask or a sportsbook price, so "safe" means hit rate, not expected value.
- **Play-by-play.** Eight lined games lack usable marks. Clock marks rely on ESPN's sequence order; a play logged exactly at 2:00 counts as before the mark.
- **Neutral-site "home" teams are ESPN's listing.** §6.2's neutral intercept may reflect semi-home games.
- **Mechanism statements** (why the peak is at a 6–9 lead, why the neutral intercept exists) are interpretation, not measurement.

## Appendix: reproduction

Files under `research/claude_architect/reports/CLA-061_scripts/`:

| File | Content |
|---|---|
| `feat.jsonl` | 2,233 lined games: market fields, as-of features for favourite and underdog, realised box lines |
| `pbp_marks.jsonl` | 2,747 games: score at six clock marks, late free throws and fouls, largest leads |
| `q01_build_feat.jq`, `q02_pbp_marks.jq` | The two extract programs, verbatim |
| `README.md` | Field definitions and the definition of every analysis pass |

Inputs read: `CLA-044_scripts/analysis_2027.jsonl` and `games_2027.jsonl`, `CLA-051_scripts/kenpom_wide_2026-12-26.jsonl`, `data/cbb/summaries/*.json`, reports CLA-025, CLA-044 and CLA-051, and the summary section of CLA-069. No SQLite database was opened, no production file was edited, and nothing was pushed.
