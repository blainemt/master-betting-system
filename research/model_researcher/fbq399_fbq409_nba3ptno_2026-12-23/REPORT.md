# Independent F3 Validation of FBQ-399 & FBQ-409 + NBA 3PT NO Upper-Tail Calibration Audit

**Date:** 2026-12-23 (PT) | **Scope:** Paper-only, zero live wiring, all DBs read-only (`?mode=ro`), ET `America/New_York` `slate_date` joins, exact Kalshi taker ceil fee `ceil(7*ask*(1-ask))/100` (continuous alongside), `B=2000` game- & date-clustered 95% CIs, BH/Holm multiplicity.

---

## Executive Verdicts (Counterarguments First)

| Item | Verdict | Confidence | Incremental Value Beyond CoS-065 (`55d5eadee`)? | Key Counterargument / Bottleneck |
|---|---|---|---|---|
| **FBQ-399 (`YES_VA95`)** | **`KILL`** | **High** | **No** | Classic higher-ask price-shift illusion. On F3 real Kalshi (`n=1,229`), `YES_VA95` selects `95.41c` asks that hit `94.06%` (`-1.35pp` vs ask) and lose **`-2.47%`** taker ceil ROI with **both** game (`[-4.25%, -0.78%]`) and date (`[-4.05%, -0.77%]`) 95% CIs strictly negative. On NBA-only real-vig Venn-Abers (excluding `631,421` synthetic `translated_main_fair` rows), `p_low >= 0.95` selects `0` legs, and NBA YES `>=95c` baseline loses `-1.80%` ceil ROI. |
| **FBQ-409 (`YES_ALT_BOTH` vs `NO_ORIG`)** | **`OVERLAPS_COS065`** | **High** | **No** | **100.0% (`220/220`)** of `YES_ALT_BOTH` legs are already inside our live CoS-065 `55d5eadee` `ARM1_YES_F_NO_BUST20` (`n=278`, Jaccard `79.1%`), and `95.1%` (`117/123`) of `A2 ∩ A3` is inside `FBQ-409`. Overall `80–96c` ceil ROI (`+3.19%`) crosses zero on both game (`[-0.57%, +6.53%]`) and date (`[-2.15%, +6.67%]`) CIs (BH `q=0.110`, Holm `q=0.546`). Widening CoS-065's `80–92c` (`+5.27%` ROI, `n=140`) to `92–96c` (`n=80`) **loses `-0.24%` ceil ROI** (`gCI=[-5.53%, +3.82%]`). |
| **NBA `KXNBA3PT NO` Upper-Tail (`ORLNVUCEVIC9-3` / BP-54)** | **`VETO_KEEP` (paper fixes)** | **High** | N/A (bug + veto) | **Counterargument to naive dispersion thesis:** `v3_glm` is *already* heteroscedastic NB2 (`var = mu + exp(-1.351)*mu^0.725`), NOT pure Poisson; it is well-calibrated across 52k multi-season OOS player-games (`-0.18..+0.71pp`), and inflating NB2 excess variance `2x/3x` **worsens** F3 Brier (`+0.00031/+0.00080`, `p=0.013`). The real culprits are (1) **Winner's Curse** on `model_p >= ask` (`n=329`: `89.31%` model vs `85.11%` hit = `+4.21pp` overconfidence, `-3.16%` ceil ROI), (2) **lagging `projected_minutes` on role shifts** (Vucevic `17.85` proj vs `30.0` L3 min; F3 `min_shift >= +5` busts `17.86%`, `-9.64%` ROI) & **recent 3PT spikes** (`tpm_spike >= +0.8` busts `15.36%`, `-6.62%` ROI, both CIs `< 0`), and (3) a **pipeline bug** where `MODEL_CAP=0.95` set `cal_p=ask=0.86` on `ORLNVUCEVIC9-3` yet `is_lock=true` & `model_p >= ask` still passed it onto two ladder rungs. **No single veto turns `KXNBA3PT NO` positive** (`-2.81%` to `-4.27%` ROI across all kept subsets). |

---

## Part 1 — Independent F3 Validation & CoS-065 Overlap Audit (`FBQ-399` & `FBQ-409`)

### 1.1 Hygiene, Leakage & Provenance Check
- **`translated_main_fair` (`fair == ask`) exclusion:** Verified `631,421` synthetic rows in `fs_parlay_legs.parquet`. Both `FBQ-399` and `FBQ-409` excluded `translated_main_fair` from ROI claims and used ET `slate_date` joins on `quote_time_log` + `results.jsonl`.
- **Independent 15-night Dec-2026 F3 NBA Panel:** `22,433` played settled NBA prop legs across `15` ET dates (`2026-12-03` to `2026-12-22`, Nov 28–29 excluded), `89` games, `spread <= 0.05`, `minutes_to_tip >= 5.0`, `0` DNP leakage, `20,182` active-rotation legs (`prior_n >= 10, prior_min >= 20`).

### 1.2 `FBQ-399` (`YES_VA95`) Audit — Verdict: **`KILL`**
- **Why F1/F2 looked good:** `FBQ-399`'s Venn-Abers `p_low >= 0.95` shifted mean ask from `94.97c -> 97.02c` (F1) and `94.96c -> 97.33c` (F2). Lower bust rates at `97c` vs `95c` are mechanical price-shift, not edge (0/30 realized-ask tests and 0/30 taker ROI tests passed BH `<= 0.05`).
- **F3 Real Kalshi (all-sport `FBQ-399` artifact, `n=1,229`):** `mean ask = 95.41c`, `realized hit = 94.06%` (`-1.35pp` below ask), `bust = 5.94%`, **taker ceil ROI = `-2.47%`**, game CI `[-4.25%, -0.78%]`, date CI `[-4.05%, -0.77%]` — **strictly negative**.
- **Independent NBA-only F3 reproduction:** Training `LogisticRegression(logit(ask), side_yes)` + Venn-Abers on real-vig historical NBA legs (`n=147,883`, `631,421` `translated_main_fair` excluded) yields `0` legs with `p_low >= 0.95`. Unfiltered NBA YES `>=95c` baseline (`n=170`) hits `95.29%` vs `96.04%` ask = **`-1.80%` ceil ROI** (`gCI=[-5.09%, +1.29%]`).

### 1.3 `FBQ-409` (`YES_ALT_BOTH` vs `NO_ORIG`) Equal-Ask Bands & Overlap with CoS-065 (`55d5eadee`) — Verdict: **`OVERLAPS_COS065`**

**Exact Ticker-Level Overlap on 15-Night F3 NBA Panel:**
| Comparison | `n(A)` | `n(B)` | Intersection | Jaccard | % of A in B | % of B in A |
|---|---:|---:|---:|---:|---:|---:|
| `FBQ409 YES_ALT_BOTH` vs `CoS-065 Arm1 YES_F_NO_BUST20` | 220 | 278 | **220** | **79.1%** | **100.0%** | 79.1% |
| `FBQ409 YES_ALT_BOTH` vs `CoS-065 A2 (Flip YES + F_no_bust20)` | 220 | 142 | 123 | 51.5% | 55.9% | **86.6%** |
| `FBQ409 YES_ALT_BOTH` vs `CoS-065 A2 ∩ A3` | 220 | 123 | 117 | 51.8% | 53.2% | **95.1%** |
| `FBQ409 YES_ALT_BOTH` vs `CoS-065 A3 (Flip YES + SL_R4)` | 220 | 543 | 117 | 18.1% | 53.2% | 21.5% |

**Equal-Ask Band Breakdown (Exact Kalshi Taker Ceil Fee, `B=2000` Game & Date 95% CIs):**
| Arm / Slice | Band | `n` | Mean Ask | Hit | Bust | Taker Ceil ROI | Game 95% CI | Date 95% CI | Cont ROI |
|---|---|---:|---:|---:|---:|---:|---|---|---:|
| `BASE_YES` | `>=80c` | 2,413 | 87.52% | 87.19% | 12.81% | -1.69% | [-3.28%, -0.12%] | [-3.32%, +0.14%] | -1.22% |
| `CoS-065 C (Base NO 80–92c)` | `>=80c` | 2,976 | 86.74% | 85.55% | 14.45% | -2.67% | [-4.22%, -1.23%] | [-4.30%, -1.43%] | -2.27% |
| `FBQ409 NO_ORIG (80–94c)` | `>=80c` | 3,300 | 87.47% | 86.36% | 13.64% | -2.53% | [-3.90%, -1.14%] | [-4.09%, -1.41%] | -2.11% |
| `CoS-065 Arm1 YES_FNB20` | `>=80c` | 278 | 90.95% | 94.60% | 5.40% | +2.86% | [-0.42%, +5.76%] | [-1.43%, +6.00%] | +3.38% |
| `CoS-065 A2 (Flip YES + FNB20)` | `80–92c` | 142 | 88.51% | 92.96% | 7.04% | +3.81% | [-1.37%, +8.30%] | [-2.48%, +9.00%] | +4.19% |
| `CoS-065 A3 (Flip YES + SL_R4)` | `80–92c` | 543 | 87.77% | 90.61% | 9.39% | +1.98% | [-0.70%, +4.74%] | [-0.84%, +4.51%] | +2.37% |
| `FBQ409 YES_ALT_BOTH` | `80–85c` | 16 | 82.69% | 93.75% | 6.25% | +11.61% | [-4.76%, +19.62%] | [-7.17%, +19.57%] | +12.02% |
| `FBQ409 YES_ALT_BOTH` | `85–90c` | 59 | 87.36% | 96.61% | 3.39% | +9.34% | [+3.33%, +13.32%] | [+3.40%, +13.20%] | +9.63% |
| `FBQ409 YES_ALT_BOTH` | `90–95c` | 114 | 92.11% | 92.11% | 7.89% | **-1.08%** | [-7.78%, +4.49%] | [-10.92%, +4.89%] | -0.56% |
| `FBQ409 YES_ALT_BOTH` | `>=95c` | 31 | 95.29% | 100.00% | 0.00% | +3.85% | [+3.68%, +4.00%] | [+3.71%, +3.98%] | +4.60% |
| `FBQ409 YES_ALT_BOTH` | `>=80c (all)` | 220 | 90.60% | 94.55% | 5.45% | +3.19% | [-0.57%, +6.53%] | [-2.15%, +6.67%] | +3.68% |
| **`FBQ409` inside CoS-065 `80–92c`** | `80–92c` | 140 | 88.53% | 94.29% | 5.71% | **+5.27%** | [+0.14%, +9.39%] | [-0.27%, +9.92%] | +5.66% |
| **`FBQ409` incremental `92–96c`** | `92–96c` | 80 | 94.22% | 95.00% | 5.00% | **-0.24%** | [-5.53%, +3.82%] | [-6.82%, +4.78%] | +0.42% |

- **Paired `YES_ALT_BOTH` vs `NO_ORIG` (`n=220`):** `dBust = -8.64pp` (`gCI=[-14.03, -3.00]pp`), `dROI = +6.68pp` (`gCI=[+0.14, +12.75]pp`, `dCI=[+1.18, +12.98]pp`). Same structural effect already captured by CoS-065 `A3` (`n=543`, `dBust=-5.52pp`, `dROI=+5.33pp`, `gCI=[+0.75, +10.20]pp`) and `ARM1`.
- **Multiplicity (BH/Holm across 18 arm×band tests):** Overall `FBQ409_YES_ALT_BOTH|ge80` fails BH (`q_BH_game = 0.1102`, `q_Holm_game = 0.5457`, `q_BH_date = 0.1507`). Only sub-bands `85–90c` (`n=59`, `q_BH=0.018`) and `>=95c` (`n=31`, `0` busts, degenerate CI) clear BH.
- **`shadow_quotes.db` (`?mode=ro`) Fill-Conditional Maker Check (T-60 anchor):**
  - `FBQ409_NO_ORIG` (`n_matched=513`, `E[y|all]=89.47%`): Passive bid (`11.3%` fill, `n=58`) suffers **`-11.89pp` adverse selection** (`E[y|fill]=77.59%`, maker ceil ROI `-11.59%`); penny+1c (`26.5%` fill, `n=136`) suffers `-4.18pp` adverse selection (maker ceil ROI `-3.16%`).
  - `FBQ409_YES_ALT_BOTH` (`n_matched=103`, `E[y|all]=94.17%`): Passive bid (`n=10`, underpowered) gets `-4.17pp` adverse selection (`-0.33%` maker ceil ROI); penny+1c (`n=27`, `26.2%` fill) gets `+2.12pp` (`+6.95%` maker ceil ROI) — matching CoS-065 `ARM1` (`n_fill=33`, `+8.00%` maker ceil ROI) and `A2` (`n_fill=21`, `+7.47%`).

---

## Part 2 — Urgent Audit of NBA `KXNBA3PT NO` Upper-Tail Calibration (`ORLNVUCEVIC9-3` / BP-54)

### 2.1 BP-54 3PT NO Miss Trace (`data/real_kalshi_combos.jsonl` + `data/predictions/nba_2026-12-23.json`)

| Ticker (Tickets) | Ask | `model_p` | `cal_p` | `is_lock` | `v3_glm` `mu` / `sd` (`Var/mu`) | `proj_min` vs `L3 min` | 26-27 Prior `3PA` (`L3`) & `Var/mu` | Root Cause |
|---|---:|---:|---:|---|---|---:|---|---|
| `ORLNVUCEVIC9-3` (`D23_LAD_100`, `500`) | 0.86 | **0.9608** (+10.1pp) | **0.8600** (capped!) | **`true`** | `0.682 / 0.866` (`1.10`) | **17.9 vs 30.0 (+12.1m)** | `2.46` (`2.67`), `1.12` | **Stale `proj_min` role-shift lag** (jumped from 8–15m bench to 33, 31, 26m) + **`MODEL_CAP=0.95` bug**: `alt_ladder.py` set `cal_p=ask=0.86`, yet `is_lock=true` & `model_p >= ask` still passed it onto 2 ladder rungs. |
| `WASASARR20-3` (`D23_LOCK_A`) | 0.84 | 0.8732 (+3.3pp) | 0.8443 | `false` | `1.171 / 1.170` (`1.17`) | 26.3 | — | Mild positive gap inside `80–85c` band (band hits `77.89%`, `-6.93%` ROI). |
| `PORSCISSOKO91-3` (`D23_LOCK_B`) | 0.86 | 0.8723 (+1.2pp) | 0.8616 | `false` | `1.174 / 1.172` (`1.17`) | 25.2 vs 21.7 | `4.27` (`2.67`), **`1.81`** | High empirical overdispersion (`Var/mu=1.81` vs model `1.17`) & `20.0%` prior `>=3PM` rate on `4.27` 3PA/g. |
| `CHANREID0-5` (`D23_LAD_500`) | 0.92 | 0.9242 (+0.4pp) | 0.9205 | `false` | `2.006 / 1.608` (`1.29`) | 35.0 vs 38.7 | **`6.50` (`7.00`)**, `0.54` | High-volume shooter (`7.0` 3PA L3); normal tail variance in `90–95c` NO band (`-2.50%` ROI). |

### 2.2 Multi-Season NBA Box Score OOS Calibration (`2024-25 CV` & `2025-26 Holdout`)
- **Production `v3_glm` (`models/v2/nba/artifacts/v3/player_threes.pkl`) is NOT pure Poisson:** it uses a global heteroscedastic NB2 `var = mu + exp(-1.3510) * mu^0.7246` (`Var/mu = 1.29` at `mu=0.68`, `1.21` at `mu=2.0`).
- **2024-25 CV (`v3_glm`, `n=25,845` player-games, `N=1..5` 3PT NO):**
  - `80–85%`: `v3_p = 82.57%` vs `emp_hit = 81.86%` (`+0.71pp`); Poisson `83.34%` (`+1.48pp`).
  - `85–90%`: `v3_p = 87.60%` vs `emp_hit = 87.76%` (`-0.16pp`); Poisson `88.72%` (`+0.96pp`).
  - `90–95%`: `v3_p = 92.69%` vs `emp_hit = 92.09%` (`+0.60pp`); Poisson `94.35%` (`+2.26pp`).
  - `>=95%`: `v3_p = 98.41%` vs `emp_hit = 98.32%` (`+0.09pp`); Poisson `99.24%` (`+0.92pp`).
- **2025-26 Holdout (`v3_lightgbm_availability`, `n=26,224`):** All four upper-tail bins are within **`-0.77pp` to `+0.46pp`** of empirical hit rate (`>=95%`: `98.47%` vs `98.55%` hit).
- **Subtle dispersion gap:** In `2024-25`, mid-low volume players (`mu in [0.5, 1.5)`) showed empirical `Var/mu = 1.40–1.43` vs `v3_glm`'s `1.24–1.28`, but in `2025-26` (`1.26–1.28`) it matched `v3_glm` closely. Thus **global NB2 dispersion miscalibration is NOT the primary driver of BP-54's losses**.

### 2.3 15-Night Dec-2026 F3 Real-Kalshi `KXNBA3PT NO` Panel (`n=1,424`, 15 ET dates, 89 games)

**By Ask Band:**
| Ask Band | `n` | Mean `model_p` | Mean Ask | Hit | Bust | `model - hit` | `hit - ask` | Taker Ceil ROI | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| `80–85c` | 294 | 80.09% | 82.14% | 77.89% | **22.11%** | +2.20pp | -4.25pp | **-6.93%** | [-12.05%, -1.35%] | [-11.20%, -2.98%] |
| `85–90c` | 406 | 84.74% | 87.10% | 89.41% | 10.59% | -4.67pp | +2.31pp | +1.49% | [-1.94%, +4.59%] | [-3.74%, +5.50%] |
| `90–95c` | 438 | 88.88% | 91.97% | 90.64% | 9.36% | -1.76pp | -1.33pp | -2.50% | [-5.29%, +0.11%] | [-5.50%, +0.60%] |
| `>=95c` | 286 | 92.43% | 96.53% | 95.45% | 4.55% | -3.03pp | -1.08% | -2.13% | [-4.70%, +0.15%] | [-4.41%, -0.35%] |
| **All `>=80c`** | **1,424** | **86.60%** | **89.47%** | **88.62%** | **11.38%** | **-2.03pp** | **-0.84pp** | **-2.16%** | **[-4.22%, -0.37%]** | **[-4.55%, +0.10%]** |

**By `model_p - ask` Gap (Winner's Curse Audit):**
| Gap Slice | `n` | Mean `model_p` | Mean Ask | Hit | Bust | `model - hit` | Taker Ceil ROI | Game 95% CI | Date 95% CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| `gap < 0` | 1,095 | 85.78% | 90.29% | 89.68% | 10.32% | -3.90pp | -1.87% | [-4.01%, +0.23%] | [-3.50%, -0.19%] |
| **`model_p >= ask` (BP-54 gate)** | **329** | **89.31%** | **86.72%** | **85.11%** | **14.89%** | **+4.21pp** | **-3.16%** | [-7.46%, +1.22%] | [-10.37%, +2.99%] |
| `0 <= gap < +5pp` | 281 | 89.05% | 87.16% | 84.70% | 15.30% | +4.35pp | -4.09% | [-8.76%, +0.48%] | [-12.25%, +2.70%] |
| `gap >= +5pp` | 48 | 90.85% | 84.13% | 87.50% | 12.50% | +3.35pp | +2.49% | [-7.72%, +11.55%] | [-6.83%, +10.85%] |
| `gap >= +8pp` | 11 | 91.57% | 82.27% | 81.82% | 18.18% | **+9.75pp** | -2.28% | [-31.86%, +19.68%] | [-34.04%, +19.62%] |

**By 3PT Line & Player Archetype (Key Failure Modes):**
- **By Line:** `N=1` (`n=8`, `25.0%` bust, `-15.85%` ROI); `N=2` (`n=73`, `6.85%` bust, `+3.53%` ROI, `gCI=[-3.64%, +9.63%]`); `N=3` (`n=348`, `13.79%` bust, `-2.37%` ROI); `N=4+` (`n=995`, `10.75%` bust, `-2.39%` ROI, `gCI=[-4.68%, -0.24%]`).
- **Role / Minutes Shift (`prior_min_l3 - proj_min >= +5 min`, Vucevic pattern):** `n=56`, `hit = 82.14%` (`bust = 17.86%`, `-7.66pp` vs ask), **ceil ROI = `-9.64%`** (`gCI=[-20.87%, +0.38%]`).
- **Recent 3PT Spike (`tpm_l3 - tpm_l20 >= +0.8`):** `n=267`, `hit = 84.64%` (`bust = 15.36%`, `-4.87pp` vs ask), **ceil ROI = `-6.62%`** (both CIs strictly negative: `gCI=[-11.44%, -1.79%]`, `dCI=[-11.59%, -0.52%]`).
- **High 3PA Volume (`prior_tpa_l20 >= 4.0`):** `n=1,018`, `hit = 87.72%` (`bust = 12.28%`), **ceil ROI = `-2.76%`** (both CIs strictly negative: `gCI=[-5.17%, -0.36%]`, `dCI=[-5.56%, -0.35%]`).

### 2.4 Strictly OOS Paper-Only Candidate Fixes & Vetoes (F3 `KXNBA3PT NO`)

**Probability Recalibration (`dBrier` vs raw `model_p` on `n=1,424`; negative = better):**
| Candidate Fix | Brier (Raw = `0.09922`) | `dBrier` | Game 95% CI | Date 95% CI | `p_game` / `q_BH` | If used for `p >= ask` (`n`, Ceil ROI) |
|---|---:|---:|---|---|---|---:|
| `NB2_2x_excess` | 0.09953 | **+0.00031 (worse)** | [-0.00008, +0.00070] | [-0.00008, +0.00071] | 0.118 / 0.413 | `n=237`, `-3.52%` |
| `NB2_3x_excess` | 0.10001 | **+0.00080 (worse)** | [+0.00016, +0.00144] | [-0.00001, +0.00157] | 0.013 / 0.182 | `n=169`, `-2.03%` |
| `SHRINK_TO_MID_GAP5_OR_95` | 0.09917 | -0.00005 | [-0.00039, +0.00026] | [-0.00038, +0.00021] | 0.832 / 0.970 | `n=328`, `-3.23%` |
| `CAP_MID_PLUS_3PP` | 0.09895 | **-0.00027** | [-0.00063, +0.00005] | [-0.00054, -0.00003] | 0.099 / 0.413 | `n=329`, `-3.16%` |
| `KALSHI_MID_BENCHMARK` | **0.09744** | **-0.00178** | [-0.00343, +0.00006] | [-0.00346, -0.00018] | 0.061 / 0.413 | — |

**Vetoes on BP-54 `model_p >= ask` Pool (`n=329`, Base Bust = `14.89%`, Base Ceil ROI = `-3.16%`):**
- **None of the single-feature vetoes turn `KXNBA3PT NO` positive** (all kept subsets lose `-2.81%` to `-4.27%` ceil ROI; all BH `q >= 0.97`, Holm `1.00`):
  - `VETO_MIN_SHIFT_GE5`: drops `n=16` (`18.75%` bust, `-9.78%` ROI), kept `n=313` (`14.70%` bust, `-2.81%` ROI, `gCI=[-7.24%, +1.52%]`).
  - `VETO_GAP_GE8PP`: drops `n=11` (`18.18%` bust, `-2.28%` ROI), kept `n=318` (`14.78%` bust, `-3.19%` ROI).
  - `VETO_GAP_GE5PP`: drops `n=48` (`12.50%` bust, `+2.49%` ROI), kept `n=281` (`15.30%` bust, `-4.09%` ROI).

---

## Concrete Paper-Only Recommendations (Zero Live Wiring Applied)

1. **`FBQ-399` (`YES_VA95`):** **`KILL`** permanently. Do not wire or shadow-track.
2. **`FBQ-409` (`YES_ALT_BOTH`):** **`OVERLAPS_COS065`**. Do not spin up a duplicate shadow arm; our frozen CoS-065 shadow logger (`55d5eadee`) already covers `100.0%` of its legs via `ARM1_YES_F_NO_BUST20` and avoids its negative-ROI `92–96c` extension (`-0.24%`).
3. **NBA `KXNBA3PT NO`:**
   - **Bugfix candidate (highest priority, route to Bugs/Bet Placer for review):** Enforce `engine/alt_ladder.py`'s `MODEL_CAP = 0.95` consistently so legs with degenerate `model_p >= 0.95` (where `cal_p` falls back to `ask`, like `ORLNVUCEVIC9-3`) CANNOT be tagged `is_lock=true` or pass `model_p >= ask`.
   - **Veto / category stance:** Do NOT waste cycles tuning NB2 dispersion multipliers on `KXNBA3PT NO` (it degrades Brier and still loses `-2.0%..-3.5%` ROI). Instead, **hard-veto `KXNBA3PT NO` in `80–85c` (`-6.93%` ROI, `22.11%` bust) and on minutes-shift / 3PT-spike players (`-9.64%` / `-6.62%` ROI)** — or ban `KXNBA3PT NO >= 80c` altogether (`-2.16%` ROI overall, `-3.16%` on `model >= ask`) in favor of CoS-065 YES-side candidates.
