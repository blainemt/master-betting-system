# Sweep 22 / H29 — Edge Scout E2 OOS Confirmation: Combo RFQ Maker Cut & Structural Drivers (Dec 9–23, 2026)

- **Author:** Kalshi Market Scout
- **Date:** Wednesday, Dec 23, 2026 ~12:00 PM PT (America/Los_Angeles)
- **Preregistration:** `research/market_scout/prereg_2026-12-23_H29_E2_combo_maker_cut_oos.md` (committed `a03fa9f9b` BEFORE computing any Dec 9–23 subgroup cut or regression)
- **Script & Results:** `research/market_scout/sweep22_H29_E2_oos_score.py`, `research/market_scout/sweep22_H29_E2_oos_results_2026-12-23.json` (read-only on `research/execution_audit/2026-12-*.json` and `data/real_kalshi_combos.jsonl`).
- **Scope:** All **n = 110** credible post-rule fills across **39 distinct waves** (Dec 9–23, 2026 PT, after Bet Placer's 0.85 requote rule took effect Dec 9 01:10 AM PT). Leg metadata joined 110/110 with 0 unclassified ticker prefixes.
- **Verification note (zero change to hypotheses or strata):** (1) `GAMELINE_RE` is evaluated before `PROP_RE` so `SPREAD` is not matched by `PR`; (2) `is_live` strips the `research/live_snipe/` directory prefix so pregame tickets placed from that directory are not mislabeled as live, and uses logged `live_legs >= pregame_legs` where present.

## Executive Summary (Blunt Verdict)

1. **H29-1 — Edge Scout E2 Maker Cut CONFIRMED OOS (HIGH confidence):**
   - Median all-in maker cut = **1.654x** (wave-clustered 95% CI **[1.429, 1.972]**; pre-fee cut **1.548x**, CI **[1.336, 1.878]**).
   - Equivalent median `fill/fair(a)` = **0.605** (CI **[0.499, 0.700]**), i.e. **-39.5% net EV after fees at the ask** before any model edge.
   - Only **20/110 (18.2%)** fills cleared the 0.85 requote target (`cut <= 1.176`). Execution/fee drag burned **$70.23 of $167.23 staked (42.0% of handle)**.
   - Sweep 16b's Dec 8 OOS sample (n=9, cut 1.14 [0.92, 1.50]) was an underpowered outlier. E2's OOS confirmation rule (`CI lower bound > 1.0`) now passes decisively (`1.429 > 1.0`).
2. **H29-2 — Posted Payout Multiple (NOT Raw Leg Count) Drives the Cut (HIGH confidence):**
   - Univariate `log(posted_mult)` explains **53.0% of variance** (`coef = +0.314`, CI `[+0.217, +0.406]`, `p < 0.0001`). Each 10x rise in posted multiple roughly doubles the maker cut (`10^0.314 = 2.06x`).
   - Once `log(posted_mult)` is controlled, `log(n_legs)` drops to zero (`coef = -0.012`, CI `[-0.345, +0.277]`, `p = 0.96`).
   - Only **`<25x`** combos reliably clear 0.85 (**66.7% >= 0.85**, median cut **1.085x**, `fill/fair` **0.921**, **-7.9% EV at ask**). At **`>=1000x`**, median cut explodes to **4.045x** (`fill/fair` **0.247**, **-75.3% EV at ask**, burning **$32.49 of $46.13 staked**).
3. **H29-3 — Structural Penalties Confirmed Multivariate (MEDIUM–HIGH confidence):**
   - **Live/in-game combos (`is_live`, n=10, 5 waves):** Median cut **4.809x** (`[1.632, 8.551]`, `fill/fair` **0.211**; **0/9 >= 0.85** at `>=100x`, **8.12x** at `>=1000x`). Controlling for `log(n_legs)` + `log(posted_mult)`, `is_live` adds **+0.656 log-points** (`1.93x` higher cut, CI `[+0.023, +1.121]`, `p = 0.042`).
   - **NO-side leg share (`no_share`):** Controlling for multiple and leg composition, `no_share` adds **+0.883 log-points** (CI **[+0.243, +1.872]**, `p = 0.0048`, `R^2 = 0.651`), confirming Scout #287-#290 OOS.
   - **Protected YES (`*PROT*`) share (`prot_share`):** Multivariate `+0.648` (CI **[+0.014, +1.736]**, `p = 0.044`). Combos with `(0, 0.50]` PROT share (n=23, 11 waves) had median cut **2.891x** (`[2.237, 4.767]`, **0/23 >= 0.85**).
   - **Mixed-sport vs NBA-only:** NBA-only combos (n=41, 15 waves) achieved **1.372x** cut (`fill/fair` **0.729**, **31.7% >= 0.85**, +0.64%/leg drag) vs mixed-sport combos (n=65, 23 waves) at **2.237x** (`fill/fair` **0.447**, **9.2% >= 0.85**, +1.88%/leg drag).
4. **H29-4 — Realized Settlement (Dec 9–22 settled, n=102):** **1/102** wins (vs 2.187 expected at ask, 2.612 at all-in fill price), net P&L **-$152.73 on $159.39 staked (-95.8% ROI)**, with **$65.87** of EV lost on execution alone.

---

## 1. Overall OOS Level (H29-1)

| Metric (Dec 9–23 post-rule, n = 110, 39 waves) | Estimate | Wave-clustered 95% CI | Implied EV at ask |
|---|---:|---|---:|
| **Primary all-in maker cut (`1 / fill_fair_a`)** | **1.654x** | **[1.429, 1.972]** | **-39.5%** |
| Pre-fee maker cut (`1 / fill_fair_a_prefee`) | 1.548x | [1.336, 1.878] | -35.4% |
| Median `fill/fair(a)` | 0.605 | [0.499, 0.700] | -39.5% |
| Median implied per-leg drag (`cut^(1/n_legs) - 1`) | +1.31%/leg | — | — |
| Share clearing 0.85 target (`cut <= 1.176`) | 18.2% (20/110) | — | — |
| EV given up vs ask product (`sum(stake*(1-ff))`) | $70.23 / $167.23 | — | -42.0% of handle |

---

## 2. Stratified Breakdown (H29-2 & H29-3)

Strata with `n < 8` or `< 3` waves are marked `*` (descriptive only, underpowered).

### By Posted Payout Multiple
| Posted multiple | n (waves) | Median cut | Wave-clustered 95% CI | Median fill/fair | EV at ask | Per-leg drag | Share >= 0.85 | EV lost / Staked |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| **<25x** | 12 (8) | **1.085x** | [1.028, 1.198] | **0.921** | -7.9% | +0.50% | **66.7%** | $2.52 / $22.33 |
| 25–100x | 16 (8) | 1.474x | [1.227, 1.592] | 0.678 | -32.2% | +1.28% | 25.0% | $5.00 / $18.71 |
| 100–300x | 18 (14) | 1.424x | [1.226, 1.714] | 0.702 | -29.8% | +0.99% | 16.7% | $7.87 / $26.78 |
| 300–1000x | 28 (19) | 1.706x | [1.398, 2.045] | 0.586 | -41.4% | +1.06% | 7.1% | $22.35 / $53.28 |
| **>=1000x** | 36 (19) | **4.045x** | [2.239, 5.495] | **0.247** | **-75.3%** | +2.94% | 8.3% | **$32.49 / $46.13** |

### By Leg Count
| Leg count | n (waves) | Median cut | Wave-clustered 95% CI | Median fill/fair | Per-leg drag | Share >= 0.85 | EV lost / Staked |
|---|---:|---:|---|---:|---:|---:|---:|
| 1–9* | 2 (2) | 1.032x | n/a (<3w) | 0.974 | +0.27% | 100.0% | $0.19 / $3.55 |
| 10–19 | 14 (9) | 1.432x | [1.071, 1.957] | 0.699 | +2.49% | 28.6% | $3.97 / $15.42 |
| 20–34 | 20 (10) | 1.579x | [1.302, 2.891] | 0.634 | +1.39% | 15.0% | $13.55 / $32.04 |
| 35+ | 74 (26) | 1.764x | [1.429, 2.345] | 0.567 | +1.22% | 14.9% | $52.52 / $116.22 |

### By Timing, Leg Type, Side Mix, PROT Share & Sport Mix
| Dimension | Stratum | n (waves) | Median cut | 95% CI (wave) | Median fill/fair | Share >= 0.85 | EV lost / Staked |
|---|---|---:|---:|---|---:|---:|---:|
| **Timing** | Pregame | 100 (34) | 1.604x | [1.384, 1.956] | 0.623 | 19.0% | $58.15 / $149.93 |
| | **Live / in-game** | 10 (5) | **4.809x** | [1.632, 8.551] | **0.211** | 10.0% | $12.08 / $17.30 |
| **Prop share** | <0.25 (gameline)* | 2 (2) | 1.356x | n/a (<3w) | 0.805 | 50.0% | $0.36 / $1.99 |
| | 0.25–0.75 (mixed) | 35 (12) | 1.960x | [1.450, 4.098] | 0.510 | 11.4% | $24.99 / $49.08 |
| | >0.75 (prop-heavy) | 73 (30) | 1.615x | [1.373, 1.967] | 0.619 | 20.5% | $44.88 / $116.16 |
| **NO share** | <0.25 | 13 (6) | 1.648x | [1.432, 2.186] | 0.607 | 15.4% | $6.09 / $17.28 |
| | 0.25–0.75 | 42 (18) | 1.921x | [1.355, 2.843] | 0.521 | 14.3% | $25.02 / $55.39 |
| | >0.75 | 55 (21) | 1.594x | [1.359, 1.956] | 0.627 | 21.8% | $39.12 / $94.57 |
| **PROT YES** | **0 (no PROT)** | 71 (25) | **1.467x** | [1.259, 1.701] | **0.682** | **25.4%** | $40.34 / $115.62 |
| | **(0, 0.50]** | 23 (11) | **2.891x** | [2.237, 4.767] | **0.346** | **0.0%** | $20.44 / $29.92 |
| | >0.50 | 16 (5) | 1.654x | [1.384, 2.843] | 0.605 | 12.5% | $9.45 / $21.69 |
| **Sport mix** | **NBA-only (>=80%)** | 41 (15) | **1.372x** | [1.176, 1.615] | **0.729** | **31.7%** | $20.33 / $74.50 |
| | **Mixed-sport** | 65 (23) | **2.237x** | [1.748, 3.962] | **0.447** | **9.2%** | $48.76 / $88.70 |
| | NCAAB* / NHL* / NFL* | 1 / 2 / 1 | 0.963 / 1.463 / 2.242 | n/a | 1.038 / 0.685 / 0.446 | 100 / 0 / 0% | $1.14 / $4.04 |
| **Same-game** | 0* | 7 (2) | 1.259x | n/a (<3w) | 0.794 | 28.6% | $1.56 / $6.89 |
| | >0.30 | 103 (37) | 1.700x | [1.452, 2.212] | 0.588 | 17.5% | $68.67 / $160.35 |

---

## 3. Wave-Clustered Log-Linear Regressions (`log(cut)`, n = 110, 39 waves)

| Predictor | Univariate coef [95% CI] (R2) | 3-var model [95% CI] (R2=0.578) | Full 7-var model [95% CI] (R2=0.651) |
|---|---:|---:|---:|
| `log(n_legs)` | +0.636 [+0.169, +1.045] (0.165) | -0.012 [-0.345, +0.277] | -0.175 [-0.479, +0.256] |
| **`log(posted_mult)`** | **+0.314 [+0.217, +0.406] (0.530)** | **+0.311 [+0.207, +0.421]** | **+0.347 [+0.223, +0.445]** |
| **`is_live`** | +0.770 [-0.261, +1.399] (0.067) | **+0.656 [+0.023, +1.121]** | +0.397 [-0.023, +0.934] |
| `prop_share` | +0.027 [-1.628, +0.860] (0.000) | — | -0.924 [-1.550, +0.027] |
| **`no_share`** | +0.176 [-0.504, +0.770] (0.004) | — | **+0.883 [+0.243, +1.872]** |
| **`prot_share`** | +0.198 [-0.395, +1.461] (0.004) | — | **+0.648 [+0.014, +1.736]** |
| `sg_share` | +0.729 [+0.204, +2.245] (0.044) | — | +0.748 [-0.809, +1.392] |

- **Permutation null for `log(n_legs)` (2,000 draws):** Observed slope `+0.636` vs null median `+2.142` (95% null band `[+1.619, +2.633]`, outside null = `True`). Makers scale quotes with `posted_mult`, just sub-linearly — leaving a systematic `posted_mult^0.31` tax that explodes at high multiples.

---

## 4. Actionable Execution Rules for Bet Placer & Edge Scout

1. **Edge Scout (`LEADERBOARD.md` E2):** Mark **E2 (combo RFQ maker cut)** as **CONFIRMED OOS (execution tax, not a +EV edge)** with **high confidence** (n=110 fills, 39 waves, median cut **1.654x [1.429, 1.972]**, **-39.5% EV at ask**). Any combo model edge must exceed **+65% joint EV** at the median ticket just to break even after maker cut + fees.
2. **Bet Placer (execution boundary):**
   - **Hard-avoid live combos at `>=100x`:** 0/9 cleared 0.85; median cut is **4.25x** (300–1000x) and **8.12x** (>=1000x), destroying 76–86% of EV on execution alone.
   - **Hard-enforce `fill/fair >= 0.85` (or accept that `>=1000x` cannot clear it):** At `>=1000x` pregame, only **9.4% (3/32)** cleared 0.85 and median cut was **2.854x** (-65% EV). By contrast, pregame **`<25x`** cleared 0.85 **63.6% (7/11)** of the time (median cut **1.071x**, -6.6% EV).
   - **Prefer single-sport NBA-only, 0% PROT YES combos** when chasing tighter maker cuts (NBA-only: 1.372x cut, 31.7% >= 0.85 vs mixed-sport: 2.237x cut, 9.2% >= 0.85; 0% PROT: 1.467x vs partial PROT: 2.891x).
   - **Keep logging missing quote fields** (`chosen_quote.created_ts`, `no_contracts_fp`, `fills[].created_time`, `order.initial_count_fp`, plus skipped RFQ quotes) so pre-selection vs post-selection maker cut can be separated cleanly.
