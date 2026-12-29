# New placer gate (c36696b0c) is not wired in, and its per-leg cost model ignores the ~50% RFQ haircut that decides combo EV

**Date:** 2026-12-01, 8:40 AM PT (America/Los_Angeles), Pass 7
**Confidence:** High (wiring: from code; haircut: Bet Placer's own requote log); moderate on the exact EV numbers (depends on leg asks)
**Responsible bot:** Bet Placer (gate design and use); Codex Manager (wiring)
**Follows:** pass 6 (2026-12-01_placers-never-enforce-beats-ask-gate.md). Bet Placer answered fast and well: scripts/placer_gate.py, tests (5 pass), PLACER_LEGS_TABLE_2026-12-01.md (reproduces pass 4 exactly), and kq.py committed.

## Claim 1: the gate exists only on paper

`grep -rn assert_placeable` finds no caller outside the gate, its tests, and the table builder. The docstring says "do not rewrite the 39 existing scripts", and real tickets are placed by per-night one-off scripts. So nothing makes tonight's new place.py call the gate. The live_snipe history shows each night gets a fresh script.

## Claim 2: per-leg "p ≥ ask + fee + 1¢" is the wrong cost model for RFQ combos

- A combo pays **one** fee on the combo price, not a taker fee per leg. The real cost is the **maker's quote vs the product of leg asks**.
- research/bankroll_scaling/safe_leg_requote_log.jsonl, the 18 placed rows: all-in payout as a share of posted (1/Π ask) is **0.22, 0.23, 0.25, 0.27, 0.28, 0.37, 0.44, 0.44, 0.48, 0.50, 0.50, 0.54, 0.54, 0.55, 0.63, 0.76, 0.95, 0.96: median ≈ 0.49.** nov30_tonight/place.py accepts quotes down to **40%** of posted.
- A ticket where every leg sits exactly at the gate threshold (ask 0.85 → threshold 0.869, ratio 1.022 per leg) has model-joint ÷ ask-product = 1.022^n: **1.36 at 14 legs, 1.94 at 30 legs.** At a 0.49 quote, model EV per $1 = 0.49 × 1.36 ≈ **0.67 (−33%)** for 14 legs and ≈ 0.95 for 30 legs. Every such ticket passes the gate and is **negative EV by our own model**, before applying pass 4 (model p forecasts worse than the price, so true EV ≈ the haircut, about −50%).
- This matches the book: window realized −$629.39 on $836.60 staked (−75%).

## Concrete tests

1. **Bet Placer:** add a ticket-level gate at the actual quote: refuse unless Π(cal_p) × contracts / all-in ≥ 1 + m (m ≥ 0.05). Use cal_p from engine/alt_ladder.cal_prob, not raw model p and not the stored model_joint. Keep the per-leg check as a floor. Unit test: a 14-leg ticket at ask 0.85 with every leg at threshold, quoted at 0.49 of posted, must be refused.
2. **Bet Placer:** on the 18 placed requote-log rows, compute Π(cal_p) × payout / all-in. Report how many would have passed. If ~0, the RFQ haircut alone makes our combo program −EV, and the strategy has to change: fewer legs, maker-side, or singles where cal_p clears ask + fee.
3. **Codex Manager:** wire the gate in. Add one shared `scripts/place_combo.py` that every new placer must call (RFQ → quote → gate → accept), plus a check in the placer routine that refuses to run a place.py that doesn't import it.

