# Wave18 W3 — admission harvest

**NOT-READY.** Harvested one additional binary grade, but zero additional fully admitted graded legs or nights. The admitted sample remains nine winning live NBA game-line contracts, two games, October 21 only. No admitted graded pregame or prop evidence. No rule changes.

Refreshed 14,350 historical/current captures from a short read-only master.db transaction, local live scans/finals, and the frozen real-Kalshi archive. Earliest-contract selection and grade-conflict exclusions remain unchanged. W3_harvest.json records all 12 source/night groups, including future/ungraded captures and zero-admission nights, all 33 numeric qualifiers, exact exclusion reasons, source hashes, and grade provenance. Captures from overlapping sources are not independent samples.

The unresolved numeric qualifier was Dennis Schröder points under 19.5, Charlotte at Brooklyn, October 21 (snapshot 22:6). Captured OUR model_p was 0.9009122676420256, Kalshi ask 0.90, gap 0.0009122676420256. ESPN's completed matching event/player box reports 19 points: binary win. Saved the raw free ESPN response as W3_espn_401909836.json with URL, retrieval time and SHA256 in the harvest. This fills a missing research grade only; the prop remains excluded: `Prop requires a starter in the confirmed lineup`. Postgame appearance/starter flags never fill pregame confirmation. Production grades/DB were not modified.

Expanded the forecast search to all 4,347 stored forecasts. Nine ≥89% NFL targets6 study forecasts have existing binary grades on October 15, 18, 25 and 26, but no captured exact Kalshi targets6 contract/ask. They are recorded separately as near misses, excluded from admission counts; no substitute receiving-yards/receptions line, reconstructed ask, or study-to-production model promotion. Other stored forecasts do not reach 89%. Additional outcome downloads cannot repair missing historical price or participation evidence.

Rules: OUR captured model_p ≥89%; 0 < Kalshi ask ≤90¢; model_p − ask ≤15pp, followed by every current production gate. Market mid is never Model %. All NBA rules remain intact. Frozen probabilities are not regenerated using later information. Nine overlapping winning contracts do not establish multi-night reliability.

Validation: 44 tests passed (`tests/test_cal89_wave17_joint.py`, `tests/test_cal89_wave16.py`, `tests/test_parlay_rules.py`); artifact validation checks numeric gates, full-admission decisions, receipt hash and counts. Reproduce with `python3 -m research.cal89.wave18_harvest` (read-only data access; free ESPN request only; writes this worker's research artifacts). Subsequent runs may see new background captures.

Odds API usage: 0 calls/credits by this worker. Latest logged balance at collection: 10,255 (>10k); this is local log evidence, not a paid quota probe. No orders or push. Existing Wave15 neartip PID 140391 remains running; latest capture had no error and PHI@WSH start 23:30 UTC / 4:30 PM PT. Collector configuration/output untouched.

DONE
