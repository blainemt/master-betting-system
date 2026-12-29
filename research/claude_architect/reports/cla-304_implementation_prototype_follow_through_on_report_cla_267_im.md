# CLA-304 — Follow-through on CLA-267: the GB-145 "Findings" rule engine, version 4, run on the first forward tickets

Chief Quant and Pre-Live Auditor, 2026-12-27 (2:28–3:00 PM PT). Research and prototype only: no orders, no RFQs, no database opened, no production file edited, nothing committed.

## Summary

1. **What this is.** CLA-267 turned the six GB-145 "Findings" (how Kalshi combo tickets are priced) into a tested rule engine and replayed it on tickets through 4:50 PM PT on Dec 26. Since then 28 tickets were placed that the engine had never seen: 5 late on Dec 26 and 23 on Dec 27. This brief runs the engine on them with every setting frozen, fixes what broke, and adds one rule.
2. **Verdict is unchanged: reject as a hit-rate or calibration feature.** Nothing here changes the chance that a leg hits. The engine is a pricing and audit tool. Nothing is promoted; everything stays shadow.
3. **The price curve held up on Dec 27 and failed late on Dec 26.** Mean absolute error of the frozen curve was 0.301 on the 23 Dec 27 tickets and 0.375 on all 28, against 1.111 for the product of asks. CLA-267 set 0.35 as the pass line and 0.40 as the refit line for a block of 100; 28 tickets is an interim reading between the two.
4. **The curve's errors are not random; they split by ticket family.** The NBA NO-leg wave filled at or below the product of asks (all 4 tickets flagged cheap). The protected-floor waves filled 18–110% dearer than the curve at their top two rungs (5 of 6 flagged dear).
5. **New finding: the top rung bought nothing.** On all three protected-floor waves the 1000X ticket filled at 526x, while the 500X ticket of the same wave had already filled at 526x, 625x and 500x with 5 to 12 fewer legs. $8.23 was staked on those three tickets. At the asks their expected return was $0.15; the same dollars on the 500X rung would have returned $0.99.
6. **New shadow rule, `LADDER_DOMINATED`.** Do not place a rung whose quote is within one price tick of a lower rung of the same wave that is already filled. It fired on 4 of the 28 forward tickets and on 3 of 89 older ladder tickets (Dec 1–26). It was found on the Dec 27 data, so Dec 27 is not a test of it.
7. **Expected return falls steeply up the ladder.** On Dec 27, a dollar staked returned 86¢ in expectation at the asks on the 50X rung and 19¢ on the 1000X rung (46¢ and 5¢ if the leg mid-prices are the true probabilities). All 23 tickets: $68.73 staked, $37.63 expected back at asks, $15.78 at mids.
8. **The trim's price assumption failed its margin on the NBA waves.** CLA-267 ships the trim with an 8% safety margin. On 18 same-wave pairs from Dec 27, the shorter ticket was more than 8% dearer than predicted on 5, all in the two NBA waves. Pricing off the previous rung of the same wave instead ("chord") missed the margin on 1 of 13 rungs, against 4 of 13 for the CLA-267 method on the same rungs. Version 4 uses the chord when a lower rung exists.
9. **CLA-267's open items.** Closed: the named-rung rule, the mid-price fields on real data, the Dec 27 run. Corrected: 18 of 193 logged rung targets are the ticket's own posted multiple, not 4. Still open: a true re-quote of a trimmed ticket, the same-game surcharge detector, and one unexplained leg in the CLA-206 parity check.
10. **What ran.** Python is refused in this session. Every number in this report comes from inline `jq` stages, which are saved beside the report. The Python port (734 lines) and its 46 tests were written and desk-checked against the `jq`, but not executed.

Terms used throughout. **Posted multiple**: 1 ÷ the product of the leg asks. **Gross multiple**: 1 ÷ the price paid. **Rung**: the gross multiple a ticket aims for (50X to 1000X). **Wave**: the ladder of tickets built from one leg pool within minutes. **Residual**: ln(price) minus the curve's prediction; positive means dearer than the curve. **Elasticity**: between two rungs of one wave, the share of the extra posted multiple that shows up as extra gross multiple (1 = paid in full, 0 = paid nothing).

---

## 1. Scope, data, method, limits

**Scope.** Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); the engine flags anything else. Protected Picks stays on and `*PROT` stays mandatory on every YES player prop; the engine counts breaches and never swaps a leg. Dabble slips stay at exactly 16 legs. Stakes are in dollars.

**Data.** JSON and JSONL files only.

| Panel | Rows | Dates | Source |
|---|---|---|---|
| Frozen pricing panel (curve fit) | 344 core-sport tickets, 21 days | Oct 21 – Dec 26, 4:50 PM PT | `CLA-079_scripts/obs.jsonl` |
| **Forward tickets** | **28 tickets, 1,811 ticket-legs, 519 unique leg-sides, $93.69 staked** | Dec 26 8:08 PM – Dec 27 1:45 PM PT | `data/real_bets/2026-12-26_D26LATE*.json`, `2026-12-27_*.json` (pre-bet fields only) |
| Dec 26 daytime ladders | 29 further receipts, used for same-wave and nested pairs | Dec 26 | same folder |
| Older targeted fills (ladder replay) | 193 fills with a logged rung, 15 days | Dec 1 – Dec 26 | `CLA-079_scripts/obs.jsonl` |
| Graded legs with a bid | 619 ticket-legs, 178 unique legs, 22 tickets | Dec 26 only | receipts joined to `CLA-206_scripts/tl2.jsonl` |
| CLA-267 shadow rows | 151 | Dec 3 – Dec 26 | `CLA-267_scripts/shadow_replay.jsonl` |

The forward tickets: 5 `D26LATE_*` (late slate, 4 games), and five Dec 27 waves — `D27_PROT_A`, `D27_PROT_B`, `D27_PROT_C90` (rungs 50X to 1000X, protected YES floors plus spreads) and `D27_NBA_NO90`, `D27_NBA_YES90` (rungs 100X to 1000X). Unique legs by sport: NBA 425, NFL 67, NHL 27.

**Method.** Everything is frozen before the forward tickets. The curve slopes are the fit on the 344-ticket panel (0.1491, 0.2844, 0.4073; this reproduces CLA-267's 0.149, 0.284, 0.407). Knots, the 8% margin, the 98.5¢ and 95¢ lines and the ±0.30 residual flags are CLA-267's. Every input is known before placement: leg bids and asks, the ticket's own fill price, the rung label, and the prices of rungs of the same wave already filled.

**Holdout.** No result of any game on or after Dec 27 was read. The receipts carry no outcome fields; the extract takes a fixed list of pre-bet fields. The fills ledger `data/real_kalshi_combos.jsonl` was row-counted and its last row's key names were listed; no value was read. Forward shadow rows carry `sealed_outcomes: true` and null outcomes. Hit rate, calibration and Brier score are therefore reported only for Dec 26 and earlier (§3.8).

**Limits.**

1. Python is refused here. The executed prototype is the set of `jq` stages. The Python port is unexecuted.
2. One forward day. The three protected-floor waves were placed within 15 minutes of each other from overlapping pools, so they are closer to one observation than three.
3. No re-quote of a trimmed ticket exists. Same-wave rung pairs and nested pairs are stand-ins: different tickets placed seconds to minutes apart. Adjacent rungs share 24% to 98% of the lower rung's legs.
4. Expected-return figures treat legs as independent and take the ask or the mid as the true probability. Same-game legs are positively related, so true win chances are higher. Use the ranking across rungs, not the levels.
5. The ladder rule was written after seeing Dec 27. Its only out-of-sample look is the Dec 1–26 replay, where it fired three times.
6. The receipts log one quote per ticket, so the quote-count and quote-dispersion rules (R5′) could not be scored.
7. MLB and NCAAF: no forward leg. NCAAB: none (excluded from live tickets).

---

## 2. What was built

All files are in `research/claude_architect/reports/CLA-304_scripts/`.

| Stage | Program | Input → output | Ran? |
|---|---|---|---|
| S0 curve fit | `s0_curve_fit.jq` | `obs.jsonl` → slopes | Yes |
| S1 receipt adapter | `s1_receipt_extract.jq` | receipts → `rc.jsonl` (57 placed tickets, pre-bet fields) | Yes |
| S2 forward shadow rows | `s2_forward_shadow.jq` | `rc.jsonl` → `fwd_shadow.jsonl` (28 rows, schema v4) | Yes |
| S3 nested pairs | `s3_nested_pairs.jq` | `rc.jsonl` → `nested_fwd.jsonl` (8 pairs) | Yes |
| S4 same-wave tests | `s4_waves.jq`, `s4b_wave_aggregate.jq` | `rc.jsonl` → `waves.jsonl` (10 waves) | Yes |
| S5 graded mid check | `s5_graded_mid.jq` | `tl2.jsonl` + `rc.jsonl` → table | Yes |
| S6 forward aggregates | `s6_forward_aggregate.jq`, `s6b_forward_block.jq` | `fwd_shadow.jsonl` → tables | Yes |
| S7 ladder replay | `s7_ladder_replay.jq` | `obs.jsonl` → table | Yes |
| S8 chord trim | `s8_chord_trim.jq` | `rc.jsonl` → `chord_trim.jsonl` | Yes |
| S5b graded mid check, widths in cents | `s5b_graded_mid_cents.jq` | same as S5 → table in §3.8 | Yes |
| Python port | `cla304_findings_followthrough.py` (734 lines), `test_cla304_findings_followthrough.py` (480 lines, 46 tests) | same inputs | **No** (interpreter refused) |

**Defects found by a desk check of the stages and fixed before the final run.** (1) "Earlier rung" was a raw timestamp comparison; three late Dec 26 tickets were stamped 5 ms apart, so two of them carried a previous rung that was not known when they were quoted. It now means an earlier whole second. The re-run changed the `ladder` block on those two rows and no flag. (2) A receipt with no slate date was left unsealed; it is now sealed. No such row exists. (3) The older-ladder replay identified tickets by tag, and two Dec 21 tickets share a tag; it now uses the market ticker (89 tickets with an earlier rung instead of 88, nothing else moved). (4) The first S5 split tight and wide quotes with a floating-point test; S5b uses whole cents and is the version quoted. Known and left: four late Dec 26 receipts store the fill multiple to two decimals, so their prices are off the tick grid by under 0.1%.

Changes from CLA-267's version 3:

| Change | Why |
|---|---|
| Receipt adapter with a pre-bet field whitelist and a sealed-date guard (`HOLDOUT_FROM = 2026-12-27`) | Version 3 could only read the graded ticket-leg table |
| `rung_named`, `rung_self`, flag `RUNG_NOT_NAMED` | CLA-267 §8: a logged target equal to the ticket's own posted multiple is not a rung |
| Leg class is side-aware: NO on a `*PROT` series is `prot_no`, with flag `PLAYER_NO_LEG` | Version 3 labelled every leg on a protected series `prot_yes`. No such leg existed before Dec 27 (all 2,652 protected-series rows through Dec 26 are YES); Dec 27 has 180 |
| Quote width in whole cents (`width_c`) | `0.87 − 0.82` and `0.92 − 0.87` fall on opposite sides of 0.05 in floating point; 11 of 519 legs sat on that edge |
| Bid, mid, `kappa_mid`, `p_hit_shadow` filled from real quotes | Null in every version 3 replay row |
| `return_per_dollar_at_ask`, `return_per_dollar_at_mid`, `fair_multiple_at_mid` | Combo multiplier efficiency per ticket |
| `ladder` block: previous rung, elasticity, `dominated_by`; flags `LADDER_DOMINATED`, `LADDER_FLAT` | §3.3 |
| Chord trim: price a shorter ticket off the previous rung of its own wave | §3.5–3.6 |

---

## 3. Results

### 3.1 Curve health on the forward tickets

Error is the residual: ln(fill price) minus the frozen curve. "Ask product" is the error of assuming the ticket fills at the product of its leg asks.

| Block | Tickets | Curve MAE | Ask-product MAE | Curve bias | Dear (> +0.30) | Cheap (< −0.30) |
|---|---|---|---|---|---|---|
| All forward | 28 | **0.375** | 1.111 | +0.133 | 9 | 4 |
| Dec 27 | 23 | **0.301** | 1.167 | +0.015 | 5 | 4 |
| — protected-floor waves A, B, C90 | 15 | 0.248 | 1.487 | +0.223 | 5 | 0 |
| — NBA NO90 wave | 4 | 0.643 | **0.145** | −0.643 | 0 | 4 |
| — NBA YES90 wave | 4 | 0.159 | 0.989 | −0.107 | 0 | 0 |
| Late Dec 26 (`D26LATE`) | 5 | 0.715 | 0.855 | +0.677 | 4 | 0 |
| CLA-267 walk-forward, Dec 2–26 | 219 | 0.306 | 0.631 | | 32 | 52 |

Residual by rung inside each Dec 27 wave (posted multiple → gross multiple, residual):

| Wave | 50X | 100X | 250X | 500X | 1000X |
|---|---|---|---|---|---|
| PROT A | 70 → 59x, −0.01 | 144 → 108x, 0.00 | 557 → 256x, +0.10 | 5,007 → 526x, **+0.42** | 38,301 → 526x, **+0.74** |
| PROT B | 68 → 63x, −0.09 | 158 → 125x, −0.07 | 537 → 263x, +0.06 | 3,001 → 625x, +0.17 | 33,979 → 526x, **+0.72** |
| PROT C90 | 68 → 56x, +0.02 | 154 → 110x, +0.03 | 651 → 286x, +0.08 | 7,385 → 500x, **+0.53** | 21,195 → 526x, **+0.65** |
| NBA YES90 | | 177 → 143x, −0.11 | 886 → 333x, +0.10 | 1,787 → 625x, −0.13 | 6,167 → 1,111x, −0.29 |
| NBA NO90 | | 119 → 128x, **−0.34** | 295 → 313x, **−0.46** | 538 → 588x, **−0.75** | 2,853 → 2,000x, **−1.03** |

- Up to the 250X rung the curve is within 0.11 on all 11 protected-floor and NBA YES tickets.
- At the top two rungs of the protected-floor waves it is too generous by a factor of 1.2 to 2.1. It predicted 1,008x to 1,107x for the three 1000X tickets; each filled at 526x.
- The NBA NO wave filled at the product of asks or better on three of four tickets (gross above posted). For that wave the plain ask product beat the curve.
- Four of the five late Dec 26 tickets were a ladder of 15 to 25 legs on 4 games, with up to 17 legs in one game. None of the four could reach its rung at any price (posted 17x to 303x against rungs of 100 to 1000), and all four filled 66% to 240% dearer than the curve. The curve was fitted mostly on multi-game tickets and does not describe these.
- CLA-079 tested a side-composition term and it did not survive walk-forward. One wave of four NO tickets does not overturn that, but it is the first forward evidence pointing the other way. A pre-registered test is in §8.

### 3.2 Rung attainment and the named-rung rule

| | Tickets | Unreachable (posted < rung) | Short (< 95% of rung) | Within 5% | Over by 5%+ |
|---|---|---|---|---|---|
| Forward, all | 28 | 4 | 3 | 2 | 19 |
| Forward, Dec 27 | 23 | 0 | 3 | 2 | 18 |
| CLA-267 replay as published | 151 | 34 | 41 | 16 | 60 |
| CLA-267 replay, own-posted targets removed | 139 | 29 | 38 | 12 | 60 |

- All 28 forward targets are named rungs (50, 100, 250, 500, 1000). The three short tickets are the three protected-floor 1000X tickets.
- In the older log, 18 of 193 targeted fills have a "target" equal to the ticket's own posted multiple to within 0.2% (all tagged Dec 25–26: `D25W4_*`, `D25W5_90PLUS`, `BOWL20_*`, `D26_COS089_*`, `D26W2B_*`, `D26W3_*_MAX`, `D26W4_MAX99X`). CLA-267 reported four. Twelve of the 18 are in its 151-row replay; none was trimmed, so its trim numbers stand, but its attainment table counted seven of them (3 short, 4 within 5%).
- Three older targets are stored as text (`"50x"`, `"100x"`, `"250x"`, Dec 1). The adapter strips the suffix before comparing.
- Version 4 treats a target as a rung only if it is in the wave's requested ladder and is not the ticket's own posted multiple.

**What the frozen curve says each rung needs.** Posted multiple required for the curve to predict a fill at the rung, against the placer's posted targets (`research/live_snipe/fast_parlay_placer.py:57–60`, read at 2:35 PM PT; nothing was edited):

| Rung | Posted multiple the curve needs | Placer's posted target | Curve's predicted fill at that target |
|---|---|---|---|
| 50X | 59x | (not in the default ladder) | |
| 100X | 133x | 220x | 154x (54% over) |
| 250X | 444x | 650x | 310x (24% over) |
| 500X | 1,508x | 1,600x | 517x (3% over) |
| 1000X | 20,183x | top rung takes every eligible leg | |

The 100X and 250X targets overshoot by construction, which is why 19 of 24 reachable forward tickets came in over their rung. The 1000X rung needs about 20,000x posted on the curve, and on Dec 27 even 21,000x to 38,000x did not deliver it.

### 3.3 The top rung bought nothing (new)

Elasticity between consecutive rungs of the same wave, Dec 27:

| Step | PROT A | PROT B | PROT C90 | NBA YES90 | NBA NO90 | Mean |
|---|---|---|---|---|---|---|
| 50X → 100X | 0.84 | 0.83 | 0.84 | | | 0.83 |
| 100X → 250X | 0.64 | 0.61 | 0.66 | 0.53 | 0.98 | 0.68 |
| 250X → 500X | 0.33 | 0.50 | **0.23** | 0.90 | 1.06 | 0.60 |
| 500X → 1000X | **0.00** | **−0.07** | **0.05** | 0.46 | 0.73 | 0.24 |

The three protected-floor 1000X tickets against the 500X ticket of the same wave, placed about 10 minutes earlier:

| Wave | 500X: legs, posted, gross | 1000X: legs, posted, gross | Win chance at asks, 1000X vs 500X | Stake on 1000X | Expected return at asks: 1000X / same stake on 500X |
|---|---|---|---|---|---|
| PROT A | 68, 5,007x, 526x | 73, 38,301x, 526x | 7.6 times lower | $2.42 | $0.03 / $0.25 |
| PROT B | 76, 3,001x, 625x | 88, 33,979x, 526x | 11.3 times lower | $2.42 | $0.04 / $0.50 |
| PROT C90 | 116, 7,385x, 500x | 124, 21,195x, 526x | 2.9 times lower | $3.39 | $0.08 / $0.23 |
| Total | | | | **$8.23** | **$0.15 / $0.99** |

At mid-prices the same comparison is $0.03 against $0.23. The 1000X tickets pay $1,274, $1,274 and $1,783 if every leg hits; the 500X tickets pay the same or more per dollar on A and B.

**Rule R6, `LADDER_DOMINATED`.** A ticket is dominated when an earlier ticket of the same wave has a posted multiple at least 5% lower and the new quote is no better than that ticket's fill price less one tick. `LADDER_FLAT` marks elasticity under 0.25 from the previous rung without dominance.

| Sample | Tickets with an earlier rung in the wave | Dominated | Stake on dominated | Flat |
|---|---|---|---|---|
| Forward, 28 tickets | 19 | 4 (`D27_PROT_A/B/C90_1000X`, `D26LATE_PROT_100X`) | $13.22 | 1 (`D27_PROT_C90_500X`, 0.23) |
| Dec 1–26, 193 targeted fills | 89 | 3 (`K30` Dec 11, `D21_P87_1000B` Dec 21, `D22_TODAY_1000` Dec 22) | $3.29 | 6 |

- Older dominated tickets: expected wins at asks 0.035 against 0.064 for the rungs that dominated them; expected return at asks $0.90 against $1.87. None of the six tickets involved won.
- Before Dec 27 the top of the ladder was not flat: elasticity above 3,000x posted averaged 0.62 (median 0.54, 12 pairs), 0.68 from 300x to 3,000x (40 pairs) and 1.09 below 300x (26 pairs). The Dec 27 protected-floor result is new, on one day.
- Together, 7 dominated tickets carried $16.52 of the $442.90 staked on these 221 fills (3.7%).
- The rule is arithmetic: the same or lower payout for strictly lower win chance at the asks. It makes no claim about any leg.

### 3.4 Expected return per dollar by rung, Dec 27

Return per $1 staked = win chance × gross multiple, with the win chance taken as the product of asks or of mids. Independent legs assumed.

| Rung | Tickets | Median posted | Mean gross | Return per $1 at asks | Return per $1 at mids | Stake | Expected back at asks / mids |
|---|---|---|---|---|---|---|---|
| 50X | 3 | 68x | 59x | $0.86 | $0.46 | $8.47 | $7.21 / $3.87 |
| 100X | 5 | 154x | 123x | $0.83 | $0.38 | $15.42 | $12.88 / $5.81 |
| 250X | 5 | 557x | 290x | $0.56 | $0.22 | $15.24 | $8.78 / $3.45 |
| 500X | 5 | 3,001x | 573x | $0.37 | $0.12 | $14.88 | $5.81 / $1.86 |
| 1000X | 5 | 21,195x | 938x | $0.19 | $0.05 | $14.72 | $2.95 / $0.80 |
| All | 23 | | | $0.55 | $0.23 | $68.73 | $37.63 / $15.78 |

Rung rows are plain means over tickets; the "All" row is dollar-weighted.

By family (return per $1 at asks / at mids): NBA NO90 $0.98 / $0.44; PROT B $0.48 / $0.23; PROT A $0.43 / $0.20; NBA YES90 $0.43 / $0.11; PROT C90 $0.41 / $0.17.

- Expected tickets won across the 23: 0.091 at asks, 0.044 at mids.
- The mid is the better anchor for a leg (CLA-103, CLA-274), and protected YES floors under 95¢ have run 6 to 7 points under their ask (CLA-267 §4.3–4.4), so the ask column is optimistic for these tickets. Positive same-game dependence pushes the other way. Neither is measured here.
- The step from 500X to 1000X halves the return per dollar at asks and more than halves it at mids. This is the forward version of the "full credit only below 20x" result of CLA-176.

### 3.5 Does a shorter ticket price where the trim says?

The trim predicts the price of a shorter ticket from the curve plus the full ticket's own residual, then demands the rung plus 8%. A prediction error below −0.077 (the shorter ticket more than 8% dearer than predicted) means the margin was not enough. Error = ln(predicted) − ln(actual).

**Same-wave adjacent rungs** (the lower rung's price predicted from the rung above it):

| Sample | Pairs | Curve + residual: MAE / bias | Curve only: MAE / bias | Margin breached (curve + residual) |
|---|---|---|---|---|
| Dec 27, all waves | 18 | 0.194 / +0.074 | 0.194 / +0.025 | **5** |
| — protected-floor waves | 12 | 0.184 / +0.184 | 0.134 / −0.103 | 0 |
| — NBA NO90 | 3 | 0.228 / −0.228 | 0.516 / +0.516 | 3 |
| — NBA YES90 | 3 | 0.204 / −0.061 | 0.114 / +0.044 | 2 |
| — pairs sharing 90%+ of legs | 9 | 0.164 / +0.076 | 0.121 / −0.051 | 2 |
| Dec 26 daytime waves (walk-forward slopes) | 10 | 0.123 / −0.052 | 0.231 / +0.226 | 5 |
| Late Dec 26 | 3 | 0.248 / +0.242 | 0.749 / −0.749 | 0 |

**Strictly nested pairs not in CLA-267** (7 on Dec 26, 1 on Dec 27; 8 to 52 legs removed):

| Method | MAE | Note |
|---|---|---|
| Curve + residual | 0.109 | bias −0.064; margin breached on 3 of 8 |
| Curve only | 0.188 | |
| Full credit | 0.749 | every pair above 300x overstated by 40% to 350% |

Mean elasticity on the eight pairs was 0.61 (0.30 to 0.99), in line with CLA-267's 0.75 and 0.77.

**Chord predictor.** For a rung with a filled neighbour on each side, predict its price on the straight line between the neighbours in (ln posted, ln price). This is what a trim does when it shortens a ticket toward the rung below it.

| Sample | Interior rungs | Chord: MAE / bias | Curve + residual MAE | Curve only MAE | Margin breached: chord / curve + residual / curve only |
|---|---|---|---|---|---|
| Dec 27 | 13 | 0.202 / +0.170 | 0.241 | 0.224 | **1** / 4 / 6 |
| Dec 26 daytime | 6 | 0.118 / +0.069 | 0.166 | 0.237 | 1 / 4 / 0 |

- The chord errs on the safe side: on 11 of 13 Dec 27 rungs and 5 of 6 Dec 26 rungs the real ticket was cheaper than predicted, because price flattens as posted multiple grows.
- The CLA-267 predictor is safe on the protected-floor waves and unsafe on the NBA waves, where residuals fall as tickets grow. A 34% margin would have been needed on the NBA NO wave.
- CLA-267's promotion test is 36 of 40 real re-quotes reaching the rung, and its kill line is fewer than 28 of 40 (70%). On these stand-ins the curve + residual method scores 13 of 18 (72%) and the chord 12 of 13 (92%). These are not re-quotes, so neither result promotes or kills anything. They do decide the shadow default.

**Decision.** Version 4 uses the chord with the 8% margin when an earlier, lower rung of the same wave is filled, and never extrapolates below that rung. The first ticket of a wave keeps curve + residual with the 8% margin. Both are logged: the curve result in each row's `trim` block, the chord result in `chord_trim.jsonl`, keyed by ticket.

### 3.6 The trim on the forward tickets

| Method | Tickets trimmed | Legs dropped | Payout if all hit, before → after | Median win-chance gain |
|---|---|---|---|---|
| Curve + residual, margin 0 | 19 | 142 | | |
| Curve + residual, margin 8% (CLA-267 default) | 13 | 70 | $17,141 → $13,153 | 1.18x |
| Chord, margin 8% (needs an earlier rung) | 7 | 45 | | 1.14x |
| Version 4 default (chord, else curve + residual) | 12 | 65 | | |

- The 70 legs the CLA-267 trim would drop: mean ask 96.0¢, mean mid 94.0¢. 50 are protected YES floors (mean ask 97.1¢), 13 NO legs on protected series, 5 spreads, 1 game total, 1 team total. Three sit at 98.5¢ or above and get `SURPLUS_ASK_985`.
- Chord trims: `D27_NBA_YES90_250X` 15 legs, `D27_NBA_NO90_1000X` 12, `D27_NBA_YES90_500X` 7, `D27_PROT_B_500X` 5, `D27_PROT_B_100X` 3, `D27_PROT_C90_250X` 2, `D27_NBA_NO90_250X` 1.
- The trim does nothing for a ticket that is short of its rung, which is where Dec 27 lost the most efficiency. R6 covers that case.
- Outcomes are sealed, so no hit rate is given for these legs. CLA-267's replay had trimmed legs at 90.2% against a 91.5¢ ask (224 legs).

### 3.7 Forward legs: quotes, mid fields and standing-rule counts (outcomes sealed)

519 unique leg-sides on the 28 tickets; every one has a two-sided quote.

| Class | Unique legs | Mean ask | Mean mid |
|---|---|---|---|
| Protected YES floor (`prot_yes`) | 290 | 90.5¢ | 87.9¢ |
| — under 95¢ | 235 | 89.2¢ | 86.4¢ |
| — 95¢ and above | 55 | 96.5¢ | 94.3¢ |
| NO on a protected series (`prot_no`) | 84 | 91.6¢ | 90.1¢ |
| Spread | 70 | 88.0¢ | 87.4¢ |
| Game total | 39 | 89.5¢ | 88.4¢ |
| Team total | 31 | 90.1¢ | 88.2¢ |
| Moneyline | 5 | 83.6¢ | 83.1¢ |

- Median quote width 3¢; 78 legs (15%) are 5¢ wide or more and get `WIDE_QUOTE`. `kappa_mid` is defined on the other 441, median 0.872. Mean ask minus mid is 2.0¢.
- Flag counts over ticket-legs: `PROT_YES_BELOW_95` 936 of 1,185 protected YES ticket-legs (79%); on Dec 27 alone 872 of 1,113. `PLAYER_NO_LEG` 180, all on the `D27_NBA_NO90` wave; the receipts type them `owner_requested_high_ceiling_no`. `PROT_MISSING` 0. `CORE_ASK_985` 6, `SURPLUS_ASK_985` 3. `NON_CORE_SPORT` 0.
- The receipts record a pre-bet audit verdict of `BLOCK` on all 28 placed tickets. CLA-297 found the same on earlier slates. A verdict that never varies carries no information for the placer or the post-mortem.
- Protected YES floors under 95¢ are the one class CLA-267 found well below its ask (80.7% against 87.6¢ on targeted fills; 85.7% against 92.0¢ at 90–95¢). Four in five protected ticket-legs on Dec 27 are in that band. This is an exposure count, not a result.

### 3.8 Hit rate, calibration and Brier score for the mid fields (Dec 26, graded)

CLA-267 could not score `p_hit_shadow` because its leg table had no bids. Dec 26 daytime receipts carry bids and their legs are graded. Forecasts are the ask and `p_hit_shadow` = min(ask, mid); no parameter is fitted, so there is no training window.

| Group (unique legs) | Legs | Mean ask | Mean mid | Hit | Misses | Brier, ask | Brier, mid |
|---|---|---|---|---|---|---|---|
| All | 178 | 84.7¢ | 83.6¢ | 84.8% | 27 | 0.1204 | 0.1202 |
| Quote under 5¢ wide | 166 | 84.7¢ | 83.9¢ | 84.9% | 25 | 0.1212 | 0.1216 |
| Quote 5¢ or wider | 12 | 85.2¢ | 80.5¢ | 83.3% | 2 | 0.1094 | 0.1003 |
| Ask 90¢ and above | 59 | 91.9¢ | 90.9¢ | 96.6% | 2 | 0.0357 | 0.0370 |
| Protected YES | 21 | 83.7¢ | 82.2¢ | 85.7% | 3 | 0.1170 | 0.1178 |
| Other classes | 157 | 84.8¢ | 83.8¢ | 84.7% | 24 | 0.1208 | 0.1205 |

Over all 619 graded ticket-leg rows (22 tickets): ask 86.3¢, mid 85.4¢, hit 84.0%, Brier 0.1262 and 0.1260.

- One day and 178 legs. Ask and mid cannot be told apart (Brier gap 0.0002). The fields are wired and behave; this adds nothing to the mid-versus-ask evidence in CLA-103 and CLA-274.
- 82 ticket-leg rows with bids were ungraded in the leg table (`D26LATE_BIG_PROT_5`, `D26_80_250X`, `D26_COS089_10`) and are excluded.

---

## 4. Feature definitions and thresholds (version 4 additions)

CLA-267 §5 still applies. Added or changed:

| Feature | Definition |
|---|---|
| `curve_b`, `curve_src` | Frozen slopes (0.14911780613018039, 0.28440204825143955, 0.40730584549206184), source `frozen<=2026-12-26T18:52` |
| `rung_named` | Target, after stripping a trailing `x`, is in the wave's requested ladder (default 50, 100, 250, 500, 1000) |
| `rung_self` | `abs(target ÷ posted_multiple − 1) < 0.002` |
| `cls` | As version 3, plus `prot_no` for a NO leg on a `*PROT` series |
| `width_c` | `round((ask − bid) × 100)`, whole cents |
| `kappa_mid` | `ln(ask) ÷ ln(mid)` when `width_c < 5` and `bid ≤ ask < 1`, else null |
| `p_hit_shadow` | `min(ask, mid)` when a bid is known. A price anchor, never above the ask |
| `mid_product`, `fair_multiple_at_mid` | Product of `p_hit_shadow` over legs (ask where no bid), and its reciprocal |
| `return_per_dollar_at_ask` | `ask_product ÷ price` |
| `return_per_dollar_at_mid` | `mid_product ÷ price` |
| `wave` | Ticket tag with the trailing rung label removed, plus date and hour. The replay on older tags uses tag family, same date, and at most 60 minutes apart; the two agree on every forward ticket |
| "Earlier" | Stamped in an earlier whole second. Tickets stamped inside the same second are treated as simultaneous |
| `ladder.prev_rung` | Earlier ticket of the wave with the largest posted multiple below this one |
| `ladder.elasticity` | `ln(P_prev ÷ P) ÷ (u − u_prev)`, where `u = ln(posted multiple)`; null if `u − u_prev ≤ 0.01` |
| `ladder.dominated_by` | Earlier ticket of the wave with `u_s + 0.05 < u` and `P ≥ P_s − tick(P_s)`; the one with the lowest `u_s` |
| `ladder.win_chance_ratio` | `exp(u − u_s)` for the dominating ticket |
| `sealed_outcomes` | True when `slate_date ≥ 2026-12-27`; outcome fields stay null and the adapter refuses to copy them |

| Rule | Threshold | Action in shadow |
|---|---|---|
| R6 ladder dominance | `dominated_by` not null | `LADDER_DOMINATED`: do not place; the lower rung pays the same with fewer legs |
| R6 flat step | `elasticity < 0.25`, not dominated | `LADDER_FLAT`: warning |
| R1″ trim | `over_ratio ≥ 1.05`. With an earlier lower rung: drop highest ask first while `1 ÷ grid(chord(u)) ≥ rung × 1.08` and `u ≥ u_prev`. Otherwise CLA-267's curve + residual with the same margin | `TRIM_AVAILABLE`, surplus list, `p_hat_after`, `predictor` |
| Rung label | `rung_named` false or `rung_self` true | `RUNG_NOT_NAMED`: skip rung rules for this ticket |
| Standing rules | NO leg on a player series | `PLAYER_NO_LEG` (count) |
| Standing rules | `width_c ≥ 5` | `WIDE_QUOTE` (count; `kappa_mid` null) |
| Unchanged from CLA-267 | 98.5¢ gate, `PROT_MISSING`, `PROT_YES_BELOW_95`, `NCAAB_KALSHI_POOL_EXCLUDED`, `NON_CORE_SPORT`, `PROTECTED_PICKS_OFF`, `QUOTE_DEAR`/`QUOTE_CHEAP` at ±0.30, `SHORT_OF_RUNG`, `RUNG_UNREACHABLE`, Dabble 16-leg check | |

Forward firing rates on the 28 tickets: `TRIM_AVAILABLE` 13 (curve method), `QUOTE_DEAR` 9, `QUOTE_CHEAP` 4, `RUNG_UNREACHABLE` 4, `LADDER_DOMINATED` 4, `SHORT_OF_RUNG` 3, `LADDER_FLAT` 1, `RUNG_NOT_NAMED` 0.

When a ticket is short of its rung, the builder adds a leg from a different player or game. It never moves to a tighter rung on a player whose safer rung is at its exposure cap. When a ticket is dominated, the answer is the lower rung, not more legs.

---

## 5. Core logic

```python
def ladder_check(ticket, earlier):          # earlier: tickets of the same wave already filled
    lower = [t for t in earlier if t["u"] < ticket["u"]]
    prev = max(lower, key=lambda t: t["u"], default=None)
    el = None
    if prev and ticket["u"] - prev["u"] > 0.01:
        el = log(prev["price"] / ticket["price"]) / (ticket["u"] - prev["u"])
    dom = [t for t in earlier
           if t["u"] + 0.05 < ticket["u"] and ticket["price"] >= t["price"] - tick(t["price"]) - 1e-7]
    dom = min(dom, key=lambda t: t["u"], default=None)
    flag = "LADDER_DOMINATED" if dom else ("LADDER_FLAT" if el is not None and el < 0.25 else None)
    return {"prev_rung": prev and prev["ticket_id"], "elasticity": el,
            "dominated_by": dom and dom["ticket_id"],
            "win_chance_ratio": dom and exp(ticket["u"] - dom["u"])}, flag


def chord_trim(legs, price, rung, prev, margin=0.08, min_over=1.05):
    u = -sum(log(l["ask"]) for l in legs)
    if prev is None or u - prev["u"] <= 0.01:
        return None                          # caller falls back to curve + residual
    slope = (log(price) - log(prev["price"])) / (u - prev["u"])
    uk, drop, stopped = u, [], (1 / price) / rung < min_over
    for leg in sorted(legs, key=lambda l: (-l["ask"], l["ticker"])):      # highest ask first
        u2 = uk + log(leg["ask"])
        p2 = grid(exp(log(prev["price"]) + (u2 - prev["u"]) * slope))
        if not stopped and u2 >= prev["u"] and 1 / p2 >= rung * (1 + margin):
            drop.append(leg); uk = u2
        else:
            stopped = True
    return {"surplus": drop, "win_chance_gain": exp(u - uk), "predictor": "chord"}
```

`tick(p)` is $0.0001 below $0.00995 and $0.001 above; `grid(p)` rounds a buyer price up to that tick (CLA-267 finding 5).

---

## 6. Shadow-output schema `cla304_findings_shadow.v4`

One JSON line per quoted ticket. It extends `cla267_findings_shadow.v3`. Two things differ from v3 besides the additions: `max_leg_width` (dollars) is replaced by `max_leg_width_c` (whole cents), and the flag `YES_PROP_NO_PROT_SERIES` is folded into `PROT_MISSING`, because `*PROT` is mandatory on every YES player prop whatever the sport. `quotes` and `n_quotes_received` are null on these rows because a receipt logs one quote. New fields are marked.

```json
{
  "schema": "cla304_findings_shadow.v4", "feed": "GB145-FINDINGS", "shadow_only": true,
  "ticket_id": "D27_PROT_A_1000X", "market_ticker": "KXMVECROSSCATEGORY-S2026…",
  "as_of": "2026-12-27T12:35:12.405639-08:00",
  "slate_date": "2026-12-27", "sealed_outcomes": true,                      // new
  "wave": "D27_PROT_A|2026-12-27T12",                                       // new
  "n_legs": 73, "n_games": 18, "max_per_game": 8,
  "ask_product": 0.0000261, "posted_multiple": 38301.2202, "price": 0.0019, "gross_multiple": 526.3158,
  "stake_usd": 2.42, "payout_usd": 1273.68,
  "rung": 1000, "rung_named": true, "rung_self": false,                     // new
  "rung_valid": true, "over_ratio": 0.5263,
  "curve_b": [0.1491, 0.2844, 0.4073], "curve_src": "frozen<=2026-12-26T18:52", "resid": 0.7438,
  "y_ask_product": 4.2873,
  "mid_product": 0.00000857, "fair_multiple_at_mid": 116671.0569,           // new
  "return_per_dollar_at_ask": 0.0137, "return_per_dollar_at_mid": 0.0045,   // new
  "n_two_sided": 73, "max_leg_width_c": 5, "n_kappa": 69,                   // new
  "trim": {"margin": 0.08, "n_surplus": 0, "surplus_tickers": [], "p_hat_after": 0.0019,
           "win_chance_gain": 1, "payout_after_usd": 1273.68,
           "requote_price": null, "requote_reached_rung": null},
  "trim_margin0": {"n_surplus": 0, "p_hat_after": 0.0019, "win_chance_gain": 1},
  "ladder": {"prev_rung": "D27_PROT_A_500X", "elasticity": 0,               // new
             "dominated_by": "D27_PROT_A_500X", "lower_rung_price": 0.0019, "win_chance_ratio": 7.6498},
  "protected_picks": true, "prebet_audit_verdict": "BLOCK", "pregame_all": true,
  "quotes": null, "n_quotes_received": null,
  "surcharge_test": {"leg": null, "y_base": [], "y_with": [], "result": null},
  "leg_flag_counts": {"PROT_YES_BELOW_95": 57, "WIDE_QUOTE": 4},
  "cls_counts": {"prot_yes": 57, "spread": 16},
  "ticket_flags": ["QUOTE_DEAR", "SHORT_OF_RUNG", "LADDER_DOMINATED"],
  "legs": [{
    "ticker": "KXNFLRECYDSPROT-26DEC27TENLV-LVTTUCKER1-10", "side": "yes", "sport": "nfl", "cls": "prot_yes",
    "is_prot": true, "player": "Tre Tucker", "game": "26DEC27TENLV",
    "ask": 0.87, "bid": 0.83, "mid": 0.85, "width_c": 4, "band": "85-90",
    "kappa_mid": 0.8569, "p_hit_shadow": 0.85,
    "role": "core", "flags": ["PROT_YES_BELOW_95"], "kalshi_action": "KEEP",
    "dabble_action": "USE_P_HIT_ONLY", "outcome": null
  }],
  "placed": true, "result": null, "revenue_usd": null, "graded_at_pt": null
}
```

This is the real row for `D27_PROT_A_1000X` with one of its 73 legs shown (`ask_product` and `mid_product` shortened; `kappa_mid` is ln 0.87 ÷ ln 0.85). All 28 real rows are in `fwd_shadow.jsonl`. `outcome`, `result`, `revenue_usd`, `graded_at_pt`, `requote_price` and `requote_reached_rung` are filled later and nothing else is rewritten.

**Who reads what.**

| Consumer | Reads | Where it would attach (read-only reference; nothing was edited) |
|---|---|---|
| Kalshi parlay builder and placer | `ladder.dominated_by`, `ladder.elasticity`, `rung_named`, `over_ratio`, `trim.*`, `return_per_dollar_at_mid`, `ticket_flags`, per-leg `kalshi_action` | The ladder check needs the fills of earlier rungs of the wave, so it belongs in the wave loop of `research/live_snipe/fast_parlay_placer.py` (`build_wave`, line 543 at 2:35 PM PT), after each rung's quote is validated and before the order. Rung parsing and quote validation are in `preplacement_gate.py` as cited in CLA-267 §7; those line numbers were not re-checked today |
| Dabble 16-leg builder | Per-leg `p_hit_shadow`, `width_c`, `band`, `flags`; `dabble16_check` (exactly 16 legs, one leg per player, six core sports) | `research/dabble_tracking/build_dabble16_v2.py`, as in CLA-267. No combo-pricing field applies to Dabble; `dabble_action` is always `USE_P_HIT_ONLY`. A `WIDE_QUOTE` leg has a mid that is a weaker anchor; the builder should prefer legs with `width_c < 5` when two legs are otherwise equal |
| Pre-bet audit | `leg_flag_counts` (`PROT_YES_BELOW_95`, `PLAYER_NO_LEG`, `PROT_MISSING`, `CORE_ASK_985`, `WIDE_QUOTE`), `ticket_flags`, `protected_picks`, `return_per_dollar_at_mid`, `sealed_outcomes` | `research/preflight/prebet_audit.py` (`audit_ticket`), as in CLA-267. New audit lines: dominated rung, share of protected YES legs under 95¢, return per dollar at mid |
| Post-mortem | `ladder.*`, `resid`, `role`, `cls`, `band`, `flags`, `outcome`, `result` | Per settled wave: did the dominated rung and its dominating rung settle the same way; misses by flag; payout given up |

---

## 7. Unit tests and parity

The `jq` stages are the executed reference. Each stage's stored output is the expected value for the Python port.

| Test group | What it pins | Status |
|---|---|---|
| S0 against CLA-267 | 344 rows, 21 days, slopes 0.149 / 0.284 / 0.407 | Ran in `jq`; matches |
| S2 and S8 re-run | `fwd_shadow.jsonl` and `chord_trim.jsonl` regenerated byte for byte on a second run, before the timing fix. After the fix, 28 of 28 rows equal the earlier run on every field outside `ladder` and the four v3 carry-over fields | Ran in `jq` |
| Goldens carried from CLA-267 | `markup`, `grid`, `p_hat`, trim on a 12%-over ticket, 120-leg ticket not emptied, 98.5¢ gate, Dabble 16 / 15 / duplicate player / non-core | Python tests written, not run |
| Version 4 unit examples | `0.87/0.82` and `0.92/0.87` are both 5¢ wide; NO on `KXNBAPTSPROT` is `prot_no` with `PLAYER_NO_LEG` and no `PROT_YES_BELOW_95`; `"50x"` parses to 50; target equal to posted is `rung_self`; 0.0019 after 0.0019 is dominated; 0.0019 after 0.0020 is dominated (one tick); 0.0018 after 0.0020 is not; elasticity 0.2304 is `LADDER_FLAT`; chord trim never goes below the previous rung; sealed-date guard raises on an outcome field; database-like paths refused | Python tests written, not run |
| Parity | Port's rows for the 28 tickets equal `fwd_shadow.jsonl` and `chord_trim.jsonl` field by field | Python tests written, not run |

Real-data examples that double as fixtures: `D27_PROT_A_1000X` (dominated, short, dear), `D27_PROT_C90_500X` (flat), `D27_NBA_NO90_1000X` (cheap, 14 surplus legs by curve, 12 by chord), `D27_NBA_YES90_100X` (one `SURPLUS_ASK_985`), `D26LATE_PROT_250X` (rung unreachable).

---

## 8. Promotion criteria

Nothing is promoted. The standing bar (forward t-stat of 3.0 or more, paper test first, Blaine's approval) applies to anything that would change a live ticket.

| Rule | Promote when | Kill when | Evidence so far |
|---|---|---|---|
| R6 `LADDER_DOMINATED` (block the rung) | 10 forward firings in shadow in which a same-minute re-quote of the dominating rung, taken by the order-authorised role, is still within one tick of its fill; and the dominated rung's quote does not improve on a second request in 8 or more of the 10 | The dominating rung re-quotes worse than the dominated rung's quote in 3 or more of 10 | 4 forward, 3 historical firings; no re-quote exists. Found on Dec 27, so the count starts at zero |
| R6 `LADDER_FLAT` | Stays a warning | | 1 forward, 6 historical |
| R1″ chord trim | CLA-267's test, unchanged: 40 re-quotes of trimmed tickets, 36 or more at or above the rung | Fewer than 28 of 40 | Stand-ins: chord 12 of 13 and 5 of 6; curve + residual 13 of 18 and 5 of 10 |
| R1′ curve + residual trim on a wave's first ticket | Same 36 of 40, counted separately | Same | Lowest-rung pairs on Dec 27: errors +0.01, +0.02, +0.01, −0.12, +0.21 |
| Curve health | Error at or under 0.35 on each block of 100 forward tickets | Above 0.40: refit the knots | 0.375 on 28 (0.301 on the 23 of Dec 27) |
| Side-composition term in the curve | On the next 100 forward tickets, regress the residual on the share of ln-ask mass in NO legs, clustered by date; add the term if the forward t-stat is 3.0 or more | Absolute t under 2.0 on 100 tickets | CLA-079 rejected it walk-forward; one NO wave on Dec 27 at −0.34 to −1.03 |
| `rung_named` / `rung_self` | A bookkeeping fix; adopt in the shadow log now | | 18 of 193 older targets were not rungs |
| R3 98.5¢ gate, R4′ surcharge detector, R5′ quote sanity | Unchanged from CLA-267 §9 | | R3 fired on 3 surplus legs forward; R4′ and R5′ have no data |
| Any hit-rate use | None proposed | | §3.8: mid and ask indistinguishable on Dec 26 |

**Multiple-testing ledger entry for this brief.** Six variants were looked at: four price predictors for a shorter ticket (curve + residual, curve only, full credit, chord), one ladder rule with its two thresholds fixed before the historical replay, and mid against ask as a leg forecast. No threshold was tuned on the forward tickets. The 8% margin, the knots and the flag lines are CLA-267's.

---

## 9. Status of CLA-267's open items

| CLA-267 item | Status |
|---|---|
| Treat a target as a rung only if it is a named rung | Done. 18 of 193 older targets were the ticket's own posted multiple; attainment recount in §3.2 |
| `kappa_mid` and `p_hit_shadow` on real data | Done for 519 forward legs and 178 graded Dec 26 legs |
| Nothing run on the Dec 27 slate | Done, pre-bet fields only |
| A re-quote of a trimmed ticket lands at the predicted price | Still open. Stand-ins say the CLA-267 predictor is unsafe on NBA waves; chord adopted as the shadow default |
| Curve knots chosen on the full sample | Unchanged. First forward reading 0.375 |
| The one trimmed leg that differs from CLA-206 | Not traced |
| R4′ surcharge detector on live quotes | No data; no RFQ sent |
| MLB series names | No MLB leg on disk |
| Which collection "Protected Picks" means | Not resolved here. The Dec 27 receipts carry `protected_picks: true` and collection `KXMVESPORTSMULTIGAMEEXTENDED-R` |
| Stray index line in the agent memory noted in CLA-267 §13 | Not touched by this brief |

---

## 10. Not verified

- The Python port and its tests: written and desk-checked, never executed. Five lines of the port were edited after the desk check to match the corrected stages.
- The final versions of S2, S7 and S8 were each run once; the byte-identity re-run was on the version before the timing fix.
- Fill prices for the four `D26LATE_PROT_*` tickets, recovered from a fill multiple stored to two decimals.
- That the Dec 27 flat top will repeat. Three waves, one quarter-hour, overlapping pools.
- That a dominated rung's quote would not have improved on a second request.
- Whether the maker of the three 526x fills had a price floor near $0.0019 to $0.0020 that day. Other tickets filled at $0.0005 and $0.0009 the same afternoon, so it is not a venue floor.
- Why the NBA NO wave priced at the ask product. No mechanism is claimed.
- The expected-return levels in §3.4 (independence and anchor assumptions).
- Quote counts per request on the forward tickets (one quote logged per receipt).
- `preplacement_gate.py`, `prebet_audit.py` and `build_dabble16_v2.py` line numbers cited from CLA-267.
- Any outcome for Dec 27 or later.

---

## 11. Standing-rule check

| Rule | Status |
|---|---|
| Six core sports only | Enforced as a flag; 0 non-core legs forward |
| Protected Picks on; `*PROT` on every YES player prop | `protected_picks` true on all 28; `PROT_MISSING` 0. The engine never swaps a protected leg for its standard twin |
| No player NO ceiling traps | 180 NO ticket-legs on player series on one Dec 27 wave, typed owner-requested in the receipts. Counted as `PLAYER_NO_LEG`; no action taken or proposed here |
| Dabble slips exactly 16 legs | `dabble16_check` unchanged |
| At an exposure cap, switch player rather than tighten the rung | `SHORT_OF_RUNG` asks for a different player or game; `LADDER_DOMINATED` asks for the lower rung. The engine never proposes a tighter rung |
| Hit probability and calibration ahead of quote EV | §3.8 reports hit rate, calibration, Brier and sample sizes; the rules are scored on win chance at a fixed payout |
| Stakes in dollars | Throughout |
| Holdout from Dec 27 | No outcome read; rows sealed |
| No database, orders, RFQs, production edits, commits | None |

---

## 12. Files

| File | Content |
|---|---|
| `CLA-304_scripts/s0_curve_fit.jq` … `s8_chord_trim.jq` (12 files, including `s4b`, `s5b`, `s6b`) | The executed stage programs. `jq -f` is refused in this runner, so each file is a program body to paste inline |
| `CLA-304_scripts/rc.jsonl` | 57 placed Dec 26–27 tickets, pre-bet fields only |
| `CLA-304_scripts/fwd_shadow.jsonl` | 28 forward shadow rows, schema `cla304_findings_shadow.v4`, outcomes sealed |
| `CLA-304_scripts/nested_fwd.jsonl` | 8 strictly nested pairs |
| `CLA-304_scripts/waves.jsonl` | 10 waves: rungs, adjacent pairs, interior-rung tests |
| `CLA-304_scripts/chord_trim.jsonl` | Chord trim per forward ticket |
| `CLA-304_scripts/res_s*.json` | Stored stage outputs |
| `CLA-304_scripts/cla304_findings_followthrough.py` | Python port of the stages (not executed) |
| `CLA-304_scripts/test_cla304_findings_followthrough.py` | Unit and parity tests (not executed) |
| `CLA-304_scripts/README.md` | Commands, check values, traps |
| Inputs reused | `CLA-079_scripts/obs.jsonl`, `CLA-206_scripts/tl2.jsonl`, `CLA-267_scripts/shadow_replay.jsonl`, `data/real_bets/2026-12-26_*.json`, `data/real_bets/2026-12-27_*.json` |
