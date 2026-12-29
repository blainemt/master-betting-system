# CoS-064 Forensic Audit: FBQ-382 (`91f723ab8`), Dec-2026 F3 Join-Gap Repair, FBQ-356 Stacking & Empirical Maker Adverse-Selection

- **Verdict:** **KILL** (Do **NOT** promote `FBQ-382`, `FBQ-356`, or the `FBQ-382 + FBQ-356` stack to live)
- **Confidence:** **High** (15 Dec-2026 dates, 89 games, `n = 23,096` real settled Kalshi legs; 9 nights, 60-64 games, 1.04M pre-tip quotes for empirical maker fill simulation; `B = 2000` game- & date-clustered 95% CIs; BH & Holm multiplicity control)
- **Audit Date:** 2026-12-23 (PT) | **Deterministic Seed:** `20261223` | **Live Wiring:** `0` (read-only on all DBs)

---

## Executive Summary (Lead Counterarguments First)

`FBQ-382` (`catboost_oblivious|bce|raw`, commit `91f723ab8`) was flagged `EDGE=True, DEPLOYABLE_FIX=True` on F1/F2 walk-forward and `maker +6.22% (n=104)` on a 1-date / 3-game F3 check (`2026-12-21`, `n=202`). **All three pillars of that promotion case fail under forensic audit:**

1. **F1/F2 ROI was a synthetic-ask artifact (`81.3%-81.6%` `fair == ask`):** In `fs_parlay_legs.parquet`, **81.34%** of F1 (`2024-25`, `n=267,250`) and **81.63%** of F2 (`2025-26`, `n=255,331`) legs are `translated_main_fair` with **zero vig (`fair == ask`)**. On F1/F2, **99.1%-100%** of `FBQ-382`, `FBQ-356`, and stack taker trades came from these synthetic zero-vig rows; on real-vig `consensus_main` legs, `FBQ-382` taker trades collapsed to `n=112` (`-6.17% [-13.58%, +7.21%]`) on F1 and `n=143` (`+12.28% [-4.96%, +29.93%]`) on F2. Moreover, `53.8%` of `FBQ-382` F2 feature importance came from generic alt-line calibration (`alt_rung_z` 33.7%, `tail_z_side` 20.2%), not coach-rotation blowout signals (`coach_pull_margin_z` 1.2%, `starter_flag` 0.5%).
2. **Repairing the 1-date F3 join bug destroys the edge - EVERY model underperforms raw Kalshi mid (`B1`) on real Dec-2026 Kalshi markets:**
   - **Root cause of the 1-date F3 bug:** `f363.build_f3_primary` (a) only read `data/real_kalshi_combos.jsonl` (ignoring `quote_time_log`, `forward_tracker/results.jsonl`, and `shadow_quotes.db`), and (b) joined local `slate_date` against raw **UTC** `date[:10]` in `data/raw/nba_box/*.json`, dropping **1,084 / 1,398 (77.5%)** of Dec prop legs via +/-1-day UTC rollover (leaving only 3 early East-coast games on `2026-12-21`).
   - **Repaired `real_kalshi_combos.jsonl` (4 dates, 21 games, `n=1,072`):** `FBQ-382` naive maker ROI flips from `+6.22%` to **`-2.50% [-8.92%, +3.46%]`** (`n=508`), taker ceil-fee ROI is **`-12.79%`** (`n=4`), and Brier worsens vs Kalshi mid (`dBrier = +0.00043`, ECE `0.0250 -> 0.0413`).
   - **Full Multi-Date Dec-2026 Real-Kalshi Panel (`quote_time_log` + `results.jsonl`, 15 dates `2026-12-03..22`, 89 games, `n=23,096`):** Raw Kalshi mid (`B1`) achieves `Brier = 0.13386`, `LL = 0.42915`, `ECE = 0.0063` (`ECE = 0.0011` on `ask >= 0.80`). **`FBQ-382` is statistically significantly WORSE than raw Kalshi mid** (`dBrier = +0.00024`, gid 95% CI `[+0.00007, +0.00040]`, date 95% CI `[+0.00009, +0.00042]`; `dLL = +0.00105`). `FBQ-356` (`dBrier = +0.00140`), `Stack_50_50` (`+0.00041`), `Stack_IS` (`+0.00068`), and `B1_recal` (`+0.00049`) are all significantly worse than raw Kalshi mid. Exact Kalshi taker ceil-fee ROI is **`-1.59% [-10.14%, +5.68%]`** (`n=120`, ALL) and **`+1.47% [-5.94%, +8.08%]`** (`n=94`, `ask >= 0.80`); stacking produces **`n=0`** taker trades.
3. **Empirical Maker Adverse-Selection Simulation (`shadow_quotes.db` RO, 9 nights, 60-64 games, 1.04M pre-tip quotes) kills maker ROI:**
   - Resting penny-improved bids (`bid+1c`) get strictly filled (`min_{t > T_0} ask(t) <= L`) only **26.2%-33.8%** of the time (passive `bid`: **15.4%-21.6%**).
   - **Fill-conditional maker ROI drops by `-0.81pp` to `-2.19pp` vs naive 100%-fill maker ROI** across all price levels due to adverse selection: `FBQ-382` ALL strict-filled maker ROI is **`-0.39% [-5.21%, +4.38%]`** at `T-60m` (`n=490`) and **`-0.48% [-5.37%, +3.95%]`** at `T-30m` (`n=385`); passive `bid` is **`-0.81%`** (`T-60m`) and **`-1.36%`** (`T-30m`). `FBQ-356` (`-9.08% / -8.28%`), `Stack_50_50` (`-8.02% / -10.45%`), and `Stack_IS` (`-6.36% / -5.52%`) are deeply negative.
   - Across all 112 F3 & MakerSim hypothesis tests, **0 meaningful (`n >= 20`) tests pass BH `q <= 0.05`** and **0 / 144 pass Holm `q <= 0.05`**.

---

## Part 1 - Code & Integrity Audit of `FBQ-382` (`91f723ab8`) & `FBQ-356`

### 1.1 Leakage & Synthetic-Ask Check
- **Causality / Leakage:** **CLEAN.** Player and team priors in `fbq363` use strictly causal `.shift(1)` / `cumsum() - col`. `FBQ-382` train/val/cal splits are chronological with zero `gid` or `date` overlap. `spread_proxy_home` vs actual home margin correlation is `0.4430` (normal pregame spread proxy, zero post-game leakage).
- **Baseline & Synthetic-Ask Defect:** `FBQ-382` compared exclusively against raw `B1` (`fair`), never `B1_recal`. Worse, **81.2%-81.6%** of historical legs have `fair == ask` (`translated_main_fair`):

| Season | Usable Legs | `fair == ask` % | `translated_main_fair` (synthetic) | `consensus_main` (real book vig) |
|---|---:|---:|---:|---:|
| 2023-24 | 242,060 | 81.22% | 196,591 | 45,469 |
| 2024-25 (F1) | 267,250 | 81.34% | 217,380 | 49,870 |
| 2025-26 (F2) | 255,331 | 81.63% | 208,433 | 46,898 |

### 1.2 F1 & F2 Walk-Forward Calibration (`B1` vs `B1_recal` vs Models) and Taker ROI Breakdown

| Fold | Model | Brier | LogLoss | ECE | `dBrier` vs `B1` [gid CI95] | `dBrier` vs `B1_recal` [gid CI95] | Taker Ceil ROI (ALL) | Taker Ceil ROI (`consensus_main` ONLY) | Taker Ceil ROI (synthetic `fair==ask`) |
|---|---|---:|---:|---:|---|---|---|---|---|
| F1 | `B1` | 0.160165 | 0.485400 | 0.00698 | 0 | -0.000324 [-0.000420,-0.000227] | n=0 | n=0 | n=0 |
| F1 | `B1_recal` | 0.160490 | 0.485613 | 0.01616 | +0.000324 [+0.000226,+0.000417] | 0 | n=243, -31.80% | n=230, -31.39% | n=13, -36.12% |
| F1 | `FBQ-382` | 0.159976 | 0.483954 | 0.00673 | -0.000190 [-0.000318,-0.000046] | -0.000514 [-0.000662,-0.000359] | n=20,516, +2.20% [+1.18,+3.18] | **n=112, -6.17% [-13.58,+7.21]** | n=20,404, +2.23% |
| F1 | `FBQ-356` | 0.160033 | 0.483545 | 0.01156 | -0.000133 [-0.000302,+0.000045] | -0.000457 [-0.000605,-0.000312] | n=19,763, +2.89% [+1.81,+4.03] | **n=0** | n=19,763, +2.89% |
| F1 | `Stack_50_50` | 0.159801 | 0.482859 | 0.00706 | -0.000364 [-0.000496,-0.000229] | -0.000689 [-0.000824,-0.000553] | n=14,835, +3.62% [+2.65,+4.62] | **n=26, -23.52% [-63.72,+28.30]** | n=14,809, +3.65% |
| F1 | `Stack_IS` | 0.159839 | 0.482906 | 0.00788 | -0.000326 [-0.000482,-0.000179] | -0.000651 [-0.000802,-0.000494] | n=22,375, +2.88% [+1.83,+3.87] | **n=6, -31.73% [-48.89,+2.79]** | n=22,369, +2.89% |
| F2 | `B1` | 0.160005 | 0.485059 | 0.00638 | 0 | -0.000113 [-0.000158,-0.000072] | n=0 | n=0 | n=0 |
| F2 | `B1_recal` | 0.160118 | 0.484731 | 0.01078 | +0.000113 [+0.000069,+0.000153] | 0 | n=89, -4.08% | n=35, +4.45% | n=54, -7.38% |
| F2 | `FBQ-382` | 0.159901 | 0.483915 | 0.00564 | -0.000104 [-0.000224,+0.000018] | -0.000217 [-0.000349,-0.000080] | n=16,632, +1.01% [-0.12,+2.11] | **n=143, +12.28% [-4.96,+29.93]** | n=16,489, +0.95% |
| F2 | `FBQ-356` | 0.159854 | 0.483643 | 0.00438 | -0.000151 [-0.000226,-0.000074] | -0.000263 [-0.000337,-0.000188] | n=18,294, -0.63% [-1.97,+0.77] | **n=0** | n=18,294, -0.63% |
| F2 | `Stack_50_50` | 0.159767 | 0.483407 | 0.00250 | -0.000237 [-0.000325,-0.000151] | -0.000350 [-0.000441,-0.000262] | n=8,185, +3.09% [+1.50,+4.68] | n=6, +80.27% | n=8,179, +3.06% |
| F2 | `Stack_IS` | 0.159791 | 0.483363 | 0.00290 | -0.000214 [-0.000324,-0.000099] | -0.000327 [-0.000442,-0.000201] | n=24,519, +0.93% [-0.16,+2.03] | **n=276, +0.84% [-11.76,+13.16]** | n=24,243, +0.93% |

---

## Part 2 - Dec-2026 F3 Join-Gap Diagnosis & Multi-Date Repair

| Panel | Source | Dates | Games | Liquid Settled Predictable Legs |
|---|---|---:|---:|---:|
| **Original `FBQ-382` F3** | `real_kalshi_combos.jsonl` (raw UTC box date) | 1 (`2026-12-21`) | 3 | 202 |
| **Source A (Repaired Combos)** | `real_kalshi_combos.jsonl` (UTC -> ET box date fix) | 4 (`12-17, 18, 21, 22`) | 21 | **1,072** (5.3x) |
| **Source B (Full Multi-Date F3)** | `quote_time_log/log/snap_*.parquet` + `results.jsonl` + ET `nba_box` | **15** (`2026-12-03..22`) | **89** | **23,096** (114.3x) |
| **Source C (Maker Tick Path)** | `shadow_quotes.db` (RO, 1.04M pre-tip quotes) + `results.jsonl` + ET `nba_box` | **9** (`2026-12-08..21`) | **60-64** | **4,960 (T-60m) / 5,292 (T-30m)** |

---

## Part 3 - Full Multi-Date Dec-2026 Real-Kalshi Benchmark (Zero-Refit)

### 3.1 Source B: Full 15-Date Real-Kalshi Panel (`n = 23,096`, 89 games, `2026-12-03..22`)

| Slice | Model | Brier | LogLoss | ECE | `dBrier` vs `B1` [gid CI95] | `dBrier` vs `B1` [date CI95] | Taker Ceil ROI [gid CI95] | Taker Cont ROI | Naive 100%-Fill Maker ROI [gid CI95] |
|---|---|---:|---:|---:|---|---|---|---|---|
| **ALL** (`n=23,096`) | `B1` (Kalshi mid) | **0.13386** | **0.42915** | **0.0063** | 0 | 0 | n=0 | n=0 | n=976, +0.19% [-1.38,+1.89] |
| ALL | `B1_recal` | 0.13436 | 0.43089 | 0.0222 | +0.00049 [+0.00029,+0.00071] | [+0.00016,+0.00072] | n=4,488, -14.98% [-21.48,-8.34] | n=7,409, -11.15% | n=11,638, -6.30% [-9.73,-2.76] |
| ALL | `FBQ-382` | 0.13410 | 0.43020 | 0.0092 | **+0.00024 [+0.00007,+0.00040]** | **[+0.00009,+0.00042]** | **n=120, -1.59% [-10.14,+5.68]** | n=387, -0.04% | n=4,716, +0.85% [-0.61,+2.19] |
| ALL | `FBQ-356` | 0.13526 | 0.43452 | 0.0289 | **+0.00140 [+0.00105,+0.00176]** | **[+0.00101,+0.00169]** | n=1, -100.00% | n=186, -28.15% | n=5,769, -4.32% [-8.73,+0.55] |
| ALL | `Stack_50_50` | 0.13427 | 0.43091 | 0.0172 | **+0.00041 [+0.00023,+0.00056]** | **[+0.00024,+0.00055]** | **n=0** | n=0 | n=2,962, -3.70% [-8.47,+1.33] |
| ALL | `Stack_IS` | 0.13454 | 0.43196 | 0.0211 | **+0.00068 [+0.00046,+0.00089]** | **[+0.00048,+0.00085]** | **n=0** | n=0 | n=2,201, -2.11% [-8.11,+3.75] |
| **`ask >= 0.80`** (`n=7,682`) | `B1` (Kalshi mid) | **0.10345** | **0.35508** | **0.0011** | 0 | 0 | n=0 | n=0 | n=307, +3.98% [-0.28,+7.55] |
| `ask >= 0.80` | `FBQ-382` | 0.10364 | 0.35601 | 0.0052 | +0.00018 [-0.00005,+0.00041] | [-0.00005,+0.00041] | n=94, +1.47% [-5.94,+8.08] | n=272, -0.73% | **n=1,894, -0.12% [-1.70,+1.49]** |
| `ask >= 0.80` | `FBQ-356` | 0.10707 | 0.36952 | 0.0540 | +0.00362 [+0.00265,+0.00452] | [+0.00251,+0.00452] | n=0 | n=0 | n=1, +29.87% |
| `ask >= 0.80` | `Stack_50_50` | 0.10436 | 0.35937 | 0.0271 | +0.00091 [+0.00039,+0.00138] | [+0.00029,+0.00139] | n=0 | n=0 | n=22, -8.57% [-34.21,+12.89] |
| **`ask >= 0.825`** (`n=6,622`) | `B1` (Kalshi mid) | **0.09384** | **0.33051** | **0.0023** | 0 | 0 | n=0 | n=0 | n=272, +3.78% [-0.75,+7.57] |
| `ask >= 0.825` | `FBQ-382` | 0.09405 | 0.33157 | 0.0069 | +0.00021 [-0.00004,+0.00044] | [-0.00002,+0.00041] | n=93, +1.26% [-6.55,+7.95] | n=223, -1.81% | **n=1,531, +0.22% [-1.33,+1.83]** |

### 3.2 Source A: Repaired `real_kalshi_combos.jsonl` (`n = 1,072`, 4 dates, 21 games)
- `FBQ-382` ALL: `dBrier = +0.00043 [-0.00042, +0.00121]`, `dLL = +0.00248`, ECE `0.0413` (vs `B1` `0.0250`), Taker ceil ROI `-12.79%` (`n=4`), Naive maker ROI **`-2.50% [-8.92%, +3.46%]`** (`n=508`).
- `FBQ-382` `ask >= 0.80` (`n=1,031`): Naive maker ROI **`-2.10% [-8.88%, +3.86%]`** (`n=483`).
- `FBQ-382` `ask >= 0.825` (`n=977`): Naive maker ROI **`-2.95% [-10.38%, +3.53%]`** (`n=454`).

### 3.3 Empirical Maker Adverse-Selection Simulation (`shadow_quotes.db` RO, 9 Nights, 60-64 Games)

| Horizon | Posting Style & Model | Slice | Posted | Naive 100%-Fill ROI [gid CI95] | Strict Fill Rate (`ask <= L`) | Strict-Filled ROI [gid CI95] | Permissive Fill Rate (`ask/last <= L`) | Permissive-Filled ROI [gid CI95] |
|---|---|---|---:|---|---:|---|---:|---|
| **T-60m** | `penny (bid+1c) / FBQ-382` | ALL | 1,451 | +0.42% [-1.86,+2.50] | 33.8% (n=490) | **-0.39% [-5.21,+4.38]** | 73.1% (n=1,061) | +2.18% [-0.66,+4.90] |
| T-60m | `penny (bid+1c) / FBQ-382` | `ask>=0.80` | 605 | +0.19% [-2.36,+2.72] | 34.7% (n=210) | +2.73% [-1.60,+6.73] | 67.6% (n=409) | +1.64% [-1.37,+4.59] |
| T-60m | `passive (bid) / FBQ-382` | ALL | 2,003 | +1.27% [-0.59,+3.04] | 21.6% (n=432) | **-0.81% [-7.04,+5.64]** | 62.4% (n=1,249) | +2.12% [-0.72,+5.05] |
| T-60m | `penny (bid+1c) / FBQ-356` | ALL | 1,747 | -5.40% [-14.15,+3.79] | 29.1% (n=509) | **-9.08% [-25.78,+7.42]** | 74.5% (n=1,301) | -2.92% [-12.46,+6.84] |
| T-60m | `penny (bid+1c) / Stack_50_50` | ALL | 1,033 | -4.75% [-13.00,+5.15] | 29.6% (n=306) | **-8.02% [-22.04,+5.94]** | 76.3% (n=788) | -4.78% [-14.13,+4.94] |
| T-60m | `penny (bid+1c) / Stack_IS` | ALL | 753 | -2.72% [-14.32,+9.95] | 28.0% (n=211) | **-6.36% [-27.18,+16.26]** | 76.2% (n=574) | -1.88% [-14.32,+11.46] |
| **T-30m** | `penny (bid+1c) / FBQ-382` | ALL | 1,471 | +0.50% [-2.10,+3.08] | 26.2% (n=385) | **-0.48% [-5.37,+3.95]** | 68.9% (n=1,013) | +0.27% [-3.21,+3.86] |
| T-30m | `penny (bid+1c) / FBQ-382` | `ask>=0.80` | 639 | -0.52% [-3.32,+2.13] | 27.1% (n=173) | +0.96% [-5.81,+6.22] | 63.7% (n=407) | +0.21% [-3.72,+3.74] |
| T-30m | `passive (bid) / FBQ-382` | ALL | 2,139 | +0.83% [-1.21,+2.78] | 15.4% (n=329) | **-1.36% [-7.59,+4.53]** | 57.6% (n=1,233) | +1.29% [-2.17,+4.78] |
| T-30m | `penny (bid+1c) / FBQ-356` | ALL | 1,807 | -5.88% [-14.93,+2.65] | 20.3% (n=367) | **-8.28% [-26.78,+9.79]** | 69.8% (n=1,261) | -5.94% [-15.44,+4.25] |
| T-30m | `penny (bid+1c) / Stack_50_50` | ALL | 1,022 | -4.27% [-13.10,+4.95] | 19.1% (n=195) | **-10.45% [-30.42,+12.06]** | 69.5% (n=710) | -5.53% [-16.90,+7.97] |
| T-30m | `penny (bid+1c) / Stack_IS` | ALL | 734 | +0.61% [-10.14,+12.64] | 17.4% (n=128) | **-5.52% [-32.24,+24.03]** | 70.3% (n=516) | -1.41% [-15.15,+14.37] |

---

## Part 4 - Final Verdict & Process Fixes

- **Verdict:** **KILL** (**High** confidence) for `FBQ-382` (`91f723ab8`), `FBQ-356` ResNet, and the `FBQ-382 + FBQ-356` residual stack.
- **Actionable Process Fixes for Freebuff / Strategy Lab:**
  1. **Ban synthetic-ask ROI claims:** Never treat `fs_parlay_legs.parquet` `translated_main_fair` (`fair == ask`, 81.5% of rows) as real Kalshi asks or claim deployable ROI from them.
  2. **Fix the F3 evaluator:** Convert `data/raw/nba_box/*.json` UTC timestamps to `America/New_York` ET game dates and benchmark on the full `quote_time_log` + `results.jsonl` corpus (15+ dates, 23k+ legs), never a 1-date `real_kalshi_combos.jsonl` slice.
  3. **Require empirical maker fill simulation:** Any maker-priced edge claim must pass `shadow_quotes.db` fill-conditional adverse-selection simulation (`min_{t > T_0} ask(t) <= L`); naive 100%-fill maker ROI overstates realized ROI by ~1-2pp.
