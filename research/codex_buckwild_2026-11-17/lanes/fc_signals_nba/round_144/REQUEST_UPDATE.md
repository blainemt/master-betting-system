# Collection handoff for the existing F3 study

Do not start an additional cohort while this lane has unscored frozen cohorts. The existing round-139 extension starts Dec 22; preserve its unchanged dates and all parent gates. Authorized collector owners should capture, for every scheduled NBA game and failed or successful poll at 90, 30 and 5 minutes:

1. Versioned source response bytes, digest, source event IDs, team-side definitions, ticket and money percentages, correction history, publication and receipt clocks, and extraction-completion timestamp. Preserve failures, retries and original revisions.
2. Versioned decision-time schedule and start changes; require a unique exact game and economic side. Record ambiguous and unmatchable cases rather than deleting them. A close-only backfill cannot substitute for a 30-minute contemporaneous split.
3. Original independently timestamped unsuspended native Kalshi books on both sides, exact market ticker and terms, bid, ask, displayed ask size and exchange/local clock uncertainty; observation at most 60 seconds before decision and after the signal. Report missing/stale/zero-depth prices and account for DNP, void, overtime and other settlement rules. A displayed ask and size do not prove an actual fill.
4. Freeze model forecast inputs and receipt hashes before outcomes. Later retain official final game and contract settlement data and distinguish voids and corrections. Keep all Nov 25–Dec 21 holdout data sealed until its governing embargo ends.

Preserve Firecrawl budget and live credit floor. This request is lane-local because this round is explicitly limited to its own directory and allowed append-only logs; it does not claim collection has occurred.
