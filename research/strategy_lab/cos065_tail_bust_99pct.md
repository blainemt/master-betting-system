# CoS-065 Track 3: Preregistered Tail-Bust Exclusion Rules & Empirical 99%+ Leg Filters (YES & NO)

- **Spec & Hash:** `research/strategy_lab/cos065_tail_bust_99pct_spec.md` | SHA-256: `416f2e52924840914a0e1b383d943d930f0a8aad312f921ff9bccbd278d6cdc5`
- **Exact Formal Cell Count (`N_cells`):** `120` (`107` valid p-values; **`36/120` BH `q <= 0.05` total**, **`3/120` BH ROI**, **`0/120` Holm `p <= 0.05`**)
- **Verdict:** **`NO_EDGE`** for standalone 99%+ / taker / maker ROI (**High confidence**); **`VETO_KEEP`** (defensive leg-veto only, 0 live wiring) for `NO R5_CORE` and `YES R4_OVERDISP_CUSHION` (**Moderate confidence**).
- **Guardrails:** 100% CoS-064 compliant — zero `translated_main_fair` synthetic-ask ROI claims; ET (`America/New_York`) `slate_date` joins across all 15 Dec-2026 dates (`2026-12-03..2026-12-22`, 89 games, `23,040` liquid settled legs, `290` scalar/void_scalar & DNP legs dropped); `shadow_quotes.db` (`?mode=ro`) empirical fill-conditional maker adverse-selection sim; exact & ceil Kalshi fees; game- & date-clustered 95% CIs (`B = 2,000`, `SEED = 20261223`); zero access to `master.db`/`pm.db`/`snapshots.db`; 0 live wiring.

---

## 1. Strongest Counterarguments First

1. **Zero Holm passes (`0/120`), and all 3 BH-passing ROI cells are tiny-`n` zero-bust bootstrap artifacts:**
   - `T2_F3|F99_NO_EXTREME_PTS_ROLE`: `n = 7` (`5g, 4d`, `7/7 = 100%`, Wilson 95% CI `[64.57%, 100.00%]`, ceil ROI `+1.89%`) — on 2-season Historical OOS (`2024-26`), this exact rule hit **`72.73%`** (`16/22`, 6 busts).
   - `T2_F3|F99_YES_MULTI_STAT_SAFE`: `n = 17` (`14g, 7d`, `17/17 = 100%`, Wilson 95% CI `[81.57%, 100.00%]`, ceil ROI `+2.91%`) — on Historical OOS (`n = 2,336`), it hit **`97.65%`** (`55` busts, `avg_fair = 97.50%`), leaving zero margin over Kalshi taker fees.
   - `T3|T-30m|passive_bid|NO|R5_CORE|ask>=0.85`: `n = 14` filled out of `184` posted (`7.6%` fill rate, `14/14 = 100%`, 9 nights — **`TOO SHORT`** `< 14` days) — while at `T-60m` the identical rule lost **`-6.32% [-30.35%, +9.89%]`** (`adverse_gap = -4.73pp` vs all) and at `T-30m penny_bid_plus_1c` (`n = 49`) it lost **`-1.83% [-9.00%, +5.50%]`**.
2. **80%–90% relative bust-rate reduction is NOT achievable on high-probability NBA legs:**
   - Max bust reduction on Historical OOS (`2024-26`, `fair >= 0.90`) is **`27.62%`** (`NO R5_COMPOSITE`, retaining only `18.77%`) and **`25.17%`** (`YES R4_OVERDISP_CUSHION`, retaining `67.39%`).
   - On Dec-2026 Real-Kalshi F3 (`ask >= 0.85` / `>= 0.90`), max bust reduction is **`14.53% / 14.24%`** (NO) and **`15.10% / 12.86%`** (YES), and **`24/24` Track 1B real-Kalshi taker ROI cells are NEGATIVE** (`-0.51%` to `-2.53%` ceil; `-0.04%` to `-1.98%` exact).
3. **Zero filters achieve an empirical 99%+ lower 95% CI on ANY panel:**
   - The only non-trivial `>= 99.0%` point-estimate filter on Historical OOS (`F99_NO_LOGIT_99`: `151/151 = 100.0%`, `avg_fair = 99.48%`, Wilson `[97.52%, 100.00%]`) has **`n = 0`** on Dec-2026 real Kalshi (Kalshi does not post liquid `>= 99.4%` role-player NO ladders).
   - On YES legs, `F99_YES_LOGIT_99` hit `98.32%` (`585/595`) on Hist OOS and collapsed to `81.82%` (`9/11`, ceil ROI `-7.22%`) on Dec-2026 F3.
4. **Adverse selection destroys passive NO maker orders:** At `T-60m` on `shadow_quotes.db` (9 nights, `TOO SHORT`), resting `passive_bid` on `NO ask >= 0.85` fills `10.8%` (`51/471`) with `E[y|filled] = 84.31%` vs `E[y|all] = 90.23%` (**`-5.92pp`** adverse selection vs all; **`-6.64pp`** vs unfilled), flipping naive `+0.36%` maker ROI to **`-6.38% [-18.45%, +3.97%]`** ceil (`-5.51%` exact).
5. **Data transparency note on `R3_OT_BLOWOUT` in F3:** On Dec-2026 F3, the pure `nba_box` expanding team net-rating spread proxy (`abs((pr - opr) + 2.5)`) sat `<= 3.5` for early-Dec games, causing `R3_OT_BLOWOUT` to exclude `100%` of F3 NO legs (`n_kept = 0`). On Historical OOS (real closing spreads `f_blowout`), `R3` retained `61%–65%` of legs and produced only `0.4%–1.9%` bust reduction (`+0.01pp..+0.08pp` cal lift) — confirming `R3` is negligible.

---

## 2. Panel Coverage

| Panel | Date Range | `n_days` | `n_games` | `n_legs` | Notes |
|---|---:|---:|---:|---:|---|
| **Historical Multi-Season OOS (`F1+F2`)** | `2024-10-22..2026-04-12` | 321 | 861 | 522,618 | `fs_parlay_legs.parquet` NBA (`2024-25`, `2025-26`); **hit/bust/cal ONLY (no synthetic ROI)** |
| **Dec-2026 Real-Kalshi (`F3`)** | `2026-12-03..2026-12-22` | **15** | **89** | **23,040** | `quote_time_log` + `results.jsonl` + ET `nba_box`; `290` scalar & DNP dropped; `spread <= 5c` |
| **Maker Sim (`shadow_quotes.db` RO)** | `2026-12-08..2026-12-21` | **9** (`TOO SHORT`) | 60–64 | 4,940–5,266 | `T-60m` (60g) & `T-30m` (64g); fill-conditional `fut_ask_min <= L` |

---

## 3. Track 1 — Tail-Bust Exclusion Rules (Key Results)

### 3A. Historical Multi-Season OOS (`2024-26`, `fair >= 0.90`, Hit/Bust/Calibration ONLY)

| Side | Rule | Kept / Base (Ret%) | Base Hit -> Filt Hit | Bust Red% | Fair Shift | Cal Lift (pp) |
|---|---|---:|---:|---:|---:|---:|
| NO | `R1_LOW_COUNT` | 101,672 / 106,622 (95.4%) | 94.17% -> 94.32% | 2.62% | +0.05pp | +0.105pp |
| NO | `R2_USAGE_ROLE` | 44,265 / 106,622 (41.5%) | 94.17% -> 94.48% | 5.39% | +0.13pp | +0.185pp |
| NO | `R4_OVERDISP_CUSHION` | 63,783 / 106,622 (59.8%) | 94.17% -> 95.43% | 21.66% | +1.27pp | **0.000pp** (mechanical) |
| NO | **`R5_CORE` (`R1|R2`)** | 43,027 / 106,622 (40.4%) | 94.17% -> 94.59% | 7.21% | +0.16pp | **+0.258pp** |
| NO | `R5_COMPOSITE` | 20,013 / 106,622 (18.8%) | 94.17% -> 95.78% | 27.62% | +1.34pp | +0.270pp |
| YES | `R1_LOW_COUNT` | 26,419 / 28,474 (92.8%) | 94.69% -> 94.99% | 5.76% | +0.09pp | +0.214pp |
| YES | `R2_USAGE_ROLE` | 15,767 / 28,474 (55.4%) | 94.69% -> 95.14% | 8.45% | +0.33pp | +0.114pp |
| YES | **`R4_OVERDISP_CUSHION`** | 19,190 / 28,474 (67.4%) | 94.69% -> 96.02% | **25.17%** | +0.44pp | **+0.898pp** |
| YES | `R5_COMPOSITE` | 8,667 / 28,474 (30.4%) | 94.69% -> 95.80% | 20.96% | +0.62pp | +0.492pp |

### 3B. Dec-2026 Real-Kalshi F3 (`2026-12-03..2026-12-22`, 15 dates, 89 games)

| Side / Band | Rule | `n` (Ret%) | Hit% (Base%) | Bust Red% | Cal Lift | Taker Exact | Taker Ceil (gid 95% CI) |
|---|---|---:|---:|---:|---:|---:|---:|
| NO `ask>=0.85` | **BASE** | 4,122 (100%) | 90.61% | — | — | -1.46% | -1.95% `[-2.99%, -0.91%]` |
| NO `ask>=0.85` | `R2_USAGE_ROLE` | 1,339 (32.5%) | 91.19% | 6.14% | +0.560pp | -0.85% | -1.35% `[-3.18%, +0.39%]` |
| NO `ask>=0.85` | `R4_OVERDISP` | 1,832 (44.4%) | 91.98% | 14.53% | +0.070pp | -1.28% | -1.85% `[-3.22%, -0.53%]` |
| NO `ask>=0.85` | **`R5_CORE`** | 1,219 (29.6%) | 91.55% | 10.00% | **+0.899pp** | -0.48% | -0.98% `[-2.92%, +0.87%]` |
| NO `ask>=0.90` | **BASE** | 2,624 (100%) | 92.80% | — | — | -1.59% | -2.22% `[-3.28%, -1.16%]` |
| NO `ask>=0.90` | **`R5_CORE`** | 775 (29.5%) | 93.81% | 14.01% | **+0.970pp** | -0.56% | -1.19% `[-3.18%, +0.57%]` |
| YES `ask>=0.85` | **BASE** | 1,712 (100%) | 89.89% | — | — | -0.73% | -1.14% `[-2.94%, +0.64%]` |
| YES `ask>=0.85` | **`R4_OVERDISP`** | 1,024 (59.8%) | 91.11% | 12.06% | **+0.552pp** | -0.08% | -0.53% `[-2.44%, +1.27%]` |
| YES `ask>=0.90` | **BASE** | 907 (100%) | 91.62% | — | — | -1.43% | -1.98% `[-4.04%, +0.00%]` |
| YES `ask>=0.90` | **`R4_OVERDISP`** | 630 (69.5%) | 92.70% | 12.86% | **+0.836pp** | -0.52% | -1.08% `[-3.32%, +1.10%]` |

---

## 4. Track 2 — Empirical 99%+ Leg Filters (YES & NO)

| Filter | Hist OOS `n` | Hist Hit% (Wilson 95% CI) | F3 `n` | F3 Hit% (Wilson 95% CI) | F3 Taker Exact / Ceil (gid 95% CI) |
|---|---:|---:|---:|---:|---:|
| `F99_NO_EXTREME_PTS_ROLE` | 22 | 72.73% `[51.85%, 86.85%]` | 7 | 100.0% `[64.57%, 100.0%]` | +2.74% / +1.89% `[+1.35%, +2.56%]` (tiny-n) |
| `F99_NO_MULTI_STAT_SAFE` | 16,890 | 97.00% `[96.74%, 97.25%]` | 148 | 97.30% `[93.26%, 98.94%]` | +0.21% / -0.60% `[-3.68%, +1.50%]` |
| `F99_NO_LOGIT_99` | 151 | 100.0% `[97.52%, 100.0%]` | **0** | N/A | N/A (not posted on Kalshi) |
| `F99_YES_STAR_FLOOR_PTS` | 4 | 100.0% `[51.01%, 100.0%]` | 11 | 90.91% `[62.26%, 98.38%]` | -3.69% / -4.31% `[-26.39%, +5.71%]` |
| `F99_YES_MULTI_STAT_SAFE` | 2,336 | 97.65% `[96.95%, 98.19%]` | 17 | 100.0% `[81.57%, 100.0%]` | +3.70% / +2.91% `[+2.29%, +3.70%]` (tiny-n) |
| `F99_YES_LOGIT_99` | 595 | 98.32% `[96.93%, 99.08%]` | 11 | 81.82% `[52.30%, 94.86%]` | -6.66% / -7.22% `[-53.44%, +15.03%]` |

---

## 5. Track 3 — `shadow_quotes.db` Maker Adverse-Selection Sim (9 nights, `TOO SHORT`)

| Horizon / Style / Side / Strat | Fill Rate (`n_fill/n_post`) | `E[y|all]` -> `E[y|fill]` (`E[y|unf]`) | Adv Gap (vs All / vs Unf) | Naive Ceil | Fill-Cond Exact / Ceil (gid 95% CI) |
|---|---:|---:|---:|---:|---:|
| `T-60m | passive_bid | NO | BASE` | 10.8% (51/471) | 90.23% -> 84.31% (90.95%) | **-5.92pp / -6.64pp** | +0.36% | -5.51% / -6.38% `[-18.45%, +3.97%]` |
| `T-60m | passive_bid | NO | R5_CORE` | 10.3% (14/136) | 90.44% -> 85.71% (90.98%) | **-4.73pp / -5.27pp** | +0.65% | -5.44% / -6.32% `[-30.35%, +9.89%]` |
| `T-60m | penny+1c | NO | BASE` | 27.6% (130/471) | 90.23% -> 86.92% (91.50%) | **-3.31pp / -4.57pp** | -0.08% | -3.53% / -4.42% `[-12.62%, +2.89%]` |
| `T-60m | passive_bid | YES | BASE` | 27.2% (174/639) | 89.36% -> 87.93% (89.89%) | **-1.43pp / -1.96pp** | +0.16% | -0.50% / -1.42% `[-7.50%, +5.20%]` |
| `T-60m | penny+1c | YES | R5_CORE` | 50.2% (115/229) | 90.39% -> 91.30% (89.47%) | +0.91pp / +1.83pp | +0.41% | +2.43% / +1.49% `[-4.34%, +7.65%]` |
| `T-30m | passive_bid | NO | BASE` | 7.2% (40/559) | 91.06% -> 95.00% (90.75%) | +3.94pp / +4.25pp | +1.26% | +5.95% / +4.97% `[-1.94%, +10.55%]` |
| `T-30m | passive_bid | NO | R5_CORE` | 7.6% (14/184) | 92.39% -> 100.0% (91.76%) | +7.61pp / +8.24pp | +2.68% | +9.38% / +8.36% `[+6.45%, +10.40%]` (n=14) |
| `T-30m | penny+1c | NO | R5_CORE` | 26.6% (49/184) | 92.39% -> 89.80% (93.33%) | **-2.60pp / -3.54pp** | +2.11% | -0.91% / -1.83% `[-9.00%, +5.50%]` |
| `T-30m | passive_bid | YES | BASE` | 21.2% (150/707) | 89.11% -> 87.33% (89.59%) | **-1.78pp / -2.25pp** | +0.03% | -0.88% / -1.78% `[-9.11%, +4.90%]` |

---

## 6. Files Created (Read-Only, 0 Live Wiring, No Git Commit)

- `research/strategy_lab/cos065_tail_bust_99pct_spec.md`
- `research/strategy_lab/cos065_tail_bust_99pct.py`
- `research/strategy_lab/cos065_tail_bust_99pct.json`
- `research/strategy_lab/cos065_tail_bust_99pct.md`
