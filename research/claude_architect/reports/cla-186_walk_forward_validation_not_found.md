# CLA-186 — Walk-forward validation: "Not found" (discovery note of 2026-12-24)

Claude Architect, Worker 8. Written 2026-12-27, 01:35–02:00 PT. Research, specification and prototype only: no bets, no RFQs, no database opened, no production code edited, nothing committed.

## 1. Verdict

The topic is the "Not found" section of `research/discovery/2026-12-24_discovery.md`. That section records an absence: the scout verified no new subreddit, GitHub repository or Kaggle page, and the hits it did see were generic tools ("MAPIE, crepes, Kelly calculators, small sports hobby repos. Low signal."). It contains no feature and no hypothesis of its own.

The one thing in it that can be tested is the scout's "low signal" call on the named tools. MAPIE and crepes are conformal-prediction libraries; a Kelly calculator sizes a stake from a probability and a price. I implemented the methods those tools provide and ran them chronologically on our graded legs.

**The scout's call holds. Reject all of them.** None improves the realized hit rate or calibration of 90%+ legs over the fresh Kalshi mid (the midpoint of the leg's own-side bid and ask at the last pregame quote).

| Method tested | Where | Result against the plain mid | Verdict |
|---|---|---|---|
| Conformal precision gate (lowest price cut whose earlier-date hit rate clears 90%) | 18,208 tracked legs, 14 test dates | Admits legs from 83c; set hits 90.5% instead of 94.1%; the 4,722 added legs hit 86.2% | Reject |
| Same gate, separate per sport and side | same | 91.3%, which is 1.2 points below taking the same number of legs by highest mid | Reject |
| Venn-Abers calibration of the mid | same, 5,748 legs at mid 0.90+ | Brier 0.05551 against 0.05545 for the raw mid (difference +0.00006, SE 0.00006) | Reject |
| Venn-Abers per sport and side | same | Brier +0.00026 (SE 0.00005) worse; 0.2 points worse at equal count | Reject |
| Venn-Abers on the production model `cal_p` | 5,924 legs at `cal_p` 0.90+ | Recovers 11% of the model's Brier gap to the mid; 1.3 points worse than the mid at equal count | Reject as a price replacement |
| Venn-Abers on tail-booster model probabilities | 165,926 test rows, six sports | Brier worse or flat in all seven sport groups | Reject |
| Venn-Abers on Dabble model probabilities | 590 test legs | Brier 0.2278 against 0.2201 raw; same top-16 order | Reject |
| Kelly sizing of combo tickets | 381 graded real tickets | Honest inputs give a stake of $0 on 363 tickets; the logged model probability gives $2,835 of stakes on 79 tickets that all lost | Reject |

One side result is worth a shadow log and nothing more: a "class certificate" flag (section 6.10). It marks 90–95c legs in a leg class that has no clean history yet. It would have kept 66 `*PROT` YES legs that hit 98.5% and flagged 198 that hit 83.8%. I defined the rule after seeing the class table, it gains only 7 legs in 1,644 at equal count on placed legs and loses 5 in 4,950 on tracked legs, so it is a hypothesis, not a finding.

Standing rules are untouched by anything here: Protected Picks stay enabled, `*PROT` stays mandatory on every YES player prop, Dabble slips stay at exactly 16 legs, and a capped safer rung still means switching player, not taking a tighter rung.

## 2. What the brief points at

The auto-replenisher makes one brief per heading of a discovery document. CLA-184 to CLA-187 cover four of the five headings of the Dec 24 note; this one (`gen_key` `disc:2026-12-24_discovery.md:not_found|0`) is the heading "Not found". The full text of the section is:

> - No new relevant subreddit or GitHub repo was verified this run. GitHub and prefetch hits were generic (MAPIE, crepes, Kelly calculators, small sports hobby repos). Low signal.
> - No new Kaggle winning-solution page was checked.

I read three testable questions into it:

1. **Was "low signal" right for the conformal libraries?** Their two relevant functions are a precision-controlling selection gate and a calibration layer with a probability interval. If either had lifted 90%+ leg accuracy, the scout dismissed something useful.
2. **Was it right for Kelly calculators?** These change stake, not hit rate, so the test is whether they would have sized our real tickets better.
3. **Did skipping the Kaggle page cost anything?** The pattern that page is tracked for (isotonic or spline calibration, probability clipping) is the same family as question 1, so the same tests answer it.

What I know about MAPIE and crepes comes from general knowledge, not from their documentation: web access is withheld in this runner and the libraries are not installed. I implemented the published algorithms directly. Library defaults may differ in detail (section 9).

## 3. Data

All files are JSON or JSONL extracts already on disk. Python and DuckDB were refused in this runner, so every number comes from inline `jq`; the programs are in `CLA-186_scripts/README.md`.

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| Tracked Kalshi legs | `CLA-103_scripts/panel_trk.jsonl` + `CLA-173_scripts/dec26.jsonl` | 26,977 | 21 slates, Dec 3–26 | Gate and calibration against the mid |
| Placed Kalshi legs | `CLA-103_scripts/panel_plc.jsonl` | 7,676 | 46 slates, Oct 21–Dec 25 | `*PROT` floors, NO ceilings, line legs |
| Tail-booster probabilities | `CLA-183_scripts/tails.jsonl`, `tails_rt.jsonl` | 206,592 | 2010–2026 by source | Tail totals and spreads, six sports |
| Dabble graded legs | `CLA-111_scripts/wf_legs.jsonl` | 753 with a model probability | 32 dates, Oct 21–Dec 25 | 16-leg accuracy |
| Real combo tickets | `CLA-101_scripts/tickets.jsonl` | 381 usable of 556 | 43 slates, Oct 21–Dec 25 | Kelly sizing, multiplier efficiency |

Notes on each:

- **Tracked legs** are NBA player props, NCAAB spreads, totals and moneylines, and NHL player points. Each row has the last pregame ask and mid, the production `cal_p` at that quote, and the result. I kept quotes up to 5c wide (all but 27 rows) because wider quotes overstate hit rates. NFL, NCAAF and MLB have almost no priced settled legs at 90c+ on disk, so those sports appear only in the tail-booster test.
- **Placed legs** carry the ask at placement and a `*PROT` flag but no mid. Classes: `*PROT` YES (protected star floors), standard YES props, NO props (ceilings), line YES and line NO (totals and spreads).
- **Tail-booster rows** are walk-forward or out-of-fold model probabilities `q` that the sibling brief CLA-183 assembled from earlier tail extracts (NHL NO-Over totals, NBA and NCAAB game-line tails, NFL and MLB tail families, NCAAF ceilings and floors, NBA and MLB right-tail panels). That brief describes the files as every saved research tail prediction at 0.90 or higher, normalised to source, probability, result and cluster key; the sport and family names I give the source labels are my reading. I did not re-derive `q`. The files hold nothing below 0.90, so the calibrator here is fit on the 0.90–1.00 range alone. These are model probabilities, not Kalshi prices.
- **Tickets**: graded, core sports only, an ask recorded on every leg. Mean 34.3 legs, median payout multiple 137x.

## 4. Method

**Walk-forward rule.** Every threshold or calibrator applied on a slate date is fit only on legs from strictly earlier dates. For the tracked panel the first seven dates (Dec 3–9) are fit-only and Dec 10–26 are the 14 test dates (18,208 test legs with mid 0.50+; 12,072 at 0.80+; 5,748 at 0.90+). For placed legs the first ten dates are fit-only, leaving 35 test dates (Nov 8–Dec 25, 6,872 legs). Dec 26 is inside the tracked test set as its last date and is also shown alone.

**Conformal precision gate** (the "Learn-then-Test" risk-control recipe). The score is the mid in whole cents. Walk a cut down from 97c in 1c steps. At each cut, take all earlier-date legs priced at or above it and compute a one-sided 90% lower bound on their hit rate. Stop at the first cut whose bound falls below the target; the gate's threshold is the last cut that passed. Targets 0.90 and 0.95. Two bounds: Wilson (treats legs as independent, which is what the library recipe assumes) and a date-clustered bound (my addition, because legs on one slate move together). A per-class version fits the cut separately for each sport and side once the class has three earlier dates.

**Venn-Abers calibration.** Fit isotonic regression of result on score twice, once with the test leg added as a miss and once as a hit. The two fitted values `p0 <= p1` bracket the calibrated probability; the point value is `p1 / (1 - p0 + p1)`. Scores are binned to half a cent. Pooled and per-class versions. A class with under 300 earlier legs uses the pooled fit.

**Baselines.** The raw mid, the raw ask, and the production `cal_p`.

**Equal-count comparison.** A calibrator that is a monotone function of the mid cannot change the order of legs, so any change in hit rate it shows comes from moving the cut. To separate information from cut placement, I compare each selected set with the same number of legs per date taken by highest mid, sharing ties.

**Scores.** Hit rate, hit rate minus predicted probability, Brier score (mean squared error of the probability; lower is better), and log loss. Standard errors are clustered by slate date, written "SE". "Dates at target" counts test dates whose selected set hit at or above the target.

## 5. Baseline: the mid is already calibrated

Tracked test legs, Dec 10–26, by mid band. All probabilities in percent.

| Mid band | Legs | Hit | Mean mid | Mean ask | Mean `cal_p` | Venn-Abers (pooled) | Venn-Abers (per class) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 50–80c | 6,136 | 73.09 | 71.41 | 72.23 | 75.38 | 71.49 | 71.01 |
| 80–85c | 2,797 | 81.16 | 82.44 | 83.34 | 83.11 | 82.53 | 81.98 |
| 85–90c | 3,527 | 87.81 | 87.40 | 88.34 | 87.35 | 87.89 | 88.00 |
| 90–93c | 2,645 | 92.25 | 91.50 | 92.46 | 90.92 | 91.21 | 91.09 |
| 93–95c | 1,036 | 92.66 | 93.96 | 94.92 | 92.95 | 93.26 | 93.06 |
| 95–97c | 1,167 | 96.40 | 95.81 | 96.91 | 94.58 | 96.01 | 95.61 |
| 97c+ | 900 | 97.89 | 97.56 | 98.55 | 95.07 | 97.05 | 96.96 |

At mid 0.90+ (5,748 legs) the hit rate is 94.05% against a mean mid of 93.77%: +0.29 points (SE 0.18). Against the ask it is −0.71 points (SE 0.18). This matches the CLA-103 result that legs are calibrated to the mid and run about a point under the ask.

The same legs sorted by the production model instead:

| `cal_p` band | Legs | Hit | Mean `cal_p` | Mean mid |
|---|---:|---:|---:|---:|
| 90–93% | 2,818 | 90.24 | 91.61 | 90.12 |
| 93–95% | 878 | 93.62 | 93.94 | 93.37 |
| 95–97% | 549 | 95.99 | 96.05 | 95.55 |
| 97%+ | 1,677 | 94.34 | 97.66 | 94.37 |

Model claims of 97%+ hit 94.3%, and the mid on those legs said 94.4%. This supports the existing fix from the discovery note's gap list (use the ask, or cap the model at 0.94–0.95, in parlay math). It also answers the Kaggle "probability clipping" pattern: clipping helps the model and is not needed for the mid.

## 6. Results

### 6.1 Conformal precision gate, tracked legs

The pooled gate's threshold was 83c on 13 of 14 test dates and 84c on one (target 0.90), and 93–95c for target 0.95 with no certificate on Dec 12. The date-clustered version gave 83–84c and 94–95c, with no 0.95 certificate on Dec 10 and Dec 12.

| Rule | Legs | Hit | Mean mid | Mean ask | Dates at target |
|---|---:|---:|---:|---:|---:|
| **Target 0.90** | | | | | |
| Mid at 0.90+ (naive) | 5,748 | 94.05 | 93.77 | 94.76 | 14 of 14 |
| Gate, Wilson bound | 10,470 | 90.52 | 90.49 | 91.45 | 10 of 14 |
| Gate, date-clustered bound | 10,308 | 90.59 | 90.60 | 91.57 | 11 of 14 |
| Gate per sport and side | 7,607 | 91.34 | 91.35 | 92.35 | 11 of 14 |
| Legs the pooled gate adds below 90c | 4,722 | 86.21 | 86.50 | 87.42 | 1 of 14 |
| Of those, legs at 83–84c | 1,213 | 81.62 | 83.82 | 84.71 | 3 of 14 |
| **Target 0.95** | | | | | |
| Mid at 0.95+ (naive) | 2,067 | 97.05 | 96.57 | 97.63 | 13 of 14 |
| Gate, Wilson bound | 2,425 | 95.13 | 95.70 | 96.72 | 7 of 13 |
| Gate, date-clustered bound | 1,926 | 96.00 | 96.03 | 97.05 | 9 of 12 |
| Gate per sport and side | 1,340 | 95.90 | 95.96 | 96.96 | 9 of 12 |
| Legs the pooled gate adds below 95c | 775 | 91.87 | 93.92 | 94.91 | 3 of 11 |

The gate did what it promises: the set it selected hit 90.5%, just above the 90% target. That promise is the wrong one for a parlay. It controls the average hit rate of the set, so strong 95c+ legs pay for weak 83–89c legs. A parlay multiplies leg probabilities, and an 86% leg costs the ticket 86%, whatever the set average is. Against the naive rule the gate lowered realized hit rate by 3.5 points and nearly doubled the leg count.

The per-class gate re-ranks legs across classes, so it can be compared at equal count. It selected 7,607 legs with 6,948 hits. The same number of legs by highest mid would have had 7,040.9 hits (92.56%). The per-class gate is 1.22 points worse. At target 0.95: 1,285 hits of 1,340 against 1,297.0 by mid, 0.89 points worse.

Two classes show why. The per-class gate certified nothing for NBA YES props or for NHL NO points on any date, because those classes have too few legs at 97c+ for the top of the walk-down to pass. NHL NO points at mid 0.90+ then hit 96.6% (262 legs), the best class in the panel. The gate also admitted NCAAB NO totals from 80c, and those 1,130 legs hit 87.4% (2 of 12 dates at target).

Per test date (legs, then hit rate in percent):

| Date | Gate cut 0.90 / 0.95 | Mid 0.90+ | Gate 0.90 | Added below 90c | Mid 0.95+ | Gate 0.95 |
|---|---|---|---|---|---|---|
| Dec 10 | 83 / 94 | 573, 93.02 | 1,189, 89.91 | 616, 87.01 | 165, 93.94 | 221, 92.76 |
| Dec 11 | 84 / 95 | 149, 93.96 | 253, 91.70 | 104, 88.46 | 51, 96.08 | 51, 96.08 |
| Dec 12 | 83 / none | 1,033, 94.58 | 1,771, 90.91 | 738, 85.77 | 417, 98.56 | 0 |
| Dec 13 | 83 / 93 | 359, 93.59 | 603, 90.71 | 244, 86.48 | 149, 97.32 | 227, 94.71 |
| Dec 14 | 83 / 93 | 3, 100 | 14, 100 | 11, 100 | 3, 100 | 3, 100 |
| Dec 16 | 83 / 93 | 735, 94.42 | 1,376, 91.06 | 641, 87.21 | 276, 97.10 | 436, 95.41 |
| Dec 17 | 83 / 93 | 242, 93.39 | 444, 90.09 | 202, 86.14 | 80, 96.25 | 133, 93.98 |
| Dec 18 | 83 / 94 | 466, 93.13 | 820, 89.39 | 354, 84.46 | 172, 95.93 | 218, 94.95 |
| Dec 19 | 83 / 94 | 27, 96.30 | 42, 92.86 | 15, 86.67 | 19, 100 | 20, 100 |
| Dec 21 | 83 / 94 | 411, 93.92 | 802, 89.53 | 391, 84.91 | 140, 95.00 | 182, 93.96 |
| Dec 22 | 83 / 94 | 702, 94.73 | 1,056, 92.05 | 354, 86.72 | 331, 98.19 | 408, 96.32 |
| Dec 23 | 83 / 93 | 540, 93.15 | 1,065, 90.23 | 525, 87.24 | 152, 97.37 | 294, 94.56 |
| Dec 25 | 83 / 94 | 178, 96.07 | 360, 90.28 | 182, 84.62 | 39, 97.44 | 63, 96.83 |
| Dec 26 | 83 / 93 | 330, 94.55 | 675, 89.48 | 345, 84.64 | 73, 95.89 | 169, 97.04 |

### 6.2 Venn-Abers calibration of the mid

| Test legs | Probability | Brier | Difference from mid (SE) | Hit minus predicted, points (SE) |
|---|---|---:|---:|---:|
| Mid 0.90+ (5,748) | Mid | 0.05545 | — | +0.29 (0.18) |
| | Ask | 0.05552 | +0.00007 (0.00005) | −0.71 (0.18) |
| | Venn-Abers pooled | 0.05551 | +0.00006 (0.00006) | +0.58 (0.20) |
| | Venn-Abers per class | 0.05571 | +0.00026 (0.00005) | +0.77 (0.19) |
| | `cal_p` | 0.05770 | +0.00225 (0.00059) | +1.37 (0.34) |
| Mid 0.80+ (12,072) | Mid | 0.09308 | — | −0.04 (0.19) |
| | Ask | 0.09320 | +0.00013 (0.00006) | −1.00 (0.20) |
| | Venn-Abers pooled | 0.09319 | +0.00012 (0.00005) | −0.06 (0.20) |
| | Venn-Abers per class | 0.09340 | +0.00033 (0.00011) | +0.12 (0.21) |
| | `cal_p` | 0.09508 | +0.00201 (0.00064) | +0.34 (0.25) |

Nothing beats the raw mid. The pooled calibrator is a tie at 0.90+ and slightly worse at 0.80+; the per-class calibrator is worse by five standard errors at 0.90+. Log loss agrees (+0.0007, SE 0.0007 pooled; +0.0019, SE 0.0005 per class). Both calibrators also push the 0.90+ legs further from calibration than the mid was (+0.58 and +0.77 points against +0.29).

The Venn-Abers interval is narrow: mean width 0.20 points pooled and 0.56 per class (largest 8.7). With thousands of earlier legs per bin it says little more than "the sample is large".

Using the lower bound as a selector:

| Rule | Legs | Hit | Same count by highest mid | Difference |
|---|---:|---:|---:|---:|
| Pooled lower bound at 0.90+ | 5,780 | 93.95 | same legs as the naive rule, 32 more | — |
| Per-class lower bound at 0.90+ | 6,082 | 93.47 | 93.70 | −0.22 |
| Per-class lower bound at 0.95+ | 1,730 | 97.05 | 97.39 | −0.33 |

### 6.3 Venn-Abers on the production model

Test legs with `cal_p` at 0.90+ (5,924 legs; hit 92.42% against a claimed 94.08%, −1.66 points, SE 0.33):

| Group | Legs | Brier `cal_p` | Brier Venn-Abers | Brier mid | Share of gap to mid recovered |
|---|---:|---:|---:|---:|---:|
| All | 5,924 | 0.07003 | 0.06968 | 0.06689 | 11% |
| NCAAB | 2,802 | 0.07809 | 0.07710 | 0.07141 | 15% |
| NBA | 2,767 | 0.06437 | 0.06449 | 0.06436 | none (model already ties the mid) |
| NHL | 355 | 0.05065 | 0.05153 | 0.05092 | negative |

The calibrator does improve the model (−0.00036, SE 0.00012 overall; −0.00099, SE 0.00027 on NCAAB), and it is still 0.0028 (SE 0.0008) worse than the mid. As a selector, the per-class lower bound at 0.90+ took 4,946 legs at 93.00%; the same count by highest mid hit 94.34% (−1.33 points). The pooled version: 4,835 legs at 92.68% against 94.09% (−1.41). CLA-103 found Platt and isotonic fits recover 11–15% of this gap; Venn-Abers lands in the same place.

The mid's advantage over the model is an NCAAB result (Brier 0.0714 against 0.0781). In NBA the two tie, and in NHL the model is marginally ahead on 355 legs. CLA-183 reports the same split.

### 6.4 By leg class, tracked legs at mid 0.90+

| Class | Legs | Hit | Mean mid | Mean ask | Hit minus ask (SE) | Per-class Venn-Abers Brier minus mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| NBA NO props (ceilings) | 1,993 | 93.53 | 93.44 | 94.38 | −0.85 (0.62) | +0.00009 (0.00011) |
| NBA YES props (floors, unprotected) | 636 | 91.82 | 92.48 | 93.32 | −1.49 (0.57) | +0.00025 (0.00015) |
| NCAAB NO spread | 1,452 | 95.66 | 95.36 | 96.40 | −0.73 (0.46) | +0.00010 (0.00010) |
| NCAAB NO total | 523 | 91.59 | 93.03 | 94.24 | −2.65 (1.76) | +0.00045 (0.00026) |
| NCAAB YES total | 591 | 94.25 | 92.88 | 94.04 | +0.21 (0.95) | +0.00071 (0.00013) |
| NCAAB YES spread | 219 | 95.89 | 95.07 | 95.97 | −0.08 (1.88) | +0.00050 (0.00026) |
| NCAAB YES moneyline | 72 | 97.22 | 95.51 | 96.04 | +1.18 (1.73) | −0.00052 (0.00078) |
| NHL NO points | 262 | 96.56 | 92.44 | 93.41 | +3.16 (1.55) | +0.00111 (0.00053) |

No class shows a calibration gain. The NHL NO points excess (+3.2 points over the ask on 8 dates) is the pattern CLA-173 and CLA-174 already hold on shadow watch; the per-class calibrator, fit on earlier NHL dates, did not capture it and scored worse than the mid there.

### 6.5 Placed legs: protected floors, NO ceilings, line legs

The gate here runs on the ask, since placed legs have no mid. Pooled thresholds: no certificate until Nov 30 (Wilson) or Nov 20 (clustered), then 84–86c. No 0.95 certificate on any date.

| Rule | Legs | Hit | Mean ask | Hit minus ask (SE) | Dates at 90% |
|---|---:|---:|---:|---:|---:|
| Ask at 0.90+ (naive) | 2,776 | 92.26 | 92.95 | −0.69 (0.51) | 28 of 31 |
| Gate, Wilson | 3,436 | 90.05 | 90.54 | −0.49 (0.52) | 9 of 17 |
| Gate, date-clustered | 4,289 | 90.18 | 90.32 | −0.13 (0.52) | 13 of 24 |
| Gate per class | 2,403 | 91.05 | 90.70 | +0.35 (0.73) | 13 of 20 |
| Ask at 0.95+ (naive) | 575 | 96.70 | 96.37 | +0.32 (0.47) | 18 of 24 |
| Naive 0.90+, before December | 753 | 94.29 | 93.43 | +0.86 (0.93) | 15 of 15 |
| Naive 0.90+, December | 2,023 | 91.50 | 92.77 | −1.27 (0.55) | 13 of 16 |

By class, legs with ask at 0.90+:

| Class | Legs | Hit | Mean ask | Hit minus ask (SE) | Dates at 90% | Pooled gate: legs, hit |
|---|---:|---:|---:|---:|---:|---|
| `*PROT` YES (protected floors) | 264 | 87.50 | 93.25 | −5.75 (0.76) | 1 of 5 | 395, 86.08 |
| Standard YES props | 521 | 92.32 | 92.75 | −0.43 (1.09) | 17 of 24 | 569, 89.28 |
| NO props (ceilings) | 1,589 | 93.27 | 93.08 | +0.19 (0.65) | 20 of 22 | 1,851, 91.30 |
| Line NO (totals, spreads) | 243 | 93.42 | 92.49 | +0.92 (1.31) | 12 of 16 | 398, 90.95 |
| Line YES | 159 | 88.05 | 92.53 | −4.48 (3.11) | 11 of 16 | 223, 87.00 |

The protected floors are where the gate's guarantee broke outright. The pooled gate, certified on earlier unprotected legs, admitted 395 `*PROT` YES legs at 84c+ and they hit 86.1% (0 of 4 dates at 90%). The method assumes new legs behave like the ones it was fit on. `*PROT` contracts arrived in volume on Dec 21 with no history, so the certificate did not apply to them and the gate had no way to know.

Inside `*PROT` YES the price level matters: 66 legs at 95c+ hit 98.5% (65 hits) against a 96.7c ask, and the 198 legs at 90–95c hit 83.8% (166 hits) against 92.1c. This is five dates, and CLA-103 and CLA-173 found standard YES props just as weak on the same dates, so it is not evidence that protection itself hurts.

NO-prop ceilings are the only class the per-class gate certified below 95c, from Nov 21 (cut 83–90c). Those 2,197 legs hit 91.67% against a 90.72c ask (+0.95 points, SE 0.50; 14 of 20 dates at 90%).

### 6.6 Tail-total and spread boosters, six sports

For each source the rows are cut into five chronological blocks; blocks 2–5 are tested with a Venn-Abers fit on all earlier blocks. Test rows are those with `q` at 0.90+.

| Sport | Test rows | Clusters | Hit | Mean `q` | Hit minus `q` (SE) | Brier of `q` | Venn-Abers minus `q` (SE) | Mean interval width |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| MLB (4 tail families + right-tail ceiling) | 77,314 | 592 dates | 93.35 | 93.45 | −0.10 (0.20) | 0.06163 | +0.00066 (0.00009) | 0.57 |
| NFL (4 total and spread families) | 43,832 | 286 weeks | 95.67 | 95.37 | +0.30 (0.13) | 0.04088 | +0.00014 (0.00005) | 0.20 |
| NBA right-tail props | 20,330 | 23 dates | 97.05 | 96.86 | +0.19 (0.13) | 0.02785 | +0.00010 (0.00004) | 0.20 |
| NBA game lines | 1,383 | 19 dates | 96.60 | 95.42 | +1.18 (0.57) | 0.03277 | +0.00225 (0.00069) | 2.58 |
| NCAAB game lines | 17,655 | 32 dates | 96.12 | 96.29 | −0.17 (0.19) | 0.03648 | +0.00117 (0.00026) | 0.76 |
| NCAAF ceilings and floors | 2,766 | 14 dates | 96.20 | 94.92 | +1.28 (0.30) | 0.03594 | +0.00649 (0.00191) | 2.54 |
| NHL NO-Over totals | 2,646 | 184 dates | 93.50 | 94.60 | −1.10 (0.57) | 0.06064 | +0.00006 (0.00018) | 0.53 |

The recalibrated probability is worse than the raw one in every group, and flat only for NHL. Of the 22 individual sources, one (the source labelled `nfl_SD`) improved, by 0.00002 (SE 0.00004).

Requiring the Venn-Abers lower bound at 0.90+ raises the average hit rate only by cutting legs near 90%: across the date-keyed sources it kept 138,363 rows at 94.89% and dropped 8,525 that hit 90.21% (mean `q` 90.58%). The dropped legs were honest 90% legs. On NCAAB it dropped 1,641 rows that hit 92.2%; on NBA game lines 168 that hit 95.8%.

NHL is the one sport where the raw probability is overconfident (−1.10 points). The calibrator narrows that to −0.42 (SE 0.57) without improving the Brier score. At 0.95+ the raw rows hit 94.75% (1,238 rows); the lower-bound version hit 95.43% on 853. CLA-173 documents the same NHL NO-Over shortfall against the prior-season base table. I did not test a simpler level shift against the calibrator here.

### 6.7 Dabble legs

590 test legs on 28 dates (NBA, NHL and a few NFL). The score is the raw model probability (`pm` in the CLA-111 table), not the builder's claimed `p_est`.

| Probability | Brier | Mean | Hit |
|---|---:|---:|---:|
| Raw model | 0.2201 | 66.6 | 66.1 |
| Venn-Abers of the model | 0.2278 | 59.6 | 66.1 |
| Venn-Abers lower bound | 0.2340 | 58.4 | 66.1 |
| CLA-111 engine (market anchor where one exists) | 0.2181 | 62.5 | 66.1 |

| Model band | Legs | Hit | Mean model | Venn-Abers | Interval width |
|---|---:|---:|---:|---:|---:|
| 90%+ | 31 | 90.3 | 92.8 | 78.8 | 23.0 |
| 80–90% | 40 | 80.0 | 83.6 | 67.8 | 5.2 |
| 70–80% | 98 | 68.4 | 74.3 | 62.3 | 0.5 |
| 60–70% | 259 | 64.5 | 65.0 | 59.7 | 0.8 |
| Under 60% | 162 | 59.3 | 55.3 | 52.2 | 3.6 |

With a few hundred legs the calibrator is worse than the raw model and its interval on the 90%+ bucket is 23 points wide. Taking the top 16 graded legs of each date (20 dates with 16 or more; 320 legs) hit 66.9% ranked by the model, the same 66.9% ranked by Venn-Abers (identical order), and 68.75% ranked by the CLA-111 engine. This is a ranking exercise on graded legs, not a replay of real 16-leg slips.

### 6.8 Sixteen best legs per Kalshi slate

One leg per game, 16 highest by each score, 14 test slates (12 with 16 or more games; 209 legs).

| Ranked by | Hits of 209 | Hit | Perfect slates of 12 |
|---|---:|---:|---:|
| Mid | 203 | 97.13 | 8 |
| Ask | 203 | 97.13 | 8 |
| Venn-Abers pooled | 203 | 97.13 | 8 |
| Venn-Abers per class | 203 | 97.13 | 9 |
| Per-class lower bound | 203 | 97.13 | 9 |
| `cal_p` | 198 | 94.74 | 6 |
| Lower of `cal_p` and mid | 198 | 94.74 | 5 |

No conformal variant changes the hit count. The model alone costs five legs.

### 6.9 Kelly calculators on real tickets

381 graded core-sport tickets with an ask on every leg. For each, `M` is the payout multiple (payout divided by all-in stake) and the Kelly fraction is `(P × M − 1) / (M − 1)` for a ticket win probability `P`.

| Input for `P` | Tickets | Wins | Expected wins | Tickets with Kelly above 0 |
|---|---:|---:|---:|---:|
| Product of leg asks | 381 | 7 | 14.00 | 18 (4.7%) |
| Product of (ask − 1c), a stand-in for the mid | 381 | 7 | 12.02 | 4 (1.0%) |
| Product of logged `cal_p` | 236 | 4 | 11.67 (10.56 at asks) | 79 (33.5%) |

- **Multiplier efficiency.** The mean of `ln(ask product × M)` is −0.725: tickets paid 48% of the multiple that the product of asks would call fair. This matches the fill-to-fair figure in the discovery note's gap list (median 0.514 on three-sport tickets).
- **Joint probability.** Seven wins against 14.0 expected at asks. Treating tickets as independent, seven or fewer has a probability near 3%; tickets on a slate share legs, so the true figure is higher. The product of asks overstates the joint chance of these long, same-game-heavy tickets.
- **Honest inputs.** With the ask product, Kelly says stake nothing on 363 of 381 tickets. With the mid stand-in, on 377. As a calculator it is a veto, not a sizing tool.
- **Model inputs.** With the logged `cal_p`, Kelly is positive on 79 tickets at a mean fraction of 3.59%. On a fixed $1,000 bankroll that is $2,834.82 staked. All 79 lost (7.50 wins expected under `cal_p`, 5.23 at asks), so the loss is the full $2,834.82. The actual stake on those 79 tickets was $92.16.
- **Ask-product inputs.** The 18 Kelly-positive tickets would take $190.24 on a $1,000 bankroll; none won (1.70 expected). Actual stake on them was $22.71.
- **Actual result of the panel.** $576.78 staked, $59.06 paid on the seven winners, net −$517.72. The panel's own `pnl` field sums to −$575.39; the $57.66 gap sits on losing tickets whose recorded loss exceeds their recorded stake (plus $0.50 on one winner) and I did not reconcile it.

A Kelly calculator multiplies whatever error is in the joint probability. Ours is overstated, so it would have raised stakes about thirtyfold on tickets that lost.

### 6.10 Side result: a class-certificate flag (shadow only)

Rule: a leg class (sport, side, family, protection) is "certified" on a date if it has at least three earlier dates and the per-class gate passes at 90c or lower. Legs in a certified class are allowed at 90c+; legs in an uncertified class only at 95c+.

| Panel | Rule | Legs | Hit | Mean price | Same count by highest price | Difference |
|---|---|---:|---:|---:|---:|---:|
| Placed, all test dates | Naive 0.90+ | 2,776 | 92.26 | 92.95 | | |
| | Certificate rule | 1,644 | 94.10 | 93.58 | 93.68 | +0.42 (7 legs) |
| | Legs it drops | 1,132 | 89.58 | 92.04 | | |
| Placed, December | Certificate rule | 1,246 | 93.42 | 93.27 | 92.85 | +0.57 (7 legs) |
| Tracked | Naive 0.90+ | 5,748 | 94.05 | 93.77 (mid) | | |
| | Certificate rule | 4,950 | 94.26 | 94.05 (mid) | 94.37 | −0.11 (5 legs) |

Legs dropped by class, placed panel: `*PROT` YES 198 at 83.8% (ask 92.1c); line YES 137 at 86.1% (92.0c); standard YES props 419 at 91.2% (92.0c); NO props 163 at 90.8% (92.2c); line NO 215 at 93.0% (92.0c, so dropping these cost hits). On the tracked panel the rule dropped 240 NHL NO legs that hit 96.3%.

Read this with three cautions. I wrote the rule after seeing the class table in 6.5. Its edge over simply taking the highest-priced legs is 7 legs in 1,644, well inside noise (one standard deviation is about 10 legs). And it reverses sign on tracked legs. What survives is narrow: when a new contract type appears, a "no history yet" flag on its 90–95c legs is a cheap pre-bet audit line. CLA-178 reached a `*PROT` 95c floor from a different direction; this adds a general trigger for it and no new evidence beyond the same five dates.

## 7. Why these methods add nothing here

1. **A monotone map cannot re-rank.** The gate and Venn-Abers are both functions of one score. With the mid as the score, the order of legs is the mid's order. The only freedom is where to cut, and the mid's own value is already the calibrated place to cut (section 5).
2. **Set-level precision is the wrong target for parlays.** The gate guarantees the average of a set. It reached 90.5% by mixing 97c legs with 83c legs. Per-leg probability is what a ticket multiplies.
3. **Per-class fits chase noise.** Splitting by sport and side lets the method re-rank, and it re-ranked the wrong way (−1.2 points at equal count). This repeats the nulls in CLA-173 (sport shift) and CLA-174 (series offsets): between-class gaps in one month do not persist into the next.
4. **The guarantee assumes tomorrow's legs look like yesterday's.** They did not: placed 90c+ legs ran +0.9 points over the ask before December and −1.3 in December, and `*PROT` contracts had no history at all on their first large date. The certificate was silent on exactly the legs that failed.
5. **Legs on a slate are not independent.** The Wilson bound treats them as if they were. The date-clustered bound is the right one and changed the cut by at most 1c, so this was not the main fault.
6. **Kelly needs a joint probability we do not have.** Both available inputs overstate ticket win chance (14.0 and 11.7 expected against 7 and 4 actual), and RFQ prices already sit at about half of the ask-product multiple.

## 8. Specification

Nothing is proposed for production. This section defines the shadow log for the one side result and states what would promote it.

### 8.1 Feature definitions

| Field | Definition |
|---|---|
| `leg_class` | `PROT_YES` if the contract is `*PROT`; else `<sport>|LINE_<side>` for spread, total, team-total and moneyline series; else `<sport>|<SIDE>_PROP` |
| `score` | Own-side mid at the last pregame quote if bid and ask exist and the quote is at most 5c wide; else the ask |
| `n_class_dates` | Distinct earlier slate dates with a settled leg of this class |
| `class_lb90_cluster` | For earlier settled legs of the class priced 90c+: hit rate minus 1.2816 × date-clustered SE |
| `cert_lambda_cents` | Lowest cut, walking down from 97c in 1c steps, at which the earlier legs priced at or above the cut still have a date-clustered lower bound of 0.90 or more; null if the first step fails |
| `cert_class_ok` | `n_class_dates >= 3` and `cert_lambda_cents` is not null and is 90 or lower |
| `cert_reason` | `ok`, `sparse` (under three dates) or `lb_below_target` |
| `flag_uncertified_sub95` | `cert_class_ok` is false and the leg is priced 90c to under 95c |
| `va_p0`, `va_p1`, `va_p`, `va_width` | Venn-Abers pair from earlier legs of the class (pooled if the class has under 300), the point value `p1 / (1 − p0 + p1)`, and `p1 − p0`. Logged for audit only |

All inputs come from legs settled on dates strictly before the slate date. Core six sports only.

### 8.2 Pseudocode

```
for each candidate leg L on slate date D:
    cls   = leg_class(L)
    hist  = settled legs of cls with date < D, quote width <= 5c
    if distinct_dates(hist) < 3:            cert = (False, "sparse")
    else:
        lam = None
        for cut in 97, 96, ..., 80:
            S = hist legs with score_cents >= cut
            if hit_rate(S) - 1.2816 * clustered_se(S) >= 0.90: lam = cut
            else: break
        cert = (lam is not None and lam <= 90, "ok" or "lb_below_target")
    flag = (not cert.ok) and 90 <= score_cents(L) < 95
    write shadow row; do not change selection, sizing or any gate
```

The prototype is `CLA-186_scripts/cla186_conformal_shadow.py`. **It has never been executed** (Python is refused in this runner). Run `--selftest` first, then check it against the golden values in the scripts README (Dec 10 pooled cuts 83 and 94; pooled Venn-Abers at mid 0.965 of 0.963964 and 0.966216).

### 8.3 Shadow-output schema

One JSON object per candidate leg per slate, appended to a research-side file such as `research/claude_architect/shadow/cla186_cert_<date>.jsonl`:

```json
{
  "asof_date": "2026-12-28",
  "leg_id": "KXNBAPTSPROT-26DEC28LALBOS-XXXXX15:yes",
  "sport": "nba",
  "leg_class": "PROT_YES",
  "ask": 0.93, "bid": null, "mid": null, "width_c": null,
  "cal_p": 0.951,
  "n_class_dates": 6,
  "n_class_legs_ge90": 264,
  "class_hit_ge90": 0.875,
  "class_lb90_cluster": 0.842,
  "cert_lambda_cents": 95,
  "cert_class_ok": false,
  "cert_reason": "lb_below_target",
  "va_p0": 0.861, "va_p1": 0.874, "va_p": 0.863, "va_width": 0.013,
  "flag_uncertified_sub95": true,
  "shadow_only": true,
  "y": null,
  "settled_ts": null
}
```

The values above are illustrative of the layout, not measured outputs. `y` and `settled_ts` are filled at settlement by the existing grading pass.

### 8.4 Promotion criteria for the flag

Promote `flag_uncertified_sub95` from shadow to a pre-bet audit warning (a warning, not a veto) only if all of these hold on dates after 2026-12-27:

1. At least 20 new slate dates and at least 400 flagged legs.
2. Flagged legs hit at least 2.0 points below their mid (or ask minus 1c where no bid exists), with a date-clustered z of −2.0 or lower.
3. Unflagged 90–95c legs hit within 1.0 point of the same reference.
4. At equal count per date, dropping flagged legs beats taking the highest-priced legs by at least 0.5 points, paired date-clustered z of 2.0 or higher.
5. Conditions 2 and 4 hold in at least two classes other than `PROT_YES`, so the flag is more than a second name for the `*PROT` 95c floor.

Stop the shadow log if, after 20 dates, flagged legs are within 1.0 point of their reference.

If the flag is ever promoted and a 95c+ protected rung is at its exposure cap, the response is to switch to a different player, not to take the same player's 90–95c rung.

### 8.5 The rejected methods

- **Conformal gate and Venn-Abers layers:** no shadow run. Re-open only if a score becomes available that is not a function of the Kalshi mid (for example a sharp-book consensus on the same leg), since a wrapper adds a coverage statement and no ranking information.
- **Kelly sizing:** no shadow run. Re-open only after a ticket-level joint probability is shown to match realized ticket wins on at least 300 tickets (expected within 20% of actual). Until then stakes stay as flat dollar amounts under the existing contract-sizing rule.
- **Audit rule worth keeping from this exercise:** any future calibrator or gate proposed for 90%+ legs should report the equal-count comparison against the highest-mid legs. Several earlier nulls, and both apparent "gains" in this report, came down to where the cut sat.

### 8.6 Brief generation

Six briefs in the current batch (CLA-180, 182, 183, 185, 186, 187) come from headings that describe status, not ideas ("Status at 5:23 PM PT", "Source status", "Not done", "Not found", "Verdict"). A one-line filter in the replenisher on headings matching `status|not found|not done|verdict` would save those runs. CLA-183's note places the heading-to-brief step at `research/claude_architect/auto_replenish.py:123`; I did not open that file, and I did not edit the replenisher or the queue.

## 9. Limits

- **No library was run.** MAPIE and crepes are not installed and Python is refused, so these are my `jq` implementations of the published algorithms. I used a Wilson bound where the library recipe uses a different concentration bound; mine is the less conservative of the two as far as I know, so the library version would cut higher or certify less often. I did not check this against documentation.
- **The gate's starting point matters.** Starting the walk-down at 97c left two classes with no certificate. A lower start would change the per-class numbers in 6.1. The per-class Venn-Abers results (6.2) do not depend on that choice and point the same way.
- **One month of priced legs.** The tracked panel is 21 slates; the placed panel is dominated by December. `*PROT` evidence is five dates.
- **Prices for three sports are missing.** NFL, NCAAF and MLB appear only through model tail probabilities that another brief assembled; I did not verify how each `q` was built, and the NBA right-tail values are described upstream as out-of-fold, which is weaker than strictly prior.
- **Placed legs have no mid**, so their gate ran on the ask and the certificate rule compares against the ask.
- **The ticket panel's `pnl` field** disagrees with payout minus stake by $57.66; dollar figures here use payout and stake.
- **The Dabble test** ranks graded legs by date; it does not rebuild real 16-leg slips.
- **The certificate rule was chosen after the fact** (6.10).

## 10. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/cla-186_walk_forward_validation_not_found.md` | This report |
| `research/claude_architect/reports/CLA-186_scripts/README.md` | Every `jq` program, shared definitions, golden values, traps |
| `.../CLA-186_scripts/base.jsonl` | 26,977 tracked legs, Dec 3–26 |
| `.../CLA-186_scripts/wf_mid.jsonl` | 18,208 test legs with gate cuts and Venn-Abers bounds on the mid |
| `.../CLA-186_scripts/wf_c.jsonl` | 8,977 test legs with Venn-Abers bounds on `cal_p` |
| `.../CLA-186_scripts/wf_plc.jsonl` | 6,872 placed test legs with gate cuts by class |
| `.../CLA-186_scripts/wf_tails.jsonl`, `wf_tails_bb.jsonl` | 165,926 tail-booster test rows with Venn-Abers bounds |
| `.../CLA-186_scripts/cla186_conformal_shadow.py` | Shadow prototype, never executed |
