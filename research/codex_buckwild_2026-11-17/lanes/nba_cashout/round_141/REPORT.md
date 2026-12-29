# Head coach: an empty baseline and a future slot are not a cash-out system

Round 140 assembled 28 pregame books but left the survivor capture unscheduled and lacked a sale bid, conditional joint forecast and verified settlement terms. Its prompt to demand timed bids was right, but a single run-start timestamp can hide a later observation time for much of the roster. This round drills that clock with a controlled fixture, then formally reports the existing frozen cohorts. Next: preserve their original fixed slots and outcomes; capture only under their frozen protocols, score after final settlement, and assess actual per-frame latency without rewriting eligibility after seeing prices.

**Verdict: NEEDS_FORWARD_DATA for the economic question; NOT_GO for a cash-out threshold or model promotion.** Confidence is high in the limited deterministic fixture and the saved baseline's internal consistency; unknown in the direction or size of any sell-versus-hold edge. Zero economic tests were scored, zero new market cohorts or economic preregs opened, and no cohort was retired. The [plan](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `8b41b1b6a` before the fixture. No claim that a forward test was completed is implied.

## Existing preregs formally reported

| Protocol | Published pregame evidence | Fixed survivor slot, PT | Current status |
|---|---|---|---|
| [R138](../round_138/REPORT.md), NBA / NFL | 5 NBA and 2 NFL combo books, no visible YES bids; NBA whole-set skew 14.166 s exceeded 10 s | NBA Dec 1 7:00 PM; NFL Dec 6 4:30 PM | Both future and previously reported unscheduled; not scored here. NFL's two games have the same scheduled early start, making later partial survival unlikely, not impossible. |
| [R139](../round_139/REPORT.md), NBA | One exposed seven-game combo, no visible YES bid at pregame capture | Dec 1 7:30 PM | Future and previously reported unscheduled; not scored here. |
| [R140](../round_140/REPORT.md), NBA | 28 combo frames, 160 successful public reads, no displayed combo YES bids | Dec 1 7:30 PM | Future and previously reported unscheduled; not scored here. |

The studies overlap and cannot be counted as independent discoveries. No future decision observations or outcomes were accessed; no system scheduling state was independently rechecked this round. The fixed windows remain unchanged. Missing a scheduled capture would be a missing observation, not a zero bid. A displayed bid is not an execution. R140's original audit reran successfully: 160 response hashes and frame timings checked, 28/28 empty YES arrays; this confirms internal consistency only, not source authenticity, freshness, private liquidity or a future result.

## What the clock fixture demonstrated

The unchanged R140 observer checks lateness once at entry and then traverses the roster sequentially, with at most two requests in flight. The [fixture](fixture.py) replaces its roster, file system, UTC clock, network and executor in memory; **no venue requests** occur. With 28 fabricated 3-ticker frames and a deliberately serial fake executor charging 0.4 s per request, all frames individually take 2.4 s, but only **5/28** begin within ten seconds of the nominal slot; the last begins **64.8 s** later. Nevertheless the observer reports `complete`. Early invocation was refused before any simulated request; invocation more than ten seconds late was marked `missed` with no simulated request. [Fixture results](fixture_results.json) are reproducible.

The simulation is deliberately serialized despite the actual two-worker executor and is **not a live-speed estimate**. It demonstrates that a frame-duration limit and an on-time run start do not by themselves impose a ten-second start bound on every frame. R140's wording can be read as fixing the run start rather than requiring every frame to start within ten seconds: the original prereg remains authoritative, and this round does not impose a new eligibility criterion or discard data after the fact. Future reports should publish each frame's start relative to slot and its span; predeclare any stricter per-frame comparison separately, after the lane's open-cohort rule permits it. No observer was altered or deployed, and no future capture is claimed.

There are **0/2** scored R140 directional economic tests. Sale-minus-hold effect, CI, p-values, BH/BY-adjusted q-values, fair remaining joint probability, `k`, fee-adjusted ROI and +1¢ stress outcome are **unknown**. R140's planned multiplicity family remains m=2; unrun tests are bookkeeping p=1 only, not measured nulls. The fee proxy `0.07 × P × (1−P)` is not independently verified here. A completed sized bid, official selected-side finality and final settlement are all needed to score the actual existing test; a forecast independently fixed before the decision is additionally necessary for model calibration or `k`.

## Scoreboard

| Sport / market type | Model vs market log loss / calibration | Paper ROI at actual ask plus fee / adverse 1¢ |
|---|---|---|
| NBA combo exit / game and prop constituents | Unknown; no independent conditional forecast or settled cohort | Unknown; no sized survivor sale or verified entry |
| NFL combo exit / spread and total constituents | Unknown; no new eligible priced observation | Unknown |
| Other sports and markets | Not assessed | Not assessed |

New independently graded 75–<85% / 85–<95% legs: **0 / 0**. This round's 750x+ paper tickets / priced maker payouts / proven positive EV / settled / hits: **0 / 0 / 0 / 0 / 0**. Day-wide totals, actual fill haircut, joint probability and actual payout-implied chance are unknown. Gross 750x / 1000x payout requires **0.133333% / 0.100000%** joint success before fees. For historical context only, the exposed Nov 13–15 mixed-sport selected legs (n=473) hit 89.6%, versus model 79.8% and ask 90.6%; model/ask log loss .375/.313. This is not a new forward result.

**[OURS, OPEN]** In wide survivor rosters, time elapsed between a run's start and an individual frame can create apparent liquidity differences across frames even when each individual frame is internally synchronized. Falsifier: a separately preregistered, properly timed matched study finds no association in either direction between per-frame slot delay and sized-bid availability after adjustment and game/date clustering. This round's mock establishes only that delay can arise, not that it affects real prices.

Paper only. No orders, bets, tickets, RFQs, protected-service changes, protected data or pushes. The explicit lane-only file restriction takes precedence over broader requests to edit shared feature-universe and playbook files; five proposed blind spots are recorded in [coaching](COACH_PROMPTS.md).
