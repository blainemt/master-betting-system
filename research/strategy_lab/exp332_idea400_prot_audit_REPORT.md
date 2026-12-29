# Exp 332 — IDEA-2026-12-25-400 (+ V-400a, V-400b): Kalshi `*PROT` Series Structural Overpricing Audit & Mirror PROT NO Test

**Date:** 2026-12-25 (America/Los_Angeles)
**Owner:** `routine-2026-12-25-1812`
**Spec SHA-256:** `af320549692da7f652d636f39995a021ef0d530867c01b78f5b8273c245571ce`
**Mode:** Paper-only / read-only offline audit. Zero live orders, zero live wiring.
**Data Hygiene:** `row_type == "leg_grades"` strictly excluded from `data/real_kalshi_combos.jsonl`; all leg sides lower-cased; all settlements sourced strictly from Kalshi public finalized API / `forward_tracker/results.jsonl`.

---

## 1. Strongest Counterargument First

**Neither retail mid-skew nor an executable `Mirror PROT NO` taker edge exists on Kalshi `*PROT` series.**
1. **Verified Kalshi Contract Mechanics:** `STD` (`KXNBA*`) *already* settles pure DNP (0 minutes) to pre-tip fair price (`scalar`). `*PROT` adds **only 1H-only exit protection** (enters 1H, does not enter 2H/OT, misses threshold -> settles `scalar` at pre-tip fair price `p_0`). Across **60,000 finalized NBA `*PROT` markets (43 dates)**, incremental 1H-only protection triggers only **`1.173%`** of the time (`4.008%` DNP + `1.173%` 1H-only = `5.182%` total scalar void), worth **`1.02c`** in `0.80–0.95`.
2. **Spread Blowout, Not Mid Overpricing:** On exact same-player, same-game, same-threshold paired quotes (`n=245` historical `<=5m` NBA, `n=280` live NBA, `n=2,766` live NFL), `mid_PROT - mid_STD` is only **`+0.10c`** historically (`+0.83c` live NBA, `+0.44c` live NFL) — *below* the `1.02c` 1H-protection break-even (`A04 p = 0.4770`). Instead, makers widen `*PROT` spreads by **`+2.22c` to `+3.25c`** (`4.89c–5.09c` vs `1.64c–1.99c` on `STD`), pushing `ask_PROT - ask_STD` to `+1.72c–+1.93c` and `bid_PROT - bid_STD` to `-1.53c`.
3. **Wide Spreads Kill `Mirror PROT NO`:** Because `no_ask = 1 - yes_bid`, crossing `Mirror PROT NO` pays the full `~5.0c` spread plus `1c` taker fee on a `~13c` contract. Result: `B04` (`0.05–0.20`) = **`-6.15%`** (`CI_g [-28.54%, +16.83%]`, `p = 0.6000`), `B05` (`0.05–0.10`) = **`+9.88%`** (`CI_g [-31.24%, +47.89%]`, `CI_d [-0.46%, +99.00%]`, `p = 0.6470`), collapsing to **`+3.08%`** (`p = 0.8710`) ex-`MIA@BOS`, with only **4 ET dates (< 14 gate)**.
4. **Why `PROT YES 0.90–0.95` Still Collapsed Across All 4 Dates (`-7.22pp`, `-8.81%` ROI):** Dropping `MIA@BOS` does *not* erase the shortfall (`C01`: `-7.88%`, `BH q = 0.0144`; `4/4` dates negative LODO; worst LOGO `-6.11pp`, `BH q = 0.0409`). Wide `5c` spreads + ask-anchored `cal_prob` pushed `~0.875`-mid legs into the `0.90–0.95` ask band, compounded by builder adverse selection on `model_p > ask` legs and game-level correlation.

---

## 2. Part A — Empirical Void Rate & Paired `STD` vs `PROT` Basis

### 2.1 Settled `*PROT` Population (Kalshi Public Finalized API)
| Sport | Finalized Markets | Dates | `P(void_total)` | `P(void_1H_prot)` (Incremental) | `P(void_DNP)` (Shared w/ STD) | 1H Prot Value at `p_0=0.87` |
|---|---:|---:|---:|---:|---:|---:|
| **NBA (`KXNBA*PROT`)** | 60,000 | 43 | 5.182% | **1.173%** | 4.008% | **1.02c** |
| **NFL (`KXNFL*PROT`)** | 30,167 | 28 | 3.285% | **1.681%** | 1.604% | **1.41c** |
| **NHL (`KXNHL*PROT`)** | 0 | 0 | — | — | — | Series do not exist on Kalshi |

### 2.2 Exact Same-Contract Paired `PROT` vs `STD` Quotes (`0.80–0.95` & `0.90–0.95`)
| Panel / Band | `n` (g, d) | `ask_PROT - ask_STD` | `mid_PROT - mid_STD` | `bid_PROT - bid_STD` | `spr_STD` -> `spr_PROT` | 1H BE | Net Routing Edge (`STD` over `PROT`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA Live `0.80–0.95` | 46 (2g, 1d) | +1.93c | +0.83c | -0.28c | 1.63c -> 3.85c (+2.22c) | 1.02c | **+0.87c** `CI_g [+0.36c, +2.98c]` |
| NBA Live `0.90–0.95` | 20 (2g, 1d) | +2.00c | +1.00c | +0.00c | 1.60c -> 3.60c (+2.00c) | 1.07c | **+0.93c** `CI_g [+0.46c, +3.60c]` |
| NBA Hist `<=5m` `0.80–0.95` | 231 (15g, 2d) | +1.72c | +0.10c | -1.53c | 1.64c -> 4.89c (+3.25c) | 1.01c | **+0.62c** |
| NBA Hist `<=30m` `0.80–0.95` | 255 (15g, 2d) | +1.69c | +0.14c | -1.42c | 1.99c -> 5.09c (+3.10c) | 1.01c | **+0.58c** `CI_g [+0.42c, +0.73c]` |
| NFL Live `0.80–0.95` (V-400b) | 179 (13g, 4d) | +2.18c | +0.44c | -1.32c | 4.41c -> 7.91c (+3.50c) | 1.41c | **+0.57c** `CI_d [-0.29c, +0.68c]` |

---

## 3. Part B & Part C — Formal 18-Cell Results (`B = 2,000`, Game- & Date-Clustered, BH + Holm)

| Cell | `n` (g, d) | Estimate | Game 95% CI | Date 95% CI | `p_raw` | `BH q` | `Holm p` |
|---|---:|---:|---|---|---:|---:|---:|
| `A01_NBA_LIVE_ASK_BASIS_ALL` | 280 (2g, 1d) | +0.81c | [+0.37c, +5.53c] | [+0.81c, +0.81c] | 0.0005 | 0.0018 | 0.0090 |
| `A02_NBA_LIVE_ASK_BASIS_80_95` | 46 (2g, 1d) | +0.87c | [+0.36c, +2.98c] | [+0.87c, +0.87c] | 0.0005 | 0.0018 | 0.0090 |
| `A03_NBA_LIVE_ASK_BASIS_90_95` | 20 (2g, 1d) | +0.93c | [+0.46c, +3.60c] | [+0.93c, +0.93c] | 0.0005 | 0.0018 | 0.0090 |
| `A04_NBA_LIVE_MID_BASIS_80_95` | 46 (2g, 1d) | -0.20c | [+0.77c, +1.06c] | — | 0.4770 | 0.5724 | 1.0000 |
| `A05_NBA_HIST_ASK_BASIS_80_95` | 255 (15g, 2d) | +0.58c | [+0.42c, +0.73c] | [+0.58c, +0.59c] | 0.0005 | 0.0018 | 0.0090 |
| `A06_NFL_LIVE_ASK_BASIS_80_95` | 179 (13g, 4d) | +0.57c | [+0.25c, +0.86c] | [-0.29c, +0.68c] | 0.0020 | 0.0045 | 0.0240 |
| `B01_NBA_PROT_YES_80_95_TAKER` | 428 (28g, 4d) | **-7.01%** | [-11.66%, -2.07%] | [-9.53%, -4.51%] | 0.0010 | 0.0030 | 0.0130 |
| `B02_NBA_PROT_YES_90_95_TAKER` | 197 (28g, 4d) | **-8.81%** | [-14.63%, -3.13%] | [-18.24%, -7.12%] | 0.0020 | 0.0045 | 0.0240 |
| `B03_NBA_PROT_YES_83_95_TAKER` | 383 (28g, 4d) | **-7.04%** | [-11.41%, -2.39%] | [-9.62%, -4.84%] | 0.0030 | 0.0060 | 0.0300 |
| `B04_NBA_MIRROR_PROT_NO_05_20_TAKER` | 428 (28g, 4d) | **-6.15%** | [-28.54%, +16.83%] | [-14.60%, +8.47%] | 0.6000 | 0.6750 | 1.0000 |
| `B05_NBA_MIRROR_PROT_NO_05_10_TAKER` | 197 (28g, 4d) | +9.88% | [-31.24%, +47.89%] | [-0.46%, +99.00%] | 0.6470 | 0.6851 | 1.0000 |
| `B06_NBA_MIRROR_PROT_NO_05_20_MAKER` | 428 (28g, 4d) | +19.54% | [-10.71%, +49.20%] | [+5.59%, +38.14%] | 0.2130 | 0.2739 | 1.0000 |
| `B07_NBA_PROT_MINUS_STD_YES_90_95` | 197 (28g, 4d) | -5.94pp | [-11.78pp, +0.37pp] | [-14.75pp, -3.87pp] | 0.0670 | 0.1005 | 0.4690 |
| `B08_NFL_PROT_YES_80_95_TAKER` | 29 (5g, 3d) | -25.11% | [-45.39%, +10.29%] | [-39.76%, -17.49%] | 0.1020 | 0.1412 | 0.6120 |
| `C01_NBA_PROT_YES_90_95_NO_MIABOS` | 188 (27g, 4d) | **-7.88%** | [-13.81%, -2.18%] | [-10.39%, -5.66%] | 0.0080 | 0.0144 | 0.0720 |
| `C02_NBA_MIRROR_PROT_NO_05_10_NO_MIABOS` | 188 (27g, 4d) | +3.08% | [-37.12%, +40.24%] | [-11.07%, +21.55%] | 0.8710 | 0.8710 | 1.0000 |
| `C03_NBA_PROT_YES_90_95_WORST_LOGO` | 184 (27g, 4d) | -6.11pp | [-11.52pp, -0.66pp] | — | 0.0250 | 0.0409 | 0.2000 |
| `C04_NBA_PROT_YES_90_95_LODO` | 197 (28g, 4d) | -7.22pp | — | [-16.06pp, -5.64pp] | 0.0005 | 0.0018 | 0.0090 |

- **`PROT NO 0.80–0.95` (`p>=0.80` compliant arm):** `n = 0` placed legs in `real_kalshi_combos.jsonl`; live paired NBA book (`n=53`) shows `PROT NO` ask is `+0.91c` *worse* than `STD NO` (`0.884` vs `0.875`, spread `3.09c` vs `1.53c`), while `forward_tracker` `STD NO 0.80–0.95` (`n=5,181, 16d`) already yields `-3.16%` (`CI_d [-4.58%, -1.84%]`).
- **`forward_tracker` NBA `STD` Controls:** `STD YES 0.90–0.95` (`n=979, 17d`) = `90.70%` hit vs `0.920` ask (`-1.28pp`, `hit-mid -0.06pp`, taker ROI `-2.46%` `CI_d [-3.82%, -0.88%]`); `STD NO 0.90–0.95` (`n=2,108, 16d`) = `91.32%` hit vs `0.924` ask (`-1.08pp`, `hit-mid +0.12pp`, taker ROI `-2.23%`).

---

## 4. Verdict, Confidence & Multiplicity

- **Verdict:**
  - **Part B (`Mirror PROT NO 0.05–0.20` & `PROT NO 0.80–0.95`): KILLED — NO EXECUTABLE EDGE** (`0/8` Part B cells pass promotion gate; `n_dates = 4 < 14`; `B04` negative `-6.15%`; `B05` null `p = 0.6470` and collapses to `+3.08%` ex-`MIA@BOS`).
  - **Part A (`V-400a` STD-vs-PROT Execution Routing): COST-SAVING GUARDRAIL CONFIRMED (BELOW `>=1.0c` & `>=10d` STANDALONE GATE; REINFORCES CoS-085C `DENY` ON `*PROT` YES).** Net routing advantage of `STD YES` over `PROT YES` is `+0.58c–+0.93c` driven by `+2.2c–+3.2c` wider `*PROT` spreads, NOT mid overpricing.
  - **`V-400b` (Cross-Sport):** NFL exhibits the same wide-spread penalty (`+3.88c` wider spread, `+0.57c` net routing edge in `0.80–0.95`, `4d < 10d`; NFL `PROT YES` `-25.11%`, `n=29, 3d`); NHL has **0** `*PROT` series on Kalshi.
  - **DO NOT PROMOTE; 0 LIVE WIRING.**
- **Confidence:** **High** on `Mirror PROT NO` kill, `*PROT` wide-spread anatomy, and `*PROT YES` negative EV; **Moderate** on exact `+0.58c–+0.93c` routing basis across longer date horizons (`1–2` paired NBA dates).
- **Multiplicity:** `N_cells = 18` (`0/18` pass full standalone promotion gate; `B01/B02/B03` & `C01/C03/C04` confirm significant negative EV on `*PROT YES`; `A01/A02/A03/A05/A06` confirm positive game-clustered routing savings `<1.0c`, `<10d`) -> updated `m = 6,370 + 18 = 6,388`.
