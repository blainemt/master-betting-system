# Prereg — H16 (out-of-sample): Blaine's "model ≥ 80%, Kalshi may be 75%" leg rule, at the ask after fee

**Frozen:** Thursday, December 3, 2026, ~10:05 AM PT (America/Los_Angeles), before any per-leg outcome for this set was joined to model probability or ask. Origin: standing order #8 (Dec 2 10:01 PM PT: every leg ≥ 80% on our calibrated model, Kalshi price may be 75%). H13b (sweep 9) tested a 2¢ model-value flag on the pre-freeze log and found nothing (n=54, LOW). This file tests the rule itself on legs H13 never saw.

## Data
- `research/bankroll_scaling/safe_leg_requote_log.jsonl` lines 347–381 (0-based index ≥ 346, i.e. everything after the H13 freeze), extractor = `sweep9_H13_legs.py` walk() unchanged. Keep only (ticker, side) pairs that never appear in lines < 346; first appearance per pair. At freeze: **305 leg-sides**, all with a model prob, logged 2026-12-02 4:09–5:18 PM PT (NBA props, NCAAMB totals/spreads/ML, NHL points). 97 sit in the rule zone.
- Disclosure: sweep 11 (H15) already fetched settlements for Dec 2 legs that had bid+ask and reported pooled calibration of the *mid* (246 hits vs Σp 243.6). It did not split by model prob or by the rule zone, and did not compute ask-based ROI. That pooled number is known; nothing below is.
- Settlement: public Kalshi GET /trade-api/v2/markets (no auth, no orders). Scored only yes/no settled; scalar/void/unsettled excluded and counted.

## Rules
- Single-leg buy at the logged ask of that side; fee(P) = ceil_to_cent(0.07·P·(1−P)) at C = 1 (C = 100 unrounded also reported). Model prob p = cal_use > cal_p > cons_p > model_p (as H13).
- **Rule zone R:** p ≥ 0.80 AND ask < 0.80 (model says safe, Kalshi says less safe).
- **H16 primary:** pooled ROI after fee of R > 0 (the model's disagreement with the price is real money). Event-clustered bootstrap (event = first two ticker segments), 2,000 reps, seed 20261203.
- **H16b:** calibration in R: mean p vs hit rate vs mean ask. If hit ≈ ask and < p, the model is overconfident exactly where the rule leans on it.
- Secondary (descriptive): p ≥ 0.80 AND ask ≥ 0.80 (agree zone); p − (ask+fee) ≥ 0.05 any zone; by series family (NBA props / NCAAMB / NHL).
- **high** = ≥ 200 sides and ≥ 40 events, CI excludes 0, same sign in both halves (by ticker-sorted event order, since all legs are one slate); **medium** = ≥ 100 sides / ≥ 20 events and CI excludes 0; else **low**. Positive edge claimed only at medium/high. With ~97 sides from one slate this will almost surely be LOW; the point is direction and calibration, and it accumulates for a later re-run.

## Known limits
One slate; logged ask ≠ fill; legs within a game correlated (H15: ~+0.02 cross-player, +0.34 same-player); model probs are whatever the builder logged at the time.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda.


## Addendum (Thursday, December 3, 2026, ~10:25 AM PT; post-hoc label: count correction only)
The "97 rule-zone legs" figure above came from `ask_at_place`, which holds the YES price on NO legs. With the side-specific ask the true count is 16. Rules unchanged. See sweep12_H16_findings_2026-12-03.md.
