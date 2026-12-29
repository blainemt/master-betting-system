# CLA-121 — MLB 2027 Pre-Build: Umpire, Park and Weather Tail-Total Boosters

**Author:** Claude Architect (Worker 8) · **Date:** 2026-12-26 · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access or commits.

**Evidence tags.** [M] measured in this run from files on the box. [R] taken from an earlier report in this repo. [D] arithmetic on measured numbers. [A] assumption. [H] judgment. [U] not verified.

---

## 0. Read this first

**What was asked.** Prepare MLB extreme tail-total boosters (for example NO Over a high run total) using park factors, weather, starting pitchers, bullpens and umpires, ready before the 2027 season.

**What was found.**

1. **The closing line already contains the park, the weather, the starters and the bullpens.** Each of these predicts raw run totals strongly, and none of them improves a tail-leg probability once the closing total is known. In a walk-forward test on 3,993 games (2024 and 2025), adding park and weather features to a market-only model made the Brier score *worse* (0.06142 against 0.06124); starter and bullpen features left it unchanged (0.06126) [M, §4.3].
2. **Two market details matter more than every physical feature, and the current MLB table ignores both** [M, §3]:
   - **Whole-number closes.** The CLA-086 offset "+8" means a rung 8.0 runs above a half-run close (8.5 → NO Over 16.5) but 8.5 runs above a whole-number close (9 → NO Over 17.5). The two hit 93.9% and 95.7%. Out of sample the CLA-086-style table predicted a 4.47% bust rate for half-run closes (realized 4.80%) and 5.67% for whole-number closes (realized 4.80%).
   - **The price on the main total.** When the consensus no-vig over price is about 51.6%, NO Over total+8 hit 93.5%; at about 48.4% it hit 95.4% (z ≈ 3.3). A model with this term had better log loss in all four test seasons.
3. **A five-number logistic model replaces the band table** (§3.3, §7.3). Walk-forward on 43,149 legs (2022–2025) it predicted a 5.05% bust rate against 4.80% realized, with every probability bin on the safe side by 0.2–0.5 points.
4. **One candidate flag survived for ceilings: two hot offences.** When both teams' season-to-date scoring is in the top tenth, ceilings busted 9.9% of the time against 6.7% predicted (313 test games, z = 2.2, same sign in 2024 and 2025). Sixteen flags were tested, so one result of this size is close to what chance produces. It enters as a shadow demotion, not a veto (§4.4).
5. **The park factor matters for floors, not ceilings.** YES Over total−6 hit 97.1% in pitcher parks, 94.8% in neutral parks, 93.2% in hitter parks and 85.9% at Coors Field, with the same order in both halves of the sample. The gradient survives a control for the exact closing total (z = 4.2) (§6).
6. **Umpires cannot be backtested here.** Plate-umpire assignments are on disk for one day (15 games). The arithmetic says the ceiling is small anyway: a fully unpriced 0.3-run umpire moves a 95.5% leg to about 95.0% (§5). The umpire enters the shadow log as a number, never as a veto.

**What was not done.**

- No Python or DuckDB ran: the runner refuses both. Every number came from inline `jq` programs recorded in `CLA-121_scripts/README.md`. The Python prototype beside this report has **not been executed**.
- No Kalshi MLB total quote exists on disk, so nothing here says whether these legs are priced fairly. The Kalshi rung ladder for `KXMLBTOTAL` is also unknown [U]; if it stops near 13.5, no pre-game leg at a normal closing total qualifies (§7.4).
- The 2026 season is not in the sample (lines end 2025-08-16; schedules end 2025). 2026 was the first season with the ball-strike challenge system [R, CLA-063 §4.8].
- The starter and bullpen features are proxies built from inning-by-inning line scores. Pitcher box lines, pitch counts and lineups are not on disk.

**Deliverables.** This report; `CLA-121_scripts/` with the as-of feature table (`feat.jsonl`), the four walk-forward result files, the model file `cla121_model_v1.json`, the prototype `cla121_mlb_tail_boosters_proto.py` and a README with the programs.

---

## 1. Scope and standing rules

- **Sports.** MLB only, one of the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Nothing here touches soccer, tennis, UFC or any other sport.
- **Legs covered.** Pre-game Kalshi game-total legs far from the closing total: NO Over a high rung (ceiling, the main family) and YES Over a low rung (floor, secondary). Run-line tails are covered by CLA-086 §5.2 and are not re-derived.
- **Protected Picks.** Every Kalshi parlay that carries one of these legs keeps Protected Picks enabled.
- ***PROT.** Mandatory on every YES player prop. The legs here are game totals, not player props, so the candidate record carries `yes_player_prop: false`. The booster's game carries no other leg on the ticket (§8), so a booster never sits beside a player prop from its own game.
- **Dabble.** Slips are always exactly 16 legs. This engine produces Kalshi legs; if an MLB total is used on a Dabble slip it is one of exactly 16.
- **Capped rung.** When a game is at its exposure cap, take a different game. Never drop to a tighter rung of the capped game.
- **Objective.** True hit probability and calibration first; quote EV is a tie-break only.
- **Stakes** are in dollars.
- **Leak control.** Every feature uses games dated strictly before the game being predicted. Every model is tested on seasons after the ones it was fitted on.

---

## 2. Data and method

### 2.1 Sources [M unless tagged]

| Source | Content | Coverage |
|---|---|---|
| `CLA-046_scripts/sbr_clean.jsonl` | Six-retail-book consensus close: main total, no-vig over price, moneyline, final score. In-game prices already filtered out [R, CLA-046 §2.2] | 10,453 regular-season games, 2021-04-01 to 2025-08-16 |
| `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` | Stats API schedules: probable pitchers, weather string, venue, inning-by-inning line score. **No officials, no lineups** | 7,289 final regular-season games |
| `CLA-086_scripts/mlb_feat.jsonl` | Join of the two above: weather, venue, clean close | 6,352 games, 2023 to Aug 2025 |
| `research/mlb_specialist/samples/sched.json`, `box.json` | The only files with umpires | 15 games, 2025-07-04 |

Not on disk: umpire history, pitcher box lines, reliever pitch counts, confirmed lineups, weather forecasts (only observed first-pitch weather), Pinnacle or any sharp MLB close, any Kalshi MLB total quote, the 2026 season. `research/mlb_specialist/data/` holds empty directories; its tables were moved to the Drive archive [R, CLA-063 §2.1].

### 2.2 Leg definitions

- **Rung** `R`: the Kalshi strike, always X.5. **Anchor** `tl`: the main closing total.
- **Ceiling** (NO Over `R`): hits when the final total is below `R`. **Gap** `g = R − tl`.
- **Floor** (YES Over `R`): hits when the final total is above `R`. **Gap** `g = tl − R`.
- At a half-run anchor the gap is a whole number; at a whole-number anchor it ends in .5.
- The CLA-086 offset `k` ("total+k") equals `g` at a half-run anchor and `g − 0.5` at a whole-number anchor. Where this report quotes "+8" it means that definition, for comparison with CLA-086.

### 2.3 As-of features built for this report

Built in one chronological pass over the 7,289 games; a game sees only games dated before it. Full definitions are in the README.

| Name | Definition | Proxy for |
|---|---|---|
| `sx` | For each probable starter: opponent runs in innings 1–5 of his earlier starts (this season, plus last season at half weight), shrunk with 10 starts at the league mean. Sum of both starters minus twice the league mean | Starter quality |
| `thin` | Either starter has fewer than 3 weighted earlier starts | Unknown starter |
| `bp` | Each team's runs allowed in innings 6 and later per game, season to date, shrunk with 30 games. Sum minus twice the league mean | Bullpen quality |
| `ra3`, `la3`, `x1e` | Runs allowed and late runs allowed over the previous three days (both teams); either team played extra innings yesterday | Bullpen load |
| `off` | Each team's runs scored per game, season to date, shrunk with 30 games at a prior that is half last season's rate and half the league mean. Sum minus twice the league mean | Scoring form |
| `pf` | Shrunk log park factor keyed on venue and home team: log of runs per game there over runs per game in that team's road games, times n ÷ (n + 243) | Park |
| `vres` | Venue's mean (total − close) to date, shrunk with 100 games | Park beyond the market |
| `T`, `wo`, `roof` | Observed first-pitch temperature, signed wind out to centre (mph, 0 for cross winds), roof closed or dome | Weather |
| `tp` | Consensus no-vig over probability at the main total | Market lean |

The starter proxy counts runs scored in innings 1–5 of his starts, including any a reliever allowed before the sixth. Two 2024 games have no line score and count as zero.

### 2.4 Method

1. **Does the close already price it?** Slope of each outcome on each feature inside cells of the exact closing total, with date-clustered errors, on the full sample and on 2023–24 and 2025 separately (§4.2).
2. **Does it help a prediction?** Logistic models fitted by Newton steps on earlier seasons and scored on the next (§3.3, §4.3, §6). Scores: hit rate, calibration, Brier score, log loss, with Brier differences clustered by date.
3. **Does a flag still show against the market-only prediction?** For each candidate flag, realized bust rate of flagged test legs against what the market-only model predicted for those same legs (§4.4).

---

## 3. The market-only baseline

### 3.1 Hit rate by exact gap (10,453 games, 2021–Aug 2025) [M]

NO Over at gap `g`. "Lower" is the Wilson 95% bound.

| Gap | Anchor type | Legs | Hit % | Lower | 2021–23 | 2024–25 |
|---|---|---|---|---|---|---|
| 6.5 | whole | 4,628 | 91.21 | 90.36 | 91.09 | 91.40 |
| 7.0 | half | 5,803 | 91.78 | 91.05 | 91.73 | 91.87 |
| 7.5 | whole | 4,646 | 93.59 | 92.84 | 93.78 | 93.27 |
| 8.0 | half | 5,807 | 93.89 | 93.24 | 93.85 | 93.94 |
| 8.5 | whole | 4,645 | 95.69 | 95.07 | 95.70 | 95.68 |
| 9.0 | half | 5,806 | 95.50 | 94.94 | 95.40 | 95.67 |
| 9.5 | whole | 4,637 | 96.98 | 96.45 | 96.86 | 97.18 |
| 10.0 | half | 5,787 | 96.89 | 96.41 | 96.86 | 96.94 |
| 10.5 | whole | 4,592 | 97.80 | 97.33 | 97.76 | 97.86 |
| 11.0 | half | 5,692 | 97.80 | 97.39 | 97.52 | 98.25 |

A leg 8.5 runs above a whole-number close hits as often as a leg 9.0 runs above a half-run close, in both periods. A whole-number close behaves like a line about half a run lower than its face value at the upper tail.

By closing-total band (hit %, lower bound in brackets; cells of 150+ legs):

| Anchor | g = 7.5 / 8.0 | g = 8.5 / 9.0 | g = 9.5 / 10.0 | g = 10.5 / 11.0 |
|---|---|---|---|---|
| 8 or less, whole | 93.70 (92.67) | 95.64 (94.75) | 97.00 (96.24) | 97.74 (97.07) |
| 8 or less, half | 94.76 (93.66) | 96.12 (95.16) | 97.54 (96.74) | 98.22 (97.52) |
| 9 | 93.83 (92.59) | 96.25 (95.25) | 97.29 (96.41) | 97.98 (97.20) |
| 8.5 | 94.07 (93.10) | 95.70 (94.86) | 97.00 (96.27) | 97.79 (97.16) |
| 10 | 91.92 (88.26) | 93.94 (90.62) | 95.62 (92.66) | 97.31 (94.78) |
| 9.5 | 93.16 (91.35) | 94.87 (93.26) | 96.36 (94.96) | 97.65 (96.46) |
| 10.5 and up, whole | 92.47 (87.76) | 94.05 (89.67) | 96.05 (92.06) | — |
| 10.5 and up, half | 89.55 (85.82) | 92.22 (88.84) | 93.65 (90.40) | 95.00 (91.27) |

### 3.2 The price on the main total [M]

| Consensus no-vig over | Games | Mean (total − close) | Over rate (pushes out) | NO Over +8 | YES Over −6 |
|---|---|---|---|---|---|
| about 46.7% | 126 | −0.19 | 42.3% | 96.03 | 95.24 |
| about 48.4% | 3,720 | +0.21 | 47.4% | 95.35 | 94.68 |
| about 50.0% | 3,256 | +0.36 | 48.1% | 95.02 | 94.78 |
| about 51.6% | 3,297 | +0.69 | 51.0% | 93.51 | 95.60 |
| about 53.4% | 54 | +0.94 | 54.9% | 98.15 | 100.00 |

The two large over-juiced and under-juiced groups differ by 1.84 points on the +8 ceiling (z ≈ 3.3 [D]) and by 0.48 run in mean residual. The price spread is narrow (standard deviation 0.014), so this is a small lever applied to every game.

### 3.3 Walk-forward test (fit on earlier seasons, test 2022–2025; 43,149 legs with gap 6.5 to 11) [M]

| Model | Inputs | Predicted bust % | Realized | Brier | Log loss | Brier vs L1 (z) |
|---|---|---|---|---|---|---|
| T0 | As-of rate by exact gap | 5.01 | 4.80 | 0.04521 | 0.18732 | +0.000010 (+0.5) |
| TB | As-of rate by CLA-086 offset and five bands | 4.99 | 4.80 | 0.04527 | 0.18797 | +0.000071 (+2.6) |
| L1 | Logistic: gap, anchor | 5.02 | 4.80 | 0.04520 | 0.18724 | — |
| L2 | L1 + whole-number anchor | 5.03 | 4.80 | 0.04519 | 0.18711 | −0.000014 (−1.1) |
| **L3** | **L2 + price on the main total** | 5.05 | 4.80 | **0.04514** | **0.18654** | −0.000068 (−1.9) |
| L4 | L2 + gap squared | 5.03 | 4.80 | 0.04519 | 0.18712 | −0.000014 (−1.0) |

L3 by test season (log loss, L1 → L3): 2022 0.18216 → 0.18158; 2023 0.19454 → 0.19329; 2024 0.18033 → 0.17977; 2025 0.19376 → 0.19345. It improved in all four.

L3 calibration, out of sample:

| Slice | Legs | Predicted NO hit % | Realized |
|---|---|---|---|
| Predicted bust under 3% | 10,813 | 97.59 | 97.85 |
| 3–5% | 13,358 | 96.07 | 96.27 |
| 5–8% | 12,710 | 93.62 | 93.80 |
| 8% and up | 6,268 | 90.70 | 91.19 |
| Test season 2022 / 2023 / 2024 / 2025 | 11,456 / 11,744 / 11,715 / 8,234 | 94.64 / 94.93 / 95.14 / 95.16 | 95.44 / 94.94 / 95.40 / 94.96 |
| Half-run anchor / whole-number anchor | 24,345 / 18,804 | 95.07 / 94.79 | 95.20 / 95.20 |
| Anchor 7 or less / 7.5–8 / 8.5–9 | 3,435 / 15,175 / 18,065 | 94.84 / 95.20 / 94.89 | 95.66 / 95.69 / 95.26 |
| Anchor 9.5–10 | 4,685 | 94.94 | 94.34 |
| Anchor 10.5 and up | 1,789 | 93.73 | 91.78 |

- Every probability bin errs on the safe side by 0.2–0.5 points.
- The model is too optimistic at anchors of 9.5–10 (0.6 point) and badly so at 10.5 and up (2.0 points). Spec v1 does not emit at 10.5 and up and shortens the gap by half a run at 9.5–10 (§7.2).
- The TB comparator is biased by anchor type: predicted bust 4.47% at half-run anchors and 5.67% at whole-number anchors, both realized 4.80%.

**Fitted model (all 10,453 games), used in §7.3:**

```
logit P(bust) = −2.911 − 0.355·(g − 8.5) + 0.130·(tl − 8.5) − 0.166·[tl is a whole number] + 1.091·10·(over_novig − 0.5)
```

The price coefficient was 0.59, 1.04, 1.22 and 1.16 in the four training windows, and 1.16 and 1.05 in the separate 2023–2025 fits of §4.3.

---

## 4. Park, weather, starters and bullpens beyond the close

### 4.1 They do predict runs

Slope of the raw final total on each feature, no market control (6,352 games, date-clustered z) [M]: starter proxy +0.66 run per run (z 6.0); scoring form +0.47 (z 4.8); park factor +0.96 run per 0.10 of log factor (z 4.2); Coors Field +2.61 runs (z 6.7); temperature +0.40 run per 10°F (z 7.4); wind out +0.20 run per 10 mph (z 2.2); bullpen proxy +0.48 (z 2.4).

### 4.2 Inside cells of the exact closing total [M]

Slopes per unit of the feature. "Bust +8" and "floor miss −6" are in percentage points. Columns marked 23–24 and 25 are the two chronological parts.

| Feature (unit) | SD | Total − close (z) | Bust +8 (z) | Bust +8: 23–24 / 25 | Floor miss −6 (z) | Floor miss: 23–24 / 25 |
|---|---|---|---|---|---|---|
| Starter proxy `sx` (run) | 0.49 | +0.02 (0.2) | −0.27 (−0.4) | −0.45 / +0.42 | −0.45 (−0.7) | −0.50 / +0.02 |
| Thin starter | — | −0.07 (−0.4) | −0.38 (−0.5) | −0.66 / +1.02 | +1.73 (2.3) | +2.00 / +0.89 |
| Bullpen proxy `bp` (run) | 0.29 | −0.27 (−1.3) | −0.97 (−1.0) | −1.87 / +0.86 | +1.30 (1.3) | +1.75 / +0.57 |
| Three-day runs allowed (10 runs) | 0.90 | −0.07 (−1.2) | −0.03 (−0.1) | −0.09 / +0.06 | −0.14 (−0.4) | +0.04 / −0.58 |
| Extra innings yesterday | — | −0.02 (−0.1) | +0.85 (0.8) | +1.27 / −0.17 | −2.14 (−2.7) | −1.80 / −3.08 |
| Scoring form `off` (run) | 0.58 | **+0.27 (2.8)** | **+1.24 (2.6)** | +0.79 / +2.40 | −0.16 (−0.3) | +0.53 / −1.94 |
| Park factor (0.10 log) | 0.27 | −0.49 (−2.1) | −0.13 (−0.1) | +1.60 / −3.13 | **+4.79 (4.2)** | +4.67 / +5.97 |
| Venue residual `vres` (run) | 0.22 | −0.14 (−0.6) | −0.24 (−0.2) | +0.08 / −2.19 | +1.83 (1.5) | +2.27 / −0.42 |
| Coors Field | — | −0.37 (−0.6) | −3.43 (−1.0) | −3.38 / −0.28 | +6.86 (2.1) | +7.20 / +8.49 |
| Temperature (10°F, outdoor) | 1.01 | +0.12 (2.1) | +0.26 (0.9) | +0.06 / +0.62 | −0.29 (−1.0) | −0.35 / −0.19 |
| Wind out (10 mph, outdoor) | 0.63 | +0.10 (1.1) | +0.45 (1.0) | +0.53 / +0.02 | **−1.22 (−2.8)** | −0.79 / −2.35 |
| Roof closed or dome | — | +0.21 (1.4) | +1.20 (1.5) | +2.03 / −1.45 | +0.37 (0.5) | +0.64 / −0.28 |

Reading:

- **Starters.** Nothing. A 0.49-run spread in the starter proxy moves the residual by 0.01 run.
- **Bullpens.** Quality and three-day load: nothing on ceilings, signs flip. Extra innings yesterday lifts floors by about 2 points in both parts, as CLA-086 §5.3 found.
- **Park.** On ceilings, nothing; the sign flips between parts. On floors, a strong and stable effect (§6).
- **Coors.** Within its own closing-total cells (10.5 and up) it is no worse than other high-total games on ceilings. Its ceiling problem is the high close, which §7.2 handles by not emitting.
- **Temperature.** About 0.12 run per 10°F is left in the mean, from 2023–24 only. The tail effect is a quarter-point per 10°F and not significant.
- **Wind.** Out helps floors and in hurts them, in both parts. On ceilings the sign is right and the size is under half a point per 10 mph.
- **Roof.** Sign flips. Not supported.
- **Scoring form.** The one feature with a ceiling effect of the same sign in both parts (§4.4).

### 4.3 Walk-forward logistic with features (test 2024 and 2025; 3,993 games; 15,972 legs at +6 to +9) [M]

`M0` = rung, anchor, anchor type, price. Each row adds a feature group to `M0`.

| Model | Added | Predicted bust % | Realized | Brier | Log loss | Brier vs M0 (z) |
|---|---|---|---|---|---|---|
| M0 | — | 6.63 | 6.64 | 0.06124 | 0.23820 | — |
| PW | Coors, park factor, temperature, wind, roof | 6.63 | 6.64 | 0.06142 | 0.23934 | +0.000178 (+1.7) |
| SB | starter proxy, thin starter, bullpen proxy, load, extras, scoring form | 6.60 | 6.64 | 0.06126 | 0.23816 | +0.000019 (+0.3) |
| OFF | scoring form only | 6.48 | 6.64 | 0.06118 | 0.23775 | −0.000060 (−1.0) |
| ALL | everything | 6.70 | 6.64 | 0.06147 | 0.23941 | +0.000232 (+1.9) |

By fold (Brier, M0 / PW / SB / OFF / ALL): 2024 0.06020 / 0.06021 / 0.06028 / 0.06020 / 0.06032; 2025 0.06273 / 0.06314 / 0.06266 / 0.06258 / 0.06312.

M0 calibration bins: predicted bust 2.62% → 2.99% realized (1,071 legs); 4.02 → 3.90 (4,750); 6.44 → 6.83 (5,700); 10.64 → 10.22 (4,451). By rung: +6 10.30 → 10.04; +7 7.28 → 7.54; +8 5.22 → 5.31; +9 3.73 → 3.68.

**Park and weather features make ceiling predictions worse. Starter and bullpen features add nothing. Scoring form helps slightly, and only in 2025.**

### 4.4 Flags against the market-only prediction (same 15,972 test legs) [M]

"Excess" = realized bust rate minus what M0 predicted for the flagged legs. z is date-clustered.

| Flag | Games | Predicted bust % | Realized | Excess (z) | Excess 2024 / 2025 |
|---|---|---|---|---|---|
| **Hot offences** (`off` ≥ +0.64: the full-sample top tenth, 8% of test games) | 313 | 6.72 | 9.90 | **+3.18 (2.2)** | +4.30 / +2.12 |
| Cold offences (`off` in the bottom third) | 1,481 | 6.55 | 6.20 | −0.35 (−0.7) | +0.25 / −1.10 |
| Wind out 10+ mph | 459 | 6.76 | 8.12 | +1.36 (1.2) | +1.45 / +1.21 |
| Wind in 10+ mph | 184 | 6.41 | 6.52 | +0.11 (0.1) | −1.09 / +1.60 |
| 85°F and up | 526 | 7.19 | 7.98 | +0.79 (0.7) | +0.46 / +1.19 |
| Under 65°F | 716 | 6.25 | 5.34 | −0.91 (−1.3) | −1.06 / −0.75 |
| Coors Field | 125 | 8.69 | 10.00 | +1.31 (0.6) | +0.34 / +2.92 |
| Hitter park, not Coors (`pf` > 0.02) | 728 | 6.72 | 5.49 | −1.23 (−1.6) | −0.20 / −2.63 |
| Pitcher park (`pf` < −0.02) | 1,005 | 6.28 | 6.47 | +0.19 (0.3) | −0.57 / +1.31 |
| Roof closed or dome | 710 | 6.49 | 7.46 | +0.97 (1.1) | +2.52 / −1.67 |
| Extra innings yesterday | 378 | 6.64 | 7.14 | +0.50 (0.4) | +0.95 / −0.17 |
| Thin starter | 610 | 6.66 | 6.60 | −0.06 (−0.1) | −1.06 / +1.38 |
| Weak starters (`sx` ≥ +0.45; 8% of test games) | 329 | 6.91 | 6.84 | −0.07 (−0.1) | −0.58 / +0.60 |
| Strong starters (`sx` ≤ −0.80; 11%) | 421 | 6.11 | 6.41 | +0.30 (0.3) | −0.05 / +0.74 |
| Weak bullpens (`bp` ≥ +0.30; 13%) | 517 | 7.23 | 6.24 | −0.99 (−1.0) | −2.50 / +0.65 |
| Heavy three-day load (35+ runs allowed) | 366 | 6.88 | 7.24 | +0.36 (0.3) | −0.38 / +1.26 |

- **Hot offences** is the only flag above z = 2 with the same sign in both years. The excess is 0.42 in log-odds, worth about 1.2 runs of gap [D]. On the full 2023–2025 sample, away from Coors and from closes of 10.5 and up, NO Over +8 hit 93.07% in 606 hot games against 95.06% in 5,427 others. Caveats: sixteen flags were tested, so about 0.7 would exceed |z| = 2 by chance; the 0.64 threshold is the full-sample top tenth; 2023 supplied half the hot games.
- **Wind out, heat, cold.** Signs agree with physics and across years; none reaches z = 1.4.
- **Everything about pitchers.** Signs flip between years.

### 4.5 How a ceiling busts (6,350 games with line scores) [M]

| | All games | Busts of +8 (341) | Floor misses at −6 (337) |
|---|---|---|---|
| Runs in innings 1–5 / later | 5.01 / 3.92 | 10.65 / 8.92 | 1.20 / 0.92 |
| Share of runs after the fifth | 44% | 46% | 43% |
| Extra innings | 9% | 12% | 6% |
| One team scored 10+ | 14% | 92% | 0% |
| Both teams scored 7+ | 5% | 60% | 0% |
| Margin of 7 or more | 13% | 41% | 0% |

A bust needs big innings early and late in the same proportion as any game. It is not a bullpen event, which is why bullpen features have no purchase on it.

---

## 5. Umpires

### 5.1 What is on disk [M]

- Plate umpires for 15 games on one date (`samples/sched.json`). The cached 2023–2025 schedules were pulled without officials (zero occurrences of the field). `data/ref/retrosheet/` is empty. Savant's `umpire` column is empty in all 4,424 sample pitches [R, CLA-063 §4.8].
- **No umpire result in this report is measured.** What follows is arithmetic and a pre-registered test.

### 5.2 How large can an umpire effect on a tail leg be? [D, with one assumption]

- Game-to-game spread of (total − close): 4.39 runs [M, 10,453 games].
- A plate umpire works roughly 30 games a season [U]. One season's mean residual for one umpire has a standard error of 4.39 ÷ √32 = 0.78 run. Single-season umpire run tables are noise.
- True between-umpire spread `τ` is not measurable here. Taking 0.15 to 0.30 run per game [A]:

| `τ` (runs) | Shrinkage constant (games) | Weight on 32 games | 100 | 300 | 600 |
|---|---|---|---|---|---|
| 0.15 | 857 | 0.04 | 0.10 | 0.26 | 0.41 |
| 0.20 | 482 | 0.06 | 0.17 | 0.38 | 0.56 |
| 0.30 | 214 | 0.13 | 0.32 | 0.58 | 0.74 |

- One run of unpriced mean shift is worth about 0.35 in log-odds at these rungs (§3.3). So:

| Unpriced shift | A 95.5% leg becomes | A 96.9% leg becomes |
|---|---|---|
| 0.1 run | 95.35% | 96.79% |
| 0.2 run | 95.19% | 96.68% |
| 0.3 run | 95.03% | 96.57% |
| 0.5 run | 94.69% | 96.33% |

- A veteran with 300 plate games and an observed +0.5 run per game shrinks to about +0.19 run (`τ` = 0.20), which is 0.3 point on a 95.5% leg even if the market ignores him entirely. Assignments are public before the close, so the market does not ignore him entirely.
- **Conclusion.** An umpire cannot move a tail leg by the 2 points the promotion rule asks of a veto (§10). The right form is a small capped term in the probability, logged in shadow.

### 5.3 Feature definitions

```
regime(game)      = "pre" for seasons through 2025, "abs" from 2026 (challenge system)
ump_run_idx(u, d) = Σ (final total − closing total) over u's plate games before d in the current regime,
                    plus 0.5 × the same sum from the earlier regime,
                    divided by (weighted games + 480)                       # 480 = shrinkage for τ = 0.20
ump_games(u, d)   = weighted game count behind the index
ump_k_oe, ump_bb_oe = strikeouts and walks over expected per batter faced, as defined in CLA-063 §4.8
ump_known         = plate umpire posted by the feed before the decision, with ump_known_ts
```

- The index uses the residual against the close, so the umpire is not credited with the pitchers and parks he happened to draw.
- `ump_known = false` → index 0. The rotation rule (yesterday's first-base umpire takes the plate) is not used until its hit rate is measured [U].
- Logged term: `ump_logit = 0.35 × ump_run_idx`, capped at ±0.10. It is written to the shadow row and changes neither `p_cal` nor the tier. Flags `F11_UMP_HIGH` / `F12_UMP_LOW` at |index| ≥ 0.10 run are log-only.

### 5.4 Data pull and pre-registered test (job J1, §12)

- **Pull.** Stats API schedule with the officials field for 2021–2026, one request per date, about 1,100 requests. The specialist measured the field as 100% filled on its own pull [R, `mlb_specialist/PLAN.md`]. Cross-check plate umpires against Retrosheet game logs for 2021–2025.
- **Test 1, mean.** Slope of (total − close) on the as-of index inside exact-close cells, date-clustered, 2022–2025 and separately 2026. With an index spread of 0.10–0.15 run the slope's standard error is 0.29–0.43 [D]. A fully unpriced umpire gives a slope near 1 (z of 2.3–3.5). A half-priced one gives z near 1.5 and cannot be told from zero.
- **Test 2, tail.** The §4.4 table for the top and bottom tenth of umpires against the L3 prediction.
- **Decision rule.** Keep the model term only if Test 1 has z ≥ 2 with the same sign in both halves and in 2026 alone. Otherwise the umpire stays a logged field. No outcome of these tests creates a veto.

---

## 6. Floors (YES Over a low rung)

### 6.1 Market-only (2021–Aug 2025) [M]

| Gap below the close | 4.5 | 5.0 | 5.5 | 6.0 | 6.5 | 7.0 | 7.5 | 8.0 |
|---|---|---|---|---|---|---|---|---|
| Legs | 4,460 | 5,692 | 4,592 | 5,783 | 4,619 | 5,623 | 4,010 | 3,900 |
| Hit % | 88.21 | 91.76 | 93.68 | 96.21 | 97.36 | 98.63 | 98.88 | 99.67 |

At a fixed gap the hit rate falls as the close rises: gap 6.0 hit 97.68% at a close of 7.5, 96.01% at 8.5, 94.55% at 9.5 and 92.70% at 10.5 and up.

Walk-forward, test 2022–2025, 31,991 legs with gap 4.5 to 8:

| Model | Predicted miss % | Realized | Brier | Log loss | Brier vs F1 (z) |
|---|---|---|---|---|---|
| T0: as-of rate by gap only | 4.44 | 4.56 | 0.04227 | 0.17054 | +0.000241 (+4.0) |
| F1: gap, anchor | 4.34 | 4.56 | 0.04203 | 0.16776 | — |
| F2: F1 + whole-number anchor | 4.34 | 4.56 | 0.04203 | 0.16778 | +0.000003 (+0.6) |
| F3: F2 + price | 4.34 | 4.56 | 0.04203 | 0.16777 | +0.000007 (+0.2) |

- The anchor level is essential for floors (z = 4.0). Anchor type and price add nothing.
- F3 bins: predicted miss 1.07% → 1.04% realized; 2.88 → 3.36; 5.49 → 6.29; 10.70 → 10.70. The middle bins miss 0.5–0.8 point more often than predicted.
- Season swings are large: predicted 4.2 / 4.4 / 4.4 / 4.3%, realized 4.09 / 5.30 / 3.82 / 5.18% for 2022 to 2025. Floors carry a 1.5-point margin in §7.3 for this reason.
- Fitted (all data): `logit P(miss) = −3.349 − 0.910·(g − 6) + 0.377·(tl − 8.5) + 0.052·[whole] − 0.607·10·(over_novig − 0.5)`.

### 6.2 Park factor and other features on floors [M]

Buckets of the as-of park factor, 6,352 games:

| Park bucket | Games | YES Over −5 | −6 | −7 | −6: 2023–24 / 2025 |
|---|---|---|---|---|---|
| Pitcher park (`pf` < −0.02) | 1,358 | 93.08 | 97.13 | 99.12 | 97.49 / 96.26 |
| Neutral | 3,230 | 89.63 | 94.83 | 98.02 | 94.74 / 95.07 |
| Hitter park, not Coors (`pf` > 0.02) | 966 | 87.68 | 93.17 | 96.89 | 94.39 / 90.55 |
| Coors Field | 177 | 80.23 | 85.88 | 93.22 | 85.38 / 87.23 |
| Fewer than 20 home games on record | 621 | 89.21 | 93.56 | 97.58 | 93.66 / 90.91 |

The Coors row holds its 177 games with 20 or more home games already on record; the other 20 Coors games (early 2023) sit in the last row. Part of this gradient is the anchor level (pitcher parks have low closes). The within-close slope in §4.2 removes that and still shows +4.8 points of floor misses per 0.10 of log park factor (z = 4.2; 4.7 and 6.0 in the two parts).

Walk-forward with features, test 2024 and 2025, 11,979 legs at −5, −6, −7:

| Model | Added to M0 | Brier | Log loss | Brier vs M0 (z) | By fold, 2024 / 2025 |
|---|---|---|---|---|---|
| M0 | — | 0.04948 | 0.19589 | — | 0.04325 / 0.05833 |
| PFX | Coors, park factor | 0.04934 | 0.19466 | −0.000142 (−1.2) | 0.04313 / 0.05815 |
| WX | temperature, wind, roof | 0.04945 | 0.19561 | −0.000032 (−0.9) | 0.04325 / 0.05826 |
| SB | starters, bullpen, load, form | 0.04946 | 0.19562 | −0.000020 (−0.2) | 0.04319 / 0.05837 |
| SEL | Coors, park factor, wind, extras, thin starter | 0.04927 | 0.19404 | −0.000210 (−1.5) | 0.04311 / 0.05802 |
| ALL | everything | 0.04928 | 0.19423 | −0.000202 (−1.4) | 0.04310 / 0.05806 |

- The park-factor coefficient was +0.62 and +0.71 per 0.10 in the two training windows; the Coors dummy beside it was near zero (+0.10, −0.06). Coors is the largest park factor, not a separate case.
- PFX improved both folds; the pooled gain is not significant (z = −1.2). `SEL` was chosen after looking at §4.2 on the full sample, so its gain is optimistic.
- Wind: floors hit 95.90% with wind out 10+ mph (683 games), 94.56% otherwise, 93.08% with wind in 10+ (289).
- A likely mechanism [H]: at a given close, a hitter park implies better pitching, and games of two runs or fewer need good pitching.

---

## 7. Specification v1 (`cla121-v1`)

### 7.1 Inputs

| Field | Definition | Source | Known by |
|---|---|---|---|
| `anchor_total`, `anchor_over_novig` | Sharp main total and its no-vig over probability (Pinnacle first, else the median of available books), with capture time | `sharp_lookup` odds feed | Open onward |
| `rung`, `gap`, `whole_close` | §2.2 | Kalshi ticker, anchor | With the quote |
| `sp_status_home/away` | CONFIRMED when the lineup card lists the starter | Lineup feed | Lineup lock |
| `off_form` | `off` of §2.3 | Stats API scores | Morning |
| `park_lf` | `pf` of §2.3, keyed on venue id and home team | Stats API scores | Morning |
| `roof_state` | outdoor, open, closed, dome, UNKNOWN | Venue table, roof report | T−90 min |
| `wind_out_fc`, `temp_fc` | Forecast for the first-pitch hour at the stadium; wind projected on the home-plate-to-centre-field bearing | Forecast feed, stadium bearings (CLA-032 §5.2) | T−3 h |
| `bp_prev_extras`, `sp_thin` | §2.3 | Stats API | Morning; lineup lock |
| `ump_id`, `ump_known_ts`, `ump_run_idx`, `ump_games` | §5.3 | Stats API officials | When posted |

### 7.2 Hard gates (any failure: not emitted)

| Code | Gate |
|---|---|
| H1 | Regular season. `anchor_total` ≤ 10.0. Ceiling `gap` ≥ 7.5 after enforced demotions; floor `gap` ≥ 6.0. Floors are blocked at Coors Field and when the roof state is unknown |
| H2 | Decision at least 10 minutes before first pitch. Live markets are out of scope |
| H3 | Both starters CONFIRMED. Until then the row has status `PENDING_SP` |
| H4 | Independence (§8), set by the ticket builder |
| H5 | Ask at or below `floor(100 × p_cal)` cents and never above 98¢; spread at most 4¢; size at least 5 |
| H6 | Ask not more than 5¢ below that ceiling [H, as CLA-086] |
| H7 | Tier A or B (§7.3) |
| H8 | Anchor captured within 30 minutes and moved less than 0.5 run since; forecast no older than 6 hours for outdoor games |

### 7.3 Probability and tiers

```
ceiling:  z = −2.911 − 0.355·(gap − d − 8.5) + 0.130·(anchor − 8.5) − 0.166·whole + 1.091·10·(clip(over_novig, 0.47, 0.53) − 0.5)
floor:    z = −3.349 − 0.910·(gap − d − 6.0) + 0.377·(anchor − 8.5) + 0.052·whole − 0.607·10·(clip(over_novig, 0.47, 0.53) − 0.5)
p_cal   = min(1 − 1/(1 + e^(−z)), 0.98)
p_lb    = p_cal − 0.010 (ceiling) or − 0.015 (floor)
d       = sum of enforced demotions in runs (§7.5)
p_shadow = same with enforced + shadow demotions (logged, never used for the tier)
Tier A: p_cal ≥ 0.96 and p_lb ≥ 0.95.   Tier B: p_cal ≥ 0.93 and p_lb ≥ 0.92.   Otherwise not emitted.
```

- The margins are judgment [H] set from the walk-forward errors: at most 0.5 point by bin for ceilings (§3.3), up to 0.8 for floors (§6.1).
- The price clip bounds the price term at ±0.33 in log-odds. It was fitted on a six-retail-book consensus; whether a single sharp book's price carries the same weight is untested (job J2).

### 7.4 Lowest qualifying ceiling rung by anchor [D from §7.3, neutral price]

| Anchor | Lowest Tier B rung (gap, `p_cal`) | Lowest Tier A rung (gap, `p_cal`) |
|---|---|---|
| 6.5 | NO Over 14.5 (8.0, 95.2%) | NO Over 15.5 (9.0, 96.6%) |
| 7 | 14.5 (7.5, 94.9%) | 15.5 (8.5, 96.4%) |
| 7.5 | 15.5 (8.0, 94.6%) | 16.5 (9.0, 96.2%) |
| 8 | 15.5 (7.5, 94.2%) | 17.5 (9.5, 97.1%) |
| 8.5 | 16.5 (8.0, 93.9%) | 18.5 (10.0, 96.9%) |
| 9 | 16.5 (7.5, 93.4%) | 18.5 (9.5, 96.7%) |
| 9.5 (half-run demotion) | 18.5 (9.0, 94.2%) | 20.5 (11.0, 97.0%) |
| 10 (half-run demotion) | 18.5 (8.5, 93.7%) | 20.5 (10.5, 96.8%) |
| 10.5 and up | not emitted | not emitted |

Price sensitivity at an anchor of 8.5: NO Over 17.5 is 95.6% at a neutral price, 94.9% with the over at 51.5%, 96.3% with the over at 48.5%. NO Over 18.5 is 96.9 / 96.4 / 97.4%.

**NO Over 13.5 fails the minimum gap at every anchor of 6.5 or more** (it is Tier B, 95.5%, only at an anchor of 6). If the Kalshi ladder stops at 13.5 or 14.5 [U], this family has almost no pre-game supply and the first task of 2027 is to record the ladder (job J3).

Floors at a neutral price [D]: YES Over 2.5 is 96.6% at an anchor of 8.5 and 97.2% at 9; YES Over 3.5 is 95.1% at 9.5 and 96.0% at 10; YES Over 1.5 is 97.7% at 7.5. The observed rate for YES Over 2.5 at 8.5 was 96.0% (2,630 games), 0.6 point under the formula, which the 1.5-point floor margin covers.

### 7.5 Flags

| Flag | Condition | Ceiling | Floor | Basis |
|---|---|---|---|---|
| F1 `COORS` | venue id 19 | ENFORCE: demote 1.0 run (most games already fail H1) | BLOCK | §6.2; CLA-086 R5 |
| F15 `HIGH_TOTAL` | anchor 9.5–10 | ENFORCE: demote 0.5 run | — | §3.3 |
| F2 `HOT_OFFENCE` | `off_form` ≥ +0.64 | SHADOW: demote 1.0 run | log | §4.4 |
| F3 `WIND_OUT` | outdoor, `wind_out_fc` ≥ 10 | SHADOW: demote 0.5 run | PREFER (ranking only) | §4.4, §6.2; CLA-086 R6 |
| F4 `WIND_IN` | outdoor, `wind_out_fc` ≤ −10 | log | SHADOW: demote 0.25 run | §4.2, §6.2 |
| F5 `HEAT` / F6 `COOL` | outdoor, forecast ≥ 85°F / under 65°F | log | log | §4.4 |
| F7 `HITTER_PARK` | `park_lf` > 0.02, not Coors | log | SHADOW: demote 0.25 run | §6.2 |
| F8 `PITCHER_PARK` | `park_lf` < −0.02 | log | PREFER | §6.2 |
| F9 `BP_EXTRAS` | either team played extras yesterday | log | PREFER | §4.2; CLA-086 R7 |
| F10 `SP_THIN` | either starter under 3 weighted starts | log | SHADOW: demote 0.25 run | §4.2 |
| F11 / F12 `UMP_HIGH` / `UMP_LOW` | \|`ump_run_idx`\| ≥ 0.10 | log | log | §5 |
| F13 `UNKNOWN_ROOF` | roof state unknown | treated as indoor | BLOCK | CLA-086 R10 |
| F14 `POSTSEASON` | not regular season | not emitted | not emitted | no table |

"SHADOW" means `p_cal` and the tier are unchanged; `p_shadow` and the flag are logged so the rule can be graded (§10).

**Not supported, logged only, no action:** starter quality proxy, bullpen quality proxy, three-day load, roof, venue residual, day or night.

### 7.6 Changes this makes to the CLA-086 MLB table

| CLA-086 §7.4 | This spec |
|---|---|
| Class = offset `k` × five bands | Exact gap, anchor level, anchor type and price in one formula |
| Half-run and whole-number closes share a class | Whole-number closes are about 0.9 point safer at the same `k`; half-run closes about 0.3 point less safe than the class rate |
| Price on the main total unused | ±0.7 point on a 95.6% leg across the usual price range |
| 10.5 and up: Tier B from +10 | Not emitted (model 2 points too optimistic out of sample there) |
| R6 wind out: shadow-demote one offset | Half a run, still shadow |
| R5 Coors ceilings: demote one offset | Kept; mostly moot under the 10.5 rule |
| No scoring-form flag | F2 added in shadow |
| No floor park flags beyond Coors | F7, F8 added in shadow / as a preference |

---

## 8. Exposure caps and ticket rules (dollars)

Carried from CLA-086 §8 so one ledger serves every sport, with two MLB additions.

| Cap | Value |
|---|---|
| Per game, all rungs and both families | Combined stake of tickets carrying that game's booster at most **$15**, on at most **2 tickets** |
| Per ticket | At most 2 MLB boosters from one date (same-date dispersion 1.10 [R, CLA-086 §6.1]); product of `p_lb` over all boosters at least 0.85 |
| Per date | At most 4 distinct MLB booster games in use; combined stake of tickets that depend on one date's MLB boosters at most **$30** |
| Shared weather (new) [H] | At most 1 ceiling per ticket from games flagged F3 or F5 in the same city on the same date |
| Shadow-flagged ceilings (new) [H] | While F2 is in shadow, a ticket staked above **$10** does not take an F2-flagged ceiling |
| Same game | One booster per game. That game carries no other leg on the ticket: no player prop, moneyline, run line, team total or first-five market. A total ceiling and a run-line ceiling of one game are close to the same bet (joint bust 2.9 times independence [R, CLA-086 §6.2]) |
| Capped rung | Take the next-ranked **different game**. Never an inner rung of the capped game |

Dollar example [H, placeholder prices]: a $10 protected ticket quoted 1.31× returns $13.10. One Tier A ceiling at a 96¢ ask with full credit lifts the quote to about 1.36× ($13.65, +$0.55) and multiplies the win probability by about 0.965. If the ask is 1¢ above the true rate, the leg costs about 1% of the ticket's expected return (at most $0.14 here).

---

## 9. Shadow output

Path [H]: `research/live_snipe/boosters/shadow/tail_booster_shadow_mlb.jsonl`, appended. **One row per game, family and refresh for every game on the slate**, including blocked and pending games and the best non-emitted rung, so the gates and flags can be graded. The row extends the `tail_booster/2` record of CLA-086 §9.

| Field | Type | Note |
|---|---|---|
| `schema`, `spec_version` | string | `tail_booster/2`, `cla121-v1` |
| `slate_date`, `sport`, `series`, `family`, `game_id`, `away`, `home`, `venue_id`, `start_utc` | mixed | `sport` = MLB, `series` = KXMLBTOTAL |
| `obs_ts`, `minutes_to_start` | string, number | Grader uses the first READY row and the last row before T−10 |
| `ticker`, `side`, `rung`, `gap`, `gap_after_enforced`, `whole_close` | mixed | |
| `anchor_total`, `anchor_over_novig`, `anchor_source`, `anchor_age_min`, `anchor_move` | number, string | |
| `ask`, `bid`, `spread`, `size`, `quote_ts` | number | Null when no market |
| `alt_novig_p`, `alt_book` | number, string | De-vigged sportsbook alternate total at the rung when available |
| `p_base`, `p_cal`, `p_lb`, `p_shadow`, `tier`, `lambda` | number, string | `p_base` has no demotion; `lambda` = (1 − `p_cal`) ÷ ln(1 ÷ ask) |
| `off_form`, `park_lf`, `park_n` | number | |
| `roof_state`, `wind_out_fc`, `wind_speed_fc`, `temp_fc`, `forecast_run_utc` | mixed | Forecast, never the observed value |
| `sp_home_id`, `sp_away_id`, `sp_status_home`, `sp_status_away`, `sp_thin`, `sx` | mixed | `sx` logged for the record only |
| `bp_prev_extras`, `bp_ra3` | bool, number | |
| `ump_id`, `ump_known_ts`, `ump_run_idx`, `ump_games`, `ump_regime`, `ump_logit` | mixed | Null until posted |
| `F1` … `F15`, `prefer`, `demote_enforced`, `demote_shadow` | bool, number | |
| `gates` (H1–H8), `status`, `veto_reasons`, `selected_for_ticket` | object, string, list, bool | Status: `PENDING_ANCHOR`, `PENDING_SP`, `READY`, `BLOCKED`, `CAPPED` |
| `rules` | object | `protected_picks_ticket_required: true`, `yes_player_prop: false`, `prot_series_required: false`, `core_six_sports_only: true`, `dabble_slip_legs: 16`, `capped_rung_action: "switch_game"` |
| Graded later: `final_total`, `innings`, `f5_runs`, `hit` | number, bool | |
| Graded later: `close_total`, `close_over_novig`, `gap_at_close` | number | Drift after the decision |
| Graded later: `wind_out_obs`, `temp_obs`, `ump_actual_id`, `sp_actual_home`, `sp_actual_away` | mixed | Checks forecasts, postings and confirmations |

Nightly grader: hit rate by family and tier; Brier and log loss of `p_cal`, `p_shadow`, the ask and `alt_novig_p` on the same rows; calibration by tier with date-clustered errors; flagged against unflagged excess over `p_base` for every flag; forecast wind and temperature error; share of games with the umpire posted by T−90.

---

## 10. Promotion criteria

Unit: one game-family, the first READY row. The binomial pass rates are from CLA-086 §10 [R].

| Decision | Rule |
|---|---|
| Certify Tier A ceilings as "95% or better" | 400 graded rows with at least 380 hits (passes 7% of the time at a true 93%, 56% at 95%, 87% at 96%) |
| Certify Tier B as "93% or better" | 300 rows with at least 279 hits (passes 5% at a true 90%, 56% at 93%, 95% at 95%) |
| Calibration, every group | Realized hit rate within 2.0 points of mean `p_cal`; Brier of `p_cal` no worse than the ask on the same rows, and no worse than `alt_novig_p` by more than 0.002 |
| Kill switch | Suspend a tier if its first 150 rows have 137 or fewer hits, or its first 100 have 90 or fewer |
| Promote a SHADOW demotion to ENFORCE (F2, F3, F4, F7, F10) | At least 150 flagged and 300 unflagged graded rows; flagged excess over `p_base` at least 2 points; same sign in each half; `p_shadow` Brier no worse than `p_cal` on the flagged rows |
| Drop a SHADOW demotion | After 300 flagged rows the excess is under 1 point or the sign has reversed |
| Promote a PREFER to a probability bonus (F3, F8, F9 on floors) | Same counts; flagged rows hit at least 2 points above `p_base` in each half |
| Umpire term | §5.4 only. Never a veto |
| Price term on a sharp anchor | Keep if, on the first 400 rows, `p_cal` with the term has log loss no worse than without it; else set `b_price` to 0 and refit |
| Live use | Owner decision after the tier is certified, calibration holds, and the forecast feed's wind error at first pitch averages 4 mph or less over 100 outdoor games |
| Refit | November only, from completed seasons. Never in season |

Time to a verdict [D]: about 15 games a day. If the ladder supplies a Tier A rung for most games, 400 rows take about four weeks. F2 flagged 8% of games in 2024–25 (313 of 3,993), so 150 flagged rows need roughly 1,900 games: early August 2027.

---

## 11. Prototype and pseudocode

`CLA-121_scripts/cla121_mlb_tail_boosters_proto.py` (**not executed**) holds the probability functions, the as-of feature helpers, flag evaluation, gates, the candidate record and the grader. `cla121_model_v1.json` holds every coefficient and threshold. Decision pass:

```
for game in slate(date):
    anchor  = sharp_lookup(game)                       # total, over_novig, capture time
    if anchor is None:                     write_shadow(status=PENDING_ANCHOR); continue
    feats   = asof_features(game, before=date)         # off_form, park_lf, bp_prev_extras, sp_thin
    wx      = forecast(game.venue, first_pitch_hour)   # null indoors
    ump     = posted_plate_umpire(game)                # may be None
    flags   = flags_for(game, feats, wx, ump)          # F1..F15
    for family in (total_ceiling, total_floor):
        for quote in kalshi_ladder(game, family):      # every listed rung
            gap     = quote.rung − anchor.total  (ceiling)   or   anchor.total − quote.rung  (floor)
            d_enf   = Σ enforced demotions;  d_shadow = Σ shadow demotions
            p_base  = 1 − P_bust(gap, anchor)                 # §7.3
            p_cal   = min(1 − P_bust(gap − d_enf, anchor), 0.98)
            p_shadow= min(1 − P_bust(gap − d_enf − d_shadow, anchor), 0.98)
            gates   = H1..H8 (H4 left to the ticket builder)
            status  = PENDING_SP if starters unconfirmed else READY if all gates pass else BLOCKED
        keep the lowest-gap READY rung of the best tier; write one shadow row per family
rank READY rows: Tier A before B; p_lb descending; PREFER ahead of ties; lambda ascending; one row per game
```

Integration note [H]: `research/live_snipe/tail_total_boosters.py` (BP-88) maps `KXNHLTOTAL`, `KXNBATOTAL` and `KXNFLTOTAL` only (line 32) and its thresholds are per-sport constants (lines 35–57); `KXMLBTOTAL` appears only in the placer's series set (`fast_parlay_placer.py:62`). An MLB branch needs the anchor's no-vig over price as an input. I read the builder's outline, not its body, so whether an existing helper already carries that price is not checked [U]. No production file was edited.

---

## 12. Jobs before Opening Day 2027

| Job | Content | Done when |
|---|---|---|
| J1 Umpires | Pull officials 2021–2026; build `ump_run_idx`; run §5.4; measure when the plate umpire is posted and the rotation rule's hit rate | Test table filed; term kept or zeroed |
| J2 Sharp anchor | Load Odds API MLB closes (Pinnacle), apply the CLA-046 live-line filter, refit §3.3 on the sharp total and price | Coefficients compared with this file |
| J3 Kalshi ladder | Record `KXMLBTOTAL` rungs, asks and sizes from the first listed games | Supply by anchor known; §7.4 confirmed or the family shelved |
| J4 Forecast feed | Stadium coordinates and centre-field bearings; forecast against observed first-pitch wind on 100 outdoor games | Mean absolute wind error reported |
| J5 2026 season | Add 2026 lines and scores; rerun §3.3 with 2026 as a test season (first challenge-system year) | L3 calibration on 2026 within 1 point |
| J6 Pitcher lines | Stats API box scores for starter innings and reliever pitch counts; rerun §4.3 once with real starter and bullpen features | If still null, retire the group for this purpose |
| J7 Shadow | Wire the shadow writer and grader; run from the first regular-season slate | Rows flowing; nightly grade produced |

---

## 13. Caveats

- **Proxies.** Starter and bullpen features come from line scores. "No effect" means these proxies add nothing to the close; real pitcher data gets one retest (J6).
- **Retail consensus, not a sharp book.** The price term may be partly an artefact of taking a median number and a mean price across six books. It is clipped and has its own keep-or-drop rule.
- **Observed weather.** Backtests use first-pitch observations; live decisions use forecasts, which are noisier. The wind and temperature flags are shadow or log-only partly for this reason.
- **Multiple testing.** Sixteen ceiling flags were scored; hot offences alone cleared z = 2. Its threshold was set on the full sample.
- **Two folds.** The feature tests have two test seasons, one of them partial (2025 ends August 16).
- **Regime.** No 2026 game is in any number here.
- **Floors vary by year** by about ±0.8 point around the model.
- **No prices.** Nothing here compares a hit rate with a Kalshi ask.
- **Code state.** The line reference to `tail_total_boosters.py` reflects the file as read at about 9:20 PM PT on 2026-12-26; other agents edit it during the day.
