# SLQ-060: FBQ-517 YES-side recalibration, flow-toxicity, narrow-band routing

- **Verdict: NO EDGE**. Strongest counterargument tested: narrow ask bands and exact fees remove the pooled price-mix illusion; no corrected positive F3 ROI survives the full grid.
- F3 coverage: 65,198 quote legs over 23 ET dates; entry n=26,514, dates=17; ET joins only.
- Historical F1/F2: FBQ-517 M_SIDE_RICH walk-forward predictions were recomputed season-by-season; no historical side-switch ROI is claimed because opposite-side asks are absent.
- Routing grid: 192 tests, BH/Holm applied across the complete grid; best point ROI=+4.447% (n=244, dates=8) and is not an EDGE claim. XRES-033 was checked.
- Maker: reused maker_fill_simulator.py on shadow_sim.parquet; any result with <15 dates is diagnostic only. Verdict confidence: moderate for NO EDGE; F3 dates adequate, maker shadow is diagnostic if <15 dates.

All ROI uses actual real-vig/real-Kalshi asks and exact cent-rounded taker fees. No synthetic ask, live API, bet, database write, or secret was used.
