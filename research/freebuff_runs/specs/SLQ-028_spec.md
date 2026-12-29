# Deployable Spec: SLQ-028 — Sub-25x Sequential RFQ Decomposition & Live Requote Gate

- **Status:** **DEPLOYABLE FIX** (execution architecture fix ONLY — **NOT a new betting edge**, `EDGE = False`, `DEPLOYABLE_FIX = True`)
- **Author:** Strategy Lab | **Date:** 2026-12-23
- **Source Study:** `research/freebuff_runs/slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.md` (and `.json`)
- **Target Consumers:** Bet Placer & Grok Bot
- **Confidence:** **High** on the H29 posted-multiple power-law cut surface (`R2 = 0.5297`, `n = 110`, `39` waves), the `>=0.85` requote pass-rate collapse (`66.7%` at `<25x` vs `7.1%–8.3%` at `>=300x`), and integer-`$1` rollover arithmetic; **Moderate** on multivariate `no_share`/`is_mixed`/`prot_share` surcharges and historical OOS decomposition magnitudes; **Low / Unknown** on the within-`<25x` `no_share` slope (0 low-`no_share` controls).

---

## 1. Strongest Counterargument & Mandatory Scope Guardrails (Read First)

1. **This is an execution-drag reduction fix, NOT a standalone betting edge.** Decomposing a negative-EV stream into `<25x` stages still loses money — it simply avoids paying Kalshi RFQ's catastrophic `1.71x–4.05x` haircut at `300x–1000x+` (and `1c`/contract fee dominance on sub-cent quotes). Never use this architecture to justify entering negative-EV tickets.
2. **Unidentified `no_share` tail risk inside `<25x`:** Across the full H29 cohort (`n = 110`, `39` waves), `no_share` carries a `+0.8832` log-point penalty (wave 95% CI `[+0.2555, +1.8411]`, `p = 0.0080`, i.e., `2.42x` cut in the 7-var surface; `+0.6499` CI `[+0.0418, +1.6328]`, `p = 0.0260` in the 5-var surface). Inside `<25x` (`n = 12`, `waves = 8`), all fills had `no_share >= 0.60` (median `0.985`, zero low-`no_share < 0.5` controls), so the within-`<25x` `no_share` surcharge is **unidentified** (not refuted) and MUST be guarded by live `fill/fair >= 0.85` requote gating.
3. **Multiplicity & proxy caveats:** Across the full 1,887-test family, `1,367/1,887` passed BH `q <= 0.05` (`825/1,050` paired comparisons, `min BH q = 0.00164`), while `Holm <= 0.05 = 0` because `B = 1,000` bootstrap resamples floor raw `p >= 0.0010` (`1887 * 0.001 = 1.887 > 0.05`). Historical Stream A/B asks use sportsbook NO prices plus injected Dec-2026 ask-gap draws rather than live Kalshi quote snapshots, and Arch-2 rollover stages use staggered same-date tickets rather than identical legs.

---

## 2. Verified Empirical Evidence

### A. H29 Empirical RFQ Cut Surface (`n = 110`, `waves = 39`, wave-clustered bootstrap `B = 1,000`)
- `H_M1` (`log_posted_mult`): `R2 = 0.5297`, slope `+0.3140` (95% CI `[+0.2158, +0.4080]`, `p = 0.0000`).
- Stratified by posted multiple (`cut = 1 / fill_fair_a`):
  - **`<25x`** (`n = 12`, `waves = 8`): median cut **`1.0854x`** `[1.0276, 1.1788]`, `fill/fair = 0.9215` `[0.8651, 0.9857]`, `>=0.85` pass rate **`66.7%`** `[40.0%, 100.0%]`.
  - **`25–100x`** (`n = 16`, `waves = 8`): median cut `1.4738x` `[1.2380, 1.5919]`, `fill/fair = 0.6785`, pass rate `25.0%`.
  - **`100–300x`** (`n = 18`, `waves = 14`): median cut `1.4244x` `[1.2256, 1.7141]`, `fill/fair = 0.7023`, pass rate `16.7%`.
  - **`300–1000x`** (`n = 28`, `waves = 19`): median cut `1.7064x` `[1.3977, 2.0012]`, `fill/fair = 0.5860`, pass rate `7.1%`.
  - **`>=1000x`** (`n = 36`, `waves = 19`): median cut **`4.0455x`** `[2.2422, 5.4948]`, `fill/fair = 0.2473`, pass rate **`8.3%`**.
- **Forward Dec-23 holdout (5 late NBA-only high-`prot_share` fills):** `D23_LOCK_A` (`4.8x`, cut `1.026x`), `D23_LOCK_B` (`22.9x`, cut `0.929x`), `D23_LAD_100` (`149.6x`, cut `1.024x`), `D23_LAD_250` (`417.5x`, cut `1.161x`), `D23_LAD_500` (`908.3x`, cut `1.652x`); `4/5` cleared `>=0.85`.

### B. Walk-Forward OOS Decomposition Shootout (F1 2024-25 & F2 2025-26, `n_days = 159+`, exact `$1` integer rounding & cent-rounded fees)
- **Crossover multiple `M_crit`:** Sequential `<25x` rollover (`Arch-2`, canonical `1.0854x` cut) and pure orderbook singles (`Arch-3`) strictly dominate direct RFQ (`Arch-1`) starting at **`M = 10x`** across all 6 `(fold, stream)` cells (F1/F2 x Streams A/B/C).
- **Headline paired diffs (Stream A, `Arch-2 - Arch-1 H_M1_emp`):**
  - `M = 100x`: F1 `+2672.66%` (date CI `[+2094.3, +3258.3]`, BH `q = 0.0016`); F2 `+2596.45%` (BH `q = 0.0016`).
  - `M = 1000x`: F1 `+9652.06%` (date CI `[+5577.0, +14042.9]`, BH `q = 0.0016`).
- **Pure singles (`Arch-3` at `+3.5c` ask-gap stress) vs Direct RFQ (`Arch-1`):**
  - Stream A `M = 100x`: F1 `+288.24%` (date CI `[+101.6, +470.2]`, BH `q = 0.0063`); F2 `+213.72%` (BH `q = 0.0234`).
  - Stream C `M = 1000x`: F2 `+120.65%` (date CI `[+78.6, +178.4]`, BH `q = 0.0016`).

---

## 3. Concrete Deployable Rules for Bet Placer

1. **Hard Direct-RFQ Multiple Cap (Default):** Do **NOT** submit direct single-shot RFQ combos with `posted_mult >= 100x` (and prefer decomposing any positive-EV multi-leg target `>= 25x` unless a live requote explicitly clears the floor below).
2. **Sub-25x Sequential Rollover Decomposition (`Arch-2`):** When constructing high-multiple exposure from a **verified positive-EV** leg pool, decompose into sequential `<25x` combo stages (or pure single-market orderbook legs `Arch-3` when single-leg ask-gap `<= 3.5c` and direct RFQ fails the gate).
3. **Mandatory Live Requote Floor (All-NO / Unidentified `no_share` Guard):**
   - Require live **`fill/fair >= 0.85`** (equivalent to all-in `cut <= 1.1765x`) before accepting ANY RFQ quote, with heightened strictness on `no_share >= 0.75` tickets where H29's multivariate surcharge is unidentified inside `<25x`.
   - Reject/walk away (do not accept degraded quotes) if the live quote falls below `0.85`; fall back to decomposed orderbook singles only if single-leg EV net of exact cent-rounded taker fee `ceil(0.07 * p * (1 - p) * 100) / 100` remains positive.
4. **Open Follow-Up:** Staging depth (2 vs 3 vs 4 stages), Stage-2/3 non-fill attrition (`0.667^k`), and partial principal-skim ratios are queued for verification in **`SLQ-039`**; joint composition with `FBQ-391` is running in `FBQ-404` (note `SLQ-032` refuted `FBQ-378`'s tail module).
