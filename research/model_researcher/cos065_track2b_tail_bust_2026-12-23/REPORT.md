# CoS-065 Track 2B (MR-75) — Tail-Bust / Ceiling-Hazard Classifier & Empirical 99%+ Leg Filter (YES & NO)

**Author:** Model Researcher · **Date:** 2026-12-23 PT · **Status:** Research OOS benchmark complete (**0 live wiring**, all DBs `?mode=ro`, deterministic `SEED=20261223`, `B=2000` game- & date-clustered 95% CIs, BH & Holm multiplicity).

**Upstream integration status (as of 5:55 PM PT Dec 23):**
- **Integrated:** CoS-065 mandate (`b700f00bc`); NHL Specialist Track 1B (`a74e4360f`, `research/nhl_specialist/cos065_nhl_fattail_spec.md`).
- **Pending (not yet landed on disk; ready for v2 refresh once committed):** Track 1A (Results & Grading bust autopsy), Track 1B (NBA/NFL/NCAAB Specialist exclusion specs), Track 2A (Matchup Engineer tail-hazard parquets).

---

## 1. Executive Verdict & Counterarguments First

| Question / Component | Verdict | Confidence | Key Verified Evidence |
|---|---|---|---|
| **Can we build an empirical `99.0%–99.8%+` OOS leg filter on real Kalshi?** | **NO — KILL THE 99%+ MYTH** | **High** | Across **23,150** liquid settled Dec-2026 NBA prop legs (15 dates, 89 games), `M_tail_ens` & `B1_recal` produce **0 legs** at `p>=0.99`. At `NO p>=0.95` (`n=159`, mean ask `98.41c`, ceil-fee break-even `99.41%`), empirical hit rate is **`96.23%`** (Wilson 95% CI `[92.01%, 98.26%]`), exact ceil-fee taker ROI **`-3.20%`** (`[-6.33%, -0.65%]`). At `YES p>=0.95` (`n=127`, mean ask `96.26c`), hit rate is **`97.64%`** (`[93.28%, 99.19%]`), taker ROI `+0.39%` (`[-2.62%, +2.88%]`). |
| **Does `M_tail_ens` beat raw Kalshi mid (`B1`) / `B1_recal` on calibration?** | **BEATS `B1_recal` IN WF; LOSES TO RAW `B1` ON REAL KALSHI** | **High** | In WF (`530,266` OOS legs), `M_tail_ens` beats `B1_recal` on LogLoss in 4/4 fold-sides (`q_bh=0.0013`) and Brier in 3/4, **but loses on `consensus_main` in 3/4**. On Dec-2026 real Kalshi, raw Kalshi mid `B1` (`Brier=0.133937, ECE=0.0093–0.0101`) beats BOTH `B1_recal` (`0.135970` NO) and `M_tail_ens` (`0.135416` NO; `0.134058` YES). |
| **YES-side deterministic floor filter `F_no_bust20` (`prior_n>=10 & ever_busted_20==0`)** | **PROSPECTIVE CANDIDATE (DO NOT WIRE LIVE YET)** | **Moderate** | **Replicates across ALL 3 OOS panels** (F1 2024-25, F2 2025-26, Dec-2026 real Kalshi)! In Dec-2026 real Kalshi `YES ask 0.80–0.90` (`n=93`), bust drops `15.39% -> 4.30%` (`**-11.09pp**`, game-clustered 95% CI `[-15.11pp, -6.78pp]`, `p=0.0005`), exact ceil-fee taker ROI **`+9.44%`** (`[+4.22%, +13.39%]`). In `real_kalshi_combos.jsonl`, **`93.55%` (29/31)** of real-money YES busts had `ever_busted_20 == 1`. Caveat: small volume (`5.9%` of `0.80–0.90`, `11.5%` of `>=0.80`) and `+1.7c` higher mean ask explains ~1.7pp of the drop. |
| **NO-side deterministic ceiling filter `F_no_bust20`** | **KILL / DO NOT USE IN `0.80–0.95`** | **High** | Looks positive in Dec-2026 `0.80–0.90` (`n=108, -7.16pp, p=0.0040`, ROI `+3.51%`, CI `[-3.60%, +9.72%]`), **but FAILS in Multi-Season WF** (`F1 +0.74pp`, `F2 +2.90pp` in `0.80–0.90`; `+0.85pp / +0.77pp` in `0.90–0.95` across `96,326` legs). Classic small-sample Dec-2026 noise vs multi-season regression to the ceiling mean. |
| **NHL Track 1B (`a74e4360f`) `X1`, `X2`, `X3`, `X1 ∪ X2` on real Kalshi `KXNHLPTS NO`** | **HOLD FOR FORWARD GATE (DO NOT PROMOTE; KILL `X3`)** | **High** | On `1,435` settled `KXNHLPTS NO ask>=0.80` legs (14 dates, 99 games): `X1` (1+ pts NO) is toxic (`33.3% bust, -20.6% ROI`) but almost absent (`n=6, 0.4%`). `X2` (2+ pts NO, `pp_toi_prior5>=2.5`) cuts bust `-0.60pp` (`p=0.0965`, CI crosses 0) **and worsens kept ROI (`-1.07%` vs `-0.81%` unfiltered)** because Kalshi already discounts PP1 asks by `4.1c` (`85.12c` vs `89.26c`). `X3` (`pts_prior10>=0.9`) reverses completely (excluded legs had `+4.01%` ROI vs `-1.72%` kept). |

### Key Counterarguments & Failure Modes Caught
1. **The `97c–99c` Ceil-Fee Trap:** Kalshi's exact taker ceil fee `ceil(7 * ask * (1 - ask)) / 100` floors at **`$0.01`** even at `ask = 0.99`. Buying a `98.4c` ask requires a **`99.41%`** hit rate just to break even; buying `99c` requires **`100.00%`** (literally zero margin for error). Any filter that "achieves 97%–98% hit rate" simply by selecting `96c–99c` asks loses money (`-2% to -3.5%` taker ROI).
2. **Historical `translated_main_fair` Platt Distortion:** Fitting `B1_recal` on historical `fs_parlay_legs.parquet` (where 81% of rows are synthetic `translated_main_fair` with overconfident NO tails, Platt slope `b = 0.833`) **degrades** calibration when applied zero-refit to real Kalshi NO quotes (`Brier 0.133937 -> 0.135970`, `ECE 0.0101 -> 0.0377`). Any model evaluated solely against historical `B1_recal` without comparing to raw Kalshi mid `B1` can falsely claim an edge.
3. **DNP Survivorship Check:** In `quote_time_log` (`minutes_to_tip >= 5, spread <= 0.05`), all `23,150` matched settled legs had `dnp == 0` (already-ruled-out players had widened/pulled books before tip). Late scratches remain a structural YES-only tail hazard on Kalshi (where DNP settles NO = loss for YES).

---

## 2. Zero-Leakage Mutation Unit Tests

Unified strictly causal (`< game_date`) NBA player history (`84,998` player-games, `867` ESPN `pid`s, `2023-10-24..2026-12-22`, UTC->ET `America/New_York` date conversion on `nba_box`) was verified via strict future-outcome corruption tests:

| Test Scope | Cutoff Date | Legs Checked | Future Outcomes Corrupted | `max_abs_diff` | Status |
|---|---|---|---|---|---|
| Historical WF (`player_features.pkl`) | `2025-03-15` | `300` | All `date >= 2025-03-15` stats, mins, margins | **`0.0`** | **PASS** |
| Dec-2026 Real Kalshi (`nba_box` ET) | `2026-12-15` | `300` | All `date >= 2026-12-15` stats, mins, margins | **`0.0`** | **PASS** |

---

## 3. Stage 1 — Multi-Season Expanding Walk-Forward (NBA Props, `fs_parlay_legs.parquet`)

Strict expanding walk-forward (`F1: 2023-24 -> 2024-25`, `F2: 2023-25 -> 2025-26`), YES and NO trained and evaluated completely separately. **ZERO synthetic `translated_main_fair` ROI claims.**

### 3A. Overall Calibration vs `B1_recal` (`B=2000` Game-Clustered CIs, BH & Holm Multiplicity)

| Fold | Side | `n` | `B1` Brier | `B1_recal` Brier | `M_tail_ens` `dBrier` (95% gid CI) | `q_bh` / `q_holm` (Brier) | `M_tail_ens` `dLogLoss` (`q_bh`) | `fair>=0.80` `dBrier` (`n`) | `consensus_main` `dBrier` (`n`) |
|---|---|---|---|---|---|---|---|---|---|
| F1 2024-25 | NO | 160,736 | 0.146466 | 0.146459 | `-0.000180` (`[-0.000329, -0.000027]`) | `0.0176` / `0.1099` | `-0.000793` (`0.0013`) | `-0.000216` (85,599) | `-0.000270` (25,256) |
| F1 2024-25 | YES | 109,308 | 0.180306 | 0.180313 | `-0.000588` (`[-0.000862, -0.000303]`) | `0.0013` / `0.0120` | `-0.002252` (`0.0013`) | `-0.000783` (35,106) | `+0.000297` (25,256) |
| F2 2025-26 | NO | 154,590 | 0.146196 | 0.146163 | `-0.000134` (`[-0.000291, +0.000026]`) | `0.0606` / `0.3288` | `-0.000744` (`0.0013`) | `-0.000210` (81,985) | `+0.000114` (23,975) |
| F2 2025-26 | YES | 105,632 | 0.180155 | 0.180087 | `-0.000432` (`[-0.000699, -0.000162]`) | `0.0020` / `0.0150` | `-0.001855` (`0.0013`) | `-0.000750` (33,655) | `+0.000417` (23,975) |

### 3B. Multi-Season WF Structural Filter Check Within Equal `fair` Bands (YES vs NO Asymmetry)

| Band | Filter | F1 NO `dBust` (`n`) | F2 NO `dBust` (`n`) | F1 YES `dBust` (`n`) | F2 YES `dBust` (`n`) |
|---|---|---|---|---|---|
| `fair 0.80–0.90` | `F_no_bust20` | `+0.74pp` (1,372) ❌ | `+2.90pp` (1,075) ❌ | **`-5.31pp`** (1,813; `9.16%` vs `14.46%`) ✅ | **`-6.31pp`** (1,857; `7.65%` vs `13.96%`) ✅ |
| `fair 0.80–0.90` | `F_strict_tail` | `+2.27pp` (203) ❌ | `+0.65pp` (168) ❌ | **`-7.35pp`** (253; `7.11%` bust) ✅ | **`-8.80pp`** (194; `5.15%` bust) ✅ |
| `fair 0.90–0.95` | `F_no_bust20` | `+0.85pp` (2,925) ❌ | `+0.77pp` (2,581) ❌ | **`-3.30pp`** (2,462; `3.74%` vs `7.03%`) ✅ | **`-2.16pp`** (2,718; `4.56%` vs `6.72%`) ✅ |
| `fair 0.90–0.95` | `F_strict_tail` | `+2.00pp` (754) ❌ | `+1.37pp` (594) ❌ | **`-4.78pp`** (886; `2.26%` bust) ✅ | **`-3.35pp`** (832; `3.37%` bust) ✅ |
| `fair >= 0.95` | `F_strict_tail` | `-1.18pp` (10,938; `2.73%`) | `-1.00pp` (9,702; `2.93%`) | **`-1.72pp`** (2,378; **`1.35%` bust / `98.65%` hit**) | **`-1.59pp`** (1,969; **`1.37%` bust / `98.63%` hit**) |

---

## 4. Stage 2 — Full Multi-Date Dec-2026 Real-Kalshi Zero-Refit Benchmark

**Panel (Source B):** `quote_time_log` (456 snapshots) + `results.jsonl` + ET `nba_box` -> **23,150 settled liquid NBA prop legs** (`11,575 NO + 11,575 YES`, `spread <= 0.05`, `minutes_to_tip >= 5`, **15 dates** `2026-12-03..2026-12-22`, **89 games**). Zero refit (models trained strictly on `2023-24..2025-26`).

### 4A. Overall Calibration (`B1` vs `B1_recal` vs `M_tail_ens`)

| Side | `n` | `B1` (Raw Mid) Brier / ECE | `B1_recal` Brier / ECE | `M_tail_ens` Brier | `M_tail_ens` vs `B1_recal` `dBrier` (gid 95% CI, `q_bh`/`q_holm`) | `M_tail_ens` vs Raw `B1` `dBrier` |
|---|---|---|---|---|---|---|
| **NO** | 11,575 | **`0.133937` / `0.0101`** | `0.135970` / `0.0377` | `0.135416` | `-0.000554` (`[-0.000775, -0.000321]`, `0.0015 / 0.0060`) | **`+0.001479` (WORSE)** |
| **YES** | 11,575 | **`0.133937` / `0.0093`** | `0.134058` / `0.0140` | `0.134058` | `-0.000000` (`[-0.000233, +0.000241]`, `0.6923 / 1.0000`) | **`+0.000121` (WORSE)** |

### 4B. Empirical OOS Hit Rate, Bust Rate & Exact Kalshi Ceil-Fee Taker ROI by Tier (`M_tail_ens`)

| Side | Tier | `n` (games/dates) | Empirical Hit Rate (Wilson 95% CI) | Bust Rate | Mean Ask | Break-Even (Ceil Fee) | Exact Ceil-Fee Taker ROI (gid 95% CI) | Date-Cluster 95% CI | Cont-Fee ROI |
|---|---|---|---|---|---|---|---|---|---|
| **NO** | Baseline `ask>=0.80` | 5,210 (89/15) | `88.23%` | `11.77%` | `89.50c` | `90.58%` | `-2.63%` | — | — |
| **NO** | Baseline `ask>=0.90` | 2,634 (89/15) | `92.79%` | `7.21%` | `93.90c` | `94.90%` | `-2.23%` | — | — |
| **NO** | `M_ens >= 0.80` | 4,714 (89/15) | `89.08%` (`88.15%–89.93%`) | `10.92%` | `90.35c` | `91.39%` | `-2.54%` (`[-3.63%, -1.48%]`) | `[-3.76%, -1.57%]` | `-2.05%` |
| **NO** | `M_ens >= 0.90` | 1,452 (89/15) | `94.77%` (`93.50%–95.80%`) | `5.23%` | `95.81c` | `96.81%` | `-2.11%` (`[-3.42%, -0.84%]`) | `[-3.58%, -0.74%]` | `-1.37%` |
| **NO** | `M_ens >= 0.95` | 159 (69/15) | `96.23%` (`92.01%–98.26%`) | `3.77%` | `98.41c` | `99.41%` | `-3.20%` (`[-6.33%, -0.65%]`) | `[-6.11%, -0.27%]` | `-2.33%` |
| **NO** | `M_ens >= 0.98 / 0.99` | 0 | — | — | — | — | — | — | — |
| **YES** | Baseline `ask>=0.80` | 2,489 (89/15) | `87.18%` | `12.82%` | `87.51c` | `88.65%` | `-1.69%` | — | — |
| **YES** | Baseline `ask>=0.90` | 910 (89/15) | `91.65%` | `8.35%` | `92.46c` | `93.46%` | `-1.94%` | — | — |
| **YES** | `M_ens >= 0.80` | 2,365 (89/15) | `88.03%` (`86.66%–89.28%`) | `11.97%` | `87.81c` | `88.94%` | `-1.02%` (`[-2.55%, +0.55%]`) | `[-2.65%, +0.90%]` | `-0.57%` |
| **YES** | `M_ens >= 0.90` | 793 (89/15) | `92.43%` (`90.38%–94.08%`) | `7.57%` | `92.71c` | `93.71%` | `-1.36%` (`[-3.54%, +0.68%]`) | `[-2.62%, -0.05%]` | `-0.80%` |
| **YES** | `M_ens >= 0.95` | 127 (77/15) | `97.64%` (`93.28%–99.19%`) | `2.36%` | `96.26c` | `97.26%` | `+0.39%` (`[-2.62%, +2.88%]`) | `[-3.41%, +2.90%]` | `+1.17%` |
| **YES** | `M_ens >= 0.98` | 6 (6/6) | `83.33%` (`43.65%–96.99%`) | `16.67%` | `99.00c` | `100.00%` | `-16.67%` (`[-50.00%, 0.00%]`) | `[-50.00%, 0.00%]` | `-15.88%` |
| **YES** | `M_ens >= 0.99` | 0 | — | — | — | — | — | — | — |

### 4C. Equal-Ask Band Structural Exclusion Filters (Dec-2026 Real Kalshi)

| Side | Ask Band (base bust / ROI) | Filter | Kept `n` (share) | Kept Hit / Bust | Excl Bust | `dBust` vs Band (gid 95% CI, `p`) | Kept Ask | Exact Ceil-Fee Taker ROI (gid 95% CI) |
|---|---|---|---|---|---|---|---|---|
| **YES** | `0.80–0.90` (`15.39%` / `-1.53%`) | **`F_no_bust20`** | 93 (5.9%) | **`95.70%` / `4.30%`** | `16.08%` | **`-11.09pp`** (`[-15.11, -6.78]`, `p=0.0005`) | `86.38c` | **`+9.44%`** (`[+4.22%, +13.39%]`) |
| **YES** | `0.80–0.90` (`15.39%` / `-1.53%`) | `F_ex_lowcount_or_dnp` | 1,313 (83.2%) | `86.37%` / `13.63%` | `24.06%` | `-1.76pp` (`[-2.91, -0.73]`, `p=0.0005`) | `84.74c` | `+0.42%` (`[-1.86%, +2.66%]`) |
| **YES** | `0.90–0.95` (`9.25%` / `-2.01%`) | `F_no_bust20` | 135 (18.4%) | `92.59%` / `7.41%` | `9.67%` | `-1.84pp` (`[-6.10, +3.14]`, `p=0.2144`) | `91.99c` | `-0.43%` (`[-6.70%, +4.37%]`) |
| **YES** | `0.95–0.99` (`4.57%` / `-1.66%`) | **`F_strict_tail`** | 34 (19.4%) | **`100.00%` / `0.00%`** | `5.67%` | **`-4.57pp`** (`[-7.83, -1.80]`, `p=0.0010`) | `96.09c` | **`+3.00%`** (`[+2.62%, +3.35%]`) |
| **YES** | `>=0.80` (`12.82%` / `-1.69%`) | **`F_no_bust20`** | 285 (11.5%) | **`94.74%` / `5.26%`** | `13.79%` | **`-7.55pp`** (`[-10.10, -4.75]`, `p=0.0005`) | `90.98c` | **`+2.97%`** (`[-0.27%, +5.74%]`) |
| **NO** | `0.80–0.90` (`16.42%` / `-3.08%`) | `F_no_bust20` *(fails WF!)* | 108 (4.2%) | `90.74%` / `9.26%` | `16.73%` | `-7.16pp` (`[-12.19, -1.64]`, `p=0.0040`) | `86.56c` | `+3.51%` (`[-3.60%, +9.72%]`) |
| **NO** | `0.90–0.95` (`8.89%` / `-1.97%`) | `F_no_bust20` *(fails WF!)* | 217 (14.1%) | `94.01%` / `5.99%` | `9.37%` | `-2.90pp` (`[-5.50, -0.37]`, `p=0.0125`) | `92.34c` | `+0.72%` (`[-2.22%, +3.45%]`) |
| **NO** | `0.95–0.99` (`4.85%` / `-2.57%`) | `F_no_bust20` | 381 (34.9%) | `96.33%` / `3.67%` | `5.48%` | `-1.17pp` (`[-2.95, +0.69]`, `p=0.1089`) | `96.90c` | `-1.61%` (`[-3.92%, +0.30%]`) |

### 4D. Secondary Panel (`real_kalshi_combos.jsonl` Dec-2026 NBA) & `shadow_quotes.db` RO Maker Adverse-Selection Sim
- **`real_kalshi_combos.jsonl` (270 unique Dec-2026 NBA legs):**
  - `NO ask >= 0.80` (`n=59`): `4` busts (`6.78%`); `ask >= 0.90` (`n=46`): `2` busts (`4.35%`).
  - `YES ask >= 0.80` (`n=211`): `31` busts (`14.69%`); `ask >= 0.90` (`n=91`): `12` busts (`13.19%`). **`93.55%` (29/31) of real-money YES busts had `ever_busted_20 == 1`!**
- **`shadow_quotes.db` (`?mode=ro`, 9 nights, `T-60m` `n=4,938` / `T-30m` `n=5,070`, exact maker ceil fee):**
  - `NO M_ens >= 0.90` (`bid`): `T-60m` `69/116` filled (`59.5%`), filled hit `94.20%`, maker ROI `+0.14%` (`[-6.31%, +6.27%]`); `T-30m` `78/129` filled (`60.5%`), filled hit `94.87%`, maker ROI `+0.83%` (`[-4.60%, +5.09%]`).
  - `YES M_ens >= 0.90` (`bid+1c`): `T-60m` `214/298` filled (`71.8%`), maker ROI `+0.12%` (`[-4.40%, +4.21%]`); `T-30m` `186/297` filled, maker ROI `-1.04%` (`[-6.64%, +3.81%]`).
  - `YES M_ens >= 0.95` (`bid`): adverse selection `-2.06pp` (`T-60m`, filled hit `93.94%` vs uncond `96.00%`, maker ROI `-1.52%`) and `-2.81pp` (`T-30m`, maker ROI `-2.39%`).
  - `YES ask >= 0.90 + F_strict` (`bid+1c`): `T-60m` `18/29` filled (`62.1%`), **`100.0%` hit**, maker ROI `+6.45%` (`[+5.03%, +8.04%]`); `T-30m` `13/27` filled, **`100.0%` hit**, maker ROI `+5.95%` (`[+4.80%, +7.43%]`). *Note: tiny sample (`13–18` fills), requires prospective freeze.*

---

## 5. Stage 3 — NHL Track 1B (`a74e4360f`) Real-Kalshi OOS Check

Evaluated NHL Specialist's candidate rules (`X1`, `X2`, `X3`, `X1 ∪ X2`) on **full multi-date `quote_time_log` + `results.jsonl` (`KXNHLPTS NO`, `n=2,122` total, `n=1,435` at `ask >= 0.80`, 14 dates, 99 games)** with strictly causal `.shift(1)` `pp_toi_prior5` / `pts_prior10` from `nhl_games.pkl`:

| Rule (`KXNHLPTS NO ask >= 0.80`) | Kept `n` (share) | Excl `n` | Excl Bust / Ask / Ceil-Fee ROI | Kept Bust / Ask / Ceil-Fee ROI | `dBust` vs Unfilt (gid 95% CI, `p`) | H2 Kept vs Unfilt Bust |
|---|---|---|---|---|---|---|
| **Unfiltered `ask >= 0.80`** | 1,435 (100%) | 0 | — | `11.22%` / `88.38c` / `-0.81%` (`[-3.22%, +1.61%]`) | — | `9.90%` |
| **`X1` (1+ pts NO, `line==0.5`)** | 1,429 (99.6%) | 6 | `33.33%` / `82.33c` / **`-20.63%`** | `11.13%` / `88.40c` / `-0.73%` | `-0.09pp` (`[-0.30, +0.05]`, `p=0.1469`) | `9.94%` vs `9.90%` |
| **`X2` (2+ pts NO, `pp_toi_prior5>=2.5`)** | 1,130 (78.7%) | 305 | `13.44%` / `85.12c` / **`+0.21%`** | `10.62%` / `89.26c` / **`-1.07%`** | `-0.60pp` (`[-1.55, +0.28]`, `p=0.0965`) | `9.74%` vs `9.90%` |
| **`X3` (2+ pts NO, `pts_prior10>=0.9`)** | 1,198 (83.5%) | 237 | `10.55%` / `84.69c` / **`+4.01%`** | `11.35%` / `89.11c` / **`-1.72%`** | `+0.13pp` (`[-0.71, +0.90]`, `p=0.6442`) | `9.90%` vs `9.90%` |
| **`X1 ∪ X2`** | 1,124 (78.3%) | 311 | `13.83%` / `85.07c` / `-0.18%` | `10.50%` / `89.29c` / **`-0.98%`** | `-0.72pp` (`[-1.72, +0.17]`, `p=0.0625`) | `9.79%` vs `9.90%` |

- **Key NHL Real-Kalshi Catch:** On real Kalshi asks, `X2`'s excluded PP1 skaters are already priced **`4.1c` cheaper** (`85.12c` vs `89.26c`), so excluding `X2` actually **worsens** kept taker ROI (`-1.07%` vs `-0.81%`) and fails NHL Specialist's preregistered gates #2 (CI `< 0`) and #4 (ROI not worse). `X3` reverses outright (**KILL**). `X1` is clearly toxic (`33.3% bust, -20.6% ROI`) but nearly non-existent on real Kalshi `ask>=0.80` (`n=6`).
- **`X5` & Kaapo Kakko Nov 21 note:** Only `n=1` unique `KXNHLSPREAD NO 0.80–0.899` leg and `0` Nov 21 Kaapo Kakko instances appear in top-level `real_kalshi_combos.jsonl` (the 45 spread legs and 14 Kakko instances live inside the nested `data/real_bets/` `legs_file` JSONs documented in `cos065_nhl_fattail_spec.md`).

---

## 6. Recommended Next Actions (Zero Live Wiring)
1. **Do NOT wire any `99%+` tier or `M_tail_ens` live.** Raw Kalshi mid `B1` remains unbeaten on overall real-Kalshi calibration, and `97c–99c` asks are structurally negative-EV after Kalshi's `1c` ceil fee.
2. **Preregister a prospective forward freeze (Dec 24+ slates, `>=300` legs / `>=15` dates)** for **NBA YES `F_no_bust20` (`prior_n>=10 & ever_busted_20==0`)** and **`F_strict_tail`** in `ask 0.80–0.95` (and maker `bid+1c`), where both multi-season WF and Dec-2026 real Kalshi show consistent bust-rate reduction and positive real-ask ROI.
3. **Run Track 2B v2 refresh** once Track 1A (Results & Grading bust autopsy), Track 1B (NBA/NFL/NCAAB exclusions), and Track 2A (Matchup Engineer tail-hazard parquets) land on disk.
