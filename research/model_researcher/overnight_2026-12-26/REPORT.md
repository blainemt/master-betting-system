# Model Researcher overnight review — Dec 26, 2026 ~1:05 AM PT

Paper/research only. All analyses ran read-only on committed logs/DBs using scratch caches under `/tmp/mr_overnight_20261226`. Zero live daemons, live DBs, bets, or git pushes touched.

---

## Step 1 — Dec 25, 2026 (Christmas Day) graded results

- **Live fills & ticket settlements (`data/real_kalshi_combos.jsonl`):** **34 Dec 25 fills** (recorded stake `$76.54`) and **25 settled tickets** on Dec 25–26 PT (**0 won, 25 lost** `result="no"`, recorded settlement PnL **`-$109.13`** across unique settled tickers; high confidence).
- **Primary live-bankroll loss cluster (already autopsied tonight):** Dec 25 late-evening OKC@MIN losses concentrated on low-usage bench/role-player low-rung YES props correlated across multiple tickets (e.g., Bennett Stirtz 18 min, Kenrich Williams, Aday Mara). Our MR-80 diagnostic below confirms this is a systematic Kalshi ask trap, not one-game noise.
- **Quote-time log / forward-tracker grading lag (`CoS-092`):** `research/forward_tracker/results.jsonl` remains stalled at **Dec 25 10:12 AM PT** (tracked by Issues as `CoS-092`). Even after merging `research/strategy_lab/pools/results_public_cache.jsonl` (mtime Dec 26 00:40 PT, 83,941 outcomes), only **4 Dec 25 NBA ticker-sides (1 game)** are currently graded in `quote_time_log` (`520` snapshots, `120,326` started ticker-sides, `73,108` graded, `46,180` unsettled).

---

## Step 2 — All-sport walk-forward OOS & calibration checks

### Quote-time log (`520` snapshots, near-tip `target = 30 min`, valid ask, causal `model_age_min >= 0`)
**Model vs Ask Brier (`dB = Brier(model) - Brier(ask)`; positive = model worse, 95% game-clustered bootstrap CI, B=2000):**
- **NBA:** `n=25,905` (105g, 17d) `dB = +0.00413 [+0.00213, +0.00603]` (pre-Dec 19 `+0.00357`, Dec 19+ `+0.00572`)
- **NCAAB:** `n=15,248` (581g, 17d) `dB = +0.01035 [+0.00656, +0.01439]` (pre-Dec 19 `+0.01072`, Dec 19+ `+0.00632`)
- **NHL:** `n=7,105` (98g, 14d) `dB = +0.00317 [+0.00052, +0.00583]` (pre-Dec 19 `+0.00290`, Dec 19+ `+0.00773`)
- **NFL:** `n=2,767` (30g, 7d) `dB = +0.06384 [+0.04622, +0.08113]`
- **CFB/NCAAF:** Still absent from `forward_tracker` and `quote_time_log`; bowl shadow model remains not admitted.
- Every served sport model remains significantly worse than Kalshi ask (high confidence).

### Targeted buckets (unchanged except +4 NBA rows pending `CoS-092` grading unblock)
- **NBA 95%+ (`model_p >= 0.95`):**
  - `KXNBA3PT` n=527 (99g): hit **96.58%** vs model 97.50% (ask 97.92%)
  - `KXNBAAST` n=430 (99g): hit **96.51%** vs model 97.13% (ask 97.45%)
  - `KXNBAPTS` n=88 (48g): hit **95.45%** vs model 96.52% (ask 95.75%)
  - `KXNBAREB` n=216 (81g): hit **96.30%** vs model 96.54% (ask 96.34%)
  - Mild 0.2–1.1 pp model overconfidence; no collapse.
- **NFL 80–90%:** `KXNFLSPREAD NO [80,95)` n=286 hit **87.41%** vs ask 87.40% (+0.01 pp); `KXNFLTOTAL NO [80,95)` n=99 hit **83.84%** vs ask 88.21% (**−4.37 pp**); `KXNFLTOTAL YES [80,90)` n=52 hit **82.69%** vs ask 85.00% (−2.31 pp); `KXNFLSPREAD YES [80,90)` n=10 hit 70.00% vs ask 82.80% (−12.80 pp, tiny n).
- **Game lines (NBA / NCAAB / NHL):**
  - `KXNBASPREAD NO 90–95` n=353 (80g): hit **86.40%** vs ask 92.31% (**−5.90 pp**); `95–100` n=652 (99g): hit **93.87%** vs ask 96.98% (**−3.12 pp**); `YES 70–80` n=76: **−11.79 pp**; `KXNBATOTAL NO 70–80` n=190: **−6.85 pp**.
  - `KXNCAAMBTOTAL YES 80–85` n=250: −1.58 pp; `85–90` n=346: **−3.14 pp**; `95–100` n=302: **−3.29 pp**.
  - `KXNHLSPREAD NO 85–90` n=39: −2.26 pp; `90–95` n=18: −2.56 pp.

### Calibration / Rollback Decision
- **No calibration refit and no rollback tonight.** Because `results.jsonl` is stalled at Dec 25 10:12 AM PT (`CoS-092`), only 4 newly graded NBA rows entered `quote_time_log`. Refitting on essentially unchanged data would overfit in-sample rather than improve OOS calibration (high confidence).

---

## Step 3 — MR-80 (`B-MKT-06` + `B-MKT-09`): Intra-Ladder Monotonicity/LOO Residual & Non-Linear Market-Residual HistGBDT

Preregistered before inspecting outcomes: `PREREG.md`. Script: `mr80_ladder_gbdt_residual.py`. Raw output: `mr80_results.json`.
(Note: Blaine discontinued Codex on Dec 23 and runs 24/7 research via Freebuff/OpenCode; `model_continuous` Round 531 is already live on Freebuff, and we updated `research/model_continuous/IDEA_QUEUE.md` to pivot Round 532+ off the 4-round NHL linear-logit-residual rut per Coaching Audit `c36851516`.)

### Verdict: **KILLED as economic edge (0 / 21 cells pass); SIGNIFICANT CALIBRATION + BENCH-MINUTES DIAGNOSTIC** (high confidence)

### Counterarguments & Caveats (lead with limitations)
1. **Linear LOO interpolation bias on convex tails:** Linearly interpolating neighbor midpoints on a discrete count/margin ladder overstates interior tail probabilities because survival curves are convex in the tails. That structural convexity explains why `ladder_resid >= +2¢..+5¢` selects low-price (~31¢) legs that lose `-8.2% to -9.5%` after taker fees.
2. **Short calendar span (11 OOS test dates, Dec 10–25; 6 late-holdout dates, Dec 16–25):** Enough to kill a purported taker edge cleanly, but small for fine-grained GBDT feature interactions without overfitting.
3. **Taker-only execution:** Evaluates crossing the ask + exact ceil taker fee `ceil(0.07*a*(1-a)*100)/100`; does not test passive maker quotes (already tested separately in `XRES-038` / `FBQ-646`).

### Key OOS Results (`n_total = 68,925`, `n_oof = 45,808`, `528 games`, `11 OOS dates`, B=2000 game & date cluster bootstrap)

#### H1 — Intra-Ladder Monotonicity & LOO Residual (`B-MKT-06`)
| Cell | n | games | dates | hit | ask | Taker ROI | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---|---|
| `H1_MONO_VIOL_ALL` | 2,739 | 501 | 17 | 46.99% | 47.60% | **−1.57%** | [−11.57%, +9.36%] | [−11.01%, +10.77%] |
| `H1_LOO_GE02_ALL` | 8,907 | 668 | 17 | 31.87% | 31.57% | **−8.18%** | [−14.91%, −0.75%] | [−14.18%, +0.11%] |
| `H1_LOO_GE03_ALL` | 7,717 | 626 | 17 | 31.46% | 31.29% | **−9.27%** | [−16.63%, −0.72%] | [−15.45%, −1.38%] |
| `H1_LOO_GE05_ALL` | 5,757 | 554 | 17 | 31.23% | 31.02% | **−9.49%** | [−18.43%, +0.28%] | [−17.42%, −1.07%] |
| `H1_LOO_GE02_LATE` (≥Dec 16) | 3,649 | 171 | 6 | 31.27% | 31.18% | **−8.36%** | [−19.63%, +4.81%] | [−18.57%, +13.03%] |

#### H2 — Non-Linear Market-Residual HistGBDT (`B-MKT-09`)
- **Calibration vs served `model_p`:** Strongly beats served `model_p` in every sport (`ALL_OOS dB_vs_model = -0.00901`, `LATE_HOLDOUT -0.00684`; NBA `-0.00568`, NCAAB `-0.01045`, NHL `-0.00148`, NFL `-0.06207`).
- **Calibration vs Kalshi `mid`:** Does **not** beat Kalshi `mid` OOS (`ALL_OOS dB_vs_mid = +0.00053 [+0.00021, +0.00086]`, `LATE_HOLDOUT = +0.00018 [-0.00012, +0.00048]`, NBA late `+0.00001 [-0.00035, +0.00034]`).
- **Economic taker gate:** **0 / 14 GBDT cells pass** (`H2_GBDT_GE01c_ALL` n=2,560 ROI **−8.90%**; `ASK_35_70` n=803 ROI **−5.37%**; `ASK_80_99` n=114 ROI **+0.59%** gCI `[-5.87%, +7.92%]`).

#### Actionable Diagnostic — NBA High-Ask (`>=75¢`) YES Props by Projected Minutes (`n = 2,235`)
Directly explains the Dec 25 OKC@MIN bench-player loss cluster:
| `proj_minutes` band | n | games | Realized Hit | Kalshi Ask | Served Model | Hit − Ask |
|---|---:|---:|---:|---:|---:|---:|
| **`<= 18 min`** | 74 | 30 | **75.68%** | **84.26%** | 75.27% | **−8.58 pp** |
| `18–24 min` | 326 | 60 | 84.05% | 84.80% | 79.69% | −0.75 pp |
| `24–30 min` | 642 | 65 | 85.36% | 85.18% | 80.39% | +0.18 pp |
| **`> 30 min`** | 1,193 | 64 | **87.18%** | **86.54%** | 82.07% | **+0.63 pp** |

- **Takeaway:** On NBA YES props priced `>= 75¢`, low-minute bench players (`proj_minutes <= 18`) are **−8.58 pp overpriced by the Kalshi ask** (75.68% hit vs 84.26% ask), whereas our served model (75.27%) already priced them accurately (+0.41 pp). Never allow `proj_minutes <= 18` NBA YES props to pass into 80%+ parlay floors on Kalshi ask alone; require `model_p >= floor` (already consistent with `CoS-085B` / `CoS-086`) and consider a hard `proj_minutes` floor on NBA YES parlay legs.

---

## Step 4 — `model_continuous` Pivot (Coaching Audit `c36851516`)
- Prepended `HARD RULE 2026-12-26 PT` to `research/model_continuous/IDEA_QUEUE.md` directing Round 532+ to stop running narrow NHL skater linear-logit-residual rounds (Rounds 527–530 all null) and pivot to non-linear GBDT/CatBoost, discrete count/copula decompositions, or cross-sport hidden-lock shocks, while keeping `FBQ-661` / `SLQ-074` gated on real live Kalshi RFQ probes.
