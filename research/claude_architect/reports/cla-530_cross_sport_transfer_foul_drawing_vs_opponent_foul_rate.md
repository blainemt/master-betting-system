# CLA-530: Cross-sport transfer of "foul drawing vs opponent foul rate" (catalog NCAAB-01)

**Author:** Claude Architect, worker 7. Personas: Devon (build), Maya (red team), Sora (open angle, §9).
**Date:** 2026-12-28, 01:10 to about 01:45 PT.
**Status:** research only. No bets, no RFQs, no production edits, no daemon actions, no commit.

**Data rules:**
- No SQLite, `-wal`/`-shm` or network source was opened.
- Every input is a sibling extract under `research/claude_architect/reports/`.
- Every row predates 2026-12-27 PT, so the Dec 27+ holdout stays sealed.

**Scripts, extracts and outputs:** `research/claude_architect/reports/CLA-530_scripts/`. The README there holds the program bodies.

**Tooling:** python3 is not available in this runner. Every computation ran as a one-line `jq` program: OLS by Gauss-Jordan elimination, date- or game-clustered sandwich standard errors, and Poisson rungs.

---

## 0. Verdict

**Promotions: 0.** No live change in any sport, no veto, no stake change ($0 either way).

The NCAAB-01 idea has two parts:
1. **Main effects.** A team that draws fouls draws more, and a team that commits fouls commits more.
2. **The matchup.** Drawer × allower produces more than the two effects added together.

These two parts transfer very differently.

| Part | Transfers? | Evidence (this brief) |
|---|---|---|
| Main effects: the drawer trait and the allower trait both persist | **Yes, in 5 of 6 sports** (NFL is the exception) | Persistence slopes 0.37–0.81 with z 1.9–21.5 in MLB, NBA, NHL, NCAAB and NCAAF; NFL z −0.3 / 0.9 |
| Matchup product term `(D−1)(A−1)` beyond additive | **No.** It is additive everywhere except one NBA personal-foul signal that does not reach free throws | Product z: MLB −0.50, NHL −0.22, NCAAB +0.67, NCAAF +1.31, NFL −0.11; NBA fouls −2.70, but NBA FTA −1.11 |
| Effect on real leg hit rate vs the Kalshi mid | **No** | NBA 4,731 legs at 85c+: points signed slope −0.25 ± 0.79 pp per SD (z −0.32); walk-forward ΔBrier +0.5 / +5.9 / −8.5 e-4 |
| Effect on tail totals and floors vs base or model | **No beyond what is already known** | NHL Over 9.5: 7.6% vs 7.1% between the extreme quintiles of expected chances. MLB K floors: product walk-forward ΔBrier +0.07 / −0.04 e-4 |

**One-line rule for Blaine:** treat whistle and foul matchups as additive and already priced. Do not build tickets, Dabble slips or boosters on drawer × allower matchups in any core sport.

**One shadow item survives, with no live effect.** NBA personal fouls are sub-additive in matchups where both sides are high:
- Product z −2.70, same sign in both halves of the season and on both home and away sides.
- 0 of 40 opponent-shift placebos reach that z.

It still fails promotion. The free-throw channel that would carry it to legs is null (z −1.11), its size is about −0.4 fouls per SD (a fraction of one free-throw attempt per team), and it is below t 3.0. It gets one pre-registered forward check on January data (§8.3). It is not a lead.

This closes the "foul drawing × opponent foul rate" row in every core sport. It agrees with the sibling family closures in CLA-517 (foul trouble), CLA-518 (FT drawing × usage) and CLA-525 (penalty drawing).

---

## 1. Background and prior work

Catalog row (`research/discovery/niche_micro_stats_catalog.md:86`):
- **Row:** NCAAB-01 "Foul drawing vs opponent foul rate".
- **Status:** ALREADY IN PAID FEED.
- **Inputs:** KenPom `FTRate` offence and defence, plus free box fouls and FTA.
- **Proposed use:** "Team offensive FT rate × opponent defensive FT rate; add actual opponent fouls per 100 possessions", for 90%+ Protected YES floors, a Blow-Up Veto and Dabble 16-leg prop edge.

Prior results this brief builds on (not re-derived):
- **CLA-344** (NCAAB-01 leg rules):
  - The matchup is "additive and weak". Expected fouls drawn correlates 0.33 with the realised rate.
  - Real NCAAB 90c+ legs sit on the mid in every foul class.
  - One shadow lead: high expected whistle → NO Over close+20 at 91.4% vs 87.4%, walk-forward z 2.4. It does not carry to the NBA.
- **CLA-518** (NBA-10 cross-sport):
  - The NBA FT-dependent × stingy dip is placebo-matched.
  - The NCAAB floor difference-in-differences is −0.4.
  - NHL tail runs opposite to the hypothesis.
  - NFL penalties do not persist.
  - NCAAF committed penalties persist at r 0.20.
- **CLA-525** (NHL-06 cross-sport):
  - MLB lineup walk drawing persists, but K floors move the wrong way.
  - NFL DPI costs the drawer about 13 yards.
- **CLA-339 / CLA-341 / CLA-246** (NHL): power-play chances and crew whistle are null for legs. A perfect whistle forecast is worth at most about 0.4 pp on NO Over 9.5.
- **CLA-517:** foul-trouble effects on legs are bounded at 0.1–1.2 pp.

**What is new here:**
1. A single estimator of the **matchup interaction**, run the same way in all six sports, with walk-forward ΔMSE.
2. A placebo-tested NBA drill.
3. A real-leg test of the NBA matchup term against Kalshi mids.
4. A new MLB pitcher-side walk rate (`pbr`) crossed with lineup walk drawing, tested on K floors and BF.
5. NHL and NCAAB tail-total cells for the product term, with an oracle bound.

---

## 2. Definitions (exact)

For each team-side `i` in game `g` on date `d`, all inputs are computed **strictly before date `d`**, within the season:

- `L` = league as-of rate per side (per game for NBA, NHL, NFL and NCAAF; per possession for NCAAB; per PA for MLB).
- `D_i` = drawer ratio. It is `(Σ drawn_i + k·L) / (n_i + k) / L`, where `drawn` means:
  - fouls drawn (NBA, NCAAB)
  - PP chances drawn (NHL)
  - penalty yards drawn (NFL, NCAAF)
  - the lineup's BB/PA (MLB)
- `A_o` = the opponent's allower ratio, with the same form over the opponent's committed events. In MLB this is the starting pitcher's BB/PA allowed.
- Shrinkage `k`:

  | Sport | k |
  |---|---|
  | NBA | 8 games |
  | NHL | 10 games |
  | NFL, NCAAF | 3 games |
  | MLB lineup | 150 PA (CLA-525) |
  | MLB pitcher | 100 PA |
  | NCAAB | CLA-344's own as-of rates |

- `yr` = realised drawn count / `L`.
- **Additive model:** `yr ≈ b0 + b1·(D−1) + b2·(A−1)`. b1 and b2 are the persistence slopes; 1 means the shrunk rate is fully predictive.
- **Matchup (product) term:** `x3 = (D−1)(A−1)`. Pure multiplicative (log5-style) combination predicts `D·A − (D + A − 1) = x3` exactly, so the slope of the calibrated additive residual on `x3` reads directly:
  - 0 = additive
  - +1 = multiplicative (super-additive)
  - negative = sub-additive

  This is the falsifiable version of the catalog's "FT rate × opponent FT rate".
- **Game expectation** (tails): `E_g = Σ_sides L·(b0 + b1(D−1) + b2(A−1))`. `X3_g` = Σ over the two sides of `x3`.
- **Cells:** `HH` = D ≥ q80 and A ≥ q80; `LL` = both ≤ q20; `HL` and `LH` are the off-diagonals.

Inclusion: both teams have at least 4 prior games (football: 2). MLB requires the pitcher's third start or later, the lineup at 300+ PA, and 15+ BF in the start.

---

## 3. Mechanism: do the traits persist, and is the matchup additive?

### 3.1 Cross-sport table

Sources: `out_mech.json`, `out_mech2.json`, `out_football.json`. SEs are clustered by date.

| Sport | Target (per side) | Sides | Dates | Persist D: b (z) | Persist A: b (z) | Product slope on calibrated residual b ± SE (z) | Walk-forward ΔMSE from product (MSE: null → additive) |
|---|---|---:|---:|---|---|---|---|
| MLB 2023–25 | Starter BB/PA vs lineup | 10,733 | 501 | 0.56 (8.9) | 0.78 (21.5) | −0.15 ± 0.30 (−0.50) | 2024 +0.0002 (0.553 → 0.525); 2025 −0.00002 (0.532 → 0.510) |
| NBA 2026-27 | Personal fouls drawn | 564 | 39 | 0.75 (5.2)ᵃ | 0.90 (5.5)ᵃ | **−8.04 ± 2.98 (−2.70)** | Dec −0.00038 (0.0347 → 0.0312) |
| NBA 2026-27 | FTA drawn | 564 | 39 | n/a | n/a | −2.21 ± 1.99 (−1.11) | n/a |
| NHL 2023-24 to Dec 26 | PP chances drawn | 8,532 | 565 | 0.44 (6.2)ᵃ | 0.56 (8.9)ᵃ | −0.18 ± 0.82 (−0.22) | 2024 / 2025 / 2026 all \|Δ\| < 5e-6 (0.228 → 0.223, 0.219 → 0.217, 0.217 → 0.214) |
| NCAAB Nov 9–Dec 23 | Fouls drawn per possession | 3,106 | 41 | 0.61 (13.2) | 0.66 (12.4) | +0.39 ± 0.59 (+0.67) | Dec +0.00003 (0.058 → 0.051) |
| NCAAF Nov–Dec 26 | Penalty yards drawn | 322 | 27 | 0.37 (1.9) | 0.67 (3.5) | +0.96 ± 0.73 (+1.31) | not run (n too small) |
| NFL wk 7–15 | Penalty yards drawn | 84 | 15 | −0.12 (−0.3) | 0.22 (0.9) | −0.18 ± 1.64 (−0.11) | not run |

ᵃ Persistence z from the first pass, which required at least 5 prior games (NBA n 532, NHL n 8,406). The slopes in `out_mech2.json` (at least 4 prior games) are NBA 0.81 / 0.92 and NHL 0.44 / 0.56.

**Reading (Devon):**
- Both sides of the matchup are real, stable traits wherever the event is frequent: MLB walks, NBA fouls, NHL power plays, NCAAB fouls.
- In NCAAF only the committing side persists. In the NFL neither side does over this short window, which matches CLA-518's r −0.04 / −0.15.
- The additive model removes 2–13% of out-of-sample MSE. The product term removes nothing in MLB, NHL and NCAAB across six walk-forward folds.

**Reading (Maya):**
- The raw additive residual (`out_mech.json`) shows large negative `HH` cells in every sport (MLB −0.184, NHL −0.228, NBA −0.121). This looks like a "matchup cap", but it is under-shrinkage, not interaction: raw `D + A − 1` assumes persistence 1, while the true slopes are 0.4–0.9.
- After calibration (`out_mech2.json`) the `HH` cells shrink to MLB −0.041 ± 0.039, NHL −0.049 ± 0.026 and NCAAB +0.007 ± 0.021.
- **Any future "matchup" claim must be tested on a calibrated additive residual.** A raw-sum residual manufactures a fake sub-additive cap in every sport.

### 3.2 NBA drill: the one non-null product term

Source: `out_nba_robust.json`.

| Check | Personal fouls drawn | FTA drawn |
|---|---|---|
| All (564 sides, Oct 20–Dec 25) | −8.04 ± 2.98 (z −2.70) | −2.21 ± 1.99 (z −1.11) |
| Oct–Nov only | −6.71 ± 4.74 (z −1.41) | −0.82 ± 2.83 (z −0.29) |
| Dec only | −9.13 ± 4.01 (z −2.28) | −2.50 ± 2.64 (z −0.95) |
| Home sides only | −7.02 ± 3.53 (z −1.99) | −2.72 ± 2.53 (z −1.07) |
| Away sides only | −9.35 ± 5.11 (z −1.83) | −1.70 ± 3.09 (z −0.55) |
| 40 opponent-shift placebos | SD 0.97, range −2.02 to +1.83; 0 of 40 ≤ −2.70 | SD 0.97, range −1.83 to +2.82 |
| Walk-forward (train Oct–Nov, test Dec) | b3 train −6.80; ΔMSE −0.00038 (1.2% of MSE) | n/a |

Cells on the calibrated residual: HH −0.068 ± 0.034 (24 sides), LL +0.011, HL +0.061, LH +0.064.

**Interpretation:** the personal-foul count is sub-additive.
- When a foul-drawing team meets a foul-prone team, officials call fewer fouls than the two tendencies add up to.
- When the tendencies are mismatched, they call more.
- This fits a per-game whistle-budget or game-management story. It is placebo-clean and keeps its sign out of sample.

**Why it does not matter for legs:**
1. **Size.** `x3` has SD 0.0022 on NBA sides. One SD is −0.018 in ratio terms, about −0.4 fouls drawn per team per game. The `HH` extreme is about −1.5 fouls.
2. **Channel.** Legs pay on points, and points come from FTA. The FTA product term is −1.1 z: not significant and a quarter the size. Many of the "missing" fouls are non-shooting fouls before the bonus.
3. **Bound.** About −0.4 FTA per team per SD, spread over 8–9 rotation players and at about 0.78 points per FTA, is under 0.05 points per player. That is under 0.1 pp on any 85c+ points floor.
4. **Power.** At z −2.70 it is below the 3.0 forward bar. Six sports plus the FTA variant make seven primary product tests, so a Bonferroni-adjusted 5% bar is |z| ≥ 2.69. It clears that by 0.01.

**Verdict:** a real but economically empty mechanism finding. Shadow only; one pre-registered January check (§8.3).

---

## 4. Leg-level tests

### 4.1 NBA: real Kalshi tracker legs vs the mid

Source: `out_nba_legs.json`, `out_nba_wf.json`.

**Population:**
- 4,731 legs on 88 games, Dec 3–25.
- Side mid 85c+, quote width ≤ 5c.
- Both teams have at least 4 prior games.
- Joined on `gid` + team to the leg's own team's matchup row; 10,685 of 13,215 panel legs joined.

**Statistics:** game-clustered SEs. "Hi" means top-quintile `x3`, the sub-additive (fewer fouls drawn) side.

| Market:side | n | Hit | Mid | Hit − mid (pp) | Hi cell (pp) | Lo cell (pp) | Slope per SD of x3 (pp, z) |
|---|---:|---:|---:|---|---|---|---|
| points:yes | 252 | 0.901 | 0.890 | +1.1 ± 1.8 | −7.2 ± 5.4 (38) | −3.7 ± 4.3 (54) | −1.96 ± 2.33 (−0.84) |
| points:no | 870 | 0.907 | 0.905 | +0.2 ± 0.9 | +1.4 ± 2.1 (185) | −0.1 ± 2.0 | −0.18 ± 0.82 (−0.22) |
| rebounds:yes | 541 | 0.909 | 0.897 | +1.2 ± 1.0 | −1.3 ± 2.2 | −2.2 ± 3.0 | +0.10 ± 1.28 (0.08) |
| rebounds:no | 810 | 0.926 | 0.909 | +1.7 ± 0.8 | −0.0 ± 2.3 | +1.3 ± 2.0 | −0.17 ± 0.93 (−0.19) |
| assists:yes | 340 | 0.909 | 0.908 | +0.0 ± 1.6 | −6.2 ± 4.6 (71) | +1.4 ± 3.8 | −2.09 ± 1.80 (−1.16) |
| assists:no | 703 | 0.906 | 0.914 | −0.8 ± 1.0 | +1.4 ± 2.2 | −0.1 ± 1.9 | +0.82 ± 0.89 (0.92) |
| threes:yes | 252 | 0.921 | 0.887 | +3.4 ± 1.8 | −3.5 ± 5.8 | −6.6 ± 6.3 | +2.23 ± 2.60 (0.86) |
| threes:no | 963 | 0.924 | 0.908 | +1.6 ± 0.9 | +2.2 ± 2.0 | +3.7 ± 1.9 | −0.59 ± 0.79 (−0.75) |

Pooled tests:
- **Points, signed** (YES +, NO −): −0.25 ± 0.79 pp per SD (z −0.32).
- **Placebo** (all non-points markets, signed): −0.02 ± 0.43 (z −0.04).

Walk-forward Brier, points legs only:

| Cut | Train n | Test n | Mid-only Brier | Side-recalibrated | + top-quintile x3 cell offset | Δ (e-4) |
|---|---:|---:|---:|---:|---:|---:|
| Dec 12 | 454 | 668 | 0.08379 | 0.08376 | 0.08381 | +0.5 |
| Dec 15 | 625 | 497 | 0.07884 | 0.07883 | 0.07942 | +5.9 |
| Dec 20 | 976 | 146 | 0.08945 | 0.09025 | 0.08940 | −8.5 (146 legs, 31 flagged) |

**Reading:**
- **Points YES:** the −7.2 pp "hi" cell is 38 legs at about 1.3 SE. The same players' assists YES legs dip by −6.2 pp in the same cell, which is the placebo pattern CLA-518 documented (game-script clusters, not free throws).
- **Brier:** mixed signs; no fold improves at a scale that matters.
- **Calibration:** the tracker mids are calibrated at 85c+ in every class. YES and NO both sit within about 2 pp of the mid, apart from threes YES at +3.4 ± 1.8.

### 4.2 NHL: tail totals by expected power-play chances and the product

Source: `out_nhl_tails.json`. 4,266 games, 2023-24 to Dec 26 2026, clustered by date.

| Cell | Games | Over 9.5 (10+ goals) | Over 7.5 | Under 3.5 |
|---|---:|---|---|---|
| All | 4,266 | 7.22 ± 0.38% | 25.01 ± 0.62% | 13.10 ± 0.50% |
| Expected chances E, top quintile | 854 | 7.61 ± 0.86 | 25.18 ± 1.47 | 12.76 ± 1.09 |
| E, bottom quintile | 854 | 7.14 ± 0.82 | 25.29 ± 1.45 | 14.64 ± 1.23 |
| Product X3, top quintile | 854 | 6.67 ± 0.91 | 24.24 ± 1.44 | 14.87 ± 1.24 |
| X3, bottom quintile | 854 | 7.85 ± 0.88 | 25.29 ± 1.51 | 12.41 ± 1.07 |
| Oracle: realised chances, top quintile | 865 | 10.75 ± 1.04 | 32.02 ± 1.54 | n/a |
| Oracle: realised chances, bottom quintile | 1,344 | 4.76 ± 0.61 | 21.73 ± 1.13 | n/a |

**Reading:**
- A perfect power-play forecast moves Over 9.5 by 6.0 pp between quintiles. The pre-game forecast correlates only 0.21 with the realised count, so the best possible pre-game spread is about 0.21 × 6.0 ≈ 1.2 pp between extreme quintiles. Observed: +0.5 pp.
- For the booster leg NO Over 9.5 (about 92.8%), the most a whistle matchup can do is move the hit rate from about 93.4% to 92.2% between extremes.
- The product term has the wrong sign and is not significant.
- This reproduces CLA-341's "≤ 0.4 pp for a HIGH crew" bound from the team side.
- NHL player props cannot go on live Kalshi tickets at all, because no NHL Protected series exists (CLA-341).

### 4.3 NCAAB: tails vs DraftKings close

Source: `out_ncaab_tails.json`. 1,553 lined D1 games, Nov 9–Dec 23. Tercile cells, clustered by date.

| Cell | Games | Total ≥ close + 20 | ≥ close + 15 | ≤ close − 15 | Total − close (pts) |
|---|---:|---|---|---|---|
| All | 1,553 | 11.33 ± 0.93% | 17.51 ± 1.10 | 17.45 ± 1.06 | +0.55 ± 0.50 |
| Expected whistle E, top third | 518 | 8.69 ± 1.20 | 13.90 ± 1.41 | 19.50 ± 1.82 | −0.94 ± 0.59 |
| E, bottom third | 517 | 13.93 ± 1.52 | 21.66 ± 2.04 | 16.44 ± 1.41 | +1.35 ± 0.88 |
| Product X3, top third | 518 | 10.81 ± 1.40 | 16.80 ± 1.76 | 18.53 ± 1.97 | +0.19 ± 0.88 |
| X3, bottom third | 517 | 13.35 ± 1.67 | 19.92 ± 1.92 | 17.41 ± 1.72 | +1.36 ± 0.86 |
| E top third and X3 top third | 307 | 9.12 ± 1.45 | 14.33 ± 1.83 | 20.85 ± 2.38 | −1.23 ± 0.74 |
| Oracle: realised whistle, top quintile | 312 | 14.74 ± 1.97 | 22.76 ± 2.20 | 12.50 ± 1.92 | +3.94 ± 0.90 |
| Oracle: realised whistle, bottom quintile | 311 | 7.07 ± 1.41 | 11.90 ± 1.63 | 23.79 ± 2.13 | −3.26 ± 0.86 |

**Reading:**
- The E-tercile split reproduces CLA-344's shadow lead on the same table: NO Over close+20 hits 91.3% in the top third vs 86.1% in the bottom. It is not new evidence and is counted once in the ledger.
- The product adds nothing inside the high-E third (9.12% vs 8.69%).

Maya's warning on that lead (new here):
- The realised whistle pushes totals **up** (oracle: +3.9 points, more overs), while the expected whistle predicts totals **down**.
- So the CLA-344 lead cannot work through free throws. It must ride on a proxy: foul-prone, slow or weak teams that the close overrates.
- Until a tempo- and quality-controlled refit keeps it, it should be labelled "unexplained proxy", not "whistle".
- NCAAB legs are excluded from live Kalshi tickets in any case.

### 4.4 MLB: wild pitcher × patient lineup on K floors (new)

Source: `out_mlb_floor.json`, `out_mlb_wf.json`.

**Population:** 11,022 starts, 2023–25. The K rung is the CLA-525 Poisson 85% rung on `mu2 = bf_exp·k_s·kdr`; residual = hit − p. Clustered by date.

| Cell | n | K-floor resid (pp) | BF − expected | Pitches | Walks |
|---|---:|---|---|---|---|
| All | 11,022 | −1.1 ± 0.3 | +0.23 ± 0.04 | 88.8 | 1.74 |
| Wild pitcher (as-of BB ratio top 20%) | 2,206 | −1.7 ± 0.7 | +0.16 ± 0.09 | 88.5 | 2.12 |
| Control pitcher (bottom 20%) | 2,205 | −0.5 ± 0.7 | +0.17 ± 0.08 | 89.0 | 1.39 |
| HH: wild × patient lineup | 410 | +1.0 ± 1.4 | **+0.44 ± 0.17** | 89.6 | 2.21 |
| Wild × free-swinging lineup | 440 | −3.5 ± 1.6 | +0.37 ± 0.19 | 87.9 | 1.91 |

Slopes per SD:
- Pitcher A on the floor: −0.3 ± 0.3 pp (z −0.94).
- Lineup D: +0.3 ± 0.3 (z 1.15).
- Product x3 on the floor: +0.3 ± 0.3 (z 1.09).
- Product on BF: +0.067 ± 0.035 (z 1.91).

By season, wild vs control pitchers: −2.2 / −0.6 (2023), −1.8 / −0.9 (2024), −1.1 / −0.2 (2025).

Walk-forward Brier (K floor; baseline = intercept recalibration):

| Test | n | Hit | p | Brier (recalibrated) | Δ wild flag (e-4) | Δ product flag (e-4) | Wild shift: train → test (pp) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2024 | 3,668 | 0.894 | 0.904 | 0.09430 | +0.21 | +0.07 | −1.6 → −0.4 |
| 2025 | 3,745 | 0.895 | 0.905 | 0.09311 | +0.22 | −0.04 | −1.1 → +0.1 |

**Reading:**
1. The hypothesised channel (more walks → more pitches → shorter outing → K floor miss) is offset by its own arithmetic. A walk adds a batter faced, so `HH` starts face **+0.44 more batters** than expected, which means more K chances. The product term on BF has the wrong sign for the "short outing" story (z +1.9).
2. Pitcher wildness shows a small in-sample K-floor drag that does not carry forward: the shift fell from −1.6 to −0.4 and from −1.1 to +0.1, and Brier got worse in both test years.
3. The −3.5 pp "wild × free-swinging lineup" cell is one of four cells (about 1.5 SE against the base) and has no mechanism. It is not a lead.
4. The rung model as a whole is about 1 pp overconfident (hit 0.894 vs p 0.904). That is a known calibration offset of the synthetic rung, not of production.
5. No 2026 MLB schedule with team ids is on disk (CLA-525 trap), so real Kalshi K ladders cannot be keyed to the opponent. The 2027 season is the first real-leg test window.

### 4.5 NFL and NCAAF

Source: `out_football.json` and CLA-518/525.
- NFL drawn and committed penalty yards do not persist over weeks 7–15 (z −0.3 / 0.9, 84 sides), so no matchup can exist.
- NCAAF committed persists (z 3.5) and drawn weakly (z 1.9). The product is +0.96 ± 0.73.
- CLA-518 sized the committed effect at about 5 yards per SD. CLA-525 found an NFL DPI costs the drawing receiver about 13 yards in that game, which is a post-mortem tag, not a pre-bet feature.

---

## 5. Per-sport transfer card

The brief asks, for each sport, for the analog, data availability, expected effect on leg hit probability, and a test plan. The "status" column is the outcome after this brief.

| Sport | Analog of "drawer × opponent foul rate" | Data on disk (jq-readable) | Expected effect on leg hit probability | Test plan | Status |
|---|---|---|---|---|---|
| **NCAAB** (home) | Team fouls drawn per possession × opponent fouls committed; FTA/FGA × opponent FTA/FGA allowed | `data/cbb/summaries` box and play-by-play (via `CLA-344_scripts/g344.jsonl`, `pl344.jsonl`, `kl344.jsonl`); KenPom FTRate is redundant (CLA-061 shows box rates reproduce it at r ≥ 0.999) | Additive only. Player floors +about 1 pp from a foul-prone opponent (CLA-344); product 0. Real legs at mid | Done (CLA-344 + §3, §4.3). Remaining: tempo- and quality-controlled refit of the E-tercile NO Over lead (§8.3 F530-2) | Product closed; NCAAB is excluded from live tickets |
| **NBA** | Team fouls drawn × opponent fouls committed; FTA drawn × opponent FTA allowed; player FTA rate × opponent FTA allowed (CLA-518) | `data/raw/nba_v2/summary` (2026-27 box and play-by-play, via `CLA-067_scripts/pg.jsonl`); real legs `CLA-053_scripts/nba_panel_box.jsonl` | Product on fouls is sub-additive (−0.4 fouls per SD); on FTA null; < 0.1 pp on any points floor. Real legs −0.25 ± 0.79 pp per SD | Done (§3.2, §4.1). Pre-registered January forward check F530-1 | Shadow only |
| **NHL** | PP chances drawn × opponent times shorthanded; player penalties drawn × opponent penalty minutes | `CLA-339_scripts/g4.jsonl` (4,546 games with team PP chances), `CLA-246`/`CLA-156` crew files, `CLA-517 nhl_sk.jsonl` | Additive E moves NO Over 9.5 by ≤ 1.2 pp between extreme quintiles (observed 0.5); product null and wrong sign. Player props cannot go on live tickets (no Protected NHL series) | Done (§3, §4.2, CLA-339/341/525) | Closed |
| **NFL** | Offensive penalty yards drawn × defence penalty yards committed; receiver DPI drawing × defence DPI rate | `CLA-518_scripts/nfl_g518.jsonl`, `CLA-525_scripts/nfl_dpi.jsonl`, `data/raw/grading/espn_nfl_*.json`; penalty counts before 2026 are not readable | None: neither trait persists in 2026 (z −0.3 / 0.9). DPI drawn costs the drawer about 13 yards (post-mortem only) | Done. Re-test only with a multi-season penalty table (nflverse play-by-play is gz, unreadable in this runner) | Closed |
| **NCAAF** | Penalty yards drawn × committed | `CLA-518_scripts/cfb_g518.jsonl` (314 summaries) | Committed persists (about 5 yards per SD); drawn weak; product +0.96 ± 0.73. No Kalshi NCAAF penalty or yardage market depends on it | Done | Closed |
| **MLB** | Lineup BB drawing × starter BB rate (and HBP); the K-drawing mirror (CLA-525) | `CLA-525_scripts/mlb_sp_games.jsonl`, `mlb_wd.jsonl`, `CLA-517 mlb_asof.jsonl`; no 2026 team-keyed schedule | Walks persist on both sides; product null. HH adds +0.44 BF (more K chances), so K floors do not fall; wild-pitcher drag fails walk-forward | Done (§4.4). Outs floors need an outs field: CLA-525's 2027 forward test covers it | Closed except the 2027 outs check already queued |

---

## 6. Impact by leg class (the brief's priority list)

| Leg class | Effect of the matchup feature | Rule |
|---|---|---|
| **Protected star floors (`*PROT` YES 96c+)** | NBA points floors: no slope (−0.25 ± 0.79 pp per SD pooled; YES-only −1.96 ± 2.33). The FTA channel is null. NHL/NCAAB props are not live-eligible | No veto, no tie-break. Keep CLA-276/296: `*PROT` YES under 96c fails regardless of whistle |
| **Right-tail breakouts** | NBA points YES "hi" −7.2 pp on 38 legs is placebo-matched by assists YES (−6.2). NCAAB right tail null (CLA-344) | None |
| **Independent extreme tail-total / spread boosters** | NHL NO Over 9.5: ≤ 1.2 pp attainable, 0.5 pp observed; product wrong sign. NCAAB NO Over close+20: CLA-344 lead reproduced, but the mechanism conflicts with the oracle (§4.3) | Keep the BP-88 booster filters as they are. Do not add a team-whistle-matchup filter. NCAAB boosters are not live |
| **Dabble 16-leg accuracy** | Dabble prices follow book props, which sit on the same calibrated mid. With no real-leg slope on Kalshi there is no accuracy to gain. No graded Dabble NCAAB legs exist (CLA-344); the NHL Dabble crew slope +2.0 ± 2.4 is null (CLA-341) | No change. Slips stay exactly 16 legs and are built from the existing calibrated selector |
| **Combo multiplier efficiency** | Same-game whistle dependence matters more than the matchup. CLA-344: team floor with NO Over +20 φ −0.14, with YES Over −20 φ +0.50. The product term changes neither | Keep CLA-341/344 pair caps; no new pair rule |
| **Pre-bet audit** | No veto value | Emit the `cla530` shadow row for logging only |
| **Post-mortem audit** | Realised whistle explains misses (NHL oracle 6 pp; NCAAB oracle ±3.5 points) | Join the realised `y / E` ratio to every graded miss as `whistle_realised_ratio`. Tag `ft_shortfall` / `pp_shortfall` (CLA-518) when the ratio is ≤ 0.75 for the leg's team. Do not tag by the pre-game matchup |

---

## 7. Implementation (shadow only)

### 7.1 Feature pseudocode (Devon)

```
for each sport S, season s:
  state[team] = {n: 0, drawn: 0, committed: 0}; league = {n: 0, y: 0}
  for each date d in order:
    L = league.y / league.n   (skip the date if league.n <= 20; MLB uses a default)
    for each game g on d, for each side (t, o):
      D = (state[t].drawn + k*L) / (state[t].n + k) / L
      A = (state[o].committed + k*L) / (state[o].n + k) / L
      x3 = (D - 1) * (A - 1)
      E_ratio = b0 + b1*(D - 1) + b2*(A - 1)         # coefficients frozen from earlier seasons or dates
      emit shadow row(S, g, t, o, D, A, x3, E_ratio, E_count = E_ratio * L, tag)
    after all games on d: update state[t], state[o] and league with realised counts
tag = HH if D >= 1.05 and A >= 1.05; LL if D <= 0.95 and A <= 0.95; else MID
action = "SHADOW_ONLY_NO_LIVE_EFFECT"
```

Constants:

| Sport | k | Drawn event | Committed event |
|---|---|---|---|
| NBA | 8 games | opponent personal fouls (also FTA variant) | own personal fouls |
| NHL | 10 games | own PP chances | opponent PP chances |
| NCAAB | CLA-344 `dfr`/`pfr` (per possession) | n/a | n/a |
| NFL/NCAAF | 3 games, penalty yards | n/a | n/a |
| MLB | lineup 150 PA, pitcher 100 PA (BB/PA) | n/a | n/a |

Coefficients (full sample; refit walk-forward before any use):

| Sport | b0 | b1 | b2 |
|---|---|---|---|
| NBA | 0.958 | 0.812 | 0.920 |
| NHL | 0.931 | 0.441 | 0.560 |
| NCAAB | 0.996 | 0.596 | 0.645 |
| MLB | 0.987 | 0.576 | 0.778 |

### 7.2 Shadow schema `cla530.foul_matchup.side.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla530.foul_matchup.side.v1` |
| `sport` | string | `nba`, `nhl`, `ncaab`, `nfl`, `ncaaf`, `mlb` |
| `game_id`, `date` | string | ESPN / NHL / MLB game id; local game date |
| `team`, `opp`, `side` | string | drawing team, opponent, `h` or `a` (MLB: lineup team, pitcher id) |
| `n_team_games`, `n_opp_games` | int | prior games in the as-of state |
| `league_rate` | number | as-of league rate per side |
| `drawer_ratio_D`, `allower_ratio_A` | number | shrunk as-of ratios |
| `product_x3` | number | `(D−1)(A−1)` |
| `expected_ratio_calibrated`, `expected_count` | number | additive expectation |
| `tag` | string | `HH`, `LL`, `MID` |
| `action` | string | always `SHADOW_ONLY_NO_LIVE_EFFECT` |
| `realised_ratio_post` | number or null | filled only after the game, for post-mortems; never read pre-bet |

Example file: `CLA-530_scripts/shadow_cla530_foul_matchup_dec2026.jsonl`. It holds 2,480 rows: NBA 268, NHL 352 and NCAAB 1,860 sides, Dec 1–26. It is an **in-sample replay**, because the coefficients use the full sample.

Tag check on that file (expected vs realised ratio):

| Sport | HH: n, expected, realised | LL: n, expected, realised |
|---|---|---|
| NBA | 7: 1.080 / 0.943 | 11: 0.839 / 0.878 |
| NHL | 30: 1.027 / 0.853 | 37: 0.831 / 0.853 |
| NCAAB | 218: 1.140 / 1.150 | 93: 0.861 / 0.837 |

### 7.3 Post-mortem join (the one output worth wiring later, after Blaine signs off)

```
for each graded leg miss m with team t in game g:
  r = shadow[g, t].realised_ratio_post
  m.whistle_realised_ratio = r
  if leg is points (NBA/NCAAB) and r <= 0.75: m.miss_cause += ["ft_shortfall"]
  if leg is points or goals (NHL) and r <= 0.75: m.miss_cause += ["pp_shortfall"]
  m.whistle_matchup_tag = shadow[g, t].tag       # descriptive only; zero pre-bet weight
```

---

## 8. Promotion criteria and forward tests

### 8.1 Gate for any foul or whistle matchup feature (all must hold)
1. The mechanism is measured on a **calibrated** additive residual (§3.1 trap), and the leg channel is significant: FTA for points, PP chances for NHL scoring, BF/pitches for MLB K floors or outs.
2. Real-leg forward slope vs the **Kalshi mid** (never vs the ask or production `cp`) has t ≥ 3.0 on legs placed after the feature is frozen, clustered by game.
3. Walk-forward ΔBrier < 0 in at least 3 of 4 chronological folds and in aggregate.
4. Beats 40 opponent-shift placebos (|z| above the 95th percentile) and a same-player placebo market (assists/rebounds for points features).
5. Holds with NCAAB excluded, and holds separately on `*PROT` YES 96c+ legs.
6. Sealed holdout (Dec 27, 2026 onward) untouched until the single final check. Every variant is logged in the multiple-testing ledger.
7. Blaine reviews and says yes before any live use.

### 8.2 Current standing against the gate

| Candidate | 1 | 2 | 3 | 4 | Result |
|---|---|---|---|---|---|
| NBA PF product (sub-additive) | Fails (FTA z −1.11) | Fails (z −0.32) | Fails (1 of 3 folds) | Passes on mechanism | Shadow |
| NCAAB E-tercile NO Over +20 (CLA-344) | Fails (oracle sign conflict) | n/a (not live) | z 2.4 (CLA-344) | Not run | Unexplained proxy |
| MLB wild pitcher K floor | Fails (BF up, not down) | No 2026 keyed legs | Fails (2 of 2 worse) | Not run | Dead |
| NHL E / X3 tails | Passes (mechanism) | n/a | Fails (CLA-341) | Not run | Dead |

### 8.3 Pre-registered forward checks (cheap, shadow-only; each counts as one test)
- **F530-1 (NBA).**
  - Window: Jan 1–Feb 15, 2027 regular-season games.
  - Freeze: Dec 25 coefficients and k = 8.
  - Primary: the product slope on calibrated **FTA** residual is negative, with z ≤ −2.0.
  - Secondary: the points-leg signed slope vs mid is negative, with t ≤ −3.0.
  - Decision: if the primary fails, archive the family permanently.
- **F530-2 (NCAAB, mechanism audit only).**
  - Refit CLA-344's E-tercile NO Over close+20 cell, adding the as-of tempo (possessions) and as-of adjusted efficiency margin.
  - If the E coefficient's z falls below 1.5, relabel the lead "tempo or quality proxy" and close the whistle framing.
  - Uses only Nov 9–Dec 23 data already extracted; no new holdout access.

Nothing else is queued. MLB outs floors stay with CLA-525's 2027 forward test.

---

## 9. Sora's open-angle note (15% exploration slot)

The NBA sub-additivity is a small but genuine piece of official behaviour: personal-foul counts regress inside a matchup more than team tendencies predict.

The non-consensus question is whether the same "whistle budget" appears inside a game:
- after a lopsided first-half foul count, are second-half fouls rebalanced?
- that would matter for **live** total and spread pricing, not pre-game legs.

Data: `CLA-033_scripts/pq_2026_27.jsonl` has per-quarter fouls per player.

Hypothesis H530-S1: the second-half foul differential is negatively related to the first-half differential, beyond pace (slope < −0.2). It is a live-market-only idea, so it cannot touch pre-game tickets. It is logged here for Maya to audit, not queued for compute.

---

## 10. Multiple-testing ledger (this brief)

About 46 looks in total. None reaches |z| ≥ 3.0.

| Family | Looks | Max \|z\| |
|---|---:|---|
| Mechanism product terms (6 sports + NBA FTA) | 7 | NBA PF 2.70 |
| NBA robustness splits (4 per target × 2 targets) | 8 | 2.28 |
| NBA placebo set | 40 shifts | not counted as tests |
| NBA real-leg cells and slopes (8 classes × 3 statistics + 2 pooled) | 26 | Hi-cell cells about 1.4 SE; slopes 1.16 |
| NBA walk-forward folds | 3 | n/a |
| NHL tail cells (3 tails × 2 features) | 6 | about 1 SE |
| NCAAB tail cells (4 tails × 2 features + interaction) | 9 | The E split repeats CLA-344 and is not new evidence |
| MLB floor cells, slopes and walk-forward | 11 | BF product 1.91 |
| Football | 4 | NCAAF committed persistence 3.46 (persistence, not a leg test) |

Under the Bonferroni bar for 7 primary product tests (|z| ≥ 2.69), only the NBA PF term passes, and it fails the leg-channel gate.

---

## 11. Red team (Maya): limitations and traps

1. **Raw additive residuals fake a matchup cap.** See §3.1. Every sport showed large negative HH cells until persistence was calibrated. This is the main methodological finding to reuse.
2. **NBA has one season only** (344 games, 39 dates). Team-level box data for 2025-26 is not in a jq-readable team form here. `data/nba_factors/summary_slim` has play text only and could be rebuilt.
3. **NHL uses PP chances, not penalties.** Coincidental minors cancel out of chances, so drawn and committed here mean power-play opportunities. That is what moves goals.
4. **MLB "allower" is the starter only.** Bullpen walks are ignored, and the lineup rate is the batting team's season-to-date rate (not the actual lineup). This is a known limitation shared with CLA-525.
5. **The NBA leg join uses tracker legs, not placed tickets.** They are calibrated at 85c+, and the result is about selection, not fills. Placed-ticket counts would be far smaller (CLA-518 used 1,453 placed NBA YES props).
6. **The shadow example file is in-sample.** Its coefficients include December. Production use must freeze them on earlier dates.
7. **Shared rows across ledgers.** The NCAAB NO Over E split re-reads CLA-344's table and must not be counted as a replication.
8. **jq trap found here.** `add | sqrt / length` divides by the absolute value of the sum, because `length` of a number in jq is its absolute value. Bind the count first. The first NBA leg pass printed SEs about 15× too large and was rerun.

---

## 12. Reproduction

All programs are in `CLA-530_scripts/README.md` (B1–B5, M2, M3, L1–L2), with the output files listed beside them. Inputs:
- `CLA-067_scripts/pg.jsonl`
- `CLA-339_scripts/g4.jsonl`
- `CLA-344_scripts/g344.jsonl`
- `CLA-525_scripts/mlb_sp_games.jsonl` and `mlb_wd.jsonl`
- `CLA-518_scripts/nfl_g518.jsonl` and `cfb_g518.jsonl`
- `CLA-053_scripts/nba_panel_box.jsonl`

No production file, database or network source was read.
