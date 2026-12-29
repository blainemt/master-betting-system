# Head coach: the selection warning did not become a receiver forecast

Round 130 found a striking QB-feed association in only 21 exposed validation games, with no verified availability, venue settlement or usable native price. That was a warning about selection, not a model improvement. This round's drill asked whether recent QB role loss also warned of missing receiver rows. It did not clear the precommitted gate; the next drill should obtain timestamped availability and snap participation, then freeze a disjoint prospective native-ask test instead of tuning another cut on these same games.

**Verdict: NOT_GO for this historical development gate; NEEDS_FORWARD_DATA for priced YES/NO tests.** High confidence that the stated gate failed; low confidence about the size or sign of any real effect. No forecast or trading rule is promoted. The [coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed in `d11723083` before testing.

## Receiver feed-selection endpoint

For each team-game, the QB and receiver are their team's respective prior-three-game passing-attempt and target leaders, required to appear in all three previous weekly frames. Compare the probability of the selected receiver having zero or multiple current weekly rows when the selected QB handled less than half of prior-game team passing attempts versus at least half. This measures feed presence only: a missing row is not necessarily a scratch, void or loss. The selection and denominator conditions are inherited from round 130; in particular, an existing current team frame is required, a postgame selection condition.

| Exposed development period | QB low share: missing / team-games (physical games) | Higher share: missing / team-games (physical games) | Difference, 95% game-cluster CI |
|---|---:|---:|---:|
| 2023 discovery | 2/6 (6), 33.33% | 17/342 (210), 4.97% | +28.36 pp [−6.02, +74.55] |
| 2024 validation | 1/10 (10), 10.00% | 25/340 (212), 7.35% | +2.65 pp [−9.57, +26.63] |
| 2025 validation | 2/11 (11), 18.18% | 21/334 (209), 6.29% | +11.89 pp [−7.49, +38.94] |
| Pooled validation | **3/21 (21), 14.29%** | **46/674 (421), 6.82%** | **+7.46 pp [−6.89, +25.02]** |

The same game may occur in both exposure groups for its two teams. Validation had only 21 low-share team-games and 21 distinct games, below the preregistered 100 and 50 minimums; its interval includes zero. Centered game-bootstrap two-sided p=0.3492, local BH q=1 and BY q=1 over three planned slots: **one historical test run, two economic tests unrun with p=1**. The test family does not correct the wide adaptive search on this archive. In 10,000 resamples, 24 discovery and one 2024 draws had an empty exposure group; none did in 2025 or pooled validation. All selected receiver missing rows were zero-row cases, not duplicate rows. The selected cohort includes 1,720 team-games across 2021–25; its upstream filters exclude 223 invalid prior identities/volumes and 295 cases without an eligible QB or receiver from 2,238 post-warmup team-games. See R130 for complete construction. Cluster intervals keep the selected cohort fixed and do not resolve repeated teams, slates, source revisions or selection bias. The 2023–25 data were repeatedly exposed previously and are not prospective confirmation.

[Study and results](study.py), [numerical output](results.json), [independent count reconstruction](verification.json), and [coverage audit](coverage_all.json) are in this round. The separate verification script matched all group counts and distinct-game counts in each period, but did not independently reconstruct the underlying selected-player histories or bootstrap distribution. [Manifest](prior_reports_manifest.json) records 663 top-level round reports read.

## P4/P5 coverage

As of Nov 30 5:27 PM PT, a metadata-only recheck found pregame-named files in both streams for all 13 games in the archived Nov 26/29 schedule, with no pregame-file modification time at or after kickoff. Thanksgiving games had 4, 6 and 7 empty half-hour bins of 12; Sunday games had 3 or 4. These are **coverage warnings**, not proof of an outage: bins are phase-sensitive, the schedule may be incomplete or revised, and file names and mtimes do not prove usable prices, quote size, fills, file provenance or continuous coverage. Both streams overlap and are not independent tests. [P4](../../../../grok_work/edge_hunt_2026-11-22/NO_COMBO_SCALEUP.md) and [P5](../../../../grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md) retain their original eligibility and settlement rules; preserve at least the Dec 22, 08:00 PT embargo. Protected payloads, selections and outcomes were not opened. See [warning](COVERAGE_WARNING.md).

## Market and parlay readiness

No independent model forecast was matched to a timed, sized native ask and final compatible venue settlement. NFL player-prop model versus ask log loss, calibration, paper ROI after fees and +1¢ stress are **unknown**; neither YES nor NO economic endpoint was run. Newly graded independent 75–<85% / 85–<95% legs: **0 / 0**. This round built **0** ≥750x paper tickets, obtained **0** authenticated maker prices, and settled **0** tickets with **0** hits. Day-wide totals, model joint probability, payout and fill haircut are unknown. Before fees, 750x and 1000x require 0.133333% and 0.100000% win probabilities respectively; the gap to a calibrated joint chance is unknown.

Previously exposed mixed-sport selected-leg context, not a new result: Nov 13–15 n=473, model/ask log loss 0.375/0.313 and hit/model/ask 89.6%/79.8%/90.6%. The shared scoreboard was already staged with concurrent lanes' changes, so this round's [scoreboard entry](SCOREBOARD_ENTRY.md) is preserved locally without modifying their staged work.

[OURS, OPEN; archive-wide novelty unverified] A QB role-share collapse may make a both-players-observed cohort unrepresentative even if receiver feed absence has no measurable shift. Falsify prospectively with frozen player identity and role features, timestamped active/snap records, all eligible players including inactive and zero-target participants, same-game-clustered results, venue-specific voids and priced YES/NO endpoints. The present study neither proves nor refutes it.
