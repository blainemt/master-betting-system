# Sweep 20: H14b replication of the combo scalar-leg settlement rule (Dec 9 2026)

Prereg: `prereg_2026-12-09_sweep20_H14b_scalar_replication.md` (commit 13be4b5a5, written before the fetch). Script: `sweep20_H14b_scalar.py`. Output: `sweep20_H14b_results.json`. Data: public Kalshi GET /markets, read-only, fetched Dec 9 at about 4:10 AM PT.

## Result
- 587 KXMVE tickers are logged. 328 returned from the API; the rest are probably RFQ-only and were never created. 5,402 legs were fetched.
- 33 finalized combos hold at least one leg that settled `scalar` (DNP or Cancelled), with 62 scalar legs in total: **51 NO side** and 11 YES side.
- **32 of 32** combos with a scalar leg and another lost leg settled NO at 0, as the rule predicts.
- **There is only 1 clean case, and it is the same one sweep 10 found:** QOQU5M375, Oct 29. Its scalar leg was YES at 0.90, and the combo settled 0.90, matching the product rule exactly.
- **0 contradictions in 33 cases.**
- **No clean NO-side case yet.** The rule that a NO leg pays 1 − v is still untested, even though most of our scalar legs are NO legs.
- **Verdict: still MEDIUM confidence.** The pass bar (≥ 3 clean cases including ≥ 1 NO side) was not met. Nothing contradicts the rule.

## Practical note (unchanged from sweep 10)
A DNP leg does not void a combo or turn it into a loss. It multiplies the payout by that leg's fair price. Most of our DNP legs are NO legs (unders), so a NO leg bought at about 0.85–0.95 should haircut the payout by about its own price. This is still unverified for the NO side.

## Next
Re-run `sweep20_H14b_scalar.py` every 1–2 weeks, or after any slate with a DNP NO leg on a combo whose other legs all hit, until a NO-side clean case appears.
