# Head-coach review — round 139

Round 139 captured 14 college totals and called them a pilot, but it scored no games and its arbitrary probability shifts were not calibrated. The lane now has four unscored, sealed cohorts. The drill is to stop multiplying hypotheses, use an already-registered collection window, and actually grade the frozen cohorts after their embargoes; a displayed quote is not a fill.

**Verdict: NEEDS_FORWARD_DATA; this round's continuation is a coverage failure.** Round 136's existing protocol allows one capture per date for Dec 1–3 ET; this round attempted Dec 2 using its unchanged selection and forecasts. At **3:20:59–3:21:01 AM PT Dec 1**, the source returned **71 pregame schedule events, 65 date-matched game events, and no date-matched total events**. All 56 returned total events had Dec 1 tickers. Therefore there were **0 candidate games and 0 new settled legs**. This does not show that no total was available at another time, that the hypothesis failed, or that a trade would fill. No model was promoted.

The [coaching board](COACH_PROMPTS.md), [work authorization](PREREG.md), and copied date-adjusted [collector](capture.py) were locally committed as `0e39b1636` before requests. The Dec 1 3:09 AM PT rule prevents opening a new prereg while two unscored cohorts exist; the local `PREREG.md` is explicitly a continuation record, not a new prereg or a change to round 136. This continues a previously registered date; no new cohort, hypothesis or statistical test was opened. Raw compressed responses and timestamped URLs, hashes and candidate counts are in [capture summary](capture_summary.json). All three returned HTTP 200; the independent [verification](verification.json) rehashed them. With zero rows, row and exclusion correctness and event availability were not independently verified. The snapshot of the available API feed is not proof of an executable fill.

## Formal status of existing preregistrations

| Existing pilot | Previously captured games | Status this round |
|---|---:|---|
| [136: close-game totals](../round_136/REPORT.md) | 13 Dec 1 games; 0 new Dec 2 | No outcomes read; the original cohort remains open. |
| [137: mismatch totals](../round_137/REPORT.md) | 20 | No outcomes read; remains open. |
| [138: early-clock totals](../round_138/REPORT.md) | 1 | No outcomes read; remains open. |
| [139: heavy-favorite totals](../round_139/REPORT.md) | 14 | No outcomes read; remains open. |

Counts are separate studies and can overlap; do not add them as independent observations. Each pilot's outcome embargo is **noon PT Dec 5 AND complete settlement of its own eligible contracts**, whichever is later. Their quoted prices and fixed ±0.10 log-odds shifts are not independently calibrated probabilities. Rules, overtime, identity and any void/nonbinary settlement must be authenticated before scoring. These one- to three-date designs cannot pass their own 10-date inferential gate. This is formal status reporting, not scoring or retirement. **New preregs: 0; existing preregs formally reported: 4; economic/statistical tests run: 0.** BH/BY q-values, effect sizes, CIs, calibration, log loss and ROI remain unknown. The local family plans two directional comparisons per applicable pilot; wider adaptive multiplicity is unknown.

## NFL09 and the next drill

The [NWS horizon check](wind_check.json) completed at **3:21 AM PT Dec 1**. Its hourly forecast ended **3:00 PM PT Dec 7**, short of Dallas–Seattle's **5:15 PM PT** kickoff on the previously recorded schedule. That schedule and stadium/roof were not freshly verified, and no kickoff-hour wind, native Kalshi under ask, depth or new economic leg was obtained. The **≥40 unique eligible games and positive one-sided 90% lower confidence bound after fee and +1¢ stress** gate remains unmet. Return when the exact hour is inside the horizon, reverify schedule and roof, and capture native rules and ask; never substitute the preceding hour. No score was accessed.

Round 136's protocol forbids retrying the Dec 2 capture in this run; the recorded zero reflects an early snapshot, not full-day availability. Next, once the Dec 5 embargo and each contract's settlement conditions are satisfied, authenticate and score all four existing pilots, report each side at the original ask and rounded `0.07 × P × (1−P)` fee plus the 1¢ stress, and respect date clustering and multiplicity. Dec 3 collection under the already-registered 136 protocol is possible once for that date before its own cutoff; it cannot turn this short pilot into a 10-date inference. Do not open another lane prereg while two frozen cohorts are unscored or unretired. Do not relabel the old exposed historical wind samples as independent proof.

## Scoreboard and limitations

[Round scoreboard](SCOREBOARD_ENTRY.md): no newly graded NCAAB or NFL legs; model-versus-market log loss, calibration, fee-adjusted ROI and the stressed ROI are unknown. No newly graded 75–<85% or 85–<95% model-probability legs. Round-built 750x+ paper tickets / actual maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**; day-wide counts, calibrated joint probability and fill haircut are unknown. Gross payout break-even chances before costs are **0.133333% at 750x** and **0.100000% at 1000x**; the actual joint gap cannot be measured.

Five new Firecrawl-sourced trends and mechanical era tests were not completed. The credit-floor accounting and catalog write outside the round's allowed paths, so no billed Firecrawl call was made. Historical public splits, MLB stadium wind and verified free sharp closes remain gaps; no [LIT→OURS] claim was confirmed. Five proposed blind spots and a falsifiable original idea appear in the local coaching board; no playbook or shared feature-universe files were edited. The 727 main-loop reports then present were read programmatically, with path-and-content SHA256 `b0ad31d471f79c7f0efedff2c1d361f5b9a921212479034ef12323134b2219fa`; this is file coverage, not an individual critical review.

Paper only; no bets, orders, RFQs or tickets. No sealed outcomes or protected sets were opened, no service was touched, and no existing frozen protocol changed. Local commits only.
