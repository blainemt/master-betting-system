# Round 136 preregistration — NHL exact settlement and start recovery

Commit this file and COACH_PROMPTS.md before requesting or inspecting any new settlement or game-start outcome. Paper only; read-only public GET requests only, no credentials, orders, RFQs, tickets, or account endpoints.

## Scope and hypothesis

On the exact nine uniquely schedule-matched and two-sided sized NHL total 5.5 contracts selected in round 135's amended November 3, 2026 discovery protocol, recover official Kalshi final settlement, and independent evidence of actual game start. Test both YES and NO for nonzero fee-adjusted return; a positive or negative direction is possible. This is a selected, exposed one-slate market baseline, not a goalie-news feature, independent validation, fill, or promotion test. The fixed cohort is reconstructed verbatim by the round 135 script's unchanged price and schedule criteria, without reading additional outcomes during cohort selection.

## Sources and split

Only the round 135 fixed quote and NHL scheduled-start sources and nine exact tickers; read their already-existing exact local settlement files. Permit a public official Kalshi market-by-ticker GET, including official historical market-by-ticker GET if current endpoint says absent; save minimal raw exact-ticker market responses to this round, no unrelated markets. Permit official NHL game-by-id boxscore / play-by-play GET for matched Nov 3 games, plus original local schedule, to look specifically for actual puck drop. Use no additional games or endpoints. Report URL, HTTP status, retrieval UTC, and SHA256; non-200 or unavailable is missing. Network access, reschedules, mutable endpoints and retrospective retrieval may limit custody.

Discovery: November 3 2026 PT only. Parent Firecrawl validation: Nov 16–23 2026, not used. Sealed forward Nov 25–Dec 21 (NFL weeks 13–16), current 2026–27 season outside parent discovery/validation, H_SPREAD forward pool, PREREG_R18F_NFL_QBREC and any other protected holdout remain unread; no source scan over later dates. No MLB test or prereg.

## Fixed guards

For each quote, reconstruct all R135 amended selection guards, exactly 5.5 greater, active, unique event, capture strictly before independently matched archived scheduled start, positive sized two-sided noncrossed quote, NO ask = 1 − YES bid and consistent with stored NO ask. Strict final eligibility also requires (1) an explicit official final YES/NO or equivalent unambiguous venue final status, exact ticker, event, strike and primary rules as recorded at capture, plus explicit settlement timestamp strictly later than quote; and (2) an independent, explicit actual start/puck-drop timestamp after quote, from the official NHL game record. A date, scheduled start, period-relative clock, generic last-update time, or finished score is not an actual start timestamp. Missing or ambiguous values exclude. Never derive a venue result from an outside game score. Current API retrieval after the fact cannot prove quote custody or fill, so even eligible observations remain indicative discovery.

List all nine tickers and sequential reasons for exclusion. For contract rules, require exact equality, including overtime/shootout; no substitutions or inference. Preserve response hashes; truncate outputs and avoid account data. If official historical endpoint is inaccessible or actual puck-drop timestamps absent, report missingness and unscored metrics, not zero performance.

## Scoring and inference

For each of two preplanned directional economic slots, n, distinct games and dates; ask, hit rate, ask calibration mean(ask−outcome), ask Brier and log loss, profit per unit = outcome−ask−0.07*ask*(1−ask), ROI = sum(profit)/sum(ask+fee). +1 cent stress changes ask and recomputes fee, excludes price ≥1. Fixed-seed 5,000 game-cluster percentile bootstrap CIs for profit and ROI where n≥2. Date-cluster inference requires at least 20 dates. Two-sided centered game-bootstrap p is only calculated with ≥20 games and ≥20 dates; otherwise p=1 for bookkeeping and inferential p/q are unavailable. Apply BH and BY q=.10 over m=2 planned YES/NO slots, including non-estimable slots as p=1; print the total actually estimable and disclose broader adaptive search. A discovery result cannot be promoted, even if positive. Model vs ask LL/Brier/calibration unknown without custodied model forecasts; distinguish proxy fee from actual contract fee rounding.

Report 75–<85%, 85–<95% independent graded forecast legs, round-created ≥750x paper constructs, authenticated maker prices, +EV, settled and hits; 750x/1000x gross break-even probabilities .133333%/.100000%. No claim of 99% vs 50% without calibrated prospective evidence and an executable price. A displayed quote does not prove a fill.
