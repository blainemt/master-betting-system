# CLA-939 — Walk-forward validation: "By sport" (pass 4)

Worker 6, Claude Architect. Written Dec 30, 2026, about 6:10–6:45 AM PT. Research and shadow spec only. I placed no bets, created no RFQs, edited no production code, restarted nothing, ran no git command, opened no SQLite database and read no result for a game dated Dec 27, 2026 or later. Every new number comes from inline `jq` programs over JSON and JSONL files (Python needs approval in this runner). Programs, extracts and an **unexecuted** Python prototype are in `CLA-939_scripts/`.

## 0. Read this first

**Verdict: reject. "By sport" does not improve hit rate or calibration as a calibrator, a gate or a selector. This is the fourth pass and the first on a panel no earlier pass used. Promotions: 0. Two shadow leads and one monitor are specified, all at $0 stake.**

**What is new.** Earlier passes (CLA-173, 205, 263, 358, 452, 544, 637, and the related CLA-781 and 784) all worked from the same three sources: tracker legs (NBA props, NHL points, NCAAB lines), placed legs and Dabble legs. This pass adds a source none of them touched: **Kalshi period markets**, meaning NBA quarters and halves and NHL periods, with a quote taken 2 hours or more before the game and the settled result.

| Block | Legs | Games | Dates | Baseline |
|---|---:|---:|---|---|
| Period markets with a quote and a result (all prices) | 83,621 | 693 | Nov 6–Dec 26 (49 slates) | YES bid and ask at start − 2 h |
| In scope: two-sided quote, width ≤ 5¢, high-side mid 80–99¢ | 26,878 (NBA 23,949; NHL 2,929) | 693 (NBA 343; NHL 350) | same | mid and ask |
| Walk-forward test folds (11th slate onward) | 22,898 (NBA 20,540; NHL 2,358) | 550 | Nov 16–Dec 26 (39 slates) | mid |
| Cross-check: tracker legs, tight, mid 80–99¢ (CLA-781 extract) | 19,888 | 943 | Dec 3–26 | mid |
| Cross-check: placed legs, ask 80–99¢ (CLA-784 extract) | 6,574 | 704 | Oct 21–Dec 26 | ask at placement |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| NFL, NCAAF, NCAAB, MLB period markets | The ingest script covers NBA and NHL only; college series are excluded by design and MLB is off-season. Those four sports appear only in the placed-leg cross-check (MLB not at all) |
| Protected floors on new data | `*PROT` does not exist on period markets, and no unsealed placed leg has arrived since CLA-784. Section 7 re-tabulates the existing placed legs by sport; it is not a new test |
| Dabble on new data | No new unsealed graded Dabble legs. Section 7 quotes earlier results |
| Any result for Dec 27 onward | Sealed. The period files on disk hold Dec 27–29 settlements; the date filter runs before the result field is read |
| A quote at ticket time | The panel's quote is the hourly candle close at or before start − 2 h. It is a valid pre-game price but not the price at the moment a ticket would be built |
| RFQ combo prices for period legs | Research workers may not create RFQs. Multiplier figures in section 6 are products of single-leg asks |
| Heavy compute | None needed. Each `jq` pass ran in seconds on the box; nothing was sent to Agent37 or Runpod |
| A full re-read of CLA-205 | I read the CLA-173 and CLA-637 summaries and the notes for CLA-781 and 784, not the body of CLA-205 |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from an earlier report or note, not re-derived. "Gap" is hit rate minus the stated price in percentage points (pp); negative means the legs hit less often than the price said. "Mid" is (ask + bid) / 2. Standard errors are clustered by game unless a line says "by date".

## 1. Bottom line

1. **Sport shifts fail again, on new data.** Expanding-window shifts fitted on earlier slates and applied to 22,898 later period legs all made the Brier score slightly worse than the raw mid: pooled +0.00003 (z 1.2), per sport +0.00005 (z 1.3), per sport × period × market × side cell +0.00011 (z 1.1). At 90%+ (10,618 legs) the sport shift changed Brier by 0.00000 (z 0.1) [M].
2. **A by-sport or by-cell gate does not separate good legs from bad.** Legs in cells that had under-performed by 1.5 pp or more on earlier slates hit 89.25% against a mid of 89.25% going forward (4,445 legs, gap −0.01, z −0.01). Passed legs ran −0.24 (15,033 legs). At 90%+ the vetoed legs ran −1.02 and the passed legs −0.46; the difference is −0.56 pp with z about −0.6 [M, C].
3. **NBA period legs are calibrated to the mid.** 23,949 legs in 343 games: 88.97% against 88.85% (gap +0.12, z 0.30). No band is off by more than 0.7 pp [M].
4. **NHL period legs ran 1.4 pp under the mid, and it faded.** 2,929 legs in 350 games: 86.68% against 88.09% (z −2.59 by game, −2.32 by date). First half of the window (Nov 6–Dec 1): −2.39 (z −3.02). Second half (Dec 2–26): −0.34 (z −0.47). A walk-forward NHL shift was negative in all 36 folds, yet it made NHL Brier worse (+0.00011, z 0.4) because the shortfall shrank before the shift caught up [M].
5. **Within NHL, the sign depends on the product, not the sport.** NHL player-points NO legs on the tracker ran +2.01 pp over the mid (1,503 legs, z 1.96). NHL period legs ran −1.40. The contrast is 3.41 pp (z 2.96), larger than any between-sport contrast on any panel. One sport-level number for NHL would be wrong for both products [M, C].
6. **Tail-total boosters in periods are priced at the mid.** NBA period NO-Over legs at 90%+ hit 93.19% against a 92.37% mid and a 93.96% ask (2,204 legs, 343 games, gap +0.83 vs mid, z 1.14). They do not beat the ask. No NHL period NO-Over leg reaches 80¢ in the quote set [M].
7. **Quarter boosters in the same NBA game are independent of each other.** For the best NO-Over leg per quarter, residual correlations across the six quarter pairs run −0.08 to +0.10 (213–249 games each; none beyond 1.5 standard errors). A four-quarter stack hit all four legs in 139 of 182 games against 135.1 expected from the product of mids and 143.8 from the product of asks. The two halves are not independent (correlation +0.23, 133 games) [M].
8. **The highest-priced period legs under-deliver.** One leg per game, mid 90–97¢, highest mid first: 499 picks on 39 slates hit 92.38% against a 94.70% mid (gap −2.31, date-clustered z −1.91). NBA picks ran −1.02 (269); NHL picks −3.82 (230). All picks on a slate hit together on 15 slates against 20.0 expected [M].
9. **Two product-level leads, neither at the promotion bar.** NBA fourth-quarter spread NO: +2.91 pp over the mid (1,314 legs, 300 games, z 2.75), positive in both halves of the window and +1.87 in forward folds. NBA first-half team-total YES floors: about +3.9 pp over the mid (730 legs, 210 games, z about 2.6), positive in both halves. Roughly 240 comparisons were made in this report; the Bonferroni bar is |z| ≥ 3.71 and neither clears it. Shadow only [M, C].
10. **Protected floors, NO ceilings and placed tails: sport adds nothing to the existing rules.** `*PROT` YES under 96¢ ran −5.08 pp in NBA (583 legs, z −2.60) and −15.58 in NFL (66 legs, 7 games, z −1.79); at 96¢+ it is 84 of 84 in NBA and 8 of 8 in NFL. The 96¢ floor already covers both sports. Placed NO ceilings at 90–99¢ sit within 1.3 pp of the ask in NBA, NFL and NHL [M, re-tabulated from the CLA-784 extract].
11. **Nothing here supports a stake change, a live rule change or a new live market.** Standing rules are unchanged: the mid is the leg probability, `*PROT` YES needs 96¢+, NCAAB stays off live tickets, one booster per game, Protected Picks on, Dabble exactly 16 legs, cash-out off.

## 2. Data

**Source.** `research/strategy_lab/leg_selection_grid_data/periods/`, written by `leg_selection_ingest_periods.py`. Two parts:

- `mk_<SERIES>.json`: settled markets for 27 series. NBA: winner, spread and total for 1Q, 2Q, 3Q, 4Q, 1H and 2H, plus 1H team total. NHL: winner, spread and total for periods 1, 2 and 3.
- `snapshots.json`: per ticker, the game start `S` from the ESPN scoreboard, `T = S − 2 h`, and the close of the last hourly candle ending at or before `T` (YES bid and ask). The script requires 0 < bid ≤ ask < 1.

**Timing.** Every quote is at least 2 hours before the game starts, so no in-game information can reach it. 73.5% of quotes are stamped exactly at start − 2 h, 24.2% at start − 2.5 h (hourly candles end on the hour, so a half-hour start gives a 30-minute offset), and 2.3% are older [M].

**Holdout.** Markets were kept only if the ticker date token is October, November, or December 1–26, and the filter ran before the result field was read. 91,249 markets passed; 83,621 had a candle.

**Leg definition.** Each market gives one leg on its 50%+ side. If the YES mid is at least 0.5 the leg is YES (price = YES mid, ask = YES ask); otherwise it is NO (price = 1 − YES mid, ask = 1 − YES bid). In scope: both sides quoted, width ≤ 5¢, mid between 0.80 and 0.99.

**What the classes mean.**

| Class | Leg | Role in our ticket language |
|---|---|---|
| TOTAL NO | NO on "period total over a high strike" | tail-total booster |
| TOTAL YES | YES on "period total over a low strike" | total floor |
| SPREAD NO | NO on "team wins the period by more than X" | tail-spread booster |
| TEAMTOTAL YES / NO | first-half team total floor / ceiling (NBA only) | floor / ceiling |
| WIN NO | NO on a team or a tie winning the period | winner fade (mostly NO on a tie) |

**Inventory [M].** Of 83,621 quoted markets, 258 were one-sided, 19,230 were wider than 5¢ and 64,133 were tight; 26,878 tight legs sat at 80–99¢. Counts of tight 80–99¢ legs: NBA SPREAD NO 10,772; NBA TOTAL NO 5,280; NBA TOTAL YES 4,721; NBA WIN NO 1,612; NBA TEAMTOTAL NO 831 and YES 730; NHL SPREAD NO 1,925; NHL TOTAL YES 990; NHL WIN NO 14. NHL TOTAL NO: none at 80¢+ (quoted strikes stop at 2.5 goals in a period).

## 3. Methods

- **Clustering.** A game carries many strikes of the same ladder, so legs within a game are strongly dependent. z = mean residual / (sqrt(Σ_game (Σ residual)²) / n). Date clustering is reported where stated.
- **Walk-forward.** Slates are ordered by date. The first test slate is the 11th (Nov 16). For each test slate, three shifts are fitted on all strictly earlier slates: `dp` = mean(y − mid) over all legs; `ds` = the same within the leg's sport; `dc` = the same within the leg's cell (sport / period / market / side), shrunk toward `dp` with a prior weight of 500 legs. Predictions are mid + shift, clipped to [0.01, 0.995].
- **Scoring.** Paired Brier difference against the raw mid, date-clustered: mean = Σ_date Σ_leg Δ / N, SE = sqrt(Σ_date (Σ_leg Δ)²) / N. Negative is better.
- **Gate replay.** Veto when `dc ≤ −1.5 pp`, boost when `dc ≥ +1.5 pp`, pass otherwise; the forward gap against the mid is measured for each group.
- **Selection.** Per slate, candidates at mid 90–97¢, sorted by the ranking key, greedy with at most one leg per game, K = 16 and K = 8.
- **Cross-period dependence.** Per game and period, the highest-mid leg of a class at 90–97¢ (NHL 85–97¢). For two periods of the same game: the count of both hitting against Σ p_a·p_b, and the residual correlation.
- **Leakage controls.** Quotes are 2 h or more before the start. Shifts use only earlier slates. No Dec 27+ result was read. Split-half tables cut at Dec 2, fixed before looking at the halves.

## 4. Period-panel calibration by sport

### 4.1 By sport [M]

| Sport | Legs | Games | Slates | Hit % | Mid % | Ask % | Gap vs mid | SE | z (game) | z (date) | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 23,949 | 343 | 48 | 88.97 | 88.85 | 90.26 | +0.12 | 0.39 | 0.30 | 0.29 | 0.09622 |
| NHL | 2,929 | 350 | 46 | 86.68 | 88.09 | 89.33 | −1.40 | 0.54 | −2.59 | −2.32 | 0.11435 |

Heterogeneity between the two sports, using the date-clustered errors: Q = 4.28 on 1 degree of freedom, p ≈ 0.04 [C]. It is the only panel of the three where the sport test is below 0.05 (tracker Q = 3.37 on 2, p ≈ 0.19; placed Q = 6.19 on 4, p ≈ 0.19 [C]), and section 5.3 shows it did not persist.

### 4.2 By price band [M]

| Sport | Band (mid) | Legs | Hit % | Mid % | Ask % | Gap vs mid | SE | z | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 80–85 | 5,989 | 82.68 | 82.39 | 83.78 | +0.30 | 0.57 | 0.52 | 0.14293 |
| NBA | 85–90 | 6,675 | 88.12 | 87.42 | 88.78 | +0.70 | 0.51 | 1.36 | 0.10464 |
| NBA | 90–95 | 8,561 | 92.10 | 92.30 | 93.79 | −0.20 | 0.39 | −0.51 | 0.07252 |
| NBA | 95–99 | 2,724 | 95.01 | 95.71 | 97.06 | −0.70 | 0.45 | −1.57 | 0.04741 |
| NHL | 80–85 | 635 | 80.16 | 82.98 | 84.18 | −2.82 | 1.59 | −1.77 | 0.16023 |
| NHL | 85–90 | 1,147 | 87.45 | 87.51 | 88.73 | −0.07 | 0.87 | −0.08 | 0.10955 |
| NHL | 90–95 | 1,117 | 89.35 | 91.38 | 92.67 | −2.03 | 0.87 | −2.32 | 0.09538 |
| NHL | 95–99 | 30 | 96.67 | 95.67 | 96.90 | +1.00 | 3.23 | 0.31 | 0.03292 |

At 90%+ overall: NBA 92.80% against a 93.12% mid (11,285 legs, gap −0.32); NHL 89.54% against 91.49% (1,147 legs, gap −1.95) [C]. In no band does either sport beat its ask.

### 4.3 By class and tier [M]

| Sport / class | Tier | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA SPREAD NO | 80–90 | 5,659 | 343 | 84.79 | 85.06 | 86.35 | −0.28 | −0.40 |
| NBA SPREAD NO | 90+ | 5,113 | 343 | 92.02 | 93.02 | 94.42 | −1.00 | −1.68 |
| NBA TOTAL NO (tail-total booster) | 80–90 | 3,076 | 343 | 85.96 | 85.25 | 86.69 | +0.71 | 0.68 |
| NBA TOTAL NO (tail-total booster) | 90+ | 2,204 | 343 | 93.19 | 92.37 | 93.96 | +0.83 | 1.14 |
| NBA TOTAL YES (floor) | 80–90 | 2,613 | 343 | 86.11 | 84.80 | 86.21 | +1.30 | 1.19 |
| NBA TOTAL YES (floor) | 90+ | 2,108 | 341 | 92.36 | 92.55 | 94.10 | −0.19 | −0.21 |
| NBA TEAMTOTAL NO | 80–90 | 704 | 248 | 85.23 | 85.09 | 86.68 | +0.13 | 0.08 |
| NBA TEAMTOTAL NO | 90+ | 127 | 99 | 92.91 | 90.96 | 92.55 | +1.95 | 0.87 |
| NBA TEAMTOTAL YES | 80–90 | 593 | 206 | 88.70 | 84.92 | 86.32 | +3.78 | 2.27 |
| NBA TEAMTOTAL YES | 90+ | 137 | 91 | 95.62 | 91.26 | 92.60 | +4.36 | 2.43 |
| NBA WIN NO | 90+ | 1,596 | 343 | 95.11 | 95.58 | 96.88 | −0.47 | −0.88 |
| NHL SPREAD NO | 80–90 | 1,219 | 337 | 84.58 | 85.96 | 87.21 | −1.38 | −1.38 |
| NHL SPREAD NO | 90+ | 706 | 334 | 89.66 | 91.81 | 93.00 | −2.15 | −1.89 |
| NHL TOTAL YES | 80–90 | 549 | 350 | 85.61 | 85.90 | 87.01 | −0.29 | −0.19 |
| NHL TOTAL YES | 90+ | 441 | 299 | 89.34 | 90.98 | 92.43 | −1.63 | −1.13 |

### 4.4 By period, the cells that stand out [M]

Twenty-eight sport × period × market cells were tabulated (sides merged; NBA 19, NHL 9). The largest |z| is 2.75.

| Cell | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA 4Q SPREAD NO | 1,314 | 300 | 91.63 | 88.72 | 90.44 | +2.91 | 2.75 |
| NBA 2H WIN NO | 144 | 144 | 98.61 | 96.49 | 97.92 | +2.12 | 2.15 |
| NBA 1H TEAMTOTAL (both sides) | 1,561 | 260 | 88.08 | 86.05 | 87.54 | +2.04 | 1.93 |
| NHL 1P SPREAD NO | 681 | 348 | 87.52 | 89.81 | 90.94 | −2.29 | −1.93 |
| NHL 2P SPREAD NO | 659 | 348 | 85.74 | 88.25 | 89.49 | −2.52 | −2.00 |
| NHL 3P SPREAD NO | 585 | 344 | 85.98 | 85.95 | 87.29 | +0.03 | 0.02 |
| NHL 1P TOTAL YES (1+ goal) | 350 | 350 | 82.86 | 84.23 | 85.27 | −1.37 | −0.68 |
| NHL 2P TOTAL YES | 321 | 321 | 88.16 | 89.62 | 91.01 | −1.46 | −0.81 |
| NHL 3P TOTAL YES | 319 | 319 | 91.22 | 91.00 | 92.39 | +0.22 | 0.14 |

The other 19 cells have |z| below 1.3.

### 4.5 Split by quote offset (a start-time split, not a staleness test) [M]

| Sport | Quote stamped | Legs | Games | Hit % | Mid % | Gap vs mid | z |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | exactly start − 2 h | 17,489 | 254 | 89.02 | 88.77 | +0.26 | 0.54 |
| NBA | start − 2.5 h or earlier | 6,460 | 228 | 88.82 | 89.08 | −0.25 | −0.37 |
| NHL | exactly start − 2 h | 2,269 | 296 | 87.17 | 88.06 | −0.88 | −1.38 |
| NHL | start − 2.5 h or earlier | 660 | 158 | 85.00 | 88.18 | −3.18 | −2.73 |

Hourly candles end on the hour, so the second row of each sport is mostly games that start on the half hour. The NHL difference is therefore a split by start minute, which has no obvious mechanism, and it is one of about 240 comparisons. It is listed for completeness and is not a quote-age finding.

## 5. Walk-forward results

### 5.1 Calibrator: does a sport or cell shift beat the mid? [M]

Paired Brier difference against the raw mid on test folds. Positive means the shift made it worse.

| Scope | Legs | Slates | Hit % | Mid % | Brier (mid) | Brier (ask) | Pooled shift | Sport shift | Cell shift |
|---|---:|---:|---:|---:|---:|---:|---|---|---|
| All | 22,898 | 39 | 88.72 | 88.78 | 0.09823 | 0.09846 | +0.00003 (z 1.20) | +0.00005 (z 1.33) | +0.00011 (z 1.06) |
| NBA | 20,540 | 38 | 88.89 | 88.87 | 0.09676 | 0.09698 | +0.00004 (z 1.59) | +0.00004 (z 1.69) | +0.00012 (z 1.15) |
| NHL | 2,358 | 36 | 87.15 | 88.05 | 0.11100 | 0.11136 | −0.00007 (z −1.40) | +0.00011 (z 0.40) | −0.00003 (z −0.17) |
| All, 90%+ | 10,618 | 39 | 92.51 | 92.97 | 0.06891 | 0.06932 | −0.00001 (z −0.56) | 0.00000 (z 0.11) | +0.00005 (z 0.47) |
| NBA, 90%+ | 9,713 | 38 | 92.74 | 93.11 | 0.06699 | 0.06739 | −0.00001 (z −0.39) | +0.00002 (z 1.05) | +0.00005 (z 0.55) |
| NHL, 90%+ | 905 | 36 | 90.06 | 91.46 | 0.08953 | 0.09004 | −0.00005 (z −0.60) | −0.00014 (z −0.31) | −0.00005 (z −0.17) |

No arm reaches |z| 2 in any scope. The mid beats the ask as a probability in every scope.

### 5.2 Gate: do cells that under-performed keep under-performing? [M]

| Group (by prior cell shift) | Legs | Games | Hit % | Mid % | Gap vs mid | z (game) |
|---|---:|---:|---:|---:|---:|---:|
| Veto (≤ −1.5 pp) | 4,445 | 501 | 89.25 | 89.25 | −0.01 | −0.01 |
| Pass | 15,033 | 550 | 88.49 | 88.74 | −0.24 | −0.57 |
| Boost (≥ +1.5 pp) | 3,420 | 269 | 89.01 | 88.37 | +0.64 | 0.66 |
| Veto, 90%+ | 2,227 | 474 | 92.05 | 93.07 | −1.02 | −1.23 |
| Pass, 90%+ | 6,911 | 532 | 92.55 | 93.00 | −0.46 | −1.10 |
| Boost, 90%+ | 1,480 | 268 | 93.04 | 92.65 | +0.40 | 0.44 |

The ordering at 90%+ (veto below pass below boost) has the expected sign, but every difference is inside one standard error. Forward gaps for the cells that carried the veto: NBA 1H SPREAD NO −0.35 (2,057 legs), NBA 2H SPREAD NO −0.51 (938), NHL 1P SPREAD NO −1.25 (443), NHL 2P SPREAD NO −1.64 (393). For the cells that carried the boost: NBA 4Q SPREAD NO +1.87 (913), NBA 1H TEAMTOTAL YES +2.38 (293), NBA 1Q TOTAL NO +1.47 (799), NBA 1H TOTAL NO +0.77 (1,058); four small TOTAL YES cells were negative (357 legs together).

### 5.3 The NHL shift, fold by fold [M]

The fitted NHL shift was negative on all 36 test slates, moving from −3.48 pp (Nov 16) to −1.44 pp (Dec 26). NHL legs on test slates ran −0.90 against the mid (2,358 legs, 281 games, z −1.52), and the forward gap was negative on 20 of 36 slates. A veto of every NHL period leg is therefore the same as "all NHL test legs": −0.90 pp, z −1.5.

| NHL cut | Nov 6–Dec 1 | | | Dec 2–26 | | |
|---|---:|---:|---:|---:|---:|---:|
| | Legs | Gap vs mid | z | Legs | Gap vs mid | z |
| All | 1,515 | −2.39 | −3.02 | 1,414 | −0.34 | −0.47 |
| SPREAD NO | 1,004 | −2.55 | −2.33 | 921 | −0.70 | −0.68 |
| TOTAL YES | 503 | −2.03 | −1.24 | 487 | +0.29 | 0.19 |
| 90%+ | 662 | −3.02 | −2.60 | 485 | −0.48 | −0.39 |

The early shortfall was real in size but is not there in the second half. This is the same pattern CLA-784 recorded for a Dabble NHL regime: a leg-level monitor fired only after the regime ended [V].

### 5.4 Selector [M]

| Ranking key | K | Picks | Slates | Hit % | Mid % | Ask % |
|---|---:|---:|---:|---:|---:|---:|
| Mid | 16 | 499 | 39 | 92.38 | 94.70 | 95.91 |
| Mid + sport shift | 16 | 499 | 39 | 92.38 | 94.70 | 95.91 |
| Mid + cell shift | 16 | 499 | 39 | 92.79 | 94.07 | 95.55 |
| Mid | 8 | 295 | 39 | 94.24 | 95.78 | 97.01 |
| Mid + sport shift | 8 | 295 | 39 | 94.24 | 95.78 | 97.00 |
| Mid + cell shift | 8 | 295 | 39 | 94.92 | 94.91 | 96.49 |

- The sport shift changed no pick at either K.
- K = 16 with one leg per game does not bind: slates average 12.8 picks, so every game with a candidate is taken.
- The cell shift swapped 285 of 499 picks and gained 2 hits at each K. That is inside noise (one pick is 0.2 pp at K = 16).
- The top-16 set is 2.31 pp under its mid (date-clustered SE 1.21, z −1.91). By sport: NBA 95.54% against 96.56% (269 picks); NHL 88.70% against 92.52% (230 picks).
- All picks on a slate hit on 15 of 39 slates against 19.99 expected from the product of mids.

## 6. Boosters: tail totals, independence and multiplier cost

### 6.1 NBA period NO-Over at 90%+ by period [M]

| Period | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1Q | 395 | 311 | 93.67 | 92.42 | 93.79 | +1.26 | 0.89 |
| 2Q | 343 | 273 | 93.29 | 92.23 | 93.92 | +1.06 | 0.73 |
| 3Q | 343 | 262 | 90.96 | 92.41 | 94.12 | −1.45 | −0.87 |
| 4Q | 297 | 252 | 91.92 | 92.11 | 93.86 | −0.19 | −0.11 |
| 1H | 641 | 321 | 94.54 | 92.78 | 94.29 | +1.76 | 1.45 |
| 2H | 185 | 138 | 93.51 | 91.39 | 93.14 | +2.12 | 1.00 |
| All | 2,204 | 343 | 93.19 | 92.37 | 93.96 | +0.83 | 1.14 |

Split-half for the class: +1.53 (999 legs, z 1.52) then +0.25 (1,205 legs, z 0.24). Calibrated to the mid; the leg costs its half-spread at the ask.

### 6.2 NBA period spread NO at 90%+ by period [M]

| Period | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1Q | 810 | 335 | 91.85 | 92.61 | 94.01 | −0.76 | −0.70 |
| 2Q | 529 | 247 | 92.25 | 92.45 | 94.00 | −0.20 | −0.17 |
| 3Q | 505 | 241 | 91.29 | 92.25 | 93.89 | −0.96 | −0.71 |
| 4Q | 632 | 267 | 94.94 | 92.82 | 94.55 | +2.12 | 2.12 |
| 1H | 1,829 | 343 | 91.80 | 93.56 | 94.73 | −1.76 | −1.84 |
| 2H | 808 | 202 | 90.72 | 93.23 | 94.63 | −2.51 | −1.72 |

### 6.3 Cross-period dependence within a game [M]

Best leg per period at 90–97¢ (NHL 85–97¢). "Expected" is Σ p_a·p_b under independence.

| Class | Pair | Games | Both hit | Expected | Residual correlation |
|---|---|---:|---:|---:|---:|
| NBA TOTAL NO | 1Q–2Q | 249 | 217 | 214.4 | −0.016 |
| NBA TOTAL NO | 1Q–3Q | 244 | 210 | 210.4 | −0.011 |
| NBA TOTAL NO | 1Q–4Q | 236 | 201 | 202.6 | −0.078 |
| NBA TOTAL NO | 2Q–3Q | 229 | 204 | 197.3 | +0.096 |
| NBA TOTAL NO | 2Q–4Q | 214 | 187 | 183.3 | −0.074 |
| NBA TOTAL NO | 3Q–4Q | 213 | 182 | 183.1 | −0.019 |
| NBA TOTAL NO | 1H–2H | 133 | 116 | 114.4 | +0.229 |
| NBA SPREAD NO | six quarter pairs | 207–264 | — | — | −0.079 to +0.050 |
| NBA SPREAD NO | 1H–2H | 202 | 175 | 183.0 | +0.083 |
| NHL SPREAD NO | 1P–2P | 346 | 278 | 289.1 | +0.007 |
| NHL SPREAD NO | 1P–3P | 320 | 258 | 260.9 | +0.007 |
| NHL SPREAD NO | 2P–3P | 320 | 257 | 257.0 | −0.019 |
| NHL TOTAL YES | three period pairs | 101–300 | — | — | −0.031 to +0.092 |

A correlation on about 230 games has a standard error near 0.066, so no quarter pair is distinguishable from zero. The half-to-half NBA total pair (+0.229, about 2.6 standard errors) is the exception: both halves share the game's pace.

### 6.4 Same-game stacks [M]

| Stack (one leg per period) | Games | All hit | Expected at mid | Expected at ask |
|---|---:|---:|---:|---:|
| NBA TOTAL NO, 1Q + 2Q + 3Q + 4Q | 182 | 139 | 135.1 | 143.8 |
| NBA SPREAD NO, 1Q + 2Q + 3Q + 4Q | 195 | 152 | 151.7 | 162.0 |
| NHL SPREAD NO, 1P + 2P + 3P | 319 | 230 | 236.3 | 246.1 |
| NHL TOTAL YES, 1P + 2P + 3P | 95 | 66 | 67.7 | 70.7 |

Realized all-hit counts sit within one standard error of the product of mids in every row (NBA total: +3.9 games against a standard error near 5.9 [C]). All four sit below the product of asks. So independence holds, and the cost of a stack is the spread, not hidden correlation.

**What this does and does not allow.** It supports testing "one NO-Over booster per quarter" as a shadow experiment. It does not change the live rule of one booster per game, and it says nothing about what an RFQ maker would pay for a same-game period combo; that price was not observed.

### 6.5 Multiplier cost by sport [M, C]

| Sport / tier | Legs | Mean ask − mid (pp) | Mean log(ask / mid) per leg | Payout kept vs fair, 4 legs | 8 legs | 16 legs |
|---|---:|---:|---:|---:|---:|---:|
| NBA 80–90 | 12,664 | 1.37 | 0.0160 | — | — | — |
| NBA 90+ | 11,285 | 1.45 | 0.0155 | 0.940 | 0.883 | 0.780 |
| NHL 80–90 | 1,782 | 1.21 | 0.0140 | — | — | — |
| NHL 90+ | 1,147 | 1.30 | 0.0141 | 0.945 | 0.893 | 0.798 |

"Payout kept" is exp(−k × log tax): the share of the fair multiple that survives paying every leg's ask. The two sports cost about the same per leg. NHL's slightly thinner spread is cancelled by its 1.4 pp shortfall against the mid. Sport is not a lever for multiplier efficiency here.

## 7. By-sport report card across all three panels

### 7.1 90%+ legs [M]

| Panel | Sport | Legs | Games | Hit % | Price % | Gap | z |
|---|---|---:|---:|---:|---:|---:|---:|
| Tracker, tight, vs mid (Dec 3–26) | NBA props | 3,625 | 117 | 93.43 | 93.17 | +0.26 | 0.60 |
| | NCAAB lines | 5,522 | 705 | 94.53 | 94.30 | +0.23 | 0.56 |
| | NHL points NO | 536 | 107 | 93.28 | 92.26 | +1.02 | 0.81 |
| Period, tight, vs mid (Nov 6–Dec 26) | NBA | 11,285 | 343 | 92.80 | 93.12 | −0.32 | — |
| | NHL | 1,147 | 348 | 89.54 | 91.49 | −1.95 | — |
| Placed, vs ask (Oct 21–Dec 26) | NBA | 2,201 | 230 | 92.46 | 93.07 | −0.61 | −0.92 |
| | NCAAB | 275 | 157 | 90.91 | 92.54 | −1.63 | −0.90 |
| | NCAAF | 32 | 18 | 84.38 | 91.63 | −7.25 | −1.21 |
| | NFL | 242 | 44 | 93.80 | 93.84 | −0.04 | −0.03 |
| | NHL | 421 | 86 | 93.82 | 92.53 | +1.30 | 0.98 |
| | MLB | 0 | — | — | — | — | — |

At 80–99¢ on the tracker: NBA +0.09 (9,227 legs, z 0.25), NCAAB +0.04 (9,158, z 0.09), NHL +2.01 (1,503, z 1.96). NHL is above the price on two panels and below it on the third; NBA is within 0.6 pp on all three.

### 7.2 Placed legs by class and sport, against the ask [M]

| Class | Sport | Tier | Legs | Games | Hit % | Ask % | Gap | z |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | NBA | under 96¢ | 583 | 40 | 83.36 | 88.44 | −5.08 | −2.60 |
| `*PROT` YES | NFL | under 96¢ | 66 | 7 | 71.21 | 86.80 | −15.58 | −1.79 |
| `*PROT` YES | NBA | 96¢+ | 84 | 30 | 100.00 | 97.49 | +2.51 | all hit |
| `*PROT` YES | NFL | 96¢+ | 8 | 3 | 100.00 | 97.21 | +2.79 | all hit |
| NO ceiling | NBA | 90–99 | 1,087 | 131 | 93.19 | 93.11 | +0.08 | 0.10 |
| NO ceiling | NFL | 90–99 | 189 | 31 | 94.18 | 93.91 | +0.27 | 0.15 |
| NO ceiling | NHL | 90–99 | 370 | 69 | 93.78 | 92.48 | +1.30 | 0.89 |
| Tail (totals, spreads) | NBA | 90–99 | 119 | 56 | 94.96 | 92.45 | +2.51 | 0.98 |
| Tail | NCAAB | 90–99 | 252 | 148 | 90.48 | 92.54 | −2.07 | −1.07 |
| Tail | NCAAF | 90–99 | 31 | 18 | 83.87 | 91.68 | −7.81 | −1.26 |
| Tail | NHL | 90–99 | 46 | 34 | 93.48 | 92.58 | +0.90 | 0.25 |
| Standard YES prop | NBA | 90–99 | 645 | 171 | 92.40 | 92.82 | −0.42 | −0.39 |

- The protected-floor shortfall is a price-band effect that appears in both sports that have `*PROT`. An all-hit cell has no meaningful z; CLA-784 put the chance of 84 straight hits at those asks near 0.12 [V].
- Only 23 placed legs are true period legs (21 at 80–99¢, 16 hit, 76.2% against an 86.7% ask, 4 games). That is too few to read.
- Dabble: no new graded legs. A per-league shift made the Dabble engine worse in CLA-173 (+0.0012 Brier, SE 0.0005, 693 test legs) [V]. The Dec 30 overnight note records NHL "less" picks 11.5 pp under the engine [V]; that is a pick-type effect inside one sport, the same shape as point 5 of the bottom line.

## 8. Two product-level leads and one monitor

**S939-1: NBA fourth-quarter spread NO.** NO on "team wins the fourth quarter by more than X".

| Window | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nov 6–Dec 1 | 440 | 154 | 92.27 | 88.29 | 90.37 | +3.98 | 2.53 |
| Dec 2–26 | 874 | 146 | 91.30 | 88.93 | 90.47 | +2.37 | 1.72 |
| All | 1,314 | 300 | 91.63 | 88.72 | 90.44 | +2.91 | 2.75 |
| Forward folds only (boost group) | 913 | — | — | — | +1.87 | — |

- Against the ask the margin is +1.19 pp (z about 1.1) [C], so it is not yet an ask-level edge.
- A plausible mechanism: fourth-quarter margins compress when a leading team rests starters, and a pre-game quarter-spread quote may not price that. This is the mirror of the known favourite fourth-quarter blowout risk on star floors. The mechanism was not tested here (no full-game spread was joined).
- It is one of 28 cells; picked after looking.

**S939-2: NBA first-half team-total YES floors.**

| Window | Legs | Games | Hit % | Mid % | Ask % | Gap vs mid | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nov 6–Dec 1 | 103 | 59 | 92.23 | 84.78 | 86.86 | +7.46 | 2.60 |
| Dec 2–26 | 627 | 151 | 89.63 | 86.33 | 87.61 | +3.30 | 2.00 |
| All | 730 | 210 | 90.0 | 86.1 | 87.5 | +3.89 | about 2.6 |

- The "All" row is the leg-weighted combination of the two halves [C]. Against the ask the margin is about +2.5 pp (z about 1.7) [C].
- Caveats: 47% of team-total YES markets were wider than 5¢ and are excluded, so the tight ones are a selected subset. First-half game-total YES floors at 90%+ show nothing (−0.19).

**S939-3: NHL period monitor.** No action; log every NHL period leg so the fading shortfall in section 5.3 can be followed with a leg-level cumulative sum.

## 9. Shadow spec

### 9.1 Feature definitions

| Feature | Definition |
|---|---|
| `series_ok` | series matches `^KX(NBA|NHL)[1-4][QHP](SPREAD|TOTAL|TEAMTOTAL)?$` (anchored; the loose form also matches `KXNBA3PT`) |
| `side`, `mid`, `ask` | the 50%+ side of the YES bid/ask pair; NO ask = 1 − YES bid |
| `width_c` | (YES ask − YES bid) × 100 |
| `one_sided` | YES bid ≤ 0.001 or YES ask ≥ 0.999 |
| `tight` | not one-sided and width ≤ 5¢ |
| `in_scope` | tight and 0.80 ≤ mid ≤ 0.99 |
| `cell` | sport / period / market type / side |
| `p_leg` | the mid. No sport, cell or lead shift is ever applied |
| `lead_min` | (game start − quote time) / 60; must be ≥ 120 for parity with this panel |
| `flags` | `S939_1_NBA_4Q_SPREAD_NO`, `S939_2_NBA_1H_TEAMTOTAL_YES`, `S939_3_NHL_PERIOD_MONITOR` |
| `slate_rank_one_per_game` | rank among in-scope 90–97¢ legs on the slate, one per game, highest mid first |
| `stack_id` | set when a game has a 90–97¢ NO-Over leg in all four quarters |

### 9.2 Pseudocode

```
for each period market quoted at start − 2 h:
    if not series_ok: skip
    side, mid, ask = high_side(yes_bid, yes_ask)
    tight    = two_sided and (yes_ask − yes_bid) <= 0.05
    in_scope = tight and 0.80 <= mid <= 0.99
    p_leg    = mid                      # never shifted
    flags    = []
    if in_scope and cell == NBA/4Q/SPREAD/no:    flags += S939_1
    if in_scope and cell == NBA/1H/TEAMTOTAL/yes: flags += S939_2
    if in_scope and sport == NHL:                 flags += S939_3
    write shadow row with stake_usd = 0
after settlement: fill y, then per flag accumulate (y − mid) and (y − ask) by game
```

The prototype is `CLA-939_scripts/cla939_period_by_sport_shadow.py` (standard library, unexecuted, untested).

### 9.3 Shadow-output schema `cla939.period_by_sport_shadow.v1`

| Field | Type | Note |
|---|---|---|
| `schema` | string | fixed |
| `slate_date` | string | game date |
| `ticker`, `game_key` | string | Kalshi market ticker; event token shared by all series of the game |
| `sport`, `period`, `market_type`, `side`, `strike`, `cell` | string / number | as defined above |
| `bid`, `ask`, `mid`, `width_c` | number | for the chosen side |
| `one_sided`, `tight`, `in_scope` | bool | |
| `quote_ts`, `game_start_ts`, `lead_min` | number | epoch seconds, minutes |
| `p_leg` | number | equals `mid` |
| `flags` | list of strings | may be empty |
| `slate_rank_one_per_game`, `stack_id` | number / string | optional |
| `shadow_only` | bool | always true |
| `stake_usd` | number | always 0.0 |
| `y` | 0 / 1 / null | filled by the grader, never by the pre-bet writer |

## 10. Promotion criteria, kill rules and the multiple-testing ledger

**Ledger.** About 240 comparisons in this report: 2 sport rows, 28 period cells, 8 bands, 4 lead splits, 19 class-by-tier rows, 18 walk-forward arm-by-scope differences, 12 gate rows, 19 forward cell rows, 24 pair and stack rows, 26 split-half rows, 12 period rows, 6 strike rows, 9 selection rows, 50 cross-panel rows, 4 heterogeneity tests. Family: `by_sport_wf_pass4`. The two-sided 5% Bonferroni bar is |z| ≥ 3.71. No comparison reaches it. The largest are the NHL early-window shortfall (−3.02) and S939-1 (2.75).

| Item | Promote only if all hold | Kill if |
|---|---|---|
| Sport or cell shift as a calibrator, gate or selector | Not eligible. Rejected on four passes and three panels. Do not re-test without a new data source | already retired |
| S939-1 NBA 4Q spread NO | Frozen definition (section 9). Forward games only, starting from the first shadow slate after Blaine opens post-Dec 26 results. At least 360 games. Gap vs mid ≥ +1.5 pp with game-clustered t ≥ 3.0. Gap vs the ask at ticket time > 0 with t ≥ 2.0. Counted as one further look in the ledger. Paper-tested on single contracts first. Blaine says yes | gap vs mid ≤ 0 after 200 forward games |
| S939-2 NBA 1H team-total YES | Same structure. At least 270 games with a tight quote. Gap vs mid ≥ +2.0 pp with t ≥ 3.0, and gap vs ask > 0 with t ≥ 2.0 | gap vs mid ≤ 0 after 150 forward games |
| One booster per quarter (stack) | Shadow only. At least 250 forward games with all four quarter legs. All-hit count within 1.96 standard errors of the product of mids. Separately, an observed RFQ price for the combo, which a research worker cannot obtain | all-hit count more than 1.96 standard errors below the product of mids |
| S939-3 NHL period monitor | Not a promotion candidate. A leg-level cumulative sum of (y − mid); alert at 3 standard errors | none |

**Sample-size arithmetic [C].** S939-1 has a game-clustered SE of 1.06 pp on 300 games, so t ≥ 3.0 needs about 360 games if the true gap is the measured 2.9 pp and about 760 games if it is 2.0 pp. At roughly 6 qualifying games per NBA slate, that is 58 to 122 slates. S939-2 has an SE of about 1.47 pp on 210 games: about 270 games at the measured 3.9 pp and about 1,080 at half that. At roughly 4.4 qualifying games per slate, that is about 61 slates or many more. The halved-effect cases are planning assumptions, not estimates.

## 11. Pre-bet and post-mortem audit items

1. **Key audits by product class, not by sport.** NHL is +2.0 pp on player-points NO legs and −1.4 pp on period legs. A sport cell in `preplacement_gate.py` averages those. CLA-173 item 10 found the same thing inside placed NHL legs [V]; this pass confirms it on a second, independent product.
2. **Classifier trap.** Any audit code that tags period legs with a loose pattern such as `KX(NBA|NHL)[1-4][QHP]` will tag every NBA threes prop (`KXNBA3PT…`) as a period leg. In the placed-leg extract that mislabels 1,021 legs. I did not check whether production code has this pattern; whoever wires a period class should grep for it.
3. **Post-mortem attribution for period legs** should record `cell`, `width_c` and `lead_min`, and compare the hit with the mid, not the ask. On this panel the ask is a worse probability than the mid in every scope.
4. **Fading regimes.** The NHL period shortfall would have triggered a sport veto by late November and then cost nothing and gained nothing in December. A monitor is the right tool; a veto is not.
5. **Top-of-book picks.** One-per-game picks at 95–97¢ in period markets ran 1–4 pp under their mid. If period legs are ever shadow-ranked, rank by mid but report the realized gap of the top slice separately.

## 12. Limitations

- **Two sports only.** The period source has no NFL, NCAAF, NCAAB or MLB. "By sport" on new data is a two-sport comparison.
- **Seven weeks.** 49 slates. The split-half tables show how much a seven-week sport effect can move.
- **Quote time.** Start − 2 h to start − 5 h, from hourly candle closes. NBA injury news inside the last 2 hours is not in the quote; a ticket built later would see different prices.
- **Selected quotes.** The width filter drops 23% of quoted markets, and the ingest script drops markets with no bid or no ask.
- **Ladders.** Many legs per game are rungs of one ladder. Game clustering handles the standard errors, but leg counts overstate the independent sample; read the game counts.
- **Many comparisons.** About 240. Nothing clears the corrected bar. Both leads were chosen after looking.
- **No fees or RFQ haircut modelled.** All price comparisons are single-leg asks and mids.
- **Clip and shrinkage choices** (prior weight 500, ±1.5 pp gate) were set once before the forward results were read and not tuned; other values were not explored.
- **The Python prototype was never executed.**

## 13. Files

| Path | What |
|---|---|
| `research/claude_architect/reports/cla-939_walk_forward_validation_by_sport.md` | this report |
| `research/claude_architect/reports/CLA-939_scripts/README.md` | programs, leg definition, traps |
| `research/claude_architect/reports/CLA-939_scripts/per939_raw.jsonl` | 83,621 period markets with quote and result, Nov 6–Dec 26 |
| `research/claude_architect/reports/CLA-939_scripts/wf939.jsonl` | 22,898 walk-forward test legs with the three shifted predictions |
| `research/claude_architect/reports/CLA-939_scripts/cla939_period_by_sport_shadow.py` | unexecuted shadow prototype |
| Inputs read | `research/strategy_lab/leg_selection_grid_data/periods/` (`mk_*.json`, `snapshots.json`), `leg_selection_ingest_periods.py` (read only), `CLA-781_scripts/g781.jsonl`, `CLA-784_scripts/u784.jsonl`, `research/discovery/all_sport_booster_universe.md` (topic heading), the CLA-173 and CLA-637 reports |
