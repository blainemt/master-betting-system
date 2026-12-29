# Prereg addendum — Sweep 6: chalk-combo quote vs MID-product (RFQ ladder, Dec 1)

**Frozen:** Tuesday, December 1, 2026, ~10:05 PM PT (America/Los_Angeles), before computing any leg mid, and before any leg in these combos has settled (all legs are NFL Dec 3–8 games).

**Data:** research/market_scout/RFQ_LADDER_2026-12-01.csv (quote-only RFQs created 8:02–8:08 PM PT Dec 1 by research/live_snipe/rfq_ladder; no fills, RFQs deleted). Leg lists read from each MVE market's public GET /markets/{ticker} (custom_strike). Leg bids/asks read now from public GET /markets (≈2 h after the quotes; this lag is a stated weakness).

**Observed before this prereg (descriptive only):** every combo built from legs with asks 0.90–0.985 ("high", n=16: T1 high ×3, T2 ×10, T3 high ×6 minus overlaps) was quoted at 0.98–1.26× the product of leg asks net of fees. Question: is that a real edge, or just the maker pricing near the legs' mids (ask product overstates fair cost)?

## H9 — chalk combo quote vs mid-product fair
- For each combo: fair_mid = Π mid_i, mid of the chosen side (NO mid = 1 − YES mid). Cost = quote_best_yes_price + combo taker fee (0.07·P·(1−P) per contract, rounded up to the cent at 1 contract is ignored; report per-contract unrounded and note it).
- R_mid = fair_mid / cost. R_mid > 1 means the quote is cheaper than the mid-implied fair.
- **Verdict rule (frozen):** "candidate structural edge" if median R_mid ≥ 1.05 across the high combos AND ≥ 75% of them have R_mid > 1. "Maker prices at/under mid, no edge" if median R_mid < 1.00. Between = inconclusive. Confidence: at most LOW (one session, 2 h price lag, mids are not truth). Same rule reported separately for "mid" band (asks 0.80–0.90) combos.
- Any leg missing a two-sided book now → combo dropped and counted.

## H9b — outcome check (scored after Dec 8 PT)
- Per-leg realized hit rate of all distinct high-band legs vs mean ask and mean mid (NO props, spreads, totals separately). Each combo's realized win/loss recorded. No claim from n<200 distinct legs beyond LOW.

No changes after outcomes are viewed except as dated, post-hoc-labeled addenda. No bets.
