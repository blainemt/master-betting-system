# CLA-185 — Walk-Forward Validation: Source status this run

Written 2026-12-27 (PT) by Claude Architect, Worker 5. Research only: no bets, no RFQs, no database opened, no production file edited, nothing committed.

## 1. Verdict

**Reject.** Nothing in "Source status this run" improves the hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters.

The section is a list of which web sources answered the discovery scout on Dec 24. It holds no betting hypothesis. I tested the three readings of it that can be measured:

| Reading | Test | Result |
|---|---|---|
| The one source that got through that day (the abstract of arXiv 2607.14430) claims calibration depends on time to the event | Calibration of 90c+ Kalshi quotes at fixed times before tip, 31,988 leg-checkpoints out of sample | **Null.** A time-to-tip correction changes Brier by 0.00000 (SE 0.00001) against the plain bid/ask midpoint |
| A leg's own source timing (how old the quote, the model forecast and our last look were) | Walk-forward shifts on 8,806 legs; 111 bucket cells split in half | **Null.** No timing shift beats the midpoint; cell gaps do not persist (correlation between halves −0.08) |
| The scout's source status itself | Ledger of the three scout runs and the eight experiments they produced | **No leg-level signal.** Eight of eight experiments ended NO EDGE. The Dec 24 run found no new source and still produced three experiments |

Two items are worth logging in shadow. Neither meets the promotion bar in section 10.4 yet.

1. **Legs bought after scheduled tip on tickets with no live label.** 211 unique legs at a 90c+ ask hit 87.7% against a 93.8c ask: 6.2 points short (SE 2.2, 7 dates). Pre-game legs on the same ledger were 0.9 points short. Fifty tickets carrying such legs had $160.51 staked; 11 of them ($40.77) lost only on those legs.
2. **Quotes that fell after selection.** 354 legs first seen at 90c+ whose midpoint later fell 2c or more hit 88.1%, against 91.6% on the first quote. The later quote was right. This supports re-quoting just before placement. It is not a probability adjustment.

Coverage: NBA props, NCAAB moneyline, spread and total, and NHL points, Dec 3–26, 2026. NFL, NCAAF and MLB have no legs with quote and tip times on disk, so for those three sports the idea is untested, not disproved.

## 2. What the topic is

### 2.1 The section

`research/discovery/2026-12-24_discovery.md`, lines 27–31:

> ## Source status this run
> - Reddit (r/Kalshi top.json): returned an HTML placeholder, not JSON. No content used. Prior 403/429 blocks continue for the other seed subs; they were not fetched further.
> - Hacker News Algolia search ("Kalshi calibration", "prediction market sports calibration"): 0 hits both queries. Nothing usable.
> - arXiv export API: one timeout and one 429 rate limit. Used the abs page for 2607.14430 directly.
> - Pages used: 4 webfetch calls succeeded or returned data (arXiv abs, Reddit placeholder, HN x2); 2 failed. Total webfetch attempts: 6 of 8 allowed.

The brief generator makes one brief per heading of each discovery file (queue key `disc:2026-12-24_discovery.md:source_status_this_run|0`). CLA-182 is the same heading taken from the Dec 26 file.

### 2.2 Three readings that can be tested

- **Reading A, the surviving source.** The only content page read on Dec 24 was the abstract of Moshrefi (arXiv 2607.14430). The scout's summary of it: Kalshi moneyline calibration "departs from perfect as expiry approaches", and parlay prices exceed the product of leg prices by more as legs are added. The scout turned this into experiments DISC-003 and DISC-004. Both stopped for lack of data (section 8). The time-to-event claim is testable on the forward tracker, which stamps every quote and every tip. Sections 4 and 6 test it.
- **Reading B, a leg's own source timing.** Each leg has sources with a status when we look at it: a quote, a model forecast and our logger's last pass. Section 5 tests whether old or quiet sources make legs miss more than priced. CLA-182 tested five related flags and rejected them. This report uses different features, a different placed-leg ledger and one more day, and reaches the same answer.
- **Reading C, the literal ledger.** Section 8 tabulates source status across the three scout runs and follows each run's experiments to their verdicts.

### 2.3 What cannot be tested

- **The last ten minutes.** Moshrefi's step-like miscalibration is in the final ten minutes before a market expires, which for a game market is the end of the game. The tracker logs pre-game quotes about once an hour. Only 55 of 31,103 graded legs have a quote inside ten minutes of tip, 26 of them at 90c+ (all hit, two dates).
- **Long horizons.** Le (arXiv 2602.19520) reports a slope of 1.74 beyond one month. The longest first quote in the tracker is 57.9 hours before tip. Four legs exceed 48 hours and none exceeds 72.
- **Leg-count markup.** Not re-derived here. CLA-175, CLA-176 and CLA-177 measured it on real fills this week: price error against the product of asks fell from 0.631 to 0.306 with a posted-multiple curve, and the per-same-game-leg coefficient was 0.0006 (SE 0.0024).

## 3. Data and method

### 3.1 Panels

| Panel | Built from | Rows | Coverage |
|---|---|---:|---|
| Tracked legs | `research/forward_tracker/log.jsonl` (220,855 quote rows), `results.jsonl`, `runs.jsonl` (379 logger runs) | 32,773 legs with a pre-tip quote; 31,103 graded with a bid | NBA props 14,341, NCAAB lines 14,626, NHL points 2,136; 21 slate dates, Dec 3–25 |
| Dec 26 extension | `CLA-173_scripts/dec26.jsonl`, a JSONL copy of `research/model_continuous/round_549/legs_dec26.csv` | 1,265 graded legs | NBA props only, 19 games |
| Placed legs | `CLA-175_scripts/tl.jsonl` (ticket-leg table built from `data/real_kalshi_combos.jsonl`) joined to tracker tip times by game | 18,117 ticket-leg rows; 9,462 with a tip time, on 252 tickets | Dec 3–26; NBA, NHL, NCAAB games the tracker logged |

The tracker keeps a leg only when the model or calibrated probability is 0.70 or more, so it is a model-selected sample. Results are Kalshi settlements. Void and scalar markets (387) are left out.

The placed-leg join uses the game key inside the ticker (for example `26DEC26DETCHI`), so `*PROT` legs, totals and spreads all receive the tip time of their game. Eighty-five ticket-leg rows from tickets with no tag field were not carried.

### 3.2 Leg classes

| Class in this report | Definition | Stands in for |
|---|---|---|
| Floor proxy | YES on an NBA or NHL player prop | Protected star floors. Tracker tickers are the standard series, not `*PROT` |
| NO ceiling | NO on an NBA or NHL player prop | NO ceilings and right-tail breakouts |
| Tail total | NCAAB game total, either side | Tail-total boosters |
| Tail spread | NCAAB spread, either side | Extreme spread boosters |
| Moneyline | NCAAB moneyline | — |

On placed tickets the class comes from the series name (`PROT_YES`, `NO_CEIL`, `TAIL`, `YES_PROP`), as in CLA-175.

### 3.3 Timing features

All features use only times stamped at or before the quote. Thresholds were fixed before outcomes were read.

| Name | Definition |
|---|---|
| Checkpoint quote | The leg's latest logged quote at or before tip minus 12, 6, 3 or 1 hours, plus the first and last pre-tip quotes |
| Last-look gap | Tip minus the last logger run before tip that covered the sport |
| Quote age | Tip minus the time the leg's quote last changed |
| Quiet time | Last logger run minus the time the quote last changed |
| Forecast age | Time of the last changed quote minus the `model_generated` stamp on that row |
| Forecast-to-tip age | Tip minus that `model_generated` stamp |
| Snapshot count | Number of pre-tip rows logged for the leg |
| Minutes to tip at placement | Tracker tip minus the ticket's earliest placement stamp (placed panel). Negative means placed after scheduled tip |

The logger skips a row when ask, bid and both probabilities are unchanged, so a leg's last row is its last *change*, not our last look. `runs.jsonl` supplies the last look.

### 3.4 Scoring

- **90c+ leg:** ask 0.90 or more, bid/ask width 5c or less. Wide quotes are excluded because the ask on them overstates the hit rate (CLA-125).
- **Midpoint ("mid"):** average of bid and ask.
- **Gap:** hit rate minus mean probability, in percentage points. Negative means the legs hit less often than priced.
- **SE:** standard error clustered by slate date. Rungs on one player or game move together, so leg counts overstate the information.
- **Brier score:** mean squared difference between probability and outcome. Lower is better.
- **Walk-forward shift:** for each test date, each cell's correction is `sum(outcome − mid) / (n + 200)` over earlier dates only, added to the mid and clipped to [0.50, 0.995]. The first five dates are training only. This is the form CLA-175 used.
- **Forward holdout:** legs tipping after the scout run was written (Dec 24, 11:02 AM PT). That is Dec 25 (5 games) and Dec 26 (19 games), NBA props only.

### 3.5 Tooling and row counts

Python and DuckDB were refused in this runner, so every number comes from inline `jq`. The programs are in `CLA-185_scripts/README.md`. The prototype in section 10.2 was not executed.

Two passes differ slightly in rows. Tables in 4.1 and 5.1 use legs through Dec 25 with a strict width comparison (10,727 legs at the last look). All other tracker tables add Dec 26 and legs with a width of exactly 5c (11,428 legs: 402 from Dec 26 and 299 at exactly 5c).

## 4. Reading A: does calibration of 90c+ quotes depend on time to tip?

### 4.1 Calibration at fixed times before tip

Each row takes the legs whose quote *at that checkpoint* was 90c+.

| Checkpoint | Legs | Dates | Median quote age (h before tip) | Hit % | Mid % | Gap, pp (SE) | Brier, mid | Brier, ask | Brier, model |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| First quote | 4,952 | 21 | 7.9 | 92.67 | 92.89 | −0.22 (0.36) | 0.0670 | 0.0673 | 0.0677 |
| 12 h before | 2,595 | 20 | 17.9 | 92.45 | 93.14 | −0.69 (0.46) | 0.0689 | 0.0694 | 0.0714 |
| 6 h before | 6,564 | 20 | 7.0 | 93.11 | 93.08 | +0.04 (0.25) | 0.0633 | 0.0635 | 0.0661 |
| 3 h before | 8,368 | 21 | 4.4 | 93.19 | 93.15 | +0.04 (0.27) | 0.0627 | 0.0628 | 0.0654 |
| 1 h before | 10,080 | 21 | 2.0 | 93.31 | 93.15 | +0.17 (0.24) | 0.0616 | 0.0617 | 0.0642 |
| Last quote | 10,727 | 21 | 0.9 | 93.33 | 93.18 | +0.16 (0.21) | 0.0614 | 0.0616 | 0.0639 |

"Model" is the calibrated probability the builder gates on (`cal_p`). The mid is within one standard error of the hit rate at every checkpoint except 12 hours, where it is 1.5 standard errors high. The mid beats the model at every checkpoint, including the earliest.

Gap by class, pp (SE), with legs in brackets:

| Class | First quote | 12 h | 6 h | 3 h | 1 h | Last |
|---|---|---|---|---|---|---|
| Floor proxy | −1.15 (0.67) [821] | −1.89 (1.97) [350] | −0.69 (0.85) [741] | −0.67 (0.83) [810] | −0.21 (0.54) [1,029] | −0.08 (0.62) [1,102] |
| NO ceiling | −0.15 (0.54) [2,955] | −0.85 (1.11) [923] | +0.43 (0.62) [2,318] | +0.28 (0.54) [2,644] | +0.16 (0.52) [3,335] | +0.24 (0.43) [3,599] |
| Tail total | −0.15 (1.37) [355] | −4.12 (2.10) [302] | −1.35 (0.85) [1,258] | −0.70 (0.84) [2,000] | +0.06 (0.75) [2,478] | −0.05 (0.65) [2,685] |
| Tail spread | +0.43 (0.65) [660] | +0.77 (0.73) [874] | +0.57 (0.59) [2,098] | +0.52 (0.44) [2,758] | +0.39 (0.47) [3,079] | +0.33 (0.42) [3,181] |
| Moneyline | +0.54 (1.31) [161] | +1.61 (1.04) [146] | +1.74 (0.98) [149] | +0.65 (1.42) [156] | +0.03 (1.41) [159] | 0.00 (1.37) [160] |

Floor proxies and tail totals lean low at the long checkpoints and reach zero by one hour. The largest cell, tail totals 12 hours out, is 2.0 standard errors from zero on 302 legs. That is a lead, not a result: it is one of 30 cells, and the walk-forward test below gives it no credit.

### 4.2 Walk-forward test of a time-to-tip correction

31,988 test leg-checkpoints on 17 test dates (the five checkpoints 12 h, 6 h, 3 h, 1 h and last, 90c+ at that checkpoint). Baseline Brier of the mid: 0.06197. Differences are model minus mid; positive is **worse**.

| Probability | Brier difference (SE) |
|---|---:|
| Ask | +0.00018 (0.00007) |
| Mid + one pooled shift | +0.00001 (0.00000) |
| Mid + shift per class | +0.00004 (0.00004) |
| Mid + shift per checkpoint | −0.00000 (0.00001) |
| Mid + shift per checkpoint and class | +0.00001 (0.00004) |

By class, the checkpoint-and-class shift:

| Class | Test rows | Hit % | Mid % | Brier, mid | Difference (SE) |
|---|---:|---:|---:|---:|---:|
| Floor proxy | 3,751 | 90.59 | 91.67 | 0.08485 | +0.00008 (0.00009) |
| NO ceiling | 11,117 | 93.08 | 92.60 | 0.06414 | +0.00002 (0.00004) |
| Tail total | 6,791 | 91.30 | 91.99 | 0.07864 | −0.00003 (0.00010) |
| Tail spread | 9,691 | 95.64 | 94.88 | 0.04100 | +0.00001 (0.00005) |
| Moneyline | 638 | 96.71 | 95.43 | 0.03060 | +0.00004 (0.00009) |

Forward holdout (Dec 25–26, 2,614 leg-checkpoints, two dates): hit 94.45% against a mid of 92.42%; Brier of the mid 0.05279; checkpoint shift +0.00001; checkpoint-and-class shift 0.00000. Two dates are too few for a standard error.

**Finding.** Between about 18 hours and 1 hour before tip, a 90c+ Kalshi midpoint is calibrated on these three sports, and no time-to-tip correction improves it. This answers, for one 24-day window, the question that DISC-001 and DISC-004 could not test.

## 5. Reading B: does a leg's own source timing matter?

### 5.1 Buckets at the last look, price-selected 90c+ legs

Gap is hit rate minus mid, pp, with date-clustered SE.

| Feature | Bucket | Legs | Dates | Hit % | Mid % | Gap (SE) |
|---|---|---:|---:|---:|---:|---:|
| Last-look gap | under 30 min | 2,396 | 19 | 92.90 | 93.13 | −0.23 (0.49) |
| | 30–60 min | 8,082 | 19 | 93.50 | 93.17 | +0.33 (0.28) |
| | 1–3 h | 189 | 5 | 91.01 | 93.63 | −2.62 (4.12) |
| | 3 h or more | 60 | 3 | 95.00 | 94.54 | +0.46 (2.35) |
| Quote age | under 30 min | 1,741 | 19 | 92.36 | 92.90 | −0.54 (0.61) |
| | 30–60 min | 4,784 | 19 | 93.02 | 92.86 | +0.16 (0.34) |
| | 1–2 h | 1,745 | 19 | 93.47 | 93.33 | +0.14 (0.63) |
| | 2–4 h | 1,239 | 19 | 94.27 | 93.62 | +0.65 (0.53) |
| | 4–8 h | 830 | 18 | 94.10 | 93.64 | +0.45 (0.92) |
| | 8 h or more | 388 | 20 | 96.39 | 95.26 | +1.13 (0.91) |
| Quiet time | under 6 min | 5,390 | 21 | 92.80 | 92.91 | −0.11 (0.32) |
| | 6–60 min | 1,961 | 18 | 93.47 | 93.03 | +0.45 (0.52) |
| | 1–3 h | 1,890 | 20 | 93.44 | 93.38 | +0.06 (0.66) |
| | 3 h or more | 1,486 | 20 | 94.95 | 94.10 | +0.86 (0.55) |
| Forecast age | under 30 min | 6,768 | 19 | 93.54 | 93.17 | +0.37 (0.28) |
| | 0.5–2 h | 1,209 | 18 | 92.47 | 93.08 | −0.61 (0.84) |
| | 2–8 h | 556 | 13 | 95.14 | 92.93 | +2.22 (0.85) |
| | 8–20 h | 923 | 19 | 92.63 | 93.24 | −0.61 (1.05) |
| | 20 h or more | 1,271 | 13 | 92.76 | 93.36 | −0.60 (0.93) |
| Forecast-to-tip age | under 1.5 h | 5,191 | 18 | 92.85 | 92.81 | +0.04 (0.31) |
| | 1.5–4 h | 2,202 | 18 | 93.73 | 93.48 | +0.26 (0.48) |
| | 4–12 h | 1,016 | 17 | 95.47 | 93.73 | +1.74 (0.79) |
| | 12–24 h | 1,127 | 18 | 92.64 | 93.11 | −0.47 (0.84) |
| | 24 h or more | 1,191 | 15 | 93.53 | 93.83 | −0.29 (0.50) |
| Snapshot count | 1 | 913 | 20 | 93.43 | 93.47 | −0.04 (0.77) |
| | 2–3 | 1,792 | 20 | 94.14 | 93.39 | +0.75 (0.45) |
| | 4–6 | 2,489 | 20 | 94.01 | 93.28 | +0.73 (0.32) |
| | 7 or more | 5,533 | 19 | 92.75 | 93.01 | −0.26 (0.42) |

No feature shows legs getting worse as the source gets older. Old looks are rare: 249 of 10,727 legs (2.3%) had a last look more than an hour before tip, almost all of them NCAAB. Two mid-age buckets run positive (forecast age 2–8 h, forecast-to-tip 4–12 h). Section 5.5 shows they are one group of legs.

Forecast age varies a lot by sport. The median forecast behind the last changed quote was 0.46 hours old for NBA, 0.30 for NCAAB and 17.4 for NHL. NHL forecasts are generated the day before and not refreshed, yet NHL 90c+ legs were not worse than their mid: the 557 NHL legs flagged as stale in section 5.4 hit 92.1% against a 91.6c mid.

### 5.2 Walk-forward test of timing shifts

8,806 test legs on 17 test dates, last look, mid 0.90+. Hit 93.52%, mid 93.16%, Brier of the mid 0.05988. Differences are model minus mid; positive is **worse**.

| Shift keyed on | All (SE) | Floor proxy | NO ceiling | Tail total | Tail spread |
|---|---:|---:|---:|---:|---:|
| (ask, no shift) | +0.00007 (0.00006) | +0.00010 | 0.00000 | +0.00026 | +0.00002 |
| One pooled shift | −0.00001 (0.00001) | +0.00001 | −0.00003 | +0.00002 | 0.00000 |
| Class | +0.00002 (0.00002) | +0.00005 | 0.00000 | +0.00005 | +0.00001 |
| Last-look gap | +0.00002 (0.00002) | +0.00003 | 0.00000 | +0.00020 | −0.00009 |
| Quote age | +0.00002 (0.00002) | +0.00004 | 0.00000 | +0.00006 | +0.00001 |
| Quiet time | +0.00004 (0.00003) | +0.00010 | 0.00000 | +0.00021 | −0.00007 |
| Forecast age | +0.00002 (0.00004) | +0.00005 | −0.00004 | +0.00012 | +0.00003 |
| Forecast-to-tip age | +0.00001 (0.00002) | +0.00014 | −0.00005 | +0.00002 | +0.00002 |
| Sport × forecast age | +0.00009 (0.00005) | +0.00002 | +0.00007 | +0.00016 | +0.00009 |
| Class × forecast-to-tip age | +0.00009 (0.00007) | +0.00007 | −0.00002 | +0.00026 | +0.00013 |
| Snapshot count | −0.00000 (0.00002) | +0.00008 | −0.00003 | −0.00002 | +0.00002 |

Test legs by class: floor proxy 1,037, NO ceiling 3,205, tail total 1,944, tail spread 2,487. No timing key improves on the mid in the pooled test. The only gain is a single pooled shift at −0.00001 (SE 0.00001), which uses no timing information. The richer the key, the worse the score. Forward holdout (619 legs, Dec 25–26): Brier of the mid 0.04696; forecast-age shift +0.00019; sport × forecast-age shift +0.00039.

### 5.3 Model-selected 90%+ legs, model anchor

Here the leg is selected because the calibrated model probability is 0.90 or more, and the question is whether an old forecast explains the model's overstatement.

| Forecast age | Sport | Legs | Dates | Hit % | Model % | Hit − model (SE) | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| under 30 min | all | 5,863 | 19 | 92.63 | 94.15 | −1.52 (0.43) | +0.11 (0.37) |
| 0.5–2 h | all | 1,027 | 18 | 91.63 | 94.08 | −2.45 (0.77) | −0.82 (0.72) |
| 2–8 h | all | 496 | 13 | 95.36 | 93.71 | +1.66 (1.05) | +2.39 (1.06) |
| 8–20 h | all | 824 | 18 | 91.14 | 93.86 | −2.72 (1.48) | −1.75 (1.35) |
| 20 h or more | all | 1,158 | 13 | 91.36 | 94.25 | −2.89 (0.84) | −0.29 (0.96) |
| under 30 min | NCAAB | 3,292 | 18 | 92.10 | 94.65 | −2.55 (0.56) | −0.06 (0.60) |
| 8–20 h | NCAAB | 346 | 16 | 89.60 | 95.27 | −5.67 (1.21) | −4.42 (1.10) |
| 20 h or more | NCAAB | 884 | 4 | 92.08 | 94.76 | −2.68 (1.12) | +0.37 (1.10) |
| under 30 min | NBA | 2,524 | 17 | 93.34 | 93.52 | −0.18 (0.53) | +0.35 (0.52) |
| 8–20 h | NHL | 262 | 9 | 90.84 | 92.55 | −1.71 (1.08) | −0.53 (1.09) |
| 20 h or more | NHL | 210 | 8 | 89.52 | 92.43 | −2.91 (1.25) | −1.53 (1.30) |

The NCAAB model overstates 90%+ legs by 2.6 points even when the forecast is minutes old, so age is not the cause. One cell stands out: NCAAB legs with a forecast 8–20 hours old ran 5.7 points under the model and 4.4 under the mid. It does not survive the walk-forward test:

Walk-forward on 7,718 model-selected test legs (17 dates). Brier of the model 0.06866. Negative is better.

| Probability | Brier difference vs model (SE) |
|---|---:|
| **Mid, no fitting** | **−0.00330 (0.00072)** |
| Model + pooled shift | −0.00024 (0.00011) |
| Model + sport shift | −0.00038 (0.00011) |
| Model + class shift | −0.00037 (0.00011) |
| Model + forecast-age shift | −0.00024 (0.00011) |
| Model + sport × forecast-age shift | −0.00025 (0.00010) |
| Model + sport × forecast-to-tip shift | −0.00031 (0.00011) |
| Model + last-look shift | −0.00020 (0.00010) |

A forecast-age shift does no better than a single pooled shift, and no shift recovers more than 12% of the distance to the mid. Reading the mid gives almost nine times the gain of the best shift. Sibling briefs CLA-181 and CLA-184, run on the same discovery notes, report the same direction: capping the model at the market price held up in their forward tests. I did not re-derive their numbers. On the forward holdout (548 NBA legs) every shift made the model worse (pooled +0.00102, sport +0.00037, forecast age +0.00118), because NBA props over-hit that weekend while the shifts had learned NCAAB's shortfall.

### 5.4 A stale-source flag used as a veto

Flag: last logger look an hour or more before tip, or forecast eight or more hours old. Price-selected 90c+ legs through Dec 26. The contrast is the flagged gap minus the unflagged gap.

| Group | Flagged legs | Hit % | Unflagged legs | Hit % | Contrast vs mid, pp (SE) |
|---|---:|---:|---:|---:|---:|
| All | 2,384 | 93.04 | 9,044 | 93.49 | −0.61 (0.75) |
| Floor proxy | 122 | 95.08 | 1,079 | 91.01 | **+4.01 (1.32)** |
| NO ceiling | 772 | 91.71 | 3,191 | 93.42 | −0.88 (0.99) |
| Tail total | 624 | 91.51 | 2,222 | 92.53 | −1.39 (1.98) |
| Tail spread | 826 | 95.04 | 2,432 | 95.44 | −0.72 (0.77) |
| NBA | 337 | 92.28 | 4,128 | 92.78 | −0.42 (0.96) |
| NCAAB | 1,490 | 93.56 | 4,774 | 94.09 | −0.96 (0.84) |
| NHL | 557 | 92.10 | 142 | 93.66 | −1.37 (2.11) |

No contrast reaches two standard errors in the harmful direction. Flagged floor proxies hit four points *more* than unflagged ones, so a stale-source veto would have removed the better protected-floor candidates. CLA-182 found the same sign on its floor proxy (93.9% flagged against 91.6% unflagged).

The nearest thing to a harmful contrast is model-selected NCAAB spreads with a stale forecast: −1.89 pp against the model (SE 0.93) and −1.78 against the mid (SE 0.92). It is one of roughly 50 contrasts and under two standard errors against the mid.

### 5.5 Do bucket gaps persist? Split-half check

Every feature-bucket-class cell with at least 40 legs in each half (Dec 3–12 against Dec 13–26): 111 cells.

| Measure | Value |
|---|---:|
| Correlation of cell gaps between halves | −0.08 |
| Cells with the same sign in both halves | 54 of 111 (49%) |
| Cells at 2+ SE in the first half | 15 |
| ...of those, same sign in the second half | 9 |
| ...of those, also at 2+ SE in the second half | 3 |

The gaps are noise. The three cells that repeated are one group of legs: prop NO legs whose forecast was 2–8 hours old at the last quote change (4–12 hours old at tip). Through Dec 26 that is 373 legs in 67 games on 13 dates. They hit 96.5% against a 93.1c mid in the NBA (312 legs) and 96.7% against 91.2c in the NHL (61). Their quote had typically sat unchanged for three hours.

This points the helpful way: NO ceilings with a quiet book hit more than priced. It is not a veto. As a tilt it earns nothing in the walk-forward test (NO ceilings, class × forecast-to-tip shift −0.00002, SE 0.00006), and four dates supply 276 of the 373 legs. It goes to the shadow log, not to selection.

### 5.6 Injury label (NBA)

| Label at last look | Class | Legs | Games | Hit % | Mid % | Gap (SE) |
|---|---|---:|---:|---:|---:|---:|
| Not listed | NO ceiling | 2,946 | 109 | 93.08 | 92.85 | +0.23 (0.47) |
| Not listed | Floor proxy | 1,073 | 109 | 91.43 | 91.66 | −0.23 (0.62) |
| Day-To-Day | NO ceiling | 43 | 19 | 95.35 | 92.29 | +3.06 (3.50) |
| Day-To-Day | Floor proxy | 24 | 16 | 95.83 | 91.27 | +4.56 (3.54) |
| Questionable | NO ceiling | 13 | 6 | 92.31 | 92.38 | −0.08 (7.77) |
| Questionable | Floor proxy | 5 | 5 | 100.00 | 90.90 | — |

Eighty-five listed-player legs at 90c+ is too few to judge. They show no penalty when the leg settles. CLA-182 reports that 39% of listed-player legs void, which is the real cost.

## 6. What a refreshed quote adds

Legs first seen at 90c+ with at least an hour between first and last quote: 4,501 legs, 21 dates. The first quote was a median 9.8 hours before tip, the last 0.8 hours.

| Midpoint move, first to last | Legs | Dates | Hit % | First mid % | Last mid % | Hit − first (SE) | Hit − last (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Down 5c or more | 44 | 15 | 81.82 | 91.26 | 84.25 | −9.44 (6.83) | −2.43 (6.82) |
| Down 2–5c | 310 | 20 | 89.03 | 91.60 | 88.98 | −2.56 (1.91) | +0.06 (1.90) |
| Within 2c | 3,868 | 21 | 93.02 | 92.84 | 92.91 | +0.18 (0.26) | +0.11 (0.26) |
| Up 2c or more | 279 | 20 | 91.40 | 90.92 | 93.46 | +0.47 (1.77) | −2.07 (1.79) |
| All | 4,501 | 21 | 92.53 | 92.62 | 92.59 | | |

Brier of the first mid 0.06823, of the last mid 0.06812: a difference of −0.00011 (SE 0.00019). On average a nine-hour-old 90c+ quote is as good as a fresh one, because 86% of quotes do not move 2c.

The 354 legs that fell 2c or more (7.9%) hit 88.1%, against 91.6% on the first quote. The later quote was right on them. Rises were not confirmed in the same way: legs that rose 2c or more hit 91.4%, close to their first mid, but the sample is small (SE 1.8). This matches the one-for-one pass-through of line moves in CLA-113.

**Use.** Price each leg from a quote taken at placement. If the mid has fallen 2c or more since selection, treat it as a new leg at the new price: re-run the 90c floor and, if it fails, replace it. Do not add a horizon term to the probability.

## 7. Real placed legs: time to tip at placement

Unique legs at a 90c+ ask (below 99.5c), by when the ticket was first placed relative to the game's scheduled tip.

| Placed | Ticket-leg rows | Unique legs | Dates | Hit % | Ask % | Misses |
|---|---:|---:|---:|---:|---:|---:|
| 60+ min before tip | 2,657 | 1,215 | 12 | 91.36 | 92.71 | 105 |
| 30–60 min before | 518 | 413 | 11 | 93.46 | 92.80 | 27 |
| 0–30 min before | 505 | 363 | 10 | 90.91 | 92.79 | 33 |
| 0–30 min after | 135 | 112 | 4 | 83.93 | 93.14 | 18 |
| 30–90 min after | 219 | 108 | 8 | 93.52 | 93.82 | 7 |
| 90+ min after | 59 | 47 | 4 | 91.49 | 93.40 | 4 |

Pre-game placements hit 0.7 points above to 1.9 points below the ask, with no trend in lead time. The window just after scheduled tip is the outlier: 9.2 points short (SE 2.4), on four dates.

Split by whether the ticket's tag contains `LIVE`:

| Placed after scheduled tip | Tickets | Unique legs | Dates | Hit % | Ask % | Gap, pp (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Tag contains `LIVE` | 7 | 55 | 3 | 94.55 | 92.07 | +2.5 |
| No live label | 35 | 211 | 7 | 87.68 | 93.83 | −6.15 (2.22) |
| Pre-game (reference) | — | 1,771 | 14 | 91.81 | 92.72 | −0.91 (0.56) |

Unlabelled-after-tip minus pre-game: **−5.24 pp (SE 2.29, 15 dates)**. By class:

| Class | After tip, no label | Hit % | Ask % | Pre-game | Hit % | Ask % | Contrast, pp (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NO ceiling | 69 | 84.06 | 93.57 | 1,003 | 93.22 | 92.86 | −9.87 (4.13) |
| `*PROT` YES | 68 | 85.29 | 94.40 | 306 | 89.54 | 93.32 | −5.33 (6.04) |
| Tail total/spread | 49 | 91.84 | 93.31 | 225 | 90.22 | 92.19 | +0.50 (4.87) |
| Other YES prop | 17 | 94.12 | 93.76 | 229 | 90.39 | 91.81 | +1.77 (7.30) |

By date (unlabelled, after tip): Dec 8, 42 of 45 hit; Dec 18, 11 of 15; Dec 21, 2 of 2; Dec 22, 29 of 32; Dec 23, 65 of 78; Dec 25, 2 of 3; Dec 26, 34 of 36. The gap is negative on six of seven dates. Dec 23 supplies 13 of the 26 misses. At the ask, 13 misses were expected.

In dollars: 50 tickets carried at least one unlabelled after-tip leg, with $160.51 staked in total. All 50 lost, which by itself says little, since 251 of the 252 tip-joined tickets lost. Forty had a miss among those legs. Eleven, with $40.77 staked, lost *only* on those legs.

Three cautions:

- The tag is the only live marker I used. Tickets named `D22_TODAY`, `D23L`, `D23N`, `D26EVE_PROT` and `D26LATE_PROT` may have been meant to include games in progress. If so, the finding reads "live legs at 90c+ under-hit their live ask", which CLA-100 already reported.
- The tip is the scheduled time. NBA games start about ten minutes later, so part of the 0–30 minute window is before the ball went up.
- CLA-182 measured the same thing on a different ledger (`research/loss_autopsy/legs_all.jsonl`, live marker `live_ingame`): 109 legs, 5.2 points short (SE 2.7). It also found those legs hit at the rate of their last *pre-game* mid. The two reads agree.

`research/live_snipe/preplacement_gate.py` (4,060 lines as read at 1:45 AM PT on Dec 27) computes minutes to tip in its late-news stage (lines 3440–3524) and skips legs for which `leg_is_live` (line 482) is true. A search of that file for an after-tip test found none. I did not audit `place_combo.py`.

## 8. Reading C: the scout's source ledger

| | Dec 17 run | Dec 24 run | Dec 26 run |
|---|---|---|---|
| Reddit seed subs (10) | 2 blocked (403), 8 skipped | same; `top.json` returned a placeholder page | same; `.rss` returned placeholder pages |
| Hacker News prefetch | OK, 14 items | OK, 16 items; 2 searches, 0 hits | OK, 12 items; 1 post used |
| arXiv prefetch | OK, 20 items | timed out, 10 items; query API throttled once | OK, 20 items; search page reachable |
| GitHub prefetch | OK, 20 items | OK, 20 items | OK, 20 items; 2 pages reviewed |
| Web search tool | — | — | throttled |
| Page fetches | not stated | 6 tried of 8 allowed; 4 returned data | about 14 tool calls |
| Findings listed | 5 | 3 (one re-read, two "already tracked") | 7 |
| New entries in `sources.json` | 18 | 3, all status notes, no content source | 11 |
| Experiments produced | 2 (DISC-001, 002) | 3 (DISC-003, 004, 005) | 3 (DISC-006, 007, 008) |
| Verdicts in `MASTER_FINDINGS.md` | NO EDGE × 2 | NO EDGE × 3 | NO EDGE × 3 |

Counts are from `research/discovery/*_prefetch.json`, `sources.json` and `*_experiments.json`. Verdicts are from `research/freebuff_runs/MASTER_FINDINGS.md`.

What the ledger shows:

- **Reddit has never returned content.** Eleven of the 32 registry entries are Reddit endpoints. All are blocked, skipped or placeholders across all three runs.
- **One paper carries the programme.** Seven of the eight experiments cite arXiv 2607.14430. Only the base-rate prior-shift experiment (DISC-006) does not.
- **The Dec 24 run had the weakest sources and added nothing new.** Its three registry additions are notes about failed endpoints. Its findings are a re-read of the Dec 17 paper and two items marked "already tracked". It still produced three experiments. Two repeat Dec 17 topics: DISC-003 repeats DISC-002 (leg-count markup), and DISC-004 repeats DISC-001 (time-to-event calibration). Both stopped at the wall DISC-001 had already reported: no multi-season file with both a quote time and a tip time, and no multi-leg quotes before 2026.
- **Eight of eight experiments ended NO EDGE**, with no promotion and no deployable fix.

Three runs cannot support a statistical test of whether source status predicts research yield. Descriptively: the run with degraded sources recycled an old source into duplicate experiments. No path leads from this ledger to a leg's hit rate.

## 9. Promote or reject, by target

| Target | Decision | Basis |
|---|---|---|
| 90%+ legs, any class: time-to-tip probability correction | **Reject** | 4.2: Brier change 0.00000 (SE 0.00001) on 31,988 test rows |
| 90%+ legs: source-timing probability shift (quote age, forecast age, last look, quiet time, snapshot count) | **Reject** | 5.2: no shift beats the mid; 5.5: cell gaps uncorrelated between halves |
| Protected star floors: stale-source veto | **Reject** | 5.4: flagged floor proxies hit 4.0 pp *more* (SE 1.3) |
| NO ceilings and right-tail breakouts: stale-source veto | **Reject** | 5.4: −0.88 pp (SE 0.99). The quiet-book group in 5.5 points the helpful way and earns no Brier |
| Tail-total and spread boosters: horizon or stale-source rule | **Reject** | 4.1: the 12-hour tail-total lean (−4.1 pp, SE 2.1) gets no walk-forward credit; 5.4: −1.39 (1.98) and −0.72 (0.77) |
| Model-selected 90%+ legs: forecast-age correction | **Reject** | 5.3: no better than a pooled shift; the mid alone gains 0.00330 |
| Dabble 16-leg accuracy | **No change** | No Dabble leg has quote and tip stamps in these panels. A flag that leaves per-leg hit rates unchanged leaves 16-of-16 unchanged: 0.9333¹⁶ = 33.1% with or without it |
| Combo multiplier efficiency | **No change** from timing features. See the after-tip item | Each unlabelled after-tip leg was bought at 93.8c and hit 87.7%: about 7% of multiplier overpaid per leg (0.938 / 0.877 = 1.070) |
| Pre-bet audit: after-tip leg on a ticket with no live label | **Shadow** | 7: −6.2 pp (SE 2.2) on 211 legs over 7 dates. Below the 12-date bar in 10.4 |
| Pre-bet audit: quote fell 2c or more since selection | **Shadow** (re-quote rule) | 6: 354 legs hit 88.1% against 91.6% on the old quote; the fresh quote was calibrated |
| Post-mortem audit: record timing fields on every placed leg | **Adopt as logging** | DISC-001 and DISC-004 both stopped because these fields were not stored |

Standing rules are unaffected. Protected Picks stay on, `*PROT` stays mandatory on YES player props, and Dabble slips stay at 16 legs. If a shadow flag is later promoted and removes a leg, the replacement is a pre-game leg on a different player, not a tighter rung on the same one.

## 10. Implementable output

### 10.1 Feature definitions and thresholds

All times are UTC and timezone-aware. `now` is the placement attempt time.

| Field | Definition | Threshold |
|---|---|---|
| `mins_to_tip` | `(tip_utc − now) / 60` | — |
| `after_tip` | `mins_to_tip < 0` | binary |
| `live_label` | ticket or leg is marked live by the builder (`leg_is_live(leg)` true, or the ticket tag carries a live marker) | binary |
| `flag_after_tip_unlabelled` | `after_tip and not live_label` | shadow flag 1 |
| `quote_age_s` | `now −` time of the bid/ask used to price the leg | log only |
| `sel_mid`, `sel_ts` | bid/ask midpoint and time when the leg was selected | — |
| `drift_c` | `100 × (mid_now − sel_mid)` | — |
| `flag_drift_down` | `drift_c ≤ −2.0` | shadow flag 2 |
| `model_age_h` | `(now − model_generated) / 3600` | log only; no threshold (rejected) |
| `horizon_bucket` | `mins_to_tip` in `after`, `0-60`, `60-180`, `180-480`, `480+` | log only (rejected) |

### 10.2 Prototype (not executed)

Saved as `CLA-185_scripts/cla185_source_timing_shadow.py`. Python would not run in this session, so it is untested.

```python
from datetime import datetime, timezone

DRIFT_DOWN_C = 2.0

def _dt(x):
    """Parse an ISO stamp to an aware UTC datetime; None if missing or naive."""
    if not x:
        return None
    d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    return d.astimezone(timezone.utc) if d.tzinfo else None

def timing_row(leg, ticket_tag, now, is_live):
    """One shadow row per leg per placement attempt. Never blocks."""
    tip, q_ts, sel_ts, mg = (_dt(leg.get(k)) for k in
                             ("tip", "quote_ts", "sel_ts", "model_generated"))
    bid, ask = leg.get("bid"), leg.get("ask")
    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
    mins = (tip - now).total_seconds() / 60 if tip else None
    drift = 100 * (mid - leg["sel_mid"]) if mid is not None and leg.get("sel_mid") is not None else None
    b = (None if mins is None else "after" if mins < 0 else "0-60" if mins < 60
         else "60-180" if mins < 180 else "180-480" if mins < 480 else "480+")
    return {
        "ts_utc": now.isoformat(), "ticket_tag": ticket_tag,
        "ticker": leg["ticker"], "side": leg["side"], "sport": leg.get("sport"),
        "leg_class": leg.get("leg_class"), "tip_utc": tip.isoformat() if tip else None,
        "mins_to_tip": None if mins is None else round(mins, 1), "horizon_bucket": b,
        "live_label": bool(is_live),
        "flag_after_tip_unlabelled": bool(mins is not None and mins < 0 and not is_live),
        "quote_age_s": (now - q_ts).total_seconds() if q_ts else None,
        "bid": bid, "ask": ask, "mid": mid,
        "width_c": None if mid is None else round(100 * (ask - bid), 1),
        "sel_mid": leg.get("sel_mid"), "sel_ts": sel_ts.isoformat() if sel_ts else None,
        "drift_c": None if drift is None else round(drift, 1),
        "flag_drift_down": bool(drift is not None and drift <= -DRIFT_DOWN_C),
        "model_age_h": (now - mg).total_seconds() / 3600 if mg else None,
        "p_used": leg.get("p_used"), "p_source": leg.get("p_source"),
        "result": None, "settled_utc": None,   # filled by the grader
    }
```

The caller writes one JSON line per leg per placement attempt and never changes the ticket. Missing or naive times produce `None`, not a guess. A missing tip yields `flag_after_tip_unlabelled = false` and a null `mins_to_tip`, so missing-tip rows can be counted separately.

### 10.3 Shadow-output schema

File `data/shadow/source_timing_YYYY-MM-DD.jsonl`, append-only, one row per leg per placement attempt.

| Field | Type | Notes |
|---|---|---|
| `ts_utc` | string | placement attempt time |
| `ticket_tag`, `ticker`, `side`, `sport`, `leg_class` | string | `leg_class` in `PROT_YES`, `NO_CEIL`, `TAIL`, `YES_PROP`, `ML` |
| `tip_utc` | string or null | scheduled start |
| `mins_to_tip` | number or null | negative after tip |
| `horizon_bucket` | string or null | `after`, `0-60`, `60-180`, `180-480`, `480+` |
| `live_label` | bool | builder's own live marker |
| `flag_after_tip_unlabelled` | bool | shadow flag 1 |
| `quote_age_s`, `bid`, `ask`, `mid`, `width_c` | number or null | quote used for pricing |
| `sel_mid`, `sel_ts`, `drift_c` | number/string or null | quote at selection and move since |
| `flag_drift_down` | bool | shadow flag 2 |
| `model_age_h` | number or null | logged, no rule |
| `p_used`, `p_source` | number/string | probability the builder used and its source |
| `result`, `settled_utc` | 0/1 and string, null until graded | filled by the grader from Kalshi settlement |

### 10.4 Promotion criteria

Scored only on rows logged after the shadow file starts. Unique legs (ticker, side, slate date), ask 0.90–0.995, width 5c or less, date-clustered errors.

**Flag 1, after-tip unlabelled, to a pre-bet block.** All of:

1. At least 300 flagged legs on at least 12 slate dates and 3 sports.
2. Flagged hit rate minus ask at or below −3.0 pp, with the upper 95% bound below zero.
3. Flagged minus unflagged contrast at or below −2.0 pp, with the upper 95% bound below zero.
4. No single date supplies more than a third of the flagged misses.
5. Pre-game legs in the same file within 1.5 pp of their ask, as a check on the grading.

Today: 211 legs, 7 dates, −6.2 pp (SE 2.2), contrast −5.2 pp (SE 2.3), and Dec 23 holds half the misses. Criteria 1 and 4 fail. A block would send the leg to the live path with a live label, or replace it with a pre-game leg on a different player. It would not drop protections.

If the placer is meant never to buy after tip without a live label, the flag count should be zero and the block is a correctness guard, not a statistical rule. That is an operator decision and needs no further sample.

**Flag 2, quote fell 2c or more, to a re-quote rule.** All of:

1. At least 400 flagged legs on at least 15 dates.
2. Hit rate minus `sel_mid` at or below −2.0 pp, with the upper 95% bound below zero.
3. Hit rate minus `mid` at placement within 1.5 pp of zero.

Today: 354 tracker legs, −3.4 pp against the old quote, calibrated against the new one. The standard error on the 2–5c group alone is 1.9 pp, so criterion 2 is not yet met.

**Rejected features** (`model_age_h`, `horizon_bucket`, last-look gap, quiet time, snapshot count) are logged for the post-mortem and carry no rule. Re-open one only if a walk-forward shift on at least 20,000 new test legs beats the mid on Brier by 2 SE in at least two of three sports.

### 10.5 Scout-side changes (proposals only)

1. **No new source, no new experiments.** When a run adds no content source to `sources.json`, write the status note and stop. On Dec 24 that rule would have saved three experiment runs, two of them repeats that stopped at a known data gap.
2. **Check the data gate before queueing.** DISC-001 recorded that no multi-season file holds quote and tip times. An experiment needing those fields should be refused until 10.3 has built them.
3. **Stop making briefs from status headings.** "Source status", "Source status this run", "Not found", "Not done" and "Verdict" hold no hypothesis. CLA-182 section 9.4 proposes the same stop-list.
4. **Retire the Reddit seeds**, or route them through a source that answers. Eleven registry entries have returned nothing in three runs.

## 11. Limits

- **One window.** Twenty-four days in December 2026, three sports. No NFL, NCAAF or MLB leg has quote and tip stamps on disk.
- **Model-selected tracker.** Legs enter only at a model or calibrated probability of 0.70 or more. Results describe legs the builder would consider, not the whole market.
- **Standard series, not `*PROT`.** Tracker floor proxies are standard YES props. Real `*PROT` legs appear only in the placed panel, on five dates.
- **Forward holdout is two dates.** Dec 25 and 26, NBA props only, and both ran hot (hit 95.2% against a 92.4c mid). It cannot confirm or refute anything alone.
- **Hourly sampling.** The tracker cannot see the last minutes before tip. Quote age is measured from the last *change*, so an unchanged quote looks old even when it was re-checked. `runs.jsonl` corrects for that in the last-look feature only.
- **Dec 26 grades** come from a model-continuous CSV by way of a sibling extract, not from `results.jsonl`.
- **Scheduled tips and first placement stamps.** Actual start times and later fills would move legs between the windows in section 7.
- **Live intent is inferred from the tag.** See the cautions in section 7.
- **Clustered errors on few dates** understate uncertainty. Cells with under ten dates should be read as descriptive.
- **Multiplicity.** About 50 flag contrasts and 111 bucket cells were examined. Isolated cells at two to three standard errors are expected by chance; section 5.5 measures how few persist.
- **No Python or DuckDB.** The parquet quote log DISC-004 used (57,450 legs) could not be read here. The prototype is untested.

## 12. Files

In `research/claude_architect/reports/CLA-185_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `panel.jsonl` | 32,773 | One row per tracked leg: first and last pre-tip quote, quotes as of 12, 6, 3 and 1 hours before tip, last logger run before tip, result |
| `panel26.jsonl` | 1,265 | Dec 26 legs of `panel.jsonl` with outcomes attached |
| `featx.jsonl` | 32,368 | Flat feature rows for every graded leg (Dec 3–26): class, quote, timing features, checkpoint mids, holdout marker |
| `placed.jsonl` | 18,117 | CLA-175 ticket-leg rows with tracker tip time and hours to tip at placement |
| `README.md` | — | The `jq` programs and check values |
| `cla185_source_timing_shadow.py` | — | Prototype from 10.2, not executed |

Three intermediate files (the 70 MB slim copy of the tracker log, the unjoined leg table and the Dec 3–25 feature file) were deleted after use to save disk. The README gives the programs that rebuild them.

Inputs read: `research/discovery/2026-12-17_discovery.md`, `2026-12-24_discovery.md`, `2026-12-26_discovery.md`, the three `*_prefetch.json` and `*_experiments.json` files, `sources.json`; `research/freebuff_runs/MASTER_FINDINGS.md` (DISC-001 to DISC-008 summaries), `disc001_*.md`, `disc004_*.md`; `research/forward_tracker/log.jsonl`, `results.jsonl`, `runs.jsonl`, `README.md`; `CLA-173_scripts/dec26.jsonl`; `CLA-175_scripts/tl.jsonl`; `research/live_snipe/preplacement_gate.py` (read only); and the sibling report `cla-182_walk_forward_validation_source_status.md`.
