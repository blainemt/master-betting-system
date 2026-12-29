# SLQ-005: Required-edge frontier for $10 -> $1M

**Verdict: NO EDGE (target spec).** The study does not claim an edge. It quantifies the edge required after observed drag.

## Strongest counterargument
RFQ drag compounds with ticket size. In this run the measured RFQ sample is forward-only and short; therefore the long-rung results are targets, not evidence that a model can achieve them. Any rung requiring more than 5 pp per leg is outside the tested plausible grid and should be treated as dominated.

## Data and validation
RFQ fit rows: 181; OOS rows: 160; dates: 2026-10-21 to 2026-12-16 (21 days). Nov 28-29 were excluded. The leg panel has 53829 rows from 2026-10-28 to 2026-12-16 and only 2026-27 Oct-Dec, so it is not a full-season primary window. Full-season FBQ-048 folds are used only for the specified low/high correlation stress. RFQ/ticket evidence begins Oct 21 2026 and cannot establish EDGE.

## Drag table
|Rung|Target multiple|OOS n|OOS days|Drag ratio|95% date CI|Dates|
|---|---:|---:|---:|---:|---|---|
|singles|1.0|0|0|1.000|[1.0, 1.0]|None to None|
|2-5x|3.2|6|4|1.000|[1.0, 1.0]|2026-11-21 to 2026-12-16|
|10-50x|22.4|20|7|0.856|[0.6974933461090298, 0.9644852920366277]|2026-11-20 to 2026-12-16|
|100-1000x|316.2|73|13|0.417|[0.3895479086897549, 0.4631885724654328]|2026-11-21 to 2026-12-16|

The singles row has no RFQ drag observations and uses ratio 1.0 plus the separate taker-fee schedule. Any row with fewer than 14 OOS dates is **TOO SHORT** and cannot support EDGE.

## Frontier interpretation
The JSON contains every rung x sizing x tickets/day x horizon x rho cell. `e_for_10pct_reach_1m_pp` and `e_for_50pct_reach_1m_pp` are first grid points, not interpolated claims. Cells with null thresholds did not reach the target by +6 pp. Flat $1 is normalized to the $10 starting bankroll; Kelly uses a shrunk estimate combining the scenario edge with the FBQ-057 realized edge reference.

## Gap To Measured Edge
|Rung|Reference cell|Required e for 10%|Gap vs FBQ-057|Gap vs SLQ-002|
|---|---|---:|---:|---:|
|singles|kelly_0.1, 20/day, 5y, rho_low|None|None|None|
|2-5x|kelly_0.1, 20/day, 5y, rho_low|2.000000000000001|3.080646326800001|1.3511904762000009|
|10-50x|kelly_0.1, 20/day, 5y, rho_low|2.500000000000001|3.580646326800001|1.8511904762000009|
|100-1000x|kelly_0.1, 20/day, 5y, rho_low|3.5000000000000018|4.580646326800002|2.851190476200002|

## Measured-edge sources
|Source|Measured edge pp|Interval / qualification|
|---|---:|---|
|FBQ-057|-1.08|[-5.3534, -3.7201] (mean realized edge -1.08 pp; realized post-fee ROI -4.57%; CI is ROI, not directly edge)|
|SLQ-002 broad stream|0.65|[-1.5534, 3.1217] (broad prior edge estimate; 12 dates, TOO SHORT for EDGE)|

## Confidence and recommendation
- **High confidence:** measured studies do not establish positive edge; FBQ-057 reports realized edge -1.08 pp and post-fee ROI -4.57% with negative clustered ROI intervals.
- **Moderate confidence:** exact fee treatment, chronological construction, and the qualitative conclusion that long tickets amplify drag.
- **Low confidence:** rung-specific RFQ drag and all $1M probabilities; RFQ has fewer than 14 usable dates in some slices and the leg panel is forward-only.
- **Unknown:** a full-season RFQ/ticket drag surface and the true attainable per-leg edge.

**Recommendation:** treat 10-50x and especially 100-1000x rungs as dominated unless a pre-registered model demonstrates the required edge with a full-season walk-forward; singles and 2-5x are the only non-dominated target rungs, not proven opportunities.
