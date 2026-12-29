# CLA-088 — Dabble 16-leg sharp-anchor model overhaul: diagnosis of why Dabble slips keep missing

Claude Architect (Worker 8), 2026-12-26 PT. Research, specification and prototype only. No production code, daemon, live SQLite database, secret or git history was touched. No bet was placed or recommended, and no RFQ was created.

**Standing rules kept throughout.** A Dabble slip is always exactly 16 legs; when 16 cannot be built the output is `NO_SLIP` with a reason. Scope is the six core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); no soccer, tennis, UFC or other sport appears in any slip file read here (leagues found: nba, nhl, nfl, cfb). Leg hit probability and calibration rank ahead of quote EV. Stakes are in dollars. The Kalshi rules (Protected Picks on every parlay, *PROT on every YES player prop) are not affected by anything below.

**How the numbers were produced.** `python3` and `duckdb` were denied in this runner, so every new number was computed with inline `jq` on CSV, JSON and JSONL files. Labels:

- **[M]** measured this session. Extracts and method notes are in `reports/CLA-088_scripts/`.
- **[C]** computed from a formula (exact Poisson-binomial, Hedge table).
- **[Q]** quoted from a named file.
- **[P]** prior or design choice with no measurement behind it.

All graded Dabble dates through Dec 25 have been inspected by outcome several times (CoS-035, CoS-038, CLA-019, CLA-055, the Dec 26 autopsy, GB-151). They are exposed data. The walk-forward tests in section 4 respect time order, but the rules they motivate were still chosen after seeing these slates. Section 10 gives the forward test.

---

## 0. Findings

1. **The slips miss because the legs chosen are 55–63% legs, not because the probabilities attached to them are wrong.** After Nov 27, 337 of 389 priced unique legs (86.6%) had a market probability below 0.70 and 1 of 389 was at 0.80 or higher. In Nov 10–27 the figure at 0.80+ was 95 of 253 [M]. Sixteen legs at 0.556 (the Dec 16–25 average) expect 8.9 hits and reach 13+ in 3.1% of slips; at 0.80 they expect 12.8 and reach 13+ in 59.8% [C].
2. **The market price is calibrated on these legs.** Legs grouped by anchor (Pinnacle or book no-vig where recorded, else Dabble no-vig), 646 unique graded legs: below 0.55 hit 53.3%, 0.55–0.65 hit 65.2%, 0.70–0.80 hit 76.2%, 0.80–0.90 hit 86.5%, 0.90+ hit 97.9% [M]. A logistic fit of outcome on anchor log-odds (451 legs that also carry a model probability) has slope 1.009.
3. **The model adds nothing on top of the anchor, and its disagreements point the wrong way.** In a chronological walk-forward on 370 test legs, the fitted weight on the model's log-odds gap was negative in all 18 refits (−1.18 to −0.24). No blend beat the plain anchor (Brier 0.2172 anchor, 0.2202 raw model, 0.2190 best fitted blend) [M]. The same test on 11,439 Kalshi NBA legs gave a negative weight in all 13 refits and the market mid beat the production probability by 0.0021 ± 0.0009 Brier [M].
4. **Legs where the model sat 7+ points above the market hit 50.0% (31 of 62) against a market 59.7% and a model 68.9%.** Legs where the model sat 7+ points below the market hit 75.0% (18 of 24) against a market 67.4% [M]. The first supports the existing veto. The second contradicts the new v2.1 rule that drops legs when the model is 10+ points below the market.
5. **Slips priced on the raw model fell 1.32 legs short of their own claims; slips priced on the market did not.** 19 fully graded model-priced slips: 9.16 hits against 10.48 claimed, variance ratio 2.20. 30 market-priced slips: 11.10 against 10.51, variance ratio 1.09 [M].
6. **"Unmodeled" legs were the best legs.** 209 of 962 unique graded legs carried no model probability. They hit 76.1% against 63.5% for modeled legs. In Nov 10–27, 156 unmodeled legs (NHL assists Less, NHL goals Less, NBA double-double Less) hit 82.1% against 68.0% for 97 modeled legs [M]. The Dec 17 rule that drops every `NO_MODEL_P` leg removes the best-performing class. The fix is to model those markets, not to exclude them.
7. **Side bias, grading error and same-game correlation are small.** Less 66.5% against More 65.0% [M]. The ledger agrees with its own recorded stat on 704 of 704 legs, and an independent box-score regrade matched 633 of 633 [M]. Same-team same-side pairs show residual correlation of +0.11 (NBA) and +0.19 (NHL); opposed NHL same-team pairs −0.20 [M].
8. **Stale quotes are common and unmeasured in effect.** 408 of 632 Dabble provenance candidates (64.6%) were flagged `QUOTE_OLD`. On the 13 slips of Dec 25–26, 164 of 208 legs (78.8%) had a Dabble price last changed more than 30 minutes before the build and 108 (51.9%) more than two hours before [M].
9. **A sharp-book anchor cannot yet be shown to beat Dabble's own no-vig from files on disk.** Only 143 graded legs on five dates carry a book price, and there Dabble and the books agreed to within 0.65 points on average [M]. The case for the sharp anchor is coverage, freshness and independence (section 6.1), and it has to be proved in shadow (section 10).
10. **v2.1 of the builder (committed 6:48 PM today) already ranks on the market anchor.** That matches finding 3. Section 5 lists nine remaining defects, the most important being no staleness check on book quotes, a one-book "consensus", the model-below-market drop, and a payout estimate that ranges from 0.61x to about 65x for the same slip depending on the estimator.
11. **Raising hit probability lowers the payout, and the dollar value is unknown until the app total is read.** The v2.1 dry-run slip for Dec 26 (average leg 0.718) is estimated at 0.61x by the multiplicative estimator, 23.3x by its high bracket and about 65x by CLA-019's fitted law. Under CLA-019's law and scaled partial tiers a $2.00 entry returns about $0.70 in expectation [C]. Hit-probability-first is the right ranking; whether to stake is a separate decision that needs the betslip number.

**What to build:** the anchor ladder, the registry that gives every leg a model and a calibrator state, the eligibility codes, the exact-16 selector and the shadow log in sections 6–9. Prototype code: `reports/CLA-088_scripts/dabble_anchor_score.py`.

---

## 1. Evidence base

| Source | Used for | Label |
|---|---|---|
| `research/freebuff_runs/dabble_hedge_legs.csv` (711 leg rows, Oct 21–Nov 2 and Nov 28–Dec 11) | Graded legs with model, `p_est`, Dabble no-vig | M |
| `research/dabble_tracking/slips/2026-11-03…11-27*.json` (37 files, 554 leg rows) | Nov 3–27 legs; graded here from box scores because no leg ledger exists for them | M |
| `research/dabble_tracking/builders/2026-12-17_dabble/grade_2026-12-17/dabble_ledger.csv` | Dec 16 `1531` grades | M |
| `slips/2026-12-17*.json` + `data/raw/nba_v2/summary`, `data/raw/nhl_box` | Dec 17 legs, graded here (75 of 80; 5 NFL legs not graded) | M |
| `reconciliations/2026-12-25_reconciliation.json` | Dec 25 grades (64 leg rows) | M |
| `research/dabble_tracking/evidence/*.json`, `data/raw/nba_box/*.json`, `data/raw/nhl_box/*.json` | Box scores for the regrade | M |
| `research/leg_provenance/*_dabble_w*.json` (23 waves) | Exclusion codes | M |
| `slips/2026-12-16…12-26_dabble16*.json` (20 files) | Quote age, price moves, price level of current slips | M |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` (13,215 Kalshi NBA legs, Dec 3–25) | Large-sample test of model against market | M |
| `ALL_TIME_AUTOPSY_2026-12-26.md`, CLA-019, CLA-055, CoS-035 proposal, `backtest_gb151/OVERHAUL_REPORT_2026-12-26.md`, `dryrun_v21_snapshot1510.md` | Slip-level record, payout law, prior calibration work, v2.1 results | Q |
| `research/dabble_tracking/build_dabble16_v2.py` (1,335 lines, commit `d56fdf33e`, 6:48 PM PT) | Builder audit | Q |

**Leg table built for this report.** 1,425 leg rows from every source above; 1,089 unique legs after removing 18 first-quarter candidate rows and 16 undated rows and counting each (date, player, stat, line, side) once; **962 graded** (637 wins, 66.2%) [M]. Not graded: 69 NFL, 6 college football, 47 NBA legs on Nov 20, 24 and 25 (no box file on disk) and 5 NHL legs.

**Checks on the grader.** (a) Every one of the 704 win/loss rows in the CSV agrees with its own recorded stat, line and side. (b) My box-score grader returned the same stat value as the ledger on 633 of 633 NBA and NHL legs it could match. (c) Slip totals reproduce: Dec 17 `1408`, `1523`, `nbaalt_1424` at 11/16 each; Dec 25 at 10, 12, 14 and 9; Nov 25 `mainlines_1114` at 13/16, matching the autopsy and the reconciliation.

**Limits.** NFL legs of the Nov 10–27 era (sacks Less, anytime TD Less) are not in the leg table, so that era's hit rate here (76.7% on 253 NBA and NHL legs across all slip files, drafts included) is lower than the autopsy's 82.0% on final slips. Sharp-book prices exist for 143 graded legs. The 3.75 MB `pick_log_snapshot.json.gz` and the odds parquet files could not be opened. The leg table contains only legs some builder chose, so it cannot describe unchosen board legs.

---

## 2. The record in one table

Slip-level results are quoted from the autopsy; leg-level columns are measured here on unique graded legs from every slip file.

| Era | Final slips [Q] | Avg hits / 16 [Q] | Unique graded legs [M] | Hit rate [M] | Mean Dabble no-vig [M] | Legs at anchor ≥ 0.80 [M] |
|---|---:|---:|---:|---:|---:|---:|
| Oct 21–Nov 6 | 19 | 9.47 | 303 | 60.1% | not recorded | 3 |
| Nov 10–27 | 17 | 12.94 | 253 | 76.7% | 0.814 (n 172) | 95 |
| Nov 28–Dec 11 | 19 | 10.16 | 294 | 62.9% | 0.632 (n 293) | 1 |
| Dec 16–25 | 6 | 11.17 | 112 | 67.9% | 0.557 (n 96) | 0 |

Entered slips [Q]: 12 entries on Dec 8, 10 and 11, $22.23 staked, recorded result −$17.41, none won, best 13/16. Ten of the 12 recorded payouts are estimates scaled from the standard table, not app readings.

What sixteen independent legs at one probability do [C]:

| Leg probability | Expected hits | P(13+) | P(14+) | P(15+) | P(16/16) |
|---:|---:|---:|---:|---:|---:|
| 0.556 | 8.90 | 3.1% | 0.8% | 0.11% | 0.008% |
| 0.632 | 10.11 | 10.5% | 3.3% | 0.67% | 0.065% |
| 0.70 | 11.20 | 24.6% | 9.9% | 2.6% | 0.33% |
| 0.75 | 12.00 | 40.5% | 19.7% | 6.4% | 1.0% |
| 0.80 | 12.80 | 59.8% | 35.2% | 14.1% | 2.8% |
| 0.85 | 13.60 | 79.0% | 56.1% | 28.4% | 7.4% |
| 0.88 | 14.08 | 88.4% | 70.0% | 41.2% | 12.9% |
| 0.90 | 14.40 | 93.2% | 78.9% | 51.5% | 18.5% |

---

## 3. Diagnosis: each candidate cause, with counts

### 3.1 Price level of the selected legs (dominant)

Unique graded legs with an anchor, n = 646 [M]:

| Anchor band | n | Mean anchor | Hit rate | Nov 10–27 | Nov 28–Dec 11 | Dec 16–25 |
|---|---:|---:|---:|---:|---:|---:|
| below 0.55 | 105 | 0.513 | 53.3% | 22 | 46 | 36 |
| 0.55–0.65 | 247 | 0.600 | 65.2% | 63 | 128 | 56 |
| 0.65–0.70 | 90 | 0.667 | 64.4% | 19 | 67 | 4 |
| 0.70–0.80 | 105 | 0.765 | 76.2% | 54 | 51 | 0 |
| 0.80–0.90 | 52 | 0.847 | 86.5% | 51 | 1 | 0 |
| 0.90+ | 47 | 0.916 | 97.9% | 44 | 0 | 0 |

- Legs at 0.80+ hit 91 of 99 (91.9%) at a mean anchor of 0.880. Legs at 0.70+ hit 171 of 204 (83.8%).
- After Nov 27: 337 of 389 legs below 0.70, 52 between 0.70 and 0.80, 1 above 0.80.
- The 20 slip files of Dec 16–26: 281 of 304 priced leg rows (92.4%) below 0.60, and 1 at 0.70 or higher [M].
- Recorded multiplier and hit rate [M]: 0.5x 69.5% (n 128), 0.6x 73.6% (87), 0.7x 60.9% (64), 0.8x 57.1% (77), 1.0x 57.1% (49). The 0.8x legs the Dec 10–26 builders preferred carried a mean market probability of 0.557.

The hit rate in each band is what the band's price says. The slips changed bands.

### 3.2 Calibration against the claimed probability

Unique graded legs, each probability scored where it exists [M]:

| Probability | n | Mean claimed | Hit rate | Gap | Brier | Log loss |
|---|---:|---:|---:|---:|---:|---:|
| Raw model `model_p` | 753 | 66.6% | 63.5% | −3.1 pts | 0.2315 | 0.6561 |
| Slip `p_est` | 487 | 69.4% | 70.4% | +1.0 | 0.1943 | 0.5669 |
| Dabble no-vig | 565 | 67.6% | 69.9% | +2.3 | 0.1968 | 0.5742 |
| Book no-vig (Nov 10–14) | 143 | 66.7% | 67.1% | +0.4 | 0.2046 | 0.5894 |
| Best anchor | 646 | 66.5% | 69.0% | +2.5 | 0.2004 | 0.5825 |

The samples differ by row, so the Brier scores are not comparable across rows; section 4 gives the paired comparison.

Raw model by band [M]:

| `model_p` band | n | Claimed | Hit | Gap |
|---|---:|---:|---:|---:|
| 0.55–0.60 | 137 | 57.8% | 59.1% | +1.3 |
| 0.60–0.65 | 170 | 62.6% | 60.6% | −2.0 |
| 0.65–0.70 | 165 | 67.2% | 64.8% | −2.4 |
| 0.70–0.75 | 69 | 72.5% | 66.7% | −5.8 |
| 0.75–0.80 | 62 | 77.1% | 59.7% | −17.4 |
| 0.80–0.85 | 37 | 82.3% | 73.0% | −9.3 |
| 0.85–0.90 | 17 | 87.1% | 76.5% | −10.6 |
| 0.90+ | 31 | 92.8% | 90.3% | −2.5 |

- Above 0.70 the raw model claimed 79.6% and hit 69.9% (151 of 216), a gap of −9.7 points.
- The gap is mostly October: −18.1 points on 92 legs through Nov 6, against −3.3 points on 124 legs from Nov 10 on. Later builders stopped selecting the extreme raw-model legs (CLA-019 finding 4), which hides the fault without repairing it.

Dabble no-vig by band [M]: 0.50–0.55 claimed 52.1% hit 58.3% (n 72); 0.55–0.60 57.4% / 60.4% (96); 0.60–0.65 62.3% / 66.0% (97); 0.65–0.70 66.7% / 64.7% (85); 0.70–0.75 73.0% / 80.0% (30); 0.75–0.80 77.8% / 74.7% (75); 0.80–0.85 81.5% / 88.9% (27); 0.85–0.90 88.2% / 86.2% (29); 0.90+ 91.2% / 97.7% (43). No band is overconfident by more than 3 points.

### 3.3 Model-versus-market disagreement

409 unique graded legs with both a model probability and a Dabble no-vig [M]:

| Model minus market | n | Hit | Market | Model |
|---|---:|---:|---:|---:|
| below −7 pts | 24 | 75.0% | 67.4% | 56.4% |
| −7 to −3 | 38 | 68.4% | 66.6% | 62.3% |
| −3 to +3 | 150 | 70.0% | 65.9% | 66.1% |
| +3 to +7 | 135 | 69.6% | 63.3% | 68.3% |
| +7 to +15 | 59 | 50.8% | 59.5% | 68.2% |
| +15 or more | 3 | 33.3% | 63.0% | 81.8% |

- Model 7+ points above the market: 31 of 62 hit, 6 fewer than the market price implies (37.0). Against the market price z = −1.6; against the model's own claim z = −3.2.
- Book-priced legs (Nov 10–14) show the same thing: model 7+ points above the book, 6 of 20 hit (30.0%) against a book 52.2% and a model 60.9% (z = −2.0 against the book).
- Model 7+ points below the market: 18 of 24 hit, 1.8 more than the market implies. The sample is small, but the direction is opposite to what a "market may be stale" drop assumes.
- The Dec 16–26 slip files carried 64 legs with the model more than 7 points above the market across 20 files, 3.2 per slip [M]. At about 0.1 lost legs per such leg, that is roughly 0.3 legs per slip.

### 3.4 Side bias

| Cut | n | Hit |
|---|---:|---:|
| Less, all unique graded legs | 756 | 66.5% |
| More | 206 | 65.0% |

On the 409 legs with both probabilities [M]:

| Sport, side | n | Hit | Market | Model | Hit − market | Hit − model |
|---|---:|---:|---:|---:|---:|---:|
| NBA Less | 143 | 69.9% | 66.0% | 68.9% | +3.9 | +1.0 |
| NBA More | 52 | 63.5% | 58.1% | 60.0% | +5.4 | +3.5 |
| NHL Less | 151 | 64.9% | 66.1% | 69.2% | −1.2 | −4.3 |
| NHL More | 63 | 68.3% | 61.1% | 58.5% | +7.2 | +9.8 |

The model leans Less in the NHL (−4.3 on Less, +9.8 on More; standard errors 3.9 and 5.9 points). The market does not. No side ban is supported; anchoring removes the model's lean. Side mix is a separate fact: 78.6% of the unique graded legs were Less.

### 3.5 Sport and market mix

Sport [M]: NBA 303 of 476 (63.7%), NHL 307 of 446 (68.8%), NFL 27 of 40 (67.5%, October only; NFL legs from Nov 10–27 were not regraded here).

Markets with 25 or more unique graded legs [M]:

| Market | n | Hit | Mean anchor (n) | Mean model (n) |
|---|---:|---:|---:|---:|
| NBA threes Less | 160 | 60.0% | 0.610 (88) | 0.644 (145) |
| NHL assists Less | 129 | 79.1% | 0.761 (129) | 0.776 (51) |
| NHL shots on goal Less | 116 | 59.5% | 0.576 (69) | 0.672 (109) |
| NHL points Less | 73 | 54.8% | 0.642 (49) | 0.686 (63) |
| NBA assists Less | 65 | 58.5% | 0.574 (18) | 0.645 (64) |
| NHL points More | 47 | 68.1% | 0.623 (43) | 0.597 (41) |
| NBA rebounds Less | 44 | 61.4% | 0.559 (33) | 0.634 (41) |
| NBA double-double Less | 42 | 92.9% | 0.876 (42) | 0.875 (30) |
| NBA threes More | 36 | 61.1% | 0.628 (28) | 0.654 (34) |
| NHL goals Less | 35 | 97.1% | 0.909 (35) | 0.717 (3) |
| NHL shots on goal More | 32 | 62.5% | 0.601 (23) | 0.601 (23) |
| NBA points Less | 28 | 57.1% | 0.517 (11) | 0.596 (28) |
| NBA points + rebounds + assists Less | 25 | 56.0% | 0.528 (6) | 0.600 (24) |

- The "leak" markets are mostly low-priced markets that hit at their price: NBA threes Less 60.0% at 0.610, NHL shots Less 59.5% at 0.576, NBA assists Less 58.5% at 0.574. A list-based ban adds nothing a price floor does not already do.
- NHL points Less is the one market under its price: 54.8% against 0.642 on the 49 anchored legs (z about −1.4). It keeps a stricter gate (section 6.5).
- NHL shots on goal Less is where the model is furthest from the market: model 0.672, market 0.576, hit 59.5%.

### 3.6 Correlation inside slips

Residual correlation of leg pairs on the same date, residual = (hit − anchor) / sd [M]. Standard errors treat pairs as independent and are too small.

| Pair type | Pairs | Mean residual product | SE |
|---|---:|---:|---:|
| Different games | 12,732 | +0.047 | 0.010 |
| Same game, opposing teams, same side | 524 | +0.017 | 0.046 |
| Same game, opposing teams, opposite sides | 257 | −0.026 | 0.059 |
| Same team, same side, NBA | 331 | +0.113 | 0.056 |
| Same team, same side, NHL | 141 | +0.188 | 0.109 |
| Same team, opposite sides, NBA | 133 | +0.069 | 0.082 |
| Same team, opposite sides, NHL | 65 | −0.203 | 0.119 |

- The cross-game figure is not game dependence. It is slate-level drift in calibration: whole slates ran above or below their prices (the Nov 10–27 legs beat their anchors as a group).
- Slip-level dispersion separates cleanly by how the slip was priced [M]:

| Slips (16 legs, all graded) | n | Mean hits | Mean claimed | Variance ratio |
|---|---:|---:|---:|---:|
| Every leg priced by Dabble no-vig | 30 | 11.10 | 10.51 | 1.09 |
| Priced by raw model only (17 of 19 from Oct 21–Nov 6) | 19 | 9.16 | 10.48 | 2.20 |

- Concentration [M], 49 priced slips: at most 2 legs per game, 15 slips, 11.53 hits against 11.44 claimed; exactly 3, 13 slips, 9.92 against 10.26; 4 or more, 21 slips, 9.76 against 9.97. Concentrated slips were built from lower-priced legs and ran 0.2–0.3 legs under their claims.

Correlation changes the spread of outcomes more than the average. The one structure to forbid is a More and a Less on the same team (CLA-055 measured −0.29 ± 0.13 on 58 NHL pairs; here −0.20 ± 0.12 on 65).

### 3.7 Stale lines

| Measure | Count |
|---|---|
| Dabble provenance candidates across 23 waves (Dec 9–26) | 632, of which 0 allowed [M] |
| Flagged `QUOTE_OLD` | 408 (64.6%) [M] |
| Flagged `GAME_STARTED_OR_IMMINENT` | 98 [M] |
| Dec 25–26 slip legs (13 slips, 208 leg rows) with Dabble price last changed 30+ min before the build | 164 (78.8%) [M] |
| Same, 120+ min before the build | 108 (51.9%) [M] |
| Dec 16 `1531`: legs whose Dabble price changed between the 11:01 AM build and the 3:31 PM recheck | 13 of 14; 9 moved against the selected side [M] |
| Dec 25–26 rechecks that found a changed price | 3 of 208 (rechecks ran within minutes of the build) [M] |

A Dabble price that has not changed for hours is not an error by itself. It is the condition under which Dabble's no-vig can lag a market that has moved. On the Dec 26 v2.1 dry run, the 10 legs with both prices differ by 3.0 points on average, and on all four double-double Less legs Dabble read higher than the book consensus (by 1.3, 1.8, 5.4 and 6.3 points) [Q, arithmetic mine]. Whether stale-priced legs hit less often cannot be measured from disk: no slip before Dec 25 stores `price_updated`, and the two graded slates that do are too few.

### 3.8 Grading errors

- 704 of 704 ledger rows agree with their own recorded stat, line and side [M]. No line was an integer, so no push occurred.
- Independent regrade from ESPN and NHL box files: 633 of 633 matched [M]. GB-151 reports 942 of 942 [Q].
- 7 of 711 CSV rows are unresolved (4) or void (3) [M]. The autopsy counts 9 unresolved and 3 void in 1,833 rows [Q].
- Ten of the 12 entered-slip payouts in `results_ledger.csv` are estimates [Q]. The hit counts are sound; the dollar figures for shielded slips are not app readings.

Grading is not a cause of the misses.

### 3.9 Legs with no model probability

| Measure | Count |
|---|---|
| Provenance candidates flagged `NO_MODEL_P` | 13 of 632 (Dec 11: 5; Dec 16: 2 and 4; Dec 17: 2) [M] |
| Provenance candidates `UNCALIBRATED` once staleness is ignored | 619 of 632; `cal_blend_v1` is `live: false` [M] |
| Unique graded legs with no model probability | 209 of 962 (21.7%) [M] |
| Their hit rate | 159 of 209 = 76.1%, against 478 of 753 = 63.5% for modeled legs [M] |
| Nov 10–27 only | 156 unmodeled at 82.1% (mean market 0.822); 97 modeled at 68.0% [M] |
| Nov 28–Dec 11 | 35 unmodeled at 57.1% (mean market 0.591); 259 modeled at 63.7% [M] |
| Largest unmodeled groups | NHL assists Less 78 legs 82.1%; NHL goals Less 32 legs 96.9%; NBA double-double Less 12 legs 91.7% [M] |
| Dec 26 v2.1 dry run: board rows skipped as `no_model_market` | 840 of 2,220 [Q] |

Unmodeled legs did well when they were heavy market favourites and poorly when they were not. The price explains both. Requiring a model is still right, because a leg with no independent estimate has no check against a wrong or stale price. The requirement has to be met by building models for the high-probability markets (section 6.4).

### 3.10 Ranking of causes

| Rank | Cause | Size |
|---:|---|---|
| 1 | Legs selected at 0.55–0.63 market probability | About 4 of the 7.1 expected misses per slip at 0.556, against a 0.80 slip (3.2 expected misses) [C] |
| 2 | High-probability supply left the pool (standing exclusions, app not offering the side, `NO_MODEL_P` drop, payout-first ranking) | 95 legs at 0.80+ in Nov 10–27; 1 since [M] |
| 3 | Raw-model claims | −1.32 hits per slip against claims on model-priced slips; −9.7 points above 0.70 [M] |
| 4 | Model-above-market legs | About 0.3 legs per recent slip [M] |
| 5 | Stale quotes | 64.6% of candidates flagged; effect on hits not measurable yet [M] |
| 6 | Same-team opposed pairs and concentration | 0.2–0.3 legs per concentrated slip, not significant [M] |
| 7 | Side bias | Model-only, NHL, about 4 points; absent in the market [M] |
| 8 | Grading | None found [M] |

---

## 4. Walk-forward tests

All fits use only dates before the test date. Differences carry date-clustered standard errors.

### 4.1 Shrinking the model toward the anchor, Dabble legs

451 unique graded legs with a model probability and an anchor on 23 dates. A date is tested once 80 earlier legs exist: 370 test legs on 18 dates from Nov 19 to Dec 25, hit rate 66.5% [M].

| Probability | Brier | Log loss | Brier minus anchor |
|---|---:|---:|---:|
| Anchor as is | **0.2172** | **0.6228** | — |
| Raw model | 0.2202 | 0.6301 | +0.0030 ± 0.0025 |
| Fitted blend, intercept and weight | 0.2197 | 0.6292 | +0.0025 ± 0.0018 |
| Fitted blend, weight only | 0.2190 | 0.6275 | +0.0019 ± 0.0012 |
| Refitted anchor (intercept and slope) | 0.2195 | 0.6276 | +0.0024 ± 0.0022 |
| Fixed weight 0.15 on the model | 0.2172 | 0.6230 | +0.0001 ± 0.0004 |
| Fixed weight 0.50 | 0.2180 | 0.6246 | +0.0008 ± 0.0013 |

- The fitted weight on the model's log-odds gap was negative in all 18 refits: −1.18 at the first, −0.38 at the last. On the full sample: −0.25 overall, +0.16 for NBA (n 227), −0.59 for NHL (n 224).
- Refitting the anchor does not help out of sample. On the full sample its intercept is +0.095 and its slope 1.009.
- The paired model-against-market gap on all 409 legs with both: Brier 0.2173 against 0.2128, difference +0.0045 ± 0.0026. `p_est` against the market on 346 legs: 0.2138 against 0.2117, +0.0021 ± 0.0012. Blending the model in made the ranking probability slightly worse.

**Reading:** the supported shrink weight is zero. A weight up to 0.15 costs nothing measurable and gains nothing measurable.

### 4.2 Same test on 13,215 Kalshi NBA legs

Production calibrated probability against the bid-ask mid, Dec 3–25, 17 dates; first four dates train only; 11,439 test legs on 13 dates [M].

| Probability | Brier |
|---|---:|
| Kalshi mid | **0.13660** |
| Production `cp` | 0.13838 |
| Walk-forward blend | 0.13665 |

Production minus mid: +0.00205 ± 0.00086 by date. Fitted weight on the model gap: negative in all 13 refits (−0.55 to −0.13). The venue and leg types differ from Dabble's, so this is supporting evidence about the model, not about Dabble.

### 4.3 Selection replay

Five dates had 24 or more distinct players with a graded leg carrying both probabilities. Top 16 by each score, one leg per player [M]:

| Ranked by | Hits / 80 | Mean anchor of picks |
|---|---:|---:|
| Anchor | 57 (71.3%) | 0.627 |
| `p_est` | 58 (72.5%) | — |
| Raw model | 54 (67.5%) | 0.614 |
| Model minus anchor ("edge") | 44 (55.0%) | 0.564 |

Ranking by apparent edge is the worst rule by 13 legs in 80. Five dates and pools of already-selected legs make this an illustration, not a test.

### 4.4 The GB-151 backtest of v2.1 [Q]

v2.1 built a valid 16 on 8 of 11 saved boards and averaged 12.75/16 at a mean market probability of 0.789, against 11.31/16 for the slips actually saved. Four of its slips were 16 double-double Less legs (14, 15, 16 and 15 hits). Four cautions:

1. The v2.1 changes were written after examining these slates; its own bug list cites Nov 18–23. The result is in-sample.
2. The saved boards carry no model probability for double-double, so the model gates were inactive on exactly the legs that drive the result.
3. No sharp snapshot exists for any saved board; the backtest anchors on Dabble no-vig.
4. The four all-double-double slips are estimated at 0.11x by the multiplicative estimator, 23.3x by its high bracket, and about 1.4x by CLA-019's law at their average price (decimal about 1.14) [C]. A slip that goes 16/16 and returns the stake is not a win in dollars.

---

## 5. Audit of the v2.1 builder

State read: `build_dabble16_v2.py`, 1,335 lines, commit `d56fdf33e` (6:48 PM PT). An earlier version (5:50 PM) was read first; line numbers below are from the later one.

**Right:** `compute_p_est` returns the market anchor (line 583). Core-sport gate. Probability floor 0.70 with flagged fill. Anchor means market ≥ 0.80. Payout repair cannot trade an 80% leg for a 55% leg. Exactly 16 or a no-slip reason.

**Defects:**

| # | Defect | Where | Consequence |
|---:|---|---|---|
| D1 | Book quote age is never checked. The Odds API market `last_update` is not read; the cache is accepted for 20 minutes by file time. | `fetch_odds_api`, `build_sharp_index` | A book price hours old can be the anchor |
| D2 | One book can be the "consensus". `use = sharp if sharp else …` takes the median of whatever is present, with no minimum count. | `sharp_consensus` | A single BetOnline price outranks five major books |
| D3 | `_alternate` markets are merged into the main market key. | `build_sharp_index` | Alt ladders carry more hold; proportional de-vig error grows at the extremes (CLA-041: ±2.6 points at 90% with 6.7% hold) |
| D4 | Exact line match only. | `sharp_consensus` | No anchor when the books hang 1.5 and Dabble hangs 0.5 or 2.5; the leg silently falls back to Dabble no-vig |
| D5 | Dabble's own price age is recorded (`price_updated`) and never gated. | candidate build, line 1025 | 51.9% of recent legs had a price unchanged for 2+ hours (section 3.7) |
| D6 | Legs are dropped when the model is 10+ points below the anchor. | line 559 | Those legs hit 75.0% against a market 67.4% (n 24); the rule removed 65 sides in the Dec 26 dry run |
| D7 | Double-double `model_p` assumes points, rebounds and assists are independent. | line 983 | Shared minutes make the three move together, so the proxy understates double-doubles and overstates Less: 91.4%, 93.7%, 96.0%, 93.6% against markets of 81.3%, 90.4%, 86.8%, 80.1% in the dry run |
| D8 | "Model required" is met by skipping 840 of 2,220 board rows that have no model. | gate stats | The high-probability supply stays thin: 8 players at 0.80+ on Dec 26 |
| D9 | One payout estimate is treated as the number. | `payout_all16` | The same slip is 0.61x, 23.3x or about 65x depending on the estimator; the 20x repair target acts on the least reliable of them |

Also: the leak-market list is static (section 3.5 shows price explains four of the five), and no held slip stores the book snapshot it was anchored on, so the next backtest will again have no sharp prices.

---

## 6. The overhaul

### 6.1 Why a sharp anchor, stated without overclaiming

Measured: a market price is calibrated on these legs and the model is not. Not measured: that a book consensus is better than Dabble's own no-vig. On the 62 legs with both (Nov 10–14) they differed by 0.65 points on average and scored the same (Brier 0.1773 book, 0.1779 Dabble). The 27 legs with a Pinnacle price are from a single date and support no conclusion.

The sharp anchor is specified as primary for four reasons that do not depend on that comparison:

1. **Coverage.** Dabble shows one side only on many alt and shield lines. All 16 legs of Dec 17 `nbaalt_1424` had no Dabble no-vig and were priced on the raw model.
2. **Freshness.** Dabble prices sit unchanged for hours (section 3.7).
3. **Independence.** A venue's own price cannot detect that venue's own error. Section 3.7's double-double gap (Dabble above the books on 4 of 4) is the kind of thing only a second source shows.
4. **De-vig error.** A low-hold book bounds the fair price more tightly at 85–95% (CLA-041 section 4).

Dabble no-vig is logged beside the sharp anchor on every leg, and section 10 makes "sharp anchor at least as good as Dabble no-vig" a promotion test.

### 6.2 Anchor ladder

Inputs per candidate leg: Odds API event odds for the player market (`regions=us,us2,eu` so Pinnacle is included; main markets and `_alternate` markets kept separate), each book's `last_update`; Dabble decimal for both sides and `price_updated`.

| Tier | Requirement | Anchor |
|---|---|---|
| T1 | Pinnacle two-sided at the exact Dabble line, quote ≤ 20 min old | Median of the sharp-set books present (Pinnacle, Circa, BetOnline) |
| T2 | No Pinnacle; at least one sharp-set book plus at least one other book at the exact line, each ≤ 20 min old | Median of the sharp-set books |
| T3 | At least three major books (FanDuel, DraftKings, BetMGM, Caesars, BetRivers, Fanatics, ESPN Bet, Bovada) at the exact line, each ≤ 20 min old | Median |
| T3b | No exact line; at least three sharp or major books at another line; low-count stat only (NHL shots, points, assists; NBA threes, steals, blocks) | Each book's price translated to the Dabble line through a Poisson mean, then the median; `anchor_translated = true` |
| T4 | No book anchor; Dabble two-sided, `price_updated` ≤ 30 min old | Dabble proportional no-vig |
| T5 | None of the above | No anchor; leg is `UNANCHORED` and ineligible |

Rules:

- **De-vig per book:** compute proportional and power de-vig; use the lower value for the selected side. For a favourite at a normal positive hold that is the proportional value. Record both.
- **Dispersion:** if the books used differ by more than 6 points, flag `ANCHOR_DISPERSED`.
- **Cross-check:** when a book anchor exists and differs from Dabble no-vig by more than 8 points, exclude the leg (`SHARP_DABBLE_GAP_GT_8PP`). v2.1 already does this; it removed 17 of 800 matched sides on Dec 26.
- **Main and alternate markets** are indexed separately. An alternate-market price may anchor only a T3 or T3b leg.
- **Snapshot:** the raw book rows used for every selected leg are stored with the held slip (section 9.2).

The 20- and 30-minute ages and the 6-point dispersion flag are [P]. The 8-point cross-check is v2.1's value, also [P].

### 6.3 Shrink toward the anchor

```
a      = anchor probability (section 6.2)
m      = model probability (section 6.4)
p_s    = sigmoid( logit(a) + w_sport * (logit(m) - logit(a)) )
p_s    = min( a + 0.02, max( a - 0.05, p_s ) )
p_final = calibrator_cell( p_s )            # section 6.4; identity until the cell is live
```

- `w_sport` = **0** for every sport at launch [M: section 4]. The model therefore does not move the probability; it gates (section 6.5).
- `w_sport` may be raised to at most 0.15 for a sport only after that sport passes criterion P5 in section 10.
- The +2 / −5 point bounds are [P]. The upward bound is tighter because upward model disagreement is the measured failure.

### 6.4 Every leg carries a modeled, calibrated probability

A leg is eligible only if `p_model` comes from a model registered for its (sport, stat) and its calibrator cell has a recorded state. Registry at launch:

| Sport, market | Model | State |
|---|---|---|
| NBA points, rebounds, assists, threes, combinations | Production pmf, `data/predictions/nba_<date>.json` | Exists |
| NHL shots on goal, points | Production v3 pmf, `data/predictions/nhl_<date>.json` | Exists |
| NBA double-double, triple-double | New `nba_dd_v1`, replaces the independence proxy | To build |
| NHL assists 0.5 | New `nhl_assist_v1` | To build |
| NHL goals 0.5 | From the production points and shots pmfs | To build; market stays under the Nov 25 standing exclusion regardless |
| NFL, NCAAF, NCAAB, MLB props | None registered | `UNMODELED`; ineligible until a model is registered. NFL props also remain off under CoS-028 |

`nba_dd_v1`, features as of the player's last completed game:

- `dd_n20`: games played among the team's last 20.
- `dd_rate20`: share of those games with at least two of points, rebounds, assists, steals, blocks at 10 or more.
- `dd_proxy`: the current independence value from the production pmfs.
- `min_ratio`: projected minutes divided by the mean minutes over those games, clipped to 0.7–1.3.
- `p_dd = (10 * dd_proxy + dd_n20 * dd_rate20) / (10 + dd_n20)`, then scaled by `min_ratio` and clipped to 0.01–0.99. Less = 1 − `p_dd`. Triple-double is the same with three categories.

`nhl_assist_v1`:

- `a_pg = (season assists + 12 * position mean) / (games played + 12)`; position mean measured from the season's box scores.
- `toi_ratio`: projected time on ice divided by season mean, clipped to 0.7–1.3.
- `opp_factor`: opponent goals against per game divided by league mean.
- `lambda = a_pg * toi_ratio * opp_factor`; `p_less = exp(−lambda)`.

Both are [P] designs and have not been fitted or tested. Their job at launch is the gate in section 6.5; they do not move `p_final` while `w = 0`.

**Calibrator.** One cell per (sport, stat, side): `logit(p') = a + b * logit(p)`, fitted weekly on graded shadow legs from earlier dates only, and shrunk to identity by `n / (n + 300)`. States: `identity_pending` (fewer than 150 graded legs; `p_final = p_s`), `platt_shrunk_n<k>`, `suspended` (cell fails K1 in section 10). The provenance rule that marks every Dabble leg `UNCALIBRATED` because `cal_blend_v1` is not live (619 of 632 candidates) needs a matching change by the rules owner: the calibrated probability for a Dabble leg is `p_final` from this registry, and `cal_blend_v1` stays off.

### 6.5 Leg eligibility

A leg is excluded when any code applies; all codes are logged.

| Code | Rule | Basis |
|---|---|---|
| `NON_CORE_SPORT` | Sport not NBA, NFL, NHL, NCAAB, NCAAF, MLB | Standing rule |
| `PERIOD_NOT_FULL_GAME` | Quarter, half, period or inning market | Existing rule |
| `MULTIPLIER_OUTSIDE_0.5_1.0` | Boost above 1.0x | Autopsy: boosts 6 of 13 [Q] |
| `AVAILABILITY_GATE` | Out, doubtful, questionable, day-to-day; did not play the team's last game; NBA minutes floor 12; goalie unconfirmed where relevant; side listed in `app_not_offered.json` | Existing rules |
| `STANDING_EXCLUSION` | NHL goals Less (Nov 25); NHL assists Less 0.5 until the app shows the side (Dec 3); NFL props (CoS-028) | Standing orders; not reversed here |
| `UNMODELED` | No registered model | Section 6.4 |
| `UNANCHORED` | Tier T5 | Section 6.2 |
| `MODEL_ABOVE_ANCHOR_GT_7PP` | `m − a > 0.07` and `a < 0.75` | 31 of 62 [M] |
| `SHARP_DABBLE_GAP_GT_8PP` | Book anchor and Dabble no-vig differ by more than 8 points | [P], v2.1 |
| `NHL_POINTS_LESS_BELOW_75` | NHL points Less with a T1–T3 anchor below 0.75, or any T4 anchor | 54.8% against 0.642, n 49 [M] |

Flag only, not exclusion: `MODEL_BELOW_ANCHOR_GT_10PP` (replaces v2.1's drop; 18 of 24 hit [M]), `ANCHOR_DISPERSED`, `STALE_BOOK_QUOTES_DROPPED`, `BELOW_PROB_FLOOR`.

The static leak-market list is retired except for NHL points Less. The price floor below does that work.

### 6.6 Building the slip: exactly 16

1. Score every candidate; keep eligible legs.
2. Sort by `p_final` descending; ties within 0.001 go to the better anchor tier, then the higher multiplier.
3. Greedy fill under these constraints:
   - one leg per player;
   - at most 4 legs per game and 3 per team [P; v2.1 uses 4 per game];
   - never a More and a Less on the same team [M: section 3.6];
   - **player rule:** a player's lines are considered best-first. If the best line is blocked by a cap, the player is skipped and the slot goes to another player. A lower-probability line on the same player is never substituted.
4. Floor: legs need `p_final ≥ 0.70`. If fewer than 16 clear it, fill with the highest remaining legs at 0.65+, then lower, and flag `BELOW_PROB_FLOOR` with the count. The target is 0.80.
5. If 16 legs cannot be placed: `NO_SLIP` with the reason. Never a shorter slip.
6. No payout-driven swap. The payout is reported, not optimized. This removes v2.1's 20x repair, which acts on an estimate that is uncertain by two orders of magnitude (section 7).
7. Six backups, each the next-best eligible leg that keeps the slip valid when it replaces a named leg. A backup is used only when its leg's player is ruled out or its price moves; rerun the scorer first.

Diagnostics written with every slip: expected hits; average and minimum `p_final`; counts at 0.80+ and below 0.70; P(16), P(15+), P(14+), P(13+) for independent legs and again with a common slate shock of sd 0.25 on the log-odds scale ([P], sized from the variance ratios in section 3.6); anchor tier counts; three payout estimates and, when present, the app total with dollar expectations.

Dispersed tails for reference [C], sixteen legs at one probability:

| Leg probability | P(13+) independent | P(13+) with shock | P(16/16) independent | P(16/16) with shock |
|---:|---:|---:|---:|---:|
| 0.70 | 24.6% | 26.4% | 0.33% | 0.55% |
| 0.85 | 79.0% | 77.1% | 7.4% | 8.3% |
| 0.88 | 88.4% | 86.7% | 12.9% | 13.7% |

### 6.7 Thresholds in one place

| Name | Value | Label |
|---|---:|---|
| Shrink weight, all sports | 0 | M |
| Maximum shrink weight after P5 | 0.15 | M |
| Bounds around the anchor | +0.02 / −0.05 | P |
| Book quote age | 20 min | P |
| Dabble price age for T4 | 30 min | P |
| Books for T3 / T3b | 3 | P |
| Dispersion flag | 0.06 | P |
| Book-versus-Dabble exclusion | 0.08 | P |
| Model-above-anchor exclusion | 0.07 when anchor < 0.75 | M |
| Probability floor / target | 0.70 / 0.80 | M |
| Per game / per team | 4 / 3 | P |
| Calibrator live at / shrink pseudo-count | 150 legs / 300 | P |
| Slate shock sd | 0.25 | P |

---

## 7. Hit probability and dollars

The brief ranks leg hit probability above quote EV, and the selector does. The dollar consequence still has to be stated.

Per-leg multipliers fall as the price shortens, so a high-probability slip has a small all-hit total. Three estimates for the v2.1 dry-run slip of Dec 26 (average leg 0.718; decimals 1.11 to 1.74):

| Estimator | All-16 total |
|---|---:|
| `slip_estimator.py`, 7,000x × product of tags [Q] | 0.61x |
| Same, high bracket (shields floored at 0.7x) [Q] | 23.3x |
| CLA-019 law, 10,000x × Π (decimal / 1.875)^1.113 [C] | about 65x |

With the slip's 16 stated probabilities (expected hits 11.48, P(16) 0.42%) and CLA-019's law (total 65.0x), if partial tiers scale with the total: 0.35 per $1, so a **$2.00 entry returns about $0.70** in expectation [C]. An all-double-double slip at decimal 1.14 and 0.88 per leg: total 1.42x, P(16) 12.9%, 0.19 per $1, so **$2.00 returns about $0.39** [C]. If partial tiers do not scale, the same slips are worth many times the stake; CLA-019 put at least 90% on scaling and gave a no-cost way to find out (its tickets T01 and T02, still open).

Consequences for the overhaul:

- The slip is selected on probability alone.
- No entry is recommended from an estimate. The Dabble betslip total is recorded for every shadow slip (section 9.2), and CLA-019 section 6.4's entry check applies to any real entry.
- Until the app totals are on file, the honest statement to Blaine is: the new slips should hit far more legs, and whether that pays is not yet known.

---

## 8. Prototype scoring code

File: `research/claude_architect/reports/CLA-088_scripts/dabble_anchor_score.py`. Standard library only. It reads no file, calls no API and writes nothing.

**It has not been executed.** Python was denied in this runner. `self_test()` checks the functions against values computed independently with `jq` in this session; run `python3 …/dabble_anchor_score.py` first and expect `PASS`.

### 8.1 Contents

| Function | Purpose |
|---|---|
| `devig_proportional`, `devig_power`, `devig_conservative` | Two-way de-vig; lower of the two |
| `translate_over_poisson` | Book line to Dabble line for low-count stats |
| `build_anchor` | Tier ladder of section 6.2 with staleness and dispersion flags |
| `shrink_to_anchor` | Section 6.3 |
| `platt_shrunk` | Section 6.4 calibrator |
| `score_leg` | One shadow row with eligibility codes (section 9.1) |
| `poisson_binomial`, `dispersed_pmf`, `hedge_value`, `slip_diagnostics` | Slip distribution, slate shock, Hedge table value under both payout hypotheses, dollars |
| `select_16` | Exact-16 greedy with the player rule; returns `NO_SLIP` otherwise |

### 8.2 Core, as pseudocode

```
for leg in board:
    anchor = build_anchor(book_quotes[leg], leg.line, leg.side, dabble_prices[leg])
    row    = score_leg(leg, w_by_sport, calibrators)        # p_model, p_anchor, p_final, codes
rows  = [r for r in rows if r.eligible]
slip, reason = select_16(rows)                              # 16 legs or NO_SLIP
if slip:
    diag = slip_diagnostics([r.p_final for r in slip], app_total=read_from_betslip_or_None)
write shadow rows (every candidate), slip file, diagnostics
```

### 8.3 Golden values in `self_test()` [C]

| Check | Value |
|---|---:|
| Proportional de-vig of 1.48 / 3.12 (matches the stored 0.6783 on a Dec 25 leg) | 0.678261 |
| Power de-vig, same prices | 0.677277 |
| Shrink of model 0.82 toward anchor 0.567 at weight 0.15 | 0.612215 |
| Legs 0.60, 0.62, …, 0.90: expected hits; P(16); P(15+); P(13+) | 12.0; 0.008867; 0.059093; 0.400738 |
| Hedge table value at 0.60, 0.70, 0.85 (first two match CLA-055) | 4.8145; 42.4714; 802.7587 |
| Sixteen at 0.85: P(13+); P(16) | 0.7899; 0.074251 |
| Same with slate shock 0.25: P(13+); P(15+); P(16) | 0.7711; 0.2917; 0.08255 |

---

## 9. Shadow output

### 9.1 Leg rows

`research/dabble_tracking/shadow/anchor_legs_<YYYY-MM-DD>.jsonl`, one row per candidate side per build, eligible or not.

| Field | Type | Note |
|---|---|---|
| `build_id`, `as_of_utc`, `selector_version` | string | One build = one board pull |
| `sport`, `game_id`, `start_utc`, `player`, `team`, `stat`, `side`, `line`, `period` | | |
| `dabble_dec_sel`, `dabble_dec_opp`, `dabble_price_updated_utc`, `dabble_price_age_min`, `multiplier` | | Both sides always stored |
| `p_dabble_novig` | float or null | |
| `anchor_tier` | T1, T2, T3, T3b, T4, T5 | |
| `p_anchor`, `p_anchor_proportional`, `p_anchor_power` | float or null | |
| `anchor_books`, `anchor_n_books`, `anchor_dispersion`, `anchor_translated`, `anchor_max_quote_age_min` | | |
| `p_model`, `model_id`, `model_asof_utc` | | Null model gives `UNMODELED` |
| `gap_model_minus_anchor` | float or null | |
| `w_sport`, `p_shrunk`, `calibrator_cell`, `calibrator_state`, `p_final` | | |
| `eligible`, `reasons[]`, `flags[]` | | Section 6.5 codes |
| `selected`, `slot`, `backup_for` | | Filled for the 16 and the backups |
| `result`, `actual`, `graded_at_utc`, `grade_source` | | Filled by grading; `win`, `loss`, `void`, `unresolved` |

### 9.2 Slip file

`research/dabble_tracking/shadow/anchor_slip_<build_id>.json`:

- `status` (`held_shadow` or `NO_SLIP`), `no_slip_reason`, `delivered: false`, `placed: false`.
- `legs` (exactly 16 or empty), `backups`.
- `diagnostics`: section 6.6 list.
- `payout`: `est_multiplicative`, `est_high_bracket`, `est_cla019_law`, `app_total_observed` (null until read), `app_total_source` (screenshot path), `ev_dollars_h_prop`, `ev_dollars_h_top`, `stake_dollars`.
- `book_snapshot`: raw Odds API rows for the 16 legs and backups (book, market key, line, both prices, `last_update`). No API key, ever.
- `challenger`: the 16 legs the previous production rule would have chosen from the same board, for the paired comparison in section 10.

---

## 10. Promotion criteria

Shadow runs on every slate with eight or more NBA and NHL games combined. Legs count once per (date, player, stat, line, side). Criteria are fixed here before any shadow leg is graded.

**From shadow to "candidate slip sent to Blaine", all of:**

| # | Criterion | Why this size |
|---:|---|---|
| P1 | At least 20 shadow slips on at least 15 slates, at least 320 unique graded selected legs | At a 0.75 hit rate the standard error on 320 legs is 2.4 points |
| P2 | Selected legs: hit rate within 4 points of mean `p_final`; logistic slope of outcome on `logit(p_final)` between 0.8 and 1.25 | A truly calibrated set passes about 90% of the time; a set overconfident by 8 points passes about 5% [C] |
| P3 | Mean hits per shadow slip at least 12.0, and no more than 0.75 below the mean claimed | The old process expects about 10.1 at 0.63 per leg; with a per-slip sd near 1.9 the standard error over 20 slips is 0.43 |
| P4 | Paired with the challenger slips from the same boards: shadow mean hits higher by at least 1.0 | Direct test that the overhaul is why |
| P6 | A valid 16 on at least 60% of qualifying slates; every `NO_SLIP` has a logged reason | Usability |
| P7 | The app all-hit total recorded for at least 10 shadow slips, and one settled reading that decides whether partial tiers scale | Section 7; without it no dollar statement is possible |

**For the sharp tiers specifically:**

| # | Criterion |
|---:|---|
| P8 | On legs with both a T1–T3 anchor and a Dabble no-vig (at least 300 graded): Brier of the book anchor no worse than Brier of Dabble no-vig (date-clustered difference ≤ +1 SE). If it fails, T4 becomes the primary anchor and the book price stays as the cross-check only |
| P9 | On legs where the two differ by 3 to 8 points (at least 100 graded): report which side the outcomes favour. Informational until 100 exist |

**To raise a sport's shrink weight above zero:**

| # | Criterion |
|---:|---|
| P5 | At least 400 graded shadow legs in that sport; the walk-forward fitted weight is positive in at least 80% of weekly refits; and the blend's Brier beats the anchor's with a date-clustered difference at least 2 SE below zero. Cap 0.15 |

**Demotion, any of:**

| # | Trigger |
|---:|---|
| K1 | Over the last 150 graded selected legs, hit rate more than 6 points below mean `p_final` |
| K2 | Three consecutive slates where more than half the selected legs are T4 or flagged for staleness |
| K3 | Any slip written with other than 16 legs, any non-core sport, or any leg with a null model or null anchor |

**Stakes.** Shadow is $0. After promotion a candidate slip is at most $2.00, at most one slip per slate, until 30 promoted slips are graded; entered slips to date were $1.00 to $2.23 [Q]. Nothing here authorizes an entry; that stays with Blaine and the CLA-019 entry check.

---

## 11. Ranked fix list

Ranked by expected effect on legs hit per slip. None of these has been applied; all are for the builder's owner.

| Rank | Fix | Evidence | Effort |
|---:|---|---|---|
| 1 | Keep `p_final` = anchor with shrink weight 0, and lock it with a test that fails if any model term moves the ranking | Section 4: negative fitted weight in 18 of 18 and 13 of 13 refits | Small; v2.1 already does it |
| 2 | Restore high-probability supply by modeling it: `nba_dd_v1`, `nhl_assist_v1`; stop skipping unmodeled markets up front | 209 unmodeled legs hit 76.1%; 840 of 2,220 rows skipped on Dec 26; 8 players at 0.80+ | Medium |
| 3 | Probability floor 0.70, target 0.80, exact 16 or `NO_SLIP`, no payout-driven swap | 337 of 389 recent legs under 0.70; 0.556 gives 8.9 expected hits, 0.80 gives 12.8 | Small |
| 4 | Anchor quality: read `last_update`; tiers with minimum book counts; main and alternate markets apart; lower-of-two de-vig; Poisson line translation; Dabble price age gate | Defects D1–D5; 51.9% of legs with a 2-hour-old Dabble price | Medium |
| 5 | Replace the model-below-market drop with a flag; keep the model-above-market exclusion | 18 of 24 against 31 of 62 | Small |
| 6 | Store both Dabble prices, `price_updated` and the book snapshot with every held slip; write the shadow rows of section 9 | No saved board has a sharp snapshot; staleness effect cannot be measured | Small |
| 7 | Forbid a More and a Less on the same team; cap 4 per game and 3 per team; apply the player rule | −0.20 ± 0.12 on opposed NHL pairs | Small |
| 8 | Report three payout estimates and require the app total before any dollar statement; close CLA-019 T01 and T02 | 0.61x, 23.3x and about 65x for one slip | Small, plus one app reading |
| 9 | Retire the static leak list except NHL points Less | Four of five leak markets hit at their price | Small |
| 10 | Calibration board counts one row per leg and reports by anchor band; ask the provenance rules owner to accept the registry's `p_final` as the calibrated probability for Dabble | 619 of 632 candidates `UNCALIBRATED` for a reason unrelated to the leg | Small, needs the owner |

---

## 12. Limits, and what would change these conclusions

- **Selection.** Every graded leg was chosen by some builder. Calibration of the anchor on unchosen board legs is not shown here; CoS-038 measured Dabble no-vig within 1.5 points on 24,721 deduplicated legs [Q], which is the better evidence for the general claim.
- **Small cells.** The model-below-market result rests on 24 legs, NHL points Less on 49, the book comparison on 62, the selection replay on five dates. Each is labeled where used.
- **Clustering.** Leg outcomes share games and slates. Walk-forward differences use date-clustered errors; pair correlations and band hit rates do not.
- **Missing era detail.** NFL legs of Nov 10–27 and 47 NBA legs were not regraded, so the best era is under-represented at leg level.
- **The sharp anchor's edge over Dabble no-vig is a hypothesis.** P8 can reject it.
- **New models are designs.** `nba_dd_v1` and `nhl_assist_v1` are unfitted.
- **Payout.** Every dollar figure in section 7 depends on an estimator and on whether partial tiers scale. Neither is settled.
- **The prototype has not been run.**
- **Moving target.** The builder changed twice during the day (5:50 PM and 6:48 PM). Section 5 describes commit `d56fdf33e`.

What would overturn the main finding: a shadow sample in which legs at an anchor of 0.80+ hit materially below 0.80, or in which a fitted model weight is reliably positive. Either is testable within the P1 sample.

---

## Appendix A. Reproduction

Everything is in `research/claude_architect/reports/CLA-088_scripts/`:

| File | Content |
|---|---|
| `legs_all.jsonl` | 1,425 leg rows: source, slip, date, league, player, stat, line, side, result, `hit`, `pm` (model), `pe` (`p_est`), `q` (Dabble no-vig), `book`, `pinn`, `mult`, `dec`, `size` |
| `legs_u.jsonl` | 1,089 unique legs with era block `blk` (E1 to Nov 6, E2 to Nov 27, E3 to Dec 11, E4 after) |
| `x_csv.jsonl`, `x_nov.jsonl`, `x_dec16.jsonl`, `x_dec17.jsonl`, `x_dec25.jsonl` | The five graded sources before merging |
| `t_*.jsonl` | Slip-leg and box-score extracts used by the grader |
| `dabble_anchor_score.py` | Prototype (section 8) |
| `README.md` | Method for each table and the two central `jq` programs |
