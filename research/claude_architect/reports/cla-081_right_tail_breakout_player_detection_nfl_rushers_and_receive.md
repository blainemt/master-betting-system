# CLA-081 — Right-Tail Breakout Player Detection: NFL Rushers and Receivers

Claude Architect, Worker 6 · written 2026-12-26, 6:40–7:25 PM PT · research and specification only

Evidence tags: **[V]** read from a file this session, **[C]** computed here from those files, **[H]** design or hypothesis, **[U]** not verifiable from disk.

## 1. Summary

**A walk-forward detector built from files on disk is calibrated at every rung and beats a trailing-stats baseline, and the one condition that produces true breakouts for running backs is a freshly vacated backfield.** On 5,182 running-back games and 9,780 receiver games from 2022–2026 (104 season-weeks, each season scored by a model trained only on earlier seasons):

- **Rushing.** The detector lowers the Brier score against the trailing-stats model at every rung from 25+ to 100+ (z = 4.0 to 7.4, week-clustered). At 125+ it adds nothing.
- **Fresh vacancy is the breakout signal.** A back with at least 25% of his team's running-back carries, whose teammate holding 30% or more played last week and is out today, went 100+ in **19.4%** of 155 games. The league rate is 9.3%; the trailing-stats model said 7.4%. He beat 1.5× his trailing median plus 10 yards in 43.2% of those games (trailing model: 21.6%).
- **Samaje Perine on Dec 26 is that case.** Chase Brown held 55% of Cincinnati's running-back carries over the previous four games and does not appear in the game tape. With Brown out the detector gives Perine a mean of 54 yards and P(100+) = 12.3%, against 1.6% from trailing stats and a Kalshi 100+ ask of 8¢ (bid 1¢) three hours before kickoff. The sampled tape shows about 17 carries for roughly 104 yards.
- **The premise is not confirmed for Aaron Jones and Jordan Mason.** Neither has a 100-yard game in December through Week 15. Their Dec 26 game was tied 10–10 with 0:29 left in the third quarter at the last tape row read (7:17 PM PT); sampled carries through 7:08 PM PT total about 53–56 yards for Jones and 31 for Mason. The detector did not flag either (P(100+) about 5.5% each). Jones's two 100-yard games this season (Weeks 2 and 5) both came with Mason out, and the detector did flag Week 2.
- **Receivers.** Context features help at every receiving rung, but the gain at 100+ is small (z = 2.4) and vacated targets add nothing there. The receiver breakout tier is driven by volume, snap trend, game total and wind.
- **Floors.** Legs the detector rates at 87% or better hit 90.9% (rush, 1,411 legs), 92.2% (receiving yards, 3,914) and 91.7% (receptions, 4,864), each within one point of the mean predicted probability. For rushing it finds 39% more such legs than the trailing model at the same hit rate.
- **Not done.** No comparison against historical prop prices was possible: the historical odds store is compressed parquet and Python and DuckDB were refused in this runner. The detector is therefore proven calibrated, not proven better than the market. That test is the first promotion gate (§10).

Recommendation: wire the detector as a shadow output (§9), with **$0.00** at stake, and promote only through the gates in §10.

## 2. Evidence base

| Source | Use | Status |
|---|---|---|
| `data/raw/nfl_week_2020..2025.csv`, 2026 backfill (via `CLA-066_scripts/pg.jsonl`) | player-game outcomes and trailing usage | [V] 2026 runs through Week 15 plus the four Dec 24–25 games |
| `data/raw/nfl_games.csv` | closing spread and total, roof, temperature, wind | [V] temperature and wind are blank for all of 2026 |
| `data/raw/nfl_v2/snap_counts_2020..2026.csv` | snap share and trend, line continuity | [V] 2.9% of running-back rows have no name match |
| `research/nfl_specialist/ns5_work/injuries_2026.csv` | injury-report status of absent backs, 2026 only | [V] no 2020–2025 report file on disk |
| `data/raw/nfl_v4/injuries_current_20261226T1837Z.json` | Dec 26 statuses | [V] |
| `data/raw/weekend_football/20261226T1820/*.json` | Kalshi rushing ladder, 10:25 AM PT Dec 26 | [V] |
| `research/live_game/capture/2026-12-26.jsonl` | sampled plays (one row per 45 s) | [V] not a box score |
| `research/nfl_specialist/shadow_logs/p_nfl_shadow.jsonl` | Dabble lines and production probabilities, Dec 26 | [V] |
| `data/_guardian_paid_feeds/pff/2026-12-26/` | one season-to-date snapshot | [V] cannot be backtested (CLA-050 §2.2) |
| `data/odds_api_historical/event_odds/sport=nfl/` | 801 closing alt-line files | [U] unreadable here; the one footer inspected shows game alternates only |

Tooling: `python3 <script>`, `python3 -c` and DuckDB were refused, so every number was computed with single-line `jq` programs. The programs, extracts and tables are in `research/claude_architect/reports/CLA-081_scripts/` (`README.md` lists them in run order). No database was opened.

## 3. Case studies: Dec 26, 2026

### 3.1 What the files show [V, C]

| | Samaje Perine (CIN at IND) | Aaron Jones (MIN vs WAS) | Jordan Mason (MIN vs WAS) |
|---|---|---|---|
| Carries, last 4 games | 14, 7, 6, 3 (7.5 a game) | 11, 10, 8 and 9 (9.5) | 14, 12, 8 and 12 (11.5) |
| Rush yards: median / max of last 8 | 15.5 / 64 | 33 / 56 | 38 / 59 |
| Share of team running-back carries, last 4 | 36% | 45% | 55% |
| Snap share, Weeks 12–15 | not matched in snap file | 41%, 42%, 51%, 61% | 52%, 46%, 38%, 25% |
| Vacated carries | **55%**: Chase Brown (17 and 13 carries in Weeks 14–15) | none | none |
| How the vacancy was known | Brown listed Questionable (ankle) from Dec 24, still Questionable at 10:37 AM PT; absent from every sampled play | n/a | n/a |
| Spread and total (closing file) | Cincinnati −9.5, 53.5 | Minnesota −7, 41.5 | same |
| Opponent, running-back rush yards allowed, last 6 | 110.8 a game, 4.59 a carry (league mean 92.4) | 89.2 a game, 3.36 a carry | same |
| Line continuity (top-5 linemen who played last game) | 5 of 5 | 5 of 5 | 5 of 5 |
| Roof and weather | roof field blank in the file (scored as outdoor); no wind or temperature reading | dome | dome |
| Dabble line, 7:34 AM PT | over 22.5; no-vig 52%; production model 40.5% | none logged | over 43.5; no-vig 58%; production 34.5% |
| Kalshi standard ladder, 10:25 AM PT (bid/ask) | 25+ 52/54¢, 50+ 20/23¢, 80+ 6/9¢, 100+ 1/8¢ | 25+ 64/66¢, 50+ 26/27¢, 90+ 3/7¢ | 25+ 79/81¢, 50+ 44/45¢, 100+ 6/8¢ |
| Tape result | about 17 sampled carries, roughly 104 yards, 1 rushing TD; final 41–23 | about 53–56 yards on 8–9 sampled carries, mid third quarter | about 31 yards on 8 sampled carries, mid third quarter |

Reading the table:

- **Perine had four of the six conditions in the brief**: vacated carries, a heavy favourite, a weak run defence and a healthy line. The file carries no weather reading for the game. His own trailing usage was falling (3 carries in Week 15), which is why a trailing-stats model rated him at 29 yards.
- **The Vikings backs had one**: Minnesota was a 7-point home favourite. Washington's run defence was better than average, there was no vacancy, and Mason's snap share had fallen for three straight weeks while Jones's rose.
- The tape is a 45-second sample. One of Perine's 1-yard runs may be the same play reported twice, and unsampled carries are missing, so the official line is not on disk. CLA-037 separately recorded his 80+ leg at a 0.995 mid at 2:16 PM PT.

### 3.2 Detector output for the three backs [C]

Model trained on 2020–2025 only. M0 uses trailing stats; M1 adds context without the inactive list; M2 adds vacancy.

| Back | Model | Mean | 25+ | 40+ | 50+ | 60+ | 75+ | 100+ | 125+ |
|---|---|---|---|---|---|---|---|---|---|
| Perine | M0 | 29.5 | 42.5% | 23.3% | 16.3% | 11.4% | 6.4% | 1.6% | 0.5% |
| Perine | M1 (Brown plays) | 38.7 | 60.5% | 40.1% | 27.4% | 19.4% | 10.5% | 4.1% | 2.2% |
| Perine | **M2 (Brown out)** | **54.0** | **82.9%** | **63.5%** | **53.0%** | **40.5%** | **25.3%** | **12.3%** | **4.0%** |
| Jones | M0 / M2 | 38.4 / 42.1 | 60.0 / 63.1% | 41.7 / 44.2% | 31.0 / 32.4% | 22.0 / 23.6% | 11.8 / 14.0% | 4.6 / 5.4% | 1.5 / 2.4% |
| Mason | M0 / M2 | 45.2 / 42.4 | 70.6 / 63.4% | 50.9 / 44.2% | 38.1 / 33.0% | 26.5 / 24.3% | 15.8 / 14.2% | 7.6 / 5.5% | 4.1 / 2.4% |

- With Brown out, Perine's 50+ was a coin flip against a 23¢ ask and his 25+ was 83% against 54¢. Inside M2 the vacancy terms contribute 18.4 yards to his mean, the spread 3.2, and the Colts' run defence 2.2 more than a league-average defence would.
- The market did not know Brown's status at 10:25 AM PT. The usable form is a blend, `P = (1 − q)·M1 + q·M2`, with q the chance the Questionable teammate sits. q was not measured here (§11, pull 2). After inactives (about 90 minutes before kickoff) q is 0 or 1.
- Perine-like history: a fresh vacancy of 40% or more, own share 25–50%, team favoured by 3 or more. 26 games in 2022–2026 averaged 68.2 yards on 15.3 carries; 24 cleared 25, 14 cleared 50, 10 cleared 75 and 7 cleared 100. The count is small.
- Neither Vikings back was a breakout candidate or an 87% floor at 25+. The ticket legs CLA-037 lists (Jones 20+ at a 76.5¢ mid, Mason 25+ at 78¢) sit near 63% on the detector at 25+.

### 3.3 Was the vacancy knowable? [C]

In 2026, 97 team-games had a back with 20% or more of the previous four games' carries absent:

| Status on that week's report | Count | When it is known |
|---|---|---|
| Out or Doubtful | 37 | final report, one to two days ahead |
| Not on the report (injured reserve, released, traded, suspended) | 44 | roster status, days ahead |
| Questionable | 11 | inactive list, about 90 minutes before kickoff |
| On the report, no game status captured | 5 | unclear |

About 84% of lead-back absences were knowable at least a day ahead. The Perine case belongs to the 11% that resolve only at inactives.

## 4. Feature definitions

All windows end before the game being predicted. "Team window" is the team's previous four games of the same season. A player is eligible with at least four prior games in this or the previous season and a last-four average of 3+ carries (backs) or 3+ targets (receivers and tight ends).

| Feature | Definition | Markets |
|---|---|---|
| `m8`, `md8`, `mx8` | mean, median and max of the stat over the player's last 8 games | all |
| `vol4`, `vol8` | carries (backs) or targets (receivers) per game, last 4 and last 8 | all |
| `sh4` | player's carries ÷ team running-back carries, or targets ÷ team targets, over the team window (missed games count as zero) | all |
| `sn1`, `snt` | offensive snap share last game; last game minus the mean of the three before | all |
| `eff` | shrunk yards per carry `(Σyds + 129)/(Σcar + 30)` or per target `(Σyds + 156)/(Σtgt + 20)`, last 8 | yards |
| `adot` | air yards ÷ targets, last 8 | receiving |
| `fav`, `tot` | spread from the team's side (positive = favoured) and game total | all |
| `dopp`, `deff` | opponent's running-back rush yards allowed per game and per carry, or receiving yards allowed per game, last 6 same-season games | all |
| `olc` | how many of the team's five most-used linemen (season to date, excluding last game) played 50%+ of snaps last game | rushing |
| `windy`, `indoor` | wind ≥ 15 mph; dome or closed roof | all |
| `vac` | summed team-window share of teammates absent today, counting only shares ≥ 10% (carries) or ≥ 8% (targets) | all |
| `vb` | `sh4 × vac / max(0.2, 1 − vac)`: the share the player inherits if vacated work is split in proportion | all |
| `vacf`, `vbf` | the same, restricted to teammates who played the previous game ("fresh") | all |
| "Smash" line | `ceil(1.5 × md8 + 10)` yards, or `ceil(1.5 × md8 + 2)` receptions. `md8` stands in for the normal line because no historical lines were readable | all |

Not strictly prior, and flagged as such: `vac`/`vacf` use who actually dressed (the inactive list), and `windy` uses game-time readings (a forecast replaces it live). The spread is the closing number.

## 5. Model

1. **Mean.** Ordinary least squares of the stat on the features, refit for each test season on all earlier seasons.
2. **Shape.** Training rows are cut into eight equal-count buckets by fitted mean. Each bucket stores the sorted ratios `actual ÷ fitted mean`. This keeps the right skew and the changing spread without assuming a distribution.
3. **Rung probability.** `P(X ≥ k) = share of the bucket's ratios ≥ (k − 0.5)/mean`, with half-count smoothing. Without the half-unit correction every receptions rung was under-predicted by 5 to 9 points; with it the pooled gap is 0.4 points.
4. **Three nested models.** M0: `m8, md8, vol4, mx8`. M1: adds everything except vacancy. M2: adds `vac, vb, vbf`. M1 is what can be served before inactives; M2 after.

2026-fold rushing coefficients (yards): share 19.5 per unit; last snap share 10.7; snap trend 7.3; spread 0.34 per point; opponent yards allowed 0.117 per yard; opponent yards per carry 0.87; line continuity 0.52 per lineman; total −0.004; wind −0.56; `vac` 15.0; `vb` 23.5; `vbf` −1.1.

```python
# Prototype port of the executed jq logic. NOT RUN in this session (Python was refused).
import numpy as np, pandas as pd

def fit_fold(train: pd.DataFrame, cols: list, target: str, mu_min: float, k: int = 8) -> dict:
    X = np.column_stack([np.ones(len(train))] + [train[c].to_numpy(float) for c in cols])
    y = train[target].to_numpy(float)
    beta = np.linalg.solve(X.T @ X + 1e-6 * np.eye(X.shape[1]), X.T @ y)
    mu = np.clip(X @ beta, mu_min, None)
    order = np.argsort(mu, kind="stable")
    edges = [(len(mu) * j) // k for j in range(k + 1)]
    return {"beta": beta, "cols": cols, "mu_min": mu_min,
            "cuts": np.array([mu[order[edges[j]]] for j in range(1, k)]),
            "ratios": [np.sort(y[order[edges[j]:edges[j + 1]]] / mu[order[edges[j]:edges[j + 1]]])
                       for j in range(k)]}

def rung_probs(model: dict, row: pd.Series, rungs: list) -> tuple:
    x = np.r_[1.0, row[model["cols"]].to_numpy(float)]
    mu = max(float(x @ model["beta"]), model["mu_min"])
    r = model["ratios"][int(np.sum(model["cuts"] <= mu))]
    probs = {k: (len(r) - np.searchsorted(r, (k - 0.5) / mu - 1e-9, side="left") + 0.5) / (len(r) + 1)
             for k in rungs}
    return mu, probs
# mu_min: 5.0 for yards, 0.5 for receptions. Null imputations: snt 0, sn1 0.55, fav 0, tot 44,
# dopp 92 (rush) / 237 (receiving), deff 4.2, olc 4, wind 0. Walk forward: train on seasons < S.
```

## 6. Walk-forward evaluation [C]

Test seasons 2022, 2023, 2024, 2025, 2026; training rows 6,142 (backs) and 11,790 (receivers) for the last fold. "Base" is the training-set frequency of the rung. The last column is Brier(M2) − Brier(M0) with a week-clustered standard error; negative is better.

### 6.1 Rushing yards (n = 5,182)

| Rung | Hit | Mean P (M2) | Brier base | M0 | M1 | M2 | M2 − M0 (SE) |
|---|---|---|---|---|---|---|---|
| 25+ | 62.9% | 63.0% | .2335 | .1793 | .1746 | .1710 | −.0083 (.0013) |
| 40+ | 46.9% | 46.6% | .2491 | .1924 | .1880 | .1851 | −.0073 (.0014) |
| 50+ | 37.2% | 37.3% | .2336 | .1848 | .1794 | .1765 | −.0083 (.0011) |
| 60+ | 29.2% | 29.2% | .2068 | .1693 | .1647 | .1621 | −.0072 (.0010) |
| 75+ | 19.2% | 19.2% | .1553 | .1340 | .1312 | .1289 | −.0050 (.0008) |
| 100+ | 9.3% | 9.2% | .0841 | .0772 | .0763 | .0756 | −.0016 (.0004) |
| 125+ | 3.7% | 4.2% | .0353 | .0336 | .0336 | .0336 | −.0000 (.0002) |
| Smash | 19.1% | 19.9% | .1547 | .1460 | .1424 | .1388 | −.0072 (.0009) |

Vacancy alone (M2 − M1) is worth −.0037 (.0008) at 25+, −.0023 (.0004) at 75+ and −.0007 (.0003) at 100+.

### 6.2 Receiving yards and receptions (n = 9,780)

| Market | Rung | Hit | Mean P (M2) | Brier base | M0 | M2 | M2 − M0 (SE) |
|---|---|---|---|---|---|---|---|
| Rec yards | 15+ | 77.6% | 76.5% | .1739 | .1572 | .1545 | −.0027 (.0008) |
| | 25+ | 64.0% | 63.1% | .2307 | .2012 | .1971 | −.0041 (.0007) |
| | 40+ | 46.3% | 45.8% | .2488 | .2148 | .2105 | −.0044 (.0007) |
| | 50+ | 36.2% | 35.5% | .2309 | .1986 | .1948 | −.0038 (.0006) |
| | 75+ | 18.2% | 17.8% | .1491 | .1320 | .1303 | −.0017 (.0004) |
| | 100+ | 8.2% | 8.2% | .0755 | .0693 | .0688 | −.0005 (.0002) |
| | 125+ | 3.5% | 3.4% | .0335 | .0318 | .0316 | −.0002 (.0001) |
| | Smash | 20.1% | 19.9% | .1606 | .1528 | .1501 | −.0028 (.0005) |
| Receptions | 2+ | 78.7% | 78.0% | .1674 | .1497 | .1463 | −.0034 (.0006) |
| | 3+ | 61.9% | 60.8% | .2359 | .2012 | .1970 | −.0042 (.0008) |
| | 4+ | 45.6% | 45.3% | .2482 | .2074 | .2032 | −.0042 (.0008) |
| | 5+ | 31.7% | 31.3% | .2166 | .1812 | .1778 | −.0034 (.0006) |
| | 6+ | 21.0% | 20.6% | .1661 | .1413 | .1393 | −.0020 (.0004) |
| | 8+ | 7.8% | 8.1% | .0723 | .0656 | .0649 | −.0007 (.0002) |
| | 10+ | 2.5% | 2.7% | .0246 | .0235 | .0233 | −.0003 (.0001) |

For receivers nearly all of the gain is in M1. Vacated targets add −.0006 (.0002) at 25+ yards and nothing at 100+.

### 6.3 Calibration, M2, pooled over the seven fixed rungs

Rows within a player-game are correlated, so the counts overstate independent evidence.

| Predicted bin | Rush: n, mean P → hit | Rec yards: n, mean P → hit | Receptions: n, mean P → hit |
|---|---|---|---|
| 0.05–0.10 | 4,442, 7.3% → 6.7% | 5,935, 7.2% → 7.6% | 6,109, 7.4% → 7.8% |
| 0.10–0.20 | 5,902, 14.3% → 13.8% | 8,040, 14.9% → 15.2% | 7,189, 14.6% → 14.8% |
| 0.20–0.30 | 3,657, 25.1% → 24.7% | 6,476, 25.1% → 24.9% | 6,345, 24.5% → 25.0% |
| 0.50–0.60 | 2,159, 55.0% → 53.9% | 5,278, 54.7% → 56.0% | 4,987, 53.5% → 53.9% |
| 0.80–0.87 | 1,174, 83.0% → 84.2% | 3,504, 83.1% → 83.5% | 2,381, 83.6% → 83.5% |
| 0.87–0.93 | 916, 89.7% → 89.5% | 2,492, 89.9% → 91.0% | 3,681, 90.2% → 90.4% |
| 0.93–0.97 | 493, 94.3% → 93.3% | 1,284, 95.2% → 94.0% | 470, 96.1% → 93.0% |
| 0.97+ | 2 | 138, 97.5% → 95.7% | 713, 97.4% → 97.9% |
| Mean absolute gap, all 14 bins | 0.5 points (36,274) | 0.6 points (68,460) | 0.4 points (68,460) |

The top bins run 1 to 3 points hot for receiving yards and for receptions at 0.93–0.97. Cap served probabilities at 0.93 until that is fixed.

### 6.4 Breakout tiers

Tiers use the 100+ yard rung (8+ for receptions).

| Set | Rush: n, hit (M0 said / M2 said) | Rec yards: n, hit (M0 / M2) | Receptions 8+: n, hit (M0 / M2) |
|---|---|---|---|
| All | 5,182, 9.3% | 9,780, 8.2% | 9,780, 7.8% |
| Tier A: M2 ≥ 25% | 322, **33.9%** (30.0 / 33.5%) | 446, **32.3%** (30.3 / 32.6%) | 676, **32.4%** (33.8 / 33.8%) |
| Tier B: 15–25% | 849, 19.2% (16.8 / 19.0%) | 1,510, 18.8% (18.0 / 18.8%) | 1,133, 17.9% (18.4 / 19.7%) |
| Below 5% | 2,509, 2.1% (3.1 / 2.2%) | 5,244, 2.4% (3.0 / 2.3%) | 5,500, 2.3% (2.5 / 2.0%) |
| **UP**: M2 − M0 ≥ 5 points and M2 ≥ 1.5 × M0 | 329, **17.3%** (8.0 / 16.3%) | 224, 12.9% (8.6 / 15.8%) | 195, 19.5% (10.5 / 18.2%) |
| **DOWN**: M0 − M2 ≥ 5 points and M2 ≤ 0.67 × M0 | 274, 9.1% (14.6 / 6.6%) | 462, 7.8% (13.3 / 6.0%) | 240, 6.7% (15.1 / 7.5%) |
| Fresh vacancy ≥ 30%, own share ≥ 25% | 155, **19.4%** (7.4 / 13.5%) | 15, too few | 15, too few |

- Tier A is mostly established workhorses; both models find them. The detector's own contribution is the UP and DOWN sets, where the trailing model is wrong by a factor of about two in each direction.
- On the smash line the UP set hit 41.8% for rushing (450 games; M0 20.9%, M2 39.4%) and 32.3% for receiving yards (368; M0 18.8%, M2 30.9%).
- In the fresh-vacancy cell the detector still under-reacts: 19.4% realised against 13.5% predicted at 100+ (z ≈ 1.9), and 34.8% against 27.9% at 75+. §8 adds a cell correction to test in shadow.
- At 125+ the top tier is over-confident (37 games, 18.9% hit against 29.4% predicted). Do not serve a 125+ probability above 20%.
- 2026 only: 27 fresh-vacancy flags, 7 at 100+ (Jones Week 2, Warren, Gordon, Taylor, Charbonnet, Gibbs, Wilson).

## 7. Which pre-game conditions held up [C]

Realised yards ÷ M0 mean, and the 100+ rate against M0's number.

| Condition | Rush: n, ratio, 100+ (M0) | Rec yards: n, ratio, 100+ (M0) |
|---|---|---|
| No vacancy | 3,703, 0.96, 8.6% (9.8%) | 5,994, 0.98, 8.2% (8.9%) |
| Vacancy 20–40% | 436, 1.11, 12.4% (7.9%) | 927, 1.09, 9.0% (6.8%) |
| Vacancy ≥ 40% | 426, **1.37**, 8.9% (4.2%) | 86, 1.18, 7.0% (5.0%) |
| Fresh ≥ 30% and share ≥ 25% | 155, **1.46**, 19.4% (7.4%) | 15, too few |
| Underdog by 3.5+ | 1,508, 0.94, 6.9% (8.6%) | 2,896, 0.98, 6.8% (7.4%) |
| Favoured by 7+ | 697, 1.08, 11.6% (10.0%) | 1,256, 1.04, 9.5% (9.5%) |
| Opponent allows little (< 80 rush / < 215 rec) | 1,323, 0.92, 6.7% (9.2%) | 2,483, 0.98, 7.5% (8.4%) |
| Opponent allows a lot (> 105 / > 260) | 1,258, **1.11**, 11.3% (9.1%) | 1,701, 1.04, 8.4% (8.3%) |
| Snap share up 10+ points | 1,249, **1.10**, 11.6% (9.1%) | 2,222, 1.06, 7.3% (6.9%) |
| Snap share down 10+ points | 1,213, 0.90, 6.6% (8.6%) | 2,134, 0.93, 6.6% (6.8%) |
| Line continuity ≤ 3 of 5 | 969, 0.99, 9.3% (8.2%) | 1,800, 0.98, 7.4% (8.2%) |
| Line continuity 5 of 5 | 1,688, 1.02, 9.5% (9.7%) | 3,100, 1.03, 8.2% (8.2%) |
| Wind ≥ 15 mph (2022–25) | 257, 0.99, 7.8% (9.6%) | 462, **0.89**, 7.8% (8.4%) |
| Total ≥ 48 | 1,082, 1.01, 10.6% (9.9%) | 2,060, 1.05, **11.2%** (9.9%) |
| Total ≤ 40 | 891, 1.01, 8.2% (8.1%) | 1,609, 0.95, 5.6% (6.9%) |

- **Held up for rushing:** vacancy (by far the largest), opponent run defence, rising snap share, being favoured.
- **Did not hold up for rushing:** game total, wind, and line continuity as measured from snap counts. The continuity proxy is crude; PFF run-block grades are the better input and cannot be backtested from one snapshot.
- **Receivers:** rising snap share, high totals, soft pass defences and domes help; wind of 15 mph or more cuts yards by 11%. Trailing teams' receivers did not beat their baseline.

## 8. Detector rules [H, built on §6–7]

Thresholds are on the walk-forward probabilities.

| Flag | Rule | Backtest support |
|---|---|---|
| `BREAKOUT_A` | P(100+ yards) or P(8+ receptions) ≥ 0.25, served value capped at 0.35 | 32–34% hit, n = 322 / 446 / 676 |
| `BREAKOUT_B` | 0.15–0.25 | 18–19% hit |
| `CONTEXT_UP` | M2 − M0 ≥ 0.05 and M2 ≥ 1.5 × M0 at the 75+, 100+ or smash rung | rush 100+: 17.3% vs 8.0% trailing |
| `CONTEXT_DOWN` | M0 − M2 ≥ 0.05 and M2 ≤ 0.67 × M0 | rush 100+: 9.1% vs 14.6% trailing |
| `FRESH_VACANCY` | `vacf` ≥ 0.30 and `sh4` ≥ 0.25, backs only | 19.4% at 100+, 80.0% at 25+, n = 155 |
| `VACANCY_PENDING` | a teammate with team-window share ≥ 0.20 is Questionable or Doubtful | serve M1 and M2 side by side; no leg until inactives |
| `FLOOR_OK` | M2 P(rung) ≥ 0.87 at the leg's rung, served value capped at 0.93 | 90.9–92.2% hit (§8.1) |

Fresh-vacancy correction to test in shadow: in the `FRESH_VACANCY` cell serve `p + w·(cell hit rate − cell mean p)` with `w = n/(n + 200)` and both terms from seasons before the slate. At 100+ today that is 13.5% + 0.44 × 5.9 points ≈ 16.1%.

### 8.1 Floor legs for `*PROT` YES

Legs the detector rates 87%+ (pooled over rungs):

| Market | M2 ≥ 0.87: legs, mean P → hit | 0.87–0.93 | 0.93+ | M0 ≥ 0.87: legs → hit | Only M2 qualifies | Only M0 qualifies (M0 said → hit) |
|---|---|---|---|---|---|---|
| Rush yards | 1,411, 91.3% → **90.9%** | 916 → 89.5% | 495 → 93.3% | 1,015 → 91.2% | 492 → 89.0% | 96 (88.5% → 85.4%) |
| Rec yards | 3,914, 91.9% → **92.2%** | 2,492 → 91.0% | 1,422 → 94.2% | 3,995 → 91.6% | 542 → 90.4% | 623 (89.0% → 87.2%) |
| Receptions | 4,864, 91.8% → **91.7%** | 3,681 → 90.4% | 1,183 → 95.9% | 4,572 → 91.4% | 843 → 87.9% | 551 (88.4% → **83.5%**) |

- By season the 87%+ rush set hit 89.3%, 90.5%, 90.4%, 90.4% and 94.1%. Almost all of these legs are the 25+ rush, 15+ and 25+ receiving-yard, and 2+ and 3+ reception rungs.
- Receptions floors that only the trailing model liked hit 83.5% (z ≈ 3 below its own number). That is a usable floor veto. The rushing and receiving-yard versions point the same way but are within noise.
- Fresh-vacancy floors hit 93.2% (74 rush legs). A breakout flag does not make a floor less safe.

How the selector uses it, with the standing rules:

1. A YES player prop enters a Kalshi ticket only as a `*PROT` market. If no `*PROT` market exists at the rung, or its book is wider than 4¢ (CLA-072 §6.1), **take a different player**; never the unprotected twin.
2. Require `FLOOR_OK` on M2. With `VACANCY_PENDING`, require it on both M1 and M2, or wait for inactives.
3. One back per backfield per ticket (CLA-037 rule C2). The detector's `sh4` identifies the pair.
4. **If the chosen rung is at its exposure cap, move to the next player in the ranking. Do not move the same player to a tighter rung.**
5. NO-side ceilings: refuse a NO at rung k when M2 P(X ≥ k) > 0.13, and refuse any NO on a player carrying `FRESH_VACANCY`, `CONTEXT_UP` or `VACANCY_PENDING`. Perine 60+ NO would have been 80.6% on M1 and 59.5% on M2.

Dec 26 as a worked example: Perine 25+ was not a floor in either state (60.5% or 82.9%); Jones 25+ (63.1%) and Mason 25+ (63.4%) were not floors; no rushing leg in those two games passed `FLOOR_OK` at the rungs modelled.

### 8.2 Dabble legs

- Dabble quotes one line per player. The detector's number for "more" is `P(X ≥ ceil(line))` from the same ratio distribution.
- Candidate rule [H]: "more" only when M2 ≥ 0.60 and the leg is not `CONTEXT_DOWN`; "less" only when M2 ≤ 0.40 and the leg has none of `CONTEXT_UP`, `FRESH_VACANCY`, `VACANCY_PENDING`.
- **A slip is always exactly 16 legs.** The detector ranks candidates; it never shortens or lengthens a slip. If fewer than 16 legs qualify across the six core sports, no slip is built from these rules.
- Dec 26: Perine over 22.5 reads about 63% on M1 and about 85% on M2 (interpolated between rungs) against a 52% no-vig price; it qualifies only after Brown is inactive. Mason over 43.5 reads about 40% against 58% no-vig, so no "more" leg, and with the market that far above the model, no "less" leg either until the market test in §10 is passed.

## 9. Shadow output schema

One JSON line per player, market and run, appended to `research/nfl_specialist/shadow_logs/breakout_nfl_shadow.jsonl`.

```json
{
  "schema": "breakout_nfl_shadow_v1", "shadow_only": true,
  "run_at_pt": "2026-12-27T09:05:00-08:00", "kickoff_utc": "2026-12-27T18:00:00Z",
  "game_id": "2026_16_CLE_BAL", "player_id": "00-0000000", "player": "…", "team": "BAL", "opp": "CLE",
  "market": "rush_yds",
  "state": "PRE_INACTIVES",
  "features": {"m8": 0, "md8": 0, "mx8": 0, "vol4": 0, "sh4": 0, "sn1": 0, "snt": 0, "fav": 0, "tot": 0,
               "dopp": 0, "deff": 0, "olc": 0, "windy": 0, "indoor": 0, "vac": 0, "vacf": 0},
  "feature_asof": {"stats_max_week": 15, "snaps_max_week": 15, "line_ts": "…", "injury_ts": "…", "weather_ts": "…"},
  "pending_teammates": [{"player": "…", "share": 0.55, "status": "Questionable"}],
  "mu": {"m0": 29.5, "m1": 38.7, "m2": 54.0},
  "rungs": [25, 40, 50, 60, 75, 100, 125],
  "p_m0": [], "p_m1": [], "p_m2": [], "p_served": [],
  "smash_line": 34, "p_smash": 0.687,
  "flags": ["FRESH_VACANCY", "CONTEXT_UP"],
  "floor_ok_rungs": [], "no_veto_rungs": [40, 50, 60, 75],
  "venue_legs": [{"venue": "Kalshi", "ticker": "…PROT…", "is_prot": true, "side": "yes", "rung": 25,
                  "bid": 0.52, "ask": 0.54, "p_served": 0.829, "eligible": false, "reason": "below 0.87"},
                 {"venue": "Dabble", "line": 22.5, "side": "more", "no_vig": 0.52, "p_served": 0.85}],
  "stake_usd": 0.00, "result": null, "actual": null, "model_fold": "train<2026"
}
```

`state` is `PRE_INACTIVES` (serve M1, list M2 as the scenario) or `POST_INACTIVES` (serve M2). `p_served` applies the 0.93 floor cap, the 0.35 tier-A cap and the fresh-vacancy correction. Grade `result` from the weekly stat file, never from the sampled tape.

## 10. Promotion criteria

Shadow first, **$0.00** staked. Every gate must pass.

| Gate | Requirement |
|---|---|
| G1 Market test | Join `p_served` to pre-game asks (Kalshi capture, Dabble no-vig, historical closes once readable). On 300+ priced legs over 4+ slate-weeks, Brier(detector) ≤ Brier(market) with the week-clustered 95% interval excluding a detector deficit above 0.002. Until then the detector may veto legs but may not add them |
| G2 Floor calibration | 150+ forward `FLOOR_OK` legs; hit rate within 3 points of mean `p_served` and at least 88% |
| G3 Flag lift | 60+ forward `CONTEXT_UP` or `FRESH_VACANCY` legs at the 75+ or smash rung; hit rate above the M0 number by 5+ points |
| G4 Production baseline | Lower Brier than the production `p_served` in `p_nfl_shadow.jsonl` on the same legs, 300+ legs, interval excluding zero |
| G5 Timing | Every feature timestamp at least 60 minutes before kickoff for `PRE_INACTIVES` rows; vacancy inputs match the official inactive list on 95%+ of `POST_INACTIVES` rows |
| G6 Rule audit | 100% of emitted Kalshi YES legs are `*PROT`; every emitted Dabble slip has 16 legs; zero same-backfield pairs |

After the gates: canary of at most **$2.00** per ticket and **$10.00** per slate on tickets whose composition changed because of a detector flag, for four slate-weeks, then review. Kill switch: two consecutive slate-weeks with `FLOOR_OK` hit rate below 85% on 40+ legs, or any G6 breach.

With two regular-season weeks and the playoffs left, G1–G4 cannot fill their sample this season. Realistic outcome: shadow through the playoffs, veto-only use in September 2027, full review after Week 6.

## 11. Data pulls

1. **Historical prop closes (G1).** Run where Python or DuckDB is allowed: `SELECT event_id, commence_time, bookmaker, market, player, point, outcome, price FROM read_parquet('data/odds_api_historical/event_odds/sport=nfl/kind=*/*.parquet') WHERE market LIKE 'player_rush_yds%' OR market LIKE 'player_reception_yds%' OR market LIKE 'player_receptions%'`. If no rows return, request Odds API historical event odds for `player_rush_yds`, `player_rush_yds_alternate`, `player_reception_yds`, `player_reception_yds_alternate`, `player_receptions`, `player_receptions_alternate` at kickoff minus 5 minutes for 2023–2026.
2. **Injury reports 2020–2025.** nflverse `injuries/injuries_{season}.csv`. Replaces participation-derived vacancy with report status and gives the Questionable-to-inactive rate q by position.
3. **Official inactives.** Capture each game's inactive list at kickoff minus 85 minutes into `data/raw/nfl_v4/` with a receipt.
4. **Weekly PFF snapshots.** Keep each dated folder; `offense_blocking.csv` (`grades_run_block`, position snap counts) replaces `olc`, and `receiving_summary.csv` (`routes`, `yprr`, targets per route) replaces `sn1` for receivers. First usable backtest needs about eight snapshots.
5. **2026 weather.** Temperature and wind are blank for every 2026 game in `nfl_games.csv`; fill from the `nfl_v4/weather_*` forecasts.

## 12. Limits

- **No market benchmark.** Calibration and lift are against trailing stats, not against prices. A sportsbook line already contains most of the vacancy information once a teammate is ruled out; the measured edge is largest in the window before that.
- **Vacancy is built from who touched the ball.** It equals the inactive list in most cases, but a teammate who dressed and had no touch counts as absent, and the signal is not available before inactives for Questionable players.
- **Only players with a touch have rows.** A healthy player with no carry or target is missing, which flatters floors slightly. CLA-066 measured 7 such games in 1,329 for regular receivers.
- **The Dec 26 outcomes are from a sampled tape**, not a box score, and the Minnesota game was unfinished at writing.
- **The proxy normal line is the trailing median**, not a posted line. "Smash" results will move once real lines are joined.
- **Wind effects exclude 2026**, and line health is a snap-count proxy.
- **One model family.** A linear mean with eight ratio buckets; the fresh-vacancy cell shows it still under-reacts at the tail.
- **The Python block in §5 was not executed.** The jq programs in `CLA-081_scripts/README.md` are the tested specification.
