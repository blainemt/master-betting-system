# CLA-266 — Implementation Prototype: Marginal effect of adding one leg (best quote)

Worker 5, 2026-12-27 (8:42–9:20 AM PT). Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), table "Marginal effect of adding one leg (best quote)". Builds on CLA-176 (walk-forward validation) and CLA-207 (follow-through).

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research and shadow output only. Nothing here opens a database, places an order, sends an RFQ or edits production code.

## 1. What was built and what it found

The prototype answers one question for the parlay builder, the Dabble 16-leg builder and the pre-bet audit: **if this leg is added to this ticket, how much payout does it buy and how much survival does it cost?** It is saved in `research/claude_architect/reports/CLA-266_scripts/`.

**What ran.** `python3` is refused in this runner, so every number in this report came from single-line inline `jq` programs run on files on disk. Those programs are the reference implementation and are saved as `.jq` files. The Python port (`cla266_marginal_leg.py`) and its unit tests (`test_cla266_marginal_leg.py`) were written against the `jq` outputs and **have not been executed**. Run `python3 -I test_cla266_marginal_leg.py -v` from the scripts folder before any use.

Five results matter for decisions:

1. **The reference table reproduces exactly from the raw RFQ files.** All 34 variants match the published credit to four decimals. The table in the markdown omits the round-2 single-leg re-tests of independent legs. With them, independent tight legs under 99¢ were paid 96.7–105.7% of 1/ask (n 12, mean 99.9%), not 99–101%.
2. **Controlling for the drift in the base legs' own asks halves the noise.** Comparing each quote with its own same-second posted product gives a mean credit of 99.4% with a standard deviation of 1.2 points, against 2.3 points for the published time-interpolated base. Same-game tight additions were paid 91.6–93.8% (n 8) and lowered the payout outright in 5 of 8 (6 of 8 under the drift control).
3. **One number, a dollar floor per contract, predicts the price of an added leg at every ticket size.** Paid price ≈ product of asks + `f`. Walk-forward, a single `f` (median $0.0016 per contract) predicts log paid multiple with error 0.284 on 255 test quotes, the same as CLA-176's eight-parameter regional fit (0.286). A same-day `f` cuts it to 0.260. The floor moves by a factor of five between days ($0.0007 on Dec 26).
4. **On real tickets, legs added at large ticket sizes did not pay for themselves.** Leave-one-out on 8,789 placed ticket-legs (243 priced tickets, 18 slates, floor estimated only from earlier days): below 100x posted an added 80¢+ leg needed to hit 90.4% and hit 88.7%. At 1,000–3,000x posted it needed 96.9% and hit 85.5%. Legs on tickets of 1,000x posted or more also ran 2.8–3.6 points under their own ask, against 0.7–2.0 points on smaller tickets.
5. **The leg-level probability `p_hat = min(mid, ask)` is calibrated; the ask is not.** On 12,579 tracked legs at 90¢+ (22 slates) hit minus `p_hat` was +0.4 points (SE 0.2) and hit minus ask was −1.6 (SE 0.3). Two labels carry real hit-rate information: quotes wider than 5¢ hit 87.4% against a 96.3¢ ask (n 1,151), and protected floors asked 90¢+ whose standard twin's mid is under 90¢ hit 80.2% (n 106).

**Recommendation.** Ship the leg feed and the marginal record as shadow fields now. Do not gate on them yet: the thresholds were set on the same panels that score them here, and the first clean forward test is today's slate, whose feed was written at 8:13 AM PT before any game started (section 9).

## 2. Inputs

| Input | Rows used | Dates | Use |
|---|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_round1_results.json`, `rfq_round2_results.json` | 40 RFQs (6 base, 34 variants) | Dec 26, 5:06–5:19 PM PT | Stage A, measured credit per added leg |
| `research/forward_tracker/log.jsonl`, slot `2026-12-27T08:00-08:00` | 787 legs | Dec 27, logged 8:13 AM PT | Stage B, today's leg feed |
| `CLA-079_scripts/obs.jsonl` | 409 priced combos (246 fills, 127 quotes, 36 RFQ rows) | 21 days, Oct 21 – Dec 26 | Dollar floor, walk-forward |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-legs, 561 graded tickets | Sep 23 – Dec 26 | Stage C, leave-one-out on real tickets |
| `CLA-182_scripts/panel.jsonl`, `CLA-174_scripts/panel_dec26.jsonl` | 22,573 legs at ask 0.80–0.995 | 22 slates, Dec 3–26 | Stage D, label and calibration check |
| `CLA-210_scripts/prot_twin.jsonl` | 374 placed protected floors | Nov 27 – Dec 26 | Protected-floor twin rule |
| `CLA-088_scripts/legs_all.jsonl` | 595 legs on 38 graded 16-leg slips | Nov 12 – Dec 25 | Dabble swap replay |

The ledger `data/real_kalshi_combos.jsonl` was last written at 11:12 PM PT on Dec 26, so there is no fill newer than the ones CLA-207 used.

## 3. Definitions

All prices are in dollars per contract (0.92 = 92¢). `ln` is the natural log.

### 3.1 Leg features (one book read: ask and bid for the side being bought)

| Field | Definition |
|---|---|
| `mid` | `(ask + bid) / 2` |
| `width` | `ask − bid` |
| `cls` | `PROT_YES`, `PLAYER_NO`, `PLAYER_YES_STD`, `TAIL_NO`, `TOTAL_YES`, `TEAM_YES` (CLA-176 class rule on series and side, with one fix: that rule's moneyline token `ML` matched every `KXMLB…` series, so MLB player props were classed as team legs; the prefix is now reduced first) |
| `p_hat` | Standard legs: `min(mid, ask)` clipped to [0.005, 0.995]. `*PROT` YES legs: `min(twin_mid, ask)`, where the twin is the same ticker in the non-protected series, read in the same pass, bid above 0 and width at most 5¢. No usable twin means `p_hat` is null. |
| `kappa_mid` | `ln(ask) / ln(p_hat)`: log payout bought per unit of log survival spent. Null when `p_hat` is null or ask is 1.00. |
| `near_certain` | `ask ≥ 0.97` |
| `label` | First match of: `WIDE_QUOTE` (width over 5¢), `MAKER_CHECK` (ask ≥ 0.99), `PROT_TWIN_MISSING`, `PROT_TWIN_LT90` (protected floor asked 90¢+ with twin mid under 90¢), `ADD_INEFFICIENT` (`kappa_mid` under 0.60), `ADD_OK` |
| `kalshi_block` | First match of: `OUT_OF_SCOPE` (not one of the six sports), `NCAAB_EXCLUDED`, `YES_PLAYER_NEEDS_PROT` (standard YES player prop in NBA or NFL; the feed gives `prot_ticker`), `YES_PLAYER_NO_PROT_SERIES` (YES player prop in a sport with no protected series, such as NHL), else null |

The width test uses 0.0505 so that a 5¢ quote stored as 0.05000000000000004 is not called wide.

### 3.2 Price of an added leg

Let `A` be the product of the asks of the legs already on the ticket (posted multiple = `1/A`), `a` the candidate's ask and `f` the dollar floor.

| Field | Definition |
|---|---|
| `paid_before_hat` | `1 / (A + f)` |
| `dln_quote_hat` | `ln((A + f) / (A·a + f))`, minus 0.057 if the candidate's game is already on the ticket |
| `credit_hat` | `dln_quote_hat / (−ln a)`. Without the same-game term this is close to `A / (A + f)`. |
| `gain_hat_pct` | `100 · (exp(dln_quote_hat) − 1)`; `naive_gain_pct` is `100 · (1/a − 1)` |
| `breakeven_p` | `exp(−dln_quote_hat)`: the hit probability at which the leg leaves expected payout unchanged. A value of 1 or more means no probability pays for it. |
| `eff` | `dln_quote_hat / (−ln p_hat)`: log payout bought per unit of log survival spent, at this ticket size |
| `margin_pp` | `100 · (p_hat − breakeven_p)` |
| `action` | First match of: the leg label if it is not `ADD_OK`; `SAME_PLAYER`; `SAME_GAME_REQUOTE`; `SIZE_INEFFICIENT` (`eff` under 0.60); `ADD_OK` |

`f` for a day is the walk-forward prior (median of paid price minus product of asks over all earlier priced combos at 20x posted or more) shrunk toward today's earlier quotes: `(n · median_today + prior) / (n + 1)`. The prior entering Dec 27 is **$0.001525**.

Two consequences follow from the formula and are worth stating in dollars. A $5 ticket at 512x posted is expected to pay 287.5x ($1,437.56), not $2,560. Adding a 92¢ leg raises that to 301.0x ($1,505.17), a gain of 4.7% against the naive 8.7%, so the leg has to hit 95.5% to break even. And no ticket can be paid more than `1/f`: 656x at the prior, about 1,480x at the Dec 26 floor.

### 3.3 Dabble swap

A Dabble slip always has exactly 16 legs, so nothing is ever added. The equivalent question is a swap: replace the slip's lowest-probability leg with a candidate. `dln_surv = ln(p_in / p_out)`, `dln_payout = ln(dec_in / dec_out)`. The function refuses any slip that does not have 16 legs and rejects a candidate whose player is already on the slip.

## 4. Stage A: the reference table from the raw RFQ files

Program `stage_a_rfq_marginal.jq`, output `stage_a_rfq_marginal.jsonl` (34 rows, schema `cla266.rfq_marginal.v1`).

For each variant the best quote is the lowest `1 − no_bid` across makers. Two controls for the base:

- `credit_time` (GB-145's definition): base best price interpolated in time between the two bracketing base RFQs, divided by the variant's best price, divided by `1/ask`.
- `credit_drift` (new): quote-to-posted ratio. `rho = best price / product of all leg asks from the same read`; credit = base `rho` (interpolated in log) divided by the variant's `rho`. This removes the drift in the four base legs' own asks, which moved by up to 5¢ during the session.

**Parity.** `credit_time` equals the published `credit_vs_naive` in `rfq_analysis.json` on all 34 variants to four decimals. The interpolated base price differs in the fourth decimal on two rows (0.7483 against 0.7482, 0.7423 against 0.7422).

**Core-sport variants (30 of 34; the four with an EPL leg are computed for parity and left out of every summary).**

| Group | n | Credit, time base: mean (range) | Credit, drift control: mean (range) | SD time / drift | Reference maker absent | Payout went down (time / drift) |
|---|---|---|---|---|---|---|
| Independent, tight, ask under 99¢ | 12 | 99.9% (96.7–105.7) | 99.4% (96.5–101.1) | 2.3 / 1.2 | 0 | 1 / 1 (different quotes, both 98¢ NBA totals) |
| Independent, ask 99¢ or 100¢ | 4 | 98.2% (94.5–100.5) | 95.2% (91.4–99.5) | 2.6 / 3.8 | 1 | 2 / 3 |
| Same game, tight quote | 8 | 93.8% (88.5–96.6) | 91.6% (85.1–95.1) | 2.6 / 3.0 | 2 | 5 / 6 |
| Same game, quote 58–98¢ wide | 4 | 90.9% (74.7–100.7) | 88.1% (71.9–99.2) | 11.2 / 11.6 | 2 | 2 / 3 |
| Three NHL legs at once | 2 | 100.2% | 101.0% | | 1 | 0 / 0 |

"Payout went down" means the best quote with the leg paid less than the base without it.

By the prototype's own label on the 28 single-leg core-sport variants:

| Label of the added leg | n | Credit (time / drift) | Reference maker absent | Payout went down (time base) |
|---|---|---|---|---|
| `ADD_OK` | 16 | 98.7% / 97.9% | 0 | 5 (4 of them same-game) |
| `MAKER_CHECK` | 5 | 96.2% / 93.2% | 2 | 3 |
| `PROT_TWIN_MISSING` (all same-game) | 3 | 93.7% / 91.8% | 1 | 0 |
| `WIDE_QUOTE` | 4 | 90.9% / 88.1% | 2 | 2 |

What this adds to GB-145:

- The published table shows round 1 for independent legs. Round 2 re-tested five of them in core sports: 100.9%, 105.7%, 96.7%, 96.7% and 100.0%. "Full credit" is right on average and has a per-quote spread of about ±2 points on the published definition.
- Under the drift control the spread halves (1.2 against 2.3), which is evidence that makers price off the current posted product. The builder should compare a quote with the same-second product of asks, not with an earlier base quote.
- The 74.7% outlier (Tre Jones NO 20+ points, round 1) and one Ausar Thompson quote sat on books 58¢ wide. The prototype labels both `WIDE_QUOTE` before any RFQ is sent.
- All three additions at 99–100¢ that lowered the payout carry `MAKER_CHECK`.

Caveats that still apply: one base ticket, one evening, and most legs were in play when quoted (CLA-175 found only UTA@LA and VGK@SJ clearly pre-game). The same-game term (−0.057 in log, CLA-176) sits inside the measured range here (−0.065 time, −0.088 drift, n 8, one game) and stays a shadow marker.

## 5. Dollar floor: walk-forward price test

Program `wf_floor.jq` on `CLA-079_scripts/obs.jsonl`. Test days are the 6th day onward (first test day Dec 2); for each test day `f` is the median of paid price minus product of asks over earlier days' rows at 20x posted or more. Error is the absolute difference in log paid multiple.

| Posted multiple | Test rows | Full-credit rule | Floor, prior only | Floor, same-day shrunk | CLA-176 regional fit |
|---|---|---|---|---|---|
| All | 255 (16 days) | 0.547 | 0.284 | 0.260 | 0.286 |
| Under 20x | 56 | 0.044 | 0.045 | 0.044 | 0.056 |
| 20–300x | 94 | 0.338 | 0.253 | 0.210 | 0.262 |
| 300–3,000x | 85 | 0.737 | 0.438 | 0.382 | 0.455 |
| 3,000x and over | 20 | 2.137 | 0.442 | 0.578 | 0.324 |

- The prior was stable across folds ($0.00159–$0.00170). The realized daily median was not: from about zero (Dec 10, Dec 12) to $0.0038 (Dec 25), and $0.00067 on Dec 26 (25 rows).
- Adding a multiplicative term (median paid/posted under 20x, 0.989–0.997) changed nothing (0.284).
- The floor is too harsh at 3,000x and over: paid multiples there were higher than predicted by 0.39 in log, and the regional fit was better. Above 3,000x posted treat `gain_hat_pct` as a lower bound.
- The sibling brief CLA-265 tests the same curve with a different estimator and reports 0.279 in its `stage_b_curve_wf.json`. The two agree.

Credit by ticket size at the Dec 27 prior, for a 92¢ leg:

| Posted before the leg | Credit | Expected paid multiple | Predicted gain (naive 8.7%) | Break-even hit rate |
|---|---|---|---|---|
| 20x | 0.970 | 19.4x | 8.4% | 92.2% |
| 100x | 0.868 | 86.8x | 7.5% | 93.1% |
| 250x | 0.724 | 181.0x | 6.1% | 94.2% |
| 500x | 0.567 | 283.7x | 4.8% | 95.5% |
| 1,000x | 0.396 | 396.0x | 3.3% | 96.8% |
| 3,000x | 0.179 | 538.1x | 1.5% | 98.6% |

## 6. Stage C: leave-one-out on real placed tickets

Program `stage_c_loo.jq`. For each fully priced graded ticket and each of its legs at ask 0.80–0.995, the other legs are the base. `f` is the prior from days strictly before the slate date (at least 8 earlier rows required), so the first usable slate is Nov 30. Standard errors are clustered by slate date; ticket-legs are not independent because one leg can sit on several tickets.

| Posted without the leg | Ticket-legs | Tickets | Mean ask | Hit rate | Credit | Break-even | Hit − ask (SE) | Hit − break-even (SE) | Realized `eff` |
|---|---|---|---|---|---|---|---|---|---|
| Under 20x | 561 | 33 | 0.9005 | 88.1% | 0.984 | 90.2% | −2.0 (0.7) | −2.1 (0.7) | 0.82 |
| 20–100x | 1,935 | 63 | 0.8950 | 88.8% | 0.911 | 90.5% | −0.7 (0.8) | −1.6 (0.8) | 0.85 |
| 100–300x | 1,576 | 55 | 0.8893 | 87.4% | 0.770 | 91.5% | −1.6 (0.7) | −4.1 (0.6) | 0.67 |
| 300–1,000x | 2,311 | 58 | 0.8956 | 88.1% | 0.526 | 94.5% | −1.4 (0.7) | −6.4 (0.7) | 0.45 |
| 1,000–3,000x | 1,383 | 37 | 0.8918 | 85.5% | 0.291 | 96.9% | −3.6 (0.9) | −11.3 (1.2) | 0.20 |
| 3,000x and over | 1,023 | 19 | 0.8986 | 87.1% | 0.087 | 99.1% | −2.8 (0.6) | −12.0 (0.4) | 0.07 |
| All | 8,789 | 243 | 0.8944 | 87.6% | 0.596 | 93.7% | −1.8 (0.5) | −6.1 (0.8) | 0.50 |

Brier score against the ask: 0.1066 over all rows; 0.1048, 0.0982, 0.1084, 0.1013, 0.1219 and 0.1120 down the six size rows; 0.1006 on `SIZE_OK` and 0.1134 on `SIZE_INEFFICIENT`. The rows are NBA 5,865, NHL 1,534, NCAAB 933, NFL 451 and NCAAF 6.

Size label (credit under 0.60 is `SIZE_INEFFICIENT`; the ledger has no bid at placement, so credit stands in for `eff` and overstates it):

| Label | Period | Ticket-legs | Tickets | Hit rate | Mean ask | Break-even | Hit − ask (SE) | Hit − break-even (SE) |
|---|---|---|---|---|---|---|---|---|
| `SIZE_OK` | Nov 30 – Dec 25 | 3,929 | 132 | 88.6% | 0.8953 | 91.3% | −1.0 (0.7) | −2.7 (0.7) |
| `SIZE_INEFFICIENT` | Nov 30 – Dec 25 | 3,411 | 78 | 86.8% | 0.8896 | 96.3% | −2.2 (0.5) | −9.5 (0.8) |
| `SIZE_OK` | Dec 26 | 750 | 23 | 88.0% | 0.8970 | 91.1% | −1.7 | −3.1 |
| `SIZE_INEFFICIENT` | Dec 26 | 699 | 11 | 86.0% | 0.9096 | 97.4% | −5.0 | −11.4 |
| `SIZE_OK`, ask 90¢+ | all | 2,474 | 134 | 91.4% | 0.9281 | 93.9% | −1.5 (0.9) | −2.6 (0.9) |
| `SIZE_INEFFICIENT`, ask 90¢+ | all | 2,158 | 64 | 90.1% | 0.9289 | 97.8% | −2.8 (0.7) | −7.6 (0.9) |

Reading:

- The pricing claim holds on real outcomes. Where the floor says a leg buys little (credit under 0.60), the leg needed about 96% and delivered 87%.
- There is also a hit-rate effect that pricing does not explain. Legs at 90¢+ on tickets of 1,000x posted or more hit 89.0% against a 93.0¢ ask (−4.0, SE 0.6, n 696, and −4.1, SE 0.5, n 598), against −0.7 to −2.6 on tickets under 1,000x. I have not established the cause. Long tickets take more legs per game and reach deeper into the pool, which matches the depth effect CLA-212 traced. It is an association across tickets, not a property of any leg.
- Dec 26 is the only date outside every earlier brief's fitting window for the floor, and it is one slate. It agrees in direction and size.

Per-leg records for the 34 priced Dec 26 tickets are saved as `stage_c_loo_2026-12-26.jsonl` (1,449 rows, schema `cla266.marginal_loo.v1`) for the post-mortem.

## 7. Stage D: leg labels, hit rate, calibration, Brier

Program `stage_d_labels.jq`. Tracked legs at the last pre-game quote, ask 0.80–0.995, bid above 0: 22,573 legs on 22 slates (NBA 10,211; NCAAB 10,715; NHL 1,647). Standard errors clustered by slate.

Pooled:

| Ask band | Label | n | Hit rate | Mean ask | Mean `p_hat` | Brier (ask) | Brier (`p_hat`) | Hit − `p_hat` (SE) | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|---|---|
| 90¢+ | all | 12,579 | 92.9% | | | 0.0663 | 0.0642 | +0.4 (0.2) | −1.6 (0.3) |
| 90¢+ | `ADD_OK` | 9,766 | 92.7% | 0.9349 | 0.9246 | 0.0673 | 0.0672 | +0.2 (0.2) | −0.8 (0.2) |
| 90¢+ | `ADD_INEFFICIENT` | 578 | 96.5% | 0.9772 | 0.9581 | 0.0336 | 0.0336 | +0.7 (0.8) | −1.2 (0.8) |
| 90¢+ | `MAKER_CHECK` | 1,084 | 98.1% | 0.9900 | 0.9761 | 0.0191 | 0.0190 | +0.5 (0.6) | −0.9 (0.6) |
| 90¢+ | `WIDE_QUOTE` | 1,151 | 87.4% | 0.9627 | 0.8623 | 0.1186 | 0.0961 | +1.2 (1.2) | −8.9 (2.3) |
| 80–90¢ | `ADD_OK` | 9,587 | 84.1% | 0.8492 | 0.8400 | 0.1326 | 0.1326 | +0.1 (0.4) | −0.8 (0.4) |
| 80–90¢ | `WIDE_QUOTE` | 407 | 78.1% | 0.8464 | 0.7676 | 0.1743 | 0.1521 | +1.4 (1.5) | −6.5 (2.0) |

By chronological fold, 90¢+:

| Label | Fold | n | Hit rate | Mean ask | Mean `p_hat` | Brier (ask) | Brier (`p_hat`) | Brier (`min(p_hat, model)`) |
|---|---|---|---|---|---|---|---|---|
| `ADD_OK` | Dec 3–9 | 2,890 | 92.3% | 0.9342 | 0.9225 | 0.0709 | 0.0708 | 0.0733 |
| `ADD_OK` | Dec 10–17 | 3,337 | 92.7% | 0.9347 | 0.9247 | 0.0673 | 0.0672 | 0.0691 |
| `ADD_OK` | Dec 18–25 | 3,152 | 92.9% | 0.9364 | 0.9268 | 0.0655 | 0.0653 | 0.0675 |
| `ADD_OK` | Dec 26 | 387 | 94.1% | 0.9305 | 0.9214 | 0.0560 | 0.0564 | 0.0564 |
| `WIDE_QUOTE` | Dec 3–9 | 264 | 86.7% | 0.9661 | 0.8380 | 0.1267 | 0.0951 | 0.0972 |
| `WIDE_QUOTE` | Dec 10–17 | 346 | 83.8% | 0.9628 | 0.8324 | 0.1515 | 0.1106 | 0.1142 |
| `WIDE_QUOTE` | Dec 18–25 | 530 | 90.2% | 0.9612 | 0.8934 | 0.0923 | 0.0858 | 0.0873 |
| `WIDE_QUOTE` | Dec 26 | 11 | 81.8% | 0.9555 | 0.8900 | 0.1627 | 0.1637 | 0.1637 |
| `ADD_INEFFICIENT` | Dec 3–9 | 262 | 98.5% | 0.9769 | 0.9573 | 0.0152 | 0.0159 | 0.0209 |
| `ADD_INEFFICIENT` | Dec 10–17 | 168 | 95.2% | 0.9773 | 0.9592 | 0.0463 | 0.0458 | 0.0471 |
| `ADD_INEFFICIENT` | Dec 18–25 | 133 | 94.0% | 0.9775 | 0.9583 | 0.0577 | 0.0567 | 0.0581 |
| `MAKER_CHECK` | Dec 3–9 | 347 | 96.5% | 0.9900 | 0.9740 | 0.0340 | 0.0335 | 0.0336 |
| `MAKER_CHECK` | Dec 10–17 | 395 | 99.2% | 0.9900 | 0.9761 | 0.0075 | 0.0078 | 0.0110 |
| `MAKER_CHECK` | Dec 18–25 | 337 | 98.2% | 0.9900 | 0.9782 | 0.0175 | 0.0176 | 0.0199 |

Reading:

- `p_hat` is within 0.2 points of the hit rate in each of the three full folds for `ADD_OK` legs at 90¢+. The ask is 0.7–1.1 points too high in each. Use `p_hat` wherever a leg probability is needed.
- Taking the lower of `p_hat` and the production calibrated model made Brier worse in every full fold (0.0733 against 0.0708, 0.0691 against 0.0672, 0.0675 against 0.0653). The prototype does not use the model in `p_hat`; it passes `cal_p` through for the audit.
- `WIDE_QUOTE` is the one label that separates hit rates: 5.9 to 12.5 points under the ask in every full fold.
- `ADD_INEFFICIENT` legs (tight, 97–98¢, `kappa_mid` under 0.60) drifted from 98.5% to 94.0% across the folds against a constant 97.7¢ ask. They buy about 2.3% of payout each. The label marks poor value, and since Dec 10 also a hit rate under the ask.
- These thresholds (5¢, 0.60, 99¢) were set by CLA-125, CLA-176 and CLA-207 using this same panel, with Dec 26 as CLA-207's holdout. The fold table shows stability of frozen rules. It is not a fresh out-of-sample test.

### Protected floors (`*PROT` YES)

Program `prot_twin.jq` on 374 placed protected floors asked 0.90–0.995. The twin is the standard-series ticker; `p_hat = min(twin mid, ask)`.

| Label | n | Slates | Hit rate | Mean ask | Mean `p_hat` | Brier (ask) | Brier (`p_hat`) | Hit − `p_hat` (SE) |
|---|---|---|---|---|---|---|---|---|
| Twin mid 90¢+ (`ADD_OK`) | 135 | 5 | 92.6% | 0.9452 | 0.9215 | 0.0683 | 0.0680 | +0.4 (2.1) |
| `PROT_TWIN_LT90` | 106 | 4 | 80.2% | 0.9132 | 0.8800 | 0.1721 | 0.1665 | −7.8 (1.8) |
| `PROT_TWIN_MISSING` | 133 | 6 | 91.7% | 0.9437 | | 0.0742 | | |

- By fold, `PROT_TWIN_LT90`: Dec 18–25 79.2% (n 77), Dec 26 82.8% (n 29). Twin mid 90¢+: 93.2% (n 88) and 91.5% (n 47).
- With the twin's first pre-game mid instead of its last (safe against quotes that post-date placement): 82.6% (n 109) against 90.9% (n 132).
- For `PROT_TWIN_LT90` even the twin mid is 7.8 points too high. Read the label as "an 80% leg", not as a leg with `p_hat` 0.88.
- This reproduces CLA-207 with the prototype's code. It trips CLA-176's kill condition P4, which is an escalation to the Bet Placer, not an automatic change. `*PROT` stays mandatory on every YES player prop; the label only says which protected floors do not belong in a 90%+ slot.

## 8. Dabble 16-leg slips

Replay on 38 graded slips of exactly 16 legs (23 slates, 595 graded legs), ranking legs inside each slip by Dabble's no-vig probability:

| Legs | n | Hit rate | Mean no-vig probability |
|---|---|---|---|
| Weakest leg of each slip | 38 | 57.9% | 0.616 |
| Weakest three | 114 | 67.5% | 0.624 |
| Other thirteen | 481 | 68.8% | 0.669 |
| Strongest three | 114 | 68.4% | 0.698 |
| All | 595 | 68.6% | 0.660 |

Brier score of the no-vig probability: 0.2075. Mean hits per slip 10.7 of 16; no slip won.

The weakest leg hit 10.9 points less than the other thirteen, with a standard error near 8 points on 38 legs. The weakest three were 1.3 points under. That is not evidence that a within-slip swap helps, and it agrees with CLA-123 (within-slip concordance 0.50). `dabble_swap` therefore ships as an audit record only. The binding constraint on Dabble is the level: sixteen legs at 68.6% survive 0.24% of the time, sixteen at 90% survive 18.5%.

## 9. Today's shadow output and the forward test

`stage_b_leg_feed_2026-12-27.jsonl`: 787 legs (NBA 720 on 12 games, NHL 67 on 7 games), one read logged at 8:13 AM PT, before the first start (12:00 PM PT).

| Count | Legs |
|---|---|
| `ADD_OK` / `ADD_INEFFICIENT` / `WIDE_QUOTE` / `MAKER_CHECK` | 781 / 6 / 0 / 0 |
| Not blocked for Kalshi (all player NO ceilings) | 525 |
| `YES_PLAYER_NEEDS_PROT` | 260 |
| of those, twin mid 90¢+ | 55 |
| of those, ask 90¢+ with twin mid under 90¢ | 10 |
| `YES_PLAYER_NO_PROT_SERIES` (NHL) | 2 |
| Not blocked, `ADD_OK`, ask 90¢+ | 151 |

For those 151 legs, `kappa_mid` runs 0.66 to 0.95 (median 0.88). Their `eff` by ticket size at the prior floor:

| Posted before the leg | Legs with `eff` ≥ 0.60 | Median `eff` | Median predicted gain |
|---|---|---|---|
| 5x | 151 | 0.88 | 8.6% |
| 20x | 151 | 0.86 | 8.4% |
| 100x | 146 | 0.76 | 7.5% |
| 250x | 100 | 0.63 | 6.1% |
| 500x | 0 | 0.49 | 4.8% |
| 1,000x | 0 | 0.34 | 3.3% |

Limits of today's feed: the tracker pool holds no `*PROT` quotes and no game-line legs, so the feed gives the twin mid and `prot_ticker` for each YES player prop and leaves the protected leg's own ask to the builder's book read. The pool is also pre-filtered to tight quotes, so no leg is labelled wide today.

**Forward test.** The feed file is the pre-registration. Once Dec 27 is graded, score `p_hat` and the labels on these 787 legs with `stage_d_labels.jq`. No threshold in this report has seen that slate.

## 10. Shadow-output schemas

All files are JSON lines, one record per line, UTF-8, written under `research/claude_architect/reports/CLA-266_scripts/` in this prototype. A production writer should use `data/shadow/marginal_leg/<slate>/<name>.jsonl` or wherever the placer keeps shadow feeds; that choice is the owner's.

### `cla266.leg_feed.v1` (one row per leg per tracker slot)

| Field | Type | Meaning |
|---|---|---|
| `asof`, `slot` | string | Time of the book read, tracker slot |
| `leg`, `ticker`, `side`, `sport`, `series`, `game`, `teams`, `tip`, `player`, `market`, `threshold` | | Identity; `leg` = `ticker:side` is the join key |
| `ask`, `bid`, `mid`, `width` | number | Section 3.1 |
| `cls`, `prot_yes` | string, bool | Class |
| `p_hat`, `p_src` | number or null, `"mid"` / `"twin_mid"` / null | Leg hit probability and its source |
| `twin_mid` | number or null | Protected floors only |
| `kappa_mid`, `near_certain`, `label`, `kalshi_block` | | Section 3.1 |
| `prot_ticker`, `twin_mid_lt90` | string or null, bool or null | For a standard YES player prop: the protected ticker to buy instead, and whether this leg's mid is under 90¢ |
| `cal_p`, `injury` | | Passed through for the audit; not used in `p_hat` |
| `naive_gain_pct`, `dln_posted`, `dln_surv` | number | `100(1/ask − 1)`, `−ln ask`, `ln p_hat` |
| `f_used`, `f_src` | number, string | Dollar floor and where it came from |
| `ladder` | array of 6 | `{base_posted, credit, gain_hat_pct, breakeven_p, eff}` at 5, 20, 100, 250, 500, 1,000x |

### `cla266.marginal.v1` (one row per ticket and candidate leg)

`leg`, `base_legs`, `base_posted`, `f_used`, `paid_before_hat`, `paid_after_hat`, `credit_hat`, `dln_posted`, `dln_quote_hat`, `naive_gain_pct`, `gain_hat_pct`, `breakeven_p`, `p_hat`, `dln_surv`, `eff`, `margin_pp`, `same_game`, `same_player`, `leg_label`, `action`. Definitions in section 3.2.

### `cla266.marginal_loo.v1` (post-mortem: one row per placed ticket-leg)

`d`, `ticket`, `tag`, `n_legs`, `leg`, `cls`, `same_game_legs`, `ask`, `y`, `f_used`, `base_posted`, `credit_hat`, `gain_hat_pct`, `naive_gain_pct`, `breakeven_p`, `size_label`.

### `cla266.rfq_marginal.v1` (one row per RFQ variant)

`name`, `round`, `hms`, `n_add`, `added[]` (leg features of each added leg), `base_posted`, `n_quotes`, `best_px`, `best_maker`, `best_mult`, `base_px_interp`, `marginal_ratio`, `naive_ratio`, `credit_time`, `rho_base`, `rho_v`, `credit_drift`, `ref_present`, `credit_ref`, `same_game`, `in_scope`, `max_width`, `max_ask`, `labels[]`.

### `cla266.dabble_swap.v1`

`n_legs` (always 16), `out_leg`, `in_leg`, `p_out`, `p_in`, `dln_surv`, `dln_payout`, `slip_survival_before`, `slip_survival_after`, `same_player_conflict`, `action` (`SWAP`, `KEEP`, `REJECT_SAME_PLAYER`).

### How each consumer reads it

- **Parlay builder.** Join the feed on `leg`. Skip rows with a `kalshi_block`; for `YES_PLAYER_NEEDS_PROT` read the book for `prot_ticker` and call `leg_features` with the twin fields. Call `marginal_record(ticket, candidate, f)` before each addition and log the record. Nothing is refused in shadow mode.
- **Exposure caps.** When a ceiling rung is at its cap, drop every candidate with that `player` and take the next candidate from a different player. `marginal_record` returns `SAME_PLAYER` for any candidate whose player is already on the ticket, so a tighter rung of the same player never comes back as `ADD_OK`.
- **Dabble 16-leg builder.** Rank by `p_hat` where a Kalshi quote exists for the same line. `dabble_swap` raises an error on any slip that is not exactly 16 legs.
- **Pre-bet audit.** For the finished ticket, run the leave-one-out record per leg and `ticket_summary`. Print `paid_hat`, expected survival, the count of legs with each label and each `action`, in dollars for the ticket's stake.
- **Post-mortem.** Join `cla266.marginal_loo.v1` to graded outcomes and report hit rate against `breakeven_p` by `size_label`.

## 11. Prototype files

In `research/claude_architect/reports/CLA-266_scripts/`:

| File | What it is | Ran? |
|---|---|---|
| `core_vectors.jq`, `tests/vectors.json` | Reference `legf`, `marg`, `dswap`, `fday` and the unit-test vectors they produced (15 legs, 8 marginal cases, 6 credit rows, 3 floor cases, 5 Dabble cases) | Yes |
| `stage_a_rfq_marginal.jq`, `stage_a_rfq_marginal.jsonl` | Credit per RFQ variant from raw quotes | Yes |
| `stage_b_leg_feed.jq`, `stage_b_leg_feed_2026-12-27.jsonl` | Today's leg feed | Yes |
| `stage_c_loo.jq`, `stage_c_loo_2026-12-26.jsonl` | Leave-one-out records | Yes |
| `stage_d_labels.jq`, `wf_floor.jq`, `prot_twin.jq` | Validation programs | Yes |
| `cla266_marginal_leg.py` | Python port of all of the above | **No** |
| `test_cla266_marginal_leg.py` | 13 `unittest` cases: 11 against `tests/vectors.json` and hand-checked values, plus two parity tests against the stage A (34 variants) and stage B (787 legs) outputs on disk | **No** |
| `README.md` | Invocation lines, golden values, traps | |

Unit-test examples (from `tests/vectors.json`, floor $0.001525):

| Case | Input | Expected |
|---|---|---|
| Leg L1 | NBA rebounds NO, ask 0.92, bid 0.90 | `p_hat` 0.91, `kappa_mid` 0.8841, `ADD_OK` |
| Leg L2 | NHL goals NO, ask 0.985, bid 0.951 | `kappa_mid` 0.4647, `ADD_INEFFICIENT` |
| Leg L3 | ask 0.92, bid 0.80 | `WIDE_QUOTE` |
| Leg L5 | Protected rebounds YES, ask 0.92; twin 0.89 / 0.88 | `p_hat` 0.885, `PROT_TWIN_LT90` |
| Leg L7 | Protected receptions YES, no twin | `p_hat` null, `PROT_TWIN_MISSING` |
| Leg L8 | Standard NBA points YES | `kalshi_block` `YES_PLAYER_NEEDS_PROT` |
| Leg L11 | NCAAB total NO | `kalshi_block` `NCAAB_EXCLUDED` |
| Leg L13 | MLB strikeouts NO (`KXMLBKS`) | `cls` `PLAYER_NO` (the class-rule fix) |
| Leg L15 | MLB hits YES (`KXMLBHIT`) | `kalshi_block` `YES_PLAYER_NO_PROT_SERIES` |
| M1 | Four-leg base at 1.31x, independent 92¢ leg | credit 0.9979, gain 8.68%, break-even 0.9202, `ADD_OK` |
| M2 | Same base, 96¢ leg from a game already on the ticket | gain −1.61%, break-even 1.0164, `SAME_GAME_REQUOTE` |
| M3 | Base at 512x, 92¢ / 91¢ leg | credit 0.5512, gain 4.70%, break-even 0.9551, `eff` 0.5174, `SIZE_INEFFICIENT` |
| M8 | M3 with floor $0.0006 | credit 0.7574, gain 6.52%, `eff` 0.7109, `ADD_OK` |
| Floor | prior 0.001525; today 0.0006, 0.0008, 0.0007 | 0.000906 |
| D1 | 16-leg slip, weakest 0.80; candidate 0.90 | `SWAP`, survival 0.1155 to 0.1299 |
| D5 | 15-leg slip | error |

Pseudocode of the core, as run:

```
leg_features(leg):
    mid = (ask + bid) / 2;  width = ask - bid
    if PROT YES:  p = min(twin_mid, ask) if twin is tight else None
    else:         p = min(mid, ask)
    kappa = ln(ask) / ln(p)
    label = first of WIDE_QUOTE (width > 0.0505), MAKER_CHECK (ask >= 0.99),
            PROT_TWIN_MISSING, PROT_TWIN_LT90, ADD_INEFFICIENT (kappa < 0.60), ADD_OK

marginal_record(base, cand, f):
    A = product(ask of base legs)
    g = ln((A + f) / (A * cand.ask + f)) - (0.057 if cand.game in base games else 0)
    breakeven = exp(-g);  eff = g / -ln(cand.p_hat)
    action = first of cand.label (if not ADD_OK), SAME_PLAYER, SAME_GAME_REQUOTE,
             SIZE_INEFFICIENT (eff < 0.60), ADD_OK

floor_for_day(prior, todays_diffs):
    return prior if none else (median(todays_diffs) * n + prior) / (n + 1)
```

## 12. Promotion criteria

Everything starts in shadow. Each rule names the evidence that would move it.

| Id | Item | Promote when | Kill when |
|---|---|---|---|
| P1 | `p_hat` as the audit's leg probability | 3,000 new `ADD_OK` legs at 90¢+ on 10 or more slates: hit − `p_hat` within ±1.0 point (clustered SE at most 0.5) and Brier(`p_hat`) at most Brier(ask) | Hit − `p_hat` beyond ±2 points on 10 slates |
| P2 | `WIDE_QUOTE` as a veto for 90%+ slots | 300 new wide legs at 90¢+: hit − ask at or below −4 points with SE at most 2. Already −8.9 (2.3) on 1,151 legs and negative in every fold. | Hit − ask above −2 points on 300 legs |
| P3 | `PROT_TWIN_LT90` out of 90%+ slots | 100 new legs on 5 or more slates at 86% or lower. Already 80.2% on 106 legs and 82.8% on the Dec 26 holdout. Escalate to the Bet Placer; do not auto-tighten. | 100 new legs at 90% or higher |
| P4 | Dollar-floor price (`gain_hat_pct`, `breakeven_p`) shown in the builder | 150 new priced combos at 20x posted or more on 10 slates: log error with the same-day floor at most 0.26 and under the regional fit on 60% of days | Error above 0.35, or the regional fit better on 70% of days |
| P5 | `SIZE_INEFFICIENT` as a stop on adding legs | 60 new tickets at 300x posted or more: flagged legs hit at least 5 points under `breakeven_p` and at least 1.5 points under `SIZE_OK` legs relative to ask. This caps the headline multiple, so it is the owner's decision. | Flagged legs within 2 points of break-even |
| P6 | `SAME_GAME_REQUOTE` term (−0.057) | 30 same-second pre-game controls across 5 or more games with mean log credit between −0.03 and −0.09 | Mean above −0.02 |
| P7 | `dabble_swap` | 150 new graded slips with the weakest three at least 4 points under the rest (SE at most 2) | Stays audit-only otherwise |
| P8 | `ADD_INEFFICIENT` / `MAKER_CHECK` | Keep as value labels. Promote `MAKER_CHECK` to "re-quote required" after 20 new RFQ pairs with the reference maker absent in 30% or more | |

Before any promotion the Python port must pass its unit tests on a machine that runs Python, including both disk-parity tests.

## 13. Limits

- **Python was not executed.** The `jq` programs are what produced every number. The port may contain errors that only running the tests will show.
- **The thresholds are not independent of the panels that score them here** (section 7). Today's feed is the first clean test.
- **Stage A is one base ticket on one evening**, mostly in-play legs, with one or two quotes per leg type. The drift control rests on 12 quotes.
- **The floor varies fivefold by day** and is too harsh above 3,000x posted. Same-day quotes are needed for a usable `breakeven_p` on large tickets.
- **Ticket-legs are not independent.** Standard errors are clustered by slate; 18 slates is a small number of clusters.
- **The size effect on hit rate (section 6) is an association.** Its cause is not established.
- **No `*PROT` quotes in the tracker pool.** The protected leg's `p_hat` needs the builder's own book read of both the protected ticker and its twin.
- **MLB, NFL and NCAAF legs** appear only in the placed-ticket table, not in the tracked panel (NBA, NCAAB, NHL). No MLB leg exists in December.
- "Protected Picks" follows the ledger's meaning (`*PROT` legs on every YES player prop). The one-miss collection was not used on any placed ticket (CLA-207), so no one-miss discount is applied.
