# RFC-DREAM-20261227-01 — Unified Real-Fill Cost Envelope (isolated prototype + benchmark)

**Verdict: PASS** (research prototype only; no live code, models, recorders, processes, or trading APIs touched; no git commit/push).
Generated: 2026-12-28T09:08:57Z. Owners: Devon (Builder) + Maya (Red-Team Auditor).

## 1. What was built (isolated)

All new code lives under `research/freebuff_runs/dream_rfc_work/`:

- `execution_cost_envelope.py` — the reusable cost module:
  - exact Kalshi ceil fee per order: `ceil(rate * C * p * (1 - p) * 100) / 100` with `rate = 0.07` taker / `0.0175` maker; flat-$1 stake uses `C = 1/p` (matches `frozen_evaluator.py`).
  - `rfq_premium(...)` / `rfq_multiplier_vector(...)`: FBQ-853 `M1_primary` regression (n=98 quote-matched fills, 10 ET dates) for `log(p_fill / prod(leg asks))` plus the empirical W4-D27/DISC-002 RFQ payout-retention anchor `h = 0.834` (stress) as a conservative floor. Product-priced combos take `max(M1, floor)`; synthetic sum-cost overlays use the haircut anchor only; single-leg trades carry no RFQ combo premium.
  - `maker_adverse_selection(...)`: wraps the reusable FBQ-400 `maker_fill_simulator.py` (identical copy at `fbq667_work/maker_fill_simulator.py`; root `research/freebuff_runs/maker_fill_simulator.py` is absent) against `fbq404_work/shadow_sim.parquet` with the strict crossing rule `min ask <= L` at bid and bid+1c.
- `envelope_evaluator.py` — isolated evaluator layer that reports **gross EV, fee-only EV, and net-real-fill EV side by side**, with date-clustered t / one-sided p and BH control. It never edits the shared `frozen_evaluator.py`; the fee function was checked against `frozen_evaluator/1.0.1` and matches to 1e-12.
- `dream_rfc_benchmark.py` — the pre-registered 10-panel benchmark.
- `stage_inputs.py` — rebuilds the compact input copies from shared derived files.

The cost arguments are deterministic/external (fee formula, FBQ-853 regression + haircut anchor, FBQ-400 shadow sim); no panel outcomes were fitted. Evaluation is restricted to ET `slate_date` 2026-12-03..2026-12-26. Compute ran on Agent37 Tier 2 (`run-batch`, 8 GB, batch `111d2d7dbabc470eaa5d8c91fe59af39`, 53.4 s total, job 23.3 s, estimated cost $0.00042); no heavy local compute.

## 2. Pre-registered 10 candidate panels and envelope result

All panels come from the five most recent candidate studies (2 per study): GC-006 E1/E6, MA-02/03, FBQ-870. All were previously failing (NO EDGE / KILL / 0 BH winners). ROI is canonical flat-$1 stake ROI on capital.

| Panel | Study | Candidate panel | Exec class | n (dates) | Gross EV | Fee-only EV | Net-real-fill EV | mean RFQ mult | Net t | BH q |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 | GC-006 E1 | Pooled NBA same-player F3 pair combos | taker combo | 3,147 (17) | +3.63% | +0.96% | **−18.35%** | 1.259 | −11.98 | 1.0 |
| P02 | GC-006 E1 | NBA PTS+REB same-player pair combos | taker combo | 1,006 (17) | +0.58% | **−2.04%** | **−20.64%** | 1.259 | −12.10 | 1.0 |
| P03 | GC-006 E6 | 5-ticket daily ladder, shared_anchor | taker multi-leg | 9,000 (18) | −28.97% | −33.62% | **−82.76%** | 3.836 | −9.56 | 1.0 |
| P04 | GC-006 E6 | 5-ticket daily ladder, diversified | taker multi-leg | 9,000 (18) | −27.35% | −32.11% | **−82.03%** | 3.824 | −10.62 | 1.0 |
| P05 | MA-02 | Overlay NBA 1Q spread YES 12.5 + winner NO | taker 2-leg synthetic | 31 (14) | +21.50% | +14.66% | **−3.47%** | 1.199 | −0.57 | 1.0 |
| P06 | MA-02 | Basis 1H vs Q1+Q2, delta=0.25 | taker single-leg | 51 (19) | +2.27% | **−1.66%** | **−1.66%** | 1.000 | +0.30 | 1.0 |
| P07 | MA-03 | 1H total + 1Q total NO, 85–95c stack | taker combo | 137 (22) | +8.84% | +6.71% | **−10.12%** | 1.199 | −1.87 | 1.0 |
| P08 | MA-03 | 1H total + 2H total YES, 80–95c stack | taker combo | 115 (20) | +0.33% | **−1.64%** | **−17.14%** | 1.199 | −2.32 | 1.0 |
| P09 | FBQ-870 | Anti-correlated 12-leg tickets, all-pool holdout | taker multi-leg | 20 dates × 1,000 draws | −12.47% | −16.64% | **−62.62%** | 2.273 | −34.12 | 1.0 |
| P10 | FBQ-870 | Anti-correlated 16-leg tickets, all-pool holdout | taker multi-leg | 20 dates × 1,000 draws | −18.49% | −23.11% | **−68.89%** | 2.519 | −32.98 | 1.0 |

Sanity checks against the published studies:
- P01/P02 reconstruct GC-006 E1's exact F3 pair panel (`n=3,147`, 17 ET dates) and reproduce product-of-asks fee-only ROIs (+0.96% pooled, −2.04% PTS+REB) and the +0.58% → −2.04% fee-only kill.
- P03/P04 reproduce E6's published no-haircut exact-fee ROIs (shared_anchor −33.62% vs published −33.62%; diversified −32.11% vs published −32.10%).
- P07 fee-only +6.71% matches the MA-03 Dec-window 1Htot+1Qtot NO ROI.

## 3. Pass/Fail gate (CoS-064 / RFC gate)

- **Every previously-failing panel shows net-real-fill EV ≤ 0:** YES (all 10 panels negative; range −1.66% to −82.76%).
- **At least one study demonstrates correct fee-only flagging:** YES — three panels:
  - P02 GC-006 E1 PTS+REB: gross +0.58% → fee-only −2.04% (exact Kalshi fee alone kills it before RFQ).
  - P06 MA-02 basis delta=0.25: gross +2.27% → fee-only −1.66%.
  - P08 MA-03 1Htot+2Htot YES 80–95c: gross +0.33% → fee-only −1.64%.
- **No ROI uses `translated_main_fair`:** YES — audit reports 0 translated/synthetic rows across 57,566 F3 legs and 79,340 period rows; all ROI uses real bid/ask only.
- **No protected/live file changes:** YES — `frozen_evaluator.py` is unchanged (git status shows only new untracked `dream_rfc_prototype_results.json` and `dream_rfc_work/`); no live models, recorders, port 8787, processes, or trading APIs touched; no git commit/push.
- **Multiplicity:** 10 pre-registered panels, BH q = 1.0 for every net-real-fill layer; 0 certified winners.

**Gate result: PASS** (`dream_rfc_prototype_results.json` → `gate.passed = true`).

## 4. Maker adverse-selection layer (CoS-064 guardrail 3)

Run via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 ET dates 2026-12-08..2026-12-21; raw `shadow_quotes.db` is offloaded by Backup Bot). Strict crossing rule `min ask <= L`; `B=1000` overall, `B=500` bands.

| Mode | Fill rule | Fill rate | E[y] all | E[y \| fill] | Adverse (fill − all) | Fill-cond. maker ROI | Date 95% CI adverse |
|---|---|---:|---:|---:|---:|---:|---|
| L_bid | min ask <= bid | 12.61% | 0.5057 | 0.5270 | +2.13 pp | −0.97% | [−0.51, +5.23] pp |
| L_1c_passive_capped | min ask <= min(bid+1c, ask−1c) | 25.11% | 0.5057 | 0.5104 | +0.47 pp | −1.78% | [−1.81, +2.89] pp |
| L_1c_raw | min ask <= bid+1c | 66.93% | 0.5057 | 0.5024 | −0.33 pp | −3.00% | [−0.93, +0.22] pp |

Measured band adverse-selection deltas span **−8.55 pp to +3.06 pp** across ask bands; e.g., 80–95c bid fill: −1.13 pp; 80–85c bid+1c capped: −1.91 pp; raw bid+1c 65–80c: −0.39 pp. This prices fill-conditional adverse selection into the maker layer. The 10 benchmark candidate panels are taker/combo execution class, so **no maker-priced ROI or EDGE claim is made for them**; the maker layer is validated on the shadow sim as the required reusable function. Limitation: `shadow_sim` covers 10 ET dates (below the 15-date F3 gate) and is an anchor, not an F3 strategy panel.

## 5. Guardrails and red-team checklist (Maya)

- [x] **Chronological split / leakage:** evaluation restricted to ET `slate_date` 2026-12-03..2026-12-26; max date 2026-12-26; Nov 28–29 excluded; no post-tip data or holdout leakage. F3 panel dates come from `game_start_utc -> America/New_York`; period panel `et_date` comes from `close_time UTC -> America/New_York`; FBQ-870 dates are snapshot-aligned ET dates. No raw UTC `[:10]` slicing.
- [x] **F3 coverage gate:** F3 panel 57,566 rows / 18 ET dates 2026-12-03..2026-12-25 (≥15 dates, ≥23k legs; PASS). Period panel 79,340 rows / 49 ET dates, 24 ET dates in the Dec-03..26 eval window. FBQ-870 source export 49,981 legs / 234 dates; Dec holdout 22 dates (20 eligible with ≥1 draw). Never used single-date `real_kalshi_combos.jsonl`.
- [x] **Exact Kalshi fee & RFQ/maker assumptions from raw quotes:** fee function verified against `frozen_evaluator/1.0.1` to 1e-12; RFQ and maker assumptions come from FBQ-853 and FBQ-400 raw fills/shadow sim.
- [x] **Multiplicity:** 10 pre-registered panels; BH q values computed; 0 certified winners.
- [x] **`frozen_evaluator.py` / `blind_recompute.py`:** not rerun because this prototype makes no promotion (research only, no live authorization). If any study is later promoted, both must be rerun first.
- [x] **Protected files untouched:** `frozen_evaluator.py` unchanged; no live code, DBs, credentials, or running processes touched.

## 6. Limitations

- FBQ-870 candidate panels are re-priced from the published per-date 1000-draw aggregates (`mean_prod`, `hit_rate`) because raw draw matrices were not stored; `hit_rate / mean_prod` matches published fee-adjusted 1000-draw ROI within ~0.2 pp.
- FBQ-853 M1 was fit on 98 quote-matched Dec-2026 fills (mostly selected long-shot combos; only 3 fills with 2–8 legs). For high-price multi-leg products the envelope uses the larger of M1 and the conservative empirical W4/DISC-002 haircut floor `h=0.834`; this is deliberately conservative and may over-penalize in some regimes.
- MA-02 overlay trades are 2-leg synthetic positions; the envelope applies the empirical 2-leg RFQ haircut anchor to their combined real-ask cost.
- `shadow_sim` covers 10 ET dates and is the FBQ-400 maker anchor; it is below the 15-date F3 gate.

## 7. Reproduction and artifacts

Inputs are staged read-only copies; shared source files are never modified.

```bash
cd /workspace/master-betting
python3 research/freebuff_runs/dream_rfc_work/stage_inputs.py
python3 research/agent37_fleet/agent37_runner.py run-batch \
  --script research/freebuff_runs/dream_rfc_work/dream_rfc_benchmark.py \
  --input research/freebuff_runs/dream_rfc_work/execution_cost_envelope.py \
  --input research/freebuff_runs/dream_rfc_work/envelope_evaluator.py \
  --input research/freebuff_runs/dream_rfc_work/input \
  --output-dir <out_dir> \
  --pip numpy --pip pandas --pip scipy --pip pyarrow \
  --memory 8 --timeout 900 --parallel 1
```

Artifacts kept (compact):
- `research/freebuff_runs/dream_rfc_prototype_results.json`
- `research/freebuff_runs/dream_rfc_prototype_report.md`
- `research/freebuff_runs/dream_rfc_work/execution_cost_envelope.py`
- `research/freebuff_runs/dream_rfc_work/envelope_evaluator.py`
- `research/freebuff_runs/dream_rfc_work/dream_rfc_benchmark.py`
- `research/freebuff_runs/dream_rfc_work/stage_inputs.py`

Disk hygiene: temporary staged input copies, `__pycache__`, and Agent37 output directories were deleted after copying the compact results JSON; no raw prediction dumps were created because this is a cost-envelope re-evaluation, not a new model.
