# CLA-942 — Walk-Forward Validation: Marginal effect of adding one leg (best quote), pass 4

Brief: CLA-942 (Worker 5). Role: Maya (red-team audit of the earlier passes) with Devon's shadow spec at the end. Written 2026-12-30, 06:11–06:36 PT.
Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), table "Marginal effect of adding one leg (best quote)".
Earlier passes on this topic: CLA-176, CLA-207, CLA-266, CLA-302, CLA-361, CLA-455, CLA-547, CLA-640, CLA-670. This pass does not repeat them; section 1 lists what is new.
Status: research and shadow spec only. No database was opened, no RFQ was sent, no order was placed, no production file was changed, nothing was committed. No game result dated December 27 or later was read: the December 27–30 rows used here are fill prices and RFQ quote records only.

---

## 0. Verdict and summary

**Verdict: REJECT for live use, again. The marginal-leg metric does not improve the hit rate or calibration of any leg class. The price half of it gets a corrected number, which goes to SHADOW only.**

| Question | Pass-4 result | Decision |
|---|---|---|
| Does a marginal-add label (cheap / review / costly to add) pick legs that hit more often than their price says? | No. On 12,430 tracked legs at 90¢+ (22 dates, Dec 3–26) no tight-quote label cell is more than 1.7 standard errors from the capped mid. Class-by-label offsets learned walk-forward left the Brier score unchanged or worse in all five classes | **Reject** as a selection or calibration feature |
| How much of an added leg's odds does the best quote pay above 20x? | About **60%**, not the 85–95% the earlier passes used. Two new direct measurements agree: 22 nested ticket pairs (median 0.65, leave-one-day-out fit 0.52–0.60) and 8 leg-swap re-quotes of the same ticket (median 0.60) | **Shadow** the new credit; retire the CLA-176 and CLA-670 marginal numbers |
| Do the earlier price curves hold on fills they never saw? | Partly. On 109 pregame fills from Dec 26–29 the CLA-176 lines missed by 0.42 log units and the CLA-670 curve by 0.44, against 0.74 for the GB-145 full-credit rule. Both were built for ticket level, and both over-predict the gain from adding legs to a ticket by about 0.37 log units | Keep either curve for "what will this ticket fill at" (±50%); **reject** both for "what does one more leg add" |
| Do makers price off the mid, so wide-quote legs earn more credit? | No. A mid-based fit was worse than an ask-based fit on all four forward days (pooled error 0.54 against 0.42) and the spread coefficient shrank from 0.49 to 0.05 as data accumulated | **Reject** |
| Is there a fixed charge per leg, so a 99¢ leg costs more than it adds? | No. The per-leg coefficient is +0.003 to +0.008 log units and adds error on three of four forward days; on nested pairs it is −0.002 to +0.002 | **Reject** |
| Does the best maker leave when legs are added? | Not visible in quote counts: 7–17 makers quoted in round one at every size from 1.4x to 69,800x. What does happen is a dominated rung: one 107-leg ticket filled at 148x seconds after a 99-leg subset of it filled at 374x | **Shadow** a dominated-rung audit check |
| Dabble 16-leg slips: is the 16th leg the weak one? | No. On 56 complete graded slips the four lowest-ranked legs hit 59.8% and the four highest-ranked 61.6%. The model is over-confident on its top picks (−10.1 ± 5.2 points), not weak at the bottom | No rule change; report only |

What to take away:

1. **Leg selection is unchanged.** Price a leg at the lower of its mid and its ask minus 1¢. Nothing derived from "what the leg adds" improves on that.
2. **Above 20x posted, every added leg costs expected value.** At 60% credit a 90¢ leg must hit 93.9% to pay for itself, a 95¢ leg 97.0% and a 98¢ leg 98.8%. Tracked tight legs hit 89–92%, 92–94% and 96–98% in those bands. Realized cost per added leg was 2.7–5.9% of the ticket's expected value below 96¢ and 0.3–2.7% at 96¢ and above (section 4.2).
3. **Protected floors under 96¢ cost about twice what the meter predicts.** Placed `*PROT` YES legs asked at 90–96¢ on Dec 23–26 hit 85.8% (148 legs) and cost 9.6–10.1% each; at 96¢ and above they hit 76 of 76. This repeats the known 96¢ rule on the cost scale. It is not a new finding.
4. **In dollars.** On Dec 28 a $2.50 stake on the 83-leg rung paid $236 if every leg hit, and the same stake on the 112-leg rung paid $2,337. The 29 extra legs had to all hit 10.1% of the time for the larger ticket to be worth as much; their asks implied 3.6%.
5. **Sports covered.** NBA, NHL and NCAAB carry the outcome tables; fills are mostly NBA and NHL. NFL, NCAAF and MLB have no tracked 90¢+ legs in this window, so for them the outcome test is not passed, only untested.

Everything was computed with inline `jq` (the runner refuses `python3`). The Python prototype beside this report was written by hand and **has not been executed**.

---

## 1. What is new in this pass

| Earlier result | What pass 4 adds |
|---|---|
| CLA-176 fitted credit by posted multiple on fills and quotes to Dec 26 | Forward score on Dec 26–29 fills (109 pregame tickets), of which Dec 27–29 (74) were seen by no earlier pass |
| CLA-670 replaced the flat floor with a price curve fitted on Dec 1–25 tickets | Same forward score, plus the first within-wave test: nested ticket pairs, where one filled ticket's legs are a strict subset of another's |
| CLA-207 tested a same-day anchor on data to Dec 26 | Forward test of the anchor on Dec 26–29 |
| CLA-721 asked whether the high-multiple markup scales with leg width | Ask-basis against mid-basis walk-forward fit |
| GB-145 warned that a 99¢ leg "can cost payout if the best maker leaves" | RFQ round logs (new on Dec 29–30 fills): quote counts per round and leg swaps on the same ticket |
| CLA-640 and CLA-670 calibrated a cost meter on placed legs | The same meter as a fixed-rule label on the tracked universe, by class, with Dec 26 added, and a walk-forward test of learned offsets |
| CLA-176 used 54 Dabble slips for slip-level misses | Within-slip rank table on 56 complete slips from the Dec 29 ledger |

Outcome evidence has not grown since December 26, because the holdout from December 27 is sealed. The new evidence in this pass is therefore mostly on the price side, where using later fills opens no result.

### 1.1 Data

| File | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-884_scripts/fl.jsonl`, `tk.jsonl` | 185 fills; 175 with a fill multiple and a stake of $0.20 or more; 138 pregame with every leg priced; 117 of those with every bid | Dec 23–29 | Price side |
| `data/real_kalshi_combos.jsonl` (`combo_fill` rows, price fields only) | 18 fills with `requote_attempts`, 44 RFQ rounds, 13 distinct tickets | Dec 29–30 | Quote counts, leg swaps |
| `CLA-781_scripts/g781.jsonl` | 32,100 tracked legs; 12,430 at 90¢+ with a bid (12 NHL YES rows with broken quotes left out) | 22 dates, Dec 3–26 | Outcome side, candidate universe |
| `CLA-884_scripts/fx.jsonl` | 9,565 fill-leg slots; 585 distinct pregame non-NCAAB legs at 90¢+ graded | Dec 23–26 | Outcome side, placed legs including `*PROT` |
| `data/iteration/dabble_2026-12-29/dabble_ledger.csv` | 1,734 rows before Dec 27; 56 complete 16-leg slips with a model probability on every leg | Oct 21 – Dec 26 | Dabble |

New extracts in `CLA-942_scripts/`: `tb942.jsonl` (ticket price table), `np942.jsonl` (nested pairs), `rq942.jsonl` (RFQ rounds), `README.md` (programs), `multiple_testing_ledger.jsonl`, `cla942_marginal_add_shadow.py` (not executed).

### 1.2 Terms

- **Posted multiple**: 1 ÷ product of the legs' asks. `u = ln(posted)`.
- **Fill multiple**: payout ÷ stake, fee included. `lq = ln(fill multiple)`.
- **Keep**: fill multiple ÷ posted multiple.
- **Credit**: the share of the added legs' `ln(1/ask)` that the fill paid. For two tickets A ⊂ B, `credit = (lq_B − lq_A) ÷ (u_B − u_A)`.
- **Need**: the hit rate at which an added leg leaves expected payout unchanged, `ask^credit`.
- **Add cost**: `1 − p ÷ need`, the share of the ticket's expected value given up by adding a leg with true hit rate `p`.
- **p̂**: `min(mid, ask − 0.01)`; for placed legs without a stored bid, `ask − 0.01`.
- Bracketed "±" figures are standard errors in percentage points, clustered by date (tracked legs) or by game (placed legs). Errors on prices are mean absolute errors in log units; 0.42 log units is a factor of about 1.5.

### 1.3 Method

- Chronological only. Fitted models use tickets dated strictly before the test day (expanding window; test days Dec 26, 27, 28, 29).
- Fixed rules (the earlier curves, the full-credit rule, the add-cost label) need no fit, so every day after their fit window is out of sample. The CLA-176 lines were fitted to Dec 25 and the CLA-670 curve on Dec 1–25.
- Learned class offsets use only dates before the test date, shrunk by `n ÷ (n + 200)`, starting at the fourth date.
- Scores: hit rate against p̂, Brier score, add cost predicted and realized, sample sizes and date or game counts in every table.

---

## 2. The feature under test

For a ticket `T` and a candidate leg `ℓ` read from one book snapshot:

| Field | Definition |
|---|---|
| `u_T` | `−Σ ln(ask_i)` over the legs of `T` |
| `credit_hat` | 1.00 if `u_T < ln 20`, else 0.60 (section 3.2; range 0.52–0.70) |
| `need` | `ask_ℓ ^ credit_hat` |
| `p_hat` | `min(mid_ℓ, ask_ℓ − 0.01)` |
| `add_cost` | `1 − p_hat ÷ need` |
| `label` | `ADD` if `add_cost < 0.02`, `REVIEW` if below 0.05, else `SKIP` |
| `gain_pct` | `ask_ℓ ^ (−credit_hat) − 1`, the payout lift from the leg |

The label test in section 4 uses credit 0.85 for the cut-offs, because that is what CLA-670's curve implies at 100–300x and it was fixed before this pass looked at outcomes. Costs are also reported at credit 1.00 and 0.60.

---

## 3. Price side: what does one more leg pay?

### 3.1 The earlier rules on fills they had not seen

Pregame fills with every leg priced, Dec 26–29. "CLA-176" is its last-fold line per region; "CLA-670" is its piecewise curve. Bias is actual minus predicted: positive means the fill paid more than predicted.

| Posted multiple | Fills | Days | Median keep | Error, full credit | Error, CLA-176 | Error, CLA-670 | Bias, CLA-176 | Bias, CLA-670 |
|---|---|---|---|---|---|---|---|---|
| Below 20x | 7 | 1 | 0.954 | 0.113 | 0.086 | 0.136 | −0.068 | +0.028 |
| 20x – 100x | 25 | 4 | 0.863 | 0.292 | 0.276 | 0.292 | +0.081 | +0.106 |
| 100x – 300x | 20 | 4 | 0.826 | 0.226 | 0.195 | 0.267 | +0.136 | +0.240 |
| 300x – 3,000x | 39 | 4 | 0.532 | 0.692 | 0.468 | 0.418 | +0.211 | +0.091 |
| Above 3,000x | 18 | 3 | 0.168 | 2.281 | 0.868 | 1.018 | +0.512 | −0.922 |
| **All, Dec 26–29** | 109 | 4 | 0.703 | 0.740 | **0.415** | 0.442 | +0.199 | −0.050 |
| Dec 27–29 only | 74 | 3 | 0.666 | 0.871 | 0.472 | 0.511 | +0.244 | −0.090 |

By day (full credit / CLA-176 / CLA-670): Dec 26, 35 fills, 0.462 / 0.296 / 0.297; Dec 27, 28 fills, 1.033 / 0.326 / 0.632; Dec 28, 15 fills, 0.700 / 0.341 / 0.324; Dec 29, 31 fills, 0.808 / 0.668 / 0.493. The daily bias of the CLA-670 curve ran from −0.27 to +0.07 and that of the CLA-176 lines from −0.04 to +0.55.

Reading: both curves still beat the full-credit rule by a wide margin above 20x, and neither beats the other. A ticket-level forecast is good to about a factor of 1.5. The level moves by day, as CLA-176 said it would. Between 20x and 300x the forward fills kept more than either curve expected (median keep 0.83–0.86 against the 0.70–0.80 of CLA-176's test rows).

Basis note: CLA-176 fitted pre-fee quotes and this table scores fee-included fills. The fee is worth at most 0.067 log units, so the CLA-176 bias would be about 0.07 larger on its own basis. CLA-670 used the fee-included basis.

**Walk-forward refits and the same-day anchor** (117 pregame fills with every bid; test rows 26 / 28 / 15 / 19):

| Test day | Train | Full credit | Ask fit | Mid fit | Ask + spread term | CLA-670 curve | Curve + same-day anchor |
|---|---|---|---|---|---|---|---|
| Dec 26 | 29 | 0.327 | 0.319 | 0.464 | 0.423 | 0.300 | 0.227 |
| Dec 27 | 55 | 1.033 | 0.503 | 0.655 | 0.545 | 0.632 | 0.734 |
| Dec 28 | 83 | 0.700 | 0.355 | 0.446 | 0.324 | 0.324 | 0.330 |
| Dec 29 | 98 | 0.460 | 0.502 | 0.527 | 0.502 | 0.434 | 0.404 |
| Pooled, 88 rows | | 0.644 | **0.423** | 0.535 | 0.462 | 0.439 | 0.444 |

"Ask fit" is `lq = α + β·u + γ·u²`. "Mid fit" replaces `u` by the same sum over mids. The spread term is `Σ ln(ask ÷ mid)`. The anchor is CLA-207's: the mean residual of earlier same-day fills, shrunk by `n ÷ (n + 1)`.

- **Mid basis rejected.** It was worse than the ask basis on all four days. The spread coefficient fell fold by fold: 0.486, 0.175, 0.088, 0.049. This answers CLA-721's open question: the high-multiple markup does not scale with leg width in any way these fills can show.
- **Same-day anchor not confirmed.** It helped on Dec 26 and Dec 29 and hurt on Dec 27. Pooled it was level with the curve alone (0.444 against 0.439). CLA-207's gain (0.354 to 0.248) does not carry forward.

### 3.2 Nested tickets: the direct measurement

A ladder is several tickets built from one pool, each higher rung holding the lower rung's legs plus more. When rung A's legs are a strict subset of rung B's and both filled, the two fills price the added legs directly, with no model.

The December 23–29 fills contain 32 such pairs, 27 after removing top-up copies, from 9 ladders on 5 days (Dec 25–29). All 27 are pregame on both sides. Fill times are within 12 minutes of each other, and within 5 minutes for 26 of the 27. Added blocks hold 5 to 52 legs (median 13) at a mean ask of about 90¢.

| Posted multiple of the smaller ticket | Pairs | Days | Median credit | Range | Median posted |
|---|---|---|---|---|---|
| Below 20x | 2 | 1 | 0.991 | 0.948 – 0.991 | 7x |
| 20x – 100x | 6 | 2 | 0.692 | 0.170 – 0.904 | 91x |
| 100x – 300x | 7 | 2 | 0.691 | −0.049 – 0.766 | 168x |
| 300x – 1,000x | 7 | 2 | 0.601 | −0.945 – 0.694 | 424x |
| Above 1,000x | 5 | 3 | 0.538 | 0.296 – 2.828 | 1,356x |

Four of the extreme values come from one fill, discussed in section 3.4. Setting aside the two negative pairs, the one above 1.5 and the two below 20x leaves 22 pairs on 5 days:

| Rule for the change in `lq` | Error | Bias |
|---|---|---|
| Full credit (GB-145) | 0.708 | −0.708 |
| CLA-176 credit table (0.946 / 0.579 / 0.187) | 0.440 | −0.382 |
| CLA-670 curve, difference of two ticket-level forecasts | 0.375 | −0.373 |
| One constant credit, fitted on the other four days | **0.256** | |

The constant fitted on the other days ranged from 0.522 to 0.595. The median pair credit is 0.651 with an interquartile range of 0.56 to 0.69. A two-term fit `Δlq = c·Δu − k·(legs added)` gave `c` 0.55 and `k` −0.002, so there is no per-leg term (section 3.5).

Both earlier rules say an added block pays more than it did, by about 0.37 log units (45%). The cause is that they are ticket-level curves read as if they were marginal. Across tickets the fill follows the posted multiple with a slope near 0.95 up to 300x. Inside one wave the slope is near 0.6. A wave's lowest rung typically fills at 0.8 to 1.0 of its posted multiple, and each further rung is paid at a discount to the one below. The cross-section mixes waves whose lowest rungs sit at different posted levels, so it hides this.

Examples, per $2.50 staked:

- Dec 28 open wave, 83 legs to 112 legs: posted up 27.5 times, fill 94.5x to 934.6x ($236 to $2,337). Credit 0.69.
- Dec 26 protected wave, 113 legs to 126 legs: fill 719x to 1,168x ($1,798 to $2,921). Credit 0.30.
- Dec 25 wave A, 19 legs to 36 legs: fill 71.9x to 333.8x. Credit 0.57.
- Dec 26 short wave, 10 legs to 25 legs: fill 2.3x to 15.6x. Credit 0.99. Below 20x the GB-145 rule still holds.

If every ask were the true probability, the larger ticket of a pair would carry `exp(Δlq − Δu)` of the smaller ticket's expected value per dollar. The median over the 22 pairs is 0.60. For the Dec 28 example it is 0.36.

Limits: pairs inside one ladder overlap, so 27 pairs are about 17 independent increments. Five days. The leave-one-day-out range is the honest spread, and it supports "between 0.5 and 0.7", not a third decimal. One alternative reading is that makers charge more for the second ticket because they have just sold the first. Section 3.3 argues against it.

### 3.3 RFQ rounds: swapping legs on one ticket

From December 29 the placer logs each re-quote round: the number of quotes, the best quote, the posted multiple and the legs swapped. Thirteen distinct tickets carry these records.

Round one, best quote before the fee:

| Ticket | Legs | Posted | Quotes | Best | Best ÷ posted |
|---|---|---|---|---|---|
| D30_AM_500X | 4 | 1.44x | 11 | 1.49x | 1.036 |
| D30_AM_1000X | 5 | 1.60x | 11 | 1.68x | 1.045 |
| D30_AM_100X | 17 | 4.93x | 7 | 4.44x | 0.902 |
| D30_AM_250X | 17 | 4.93x | 7 | 4.48x | 0.910 |
| D30_AM_50X | 17 | 5.63x | 8 | 5.03x | 0.893 |
| D29_OPEN_50X | 53 | 50.2x | 8 | 37.0x | 0.738 |
| D29_OPEN_100X | 35 | 103.7x | 10 | 71.4x | 0.689 |
| D29_OPEN_1000X | 58 | 192.9x | 10 | 144.9x | 0.751 |
| D29_OPEN_250X | 44 | 252.3x | 9 | 156.3x | 0.619 |
| D29_OPEN_500X | 57 | 502.0x | 9 | 333.3x | 0.664 |
| D29_RINSER_CBB_ML | 40 | 9,326x | 17 | 3,333x | 0.357 |
| D29_RINSER_CBB | 53 | 17,212x | 13 | 5,000x | 0.291 |
| D29_RINSER_CBB_ALT80 | 53 | 69,802x | 14 | 2,000x | 0.029 |

- **Makers do not leave as tickets grow.** Seven to seventeen quoted at every size. What falls is the price they offer.
- **The same ticket quoted twice** (D30_AM_100X and D30_AM_250X: same 17 legs, same posted multiple) drew 4.44x and 4.48x. Repeat-quote noise is about 1% at low multiples.
- **Labels and reality.** The Dec 30 morning rungs labelled 500X and 1000X hold 4 and 5 legs and post 1.4–1.6x; the rung labelled 1000X on Dec 29 posted 193x. The ledger note says the tier was not buildable at the probability floor. This is reported for the audit trail, not judged.
- **Rounds with no swap logged zero quotes** after about 1.3 seconds, on four distinct tickets. A round with swaps took about 7.5 seconds. The zero rounds therefore look like rounds in which no new RFQ went out. They are not evidence of makers leaving.

Four rungs (D29_OPEN 50X, 100X, 250X, 500X) were re-quoted three times with two legs swapped each round. That gives 8 transitions on the same ticket, seconds apart, with no fill in between:

| Rung | Round | Posted | Best | Credit of the change |
|---|---|---|---|---|
| 50X | 1 → 2 | 50.2x → 45.2x | 37.0x → 34.5x | 0.68 |
| 50X | 2 → 3 | 45.2x → 41.9x | 34.5x → 33.3x | 0.45 |
| 100X | 1 → 2 | 103.7x → 88.0x | 71.4x → 62.5x | 0.81 |
| 100X | 2 → 3 | 88.0x → 71.3x | 62.5x → 55.6x | 0.56 |
| 250X | 1 → 2 | 252.3x → 200.6x | 156.3x → 135.1x | 0.63 |
| 250X | 2 → 3 | 200.6x → 177.7x | 135.1x → 126.6x | 0.54 |
| 500X | 1 → 2 | 502.0x → 490.8x | 333.3x → 333.3x | 0.00 (one price tick) |
| 500X | 2 → 3 | 490.8x → 412.9x | 333.3x → 294.1x | 0.72 |

Median 0.60. This is the same number as the nested pairs, from a different mechanism and with no ticket sold between quotes, so the low marginal credit is a property of how makers price ticket size and not of a maker's inventory after the first fill.

Each swap moved the ticket to a lower posted multiple, and best ÷ posted rose on all 8 transitions (for the 50X rung 0.738 → 0.763 → 0.795). That is the same fact from the other side: at 60% credit, taking odds off a ticket gives up only 60% of them in payout.

Eight transitions on one slate. Supporting evidence only.

### 3.4 A dominated rung

On December 28 the open wave filled four nested rungs within four seconds: 83 legs at 94.5x, 89 legs at 164.0x, 99 legs at 373.9x, and 112 legs at 934.6x. A fifth rung of 107 legs, which contains the 99-leg rung, filled at 148.4x. Per $1 staked it pays $148.40 where a strict subset of its legs pays $373.90.

This is the event GB-145 warned about, at ladder scale. It is 1 of the 26 distinct tickets in the pairs (CLA-798 counted 8 dominated rungs in 6 of 13 waves on its own definition). A pre-accept check would catch it: do not accept a quote on rung B below the fill of any already-filled rung whose legs are a subset of B's. That is an audit rule for shadow, section 7.

### 3.5 No per-leg charge

GB-145's third claim was that a 99–100¢ leg adds about 1% and can cost payout. If makers charged a fixed amount per leg, a near-certain leg would cost more than it adds. Tested two ways:

- Ticket level, walk-forward (138 pregame fills, test rows 35 / 28 / 15 / 31): adding leg count to the quadratic ask fit moved the error 0.306 → 0.328, 0.478 → 0.486, 0.358 → 0.335, 0.674 → 0.710 (pooled 0.462 → 0.478). The leg-count coefficient was +0.0077, +0.0038, +0.0042, +0.0029 by fold, and −0.0003 on the full sample. A charge would be negative.
- Nested pairs: `k` between −0.002 and +0.002 on every subset, with a leave-one-day-out range of −0.011 to +0.002.

There is no per-leg charge to find. A 99¢ leg is paid for its odds at the same credit as any other leg. It remains a poor add for the reason CLA-176 gave: it lifts payout 0.6% at 60% credit and has to hit 99.4%.

Below 20x the 14 pregame fills of Dec 23–26 kept 0.94–1.00 of posted with 8 to 27 legs, fee included. Two exceptions: a 35-leg ticket at 14.4x kept 0.81, and a late 15-leg ticket at 17.5x kept 0.57.

### 3.6 What an added leg must hit

Need is `ask^credit`. Credit 1.00 applies below 20x posted. Credit 0.60 is this pass's estimate above 20x; 0.85 is what the CLA-670 curve implied at 100–300x and is shown for comparison.

| Ask | Payout lift at credit 0.60 | Need at 1.00 | Need at 0.85 | Need at 0.60 | Add cost at 0.60 if the leg hits ask − 1¢ |
|---|---|---|---|---|---|
| 90¢ | +6.5% | 90.0% | 91.4% | 93.9% | 5.2% |
| 92¢ | +5.1% | 92.0% | 93.2% | 95.1% | 4.3% |
| 95¢ | +3.1% | 95.0% | 95.7% | 97.0% | 3.1% |
| 97¢ | +1.8% | 97.0% | 97.4% | 98.2% | 2.2% |
| 98¢ | +1.2% | 98.0% | 98.3% | 98.8% | 1.8% |
| 99¢ | +0.6% | 99.0% | 99.1% | 99.4% | 1.4% |

Dollar example: a $5 ticket at 500x posted fills near 266x on the forward median keep, so it pays about $1,330. One more 92¢ leg lifts that by about $68 and must hit 95.1%. Tracked NBA NO ceilings asked at 90–93¢ hit 91.6%.

No calibrated leg meets its need above 20x. The add decision is therefore never "does this leg pay for itself". It is "how much expected value is Blaine willing to give up for a larger headline payout", and that is his call. The table gives the price.

---

## 4. Outcome side: does the metric find better legs?

### 4.1 The 90%+ classes by period

Tracked legs asked at 90¢ to 99.4¢ with a bid, any quote width. The tracker holds no `*PROT` tickers and no NBA or NHL totals or spreads. NCAAB is shown because it is a core research sport; it stays off live tickets.

| Class | Period | Legs | Dates | Ask | Mid | Hit | Hit − mid | Brier, ask | Brier, mid |
|---|---|---|---|---|---|---|---|---|---|
| NBA NO ceilings | Dec 3–14 | 1,373 | 10 | 0.937 | 0.920 | 0.910 | −1.0 (0.6) | 0.0831 | 0.0746 |
| | Dec 15–25 | 1,686 | 7 | 0.938 | 0.925 | 0.937 | +1.1 (0.8) | 0.0595 | 0.0570 |
| | Dec 26 | 215 | 1 | 0.937 | 0.927 | 0.944 | +1.7 | 0.0536 | 0.0541 |
| NBA standard YES floors | Dec 3–14 | 474 | 10 | 0.926 | 0.903 | 0.901 | −0.2 (1.2) | 0.0902 | 0.0838 |
| | Dec 15–25 | 687 | 7 | 0.926 | 0.908 | 0.907 | −0.2 (0.7) | 0.0849 | 0.0824 |
| | Dec 26 | 90 | 1 | 0.927 | 0.916 | 0.911 | −0.5 | 0.0798 | 0.0797 |
| NHL NO ceilings | Dec 3–14 | 497 | 10 | 0.925 | 0.907 | 0.897 | −0.9 (1.0) | 0.0941 | 0.0900 |
| | Dec 15–25 | 110 | 4 | 0.931 | 0.907 | 0.945 | +3.9 (3.1) | 0.0528 | 0.0491 |
| | Dec 26 | 100 | 1 | 0.931 | 0.919 | 0.970 | +5.1 | 0.0297 | 0.0311 |
| NCAAB tail NO (total, spread) | Dec 3–14 | 2,953 | 12 | 0.954 | 0.936 | 0.942 | +0.7 (0.6) | 0.0538 | 0.0540 |
| | Dec 15–25 | 1,888 | 7 | 0.955 | 0.939 | 0.935 | −0.4 (0.9) | 0.0602 | 0.0599 |
| NCAAB YES side | Dec 3–14 | 1,385 | 12 | 0.946 | 0.915 | 0.929 | +1.4 (1.1) | 0.0653 | 0.0658 |
| | Dec 15–25 | 972 | 8 | 0.948 | 0.925 | 0.933 | +0.9 (1.4) | 0.0620 | 0.0622 |

December 26, the one date no earlier fit of this topic touched, agrees with the earlier periods: the mid is the calibrated number in every class and no class moved by two standard errors.

### 4.2 Bucket table: tight quotes by class and ask band

Width under 5.05¢. `Hit − p̂` uses the capped mid. Add cost is the realized mean of `1 − y ÷ ask^credit`; "predicted" is the same with p̂ in place of the outcome.

| Class | Ask band | Legs | Dates | Ask | Hit | Hit − p̂ | Brier, p̂ | Brier, ask | Cost at 1.00 | Cost at 0.85 | Cost at 0.60 | Predicted at 0.60 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA NO ceilings | 90–93¢ | 1,182 | 18 | 0.910 | 0.916 | +1.7 (0.8) | 0.0769 | 0.0766 | −0.7% | 0.7% | 3.0% | 4.9% |
| | 93–96¢ | 1,094 | 18 | 0.939 | 0.933 | +0.5 (0.9) | 0.0624 | 0.0624 | 0.6% | 1.6% | 3.1% | 3.6% |
| | 96¢+ | 892 | 18 | 0.970 | 0.955 | −0.3 (0.8) | 0.0427 | 0.0430 | 1.6% | 2.0% | 2.7% | 2.4% |
| NBA standard YES floors | 90–93¢ | 678 | 18 | 0.909 | 0.898 | +0.0 (0.8) | 0.0914 | 0.0916 | 1.2% | 2.6% | 4.9% | 4.9% |
| | 93–96¢ | 406 | 18 | 0.939 | 0.924 | −0.4 (0.9) | 0.0704 | 0.0706 | 1.6% | 2.5% | 4.1% | 3.6% |
| | 96¢+ | 119 | 18 | 0.970 | 0.958 | +0.0 (1.7) | 0.0402 | 0.0403 | 1.2% | 1.7% | 2.4% | 2.5% |
| NHL NO ceilings | 90–93¢ | 354 | 15 | 0.909 | 0.912 | +1.4 (1.0) | 0.0802 | 0.0801 | −0.4% | 1.1% | 3.4% | 4.9% |
| | 93–96¢ | 282 | 15 | 0.938 | 0.936 | +0.9 (2.0) | 0.0599 | 0.0597 | 0.2% | 1.2% | 2.7% | 3.7% |
| | 96¢+ | 48 | 12 | 0.968 | 0.958 | +0.6 (3.2) | 0.0395 | 0.0395 | 1.0% | 1.5% | 2.3% | 2.9% |
| NCAAB tail NO | 90–93¢ | 965 | 19 | 0.911 | 0.893 | −0.4 (1.2) | 0.0953 | 0.0956 | 1.9% | 3.3% | 5.5% | 5.1% |
| | 93–96¢ | 1,091 | 19 | 0.940 | 0.926 | −0.1 (0.5) | 0.0689 | 0.0691 | 1.5% | 2.4% | 3.9% | 3.8% |
| | 96¢+ | 2,218 | 19 | 0.978 | 0.970 | +0.6 (0.6) | 0.0292 | 0.0293 | 0.9% | 1.2% | 1.7% | 2.3% |
| NCAAB YES side | 90–93¢ | 566 | 19 | 0.912 | 0.891 | −0.7 (2.2) | 0.0978 | 0.0980 | 2.3% | 3.7% | 5.9% | 5.1% |
| | 93–96¢ | 723 | 19 | 0.938 | 0.924 | +0.0 (1.0) | 0.0704 | 0.0706 | 1.5% | 2.4% | 4.0% | 4.0% |
| | 96¢+ | 662 | 20 | 0.975 | 0.982 | +2.1 (0.8) | 0.0181 | 0.0177 | −0.7% | −0.3% | 0.3% | 2.4% |

Reading:

- Calibration: of 15 cells, two sit near two standard errors (NBA NO ceilings 90–93¢ at +1.7, z 2.3; NCAAB YES side 96¢+ at +2.1, z 2.6). Fifteen looks produce about one such cell by chance, and neither replicates in the placed legs. The capped mid and the ask have the same Brier score to the third decimal in every cell.
- Cost: at credit 0.60 every cell has a positive realized add cost, and the predicted cost is within 2.2 points of the realized cost in all 15. At credit 1.00 the costs are the spread (−0.7% to 2.3%), which is the sub-20x case.
- NO ceilings are the cheapest class to add at 90–96¢, by 1–2 points. This is a measured cost, not a recommendation: the standing orders rule out player NO ceiling traps, and whether non-trap ceilings may supply multiplier is Blaine's call (CLA-717).

### 4.3 The add-cost label as a fixed rule

Labels from section 2 at credit 0.85. The rule has no fitted part, so all 22 dates are out of sample.

| Class | Label | Legs | Dates | Ask | Hit | Predicted cost | Realized cost | Hit − p̂ |
|---|---|---|---|---|---|---|---|---|
| NBA NO ceilings | ADD | 1,302 | 18 | 0.959 | 0.953 | 1.7% | 1.2% | +0.4 (0.5) |
| | REVIEW | 1,902 | 18 | 0.922 | 0.920 | 2.5% | 1.5% | +1.0 (0.6) |
| | SKIP | 70 | 12 | 0.953 | 0.586 | 27.4% | 38.7% | −11.0 (8.1) |
| NBA standard YES floors | ADD | 321 | 18 | 0.952 | 0.938 | 1.8% | 2.2% | −0.4 (1.3) |
| | REVIEW | 891 | 18 | 0.915 | 0.904 | 2.6% | 2.6% | −0.0 (0.8) |
| | SKIP | 39 | 10 | 0.956 | 0.667 | 37.1% | 30.8% | +6.1 (8.8) |
| NHL NO ceilings | ADD | 141 | 14 | 0.948 | 0.957 | 1.9% | −0.1% | +1.9 (2.2) |
| | REVIEW | 547 | 15 | 0.920 | 0.918 | 2.5% | 1.4% | +1.0 (1.1) |
| | SKIP | 19 | 5 | 0.972 | 0.526 | 35.6% | 46.2% | −10.2 (8.0) |
| NCAAB tail NO | ADD | 2,004 | 18 | 0.972 | 0.965 | 1.6% | 1.2% | +0.4 (0.5) |
| | REVIEW | 2,661 | 19 | 0.941 | 0.920 | 2.9% | 3.0% | −0.2 (0.7) |
| | SKIP | 176 | 15 | 0.958 | 0.943 | 10.0% | 2.1% | +7.6 (3.1) |
| NCAAB YES side | ADD | 661 | 20 | 0.966 | 0.967 | 1.6% | 0.5% | +1.1 (0.8) |
| | REVIEW | 1,439 | 20 | 0.934 | 0.917 | 2.9% | 2.8% | +0.1 (1.2) |
| | SKIP | 257 | 17 | 0.969 | 0.914 | 14.8% | 6.0% | +8.5 (3.1) |

- In the ADD and REVIEW rows the largest gap between hit rate and p̂ is 1.7 standard errors. The label says nothing about which legs hit that p̂ did not already say. It is arithmetic on the ask and the width.
- The meter is calibrated for tight quotes: predicted and realized cost differ by at most 2.0 points in the ten ADD and REVIEW rows.
- SKIP is the wide-quote row (a 95–97¢ ask over a mid of 60–87¢). For NBA and NHL props those legs hit 53–67%: a high ask over a wide book is not a 95% leg. For NCAAB game lines the mid is too low on wide books (+7.6 and +8.5, z 2.4 and 2.7). Both facts were known (CLA-781 width block, CLA-207). Neither is a new signal.

### 4.4 Walk-forward: do learned offsets help?

For each test date from the fourth onward, a class-by-label offset `mean(y − p̂)` was learned on earlier dates only, shrunk, and added to p̂.

| Class | Test legs | Dates | Hit | Mean p̂ | Mean adjusted | Brier, p̂ | Brier, adjusted | z of the difference |
|---|---|---|---|---|---|---|---|---|
| NBA NO ceilings | 3,066 | 15 | 0.927 | 0.921 | 0.922 | 0.0634 | 0.0635 | +1.1 |
| NBA standard YES floors | 1,181 | 15 | 0.903 | 0.903 | 0.904 | 0.0844 | 0.0846 | +2.4 |
| NHL NO ceilings | 522 | 12 | 0.920 | 0.904 | 0.902 | 0.0718 | 0.0717 | −0.7 |
| NCAAB tail NO | 3,882 | 16 | 0.940 | 0.937 | 0.940 | 0.0562 | 0.0562 | −0.6 |
| NCAAB YES side | 1,962 | 17 | 0.937 | 0.918 | 0.924 | 0.0603 | 0.0599 | −1.7 |

A positive z means the adjusted forecast is worse. No class improves at two standard errors, and NBA standard YES floors get worse at 2.4. This is the same null every pass-4 brief has reported with the mid as offset.

### 4.5 Placed legs, December 23–26

Distinct pregame non-NCAAB legs at 90¢+ from the fills, with p̂ = ask − 1¢. Standard errors are clustered by game. Three slates (Dec 23, 25, 26).

| Class | Ask band | Legs | Games | Ask | Hit | Hit − p̂ | Cost at 1.00 | Cost at 0.60 | Predicted at 0.60 |
|---|---|---|---|---|---|---|---|---|---|
| `*PROT` YES floors | 90–93¢ | 94 | 21 | 0.912 | 0.851 | −5.1 (3.6) | 6.7% | 10.1% | 4.7% |
| | 93–96¢ | 54 | 19 | 0.940 | 0.870 | −5.9 (4.7) | 7.3% | 9.6% | 3.5% |
| | 96¢+ | 76 | 22 | 0.977 | 1.000 | +3.3 (0.9) | −2.3% | −1.4% | 1.9% |
| Player NO ceilings | 90–93¢ | 144 | 35 | 0.911 | 0.924 | +2.2 (2.5) | −1.4% | 2.3% | 4.7% |
| | 93–96¢ | 67 | 23 | 0.938 | 0.940 | +1.2 (2.6) | −0.2% | 2.3% | 3.6% |
| | 96¢+ | 113 | 19 | 0.978 | 0.973 | +0.6 (1.4) | 0.5% | 1.4% | 1.9% |
| Game NO (tail totals and spreads) | 90–96¢ | 11 | 5 | 0.913 | 1.000 | | | | |
| Game YES | 90–96¢ | 5 | 4 | 0.920 | 1.000 | | | | |
| Standard YES props | 90¢+ | 21 | up to 15 | 0.928 | 0.905 | | | | |

- **Protected floors.** Below 96¢, 127 of 148 hit (85.8% against a 92.2¢ ask). The meter predicts a cost of 3.5–4.7% per leg and the realized cost is 9.6–10.1%. At 96¢ and above, 76 of 76 hit. The meter is wrong for sub-96¢ protected floors by the size of the haircut earlier briefs measured (CLA-296, CLA-792, CLA-808). The existing rule (protected YES at 96¢+) already covers it.
- **NO ceilings.** Placed legs match the tracker: realized cost 1.4–2.3% at credit 0.60.
- **Tail-total boosters.** Eleven placed game NO legs, all hit, from five games. Too few to score. The tracked NCAAB tail NO rows in 4.2 are the only sizeable booster sample and they are calibrated.

### 4.6 Did the added blocks survive?

For the nested pairs whose added legs are graded (Dec 25–26, at most one added leg ungraded, base above 20x): 7 pairs. The blocks needed to survive 3.29 times in 7 to break even (the sum of `exp(−Δlq)`). Their asks implied 1.67. Every graded leg hit in 3 of the 7, and only 1 of those 3 is fully graded. Added-leg slots hit 91 of 102 (89.2%, with overlap between pairs).

Seven overlapping pairs on two days. The direction matches section 3.6 (need above ask-implied survival, realized no better than ask-implied) and nothing more can be claimed.

---

## 5. Dabble 16-leg slips

Dabble slips are always 16 legs, so the marginal question is whether the lowest-ranked legs on a slip are the ones that miss. From the December 29 ledger, rows before December 27: 56 slips with 16 graded legs and a model probability on each (24 dates, Oct 21 – Dec 26; NBA 486 legs, NHL 354, NFL 56). Legs are ranked within the slip by model probability.

| Rank within slip | Legs | Model p | Hit | Hit − model | Brier |
|---|---|---|---|---|---|
| 1–4 (strongest) | 224 | 0.717 | 0.616 | −10.1 (5.2) | 0.2415 |
| 5–8 | 224 | 0.677 | 0.603 | −7.4 (4.5) | 0.2449 |
| 9–12 | 224 | 0.644 | 0.576 | −6.8 (5.0) | 0.2411 |
| 13–16 (weakest) | 224 | 0.609 | 0.598 | −1.1 (5.1) | 0.2328 |

- The top four and the bottom four hit at the same rate (61.6% and 59.8%). Rank 1 alone hit 73.2% (n = 56) and rank 16 alone 62.5%.
- The model's spread between its top and bottom picks is 11 points. The realized spread is 2. The model is over-confident on its top picks; its bottom picks are calibrated.
- Split at November 28: bottom four 52.2% early and 65.2% late; top four 63.0% early and 60.6% late. The flat profile is not one period.
- The 28 slips marked as delivered show the same shape: 59.8 / 65.2 / 63.4 / 62.5% by rank group.
- Misses per slip ranged from 2 to 12 with a median of 6. No slip had fewer than two misses.
- By sport: NBA 56.6% against a model 64.9% (−8.3 ± 4.9), NHL 62.4% against 66.4% (−3.9 ± 4.0), NFL 71.4% against 76.1%.

For Dabble the "marginal leg" is not the problem. The 16th leg is as good as the 4th. What limits a slip is the level of the whole card, near 60% per leg. Slips overlap (revisions and variants share legs), so the standard errors are clustered by date and the table is descriptive. 99 ledger rows with quoted commas were dropped by the parser.

---

## 6. Verdict by item

| Item | Evidence | Forward t or error | Decision |
|---|---|---|---|
| Marginal-add label as a leg selector | 4.3, 4.4 | largest tight-quote z 1.7; offsets z −1.7 to +2.4 (worse) | **Reject** |
| Marginal-add cost as a calibration input for 90%+ legs, NO ceilings, tail boosters | 4.1, 4.2 | Brier equal to the ask's to three decimals | **Reject** |
| Cost meter for protected floors under 96¢ | 4.5 | under-predicts by 5–6 points | **Reject**; existing 96¢ rule stands |
| GB-145 full-credit rule above 20x | 3.1, 3.2 | error 0.74 (tickets), 0.71 (pairs) | **Reject** (third time) |
| GB-145 full-credit rule below 20x | 3.2, 3.5 | credit 0.95–0.99; keep 0.94–1.00 | **Keep** |
| CLA-176 and CLA-670 curves, ticket level | 3.1 | error 0.42 and 0.44 | Keep in shadow as forecasts, ±50% |
| CLA-176 and CLA-670 curves as marginal credit | 3.2 | bias −0.38 and −0.37 | **Reject** |
| Within-wave credit 0.60 above 20x | 3.2, 3.3 | error 0.256; range 0.52–0.60 by day | **Shadow** (S942-1) |
| Mid-basis pricing | 3.1 | worse on 4 of 4 days | **Reject** |
| Per-leg charge | 3.5 | coefficient of the wrong sign | **Reject** |
| Same-day anchor (CLA-207) | 3.1 | 0.444 against 0.439 | **Reject** as a general rule |
| Dominated-rung check | 3.4 | 1 fill, 4 pairs | **Shadow** audit rule (S942-2) |
| Dabble: drop or re-rank the lowest-ranked legs | 5 | top-minus-bottom 1.8 points | **Reject** |

Nothing in this pass meets the promotion gate of a forward t-statistic of 3.0 on a pre-registered leg-outcome test. The one cell above 3 (protected floors at 96¢+, +3.3 ± 0.9 on 76 legs from 3 slates) restates a rule already in the standing notes and rests on three days.

---

## 7. Implementable output (shadow only)

### 7.1 Rule S942-1: marginal credit

```
credit_hat(u_T) = 1.00            if u_T < ln(20)
                = 0.60            otherwise          # range 0.52–0.70
need(ask, u_T)  = ask ** credit_hat(u_T)
p_hat           = min(mid, ask - 0.01)               # ask - 0.01 when no bid is stored
add_cost        = 1 - p_hat / need
gain_pct        = ask ** (-credit_hat) - 1
```

Use: print `gain_pct`, `need` and `add_cost` next to each candidate add in the pre-bet review, with the dollar lift at the requested stake. It never blocks, never raises a probability and never changes which legs are eligible.

### 7.2 Rule S942-2: dominated rung

```
for each new quote Q on ticket B in a wave:
    for each ticket A already filled in the same wave:
        if legs(A) is a strict subset of legs(B) and Q.fill_multiple <= A.fill_multiple:
            flag DOMINATED(B, A)      # shadow: log only
```

### 7.3 Nested-pair logger (the evidence feed for S942-1)

After each wave, for every pair of filled tickets with `legs(A) ⊂ legs(B)`:

```
credit_obs = ln(fill_B / fill_A) / (u_B - u_A)       # each ticket's own asks
```

Skip pairs with an in-play leg on either side, a stake under $0.20 (top-ups), or fills more than 15 minutes apart.

### 7.4 Shadow-output schema `cla942.marginal_add.v4`

One row per candidate add:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla942.marginal_add.v4` |
| `ts_utc` | string | Snapshot time of the book read |
| `ticket_tag` | string | Ticket the leg would join |
| `u_ticket` | number | `−Σ ln(ask)` before the add |
| `ticker`, `side` | string | The candidate leg |
| `ask`, `bid`, `mid` | number | From the same snapshot; `bid` may be null |
| `p_hat` | number | `min(mid, ask − 0.01)` |
| `credit_hat` | number | 1.00 or 0.60 |
| `need` | number | `ask ^ credit_hat` |
| `add_cost` | number | `1 − p_hat ÷ need` |
| `gain_pct` | number | Payout lift |
| `gain_dollars` | number | Lift at the requested stake and the forecast fill multiple |
| `label` | string | `ADD`, `REVIEW`, `SKIP` (information only) |
| `class` | string | `PROT_YES`, `NO_CEIL`, `TAIL_NO`, `GAME_YES`, `STD_YES` |
| `prot_sub96` | boolean | `*PROT` YES under 96¢: meter known to under-state cost |
| `dominated_by` | string or null | Tag of a filled subset rung with a higher fill multiple |
| `mode` | string | Always `SHADOW` |

One row per nested pair goes to `cla942.nested_pair.v1`: `sd`, `tag_a`, `tag_b`, `n_a`, `n_b`, `dt_s`, `fill_a`, `fill_b`, `du`, `dlq`, `credit_obs`, `n_added`.

### 7.5 Promotion criteria

For S942-1 (a price fact, so it promotes to the pre-bet display only, with Blaine's sign-off):

1. At least 60 independent nested increments from at least 10 slate days.
2. Leave-one-day-out credit inside 0.50–0.70 on every fold.
3. Error of the constant-credit forecast at or below 0.25 log units, and below the CLA-670 curve's on at least 8 of 10 days.
4. No dependence on the wave's lowest posted multiple at |t| above 2 (not testable yet: 9 ladders).

For any hit-rate claim built on this topic: one pre-registered test on the sealed December 27+ results once Blaine opens them, date-clustered t of 3.0 or more, counted in the ledger. The pre-registered statement is H942-1: among tracked tight legs at 90¢+, `hit − p̂` does not differ between ADD and REVIEW labels. The expected result is the null. A rejection would be the first evidence that the label carries information.

For S942-2: promote to a warning in the pre-bet audit after it flags at least 5 fills on at least 3 days with no false flag from a re-priced leg.

---

## 8. Multiple-testing ledger

Fourteen looks were taken in this pass; all are in `CLA-942_scripts/multiple_testing_ledger.jsonl`. Counts by outcome: 9 null or rejected, 3 price facts sent to shadow (credit 0.60, dominated rung, ticket-level curves retained), 2 descriptive (quote counts, Dabble rank). Two cells in table 4.2 and two SKIP rows in 4.3 sit between 2.3 and 2.7 standard errors, out of 30 cells examined. None is carried forward as a lead.

---

## 9. Limits

- Nested pairs: 27 pairs, 9 ladders, 5 days, about 17 independent increments. Leg-swap transitions: 8, one slate.
- Forward price data is four days. The level of the curve moves by day by up to 0.55 log units.
- Fills are a selected set: tickets the placer chose to accept. Unaccepted quotes are not in the fill rows.
- No outcome after December 26 was read. Outcome tables therefore add one date (Dec 26) to what earlier passes saw.
- The tracker holds no `*PROT` tickers and no NFL, NCAAF or MLB legs at 90¢+ in this window. Protected floors rest on three slates of placed legs.
- The fee formula is the one CLA-884 inferred from fills. It was not checked against Kalshi's terms.
- Protected Picks one-miss payouts and cash-outs are not valued anywhere in this report. Every ticket is treated as paying only when all legs hit.
- `jq` only. The Python prototype is unexecuted.

---

## 10. Files

In `research/claude_architect/reports/CLA-942_scripts/`:

| File | Content |
|---|---|
| `tb942.jsonl` | 175 fills: posted and fill multiples, ask and mid sums, leg count, in-play count |
| `np942.jsonl` | 32 nested pairs (27 distinct) with added-leg odds, bids and pre-holdout outcomes |
| `rq942.jsonl` | 44 RFQ rounds from 18 fills: quote count, best quote, posted multiple, swaps |
| `README.md` | Every program as run, with golden values |
| `multiple_testing_ledger.jsonl` | The 14 looks |
| `cla942_marginal_add_shadow.py` | Prototype of section 7. **Not executed** |
