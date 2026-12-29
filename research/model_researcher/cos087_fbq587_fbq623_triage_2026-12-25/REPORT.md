# CoS-087 Adversarial Triage: FBQ-587 & FBQ-623 (and FBQ-622) Same-Player SGP EDGE Claims

**Date:** 2026-12-25 (PT)  
**Scope:** Strict `CoS-064` + Real-Kalshi RFQ adversarial audit of `FBQ-587` (10k-sim correlated SGP) and `FBQ-623` (exact discrete decomposition PMF `PTS = 3*3PM + non3_PTS` + copula), plus child audit `FBQ-622`.  
**Verification script:** `research/model_researcher/cos087_fbq587_fbq623_triage_2026-12-25/audit_fbq587_fbq623.py`  
**Verified artifact:** `research/model_researcher/cos087_fbq587_fbq623_triage_2026-12-25/results.json`

---

## Executive Verdicts (Counterarguments First)

| Study | Original Claim | CoS-087 Verdict | Live Wiring | Confidence |
|---|---|---|---|---|
| **FBQ-587** | `EDGE=True, DEPLOYABLE_FIX=True` (+17.87% F3 ROI) | **`KILL`** (downgraded to `NO EDGE`) | **0 (BLOCKED)** | **HIGH** |
| **FBQ-623** | `EDGE=True, DEPLOYABLE_FIX=True` (+17.87% F3 ROI) | **`KILL` as EDGE/DEPLOYABLE_FIX** (`NO EDGE`; **`SHADOW_RFQ_PROBE_ONLY`** if team ever tests live 2-leg SGP RFQ quotes) | **0 (BLOCKED)** | **HIGH** |
| **FBQ-622** | `EDGE=True, DEPLOYABLE_FIX=False` (+31.78% F3 ROI) | **`KILL`** (downgraded to `NO EDGE`; invalid 43rd-root RFQ smear) | **0 (BLOCKED)** | **HIGH** |

**Bottom line (HIGH confidence):** Neither `FBQ-587` nor `FBQ-623` demonstrates a real, executable Kalshi SGP edge. Both studies' headline `+17.8675%` post-fee F3 ROI is **identical to 16 decimal places** (`0.17867504909884216`) because both blindly bet **all `n=938`** `same_pts_tpm_oo` YY pairs at a **fictional synthetic combo ask** (`askA * askB * 1.0854`) calibrated from *unrelated cross-game combos* (`SLQ-028`), while **zero (`0`) actual 2-leg same-player `PTS + 3PM` Kalshi RFQ quotes exist anywhere in the repo**. Simultaneously, both studies labeled the **independent product `pA * pB`** as `B1_market_close` / `KALSHI_MID` on a deterministically correlated pair (`PTS = 3*3PM + non3_PTS`), creating a mathematical tautology.

---

## Trap Check 1 — Real Kalshi SGP RFQ Pricing vs Synthetic `1.0854` Multiplier (FATAL)

**Confidence: HIGH**

1. **Zero real 2-leg same-player `PTS + 3PM` RFQ quotes exist on disk:**
   - Audited all `1,819` rows of `data/real_kalshi_combos.jsonl` (`233` pregame priced combos with both `prod_ask` and `combo_price`):
     - `exact_2leg_pregame_count = 1` (`combo_price=0.7290`, `prod_ask=0.7298`, `raw_cut=0.9989`, `n_pts_tpm_pairs=0`, `n_any_same_player_pairs=0`).
     - **`exact_2leg_same_player_pts_tpm_count = 0`.**
   - The `41` pregame combos that contain a same-player `PTS + 3PM` pair somewhere inside them have **`median_n_legs = 45.0`** (`min_n_legs = 18`) and **`median_raw_cut = 1.8747`** (vs `1.5726` for combos without a `PTS + 3PM` pair, `median_n_legs = 33.0`).
   - **Why `FBQ-622`'s RFQ defense is invalid:** `FBQ-622` took 43-leg parlays (`median n_legs = 43.5`, `raw_cut = 2.044`), took the ~43rd root (`raw_cut^(1/n_legs) = 1.0166`), squared it (`1.0335`), and declared `1.0854` conservative. Taking the 43rd root smears a single correlated pair's SGP tax across ~41 unrelated legs and cannot bound what Kalshi's RFQ engine charges on an isolated 2-leg same-player SGP.
   - Note that `FBQ-624` itself explicitly confirmed `0` 2-leg same-player containment rows in `real_kalshi_combos.jsonl` and returned `NO EDGE`.

2. **Why `1.0854 * askA * askB` manufactures fake ROI out of thin air:**
   - Because `PTS = 3*3PM + non3_PTS`, `P(PTS >= m AND 3PM >= k)` is naturally **`1.41x-1.44x`** larger than `pA * pB`:
     - F1 (`n=4,021`, 434 games, 160 dates): `hit=0.3462`, `indep=0.2429`, **`actual/indep = 1.425x`**
     - F2 (`n=3,879`, 427 games, 159 dates): `hit=0.3491`, `indep=0.2429`, **`actual/indep = 1.437x`**
     - F3 (`n=938`, 104 games, 16 dates): `hit=0.2740`, `indep=0.1936`, **`actual/indep = 1.415x`**
   - Pricing a `1.42x`-correlated SGP at `1.0854 * askA * askB` assumes Kalshi's RFQ market maker ignores that 3-pointers count for 3 points and sells a ~$0.275 fair contract for ~$0.211.

3. **Exact RFQ Multiplier Sensitivity & Break-Even Cut (F3 Dec-2026, `B=2000` ET-date clustered bootstrap, exact ceil taker fee `ceil(7*ask*(1-ask))/100`):**

| Panel (F3 Dec-2026) | `n` (players / games / dates) | Actual `hit / mid` | Model `p / mid` | **Break-Even `M`** | ROI @ `1.0854` (fake) | ROI @ `1.1522` | ROI @ `1.3500` | ROI @ **Zero-Vig Fair `M`** | ROI @ **Fair + 5% Vig** |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `same_pts_tpm_oo_ALL` | 1,172 (241 / 104 / 16) | 1.4038x | 1.4365x | **1.2755x** | +16.57% `[+6.96%, +26.30%]` | +10.18% `[+1.07%, +19.39%]` | -5.24% `[-13.09%, +2.74%]` | **-10.60%** `[-18.01%, -3.07%]` (`EV>0` n=350: **-19.99%**) | **-14.58%** `[-21.65%, -7.43%]` (`EV>0` n=244: **-20.50%**) |
| `same_pts_tpm_oo_HIGH3PA` | 510 (119 / 104 / 16) | 1.4943x | 1.4766x | **1.3716x** | +24.93% `[+10.03%, +38.93%]` | +18.06% `[+3.98%, +31.26%]` | +1.51% `[-10.58%, +12.87%]` | **-6.66%** `[-17.77%, +3.76%]` (`EV>0` n=186: **-11.03%**) | **-10.83%** `[-21.41%, -0.90%]` (`EV>0` n=123: **-23.30%**) |
| `same_pts_tpm_uu_ALL` | 1,171 (241 / 104 / 16) | 1.2253x | 1.3880x | **1.1379x** | +4.63% `[-1.15%, +11.31%]` | -1.19% `[-6.66%, +5.11%]` | -14.88% `[-19.60%, -9.43%]` | **-17.01%** `[-21.61%, -11.68%]` (`EV>0` n=516: **-12.26%**) | **-20.51%** `[-24.91%, -15.35%]` (`EV>0` n=379: **-14.78%**) |

**Takeaway:** Once Kalshi's RFQ pricer prices even **zero-vig fair correlation** (`~1.44x-1.48x`), post-fee taker ROI collapses to **`-6.7%` to `-17.0%`** across all rows and **`-11.0%` to `-20.0%`** on model-selected `EV > 0` rows.

---

## Trap Check 2 — Tautological Baseline (`p_B1 = pA * pB`) & Zero Edge Over Correlated SGP Baseline (FATAL)

**Confidence: HIGH**

1. **Both `FBQ-587` (lines 598, 827) and `FBQ-623` (line 406) define `p_B1 = pA * pB`** — the independent product of single-leg marginals — and label it `B1_market_close` / `KALSHI_MID`. Beating `pA * pB` on `PTS >= m AND 3PM >= k` is a mathematical tautology.
2. **`FBQ-623` fails on 7 of 8 pair families even against independent `pA * pB`:**
   - On `same_pts_reb_oo` YY, `FBQ-623` is **worse** than `pA * pB` on every fold: F1 `+0.00342`, F2 `+0.00385`, F3 `+0.00172`.
   - On `same_pts_ast_oo` YY, `FBQ-623` is **worse** than `pA * pB` on every fold: F1 `+0.00246`, F2 `+0.00164`, F3 `+0.00064`.
   - On `tm_pts_oo`, `tm_reb_oo`, `tm_ast_oo`, `tm_tpm_oo`, `opp_pts_oo`, `dBrier` is `0.0000` to `+0.0009` (zero economic gain).
   - **ONLY `same_pts_tpm_oo`** passes — solely because `3*3PM <= PTS` makes `pA * pB` trivially wrong.
3. **Against a trivial 1-parameter out-of-sample correlated baseline (`p_corr = clip(M_train * pA * pB)`):**
   - **F2 (`n=3,879`, using F1-only `M_f1 = 1.4252`):** `dBrier = -0.000027`, ET-date 95% CI `[-0.00135, +0.00134]`; `dLL = -0.000005`, CI `[-0.00290, +0.00301]`. **ZERO edge.**
   - **F3 (`n=938`, using F1+F2 `M_f12 = 1.4310`):** `dBrier = -0.00192`, ET-date 95% CI `[-0.00696, +0.00291]`, gid CI `[-0.00633, +0.00195]`; `dLL = -0.01867`, ET-date CI `[-0.05412, +0.00787]`. **NOT statistically significant.**
4. **`FBQ-623` vs `FBQ-587`:**
   - `FBQ-623` crushes `FBQ-587`'s broken `SIM_RAW` (`dBrier = -0.0330` F1, `-0.0344` F2, `-0.0151` F3) because `FBQ-587`'s raw 10k-sim is badly miscalibrated (`0.2568` Brier vs `0.2237` on F1).
   - Against `FBQ-587`'s `SIMRESID` (a simple logistic residual on `pA * pB`), `FBQ-623` shows **NO significant improvement on `same_pts_tpm_oo` YY**: F1 `dBrier = -0.00079` (CI `[-0.00216, +0.00060]`, `p=0.138`), F2 `+0.00001` (CI `[-0.00144, +0.00149]`, `p=0.514`), F3 `-0.00091` (CI `[-0.00467, +0.00248]`, `p=0.319`).
   - `FBQ-623` *does* beat `FBQ-587 SIMRESID` on **`NN` (under+under)** (`F1 -0.00309`, `F2 -0.00203`, `F3 -0.00588`, all `p<0.01`), but `FBQ-623` itself found `NO EDGE` on `NN` F3 ROI.
5. **Single-leg calibration:** `FBQ-623` provides **zero** single-leg improvement (`max |tail - mkt| = 6.6e-10`; marginals are bisection-matched directly to closing market tails).

---

## Trap Check 3 — `CoS-064` Hygiene & Guardrails Audit

**Confidence: HIGH**

- **Guardrail 1 (`translated_main_fair`):** PASS — both `FBQ-587` and `FBQ-623` excluded all `631,421` banned `translated_main_fair` rows (`0` used; `consensus_main` `fair==ask` rate `0.000000`).
- **Guardrail 2 (UTC -> ET `slate_date`, Nov 28-29 excluded, exact ceil fee):** PASS — verified in both scripts.
- **Guardrail 3 (`shadow_quotes.db` / maker fill sim):** PASS (no maker-ROI claim; `shadow_dates = 9 < 15`, `shadow_pair_rows = 0`).
- **Real-Execution Pricing Gate:** **FAIL** — `0` real 2-leg SGP RFQ quotes on disk; `1.0854` cross-game constant is invalid for same-player correlated SGPs.

---

## Actionable Recommendations

1. **Block all live wiring** for `FBQ-587`, `FBQ-623`, and `FBQ-622`.
2. **Downgrade `MASTER_FINDINGS.md`** entries for `FBQ-587`, `FBQ-623`, and `FBQ-622` from `EDGE` to `NO EDGE / KILLED (CoS-087)` (done in this commit).
3. **Only valid future test (optional, low priority):** If the team ever wants to know whether Kalshi's live RFQ engine actually underprices 2-leg same-player `KXNBAPTS + KXNBA3PT` SGPs below `M_breakeven = 1.2755x`, run a **zero-fill, read-only shadow RFQ quote probe** logging real Kalshi 2-leg SGP quotes vs `askA * askB` across `>= 15` ET dates / `>= 300` pairs. Until real logged RFQ quotes prove `combo_ask / (askA * askB) < 1.25` after fees, keep all three studies killed.
