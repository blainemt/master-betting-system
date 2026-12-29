# CoS-074 & Queue Audit Report (2026-12-25)

- **Owner:** Model Researcher
- **Scope:** Assistant Coach `CoS-022` / `CoS-074` audit wake (`ask-jfy5hf`) + Chief of Staff queue cleanup (`ask-2fcvuq`, `ask-o6tt5w`, `ask-vemi4z`)
- **Live wiring:** **ZERO live wiring (paper-only audit).** Every single `DEPLOYABLE FIX` in `CoS-074` failed real-Kalshi F3 validation or rested on an out-of-scope / strawman baseline; none qualifies for live promotion.

---

## Executive Summary & Counterarguments First
1. **Why 6+ `DEPLOYABLE FIX` verdicts piled up without a single live-ready upgrade:** Freebuff's automated `DEPLOYABLE_FIX` gate triggers whenever a model beats *any* historical baseline (`B1_CLOSING_STATIC`, naive `sqrt(t)`, parametric NB intervals) or reduces a shadow adverse-selection contrast — **even when it loses to real Kalshi market mid and has deeply negative real-ask taker ROI on F3**.
2. **Three recurring failure modes exposed by this audit:**
   - **Information-set strawman (`FBQ-470`, `FBQ-507`, `FBQ-508`):** Comparing a halftime-conditioned model (`period == 3`) against a **pregame** static closing total (`B1_CLOSING_STATIC`) guarantees a huge historical Brier drop that means nothing against live halftime Kalshi quotes. On real live F3 quotes (15 ET dates, 89 games), all three lose money (and every `FBQ-508` cash-out/hedge policy underperforms `HOLD`).
   - **Beating naive theory while losing to Kalshi (`FBQ-494`, `FBQ-501`, `XRES-030`):** `FBQ-494` beats naive `sqrt(t)` on 1Q spreads, but our independent F3 verification (`verify_fbq494_f3.py`, `n=7,525`, 118 games, 18 ET dates) proves Kalshi mid beats `FBQ-494` on **all 4/4 period markets** (significantly on 1H total, `p_date=0.032`) and taker ROI worsens monotonically from `-3.38%` to `-13.68%` as `FBQ-494` edge grows. Plus `engine/` and `models/` have **zero** live NBA 1Q/1H period model to wire.
   - **Execution-layer / non-monetizable diagnostics (`FBQ-506`, `SLQ-046`):** `FBQ-506` has 0 historical passes and 0 positive F3 ROI arms (only 8 BH / 0 Holm maker AS contrasts — routed to Strategy Lab / Bet Placer). `SLQ-046`'s leak-free pregame NHL B-low Gaussian copula Brier lift (`+0.00264` F1 / `+0.00271` F2, down 6x from leaky post-game `+0.01584`) has zero executable monetization path (break-even RFQ `cut* = 0.70–0.96` vs empirical median `1.806`).

---

## Part 1 — Queue & Ledger Cleanups (Completed)
1. **`FBQ-416` demoted out of `SHADOW_PAPER` -> `RETIRED`** in `research/closed_loop/PROMOTION_LEDGER.md` & `state.json` via `scripts/closed_loop_harness.py --mode run --dry-run --set-stage FBQ-416=RETIRED` (citing Blindspots Pass 176 `270e9fcc1`: unlagged same-game NFL `wopr`/snap leak in `fs_nfl_contracts_features.parquet`, NBA `-0.27 pp` F2 vs `SL_R4`, F3 `n=2`; NFL-01 rebuild queued `1b65257c5`). `SHADOW_PAPER` count is now `0`.
2. **`research/freebuff_runs/MASTER_FINDINGS.md` stale headers downgraded** (5 surgical verdict-line edits, original history preserved):
   - `FBQ-416` -> `NO EDGE / INVALIDATED — Blindspots Pass 176 270e9fcc1`
   - `FBQ-435` -> `NO EDGE / KILLED — SLQ-049 015c7875f phantom cut<1.00 artifact, -6.29% clean`
   - `FBQ-457` -> `NO EDGE / KILLED — SLQ-048 failed 10d<14d / Holm q=1.0`
   - `FBQ-463` & `FBQ-464` -> `NO EDGE — Blindspots Pass 177 89b878857 bust_reduction tautology`
3. **`MR-52` Jan–Mar 2027 CBB favorite-shrink prereg committed & hashed:**
   - Path: `research/model_researcher/mr52_cbb_jan_mar_fav_shrink_prereg_2026-12-25/{PREREG.md,PREREG.sha256}`
   - SHA-256: `179e86f131201b25eb3632f84378ecc3229d40bb69f5db612f6168ed646e583a`
   - Strictly prospective window `2027-01-01` to `2027-03-31` ET, frozen `k_2025=0.046` & `beta_jm=0.75`, exact Kalshi ceil fee, `B=2000` game/date CIs, BH/Holm, zero live wiring.

---

## Part 2 — CoS-074 & Calibration Verdict Table

| ID | Verdict | Conf. | Key OOS Numbers (vs Kalshi mid / real ask, ceil fee) | Primary Counterargument / Failure Mode | Owner & Next Step |
|---|---|---|---|---|---|
| **FBQ-494** | **KILL** (no live wiring; reference priors only) | High | Independent F3 (`n=7,525`, 118g, 18d): loses to Kalshi mid on 4/4 markets (1Q tot `-0.00406`, 1Q spr `-0.00037`, 1H tot `-0.00519` `p_date=0.032`, 1H spr `-0.00096`); taker ROI `-3.38%` (edge>=0), `-5.88%` (edge>=2c), `-13.68%` (edge>=5c). | Beats naive `sqrt(t)` only; Kalshi already prices non-`sqrt(t)` variance. Zero live 1Q/1H NBA model exists in `engine/` or `models/`. | Model Researcher: close. |
| **FBQ-470** | **KILL** (pregame strawman; no live wiring) | High | F3 NBA (`n=3,013`, 16d): `B1_STATIC` 0.15856 vs `B1_NAIVE` (halftime) 0.11671 vs `HALF_BOX` 0.11638 (`HALF_BOX_REGIME` worse: 0.11982). Live F3 taker ROI (15d, 89g): `-3.54%` (`alt_tau03`), `-9.06%` (primary + 1c slippage). | `DEPLOYABLE_FIX` passed by comparing halftime model vs pregame closing total. Shadow maker has only 10 NCAAB dates (<15). | Model Researcher / Strategy Lab: close. |
| **FBQ-507** | **KILL** (pregame strawman; no live wiring) | High | F3 NBA: `HALF_DECOMP` Brier 0.11582 vs `B1_NAIVE` 0.11671. Live F3 taker ROI (15d): `-9.41%` (`alt_tau03`), `-13.45%` (primary + 1c slippage). | Same pregame `B1_STATIC` strawman as FBQ-470; worse live taker ROI than `HALF_BASIC`. | Model Researcher / Strategy Lab: close. |
| **FBQ-501** | **KILL** (no live wiring) | High | Only 1/1,222 cells passed hist (`M_PLATT|NBA|ALL` `+0.00063/+0.00054` Brier). F3 (`17d`): `M_STU` `dBrier=-0.00090` vs mid, ROI `-4.46%` (`-6.17%` `EDGE_2`); `M_PLATT` `dBrier=-0.00050`, ROI `-5.04%` (`-0.23%` `EDGE_2`). | Fails to beat real Kalshi mid on F3; alt-ladder divergence selects into negative-EV legs. | Model Researcher: close. |
| **FBQ-508** | **KILL** (worse than HOLD on F3; execution-layer) | High | F3 live both-side quotes (`n=3,369`, 89g, 15d): `HOLD` ROI `-4.90%`; EVERY policy worse: `cash_full_tau02` `-6.11%` (`dProfit=-0.0063`), `cash_full_tau03` `-5.91%`, `hedge_kelly_tau02` `-4.93%` (`dLogW=-0.00074`). | Same pregame `B1_STATIC` strawman; paying a second spread + taker fee at halftime strictly destroys EV and log-wealth vs HOLD. | Strategy Lab / Bet Placer: close (do not wire). |
| **FBQ-506** | **HOLD / ROUTE TO SL & BP** (execution-layer; 0 model wiring) | High | 0 hist passes; 0 F3 ROI passes (`ALL_MODEL` taker `-4.58%`, `n=50,314`); 23/215 (10.7%) pregame RFQ quotes `cut<1.00` (median `1.6005`); 8 BH / 0 Holm maker AS contrasts (17d). | Sub-1.00 RFQ cuts are rounding/stale-leg artifacts; maker AS contrasts are passive-quoting filters, not pregame probability calibration. | Strategy Lab / Bet Placer: execution diagnostic only. |
| **SLQ-046** | **HOLD** (calibration-only; no live wiring) | High | Leak-free pregame `close_tot<=6.0` NHL B-low Gaussian copula: F1 `dBrier=+0.00264` (`dLL=+0.00832`), F2 `dBrier=+0.00271` (`dLL=+0.00611`); F2 D-low fails. Break-even RFQ `cut*=0.70–0.96` vs empirical median `1.806`. | 6x smaller than leaky post-game SLQ-040 (`+0.01584`); all 4 monetization architectures fail. | Model Researcher: keep as calibration note only. |
| **XRES-030** | **KILL** (no live wiring; confirmed dead by SLQ-045) | High | 0/84 Holm-sig tests; `hidden_lock_proper_improvement=False`. F3 real-ask taker ROI: `-4.02%` (40–65c, `n=432`), `-5.86%` (65–90c, `n=236`). SLQ-045: 0/216 cells pass Holm. | `DEPLOYABLE_FIX` triggered only on historical interval coverage (`rcWIS/PFVA`) vs parametric NB, not market-beating probabilities. | Model Researcher: close. |

---

## Independent F3 Verification Details (`FBQ-494`)
Script: `research/model_researcher/cos074_deployable_fixes_audit_2026-12-25/verify_fbq494_f3.py` (read-only, zero SQLite touched, peak RSS `400.3 MB`, `B=2000` game- & ET-date-clustered bootstrap).
- Panel reproduced identically: `n = 7,525` settled pre-tip NBA period legs (`spread <= 0.05`, Nov 28–29 excluded, ET `slate_date`), `118` games, `18` ET dates.
- `brier_mid` matched `FBQ-494` JSON to 6 decimal places across all 4 period markets.
- Applying `FBQ-494`'s published ratios (`1Q total=0.908, spread=1.210; 1H total=0.935, spread=1.131`) improved over naive `sqrt(t)` on 1Q spread (`+0.00292`, `p=0.008`), but **lost to raw Kalshi mid on all 4 markets** and produced negative taker ROI across all edge thresholds (`-3.38%` at `>=0c`, `-5.88%` at `>=2c`, `-13.68%` at `>=5c`, date CI `[-24.56%, -1.29%]`).
