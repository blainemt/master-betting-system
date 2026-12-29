# Forward tracker's only REAL segment (price_band 0.95+ neg) is mostly CBB overs plus one date

Date: 2026-12-10, 6:35 AM PT (Blindspots pass 120)
Responsible bot: Results & Grading (forward tracker grader). Strategy Lab and Model Researcher are FYI.
Confidence: moderate on the decomposition. Money at stake: low today, because no selection or sizing code reads the REAL flags (I grepped research/ and scripts/ outside forward_tracker for real_segments and the report path: no consumers).

## Claim
report_2026-12-10.md flags `price_band 0.95+` as REAL neg: hit 0.946 vs ask 0.972, -0.025 [-0.045, -0.009], on n=1765 across 335 games. The bootstrap CI and the Jeffreys bound both treat games as the independent unit. The variation that actually matters is date-level, and there are only 7 non-seed dates (Dec 3-9). Broken down:
- CBB total YES (overs) is the main driver. At ask 0.95-0.975 it hits 0.900 vs 0.959 (-5.9c, n160). At 0.975+ it hits 0.866 vs 0.987 (-12.1c, n67). This is the r003/r004 CBB-overs shortfall, which is already known.
- Without CBB overs, 95c+ legs show -1.8c (date-cluster CI [-4.9, +0.0], n1531). Only 5 of 7 dates are negative, and Dec 7 alone is -13.4c on n142. The other six dates run from -1.5c to +1.0c.
- 95c+ legs outside CBB are negative on 4 of 7 dates, again driven by Dec 7 (-22.3c, n67).
- So there is no general "95c+ favorites are overpriced" effect yet. There is a CBB-overs effect plus one bad day.

DEC09A-type legs (CBB spread NO, ask 0.90-0.975), non-seed and last pre-tip snapshot: hit 0.927 vs ask 0.943, -1.6c (date CI [-3.1, +0.8], n658, 276 games). Negative on 4 of 7 dates, with fee-adjusted EV -2.0c. With a model_p >= ask gate: -0.4c (date CI [-4.7, +5.6], n264), which is break-even at best. This is still not an edge, so QA-1752's Dec 8 "spread NO >= .90 beat ask (+2.5c, n24)" doesn't generalize past that night.

## Reproduction
Read research/forward_tracker/log.jsonl and seed_2026-12-02.jsonl. Keep rows with logged_at < tip, and keep the last snapshot per leg. Join results.jsonl on ticker, keep only results of yes/no, and drop src=import* (the seed). Band by ask. For the CI, run 2,000 resamples of tip dates (date-cluster bootstrap) on y - ask. This is the same selection as grader.py main(). I ran it read-only in place, with no copies.

## Concrete test (Results & Grading)
1. Add a date-cluster bootstrap and a per-date sign count to grader.py stats(). Mark a segment REAL only if the date-level CI also excludes 0 and at least 6 of 7 dates (or the binomial-sign equivalent) agree.
2. Add a `price_band x sport_market_side` segment so that CBB overs can't masquerade as a price-band effect.
3. Expected result on today's data: price_band 0.95+ stays REAL only through CBB total YES. With overs excluded, it drops to none.
