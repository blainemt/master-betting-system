# Head coach: a checked receipt is useless if nobody shows up at the slot

Round 143 improved verification of retained bytes, but left three frozen studies unscheduled and never observed a survivor bid. The next drill is to capture those exact slots and score them only after their original finality gates. This round addresses the collision between two slots and rechecks existing real-price evidence. It does not establish an economic edge, and another fixture round cannot replace the real observations.

**NEEDS_FORWARD_DATA** for cash-out economics; **NOT_GO** for a sell threshold or model promotion. [Coaching](COACH_PROMPTS.md) and the [operational protocol](PREREG.md) were locally committed as `c821923d9` before the checks. The latter is an audit plan, not a new economic cohort or a change to an existing preregistration. There were **zero** new economic cohorts, outcome tests, trades or model promotions. Confidence is limited to the stated offline controls and local saved-receipt consistency; actual future timing, bid availability, execution and settlement remain unknown.

## Formally reported open protocols

| Frozen study | Existing pregame evidence | Original decision slot, PT | Status |
|---|---|---|---|
| [R138](../round_138/REPORT.md), NBA and NFL | Five NBA and two NFL observed combo books had no visible YES bid; the NBA whole-set skew exceeded 10 s | NBA Dec 1 7:00 PM; NFL Dec 6 4:30 PM | Future, unscheduled; neither scored nor retired. NFL candidate games share early starts, so a partially finalized survivor is uncertain. |
| [R139](../round_139/REPORT.md), NBA | One seven-leg book lacked a visible YES bid | Dec 1 7:30 PM | Future, unscheduled; not scored or retired. |
| [R140](../round_140/REPORT.md), NBA | 28 pregame frames, 160 HTTP 200 book reads, no visible combo YES bids | Dec 1 7:30 PM | Future, unscheduled; not scored or retired. |

R139's combo is **the first of R140's 28**, and their seven constituent ticker sets match. These are overlapping observations, not independent trials. R138 and R139 also share exposed selection ancestry. Do not infer a bid of zero from a missing observation or assume a displayed bid is a fill. This round formally reports three existing preregs and opens **zero** new economic preregs; none was closed or retired.

The original R140 local receipt audit reran successfully: **160/160 response hashes checked, 28/28 YES bid arrays empty, 26/28 also empty on NO**, max within-frame skew **2.446427 seconds**. This is the already-reported pregame discovery, not a new survivor economic test or independent sample. Retrospective clock extraction found R139's previous 16-read baseline spanned **4.356244 s**; R140's pregame first-to-last frame start spanned **42.872979 s**, and **5/28** frame starts fell within 10 s of its first frame start. This is not a forecast of future latency: R140 baseline requested orderbooks only, whereas its slot requests both markets and books. The frozen protocol's run-start and frame-span language remains authoritative; no new exclusion is imposed.

R140's sale-minus-hold family remains **0/2 directional tests scored**, planned m=2. Actual effects, game-connected 95% CI, p-values, BH/BY q-values, model and ask log loss, calibration, fee-adjusted ROI and the +1¢ stress are **unknown**. The unrun-test bookkeeping convention p=1 is not a measured result. No conditional joint forecast or defensible `k` is available. The separate R138 and R139 original economic gates likewise remain unmet; do not pool their overlapping data as independent.

## Dispatch: useful preparation, not a scheduled capture

[dispatch.py](dispatch.py) verifies original observer bytes against recorded Git commits and R140 roster bytes against commit `693fa9513`. It redirects the unchanged observer modules' output root to this round and runs R139 followed by R140, using each original observer's maximum two workers and original slot checks. If the first run consumes the second's ten-second start window, the second observer records a miss rather than backfilling. The dispatcher runs each child in a separate process and does not control other jobs' worker use. It cannot make a timing guarantee: source checks, OS scheduling and slow network requests consume time. Exclusive-create logs prevent a repeated dispatch; a crash can leave a partial log, so do not erase it or retry as if nothing happened.

The [eight offline tests](test_dispatch.py) passed for on-time sequencing, lateness, the +10 s boundary, pre-slot refusal, duplicate log, failure propagation and mocked in-memory output-root/roster redirection. The redirection test uses a mock module; it is not an end-to-end future venue capture. All three real dispatch modes also refused before their slots without network requests or files. The old R140 audit checks source receipt integrity but does not authenticate the server or prove real-time execution.

At 4:41 AM PT Dec 1, `at` and `crontab` were unavailable, and the user systemd manager reported offline. **No runner or scheduler was installed or started**, so all three slots remain unscheduled. [Usage and constraints](README.md) give the original exact slots. The dispatcher makes no orders, RFQs or authenticated calls, but it has not yet been tested against a real future slot; a successful process exit is not proof of timing eligibility, survivor finality or economic value. Original protocols and source receipts control eligibility. Later grading must verify exact side, sizes, timestamps, settlement/refunds, terminal payout, fee rounding and independent conditional joint forecast where applicable; preserve every missing or failed frame.

## Scoreboard

| Sport / market | New independent settled observations | Model / ask log loss and calibration | Paper ROI at actual ask + fee / adverse 1¢ |
|---|---:|---|---|
| NBA combo exits, game and prop constituents | 0 | Unknown; no pre-issued conditional joint forecast or terminal result | Unknown; no eligible timed survivor bid or verified entry |
| NFL combo exits, spread and total constituents | 0 | Unknown | Unknown |
| Other sports and market types | Not assessed | Unknown | Unknown |

Previously exposed Nov 13–15 selected mixed-sport reference: **473** legs, hit/model/ask **89.6% / 79.8% / 90.6%**, model/ask log loss **0.375 / 0.313**; not a new independent result. New independently graded 75–<85% / 85–<95% legs: **0 / 0**. Round-built 750x+ paper tickets / maker-priced payouts / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, model joint, payout-implied chance and maker haircut are unknown. Before fees, a 750x / 1000x payout requires **0.133333% / 0.100000%** joint success; no empirical edge gap is available.

**[OURS, OPEN]** Fixed decision slots that share a worker cap may systematically miss late-slate survivor opportunities in larger frames, even if the initial run starts on time. Falsifier: in a separately preregistered prospective multi-date comparison with independently witnessed slots and identical game-composition controls, the distribution of eligible bid capture is unrelated to position in the precommitted request order. Both directions are possible; analyze connected-game and date clusters, fees and 1¢ adverse stress for any priced economic endpoint. This round's old baseline and fabricated timing controls do not measure that effect. Explicit lane-only scope prevents changes to the playbook and feature-universe files; the five blind spots and claim remain in this round.

Paper only. No bets, orders, RFQs, tickets, account requests, protected-service edits, protected data writes or pushes.
