# CLA-137 — Walk-forward validation: receiver drops, contested targets and route role

**Catalog item:** NFL-11 (`research/discovery/niche_micro_stats_catalog.md:49`). **Author:** Claude Architect, Worker 7. **Date:** 2026-12-26 (PT). **Mode:** research only; no production change, no bets, stake effect $0.

**Verdict: REJECT for live use.** Nothing in this topic improves the realised hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters in a chronological walk-forward test. The charted PFF fields themselves (drops, contested targets, slot rate) are **UNTESTED walk-forward**, because the repo holds one snapshot; on that snapshot their apparent effects fail a leak check. Four narrow items go to shadow logging at $0.

Evidence labels: **[M]** measured in this session from files on disk; **[R]** taken from an earlier report; **[C]** catalog or vendor claim, not verified here.

---

## 1. Summary

1. **The stat as catalogued cannot be backtested.** PFF `receiving_summary.csv` exists as a single season-to-date snapshot captured 2026-12-26 09:25 PT [M: `manifest.json`]. FTN drop and contested-ball charting and Next Gen separation files are not in the repo [R: CLA-066, CLA-133]. I therefore built free stand-ins ("twins") from nflverse weekly rows and snap counts, each using only games before the game predicted, and tested those on 2023–2026.
2. **Drops are not a persistent, predictable trait at the horizon we bet.** A receiver's catch rate relative to what his target depth predicts (`croe8`, the nearest free twin of drops plus contested losses) correlates only 0.07 (wide receivers) and 0.05 (tight ends) with the same quantity in his next game, and 0.18 / 0.16 from one eight-game block to the next. A full-season version that includes the game being predicted shows 0.27. That fourfold gap is the leak [M, §5].
3. **108 walk-forward tests, no net gain.** Nine twins at twelve rungs: 5 improved Brier score at t ≥ 1.96 and 6 worsened it at t ≤ −1.96; about 5 in total are expected by chance. Inside the 90%+ YES floor region: 0 of 36 improved. Inside the 90%+ NO ceiling region: 1 of 54 improved, 3 worsened [M, §7.2].
4. **Protected floors are already calibrated and no twin moves them.** YES 15+ receiving yards rated 0.90+: 94.0% hit against 94.2% expected (1,626 legs). YES 2+ receptions: 93.9% against 94.0% (1,665). No tercile of any twin differs from its expected rate by 2 standard errors [M, §7.3].
5. **The PFF snapshot looks predictive and is not.** On 2026 games PFF drop rate "predicts" −1.8 receiving yards per standard deviation (t −2.4) and −0.19 receptions (t −4.3). An equally leaky free twin shows +5.3 yards (t 6.9); the honest as-of twin shows +0.8 ± 0.9. PFF contested-target share, slot rate and route rate are null even with the leak [M, §6].
6. **Route role has two small NO-ceiling effects, both below promotion strength.** Deep-role receivers (top third by depth of target) hit their tightest 0.90+ NO receiving-yard rung 92.5% of the time against 94.0% expected (2,466 legs, below expectation in four of four seasons). Part-time receivers (bottom tenth by snap share) hit 91.4–92.0% against 93.6–94.2% (701 legs, four of four seasons). A walk-forward haircut built from these gaps improved Brier score at t 1.04 and t 1.80: right direction, not significant [M, §7.4].
7. **One tail-spread cell is worth watching.** When both teams' pass catchers have been catching below depth-expected rates (bottom third), the favourite stayed within closing spread + 21 in 318 of 328 games (97.0%) against 94.1% expected, and the rate falls to 93.7% and 92.7% in the middle and top thirds. At game level that is about 2.2 standard errors on one of twelve cells examined, and the family-level Brier gain is zero (t 0.10), so it is a shadow lead, not a booster [M, §7.6].
8. **Why floors miss.** Of 98 missed 0.90+ yardage floors, 63% were volume failures (two or fewer targets, or under 60% of usual targets) and 33% were catch shortfalls. For 2+ receptions the split is 78% / 22%. The catch-shortfall part is the part this topic addresses, and it is the part that does not persist [M, §7.10].

**Recommendation.** Change no live probability, gate or stake. Log the shadow fields in §9 at $0. Keep the weekly PFF capture that CLA-050 and CLA-118 requested; drops and contested targets become testable only from week-over-week differences of at least eight captures.

---

## 2. Question, scope and standing rules

**Question.** Does knowing a receiver's drop tendency, contested-target load or route role (slot against perimeter, full-time against part-time, shallow against deep) raise the probability that a leg we would place actually wins, or make our stated probabilities more accurate?

**Leg types examined.**

| Leg type | Definition used here |
|---|---|
| 90%+ YES floor (always `*PROT` on Kalshi) | YES 15+ receiving yards or YES 2+ receptions, model probability ≥ 0.90; also the highest rung rated ≥ 0.90 |
| Protected star floor | The same legs rated ≥ 0.95 |
| NO ceiling | NO at 75+ / 100+ yards or 6+ / 8+ receptions rated ≥ 0.90; also the tightest NO rung rated ≥ 0.90 |
| Right-tail breakout | YES 100+ yards or 8+ receptions rated ≥ 0.15; YES 75+ yards or 6+ receptions rated ≥ 0.30 |
| Tail-total / spread booster | Game legs from CLA-086/CLA-105: total ceiling, total floor, favourite ceiling, underdog-side leg, rated ≥ 0.90 |

**Scope.** NFL only; the topic does not exist for the other five core sports. No soccer, tennis, UFC or other sports appear anywhere. **Rules carried through:** every Kalshi parlay keeps Protected Picks on; every YES player prop is the `*PROT` series; a Dabble slip is exactly 16 legs; when a safer ceiling rung is at its exposure cap the builder switches to a different player and never drops to a tighter rung. Stakes are in dollars; every stake in this report is $0.

**Tooling constraint.** The runner refused Python and DuckDB. All measurements are single-line `jq` programs over CSV and JSONL files; the Python prototype beside this report was written but never executed.

---

## 3. Data on disk

| Source | Content | Seasons | Use |
|---|---|---|---|
| `data/raw/nfl_week_2020..2025.csv`, `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | nflverse weekly player rows: targets, receptions, yards, air yards, yards after catch | 2020–2026 | Source of every twin [M] |
| `CLA-081_scripts/sn.jsonl` | Offensive snap share per player-game | 2020–2026 | Snap-role twin [R] |
| `CLA-118_scripts/j2.jsonl` | 9,366 eligible WR/TE player-games per market with walk-forward rung probabilities from the CLA-081 model (`p2`), outcomes, yards per snap | test 2022–2026 | Baseline and outcomes [R] |
| `data/_guardian_paid_feeds/pff/2026-12-26/receiving_summary.csv` | 496 rows, 47 columns: drops, drop rate, contested targets and catch rate, slot / wide / inline rate, routes, route rate | one snapshot | Validity and leak test only [M] |
| `CLA-105_scripts/nfl_legs105.jsonl`, `g105.jsonl` | NFL tail-total and alternate-spread legs with walk-forward expected rates; closing total and spread | 2010–2026 | Tail-leg test [R] |
| `CLA-133_scripts/real_legs.jsonl` | 137 unique placed Kalshi NFL receiving legs, Dec 2026 | weeks 15–16 | Descriptive real-leg check [R] |

**Not on disk or not readable:** FTN charting (`is_drop`, `is_contested_ball`), Next Gen separation and cushion, PFF weekly history, drops per game from any source. ESPN play text carries no drop flag [R: CLA-128]. Dabble: 6 lines of `research/freebuff_runs/dabble_hedge_legs.csv` mention a receiving market, so there is no Dabble receiving sample [M].

**PFF snapshot facts [M].** Among the 237 receivers with ≥ 100 routes and ≥ 15 targets: 510 drops on 11,963 targets (4.3% of targets; 5.7% of catchable balls), 2,095 contested targets (17.5% of targets), contested catch rate 52.8%. A typical 8-target game therefore contains about a third of a drop and 1.4 contested targets, which bounds how much either can move a 15-yard or 2-catch floor.

**Sample.** 35,593 WR/TE/RB regular-season player-game rows with a target (2020–2026). Twins exist for 9,311 of the 9,366 eligible player-games (6,734 wide receiver, 2,577 tight end); the snap twin is missing for a further 109. Add-on tests use 7,381 player-games per market in test seasons 2023–2026 (1,936 / 1,927 / 1,891 / 1,627).

---

## 4. Feature definitions

A **twin** is a stand-in for a charted stat, built from free box-score data so that it can be computed as of any past date.

**Window.** The player's last 8 regular-season games with at least one target, strictly before the game predicted, from the current or previous season. Required: ≥ 4 games and ≥ 15 targets.

**Expected rates (frozen on 2020–2021, before any test season).** For each position and each of seven bins of a game's depth of target (air yards ÷ targets; edges 2, 5, 8, 11, 14, 18 yards): catch rate and yards after catch per reception, shrunk to the position mean with 20 targets / 10 receptions [M].

| Depth bin (yards) | < 2 | 2–5 | 5–8 | 8–11 | 11–14 | 14–18 | 18+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| WR expected catch rate | 0.816 | 0.747 | 0.702 | 0.654 | 0.613 | 0.563 | 0.479 |
| TE expected catch rate | 0.779 | 0.749 | 0.685 | 0.659 | 0.596 | 0.527 | 0.498 |
| WR expected YAC per catch | 7.10 | 5.01 | 4.25 | 4.33 | 4.06 | 4.02 | 4.25 |
| TE expected YAC per catch | 6.39 | 5.25 | 4.65 | 4.28 | 4.24 | 3.99 | 3.80 |

**Twins.**

| Name | Formula over the window | Stands in for |
|---|---|---|
| `croe8` | (Σ receptions − Σ targets × expected catch rate) ÷ (Σ targets + 30) | Drops plus contested losses plus uncatchable balls (catch rate over depth-expected) |
| `qcroe8` | The same quantity for the player's team-mates (WR, TE, RB) in the same games | Quarterback accuracy and scheme |
| `crel8` | `croe8` − `qcroe8` | The receiver's own share of the shortfall: drops and contested losses with the passer removed |
| `yacoe8` | (Σ YAC − Σ receptions × expected YAC) ÷ (Σ receptions + 15) | Open against contested catches (a contested catch rarely gains after the catch) |
| `adot8` | Σ air yards ÷ Σ targets | Depth role: slot / underneath against perimeter / deep |
| `ctw8` | z(`adot8`) − 0.5·z(`yacoe8`) − 0.5·z(`croe8`), z-scored within position on 2022 rows | Composite contested-target profile |
| `snsh8` | Mean offensive snap share over window games with a snap row (≥ 3) | Route participation: full-time against part-time |
| `snmin4` | Minimum snap share over the last 4 such games | Role stability |
| `croe8 × adot8` | Product of the two standardised values | Deep targets with poor catch rate |

Controls and canaries: `ypsn8` (yards per snap, the one feature CLA-118 kept), `f_croe` (the `croe` formula over the whole season **including** the game predicted and later games — a deliberate leak), `act_croe` (same-game value — an oracle that shows the ceiling).

**Distribution [M].** WR: `croe8` mean −0.003, SD 0.046; `crel8` SD 0.054; `yacoe8` SD 1.01 yards; `adot8` mean 10.8, SD 3.1; `snsh8` mean 0.72, SD 0.16. TE: `croe8` mean 0.013, SD 0.042; `adot8` 6.7 ± 2.0; `snsh8` 0.69 ± 0.15.

---

## 5. Do the twins measure the charted stats, and do they persist?

### 5.1 Validity against the PFF snapshot [M]

Each player's as-of twin before his last 2026 game against his PFF season value (126 wide receivers, 48 tight ends; contested catch rate on the 101 / 39 with ≥ 5 contested targets).

| PFF field | Twin | r (WR) | r (TE) |
|---|---|---:|---:|
| Drop rate | `croe8` | −0.24 | −0.28 |
| Drop rate | `crel8` | −0.21 | −0.31 |
| Drop rate | `f_croe` (full season) | −0.41 | −0.52 |
| Caught % | `croe8` / raw catch rate | 0.69 / 0.86 | 0.69 / 0.72 |
| Contested catch rate | `croe8` / `f_croe` | 0.44 / 0.55 | 0.36 / 0.49 |
| Contested-target share | `adot8` | 0.43 | 0.53 |
| Contested-target share | `ctw8` | 0.43 | 0.50 |
| Contested-target share | `yacoe8` | −0.14 | −0.35 |
| Slot rate | `adot8` | −0.56 | +0.54 |
| Wide rate / inline rate | `adot8` | +0.58 / −0.09 | +0.28 / −0.57 |
| Routes per game | `snsh8` | 0.83 | 0.73 |
| Route rate | `snsh8` | −0.01 | 0.00 |
| Targets per route | targets per snap (`tpsn8`) | 0.89 | 0.72 |
| Depth of target | `adot8` | 0.93 | 0.88 |

Reading:

- **Depth role and route participation are well covered.** `adot8` reproduces PFF depth (0.93) and separates slot from perimeter wide receivers (−0.56 / +0.58) and inline from detached tight ends. `snsh8` tracks routes per game (0.83).
- **PFF `route_rate` is not route participation.** It averages 93.7 for wide receivers and 83.7 for tight ends and has zero correlation with snap share: it is the share of the player's own pass snaps on which he ran a route instead of blocking. A port that reads it as "share of team dropbacks" would be wrong. Use `routes ÷ games`.
- **Drops are only weakly covered.** The box twin shares about 6–8% of its variance with PFF drop rate as of game day and 17–27% over a full season. Within PFF, drop rate is unrelated to contested-target share (0.04 / −0.11), so the two are separate traits and the catalog's single composite is not justified.
- **The contested composite adds nothing to depth.** `ctw8` matches contested share no better than `adot8` alone.

So the route-role half of the topic is genuinely tested below; the drop and contested halves are tested through a weak twin, and a null there is weaker evidence. §6 closes that gap with the leak comparison.

### 5.2 Persistence [M]

| Quantity | Next game on as-of twin (WR / TE) | Next 8-game block on previous block (WR 856 pairs / TE 315) |
|---|---:|---:|
| Catch rate over expected (`croe`) | 0.068 / 0.051 | 0.179 / 0.155 |
| Receiver-specific part (`crel`) | 0.043 / 0.017 | – |
| Raw catch rate | 0.069 / 0.051 | 0.352 / 0.189 |
| YAC over expected (`yacoe`) | 0.148 / 0.131 | 0.348 / 0.321 |
| Depth of target | – | 0.643 / 0.488 |
| Targets per game | – | 0.688 / 0.626 |
| **Leak canary: full-season `f_croe` on the same game** | **0.271 / 0.269** | – |

Catch efficiency is mostly noise at an eight-game horizon; removing the depth component makes it less persistent (0.35 raw → 0.18 adjusted for wide receivers), which says most of the stable part of catch rate is role, not hands. Role (depth, volume) persists strongly. `croe8` also correlates 0.54 / 0.50 with yards per snap and 0.32 / 0.23 with the model mean, so what little it carries is largely already in the baseline.

---

## 6. Snapshot leak test [M]

2026 player-games joined to the PFF snapshot (1,547 rows, 174 players). Outcome: actual minus the walk-forward model mean. Each cell is the change per one standard deviation of the feature (standardised within position), with a game-clustered standard error.

| Feature | Kind | Receiving yards | t | Receptions | t |
|---|---|---:|---:|---:|---:|
| PFF drop rate | snapshot | −1.81 ± 0.77 | −2.4 | −0.19 ± 0.04 | −4.3 |
| PFF contested catch rate | snapshot | +2.44 ± 0.70 | 3.5 | +0.22 ± 0.05 | 4.8 |
| PFF caught % | snapshot | +3.06 ± 0.74 | 4.2 | +0.26 ± 0.05 | 5.4 |
| PFF yards per route run | snapshot | +8.33 ± 0.92 | 9.0 | +0.37 ± 0.06 | 6.5 |
| PFF contested-target share | snapshot | +0.93 ± 0.75 | 1.3 | +0.04 ± 0.05 | 0.8 |
| PFF slot rate | snapshot | −0.48 ± 0.77 | −0.6 | +0.04 ± 0.05 | 0.7 |
| PFF route rate | snapshot | +0.76 ± 0.67 | 1.1 | +0.03 ± 0.05 | 0.7 |
| **`f_croe` (free, equally leaky)** | **leak canary** | **+5.25 ± 0.77** | **6.9** | **+0.31 ± 0.05** | **6.3** |
| `croe8` | as-of | +0.80 ± 0.88 | 0.9 | −0.01 ± 0.06 | −0.1 |
| `crel8` | as-of | +0.41 ± 0.87 | 0.5 | −0.01 ± 0.06 | −0.2 |
| `ctw8` | as-of | +0.48 ± 0.76 | 0.6 | +0.02 ± 0.05 | 0.4 |
| `yacoe8` | as-of | −0.11 ± 0.83 | −0.1 | +0.06 ± 0.05 | 1.2 |
| `snsh8` | as-of | −0.50 ± 0.75 | −0.7 | −0.07 ± 0.05 | −1.4 |

The yards-per-route row reproduces CLA-118 (+8.37) [R], which confirms the join.

The same thing in hit-rate form, for 2026 floors rated 0.90+ split into thirds (low / middle / high):

| Split by | YES 15+ yards (324 legs, 93.8%) | YES 2+ receptions (311 legs, 92.9%) |
|---|---|---|
| PFF drop rate | 93.9 / 95.7 / 91.7 | 94.2 / 94.2 / 90.5 |
| PFF contested-target share | 92.4 / 92.5 / 96.4 | 92.6 / 90.1 / 96.2 |
| PFF slot rate | 97.1 / 93.6 / 90.8 | 96.8 / 93.6 / 88.9 |
| `f_croe` (free, leaky) | 88.3 / 96.3 / 96.5 | 85.3 / 96.1 / 97.2 |
| `croe8` (as-of) | 93.5 / 92.6 / 95.4 | 92.2 / 92.3 / 94.2 |

Reading:

- A backtest that joined this snapshot to this season's games would report that high-drop receivers' floors hit 2–4 points less often. The free leaky twin "finds" 8–12 points with no charting at all, because a receiver who has a bad game lowers his own season catch rate. The honest twin shows about 2 points between its low and high thirds, with a standard error near 3. The PFF drop and catch-rate effects are the outcome leaking into the feature.
- Highest contested-target share goes with **better** floors in 2026, the opposite of the "contested targets are fragile" idea.
- Slot rate is the one PFF split that is not an outcome (alignment is set before the snap). Its 6–8 point gap is 1.9–2.2 standard errors on one season and one of seven fields tried. The four-season twin does not support it: shallow-role receivers' floors hit 95.1% against 94.4% expected (§7.3). I treat it as noise until weekly captures exist.

---

## 7. Walk-forward results

**Method.** For each test season S in 2023–2026: (1) recalibrate the baseline score with a two-parameter fit on seasons before S; (2) fit one coefficient for the standardised twin on those seasons, with the recalibrated score as a fixed offset; (3) score season S. Twins are standardised within position on the training seasons. Brier score is the mean squared gap between probability and outcome (lower is better). "Gain" is baseline Brier minus new Brier in units of 10⁻⁴, so positive is better. Standard errors cluster on season-week. Rungs: 15, 25, 40, 50, 75, 100 receiving yards and 2, 3, 4, 5, 6, 8 receptions.

### 7.1 Baseline calibration, test seasons 2023–2026 [M]

| Cell | Legs | Hit | Expected | Gap ± SE | Brier |
|---|---:|---:|---:|---:|---:|
| YES 15+ yards rated 0.90+ | 1,626 | 94.0% | 94.2% | −0.2 ± 0.5 | 0.0567 |
| YES 2+ receptions rated 0.90+ | 1,665 | 93.9% | 94.0% | −0.1 ± 0.6 | 0.0564 |
| Highest yards rung rated 0.90+ | 1,626 | 92.9% | 93.1% | −0.1 ± 0.6 | 0.0659 |
| Highest receptions rung rated 0.90+ | 1,665 | 91.7% | 91.5% | +0.2 ± 0.7 | 0.0768 |
| NO 75+ yards rated 0.90+ | 2,747 | 94.0% | 94.2% | −0.3 ± 0.4 | 0.0564 |
| NO 100+ yards rated 0.90+ | 4,985 | 96.5% | 96.6% | −0.1 ± 0.3 | 0.0329 |
| NO 6+ receptions rated 0.90+ | 2,621 | 94.5% | 94.2% | +0.3 ± 0.5 | 0.0516 |
| NO 8+ receptions rated 0.90+ | 5,400 | 96.5% | 96.6% | −0.2 ± 0.3 | 0.0335 |
| Tightest NO yards rung rated 0.90+ | 6,834 | 93.7% | 94.0% | −0.3 ± 0.3 | 0.0589 |
| Tightest NO receptions rung rated 0.90+ | 6,948 | 93.7% | 93.9% | −0.2 ± 0.3 | 0.0585 |
| Breakout YES 100+ yards (rated 0.15+) | 1,360 | 22.6% | 22.5% | +0.2 ± 1.2 | 0.1727 |
| Breakout YES 8+ receptions (rated 0.15+) | 1,358 | 23.6% | 24.7% | −1.1 ± 1.1 | 0.1749 |

The baseline is calibrated everywhere, so any twin has to find structure inside calibrated cells. Floor hit rates are upper bounds: the weekly file omits a dressed player with no stat line [R: CLA-118].

### 7.2 Add-on tests, all rows (7,381 player-games per rung) [M]

Gain × 10⁻⁴ (t). Bold marks |t| ≥ 1.96.

| Receiving yards | 15+ | 25+ | 40+ | 50+ | 75+ | 100+ |
|---|---:|---:|---:|---:|---:|---:|
| Baseline hit / Brier | 78.2% / 0.1517 | 64.7% / 0.1961 | 46.6% / 0.2114 | 36.4% / 0.1959 | 18.2% / 0.1306 | 8.2% / 0.0690 |
| `croe8` | −0.04 (−0.0) | 2.08 (1.0) | 0.14 (0.3) | 0.07 (0.1) | −0.13 (−0.2) | 0.14 (1.0) |
| `crel8` | 0.12 (0.1) | −0.55 (−0.7) | −0.01 (−0.1) | −0.06 (−0.2) | −0.28 (−0.7) | 0.03 (0.1) |
| `yacoe8` | 0.02 (0.1) | 0.23 (0.4) | −0.16 (−0.2) | −0.35 (−0.5) | −0.77 (−0.8) | −0.53 (−0.6) |
| `ctw8` | 0.30 (0.6) | −0.29 (−0.3) | −0.77 (−0.6) | −1.07 (−1.2) | −1.20 (−1.9) | −0.36 (−1.0) |
| `snsh8` | 0.46 (0.6) | −0.70 (−1.0) | −0.72 (−0.9) | −0.77 (−1.2) | 0.04 (0.1) | 0.41 (1.4) |
| `snmin4` | 1.42 (1.9) | −0.35 (−0.5) | −0.42 (−0.8) | −0.53 (−0.6) | 0.39 (0.4) | **0.99 (2.3)** |
| `f_croe` (leak canary) | **27.6 (5.2)** | **41.0 (6.7)** | **34.7 (5.7)** | **33.2 (5.3)** | **19.2 (3.8)** | **6.4 (2.1)** |

| Receptions | 2+ | 3+ | 4+ | 5+ | 6+ | 8+ |
|---|---:|---:|---:|---:|---:|---:|
| Baseline hit / Brier | 79.2% / 0.1439 | 62.6% / 0.1969 | 46.0% / 0.2048 | 31.8% / 0.1789 | 21.0% / 0.1403 | 7.7% / 0.0641 |
| `croe8` | 0.98 (0.6) | −0.33 (−0.3) | −0.70 (−1.4) | −0.35 (−1.2) | −0.36 (−1.3) | −0.06 (−0.1) |
| `crel8` | 0.05 (0.1) | **−2.71 (−3.4)** | **−2.25 (−2.0)** | −0.85 (−0.8) | −0.22 (−0.5) | 0.00 (0.0) |
| `yacoe8` | **2.67 (2.0)** | **5.31 (2.7)** | **3.62 (2.1)** | 3.02 (1.8) | 1.14 (0.6) | −0.52 (−0.7) |
| `ctw8` | −0.34 (−1.1) | **−1.74 (−2.6)** | −0.20 (−0.2) | 0.17 (0.3) | −1.90 (−1.3) | −1.38 (−1.3) |
| `snsh8` | 0.16 (0.2) | 0.15 (0.2) | −0.38 (−0.6) | −0.21 (−0.5) | **−0.50 (−2.0)** | 0.10 (0.4) |
| `snmin4` | **1.57 (2.7)** | 0.00 (0.0) | −0.05 (−0.1) | −0.25 (−0.3) | −0.46 (−0.5) | 0.23 (0.4) |
| `f_croe` (leak canary) | **28.3 (6.1)** | **33.0 (5.9)** | **35.4 (6.8)** | **27.8 (6.7)** | **18.6 (4.1)** | 3.3 (0.9) |

Scorecard over the nine honest twins (those above plus `qcroe8`, `adot8`, `croe8 × adot8`):

| Region | Tests | Better at t ≥ 1.96 | Worse at t ≤ −1.96 |
|---|---:|---|---|
| All rows | 108 | 5: `yacoe8` at 2+, 3+, 4+ receptions; `snmin4` at 2+ receptions and 100+ yards | 6: `crel8` at 3+, 4+ receptions; `ctw8` at 3+; `snsh8` at 6+; `croe8 × adot8` at 40+ yards and 4+ receptions |
| YES floor region (recalibrated p ≥ 0.90, cells with ≥ 300 legs) | 36 | 0 | 1: `adot8` at 3+ receptions |
| NO ceiling region (p ≤ 0.10, cells with ≥ 250 legs) | 54 | 1: `adot8` at 75+ yards (gain 0.41, t 2.4) | 3: `croe8 × adot8` at 75+ yards; `crel8` and `qcroe8` at 6+ receptions |

The leak canary fires at 11 of 12 rungs. The oracle (same-game catch rate over expected) gains 300 × 10⁻⁴ and more at the low rungs (t up to 19): catch luck matters enormously within a game; it just cannot be forecast.

### 7.3 Protected floors and star floors [M]

Legs rated ≥ 0.90 by the raw model, split into thirds of each twin (cuts from earlier seasons, within position). Cells show hit % against expected % (legs).

| Twin | YES 15+ yards: low / middle / high third | YES 2+ receptions: low / middle / high third |
|---|---|---|
| `croe8` | 93.0 v 93.6 (286) / 92.3 v 94.0 (507) / 95.3 v 94.4 (833) | 93.5 v 93.1 (306) / 92.3 v 93.7 (494) / 95.0 v 94.4 (865) |
| `crel8` | 93.0 v 93.6 (386) / 93.9 v 94.1 (523) / 94.6 v 94.5 (717) | 93.5 v 93.1 (382) / 93.7 v 93.7 (540) / 94.3 v 94.6 (743) |
| `yacoe8` | 94.1 v 93.6 (354) / 94.5 v 94.2 (579) / 93.5 v 94.4 (693) | 92.7 v 93.7 (425) / 95.1 v 94.1 (574) / 93.7 v 94.0 (666) |
| `ctw8` | 94.6 v 94.6 (700) / 93.9 v 94.1 (560) / 92.9 v 93.4 (366) | 94.1 v 94.4 (835) / 94.5 v 93.8 (586) / 91.8 v 92.8 (244) |
| `adot8` | 95.1 v 94.4 (487) / 94.2 v 94.3 (636) / 92.6 v 93.7 (503) | 94.7 v 94.3 (683) / 93.5 v 94.1 (665) / 93.1 v 93.1 (317) |
| `snsh8` | 95.7 v 94.0 (94) / 92.8 v 93.8 (487) / 94.4 v 94.3 (1,045) | 92.4 v 92.7 (105) / 92.3 v 93.3 (492) / 94.9 v 94.4 (1,068) |

The largest gap in any third is −1.7 ± 1.2 points. Nothing reaches 2 standard errors.

Extremes:

- **Worst-tenth `croe8` (the "drop-prone" group) did not bust.** Floors rated 0.90+ hit 59 of 60 at 15+ yards and 65 of 66 at 2+ receptions (expected 93.5% and 92.7%). An exact binomial tail for 59 or more of 60 at 0.935 is 0.09, the two cells are the same player-games, and the group is small, so this is not a positive signal. It does rule out a drop-prone veto built on the box twin.
- **Top-tenth `ctw8`** floors hit 44 of 52 at 15+ yards (84.6% against 92.9%, gap −8.3 ± 5.2). Too few legs to act on; logged in shadow.

Star floors (rated ≥ 0.95): 804 legs at 15+ yards, 798 at 2+ receptions.

| Split | 15+ yards: hit v expected (legs) | 2+ receptions |
|---|---|---|
| `adot8` shallow / middle / deep | 96.3 v 95.8 (270) / 94.2 v 95.8 (347) / 93.6 v 95.7 (187) | 97.5 v 97.1 (366) / 96.0 v 97.0 (329) / 94.2 v 96.9 (103) |
| `croe8` low / middle / high | 94.1 v 95.6 (101) / 93.9 v 95.6 (231) / 95.3 v 95.9 (472) | 97.1 v 97.0 (102) / 94.9 v 97.0 (216) / 97.1 v 97.1 (480) |

Deep-role star floors run about 2 points under expectation (−2.1 ± 1.7 and −2.7 ± 2.3). Direction matches the ceiling result below; not significant.

### 7.4 NO ceilings [M]

| Flag | Cell | Legs | Hit | Expected | Gap ± SE | By season 2023 / 24 / 25 / 26 |
|---|---|---:|---:|---:|---:|---|
| `adot8` top third | Tightest NO yards rung | 2,466 | 92.5% | 94.0% | −1.5 ± 0.6 | 92.6 / 93.7 / 92.8 / 90.9 |
| `adot8` top third | NO 75+ yards | 907 | 92.7% | 94.2% | −1.5 ± 0.8 | 95.4 / 92.4 / 90.4 / 92.1 |
| `adot8` top third | NO 100+ yards | 1,787 | 95.5% | 96.4% | −1.0 ± 0.5 | 95.3 / 95.3 / 95.1 / 96.2 |
| `adot8` bottom third | NO 75+ yards | 1,022 | 95.7% | 94.4% | +1.3 ± 0.6 | 94.8 / 96.2 / 95.7 / 96.3 |
| `adot8` bottom third | NO 100+ yards | 1,732 | 97.3% | 96.8% | +0.5 ± 0.4 | 96.7 / 96.0 / 97.6 / 99.0 |
| `ctw8` top third | Tightest NO yards rung | 2,453 | 93.1% | 94.0% | −1.0 ± 0.5 | 93.3 / 93.5 / 92.8 / 92.7 |
| `snsh8` bottom tenth | Tightest NO receptions rung | 701 | 91.4% | 93.6% | −2.1 ± 1.0 | 92.5 / 91.7 / 90.6 / 90.9 |
| `snsh8` bottom tenth | Tightest NO yards rung | 701 | 92.0% | 94.2% | −2.2 ± 1.1 | 92.0 / 92.2 / 90.6 / 93.2 |
| `crel8` bottom tenth | Tightest NO yards rung | 821 | 92.2% | 94.0% | −1.8 ± 0.8 | 92.2 / 92.1 / 92.8 / 91.7 |
| `yacoe8` any third | every ceiling cell | – | – | – | within ± 0.7 | – |

Reception ceilings do not depend on depth role: NO 8+ receptions hits 96.6 / 96.1 / 96.6% across `adot8` thirds.

Reading:

- **Deep role fattens the yardage right tail.** A deep-role receiver's NO yardage ceiling hits about 1 to 1.5 points less than rated, a shallow-role receiver's about 0.5 to 1.3 points more. The spread between thirds is 3.0 points at 75+ yards. This is the same effect CLA-133 found through air-yards share (NO 100+ yards 92.8% against 95.0%, 860 legs) [R]; the two flags should be merged, not stacked.
- **The contested composite is weaker than depth alone**, so contested targets add nothing here beyond depth.
- **Part-time receivers break their tight ceilings more often.** For a rotational player the tightest rung rated 0.90 is a low one (often NO 40+ yards or NO 4+ receptions), and one role expansion breaks it.
- These cells were found by looking at 6 twins × 14 cells × 5 buckets. A pre-specified check follows.

**Walk-forward haircut test.** For test seasons 2024–2026 the flagged cell's average gap over earlier test seasons (shrunk with 100 pseudo-legs) is added to the probability.

| Flag | Cell | Legs | Hit | Rated | Adjusted | Brier before → after | Gain × 10⁻⁴ (t) |
|---|---|---:|---:|---:|---:|---|---:|
| `adot8` top third | Tightest NO yards rung | 1,807 | 92.5% | 93.9% | 92.8% | 0.06883 → 0.06868 | 1.51 (1.04) |
| `adot8` top third | NO 75+ yards | 669 | 91.8% | 94.0% | 93.7% | 0.07502 → 0.07491 | 1.06 (0.74) |
| `adot8` top third | NO 100+ yards | 1,321 | 95.5% | 96.3% | 95.2% | 0.04247 → 0.04242 | 0.55 (0.43) |
| `snsh8` bottom tenth | Tightest NO receptions rung | 527 | 91.1% | 93.6% | 92.5% | 0.08248 → 0.08203 | 4.42 (1.80) |
| `snsh8` bottom tenth | Tightest NO yards rung | 527 | 92.0% | 93.9% | 91.9% | 0.07387 → 0.07355 | 3.22 (0.61) |
| `crel8` bottom tenth | Tightest NO yards rung | 628 | 92.2% | 93.9% | 92.4% | 0.07154 → 0.07125 | 2.86 (1.00) |

Every haircut moves the stated probability closer to the realised rate and improves Brier score; none reaches t = 2. A 1.5-point correction on a 94% leg is worth about 1.5 × 10⁻⁴ of Brier score, so even a true effect of this size needs roughly four times this sample (about 6,700 flagged legs) to show at t = 2 on Brier alone. The realistic use is as a tie-break in leg selection, not a probability change.

### 7.5 Right-tail breakouts [M]

| Split | YES 100+ yards (rated 0.15+) | YES 75+ yards (rated 0.30+) |
|---|---|---|
| `adot8` top third | 24.1% v 20.8% (403), +3.2 ± 2.1 | 40.8% v 38.3% (414), +2.5 ± 2.6 |
| `adot8` bottom third | 24.6% v 23.4% (418), +1.2 ± 2.2 | 43.1% v 41.5% (425), +1.6 ± 2.5 |
| `ctw8` top third | 21.2% v 19.5% (283), +1.7 ± 2.0 | 40.4% v 36.7% (292), +3.7 ± 2.8 |
| `croe8` top / bottom third | 24.4 v 23.9 (713) / 22.4 v 20.7 (228) | 43.8 v 41.9 (733) / 40.5 v 38.1 (232) |
| `yacoe8` top / bottom third | 25.2 v 23.8 (600) / 19.6 v 20.1 (280) | 43.7 v 41.9 (606) / 36.9 v 37.4 (293) |

No breakout flag. Deep-role candidates run 2–4 points over the model, consistent with §7.4, inside one to one and a half standard errors.

### 7.6 Tail-total and spread boosters [M]

Team twin: each team's WR+TE catch rate over depth-expected across its last 8 games (≥ 4), strictly before the game. Game features: the two teams' mean and minimum, mean YAC over expected, mean depth of target. Legs: 15,660 game legs in test seasons 2023–2026 (total ceiling 4,176; total floor 3,132; favourite ceiling 4,176; underdog-side 4,176), offset = the CLA-105 walk-forward expected rate.

- **16 single-coefficient tests: none improved Brier score at t ≥ 1.96; one worsened it** (mean depth of target on total floors, t −2.8).
- After a control for closing total and closing spread, the team catch twin's gain is 0.1 × 10⁻⁴ (t 0.10) on favourite ceilings, −0.5 (t −1.0) on underdog-side legs, −0.4 (t −0.5) on total ceilings and −0.1 (t −0.2) on total floors.

One cell stands out among legs rated ≥ 0.90. Favourite-ceiling legs ("the favourite wins by no more than the closing spread plus k points"), split by the two-team mean of the catch twin, one leg per game at k = 21:

| Two-team catch twin | Games | Favourite within spread + 21 | Expected | By season (hits / games) |
|---|---:|---:|---:|---|
| Bottom third (mean below about −0.014) | 328 | 318 = 97.0% | 94.1% | 89/94, 69/71, 69/72, 91/91 |
| Middle third | 332 | 311 = 93.7% | 94.1% | 71/75, 80/87, 88/95, 72/75 |
| Top third (mean above about +0.010) | 384 | 356 = 92.7% | 94.1% | 93/103, 105/114, 100/105, 58/62 |

At k = 24 and k = 28 the bottom third hits 99.4% and 99.4% against 96.1% and 98.1%. The fold coefficients are stable (−0.13, −0.19, −0.22, −0.20 after the total and spread control). At game level the bottom-third gap is about 2.2 binomial standard errors (10 misses against 19 expected) and the bottom-against-top contrast is 4.3 points (2.6 standard errors). This is one of twelve family-by-third cells, found after the fact, with no Kalshi alternate-spread price attached. My first count of this cell treated the three nested rungs of each game as separate legs and showed a gap near 5 standard errors; the one-leg-per-game recount above is the figure to trust. CLA-129 met a similar tail-spread contrast with a quarterback completion twin and found no walk-forward gain once the closing total was controlled [R], so two briefs have now seen the pattern and neither could turn it into a Brier gain. The mechanism is plausible (two inefficient passing games rarely produce a runaway), so it goes to shadow as `sf21_low_catch_eff`. Total ceilings show nothing (93.7 / 95.8 / 94.6% against 95.1%).

### 7.7 Does any twin improve the set of legs rated 0.90+? [M]

The direct test of the brief: add the twin, re-select legs at 0.90, and compare the legs that enter with the legs that leave.

| Twin, rung | 0.90+ set before | 0.90+ set after | Entering legs | Leaving legs |
|---|---|---|---|---|
| `yacoe8`, YES 2+ receptions | 1,213 legs, 94.6% | 1,546 legs, 93.7% | 333, hit 90.4% | 0 |
| `yacoe8`, YES 3+ receptions | 562, 92.2% | 546, 92.7% | 59, hit 96.6% | 75, hit 92.0% |
| `yacoe8`, NO 6+ receptions | 2,275, 95.4% | 2,330, 95.2% | 125, hit 90.4% | 70, hit 91.4% |
| `yacoe8`, NO 8+ receptions | 5,358, 96.5% | 5,320, 96.5% | 33, hit 87.9% | 71, hit 90.1% |
| `snmin4`, YES 2+ receptions | 1,213, 94.6% | 1,298, 93.5% | 85, hit 76.5% | 0 |
| `croe8`, YES 15+ yards | 1,534, 94.1% | 1,543, 94.0% | 47, hit 93.6% | 38, hit 94.7% |
| `croe8`, YES 2+ receptions | 1,213, 94.6% | 1,607, 94.2% | 400, hit 92.8% | 6, hit 100% |
| `snsh8`, YES 15+ yards | 1,534, 94.1% | 1,574, 94.0% | 40, hit 92.5% | 0 |

Reading:

- `yacoe8` is the only twin with a repeatable all-row gain (receptions 2+ to 4+, fold coefficients 0.08 / 0.11 / 0.11 / 0.11 at 3+). After yards per snap is added first it keeps 0.91 (t 1.3), 2.43 (t 2.1), 2.28 (t 1.8) and 2.28 (t 1.6) at 2+, 3+, 4+ and 5+ receptions. At 3+ receptions the legs it admits hit 96.6% and the legs it removes hit 92.0%, on 59 and 75 legs. On the NO side it does nothing. It is a mid-band reception feature, not a 90% leg feature.
- `snmin4` has a significant all-row gain at 2+ receptions, yet the legs it promotes into the 0.90+ set hit 76.5%. Its gain comes from the middle of the distribution and it damages the set we would actually bet. Rejected.
- `croe8` and `snsh8` only relabel legs that were already just under 0.90; entering and leaving legs hit alike.

### 7.8 Real placed Kalshi legs [M]

137 unique placed NFL receiving legs (weeks 15–16, December 2026); 83 match a twin row and carry an ask.

| Group | Legs | Hit | Mean ask |
|---|---:|---:|---:|
| NO | 51 | 48 = 94.1% | 0.879 |
| YES, all | 32 | 25 = 78.1% | 0.820 |
| YES `*PROT` | 16 | 10 = 62.5% | 0.853 |
| YES, non-`*PROT` series | 16 | 15 = 93.8% | 0.786 |
| Ask ≥ 0.90, both sides | 35 | 33 = 94.3% | 0.923 |
| YES with `croe8` < 0 / ≥ 0 | 10 / 22 | 6 / 19 | 0.817 / 0.821 |
| NO with `ctw8` ≥ 0.5 / < 0.5 | 17 / 34 | 16 / 32 | 0.870 / 0.883 |

The ten misses come from six player-games (one receiver accounts for four legs, another for two). Two weeks and six losing player-games cannot test anything; the table is here so the next reader does not rebuild it. The `*PROT` rows are graded on the leg outcome; protection payments are recorded elsewhere [R: CLA-102]. The 16 YES legs on a non-`*PROT` series conflict with the standing rule that every YES player prop is `*PROT`; I did not establish when or why they were placed, so they belong in the placement audit.

### 7.9 Dabble 16-leg slips and Kalshi combo efficiency

- **Dabble.** No graded Dabble receiving legs exist, and no receiving probability changes, so 16-leg accuracy is unchanged. For scale: sixteen legs at 0.94 win 37.2% of the time; if two of them are deep-role NO yardage ceilings that are really 0.925, the slip wins 36.0%. That 1.2-point difference is the most this topic could be worth per slip, and only if the shadow flag is confirmed.
- **Kalshi combos.** Nothing here changes a quote or a multiplier. The only selection consequence, if confirmed, is a preference among equally rated NO yardage ceilings for shallow-role receivers (+0.5 to +1.3 points over rating) over deep-role receivers (−1.0 to −1.5). If the preferred receiver's safer rung is at its exposure cap, the builder moves to another receiver, not to a tighter rung.

### 7.10 Post-mortem attribution of missed floors [M]

Floors rated 0.90+ that missed, 2023–2026, classified from the same game's box line (`expected catches` = targets × depth-expected catch rate):

| Class | 15+ yards (98 misses of 1,626) | 2+ receptions (101 misses of 1,665) |
|---|---:|---:|
| Zero targets | 2 (2%) | 1 (1%) |
| One or two targets | 23 (23%) | 31 (31%) |
| Three or more targets but under 60% of the window average | 37 (38%) | 47 (47%) |
| Normal volume, caught at least one fewer than expected | 32 (33%) | 22 (22%) |
| Normal volume, caught as expected, still short | 4 (4%) | 0 |

Missed floors averaged 3.9 and 3.4 targets against 8.5 and 8.4 for floors that hit; the two groups had nearly the same window volume (8.0–8.2 against 8.6 targets per game), the same `croe8` (0.013–0.015 against 0.020), about the same snap share (0.81–0.83 against 0.83) and nearly the same depth. A catch shortfall of one or more also occurred in 16% of the floors that hit. **Floors die from lost volume about two times in three; drops and contested losses are the smaller part and the part with no pre-game signal.** Work on floor accuracy should go to target-volume risk (injury exits, game script, role change), not to hands.

---

## 8. Verdict by use

| Use | Verdict | Basis |
|---|---|---|
| 90%+ YES floors (`*PROT`) | **Reject** | 0 of 36 floor-region tests better; no third of any twin off by 2 SE (§7.2, §7.3) |
| Protected star floors (0.95+) | **Reject** | Largest gap −2.7 ± 2.3 (§7.3) |
| NO ceilings | **Reject for live; shadow two flags** | Deep role −1.0 to −1.5 points, part-time −2 points, 4 of 4 seasons; haircut t 1.0 and 1.8 (§7.4) |
| Right-tail breakouts | **Reject** | +2 to +4 points for deep role, inside 1.5 SE (§7.5) |
| Tail-total / spread boosters | **Reject; shadow one cell** | 16 tests null; favourite-ceiling cell 97.0% v 94.1% at about 2.2 SE (§7.6) |
| Dabble 16-leg accuracy | **No change; untestable** | No Dabble receiving sample (§7.9) |
| Combo multiplier efficiency | **No change** | No probability changes (§7.9) |
| Pre-bet / post-mortem audit | **Adopt as logging only** | Miss-class labels and shadow flags (§7.10, §11) |
| PFF drops / contested targets / slot rate as charted | **Untested; do not use from a snapshot** | Leak canary larger than the PFF effect (§6) |

Flag thresholds, measured on 2022–2025 rows and to be re-fitted each season [M]:

| Flag | Wide receiver | Tight end |
|---|---|---|
| Deep role: `adot8` at or above the 67th percentile | ≥ 12.0 yards | ≥ 7.4 yards |
| Shallow role: `adot8` below the 33rd percentile | < 9.5 yards | < 5.8 yards |
| Part-time: `snsh8` below the 10th percentile | < 0.50 | < 0.47 |
| Low relative catch rate: `crel8` below the 10th percentile | < −0.070 | < −0.048 |
| High YAC profile: `yacoe8` at or above the 67th percentile | ≥ +0.20 yards | ≥ +0.25 yards |
| Low two-team catch efficiency (game) | two-team mean of team `croe8` < −0.014 | – |

---

## 9. Shadow specification ($0 stake, no probability change)

### 9.1 Pseudocode

```
for each WR/TE with a receiving leg on the slate (kickoff K):
    H  = last 8 regular-season games with ≥1 target, kickoff < K, current or previous season
    if len(H) < 4 or Σ targets < 15:  emit row with flags = null; continue
    ex = Σ_g targets_g × ECR[pos][bin(air_yards_g / targets_g)]          # ECR frozen on 2020–2021
    ey = Σ_g receptions_g × EYAC[pos][bin(...)]
    croe8  = (Σ receptions − ex) / (Σ targets + 30)
    qcroe8 = same for team-mates (WR/TE/RB) in the same games
    crel8  = croe8 − qcroe8
    yacoe8 = (Σ YAC − ey) / (Σ receptions + 15)
    adot8  = Σ air yards / Σ targets
    snsh8  = mean offensive snap share over H (needs ≥ 3 snap rows; join on GSIS id, not name)
    flag_deep_role_no_ceiling  = adot8 ≥ P67[pos]
    flag_part_time_no_ceiling  = snsh8 < P10[pos]
    flag_low_rel_catch         = crel8 < P10[pos]
    assert max(kickoff of games in H) < K                                 # as-of guard; drop and count on failure
for each game:
    team_croe8[t] = (Σ WR+TE receptions − Σ expected) / Σ targets over team t's last 8 games (≥ 4)
    flag_sf21_low_catch_eff = mean(team_croe8[home], team_croe8[away]) < −0.014
never: change p, change a gate decision, change a stake, veto a leg
```

Prototype: `CLA-137_scripts/cla137_receiver_role_shadow.py` (standard library only; **not executed** in this session).

### 9.2 Shadow-output schema (`cla137.receiver_role_shadow.v1`, JSONL, one row per player-leg and one per game)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `mode` | string | Version tag; always `"shadow"` |
| `asof_utc`, `kickoff_utc`, `max_feature_game_kickoff_utc` | timestamp | As-of proof; the third must be earlier than the second |
| `season`, `week`, `game_id`, `player_id` (GSIS), `player`, `position`, `team` | – | Keys |
| `ticker`, `side`, `rung`, `is_prot` | – | The leg, when one is being considered; `is_prot` must be true for every YES player prop |
| `p_model`, `ask`, `bid`, `quote_width` | number | Production probability and quote at decision time (unchanged by this module) |
| `window_games`, `window_targets` | int | Coverage of the window |
| `croe8`, `qcroe8`, `crel8`, `yacoe8`, `adot8`, `snsh8`, `snmin4` | number or null | Twins (§4) |
| `flag_deep_role_no_ceiling`, `flag_part_time_no_ceiling`, `flag_low_rel_catch` | bool or null | Player flags (§8 thresholds) |
| `team_croe8_home`, `team_croe8_away`, `flag_sf21_low_catch_eff` | number, bool | Game row only |
| `pff_drop_rate`, `pff_contested_share`, `pff_slot_rate`, `pff_snapshot_date` | number, date | Latest PFF capture dated before kickoff; null otherwise |
| `p_shadow` | number | `p_model` plus the walk-forward cell gap for a flagged NO ceiling; diagnostic only |
| `probability_adjustment`, `stake_usd` | number | Always 0 |
| `result`, `actual`, `targets`, `receptions`, `expected_catches`, `miss_class` | filled at grading | `miss_class` ∈ `zero_targets`, `low_targets`, `volume_short`, `catch_shortfall`, `caught_but_short` (§7.10) |

---

## 10. Promotion criteria

All gates are on forward legs logged before kickoff, with a real Kalshi quote narrower than 5 cents [R: CLA-125], clustered by week.

| Gate | Promotes | Requirement | Kill rule |
|---|---|---|---|
| G1 deep-role tie-break | Prefer shallow-role over deep-role receivers among equally rated NO yardage ceilings (selection only) | ≥ 1,000 flagged forward legs rated 0.90+; flagged hit rate at least 1.0 point below unflagged at the same rating; negative in both halves; flagged legs do not out-hit their ask | Gap above −0.3 points after 1,000 legs |
| G2 deep-role haircut | A probability haircut on flagged NO yardage ceilings | G1 passed, and paired Brier gain with t ≥ 2. On the backtest effect size this needs about 6,700 flagged legs, so it is not expected within two seasons | – |
| G3 part-time tie-break | Avoid the tightest NO rung on bottom-tenth snap-share receivers; switch to another player | ≥ 400 flagged forward legs; gap ≤ −1.5 points; negative in both halves | Gap above −0.5 after 400 legs |
| G4 `yacoe8` | A mid-band reception feature (3+ to 5+ receptions) beside `ypsn8` | ≥ 1,000 forward player-games; paired Brier gain beyond `ypsn8` with t ≥ 2 at 3+ and 4+; legs it admits to the 0.90+ set hit ≥ 90% | Gain not positive at both rungs |
| G5 `sf21_low_catch_eff` | A booster preference for favourite-ceiling alternate spreads | ≥ 150 forward flagged games with a real alternate-spread ask; hit rate ≥ 2 points above the ask-implied rate; positive in both halves; survives a closing-total control | Flagged games at or below unflagged after 150 |
| G6 PFF charted fields | Any use of PFF drops, contested targets or slot rate | ≥ 8 weekly captures; features built from week-over-week differences of earlier weeks only; must beat `croe8` / `adot8` in paired Brier at t ≥ 2 on ≥ 1,000 legs; the leak canary must be run and reported | Keep the free twins |

With the 2026 regular season nearly over, G1, G3 and G4 cannot complete before the 2027 season.

---

## 11. Pre-bet and post-mortem audit hooks

- **Pre-bet audit (display only).** Show `adot8`, `snsh8` and the two NO-ceiling flags beside each NFL receiving leg. Show nothing that looks like a veto. Assert `is_prot` on every YES receiving leg and confirm Protected Picks is on for the ticket.
- **Post-mortem.** Stamp each missed receiving leg with `miss_class` (§7.10). A rising share of `catch_shortfall` misses would be the first sign this report's null has stopped holding; a share near one third is the baseline.
- **Production state read, not changed.** `research/live_snipe/preplacement_gate.py` (4,060 lines when read at 23:16 PT) lists `^KXNFLREC(?!YDS)` among the CoS-094 low-count patterns at lines 1693–1699, so reception-count legs already fall under that fail-closed cap. `research/live_snipe/tail_total_boosters.py` (1,281 lines) lists `KXNFLRECYDS` and `KXNFLREC` in `PLAYER_PROP_SERIES` at lines 133–139, which is what forces `*PROT` on a YES leg. Other agents edit these files during the day; re-check line numbers before citing them.

---

## 12. Limitations

1. **The charted stats were not tested as charted.** The drop twin shares under a tenth of its variance with PFF drop rate as of game day. The null on drops rests on three legs: the weak twin is null; catch efficiency of any kind barely persists; and the snapshot's apparent effect is smaller than a free leaky twin's.
2. **Game-level depth bins.** Expected catch rate uses a game's average depth, not each target's. A receiver with a mix of screens and deep shots is treated as an intermediate-depth receiver.
3. **No market prices in the backtest.** Rated probabilities come from the CLA-081 model, not Kalshi asks. Earlier work found the ask usually out-predicts box models [R: CLA-102, CLA-109], so a flagged cell that looks 1.5 points soft against the model may already be priced.
4. **Search breadth.** §7.4 and §7.6 come from scanning several hundred cells. The walk-forward haircut and the one-leg-per-game recount are the honest restatements; both are short of significance.
5. **Snap rows join on a name key** and miss 5–6% of high-snap games [R: CLA-118]; the snap twin is missing for 109 player-games.
6. **Floor hit rates are upper bounds** (no row for a dressed player without a stat).
7. **Python prototype is unexecuted.** Thresholds in it were read off the jq output.
8. **Real legs:** two weeks, six losing player-games.

---

## 13. Tickets

| ID | Owner | Size | Task | Done when |
|---|---|---|---|---|
| P137-01 | NFL Specialist | S | Port the §9 builder with a GSIS-id snap join; unit-test against the golden values in `CLA-137_scripts/README.md` | Golden values reproduce to 3 decimals |
| P137-02 | Bet Placer (shadow only) | S | Log `cla137.receiver_role_shadow.v1` rows for every NFL receiving leg considered and every NFL game, stake $0 | Rows present for one full slate, as-of assertion never fails |
| P137-03 | Results & Grading | S | Stamp `miss_class` on missed receiving legs | Field filled on the week 17 slate |
| P137-04 | Data Guardian | S | Keep the weekly PFF capture with a dated folder per week; never overwrite | 8 dated folders exist |
| P137-05 | Model Researcher | M | After P137-04: drops, contested targets and slot rate from weekly differences against `croe8` / `adot8`, with the leak canary | Gate G6 result on one page |
| P137-06 | Model Researcher | S | Merge the deep-role flag with CLA-133's air-yards flag and CLA-129's cold-streak flag, and settle one `croe8` definition (this report and CLA-129 use different shrinkage), before any of them is logged twice | One flag set, one threshold table, one `croe8` |

---

## Appendix A. Reproduction

Folder `research/claude_architect/reports/CLA-137_scripts/` (`README.md` holds the build program, the changes made to the CLA-118 and CLA-133 programs, and golden values).

| File | Rows | Content |
|---|---:|---|
| `rp.jsonl` | 35,593 | WR/TE/RB regular-season player-games with a target, 2020–2026: receptions, targets, yards, air yards, YAC |
| `pff11.jsonl` | 496 | PFF receiving snapshot with drops, drop rate, contested targets and catch rate, alignment rates, routes |
| `jr.jsonl` | 18,733 | Row 1: expected-rate curves and scaling constants. Then `CLA-118_scripts/j2.jsonl` rows plus `tw` (twins) and `act` (same-game box line; outcome only) |
| `e1_recy.jsonl`, `e1_rec.jsonl` | 72 each | Add-on tests: all rows, floor region, ceiling region |
| `e2_recy.jsonl`, `e2_rec.jsonl` | 42 each | Nested gains after `ypsn8` and the 0.90 selection sets before and after |
| `cells.jsonl` | 426 | Operating cells by third, top tenth and bottom tenth, with per-season hit rates |
| `cla137_receiver_role_shadow.py` | – | Unexecuted Python port of the feature builder |

## Appendix B. Consistency with sibling briefs

| Brief | Its finding | This report |
|---|---|---|
| CLA-118 (PFF coverage and pressure) | A snapshot inflates effects four times or more; yards per snap is the one survivor | Same leak pattern for drops and catch rate; `yacoe8` partly overlaps yards per snap |
| CLA-129 (catchable target rate; finished while this brief ran) | Its own depth-adjusted catch twin: 0 of 120 tests better; split-half 0.17 once depth is removed; leaky full-season figure gains 18–38 × 10⁻⁴ at t 4–7; low raw catch rate on NO yardage ceilings is a deep-profile effect, not catch skill; a tail-spread contrast at t −3.5 gave no walk-forward gain after a closing-total control | Independent build, same numbers: block persistence 0.18, canary 19–41 × 10⁻⁴ at t 3.8–6.7, deep-role ceiling shortfall. Its tail-spread result is the same family as the §7.6 cell, which is a further reason to keep that cell in shadow. Its twin is also named `croe8` with different shrinkage (47 / 195 pseudo-targets against 30 here); one definition must be chosen before logging |
| CLA-133 (first-read target share) | Air-yards share top third weakens NO 100+ yards (92.8% v 95.0%) | Same effect seen through depth of target; merge the flags |
| CLA-127, CLA-128, CLA-131 (quarterback accuracy, miss depth, blitz) | Null on 90%+ legs | Null on 90%+ legs |
| CLA-081 (right-tail breakouts) | Baseline floors calibrated | Reconfirmed on 2023–2026 |
