# SLQ-085 — RFQ Maker Fingerprinting, Quote-Dispersion Order Statistics, and Best-of-N Re-RFQ Lift

**Date:** 2026-12-27 (authored study run) · **Verdict:** **TOO SHORT** (EDGE=False, DEPLOYABLE_FIX=False)
**Confidence:** high that the sample is too short; low on all directional maker/order-stat readings; unknown on adverse selection.
**Dates covered:** 2026-12-26 to 2026-12-26 (n_days=1). **n RFQs:** 40, **n makers (hashed):** 15, **n days:** 1.

**Research only.** No bets, no RFQs, no live APIs, no SQLite writes, no git commit/push. `translated_main_fair_used = 0`. No maker-priced ROI/EDGE claim.

---

## 1. Strongest counterargument tested head-on

1. **Tiny sample / one evening / one base ticket.** The live RFQ log has **40 RFQs, 6 base requests, 34 variants, 15 hashed makers, and 1 ET date (2026-12-26, 20:06–20:19 ET)**. Every cell has `n_days = 1 < 14`, so every cell is **TOO SHORT** and can never be EDGE. A maker ranking from this sample is descriptive only.
2. **Winner's curse / adverse selection.** The live RFQs were deleted with **zero fills and zero settled outcomes**. Archived RFQ fills with competing quotes: 9 rows (all on 2026-12-23, all settled `no`), and 77 chosen-quote fills joined to settlement (all resolved `no`, 0 wins). Outcome variance is zero, so `outcome ~ (best_quote - median_quote)` is **not estimable**. No evidence either way; adverse selection remains priced risk per CoS-064/FBQ-400.
3. **Requote attrition.** The six base-ticket repeats moved best YES price 0.765 → 0.741 → 0.749 → 0.765 → 0.762 → 0.780; the fitted slope is **+0.0044 YES price per repeat** (p=0.213557). Positive slope means the multiplier narrows on later repeats, consistent with mild attrition, but n=6 on one date is too small to confirm.

---

## 2. Inventory (read-only sources)

| Source | What it is | n | Dates / notes |
|---|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json` | Live RFQ quotes with per-maker `creator_id` (hashed IDs only reported) | 40 RFQs (6 base requests + 34 variants), 15 makers, 206 quote rows | 2026-12-26 only (n_days=1); 20:06:10–20:19:34 ET |
| `research/freebuff_runs/fbq821_work/fbq821_summary.json` part_b | Archived evening RFQ quote files, 47–99 legs | 29 files, 23 quoted, 7 makers | Same evening 2026-12-26 PT; no per-file timestamp in summary |
| `data/real_kalshi_combos.jsonl` (read-only) | Archived RFQ fill receipts | 147 rows with `rfq_id` across 15 dates; 78 with `chosen_quote`, 9 with competing `skipped_quotes` | Fill receipts only; no per-maker quote table, no outcome field on the fill rows |
| `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl` | Real two-sided Kalshi quotes; settled outcomes (coverage gate) | 544 files, 3125146 rows, 69693 tickers, 31336 matched results | 2026-12-03 to 2026-12-28 (n_days=26); F3 gate PASS |

**F3 coverage gate:** 26 ET dates (>=15) and 69693 legs (>=23,000) → **PASS**. ET dates were derived from `game_start_utc` converted to `America/New_York`; no raw UTC `[:10]` slicing. Nov 28–29 excluded. `fs_parlay_legs.parquet` was not needed for this RFQ-quote study and was not used.

---

## 3. Per-maker fingerprint (live RFQ, 2026-12-26 only)

`credit = (1/yes_px) / posted_mult`; lower YES price / higher credit is better for the buyer. Placeholder = YES px >= 0.998.

| Maker (hashed) | Quotes /40 | Non-placeholder | Rank-1 count | Rank-1/40 | Mean credit | Median YES px | Absences |
|---|---|---|---|---|---|---|---|
| `3bfc7aa4` | 34 | 34 | 29 | 0.725 | 0.990007 | 0.741 | 6 |
| `91e827a3` | 5 | 5 | 5 | 0.125 | 1.026069 | 0.642 | 35 |
| `6105863f` | 38 | 38 | 4 | 0.1 | 0.912602 | 0.797 | 2 |
| `1768041e` | 40 | 40 | 1 | 0.025 | 0.789061 | 0.943 | 0 |
| `0cb887a8` | 3 | 3 | 1 | 0.025 | 0.94935 | 0.773 | 37 |
| `1a8d2a90` | 39 | 2 | 0 | 0.0 | 0.675701 | 0.925 | 1 |
| `c1789477` | 15 | 15 | 0 | 0.0 | 0.923869 | 0.813 | 25 |
| `e71b6228` | 8 | 8 | 0 | 0.0 | 0.976579 | 0.768 | 32 |
| `<redacted>` | 7 | 7 | 0 | 0.0 | 0.952931 | 0.767 | 33 |
| `20e81f32` | 6 | 6 | 0 | 0.0 | 0.738621 | 0.977 | 34 |
| `c71ab349` | 4 | 4 | 0 | 0.0 | 0.74584 | 0.8835 | 36 |
| `8bab7f66` | 3 | 3 | 0 | 0.0 | 0.954127 | 0.781 | 37 |
| `501d2fb3` | 2 | 2 | 0 | 0.0 | 0.763766 | 0.8845 | 38 |
| `2c6d4b7b` | 1 | 1 | 0 | 0.0 | 0.866096 | 0.863 | 39 |
| `ab9dea67` | 1 | 1 | 0 | 0.0 | 0.855006 | 0.813 | 39 |

- **Heterogeneity:** `3bfc7aa4` was rank-1 on 29 of 40 RFQs and quoted 34 times. Permutation test for rank-1 heterogeneity p = 0.0002. Directionally strong, but one date, one base ticket, low confidence.
- **Stability:** leave-one-date-out is impossible (n_days=1). Split-half (first 20 vs last 20 RFQs) mean-credit correlation = 0.960426 across makers with >=2 non-placeholder quotes in each half. Leave-one-round-out rank-1 tallies: `{"R1": {"n_rfqs": 21, "rank1": {"3bfc7aa4": 14, "91e827a3": 3, "6105863f": 3, "1768041e": 1}}, "R2": {"n_rfqs": 19, "rank1": {"3bfc7aa4": 15, "0cb887a8": 1, "6105863f": 1, "91e827a3": 2}}}`.
- **Cells by sport / leg-count / price band:** all have `n_days = 1`, so all are flagged TOO SHORT. Full per-cell tables (date_min, date_max, n_days, n) are in the JSON under `maker_fingerprint.cells_by_*`. Sport is the added leg sport for variants; leg-count cells are 4, 5, 6, 7 only; price bands are `<0.70`, `0.70–0.80`, `0.80–0.90`, `0.90–0.998`, `>=0.998`.

---

## 4. Order statistics: best-of-N re-RFQ lift

For each RFQ with at least N non-placeholder maker quotes, the exact expected best price over all size-N subsets of observed quotes is computed, then converted to multiplier `1/min yes_px`. Lift is paired per RFQ against the N=1 mean, RFQ-clustered bootstrap B=5000.

| N | n RFQs eligible | Mean best YES px | Mean best mult | Paired lift vs N=1 (%) | 95% CI (RFQ bootstrap, %) | p |
|---|---|---|---|---|---|---|
| 1 | 40 | 0.819751 | 1.223397 | 0.00 | [0,0] | — |
| 2 | 39 | 0.761298 | 1.318441 | 6.5765 | [5.7728, 7.4409] | 0.0002 |
| 3 | 38 | 0.745101 | 1.348905 | 8.7168 | [7.5886, 9.9894] | 0.0002 |
| 5 | 10 | 0.697105 | 1.455015 | 13.5718 | [9.4702, 18.4752] | 0.0002 |

- **Cluster CIs:** base-cluster and ET-date-cluster bootstrap are **degenerate** (one base ticket; one ET date), so no date- or base-clustered CI can be certified. Every row is TOO SHORT (`n_days=1`).
- **Repeat-base dispersion:** 6 requests of the same 4-leg base: best YES px stats mean=0.760333, sd=0.013677, min=0.741, max=0.78. Best-of-repeats vs first request lift = 3.238866% (confounded by leg-ask drift).
- **Drift check (fbq821 part_a, n=31):** credit delta_pp mean=-0.228387, median=-0.47, range [-2.67, 2.07]. Small relative to the maker dispersion, but non-zero (negative mean = later quote credit drifts slightly lower); gross best-of-N lift must be netted against drift in a forward sample.

---

## 5. Adverse selection on settled combos

- **Live RFQs:** 0 settled outcomes (RFQs deleted, no fills). Not testable.
- **Archived chosen-quote fills:** 78 rows; 77 joined to a settlement result across 3 ET dates; wins = 0 (win rate 0.0). Zero outcome variance → regression on (best − median) is **not estimable**.
- **Rows with competing quotes:** 9 rows, all 2026-12-23, all settled `no`; chosen quote was below the all-quote median on every row, and every combo lost. Directional only; n=9 and zero variance.
- **CoS-064 note:** no maker-priced ROI/EDGE claim is made, so `maker_fill_simulator.py` was not rerun. Existing FBQ-404 artifact records fill-conditional adverse selection of +2.16pp (L mode, CI includes 0) and -0.34pp (L+1c mode). Winner's-curse risk stays an open forward test.

---

## 6. Multiplicity, verdict, and forward data-collection spec

| Test | p | BH q | Holm p |
|---|---|---|---|
| best_of_2_lift | 0.0002 | 0.000267 | 0.0008 |
| best_of_3_lift | 0.0002 | 0.000267 | 0.0008 |
| best_of_5_lift | 0.0002 | 0.000267 | 0.0008 |
| requote_attrition_slope | 0.213557 | 0.213557 | 0.213557 |

Multiplicity applied across the full tested grid (n tests with p = 4). No contrast survives certification because n_days=1 < 14; verdict is **TOO SHORT**, not EDGE, not DEPLOYABLE FIX.

**Pre-registered forward data-collection spec (issued instead of a rule):**
- Require >= 14 ET dates and >= 97 RFQs per sport × leg-count × price-band cell for 1% lift detection (>= 25 per cell for 2% lift).
- Power inputs: observed paired log-lift SD (best-of-3 vs single) = 0.034895 from 38 RFQs; required RFQs/cell for 1% / 2% / 5% lift at alpha 0.05, power 0.80: 97 / 25 / 5. Rank-1 60% vs 40% detection: 97 observations per maker.
- Logger fields required: `rfq_id`, `quote_id`, stable hashed `maker_id`, request/quote timestamps UTC, quote status, combo legs with side/ask at request, `posted_mult`, `no_bid_dollars`/`yes_px`, `contracts_fp`, repeat index / base-combo fingerprint, ET `slate_date` from game start, sport, leg count, price band, fill price/fee, settled result/status/time, and quote visibility (best/median/max at decision time).
- Pre-registered tests T1–T7 and BH+Holm are fixed in the JSON before any forward data collection.

---

## 7. Artifacts and hygiene
- Script: `research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.py`
- JSON: `research/freebuff_runs/slq085_rfq_maker_fingerprint_order_statistics_best_of_n_quote_dispersion.json`
- Report: this file. Summary appended (append-only) to `research/freebuff_runs/MASTER_FINDINGS.md`.
- No existing git-tracked report overwritten; no intermediate raw prediction dumps created (nothing to delete); no SQLite opened; no live processes touched.
