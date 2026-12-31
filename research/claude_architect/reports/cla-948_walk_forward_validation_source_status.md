# CLA-948: Walk-forward validation, "Source status" (pass 4)

Claude Architect, Worker 2. December 30, 2026, 06:29 to about 07:00 AM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database, `-wal`/`-shm` file or parquet was opened.

**Holdout.** No result for a game dated December 27 or later was opened. The newest outcome used is from December 26. Section 7 uses December 27–29 *quotes* only, restricted to rows logged at least 30 minutes before the scheduled start, so no in-play price (which would reveal the result) was read.

**Tooling.** `python3` needs approval in this worker shell, so every number comes from inline `jq`. The programs are recorded verbatim in `CLA-948_scripts/README.md` and their outputs are saved as `r1`–`r6` JSON files. `CLA-948_scripts/cla948_source_status_shadow.py` is an **unexecuted** port.

---

## 0. Bottom line

"Source status" is a section heading in `research/discovery/2026-12-26_discovery.md` (lines 35–38), not a hypothesis. It records that two Reddit feeds returned placeholders, that web search failed with an HTTP 429 on that run, and that the arXiv search page was reachable. Nothing in it bears on a leg. As in passes 1–2, I tested the nearest leg-level reading: **does the status of a leg's inputs (book state, quote age, logger gap, model age, injury-label change) tell us anything about its hit rate that the Kalshi mid does not?**

Passes 1 and 2 answered "no" with cell shifts and with an ordered gate. This pass adds four tests that had not been run:

1. **Status-aware fallback anchor (new, rejected).** When a book goes wide, should the probability fall back to the last tight quote? No. Only 132 of 1,958 wide legs (6.7%) ever had a tight quote. On those, the last tight mid scores **worse** than the current wide mid (paired Brier +0.0038, t +1.98; worse in 3 of 3 folds). The current mid already contains what the widening means. One-sided books never had a tight quote at all (0 of 136).
2. **Each status flag as a log-odds shift on the mid, expanding window (new form, null).** 60 arms (10 flags × 6 universes), 44 with enough data to fit. ΔBrier is negative in 13 and positive in 31. The best is t −1.41 on 6 test legs; the largest is t +2.18 in the wrong direction (the shift hurts). **None reaches |t| 3; none reaches 2 in the helpful direction.**
3. **Equivalence bounds (new).** At mid 90¢+, the 90% interval for the hit rate of flagged legs minus the mid is −0.4 to +1.2 pp for stale quotes (n 3,624), −1.3 to +0.7 for old model stamps (n 2,727) and −0.4 to +1.0 for any flag (n 5,447). A status penalty larger than about 1.4 pp is ruled out for every flag except the logger gap, which has only 417 legs (bound −3.9). This is the first pass that bounds the effect instead of only failing to find one.
4. **Protected floors through the twin market (new join, null).** 507 of 593 unique placed pre-game `*PROT` YES floors (85%) have a standard-series twin in the tracker. The twin's status splits nothing: under 96¢, clean-twin legs ran −4.0 pp against the ask (SE 2.6) and flagged-twin legs −5.4 (SE 3.4). At 96¢+ both hit 100% (17 and 20 unique legs).

One weak pattern appeared and did not survive: YES floors whose quote had not changed for 90+ minutes ran −0.7 pp against the mid versus +1.2 for fresher quotes (difference −1.9, SE about 1.7). The sign flips across folds (+4.4, −2.2, −1.6) and there is no dose response. I registered it as a watch cell on the sealed days, not as a lead.

**Verdict**

| Item | Verdict |
|---|---|
| Any status flag as a probability input (stale, logger gap, old model, label change, recovered book, wide book) | **REJECT.** Fourth null; now with an upper bound of about 1.4 pp at 90¢+ |
| Fallback to the last tight mid when a book widens | **REJECT** |
| Twin-market status as a selector for protected floors | **REJECT** |
| One-sided book = block; wide book (5¢+) = re-quote before use | **KEEP** as process gates (unchanged from CLA-695/705) |
| `*PROT` YES floor at 96¢+ | **KEEP** (unchanged; the twin join agrees: 37 of 37 unique legs hit) |
| Promotion to live code or leg probabilities | **NONE** |

A frozen shadow file for December 27–29 (5,411 legs, no outcomes) and five registered tests are in section 7. They can be scored only when Blaine opens the holdout.

---

## 1. What this pass adds to the earlier ones

| Pass | Report | What it did | Gap closed here |
|---|---|---|---|
| 1 | CLA-182, CLA-209 | Cell shifts by flag; "quote age" shown to be time since last change | Additive shifts on probability, one flag at a time, no bound on effect size |
| 2 | CLA-695 | Ordered v2 gate scored on placed and tracker legs; class offsets | Gate tested as blocks; no test of *which anchor to use* when a source degrades |
| 2 (prototype) | CLA-705 | v3 gate, forward shadow on Dec 27–28 fills | Placed tickets only |
| 3 (neighbour) | CLA-781 | G715 gate: width block is the whole gate effect | Did not ask whether a widened book should fall back to its earlier price |
| **4** | this | Fallback anchor; log-odds flag shifts with ridge; equivalence bounds; twin join for protected floors; logger gap separated from change age per leg; forward flag rates on unseen quotes | — |

Data that is new since pass 2: December 26 tracker legs now have results (632 legs in the 85–99¢ ask band), and the tracker has December 27–29 quotes (used for firing rates only).

---

## 2. Data and definitions

**Tracker panel** (`CLA-948_scripts/s1_path.jsonl`, 32,100 settled legs). Built from CLA-781's compact quote rows (220,855 rows, game dates Dec 3–26) and its decision table, plus the logger run log (`research/forward_tracker/runs.jsonl`, 425 runs).

| Slice | Legs | Dates | Games |
|---|---:|---:|---:|
| Ask 0.85–0.99, NBA player props | 7,535 | 18 | 117 |
| Ask 0.85–0.99, NCAAB lines and totals | 9,294 | 20 | 734 |
| Ask 0.85–0.99, NHL player props | 1,234 | 15 | 109 |
| Two-sided book, mid 0.845–0.995 | 17,139 | 22 | — |
| Two-sided book, mid 0.895–0.995 ("90%+ legs") | 11,171 | 22 | — |

**Decision time** D = scheduled start − 30 minutes (CLA-781 convention). Every feature uses rows logged at or before D.

| Feature | Definition | Flag |
|---|---|---|
| `book_state` | From the row in force at D: `ONE` if bid is missing or under 0.30; `W5` if ask − bid ≥ 5¢; `W34` if 3–4¢; `TIGHT` if ≤ 2¢ | — |
| `mid` | (ask + bid) / 2, two-sided books only | — |
| `change_age_min` | D − time that row was logged. The tracker writes a row only when something changes (`ft_common.py:61-63`), so this is time since the last change | `STALE` > 90 |
| `look_age_min` | D − the last logger run that covered the sport | `LOOK` > 90 |
| `model_age_min` | Row log time − model stamp on that row (clock offset corrected) | `MODOLD` > 360 |
| `news` | Injury label on the row in force differs from the first non-null label on the path | `NEWS` |
| `recovered` | `TIGHT` now, and an earlier row was one-sided or wider than 4.5¢ | `RECOV` |
| `last_tight_mid` | Mid of the latest row at or before D with bid ≥ 0.30 and width ≤ 2¢ | — |

Flag frequencies in the two-sided 85%+ universe:

| Sport | Legs | STALE | LOOK | MODOLD | RECOV | W5 | NEWS | Median change age | Median look age |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 7,187 | 1,882 | 0 | 969 | 1,641 | 182 | 72 | 47 min | 19 min |
| NCAAB | 8,807 | 2,862 | 578 | 2,247 | 3,389 | 1,477 | 0 | 49 min | 20 min |
| NHL | 1,145 | 444 | 0 | 938 | 498 | 11 | 0 | 77 min | 20 min |

Two things follow before any outcome is read:
- **A true source gap is rare.** `LOOK` fires on 578 legs, all NCAAB, on the logger outage dates. 577 of them are also `STALE`. Everywhere else "stale" means the price was watched and did not move.
- **`MODOLD` is mostly a sport label.** The NHL model was stamped once a day (median age 1,060 minutes), so 82% of NHL legs carry it.

**Placed panel.** CLA-695's `pl695.jsonl`, pre-game legs with an ask and a result (Dec 1–26), joined to the tracker leg for the same market. A `*PROT` ticker is mapped to its standard twin by dropping `PROT` from the series name. 5,865 ticket-legs matched.

**Scoring.** Hit rate, mean price, residual (hit − price) with a game-clustered standard error, Brier score, and paired Brier differences. Walk-forward fits use an expanding window by date with at least 5 earlier dates.

---

## 3. Test 1: which anchor when the book is degraded?

Ask 0.85–0.99 at D. "Naive mid" is (ask + bid)/2 with a missing bid read as 0.

| Book state | Legs | Games | Hit | Ask | Naive mid | Hit − ask (SE) | Hit − mid (SE) | Brier, ask | Brier, mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| TIGHT (≤ 2¢) | 11,593 | 894 | 91.0 | 91.4 | 90.7 | −0.4 (0.3) | +0.3 (0.3) | 0.0804 | 0.0804 |
| W34, never tight | 2,449 | 680 | 91.8 | 93.4 | 91.7 | −1.6 (0.7) | +0.1 (0.7) | 0.0731 | 0.0729 |
| W34, tight earlier | 1,927 | 586 | 90.2 | 92.5 | 90.9 | −2.3 (0.7) | −0.7 (0.7) | 0.0883 | 0.0878 |
| W5, never tight | 1,826 | 485 | 91.4 | 94.5 | 89.7 | −3.1 (0.9) | +1.7 (0.9) | 0.0780 | 0.0772 |
| W5, tight earlier | 132 | 75 | 92.4 | 92.5 | 89.4 | −0.1 (1.9) | +3.0 (2.0) | 0.0712 | 0.0719 |
| ONE (bid < 0.30) | 136 | 37 | 50.0 | 95.8 | 52.0 | −45.8 (13.6) | −2.0 (5.8) | 0.4539 | 0.2455 |

**The fallback anchor.** For legs that were tight earlier and are wider at D:

| Cell | Legs | Last tight mid | Hit − last tight (SE) | Brier, last tight | Paired Brier vs current mid | t | Median age of last tight |
|---|---:|---:|---:|---:|---:|---:|---:|
| W34, tight earlier | 1,927 | 90.7 | −0.5 (0.7) | 0.0879 | +0.00012 | +0.79 | 150 min |
| W5, tight earlier | 132 | 88.4 | +4.1 (2.1) | 0.0757 | +0.00383 | +1.98 | 140 min |
| W5, Dec 3–9 | 24 | 91.4 | +4.5 (4.4) | 0.0470 | +0.00208 | +1.18 | 203 min |
| W5, Dec 10–17 | 44 | 88.0 | +2.9 (4.8) | 0.0924 | +0.00942 | +1.69 | 210 min |
| W5, Dec 18–26 | 64 | 87.5 | +4.7 (2.3) | 0.0750 | +0.00064 | +0.75 | 106 min |

A positive paired difference means the fallback is worse. It is worse in every row.

What this says:
1. **Wide is a standing condition, not a degradation.** 93% of wide books were never tight. There is seldom a "last good reading" to fall back to.
2. **When a tight book does widen, the price moved for a reason.** The last tight mid sits 1.0 pp below the current mid and the leg hits above both. Falling back throws information away.
3. **One-sided books were born one-sided** (0 of 136 had an earlier tight quote). They hit 50.0% against a naive mid of 52.0¢. This repeats CLA-695's finding on a panel with one more day: block the leg, and never rank on its ask.
4. **The truth on wide books sits between the mid and the ask.** For never-tight W5 books the mid is 1.7 pp low and the ask 3.1 pp high. A walk-forward shift fitted to this (section 4, arm W5) does not beat the mid out of sample (t −0.85 at 85%+, +0.21 at 90%+), so it stays a description.

By class, the widened cell is mostly NBA NO ceilings (72 of 132 legs, 30 games): hit 95.8% against an ask of 91.8¢ (+4.1 pp, SE 2.0), a current mid of 88.8¢ and a last tight mid of 87.5¢. The fallback is significantly worse there (t +3.39). This is post hoc and player NO ceilings are not allowed on Kalshi tickets, so it changes nothing; I note it because it is the mirror of the fallback idea. The widened book was right and the old price was wrong.

**Per-leg price efficiency by book state** (hit ÷ price, ask 0.85–0.99):

| Book state | Legs | Hit ÷ ask | Ten such legs | Hit ÷ mid |
|---|---:|---:|---:|---:|
| TIGHT | 11,593 | 0.9955 | 0.956 | 1.0036 |
| W34 | 4,376 | 0.9794 | 0.812 | 0.9972 |
| W5 | 1,958 | 0.9694 | 0.733 | 1.0195 |
| ONE | 136 | 0.5219 | 0.0015 | 0.9622 |

A ten-leg ticket built from 5¢-wide books starts 27% below fair at the ask before the RFQ markup. Built from tight books it starts 4% below. That is the combo-multiplier cost of width, and it is a price effect: the mid is within 2% of fair in every two-sided state.

---

## 4. Test 2: each status flag as a correction to the mid

Model: p = σ(log-odds(mid) + b). For each test date, b is fitted on flagged legs from earlier dates only (Newton steps, ridge 2, at least 5 earlier dates) and applied to that date's flagged legs. ΔBrier = Brier(p) − Brier(mid); negative means the flag carries information. t uses date clusters. "All-data residual" is hit − mid over every flagged leg with a game-clustered SE.

`ANY` = STALE or LOOK or MODOLD or W5 or NEWS. `NONE` = none of those and width ≤ 2¢ (the clean set; legs that are only 3–4¢ wide are in neither).

### 4.1 All classes

| Universe | Flag | Legs | All-data residual (SE) | Test legs | Test dates | Out-of-sample residual | ΔBrier | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| mid 85%+ | STALE | 5,188 | +0.5 (0.4) | 4,024 | 17 | +0.7 | +0.00001 | +0.25 |
| mid 85%+ | MODOLD | 4,154 | −0.2 (0.6) | 3,415 | 15 | −0.1 | +0.00011 | +1.32 |
| mid 85%+ | W34 | 4,153 | −0.3 (0.6) | 2,896 | 16 | −0.6 | +0.00004 | +1.06 |
| mid 85%+ | W5 | 1,670 | +1.6 (0.9) | 1,331 | 16 | +1.5 | −0.00026 | −0.85 |
| mid 85%+ | RECOV | 5,528 | +0.2 (0.4) | 3,962 | 15 | +0.3 | +0.00002 | +1.61 |
| mid 85%+ | NEWS | 72 | +2.9 (3.4) | 12 | 2 | +9.5 | −0.00258 | −1.37 |
| mid 85%+ | ANY | 7,938 | +0.3 (0.4) | 6,271 | 17 | +0.3 | +0.00002 | +0.83 |
| mid 85%+ | NONE | 6,414 | +0.6 (0.4) | 5,045 | 14 | +0.7 | −0.00003 | −0.78 |
| mid 85%+ | LOOK | 578 | +0.9 (1.6) | — | — | — | — | — |
| mid 90%+ | STALE | 3,624 | +0.4 (0.5) | 2,847 | 17 | +0.6 | +0.00004 | +0.91 |
| mid 90%+ | MODOLD | 2,727 | −0.3 (0.6) | 2,314 | 15 | −0.3 | +0.00006 | +1.07 |
| mid 90%+ | W34 | 2,984 | −0.4 (0.6) | 2,071 | 16 | −0.6 | −0.00002 | −0.64 |
| mid 90%+ | W5 | 1,181 | +0.9 (0.9) | 928 | 16 | +0.7 | +0.00011 | +0.21 |
| mid 90%+ | RECOV | 3,483 | +0.3 (0.5) | 2,593 | 15 | +0.6 | +0.00003 | +0.86 |
| mid 90%+ | NEWS | 43 | +3.1 (3.2) | 8 | 2 | +7.4 | −0.00181 | −1.39 |
| mid 90%+ | ANY | 5,447 | +0.3 (0.4) | 4,349 | 17 | +0.3 | +0.00004 | +0.77 |
| mid 90%+ | NONE | 3,795 | +0.5 (0.4) | 2,973 | 14 | +0.6 | −0.00003 | −1.13 |
| mid 90%+ | LOOK | 417 | −0.8 (1.9) | — | — | — | — | — |

`LOOK` fires on four dates only (Dec 14, 15, 18 and 19), so no test date has 5 earlier dates and no walk-forward fit exists. Its all-data residual is null on both rows.

### 4.2 By leg class, mid 90%+

| Class | Flag | Legs | All-data residual (SE) | Test legs | Test dates | ΔBrier | t |
|---|---|---:|---:|---:|---:|---:|---:|
| YES floors (NBA) | STALE | 392 | −1.8 (1.9) | 343 | 12 | +0.00012 | +0.50 |
| YES floors | MODOLD | 191 | +2.5 (1.5) | 155 | 8 | −0.00039 | −0.68 |
| YES floors | W34 | 124 | +0.1 (2.3) | 109 | 13 | +0.00147 | +2.18 |
| YES floors | RECOV | 278 | +1.3 (1.6) | 187 | 9 | +0.00027 | +0.56 |
| YES floors | ANY | 438 | −1.9 (1.7) | 383 | 13 | +0.00006 | +0.22 |
| YES floors | NONE | 548 | +0.6 (1.2) | 468 | 13 | +0.00018 | +1.09 |
| NO ceilings (NBA, NHL) | STALE | 963 | −0.2 (0.9) | 740 | 13 | +0.00042 | +1.41 |
| NO ceilings | MODOLD | 879 | +0.5 (0.9) | 547 | 10 | +0.00021 | +1.13 |
| NO ceilings | W34 | 596 | −0.5 (1.1) | 508 | 13 | +0.00025 | +0.99 |
| NO ceilings | W5 | 106 | +2.4 (2.3) | 96 | 10 | +0.00010 | +0.08 |
| NO ceilings | RECOV | 856 | +0.3 (1.1) | 579 | 12 | +0.00050 | +1.79 |
| NO ceilings | NEWS | 31 | +7.5 (2.0) | 6 | 2 | −0.00350 | −1.41 |
| NO ceilings | ANY | 1,460 | +0.6 (0.7) | 1,080 | 14 | +0.00009 | +0.97 |
| NO ceilings | NONE | 1,737 | +1.0 (0.6) | 1,457 | 13 | −0.00010 | −1.09 |
| Totals (NCAAB, both sides) | STALE | 703 | +1.7 (1.0) | 531 | 14 | −0.00008 | −0.29 |
| Totals | MODOLD | 679 | −1.2 (1.5) | 659 | 5 | +0.00235 | +0.94 |
| Totals | W34 | 1,171 | −1.1 (1.1) | 722 | 13 | −0.00013 | −0.40 |
| Totals | W5 | 576 | +1.5 (1.3) | 420 | 13 | −0.00006 | −0.15 |
| Totals | RECOV | 835 | −0.1 (1.0) | 628 | 12 | +0.00014 | +1.15 |
| Totals | ANY | 1,414 | +0.5 (0.9) | 1,120 | 14 | +0.00033 | +0.72 |
| Totals | NONE | 567 | +0.8 (1.2) | 374 | 10 | −0.00000 | −0.08 |
| Spreads and moneylines (NCAAB) | STALE | 1,566 | +0.8 (0.6) | 1,233 | 15 | +0.00016 | +0.52 |
| Spreads and moneylines | MODOLD | 978 | −1.0 (1.0) | 951 | 12 | +0.00012 | +0.76 |
| Spreads and moneylines | W34 | 1,093 | +0.3 (0.7) | 732 | 14 | +0.00025 | +0.99 |
| Spreads and moneylines | W5 | 489 | −0.1 (1.4) | 401 | 14 | +0.00065 | +0.85 |
| Spreads and moneylines | RECOV | 1,514 | +0.3 (0.7) | 1,199 | 13 | +0.00007 | +1.04 |
| Spreads and moneylines | ANY | 2,135 | +0.4 (0.6) | 1,766 | 15 | +0.00016 | +0.66 |
| Spreads and moneylines | NONE | 943 | −0.5 (0.9) | 674 | 10 | +0.00018 | +1.12 |

### 4.3 Reading the 60 arms

- 44 arms had enough data to fit. ΔBrier was negative in 13 and positive in 31. Mean t +0.42.
- Smallest t: −1.41 (NO ceilings after a label change, 6 test legs on 2 dates). Largest: +2.18 (YES floors in 3–4¢ books; the shift hurts).
- Under no effect, the median of the largest |t| among 44 independent fits is about 2.4 (these universes overlap, so somewhat less). Observed 2.18. **The table is what noise looks like.**
- The clean set (`NONE`) needs no correction either: t −0.78 and −1.13. Clean legs are not underpriced.
- The NO-ceiling label-change cell (+7.5 pp, SE 2.0, n 31) has the same sign as CLA-672's NEWS-ABS-1b (+1.8) and CLA-695's placed-leg figure (+2.9). It rests on 31 legs and 2 test dates, and the leg type is not allowed on Kalshi tickets. Shadow note only.

### 4.4 Equivalence bounds at mid 90%+

90% interval for (hit − mid) on flagged legs, from the all-data residual ± 1.645 SE:

| Flag | All classes | YES floors | NO ceilings | Totals | Spreads and moneylines |
|---|---|---|---|---|---|
| STALE | −0.4 to +1.2 | −4.9 to +1.3 | −1.7 to +1.3 | +0.1 to +3.3 | −0.2 to +1.8 |
| MODOLD | −1.3 to +0.7 | 0.0 to +5.0 | −1.0 to +2.0 | −3.7 to +1.3 | −2.6 to +0.6 |
| W34 | −1.4 to +0.6 | −3.7 to +3.9 | −2.3 to +1.3 | −2.9 to +0.7 | −0.9 to +1.5 |
| RECOV | −0.5 to +1.1 | −1.3 to +3.9 | −1.5 to +2.1 | −1.7 to +1.5 | −0.9 to +1.5 |
| ANY | −0.4 to +1.0 | −4.7 to +0.9 | −0.6 to +1.8 | −1.0 to +2.0 | −0.6 to +1.4 |
| LOOK | −3.9 to +2.3 | — | — | −2.3 to +5.9 | −6.5 to +1.7 |

Leaving the logger gap aside (417 legs on four dates), no flag can be hiding a penalty beyond 1.4 pp across all classes. By class the worst bound is 2.3 pp for NO ceilings, 3.7 for totals and 2.6 for spreads and moneylines. **YES floors are the one class where the data cannot rule out a penalty of practical size** (up to 4.9 pp for stale quotes): only 392 flagged legs at 90%+. That is why the stale-floor cell gets its own check in section 5 and a registered test in section 7.

**Power.** To confirm a 2 pp stale-floor penalty at t 3, the SE must fall from 1.9 to 0.67 pp. That needs about 3,200 stale 90%+ floors: roughly 140 NBA slates at the December rate of 23 per slate, so it cannot be settled this season on tracker data. A 1 pp effect across all classes needs about 8,200 stale legs at 90%+ (SE 0.33), roughly 20 more slates at December volume, so the all-class bound can be tightened to under 1 pp by late January.

---

## 5. The stale YES-floor cell, checked

Two-sided books, mid 0.845–0.995.

| Class | Change age | Legs | Games | Hit | Mid | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| YES floor | 0–30 min | 906 | 83 | 89.8 | 89.3 | +0.5 (1.1) |
| YES floor | 30–90 min | 595 | 104 | 91.3 | 89.1 | +2.2 (1.2) |
| YES floor | 90–240 min | 361 | 89 | 89.5 | 89.7 | −0.2 (2.1) |
| YES floor | 240+ min | 319 | 83 | 88.4 | 89.6 | −1.2 (1.6) |
| NO ceiling | 0–30 min | 2,810 | 179 | 91.3 | 90.4 | +1.0 (0.6) |
| NO ceiling | 30–90 min | 1,695 | 193 | 91.2 | 90.6 | +0.6 (0.8) |
| NO ceiling | 90–240 min | 946 | 165 | 88.7 | 90.2 | −1.5 (1.2) |
| NO ceiling | 240+ min | 700 | 153 | 91.0 | 90.1 | +0.9 (1.0) |

| Class | Fold | Fresh: legs, hit − mid (SE) | Stale: legs, hit − mid (SE) |
|---|---|---|---|
| YES floor | Dec 3–9 | 234, +1.3 (2.4) | 136, +4.4 (2.1) |
| YES floor | Dec 10–17 | 503, +0.5 (1.5) | 301, −2.2 (1.8) |
| YES floor | Dec 18–26 | 764, +1.6 (1.2) | 243, −1.6 (3.0) |
| NO ceiling | Dec 3–9 | 948, +1.2 (0.9) | 484, −3.2 (1.8) |
| NO ceiling | Dec 10–17 | 1,715, +1.1 (0.7) | 613, +0.2 (1.3) |
| NO ceiling | Dec 18–26 | 1,842, +0.3 (0.8) | 549, +1.0 (1.0) |

- YES floors pooled: stale −0.7 (SE 1.4, n 680), fresh +1.2 (SE 0.9, n 1,500). Difference −1.9 pp, SE about 1.7, z about −1.1. At mid 90%+: stale −1.8 (SE 1.9, n 392), fresh +0.4 (SE 0.9, n 710).
- The stale cell is positive in the first fold and negative in the next two. By date, stale ran below fresh on 9 of 17 dates. The 30–90 minute bucket is the best one, so there is no monotone age effect.
- The NO-ceiling stale gap shrank from −4.4 to −0.9 to +0.7 across folds. That is CLA-209's "freshness reversal closed" again, on unselected legs.
- On placed legs with a tracker match (section 6), unprotected YES floors with a stale tracker quote ran −6.2 (SE 3.3, 159 unique) against 0.0 (SE 2.3, 284) for clean ones. Same sign, z about −1.5, and the status there is read at start − 30, after most placements.

**Reading:** two panels agree in sign and neither is significant; fold signs disagree. Not a lead. It is the one cell whose bound in 4.4 is too wide to close, so it goes into the sealed test as a watch cell with a stated prior.

---

## 6. Protected floors and other placed legs, through the tracker twin

The tracker holds almost no `*PROT` series (0 legs on Dec 27–29, 14 in December), so status can reach a protected floor only through its standard twin. Status is read at start − 30 minutes, which is later than most placements. Treat this section as a **diagnostic with a look-ahead advantage**, not a decision-time test. A flag that fails here would not pass a stricter one.

Unique placed pre-game legs with a tracker match, residual against the placed ask:

| Class | Ticket-legs | Unique | Games | Hit | Ask | Tracker mid | Hit − ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES floor | 1,387 | 507 | 34 | 84.2 | 88.3 | 85.9 | −4.1 (2.2) |
| Unprotected YES floor | 767 | 493 | 67 | 85.2 | 87.6 | 86.7 | −2.4 (1.8) |
| NO ceiling | 2,785 | 1,525 | 140 | 88.2 | 87.1 | 86.2 | +1.1 (1.1) |
| Game total | 525 | 230 | 133 | 80.9 | 85.0 | 84.1 | −4.2 (3.9) |
| Spread, moneyline | 401 | 233 | 142 | 85.4 | 86.1 | 85.3 | −0.7 (2.6) |

Split by the twin's status (first match wins: one-sided, W5, STALE, MODOLD, W34, else clean):

| Class | Twin status | Unique | Games | Hit | Ask | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---:|
| `*PROT` YES | clean | 258 | 31 | 84.5 | 88.0 | −3.5 (2.5) |
| `*PROT` YES | STALE | 152 | 28 | 82.9 | 88.8 | −5.9 (4.2) |
| `*PROT` YES | W34 | 82 | 26 | 82.9 | 89.0 | −6.0 (3.6) |
| `*PROT` YES | W5 | 12 | 6 | 100.0 | 83.9 | +16.1 (9.0) |
| Unprotected YES | clean | 284 | 59 | 88.0 | 88.0 | 0.0 (2.3) |
| Unprotected YES | STALE | 159 | 51 | 81.1 | 87.3 | −6.2 (3.3) |
| Unprotected YES | W34 | 38 | 29 | 81.6 | 87.0 | −5.4 (5.3) |
| NO ceiling | clean | 666 | 98 | 89.2 | 88.2 | +1.0 (1.1) |
| NO ceiling | STALE | 509 | 113 | 87.8 | 86.7 | +1.1 (1.7) |
| NO ceiling | MODOLD | 183 | 43 | 83.1 | 83.1 | −0.1 (3.2) |
| NO ceiling | W34 | 137 | 58 | 91.2 | 88.3 | +2.9 (2.8) |
| Game total | clean | 115 | 81 | 79.1 | 83.4 | −4.3 (5.0) |
| Game total | STALE | 39 | 36 | 84.6 | 84.2 | +0.4 (6.9) |
| Game total | W34 | 70 | 53 | 81.4 | 87.6 | −6.2 (6.1) |

Protected floors by price band and twin status:

| `*PROT` ask | Twin status | Unique | Games | Hit | Ask | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---:|
| 96¢+ | clean | 17 | 13 | 100.0 | 97.1 | +2.9 (0.9) |
| 96¢+ | flagged | 20 | 16 | 100.0 | 97.0 | +3.0 (0.8) |
| under 96¢ | clean | 242 | 31 | 83.5 | 87.4 | −4.0 (2.6) |
| under 96¢ | flagged | 230 | 34 | 82.6 | 88.0 | −5.4 (3.4) |

**Is the twin's mid a better probability for a protected floor than its own ask?** (Twin two-sided; 507 unique legs, four slates: Dec 21, 23, 25, 26.)

| Slice | Unique | Hit | `*PROT` ask | Twin mid | Hit − ask (SE) | Hit − twin mid (SE) | Paired Brier, twin − ask | t |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 507 | 84.2 | 88.3 | 85.9 | −4.1 (2.2) | −1.7 (2.1) | −0.00104 | −0.94 |
| Ask under 96¢ | 470 | 83.0 | 87.7 | 85.3 | −4.7 (2.4) | −2.3 (2.2) | −0.00133 | −1.10 |
| Ask 96¢+ | 37 | 100.0 | 97.0 | 94.2 | +3.0 (0.7) | +5.8 (1.4) | +0.00267 | +4.16 |
| Twin mid 90–94¢ | 156 | 89.7 | 93.4 | 91.1 | −3.6 (2.5) | −1.4 (2.4) | −0.00112 | −0.96 |
| Twin mid 85–89¢ | 156 | 85.3 | 89.1 | 86.7 | −3.9 (2.5) | −1.5 (2.4) | −0.00244 | −1.27 |
| Twin mid under 85¢ | 175 | 76.6 | 82.1 | 79.5 | −5.6 (4.5) | −2.9 (4.2) | +0.00001 | 0.00 |

- The twin mid sits 2.4¢ under the protected ask and is closer to the outcome under 96¢ (−2.3 against −4.7). Taking all bands together it is the closer number on each of the four slates (−2.2, −0.2, −1.9, −2.3 against −4.6, −3.0, −3.5, −4.6). The Brier gain is not significant (t −1.10). This agrees with CLA-808 (protected premium is roughly the spread) and adds nothing promotable.
- At 96¢+ the protected ask is the better number (37 of 37 hit; the twin mid of 94.2¢ is too low, t +4.16). The 96¢ floor from CLA-695 holds on this join.
- **Twin status does not explain the sub-96¢ shortfall.** Clean and flagged twins both miss by 4–5 pp. The shortfall belongs to the price band, not to the inputs.

---

## 7. Forward shadow on December 27–29 (quotes only, outcomes sealed)

`CLA-948_scripts/shadow_fwd_dec27_29.jsonl`: 5,411 legs (31,967 pre-game quote rows). Frozen at 06:46 AM PT on December 30 with the definitions in section 2. No result field was read; `outcome` is null on every row.

**Flag rates, ask 0.85–0.99, training period against the unseen days (percent of legs):**

| Sport | Period | Legs | Games | ONE | W5 | W34 | TIGHT | STALE | LOOK | MODOLD | NEWS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | Dec 3–26 | 7,535 | 117 | 1.0 | 3.2 | 13.8 | 82.0 | 25.9 | 0 | 13.3 | 1.1 |
| NBA | Dec 27 | 675 | 12 | 1.3 | 7.6 | 8.7 | 82.4 | 38.5 | 0 | 24.4 | 3.3 |
| NBA | Dec 28 | 257 | 4 | 0 | 0 | 7.8 | 92.2 | 24.9 | 0 | 28.0 | 0 |
| NBA | Dec 29 | 581 | 9 | 0 | 2.1 | 13.8 | 84.2 | 31.2 | 0 | 11.2 | 3.4 |
| NCAAB | Dec 3–26 | 9,294 | 734 | 0.4 | 18.2 | 33.7 | 47.7 | 32.9 | 7.4 | 25.9 | 0 |
| NCAAB | Dec 28 | 213 | 24 | 0 | 27.7 | 8.0 | 64.3 | 31.0 | 0 | 0 | 0 |
| NCAAB | Dec 29 | 833 | 60 | 0.1 | 10.1 | 14.8 | 75.0 | 39.4 | 0 | 7.4 | 0 |
| NHL | Dec 3–26 | 1,234 | 109 | 1.9 | 1.8 | 16.8 | 79.6 | 39.6 | 0 | 82.3 | 0 |
| NHL | Dec 27 | 83 | 7 | 0 | 0 | 22.9 | 77.1 | 48.2 | 0 | 100 | 0 |
| NHL | Dec 28 | 95 | 7 | 2.1 | 1.1 | 11.6 | 85.3 | 33.7 | 0 | 100 | 0 |
| NHL | Dec 29 | 139 | 11 | 0 | 0 | 14.4 | 85.6 | 28.8 | 0 | 5.8 | 0 |

- No logger gap on any forward day. The source was healthy.
- NCAAB books are tighter than in training (75% tight on Dec 29 against 48%). NCAAB rows end on Dec 23 in the training panel and reappear on Dec 28; there are none for Dec 27.
- The NHL model stamp changed behaviour on Dec 29 (old-stamp share 100% → 5.8%). Any rule keyed to `MODOLD` would have changed meaning overnight with no change in the legs. That is a second reason not to use it as a model input.
- The tracker carries no `*PROT` series on these days.

**Shadow actions:** PASS 5,017; REQUOTE (W5) 374; BLOCK (one-sided) 20.

**Registered tests** (fixed now; to be scored only when Blaine opens the December 27+ holdout):

| # | Cell | Legs | Expected hit at the mid | Test | Reading |
|---|---|---:|---:|---|---|
| R1 | PASS, mid 0.895–0.995 | 1,676 | 93.3% | hit − mid, game-clustered SE | Calibrated if within ±2 SE. By class: NO ceilings 738 (92.6%), YES floors 242 (91.9%), totals 290 (93.0%), spreads and moneylines 406 (95.5%) |
| R2 | R1 legs with any of STALE / LOOK / MODOLD / NEWS (791) against the rest (885) | 1,676 | — | difference in hit − mid | Family closed for good if \|z\| < 2. Reopened only at z ≤ −3 |
| R3 | Stale YES floors (204 legs, 24 games) against fresh (263 legs, 25 games), mid 85%+ | 467 | 90.1% and 89.0% | difference in hit − mid | Prior −1.9 pp (SE 1.7). Combined with December it needs z ≤ −3 to become a lead; one sealed block of this size cannot do that alone |
| R4 | REQUOTE legs | 374 (80 at mid 90%+) | — | hit − ask and hit − mid | Expected about −3 against the ask and +1.7 against the mid |
| R5 | BLOCK legs | 20 | — | hit against (ask + bid)/2 | Expected near the naive mid, far under the ask |

---

## 8. Scope notes for the brief's priority list

- **90%+ legs:** sections 3–4. The mid is calibrated in every two-sided book state and under every flag; bounds in 4.4.
- **Protected star floors:** section 6. 96¢+ holds; twin status is null; the twin mid is a slightly better number under 96¢ but not significantly.
- **Right-tail breakouts:** not reachable with status inputs. The tracker's YES legs are floors.
- **NO ceilings:** flags null (section 4.2); widened books and label changes lean positive on small samples. Not allowed on Kalshi tickets, so shadow only.
- **Tail-total boosters:** the tracker's totals are NCAAB rungs on both sides (576 wide, 1,171 mid-width, 703 stale at 90%+). All flags null. NHL and NBA game totals are not in the tracker; CLA-695 covered them on placed legs.
- **Dabble 16-leg slips:** no book state exists for a Dabble leg, and the graded Dabble extracts from CLA-055/088/112 are no longer on disk (only their READMEs). Not tested here. The only status input with content for Dabble remains the ESPN availability tier from CLA-300, which predicts voids, not misses.
- **Combo multiplier efficiency:** the table at the end of section 3. Width is a price cost of 2–3% per leg at the ask; the mid is fair.
- **Pre-bet and post-mortem auditing:** section 9.
- **Sports:** NBA, NCAAB and NHL only. The tracker has never logged NFL, NCAAF or MLB, so status for those can only be phase-checked (CLA-272). No other sport was read.

---

## 9. Implementable output

### 9.1 Rule set `cla948.source_status.v4` (shadow; replaces nothing live)

```
inputs at decision time: ask, bid, change_age_min, look_age_min, model_age_min, news, path

book_state = ONE    if bid is None or bid < 0.30
             W5     if ask - bid >= 0.05
             W34    if ask - bid >= 0.03
             TIGHT  otherwise

action     = BLOCK    if book_state == ONE          # never rank or ladder on this ask
             REQUOTE  if book_state == W5           # re-read the book within 60 s before use
             PASS     otherwise

p_leg      = (ask + bid) / 2    for every two-sided book, whatever the flags say
             None               for ONE

never:  replace p_leg with the last tight mid          (section 3: worse, t +1.98)
never:  shift p_leg for STALE, LOOK, MODOLD, NEWS, RECOV (section 4: 60 arms null)
flags:  written as telemetry only

*PROT YES floor:  binding price floor stays 96c on the protected ask (CLA-695)
                  shadow number: twin_mid = standard-series mid for the same player and rung
                  ticket budget uses min(protected mid, twin_mid) when the twin is two-sided
                  and no wider than 4c; otherwise the protected mid
```

The last line is a shadow figure for the audit trail. It is not a selection rule and was not significant (t −1.10).

### 9.2 Shadow-output schema `cla948.source_status_shadow.v1`

One JSON row per leg per decision:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla948.source_status_shadow.v1` |
| `leg` | string | `<market ticker>:<side>` |
| `sport`, `cls`, `game`, `slate` | string | class is `yes_floor`, `no_ceiling`, `total_yes/no`, `spread_yes/no`, `ml` |
| `decision_ts_pt_epoch` | int | start − 1,800 s, Pacific wall clock read as UTC (tracker convention) |
| `ask`, `bid`, `mid`, `width_c` | number or null | row in force at the decision |
| `book_state` | string | `ONE`, `W5`, `W34`, `TIGHT` |
| `change_age_min`, `look_age_min`, `model_age_min` | int or null | section 2 |
| `news`, `recovered` | bool | section 2 |
| `flags` | string[] | subset of `STALE`, `LOOK`, `MODOLD`, `NEWS` |
| `action` | string | `PASS`, `REQUOTE`, `BLOCK` |
| `p_shadow` | number or null | the mid; null for `ONE` |
| `watch_stale_floor`, `watch_fresh_floor` | bool | cells for registered test R3 |
| `registered` | date | freeze date |
| `outcome` | null | filled only by a grader after the holdout is opened |

### 9.3 Pre-bet audit and post-mortem use

- **Pre-bet:** the audit should return a two-sided result per leg (`PASS` / `REQUOTE` / `BLOCK`) from `book_state` alone. CLA-461 and CLA-373 showed that the current audit returns BLOCK on every leg, so it carries no signal. Status flags go in the receipt as telemetry and must not change the verdict.
- **Post-mortem:** for each missed leg, record `book_state` and the flags at placement. A miss on a `PASS` leg in a tight book is variance at the mid; do not attribute it to source status. A miss on a `BLOCK` or un-requoted `W5` leg is a process failure and is counted separately.
- **Monitor (no Grok use):** after each tracker run, append shadow rows for legs inside 30 minutes of the start; nightly, compare flag rates with the training table in section 7 and alert when `LOOK` exceeds 0 or a sport's `ONE` share exceeds 3%. Those are the two readings that indicate a real source fault.

### 9.4 Promotion criteria

A status flag becomes a probability input only if all of these hold on slates not used to define it:
1. Walk-forward ΔBrier against the mid with date-clustered t ≤ −3.0.
2. At least 20 unseen slates and 1,500 flagged legs at mid 90%+ (300 for a single class).
3. Same sign on at least two thirds of slates and in each of three chronological folds.
4. Survives Holm over every status arm counted so far (this pass adds 60 fits; CLA-695 counted 22).
5. The flag's meaning is stable: its firing rate on the test slates is within a factor of 2 of training. `MODOLD` fails this on NHL already.
6. Blaine has seen it and said yes.

A filter (block or re-quote) needs: kept legs within ±1.5 pp of the mid, and blocked legs at least 3 pp under the anchor in use, on unseen slates. `ONE` meets this against the ask; `W5` meets it against the ask only.

### 9.5 Multiple-testing ledger

`CLA-948_scripts/multiple_testing_ledger.jsonl`. This pass: 60 walk-forward fits (44 fitted) and 103 descriptive cells, 163 in all. Largest helpful |t| among the fits: 1.41. Nothing is carried forward as a finding.

---

## 10. Limits

- One season month, three sports, one venue. NBA props and NCAAB lines carry almost all of it.
- The decision time is start − 30 minutes. Most tickets are placed earlier. Section 6 is a diagnostic for that reason.
- The tracker writes on change, so `change_age_min` cannot tell "watched and unchanged" from "unwatched" without the run log; `look_age_min` covers the sport, not the leg.
- `LOOK` exists on one outage window, so it has no walk-forward fit.
- Voids are excluded from every hit rate. CLA-300 covers void prediction.
- The clustered SE treats games as independent; same-slate dependence would widen the intervals slightly, which strengthens a null.
- The Python port is unexecuted.

## 11. Files

`research/claude_architect/reports/CLA-948_scripts/`:

| File | Rows | What |
|---|---:|---|
| `s1_path.jsonl` | 32,100 | Settled tracker legs with path features at start − 30 |
| `r1_anchor_cells.json` | — | Anchors by book state, class and fold |
| `r2_flag_wf.json` | — | 60 walk-forward flag arms |
| `r3_fwd_rates.json` | — | Flag rates, training against Dec 27–29 |
| `r4_placed_twin.json`, `r5_prot_twin_anchor.json` | — | Placed legs by twin status; twin mid against protected ask |
| `r6_stale_floor.json` | — | Stale floor by age, fold, date |
| `pl_twin.jsonl` | 5,865 | Placed pre-game ticket-legs joined to tracker status |
| `fwd_rows.jsonl`, `fwd_legs.jsonl` | 31,967 / 5,411 | Dec 27–29 pre-game quotes and decision rows, no outcomes |
| `shadow_fwd_dec27_29.jsonl` | 5,411 | Frozen shadow rows for the registered tests |
| `multiple_testing_ledger.jsonl` | — | Test counts |
| `cla948_source_status_shadow.py` | — | Unexecuted port of the rule set and the walk-forward evaluator |
| `README.md` | — | Exact programs |
