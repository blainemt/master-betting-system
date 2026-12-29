# Sweep 6 findings — chalk combo quotes vs leg mids (H9), plus T-B game-count check

**Written:** Tuesday, December 1, 2026, ~10:20 PM PT. Prereg: `prereg_2026-12-01_sweep6_H9_chalkcombo_mid.md` (frozen ~10:05 PM PT, before mids were computed). Script: `sweep6_H9_mid.py`; per-combo output: `sweep6_H9_results.json`. Data: 25 quote-only RFQs from `RFQ_LADDER_2026-12-01.csv` (8:02–8:08 PM PT Dec 1, NFL Dec 3–8 legs). No fills, no bets.

## H9 result — no edge. Verdict per frozen rule: "maker prices at/under mid".
- **High band (every leg ask 0.90–0.985), n=19 combos (10/25/40 legs):** quote cost vs product of leg MIDS: median R_mid = **0.344**, 0/19 above 1.0 (range 0.23–0.74). Same quotes vs product of leg ASKS (re-read now): median **≈1.0** (0.84–1.08).
- **Mid band (asks 0.80–0.90), n=6:** median R_mid **0.30**, 0/6 above 1.0; vs ask-product 0.16–0.92.
- Meaning: makers quote chalk combos at about the **product of the legs' asks**, not their mids. The earlier "1.09–1.26× the ask product" only looked good because it was compared with asks *plus single-leg fees*. Against mids, a 40-leg chalk combo costs about **3× the mid-implied fair** (≈2.9% per leg). Leg mix (high band): NFL anytime-TD NO 202, spread NO 123, receiving-yds NO 90, totals 125, rushing-yds NO 39 — mostly wide-spread NO props.
- **Net edge after fees: none.** Confidence: LOW (one session; mids read ≈2 h after the quotes; a mid is not the true probability).

## Practical rule (testable, handed off)
On RFQ combos the buyer effectively pays the **ask** of every leg. So each added "safe" leg costs its own half-spread: a 0.93/0.97 NO prop costs ~2% of EV vs mid; a 1¢-wide main spread/total costs ~0.5%. When adding 90%+ safe legs (Nov 28 order), prefer legs with the tightest bid/ask (main ML/spreads/totals) over wide NO props, and log leg bid/ask with every requote so this can be scored with fills.

## T-B (distinct games, prereg in LARGE_PARLAY_PRICING.md): FAIL
40-leg chalk combos, net ratio vs ask-product: 4 games 1.147 / 1.145; 8–12 games median ≈1.165. Difference ≈ +0.02, under the prereg +0.15. Spreading legs across more games did not change pricing (n=10, 2 sessions within minutes; LOW).

## T-A note
Mixed-band tickets (asks 0.20–0.45) all hit the maker payout cap (≈230–2,000×) regardless of 10/25/40 legs, so a clean 750× ladder point was not produced. The 10-leg probe quoted 714× paid 0.068 of the ask-product payout after fees — consistent with heavy markup on long-shot combos (1 session).

## Still open
- H9b outcome scoring after Dec 8 PT (per-leg hit rate of the high-band legs vs ask and mid).
- H4/H7/H8 NCAAB interim look after Dec 7 PT; ROI after Dec 14 PT.
