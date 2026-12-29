# CLA-179 — Walk-forward validation of GB-145 section 4, "Blueprint: all-sport booster engine"

Claude Architect, Worker 7. Written Dec 27 2026, 1:17–1:45 AM PT.
Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145), section 4.
Research only. No database, network, order, RFQ or production file was touched. Stakes in this report are in dollars; every rule proposed here starts in shadow at $0.00.

## 0. Verdict

**Reject the blueprint as written as a hit-rate or calibration upgrade. Promote three narrower rules to shadow.** The blueprint's class list does not separate good 90c+ legs from bad ones, its per-sport veto filters do not improve any tail-total forecast, and its flagship booster (NHL NO Over 9.5) is priced at its base rate. What does hold up out of sample is narrower: a track-record gate, an NBA role-lock tag on NO ceilings, and pricing `*PROT` YES floors off the standard twin instead of the `*PROT` ask.

| Blueprint item | Walk-forward evidence | Verdict |
|---|---|---|
| 1. Independent tail totals and alt spreads | Line-relative tail tables are calibrated within 2 points in all five sports with history (NBA, NFL, NHL, NCAAB, MLB). On real asks there are only 204 placed legs at 90c+ outside NCAAB: 191 hit (93.6%) against a 92.4c mean ask. | **Shadow only.** Too few priced legs to pass any gate. |
| 1a. Per-sport veto filters (goalie, xG, referees, pace, wind) | Brier score with the filter features against without: NHL 0.0668 / 0.0667, NBA 0.0311 / 0.0310, NFL 0.0474 / 0.0474. The NBA overtime-trap veto splits 95.3% against 95.7%. | **Reject.** Only the closing line itself is worth conditioning on. |
| 2. Role-locked structural NO ceilings | NBA tracked NO legs at 90c+: role-locked 94.3% hit (n 1,221) against 91.0% for the rest (n 1,962). Against the ask the gap is +2.2 points (z 1.8), and +0.7 (z 0.8) on quotes 5c wide or less. NHL depth-role lock: 89.5% against a 93.0c ask (n 220). | **NBA: shadow tag. NHL: reject.** |
| 3. Live cushion scanner | Not re-run. CLA-124 found cushion states hit 99.6–100% and are quoted at 99.8–99.9c. | **Reject as a booster** (zero lift). Keep as a safety check. |
| 4. RFQ haircut map | A price measurement, not a hit-rate rule; it has no outcome to validate. Realized hit ÷ ask × credit is 0.996–1.008 for independent prop NO legs and 0.943 for `*PROT` YES. | **Keep measuring.** Not a promotion candidate. |
| 5. Game-script stacking | Two rungs of the same player miss together 3.7 times as often as independence predicts (9 pairs against 2.4). Different players in one game: 1.2 times (52 against 42.4, about 1.3 standard errors). Different games: 0.91. | **No hit-rate case for stacking.** Ban same-player rungs; keep one booster per game as the default. |
| 6. Integration (`*PROT` on YES props, vetted boosters, no NCAAB, Dabble 16 legs) | A walk-forward "vetted" gate lifted hit rate from 91.8% to 93.3% and hit-minus-ask by 1.7 points (z 1.65), with the same sign in all four periods, including Dec 26 (49 of 50). Nearly all of that comes from what it rejects: `*PROT` YES at 90–95c (85.3% hit against 92.4c) and NCAAB totals. | **Shadow gate plus `*PROT` re-pricing.** NCAAB exclusion supported. |

Three numbers carry the decision:

- **Class membership does not calibrate.** Adding a walk-forward class shift to the ask leaves the Brier score at 0.0697 on 3,179 placed legs (0.06967 against 0.06970).
- **The gate works by exclusion.** With `*PROT` YES and NCAAB legs removed from the comparison, vetted legs run +0.4 points against their ask and the rest −0.1 (difference 0.5, z 0.5).
- **`*PROT` YES floors are the largest leak.** Standing rules keep `*PROT` mandatory on every YES player prop, so the fix is pricing, not removal. On placed tickets they produced 146 misses against 95 priced in.

Dollar reading, at a $5.00 stake on a six-leg ticket paid at the posted product of asks: six vetted legs return $5.13 in expectation (range $4.90–$5.36 at one standard error); six non-vetted legs return $4.60; six `*PROT` YES legs at 90–95c return $3.11.

## 1. What was tested

### 1.1 Turning the blueprint into testable rules

Section 4 of GB-145 is a design, not a model, so it has no forecasts to score directly. I mapped each item to a rule that can be applied on a date using only earlier dates.

| Rule | Definition | Tests item |
|---|---|---|
| P0 | Every placed leg at ask 0.90–0.99 in the six core sports | baseline |
| P1 | Static blueprint classes: `*PROT` YES prop, prop NO, total YES, total NO, spread NO. Excludes standard YES props, spread YES, moneylines, all NCAAB | 1, 2, 6 |
| P2 | P1, and the leg's class × sport cell must be "vetted" on earlier dates: at least 60 graded legs at 90c+ on at least 4 dates, with mean (hit − ask) of −1.5 points or better | 6 ("vetted boosters") |
| P3 | Probability = ask + shrunk class shift from earlier dates, weight n / (n + 100) | calibration |
| Role lock | CLA-074 as-of role classes A and B (rate from the player's previous 20 games) on NBA NO legs | 2 |
| Veto filters | Feature-conditioned tail prediction `p1` against pooled line-relative `p0`, from the CLA-084, CLA-085 and CLA-086 walk-forward files | 1 |

The P2 thresholds (60 legs, 4 dates, −1.5 points) were fixed before the first run. A 16-cell grid around them is in section 2.1.

### 1.2 Data

All inputs are JSONL extracts built by earlier briefs from repo files. No parquet or database was read.

| Panel | Source file | Rows used | Dates |
|---|---|---|---|
| Placed, unique settled contracts | `CLA-171_scripts/plc_cls.jsonl` + `dec26_legs.jsonl` | 3,179 at ask 0.90–0.99 (181 on Dec 26) | Oct 21 – Dec 26, 41 slates |
| Tracked, last pre-tip quote | `CLA-172_scripts/panel.jsonl` | 9,547 NBA prop legs at 80c+; 1,449 NHL points NO legs | Dec 3 – 25 |
| Tickets | `CLA-101_scripts/tickets.jsonl` | 322 tickets with every leg priced and graded, 10,376 ticket-legs, $490.51 staked | to Dec 25 |
| Tail legs, line-relative | `CLA-085_scripts/nba_wf_legs.jsonl`, `ncaab_wf_legs.jsonl`; `CLA-086_scripts/nfl_wf_legs.jsonl`, `mlb_wf_legs.jsonl`; `CLA-084_scripts/wf_lr.jsonl` | 147 NBA, 1,630 NCAAB, 1,740 NHL test games; NFL 2021–2026; MLB 2022–2025 | expanding window |
| Dabble | `CLA-111_scripts/wf_legs.jsonl` | 962 graded legs | Oct 21 – Dec 25 |

### 1.3 Protocol

- Every prediction for date *d* uses only rows dated before *d*. Cell statistics are updated after the whole date is scored.
- Standard errors are clustered on slate date. A "z" is a clustered contrast of (hit − ask) between two groups.
- Dec 26 is a forward fold: its legs were graded after every earlier panel was built.

### 1.4 What could not be tested

- **Team tails on real asks.** The tracker carries no NBA, NHL or NFL total or spread legs, so real-ask evidence for item 1 is the 204 placed legs. The line-relative files have outcomes but no Kalshi prices.
- **MLB and NCAAF on real asks.** Placed MLB legs have no logged ask. NCAAF has 31 placed legs at 90c+.
- **Soccer, darts and other non-core legs** named in the blueprint are out of scope by standing rule and were not evaluated.
- **Items 3 and 4** were not re-run; section 2.6 cites the briefs that measured them.
- Python and DuckDB are refused in this runner. Every number below comes from an inline `jq` program saved in `CLA-179_scripts/README.md`. The prototype in section 3.4 was written but never executed.

## 2. Results

### 2.1 Leg-level admission on placed legs (ask 0.90–0.99)

| Set | n | Dates | Hit | Mean ask | Hit − ask | Clustered SE | Brier (ask) |
|---|---|---|---|---|---|---|---|
| P0 all placed | 3,179 | 41 | 92.42% | 92.98c | −0.56 | 0.47 | 0.0697 |
| P1 blueprint classes | 2,231 | 31 | 92.65% | 93.08c | −0.43 | 0.59 | 0.0677 |
| P1 excluded | 948 | 36 | 91.88% | 92.76c | −0.89 | 0.78 | 0.0744 |
| P2 vetted | 1,359 | 19 | 93.30% | 92.91c | +0.39 | 0.69 | 0.0623 |
| P2 complement | 1,820 | 41 | 91.76% | 93.04c | −1.28 | 0.72 | 0.0752 |
| Blueprint class, not vetted | 872 | 27 | 91.63% | 93.33c | −1.70 | 1.12 | 0.0761 |

Contrasts of (hit − ask):

| Contrast | Difference | SE | z |
|---|---|---|---|
| P1 blueprint − excluded | +0.46 | 0.97 | 0.47 |
| P2 vetted − complement | +1.67 | 1.01 | 1.65 |
| P2, December only | +2.83 | 1.28 | 2.22 |
| P2, without the Dec 26 fold | +1.41 | 1.06 | 1.32 |
| P2, `*PROT` YES legs removed from both sides | +0.76 | 0.89 | 0.85 |
| P2, `*PROT` YES and NCAAB removed | +0.47 | 0.92 | 0.51 |
| Same track-record test with no class list (any cell) | +1.92 | 0.99 | 1.94 |

The static class list (P1) does nothing measurable. The track-record gate (P2) does, and it does just as well with no class list at all (last row), so the blueprint's list adds nothing beyond "has this cell earned it".

By period:

| Period | P0 hit / ask | P2 vetted n | Vetted hit / ask | Complement n | Complement hit / ask |
|---|---|---|---|---|---|
| Oct 21 – Nov 30 | 94.05% / 93.38c | 185 | 94.59% / 93.07c | 790 | 93.92% / 93.45c |
| Dec 1 – 14 | 91.51% / 92.36c | 353 | 92.07% / 92.31c | 389 | 91.00% / 92.40c |
| Dec 15 – 25 | 91.49% / 93.01c | 771 | 93.26% / 93.25c | 510 | 88.82% / 92.64c |
| Dec 26 (forward fold) | 93.92% / 93.25c | 50 | 98.00% / 91.42c | 131 | 92.37% / 93.95c |

The vetted set beats its complement in all four periods. The complement's fall to 88.8% on Dec 15–25 is when `*PROT` YES volume arrived.

Threshold grid (vetted − complement, points; z in brackets):

| Minimum legs | Bias floor −3.0 | −1.5 | 0.0 | +0.5 |
|---|---|---|---|---|
| 30 | +1.30 (1.2) | +1.30 (1.2) | +0.65 (0.7) | +0.09 (0.1) |
| 60 | +1.67 (1.7) | +1.67 (1.7) | +1.03 (1.1) | +0.63 (0.5) |
| 100 | +1.42 (1.4) | +1.42 (1.4) | +0.81 (0.8) | +0.35 (0.3) |
| 150 | +1.22 (1.2) | +1.22 (1.2) | +0.76 (0.8) | +0.28 (0.2) |

All 16 cells are positive; none reaches z 2. Tightening the bias floor above zero removes calibrated cells and weakens the rule.

Calibration by ask bucket:

| Ask | Vetted n | Vetted hit | Vetted ask | Other n | Other hit | Other ask |
|---|---|---|---|---|---|---|
| 90–91c | 408 | 92.2% | 90.5c | 546 | 90.3% | 90.5c |
| 92–93c | 474 | 92.6% | 92.5c | 568 | 89.3% | 92.5c |
| 94–95c | 305 | 94.4% | 94.3c | 422 | 93.8% | 94.4c |
| 96–97c | 96 | 92.7% | 96.5c | 213 | 96.2% | 96.5c |
| 98–99c | 76 | 100.0% | 98.4c | 71 | 97.2% | 98.4c |

Vetted legs are calibrated through 95c. The 96–97c vetted bucket missed 7 of 96; that is the one bucket where the gate lost, and it is consistent with the 95c+ shortfall on non-role-locked NBA NO legs in section 2.4.

Calibration from class shifts (P3): Brier 0.06967 against 0.06970 for the raw ask. Log loss is 0.2436 on vetted legs and 0.2818 on the complement.

### 2.2 Which cells passed the gate

| Cell | Vetted from | Legs scored while vetted | Hit / ask | Legs scored before vetting | Hit / ask |
|---|---|---|---|---|---|
| Prop NO, NBA | Nov 15 | 997 | 93.2% / 93.1c | 92 | 93.5% / 93.4c |
| Prop NO, NHL | Nov 28 | 305 | 93.4% / 92.4c | 70 | 94.3% / 92.6c |
| Prop NO, NFL | Dec 21 | 52 | 94.2% / 92.5c | 137 | 94.2% / 94.4c |
| Total YES, NBA | Dec 25 | 5 | 5 of 5 | 63 | 92.1% / 92.5c |

Never vetted, with at least 20 legs:

| Cell | n | Hit / ask | Why it failed |
|---|---|---|---|
| `*PROT` YES, NBA | 349 | 88.8% / 93.6c | Under 4 slates through Dec 23; bias −5.4 points from Dec 25 |
| `*PROT` YES, NFL | 25 | 88.0% / 93.7c | Too few legs |
| Standard YES prop, NBA | 647 | 92.3% / 92.8c | Not a blueprint class (it would pass the track-record test) |
| Total YES, NCAAB | 88 | 85.2% / 92.7c | NCAAB excluded; bias −7.5 |
| Total NO, NCAAB | 45 | 84.4% / 91.8c | NCAAB excluded; bias −7.4 |
| Spread NO, NCAAB | 103 | 96.1% / 92.8c | NCAAB excluded |
| Total NO, NBA | 28 | 28 of 28 / 92.5c | Too few legs |
| Total NO, NHL | 22 | 21 of 22 / 92.7c | Too few legs |
| Spread NO, NBA | 21 | 20 of 21 / 92.1c | Too few legs |
| Total YES, NCAAF | 22 | 20 of 22 / 92.1c | Too few legs |

In practice the gate admitted prop NO ceilings in three sports and nothing else. No team-tail cell had 60 priced legs by Dec 26.

The gate kept `*PROT` YES out in two different ways. On Dec 21 and Dec 23 (215 legs, 189 hits) the cell had fewer than four graded slates, so it was held back as new, not as bad. Only from Dec 25 did it fail on its record. The four-slate minimum did the early work, which is a reason to keep it.

### 2.3 Item 1 — tail totals and alt spreads

**Real asks (placed, 90c+, outside NCAAB, through Dec 26):**

| Class | n | Hits | Hit | Mean ask | Hit − ask (SE) |
|---|---|---|---|---|---|
| Total NO tail | 53 | 52 | 98.1% | 92.5c | +5.6 (1.9) |
| Spread NO tail | 44 | 40 | 90.9% | 92.0c | −1.1 (3.7) |
| Total YES floor | 107 | 99 | 92.5% | 92.6c | 0.0 (2.7) |
| All team tails | 204 | 191 | 93.6% | 92.4c | +1.2 |

The total-NO row is the blueprint's best-looking number and its thinnest: 53 legs over 10 slates, of which 28 are NBA.

**Line-relative walk-forward tables (legs with pooled prediction `p0` at 0.90 or higher).** `p1` adds each sport's filter features: spread band for basketball, wind bucket for NFL, closing-line band for MLB, and goalie, form, rest and referee-crew terms for NHL.

| Sport | Leg family | n legs | Hit | `p0` | Brier `p0` | Brier `p1` |
|---|---|---|---|---|---|---|
| NBA | NO Over | 441 | 96.8% | 95.0% | 0.0310 | 0.0311 |
| NBA | NO favourite by k+ | 441 | 96.1% | 94.6% | 0.0372 | 0.0373 |
| NBA | NO underdog by k+ | 448 | 96.2% | 96.3% | 0.0356 | 0.0359 |
| NBA | YES Over floor | 441 | 96.6% | 95.1% | 0.0329 | 0.0318 |
| NFL (2021+) | NO Over, close + 21/24/28 | 4,956 | 95.0% | 95.1% | 0.0474 | 0.0474 |
| NFL | NO favourite by spread + 21/24/28 | 4,956 | 96.7% | 96.1% | 0.0314 | 0.0315 |
| NFL | YES Over floor, close − 17/21 | 3,304 | 94.6% | 93.5% | 0.0513 | 0.0513 |
| NHL (2025-26, 2026-27) | NO Over 9.5 | 1,740 | 92.8% | 93.1% | 0.0667 | 0.0668 |
| NHL | NO Over 10.5 | 1,740 | 94.9% | 96.2% | 0.0487 | 0.0485 |
| NCAAB | NO Over | 5,193 | 95.1% | 95.6% | 0.0465 | 0.0466 |
| NCAAB | NO favourite by k+ | 6,355 | 95.4% | 95.9% | 0.0427 | 0.0427 |
| MLB (2022–2025) | NO Over, absolute rungs (classes A15, A16) | 17,330 | 93.0% | 92.8% | 0.0650 | 0.0641 |
| MLB | NO Over, line-relative | 28,360 | 94.1% | 94.1% | 0.0551 | 0.0551 |

Reading:

- **Pooled tables are calibrated** within 1.9 points in every row. A line-relative tail leg behaves like its historical rate.
- **Filters do not help.** The only Brier gains are where the "filter" is the closing line: the spread band on NBA YES Over floors (61 flagged legs hit 86.9%, the other 380 hit 98.2%) and the closing-total band on MLB absolute rungs (1,475 flagged legs hit 84.3%, the rest 93.8%).
- **NHL NO Over 9.5 is priced at its base rate.** It hit 92.8% over two walk-forward seasons and 411 of 449 (91.5%) in 2026-27 after a 150-game warm-up. GB-145 quoted it at 92–94c. The model's "worst" decile hit 93.7%, better than the rest (92.7%), so the goalie, xG and referee vetoes do not sort it.
- **NFL wind.** NO Over in 15+ mph wind hit 97.2% against a 95.1% table (n 285 legs); YES Over floors in the same wind hit 93.2% against 93.4% (n 190). The wind-bucket table did not move the Brier score.

**Production rungs in `research/live_snipe/tail_total_boosters.py`** (BP-88; constants at lines 34–59, file state 1,281 lines at 1:27 AM PT):

| Rule in file | Hit rate of the rule's rung | Note |
|---|---|---|
| NBA: line ≥ 255.5 and ≥ close + 25 (lines 48–49) | 329 of 344 (95.6%) in 2026-27 | Close + 20: 94.5%. Close + 30: 96.5% |
| NBA overtime-trap veto, absolute spread ≤ 3 (line 53) | 82 of 86 (95.3%) inside the veto; 247 of 258 (95.7%) outside | Veto removes a quarter of games for no gain |
| NBA pace | Top third of as-of team pace: 107 of 115 (93.0%); rest 222 of 229 (96.9%) | z about 1.5; tercile cut made in sample. The file's `pace_z` is a referee-crew number, not team pace (line 52) |
| NFL: line ≥ 58.5 and ≥ close + 12 (lines 54–55) | 1,626 of 1,921 (84.6%), walk-forward 2020–2026 | Close + 19: 91.6%. Close + 21: 93.2%. Close + 24: 95.1% |
| NHL: rung 10 or higher (line 35) | NO Over 9.5: 91.5% in 2026-27; NO Over 10.5: 93.3% | Both ran 1.7 points under the rate of this season's earlier games |

The NFL margin of 12 is not a 90% leg on base rate. The file also requires ask and model probability of 0.90, which would normally screen such legs out; a margin of 21 would make the rung itself a 93% leg.

### 2.4 Item 2 — role-locked structural NO ceilings

**NBA, tracked NO legs at ask 0.90+ (Dec 3–25, 15 slates).** Role class is computed from the player's previous 20 games only (CLA-074 definitions, section 3.1). A = safe rung, B = tight rung, C = no role lock, U = no as-of row (fewer than 8 prior games or a name mismatch).

| Class | n | Hit | Mean ask | Hit − ask (SE) | Brier ask | Brier mid | Mean quote width |
|---|---|---|---|---|---|---|---|
| A | 521 | 94.4% | 94.9c | −0.4 (0.7) | 0.0526 | 0.0525 | 1.7c |
| B | 700 | 94.1% | 94.2c | −0.1 (0.8) | 0.0551 | 0.0544 | 2.3c |
| C | 1,260 | 90.6% | 93.2c | −2.6 (1.2) | 0.0864 | 0.0763 | 4.0c |
| U | 702 | 91.9% | 93.9c | −2.0 (1.6) | 0.0761 | 0.0720 | 3.5c |

Role-locked (A + B) against the rest:

| Cut | Locked n | Locked hit − ask | Other n | Other hit − ask | Difference | z |
|---|---|---|---|---|---|---|
| All quotes | 1,221 | −0.23 | 1,962 | −2.39 | +2.16 | 1.81 |
| Width ≤ 5c | 1,185 | −0.25 | 1,817 | −0.93 | +0.68 | 0.78 |
| Width ≤ 2c | 626 | +0.73 | 939 | −0.73 | +1.46 | 1.24 |
| Against the mid | 1,221 | +0.79 | 1,962 | −0.48 | +1.27 | 1.35 |
| Dec 3–14 | 653 | −0.57 | 761 | −4.51 | +3.94 | |
| Dec 15–25 | 568 | +0.17 | 1,201 | −1.04 | +1.21 | |

By ask band and stat (hit / ask):

| Slice | Locked | Other |
|---|---|---|
| Ask 90–94c | 93.2% / 92.3c (n 604) | 90.9% / 91.9c (n 1,319) |
| Ask 95–99c | 95.3% / 96.7c (n 617) | 91.3% / 96.6c (n 643) |
| Points | 93.7% / 94.0c (n 412) | 88.5% / 92.8c (n 374) |
| Rebounds | 95.4% / 94.8c (n 372) | 89.3% / 93.3c (n 412) |
| Assists | 93.6% / 94.8c (n 249) | 92.8% / 94.0c (n 444) |
| Threes | 94.1% / 94.7c (n 188) | 92.2% / 93.4c (n 732) |

Reading:

- Role-locked NO ceilings hit 94.3% at a 94.5c mean ask, so they are priced correctly. NO legs without a role lock hit 91.0% at 93.4c.
- About two thirds of the gap against the ask is the quote-width trap: 145 non-locked legs on quotes wider than 5c hit 107 times (74%) at a 94.5c mean ask. On tight quotes the role-lock edge shrinks to +0.7 points and is not significant.
- The right-tail breakout risk sits in the non-locked 95–99c band, which missed 8.7% of the time against 3.5% priced. Role-locked legs in the same band missed 4.7% against 3.3%. Points and rebounds carry it; assists and threes show no role effect.
- **Forward fold, Dec 26, placed NBA NO legs:** at 90c+ role-locked went 10 of 10 (92.6c) and the rest 14 of 15 (90.9c). At 80c+: 20 of 21 against 52 of 64. Same direction, one date.
- The class definitions were written on Dec 26 by CLA-074 with this season's box scores in view, so only the Dec 26 fold is strictly out of sample for the rule itself.

**NHL, tracked points NO legs at 90c+ (14 slates).** Depth lock fixed before the run: previous-25-game points per game ≤ 0.45 on a 2+ rung, or ≤ 0.90 on a 3+ rung.

| Class | n | Hit | Mean ask | Hit − ask (SE) |
|---|---|---|---|---|
| Depth-locked | 220 | 89.5% | 93.0c | −3.4 (2.8) |
| Other | 378 | 90.7% | 92.4c | −1.7 (1.5) |
| Depth-locked, width ≤ 5c | 218 | 89.4% | 92.9c | −3.5 (2.8) |
| Other, width ≤ 5c | 357 | 92.7% | 92.2c | +0.5 (1.4) |

The NHL depth lock is worse than no lock. Placed NHL prop NO legs were calibrated (299 of 319 at 90–94c against 91.9c), so the NHL NO ceiling class is usable; the role tag is not what makes it so.

### 2.5 Item 6 — `*PROT` floors and the NCAAB exclusion

**`*PROT` YES floors, placed, by ask:**

| Ask | n | Hits | Hit | Mean ask |
|---|---|---|---|---|
| 90–92c | 160 | 136 | 85.0% | 91.2c |
| 93–95c | 126 | 108 | 85.7% | 93.9c |
| 96–99c | 88 | 88 | 100.0% | 97.5c |
| All 90c+ | 374 | 332 | 88.8% | 93.6c |

- At 90–95c the `*PROT` ask overstates the hit rate by about 7 points (clustered SE 1.3, six slates). At 96c+ it does not.
- CLA-171 traced this to the protection premium: the `*PROT` ask sits 2.3–3.2c above the standard twin's mid, and legs whose twin mid was below 0.90 hit 85 of 106 against 125 of 135 for the rest.
- CLA-178 reached the same split by a different route: a 95c threshold chosen on Dec 21–23 (52 of 52 above it) held on Dec 24–26 (95.3%, n 64), while legs below 95c hit 83.4% and then 85.9%.
- Standard YES props, which the standing rule forbids, were calibrated: 612 of 663 (92.3%) against 92.8c. Swapping to `*PROT` changes the price, not the outcome.
- The rule stays. The engine must read a `*PROT` YES leg's probability from the standard twin's mid and treat "90c+ by premium only" as a sub-90 leg.

**NCAAB, placed at 90c+:** 251 of 276 (90.9%) against 92.5c, −1.6 points (SE 0.8). Totals drive it (YES 85.2%, NO 84.4%); spread NO legs hit 96.1%. The exclusion is supported for totals and costs nothing measurable elsewhere.

### 2.6 Items 3, 4 and 5 — cushion, RFQ map, stacking

**Payout lift per unit of miss risk, placed 90c+ legs.** λ = mean ln(1/ask) ÷ −ln(hit rate); above 1 means the leg adds more multiple than it costs in survival. "EV ratio" = mean(hit ÷ ask) × credit, with credit 0.995 for an independent leg (GB-145 round-1 median) and 0.94 for a same-game leg (GB-145 midpoint).

| Class | n | Hit | Ask | λ | EV ratio, independent | EV ratio, same game |
|---|---|---|---|---|---|---|
| Total NO tail | 53 | 98.1% | 92.5c | 4.12 | 1.056 | 0.998 |
| Prop NO, NHL | 375 | 93.6% | 92.5c | 1.19 | 1.008 | 0.952 |
| Prop NO, NFL | 189 | 94.2% | 93.9c | 1.05 | 0.998 | 0.943 |
| Prop NO, NBA | 1,089 | 93.2% | 93.1c | 1.02 | 0.996 | 0.941 |
| Total YES floor | 107 | 92.5% | 92.6c | 1.00 | 0.995 | 0.940 |
| Standard YES prop | 663 | 92.3% | 92.8c | 0.93 | 0.989 | 0.935 |
| Spread NO tail | 44 | 90.9% | 92.0c | 0.88 | 0.984 | 0.930 |
| NCAAB, any | 276 | 90.9% | 92.5c | 0.82 | 0.978 | 0.924 |
| `*PROT` YES | 374 | 88.8% | 93.6c | 0.56 | 0.943 | 0.891 |

- Fairly priced boosters are EV-neutral: they raise the payout and lower the hit probability in proportion. Only the 53-leg total-NO row shows lift, and its sample is too small to act on.
- Sibling briefs qualify the credit column. CLA-176 found full 1/ask credit only below 20x posted, with a 92c leg added at 500x needing a 95.3% hit rate to break even. CLA-175 found the 5.7% same-game haircut over-predicts real fills by about 3x when compounded. Treat the same-game column as a lower bound and the independent column as an upper bound on long tickets.
- **Item 4** therefore stays a measurement job. A forward flag built from class λ had no skill in CLA-175 (0.97 against 0.91).

**Miss clustering, placed 90c+ legs through Dec 25 (n 2,998).** Observed pairs of misses against the number expected if legs missed independently at their priced rates.

| Leg set | Pair type | Observed | Expected | Ratio |
|---|---|---|---|---|
| Prop NO (n 1,607) | Same player (ladder rungs) | 9 | 2.4 | 3.70 |
| Prop NO | Same game, different player | 52 | 42.4 | 1.23 |
| Prop NO | Different games, same slate | 397 | 436.7 | 0.91 |
| Team tails outside NCAAB (n 187) | Same game | 2 | 0.9 | |
| Team tails outside NCAAB | Different games | 5 | 8.8 | 0.57 |
| All classes | Same game | 171 | 102.0 | 1.68 |
| All classes | Different games | 1,651 | 1,231.9 | 1.34 |

- Cross-game legs within the prop NO and team-tail classes miss independently, which is what item 1 assumes.
- The all-class cross-game ratio of 1.34 is not dependence between games. It is `*PROT` and NCAAB legs missing above their ask on the same slates (the class ratios without them are 0.91 and 0.57).
- Same-player ladder rungs are the real stacking hazard (9 miss pairs against 2.4 expected). Different players in the same game cluster only mildly: 52 pairs against 42.4, about 1.3 standard errors on a Poisson count. CLA-175 and CLA-178 measured that residual correlation at 0.002–0.007, so treat it as near zero.
- Clustered misses raise the chance that every leg hits and lower the chance of exactly one miss, so they work against a ticket that leans on its one protected miss.
- The rule the data supports is: never two rungs of one player, and one booster per game as a cheap default. `select_tail_total_boosters` already enforces one booster per game (lines 1099–1112). There is no hit-rate evidence that game-script stacking helps, and CLA-175 and CLA-178 did not find GB-145's same-game price haircut on real fills under 25x.

**Item 3.** CLA-124 measured cushion states at 99.6–100% hit and 99.8–99.9c quotes, and real post-tip legs at 733 of 884 (82.9%) near 88c. A leg at 99.8c adds 0.2% of multiple. Nothing in this run changes that.

### 2.7 Ticket level

**Miss attribution, 322 fully graded tickets (mean 32.2 legs).** Predicted all-hit rate 4.09%; realized 1.86% (6 tickets). At most one miss: 39 tickets (12.1%). Expected misses per ticket 4.73; realized 4.98.

| Leg group | Ticket-legs | Mean ask | Hit | Expected misses | Actual misses | Excess |
|---|---|---|---|---|---|---|
| Team tails outside NCAAB | 1,067 | 83.1c | 83.7% | 180.5 | 174 | −6.5 |
| Prop NO outside NCAAB | 4,717 | 86.9c | 86.7% | 618.5 | 629 | +10.5 |
| `*PROT` YES | 848 | 88.8c | 82.8% | 94.9 | 146 | +51.1 |
| NCAAB, any | 1,107 | 85.9c | 83.7% | 156.3 | 180 | +23.7 |
| Other (standard YES, spread YES, moneyline, period) | 2,637 | 82.0c | 82.1% | 474.0 | 473 | −1.0 |

`*PROT` YES and NCAAB are 19% of ticket-legs and nearly all of the net excess misses (75 of 78). At 90c+ the same split holds: `*PROT` YES 55 misses against 30.1 expected; team tails 11 against 17.6.

Ticket-legs repeat across tickets, so these rows are not independent draws; read them as attribution, not as a test.

**Counterfactual: keep only team-tail and prop-NO legs outside NCAAB.** 205 tickets with at least 5 kept legs and at least 1 dropped leg.

| Version | Legs | Posted multiple (geometric mean) | Predicted all-hit | Realized all-hit | Predicted ≤ 1 miss | Realized ≤ 1 miss | Expected / actual misses |
|---|---|---|---|---|---|---|---|
| As placed | 36.8 | 240x | 2.50% | 0.98% (2) | 8.7% | 8.8% (18) | 4.95 / 5.31 |
| Kept legs only | 23.8 | 32x | 8.05% | 10.24% (21) | 24.5% | 21.5% (44) | 3.15 / 3.16 |
| Dropped legs only | 12.9 | 7.5x | 26.6% | 28.3% (58) | 52.4% | 51.2% (105) | 1.80 / 2.15 |

- Kept legs missed exactly as often as priced, in both halves (3.10 / 3.11 before Dec 15; 3.22 / 3.25 after).
- Dropped legs missed 5% more than priced before Dec 15 and 40% more after (2.11 expected, 2.96 actual), when `*PROT` YES volume grew.
- The kept version wins more often because it is shorter and honestly priced. It is not a free lunch: its multiple is 32x, not 240x.

**Simulated tickets from the placed panel.** One leg per game, legs at 90–96c, chosen by a fixed hash of the ticker, chunked into tickets on the 19 slates that had a vetted cell.

| Policy | Four-leg tickets | Predicted all-hit | Realized | Six-leg tickets | Predicted | Realized |
|---|---|---|---|---|---|---|
| P0 all | 84 | 72.4% | 75.0% (63) | 54 | 61.9% | 59.3% (32) |
| P1 blueprint | 51 | 72.6% | 74.5% (38) | 31 | 62.0% | 61.3% (19) |
| P2 vetted | 34 | 72.3% | 85.3% (29) | 18 | 62.3% | 72.2% (13) |
| P2 complement | 73 | 72.8% | 69.9% (51) | 47 | 62.2% | 59.6% (28) |

Vetted four-leg tickets won 29 of 34 against 51 of 73 for the complement at the same posted price (unclustered z about 1.9). The static class list again matches the baseline.

### 2.8 Dabble 16-leg slips

Dabble legs are over/under props near 60%, so the blueprint's 90c classes do not exist there. The closest analogue is the structural under: NHL goals or assists "less", NBA double-double or triple-double "less". Engine `p` is CLA-111's walk-forward probability.

| Legs | Period | n | Hit | Engine `p` | Brier |
|---|---|---|---|---|---|
| Structural unders | Oct 21 – Nov 21 | 108 | 88.9% | 84.1% | 0.104 |
| Structural unders | Nov 22 – Dec 25 | 104 | 80.8% | 78.3% | 0.153 |
| All other legs | Oct 21 – Nov 21 | 395 | 59.2% | 60.4% | 0.244 |
| All other legs | Nov 22 – Dec 25 | 355 | 62.8% | 59.4% | 0.233 |

| Structural stat | n | Hit | Engine `p` |
|---|---|---|---|
| NHL goals less | 35 | 97.1% | 90.9% |
| NBA double-double less | 42 | 92.9% | 87.6% |
| NHL assists less | 129 | 79.1% | 76.1% |
| NBA triple-double less | 6 | 5 of 6 | 89.7% |

- Structural unders hit 18–30 points more often than other Dabble legs and beat the engine's own probability in both halves.
- For a slip of exactly 16 legs the all-hit probability is 0.03% at 60% per leg, 2.8% at 80%, 7.4% at 85% and 18.5% at 90%. Leg accuracy dominates everything else on a 16-leg slip.
- Supply is the constraint: 212 structural legs over 19 slates is about 11 per slate, fewer than 16. A slip can be weighted toward them, not built from them.

## 3. Specification (shadow)

### 3.1 Feature definitions

All features use information available before the earliest tip on the ticket.

| Feature | Definition |
|---|---|
| `cls` | A = YES on a `*PROT` series; B = YES on a standard player-prop series; C = NO on any player-prop series; D / E = YES / NO on a total or team-total series; F / G = YES / NO on a spread or win-margin series; H = moneyline or period winner |
| `cell` | `cls` + sport |
| `cell_n`, `cell_dates`, `cell_bias` | Count, distinct slates and mean (hit − ask) of graded legs in the cell at ask 0.90+ dated strictly before today |
| `vetted` | `cls` in {A, C, D, E, G} and sport ≠ NCAAB and `cell_n` ≥ 60 and `cell_dates` ≥ 4 and `cell_bias` ≥ −0.015 |
| `width` | ask − bid on the leg's own side; legs wider than 0.05 are not boosters (GB-145 definition; CLA-125 trap) |
| `twin_mid` | For a `*PROT` YES leg: mid of the same player, rung and date on the standard series, last quote before placement |
| `p_leg` | `twin_mid` for a `*PROT` YES leg (fall back to ask − 0.03 if the twin has no two-sided quote); the leg's own mid otherwise |
| `role_lock` (NBA NO only) | From the previous 20 games played (minimum 8). Assists: per-36 ≤ 2.5 and rung ≥ 4, or per-36 ≤ 5 and rung ≥ 8. Rebounds: non-centre with per-36 ≤ 4.5 and rung ≥ 6; guard with per-36 ≤ 7 and rung ≥ 8; forward with per-36 ≤ 7 and rung ≥ 10. Threes: attempts per-36 ≤ 0.5; ≤ 2.5 and rung ≥ 2; ≤ 5.5 and rung ≥ 4. Points: mean ≤ 8 and rung ≥ 15; mean ≤ 14 and rung ≥ 20; mean ≤ 20 and rung ≥ 30 |
| `tail_margin` | Rung line − consensus closing total (totals) or rung − absolute closing spread (spreads) |
| `tail_p0` | Walk-forward pooled hit rate of the same sport, family and margin offset; no veto features |
| `same_game_k` | Legs on the ticket from the same game; `same_player_k` likewise for the same player |

### 3.2 Thresholds

| Rule | Threshold | Source |
|---|---|---|
| Booster ask band | 0.90–0.96 | 96–97c vetted bucket missed 7 of 96 |
| Quote width | ≤ 0.05 | section 2.4 |
| Vetting | 60 legs, 4 slates, bias ≥ −1.5 points | section 2.1 |
| `*PROT` YES | count as 90c+ only when `p_leg` ≥ 0.90 | section 2.5, CLA-171 |
| NBA NO ceiling at 95c+ | require `role_lock` | section 2.4 |
| Team tail | `tail_p0` ≥ 0.93; NFL total margin ≥ 21; NBA total margin ≥ 25; NHL NO Over 10.5 or higher | section 2.3 |
| Independence | `same_game_k` = 1 for a booster; `same_player_k` = 1 always | section 2.6 |
| Exposure cap reached on a ceiling rung | switch to a different player; never drop to a tighter rung | standing rule |
| NCAAB | never on a Kalshi parlay | standing rule; section 2.5 |
| Dabble | exactly 16 legs; rank structural unders first | standing rule; section 2.8 |

### 3.3 Pseudocode

```
state = load_cell_state(graded legs with date < today)        # cell -> n, dates, sum(hit - ask)

for leg in candidate_legs(today):
    leg.cls, leg.cell = classify(leg.series, leg.side, leg.sport)
    leg.p_leg  = twin_mid(leg) if leg.cls == "A" else mid(leg)
    leg.vetted = (leg.cls in "ACDEG" and leg.sport != "ncaab"
                  and state[leg.cell].n >= 60 and state[leg.cell].dates >= 4
                  and state[leg.cell].bias >= -0.015)
    leg.role_lock = nba_role_lock(leg) if (leg.sport == "nba" and leg.cls == "C") else None

    reasons = []
    if not 0.90 <= leg.ask <= 0.96:            reasons += ["ask_band"]
    if leg.ask - leg.bid > 0.05:               reasons += ["wide_quote"]
    if leg.sport == "ncaab":                   reasons += ["ncaab_on_kalshi"]
    if leg.cls == "B":                         reasons += ["yes_prop_needs_prot"]
    if not leg.vetted:                         reasons += ["cell_not_vetted"]
    if leg.cls == "A" and leg.p_leg < 0.90:    reasons += ["prot_premium_only"]
    if leg.cls == "C" and leg.sport == "nba" and leg.ask >= 0.95 and not leg.role_lock:
                                               reasons += ["no_role_lock_95"]
    if leg.cls in "DEG" and leg.tail_p0 < 0.93: reasons += ["tail_base_rate"]
    leg.shadow_admit = (reasons == [])
    write_shadow_row(leg, reasons)

# ticket assembly (shadow): one booster per game, one leg per player,
# *PROT on every YES player prop, Protected Picks on, no NCAAB.
# If a ceiling rung is at its exposure cap, take the next player, not a tighter rung.
# After grading: update state with today's legs, then score.
```

### 3.4 Prototype

`research/claude_architect/reports/CLA-179_scripts/cla179_booster_engine_shadow.py` implements `classify`, the cell state, the vetting test, the NBA role lock and the shadow row writer over JSONL inputs. **It has not been executed**: this runner refuses Python. The `jq` programs in `CLA-179_scripts/README.md` are the executed reference; the prototype must reproduce their golden values (3,179 legs; 1,359 vetted; 93.30% against 91.76%) before anyone relies on it.

### 3.5 Shadow output schema

One JSON object per candidate leg per build, appended to `research/claude_architect/shadow/booster_engine_v0.jsonl` (new file; nothing reads it yet).

| Field | Type | Meaning |
|---|---|---|
| `build_ts` | string, ISO with PT offset | When the candidate list was scored |
| `slate_date` | string | Tip date, PT |
| `ticker`, `side`, `sport`, `series` | string | Leg identity |
| `game`, `player` | string or null | Independence keys |
| `ask`, `bid`, `width` | number | Quote on the leg's side at `build_ts` |
| `cls`, `cell` | string | Section 3.1 |
| `cell_n`, `cell_dates`, `cell_bias` | number | Cell state before today |
| `vetted` | boolean | Section 3.1 |
| `twin_ticker`, `twin_mid` | string or null, number or null | `*PROT` YES legs only |
| `p_leg` | number | Probability used |
| `role_lock`, `role_class` | boolean or null, "A" / "B" / "C" / "U" or null | NBA NO legs only |
| `tail_margin`, `tail_p0` | number or null | Team tails only |
| `same_game_k`, `same_player_k` | integer | Counts on the shadow ticket |
| `shadow_admit` | boolean | All checks passed |
| `reasons` | array of strings | Failed checks |
| `placed_live` | boolean | Whether production placed this leg anyway |
| `result` | "hit" / "miss" / "void" / null | Filled by the grader |
| `graded_ts` | string or null | When `result` was written |

### 3.6 Promotion criteria

Counted on legs dated Dec 27 or later, quote width ≤ 5c, six core sports. Each rule is promoted on its own. Pass probabilities are exact binomial.

| Rule | Sample | Pass mark | Passes if true rate is… | Extra condition |
|---|---|---|---|---|
| Vetting gate | 300 vetted legs at 90–96c | ≥ 279 hits (93.0%) | 90%: 5%. 93%: 56%. 94%: 81%. 95%: 95% | Vetted − complement (hit − ask) ≥ +1.0 point with clustered z ≥ 2.0 over at least 12 new slates, and still positive with `*PROT` YES and NCAAB removed |
| NBA role lock | 400 role-locked NO legs at 90c+ | ≥ 374 hits (93.5%) | 91%: 4%. 93%: 39%. 94%: 71%. 95%: 93% | Locked − other ≥ +1.0 point on width ≤ 5c, z ≥ 2.0 |
| Team tails | 150 legs passing section 3.2 | ≥ 141 hits (94.0%) | 90%: 6%. 94%: 59%. 95%: 78%. 96%: 92% | At least 40 legs in each of NBA and NHL |
| `*PROT` twin pricing | 200 `*PROT` YES legs with `twin_mid` ≥ 0.90 | ≥ 184 hits (92.0%) | 88%: 5%. 90%: 21%. 92%: 57%. 94%: 91% | Legs with `twin_mid` < 0.90 hit at least 4 points lower |
| Dabble structural unders | 150 legs | ≥ 123 hits (82.0%) | 75%: 3%. 80%: 31%. 85%: 87% | Hit − engine `p` ≥ 0 |

Demotion: any promoted rule whose next 150 legs fall more than 2 clustered standard errors below their ask returns to shadow.

Dollars: shadow costs $0.00. On promotion, stake per ticket does not change; only which legs fill the ticket changes. No rule here is a reason to raise stakes.

## 4. Pre-bet and post-mortem audit hooks

**Pre-bet (shadow warnings, not blocks):**

- `cell_not_vetted`: the leg's class × sport cell has no clean record. On Dec 26 this would have flagged 131 of 181 placed 90c+ legs, which hit 92.4% against 94.0c, while the 50 unflagged legs hit 49.
- `prot_premium_only`: `*PROT` YES at 90c+ whose twin mid is under 0.90.
- `no_role_lock_95`: NBA NO ceiling at 95c+ without a role lock.
- `wide_quote`: width above 5c.
- `same_player_ladder`: two rungs of one player on a ticket.
- `ncaab_on_kalshi`: any NCAAB leg.

**Post-mortem:**

- Attribute every miss to a leg group (section 2.7) and report expected against actual misses per group per slate, so a `*PROT` or NCAAB slate shows up the next morning.
- Update the cell state only after the whole slate is graded.
- Report sole-miss legs separately. Of 33 one-miss tickets, 16 died on a non-blueprint leg, 6 on a prop NO, 5 on a `*PROT` YES, 3 on a team tail and 3 on NCAAB.

Neither hook exists in `research/live_snipe/preplacement_gate.py` (4,060 lines at 1:27 AM PT). This brief proposes them; it does not edit that file.

## 5. Caveats

- **Placed legs are selected legs.** The placed panel shows what the builder chose, so a class's record reflects the builder's taste as well as the market. The tracked panel is unselected but covers only NBA props, NHL points and NCAAB.
- **Short history.** `*PROT` YES has six slates; team tails have 204 priced legs; the Dec 26 fold is one date. No contrast in this report reaches z 2 on the full sample except December-only P2.
- **The gate cannot see what it has never graded.** A new class needs 60 legs before it can pass, so team tails stay out until someone places them in shadow or small size.
- **Role classes were designed this season.** Only Dec 26 is strictly forward for them, and that fold is 25 legs at 90c+.
- **Line-relative tail tables carry no Kalshi price.** They show the legs are calibrated to history, not that the ask leaves room.
- **Ticket-legs repeat** across tickets (CLA-106 put 61% of misses on more than one ticket), so ticket tables are attribution, not independent tests.
- **Not verified here:** whether placed tickets used the one-miss collection (CLA-176 could not confirm it from files), and the cushion and RFQ results cited from CLA-124, CLA-175 and CLA-176.

## 6. Reproducibility

- Programs and golden values: `research/claude_architect/reports/CLA-179_scripts/README.md`.
- Extracts written by this brief: `CLA-179_scripts/wf_plc.jsonl` (3,179 placed legs with prior-date cell state) and `CLA-179_scripts/trk_nba_role.jsonl` (9,547 tracked NBA legs with as-of role class).
- Unexecuted prototype: `CLA-179_scripts/cla179_booster_engine_shadow.py`.
- Production file line numbers refer to `research/live_snipe/tail_total_boosters.py` as read at 1:27 AM PT on Dec 27 (1,281 lines). Other agents edit that folder; re-check before relying on them.
