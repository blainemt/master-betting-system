# R1002 assessment registration — protect frozen studies while finding a scoreable real-price cohort

R1001 scored a one-date R247 NHL totals slate, but the full three-date study remains open, no forecast was frozen and no fill was verified. Do not dress up that descriptive score as a winning strategy. Drill: settle actual prospective prices when all applicable study gates allow, and prevent overlap from disclosing another study's sealed results.

## Candidate mechanisms
1. NCAAB short rotations after two games in three days may widen or narrow alt-spread tails relative to the native asks; requires independently dated schedules, as-issued probabilities, quote depth and forward outcomes.
2. Late fouling can distort the relationship between game total and underdog alternate spread; measure a joint against actual maker payouts and rules, not a product of asks.
3. A stale college alt rung may disagree with the main line following a confirmed scratch; timestamp independent news, synchronized asks and depth.
4. In a road-trip finale, an overtime-heavy prior game could shift late-game totals; require pretip minutes and out-of-sample venue quotes.
5. Binary team totals and spread/total inequalities can reveal cross-market contradictions, but sequential quotes, fees and void rules can erase a displayed edge.
6. Player rebound floor overs may be underpriced after a starter's confirmed absence, or the market may overadjust; require contemporaneous independent news and no outcome-dependent selection.
7. Shared schedule shocks may affect cross-game joint prices; an actual maker payout and calibrated dependence are essential.

The college alt-spread fatigue idea is the highest-value prospective candidate under the priority order, but it is NOT opened this cycle: R790/R792/R797 are already frozen with a December 3 noon PT outcome embargo, R223 is sealed until December 11 noon PT, and close-as-many-as-you-open prevents creating another economic cohort without closing an eligible one. Do not claim novelty or feasibility is established. No new economic hypothesis is preregistered and no cohort is captured.

## Fixed assessment, committed before execution

The existence of an overlap between R249 and R251 was observed from their preregs and pregame summaries before this assessment was written. Test it as a **known, exploratory safety finding**, not an independent blind discovery: read only R249 `freeze_summary.json` pregame `game`, `ticker`, and `side` fields and R251 `forward_receipt_summary.json` pregame pair `games` and corresponding side `tickers`, plus their original preregs and reports. Compare exact game and ticker membership, check all paired games map uniquely and that side tickers correspond to R249. Report counts and discrepancies only, without outcomes or bulk market requests. If overlap exists, treat the affected R249 outcomes as sealed until R251's >=100 pairs / >=30 dates and complete-settlement gates (plus any other applicable seals) are satisfied; do not relax R249's own >=30 games / >=3 dates gate. This check does not establish there are no other overlapping seals, verify quote custody or retire either study. Do not fetch market results, read scores, or open protected pools.

Formally report R249 and R251 as WAITING and R790/R792/R797 as WAITING through December 3 noon PT and their original other gates, with no claim that a waiting report is a score or cohort closure. R191/R209/R202/R213/R217, R223, R101/R119, H_SPREAD and R18F remain sealed. No independent R119 schedule audit is asserted. The previous R247 one-date descriptive score remains distinct from a full cohort closure. Zero economic cohorts opened, zero new model promotions.

Read and index each available direct prior `round_N/REPORT.md` below 1002; flag missing report numbers. A mechanical extract and triage can aid review, but must be explicitly labeled not a scientific critique of each round. Keep outputs compact. Report the latest published sport/market model-vs-ask loss, calibration and fee-proxy ROI with exposed-selection limitations; do not present as fresh OOS. Count this round's paper 750x+ tickets and any actual maker prices (no RFQs), joint estimates and hits honestly. Break-even is 0.133333% at 750x and 0.100000% at 1000x before costs.

Disk is below 25 GB: compress only bulky completed round-owned derived files if any without deleting originals; do not touch others' files or active logs. Paper only; no bets, orders, RFQs, market tickets, portfolio API calls, deletion, pushes, or edits to frozen data, preregs, protected services or running loops. Stage only this round's own files; preserve other workers' changes to shared scoreboard.
