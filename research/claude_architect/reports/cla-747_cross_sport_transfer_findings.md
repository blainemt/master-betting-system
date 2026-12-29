# CLA-747 — Cross-Sport Transfer: "Findings" (pass 2: the Dec 26 discovery Findings across all six sports)

Worker 4, Claude Architect. Written 2026-12-28. Research, spec and prototype only. I placed no bets, sent no RFQs, opened no SQLite database, changed no production code, restarted nothing and committed nothing. No secrets were read or printed. Every graded row is dated **Dec 26, 2026 or earlier**, so the Dec 27+ holdout stays sealed. Scripts and outputs: `research/claude_architect/reports/CLA-747_scripts/`.

Scope is the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB is measured for transfer only and stays off live Kalshi tickets.

---

## 0. Bottom line

**What pass 2 adds.** Two "Findings" sources exist. Pass 1 (CLA-548) transferred the GB-145 combo-multiplier Findings. CLA-682 walk-forward tested the seven external Findings in `research/discovery/2026-12-26_discovery.md`, but only on Kalshi NBA/NCAAB/NHL legs. This pass takes those seven external Findings into **all six sports**. NFL, NCAAF and MLB are reached through a rebuilt six-sport booster-rung panel with 242,121 rows (NFL 2000–2026, MLB 2023–2025, NHL 2023–2026, NBA/NCAAB/NCAAF 2026-27). The panel uses an ex-ante closing-line model. Kalshi mids are used wherever they exist.

| # | Discovery Finding | Transfers? | One-line result |
|---|---|---|---|
| 1 | Prior shift to the base rate beats Platt and isotonic | **No, as stated. A shrunk version transfers as a safe add-on.** | The line model's tail error is a *shape* error whose sign flips by class. It is overstated on MLB NO Over high and understated on YES Over low in every sport, so "the model overstates" is false in general. An unshrunk shift ties Platt in deep-history sports and **hurts** in one-season sports. In NBA it admits 1,114 "90%+" legs that hit 89.8% against a claimed 93.6%. Shrinking it by n/(n+2000) never hurts (worst +0.04e-3 Brier) and keeps the MLB gain (−0.61e-3, z −7.9). |
| 2 | Volume weighting reverses the favourite-longshot sign in thin contracts | **No.** | On Kalshi NBA/NCAAB/NHL, count-weighted, one-vote-per-game and liquidity-weighted (1/width) errors agree within about 1.5 pp in all 16 sport × side × band cells. No sign flips. |
| 3 | Pick specifications by benchmark, not by fit | **Yes, in all six sports.** | In-sample fit picks the most flexible calibrator in 65 of 96 cells. It is worse than doing nothing in NBA, NCAAB and NCAAF. A trailing out-of-sample benchmark falls back to raw there and avoids the damage. |
| 4 | Gaps are about sorting, not calibration | **Yes, extended.** | Where a market line exists, recalibration of a line-centred model gains at most 0.7e-3 Brier, and it gains nothing in NCAAB. The pure base rate, which ignores the line, loses badly where lines are informative (NCAAB DN +4.1e-3, z 10.7; NCAAF DN +6.4e-3). |
| 5 | Conformal / risk-control tooling (Learn-Then-Test) | **Yes, as a per-sport floor certifier on research tables. On Kalshi it only works as a veto for thin cells.** | Band-level LTT keeps the *marginal* leg band at or above the target in every sport. At 0.90 the marginal band hit 92.5% in MLB, 93.3% NBA, 93.4% NCAAB, 92.4% NCAAF, 92.9% NFL and 95.8% NHL, with ≤ 1 violating cell per sport. On three weeks of Kalshi data it abstains in 101 of 104 NBA cells, so the mid gate stays the selector. |
| 6 | Hobby repos are low signal | n/a | Nothing to transfer. |
| 7 | 80%+ favourites win at about their price | **Only partly.** | NCAAB DK-close favourites priced 0.80–0.95 won 84.5% against a price of 87.9% (n 471, z −2.0). The 0.80–0.85 bucket won 74.8% against 82.2%. That supports the existing NCAAB exclusion. NCAAF is consistent with its price (n 79). MLB has no 80%+ favourites. NBA, NFL and NHL have no closing moneylines in the extracts. |

**For winning each leg.**
- On Kalshi the **mid stays the leg probability** in every sport with data. At mid ≥ 0.90, NBA legs hit 93.1% against a mid of 93.2%, NCAAB 94.5% vs 94.3% and NHL 94.5% vs 92.3%. Gating on the **ask** costs about 1 pp everywhere (NBA 92.5% vs ask 93.4%; NCAAB 93.9% vs 94.9%). NBA points YES at ask ≥ 0.90 hit 88.5% against an ask of 91.7% (n 139), which repeats the `*PROT` < 96¢ warning.
- For booster rungs with no Kalshi history (MLB, NFL, NCAAF), the two usable outputs are the **shrunk class shift** (S747-1) and **band-LTT rung floors** (S747-2).
- **Mirror finding for MLB boosters.** The Normal line model overstates NO Over high rungs (90%+ claimed 91.9%, hit 89.8%) and understates YES Over low rungs (claimed 91.2%, hit 95.9%, n 3,023). Runs are right-skewed. The safer MLB tail-total booster is the YES-low side. Whether the market already prices this skew is unknown until 2027 MLB Kalshi ladders exist.

**Nothing is promoted.** I specify two shadow items (S747-1 and S747-2) and one process lint (L747-3). Promotion criteria are in §8.

---

## 1. Inputs, tools and what was not used

| Input | Rows used | Dates | Use |
|---|---:|---|---|
| `research/discovery/2026-12-26_discovery.md` | 7 Findings | Dec 26 | Claims under test |
| `CLA-085_scripts/nba_feat.jsonl` | 344 games | 2026-10-20 – 12-25 | NBA close total `ou`, fav spread `fs`, fav margin `fm` |
| `CLA-061_scripts/feat.jsonl` | 2,233 games | 2026-11-01 – 12-23 | NCAAB close total/spread and power-de-vigged DK favourite probability `p` |
| `CLA-086_scripts/nfl_raw.jsonl` | 7,504 games | 1999-09 – 2026-12-25 | NFL close total `tl`, spread `sp` |
| `CLA-062_scripts/gx.jsonl` | 311 games | 2026-10-27 – 12-26 | NCAAF close total/spread and moneylines |
| `CLA-086_scripts/mlb_wx_clean.jsonl` | 6,352 games | 2023-03 – 2025-08 | MLB close total `tl`, ML favourite probability `mlc` |
| `CLA-084_scripts/feat.jsonl` | 4,535 games | 2023-10 – 2026-12-22 | NHL finals (no market line in the extract) |
| `CLA-186_scripts/base.jsonl` | 26,977 tracked Kalshi legs | Dec 3–26 | Kalshi mid/ask by sport (NBA, NCAAB, NHL) |
| `CLA-055_scripts/legs_graded.jsonl` | 537 unique Dabble legs (core leagues) | Oct 28 – Dec 7 | Dabble league calibration |

- **Tools.** `python3` needs approval in this runner, so every number comes from inline `jq` (programs in `CLA-747_scripts/README.md`). The Python prototype `cla747_shadow.py` is a specification and was **not executed**.
- **Rebuilt panel.** `L_<sport>.jsonl` reproduces CLA-543's row counts (NBA 3,555; NCAAB 28,995; NFL 97,972; NCAAF 3,234; MLB 69,524; NHL 38,841) and its base-rate `pb` values exactly. Each row adds the ex-ante model probability `pm` (§2).
- **Not available.** There are no Kalshi markets for MLB (none before the 2027 season), and the tracker holds too few NFL/NCAAF legs. No volume or open interest is on disk (the CLA-682 finding still stands), so width is the liquidity proxy. There are no NBA, NFL or NHL closing moneylines in the extracts. RFQs and maker-side questions are out of scope for research workers.

---

## 2. Method

### 2.1 The "decision model" analog, per sport

For every game, class and rung in CLA-543's ladder (classes: TN = NO Over line+k, TY = YES Over line−k, FN = NO favourite covers fs+k, DN = NO underdog wins by k+, MLB FA = NO favourite wins by k+, NHL TA/YA = NO/YES Over k.5 goals, NHL HN/AN = NO home/away wins by k+), the raw model is:

```
σ_T(d), σ_M(d) = SD of (total − close total) and (fav margin − fav spread) over all games on dates < d
TN:  pm = Φ((floor(line + k) + 0.5 − line) / σ_T)
TY:  pm = 1 − Φ((floor(line − k) + 0.5 − line) / σ_T)
FN:  pm = Φ((floor(fs + k) + 0.5 − fs) / σ_M)
DN:  pm = 1 − Φ((0.5 − k − fs) / σ_M)
MLB margins (no spread on disk): Normal on fav margin with trailing μ, σ
NHL (no line on disk): Poisson(λ = trailing mean total) for TA/YA; Normal on home margin for HN/AN
pb = (hits + 1) / (n + 2) for the class × rung over earlier dates   (the "historical base rate", = CLA-543 p)
```

The model starts only after the CLA-543 minimum history (NBA 100 games, NCAAB 300, NCAAF 80, NFL 500, MLB 1,000, NHL 1,000). Everything is computed strictly from earlier dates.

### 2.2 Calibrators (Finding 1)

Each sport's dates are split into 5 chronological blocks. Calibrators are fitted on all earlier blocks and scored on blocks 2–5 (4 test folds per sport × class).
- `ps`, prior shift: intercept-only logistic on logit(pm), fitted on training legs with pm ≥ 0.85.
- `pl`, Platt: fitted on pm ≥ 0.70.
- `hb`, histogram binning: 2-pp bins with a Laplace rate, n ≥ 30. This is the non-parametric stand-in for isotonic.
- `pss`, shrunk shift: `logit(pm) + δ · n_tr / (n_tr + 2000)`. n0 = 2000 was fixed before scoring. 500 and 8000 are reported as sensitivity checks.

Scoring uses test legs with pm ≥ 0.85, a paired Brier difference against raw `pm`, and SEs clustered by game. Rungs inside a game are nested, so leg-level SEs would be far too small.

### 2.3 Learn-Then-Test certifier (Finding 5)

Target T ∈ {0.85, 0.90}. Candidate thresholds are scanned from high to low (fixed-sequence testing, which needs no multiplicity correction). A threshold is certified while the one-sided 95% Wilson lower bound of the training hit rate ≥ T. Effective n = distinct games, which is conservative for nested rungs. Fewer than 30 games: skip without stopping. First failure: stop.
- **Set LTT** certifies the set pm ≥ τ.
- **Band LTT** certifies each 2-pp band [τ, τ+0.02). This matches Blaine's per-leg floor, because every admitted leg's band must clear T.

On Kalshi the same certifier runs on the mid, walking forward by date (test from the 6th date; training = every earlier date of the sport × family × side cell).

---

## 3. Finding 1 and 4: the decision model, prior shift and base rate, by sport

### 3.1 Raw model calibration (all post-burn-in legs)

| Sport | Class | Legs pm ≥ 0.85 | mean pm | hit | Legs pm ≥ 0.90 | mean pm | hit | base rate pb |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| MLB | TN (NO Over high) | 10,696 | 90.0 | 88.1 | 5,348 | **91.9** | **89.8** | 89.4 |
| MLB | TY (YES Over low) | 8,371 | 89.2 | 93.6 | 3,023 | **91.2** | **95.9** | 94.2 |
| MLB | FA | 10,696 | 88.3 | 89.9 | 5,289 | 90.5 | 91.7 | 91.4 |
| NBA | TN | 474 | 88.9 | 89.7 | 223 | 91.1 | 91.5 | 91.6 |
| NBA | TY | 474 | 88.9 | 94.1 | 223 | 91.1 | 95.1 | 90.0 |
| NBA | DN | 411 | 90.5 | 91.5 | 211 | 93.5 | 95.7 | 88.5 |
| NCAAB | TN / TY | 3,866 each | 90.4 | 90.7 / 91.4 | 1,933 | 92.4 | 92.5 / 93.5 | 92.6 / 93.0 |
| NCAAB | FN / DN | 5,799 / 4,504 | 93.0 / 95.2 | 92.8 / 94.8 | 3,866 / 3,741 | 95.4 / 96.6 | 95.1 / 96.3 | 95.2 / 93.2 |
| NCAAF | TN / TY | 638 / 407 | 91.0 / 89.3 | 92.3 / 91.9 | 407 / 176 | 92.9 / 91.7 | 94.3 / 94.3 | 91.2 / 92.2 |
| NFL | TN | 18,709 | 90.3 | 89.4 | 8,958 | 93.2 | 92.3 | 91.6 |
| NFL | DN | 12,032 | 90.8 | 91.9 | 5,860 | 93.6 | 94.7 | 89.7 |
| NHL | TA (NO Over k.5) | 7,062 | 92.6 | 93.9 | 6,610 | 92.8 | 94.1 | 94.0 |
| NHL | YA (YES Over 2.5/3.5) | 7,062 | 90.5 | 92.0 | 3,531 | 94.6 | 97.1 | 97.0 |

**Reading.**
- The line-centred model is **not uniformly overconfident**, unlike Zajac-Dyrek's decision model. It overstates only right-tail NO Over rungs where totals are skewed: MLB −2.1 pp at 90%+ and NFL −0.9 pp.
- It **understates** YES Over low in every sport with a line: MLB +4.7, NBA +4.0, NCAAF +2.6 and NCAAB +1.1 pp. It also understates NO underdog-margin rungs (NBA +2.2, NFL +1.1).
- The error is distribution shape (skew, plus a fatter body than tails), so the sign differs by class. A sport-level shift would be wrong. A class-level shift can only fix level.

### 3.2 Walk-forward calibrators (test folds 2–5, pm ≥ 0.85; Δ Brier vs raw in 1e-3, game-clustered z in brackets; negative = better)

| Sport | Legs | Games | hit | mean pm | Raw Brier | Base rate pb | Prior shift ps | Platt pl | Hist-bin hb | **Shrunk shift pss (n0 2000)** |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|
| MLB | 27,792 | 4,232 | 90.3 | 89.1 | 0.08767 | −0.56 (−6.0) | −0.65 (−6.8) | −0.67 (−7.0) | −0.61 (−6.1) | **−0.61 (−7.9)** |
| NBA | 1,416 | 184 | 91.3 | 90.0 | 0.07891 | +1.26 (2.2) | +1.08 (1.3) | +1.08 (1.3) | +0.57 (0.9) | −0.12 (−0.7) |
| NCAAB | 14,093 | 1,519 | 92.4 | 92.3 | 0.06877 | **+1.03 (10.5)** | +0.13 (1.8) | +0.12 (1.8) | +0.32 (3.6) | +0.03 (1.0) |
| NCAAF | 1,655 | 167 | 92.4 | 90.8 | 0.06975 | +1.80 (4.6) | +1.03 (1.4) | +1.09 (1.5) | +0.62 (1.6) | +0.04 (0.3) |
| NFL | 46,738 | 5,391 | 90.4 | 90.1 | 0.08594 | +0.50 (6.2) | −0.05 (−0.8) | −0.08 (−1.5) | −0.00 (0.0) | −0.06 (−1.3) |
| NHL | 25,369 | 2,878 | 92.7 | 91.7 | 0.06606 | −0.30 (−5.0) | −0.07 (−1.5) | −0.23 (−4.4) | −0.17 (−2.4) | −0.08 (−2.2) |

The shrunk shift at n0 = 500 / 2000 / 8000 gave: MLB −0.64 / −0.61 / −0.48, NBA −0.01 / −0.12 / −0.05, NCAAB +0.08 / +0.03 / +0.01, NCAAF +0.20 / +0.04 / +0.01, NFL −0.05 / −0.06 / −0.07, NHL −0.08 / −0.08 / −0.06.

**Per-class detail (Δ prior shift).**
- MLB: TY −1.97 (z −6.3), FA −0.28 (−2.4), TN −0.29 (−1.7), DN null.
- NFL: TY −0.55 (−2.7), DN −0.15 (−2.9), FN +0.13 (1.7), TN null.
- NHL: HN −0.20, TA −0.21, YA −0.17, AN +0.19 (z 2.1).
- NBA DN +2.44 (1.8). NCAAF DN +1.91 (1.7).

**Fold stability (Δ prior shift by test fold).**
- MLB: −0.56, −0.80, −0.76, −0.48 (4 of 4).
- NHL: Platt 4 of 4 negative; shift 3 of 4.
- NFL: −0.20, +0.13, +0.21, −0.32 (2 of 4; null).
- NBA: +2.22, +4.03, −0.64, −0.68. The fitted δ was 0.49 logit after one block (about 200 games) and fell to 0.12 by fold 3.
- NCAAF: +0.56, +1.23, +3.74, −0.54.

In one-season sports the early shift overshoots and only becomes useful once a few hundred games exist. Shrinkage fixes exactly this.

### 3.3 What the shift does to the 0.90 gate (test folds; legs : hit % / claimed %)

| Sport | Raw pm ≥ 0.90 | Unshrunk ps ≥ 0.90 | **Shrunk pss ≥ 0.90** | Platt ≥ 0.90 | Raw pm ≥ 0.95 |
|---|---|---|---|---|---|
| MLB | 10,805 : 92.1 / 91.3 | 14,485 : 92.3 / 92.4 | **14,830 : 92.1 / 91.9** | 12,696 : 92.9 / 92.5 | 0 |
| NBA | 704 : 93.5 / 92.3 | **1,114 : 89.8 / 93.6** | 707 : 93.5 / 92.6 | 847 : 92.8 / 93.9 | 40 : 97.5 / 96.4 |
| NCAAB | 8,888 : 94.7 / 94.7 | 8,700 : 94.8 / 94.8 | 8,713 : 94.8 / 94.8 | 8,566 : 94.9 / 94.8 | 3,357 : 97.7 / 97.8 |
| NCAAF | 1,016 : 94.4 / 93.1 | **1,437 : 91.6 / 94.1** | 1,028 : 94.4 / 93.5 | 1,347 : 92.7 / 94.4 | 133 : 100 / 97.6 |
| NFL | 20,676 : 92.9 / 93.1 | 22,458 : 93.2 / 93.0 | 22,616 : 93.1 / 92.9 | 22,459 : 93.2 / 92.8 | 1,345 : 97.0 / 96.5 |
| NHL | 17,268 : 95.3 / 93.9 | 20,146 : 94.7 / 94.3 | 19,420 : 94.8 / 94.1 | 19,213 : 94.9 / 94.8 | 4,349 : 96.8 / 96.0 |

**Implication for 90%+ legs.**
- The unshrunk Zajac-Dyrek shift is dangerous exactly where we have the least data. In NBA and NCAAF it inflates the "90%+" count by 41–58% with legs that hit 89.8% and 91.6% against claims of 93.6% and 94.1%. This is the same mechanism as CLA-682's 286 extra NBA YES floors at a lower hit rate.
- The shrunk shift is neutral there.
- In MLB it adds 37% more 90%+ rungs at an unchanged 92.1% hit. In NHL it adds 12% at 94.8%.

### 3.4 Finding 4 (sorting): the line carries the information

In every sport with a market line, the base rate `pb` (a rung's history with no line information) is worse than the line model at 85%+: NCAAB +1.03e-3 (z 10.5), NCAAF +1.80 (4.6), NFL +0.50 (6.2) and NBA +1.26 (2.2). The worst class is DN (underdog margin), where the spread decides who is a live underdog.

The base rate wins only in MLB margins and NHL, where our "model" has no line either. The reachable gains from any recalibration are at most 0.7e-3 Brier. That is less than a tenth of the gap between a line-aware and a line-blind forecast. This is the six-sport version of CLA-682's NCAAB Murphy result: effort belongs to resolution (what goes into the forecast), not to monotone rescaling.

---

## 4. Finding 5: Learn-Then-Test certified floors, by sport

### 4.1 Research rung panel (test folds 2–5)

**Set LTT** (the set pm ≥ τ has hit LB ≥ T in training). Abst. = abstaining cells out of 16 (4 classes × 4 folds).

| Sport | T | Abst. | Certified legs | hit | claimed pm | Naive pm ≥ T legs | naive hit |
|---|---|---:|---:|---:|---:|---:|---:|
| MLB | 0.85 | 0 | 42,804 | 88.1 | 86.7 | 27,792 | 90.3 |
| MLB | 0.90 | 9 | 12,754 | 91.8 | 88.3 | 10,805 | 92.1 |
| NBA | 0.85 | 8 | 874 | 90.2 | 87.9 | 1,416 | 91.3 |
| NBA | 0.90 | 14 | 139 | 89.2 | 89.3 | 704 | 93.5 |
| NCAAB | 0.85 | 0 | 18,455 | 90.0 | 89.9 | 14,093 | 92.4 |
| NCAAB | 0.90 | 0 | 13,053 | 92.0 | 92.2 | 8,888 | 94.7 |
| NCAAF | 0.90 | 12 | 545 | 90.3 | 89.7 | 1,016 | 94.4 |
| NFL | 0.90 | 4 | 28,921 | 91.9 | 91.7 | 20,676 | 92.9 |
| NHL | 0.90 | 0 | 25,905 | 92.4 | 91.5 | 17,268 | 95.3 |

Set LTT holds the *set* hit rate above T and adds 18–50% volume in deep sports at T 0.90 (MLB 1.18×, NFL 1.40×, NCAAB 1.47×, NHL 1.50×). It does that by admitting marginal legs **below** T, which conflicts with Blaine's per-leg probability floor.

**Band LTT** (every 2-pp band from τ up must clear T). "Marginal band" = the lowest certified band [τ, τ+0.02) in the test fold.

| Sport | T | Abst. | mean τ | All legs ≥ τ | hit | Marginal-band legs | **marginal hit** | marginal pm | Cells with marginal hit < T (of cells with n ≥ 20) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| MLB | 0.85 | 0 | 0.871 | 22,500 | 91.1 | 9,620 | **90.2** | 88.9 | 0 / 15 |
| MLB | 0.90 | 8 | 0.890 | 8,551 | 93.3 | 5,875 | **92.5** | 90.1 | 1 / 8 |
| NBA | 0.85 | 8 | 0.888 | 492 | 94.1 | 273 | **93.4** | 88.7 | 1 / 5 |
| NBA | 0.90 | 11 | 0.916 | 158 | 93.7 | 150 | **93.3** | 91.6 | 1 / 3 |
| NCAAB | 0.85 | 0 | 0.884 | 13,037 | 92.7 | 3,966 | **89.2** | 88.7 | 0 / 14 |
| NCAAB | 0.90 | 0 | 0.926 | 7,960 | 94.9 | 5,139 | **93.4** | 93.3 | 0 / 16 |
| NCAAF | 0.85 | 3 | 0.894 | 920 | 92.6 | 275 | **90.2** | 90.0 | 1 / 4 |
| NCAAF | 0.90 | 11 | 0.920 | 249 | 92.4 | 132 | **92.4** | 93.0 | 1 / 2 |
| NFL | 0.85 | 0 | 0.875 | 34,850 | 91.8 | 12,417 | **90.2** | 89.3 | 1 / 16 |
| NFL | 0.90 | 0 | 0.914 | 19,296 | 93.5 | 13,555 | **92.9** | 92.1 | 1 / 15 |
| NHL | 0.85 | 0 | 0.895 | 20,837 | 94.5 | 6,108 | **93.0** | 91.0 | 0 / 9 |
| NHL | 0.90 | 0 | 0.926 | 15,826 | 95.5 | 9,702 | **95.8** | 93.8 | 0 / 14 |

Band LTT is the right shape for leg floors. The marginal band clears T in every sport, and it abstains in the thin sports instead of guessing.
- In NCAAB (T 0.90) it needs τ ≈ 0.926. That matches the existing NCAAB-cap direction: a 0.90 claim needs about a 0.93 model value.
- In NFL and NHL it certifies floors near 0.91–0.93.

### 4.2 Kalshi tracked legs (mid, date walk-forward, Dec 8–26)

| Sport | T | Cells | Abst. | Band-LTT legs : hit / mid | Mid ≥ T : hit / mid | Ask ≥ T : hit / ask |
|---|---|---:|---:|---|---|---|
| NBA | 0.85 | 104 | 71 | 701 : 94.2 / 94.4 | 4,922 : 91.0 / 90.6 | 5,406 : 89.9 / 90.9 |
| NBA | 0.90 | 104 | **101** | 23 : 95.7 / 96.6 | **2,703 : 93.1 / 93.2** | 3,286 : 92.5 / 93.4 |
| NCAAB | 0.90 | 70 | 31 | 1,175 : 96.5 / 96.4 | 3,451 : 94.5 / 94.3 | 3,850 : 93.9 / 94.9 |
| NHL | 0.90 | 11 | 11 | 0 | 311 : 94.5 / 92.3 | 401 : 94.0 / 92.6 |

By class:
- NBA points YES (`*PROT`-type) at ask ≥ 0.90: 139 legs hit **88.5%** against an ask of 91.7%. At mid ≥ 0.90: 89 legs, 91.0% against 91.8%.
- NBA threes YES at ask ≥ 0.90: 149 legs, 90.6% against 91.8%.
- NCAAB total NO at ask ≥ 0.90: 819 legs, 91.6% against 93.4%.

**Reading.** The mid is already calibrated, and three weeks of data are too few for a Wilson bound to certify anything. On Kalshi, LTT's only job is a **thin-cell veto**: when a sport × family × side cell has under 30 games in every band, the leg uses the mid gate plus the existing 96¢ `*PROT` floor, and LTT adds nothing. LTT must never be used to *loosen* the mid gate.

---

## 5. Finding 2: weighting and the favourite-longshot sign (Kalshi, y − mid in pp)

| Sport | Side | Mid band | Legs | Games | Count-weighted | One vote per game | Liquidity-weighted (1/width) | y − ask | SE (count) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | NO | 0.80–0.90 | 3,137 | 112 | −0.1 | 0.0 | −0.3 | −1.0 | 0.6 |
| NBA | NO | 0.90–0.95 | 1,728 | 112 | +0.1 | −0.1 | 0.0 | −0.8 | 0.6 |
| NBA | NO | 0.95+ | 746 | 110 | 0.0 | −1.5 | −0.1 | −1.0 | 0.7 |
| NBA | YES | 0.90–0.95 | 675 | 112 | −0.6 | −0.5 | −0.9 | −1.4 | 1.1 |
| NBA | YES | 0.95+ | 100 | 71 | −0.1 | +0.6 | −0.6 | −1.1 | 2.0 |
| NCAAB | NO | 0.90–0.95 | 1,647 | 618 | −0.3 | −0.2 | −0.2 | −1.5 | 0.7 |
| NCAAB | NO | 0.95+ | 1,673 | 585 | +0.2 | +0.5 | +0.1 | −1.0 | 0.4 |
| NCAAB | YES | 0.80–0.90 | 1,277 | 634 | −1.4 | −1.3 | −2.0 | −2.5 | 1.0 |
| NCAAB | YES | 0.90–0.95 | 1,025 | 587 | −0.4 | −1.2 | −0.3 | −1.6 | 0.9 |
| NCAAB | YES | 0.95+ | 476 | 267 | +1.5 | +0.7 | +1.7 | +0.5 | 0.6 |
| NHL | NO | 0.80–0.90 | 902 | 107 | **+2.8** | +2.2 | +2.8 | +2.0 | 1.1 |
| NHL | NO | 0.90–0.95 | 449 | 104 | +1.0 | +1.0 | +0.9 | +0.2 | 1.2 |

**No weighting reverses a sign in any sport.** The Kampakis reversal came from heterogeneity in on-chain volume across thousands of thin contracts. Kalshi sports legs at 80¢+ are not thin in the same way, and we cannot see volume anyway.
- The one persistent sport effect is unchanged by weighting: **NHL player-points NO at 80–90¢ hits about 2.8 pp above the mid**, matching CLA-544/545.
- The ask under-delivers by 1–2.5 pp in every NBA/NCAAB cell, which is the half-spread.

---

## 6. Findings 3 and 7, and Dabble

### 6.1 Finding 3: fit-based vs benchmark-based choice of calibrator (96 sport × class × fold cells)

| Sport | Cells | Fit picks hist-bin | Fit = OOS best | Benchmark = OOS best | Raw Brier | Fit-chosen | Benchmark-chosen | Oracle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MLB | 16 | 13 | 4 | 4 | 0.08767 | 0.08705 | 0.08716 | 0.08697 |
| NBA | 16 | 9 | 3 | 6 | 0.07891 | **0.08042** | 0.07971 | 0.07799 |
| NCAAB | 16 | 12 | 1 | 9 | 0.06877 | **0.06910** | 0.06878 | 0.06875 |
| NCAAF | 16 | 7 | 0 | 7 | 0.06975 | **0.07060** | 0.07032 | 0.06915 |
| NFL | 16 | 10 | 3 | 5 | 0.08594 | 0.08592 | 0.08587 | 0.08577 |
| NHL | 16 | 14 | 6 | 4 | 0.06606 | 0.06590 | 0.06593 | 0.06577 |

"Benchmark" = the method with the best Brier on the previous out-of-sample fold, or raw for the first fold.

Fit-based selection is worse than raw in all three one-season sports and is never clearly better than the benchmark rule. The Chen-Lim point transfers everywhere. Process rule L747-3: choose recalibrators by a trailing out-of-sample benchmark against the mid (Kalshi) or raw (research), never by training fit.

### 6.2 Finding 7: closing-favourite calibration

| Sport | Price bucket | Games | Mean price | Won | SE |
|---|---|---:|---:|---:|---:|
| NCAAB (DK close, power de-vig) | 0.70–0.80 | 301 | 74.7 | 74.8 | 2.5 |
| | 0.80–0.85 | 143 | 82.2 | **74.8** | 3.6 |
| | 0.85–0.90 | 149 | 87.6 | 85.2 | 2.9 |
| | 0.90–0.95 | 179 | 92.6 | 91.6 | 2.1 |
| | 0.95+ | 425 | 98.0 | 99.3 | 0.4 |
| NCAAF (close ML, multiplicative de-vig) | 0.80–0.85 | 34 | 82.7 | 79.4 | 6.9 |
| | 0.85–0.90 | 28 | 87.1 | 85.7 | 6.6 |
| | 0.90–0.95 | 17 | 92.3 | 88.2 | 7.8 |
| MLB | 0.70–0.80 (max) | 234 | 72.0 | 75.6 | 2.8 |

- **NCAAB 0.80–0.95, pooled:** 471 games, price 87.9%, won 84.5% (−3.4 pp, z −2.0). This is consistent with the NCAAB exclusion.
- **NCAAF, pooled:** 79 games, price 86.3%, won 83.5%, which is noise.
- MLB never prices a favourite at 80%+.
- The HN "80%+ favourites win 82%" result is an NBA-Polymarket aggregate. It does not establish calibration in the 85–95% band we care about in any sport.

### 6.3 Dabble (unique graded legs, core leagues)

| League | Legs | mean p | hit | Legs p ≥ 0.70 | p / hit |
|---|---:|---:|---:|---:|---|
| NBA | 235 | 62.4 | 61.7 | 13 | 73.0 / 76.9 |
| NFL | 40 | 73.1 | 67.5 | 20 | 88.2 / 75.0 |
| NHL | 262 | 66.8 | 61.8 | 96 | 77.1 / **63.5** |

The NHL gap is a single cluster: 25 SOG-under-2.5 legs on Oct 28–29 that hit 40.0% against a price of 77.7%. Excluding it, the other 71 NHL 70%+ legs hit 71.8% against a price of 76.9% (SE about 5.3 pp, noise). This does not justify a league shift for 16-leg slips, which agrees with CLA-682's finding that a league shift lowered Dabble slip hits (159 vs 162).

---

## 7. Per-sport transfer sheet

| Sport | Analog of the Findings | Data on disk | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Kalshi mid = calibrated forecast; `*PROT` YES points at ask ≥ 0.90 is the overconfident "decision model" | 12,886 tracked legs (Dec 3–26); 344 games with closes | The mid gate holds (93.1% at ≥ 0.90). An unshrunk shift would add about 410 net "90%+" legs. They net out to about 83% hit (1,000 − 658 hits over 1,114 − 704 legs), against a claim of about 93%. Shrunk shift ≈ 0 | Keep the mid gate and the 96¢ `*PROT` floor. Shadow S747-2 band-LTT as a veto only. Re-run §4.2 once there are 30 game-dates |
| **NFL** | Tail-total and margin rungs from the close; YES Over low understated (+1.1 to +2.6 pp at 90%+ in sports with a line) | 7,504 games 1999–2026 | Shrunk shift −0.06e-3 (null). Band-LTT floor ≈ 0.914 for a 0.90 claim | S747-1/2 shadow on NFL alt-total and alt-spread rungs when they appear in pools. Score against Kalshi mid once 300 legs exist |
| **NHL** | NO Over k.5 goals and team-margin NO boosters; no closing total on disk | 4,535 games; 2,172 Kalshi points legs | Platt/shift give −0.07 to −0.23e-3 (4 of 4 folds). Band-LTT certifies 95.8% at the marginal band. Points NO at 80–90¢ runs +2.8 pp over the mid | Join the Kalshi NHL total ladder into S747-1 once 2026-27 tail-total quotes are graded. Keep the S544-2 shadow |
| **NCAAB** | DK-close favourites 0.80–0.95 overstated −3.4 pp; line model calibrated; base rate very harmful | 2,233 games; 11,919 Kalshi legs | No transferable gain. Supports the exclusion and the ask-or-0.94–0.95 cap | Research only. Re-run §6.2 on the 2027 conference season (Jan) as a fresh forward set |
| **NCAAF** | Same as NFL with 1/25th the games | 311 games; 0 tight Kalshi legs | The unshrunk shift is harmful (91.6% hit vs 94.1% claimed). Shrunk ≈ 0. Band-LTT abstains 11 of 16 at 0.90 | Bowl season gives at most about 40 games. No test can reach t ≥ 3 before Sep 2027. Keep raw + abstain |
| **MLB** | Strongest transfer: skewed runs make the Normal model overstate NO Over high and understate YES Over low | 6,352 games 2023–2025; no Kalshi | Shrunk shift −0.61e-3 (z −7.9, 4 of 4 folds) and +37% certifiable 90%+ rungs at an unchanged hit rate. The YES-low side is the safer booster | Pre-register for the 2027 regular season (Mar 25 – Jun 30, 2027): S747-1 on MLB alt-total rungs against the Kalshi mid, forward t ≥ 3 |

**Protected Picks, `*PROT`, Dabble and ladder rules are unchanged.** S747-2 band-LTT runs per cell, so when a safer ceiling rung is at its exposure cap, the selector still switches player and does not drop to a tighter rung. Dabble stays at 16 legs and gets no league shift.

---

## 8. Shadow items, schema and promotion criteria

### S747-1: shrunk class prior shift for research booster rungs (MLB first, then NHL)

```
features (per sport s, class c, scoring date D; training = all graded legs with date < D):
  pm     = line-model probability (§2.1), computed with trailing σ from dates < D
  δ_sc   = argmin_δ Σ_train[pm ≥ 0.85] logloss(sigmoid(logit(pm) + δ), y)     (8–10 Newton steps)
  n_sc   = training legs with pm ≥ 0.85
  pss    = sigmoid(logit(clip(pm, 0.005, 0.995)) + δ_sc · n_sc / (n_sc + 2000))
use:     shadow only; never feeds a live ticket. On Kalshi sports the comparison baseline is the mid, not pm.
```

### S747-2: band-LTT leg-floor certifier

```
input:   per (sport, family, side) or (sport, class) training rows {x, y, game}
for t in [0.98, 0.96, …, 0.80]:                    # fixed sequence, high to low
    band = rows with t ≤ x < t + 0.02
    G = distinct games in band
    if G < 30: continue
    if WilsonLB_95_one_sided(hit_rate(band), G) ≥ T: τ = t else: break
output:  τ (or null = abstain). Leg admitted iff x ≥ τ. On Kalshi, x = mid and S747-2 may only veto
         (admit = mid_gate AND (τ is null OR x ≥ τ)); it never admits a leg the mid gate rejects.
```

### L747-3: calibrator-selection lint (process)

Any new recalibrator in a research report must name its selection benchmark: trailing out-of-sample Brier against the mid (Kalshi) or against raw (research tables). Reports that pick by training fit are flagged `FIT_SELECTED`.

### Shadow output schema (`research/claude_architect/reports/CLA-747_scripts/shadow_s747.jsonl`, one row per candidate leg)

| Field | Type | Meaning |
|---|---|---|
| `asof_utc` | string | Scoring time; must be before the leg's start |
| `slate` | string | Slate date `YYYY-MM-DD` |
| `sport` | enum | NBA / NFL / NHL / NCAAB / NCAAF / MLB |
| `ticker` | string | Kalshi market ticker, or a research rung id `sport:game:class:k` |
| `side` | enum | yes / no |
| `cls` | string | TN, TY, FN, DN, FA, TA, YA, HN, AN, or Kalshi family\|side |
| `x_raw` | float | `pm`, or the Kalshi mid |
| `ask` | float/null | Ask at `asof_utc` |
| `delta`, `n_train`, `x_shrunk` | float, int, float | S747-1 |
| `tau_85`, `tau_90` | float/null | S747-2 band-LTT floors for T = 0.85 and 0.90 |
| `ltt_veto_90` | bool | true if the leg passes the current gate but `x_raw < tau_90` |
| `prot_required` | bool | true for every YES player prop; the leg must be `*PROT` |
| `ncaab_excluded` | bool | true for NCAAB (never on a live ticket) |
| `y` | int/null | Filled only after grading; must stay null for any leg dated Dec 27, 2026 or later until the holdout is released |

### Promotion criteria (all required; Blaine's sign-off is required after them)

1. **Forward only.** Data after this report: the 2027 MLB season for MLB, and Jan 2027+ for NBA/NHL/NFL. The Dec 27+ holdout stays sealed until released.
2. **S747-1** must beat the **Kalshi mid** (not raw `pm`) on paired Brier for legs with mid ≥ 0.85. The game-clustered t ≥ 3.0 must hold over ≥ 300 legs, ≥ 10 dates and ≥ 100 games. It must also show a hit rate at shifted ≥ 0.90 that is not below the mid ≥ 0.90 hit rate (one-sided 95%). Research-only sports must beat raw at t ≥ 3 and then repeat against the mid when Kalshi markets exist.
3. **S747-2** veto must show that vetoed legs hit below T. The one-sided binomial z ≤ −3 must hold on ≥ 150 vetoed legs, and the non-vetoed set must not be worse than the mid gate.
4. **Multiple-testing ledger.** This report used about 150 looks: 6 sports × 5 methods; 3 shrinkage settings × 6 sports; 2 LTT variants × 2 targets × 6 sports; 2 targets × 3 Kalshi sports; 48 weighting cells; 3 favourite tables; 6 selection tables; 3 Dabble tables. The n0 = 2000 setting and the T values were fixed in advance; every other setting counts in the ledger. A placebo arm (shuffled `y` within game-date) must give |t| < 2.
5. **Ticket rules are untouched.** Protected Picks on every Kalshi ticket, `*PROT` on every YES player prop, NCAAB off live tickets, Dabble exactly 16 legs, switch player rather than tighten a capped ceiling rung, and stakes in dollars set by Blaine.

---

## 9. Caveats

- `pm` is our own line-centred Normal model, not a sportsbook alt-line price. Beating `pm` is not edge against any market. Books price MLB alt totals with skewed run distributions and may already capture the TY/TN asymmetry.
- NBA, NCAAB and NCAAF cover one partial season, so their four folds span only about seven weeks. This is why their results are "abstain/neutral", not "fails".
- NHL `pm` uses no market line, so NHL §3 compares two line-blind forecasts.
- MLB margin rungs lack the run-line favourite magnitude, so the MLB FA/DN model is crude.
- Wilson bounds with n = distinct games assume games are independent. CLA-548 measured cross-game |ρ| ≤ 0.007, so this holds.

## 10. Files

- `CLA-747_scripts/g_<sport>.jsonl`: normalized games (line, total, favourite spread and margin), pre-Dec 27 only.
- `CLA-747_scripts/L_<sport>.jsonl`: ex-ante rung legs (`pm`, `pb`, `y`), matching CLA-543's goldens.
- `CLA-747_scripts/W.jsonl`: 189,995 test-fold rows with `ps`, `pl`, `hb`, `dl`, `ntr` and the in-sample training Brier `tb`.
- `CLA-747_scripts/LTT_res.jsonl`, `BLTT_res.jsonl`, `KLTT_res.jsonl`: set, band and Kalshi LTT cells.
- `CLA-747_scripts/cla747_shadow.py`: unexecuted stdlib prototype of S747-1, S747-2 and the shadow writer, with `--selftest`.
- `CLA-747_scripts/README.md`: every jq program and the golden values.
