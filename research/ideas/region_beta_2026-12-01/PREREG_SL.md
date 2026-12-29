# PREREG: three region-beta / key-number tests for Strategy Lab

Written by Ideas Bot, 2026-12-01 ~3:10 AM PT, before any of these tests is scored. Commit time is the proof of order. Paper only. Score against **real Kalshi asks** (stamped pre-tip or live, as specified), after fees, not against actuals alone and not against nflfastR `wp` alone.

Background, PBP descriptives, and cited-game checks: `NOTE.md`. Sibling list: `SIBLINGS.md`. Data and hashes: `DATA.md`. Script: `analyze_pbp.py`. Numbers in the note use 2021–2025 regular season (1,359 games). **Do not use 2026, including 2026-11-29 settlements, to fit a rule or a bump size.** 2026 weeks 1–12 may be used only as a pre-registered *check* of the same PBP tables, which is already reported in `pbp_results.json` and is not a Kalshi result.

If stamped historical Kalshi NFL alt or live asks are missing, do not invent them and do not use an unauthenticated mid-market snapshot (including `KXNFLSPREAD-26NOV26CHIDET` in round_328) as the close. In that case, run the forward-capture branch of each test and wait for new slates.

Fee rule (unless a later Kalshi fee schedule is verified and substituted in a new prereg): Kalshi quadratic taker fee, `0.07 × p × (1 − p)`, charged on the executable ask, with venue rounding checked separately. A test "beats the ask" only after that fee.

Promotion: one slate cannot promote anything. A test is a candidate only if the pre-registered metric wins in the stated direction with a game-clustered CI excluding zero (or a pre-registered Diebold-Mariano / clustered log-loss CI) on a holdout of **at least 6 NFL slates** (or at least 8 weeks of live games for Test 2/3), after fees. Otherwise inconclusive or lost.

## Test 1 — Key-number mass vs the Kalshi alt ladder (IDEA-101, proposed)

**Question.** On pre-tip `KXNFLSPREAD` markets of the form "Team wins by over X.5 points," is the implied mass at exact winning margins 3, 6, 7, and 8 calibrated to how games end, or is the ladder too smooth (or too bumpy) at those rungs? Same question, secondarily, for `KXNFLTOTAL` at total-points rungs that sit on common final scores.

**Population.** NFL regular-season games with a stamped Kalshi alt-spread book at least 15 minutes before kickoff, both sides' rungs present at 1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, and 8.5 where listed. If a rung is missing, drop that *gap* (do not interpolate a missing 7.5 from 6.5 and 9.5 and then test it). Exclude postponed / cancelled games and voided markets.

**Frozen forecast / implied-mass definition.** For a team T and integer k ≥ 2, the ask-implied P(T wins by exactly k) is `yes_ask(over k−1.5) − yes_ask(over k.5)`, using the yes-ask on T's own "wins by over" contracts, no-vig only as a *reported* companion, never as the decision metric. The decision metric uses the raw ask plus fee.

**Historical PBP prior (frozen, 2021–2025 REG, not to be retuned on 2026):**

- P(|margin| = 3) = 199/1,359 = 0.1464
- P(|margin| = 4) = 69/1,359 = 0.0508
- P(|margin| = 6) = 93/1,359 = 0.0684
- P(|margin| = 7) = 105/1,359 = 0.0773
- P(|margin| = 8) = 59/1,359 = 0.0434
- P(|margin| = 1) = 67/1,359 = 0.0493; 2: 72/1,359 = 0.0530; 5: 59/1,359 = 0.0434

A discrete-margin model may use these league-wide frequencies *only* as a starting prior, then tilt by a pre-registered function of the main close or of a pre-tip Kalshi moneyline (for example, a simple skewed-margin or home/away split). The tilt rule must be written down before the first holdout game is graded. If SL does not want to commit to a tilt, the default is: split each exact-margin frequency between the two teams in proportion to pre-tip Kalshi moneyline (or main spread) win probability, then compare adjacent-rung implied mass to that split. Do not fit the tilt on 2026.

**Primary metric.** On the holdout (remaining 2026 regular-season weeks after this commit, then 2027 REG until the 6-slate minimum is met): for key rungs k ∈ {3, 6, 7, 8} and the neighbors {2, 4, 5}, game-clustered mean of (hit − ask) on the *gap* contract if Kalshi lists an exact-margin or can be synthesized only as the difference of two *held* asks; more simply and preferably, **log loss and Brier of a key-number-aware discrete model vs the Kalshi yes-ask**, on each listed "wins by over X.5" contract, after fees. The model wins a slate if, after fees, its log loss is lower than the ask's with a game-clustered CI excluding 0. Report 3, 6, 7, 8 gaps separately so a win at 3 cannot hide a loss at 6.

**Secondary.** Same design on `KXNFLTOTAL` adjacent rungs. Descriptive only, until totals have their own 6 slates: the 2.5→3.5 and 6.5→7.5 ask gaps versus the empirical exact-margin frequencies above (this is a calibration plot, not a trading rule).

**Exclusions / leaks.** No mid-game prices in this test. No filling a missing rung from its neighbors and then scoring that rung. The 2026-11-19 CHI–DET snapshot is not a close.

**Strongest counter.** Kalshi already bumps 3 and 7 (see the CHI–DET snapshot in `NOTE.md`). A key-number-aware model may add nothing after fees. Exp 51 found no rung-distance edge on NBA alts; this test can also be a null.

## Test 2 — Late margin buckets 1–3 vs 4–6 vs 7–8 (IDEA-102, proposed)

**Question.** Does Kalshi price the 4th-quarter state "down 3" differently from "down 4–6" by enough to match the PBP jump in 4th-down behavior, scoring mix, and win rate, or does the live (and pregame alt) book move too smoothly in current margin?

**Frozen PBP facts (2021–2025 REG, last 8:00 of Q4/OT; not to be retuned):**

- Trailing 4th-down go rate: 35.3% (120/340) at 1–3 vs 72.4% (163/225) at 4–6 vs 68.2% (159/233) at 7–8.
- FG-range kick rate: 93.9% (123/131) vs 18.9% (17/90) vs 18.1% (17/94).
- Share of late scoring drives that end in a TD (among TD or FG): 34.2% (106/310) vs 87.3% (131/150) vs 87.4% (125/143).
- Actual trailing-team win rate from the first late snap in-bucket: 38.0% (173/455) vs 22.1% (84/380) vs 17.9% (54/302).
- Mean posteam wp on those snaps: 0.420 vs 0.292 vs 0.149.

**Branch A — live (preferred if we capture it).** Whenever a 2026 (post-commit) or 2027 regular-season game, in Q4/OT with ≤ 8:00 left, is in one of the three lead buckets, record the Kalshi moneyline (or spread) yes-ask for the trailing team, and the live total, at the first snapshot in that state with both a bid and an ask. Metric: (i) Brier / log loss of the live moneyline ask vs actual win, by bucket; (ii) the *change* in trailing-team win-ask when a score or PAT moves the lead from 3 to 4, or from 6 to 7, versus the change for a 1-point move that does not leave the 4–6 bucket (4→5 or 5→6). After fees. Prediction: the 3→4 jump is larger than the within-bucket 4→5 jump, and larger than a linear-in-margin interpolation would allow; if the ask already jumps, this test is about *size*, not existence.

**Branch B — pregame alts, if live quotes are not captured.** For each game, using only pre-tip information (closing main spread / pre-tip Kalshi ML), form a frozen predicted probability that the game will have at least one late snap in the 1–3 bucket (simple logistic on absolute close, coefficients fit on 2021–2025 only). Metric: among games with a pre-tip `KXNFLSPREAD` 2.5 and 3.5 rung, does a model that tilts extra mass toward exact-3 (and toward unders on totals) in likely 1–3 games beat the ask on log loss after fees, vs a model that uses only the main close? Holdout is remaining 2026 + 2027, minimum 6 slates.

**Do not** treat a coach's season 4th-down go rate as the feature (that is the Lawson et al. test). The feature is the *score-state bucket*.

**Exclusions.** Kneels-only or late blowout snaps with |lead| > 8 are outside this test (they belong to Test 3 if at all). OT starts tied; do not force tied games into 1–3.

## Test 3 — Non-monotonic scoring mix by deficit (IDEA-103, proposed)

**Question.** Late scoring mix and variance are not a smooth function of deficit (FG-heavy at 1–3, TD-or-bust at 4–8, two-score script with FGs back at 9–16, pass rate 68.0% / 72.5% / 86.5% / 79.9% across 1–3, 4–8, 9–16, 17–24). Do live Kalshi totals and team totals (and, if listed, next-score or "will there be a FG / TD" markets) track that mix, or a smooth clock-and-margin curve?

**Frozen PBP facts (2021–2025 REG, late 8:00, trailing team):**

- 4th-down FG rate: 45.3% (154/340) at deficit 1–3; 8.1% (37/458) at 4–8; 17.4% (86/495) at 9–16; 4.5% (12/266) at 17–24.
- Early-down pass rate: 68.0% (1,557/2,289); 72.5% (2,358/3,254); 86.5% (2,885/3,336); 79.9% (1,554/1,946).
- Actual win rate from first late snap: 38.0% (173/455); 21.4% (131/611); 4.5% (27/594); 0.3% (1/331).

**Metric.** On live (or last-in-window) Kalshi totals: remaining-points residual (points scored after the snapshot minus the implied remaining total, constructed from the live total minus current combined score, with OT terms read from the contract). Compare mean residual and Brier on over/under by deficit bucket. A key-number / mix-aware remainder model, frozen on 2021–2025 PBP remaining-points distributions *by bucket and clock bin* (clock bins frozen as 8:00–5:00, 5:00–2:00, 2:00–0:00, OT), is scored against the live total ask after fees. The model may use only bucket, clock bin, and timeouts; no 2026 fitting.

**Prediction.** The smooth live total is too high on remaining points in some 1–3 FG-and-clock-kill scripts and too low (or wrong on composition) in 4–8 TD-or-bust scripts; the 9–16 bucket should show more FG attempts than a "they're down two scores, so only TDs" model.

**If no live totals exist,** park Branch A and do not silently switch to pregame totals. A pregame version would need a new prereg.

## Shared rules

- All three tests are research / paper. No live orders, no RFQs, no Bet Placer action from this document.
- If a market family is not listed on a slate, skip that slate for that family; do not substitute DraftKings or a mid we built ourselves.
- Report n, game-clustered CIs, and fees in the result writeup. A pretty PBP table is not a pass.
- Ideas Bot will not move these past `proposed` until SL (or the owner of the test) records a prereg path and later a verdict.
