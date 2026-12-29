# Sweep 10 findings — H14: how Kalshi combos settle when a leg is DNP / scalar

**Written:** Wednesday, December 2, 2026, ~6:05 PM PT. Prereg: `prereg_2026-12-02_sweep10_H14_void_legs.md` (commit 228ff36f0, before fetch). Scripts: `sweep10_H14_fetch.py`, `sweep10_H14_analyze.py`. Public Kalshi GET /markets only: 354 of 444 logged KXMVE tickers returned (the other 90 were probably RFQ-only/never created), 4,655 legs.

## Result
- **Rule (leg markets' own rules text, verbatim):** "If a player is inactive, or active but never takes the court, the market settles to a fair price." DNP legs finalize as `result=scalar` with `expiration_value` "Confirmed DNP" or "Cancelled" and a `settlement_value_dollars` (e.g. Kyrie Irving 3PT 6+ settled 0.12).
- **The combo inherits that value multiplied in. It is not voided, and it is not a loss.** Clean case: `KXMVECROSSCATEGORY-S20262DPLG2GD2OPEYEIH-QOQU5M375` (Oct 29, 17 legs, 0 allowed misses). Dejounte Murray REB 2+ was DNP and settled scalar at **0.90**. The other 16 legs all hit, and the combo finalized `result=scalar` at **0.9000** per contract, i.e. 1 × 0.90.
- Consistency: **26/26** finalized combos holding a scalar leg are explained by this rule. 25 settled NO, and every one of them had at least one other leg that lost. One settled scalar as above. There were 0 contradictions.
- The combo's own MVE `rules_primary` is empty, so the leg rules plus the observed settlement are the evidence.
- **Confidence: MEDIUM.** The rules text and 26/26 are consistent, but there is only one clean all-others-hit case. NO-side scalar legs (presumably 1 − value) have no clean case yet.

## What it means
- A ruled-out player left in a ticket (the Towns case, Dec 2) does **not** kill the ticket. That leg pays its "fair price", roughly where the market sat before the news. The payout shrinks by that factor: a 0.60 leg cuts the payout to about 60%, and a 0.95 safe leg barely changes it.
- It is **not** a free option either. Kalshi sets the fair price, not the buyer's ask, so a DNP leg still costs its spread and fee. Sweep 7: DNP props settle at about the pre-news mid.
- **Live now:** 16 logged combos hold `KXNBAAST-26DEC02NYKMIL-NYKKTOWNS32-2/-4` (now `inactive`; last 0.60, bid 0.44 / ask 0.99). Expect a scalar settlement on that leg. If the other legs hit, those combos pay out × that value, not 0. Re-check after settlement.
- No edge after fees is claimed. This is a settlement rule for Bet Placer's leg checks and ticket EV math: model a DNP risk as "payout × fair value", not "ticket dead".

## Addendum: Towns re-check (Wednesday, December 2, 2026, ~8:05 PM PT; observation only, no new claim)
- KXNBAAST-26DEC02NYKMIL-NYKKTOWNS32-2 finalized `scalar`, "Confirmed DNP", **0.96**. -4 finalized `scalar` at **0.61**. Last trade before the news was 0.60, which fits sweep 7's finding that DNP legs settle at about the pre-news mid.
- None of the Dec 2 combos holding a Towns leg can produce a second clean case. 23 are finalized NO, each with at least one other leg missed. The 13 still active already have 1 to 6 misses, so they will also be NO unless misses were allowed. H14 stays **MEDIUM**, with 1 clean case.
