# CLA-174 — Walk-forward validation: "By series, Dec 26 (tight liquidity)"

**Author:** Claude Architect, Worker 6. **Written:** 2026-12-27, about 1:00–1:30 AM PT.
**Reference input:** `research/discovery/all_sport_booster_universe.md` (GB-145), section 2, table "By series, Dec 26 (tight liquidity)".
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research only: no bets, no RFQs, no production edits, no database opened.

---

## 1. Verdict

The GB-145 table counts, for each Kalshi series, the market sides that were "tight" at 5:00 PM PT on Dec 26: ask 80–98¢, at least 5 contracts shown, bid-ask width 5¢ or less. It presents those sides as the booster-leg supply. I tested the four things that table implies, in date order, on 32,368 graded Kalshi legs with a recorded bid and ask (22 slate dates, Dec 3–26) and on 6,178 settled placed contracts (Oct 21–Dec 25).

| # | Rule implied by the table | Verdict | Key evidence |
|---|---|---|---|
| 1 | Only tight quotes are usable booster legs | **Promote as a gate (it confirms the 4¢ cap already in production). It is not an accuracy boost.** | NBA and NHL legs asked 80–98¢: width 5¢ or less hit 87.9% against an 88.5¢ ask (11,347 legs); width over 5¢ hit 72.7% against a 90.7¢ ask (373 legs). The loss sits at 8¢ and wider: 63.7% against 90.9¢ (237 legs). Same direction in all three time blocks and on 10 of 13 dates. |
| 2 | "Series" is a useful unit for reliability: trust some series more than others at the same price | **Reject** | A per-series, per-side correction fitted on earlier dates made the Brier score worse than the plain mid in 7 of 8 series (pooled +0.00017, SE 0.00008). First-half and second-half series gaps correlate at −0.21 across 13 cells. Same null on the placed-contract set. |
| 3 | The 80–98¢ band, with 98¢ as the top | **Keep the 98¢ cap. Flag 95–98¢ as overpriced by the ask.** | 99¢ legs with width 5¢ or less hit 98.1% (1,084 legs): about 1.9% miss risk for about 1.0% of payout. Tight NBA and NHL legs asked 95–98¢ hit 94.6% against a 96.3¢ ask (−1.6 pp, SE 0.6). |
| 4 | The Dec 26 counts describe pre-game supply | **Reject as stated; fix the table** | At 5:00 PM PT, 11 of the 19 open core-sport games were in play, 4 were starting, and 4 were pre-game. The counts mix live and pre-game prices. |

Three practical points follow.

1. **Price every leg at the mid, not the ask, and never at a series average.** Inside tight quotes the ask runs 0.6–0.8 pp above the hit rate and the mid is within 0.3 pp. No series beat that by a margin that held up.
2. **One wide leg is expensive.** In a ten-leg stack of 90%+ legs, replacing one tight leg with one wide leg (asked 95¢, true hit rate 74%) drops the chance all ten hit from 46.3% to 37.1%. On a $5 ticket that is about $1.01 of expected return.
3. **The series most relevant to the standing rules cannot be validated yet.** Protected (`*PROT`) series and the tail-total and spread series have no bid history on disk and few placed legs: 4 or 5 dates for each protected series, and 38 to 126 contracts per cell for totals and spreads. Section 5 gives an interim probability for protected legs (the standard twin's mid) and section 6 says what to log.

Dec 26 itself, scored as the last fold: 829 tight legs across 19 games hit 88.8% against an 88.8¢ ask. Of the 45 named examples in the table that could be graded, 43 hit (95.6%) against a mean ask of 96.1¢. Both misses were NHL "NO Over 9.5" legs.

---

## 2. What was tested

### 2.1 The topic turned into rules

The table itself makes no forecast. Its definition and layout carry four testable claims:

- **R1, tight filter.** A side with width 5¢ or less (and 5 or more contracts shown) is a sound booster leg; wider sides are not.
- **R2, series as the reliability unit.** Listing supply by series invites picking series by how they have performed. Tested as a per-series, per-side calibration correction fitted on earlier dates.
- **R3, the 80–98¢ band.** Tested at the floors the table reports (80%+, 85%+, 90%+, and 95%+ from the by-sport table) and above the 98¢ cap.
- **R4, Dec 26 as a booster slate.** Tested by grading the Dec 26 legs and the named examples.

### 2.2 Definitions

- **Width:** ask minus bid on the leg's own side, in cents.
- **Tight:** ask 80–98¢ and width 5¢ or less (the table's rule). Displayed size is not recorded in any history on disk, so the "5 contracts" part of the rule is **untested**.
- **Wide:** ask 80–98¢ and width over 5¢.
- **Mid:** (ask + bid) / 2.
- **Gap:** realized hit rate minus the price. Negative means the legs hit less often than the price implied. Given in percentage points (pp).
- **SE:** standard error clustered by slate date. Legs on one slate share games and news, so leg-level errors would be too small.
- **Brier score:** mean squared error of the probability; lower is better. Differences are paired and date-clustered.

### 2.3 Data

| Source | What it gives | Size | Limits |
|---|---|---|---|
| Forward tracker (`research/forward_tracker/log.jsonl` + `results.jsonl`, via `CLA-097_scripts/ft_micro.jsonl`) | Last quote before the start for each leg: bid, ask, Kalshi settlement | 31,103 graded legs, 21 dates (Dec 3–25), 8 series | Only NBA props (points, rebounds, assists, threes), NHL points, NCAAB game, spread and total. No size. No `*PROT`, no NFL, no NCAAF, no totals or spreads outside NCAAB. |
| Round 549 Dec 26 slice (`research/model_continuous/round_549/legs_dec26.csv`) | Same tracker legs for Dec 26, graded from final ESPN box scores | 1,265 legs, 19 games (8 NBA, 11 NHL) | One date. Graded from box scores, not Kalshi settlement. 16 legs of players who did not play are excluded there. |
| Settled placed contracts (`CLA-057_scripts/dataset_a_dedup.jsonl`) | Series, side, ask, outcome for contracts the system placed | 6,178 core-sport contracts asked 80–98¢, Oct 21–Dec 25 | No bid, so no width. Chosen by the engine, so not a neutral sample. |
| Placed legs with a recorded width (`research/loss_autopsy/legs_all.jsonl`) | Width at placement for some placed legs | 1,205 unique legs asked 80–98¢, 7 dates (Dec 3–23) | Width recorded on 2,132 of 8,440 rows and on none after Dec 23. |
| Final scores (`data/raw/grading/espn_*.json`, `data/raw/cfb/summary/`) | Dec 26 finals, period scores, start times | 8 NBA, 11 NHL, 1 NFL, 2 bowl games | Used to grade the table's named examples. |
| NHL exact finals (`CLA-084_scripts/g_hist.jsonl`, `g_2026.jsonl`) | Total goals per game | 4,535 games, 2023-24 to Dec 22, 2026 | Base rates only; no prices. |

NCAAB appears in the tracker and is reported as evidence. It stays excluded from Kalshi parlays. MLB has no priced legs in this window.

### 2.4 Walk-forward design

For each test date, every fitted quantity uses only legs from strictly earlier slate dates. Tracker grades arrive the next morning, so earlier dates were known in time. A date becomes a test date once three earlier dates exist. That gives 19 test dates and 17,010 tight test legs. Dec 26 is the last fold and is also shown alone.

Predictions compared on each test leg:

1. the ask;
2. the mid;
3. the ask plus one pooled correction (mean of outcome minus ask on all earlier tight legs);
4. the ask plus a **series-and-side correction**: mean of outcome minus ask in that series and side on earlier dates, shrunk by n / (n + 200);
5. the same correction applied to the mid;
6. as 4 and 5 with finer cells (series, side and ask band 80–85, 85–90, 90–95, 95–98).

Python and DuckDB were refused in this runner, so every number comes from single-line `jq` programs (section 9). The prototype in section 6 was written but **not executed**.

---

## 3. Results on tracked legs (bid and ask known)

### 3.1 Tight against wide, by series

Legs asked 80–98¢, 22 dates (Dec 3–26). Gap is hit rate minus price; SE in brackets.

| Series | Tight legs | Dates | Hit | Ask | Gap to ask | Gap to mid | Wide legs | Hit | Ask | Gap to ask | Gap to mid |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 2,557 | 18 | 88.2% | 88.4¢ | −0.2 (0.7) | +0.7 (0.7) | 77 | 75.3% | 91.0¢ | −15.6 (4.3) | −3.7 (4.6) |
| KXNBAAST | 1,973 | 18 | 87.9% | 89.3¢ | −1.4 (0.7) | −0.5 (0.7) | 82 | 72.0% | 89.7¢ | −17.8 (6.1) | −4.6 (4.1) |
| KXNBAPTS | 2,446 | 18 | 86.9% | 88.0¢ | −1.1 (0.7) | −0.3 (0.7) | 72 | 72.2% | 89.7¢ | −17.5 (4.8) | +0.9 (3.2) |
| KXNBAREB | 2,770 | 18 | 87.8% | 88.7¢ | −0.9 (0.6) | 0.0 (0.6) | 108 | 75.0% | 90.9¢ | −15.9 (4.9) | −1.4 (3.5) |
| KXNHLPTS | 1,601 | 15 | 89.2% | 88.3¢ | +0.9 (0.9) | +1.8 (0.9) | 34 | 61.8% | 93.6¢ | −31.8 (4.1) | −3.2 (3.2) |
| KXNCAAMBGAME | 193 | 19 | 89.6% | 90.6¢ | −0.9 (2.3) | −0.4 (2.3) | 0 | | | | |
| KXNCAAMBSPREAD | 3,714 | 19 | 91.1% | 92.0¢ | −0.9 (0.5) | +0.1 (0.5) | 277 | 88.4% | 93.2¢ | −4.7 (2.2) | +2.1 (3.5) |
| KXNCAAMBTOTAL | 4,677 | 19 | 88.6% | 89.8¢ | −1.2 (0.6) | +0.2 (0.6) | 543 | 88.2% | 91.1¢ | −2.9 (1.3) | +3.1 (1.5) |
| **NBA + NHL** | **11,347** | 19 | **87.9%** | 88.5¢ | **−0.6 (0.4)** | +0.3 (0.4) | **373** | **72.7%** | 90.7¢ | **−18.0 (3.4)** | −2.3 (1.7) |
| All eight | 19,931 | 22 | 88.7% | 89.5¢ | −0.8 (0.3) | +0.2 (0.3) | 1,193 | 83.4% | 91.4¢ | −8.0 (2.2) | +1.2 (1.2) |

Reading:

- Tight legs hit close to the mid in every series. The ask overstates by about half the width, as CLA-097 and CLA-125 found.
- Wide NBA and NHL legs hit 15 to 32 points under the ask in all five series. The wide-quote penalty is not a one-series effect.
- Wide legs are only 3.2% of in-band NBA and NHL legs (373 of 11,720), so the filter removes little supply.
- Brier score on wide NBA and NHL legs: 0.2324 for the ask, 0.1536 for the mid. On tight legs both score 0.1038.

### 3.2 Where the width cliff is

Legs asked 80–98¢, by exact width.

| Width | NBA + NHL legs | Hit | Ask | Gap to ask | Gap to mid | NCAAB legs | Gap to ask | Gap to mid |
|---|---|---|---|---|---|---|---|---|
| 1¢ | 5,832 | 87.4% | 88.0¢ | −0.5 (0.6) | 0.0 | 2,227 | −0.4 (0.8) | +0.1 |
| 2¢ | 3,438 | 88.8% | 89.0¢ | −0.2 (0.6) | +0.8 | 3,080 | −1.4 (0.6) | −0.4 |
| 3¢ | 1,396 | 88.0% | 89.1¢ | −1.1 (0.9) | +0.4 | 1,893 | −1.3 (0.9) | +0.2 |
| 4¢ | 487 | 87.5% | 89.6¢ | −2.2 (1.5) | −0.2 | 902 | −0.7 (1.1) | +1.3 |
| 5¢ | 194 | 87.1% | 89.5¢ | −2.4 (1.9) | +0.1 | 482 | −1.7 (1.5) | +0.8 |
| 6–7¢ | 136 | 88.2% | 90.3¢ | −2.0 (3.7) | +1.2 | 429 | −2.4 (1.2) | +0.8 |
| 8¢ or more | 237 | **63.7%** | 90.9¢ | **−27.2 (4.0)** | −4.2 (1.9) | 391 | −4.7 (2.0) | +4.9 (3.0) |

- Through 7¢ the gap to the ask grows by about half the width and the mid stays unbiased. The break is at 8¢ and wider in NBA and NHL, where even the mid is 4 points too high.
- The 5¢ and 6–7¢ rows are small (330 NBA and NHL legs together). They do not separate the table's 5¢ rule from the gate's 4¢ rule.
- At the 90%+ floor (NBA and NHL): width 4¢ or less hit 92.6% against 93.2¢ (4,950 legs, gap −0.5, SE 0.4); exactly 5¢ hit 90.2% against 93.9¢ (102 legs, gap −3.8, SE 2.6); 6–7¢ hit 90.8% against 94.6¢ (76 legs); 8¢ or more hit 65.2% against 95.5¢ (141 legs, gap −30.2, SE 5.2).

### 3.3 The floors the table reports

NBA and NHL legs with width 5¢ or less.

| Ask floor | Legs | Hit | Ask | Gap to ask | Mid | Gap to mid |
|---|---|---|---|---|---|---|
| 80–98¢ | 11,347 | 87.9% | 88.5¢ | −0.6 (0.4) | 87.7¢ | +0.3 (0.4) |
| 85–98¢ | 8,497 | 90.1% | 90.7¢ | −0.6 (0.3) | 89.8¢ | +0.3 (0.3) |
| 90–98¢ | 5,052 | 92.6% | 93.2¢ | −0.6 (0.4) | 92.3¢ | +0.3 (0.4) |
| 95–98¢ | 1,486 | 94.6% | 96.3¢ | **−1.6 (0.6)** | 95.2¢ | −0.6 (0.6) |
| 90–98¢, YES side (floors) | 1,190 | 91.4% | 92.4¢ | −1.0 (0.6) | 91.6¢ | −0.1 (0.6) |
| 90–98¢, NO side (ceilings) | 3,862 | 92.9% | 93.4¢ | −0.5 (0.5) | 92.5¢ | +0.5 (0.5) |
| 90–98¢, wide (over 5¢) | 217 | 74.2% | 95.2¢ | −21.0 (4.4) | 76.4¢ | −2.2 (2.0) |

- A "90%+" tight leg is a 92.6% leg, and a "95%+" tight leg is a 94.6% leg. The 95%+ column of the GB-145 by-sport table overstates by the most.
- YES floors and NO ceilings are both calibrated to the mid. Neither side is the safer one at equal price.

**Above the cap.** Legs asked 99¢ (all eight series): width 1¢ hit 99.4% (167 legs); width 2–5¢ hit 97.8% (917 legs, mean bid 95.9¢); width 6¢ or more hit 90.2% (368 legs). Tight 99¢ legs together hit 98.1% (1,063 of 1,084). A 99¢ leg adds about 1.0% to the payout and loses about 1.9% of the time, so the 98¢ cap is right. GB-145 separately found that 99–100¢ legs can drive away the best maker.

### 3.4 Stability over time

NBA and NHL legs asked 80–98¢.

| Block | Tight legs | Gap to ask | Wide legs | Hit | Ask | Gap to ask |
|---|---|---|---|---|---|---|
| Dec 3–10 | 3,758 | −0.5 | 119 | 66.4% | 90.7¢ | −24.3 |
| Dec 11–18 | 4,052 | −0.4 | 94 | 70.2% | 90.3¢ | −20.1 |
| Dec 19–26 | 3,537 | −1.0 | 160 | 78.8% | 90.9¢ | −12.1 |

On the 13 dates with at least 5 wide legs, wide legs had the worse gap on 10 (exceptions: Dec 8, 18 and 21). The penalty shrank in the last block, when fewer of the wide legs were 8¢ or wider (78 of 160, against 92 of 119 in the first block).

### 3.5 Walk-forward: does a series correction help?

17,010 tight test legs, 19 test dates. Lower Brier is better. Paired differences are date-clustered.

| Test set | Legs | Hit | Ask | Mid | Brier: ask | Brier: mid | Brier: series correction on ask | Brier: series correction on mid | Correction on mid minus mid |
|---|---|---|---|---|---|---|---|---|---|
| All | 17,010 | 88.74% | 89.45¢ | 88.48¢ | 0.09728 | 0.09721 | 0.09738 | 0.09738 | +0.00017 (0.00008) |
| NBA + NHL | 10,292 | 88.00% | 88.53¢ | 87.66¢ | 0.10312 | 0.10309 | 0.10319 | 0.10319 | +0.00010 (0.00004) |
| NCAAB | 6,718 | 89.86% | 90.86¢ | 89.73¢ | 0.08832 | 0.08820 | 0.08848 | 0.08848 | +0.00029 (0.00020) |
| NBA + NHL, ask 90¢+ | 4,597 | 92.65% | 93.19¢ | 92.27¢ | 0.06798 | 0.06795 | 0.06808 | 0.06805 | +0.00011 (0.00006) |
| Dec 26 only | 829 | 88.78% | 88.80¢ | 87.89¢ | 0.09697 | 0.09719 | 0.09697 | 0.09711 | −0.00008 (one date) |

- The series correction is **worse than the plain mid** on every multi-date test set. The pooled difference is two standard errors on the wrong side.
- The finer cells (series, side and ask band) also lost to the mid: Brier 0.09734, difference +0.00013 (0.00007).
- The one pooled correction (0.09725) and the mid (0.09721) are both a hair better than the ask (0.09728). The mid-minus-ask difference is −0.00007 (0.00006): a calibration gain, not a ranking gain.
- Log loss tells the same story: ask 0.33822, mid 0.33774, series correction on mid 0.33879.

By series, series correction on the mid minus the mid:

| Series | Test legs | Difference in Brier | Reading |
|---|---|---|---|
| KXNBA3PT | 2,378 | +0.00009 (0.00007) | worse |
| KXNBAAST | 1,841 | +0.00011 (0.00015) | worse |
| KXNBAPTS | 2,284 | +0.00018 (0.00013) | worse |
| KXNBAREB | 2,595 | +0.00019 (0.00010) | worse |
| KXNHLPTS | 1,194 | −0.00025 (0.00023) | better, about one SE |
| KXNCAAMBGAME | 164 | +0.00056 (0.00044) | worse |
| KXNCAAMBSPREAD | 2,970 | +0.00008 (0.00015) | worse |
| KXNCAAMBTOTAL | 3,584 | +0.00045 (0.00042) | worse |

### 3.6 Do series gaps persist?

Gap of tight legs to the mid, by series and side, in percentage points. Halves are Dec 3–14 and Dec 15–25; cells need 100 legs per half.

| Series and side | Dec 3–14 | Dec 15–25 | Dec 26 (legs) | All 22 dates, gap to mid (SE) |
|---|---|---|---|---|
| KXNBA3PT NO | −1.0 | +0.8 | +5.0 (125) | +0.3 (0.9) |
| KXNBA3PT YES | +1.4 | +2.3 | −1.6 (45) | +1.7 (0.8) |
| KXNBAAST NO | −2.4 | +0.4 | +0.2 (85) | −0.8 (0.8) |
| KXNBAAST YES | −0.7 | +0.9 | +0.5 (46) | +0.2 (1.0) |
| KXNBAPTS NO | −0.2 | −0.1 | −2.2 (108) | −0.3 (0.7) |
| KXNBAPTS YES | +2.2 | −2.0 | −1.3 (52) | −0.3 (1.5) |
| KXNBAREB NO | −1.6 | +1.1 | +0.8 (111) | −0.1 (0.6) |
| KXNBAREB YES | −0.1 | +0.4 | −1.5 (78) | +0.1 (0.8) |
| KXNHLPTS NO | +1.1 | +3.9 | +2.7 (179) | +1.8 (0.9) |
| KXNCAAMBSPREAD NO | 0.0 | −0.4 | | −0.2 (0.5) |
| KXNCAAMBSPREAD YES | +4.5 | −0.8 | | +1.8 (2.1) |
| KXNCAAMBTOTAL NO | +1.9 | −0.2 | | +1.1 (1.4) |
| KXNCAAMBTOTAL YES | −1.1 | −0.1 | | −0.8 (1.2) |

- Correlation of first-half and second-half gaps across the 13 cells: **−0.21**; same sign in 5 of 13.
- Correlation of the gap through Dec 25 with the Dec 26 gap across 9 cells: **+0.04**; same sign in 4 of 9.
- Sorting test legs by their cell's trailing gap (cells with 200 or more training legs) predicts nothing. Cells trailing 1 pp or more below the mid (average −1.8) then ran −0.2 (SE 0.7, 3,017 legs). Cells trailing 1 pp or more above (average +2.3) then ran −0.3 (SE 0.7, 3,567 legs). Flat cells ran +0.3 (SE 0.3, 8,935 legs).
- The largest full-period gaps are KXNHLPTS NO (+1.8, z 1.9) and KXNBA3PT YES (+1.7, z 2.2). With 15 cells examined, a largest z near 2.2 is what chance alone produces. KXNBA3PT YES then ran −1.6 on Dec 26.

**KXNHLPTS NO** is the one cell with the same sign in both halves, on Dec 26, and in the placed-contract set (+2.2 against the ask, section 4.1). It goes on shadow watch only. Those samples share games, the walk-forward gain is about one standard error, and it fails the promotion rule in section 6.5.

### 3.7 Dec 26 as a holdout

Last quote before the start, graded from final box scores. Tight means ask 80–98¢ and width 5¢ or less.

| Series | Tight legs | Games | Hit | Ask | Mid | Tight legs at 90¢+ | Hit | Ask |
|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 170 | 8 | 91.2% | 88.9¢ | 87.9¢ | 85 | 97.6% | 93.5¢ |
| KXNBAAST | 131 | 8 | 87.8% | 88.4¢ | 87.5¢ | 51 | 96.1% | 93.9¢ |
| KXNBAPTS | 160 | 8 | 85.6% | 88.4¢ | 87.5¢ | 73 | 90.4% | 93.0¢ |
| KXNBAREB | 189 | 8 | 87.8% | 88.9¢ | 88.0¢ | 95 | 90.5% | 93.1¢ |
| KXNHLPTS | 179 | 11 | 91.1% | 89.2¢ | 88.4¢ | 98 | 96.9% | 93.0¢ |
| **All five** | **829** | 19 | **88.8%** | 88.8¢ | 87.9¢ | **402** | **94.3%** | 93.2¢ |

- 90¢+ YES sides: 87 legs, 90.8% against 92.5¢. 90¢+ NO sides: 315 legs, 95.2% against 93.4¢.
- Wide legs in the band: 10 legs in 3 games, 8 hit (80.0%) against a 93.9¢ ask.
- This is one date with 8 NBA and 11 NHL games. The per-series rows are not evidence of series differences: KXNBA3PT at 97.6% and KXNBAPTS at 90.4% are inside what 8 games produce.
- The results were on disk before this test was designed. The rules were fixed by the table's own definition, and I scored the date once.

Supply check: the tracker shows 16 to 24 tight sides per game for each NBA prop series on Dec 26 (189 KXNBAREB sides over 8 games). The GB-145 table shows 102 KXNBAREB sides over the 5 NBA games still open at 5:00 PM, about 20 per game. The two counts agree roughly, although the tracker logs only modelled rungs.

---

## 4. Series the tracker does not cover

### 4.1 Settled placed contracts, by series

Contracts the system placed, ask 80–98¢, Oct 21–Dec 25. No bid is on file, so tight and wide legs are mixed, and the engine chose these legs. Gap is to the ask. Cells with 25 or more contracts.

**Protected floors (`*PROT` YES)**

| Series | Contracts | Dates | Hit | Ask | Gap (SE) | At 90¢+: n, hit, ask |
|---|---|---|---|---|---|---|
| KXNBAPTSPROT | 96 | 4 | 75.0% | 88.1¢ | −13.1 (1.8) | 36, 77.8%, 92.6¢ |
| KXNBAASTPROT | 87 | 5 | 85.1% | 89.2¢ | −4.1 (2.0) | 44, 84.1%, 93.1¢ |
| KXNBAREBPROT | 187 | 5 | 87.7% | 90.0¢ | −2.3 (2.0) | 113, 90.3%, 93.4¢ |
| KXNBA3PTPROT | 100 | 5 | 90.0% | 87.8¢ | +2.2 (1.4) | 40, 92.5%, 92.7¢ |
| All four | 470 | 5 | 85.1% | 89.0¢ | −3.9 | |

**Standard YES props (the unprotected twins)**

| Series | Contracts | Dates | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| KXNBAREB YES | 562 | 31 | 91.1% | 89.8¢ | +1.3 (1.1) |
| KXNBAAST YES | 230 | 28 | 89.6% | 89.7¢ | −0.1 (1.9) |
| KXNBA3PT YES | 264 | 25 | 88.3% | 87.9¢ | +0.3 (2.5) |
| KXNBAPTS YES | 202 | 24 | 85.6% | 88.2¢ | −2.5 (1.9) |
| KXNFLRECYDS YES | 48 | 9 | 79.2% | 85.2¢ | −6.0 (5.1) |

**NO ceilings**

| Series | Contracts | Dates | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| KXNBA3PT NO | 471 | 19 | 91.5% | 90.7¢ | +0.8 (0.9) |
| KXNBAPTS NO | 477 | 20 | 89.3% | 89.4¢ | −0.1 (1.2) |
| KXNBAREB NO | 407 | 19 | 91.2% | 89.7¢ | +1.5 (1.3) |
| KXNBAAST NO | 327 | 19 | 88.7% | 90.9¢ | −2.2 (1.6) |
| KXNBASTL NO | 56 | 4 | 92.9% | 90.5¢ | +2.4 (1.5) |
| KXNHLPTS NO | 634 | 13 | 89.6% | 87.4¢ | +2.2 (1.4) |
| KXNHLGOAL NO | 188 | 7 | 92.6% | 90.6¢ | +2.0 (1.0) |
| KXNHLAST NO | 68 | 5 | 85.3% | 91.7¢ | −6.4 (5.3) |
| KXNFLRECYDS NO | 168 | 7 | 91.7% | 90.1¢ | +1.6 (2.0) |
| KXNFLTD NO | 110 | 5 | 82.7% | 86.6¢ | −3.9 (1.3) |
| KXNFLRSHYDS NO | 55 | 7 | 80.0% | 89.2¢ | −9.2 (5.6) |

**Totals, team totals and spreads**

| Series and side | Contracts | Dates | Hit | Ask | Gap (SE) |
|---|---|---|---|---|---|
| KXNBATOTAL NO | 73 | 11 | 90.4% | 85.7¢ | +4.7 (3.3) |
| KXNBATOTAL YES | 81 | 14 | 86.4% | 86.4¢ | +0.1 (5.6) |
| KXNBATEAMTOTAL NO | 38 | 6 | 89.5% | 86.8¢ | +2.6 (6.1) |
| KXNBATEAMTOTAL YES | 102 | 9 | 89.2% | 87.6¢ | +1.7 (2.9) |
| KXNBASPREAD NO | 126 | 12 | 83.3% | 85.2¢ | −1.9 (3.5) |
| KXNHLTOTAL NO | 51 | 12 | 82.4% | 86.5¢ | −4.1 (6.1) |
| KXNHLTOTAL YES | 44 | 8 | 93.2% | 86.9¢ | +6.3 (5.3) |
| KXNHLSPREAD NO | 39 | 13 | 76.9% | 86.4¢ | −9.5 (11.5) |

Reading:

- No cell with 10 or more dates has a gap beyond two standard errors. The tail-total and spread cells hold 38 to 126 contracts each, with standard errors of 3 to 12 points. They neither support nor refute any of these series as boosters.
- The protected series have 4 or 5 dates each. KXNBAPTSPROT at −13.1 pp is the largest gap in the table, but a clustered error from 4 dates is not reliable. CLA-116 compared protected YES legs (−5.0 pp against the ask) with standard YES props on the same dates (−4.0 pp), so much of this looks like a bad stretch for NBA floors, not an effect of protection. I did not re-run that comparison here.
- KXNFLTD NO (−3.9, SE 1.3, 5 dates) is the nearest thing to a warning among NO ceilings. It fails the 10-date requirement.

**Walk-forward on this set.** Same design as section 3.5, test dates from Nov 11 (5,666 contracts, 30 dates; hit 88.3%, ask 89.0¢).

| Prediction | Brier | Difference from ask (SE) |
|---|---|---|
| Ask | 0.10062 | |
| Ask plus series-and-side correction, shrink 200 | 0.10065 | +0.00003 (0.00009) |
| Ask plus series-and-side correction, shrink 50 | 0.10085 | +0.00023 (0.00018) |
| Ask plus sport-and-leg-type correction | 0.10067 | +0.00006 (0.00008) |
| Ask plus one pooled correction | 0.10066 | +0.00004 (0.00003) |

Without NCAAB (5,164 contracts): +0.00002 (0.00008). At 90¢ and above (2,716 contracts, hit 92.1%, ask 92.8¢): −0.00002 (0.00008). The series correction does nothing on placed contracts either, and the less it is shrunk the worse it gets.

### 4.2 Placed legs with a recorded width

Unique placed legs asked 80–98¢ whose width was recorded at placement (Dec 3–23, 7 dates).

| Group | Legs | Dates | Hit | Ask | Gap to ask (SE) |
|---|---|---|---|---|---|
| Width 5¢ or less | 1,163 | 7 | 87.1% | 88.3¢ | −1.2 (0.7) |
| Width over 5¢ | 42 | 2 | 78.6% | 90.3¢ | −11.7 (4.6) |
| Width 2¢ or less | 902 | 7 | 87.9% | 87.9¢ | 0.0 (0.4) |
| Width 3–4¢ | 199 | 7 | 84.4% | 89.4¢ | −5.0 (2.8) |
| Width 5¢ | 62 | 4 | 83.9% | 90.2¢ | −6.4 (1.2) |
| Width 6–7¢ | 36 | 2 | 75.0% | 90.1¢ | −15.1 (8.8) |
| NBA `*PROT` YES, width 5¢ or less | 100 | 2 | 86.0% | 90.3¢ | −4.3 (2.1) |
| NBA `*PROT` YES, width over 5¢ | 32 | 2 | 78.1% | 90.0¢ | −11.9 (6.3) |
| NBA standard YES props, width 5¢ or less | 251 | 4 | 88.8% | 88.8¢ | 0.0 (1.5) |
| NBA NO props, width 5¢ or less | 265 | 5 | 87.9% | 89.8¢ | −1.9 (1.4) |
| NHL NO props, width 5¢ or less | 185 | 4 | 88.7% | 85.7¢ | +3.0 (1.6) |

- The tight-against-wide split repeats on placed legs: −1.2 against −11.7.
- Placed legs at 3–5¢ did worse (261 legs, 84.3% against 89.6¢) than tracked legs at 3–5¢ (2,077 NBA and NHL legs, 87.8% against 89.3¢). Placed legs are the ones the engine preferred. The shortfall is the same for the 94 protected legs among them (85.1% against 90.1¢) and the 167 others (83.8% against 89.4¢), so it is not specific to protection. This is the main reason to **keep the gate at 4¢** and not move to the table's 5¢.
- Protected books are wide: of 134 placed protected legs with a recorded width (all on Dec 21 and Dec 23), 32 (24%) were over 5¢ and 74 were over 4¢. CLA-125 counted 72 over 4¢ with a different de-duplication order.

### 4.3 The table's named examples, graded

The "By series" table names 47 core-sport examples. Two cannot be graded: "NO 1H Over 110.5" names no game, and "Ausar 3+ stocks-type ceilings" names no contract.

| Group | Graded | Hit | Mean ask | Misses |
|---|---|---|---|---|
| NHL (8 table rows) | 16 | 14 | 95.3¢ | NO Over 9.5 PIT@CAR (94¢; final 2–8, ten goals) and CBJ@WSH (92¢; final 4–6, ten goals) |
| NBA (10 table rows) | 17 | 17 | 96.9¢ | none |
| NFL, WAS@MIN (8 table rows) | 10 | 10 | 95.8¢ | none |
| NCAAF (2 table rows) | 2 | 2 | 97.5¢ | none |
| **Total** | **45** | **43 (95.6%)** | **96.1¢** | expected hits at the ask: 43.3 |

- KXNHLTOTAL alone: 7 named, 5 hit (71%), mean ask 92.9¢.
- Close calls that hit: NO Marshall by 20.5+ (won by 17), YES WAS@MIN Over 22.5 (27 points), YES MIN over 7.5 (10 points).
- The examples performed as priced, no better. Showing the best-looking ask in each series does not make those legs safer.

From the same document's RFQ section (not this table): the four-leg protected base ticket would have won (Powell 21 points, Coward 15 points, Flagg 7 rebounds, Hockenson 6 receptions). Two of the three same-game protected additions missed: Ausar Thompson 4+ rebounds (3) and Daniss Jenkins 1+ three (0).

### 4.4 Game state at the snapshot

Start times from the ESPN files, against the 5:00–5:03 PM PT pull.

| State at 5:00 PM PT | Games |
|---|---|
| In play | NHL: TB@FLA (3:00 PM), NYI@BOS, NJ@BUF, TOR@MTL, PIT@CAR, DET@NSH, WPG@MIN (4:00 PM). NBA: NOP@BKN (3:00 PM), TOR@ORL (4:00 PM). NCAAF: Marshall–Central Michigan (2:30 PM), MINN@UCF (4:30 PM). **11 games** |
| Starting at 5:00 PM | NHL CBJ@WSH; NBA DET@CHI, PHX@DAL; NFL WAS@MIN. **4 games** |
| Pre-game | NBA MEM@LAC (7:30 PM); NHL VAN@CGY, UTA@LA, VGK@SJ (7:00 PM). **4 games** |

IND@UTA (2:00 PM start) was finished or in its last minutes and is not counted.

- Many Dec 26 rows are therefore live prices. NYI@BOS "NO Over 9.5" at 85¢ is consistent with the three goals scored in that game's first period; a pre-game price would sit near the 92–93% base rate (section 4.5). TOR@ORL "NO Over 235.5" at 98¢ came from a game in progress that finished with 178 points.
- The NHL row of the by-sport table (429 sides at 80%+) comes from a slate on which seven of eleven games were in progress. The table has no column that separates live sides from pre-game sides, so I could not count how many of the 429 were live.
- This report validates **pre-game** quotes. In-play legs are a different product with their own evidence (CLA-124 live cushion tables).

### 4.5 NHL "NO Over 9.5": the base rate

Exact final totals, shootout goal included.

| Season | Games | Ten or more goals | NO Over 9.5 hits | YES Over 2.5 hits | NO Over 10.5 hits |
|---|---|---|---|---|---|
| 2023-24 | 1,312 | 100 | 92.4% | 97.0% | 94.9% |
| 2024-25 | 1,312 | 97 | 92.6% | 97.3% | 96.0% |
| 2025-26 | 1,311 | 93 | 92.9% | 97.0% | 95.0% |
| 2026-27 to Dec 22 | 600 | 46 | 92.3% | 97.0% | 94.2% |

- The rate moves less than 0.6 points from one season to the next. Last season's rate forecasts this season's.
- A pre-game "NO Over 9.5" at 92¢ is priced at the unconditional base rate. It has no cushion. Asks of 94–97¢ need a reason: a lower total line, or a low-scoring game already in progress. All 11 Dec 26 games closed at a total of 6.5 on ESPN's DraftKings line.
- "YES Over 2.5" at 98¢ is above its 97.0% base rate.
- On Dec 26, 2 of 11 games reached ten goals. At a 7.5% rate per game, two or more in 11 games happens 19.7% of the time. That is ordinary bad luck, and also a reminder that three such legs on one ticket carry real risk (0.925³ = 79.1%).

---

## 5. What this means for each leg type

**90%+ legs.** A tight 90¢+ NBA or NHL leg hits 92.6%, against a 93.2¢ ask and a 92.3¢ mid. Ten such legs all hit 46.3% of the time; the asks imply 49.3% and the mids 44.7%. Sixteen all hit 29.1% (asks imply 32.2%). Use the mid when estimating a ticket.

**Protected star floors.** `*PROT` stays mandatory on every YES player prop and Protected Picks stays enabled. The data cannot yet say whether a protected series is reliable: 470 placed contracts on 5 dates, no bid history, books often wide. What the data does support is the width rule. When the protected quote for a player is wider than the cap, **switch to a different player** whose protected quote is tight. Do not drop protection and do not move to a tighter rung. There are 16 to 24 tight sides per NBA game in each standard prop series, so substitutes exist.

A sibling brief finished during this run (CLA-171) supplies a usable probability for protected legs, which I did not re-derive. It found that a protected leg and its standard twin (same player, rung and date) settled the same way in 123 of 123 ledger pairs, and that the protected ask sits 2.3–3.2¢ above the twin's mid. So the twin's tracked quote can stand in for the missing protected bid history: place the `*PROT` leg, but estimate its hit probability from the **standard twin's mid**, and apply the width rule to the twin's quote as well. On the twins, tight YES legs asked 90¢+ hit 91.4% against a 91.6¢ mid (section 3.3). This stays a shadow field until it is logged at placement time.

**NO ceilings.** Tight NO ceilings are calibrated to the mid in every tracked series. No ceiling series is safer than another at equal price. When the safer ceiling rung is at its exposure cap, switch to a different player; the series evidence gives no reason to prefer a tighter rung.

**Right-tail breakouts.** A wide quote on a NO ceiling is where breakout risk shows up. Wide NO and YES legs asked 90¢+ hit 74.2%. Treat width of 8¢ or more as a veto, whatever the model says.

**Tail-total and spread boosters.** Per-series history is too thin to rank them (38 to 126 placed contracts per cell, no bids). Use the base rate as the anchor (NHL "NO Over 9.5" is 92.3–92.9%) and require the BP-88 veto filters. Do not treat a 98¢ in-play quote as a pre-game booster.

**Combo multiplier efficiency.** GB-145 found independent legs are paid at 99–101% of 1/ask. A tight 90¢+ leg returns 0.9937 of its price in hit rate (92.58 / 93.17), so ten legs return 0.938. A wide 90¢+ leg returns 0.780. Example on a $5 ticket of ten 90¢+ legs:

| Ticket | Price-implied chance | Payout on $5 | True chance all hit | Expected return on $5 |
|---|---|---|---|---|
| Ten tight legs | 49.3% | $10.14 | 46.3% | $4.69 |
| Nine tight legs and one wide leg | 50.3% | $9.93 | 37.1% | $3.68 |

The wide leg lowers the payout slightly and the win chance by 9.2 points. This assumes independent legs and full pass-through of the posted asks.

**Dabble 16-leg slips.** Dabble has no order book, so there is no width signal to carry over, and slips stay at exactly 16 legs. The one transferable result is negative: do not shade a Dabble leg by a per-market average. CLA-116 found per-cell shifts also worsen the Brier score on Dabble no-vig probabilities.

**Pre-bet and post-mortem auditing.** Add the quote class of section 6.1 to the pre-bet snapshot, and tag every missed leg with its quote class at placement. Then post-mortems can separate misses on wide or at-start quotes from misses on sound quotes.

---

## 6. Specification

### 6.1 Feature definitions

All computed from one quote of the leg's own side, taken before placement.

| Feature | Definition |
|---|---|
| `series` | Ticker text before the first hyphen |
| `width` | `ask − bid`, in dollars; null when the bid is missing or zero |
| `mid` | `(ask + bid) / 2` |
| `p_use` | `mid`. No series term. |
| `twin_mid` | For a `*PROT` YES leg only: the mid of the standard twin (ticker with `PROT-` replaced by `-`), when that quote is `TIGHT`. Shadow field; logged beside `p_use`, not used for placement yet. |
| `lead_min` | Minutes from the quote time to the scheduled start |
| `quote_class` | First matching rule below |

| `quote_class` | Rule | Action |
|---|---|---|
| `NO_BID` | bid missing or zero | Block (fail closed) |
| `IN_PLAY_OR_AT_START` | game state live or final, or `lead_min` under 5 | Not a pre-game booster; route to the live-cushion rules |
| `OUT_OF_BAND` | ask under 80¢ or over 98¢ | Not a booster leg |
| `THIN` | displayed size known and under 5 contracts | Block (untested rule, kept from GB-145) |
| `WIDE_8C_PLUS` | width 8¢ or more | **Hard veto** |
| `WIDE_6_7C` | width 6–7¢ | Block (gate rule) |
| `TABLE_ONLY_5C` | width 5¢ | Block (gate rule); log for the 5¢ study |
| `TIGHT` | width 4¢ or less | Eligible; price at `p_use` |

### 6.2 Thresholds

| Threshold | Value | Basis |
|---|---|---|
| Ask band | 80–98¢ | 99¢ tight legs hit 98.1% (section 3.3) |
| Width cap for placement | 4¢ | Production today (`OOS_MAX_SPREAD = 0.04` at `research/live_snipe/preplacement_gate.py:107`; `MAX_SPREAD = 0.04` at `research/live_snipe/tail_total_boosters.py:59`, both as read about 1:08 AM PT Dec 27). Kept because placed 3–5¢ legs ran −5.3 pp. |
| Width cap for the supply table | 4¢ (was 5¢) | So the table counts what the gate will pass |
| Hard veto | 8¢ or more | −27.2 pp (SE 4.0) in NBA and NHL |
| Minimum lead | 5 minutes before the start | Section 4.4 |
| Minimum size | 5 contracts | From GB-145; untested here |
| Series correction | none | Section 3.5 |

My search for `MIN_SIZE` or `min_size` in the gate, the booster builder and `scripts/place_combo.py` found no displayed-size rule. I did not trace every code path.

### 6.3 Pseudocode

```
for each candidate leg:
    q = classify(leg)                      # section 6.1
    write shadow row q
    if q.quote_class != "TIGHT": drop leg; if it is a YES player prop,
        look for another player whose *PROT quote is TIGHT (never drop *PROT,
        never move to a tighter rung)
    else: leg.p = q.mid                     # no series term

ticket probability = product of leg.p over independent legs
    (same-game legs: use the existing correlation rules)

nightly, after grades arrive:
    for each (series, side): gap = mean(outcome − mid) on TIGHT legs
        se = date-clustered; z = gap / se; h1, h2 = gap in each half of the dates
        alert_for_review = n >= 1000 and dates >= 10 and |z| >= 3 and sign(h1) == sign(h2)
    alerts go to a human; they never change p
```

Prototype: `research/claude_architect/reports/CLA-174_scripts/cla174_series_tight_monitor.py` (`classify`, `monitor`, `--selftest`). **Not executed**: Python is refused in this runner. First step for whoever picks it up: run `--selftest` and expect `selftest ok`.

### 6.4 Shadow output schema

One row per candidate leg, appended to a JSONL file beside the pre-bet snapshot.

```json
{
  "ticker": "KXNBAREB-26DEC26PHXDAL-PHXDBOOKER15-8",
  "side": "no",
  "series": "KXNBAREB",
  "ask": 0.98, "bid": 0.96, "width": 0.02, "mid": 0.97, "p_use": 0.97,
  "ask_size": null,
  "lead_min": 46.8,
  "quote_class": "TIGHT",
  "reasons": ["size_unknown"],
  "rule_version": "cla174-v1"
}
```

One row per series and side from the nightly monitor (values below are the KXNHLPTS NO cell over all 22 dates, with halves split at Dec 15; the prototype splits at the median date):

```json
{
  "series": "KXNHLPTS", "side": "no",
  "n": 1596, "dates": 15, "hit": 0.8916, "mean_ask": 0.8827,
  "gap_vs_mid": 0.0177, "se": 0.0092, "z": 1.92,
  "h1_gap": 0.0106, "h2_gap": 0.0343, "same_sign_halves": true,
  "alert_for_review": false, "action": "none_shadow_only",
  "rule_version": "cla174-v1"
}
```

### 6.5 Promotion criteria

| Change | Requirement before it may affect a live ticket |
|---|---|
| Keep the 4¢ cap and the 8¢ hard veto | Met. No change to production needed. |
| Raise the cap to 5¢ | At least 1,000 pre-game NBA, NHL or NFL legs at exactly 5¢ with a gap to the mid inside ±1.5 pp and a 95% interval that excludes −3 pp. Today: 194 tracked and 62 placed. |
| Any series-and-side correction | In that cell: 1,000 or more tight legs, 10 or more dates, date-clustered \|z\| of 3 or more against the mid, same sign in both halves. Then a forward window of 5 or more new dates and 300 or more legs with the same sign, in which mid plus correction beats the mid on Brier with a paired z of −2 or lower. Count every cell monitored and adjust for it. |
| Any statement about a `*PROT` series | First log protected quotes (bid, ask, size) in the forward tracker for 10 or more dates. |
| Any statement about a tail-total or spread series | First log bid, ask and size for KXNHLTOTAL, KXNBATOTAL, KXNBATEAMTOTAL, KXNBASPREAD, KXNHLSPREAD, KXNFLTOTAL, KXNFLSPREAD and the NCAAF pair, pre-game, for 10 or more dates and 500 or more legs per sport. |

How small an effect this can see: a series-and-side cell with 1,300 to 1,900 tight legs over 18 dates has a standard error of 0.6 to 1.0 pp, so only a persistent gap of roughly 2 to 3 pp clears z = 3. Date clustering roughly doubles the variance for NBA and NHL (design effect about 2.0).

---

## 7. Verdict by item

| Item | Verdict | Action |
|---|---|---|
| Width filter on booster legs | **Promote (confirm)**: keep 4¢ cap, add explicit 8¢ hard veto and fail-closed on a missing bid | None in production beyond checking the missing-bid path CLA-125 flagged |
| Table's 5¢ definition | **Reject** in favour of 4¢ | Regenerate the supply table at 4¢ |
| Series-and-side calibration corrections | **Reject** | Do not build |
| Ranking or preferring series by past hit rate | **Reject** | Use series only for supply and exposure caps |
| 98¢ upper cap | **Keep** | None |
| 95–98¢ legs | **Shadow flag** | Price at the mid; show the mid in any "95%+" count |
| KXNHLPTS NO out-performing | **Shadow watch** | Monitor only |
| `*PROT` series reliability | **Not testable yet** | Log protected quotes |
| Tail-total and spread series reliability | **Not testable yet** | Log those series; anchor on base rates |
| Dec 26 counts as pre-game supply | **Reject** | Add game state and minutes-to-start columns; split live from pre-game |

---

## 8. Limits

1. **Coverage.** `series_table.json` has 77 core-sport series with at least one tight Dec 26 side (1,874 sides). Bid history exists for five of them (KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT, KXNHLPTS), which hold 467 of those sides (25%), plus three NCAAB series. Rows 1 and 2 of the verdict are established for NBA props, NHL points and NCAAB lines only.
2. **Displayed size** is not recorded anywhere, so that part of the tight rule is untested.
3. **The tracker logs modelled rungs**, not the whole board, and takes the last quote before the start at an hourly cadence. A quote can be up to an hour old.
4. **Dec 26** is one date, graded from box scores, and was on disk before the test was designed.
5. **Placed-contract results** carry the engine's selection and have no width. They are a second look, not an independent one: they share market-days with the tracker.
6. **Looks taken.** About 15 series-and-side cells, 7 width buckets, 6 floors and 3 time blocks were examined. Single cells near z = 2 should be read with that in mind.
7. **Named examples** were graded by hand from final scores and box lines; 45 legs is an illustration, not a sample.
8. **What would change the verdict on series corrections:** a cell that meets section 6.5, most plausibly in a series not yet logged.

---

## 9. Reproduction

All files are in `research/claude_architect/reports/CLA-174_scripts/`.

| File | Contents |
|---|---|
| `panel_ft.jsonl` | 31,103 graded tracker legs: `l` leg, `se` series, `sd` side, `sp` sport, `d` slate date, `g` game code, `a` ask, `b` bid, `c` production probability, `lead` minutes, `y` hit |
| `panel_dec26.jsonl` | 1,265 Dec 26 legs in the same layout (`lt` quote time, `tip`) |
| `wf_rows.jsonl` | 17,010 walk-forward test legs with the ask, the mid and each corrected probability |
| `cla174_series_tight_monitor.py` | Prototype classifier and monitor, not executed |
| `README.md` | The `jq` programs behind every table |

Other inputs, read only: `CLA-097_scripts/ft_micro.jsonl`, `CLA-057_scripts/dataset_a_dedup.jsonl`, `CLA-084_scripts/g_hist.jsonl` and `g_2026.jsonl`, `research/loss_autopsy/legs_all.jsonl`, `research/model_continuous/round_549/legs_dec26.csv`, `data/raw/grading/espn_*.json`, `data/raw/cfb/summary/`, `research/discovery/gb145_rfq_experiments/series_table.json`.
