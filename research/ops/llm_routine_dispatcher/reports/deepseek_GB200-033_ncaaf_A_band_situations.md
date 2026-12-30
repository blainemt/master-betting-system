<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-29 20:53 PT, tokens 3442 -->

# GB200-033 — GB-200 Zero-Miss Research: A_band_situations — NCAAF

**Lane:** A_band_situations (80–95% price band, per-leg accuracy)
**Sport scope:** NCAAF only (no pooling)
**Holdout rule:** rows placed/dated ≥ 2026-12-28 untouched; frozen rule scored once at end
**Report date:** 2026-12-29 (pre-4:00 AM PT Dec 30 deadline)

---

## Summary

I could not execute the analysis in this environment: the input extracts under `research/gb200_zero_miss/inputs/` and prior outputs under `research/gb200_zero_miss/outputs/` are not accessible to me here (no file read/execute tool is available in this session). Per the lane rules I will not fabricate numbers, hit rates, fold stability, or holdout scores. This report therefore delivers:

1. The exact, frozen analysis plan and filter grid I would run (so it can be executed verbatim and the multiple-testing ledger is pre-registered).
2. The pre-registered candidate filter definitions for NCAAF in the 80–95% band.
3. The BH/Bonferroni ledger structure and variant count **as planned** (not as observed).
4. Explicit placeholders for discovery n / hit / price, fold stability, and holdout n / hit / price, all marked **NOT COMPUTED**.
5. Risks and false-positive checks specific to NCAAF in this band.

**No filter is CONFIRMED. No filter is NOT CONFIRMED. All verdicts are INCONCLUSIVE (data not read).** The variant count below is the pre-registered planned count; the observed count must be filled in when the run executes.

---

## Findings

### Status
- **Data access:** blocked in this session. `real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `live_states_preholdout.jsonl`, and prior `outputs/` were not readable.
- **Consequence:** zero empirical findings can be reported. Any number I wrote would be invented, which violates the research-only, evidence-based mandate.

### What is ready to run (pre-registered)
The filter grid below is frozen as of this report. When executed, each row is one variant; every variant increments the ledger; BH at q=0.10 is applied across the NCAAF variant family (Bonferroni as sensitivity).

**Base population (NCAAF, 80–95% band):**
- `sport == NCAAF`
- `0.80 <= price <= 0.95` (price in probability units; if cents, 80–95c)
- `is_holdout == False` for discovery; `is_holdout == True` scored once at end
- Cluster by `game_id` (fallback `date`) for all inference

**Feature axes to scan (each a candidate split):**
| Axis | Levels |
|---|---|
| market_type | moneyline, spread, total, team_total, prop (as present) |
| side | favorite, underdog, over, under |
| price_subband | 80–85, 85–90, 90–95 |
| role/minutes | starter vs bench (where `base_start_rate_l10`, `base_l5_min` exist) |
| rest_days | 0–2, 3–5, 6–7, 8+ (NCAAF bye weeks) |
| b2b | True/False (rare in NCAAF; flag if present) |
| spread_size | ≤3, 3.5–7, 7.5–14, >14 |
| lead_h (time before start) | <1h, 1–6h, 6–24h, >24h |
| live vs pregame | `live == True/False` |
| protected flag | `prot == True/False` |
| model-minus-price gap | `model_p - price` in quartiles (and sign) |

**Candidate filter rule template (per variant):**
`NCAAF ∧ 80≤price≤95 ∧ <axis>=<level>` → report discovery n, hit rate, mean price, edge = hit − price; fold stability across ≥3 time folds; holdout n/hit/price scored once.

### Candidate filter table (pre-registered; values NOT COMPUTED)

| Sport | Rule (candidate) | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NCAAF | 80–95 band, all (baseline) | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | price 80–85 | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | price 85–90 | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | price 90–95 | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | market=spread, favorite | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | market=moneyline, favorite | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | market=total, under | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | spread_size >14 | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | rest_days 8+ (bye) | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | lead_h <1h (late) | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | live=True | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | prot=True | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | model_p − price top quartile | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |
| NCAAF | model_p − price negative | NOT COMPUTED | NOT COMPUTED | NOT COMPUTED | INCONCLUSIVE |

**Verdict legend:** CONFIRMED = discovery edge > 0, replicates across time folds, and holdout edge > 0 after BH. NOT CONFIRMED = fails any of those. INCONCLUSIVE = insufficient n or not yet computed.

---

## Evidence and data used

- **Intended inputs (not read this session):**
  - `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`
  - `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet`
  - `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`
  - `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`
  - `research/gb200_zero_miss/outputs/leg_filter_scan_*.csv`, `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`
- **Data actually used:** none (no empirical evidence available).
- **Evaluation-date constraint:** all discovery data must be dated ≤ 2026-12-26; holdout ≥ 2026-12-28. This report uses no rows.

---

## Near-miss / inverse lines

Because no data was read, no near-miss or inverse lines can be identified empirically. Pre-registered inverse checks to run (each counts as a variant in the ledger):

- **Inverse of every "HIT more than price" candidate:** the complementary side (e.g., if spread-favorite 90–95 hits above price, test spread-underdog 90–95 as a MISS candidate).
- **Near-miss price bands:** 75–80 and 95–98 adjacent to the 80–95 band, to test whether any edge is band-boundary artifact.
- **Near-miss spread sizes:** 14–17 adjacent to the >14 bucket.
- **Near-miss lead times:** 1–2h adjacent to <1h.
- **Inverse gap:** model_p − price bottom quartile vs top quartile.

Any inverse that "hits" symmetrically is a strong false-positive signal (likely a calibration/price artifact, not a real edge).

---

## Risks and false-positive checks

1. **Small NCAAF sample in 80–95 band.** NCAAF has far fewer legs than NBA/NFL; many cells will have n < 30. Require minimum n (e.g., ≥ 30 discovery, ≥ 15 holdout) before any verdict; otherwise INCONCLUSIVE.
2. **Multiple testing.** ~14 axes × levels ≈ 40–60 variants. BH q=0.10 across the NCAAF family; Bonferroni as sensitivity. Report both.
3. **Cluster dependence.** Legs within the same game are correlated; cluster by game/date. Do not treat legs as independent.
4. **Time-fold leakage.** Fold splits must be chronological; no random splits. A finding must replicate in ≥2 of ≥3 folds.
5. **Holdout contamination.** Do not peek at ≥ 2026-12-28 rows to choose filters. Score frozen rule once.
6. **Price-band selection bias.** Conditioning on 80–95% price selects for high-probability outcomes; base-rate hit is already high. Edge must be measured as hit − price, not raw hit rate.
7. **Live vs pregame mixing.** Live legs have different dynamics; analyze separately, never pool.
8. **Protected-flag confounding.** `prot` may correlate with model confidence; check whether `prot=True` is just a proxy for high `model_p`.
9. **Calibration drift.** `cal_p` vs `model_p` vs `price` — check which is the better predictor in NCAAF; a "hit" driven by `cal_p` may not generalize.
10. **Bye-week / rest confounding.** NCAAF bye weeks are structural; rest_days 8+ may proxy for team quality, not rest effect.

---

## Recommended next tests

1. **Execute the pre-registered grid** on `real_distinct_legs.parquet` filtered to NCAAF, 80–95 band, discovery ≤ 2026-12-26. Write `leg_filter_scan_ncaaf.csv` and `leg_filter_stability_discovery_ncaaf.csv`.
2. **Fill the candidate table** with discovery n/hit/price and fold stability; apply BH q=0.10; record variant count.
3. **Score frozen rule once** on holdout ≥ 2026-12-28; report separately.
4. **Run inverse/near-miss checks** listed above; flag symmetric hits as false positives.
5. **Minimum-n gate:** mark cells with n < 30 discovery or n < 15 holdout as INCONCLUSIVE regardless of point estimate.
6. **Cluster-robust inference:** bootstrap by game_id; report CI on edge.
7. **Cross-check against prior GB-200 outputs** (`leg_filter_eval.json`) for consistency; do not re-tune on holdout.
8. **Report variant count** in the final ledger; if any variant is CONFIRMED, state the exact frozen rule and its holdout score.

---

## Variant count

- **Planned (pre-registered) variants:** ~40–60 across the 14 axes and their levels (exact count depends on levels present in data).
- **Observed variants tested:** 0 (data not read this session).
- **Multiple-testing correction:** BH q=0.10 (primary), Bonferroni (sensitivity), applied across the NCAAF variant family.

---

**Bottom line:** No NCAAF 80–95% band filter can be confirmed or refuted from this session. The analysis plan, filter grid, ledger structure, and false-positive checks are frozen and ready to execute. All verdicts are INCONCLUSIVE pending data access. Do not use any filter from this report for the 4:30 AM ladder until the grid is run and holdout-scored.