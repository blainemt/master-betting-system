### NBA maker round 130 — stale quote and +1¢ maker classification

| Sport / market | Independent model vs native ask log loss / calibration | Paper ROI at authenticated ask |
|---|---|---|
| NBA player props | Unknown; 0 independent priced model legs | Unknown |
| Other sports / markets | Not studied | Not studied |

NEEDS_FORWARD_DATA. Previously exposed development data, 4,015 distinct decisions / 16 games: 1,531 have a usable first later snapshot within 15 minutes; 2,484 do not. T−2h midpoint bids are marketable at that later snapshot in 25/841 cases, and +1¢ stress is already marketable against the stale initial quote in 1,169/1,313 decisions; neither establishes an actual fill or decision-time book. Zero of four game-level drift tests met the five-game gate; q=1 is bookkeeping. All 32 prospective economic tests unavailable; maker EV and CIs unknown. [Report](lanes/nba_maker/round_130/REPORT.md), prereg `7b52431ee`.

New independent 75–<85% / 85–<95% graded legs: 0 / 0. Round-built ≥750x paper combinations / authenticated maker prices / proven +EV / newly settled / hits: 0 / 0 / 0 / 0 / 0. Whole-day counts, model joint chance and actual fill haircut are unknown. Gross 750x / 1000x break-even 0.133333% / 0.100000%; gap unknown. Previously exposed selected mixed-sport reference n=473: model/ask LL .375/.313, hit/model/ask 89.6%/79.8%/90.6%, not new OOS evidence.
