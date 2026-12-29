# CLA-159 — Walk-forward validation: foul drawing vs opponent foul rate (catalog row NCAAB-01)

Written 2026-12-27 (PT). Research only. Nothing here touches production code, a database, a trading API or a running process.

## Executive summary

1. **Verdict: reject as a probability input, gate or veto. Keep three zero-dollar shadow fields with promotion tests fixed in advance (§8).**
2. The feature does what it says at the whistle: the as-of matchup (team free-throw rate plus opponent free-throw rate allowed) correlates 0.33 with the realised rate, and the top third of matchups shoots 5.5 more free throws per team-game than the bottom third (23.4 vs 17.8). The closing line already contains it: team points minus the implied team total move by +0.4 points across those thirds (r = 0.01).
3. Walk-forward Brier score improved in **0 of 112** matchup cells at z ≤ −2 (56 box-score leg cells, 20 real Kalshi cells, 36 player cells) and got worse at z ≥ 2 in 16.
4. Real Kalshi NCAAB legs at 90¢+ (width under 5¢, Dec 3–23): with the close and rung distance controlled, the foul matchup moves NO Over legs by +0.1 points per SD (t 0.1), YES Over floors by −0.95 (t −1.5) and spread legs by +1.0 (t 1.7). None clears |t| 2.
5. Three leads survive as leads only. (a) Totals in the top third of whistle matchups have a thinner right tail: totals 30+ over the close in 2.8% of games vs 5.0% in the bottom third; NO Over +20 box legs hit 91.3% vs 85.9%. The effect fades at +25/+30, where boosters sit, and the Kalshi mid shows no gap once the total is controlled. (b) The team with the foul edge beats the closing spread by 0.56 points per SD (t 2.1). (c) Team-total floors at −15 hit 1.0 point more per SD (t 2.8, second half of dates only).
6. Player legs: the interaction the topic names (a foul-drawing player against a foul-prone opponent) is null on floors, NO ceilings and breakouts (best cell t 1.9). An opponent in the top third adds 0.8 free-throw attempts and about a third of a point to a 14.5-point scorer.
7. Nothing changes for Protected Picks, `*PROT`, the 16-leg Dabble slip, rung caps or stakes. Shadow stake is $0.
8. Limits: one season (44 dates, Nov 9–Dec 23 2026), no Kalshi NCAAB player props or team totals on disk, Python refused in this runner (all numbers come from inline `jq`; the Python prototype is unexecuted).

---

## 1. Scope and sources

The topic is catalog row NCAAB-01 (`research/discovery/niche_micro_stats_catalog.md:86`): "Team offensive FT rate × opponent defensive FT rate; add actual opponent fouls per 100 possessions from free box scores." It is an NCAAB feature. The NBA analogue (row NBA-10) was closed by CLA-147 and the NBA foul-trouble row by CLA-146; neither is repeated here.

| Source | Use | Note |
|---|---|---|
| `research/claude_architect/reports/CLA-069_scripts/game_feats_2027.jsonl` | As-of team rates and realised box counts, 2,746 games | Built from `data/cbb/summaries/*.json` (ESPN summaries). Team state is read before each date's games and updated after (`q02_build_feats.jq`, `def tf` and the `reduce $days[]` loop) |
| `research/claude_architect/reports/CLA-069_scripts/pbp_game_2027.jsonl` | Player box rows with FTA and fouls | `pl` rows are `[athlete, starter, min, pts, reb, ast, fta, pf]` |
| `research/claude_architect/reports/CLA-119_scripts/kal_tot2.jsonl` | 6,137 tracked Kalshi NCAAB total legs, Dec 3–23, with last pregame ask and mid | |
| `research/claude_architect/reports/CLA-090_scripts/legs_fl.jsonl` | 5,376 tracked Kalshi NCAAB spread legs | Markets on disk for NCAAB: moneyline 383, spread 5,376, total 6,160. **No player props, no team totals** |
| `research/loss_autopsy/legs_all.jsonl` | 1,173 placed NCAAB ticket-leg rows, Dec 2–21 | Counts cash-outs as wins |
| `research/matchup_features/physicality/HANDOFF_SPEC.md` | Earlier multi-season test of a foul interaction | Read as a document; its parquet was not opened |

Not readable here: `data/cbb/team_box_{season}.parquet` and `player_box_{season}.parquet` (parquet readers and Python are refused in this runner), so earlier seasons could not be rebuilt. The KenPom file in `data/_guardian_paid_feeds/kenpom/` is a single Dec 26 snapshot; joining it to earlier games would leak each game's own result (catalog rule 2, line 107), so it is not used as a feature.

Tables built for this brief (all in `research/claude_architect/reports/CLA-159_scripts/`):

| File | Rows | Content |
|---|---:|---|
| `tg159.jsonl` | 3,460 | One row per team side of 1,730 lined D1-vs-D1 games, Nov 9–Dec 23 2026 (44 dates), both teams with 3+ earlier games (mean 8.0) |
| `pg159.jsonl` | 10,129 | Player-games (1,761 players, 1,333 games) with 6+ earlier games and 22+ mean minutes; 8,333 have a prior scoring mean of 8+ |
| `wf_box.jsonl`, `wf_kalshi.jsonl`, `wf_player.jsonl` | 56 / 20 / 42 | Walk-forward cell results |

## 2. Feature definitions

All sums run over the team's games on **strictly earlier Eastern dates** of 2026-27. `L` is the league rate over all earlier games.

| Name | Definition |
|---|---|
| `ftr_o(S)` | (Σ FTA + 120·L_ftr) / (Σ FGA + 120): team S's free-throw rate, shrunk |
| `ftr_d(S)` | same with opponents' FTA and FGA against S |
| `pfr(S)` | (Σ fouls committed + 150·L_pfr) / (Σ opponent possessions + 150) |
| `dfr(S)` | (Σ opponent fouls + 150·L_pfr) / (Σ own possessions + 150) |
| `ft_add(S,O)` | `ftr_o(S) + ftr_d(O) − L_ftr`: expected FTA/FGA for S tonight |
| `ft_mult(S,O)` | `ftr_o(S) · ftr_d(O) / L_ftr`: the catalog's multiplicative form |
| `foul_add(S,O)` | `dfr(S) + pfr(O) − L_pfr`: expected fouls drawn per possession |
| `gfoul` | `foul_add(home) + foul_add(away)`: game whistle matchup |
| `gft` | `ft_add(home) + ft_add(away)` |
| `dft` | `ft_add(favourite) − ft_add(underdog)`: foul edge. On a Kalshi spread leg, the named team's value minus its opponent's |
| `fta36` (player) | 36 · Σ FTA / Σ minutes over earlier games. HI drawer ≥ 5.0, LO drawer < 2.5 |
| `pm` (player) | `fta36 · ftr_d(O) / L_ftr` |

The shrinkage constants and possession counts are CLA-069's (`q02_build_feats.jq`, `def sh`, `def tf`). League values over the window: L_ftr 0.340–0.352, L_pfr 0.249–0.255.

Twin validity against the vendor: CLA-069 measured r = 0.949 (offence) and 0.945 (defence) between the season-to-date box rates and the KenPom `FTRate` columns (`cla-069_ncaab_possession_rotation_micro_process.md:120-121`). Not re-measured here.

## 3. Stage one: does the matchup predict the whistle?

3,456 team-games with a box score (4 dropped for an empty box).

| Predictor | Target | r |
|---|---|---:|
| `ft_add` | realised FTA/FGA | 0.325 |
| `ft_mult` | realised FTA/FGA | 0.330 |
| own `ftr_o` only | realised FTA/FGA | 0.234 |
| opponent `ftr_d` only | realised FTA/FGA | 0.235 |
| `foul_add` | realised fouls drawn per possession | 0.326 |
| `ft_add`, first half of rows / second half | realised FTA/FGA | 0.277 / 0.374 |
| `ft_add` | points minus implied team total | 0.011 |
| `ft_add` | absolute points residual | −0.008 |
| `ft_add` | implied team total | 0.24 |
| `ft_add` | team spread (negative = favoured) | −0.24 |

| `ft_add` third | Team-games | Mean `ftr_o + ftr_d` | Realised FTA/FGA | FTA per team-game | Points minus implied total |
|---|---:|---:|---:|---:|---:|
| Bottom | 1,152 | 0.619 | 0.302 | 17.8 | +0.02 |
| Middle | 1,152 | 0.702 | 0.345 | 20.1 | 0.00 |
| Top | 1,152 | 0.797 | 0.407 | 23.4 | +0.41 |

Reading:

- The matchup is real and the two sides contribute equally. Additive and multiplicative forms are interchangeable (0.325 vs 0.330), as CLA-069 found.
- A single game's free-throw rate has SD 0.159 and the matchup has SD 0.082, so the feature explains about 11% of the variance.
- 5.5 extra attempts between the outer thirds are worth about 3.9 points at 71%. The market's implied team total is already 0.24-correlated with the matchup and leaves 0.4 points on the table (not distinguishable from zero: slope +0.13 points per SD, t 0.68).
- Opponent and own rates are uncorrelated (0.03), so schedule sorting is not inflating the matchup.

## 4. Walk-forward design

Every leg cell is scored the same way (the `wf` and `rep` functions in `CLA-159_scripts/README.md`):

1. Rows are ordered by date. Nothing from a date is used on that date.
2. **Baseline `p0`.** Box-score legs: the cell's hit rate over all earlier dates (150+ earlier rows required). Real Kalshi legs: the last pregame mid.
3. **Feature buckets.** Tercile cuts come from the feature's values on earlier dates only.
4. **Feature model `p1`** = `p0` + the mean of (hit − `p0`) in that tercile over earlier dates, shrunk with 100 pseudo-rows.
5. Reported per cell: hit rate by tercile, the top-minus-bottom gap in (hit − `p0`) with a date-clustered standard error, the same gap in each half of the dates, a pooled slope per SD, and Brier(`p1`) − Brier(`p0`) with a date-clustered standard error. Negative Brier change means the feature helped.

Controlled slopes are linear-probability regressions with date-clustered sandwich errors. These pooled regressions are descriptive (fitted on the whole window); the walk-forward Brier column is the out-of-sample test.

Leg definitions on box scores (DraftKings line as stored by CLA-044; see §9):

- **Total tails:** NO Over +D hits when total < close + D; YES Over −D hits when total > close − D.
- **Team totals:** implied team total = (total ∓ spread) / 2. Floor hits when points > implied − D; NO ceiling hits when points < implied + D.
- **Spread tails:** with favourite margin `fm` and closing spread `sp`: "NO favourite +D" hits when `fm` < `sp` + D; "NO underdog +D" hits when `fm` > `sp` − D.
- **Player proxies** (no Kalshi NCAAB player market on disk): floors at 50%, 35% and 25% of the prior scoring mean; NO ceilings at 175% and 200%; breakout YES at 150%.

## 5. Scoreboard

| Group | Cells | Brier better (z ≤ −2) | Brier worse (z ≥ 2) | Mean Brier change | Tercile gap at \|z\| ≥ 2 |
|---|---:|---:|---:|---:|---:|
| Box-score totals, team totals, spreads | 56 | 0 | 1 | +0.00017 | 10 |
| Real Kalshi totals and spreads | 20 | 0 | 1 | +0.00025 | 2 |
| Player proxies, opponent features | 36 | 0 | 14 | +0.00022 | 4 |
| Player proxies, `pm` | 6 | 1 | 0 | −0.00013 | 6 |

The `pm` row is not a matchup result. `fta36` correlates 0.49 with the player's scoring mean, and ratio rungs are easier for higher scorers. With the scoring mean controlled, the player's own free-throw rate has t between −0.9 and +1.1 on all six leg types (§6.5).

Tercile gaps at |z| ≥ 2 without a Brier gain are what a 1–3 point shift on legs near 90% looks like: it changes Brier by about 0.0001–0.0003, less than the noise the expanding correction adds.

## 6. Results by leg class

### 6.1 Tail totals on box scores

1,568 evaluable games on 37 dates. Feature `gfoul`.

| Leg | Hit | Bottom third | Middle | Top third | Top − bottom | z | z first half / second half | Brier change (z) |
|---|---:|---:|---:|---:|---:|---:|---|---|
| NO Over +10 | 73.1% | 70.9% | 70.4% | 77.7% | +6.9 | 2.4 | 1.4 / 2.3 | −0.00013 (−0.2) |
| NO Over +15 | 82.3% | 78.5% | 82.1% | 86.1% | +7.7 | 3.2 | 2.7 / 1.8 | −0.00028 (−0.5) |
| NO Over +20 | 88.6% | 85.9% | 88.5% | 91.3% | +5.4 | 3.1 | 1.6 / 3.4 | −0.00009 (−0.4) |
| NO Over +25 | 93.0% | 91.3% | 93.4% | 94.4% | +3.1 | 2.3 | 1.2 / 2.0 | +0.00005 (0.3) |
| YES Over −10 | 73.5% | 74.0% | 74.3% | 72.2% | −1.8 | −0.8 | 0.8 / −2.0 | +0.00076 (1.1) |
| YES Over −15 | 82.3% | 83.9% | 82.7% | 80.5% | −3.4 | −1.8 | 0.3 / −3.0 | +0.00041 (0.9) |
| YES Over −20 | 89.5% | 90.7% | 89.5% | 88.5% | −2.2 | −1.3 | −0.6 / −1.2 | +0.00030 (1.3) |
| YES Over −25 | 94.1% | 94.6% | 94.3% | 93.5% | −1.1 | −0.7 | −0.1 / −1.0 | +0.00015 (2.0) |

With `gft` in place of `gfoul` the gaps are about two thirds as large (NO Over +20: +4.0, z 2.5).

Controlled for the closing total and the absolute spread (1,730 games, slope in points of hit rate per SD of `gfoul`):

| Leg | Hit | Thirds (pooled cuts 0.499 / 0.546) | Slope | t | t first half / second half |
|---|---:|---|---:|---:|---|
| NO Over +15 | 82.3% | 79.0 / 82.2 / 85.6 | +2.1 | 2.2 | 2.2 / 1.0 |
| NO Over +20 | 88.6% | 86.0 / 88.9 / 90.8 | +1.6 | 2.2 | 1.7 / 1.5 |
| NO Over +25 | 93.2% | 91.9 / 93.6 / 94.3 | +0.8 | 1.4 | 1.1 / 1.0 |
| NO Over +30 | 96.0% | 95.0 / 95.8 / 97.2 | +0.75 | 1.8 | 0.3 / 2.0 |
| YES Over −15 | 81.9% | 83.0 / 82.0 / 80.6 | −0.45 | −0.6 | 0.4 / −1.3 |
| YES Over −20 | 89.2% | 90.1 / 88.9 / 88.5 | −0.1 | −0.1 | 0.4 / −0.5 |
| YES Over −25 | 94.0% | 94.3 / 93.9 / 93.8 | +0.07 | 0.1 | 0.2 / −0.1 |
| YES Over −30 | 96.7% | 96.7 / 96.4 / 97.1 | +0.3 | 0.7 | 0.1 / 1.2 |

Where the gap comes from:

| `gfoul` third | Games | Mean close | Mean total − close | SD | Mean absolute miss | Total ≥ close + 30 | Total ≤ close − 30 | Overtime |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bottom | 577 | 148.6 | +0.90 | 17.3 | 13.6 | 5.0% | 3.3% | 6.1% |
| Middle | 577 | 147.8 | +0.76 | 17.2 | 13.5 | 4.2% | 3.6% | 5.2% |
| Top | 576 | 148.1 | −0.89 | 16.0 | 12.4 | 2.8% | 3.0% | 5.6% |

- The absolute miss falls 0.47 points per SD of `gfoul` (t −2.6, close and spread controlled). The mean shift is −0.45 points per SD (t −1.1).
- The thinning is on the high side only. Overtime rates are equal, so it is not an overtime effect.
- By fifths of `gfoul`, NO Over +20 runs 85.5 / 87.6 / 89.9 / 89.3 / 90.5% and NO Over +30 runs 96.0 / 94.2 / 96.8 / 96.2 / 96.8%. The gradient is clear at +15 and +20 and weak at +25 and +30.

This agrees in direction with CLA-025's note that free throws lower variance (cited in `cla-069_…md:29`). It is one season, and 16 nested total cells were examined.

### 6.2 Real Kalshi total legs

Width under 5¢; baseline is the last pregame mid. Walk-forward cells (the first dates are burn-in for the cuts):

| Cell | Legs / games / dates | Hit | Mid | Ask | Bottom third hit (n) | Middle | Top third | Top − bottom vs mid | z | Brier mid → with feature |
|---|---|---:|---:|---:|---|---|---|---:|---:|---|
| NO Over, all asks | 2,272 / 566 / 17 | 86.8% | 85.8% | 87.0% | 86.8% (817) | 86.0% (702) | 87.5% (753) | +0.8 | 0.3 | 0.10998 → 0.11093 |
| NO Over, ask ≥ 90¢ | 883 / 403 / 14 | 91.6% | 92.3% | 93.6% | 89.7% (321) | 89.8% (283) | 95.7% (279) | +5.9 | 2.1 | 0.07637 → 0.07648 |
| YES Over, all asks | 3,230 / 601 / 17 | 79.9% | 80.1% | 81.1% | 82.7% (1,136) | 78.6% (1,022) | 78.2% (1,072) | −4.8 | −1.9 | 0.14771 → 0.14824 |
| YES Over, ask ≥ 90¢ | 909 / 449 / 16 | 92.3% | 92.3% | 93.6% | 95.0% (322) | 89.9% (286) | 91.7% (301) | −3.4 | −2.3 | 0.07026 → 0.07046 |

Controlled for the closing total and the rung's distance from it (all 90¢+ legs, 19 dates):

| Test | Legs | Slope per SD of `gfoul` (points of hit − mid) | t |
|---|---:|---:|---:|
| NO Over 90¢+ | 1,179 | +0.1 | 0.1 |
| YES Over 90¢+ | 1,194 | −0.95 | −1.5 |
| Pooled, signed so that "total lands lower" is positive | 2,373 | +0.55 | 0.9 |
| Same, one leg per game and side | 1,134 | +0.4 | 0.8 |
| Same, all asks | 5,903 | +0.3 | 0.5 |

One leg per game and side at 90¢+ (the leg nearest 90¢):

| Side | `gfoul` third | Legs | Hit | Mid | Ask |
|---|---|---:|---:|---:|---:|
| NO Over | Bottom / Middle / Top | 182 / 177 / 181 | 89.6% / 88.7% / 93.4% | 90.3% / 90.4% / 90.4% | 91.5% / 91.8% / 91.8% |
| YES Over | Bottom / Middle / Top | 198 / 200 / 196 | 91.4% / 88.0% / 89.3% | 90.9% / 91.1% / 90.9% | 92.1% / 92.3% / 92.1% |

Reading: the raw thirds repeat the box-score pattern (NO Over better, YES Over floors worse in whistle-heavy matchups), but the linear slopes are a tenth of a point to one point with t under 1.5, and no cell lowers Brier. These legs come from the same Dec 3–23 games as the second half of §6.1, so they are not independent confirmation. They say the Kalshi mid leaves at most a small gap.

### 6.3 Spread tails

Box scores, feature `dft`, 1,568 evaluable games:

| Leg | Hit | Bottom third | Middle | Top third | Top − bottom | z | Controlled slope per SD (t) |
|---|---:|---:|---:|---:|---:|---:|---|
| NO underdog +8 | 74.3% | 70.9% | 75.9% | 76.0% | +4.9 | 1.7 | +2.0 (1.8) |
| NO underdog +10 | 79.5% | 76.0% | 80.8% | 81.6% | +5.4 | 2.1 | +2.2 (2.2) |
| NO underdog +12 | 83.9% | 80.8% | 84.6% | 86.2% | +5.3 | 2.5 | +1.9 (2.1) |
| NO underdog +15 | 89.8% | 88.8% | 90.2% | 90.4% | +1.5 | 1.0 | +0.8 (1.1) |
| NO favourite +8 | 76.9% | 77.9% | 78.8% | 73.8% | −4.1 | −1.7 | −1.5 (−1.8) |
| NO favourite +10 | 81.6% | 82.2% | 83.3% | 79.0% | −3.2 | −1.4 | −1.0 (−1.2) |
| NO favourite +12 | 85.3% | 85.9% | 86.6% | 83.4% | −2.4 | −1.3 | −0.5 (−0.5) |
| NO favourite +15 | 89.0% | 89.3% | 89.5% | 88.0% | −1.3 | −0.9 | −0.5 (−0.7) |

- Margin minus closing spread on `dft`: +0.67 points per SD (t 2.6); with the spread controlled +0.56 (t 2.1); first half +0.55 (t 1.5), second half +0.55 (t 1.4). With `foul_add` in place of `ft_add`: +0.71 (t 2.3).
- No cell lowers Brier at z ≤ −2 (best −0.00057, z −1.1).
- `gft` as an unsigned variance flag on spreads: nothing (absolute margin miss +0.03 points per SD, t 0.2).

Real Kalshi spread legs (width under 5¢). The team side was inferred from the ticker suffix against the event string; the inferred side reproduces the recorded result on 5,280 of 5,336 legs (99.0%).

| Cell | Legs / games / dates | Hit | Mid | Thirds of the named team's foul edge: hit vs mid | Gap | z | Brier change (z) |
|---|---|---:|---:|---|---:|---:|---|
| NO "team wins by over X", all asks | 4,251 / 628 / 18 | 85.5% | 85.6% | 87.7 v 86.7 / 85.4 v 85.2 / 83.6 v 84.9 | −2.4 | −1.4 | +0.00025 (1.0) |
| Same, ask ≥ 90¢ | 1,906 / 478 / 16 | 95.1% | 94.9% | 95.5 v 95.1 / 95.5 v 95.0 / 94.4 v 94.7 | −0.8 | −0.6 | +0.00015 (1.6) |
| YES, all asks | 713 / 263 / 15 | 81.1% | 79.1% | 82.3 v 77.8 / 72.0 v 75.6 / 87.5 v 83.1 | −0.1 | 0.0 | −0.00051 (−0.7) |
| YES, ask ≥ 90¢ | 164 / 77 / 7 | 95.7% | 94.9% | 92.9 v 95.0 / 96.4 v 95.0 / 98.1 v 94.7 | +5.5 | 1.4 | +0.00015 (1.0) |

Signed slope (positive = the team with the foul edge does better than the mid says), rung controlled: all legs +1.5 points per SD (t 1.5, n 5,287); 90¢+ legs +1.0 (t 1.7, n 2,746); NO legs at 90¢+ only +0.75 (t 0.9, n 2,418). Same direction as the box scores, below significance, on overlapping games.

### 6.4 Team-total floors and NO ceilings

3,242 evaluable team-games on 39 dates, feature `ft_add`:

| Leg | Hit | Bottom third | Middle | Top third | Top − bottom | z | Controlled slope per SD (t); halves |
|---|---:|---:|---:|---:|---:|---:|---|
| Floor −8 | 77.9% | 76.7% | 77.9% | 78.9% | +2.2 | 1.1 | not run |
| Floor −10 | 83.3% | 81.4% | 84.2% | 84.3% | +2.9 | 1.7 | +1.3 (1.9); 0.9 / 1.7 |
| Floor −12 | 88.0% | 86.7% | 88.6% | 88.6% | +1.8 | 1.3 | +0.7 (1.2); 0.5 / 1.2 |
| Floor −15 | 93.1% | 92.2% | 93.5% | 93.7% | +1.5 | 1.4 | +1.0 (2.8); 1.1 / 3.7 |
| NO ceiling +10 | 83.5% | 82.6% | 85.1% | 82.8% | +0.1 | 0.1 | +0.3 (0.4) |
| NO ceiling +12 | 88.2% | 87.8% | 88.8% | 88.1% | +0.3 | 0.2 | +0.4 (0.7) |
| NO ceiling +15 | 92.8% | 92.2% | 93.7% | 92.3% | +0.1 | 0.1 | +0.1 (0.2) |

Controls are the implied team total and the team spread. With `ft_mult` the floor −15 thirds are 91.8 / 93.8 / 93.8% (z 1.9; first half −0.05, second half 3.1). No cell lowers Brier.

This reproduces CLA-069's lead (team floors +0.9 points per SD, z 2.3, `cla-069_…md:29`) on the same games, so it is a re-measurement, not a confirmation. The floor effect sits in the second half of the dates. There is no Kalshi NCAAB team-total leg on disk to test it against a price.

### 6.5 Player floors, NO ceilings and breakouts (box-score proxies)

8,086 evaluable player-games on 31 dates (prior mean 8+ points, 22+ minutes). Hit rate by third of the opponent feature:

| Leg | Group, feature | n | Bottom | Middle | Top | z | z halves |
|---|---|---:|---:|---:|---:|---:|---|
| Floor 50% of mean | All, opponent FT rate allowed | 8,086 | 79.3% | 80.8% | 82.5% | 3.2 | 1.6 / 3.2 |
| Floor 35% | All, same | 8,086 | 88.7% | 88.6% | 89.9% | 1.4 | 0.9 / 1.1 |
| Floor 25% | All, same | 8,086 | 92.5% | 93.0% | 93.4% | 1.3 | 0.2 / 1.5 |
| Floor 25% | HI drawers, opponent foul rate | 2,612 | 93.9% | 92.6% | 95.0% | 0.7 | 0.9 / 0.2 |
| Floor 35% | HI drawers, same | 2,612 | 90.0% | 88.7% | 91.3% | 0.7 | 1.5 / −0.3 |
| Floor 25% | LO drawers, same | 1,289 | 90.4% | 89.9% | 90.0% | −0.2 | −0.1 / −0.1 |
| NO ceiling 175% | HI drawers, same | 2,612 | 92.8% | 93.9% | 95.6% | 3.0 | 1.7 / 2.4 |
| NO ceiling 200% | HI drawers, same | 2,612 | 96.3% | 97.6% | 98.5% | 2.9 | 2.1 / 2.4 |
| NO ceiling 200% | LO drawers, same | 1,289 | 93.9% | 96.9% | 94.3% | 0.2 | −0.5 / 1.1 |
| Breakout 150% | HI drawers, same | 2,612 | 12.5% | 12.0% | 11.4% | −0.8 | −1.3 / 0.0 |

Walk-forward Brier: 0 of 36 opponent-feature cells improve; 14 are worse at z ≥ 2.

The test of the topic itself is the interaction, with the scoring mean, implied team total, team spread and scoring variability controlled (8,333 player-games, 36 dates; points of hit rate per SD):

| Leg | Hit | Own `fta36` (t) | Opponent FT rate allowed (t) | Own × opponent (t) | Interaction t, halves |
|---|---:|---|---|---|---|
| Floor 50% | 80.8% | +0.5 (0.9) | +0.8 (2.3) | +0.05 (0.1) | 0.4 / −0.6 |
| Floor 35% | 89.0% | −0.1 (−0.3) | +0.15 (0.5) | +0.5 (1.4) | 1.3 / 0.6 |
| Floor 25% | 92.9% | −0.2 (−0.6) | +0.1 (0.4) | +0.5 (1.9) | 1.4 / 1.1 |
| NO ceiling 175% | 92.2% | +0.4 (1.1) | +0.2 (0.8) | +0.05 (0.2) | 1.7 / −2.4 |
| NO ceiling 200% | 96.0% | +0.1 (0.3) | +0.4 (1.9) | +0.1 (0.7) | 1.7 / −0.9 |
| Breakout 150% | 15.2% | −0.5 (−0.9) | +0.1 (0.3) | −0.1 (−0.2) | −1.8 / 2.5 |

Stage one for players, by third of opponent FT rate allowed:

| Group | Third | Player-games | FTA ÷ own prior rate | FTA per game | Points ÷ own prior rate |
|---|---|---:|---:|---:|---:|
| HI drawers (mean 14.5 points) | Bottom / Middle / Top | 936 / 956 / 966 | 0.74 / 0.83 / 0.90 | 4.06 / 4.49 / 4.84 | 0.898 / 0.908 / 0.921 |
| LO drawers (mean 11.0 points) | Bottom / Middle / Top | 518 / 472 / 489 | 1.21 / 1.30 / 1.38 | 1.64 / 1.83 / 1.90 | 0.927 / 0.932 / 0.925 |

Reading:

- The opponent does move a foul-drawer's attempts (+0.8 per game between outer thirds), which is about a third of a point of scoring on a 14.5-point mean. A floor at 25–50% of the mean is 7–11 points away, so this cannot move a 90% floor measurably, and it does not.
- The interaction is null. Its best showing is +0.5 points per SD² on the 25% floor (t 1.9, same sign in both halves).
- The NO-ceiling gradient for HI drawers against foul-prone opponents (96.3% → 98.5%) is in the opposite direction to the hypothesis (more whistles should mean more breakouts). With controls the opponent term is t 1.9 and the interaction t 0.7, and the interaction flips sign between halves on the 175% ceiling. I read it as favourites' starters sitting in blowouts against weak, foul-prone teams, which the spread control absorbs. Not a matchup signal.
- A foul-drawing profile does not by itself make a floor or a ceiling safer once the scoring mean is controlled (|t| ≤ 1.1).

### 6.6 Post-mortem on placed tickets

`research/loss_autopsy/legs_all.jsonl` holds 1,173 graded NCAAB ticket-leg rows on 102 tickets (Dec 2–21), 634 unique legs. Unique legs by market: spread NO 210 (hit 85.2%, ask 87.0¢), total YES 235 (77.4%, 84.4¢), total NO 93 (83.9%, 88.0¢), spread YES 48 (85.4%, 80.1¢), moneyline 48.

Placed total legs by `gfoul` third (cuts 0.4995 / 0.5468 from §6.2):

| Side | Bottom | Middle | Top |
|---|---|---|---|
| YES Over | 55 of 64 (85.9%, ask 85.6¢) | 49 of 79 (62.0%, ask 82.5¢) | 72 of 85 (84.7%, ask 85.3¢) |
| NO Over | 19 of 20 (95.0%) | 19 of 25 (76.0%) | 27 of 33 (81.8%) |

No monotone pattern, and the NO Over order is the reverse of §6.1 on tiny samples. The whistle matchup does not explain placed NCAAB misses. (Separate from this topic: placed YES Over legs hit 77.4% against an 84.4¢ ask. That ledger counts cash-outs as wins, so the true gap is at least that large. Worth its own look.)

### 6.7 Earlier multi-season evidence

`research/matchup_features/physicality/build_ncaab_physicality.py` builds a 12-game shrunk prior FT rate and fouls per game (lines 112–113) and the product interaction `cbb_phys_foul_total_pressure = h_ftr_z·a_foul_z + a_ftr_z·h_foul_z` (lines 159–160, 174) from the 2023–2027 team box parquets. Its walk-forward result against the closing no-vig baseline is recorded at `HANDOFF_SPEC.md:106`: 5,734 out-of-sample games, Brier change +0.000045 [−0.000103, +0.000202], verdict NO EDGE. Line 13 of the same file: 0 features passed across four sports. That test was at the main line, not in the tails, and I did not re-run it.

## 7. What this means for each pipeline

| Pipeline | Finding | Action |
|---|---|---|
| 90%+ protected star floors | No Kalshi NCAAB player props on disk. Box proxies: interaction null, stage-one effect a third of a point | None. `*PROT` stays mandatory on every YES player prop; this feature never touches a YES prop |
| NO ceilings | Player NO ceilings: null after controls. Team NO ceilings: flat (z 0.1–0.2) | None |
| Right-tail breakouts | Breakout rate 12.5 / 12.0 / 11.4% across opponent foul thirds for foul-drawers; interaction t −0.2 | None |
| Tail-total boosters | Right tail thinner in whistle-heavy matchups at +15/+20 (t 2.2); weak at +25/+30; Kalshi mid shows no residual with controls | Shadow field H1 (§8). `research/live_snipe/tail_total_boosters.py` has no NCAAB branch today (0 matches for `ncaab` or `cbb` in its 1,281 lines; sport branches at lines 997, 1015, 1037 are NBA and NHL), so there is nothing to wire into |
| Extreme spread boosters | Foul edge worth +0.56 points of margin per SD (t 2.1); real legs +1.0 point of hit rate per SD (t 1.7) | Shadow field H2 |
| Dabble 16-leg accuracy | The graded Dabble leg table (`CLA-088_scripts/README.md`) has no NCAAB legs | None. Slips stay exactly 16 legs |
| Combo multiplier efficiency | No pricing gap against the mid in any real-leg cell | None |
| Pre-bet audit | Not a veto: no flagged bucket under-hits its price at z ≤ −2 after controls | Log the fields only |
| Post-mortem | Placed misses show no pattern by whistle third | Optional descriptive tag, no weight |

If a rung in one game is at its exposure cap, the standing rule applies unchanged: move to a different game, not to a tighter rung. This feature gives no reason to prefer a tighter rung anywhere.

## 8. Shadow specification and promotion criteria

### 8.1 Fields

One JSON line per lined NCAAB game per slate, written before first tip. Stake impact: **$0.00**.

```json
{
  "feature_version": "cla159_v1",
  "ts_pt": "2027-01-05T09:30:00-08:00",
  "slate_date": "2027-01-05",
  "sport": "ncaab",
  "espn_event_id": "4019xxxxx",
  "home_id": "222", "away_id": "87",
  "asof_max_game_date": "2027-01-04",
  "n_prior_home": 14, "n_prior_away": 13,
  "league_ftr": 0.349, "league_pfr": 0.254,
  "home": {"ftr_o": 0.371, "ftr_d": 0.322, "pfr": 0.247, "dfr": 0.266},
  "away": {"ftr_o": 0.335, "ftr_d": 0.389, "pfr": 0.281, "dfr": 0.251},
  "ft_add_home": 0.411, "ft_add_away": 0.308,
  "foul_add_home": 0.293, "foul_add_away": 0.244,
  "gfoul": 0.537, "gft": 0.719,
  "gfoul_tercile": 1, "gfoul_cuts": [0.499, 0.546],
  "close_total": 147.5, "close_spread_home": -6.5,
  "dft_fav": 0.103,
  "legs": [
    {"ticker": "KXNCAAMBTOTAL-…-173", "side": "no", "class": "total_no_over",
     "rung": 172.5, "bid": 0.91, "ask": 0.93, "mid": 0.92, "width": 0.02, "placed": false}
  ],
  "graded": {"total": null, "home_pts": null, "away_pts": null}
}
```

Rules: features null (and the row still written) when either team has fewer than 3 earlier games; cuts are the 33rd and 67th percentiles of `gfoul` over all earlier logged games of the season; `legs` lists every quoted NCAAB total and spread rung under 5¢ wide, placed or not, so the test is not limited to placed legs.

### 8.2 Prototype

Saved as `CLA-159_scripts/cla159_foul_matchup_shadow.py`. **Never executed** (Python is refused in this runner). It uses the box-score possession formula, whereas the numbers in this report use CLA-069's play-by-play possession counts; before logging, check that its `gfoul` matches `tg159.jsonl` at r ≥ 0.98 on the 1,730 games.

```python
K_FTR, K_PFR, MIN_GAMES = 120.0, 150.0, 3

def shrunk(num, den, k, prior):
    return (num + k * prior) / (den + k)

def poss(b):  # box-score possessions, college weight
    return b["fga"] - b["orb"] + b["tov"] + 0.475 * b["fta"]

def walk(games):
    """games: dicts sorted by ET date with id, day, home, away and a box per team
    (fga, fta, orb, tov, pf). Yields one feature row per game using earlier dates only."""
    team, lg = {}, {"fta": 0.0, "fga": 0.0, "pf": 0.0, "poss": 0.0}
    by_day = {}
    for g in games:
        by_day.setdefault(g["day"], []).append(g)
    for day in sorted(by_day):
        l_ftr = lg["fta"] / lg["fga"] if lg["fga"] else 0.35
        l_pfr = lg["pf"] / lg["poss"] if lg["poss"] else 0.25
        for g in by_day[day]:                      # read state first
            h, a = team.get(g["home"]), team.get(g["away"])
            row = {"id": g["id"], "day": day, "league_ftr": l_ftr, "league_pfr": l_pfr}
            if h and a and h["g"] >= MIN_GAMES and a["g"] >= MIN_GAMES:
                f = {}
                for tag, s in (("home", h), ("away", a)):
                    f[tag] = {
                        "ftr_o": shrunk(s["fta"], s["fga"], K_FTR, l_ftr),
                        "ftr_d": shrunk(s["ofta"], s["ofga"], K_FTR, l_ftr),
                        "pfr": shrunk(s["pf"], s["oposs"], K_PFR, l_pfr),
                        "dfr": shrunk(s["opf"], s["poss"], K_PFR, l_pfr),
                    }
                fa_h = f["home"]["ftr_o"] + f["away"]["ftr_d"] - l_ftr
                fa_a = f["away"]["ftr_o"] + f["home"]["ftr_d"] - l_ftr
                fo_h = f["home"]["dfr"] + f["away"]["pfr"] - l_pfr
                fo_a = f["away"]["dfr"] + f["home"]["pfr"] - l_pfr
                row.update(home=f["home"], away=f["away"], ft_add_home=fa_h, ft_add_away=fa_a,
                           foul_add_home=fo_h, foul_add_away=fo_a,
                           gfoul=fo_h + fo_a, gft=fa_h + fa_a)
            yield row
        for g in by_day[day]:                      # then update with the day's results
            if "box" not in g:
                continue
            for me, opp in ((g["home"], g["away"]), (g["away"], g["home"])):
                b, o = g["box"][me], g["box"][opp]
                s = team.setdefault(me, dict(g=0, fta=0, fga=0, pf=0, poss=0,
                                             ofta=0, ofga=0, opf=0, oposs=0))
                s["g"] += 1
                s["fta"] += b["fta"]; s["fga"] += b["fga"]; s["pf"] += b["pf"]; s["poss"] += poss(b)
                s["ofta"] += o["fta"]; s["ofga"] += o["fga"]; s["opf"] += o["pf"]; s["oposs"] += poss(o)
                lg["fta"] += b["fta"]; lg["fga"] += b["fga"]; lg["pf"] += b["pf"]; lg["poss"] += poss(b)

def tercile(x, earlier_values):
    v = sorted(earlier_values)
    if len(v) < 150 or x is None:
        return None
    lo, hi = v[len(v) // 3], v[2 * len(v) // 3]
    return 0 if x <= lo else (1 if x <= hi else 2)
```

### 8.3 Hypotheses and promotion tests (fixed now, evaluated on dates after 2026-12-23 only)

| ID | Hypothesis | Test legs | Promote only if all hold | Sample needed |
|---|---|---|---|---|
| H1 | Top-third `gfoul` games have a thinner right tail than the Kalshi mid prices | One NO Over leg per game, mid ≥ 0.90, nearest 0.90, width under 5¢ | (hit − mid) in the top third minus the bottom third ≥ +3.0 points; date-clustered z ≥ 2.5; same sign in both halves of the new dates; walk-forward Brier with the tercile correction below the mid's at z ≤ −2 | 600 legs in each outer third. At about 28 such legs a day (540 in 19 dates so far) that is roughly 64 slate dates, so early-to-mid March 2027 |
| H2 | The team with the foul edge covers more often than the mid prices | Spread legs at ask ≥ 90¢, width under 5¢ | Signed slope ≥ +1.0 point per SD with rung controlled; z ≥ 2.5; same sign in both halves; Brier z ≤ −2 | 3,000 new legs on 30+ new dates |
| H3 | Team-total floors at −15 hit more in good free-throw matchups | Needs Kalshi NCAAB team-total quotes, which are not collected | Not testable against a price; stays a box-score note | — |

Stop rule: at 30 new dates, drop any hypothesis whose signed estimate is negative or has |z| under 1.

Why 3.0 points for H1: with 600 legs a side at a 92% base, the standard error of the gap is about 1.5 points before clustering, so 3 points is the smallest gap the sample can separate from zero. The in-sample one-leg-per-game gap was +3.7 points (93.4% vs 89.6% against a 90.4% mid).

If H1 passes, first use is a **tie-break between games** when choosing an NCAAB NO Over booster at the same ask and distance: prefer the top-third game. It would not be a veto, would not change leg counts, would not add dollars, and Protected Picks stays enabled on the ticket. If H2 passes, same form: a tie-break between spread legs, never a reason to take a tighter rung.

## 9. Verified, not verified, limits

Verified this session (inline `jq` on the files in §1):

- All tables in §3, §5 and §6, and the 99.0% side check on Kalshi spread legs.
- The as-of property of the team features, by reading CLA-069's build program: state is read before each date's games and updated after.
- No `ncaab` or `cbb` string in `research/live_snipe/tail_total_boosters.py` (1,281 lines as read at about 12:25 AM PT on Dec 27; other agents edit that file).

Not verified:

- That `ou` and `spread` in the CLA-069/CLA-044 game table are the DraftKings **close** rather than the open. CLA-044's README says its extract carries both; I took the fields as the close without re-auditing.
- The KenPom twin correlations (taken from CLA-069) and the multi-season physicality result (taken from `HANDOFF_SPEC.md`).
- The Python prototype (unexecuted).
- 56 Kalshi spread legs (1.0%) disagree with the inferred side and were left in.

Limits:

- One season, 44 dates, and features that are still stabilising in November (mean 8 earlier games per team).
- Real legs cover Dec 3–23 only and overlap the second half of the box-score sample.
- About 180 cells and coefficients were examined; roughly 9 at |z| ≥ 2 are expected by chance if they were independent, and nested rungs are not independent.
- Player results are box-score proxies at ratio rungs, not priced legs.
- Tracked legs are legs the tracker saw, not legs that were placed; the placed-leg table in §6.6 is small.

## 10. Files

`research/claude_architect/reports/CLA-159_scripts/`:

- `tg159.jsonl`, `pg159.jsonl` — feature tables (§1).
- `wf_box.jsonl`, `wf_kalshi.jsonl`, `wf_player.jsonl` — one JSON line per walk-forward cell (`fam` is `LEG:feature`; `ter` = thirds with n, hit, baseline; `d31` = top-minus-bottom gap; `h1`/`h2` = halves; `brier.del` = Brier change).
- `cla159_foul_matchup_shadow.py` — prototype, unexecuted.
- `README.md` — field guide and the `jq` programs.
