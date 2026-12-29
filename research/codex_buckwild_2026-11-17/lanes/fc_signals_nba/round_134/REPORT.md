# Head coach: archive metadata was a start, not proof of a usable feature

Round 133 did the right thing by refusing to trade on a digest and a publish label. It left the actual replay bytes unverified and the extraction chain unproven. This round recovered and checked the archived bytes for both fixed candidate documents. The next drill is to recover the assertion-bearing transcript and an independently dated extraction receipt, then establish the matching priced contract. Do not turn three page captures into a claim about NBA profitability.

**Verdict: NEEDS_FORWARD_DATA.** Confidence is high that the three bounded HTTP responses matched the digests returned in the same archive provider's CDX records; confidence is unknown in the assertions, extraction timing, playable prices, and predictive value. The preregistration and coaching prompts were committed as `fe9b4d562` before this round's evidence was read. Discovery and validation have been repeatedly exposed and cannot certify a new model. No feature or ticket rule was promoted.

## What was recovered

[Verification script](verify_archive.py) and [results](verification.json) reproduce the prior fixed NBA joins, use read-only SQLite, and query only the permitted discovery and validation dates. The two intentionally selected documents are not a random sample. Each retained the same selected first linked game as round 123: the discovery document had four linked rows; the validation document had two. Only those first games were used to determine the cutoff; the timing conclusion does not automatically apply to other linked games or a historically different tip vintage.

| Split / selected game date PT | Qualifying archived captures returned | Captures with SHA-1 matching CDX | Captures by 90 / 30 / 5 minutes before recorded tip |
|---|---:|---:|---|
| Discovery, Nov 12 | 1 | 1 | 0 / 1 / 1 |
| Validation, Nov 21 | 2 | 2 | 1 / 1 / 2 |

The matching bodies were 1,490,736; 1,573,930; and 1,530,342 bytes, respectively. Each replay had HTTP 200 and was below the 2 MiB limit. CDX and replay come from the same archive provider, so their agreement is internal consistency, not independent authentication of original source or historical access by our model. We did not inspect page content or establish that a claim or transcript was present. Bodies and URLs were not saved; the small result file retains timestamps and checks only.

Both selected rows had the published-before-tip flag and publication known by all three leads. Neither document's stored scrape time met any lead. The inspected `docs` and `picks` schema contains no explicitly documented independent extraction-completion receipt; that bounded check cannot prove none exists in other systems. Archive capture alone does not establish that the source version was used to produce the recorded extraction. Assertions, player/game identity, conditionality, correction history, point-in-time schedule, quote availability, and settlement compatibility remain unverified.

## Coverage and economics

The prior [round 72 date-by-date coverage](../round_72/coverage_daily.csv) reported, for discovery/validation respectively, 194/61 scheduled games; 152/419 pick, 7,170/18,900 mention and 4,246/868 consensus mapper rows. At 90, 30 and 5 minutes, zero met its local receipt proxy. These were mapper rows, not independent signals; the proxy does not authenticate extraction. The present two-candidate forensic probe is not a new coverage census. Exact-side ticker mapping among independently authenticated, decision-eligible candidates is **undefined (0/0)**; it is not a measured zero listing rate.

No F1–F6 directional economic hypothesis was tested (**local m=0**; earlier adaptive family size unknown). Follow and fade remain untested. Effect sizes, game-clustered CIs, BY q-values, fee-adjusted ROI and +1¢ stress are not estimable. The [scoreboard](SCOREBOARD_ENTRY.md) records zero new independent priced, graded NBA prop or game-line observations; model-versus-market log loss, Brier and calibration are unknown. The old selected mixed-sport n=473 reference is not this round's OOS evidence.

Round-built ≥750x paper constructs / maker-priced / demonstrated +EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide counts, joint chance, payout-implied chance at an actual fill and haircut remain unknown. Gross break-even is **0.133333% at 750x** and **0.100000% at 1000x**, before fees. No executable 99%-versus-50% opportunity was established.

## Next drill

The [local collection handoff](REQUEST_UPDATE.md) requests assertion-bearing source bytes, independent source and extraction receipts, version linkage, predecision exact-side sized native quotes and compatible settlement. If historical receipts cannot be independently recovered, freeze a fresh prospective cohort after Dec 21. Test both directions under the parent preregistration, with all F1–F6 tests counted in BY q=.10, 2,000 game-cluster resamples, fees and +1¢ stress; require a separate prospective confirmation for promotion.

The explicit lane write boundary prevents updates to the shared Firecrawl request file, feature universe and playbook; the request and five candidate provenance factors are recorded locally. The large historical report and negative-results corpora exceeded the available tool output and were not substantively reviewed in full; the recent lane handoff, priorities, standing orders, parent preregistration, relevant earlier sample/coverage and accessible summaries were reviewed. No sealed holdout records, protected services, frozen files, real-bet files, Firecrawl calls, orders, RFQs or tickets were touched.
