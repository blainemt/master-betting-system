# Head coach: the last round found a mark that vanished under stress

Round 136 priced a previously selected historical candle sample. All four one-cent stress means were negative, and asynchronous candles gave us no actual arrival price, depth or fill. The accounting was useful but did not establish a usable edge. This round moved to a new prospective native game-total ladder, recorded two priced observations and their displayed sizes, and froze a settlement path. Next, grade the Dec. 1 games after settlement, then independently collect the preregistered future dates with synchronized, sequenced books, authenticated arrival clocks and verified contract rules. Do not turn one night of REST snapshots into a trading rule.

## Verdict: NEEDS_FORWARD_DATA

The [preregistration](PREREG.md) and [coaching](COACH_PROMPTS.md) were committed as `406cc3d86` before requesting the target prices or outcomes. This is a prospective **discovery price screen**, not a completed out-of-sample economic test. The games were still in the future at capture. No player model, strategy or ticket is promoted.

On Nov. 30, 2026, around 10:58–10:59 p.m. Pacific, a public NBA schedule returned eight Dec. 1 games and the public Kalshi event listing returned matching game-total ladders for all eight. The first pass contained 232 eligible active total markets with positive reported YES ask and YES bid sizes; the latter supports the derived NO ask. We fixed **224 adjacent-strike pairs** in the first pass; all 224 reappeared eligible in a second listing pass begun at least 60 seconds after the first completed. Pass completion times were 61.896 seconds apart. This is coverage of the returned listing and schedule, not proof the venue supplied all listings or that each quoted book was simultaneous or still open at arrival. The event title and teams match the schedule; exchange rules and void compatibility have not been independently verified.

The protective package is lower-rung YES plus higher-rung NO. If the rules are compatible, at least one pays $1; `1 − summed asks − fee proxy` is its indicated minimum payout margin. The reverse package is higher-rung YES plus lower-rung NO: its outcomes are mutually exclusive if the rules are compatible, so the same arithmetic is only **one-dollar-minus-cost**, not a guaranteed margin or an expected return. The displayed pair-level means are descriptive, equally weighted by pair, not independent observations or game-weighted effects; all pairs share eight games and one date.

| Direction / observation | Pairs | Positive / zero / negative indicated mark | Mean mark per $1 payout | +1¢ each side: eligible pairs / positive marks / mean mark |
|---|---:|---:|---:|---:|
| Protective, first pass | 224 | 0 / 0 / 224 | −11.050¢ | 221 / 0 / −12.805¢ |
| Protective, second pass | 224 | 0 / 0 / 224 | −11.081¢ | 221 / 0 / −12.846¢ |
| Reverse, first pass | 224 | 8 / 0 / 216 | −4.911¢ | 223 / 1 / −6.814¢ |
| Reverse, second pass | 224 | 8 / 0 / 216 | −4.947¢ | 223 / 1 / −6.845¢ |

Fee proxy is `0.07 × p × (1−p)` per side without exchange-specific rounding. Stress adds one cent **to each side** and recalculates fees; the different stress means use only stress-eligible pairs. Eight positive reverse marks are not arbitrage: neither side pays when the total lands between strikes. The protective screen found no positive fee-proxy mark in this one window; it does not show such a gap cannot occur elsewhere. Recorded prices and sizes are indications, not executions. Quote update clocks, simultaneous active size, actual arrival, exact fees and compatible rules remain unresolved.

The games are unsettled. Therefore settlement-based effect sizes, confidence intervals and ROI are **unavailable**; the preregistered game/date minimum and settlement requirements are unmet. **0 of 4** planned two-sided tests ran; BH/BY have no empirical values (bookkeeping slots would be 1). The preregistration contains a design error: discovery is fixed to one game date, but every inference cell requires at least ten dates. The discovery gate therefore cannot ever be met as written, even after settlement. A future study needs a new preregistration with a multi-date discovery window; this frozen protocol must not be silently changed. Validation was not collected here, and no sealed data were opened. The [post-settlement grader](grade_after_settlement.py) refuses to run before Dec. 2, 4 a.m. Pacific; when explicitly run later, it saves the individual official-market receipts and reports conditional diagnostics only. It does not independently authenticate fill or rule parity, and one game date cannot satisfy inference or promotion criteria.

[Capture code](capture.py), [analysis](study.py), [compact results](results.json) and compressed [first](pass1.json.gz) and [second](pass2.json.gz) receipts preserve the data and timestamps. An independent [arithmetic verification](verification.json) passed 2,705 checks of hashes, delay, ticker identity, strike order, marks, stress and aggregate arithmetic. It does not independently establish selection completeness, schedule identity, book status, liquidity, fees, rule compatibility or execution. The grader's pre-cutoff guard and all Python files' syntax were checked. The main-loop report archive was mechanically read and hashed: 708 reports, 3,893,573 bytes, digest `ccf8bee41c72219ec655b7b8262dcbcaf7c096c96faa933a5f6a92e45015852f`; targeted prior work informed the hypothesis, but this is not a substantive individual review of every report.

## Scoreboard and parlay readiness

| Sport / market | Independently settled model legs | Model vs native ask log loss and calibration | Paper ROI at authenticated ask after fees / +1¢ |
|---|---:|---|---|
| NBA game totals | 0 | Unknown: no independent model forecasts or settlements | Unknown / unknown; no verified fills |
| Other sports and markets | Not newly assessed | Unknown | Unknown / unknown |

New independent 75–<85% / 85–<95% model legs: **0 / 0**. Round-created 750x+ paper constructions / authenticated maker prices / demonstrated positive EV / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Whole-day counts, actual maker payout, haircut and calibrated joint probability are unknown. Gross 750x and 1000x break-even probabilities are **0.133333%** and **0.100000%**, before fees; the gap to a validated actual-fill joint probability is unknown. The earlier selected Nov. 13–15 mixed-sport reference remains n=473, model / ask log loss approximately .375 / .313, observed / model / ask 89.6% / 79.8% / 90.6%; it is not new NBA evidence.

**[OURS, OPEN]** A larger synchronized, sized forward stream may reveal that most apparent asynchronous rung contradictions disappear under a one-cent-per-side stress. Falsifier: separately frozen complete observations show that stressed contradictions persist at authenticated arrival after verifying settlement compatibility. This round found none in its protective screen but cannot assess observed asynchronous contradictions it did not find. Five additional blind spots are in the coaching file. The lane-only write boundary excludes shared playbook and feature-universe edits.

No bet, order, RFQ, ticket, push, file deletion, protected-service edit or sealed-pool read was made. Local commits only.
