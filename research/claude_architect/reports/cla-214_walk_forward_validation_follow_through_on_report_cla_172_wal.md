# CLA-214 — Follow-through on CLA-172: booster-leg counts (GB-145 section 2)

Written Dec 27 2026, 3:22 AM PT. Research only: no database opened, no orders, no RFQs, no production file edited, nothing committed.

Tools: this runner refuses `python3` and `duckdb`, so every number below comes from single-line inline `jq` over JSONL and CSV files. The Python in section 9.4 is a prototype that was **not executed**; the `jq` programs that produced the tables were, and are saved in `CLA-214_scripts/README.md`.

## Executive summary

CLA-172 rejected booster counts as a signal and left five items in shadow with promotion tests. Since then the Dec 26 slate has been settled from ESPN box scores (Rounds 549 and 550), which gives one slate that no CLA-172 number was fitted on, and the ticket ledger was regraded through Dec 26. This report runs each open item against that new evidence.

| # | Item from CLA-172 | Result here | Verdict |
|---|---|---|---|
| 1 | Counts as a feature | Coefficients frozen on Dec 3–25, scored on Dec 26: best change −0.00011 on a Brier of 0.0616 (0.5 SE); ladder count made it worse | **Reject, confirmed on holdout. Closed.** |
| 2 | Booster definition (ask 80–98c, tight quote) | Dec 26: 1,043 sides hit 89.5% against a mid of 89.1% (+0.3 points, SE 1.1) | **Confirmed on holdout** |
| 3 | "One unit per player" (both-miss ratio 1.52) | Date-clustered SE is 0.28, so the ratio does not clear 1. Dec 26 gave 0.65. The statistic mixes two opposite effects | **Reject as specified; replace with a side-aware pair table (shadow)** |
| 4 | Ticket count budget | 413 real tickets on 44 dates: all 7 clean tickets sat inside the budget; 350 tickets above three expected misses produced none. It does not beat the product of asks on Brier | **Recommend for the audit display; reject as an enforced rule** |
| 5 | De-duplicated inventory | Calibrated at unit level for NBA (102 misses against 101.7). CLA-172's "within 10%" test fails a calibrated class 13–38% of the time | **Stay in shadow; replace the promotion test** |
| 6 | `*PROT` YES shift | Dec 26 repeated the gap: 192 legs hit 84.9% at a 90.0% ask. Now 723 legs on 8 dates | **Stay in shadow (below the 15-date bar)** |
| 7 | 95–98c boosters least efficient | Held in both earlier halves (0.66, 0.74); Dec 26 was 0.86 on all quoted sides and 1.16 on the tracker slice | **No rule; keep as an audit number** |

The main new finding is item 3. Legs on the same player are dependent, and the sign depends on the sides:

- Two legs on the **same side** (two NO ceilings, or two YES floors) on different stats: correlation **+0.12** (SE 0.016). They hit together and miss together.
- A YES floor and a NO ceiling on **different stats**: correlation **−0.066** (SE 0.012). One hitting makes the other less likely.
- A YES floor and a NO ceiling on the **same stat** (a range): correlation **−0.146** (SE 0.013). Both cannot miss, so the chance both hit is exactly `p_yes + p_no − 1`, which is always below the product.
- Different players in the same game: **+0.0015** (SE 0.0016). Independent.

All three same-player effects kept their sign in both chronological halves and on the Dec 26 holdout, and the placed-leg ledger (including `*PROT` floors) shows the same signs. Per pair the effect on a ticket is small: about +0.8 points on the chance both hit for a same-side pair and −0.3 to −0.9 points for an opposite-side pair at 90–98c. It supports the standing instruction to switch to a different player, and it says a YES floor plus a NO ceiling on one player is the pairing to avoid.

Nothing here justifies a new enforced gate. The recommended outputs are two audit fields (ticket budget, pair table) and a corrected inventory test.

## 1. What CLA-172 left open

| Open item (CLA-172 section) | What was missing | Test in this report | Section |
|---|---|---|---|
| Dec 26 tracker legs ungraded (13) | A slate outside every fit | 1,265 tracker legs graded by Round 549, plus 887 quoted contracts the tracker did not log (Round 550) | 3, 4 |
| Count features "closed unless the full quoted universe appears" (12.4) | Legs without model support | The Round 550 slice is exactly those legs | 3.2 |
| One unit per player: "ratio 1.52, not yet clustered or held out" (12.1) | Clustered error, holdout | Delete-one-date jackknife, halves, Dec 26, split by side | 5 |
| Ticket count budget (12.4) | 150 graded tickets on 20+ slates | 413 priced tickets, 44 dates, 34 on Dec 26 | 6 |
| Inventory (12.4) | Realised misses within 10% of the mid-implied count, dispersion under 1.5 | Replay through Dec 26 at side and unit level; power of the test | 7 |
| `*PROT` YES shift (12.4) | 15+ dates and 1,000+ legs | Status through Dec 26; shift frozen before Dec 26 | 8.1 |
| 95–98c boosters (12.1) | Out-of-sample check | Halves and Dec 26 | 8.4 |
| Displayed size ≥ 5 (13) | A file with size | Still none (section 10) | 10 |

Standing rules applied: six core sports only; `*PROT` mandatory on YES player props; Dabble slips are 16 legs; switch player instead of tightening a rung; hit probability ahead of quote value; stakes in dollars.

## 2. Data and method

| Source | Rows used | Dates | Notes |
|---|---|---|---|
| `CLA-172_scripts/panel.jsonl` | 32,773 tracker legs at the last quote before tip | Dec 3–26 | Dec 26 rows were ungraded |
| `research/model_continuous/round_549/legs_dec26.csv` | 1,265 graded Dec 26 tracker legs | Dec 26 | Settled from final ESPN box scores; the round reports 1,265 of 1,265 agreement with its validation set |
| `research/model_continuous/round_550/legs_dec26_qtl_residual.csv` | 887 graded YES contracts from the quote log that the tracker did not log | Dec 26 | NBA props 533, NHL points 258, NFL lines 96. The NO side is derived: NO ask = 1 − YES bid, NO bid = 1 − YES ask |
| `CLA-206_scripts/tl2.jsonl` (built on `CLA-175_scripts/tl.jsonl`) | 18,202 ticket-leg rows, 561 fully graded tickets; 413 with every leg priced | Sep 23–Dec 26 | Ledger regraded 11:12 PM PT Dec 26 |
| `research/live_game/capture/2026-12-26.jsonl` | Final scores, 8 NBA, 11 NHL, 2 NFL games | Dec 26 | Used for NHL total rungs |

Files built here (all in `CLA-214_scripts/`): `d26.jsonl` (3,022 graded Dec 26 sides with bid and ask on 21 games), `panel2.jsonl` (the CLA-172 panel with Dec 26 grades filled in: 1,265 of 1,281), `tb.jsonl` (one row per priced ticket with survival forecasts).

Rules for every test:

- Prices are the last quote before tip, or the ask at placement for ticket legs.
- Anything fitted uses earlier dates only. Dec 26 results use coefficients, shifts and thresholds fixed on Dec 25 or earlier.
- Standard errors are clustered by slate date. Inside the single Dec 26 slate they are clustered by game (21 games), which is weaker.
- "Tight" means ask minus bid of 5c or less; the 4c gate cap is shown where it matters.
- Mid proxy for ticket legs, which have no bid: ask minus 1c. CLA-172 measured the mean ask-to-mid gap at 0.9 to 1.3c.

Reproduction checks against CLA-172: the NBA training sets are 9,096 legs (80–98c) and 4,052 legs (90–98c), matching its section 4 counts; the same-player pair table reproduces 4,973 pairs, 46 double misses and 30.2 expected.

## 3. Holdout: the booster definition on Dec 26

### 3.1 By band (tight quotes, 21 games)

| Ask band | Sides | Hit | Mean ask | Mean mid | Hit − mid (SE) | Brier at ask | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80–84c | 216 | 82.9% | 82.1% | 81.2% | +1.6 (2.6) | 0.14286 | 0.14304 |
| 85–89c | 232 | 82.8% | 87.0% | 86.1% | −3.4 (2.0) | 0.14356 | 0.14330 |
| 90–94c | 327 | 93.3% | 92.1% | 91.2% | +2.1 (1.2) | 0.06273 | 0.06295 |
| 95–98c | 268 | 95.9% | 96.6% | 95.5% | +0.4 (1.3) | 0.03954 | 0.03965 |
| All | 1,043 | 89.5% | 90.0% | 89.1% | +0.3 (1.1) | 0.09134 | 0.09142 |

The definition held: no band is 2 standard errors from its mid, and the pooled gap is +0.3 points.

Realised misses were 110. The asks implied 103.8 and the mids 113.5, so misses ran 6% above the ask-implied count and 3% below the mid-implied count. One slate cannot separate the two; it does not contradict CLA-172's finding from 39 slate-sport cells that the mid is the better counting probability.

### 3.2 Model-supported legs against the rest

The tracker logs a leg only when the model or calibrated probability is at least 0.70. The Round 550 slice is the complement: contracts the model did not support.

| Group | Sides | Hit | Mean ask | Mean mid | Hit − mid (SE) | Misses | Implied by ask | Implied by mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tracker slice (model-supported) | 829 | 88.8% | 88.8% | 87.9% | +0.9 (1.0) | 93 | 92.8 | 100.4 |
| Not model-supported, 90–98c | 193 | 94.8% | 96.0% | 95.0% | −0.2 | 10 | 7.7 | 9.7 |
| Not model-supported, 80–89c | 21 | 66.7% | 84.7% | 84.0% | −17.3 | 7 | 3.2 | 3.4 |

At 90–98c the sides without model support were as well calibrated at the mid as the supported ones (10 misses against 9.7). The 21 sides priced 80–89c that the model put below 0.70 missed 7 times against 3.4. That is 21 sides on three games and proves nothing, but it is the one place where model disagreement and outcome pointed the same way. It is logged as a watch item, not a rule.

NFL lines in the slice: 44 tight sides on 2 games (spread NO 21 of 25, total NO 8 of 8, total YES 7 of 9, moneyline 2 of 2).

### 3.3 Width and size

- 4c cap: 1,025 of the 1,043 sides, same calibration (+0.3, SE 1.1). Sides between 4c and 5c: 18, hit 88.9% at a mid of 88.2%.
- Wider than 5c at an 80–98c ask: only 17 sides on Dec 26 (15 hit). CLA-172's result (363 such sides hit 72%) cannot be re-tested on this slate.
- Ask 99c with a tight quote: 55 sides, 96.4% against a mid of 97.7% (2 misses against 1.3).
- **Size ≥ 5 is still untestable.** The quote-log parquet footer lists bid, ask and mid but no size or depth column, and the tracker has none.

## 4. Holdout: count features on Dec 26

Logistic models fitted on Dec 3–25 and applied unchanged to Dec 26 NBA tracker legs. Baseline: intercept plus the logit of the mid. Challenger: the same plus the log of one count. Counts are over sides in the 80–98c tight band at the last quote before tip, as in CLA-172.

| Set | Train legs (17 slates) | Test legs (8 games) | Brier at mid | Brier at ask | Brier, refit baseline |
|---|---:|---:|---:|---:|---:|
| NBA 80–98c | 9,096 | 650 | 0.10264 | 0.10248 | 0.10270 |
| NBA 90–98c | 4,052 | 304 | 0.06184 | 0.06158 | 0.06163 |

Change in Brier against the refit baseline (game-clustered SE; negative is better):

| Count feature | NBA 80–98c | NBA 90–98c |
|---|---:|---:|
| Sides on the same game | +0.00001 (0.00007) | −0.00011 (0.00022) |
| Sides on the same player | −0.00003 (0.00002) | +0.00016 (0.00017) |
| Sides on the same ladder | +0.00083 (0.00032) | +0.00023 (0.00007) |
| Sides on the slate | 0.00000 | −0.00001 (0.00001) |

The largest gain is 0.18% of the Brier score at half a standard error. The ladder count made the forecast worse in both sets at more than 2 standard errors. The slate count is a constant within one slate, so it can only shift the level, and it did not.

**Counts as a feature remain rejected, now on a slate outside the fit.** CLA-172's condition for re-opening was a quoted universe beyond model-supported legs; section 3.2 supplies part of that (one slate) and shows nothing to chase.

## 5. Same-player dependence, clustered and held out

### 5.1 The CLA-172 statistic

CLA-172 reported that two 90–98c legs on one NBA player (different stat or side) both missed 1.52 times as often as independence at the mid implies, and proposed "one unit per player" as a shadow advisory to be promoted when 2,000 new pairs gave a ratio of at least 1.3 with a clustered lower bound above 1.

| Sample (NBA, 90–98c, tight) | Slates | Pairs | Both missed | Expected | Ratio (jackknife SE) |
|---|---:|---:|---:|---:|---:|
| Dec 3–25, as in CLA-172 | 17 | 4,973 | 46 | 30.2 | 1.52 (0.28) |
| Dec 3–13 | 10 | 2,110 | 23 | 12.6 | 1.82 (0.42) |
| Dec 16–25 | 7 | 2,863 | 23 | 17.6 | 1.31 (0.38) |
| **Dec 26 holdout** (tracker + Round 550 sides) | 1 | 615 | 2 | 3.1 | 0.65 |
| Dec 3–26 pooled (tracker) | 18 | 5,363 | 48 | 32.6 | 1.47 (0.26) |
| Same ladder, Dec 3–25 | 17 | 77 | 3 | 0.3 | 11.1 (4.9) |
| Same game, other player, Dec 3–25 | 17 | 69,991 | 395 | 406.5 | 0.97 (0.12) |
| Other game, Dec 3–25 | 17 | 632,285 | 3,722 | 3,728.1 | 1.00 (0.13) |

- With date clustering the 95% interval for 1.52 is 0.97 to 2.07. It does not clear 1.
- On Dec 26 the ratio was 0.65. Every pair type ran near 0.65 that day (other-game pairs 0.65, same-game pairs 0.63) because 90–98c legs missed less than their mids, so same-player pairs were no worse than any other pair.
- Across the wider band the ratio fades: 1.19 (SE 0.11) at 85–98c and 1.07 (SE 0.09) at 80–98c, pooled through Dec 26.
- CLA-172's promotion test is not met (615 new pairs, ratio below 1).

On this statistic the advisory would be dropped. The statistic is the problem.

### 5.2 Split by side

A both-miss count pools pairs that move together with pairs that move apart. Splitting same-player pairs by side and stat, and measuring the correlation of standardised residuals `(hit − mid) / sqrt(mid × (1 − mid))`, gives a stable picture. "Covariance" is the measured excess, in points, of the chance both legs hit over the product of their mids.

NBA tracker, tight quotes, Dec 3–26 (18 slates), date-clustered SE:

| Pair type | Band | Pairs | Correlation (SE) | Covariance, points (SE) |
|---|---|---:|---:|---:|
| Same ladder (two rungs, one stat, one side) | 80–98c | 1,383 | +0.62 (0.07) | +5.29 (0.59) |
| Same ladder | 90–98c | 85 | +0.58 (0.23) | +3.26 (1.27) |
| Same side, other stat | 80–98c | 13,645 | +0.121 (0.016) | +1.21 (0.16) |
| Same side, other stat | 90–98c | 3,119 | +0.120 (0.031) | +0.77 (0.18) |
| Opposite sides, same stat (a range) | 80–98c | 3,763 | −0.146 (0.013) | −1.65 (0.14) |
| Opposite sides, same stat | 90–98c | 461 | −0.103 (0.022) | −0.86 (0.19) |
| Opposite sides, other stat | 80–98c | 10,652 | −0.066 (0.012) | −0.72 (0.14) |
| Opposite sides, other stat | 90–98c | 1,783 | −0.056 (0.014) | −0.34 (0.13) |
| Same game, other player | 80–98c | 377,278 | +0.0015 (0.0016) | +0.02 (0.02) |
| Other game, same slate | 80–98c | 3,291,503 | +0.0011 (0.0013) | +0.01 (0.01) |

Same-side pairs by side at 90–98c: NO with NO +0.107 (SE 0.035, 2,620 pairs); YES with YES +0.188 (SE 0.073, 499 pairs).

Stability (80–98c):

| Pair type | Dec 3–13 | Dec 14–25 | Dec 26 holdout |
|---|---:|---:|---:|
| Same side, other stat | +0.132 (0.029) | +0.108 (0.022) | +0.143 (905 pairs) |
| Opposite sides, same stat | −0.169 (0.020) | −0.124 (0.014) | −0.171 (260 pairs) |
| Opposite sides, other stat | −0.086 (0.019) | −0.046 (0.016) | −0.089 (735 pairs) |

Every effect has the same sign in both halves at more than 2 standard errors and again on the holdout slate.

Why the signs make sense:

- A long-minutes night lifts points, rebounds and assists together. It helps every YES floor and hurts every NO ceiling on that player; a short night does the reverse. Same-side legs therefore move together and opposite-side legs move apart.
- A YES floor and a NO ceiling on the same stat form a range. Both cannot miss (0 of 3,763 pairs did). The chance both hit is exactly `p_yes + p_no − 1`. At 92c each that is 84.0%, against a product of 84.6%.

The mix explains CLA-172's 1.52: at 90–98c the implied both-miss ratios are about 1.9 for NO with NO, 3.5 for YES with YES and 0.3 for opposite sides, and the pair-weighted blend is 1.40.

### 5.3 Placed legs, including `*PROT` floors

The tracker has no `*PROT` series. The ledger does. Unique placed prop legs at 80–98c, mid proxy = ask − 1c, date-clustered SE:

| Pair type on one player | Pairs | Dates with pairs | Correlation (SE) | Covariance, points (SE) |
|---|---:|---:|---:|---:|
| Same ladder | 284 | | +0.53 (0.09) | |
| NO ceiling with NO ceiling, other stat | 1,331 | | +0.112 (0.028) | +1.1 (0.3) |
| YES with YES, other stat (standard and `*PROT`) | 1,104 | | +0.266 (0.043) | +3.1 (0.4) |
| `*PROT` YES floor with NO ceiling, same stat | 169 | 5 | −0.139 (0.036) | −1.5 (0.4) |
| `*PROT` YES floor with NO ceiling, other stat | 572 | 6 | −0.093 (0.023) | −1.0 (0.2) |
| Standard YES with NO ceiling | 826 | | −0.033 (0.038) | |
| Same game, other player | 61,836 | | +0.004 (0.003) | |
| Other game | 686,883 | | −0.001 (0.001) | |

5,296 legs on 38 dates. The `*PROT` rows rest on 5 to 6 dates (Dec 21–26), so their standard errors are understated; read the signs, not the decimals. On Dec 26 alone: YES with YES +0.28 (188 pairs), `*PROT` YES with NO −0.089 (103 pairs).

Two independent panels (quoted sides the model tracked; legs we placed) agree on sign and rough size for every pair type.

### 5.4 What it means for a ticket

Worked at 92c per leg (chance both hit under independence: 84.6%):

| Pair on one player | Chance both hit | Change | Chance both miss | Against independent 0.64% |
|---|---:|---:|---:|---:|
| Two NO ceilings, different stats (correlation +0.12) | 85.5% | +0.9 | 1.5% | 2.4 times |
| YES floor and NO ceiling, different stats (−0.056) | 84.2% | −0.4 | 0.2% | 0.4 times |
| YES floor and NO ceiling, same stat (exact) | 84.0% | −0.6 | 0 | never |
| Two rungs of one ladder (+0.6) | 89.1% | +4.4 | 5.1% | 8 times |

Reading:

1. **For counting capacity, same-side legs on one player are less than two independent legs, and ladder rungs are close to one.** This is CLA-172's de-duplication point and it stands.
2. **For a clean ticket, a same-side pair does not hurt.** It raises the chance both hit slightly. What it changes is how misses arrive: in pairs. Where one miss is tolerated, that is a cost: the double-miss chance is 2.4 times the independent figure.
3. **A YES floor with a NO ceiling on the same player always costs hit probability**, by 0.3 to 0.9 points per pair at 90–98c and 0.7 to 1.7 points at 80–98c. Under the standing rules this is the `*PROT` floor plus a NO ceiling on the same star. The same-stat version is arithmetic, not an estimate.
4. **Different players in the same game are independent** (+0.0015, SE 0.0016), as CLA-172 and CLA-175 found. There is still no hit-probability case for a per-game cap.

How often real tickets hold these pairs (413 fully priced tickets):

| Period | Tickets | With same-side pairs (pairs) | With opposite-side pairs (pairs) | With same-ladder pairs |
|---|---:|---:|---:|---:|
| Before Dec 16 | 265 | 46 (561) | 9 (98) | 2 (30) |
| Dec 16–25 | 114 | 57 (491) | 36 (185) | 0 |
| Dec 26 | 34 | 16 (417) | 0 | 0 |

In Dec 16–25 a third of tickets held opposite-side pairs, about five each. At −0.7 to −1.1 points per pair that is a 4 to 7% relative cut in those tickets' clean probability against the independent forecast. On Dec 26, 16 tickets averaged 26 same-side pairs each (stacks of `*PROT` floors on the same players).

No ticket in the ledger failed only because of stacking: there is no ticket with at most one player-unit missing and two or more legs missing. Tickets that stacked also carried five or more expected misses, so stacking was not what decided them.

**Verdict.** "One unit per player" as CLA-172 specified it (a both-miss ratio) is rejected. The dependence behind it is real, clustered and held out, and is better expressed as a pair table by side. Its size per pair is under 1 point at 90–98c, so it belongs in the audit display, not in a gate.

## 6. Ticket count budget on real tickets

### 6.1 Forecasts compared

For each of the 413 tickets with every leg priced and graded (44 slate dates, 14,598 legs, $744.67 staked):

| Name | Per-leg probability | Dependence |
|---|---|---|
| F0, product of asks | ask | independent |
| F1, mid proxy | ask − 1c | independent |
| F2, walk-forward class shift | ask + mean (hit − ask) of that class on earlier dates, shrunk with 200 pseudo-legs | independent |
| F3, unit-collapsed | ask − 1c | legs on one player or line family treated as one leg at the lowest probability |

F0, F1 and F3 have no fitted parameter, so every ticket is out of sample. F2 uses earlier dates only. "Clean" is no missed leg; "at most one miss" is the allowance CLA-172 used. Clean is not the same as profit: cash-outs and partial fills are not modelled, and dollar outcomes are not used because CLA-172 found the ledger's profit field on mixed bases.

### 6.2 Results

| Period | Tickets | Dates | Legs | Misses | Implied by ask | Implied by ask − 1c | Clean: real / F0 / F1 / F3 | At most one miss: real / F0 / F1 |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Before Dec 1 | 160 | 26 | 4,694 | 737 | 762.4 | 809.3 | 5 / 6.8 / 5.9 / 6.4 | 25 / 19.8 / 17.5 |
| Dec 1–25 | 219 | 17 | 8,356 | 1,236 | 1,079.5 | 1,163.1 | 2 / 7.3 / 6.2 / 6.8 | 17 / 20.2 / 17.2 |
| **Dec 26** | 34 | 1 | 1,548 | 216 | 161.6 | 177.1 | 0 / 0.7 / 0.6 / 0.7 | 1 / 3.1 / 2.5 |
| All | 413 | 44 | 14,598 | 2,189 | 2,003.5 | 2,149.4 | 7 / 14.8 / 12.6 / 13.9 | 43 / 43.1 / 37.1 |

Brier score of the ticket forecasts, and change against F0 (date-clustered SE; negative is better):

| Outcome | F0 Brier | F1 − F0 | F2 − F0 | F3 − F0 |
|---|---:|---:|---:|---:|
| Clean, all 413 | 0.01630 | −0.00058 (0.00047) | +0.00110 (0.00080) | −0.00027 (0.00051) |
| Clean, Dec 1–25 | 0.01303 | −0.00104 (0.00051) | +0.00023 (0.00078) | −0.00071 (0.00064) |
| Clean, Dec 26 | 0.00148 | −0.00054 | +0.00010 | −0.00044 |
| At most one miss, all 413 | 0.05848 | +0.00081 (0.00111) | +0.00124 (0.00129) | |
| At most one miss, Dec 1–25 | 0.03504 | −0.00079 (0.00076) | −0.00014 (0.00094) | |
| At most one miss, Dec 26 | 0.02958 | −0.00218 | −0.00160 | |

- Total misses matched the mid proxy within 2% (2,189 against 2,149.4) and ran 9% above the asks. Leg-level counting at the mid is right; this repeats CLA-172's result on the wider ticket set.
- **No forecast beats the product of asks by 2 standard errors.** The mid proxy is 1.2 SE better for clean tickets and slightly worse for the one-miss outcome. The walk-forward class shift is worse on both. Collapsing units adds nothing.
- All forecasts overstate clean tickets (7 against 12.6 to 14.8). Seven events is too few to model the gap.
- Dec 26 placed legs ran well under price (216 misses against 177.1 at the mid proxy) while the quoted universe that day was on its mid (section 3). The shortfall sits in what was selected (`*PROT` floors at 80–94c, section 8.1), not in the band.

### 6.3 Calibration by fifths (CLA-172's display test)

Tickets sorted by F1's chance of at most one miss:

| Fifth | Tickets | Dates | Predicted, F1 | Predicted, F0 | Realised |
|---|---:|---:|---:|---:|---:|
| 1 (lowest) | 82 | 28 | 0.2% | 0.4% | 1.2% (1 ticket) |
| 2 | 83 | 27 | 0.8% | 1.2% | 1.2% (1) |
| 3 | 82 | 31 | 2.4% | 3.4% | 7.3% (6) |
| 4 | 83 | 26 | 5.7% | 7.5% | 3.6% (3) |
| 5 (highest) | 83 | 32 | 35.7% | 39.6% | 38.6% (32) |

CLA-172's test for moving the budget to the audit display was 150 graded tickets on 20+ slates with every fifth within 5 points. In replay it passes (largest gap 4.9 points), with either probability. Two cautions: four of the five fifths sit near zero, so the test has little bite; and the replay uses ask − 1c where a forward log would use the true mid.

### 6.4 The advisory thresholds

CLA-172 set two advisory lines on expected misses: 0.69 (even chance of a clean ticket) and 1.68 (even chance of at most one miss). Tickets grouped by expected misses at the mid proxy:

| Expected misses | Tickets | Dates | Mean legs | Misses: real / expected | Clean: real / F1 | At most one miss: real / F1 |
|---|---:|---:|---:|---|---|---|
| ≤ 0.69 | 7 | 4 | 4.6 | 6 / 3.4 | 2 / 4.2 | 6 / 6.5 |
| 0.69–1.68 | 17 | 12 | 12.4 | 17 / 22.6 | 5 / 4.2 | 13 / 10.4 |
| 1.68–3 | 39 | 16 | 19.1 | 96 / 95.9 | 0 / 2.6 | 11 / 10.0 |
| 3–5 | 134 | 34 | 27.2 | 531 / 563.0 | 0 / 1.4 | 9 / 8.4 |
| > 5 | 216 | 36 | 46.2 | 1,539 / 1,464.5 | 0 / 0.2 | 4 / 1.8 |

Staked: $42.28 on the 24 tickets at or under 1.68, $100.52 on the 39 between 1.68 and 3, and $601.86 on the 350 above 3.

- **Every clean ticket (7 of 7) had expected misses of 1.68 or less.** Those 24 tickets went 19 of 24 on "at most one miss" (79%).
- **350 tickets (85%), carrying $601.86 of the $744.67 staked, had more than three expected misses at their own prices. None was clean; 13 (3.7%) had at most one miss.**
- The 1.68 line separates outcomes as designed. The 0.69 line has seven tickets and cannot be judged.

This is the practical content of the budget: it is a statement about how many legs a ticket holds, read from the ticket's own prices before placement. It adds no information the prices do not already carry (section 6.2), which is why it is an audit display and not a model.

### 6.5 Duplicates on the ticket

| Extra legs on already-used units | Tickets | Mean legs | Misses ÷ expected | Clean: real / F1 / F3 | At most one miss: real / F1 |
|---|---:|---:|---:|---|---|
| 0 | 272 | 29.6 | 0.98 | 7 / 11.1 / 11.1 | 34 / 30.8 |
| 1–3 | 37 | 34.2 | 1.17 | 0 / 1.0 / 1.1 | 2 / 3.4 |
| 4–9 | 49 | 38.6 | 1.00 | 0 / 0.3 / 0.6 | 4 / 1.6 |
| 10 or more | 55 | 61.7 | 1.09 | 0 / 0.3 / 1.0 | 3 / 1.4 |

Per-leg miss rates do not rise with duplication. Tickets with duplicates are also the longest tickets, so their outcomes say nothing separate about duplication.

## 7. Inventory replay and its promotion test

### 7.1 Sides against units, Dec 3–26

Eligible sides: tight to the 4c cap, ask 80–98c, standing rules applied (NO side only for standard player props; NCAAB shown but not Kalshi-parlay eligible).

| Class | Sides | Slates | Misses | Implied by mid | Difference | z (binomial) | Slate dispersion |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 6,382 | 18 | 762 | 748.8 | +1.8% | +0.5 | 1.74 |
| NHL NO ceilings | 1,584 | 15 | 172 | 200.1 | −14.0% | −2.1 | 1.65 |
| NCAAB alt-spread NO | 3,132 | 19 | 284 | 278.9 | +1.8% | +0.3 | 1.02 |
| NCAAB tail-total NO | 2,064 | 19 | 213 | 239.6 | −11.1% | −1.9 | 4.61 |
| NCAAB total floor YES | 2,230 | 19 | 283 | 260.1 | +8.8% | +1.5 | 4.06 |
| NCAAB spread YES | 483 | 19 | 37 | 45.9 | −19.4% | −1.4 | 2.11 |

CLA-172's test was: for every class with 300+ graded sides, misses within 10% of the mid-implied count and slate dispersion under 1.5. On that test five of six classes fail, although no class is far from its mid in standard-error terms. The test is faulty in two ways.

1. **Dispersion is computed on sides, and sides inside a ladder or a game are not independent.** NCAAB total rungs of one game move together, which is what the 4.1 to 4.6 measures.
2. **"Within 10%" ignores sample size.**

At unit level (one side per player or line family, the one with the highest mid):

| Class | Units | Slates | Mean mid | Misses | Implied by mid | Difference | z | Slate dispersion | 10% band in SDs | Chance a calibrated class passes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 1,524 | 18 | 93.3% | 102 | 101.7 | +0.3% | 0.0 | 0.67 | 1.05 | 71% |
| NHL NO ceilings | 1,556 | 15 | 87.5% | 168 | 194.6 | −13.7% | −2.1 | 1.62 | 1.50 | 87% |
| NCAAB lines | 1,353 | 20 | 94.8% | 78 | 70.8 | +10.2% | +0.9 | 1.31 | 0.87 | 62% |

- The NBA unit inventory is calibrated to the miss (102 against 101.7) with dispersion below 1.
- NCAAB lines fail the 10% test at +10.2% while sitting 0.9 standard errors from the mid. That is a false failure; a perfectly calibrated class of this size fails 38% of the time.
- NHL NO ceilings missed less often than their mid (z = −2.1), the direction CLA-172 and CLA-125 saw in the 80–84c cell. It errs on the safe side and needs no action.

**Replacement test** (section 9.5): at unit level, `|z| ≤ 2` with `z = (misses − implied) / sqrt(φ × Σ mid × (1 − mid))` and `φ = max(1, unit-level slate dispersion)`, plus unit-level dispersion under 1.5.

### 7.2 Dec 26 inventory

| Class | Raw sides 80c+ (90c+) | Eligible | Units | Games | Misses | Implied by mid | Implied by ask | Best side per unit: misses / implied / mean mid |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA NO ceilings | 508 (294) | 483 | 98 | 8 | 46 | 51.2 | 47.0 | 3 / 4.7 / 95.2% |
| NBA standard YES props | 240 (102) | 0 (rule) | | | | | | |
| NHL NO ceilings | 268 (187) | 267 | 226 | 11 | 24 | 25.5 | 22.9 | 17 / 18.2 / 91.9% |
| NFL lines (both sides) | 44 (25) | 44 | 5 | 2 | 6 | 4.7 | 4.5 | not computed |

On the slate the count table described, 1,060 raw core-sport sides at 80c+ reduce to 329 units. The NBA and NHL best-side-per-unit inventory (324 units) missed 20 times against 22.9 implied. `*PROT` series are not in either Dec 26 source, so the only YES-prop class the rules allow is still uncounted here.

## 8. Class follow-ups

### 8.1 Protected floors (`*PROT` YES)

Unique placed `*PROT` YES legs at 80–98c:

| Date | Legs | Hit | Mean ask | Gap |
|---|---:|---:|---:|---:|
| Nov 10 | 6 | 66.7% | 82.5% | |
| Nov 27 | 4 | 100% | 94.5% | |
| Dec 21 | 256 | 83.2% | 88.3% | −5.1 |
| Dec 22 | 18 | 88.9% | 86.4% | +2.5 |
| Dec 23 | 166 | 84.3% | 90.3% | −6.0 |
| Dec 24 | 2 | 50% | 81.5% | |
| Dec 25 | 79 | 83.5% | 88.4% | −4.9 |
| **Dec 26** | 192 | 84.9% | 90.0% | −5.1 |
| All | 723 | 84.0% | 89.1% | −5.1 |

By band, all dates: 80–89c 79.2% at an 85.1% ask (365 legs); 90–94c 85.8% at 92.0% (260); 95–98c 96.9% at 96.5% (98). Dec 26 by band: 76.1% at 85.5% (88); 90.6% at 92.0% (64); 95.0% at 96.5% (40). Dec 26 by sport: NBA 86.7% at 90.4% (158), NFL 76.5% at 87.9% (34).

Holdout test of the shift. The mean gap on the 531 legs before Dec 26, shrunk with 100 pseudo-legs, was −4.4 points. Applied unchanged to the 192 Dec 26 legs it lowered the Brier score from 0.12416 to 0.12162 (−0.00254, game-clustered SE 0.00153, 1.7 SE). Walk-forward over all eight dates: −0.00181 (SE 0.00059). The same shift for every other class did nothing or hurt (NO ceilings +0.00011, SE 0.00013, on 3,150 legs).

Two parallel follow-through briefs measured the same class on overlapping ledger rows while this report was being written (their summary notes were read at 3:23 AM PT; their reports were not). CLA-205 has NBA `*PROT` YES at 84.8% against an 89.3% ask on 639 legs and 7 dates, with 90–95c asks hitting 85.1%. CLA-210 has 90–95c at 85.3% and 96c and above at 88 of 88, and finds the standard twin's mid still about 3 points high. These agree with the table above. They are the same ledger read three times, so they count as one result.

Reading: the gap has now appeared on all four dates with 75 or more legs, at the same size, including the holdout. It is concentrated below 95c. CLA-171 attributed 2.3 to 3.2c of it to a protection premium in the `*PROT` ask. The evidence is still five large dates in one week, short of CLA-172's bar of 15 dates and 1,000 legs. **Stays in shadow.** For counting, read a `*PROT` floor below 95c at ask − 4.4c, logged beside the unshifted number.

### 8.2 NO ceilings

Dec 26 placed NO ceilings: 85 legs, 89.4% at an 88.1% ask (9 misses against 10.1). Quoted universe that day: NBA 46 misses against 51.2 at the mid, NHL 24 against 25.5. The largest counted class held its price again.

### 8.3 Tail totals and line boosters

- Placed on Dec 26: game totals 13 of 13 (mean ask 89.0%), team totals 12 of 14 (88.6%), spreads 9 of 11 (87.2%).
- NHL final totals on Dec 26: 3, 4, 4, 5, 5, 5, 6, 7, 7, 10, 10. NO Over 9.5 hit 9 of 11; NO Over 10.5 hit 11 of 11; YES Over 2.5 hit 11 of 11. Two misses in 11 at a 7.5% base rate has probability 0.20, so this is ordinary. It is also an 11-game slate, the size CLA-172 warned not to build a "big slate" veto on; one slate does not change that.
- No new tail-total evidence beyond this slate. CLA-172's result (slate size does not change the hit rate over four NHL seasons, NFL since 2010 and MLB 2021–25) stands.

### 8.4 Payout lift per unit of miss risk

Posted lift is `1 ÷ mean ask − 1`; the ratio divides it by the realised miss rate. NBA and NHL tracker sides, tight quotes:

| Period | 80–84c | 85–89c | 90–94c | 95–98c |
|---|---:|---:|---:|---:|
| Dec 3–13 | 1.10 (1,337) | 1.16 (1,656) | 0.96 (1,642) | 0.66 (633) |
| Dec 16–25 | 1.23 (1,308) | 1.08 (1,567) | 1.15 (1,641) | 0.74 (734) |
| Dec 26, tracker slice | 1.32 (205) | 0.92 (222) | 1.30 (283) | 1.16 (119) |
| Dec 26, all quoted sides | 1.27 (216) | 0.87 (232) | 1.28 (327) | 0.86 (268) |

The 95–98c band was the least efficient in both earlier halves. On Dec 26 it was lowest by a hair on all quoted sides (0.86 against 0.87 for 85–89c) and not lowest on the tracker slice. With 4 to 11 misses in that band on one slate the holdout cannot decide it. CLA-175 separately found that a flag built from earlier class-and-band ratios had no forward skill. **No rule; show the number in the audit.**

### 8.5 Dabble 16-leg slips

No Dabble slip has been graded since CLA-172 (54 slips, mean 10.5 hits, none at 16). Two points carry over:

- The budget arithmetic: an even chance of 16 from 16 needs 95.8% per leg. At the realised 65% per leg the chance is 0.1%.
- Same-player dependence is stronger on Dabble: CLA-206 measured +0.369 on 51 same-player pairs, against +0.027 for other players in the same event. The side-aware pair table applies, with wider error.

## 9. Verdicts, spec and promotion criteria

### 9.1 Verdicts

| Item | Verdict | Basis |
|---|---|---|
| Counts as a feature for leg probability | **Reject; closed** | Section 4: null on the holdout slate; ladder count harmful |
| Booster definition as a quote-quality filter | **Confirmed** | Section 3: +0.3 points (SE 1.1) on 1,043 holdout sides |
| Counting probability | **Mid; unchanged** | Sections 3.1, 6.2: ticket misses within 2% of the mid proxy, 9% above asks |
| "One unit per player" by both-miss ratio | **Reject as specified** | Section 5.1: 1.52 (SE 0.28); holdout 0.65 |
| Side-aware same-player pair table | **Shadow; recommend for audit display** | Sections 5.2–5.3: three effects, each stable across halves, holdout and two panels |
| Per-game cap on hit-probability grounds | **Reject (unchanged)** | Section 5.2: +0.0015 (SE 0.0016) |
| Ticket count budget as an audit display | **Recommend** | Sections 6.3–6.4: display test met in replay; all clean tickets inside the 1.68 line |
| Ticket count budget as an enforced ceiling | **Reject for now** | Section 6.2: does not beat the product of asks (best −0.00058, 1.2 SE) |
| Unit-collapsed survival forecast | **Reject** | Section 6.2: −0.00027 (SE 0.00051) |
| Walk-forward class shift, all classes | **Reject** | Sections 6.2, 8.1 |
| `*PROT` YES shift | **Shadow** | Section 8.1: 8 dates, 723 legs; holdout 1.7 SE |
| Inventory | **Shadow, with a new test** | Section 7 |
| 95–98c boosters | **No rule** | Section 8.4 |
| Size ≥ 5 | **Not tested** | No size data on disk |

Effect on the brief's priorities:

- **90%+ legs:** no count improves hit rate or calibration. The mid stays the reference (holdout +2.1 points at 90–94c, +0.4 at 95–98c, both inside error).
- **Protected floors:** below 95c they hit about 5 points under their ask on every large date including the holdout. Pairing a floor with a NO ceiling on the same player costs a further 0.3 to 1.7 points per pair.
- **NO ceilings:** calibrated again on the holdout. Two on one player are correlated +0.11; count them as fewer than two legs of capacity.
- **Tail-total and spread boosters:** independent across games; one slate of new evidence, nothing changed.
- **Dabble 16:** budget arithmetic only.
- **Multiplier efficiency:** 95–98c legs remain the weakest lift per unit of risk on balance, not decisively.
- **Pre-bet and post-mortem audit:** two fields to add (9.3).

### 9.2 Definitions and thresholds

| Name | Definition |
|---|---|
| `unit_key` | Player props: game code + player segment of the ticker. Lines: game code + line family (`game_total`, `team_total`, `spread`, `moneyline`) |
| `base_stat` | Series name with `PROT` removed |
| `ladder_key` | `unit_key` + `base_stat` + side |
| Pair type, two legs with one `unit_key` | `same_ladder` if `ladder_key` equal; `range` if `base_stat` equal and sides differ; `same_side` if sides equal and `base_stat` differs; `opp_side` otherwise |
| `p_i` | Mid if a bid is known, else ask − 0.01, clamped to 0.01–0.995 |
| `p_i_prot_shadow` | For `*PROT` YES below 0.95: ask − 0.044. Logged only |
| `exp_miss` | Sum of `1 − p_i` |
| `p_clean_indep`, `p_le1_indep` | `Π p_i` and `Π p_i × (1 + Σ (1 − p_i) / p_i)` |

| Constant | Value | Source |
|---|---|---|
| Width cap for counting | 0.04 | CLA-172 4.3; gate `OOS_MAX_SPREAD`, `preplacement_gate.py:107` |
| Correlation, `same_ladder` | +0.60 | Section 5.2 (0.58 to 0.62) |
| Correlation, `same_side` | +0.12 | Section 5.2 |
| Correlation, `opp_side` | −0.06 | Section 5.2 (−0.056 to −0.066) |
| `range` | exact: chance both hit = `p_yes + p_no − 1` | Arithmetic |
| Same game, other unit | 0 | Section 5.2 |
| Advisory, one miss tolerated | `exp_miss` > 1.68 | CLA-172 8.1; section 6.4 |
| Advisory, clean | `exp_miss` > 0.69 | CLA-172 8.1; 7 tickets, unjudged |
| Advisory, long ticket | `exp_miss` > 3.0 | Section 6.4: 350 tickets, none clean |
| Advisory, pairs | any `range` or `opp_side` pair; three or more `same_side` legs on one unit | Section 5.4 |

Pair-adjusted clean probability (first order): collapse each ladder to its lowest `p`, then

`p_clean_pair = p_clean_indep × Π over same-unit pairs (1 + cov_ij / (p_i × p_j))`, with `cov_ij = ρ × sqrt(p_i (1 − p_i) p_j (1 − p_j))`, and for a range `cov_ij = −(1 − p_i)(1 − p_j)`.

All advisories are text in the audit output. None blocks a ticket. Standing rules continue to block as they do today.

### 9.3 Shadow schema

One row per ticket at pre-bet time, `cla214_ticket_pair_budget_v1`:

| Field | Type | Meaning |
|---|---|---|
| `asof` | string | Time of the pre-bet check, PT |
| `ticket_tag`, `slate_date` | string | Ticket label and slate |
| `stake_usd` | float | Stake in dollars |
| `n_legs`, `n_units`, `n_games` | int | Legs, distinct units, distinct games |
| `n_band_80_98`, `n_95_plus`, `n_prot_yes` | int | Legs by price band and protected floors |
| `p_source` | string | `mid` or `ask_minus_1c` |
| `exp_miss`, `exp_miss_ask`, `exp_miss_prot_shadow` | float | Expected misses at `p_i`, at asks, and with the `*PROT` shift |
| `p_clean_indep`, `p_le1_indep` | float | Independent-legs survival |
| `p_clean_pair` | float | Pair-adjusted clean probability |
| `pairs_same_ladder`, `pairs_same_side`, `pairs_range`, `pairs_opp_side` | int | Same-unit pair counts |
| `max_same_side_legs_on_unit` | int | Largest same-side stack on one player |
| `posted_mult_at_ask` | float | `1 ÷ Π ask` |
| `advisories` | list of strings | From 9.2 |
| `rule_blocks` | list of strings | Standing-rule violations only |
| After settlement: `misses`, `unit_misses`, `clean`, `le1` | int, int, bool, bool | Filled by the grader |

The inventory row keeps CLA-172's `cla172_booster_inventory_v1` schema with three added fields: `unit_misses`, `unit_exp_miss_mid`, `unit_var_mid` (sum of `mid × (1 − mid)` over best sides), so the unit-level z in 9.5 can be computed from the log.

### 9.4 Prototype (Python, not executed here)

```python
import math
from collections import defaultdict

RHO = {"same_ladder": 0.60, "same_side": 0.12, "opp_side": -0.06}
PROP = ("PTS", "REB", "AST", "3PT", "TD", "YDS", "REC", "SOG", "HIT", "KS")

def keys(leg):
    """leg: dict(ticker, side, ask, bid=None). Returns unit, base stat, ladder."""
    series, game, *rest = leg["ticker"].split("-")
    base = series.replace("PROT", "")
    is_prop = any(tag in base for tag in PROP)
    if is_prop:
        unit = f"{game}|{rest[0] if rest else ''}"
    else:
        fam = ("team_total" if "TEAMTOTAL" in base else
               "game_total" if "TOTAL" in base else
               "spread" if "SPREAD" in base else "moneyline")
        unit = f"{game}|{fam}"
    return unit, base, (unit, base, leg["side"]), is_prop, "PROT" in series

def p_leg(leg):
    p = (leg["ask"] + leg["bid"]) / 2 if leg.get("bid") else leg["ask"] - 0.01
    return min(0.995, max(0.01, p))

def pair_type(a, b):
    if a["ladder"] == b["ladder"]:
        return "same_ladder"
    if a["base"] == b["base"]:
        return "range"                      # same stat, opposite sides
    return "same_side" if a["side"] == b["side"] else "opp_side"

def ticket_pair_budget(legs):
    rows = []
    for leg in legs:
        unit, base, ladder, is_prop, prot = keys(leg)
        rows.append(dict(unit=unit, base=base, ladder=ladder, side=leg["side"],
                         p=p_leg(leg), ask=leg["ask"], is_prop=is_prop, prot=prot))
    blocks = [f"yes_prop_without_prot:{r['unit']}" for r in rows
              if r["is_prop"] and r["side"] == "yes" and not r["prot"]]
    exp_miss = sum(1 - r["p"] for r in rows)
    p_clean = math.prod(r["p"] for r in rows)
    p_le1 = p_clean * (1 + sum((1 - r["p"]) / r["p"] for r in rows))

    by_ladder = {}
    for r in rows:                           # collapse each ladder to its weakest rung
        if r["ladder"] not in by_ladder or r["p"] < by_ladder[r["ladder"]]["p"]:
            by_ladder[r["ladder"]] = r
    reps = list(by_ladder.values())
    adj = math.prod(r["p"] for r in reps)
    by_unit = defaultdict(list)
    for r in reps:
        by_unit[r["unit"]].append(r)
    counts = dict(same_ladder=len(rows) - len(reps), same_side=0, range=0, opp_side=0)
    max_stack = 0
    for group in by_unit.values():
        for side in ("yes", "no"):
            max_stack = max(max_stack, sum(1 for r in group if r["side"] == side))
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                t = pair_type(a, b)
                counts[t] += 1
                if t == "range":
                    cov = -(1 - a["p"]) * (1 - b["p"])
                else:
                    cov = RHO[t] * math.sqrt(a["p"] * (1 - a["p"]) * b["p"] * (1 - b["p"]))
                adj *= 1 + cov / (a["p"] * b["p"])
    adv = []
    if exp_miss > 3.0:
        adv.append("exp_miss_gt_3: no clean ticket in 350 replayed")
    elif exp_miss > 1.68:
        adv.append("exp_miss_gt_1.68")
    if counts["range"]:
        adv.append("range_pair: both-hit chance is p_yes + p_no - 1")
    if counts["opp_side"]:
        adv.append("yes_floor_with_no_ceiling_same_player")
    if max_stack >= 3:
        adv.append("same_side_stack_ge_3")
    return dict(n_legs=len(rows), n_units=len(by_unit), exp_miss=exp_miss,
                p_clean_indep=p_clean, p_le1_indep=p_le1, p_clean_pair=adj,
                pairs=counts, max_same_side_legs_on_unit=max_stack,
                advisories=adv, rule_blocks=blocks)
```

The stat tags in `PROP` are placeholders: the real series-to-class map lives in the gate and must be used instead. For game lines the ladder key also needs the team (two spread legs on opposite teams are not one ladder); the sketch leaves that out. The `jq` equivalents that produced sections 5 and 6 were executed and are in the scripts README.

Where it would attach (not edited): beside the gate's `legs_per_game` metric (`preplacement_gate.py:804-822`) and in the pre-bet audit output. A search of the gate for `per_player`, `same_player` and `legs_per_player` still returns nothing. Both reference files are unchanged since CLA-172 (4,060 and 1,281 lines, no uncommitted change at 3:13 AM PT Dec 27).

### 9.5 Promotion criteria (revised)

| Output | To the audit display | To an enforced rule |
|---|---|---|
| Ticket budget | **Met in replay** (413 tickets, 44 slates, every fifth within 5 points). Confirm on a forward log with true mids: 100 tickets on 15 slates, same test, plus `exp_miss ≤ 1.68` tickets at 60% or better on "at most one miss" | Brier beats the product of asks by 2 date-clustered SE on 300+ forward tickets. Today: 1.2 SE on clean, wrong sign on one-miss |
| Pair table | Each of `same_side`, `range`, `opp_side` keeps its sign at 2 SE on 10 further slates of quoted sides; and `*PROT` YES with NO ceiling reaches 15 placed dates with a negative sign | A replay of 300+ forward tickets in which `p_clean_pair` beats `p_clean_indep` by 2 SE. The `range` identity needs no statistical test, only a decision on whether hit probability outranks the price a maker gives for it |
| Inventory | Unit level, per sport-class with 150+ graded units on 20 slates: absolute z of 2 or less with `φ = max(1, dispersion)`, and dispersion under 1.5. Quotes must carry game state; size when available. Replaces "within 10%" | Not proposed: it is a count |
| `*PROT` YES shift | 15+ dates and 1,000+ legs (unchanged). Today: 8 dates, 723 legs | Brier gain of 0.001 or more at 2 SE on dates after Dec 26, and the gap shown net of the protection premium CLA-171 measured |
| Count features | Closed | |
| 95–98c efficiency | Shown as a number only | Not proposed |

## 10. Not verified, limits, and files

**Not verified**

- Displayed size ≥ 5: no file on disk records size or depth (tracker log, quote-log parquet footer and Round 549/550 extracts checked).
- Round 549 and 550 settlements were taken as published. I did not re-derive outcomes from the box scores; the rounds report a 1,265 of 1,265 match on their validation set.
- NO-side prices in the Round 550 slice are derived from the YES book (`1 − bid`, `1 − ask`), not logged directly.
- The Dec 26 holdout is one slate. Its standard errors are clustered by 21 games, and same-slate shocks are not captured.
- `*PROT` pair results rest on 5 to 6 dates in one week; their date-clustered errors are too small to trust.
- Ticket legs have no bid; "mid" for tickets is ask − 1c.
- "Clean" and "at most one miss" are counts of graded legs. They are not ticket profit: cash-outs, partial fills and the exact Protected Picks payout terms are not modelled.
- The pair-adjusted clean probability is a first-order formula and was not scored against outcomes (seven clean tickets cannot support it).
- NFL game lines (44 tight sides on 2 games) are in the definition table of section 3 and the inventory of section 7.2. They are not in the pair tables of section 5, which are NBA only.
- NCAAF and MLB have no new evidence here. MLB is out of season; NCAAF bowls were not on the Dec 26 slate in either source.
- The Python prototype was not run. `research/preflight/prebet_audit.py` was not opened.
- RFQ pricing of same-player pairs was not measured; research workers may not send RFQs.

**Files written** (under `research/claude_architect/reports/CLA-214_scripts/`)

| File | Content |
|---|---|
| `d26_trk.jsonl`, `d26_res.jsonl`, `d26.jsonl` | Dec 26 graded sides: tracker slice (1,265), quote-log remainder with derived NO sides (1,757), and the union with mid, width, band and class (3,022) |
| `panel2.jsonl` | CLA-172 tracker panel with Dec 26 outcomes filled (32,773 rows; 1,265 of 1,281 Dec 26 rows graded) |
| `tb.jsonl` | 413 priced tickets: legs, units, misses, unit misses, four survival forecasts, expected misses, stake |
| `README.md` | Field lists, the `jq` programs behind each section, check values and traps |
