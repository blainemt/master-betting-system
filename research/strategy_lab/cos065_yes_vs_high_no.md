# CoS-065 Addendum — Lowered YES Alt Rungs vs High-Tail NO Rungs on Active Rotation Players

- **Spec:** `research/strategy_lab/cos065_yes_vs_high_no_spec.md`
- **Spec SHA-256:** `e13f7603f15f7c8afac233cbf4b13ee76613dfe5bf22157b37fd9265b4750ab6`
- **Formal Multiplicity Family:** `N_cells = 110` (32 Hist OOS F1+F2, 48 F3 Dec-2026 real-ask taker, 6 F3 matched-player swaps, 24 `shadow_quotes.db` maker cells; `SEED=20261223`, `B=2000` cluster bootstrap, BH FDR `q` & Holm `p_holm`)
- **Data Guardrails:** 0 live wiring; read-only DBs (`?mode=ro`); **NO `translated_main_fair` synthetic-ask ROI** on Hist OOS (`F1+F2`); full Dec-2026 F3 ET-joined (`2026-12-03..2026-12-22`, `15` dates, `89` games, `23,040` played legs, `290` `scalar`/`void_scalar` dropped, `11-28/11-29` excluded).

---

## 1. Executive Verdict & Strongest Counterargument First

**Verdict:**
- **Replace low/mid NO with `YES F_no_bust20` in `YES ask 0.80–0.90` -> `SHADOW_LEAD` (strongest real-Kalshi candidate; Confidence: Moderate).** Independently replicates Model Researcher `7cba1bb9f` to the exact leg and penny, replicates bust reduction across 522,618 multi-season Hist OOS legs, and delivers `+8.30%` (`[0.80,0.90]`, `n=114`, `q_bh=0.0024`) to `+9.44%` (`[0.80,0.90)`, `n=93`) real-ask ceil-fee taker ROI across 15 Dec-2026 dates.
- **`YES R4_OVERDISP_CUSHION` standalone -> `VETO_KEEP` (Confidence: Moderate-High).** Replicates bust reduction on Hist OOS (`-3.70pp`, `q=0.0012`), but is breakeven on real Kalshi taker asks (`-0.15%` ALL, `+1.81%` ROT20, CIs cross 0). Intersecting `F_no_bust20 & R4` shrinks volume without improving F3 ROI (`+6.16%` ALL, `+8.16%` ROT20).
- **Pushing NO rungs higher into the tail (`NO>=92c/94c/95c`, `z>=2.0/2.5`) -> `NO_EDGE` as taker (`VETO_KEEP` only with `NO R5_CORE` for bust-reduction; Confidence: High).** Cuts bust rate mechanically, but has **negative calibration lift (`-1.62pp` to `-2.29pp`)** on Hist OOS and **strictly negative real-ask taker ROI (`-1.85%` to `-2.58%`)** on Dec-2026 F3; even with `NO R5_CORE`, `NO>=92c` is only `+0.21%` (`[-1.50%, +1.83%]`).

### Strongest Counterargument (Why Not Live-Promote Yet)
1. **Narrow price window & rapid decay above 90c:** `YES F_no_bust20` works specifically in `ask 0.80–0.90` (`+8.30%` closed / `+9.44%` half-open). At `YES 0.85–0.93` (`n=172`), ceil ROI falls to `+2.33%` (`[-2.26%, +6.38%]`, `q=0.2837`); at `YES >= 0.90` (`n=190`), it disappears to `-0.03%` (`[-4.24%, +3.51%]`).
2. **Low volume & `TOO SHORT` sub-panels:** `YES 0.80–0.90 F_no_bust20` is only `6.4%` of the `0.80–0.90` YES tape (`114/1,782` legs, ~7.6 legs/slate; `54` legs across `9` days on `ROT20`, `TOO SHORT`).
3. **Matched-player swap CIs still cross zero on F3:** Paired `(date, gid, player, stat)` swaps on `ROT20` favor `YES F_no_bust20` (`+4.07pp` ROI, `n=84`) and `YES BOTH` (`+4.90pp`, `n=77`) over `BASE_NO_80_90`, while High-NO swaps hurt (`-0.66pp` / `-0.70pp`), but paired 95% CIs cross zero (`[-5.73%, +15.30%]`, 9 days `TOO SHORT`).
4. **Maker sim is `TOO SHORT` (9 nights) with 100% fill-hit ceiling:** `shadow_quotes.db` shows `100.0%` hit rate on `9–21` `YES F_no_bust20` fills (`+13.45%` to `+15.32%` ceil ROI) — an obvious small-sample ceiling relative to the `91.55%` Hist OOS / `95.61%` F3 hit rates.
5. **Holm-Bonferroni strictness:** Across all `N_cells=110`, `F2_F3__ALL__YES_80_90_F_NO_BUST20` clears BH FDR easily (`q_bh=0.0024`) but sits just above 0.05 on Holm (`p_holm=0.0660`).

---

## 2. Independent Replication Audit of Model Researcher `7cba1bb9f` (`YES F_no_bust20`)

| Panel / Band Definition | `n` | Games / Days | Hit Rate | Bust Rate (vs Band Base) | Mean Ask | Exact Taker ROI | Ceil Taker ROI (gid 95% CI / date 95% CI) |
|---|---:|---:|---:|---:|---:|---:|---|
| **Exact `7cba1bb9f` half-open `[0.80, 0.90)` (inc-DNP check, 0 binary DNPs)** | **93** | 52 / 15 | **95.70%** | **4.30% (-11.09pp)** | 86.38% | **+9.75%** | **+9.44%** (`[+4.67%, +13.28%]` / `[+4.21%, +13.10%]`) |
| Preregistered closed `[0.80, 0.90]` ALL (played, primary F3) | **114** | 57 / 15 | **95.61%** | **4.39% (-10.32pp)** | 87.24% | **+8.64%** | **+8.30%** (`[+3.71%, +11.95%]` / `[+3.44%, +11.57%]`) |
| Preregistered closed `[0.80, 0.90]` `ROT20` (`min>=20, prior_n>=10`) | **54** | 34 / 9 (`TOO SHORT`) | **96.30%** | **3.70% (-9.14pp)** | 87.39% | **+9.23%** | **+8.92%** (`[+2.69%, +13.54%]` / `[+3.94%, +12.83%]`) |

Exact replication confirmed to the leg (`n=93`) and penny (`+9.44%`).

---

## 3. Head-to-Head Shootout: Historical OOS (`F1+F2`, NO Synthetic-Ask ROI)

`fs_parlay_legs.parquet` NBA `2024-25` (`267,287`) + `2025-26` (`255,331`) = `522,618` legs across `863` games, `320` days (`100.0%` `pid` match).

| Arm (ALL Universe) | `n` | Hit Rate | Bust Rate | Bust Diff vs Base | Mean Fair | Cal Lift (Hit - Fair) | BH `q` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `BASE_NO_80_90` | 58,605 | 84.32% | 15.68% | — | 85.16% | **-0.84pp** | — |
| `BASE_NO_85_93` | 51,609 | 87.57% | 12.43% | — | 89.12% | **-1.55pp** | — |
| `YES_80_90_BASE` | 39,440 | 85.73% | 14.27% | — | 84.76% | **+0.97pp** | — |
| `YES_80_90_F_NO_BUST20` | 3,610 | **91.55%** | **8.45%** | **-5.82pp** | 86.22% | **+5.33pp** | **0.0012** |
| `YES_80_90_R4` | 9,282 | 89.43% | 10.57% | -3.70pp | 86.06% | **+3.37pp** | **0.0012** |
| `YES_80_90_BOTH` | 2,243 | **91.71%** | **8.29%** | **-5.98pp** | 86.42% | **+5.29pp** | **0.0012** |
| `YES_85_93_F_NO_BUST20` | 4,986 | 93.72% | 6.28% | -3.84pp | 89.71% | **+4.01pp** | **0.0012** |
| `NO_HIGH_92` | 93,158 | 94.90% | 5.10% | -10.58pp | 96.77% | **-1.86pp** | **0.0012** |
| `NO_HIGH_94` | 78,619 | 95.67% | 4.33% | -11.35pp | 97.46% | **-1.79pp** | **0.0012** |
| `NO_HIGH_95` | 70,224 | 96.07% | 3.93% | -11.75pp | 97.82% | **-1.74pp** | **0.0012** |
| `NO_HIGH_92_R5` | 38,025 | 95.23% | 4.77% | -10.91pp | 96.89% | **-1.66pp** | **0.0012** |
| `NO_Z20_R5` | 17,965 | 96.40% | 3.60% | -12.08pp | 98.10% | **-1.70pp** | **0.0012** |

*(ROT20 Hist OOS mirrors ALL closely: `YES_80_90_F_NO_BUST20` `-5.61pp`, `BOTH` `-5.79pp`, all High-NO arms negative calibration lift.)*

---

## 4. Head-to-Head Shootout: Dec-2026 Real-Kalshi Taker (`F3`, `2026-12-03..2026-12-22`, 15 days, 89 games)

| Arm (ALL Universe) | `n` | Games / Days | Hit / Bust | Mean Ask | Exact ROI | Ceil ROI (gid 95% CI) | BH `q` / Holm |
|---|---:|---:|---:|---:|---:|---|---|
| `BASE_NO_80_90` | 2,892 | 89 / 15 | 84.13% / 15.87% | 85.56% | -2.65% | **-3.05%** `[-4.65%, -1.42%]` | 1.000 / 1.000 |
| `BASE_NO_85_93` | 2,746 | 89 / 15 | 88.57% / 11.43% | 89.07% | -1.31% | **-1.67%** `[-2.98%, -0.36%]` | 1.000 / 1.000 |
| `YES_80_90_BASE` | 1,782 | 89 / 15 | 85.30% / 14.70% | 85.28% | -0.99% | -1.41% `[-3.54%, +0.61%]` | 1.000 / 1.000 |
| **`YES_80_90_F_NO_BUST20`** | **114** | **57 / 15** | **95.61% / 4.39%** | **87.24%** | **+8.64%** | **+8.30%** `[+3.71%, +11.95%]` | **0.0024** / 0.0660 |
| `YES_80_90_R4` | 733 | 89 / 15 | 87.31% / 12.69% | 86.29% | +0.23% | -0.15% `[-3.09%, +2.75%]` | 0.7296 / 1.000 |
| `YES_80_90_BOTH` | 82 | 45 / 15 | 93.90% / 6.10% | 87.41% | +6.49% | **+6.16%** `[-0.11%, +11.27%]` | **0.0606** / 1.000 |
| `YES_80_90_UNION` | 765 | 89 / 15 | 87.84% / 12.16% | 86.32% | +0.81% | +0.44% `[-2.55%, +3.22%]` | 0.5851 / 1.000 |
| `YES_85_93_F_NO_BUST20` | 172 | 76 / 15 | 93.02% / 6.98% | 89.90% | +2.75% | +2.33% `[-2.26%, +6.38%]` | 0.2837 / 1.000 |
| `YES_GE85_F_NO_BUST20` | 258 | 83 / 15 | 94.57% / 5.43% | 91.73% | +2.52% | +1.99% `[-1.26%, +5.08%]` | 0.2282 / 1.000 |
| `YES_GE90_F_NO_BUST20` | 190 | 73 / 15 | 94.21% / 5.79% | 93.24% | +0.57% | -0.03% `[-4.24%, +3.51%]` | 0.6961 / 1.000 |
| `NO_HIGH_92` | 1,989 | 89 / 15 | 94.22% / 5.78% | 94.99% | -1.16% | **-1.85%** `[-3.14%, -0.68%]` | 1.000 / 1.000 |
| `NO_HIGH_94` | 1,376 | 89 / 15 | 94.69% / 5.31% | 96.10% | -1.73% | **-2.48%** `[-3.78%, -1.19%]` | 1.000 / 1.000 |
| `NO_HIGH_95` | 1,090 | 89 / 15 | 95.14% / 4.86% | 96.65% | -1.80% | **-2.58%** `[-4.04%, -1.21%]` | 1.000 / 1.000 |
| `NO_Z20` | 1,245 | 89 / 15 | 93.09% / 6.91% | 92.59% | +0.04% | -0.57% `[-2.48%, +1.08%]` | 0.9064 / 1.000 |
| `NO_Z25` | 675 | 89 / 15 | 93.78% / 6.22% | 92.63% | +0.74% | +0.12% `[-2.52%, +2.61%]` | 0.6817 / 1.000 |
| `NO_HIGH_92_R5` | 587 | 55 / 9 (`TOO SHORT`) | 96.25% / 3.75% | 95.05% | +0.92% | +0.21% `[-1.50%, +1.83%]` | 0.6162 / 1.000 |
| `NO_HIGH_94_R5` | 411 | 55 / 9 (`TOO SHORT`) | 96.84% / 3.16% | 96.15% | +0.45% | -0.32% `[-1.94%, +1.19%]` | 0.8361 / 1.000 |
| `NO_Z20_R5` | 278 | 54 / 9 (`TOO SHORT`) | 92.45% / 7.55% | 93.86% | -1.91% | -2.56% `[-5.94%, +0.40%]` | 1.000 / 1.000 |

**ROT20 (`prior_min>=20 & prior_n>=10`, 9–10 days, `TOO SHORT`):** `BASE_NO_80_90` = `-2.35%` (`n=1,192`); `YES_80_90_F_NO_BUST20` = **`+8.92%`** (`n=54`, `[+2.69%, +13.54%]`, `q_bh=0.0084`); `YES_80_90_BOTH` = **`+8.16%`** (`n=46`, `[+0.89%, +13.50%]`, `q_bh=0.0409`); `NO_HIGH_92` = `-1.03%`; `NO_HIGH_94` = `-1.98%`; `NO_HIGH_92_R5` = `+0.31%`.

---

## 5. Matched-Player / Matched-Game Swap Test (`ROT20`, Same `(date, gid, player, stat)`)

| Swap vs `BASE_NO_80_90` | Hist F1+F2 `n` / `dBust` | F3 `n` (days) | F3 `dBust` | F3 NO -> Alt Ceil ROI | F3 `dROI` (gid 95% CI, `q_bh`) |
|---|---:|---:|---:|---:|---|
| `SWAP_YES_BASE` | 25,725 / -3.15pp | 765 (10d) | -3.01pp | -2.10% -> -0.05% | +2.05pp `[-1.86%, +6.05%]` (`q=0.278`) |
| `SWAP_YES_F_NO_BUST20` | 6,156 / **-9.49pp** | 84 (9d) | **-8.33pp** | -1.12% -> **+2.95%** | **+4.07pp** `[-5.73%, +15.30%]` (`q=0.405`) |
| `SWAP_YES_R4` | 13,381 / -7.55pp | 377 (10d) | -3.18pp | -1.18% -> -1.21% | -0.03pp `[-5.44%, +5.78%]` (`q=0.696`) |
| `SWAP_YES_BOTH` | 5,102 / **-9.98pp** | 77 (9d) | **-9.09pp** | -1.38% -> **+3.53%** | **+4.90pp** `[-6.45%, +18.31%]` (`q=0.394`) |
| `SWAP_NO_HIGH_92` | 26,459 / -8.70pp | 442 (10d) | -10.63pp | -0.56% -> -1.22% | **-0.66pp** `[-3.73%, +2.68%]` (`q=0.841`) |
| `SWAP_NO_HIGH_94` | 25,037 / -10.09pp | 379 (10d) | -10.82pp | -0.79% -> -1.49% | **-0.70pp** `[-3.71%, +2.67%]` (`q=0.836`) |

---

## 6. Exact-on-`N` Boundary Bust Diagnostic

| Panel & Band | ALL Busts (`n` / Exact-`N` / Off-by-1 / Deep `>=2`) | `pts` Exact-`N` (Deep) | `reb` Exact-`N` | `ast` Exact-`N` | `tpm` Exact-`N` |
|---|---|---|---|---|---|
| Hist `NO_80_90` | 9,189 / **35.7%** / 21.2% / **43.1%** | 20.5% (62.9%) | 43.4% | 50.3% | **59.9%** |
| F3 `NO_80_90` | 459 / **44.9%** / 20.3% / **34.6%** | 21.7% (62.5%) | 45.8% | 47.3% | **64.1%** |
| Hist `YES_80_90` | 5,628 / **56.7%** / 21.2% / 22.0% | 32.2% (42.9%) | 66.2% | 72.9% | **92.7%** |
| F3 `YES_80_90` | 262 / **62.6%** / 18.3% / 19.1% | 26.4% (55.6%) | 64.0% | 70.5% | **98.3%** |

**Takeaway:** Low-count discrete NO busts (`tpm`, `ast`, `reb`) land exact-on-`N` 43–64% of the time (confirming tonight's exact-on-`N` failure mode), while `pts` NO busts are mostly deep overs (`~63%` at `>=K+2`). Lowered YES rungs have an even higher exact-on-`N-1` share among busts, **but** far fewer deep busts and **+5.33pp positive calibration lift** under `F_no_bust20`, whereas NO rungs have negative calibration lift from right-skewed scoring/usage spikes.

---

## 7. `shadow_quotes.db` Fill-Conditional Maker Adverse-Selection Sim (9 nights, `TOO SHORT`)

| Horizon / Style / Arm | Fill Rate (`n_fill/n_post`) | `E[y|all]` -> `E[y|fill]` (`unf`) | Adv Gap | Naive Ceil | Fill-Cond Exact / Ceil (gid 95% CI, `q_bh`) |
|---|---:|---:|---:|---:|---|
| `T-60m | passive | YES_80_90_BASE` | 29.7% (203/684) | 86.1% -> 86.7% (85.9%) | +0.6pp | +1.71% | +2.70% / +1.78% `[-4.03%, +7.05%]` (`q=0.464`) |
| `T-60m | passive | YES_80_90_F_NO_BUST20` | 17.6% (9/51) | 98.0% -> 100.0% (97.6%) | +2.0pp | +12.76% | +15.85% / +14.80% `[+12.92%, +17.47%]` (`q=0.0012`, `n=9`) |
| `T-60m | penny+1c | YES_80_90_F_NO_BUST20` | 41.2% (21/51) | 98.0% -> 100.0% (96.7%) | +2.0pp | +12.16% | +14.50% / +13.45% `[+12.47%, +14.67%]` (`q=0.0012`, `n=21`) |
| `T-60m | penny+1c | YES_80_90_R4` | 47.5% (143/301) | 90.0% -> 90.9% (89.2%) | +0.9pp | +4.48% | +6.13% / +5.17% `[-0.93%, +10.52%]` (`q=0.106`) |
| `T-60m | penny+1c | NO_HIGH_92` | 28.9% (55/190) | 92.1% -> 90.9% (92.6%) | **-1.2pp** | -1.58% | -2.40% / **-3.33%** `[-11.56%, +4.63%]` (`q=0.906`) |
| `T-30m | passive | YES_80_90_F_NO_BUST20` | 25.0% (14/56) | 96.4% -> 100.0% (95.2%) | +3.6pp | +11.20% | +16.38% / +15.32% `[+13.89%, +17.16%]` (`q=0.0012`, `n=14`) |
| `T-30m | penny+1c | YES_80_90_F_NO_BUST20` | 30.4% (17/56) | 96.4% -> 100.0% (94.9%) | +3.6pp | +10.63% | +16.00% / +14.94% `[+13.21%, +16.73%]` (`q=0.0012`, `n=17`) |
| `T-30m | penny+1c | NO_HIGH_92` | 22.4% (50/223) | 92.8% -> 98.0% (91.3%) | +5.2pp | -0.85% | +5.52% / +4.52% `[+0.11%, +7.00%]` (`q=0.0527`) |

*(All `shadow_quotes.db` cells are 9 nights `TOO SHORT`; `YES F_no_bust20` shows zero adverse selection in this window, while `T-60m penny+1c NO_HIGH_92` suffers `-1.2pp` adversity and `-3.33%` ceil ROI.)*

---

## 8. Standalone Files Created (0 Live Wiring, No Git Commit)
- `research/strategy_lab/cos065_yes_vs_high_no_spec.md`
- `research/strategy_lab/cos065_yes_vs_high_no.py`
- `research/strategy_lab/cos065_yes_vs_high_no.json`
- `research/strategy_lab/cos065_yes_vs_high_no.md`
