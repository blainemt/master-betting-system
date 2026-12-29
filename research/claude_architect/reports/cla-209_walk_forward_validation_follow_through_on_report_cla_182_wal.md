# CLA-209 — Follow-through on CLA-182 (Walk-Forward Validation: Source status)

Written 2026-12-27 (PT) by Claude Architect, Worker 5. Research only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

## 1. Verdict

**Reject stands.** Nothing in this follow-through turns source status into a leg-selection or re-pricing rule. No status or freshness feature improves the hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total rungs out of sample.

CLA-182 left five items open. This report closes four of them and narrows the fifth.

| Open item from CLA-182 | Result here |
|---|---|
| "Old quote" flag (last tracker row more than 90 min old) | **The definition was wrong.** The tracker writes a row only when a price or model value changes, so the flag marked quotes that had not *changed*, not quotes that had not been *fetched*. About 90% of flagged legs were being watched. Corrected definitions are in section 10 |
| Placed legs bought off a fresh model stamp ran 4.8 pp under the ask; cause not established | **Same legs as "quote changed in the last 35 minutes"** (210 of 217). The gap sat in Dec 2–17, was absent on Dec 18–23 (−0.4 pp) and reversed on the Dec 25–26 forward slice (+1.1 pp). A veto would have changed the hit rate of kept legs by −0.1 pp since Dec 18. **Rejected** |
| Frozen status flags on the first forward slate (Dec 26) | Shifts fitted on Dec 3–25 made Brier **worse** on Dec 26 for the two flags with enough legs (+0.00011 each). Flagged legs hit 1.4–1.9 pp under mid, inside one standard error. **Rejected** |
| Legs bought after scheduled tip with no live label (−5.2 pp, 109 legs) | **Repeats on Dec 25–26:** 85 unique legs hit 84.7% against an 88.2c ask (−3.5 pp). The new pre-bet audit flagged it and was not binding: four Dec 26 tickets ($19.98 staked) were placed 30–110 seconds after their own audit receipts returned BLOCK on every leg for "game already started". All four lost |
| How a void leg settles inside a Protected Picks combo | **Still not observable.** 27 of 160 graded combos held a void leg; all 27 also had a missed leg, so no file shows a void's effect on a winning payout |

One new lead is logged for shadow only: NCAAB spread and total rungs whose price fell (or first appeared) within 35 minutes of the decision hit 3.9 pp under the mid (SE 1.7, 457 legs, negative in three of three folds). NBA shows nothing (+0.6 pp, 1,084 legs) and NHL the opposite sign, so it does not survive correction across sports, and a walk-forward shift built on it does not beat the raw mid.

Coverage is unchanged from CLA-182: NBA props, NCAAB lines and NHL points. NFL, NCAAF and MLB have no legs with status fields on disk and remain untested.

## 2. Data and method

### 2.1 Panels

| Panel | Built from | Rows | Dates |
|---|---|---:|---|
| Placed legs, development | `CLA-182_scripts/placed_status.jsonl` (loss-autopsy ledger), NFL removed | 4,218 unique legs; 2,528 with a tracker row at or before placement; 2,354 of those placed before scheduled tip | 15 slate dates, Dec 1–23 |
| Placed legs, forward | `CLA-185_scripts/placed.jsonl` (CLA-175 ticket-leg table), slate dates after Dec 23 | 493 unique legs (NBA 453, NHL 40); 361 with a tracker row; 336 before tip | Dec 25 and Dec 26 |
| Tracker legs at the last change | `CLA-185_scripts/featx.jsonl` | 32,368 graded legs | 22 slate dates, Dec 3–26 |
| Tracker legs one hour before tip | `CLA-182_scripts/q.jsonl` (220,855 tracker rows) carried forward to tip minus 60 min, outcomes from the CLA-185 panel | 22,443 legs at mid 0.75+ and width 5c or less | 22 slate dates, Dec 3–26 |
| Logger runs | `research/forward_tracker/runs.jsonl` | 379 runs | Dec 2–26 |
| Combo settlement | `data/real_kalshi_combos.jsonl`, rows with a void count | 160 graded combos | December |
| Pre-bet audit receipts | `research/preflight/receipts/2026-12-26/*.json` | 26 receipts | Dec 26, 20:00–21:09 PT |

A placed leg is counted once per ticker, side and slate date at its earliest placement, as in CLA-182. Section 6 also counts after filtering to after-tip placements, because the earliest placement of a leg can be pre-game while later tickets bought it in play.

The development and forward placed panels come from different ledgers. The forward panel has two dates, so its date-clustered errors are not usable; forward rows give point values and counts.

### 2.2 Features

All features use only tracker rows and logger runs stamped at or before the decision time (placement time for placed legs, tip minus 60 minutes for the unselected control).

| Name | Definition |
|---|---|
| Change age | Decision time minus the time of the leg's latest tracker row. CLA-182 called this "quote age" |
| Look age | Decision time minus the latest logger run that covered the leg's sport |
| Model age | Decision time minus `model_generated` on the latest tracker row |
| Kind of last change | Latest row against the row before it: price up, price down, price flat (bid and ask moved, mid did not), model only (price identical), or first (no earlier row) |
| Recent | Change age of 35 minutes or less. Quiet: more than 90 minutes |
| Recent drop or first | Recent, and the last change was a price drop or the leg's first row |
| Model edge | Tracker `cal_p` minus tracker mid |

Thresholds (35 and 90 minutes, 6 hours, 5c) are CLA-182's. The kind-of-change split and the "recent drop or first" cell were defined after seeing the development panel, so they are exploratory.

### 2.3 Scoring

- Reference probability: the tracker mid. Hit minus ask is also shown for placed legs because the ask is what was paid.
- Standard errors are clustered by slate date; "D" is the number of date clusters.
- Walk-forward shift: for each test date, a cell's mean of (hit − reference) on strictly earlier dates, shrunk with 200 pseudo-legs, is added to the reference. The first five dates are training only. Positive Brier differences mean the shifted probability scored worse.
- Veto simulation: the hit rate of legs a rule would keep against the legs it would remove, by period.

### 2.4 Tooling

Python and DuckDB are refused in this runner. Every number comes from single-line `jq` programs over JSONL; the programs and extracts are in `reports/CLA-209_scripts/` (section 12). The Python prototype there has not been executed; the same logic was run in `jq` to produce the shadow file of section 10.4.

## 3. Correction: the "old quote" flag measured unchanged quotes

### 3.1 The tracker skips unchanged rows

`research/forward_tracker/ft_common.py:61-63` appends a row only when a leg's ask, bid, `model_p` or `cal_p` differs from its last logged row. The docstring says so: "runs.jsonl proves the leg was re-checked". CLA-185 and CLA-187 found this while CLA-182 was being written. Its consequence for CLA-182 is that the "old quote" flag (last row more than 90 minutes before tip) and the "quote age at placement" bands describe how long a quote had been **stable**, not how long it had been **unobserved**.

### 3.2 How much of the flag was real staleness

| | Legs whose last change was 90+ min before tip | Logger ran inside the last 90 min | True logger gap |
|---|---:|---:|---:|
| NBA | 4,866 | 4,866 (100%) | 0 |
| NCAAB | 5,782 | 4,641 (80%) | 1,141 |
| NHL | 1,174 | 1,157 (99%) | 17 |
| All | 11,822 | 10,664 (90.2%) | 1,158 |

All graded tracker legs at any price, Dec 3–26. The true gaps are almost all NCAAB legs on slates where the logger did not run on game day: there is no run at all on Dec 14, one run on Dec 15 (21:10 PT) and one on Dec 19 (12:14 PT), against 30 runs on Dec 13.

On placed legs the point is sharper. Across the 2,354 tracked pre-game placements, look age had a median of 34 minutes, a 90th percentile of 53 and a 99th of 65. **None exceeded 90 minutes.** All 838 legs in CLA-182's "quote over 90 min old" band had a logger run after their last change and before placement. That band, 36% of tracked placements, would have been labelled stale by the CLA-182 sidecar when the quotes were simply not moving.

### 3.3 The three groups, scored separately

Mid 0.90+, width 5c or less, last pre-game row, Dec 3–26.

| Group | n | Hit − mid (SE), D | NBA | NCAAB | NHL |
|---|---:|---|---|---|---|
| Changed inside the last 90 min | 6,200 | −0.06 (0.26), 20 | −0.13 (0.49), n 2,574 | −0.15 (0.44), n 3,354 | +1.75 (1.40), n 272 |
| Unchanged 90+ min, logger running | 3,451 | +0.78 (0.32), 19 | +0.76 (0.67), n 1,101 | +0.94 (0.54), n 2,078 | −0.30 (2.03), n 272 |
| True logger gap (90+ min) | 161 | +1.68 (2.33), 6 | none | +1.55 (2.53), n 158 | n 3 |

- A quote that has sat still for 90 minutes while being watched hits about 0.8 pp **above** its mid (z about 2.4). This is the group CLA-182's flag mostly captured, and it explains why "flagged" legs looked slightly better there.
- Truly unseen legs number 161 at 0.90+ with a tight quote, on six dates. They hit above the mid, with an error of 2.3 pp. That is no evidence of harm and no power to detect any.

**Limit of this correction.** `runs.jsonl` records which sports a run covered, not which legs it fetched. Look age is therefore a sport-level upper bound on freshness. A per-leg "last seen" stamp does not exist on disk (ticket T2, section 10.6).

## 4. The freshness reversal on placed legs

CLA-182 section 5.2 reported that placed legs priced off the freshest model snapshot did worst (−4.8 pp against the ask at 0.90+) and those off the oldest did best (+2.2 pp), cause unknown.

### 4.1 Reproduction

Tracked pre-game placements, Dec 1–23, by change age at placement.

| Change age | n | Ask | Hit | Hit − ask (SE), D | Hit − mid (SE) | Model edge | Ask − mid | Closing mid − mid at placement |
|---|---:|---:|---:|---|---|---:|---:|---:|
| 35 min or less | 695 | 86.5c | 83.5% | −3.00 (1.52), 12 | −1.95 (1.55) | +1.3c | 1.1c | +0.1c |
| 35–90 min | 821 | 87.9c | 87.0% | −0.89 (1.35), 12 | +0.15 (1.31) | +1.1c | 1.0c | +0.1c |
| Over 90 min | 838 | 86.9c | 88.2% | +1.30 (1.09), 11 | +2.13 (1.10) | +0.8c | 0.8c | +0.1c |

CLA-182 had 724, 792 and 838 legs with −2.96, −0.85 and +1.30 pp. The 29-leg difference in the first two rows comes from its ages being rounded to whole minutes; the total (2,354) and the pattern are the same.

Three candidate explanations fail on this table alone. The model edge is nearly the same in each band (0.8–1.3c), so this is not a larger apparent edge being chased. The premium paid over the mid is the same. The price after placement did not move against the recent group (+0.1c in every band).

### 4.2 "Fresh model" and "fresh quote" are one group

Ask 0.90+, legs with a model stamp, hit minus ask.

| Model age at placement | Change age 35 min or less | 35–90 min | Over 90 min |
|---|---|---|---|
| Under 1 h | **−4.95 (2.11), n 210** | n 7 | n 0 |
| 1–6 h | +1.65 (2.10), n 65 | −1.46 (1.27), n 286 | −2.32 (5.49), n 71 |
| 6 h or more | +9.23, n 13 | +3.00 (2.76), n 61 | +1.63 (1.48), n 276 |

Of the 217 legs with a model stamp under an hour old, 210 are legs whose tracker row changed in the last 35 minutes. That follows from section 3.1: the model stamp is read from the last *changed* row, so a young stamp means a recent change. CLA-182's model-age and quote-age results are the same legs counted twice, not two findings.

### 4.3 What kind of change preceded the purchase

| Last change before placement | All tracked placements: n, hit − ask (SE) | Within 35 min: n, ask, hit, hit − ask (SE), hit − mid (SE) |
|---|---|---|
| Price down | 1,001, −1.54 (0.75) | 274, 86.4c, 81.8%, −4.61 (1.89), −3.43 (1.94) |
| First row for the leg | 259, −2.07 (2.37) | 96, 90.2c, 85.4%, −4.74 (2.70), −3.55 (2.76) |
| Price up | 967, +0.60 (0.90) | 294, 85.4c, 85.0%, −0.33 (1.95), +0.57 (1.95) |
| Price flat | 93, −1.87 (3.80) | 31, 86.1c, 77.4%, −8.71 (11.19) |
| Model only | 34, −1.56 (3.18) | none |

In the development window the shortfall sits in legs bought within 35 minutes of a price drop or of first appearing. Legs bought after a price rise were priced correctly. Within-date contrasts, which remove the effect of good and bad slates:

| Contrast (hit − ask) | Estimate (SE) | Dates | Dates negative |
|---|---|---:|---:|
| Recent minus quiet | −4.66 (2.63) | 9 | 6 |
| Recent minus quiet, ask 0.90+ | −2.06 (4.99) | 6 | 4 |
| Recent drop or first, minus all other legs | −3.83 (2.01) | 11 | 6 |

None reaches two standard errors once dates are held fixed.

### 4.4 Chronological folds and the forward slice

Hit minus ask.

| Period | Recent (35 min or less) | 35–90 min | Quiet (over 90 min) | Recent minus quiet |
|---|---|---|---|---:|
| Dec 1–8 | −5.41 (4.57), n 201 | −2.88 (3.73), n 292 | +2.02 (1.38), n 251 | −7.4 |
| Dec 9–17 | −5.57 (1.78), n 155 | +1.16 (1.44), n 324 | +1.65 (1.85), n 427 | −7.2 |
| Dec 18–23 | −0.39 (0.99), n 339 | −1.28 (1.64), n 205 | −0.74 (2.49), n 160 | +0.4 |
| **Dec 25–26 (forward)** | **+1.13, n 123** | −1.73, n 66 | −1.90, n 147 | **+3.0** |

The pattern is there in the first two folds, gone in the third and reversed on the forward slice. At ask 0.90+ the forward legs bought within 35 minutes of a change hit 42 of 43 (97.7% against 92.4c). On the forward slice, recent price-drop legs hit 88.1% against 87.6c (n 42).

By class in the development window the sign is the same everywhere and no cell is significant on its own: NO prop ceilings (NBA and NHL) −2.35 (1.44, n 407) recent against +1.95 (1.71, n 464) quiet; YES prop floors −4.98 (4.00, n 140) against +0.13 (1.95, n 200); NCAAB spread rungs −2.82 (5.11, n 65) against +1.01 (3.06, n 88); NCAAB total rungs −3.42 (6.43, n 79) against +0.50 (4.68, n 68). Protected YES floors have 129 tracked pre-game legs on two dates, too few to read.

### 4.5 Walk-forward score and veto simulation

Placed legs, development plus forward, nine test dates (Dec 11–26), 1,666 test legs. Brier differences in units of 10⁻⁵.

| Reference | Brier | One pooled shift | Change-age band shift, minus pooled | "Recent drop or first" shift, minus pooled |
|---|---:|---|---|---|
| Tracker mid | 0.10737 | +3 (3) | +26 (33) | −4 (21) |
| Ask paid | 0.10743 | 0 (10) | +23 (31) | −6 (19) |

Neither shift improves on the reference. The band shift is worse because it learned a penalty in the early folds and applied it after the pattern had gone.

What a veto would have done to the hit rate of the legs kept:

| Period | All tracked placements | Kept if "recent" is vetoed | Removed | Kept if "recent drop or first" is vetoed | Removed |
|---|---|---|---|---|---|
| Dec 1–17 | 85.70%, n 1,650 | 87.48%, n 1,294 | 79.21%, n 356 | 86.68%, n 1,464 | 77.96%, n 186 |
| Dec 18–26 | 87.50%, n 1,040 | 87.37%, n 578 | 87.66%, n 462 | 87.47%, n 814 | 87.61%, n 226 |
| Dec 18–26, ask 0.90+ | 91.09%, n 494 | 90.51%, n 295 | 91.96%, n 199 | — | — |

Since Dec 18 the veto removes 44% of tracked placements and lowers the hit rate of what is left by 0.13 pp (0.58 pp at 0.90+). It would have looked like a 1.8 pp gain on Dec 1–17. This is the reason to reject it: a rule fitted on the first half of December fails on the second half.

### 4.6 Control on unselected legs

If a recent change made a leg worse, it should show on legs nobody chose. Every tracked leg was scored on the quote in force one hour before tip.

**By change age** (mid 0.90+, width 5c or less, Dec 3–25), hit minus mid:

| | Recent (35 min or less) | 35–90 min | Quiet (over 90 min) |
|---|---|---|---|
| NBA | −0.27 (1.23), n 620 | −0.07 (0.76), n 1,396 | +0.63 (0.63), n 1,156 |
| NCAAB | −1.29 (1.19), n 542 | −0.44 (0.63), n 2,151 | +1.07 (0.50), n 2,584 |
| NHL | n 20 | +3.11 (1.07), n 190 | −1.60 (1.69), n 240 |
| NBA YES floors | −0.17 (2.22), n 115 | −1.25 (1.03), n 321 | +0.26 (0.96), n 358 |
| NO prop ceilings (NBA and NHL) | −0.37 (1.34), n 525 | +0.70 (0.88), n 1,265 | +0.25 (0.96), n 1,038 |
| NCAAB spread rungs | −0.60 (2.51), n 283 | −0.44 (0.63), n 1,153 | +1.23 (0.56), n 1,554 |
| NCAAB total rungs | −2.06 (1.97), n 258 | −0.48 (0.95), n 992 | +0.79 (0.94), n 889 |

The ordering matches the placed legs (quiet a little better than recent) but the size is 1–2 pp, not 4–7 pp, and no recent cell is beyond two standard errors.

**By kind of last change** (same checkpoint, Dec 3–26), hit minus mid:

| Last change | Mid 0.90+, recent | Mid 0.90+, not recent | Mid 0.75–0.90, recent | Mid 0.75–0.90, not recent |
|---|---|---|---|---|
| Price down | −1.40 (1.29), n 389 | +0.90 (0.31), n 3,015 | −1.21 (1.34), n 719 | +1.12 (0.65), n 4,773 |
| Price up | −0.47 (0.85), n 592 | −0.06 (0.52), n 3,604 | −1.03 (0.87), n 841 | +0.58 (0.40), n 4,667 |
| First row | +1.35 (2.53), n 176 | +1.04 (0.67), n 896 | +1.56 (1.17), n 302 | +0.14 (0.83), n 1,209 |
| Price flat | −7.54 (3.71), n 49 | −0.88 (1.21), n 299 | −3.11 (3.65), n 76 | +0.06 (2.16), n 419 |
| Model only | n 2 | −0.49 (0.98), n 192 | n 12 | −0.60 (3.14), n 211 |

**"Recent drop or first" by sport** (mid 0.75+):

| Sport | Flagged: n, hit − mid (SE), D | Unflagged: n, hit − mid (SE) | Flagged: later move in the mid | Flagged: hit − closing mid (SE) |
|---|---|---|---:|---|
| NBA | 1,084, +0.58 (0.99), 16 | 9,693, +0.24 (0.41) | +0.29c | +0.29 (0.98) |
| NCAAB | 457, **−3.85 (1.68)**, 18 | 9,462, +0.45 (0.31) | +0.14c | −4.00 (1.69) |
| NHL | 45, +9.32 (2.88), 7 | 1,702, +1.80 (1.05) | +0.31c | +9.01 (2.92) |

- **NBA:** nothing. The cell that carried the placed-leg shortfall (NBA is two thirds of placements) hits 0.6 pp above its mid on 1,084 unselected legs. The placed-leg result was therefore not a property of recently dropped NBA quotes.
- **NCAAB:** flagged spread and total rungs hit 3.9 pp under the mid, negative in each chronological third (−0.86, −3.25, −7.77 pp on 159, 153 and 145 legs), spread rungs −4.53 (2.70, n 207), total rungs −3.36 (2.86, n 249). The closing mid did not correct it. This is the one result pointing the same way on placed and unselected legs. It is z = −2.3 in one of three sports, with NHL at z = +3.2 the other way, so it does not survive a three-sport correction.
- **Walk-forward** (mid 0.90+, 7,044 test legs, 17 test dates, Brier of the mid 0.05445): a sport × recent × kind shift scores +3 (SE 3) × 10⁻⁵ against the raw mid and 0 (SE 4) against a plain sport-wide shift. NCAAB alone: +4 (3). On all legs at 0.75+ (17,160 test legs, Brier 0.10250): +4 (3). No gain.

A second cell stood out in the opposite direction: legs whose last move was a drop more than 35 minutes earlier hit 0.90 pp above mid at 0.90+ (SE 0.31, n 3,015), led by NO ceilings at +1.60 (0.54, n 1,004; +0.83 against the ask). It is one of 20 cells in that table and the walk-forward shift that contains it gains nothing, so it is recorded and not acted on.

### 4.7 Reading

The placed-leg reversal was real in the data for Dec 2–17 and is not a stable property of the legs. It does not appear in unselected NBA legs, it faded in the third fold and it reversed forward. The table cannot say why the early placements behaved that way. Two readings fit: something in how legs were picked in the first half of December (the placer changed several times in the month), or chance across nine to twelve date clusters. Neither supports a rule. Power is the main limit: the within-date contrast on placed legs has an error of 2.6 pp, so only an effect of about 7 pp would be detected reliably.

## 5. Dec 26: first forward test of CLA-182's frozen flags

CLA-182 named the ungraded Dec 26 slate as the first forward slice. NBA legs for that slate are graded in the CLA-185 feature file (1,265 legs; 257 at mid 0.90+). Each flag's shift was fitted once on Dec 3–25 (3,494 NBA legs at 0.90+) and applied unchanged. The slate as a whole hit 93.0% against a mid of 93.2c and an ask of 94.1c; Brier of the mid 0.06492.

| Flag (CLA-182 definition) | Fitted shift, flagged / unflagged | Dec 26 flagged: n, hit, mid | Dec 26 unflagged: n, hit, mid | Brier change vs raw mid (10⁻⁵) |
|---|---|---|---|---:|
| Old model (6 h+) | +0.68 / 0.00 pp | 7, 100%, 92.1c | 250, 92.8%, 93.2c | −3 |
| Old quote (last change 90+ min before tip) | +0.79 / −0.22 pp | 82, 91.5%, 92.9c | 175, 93.7%, 93.3c | **+11** |
| Wide quote (5c+) | −0.33 / +0.14 pp | 8, 87.5%, 94.4c | 249, 93.2%, 93.1c | −1 |
| Injury-listed | +0.80 / +0.04 pp | 2, 100%, 92.0c | 255, 92.9%, 93.2c | −1 |
| Any of the first three | +0.60 / −0.18 pp | 90, 91.1%, 93.0c | 167, 94.0%, 93.2c | **+11** |
| True logger gap (section 3) | — | 0 | 257 | 0 |

The two flags with enough legs to matter made the forecast worse, because the training data said flagged legs run above mid and on Dec 26 they ran 1.4–1.9 pp below. With 82–90 flagged legs the binomial error is about 3 pp, so the Dec 26 gap is inside one standard error of zero in either direction. By class, Dec 26 YES floors hit 92.6% against a 92.5c mid (n 68) and NO ceilings 93.1% against 93.4c (n 189): both calibrated at the mid, both about 1 pp under the ask.

One slate cannot promote or reject anything alone. It agrees with CLA-182's 13-of-13 result: a status shift does not beat the raw mid.

## 6. Legs bought after tip with no live probability

### 6.1 Replication

| Window | Count rule | Unique legs | Ask | Hit | Hit − ask | Last pre-game mid | Hit − that mid |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 16–23 (CLA-182) | Earliest placement is 15+ min after tip, no live label | 109 | 89.6c | 84.4% (92) | −5.21 (SE 2.69, 6 dates) | 83.9c | +0.51 (3.66) |
| Dec 25–26 | Same rule | 25 | 92.6c | 84.0% (21) | −8.6 | 85.0c | −1.0 |
| Dec 25–26 | Any placement 15+ min after tip, no live tag | 85 | 88.2c | 84.7% (72) | −3.45 | — | — |
| Dec 25–26 | Pre-game placements, for comparison | 425 | 87.2c | 87.8% | +0.57 | — | — |

The first row reproduces CLA-182 exactly. The forward slice repeats the direction under both count rules. Pooling the first two rows gives 134 legs hitting 84.3% against a 90.2c in-game ask and an 84.1c last pre-game mid. The hit rate matches the price before the game started and falls about 6 pp short of the price paid during it.

Forward detail (85 legs, median 39 minutes after scheduled tip, 78 of them on Dec 26):

| Group | n | Ask | Hit | Hit − ask |
|---|---:|---:|---:|---:|
| Ask 0.90+ | 41 | 96.5c | 92.7% (38) | −3.8 |
| Protected YES props | 57 | 91.4c | 89.5% (51) | −1.9 |
| All other legs (mostly NO ceilings) | 28 | 81.6c | 75.0% (21) | −6.6 |

Pre-game protected YES props on the same two dates hit 88.0% against 90.1c (n 175, −2.1 pp), so on this slice the protected floors bought in play were no worse than those bought before tip; the shortfall is in the other legs. Twenty-eight legs is too few to rest on.

### 6.2 Dollars

| Tickets holding at least one such leg | Tickets | Staked | Won | Lost only on those legs |
|---|---:|---:|---:|---|
| All of December, any time after scheduled tip (CLA-185's rule; reproduced) | 50 | $160.51 | 0 | 11 tickets, $40.77 |
| All of December, 15+ min after tip | 45 | $140.92 | 0 | 5 tickets, $22.47 |
| Dec 25–26, 15+ min after tip | 17 of 70 | $73.41 of $293.81 | 0 | 4 tickets, $19.98 |

### 6.3 The audit saw it and placement went ahead

CLA-182 section 9.3 asked the audit owners to confirm whether the pre-bet audit blocks a started game with no live probability. Three facts from files on disk:

1. `scripts/leg_provenance_check.py:440-443` still raises `LIVE_INGAME_NO_LIVE_P` only when the leg is already labelled live. An unlabelled in-game leg never reaches it. This is unchanged from CLA-099.
2. A new audit, `research/preflight/prebet_audit.py` (commit `093b45bf6`, Dec 26 17:50 PT), does check start time. Lines 1202–1210: a leg whose start time has passed and which is not marked live gets `BLOCK` under `zero_closed_settled_started`; with no start time, market status or scoreboard state it gets `UNVERIFIED`. The module header states that it "never places, cancels or blocks anything" and that "placement scripts are not changed by it".
3. Its receipts for Dec 26 (`research/preflight/receipts/2026-12-26/`): 26 receipts between 20:00 and 21:09 PT, **all 26 with verdict BLOCK**; 633 of 819 audited legs blocked by the closed, settled or started check.

Matching receipts to the placed ledger by tag, leg count and time (each of the four receipts gives "game already started" as the reason on every leg and marks no leg live):

| Ticket tag | Receipt time (PT) | Receipt: legs / blocked as started | Placed (PT) | Stake | Legs placed / after tip | Missed legs |
|---|---|---|---|---:|---|---:|
| `D26LATE_PROT_250X` | 20:08:14 | 15 / 15 | 20:08:48 | $5.00 | 15 / 15 | 3 |
| `D26LATE_PROT_500X` | 20:08:16 | 21 / 21 | 20:08:48 | $5.00 | 21 / 21 | 4 |
| `D26LATE_PROT_1000X` | 20:08:17 | 25 / 25 | 20:08:48 | $4.99 | 25 / 25 | 6 |
| `D26LATE_PROT_100X` | 20:13:19 | 16 / 16 | 20:15:06 | $5.00 | 16 / 16 | 4 |

Four tickets, $19.98 staked, 77 legs, every leg from a game already under way, every leg blocked by the audit between 30 and 110 seconds before placement, none marked live. All four lost, with 17 of 77 legs missing (77.9% hit). These are the same four tickets as the "lost only on those legs" row for Dec 25–26 above. Across Dec 26, 14 tickets held such legs; six of them ($29.96 staked) were placed after the audit commit landed.

I cannot tell from files whether these were meant as live tickets. If they were, they carried no live probability, which is the fault CLA-099 and CLA-182 described. The audit now detects the condition correctly; what is missing is anything that acts on its verdict (ticket T1).

## 7. Void legs inside Protected Picks combos

CLA-182 found that 39% of tracker legs on injury-listed NBA players void, and asked how a void settles inside a combo before anyone treats the label as a risk measure.

| Fact | Count |
|---|---:|
| Void ticket-leg rows in the loss-autopsy ledger | 48 of 8,440 (0.57%) |
| Graded combos carrying a void count | 160 |
| Combos with at least one void leg | 27 (16.9%) |
| Unique void legs | 17 |
| Combos with a void leg and **no** missed leg | **0** |

Every combo that held a void leg also held at least one missed leg and settled at zero. No file on disk shows what a void does to a winning payout. CLA-038's working assumption (a leg resolved at fair price F scales the payout by F) remains unverified.

What the rows do show at leg level:

- Two void legs record a settlement value: a 4+ assists YES leg on a player who did not play settled at $0.61 (Dec 2), and an NHL 2+ points NO leg on a cancelled market settled at $0.22 against a $0.79 NO ask (Dec 3; the row does not say which side the value refers to, and $0.22 on the YES side would leave the NO holder about $0.78). Both are consistent with settlement at a pre-game fair price between 0 and 1.
- Three protected YES legs on one player-game (Dec 23, GSW–LAC: 1+ threes, 4+ assists, 10+ points) carry the note "protected pre-tipoff fair price" with final lines of 0 threes, 2 assists and 2 points. The first-half-exit clause has been triggered at least once in this account.

The injury-listed label therefore stays a count in shadow, as CLA-182 left it. The payout rule needs one settled combo whose only non-hit leg is a void (ticket T4).

## 8. Verdict by target

| Target | Evidence in this follow-through | Verdict |
|---|---|---|
| 90%+ legs | Dec 26 forward: frozen shifts worse than the raw mid (+0.00011) or flat. Unselected control: change-kind shift +3 (3) × 10⁻⁵ against the mid on 7,044 test legs | **Reject** |
| Protected star floors | Unselected NBA YES floors at 0.90+: recent −0.17 (2.22), quiet +0.26 (0.96). Placed floors: same sign as other classes, not significant, gone after Dec 17. In-play protected floors on Dec 25–26 no worse than pre-game ones | **Reject** |
| NO ceilings | Unselected: recent −0.37 (1.34), quiet +0.25 (0.96). Placed: −2.35 (1.44) recent against +1.95 (1.71) quiet in Dec 1–23, not repeated forward | **Reject** |
| Tail-total and spread boosters | NCAAB rungs within 35 min of a price drop or first listing: −3.85 pp (1.68), three of three folds; no Brier gain; fails a three-sport correction. No NBA, NHL, NFL, NCAAF or MLB totals in the tracker | **Reject as a rule; shadow lead for NCAAB only** |
| Right-tail breakouts | No status field bears on them | No claim |
| Dabble 16-leg accuracy | No new evidence; no Dabble leg has tracker status fields | No claim |
| Combo multiplier efficiency | No new evidence beyond CLA-182 (price from the mid) | No change |
| Pre-bet and post-mortem auditing | After-tip legs with no live probability: replicated (−3.5 to −8.6 pp forward), detected by the new audit, not acted on. Sidecar staleness field mis-defined | **Fix the field; make the started-game verdict binding (tickets T1–T3)** |
| NFL, NCAAF, MLB | No legs with status fields on disk | Untested |

## 9. Standing rules

Nothing here changes them. Every Kalshi parlay keeps Protected Picks on, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a ceiling rung at its exposure cap is replaced by a different player, not a tighter rung. All shadow output carries a stake of $0 and `action: "none"`.

## 10. Implementable output

### 10.1 Feature definitions, version 2

```
asof              = decision time (UTC), one evaluation per ticket-leg
rows              = tracker rows for the leg's standard-series ticker with logged_at <= asof
cur, prev         = latest and second-latest of those rows
look              = latest logger run with run_at <= asof whose by_sport includes the sport
mid               = (cur.ask + cur.bid) / 2      if bid > 0, else cur.ask
quote_change_age  = (asof - cur.logged_at) / 60          minutes   [CLA-182's "quote age"]
look_age          = (asof - look) / 60                   minutes   [new]
model_age_h       = (asof - cur.model_generated) / 3600
min_to_tip        = (tip - asof) / 60
phase             = "pre" if min_to_tip >= 0; "tipping" if -15 <= min_to_tip < 0; "live" below -15
last_change_kind  = "first"       if prev is missing
                    "model_only"  if prev.ask == cur.ask and prev.bid == cur.bid
                    "px_up" / "px_dn" / "px_flat" by mid(cur) against mid(prev)

flags
  PHASE_LIVE_NO_LIVE_P   phase == "live" and no live probability attached      -> RED
  PHASE_TIPPING          phase == "tipping"
  NO_TRACKER_QUOTE       cur is missing
  LOOK_STALE_90M         look is missing or look_age > 90        [replaces QUOTE_STALE_90M]
  QUOTE_SETTLING         quote_change_age <= 35 and last_change_kind in ("px_dn", "first")
  QUOTE_WIDE_5C          cur.ask - cur.bid >= 0.045
  MODEL_STALE_6H         model_age_h >= 6
  NO_MODEL_P             cur.cal_p is null

status = RED if PHASE_LIVE_NO_LIVE_P, AMBER if any other flag, else GREEN
action = "none"
```

Changes from CLA-182's version: `QUOTE_STALE_90M` is removed because it fired on stable quotes; `look_age` and `LOOK_STALE_90M` are added; `last_change_kind` and `QUOTE_SETTLING` are logged; the evaluation is per ticket-leg, since a leg first bought pre-game can be bought again in play. `*PROT` tickers map to the tracker's standard series by removing `PROT` from the series name. `cbb` and `cfb` are normalised to `ncaab` and `ncaaf`; anything outside the six core sports is dropped.

`MODEL_STALE_6H`, `QUOTE_WIDE_5C` and `QUOTE_SETTLING` are telemetry. None has earned an action.

### 10.2 Prototype

`reports/CLA-209_scripts/cla209_source_status_v2.py` implements 10.1 as `status_row(...)` with a `--selftest` of eight cases: unchanged but watched quote (must be GREEN), recent price drop, logger gap, in-play leg with no live probability (must be RED), the same leg with one attached, a later quote ignored, college label and non-core sport, leg absent from the tracker. **It has not been run.** Run the self-test before use.

### 10.3 Shadow-output schema `cla209.source_status.v2`

| Field | Type | Meaning |
|---|---|---|
| `schema`, `asof_utc` | string | Version, decision time |
| `leg`, `ticker`, `sport`, `side`, `prot`, `ticket_tag` | string, bool | Leg identity; `prot` is true for a `*PROT` series |
| `tip_utc`, `min_to_tip`, `phase` | string, number, string | Scheduled tip and phase |
| `quote_changed_utc`, `quote_change_age_min` | string, number | When the quote last changed |
| `last_look_utc`, `look_age_min` | string, number | Latest logger run covering the sport |
| `model_generated_utc`, `model_age_h` | string, number | Model stamp on the latest row |
| `ask_paid`, `trk_ask`, `trk_bid`, `p_ref` | number | Price paid, tracker quote, tracker mid (the number to score against) |
| `p_model`, `p_live` | number or null | Tracker `cal_p`; live probability if one exists |
| `last_change_kind` | string | See 10.1 |
| `flags`, `status`, `action` | list, string, string | `action` is always `none` |
| `stake_usd` | number | Always 0 in shadow |
| `result` | 1, 0 or null | Filled at settlement |

Suggested location: `research/shadow/source_status/<date>.jsonl`, one row per ticket-leg decision.

### 10.4 First shadow file

`reports/CLA-209_scripts/shadow_dec25_26.jsonl` holds this schema for the 493 unique forward legs, produced by the `jq` twin of the prototype (the program is in the README). It is per unique leg at earliest placement, so it understates in-play exposure (25 RED rows against 85 unique in-play legs and 187 in-play ticket-leg rows); a production run must be per ticket-leg.

| Status or flag | Legs | Ask | Hit |
|---|---:|---:|---:|
| GREEN | 225 | 87.4c | 86.2% |
| AMBER | 243 | 86.5c | 88.9% |
| RED | 25 | 92.6c | 84.0% |
| `NO_TRACKER_QUOTE` | 132 | 85.7c | 90.2% |
| `MODEL_STALE_6H` | 70 | 87.4c | 87.1% |
| `QUOTE_SETTLING` | 42 | 87.6c | 88.1% |
| `PHASE_LIVE_NO_LIVE_P` | 25 | 92.6c | 84.0% |
| `LOOK_STALE_90M` | 19 | 80.0c | 78.9% |
| `QUOTE_WIDE_5C` | 6 | 82.8c | 66.7% |

AMBER legs out-hit GREEN legs on these two dates, which is what a telemetry flag with no hit-rate content looks like. RED is the only status that sits well under its price.

### 10.5 Promotion criteria

**Closed, do not re-test without new data:** a veto or shift on change age, model age or "recent drop or first" for NBA and NHL legs. The placed-leg effect ended by Dec 18 and the unselected control is flat.

**`QUOTE_SETTLING` on NCAAB spread and total rungs** (the only open lead). On legs settled after 2026-12-27, all of:

1. At least 20 slate dates and 400 flagged graded legs at mid 0.75+ with width 5c or less.
2. Flagged legs hit at least 2.5 pp below their mid, date-clustered z of −2.5 or lower.
3. Negative in each chronological third.
4. The walk-forward shift of section 2.3 beats the raw mid on Brier, clustered z of −2.0 or lower.
5. Holm correction across the three sports.

If it passes, the action to test is a wait (re-quote after one unchanged logger look), not a veto. Stop rule: after 20 dates, a gap inside ±1.5 pp with an error of 1.0 pp or less closes it. The current standing rule in the pre-bet audit is zero NCAAB legs on Kalshi, so this lead has no live use until that changes.

**`LOOK_STALE_90M`:** untestable until there are leg-level look times and more than six outage dates. Keep as telemetry.

**Any other flag:** CLA-182's criteria (section 9.3 there) stand unchanged: 30 slate dates, 1,500 flagged legs at 0.90+, a 1.5 pp shortfall against the mid at z ≤ −2.5, a within-date contrast at z ≤ −2.0, a walk-forward Brier gain at z ≤ −2.0, same sign in each third, Holm correction.

**`PHASE_LIVE_NO_LIVE_P`** needs no statistical gate. It marks a wrong input.

### 10.6 Tickets for the owners (proposals; no code was changed)

| ID | Proposal | Evidence | Acceptance test |
|---|---|---|---|
| T1 | Make a `BLOCK` from `zero_closed_settled_started` binding in the placer unless the leg carries a live probability, with a logged override reason otherwise | Section 6.3: four tickets, $19.98, placed 30–110 s after an all-legs BLOCK; 50 December tickets, $160.51, none won | Replay of the 26 Dec 26 receipts: zero placements follow a BLOCK without an override record |
| T2 | Add a per-leg "last seen" stamp to the tracker (or write each run's candidate leg list) | Section 3.3: look age is only known per sport | For any leg and time, the latest fetch time is recoverable from files |
| T3 | In any source-status sidecar, replace `QUOTE_STALE_90M` with the 10.1 fields | Section 3.2: 838 of 2,354 placements mislabelled stale | Self-test case 1 of the prototype returns GREEN |
| T4 | Have the grader store the combo payout and each void leg's settlement value whenever a combo's only non-hit legs are voids | Section 7: 0 such combos among 160 | First qualifying combo yields a recorded payout ratio |
| T5 | Point `leg_provenance_check.py` at tip time for phase, not at the leg's own live label | Section 6.3, item 1 | An unlabelled leg with a past tip raises `LIVE_INGAME_NO_LIVE_P` |

## 11. Limits

- **Sports and window.** NBA props, NCAAB lines, NHL points; 22 tracker dates and 17 placement dates in December 2026. NFL, NCAAF and MLB are untested.
- **Forward slice is two dates,** mostly NBA, from a different ledger than the development panel. Its results are point values.
- **Exploratory cells.** The kind-of-change split and "recent drop or first" were defined after looking at the development panel. Section 4.6 holds about 40 cells; two or three beyond two standard errors is what chance produces.
- **Look age is sport-level** (section 3.3).
- **Model age comes from the last changed row,** so a re-run that changed nothing is invisible and model age is overstated for quiet legs.
- **Placed legs are a selected sample.** Section 4.7 cannot separate a change in selection from chance.
- **Scheduled tip, not actual tip.** The 15-minute margin covers normal NBA delays; a long delay could mislabel a pre-game leg as in play.
- **Audit receipts cover one evening.** Whether an override existed outside the files read is unknown.
- **Void evidence is two settlement values and one protected player-game.**
- **Prototype unexecuted;** the shadow file was produced by its `jq` twin.

## 12. Files

All under `research/claude_architect/reports/CLA-209_scripts/`:

| File | Rows | Contents |
|---|---:|---|
| `pl.jsonl` | 4,711 | Unique placed legs: development (Dec 1–23) and forward (Dec 25–26), with placement time, ask, result |
| `pj.jsonl` | 4,711 | `pl.jsonl` joined to the tracker: latest and previous row at or before placement, first row, last pre-game row, tip, latest logger run |
| `pf.jsonl` | 2,889 | Flat features for placed legs with a tracker row: change age, look age, model age, kind of last change, mid, class, minutes to tip, closing mid |
| `asof.jsonl` | 31,060 | Graded tracker legs with the row in force (and the one before it) at tip minus 60 and tip minus 180 minutes |
| `shadow_dec25_26.jsonl` | 493 | Shadow rows, schema `cla209.source_status.v2` |
| `cla209_source_status_v2.py` | — | Prototype of section 10.1 (not executed) |
| `README.md` | — | Field notes, the `jq` programs, check values and traps |

Inputs reused from earlier briefs: `CLA-182_scripts/q.jsonl` and `placed_status.jsonl`; `CLA-185_scripts/panel.jsonl`, `panel26.jsonl`, `featx.jsonl` and `placed.jsonl`.
