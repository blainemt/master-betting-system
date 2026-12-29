# Head coach: round 138 measured a price difference, not a winning trade

Round 138 found opposing winner representations with small displayed differences, but none retained a favorable mark under its one-cent stress. It did not verify compatible settlement, arrival prices or fills, and one date cannot satisfy its ten-date gate. This round takes a different drill: test whether the relative width of the two opposing NBA winner books predicts the eventual winner beyond their combined midpoint and the actual asks, in either direction. Do not call a tight quote informed or promote a model until the independently timed games settle and the fixed validation passes.

## Verdict: NEEDS_FORWARD_DATA

**Confidence: high in the checked saved-field arithmetic; low in generalization; unknown in predictive and economic performance.** The [coaching](COACH_PROMPTS.md) and [preregistration](PREREG.md) were committed as `c094e08b1` before requesting this round's prices or any outcomes. The test uses real native Kalshi displayed asks, not a box-score replay. It is a prospective discovery capture, not a completed OOS test. No forecast, rule, or strategy has been promoted.

At 12:11 a.m. Pacific on Dec 1, the public NBA schedule returned eight games for that date and the public Kalshi listing returned eight matching pregame winner events. All eight had two eligible active, sized, uncrossed winner markets. The listing and schedule requests completed successfully with no pagination errors. Six games had equally wide opponent books, one had a tighter A book and one a tighter B book, where A is the first ticker alphabetically. These figures describe the returned schedule and a single sequential listing snapshot, not a complete exchange order-book history or authenticated execution.

The fixed baseline averages team A's displayed midpoint and the complement of team B's midpoint. The two challengers shift this baseline by +2 or −2 percentage points according to which opponent book is tighter; a tie causes no change. The same formula is used for both teams with complementary probabilities. These are *quote-derived scenarios*, not a separately trained or calibrated model. Selection requires the scenario to exceed that side's actual displayed YES ask plus the unrounded fee proxy `0.07 × ask × (1 − ask)`. **Neither challenger selected a side**: 0/16 game sides for each challenger at this capture. Consequently there are also no selected sides on which to compute the precommitted +1¢ stress. This is not a zero-return trade, and zero signals on this slate does not establish that they never occur.

| NBA winner discovery capture | Result |
|---|---:|
| Scheduled games / matched eligible games | 8 / 8 |
| Width ties / A tighter / B tighter | 6 / 1 / 1 |
| Fixed +2pp correction / −2pp correction selected sides | 0 / 0 |
| Settled games / outcome tests run / planned tests | 0 / 0 / 4 |
| Model-vs-ask log loss, Brier, calibration, ROI, CIs | Unknown; settlement pending |
| BH/BY q-values | Not estimable; four planned slots, zero run |

Discovery is Dec 1–10 PT and validation Dec 11–20 PT; the separate Dec 21–31 window remains sealed. The registered per-split gate requires 100 games across ten dates and 30 unequal-width games. One slate cannot meet it, and no continuation worker was started, so further eligible dates must actually be captured; the existence of a protocol does not ensure enrollment. No outcome, predictive effect, economic effect, confidence interval or significance has been invented. No historical or named sealed pool was opened.

The [capture](capture.py), compressed [receipt](capture_dec01.json.gz), fixed [study](study.py) and [cohort](cohort_dec01.json) retain the schedule, market responses, request envelopes, individual asks and sizes, predictions and exclusions. A separate [verification](verification.json) passed 149 saved-field, fee-selection and forecast arithmetic checks; it does not independently establish complete selection, venue clocks, compatible contracts, depth at arrival or fills. The [future-only grader](grade_after_settlement.py) refused to make a request before Dec 2 at 4 a.m. PT. After that gate it can save individual market settlement responses and compute descriptive binary scores only if every captured market is final and the two outcomes agree. It does not verify rules, execution or generate a one-date inferential interval. Python syntax checks passed.

## Scoreboard and long-parlay readiness

| Sport / market | New independent settled model legs | Model vs ask log loss / calibration | Paper ROI at authenticated ask after fees / +1¢ |
|---|---:|---|---|
| NBA game winner | 0 | Unknown; no independent model forecast or settled outcomes | Unknown / unknown; no fills and no selected sides |
| Other sports / markets | Not assessed | Unknown | Unknown |

New independent 75–<85% / 85–<95% model legs: **0 / 0**. Round-built 750x+ paper constructions / authenticated maker prices / proven positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Calendar-day totals, actual maker payout and haircut, and a calibrated joint chance are unknown. Gross pre-cost break-even chances are **0.133333% at 750x** and **0.100000% at 1000x**; the gap to a validated joint estimate is unknown. The prior selected mixed-sport Nov 13–15 reference remains n=473, model/ask log loss approximately **0.375/0.313**, hit/model/ask **89.6%/79.8%/90.6%**; it is not this cohort or new NBA evidence. A round entry was appended to the shared scoreboard; other lanes own its pre-existing edits.

## Next drill

Continue the *same committed* discovery protocol prospectively on fresh dates, preserving every eligible and excluded game and the scheduled capture window before tip, then score only after final exchange settlement. A later implementer must build a safe dated capture process; this round's capture script is intentionally Dec 1 only. Verify NBA winner/void rules and price clocks independently, and reserve the validation and final windows. The expected mechanism is not established: market-maker inventory, staleness, and informed order flow could give opposite signs. **[OURS, OPEN]** A persistent opposing-book width asymmetry can carry directional information after accounting for both mids; falsifier is a sufficient, independently captured forward sample where both preregistered corrections fail their corrected predictive and cost-adjusted validation gates.

The main-loop archive was mechanically read and hashed: 715 reports, 3,929,275 bytes, digest `ac59852f99d81d692806d6b29fcc67028c5fe615d262b01d51fbc70ec194d527`; this is byte-level inventory, not substantive individual review. Targeted lane work was read for hypothesis choice. No bet, order, RFQ, venue ticket, push, deletion, protected-service change, frozen-list or prereg edit, or sealed-pool read was made. Local commits only.
