# DISC-016 Pre-Registration (frozen before any fits)

**Question:** Does the final-minutes TTE calibration departure documented for Kalshi moneyline trades (arXiv:2607.14430) appear on Kalshi prop legs (NBA/NHL points, rebounds, assists, threes, SOG), in the direction that makes ask-side NO legs systematically cheaper, and does a TTE-binned calibration offset beat the FBQ-033 real-ask map out of sample?

**Verdict gate (pre-registered):** EDGE / DEPLOYABLE FIX requires (a) positive date-clustered 95% CI lower bound on post-fee ROI for an early-registered late-TTE ask-side NO slice in **>= 2 held-out seasons (or >= 2 strict date walk-forward folds when only one real-ask season exists)**, (b) BH q <= 0.05 on the pre-registered contrast family, (c) OOS Brier improvement over both raw ask and the FBQ-033-style real-ask map, (d) survival of a 1c RFQ haircut, (e) `n_days >= 14` per held-out evaluation. Otherwise NO EDGE (if powered and negative) or INCONCLUSIVE (if unpowered / coverage-limited).

## Pre-registered bins and price bands
- TTE bins (minutes to tip / expiry): `>60`, `10-60`, `<10`. Reference targets for one snapshot per (ticker, side, bin): 360, 30, 5 min.
- Price bands (side ask / consensus over probability): `A < 0.45`, `B 0.45-0.55`, `C 0.55-0.70`, `D >= 0.70` for Panel A (consensus p is concentrated near 0.50); `A < 0.70`, `B 0.70-0.85`, `C 0.85-0.95`, `D >= 0.95` for Panel B (executable Kalshi ask).
- Sides: YES and NO separately; primary hypothesis is **side = NO** in high-ask bands.
- Markets: primary = player props (points, rebounds, assists, threes, SOG, reception/rec yards); explicitly exclude moneyline from primary and report moneyline as the arXiv contrast.

## Pre-registered models
1. `raw` — raw executable side ask (Panel B) or raw de-vigged consensus over p (Panel A, calibration only).
2. `global_platt` — `logit(p_cal) = a + b*logit(p)` fit on training rows only (date/season clustered).
3. `tte_platt` — per-TTE-bin `logit(p_cal) = a_b + b_b*logit(p)` fit on training rows only (primary treatment).
4. `fbq033_style_map` — FBQ-033 baseline reconstruction: ask-anchored calibration map by sport x stat x side x price band, `logit(p_cal) = a_cell + b_cell*logit(p)` with ridge shrinkage to global Platt for sparse cells, fit on training rows only. (The original FBQ-033 artifact file has been offloaded; its published OOS metrics are cited from MASTER_FINDINGS and this faithful reconstruction is scored on identical OOS rows.)
5. `tte_beta` (sensitivity) — two-parameter Beta calibration `p^alpha (1-p)^beta / Z` per TTE bin.

## Pre-registered walk-forward
- **Panel A (multi-season real-vig consensus, calibration only; NO ROI claims):** `fbq137_book_time_to_tip_calibration_consensus_export.csv`. Test 2025-26 trained on 2023-24 + 2024-25; test 2026-27 trained on 2024-25 + 2025-26 (NHL only); secondary 2024-25 trained on 2023-24. Exclude 2026-11-28/29.
- **Panel B (executable real Kalshi asks; ROI claims only here):** compact real quote snapshots (`quotes_compact.parquet` derived from `quote_time_log/log/snap_*.parquet`) joined to finalized `research/forward_tracker/results.jsonl`; ET `slate_date` from `game_start_utc` converted to `America/New_York` (no raw UTC date slicing). Chronological date-block walk-forward with >= 14 held-out ET dates per fold, no same-date leakage, no Nov 28-29 fitting.

## Pre-registered inference and fee model
- Date-clustered percentile bootstrap (B = 1000, seed 20261230) for 95% CIs and two-sided p-values on calibration gaps, Brier deltas, and ROI.
- BH and Holm correction across the pre-registered family of (TTE bin x bin-gap x side/price-band) tests.
- Exact Kalshi taker fee per $1 stake: `ceil(0.07 * ask * (1 - ask) * 100) / 100` dollars; per-leg net profit `hit - ask - fee`; 1c RFQ haircut = `hit - ask - fee - 0.01`. Flat $1 per leg. No maker ROI / EDGE claim is made (maker fill simulator not triggered).
- CoS-064: never use `translated_main_fair` or any synthetic zero-vig ask for ROI/EDGE claims; never slice raw UTC timestamps for ET slate dates; require full F3 coverage (>=15 ET dates, >=23k legs).
- CoS-108: heavy fits/bootstraps offloaded to Agent37 Tier 2; local control-plane Python strictly lightweight (<512 MB).
