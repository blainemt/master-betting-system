**These dates have all been used in earlier research: the results below can only KILL an idea or NOMINATE it for a forward paper test on new games. Nothing here is a promotion.**

# CLA-366: Dominant-side alt lines on Kalshi 85-95c game legs (lane 26b, moved from DAEX)

**VERDICT: KILL** (both parts: Spread legs on the dominant team versus the non-dominant team, and Total NO legs in dominant-side games).

Written December 27, 2026 (Pacific). Research only: no bets, no trading calls, no database, no network. All numbers are profit in dollars per $1 contract bought at the ask, after the taker fee `0.07 * ask * (1 - ask)`.

## Executive summary

1. **No edge from backing the dominant side.** In games where Kalshi's own moneyline marks a dominant team, 85-95c Spread legs backing that team returned **-$0.030 per $1** (t -1.60, 1,030 legs) on test + holdout pooled; legs backing the other team returned **-$0.037** (t -2.20, 665 legs). The difference is **+$0.007 (t +0.26)**.
2. **The sign of the difference flips between splits**: train -$0.077 (t -0.99), test +$0.019 (t +0.59), holdout -$0.026 (t -0.67). In 15 of the 17 Spread difference variants that have both splits, test and holdout disagree in sign.
3. **Nothing is profitable after the fee.** Among the 216 variants with a usable t-stat in both test and holdout, no leg class has a positive mean in both. The pooled 95% upper bound on dominant-side Spread profit is about +$0.007 per $1.
4. **Total NO legs do not differ.** Total NO legs in dominant-side games returned -$0.016 (t -1.11, 1,109 legs) against -$0.021 (t -3.68, 8,673 legs) in all other games; the difference is +$0.005 (t +0.33). NO versus YES in the same games: +$0.007 (t +0.32).
5. **Sport and band breakdowns show the same thing.** NCAAB and NCAAF carry almost all of the usable data; no sport, ask band, quote filter or leg sub-type passes the pre-declared bar. The one large cell (NCAAB non-dominant legs at 0.85-0.89 in the holdout, 48 of 49 hit) is the opposite of the test split (91 of 113 hit) and points against the idea.
6. **The whole band loses at the ask.** Every 85-95c Spread leg in the file returned -$0.026 per $1 (t -6.31, 15,042 legs, test + holdout); Total NO -$0.020 (t -3.86); Total YES -$0.033 (t -4.78). Dominant-side legs sit inside that baseline.
7. **Coverage is narrow, and that is a property of the file.** The file holds only 85-95c asks, so a game has a moneyline row only when its favourite is priced 85-95c. That leaves 534 games with Spread legs and a labelled dominant side (85 train, 351 test, 98 holdout), almost all college. NBA and NFL have 3 games each (holdout only), NHL has none, NCAAF has no holdout rows.
8. **An extension that covers the NBA gives the same answer with seven times the data.** Reading the favourite off Kalshi's spread ladder instead of the moneyline (outside the brief's definition, labelled as such) puts 12,241 Spread legs out of sample. Dominant minus non-dominant is **-$0.006 (t -0.49)**, 95% interval -$0.028 to +$0.017; NBA alone -$0.009 (t -0.37). NHL still has no labelled games.
9. **Train could not choose a rule**: it has 86 usable Spread legs. The mechanical train pick (highest train mean with at least 20 legs) lost in test and holdout.
10. **Ledger**: 506 variants (392 under the brief's definition, 114 in the extension), 2,024 variant-by-split cells, all listed in section 15. Zero nominated.

## 1. Data and integrity checks

| Check | Result |
|---|---|
| File | `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` |
| SHA-256 | `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`, matches the brief (checked with `sha256sum` and again inside `cla366_lib.py:33-42`, which stops on a mismatch) |
| Rows | 50,022, matches |
| Game legs | 37,451 (ML 2,638; Spread 15,451; Total 19,362). The other 12,571 rows are player legs and are not used |
| One quote per leg | Every ticker and side appears once, with one quote time |
| Outcome sanity | 16 tickers have both sides in the file; all 16 have complementary outcomes |
| Direction parse | The `team` field is filled on 3,120 Spread rows and 1,368 ML rows; my parsed "team this leg backs" agrees on every one |
| Unit tests | 14 pass (`test_cla366.py`) |

Dates by split for game legs: train (to 2026-09-30) is thin and mostly moneyline rows (NCAAB ML 1,698; Spread 408; Total 291). Test (October to November 2026) holds 25,296 game legs. Holdout (December 1 to 26, 2026) holds 9,628.

## 2. Definitions

- **Profit per $1 contract** = `hit - ask - 0.07 * ask * (1 - ask)` (`cla366_lib.py:55-61`).
- **Dominant team**, for a leg quoted `q` minutes before the start: the team backed by a moneyline row in the same game (YES on that team, or NO on its opponent) whose quote is 5c wide or tighter and was taken **at or before** the leg's own quote (`cla366_lib.py:128-155`). Every row in the file has an ask of 0.85-0.95, so a moneyline row in the file already means that team has the highest moneyline ask. No such row: the leg has no dominant side and is skipped for the Spread tests.
- **As-of rule.** A moneyline quote taken later than the leg quote is never used. This removes 82 Spread legs (5 train, 70 test, 7 holdout) and 164 Total legs (15, 143, 6) from the dominant-side universe.
- **Spread leg direction** (`analyze.py:50-89`):
  - `DOM`: backs the dominant team. Two sub-types: YES on "dominant team wins by N+" (a soft alt line), and NO on "non-dominant team wins by N+".
  - `NON`: backs the other team. In practice this is always NO on "dominant team wins by N+" (a deep alt line). No 85-95c YES leg on a non-dominant team exists in the universe.
- **Ask bands**: `lo` = 0.85-0.89, `hi` = 0.90-0.95.
- **Quote filter**: `all` = every row (the brief's literal rule, entry at the ask); `tight` = ask minus bid of 5c or less. 2,016 Spread rows and 3,014 Total rows in the file are wider than 5c, including empty books quoted 0.05 / 0.95.
- **Splits**: train to 2026-09-30; test 2026-10-01 to 2026-11-30; holdout 2026-12-01 to 2026-12-26. `oos` = test + holdout pooled, shown for power only; it is not a fourth independent split.
- **Standard errors**: influence-function cluster SE, by game and by date, with a G/(G-1) correction; the larger is reported and used for the t-stat (`cla366_lib.py:168-218`). Difference variants keep both groups in the same cluster, so two legs from one game are never treated as independent.

One structural point matters for reading the results. `DOM` and `NON` legs in the same game are not opposite bets. A `DOM` leg wins when the favourite avoids the bad tail of its margin; a `NON` leg wins when the favourite avoids a blowout. Both win when the margin lands in the middle. The test therefore asks whether Kalshi misprices one tail of the favourite's margin more than the other.

## 3. Decision rule (written into `analyze.py:5-36` before any outcome was read)

- Headline tests: `S-DIFF|ALL|all|all` (dominant minus non-dominant, all sports, both bands, every quote) and `T-NOdiff|CB+CF|all|all` (Total NO in dominant-side games minus Total NO in other games, NCAAB + NCAAF).
- NOMINATE a headline only if it has the same sign in test and holdout and |t| of 2.0 or more in both.
- NOMINATE a profitability claim only if the mean is positive with t of 2.0 or more in both test and holdout.
- Any other cell (sport, band, quote filter, sub-type) is exploratory and needs |t| of 3.0 or more in both test and holdout with the same sign.
- Train-chosen rule: among Spread `DOM` / `NON` cells and Total NO cells with at least 20 train legs, carry the one with the highest train mean to test and holdout.
- Otherwise KILL.

## 4. Universe sizes

| Split | Games with a dominant side | Spread DOM legs | Spread NON legs | Total NO legs | Total YES legs |
|---|---|---|---|---|---|
| Train | 85 (37 NCAAB, 48 NCAAF) | 45 | 41 | 35 | 26 |
| Test | 351 (199 NCAAB, 152 NCAAF) | 863 | 512 | 839 | 779 |
| Holdout | 98 (92 NCAAB, 3 NBA, 3 NFL) | 167 | 153 | 270 | 264 |

Game counts are for Spread legs. The Total universe has 60 games in train (18 NCAAB, 42 NCAAF), 352 in test (201 NCAAB, 151 NCAAF) and 98 in holdout. Out of 5,123 games with game legs, 1,480 have a moneyline row; 544 of those also have Spread rows.

## 5. Spread results

### 5.1 Headline: all sports, both bands, every quote

| Split | DOM n | DOM hit | DOM avg ask | DOM profit | t | NON n | NON hit | NON avg ask | NON profit | t | DOM minus NON | SE | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Train | 45 | 0.800 | 0.898 | -0.1041 | -1.48 | 41 | 0.878 | 0.899 | -0.0268 | -0.53 | -0.0773 | 0.0784 | -0.99 |
| Test | 863 | 0.877 | 0.905 | -0.0337 | -1.55 | 512 | 0.854 | 0.900 | -0.0524 | -2.56 | +0.0187 | 0.0314 | +0.59 |
| Holdout | 167 | 0.904 | 0.910 | -0.0111 | -0.37 | 153 | 0.928 | 0.907 | +0.0152 | +0.65 | -0.0263 | 0.0395 | -0.67 |
| Test + holdout | 1,030 | 0.882 | 0.906 | -0.0301 | -1.60 | 665 | 0.871 | 0.901 | -0.0369 | -2.20 | +0.0068 | 0.0265 | +0.26 |

The larger SE was the game-clustered one in every row except train DOM. Pooled 95% intervals: difference -0.045 to +0.059; DOM profit -0.067 to +0.007; NON profit -0.070 to -0.004.

Dominant-side legs do hit a little more often (88.2% against 87.1%, pooled), and they cost a little more (90.6c against 90.1c). After price and fee there is nothing left.

### 5.2 By ask band (all sports, every quote)

| Band | Split | DOM n | DOM profit | t | NON n | NON profit | t | DOM minus NON | t |
|---|---|---|---|---|---|---|---|---|---|
| 0.85-0.89 | Train | 19 | -0.1917 | -1.70 | 14 | -0.1535 | -1.24 | -0.0382 | -0.23 |
| 0.85-0.89 | Test | 337 | -0.0165 | -0.67 | 248 | -0.0408 | -1.64 | +0.0243 | +0.63 |
| 0.85-0.89 | Holdout | 58 | +0.0180 | +0.44 | 56 | +0.0891 | +2.72 | -0.0711 | -1.43 |
| 0.85-0.89 | Test + holdout | 395 | -0.0114 | -0.53 | 304 | -0.0169 | -0.81 | +0.0054 | +0.16 |
| 0.90-0.95 | Train | 26 | -0.0402 | -0.63 | 27 | +0.0389 | +0.96 | -0.0790 | -1.08 |
| 0.90-0.95 | Test | 526 | -0.0448 | -2.07 | 264 | -0.0633 | -2.64 | +0.0186 | +0.56 |
| 0.90-0.95 | Holdout | 109 | -0.0265 | -0.80 | 97 | -0.0274 | -0.84 | +0.0009 | +0.02 |
| 0.90-0.95 | Test + holdout | 635 | -0.0416 | -2.22 | 361 | -0.0537 | -2.73 | +0.0120 | +0.43 |

The 0.90-0.95 band loses on both sides in both splits. The 0.85-0.89 band is closer to break-even, with no stable side preference.

### 5.3 By sport (both bands, every quote)

| Sport | Split | DOM n | DOM profit | t | NON n | NON profit | t | DOM minus NON | t |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB | Train | 15 | -0.3597 | -2.72 | 22 | +0.0127 | +0.21 | -0.3724 | -2.61 |
| NCAAB | Test | 242 | -0.0150 | -0.61 | 244 | -0.0640 | -2.32 | +0.0490 | +1.26 |
| NCAAB | Holdout | 140 | -0.0301 | -0.88 | 135 | +0.0134 | +0.53 | -0.0435 | -0.97 |
| NCAAB | Test + holdout | 382 | -0.0205 | -1.03 | 379 | -0.0364 | -1.81 | +0.0159 | +0.53 |
| NCAAF | Train | 30 | +0.0236 | +0.40 | 19 | -0.0726 | -0.62 | +0.0962 | +0.97 |
| NCAAF | Test | 621 | -0.0410 | -1.43 | 268 | -0.0419 | -1.40 | +0.0009 | +0.02 |
| NCAAF | Holdout | 0 | | | 0 | | | | |
| NBA | Holdout only | 10 | +0.0909 | n/a | 13 | +0.0814 | n/a | +0.0095 | n/a |
| NFL | Holdout only | 17 | +0.0854 | n/a | 5 | -0.1081 | n/a | +0.1936 | n/a |
| NHL | | 0 | | | 0 | | | | |

- NCAAF has no rows of any kind in the holdout period, so no NCAAF cell can meet a two-split bar.
- NBA and NFL: 3 games each, all in the holdout. NBA went 10 of 10 on DOM and 13 of 13 on NON; NFL 17 of 17 and 4 of 5. The ledger prints t-stats of +11 to +56 for these cells because a cell with no misses has almost no variance. Those t-stats mean nothing; three games is three observations.
- NCAAB train (15 and 22 legs, 37 games, nearly all wide quotes) points strongly the wrong way (-0.372, t -2.61). I give it no weight in either direction.

Sport by band, difference only: NCAAB 0.85-0.89 test +0.0950 (t +1.85), holdout -0.1085 (t -2.04); NCAAB 0.90-0.95 test +0.0184 (t +0.42), holdout -0.0052 (t -0.09); NCAAF 0.85-0.89 test -0.0174 (t -0.30); NCAAF 0.90-0.95 test +0.0231 (t +0.48).

### 5.4 Leg sub-types (all sports, every quote)

| Leg type | Test n | Test profit | t | Holdout n | Holdout profit | t | Test + holdout | t |
|---|---|---|---|---|---|---|---|---|
| YES, dominant team wins by N+ | 426 | -0.0319 | -1.32 | 61 | -0.0078 | -0.18 | -0.0289 | -1.32 |
| NO, non-dominant team wins by N+ | 437 | -0.0355 | -1.30 | 106 | -0.0129 | -0.37 | -0.0311 | -1.35 |
| NO, dominant team wins by N+ (the NON leg) | 512 | -0.0524 | -2.56 | 153 | +0.0152 | +0.65 | -0.0369 | -2.20 |
| YES sub-type minus NON | 426 / 512 | +0.0205 | +0.61 | 61 / 153 | -0.0231 | -0.46 | +0.0080 | +0.27 |
| NO sub-type minus NON | 437 / 512 | +0.0169 | +0.48 | 106 / 153 | -0.0282 | -0.65 | +0.0057 | +0.20 |

The two dominant-side sub-types are indistinguishable from each other and from the non-dominant leg.

### 5.5 Robustness of the headline difference

| Variant | Test | t | Holdout | t | Test + holdout | t |
|---|---|---|---|---|---|---|
| Every quote (headline) | +0.0187 | +0.59 | -0.0263 | -0.67 | +0.0068 | +0.26 |
| Tight quotes only (5c or less) | +0.0171 | +0.45 | -0.0267 | -0.67 | +0.0039 | +0.13 |
| Dominance from moneyline YES rows only | +0.0143 | +0.45 | -0.0282 | -0.70 | +0.0030 | +0.11 |
| One equal-weight record per game and side | +0.0326 | +1.16 | -0.0132 | -0.29 | +0.0220 | +0.92 |
| Dominant moneyline ask 0.85-0.89 | -0.0166 | -0.38 | -0.0464 | -0.81 | -0.0257 | -0.71 |
| Dominant moneyline ask 0.90-0.95 | +0.0478 | +1.06 | -0.0075 | -0.13 | +0.0345 | +0.91 |

Every version is inside one standard error or so of zero, and every version is negative in the holdout.

## 6. Total results

The brief asks "whether Total NO legs differ". Totals have no team side, so I tested three readings: Total NO in dominant-side games against Total NO in all other games; Total NO against Total YES inside dominant-side games; and Total NO by how strong the dominant moneyline is.

### 6.1 Pooled

| Group | Split | n | Hit | Avg ask | Profit | t |
|---|---|---|---|---|---|---|
| Total NO, dominant-side games, all sports | Train | 35 | 0.886 | 0.901 | -0.0213 | -0.38 |
| | Test | 839 | 0.892 | 0.903 | -0.0173 | -1.13 |
| | Holdout | 270 | 0.900 | 0.905 | -0.0106 | -0.32 |
| | Test + holdout | 1,109 | 0.894 | 0.903 | -0.0157 | -1.11 |
| Total NO, all other games, all sports | Test | 6,071 | 0.885 | 0.904 | -0.0244 | -3.65 |
| | Holdout | 2,602 | 0.899 | 0.905 | -0.0121 | -1.11 |
| | Test + holdout | 8,673 | 0.889 | 0.904 | -0.0207 | -3.68 |
| Total YES, dominant-side games, all sports | Test | 779 | 0.892 | 0.906 | -0.0192 | -1.03 |
| | Holdout | 264 | 0.879 | 0.905 | -0.0319 | -1.08 |
| | Test + holdout | 1,043 | 0.889 | 0.905 | -0.0224 | -1.48 |

| Difference | Train | t | Test | t | Holdout | t | Test + holdout | t |
|---|---|---|---|---|---|---|---|---|
| Total NO: dominant-side games minus other games, NCAAB + NCAAF (headline) | +0.0378 | +0.57 | +0.0141 | +0.80 | -0.0039 | -0.10 | +0.0095 | +0.59 |
| Same, all sports | +0.0378 | +0.57 | +0.0071 | +0.43 | +0.0015 | +0.04 | +0.0050 | +0.33 |
| Same, tight quotes, NCAAB + NCAAF | +0.0388 | +0.64 | +0.0051 | +0.27 | -0.0134 | -0.31 | -0.0001 | -0.01 |
| Total NO minus Total YES inside dominant-side games, all sports | +0.0594 | +0.62 | +0.0019 | +0.08 | +0.0213 | +0.44 | +0.0067 | +0.32 |
| Total NO: dominant ask 0.90-0.95 games minus 0.85-0.89 games | -0.0677 | -0.62 | -0.0135 | -0.45 | -0.0136 | -0.24 | -0.0136 | -0.51 |

Pooled 95% interval for the headline Total difference: -0.022 to +0.041.

### 6.2 By sport and by ask band (Total NO, every quote)

| Cell | Split | In dominant-side games: n | Profit | t | Other games: n | Profit | t | Difference | t |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB | Test | 495 | +0.0032 | +0.14 | 2,558 | -0.0318 | -3.00 | +0.0350 | +1.36 |
| NCAAB | Holdout | 247 | -0.0198 | -0.51 | 1,584 | -0.0159 | -1.12 | -0.0039 | -0.10 |
| NCAAF | Train | 26 | +0.0067 | +0.12 | 80 | -0.0447 | -0.70 | +0.0514 | +0.71 |
| NCAAF | Test | 344 | -0.0469 | -1.84 | 1,907 | -0.0310 | -2.79 | -0.0159 | -0.57 |
| NBA | Holdout | 13 | +0.0952 | n/a | 760 | +0.0013 | +0.06 | +0.0940 | n/a |
| NFL | Holdout | 10 | +0.0777 | n/a | 101 | -0.0123 | -0.25 | +0.0901 | n/a |
| Ask 0.85-0.89, all sports | Test | 364 | -0.0258 | -1.21 | 2,470 | -0.0261 | -2.98 | +0.0002 | +0.01 |
| Ask 0.85-0.89, all sports | Holdout | 94 | +0.0051 | +0.12 | 965 | -0.0080 | -0.52 | +0.0131 | +0.28 |
| Ask 0.90-0.95, all sports | Test | 475 | -0.0108 | -0.76 | 3,601 | -0.0233 | -3.42 | +0.0124 | +0.80 |
| Ask 0.90-0.95, all sports | Holdout | 176 | -0.0190 | -0.62 | 1,637 | -0.0146 | -1.46 | -0.0045 | -0.14 |

- NBA: 13 Total NO legs in 3 dominant-side games, all 13 hit. The ledger shows t of +4.7 on the difference; it is three games with no misses and carries no weight. There is no NBA test-split data in the dominant-side universe at all.
- NFL: 10 Total NO legs in 3 dominant-side games, same caveat.
- NHL has no moneyline rows, so NHL Total NO legs (the tail-total boosters) are untested here. This brief says nothing about them.

## 7. Baselines: every 85-95c game leg in the file

| Leg class | Quotes | Test n | Test profit | t | Holdout n | Holdout profit | t | Test + holdout | t |
|---|---|---|---|---|---|---|---|---|---|
| Spread, every game | all | 11,246 | -0.0282 | -5.71 | 3,796 | -0.0202 | -2.69 | -0.0262 | -6.31 |
| Spread, every game | tight | 9,583 | -0.0232 | -3.95 | 3,673 | -0.0187 | -2.46 | -0.0220 | -4.74 |
| Total NO, every game | all | 6,910 | -0.0235 | -3.81 | 2,872 | -0.0120 | -1.19 | -0.0202 | -3.86 |
| Total NO, every game | tight | 5,598 | -0.0167 | -2.35 | 2,685 | -0.0106 | -1.07 | -0.0147 | -2.58 |
| Total YES, every game | all | 6,433 | -0.0388 | -4.65 | 2,856 | -0.0214 | -1.77 | -0.0334 | -4.78 |
| Total YES, every game | tight | 5,221 | -0.0245 | -3.39 | 2,684 | -0.0239 | -1.90 | -0.0243 | -3.82 |

Pooled hit rates sit 1 to 3 points under the average ask (Spread 88.4% against 90.4%; Total NO 89.0% against 90.4%; Total YES 87.8% against 90.6%), and the fee adds about 0.6c. The only variants in the whole ledger that pass "same sign and |t| of 2 or more in both test and holdout" are the four Spread baselines, and they pass on the losing side.

## 8. Train-chosen rule

26 cells have at least 20 train legs. The best by train mean:

| Train pick | Train n | Train profit | Test n | Test profit | t | Holdout n | Holdout profit | t |
|---|---|---|---|---|---|---|---|---|
| `T-NO-ML\|ALL\|all\|tight` (Total NO, dominant-side games, tight quotes) | 24 | +0.0399 | 650 | -0.0172 | -0.95 | 256 | -0.0159 | -0.45 |
| `S-NON\|ALL\|hi\|all` (best Spread cell) | 27 | +0.0389 | 264 | -0.0633 | -2.64 | 97 | -0.0274 | -0.84 |
| `S-DOM\|NCAAF\|hi\|all` (best dominant-side Spread cell) | 20 | +0.0244 | 376 | -0.0477 | -1.69 | 0 | | |

The top pick is tied with two cells that hold the same 24 NCAAF legs (`T-NO-ML|NCAAF|all|tight` and `T-NO-ML|CB+CF|all|tight`). All train picks lose out of sample. With 86 Spread legs and 61 Total legs in train, the train split could not carry a selection step, so the two headline tests, which need no fitting, are the real test.

## 9. Extension E: favourite read from the Spread ladder (outside the brief's definition)

The brief says to skip a game with no moneyline row. Under that rule the NBA, NFL and NHL are close to empty, and those are sports the live tickets use. So I ran one extension that labels a favourite from Kalshi's own Spread rows. It is exploratory, its 114 variants are counted in the ledger, and it does not change how the brief's own tests are judged. The rules were written into `extension.py:8-20` before any extension outcome was read.

Definition, for a leg quoted `q` minutes before the start, using only Spread rows of the same game that are 5c wide or tighter and quoted at or before the leg:
- Rule (i): if exactly one team has an in-band YES row ("team wins by N+" at 0.85-0.95), that team is the favourite (class S2).
- Rule (ii): otherwise each team's anchor is its NO row with the ask closest to 0.90. Both teams need one. The favourite is the team with the deeper anchor rung (larger N); on equal N, the lower anchor ask. `gap` = favourite N minus the other N. Class S1 when the gap is at or above the sport's median gap (NBA 9, NCAAB 9, NFL 13, NCAAF 14 points; computed from prices only), else S0.
- `strong` = S1 or S2. Leg direction tags are the same as in the main study.

Checks:
- Where both labels exist, the ladder favourite equals the moneyline dominant team on 1,438 of 1,438 Spread legs.
- Coverage: 12,290 of 15,451 Spread legs get a label (9,598 by rule ii, 2,692 by rule i); 3,110 are in games with rows on one team only and 51 are ties. 14,885 of 19,362 Total legs sit in labelled games.
- No NHL game gets a label under these rules, so the NHL remains untested.
- Train has 49 labelled Spread legs, all on the favourite side, so there is no train difference.

### 9.1 Spread legs, dominant (favourite) side minus the other side

| Cell | Split | DOM n | DOM profit | t | NON n | NON profit | t | DOM minus NON | t |
|---|---|---|---|---|---|---|---|---|---|
| All sports, any favourite | Test | 5,301 | -0.0296 | -2.81 | 3,584 | -0.0205 | -2.51 | -0.0091 | -0.61 |
| | Holdout | 1,707 | -0.0210 | -1.74 | 1,649 | -0.0246 | -1.97 | +0.0036 | +0.19 |
| | Test + holdout | 7,008 | -0.0275 | -3.28 | 5,233 | -0.0218 | -3.19 | -0.0057 | -0.49 |
| All sports, strong favourite | Test | 3,504 | -0.0290 | -2.61 | 2,244 | -0.0248 | -2.47 | -0.0042 | -0.25 |
| | Holdout | 1,079 | -0.0141 | -1.00 | 1,022 | -0.0287 | -1.84 | +0.0146 | +0.66 |
| | Test + holdout | 4,583 | -0.0255 | -2.85 | 3,266 | -0.0260 | -3.08 | +0.0005 | +0.04 |
| NBA, any favourite | Test | 978 | -0.0328 | -1.43 | 1,041 | -0.0338 | -1.65 | +0.0011 | +0.03 |
| | Holdout | 580 | -0.0466 | -1.80 | 625 | -0.0212 | -0.82 | -0.0254 | -0.64 |
| | Test + holdout | 1,558 | -0.0379 | -2.24 | 1,666 | -0.0291 | -1.90 | -0.0088 | -0.37 |
| NBA, strong favourite | Test | 594 | -0.0380 | -1.38 | 646 | -0.0365 | -1.49 | -0.0015 | -0.04 |
| | Holdout | 302 | -0.0351 | -1.09 | 330 | -0.0139 | -0.39 | -0.0213 | -0.42 |
| NFL, any favourite | Holdout only | 190 | -0.0212 | -0.44 | 89 | +0.0220 | +0.56 | -0.0432 | -0.65 |
| NCAAB, any favourite | Test | 1,455 | -0.0458 | -3.37 | 1,300 | -0.0148 | -1.51 | -0.0309 | -1.85 |
| | Holdout | 937 | -0.0051 | -0.44 | 935 | -0.0313 | -2.36 | +0.0262 | +1.42 |
| NCAAF, any favourite | Test only | 2,868 | -0.0203 | -1.51 | 1,243 | -0.0152 | -1.09 | -0.0051 | -0.25 |
| Ask 0.85-0.89, all sports | Test + holdout | 2,842 | -0.0307 | -2.80 | 2,314 | -0.0208 | -2.47 | -0.0099 | -0.66 |
| Ask 0.90-0.95, all sports | Test + holdout | 4,166 | -0.0253 | -3.27 | 2,919 | -0.0225 | -3.16 | -0.0028 | -0.25 |

The pooled difference has an SE of $0.0116 (2,599 games, 78 dates), so the 95% interval is -$0.028 to +$0.017. That rules out a dominant-side advantage of 2c per $1 or more. No extension difference cell reaches |t| of 2 in any split. Both sides lose at the ask in every sport that has data.

### 9.2 Total NO legs, strong-favourite games minus weak-favourite games

| Sport | Test strong n / weak n | Difference | t | Holdout strong n / weak n | Difference | t | Test + holdout | t |
|---|---|---|---|---|---|---|---|---|
| All sports | 3,326 / 1,833 | -0.0077 | -0.50 | 1,521 / 899 | +0.0111 | +0.48 | -0.0018 | -0.14 |
| NBA | 827 / 498 | -0.0484 | -1.51 | 370 / 339 | +0.0331 | +0.78 | -0.0192 | -0.73 |
| NCAAB | 1,655 / 821 | +0.0307 | +1.36 | 1,090 / 516 | -0.0027 | -0.10 | +0.0177 | +1.03 |
| NCAAF | 844 / 514 | -0.0336 | -1.25 | none | | | -0.0336 | -1.25 |
| NFL | none | | | 61 / 44 | +0.1127 | +1.14 | +0.1127 | +1.14 |

Total NO legs do not differ by how lopsided the game is, in any sport with data.

## 10. Multiple-testing tally

- Under the brief's definition, 392 variants and 1,568 variant-by-split cells were computed; the extension adds 114 variants and 456 cells. All 506 are in section 15 and in `CLA-366_scripts/out/ledger_long.csv` and `out_ext/ledger_long.csv`. The counts in the next four bullets are for the 392; the last bullet covers the extension.
- 216 variants have a usable t-stat in both test and holdout. Same sign with |t| of 2 or more in both: 4, all baselines, all negative. With |t| of 3 or more in both: 0. Positive mean in both: 0 of the mean-type variants.
- Test split, cells with at least 30 games: 52 of 176 mean cells have |t| of 2 or more, every one negative; 2 of 108 difference cells do (both are Total YES contrasts in NCAAF, not part of the question, and NCAAF has no holdout to confirm them).
- Holdout split: the cells with large positive t-stats are the NBA and NFL cells built on 3 games each with almost no misses, plus the non-dominant 0.85-0.89 Spread cell, which is 49 NCAAB legs out of 56 (48 of those 49 hit). The same NCAAB cell went 91 of 113 in test.
- Sign agreement between test and holdout among difference variants: Spread dominant minus non-dominant 2 agree, 15 disagree; the sub-type differences 0 agree, 8 disagree; Total NO dominant minus other 4 agree, 14 disagree.
- Extension: no difference cell has |t| of 2 or more in test (26 cells) or holdout (26 cells). The mean cells that do (22 in test, 5 in holdout) are all negative.

For the program's multiple-testing ledger: **506 versions tested (392 under the brief's definition, 114 in the extension), 0 nominated.** I did not edit the central ledger (this brief is read-only outside the report).

## 11. Verified facts, hypotheses, and what I could not verify

Verified in this session by running code:
- File hash and row count; one quote per ticker and side; complementary outcomes on the 16 two-sided tickers.
- The leg-direction parse agrees with the file's `team` field on all 4,488 rows where that field is filled.
- No game has moneyline rows that mark both teams as dominant.
- The spread-ladder favourite agrees with the moneyline dominant team on all 1,438 Spread legs that carry both labels.
- All figures in this report come from `analyze.py`, `extension.py`, `summarize.py` and `bigcells.py` outputs; unit tests pass.
- A second run of `analyze.py` reproduced `ledger_long.csv` byte for byte (`out_check/` against `out/`, compared with `cmp`).

Interpretation, not proven:
- "The market already prices dominance on alt lines." The data are consistent with it (no difference, both sides lose at the ask by about the same amount as the whole band). Under the brief's definition the test is weak; the extension narrows the interval to about plus or minus 2c per $1.

Could not verify:
- `outcome_hit` against independent scores. No score source was joined.
- Whether each quoted ask had size behind it. The file has no depth, and wide quotes include empty books.
- The exact half-point meaning of the number in a Spread or Total ticker. It does not affect results because outcomes are supplied.
- Whether `quote_minutes_before_start` uses the true start time. Nothing in the file allows a check.
- Why the train period is so thin. The file has about 500 game-leg rows per month before October 2026 and 18,533 in November 2026, so coverage is uneven by construction.
- Four moneyline rows in three NCAAB games and one Spread row could not be matched to a team because the game code is malformed or ambiguous (`NCAAB:25NOV19L`, `NCAAB:25NOV19LMDDUQ`, `NCAAB:25NOV21NIULCHI`, `NCAAB:26NOV11MASSLMASS`). They were skipped.

## 12. Limitations

1. **The price band defines the universe.** A dominant side is visible only when the favourite's moneyline ask is 0.85-0.95. Heavier favourites (over 0.95) and lighter ones (under 0.85) have no moneyline row and fall into "other games". So the Total contrast compares "favourite priced 85-95c" against a mixed remainder, which is not a clean dominant-versus-balanced contrast. The 164 Total legs excluded by the as-of rule also sit in the remainder (under 1% of it).
2. **Power.** Under the brief's definition the pooled SE of the Spread difference is $0.0265, so only a gap of roughly $0.07 per $1 or more would have been detected reliably. The extension brings the SE down to $0.0116. What both rule out is a usable profit: the upper 95% bound on dominant-side Spread legs is about +$0.007 under the brief's definition and negative in the extension.
3. **Sport coverage.** Under the brief's definition the by-sport answer is really NCAAB (test and holdout) and NCAAF (test only); NBA and NFL have 3 games each. The extension adds the NBA (test and holdout) and the NFL (holdout only). The NHL is untested either way.
4. **Train is close to empty**, so "choose rules on train" had no real content here.
5. **Fee.** The brief's unrounded fee was used. Kalshi rounding would make every number slightly worse, which does not change a KILL.
6. **Single contracts at the ask only.** Nothing here prices parlay tickets, where the quote differs from the product of leg asks.
7. **16 holdout dates** in the dominant-side universe; date-clustered SEs on so few clusters are themselves noisy.

## 13. Verdict and what follows

**KILL.** Neither headline test passes (Spread difference: test t +0.59, holdout t -0.67, opposite signs; Total NO difference: test t +0.80, holdout t -0.10, opposite signs). No exploratory cell reaches |t| of 3 in both splits. No leg class has a positive after-fee mean in both splits. The train-chosen picks lose. The spread-ladder extension, with about seven times the legs and NBA coverage, agrees.

What this means for ticket building: on Kalshi alt-spread legs priced 85-95c, taking the dominant team's side neither helps nor hurts expected value after price. It is fine as a correlation or conviction choice, and it is not a source of edge. I do not recommend a forward paper test of this idea.

The one gap left is the NHL, where neither definition labels a game. Closing it would need a file that carries the moneyline at all prices, and it should be judged on new games only. Given the null everywhere else, I would not prioritise it.

## 14. Files and reproduction

All under `research/claude_architect/reports/CLA-366_scripts/`:

| File | Purpose |
|---|---|
| `cla366_lib.py` | Hash check, parsing, dominant-side rule, clustered statistics |
| `analyze.py` | Pre-declared variants and decision rule; writes `out/` |
| `extension.py` | Extension E (spread-ladder favourite); writes `out_ext/` including `label_checks.json` |
| `summarize.py` | Decision-rule tallies, train-chosen rule, data checks |
| `bigcells.py` | Cells with absolute t of 2 or more, by cluster count |
| `view.py` | Prints any ledger rows by variant prefix, with SEs by game and by date |
| `explore_structure.py`, `profile.py` | Structure checks that read no outcomes; data profile |
| `test_cla366.py` | 14 unit tests |
| `build_report.py`, `report_body.md` | Assemble this report (body plus generated ledger) |
| `out/ledger_long.csv`, `out/ledger.json` | Every cell with n, mean, SE by game, SE by date, larger SE, t, games, dates, hit rate, average ask |
| `out/ledger_wide.md`, `out_ext/ledger_wide.md` | The two tables in section 15 |
| `out/legs_tagged.jsonl` | Stage file: 34,812 Spread and Total legs with direction tags (public quotes only) |

```bash
D=/workspace/master-betting/research/claude_architect/reports/CLA-366_scripts
F=/workspace/master-betting/research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl
python3 -I $D/test_cla366.py
python3 -I $D/analyze.py $F $D/out
python3 -I $D/extension.py $F $D/out_ext
python3 -I $D/summarize.py $F $D/out
python3 -I $D/view.py $D/out "S-DIFF|ALL" --detail
```

## 15. Full variant ledger

How to read it:
- One row per variant; four split blocks (train, test, holdout, and `oos` = test + holdout pooled).
- Mean is profit per $1 contract after the fee. For difference rows, n is shown as group A / group B and the mean is A minus B.
- t uses the larger of the game-clustered and date-clustered SE. Both SEs are in `out/ledger_long.csv`.
- Variant id fields, separated by `|` (escaped in the table source so it renders): family, sport, ask band (`lo` 0.85-0.89, `hi` 0.90-0.95), quote filter, then any extra tag (`ml=` dominant moneyline ask band, `yesdef` YES-rows-only dominance, `gameEW` one equal-weight record per game).
- Extension ids start with `E-` and end with `fav=any` or `fav=strong`; they are in the second table.
- Empty cells have no legs. A t-stat on a cell with fewer than about 30 games, or with no misses, is not meaningful (see sections 5.3 and 6.2).

### 15.1 Variants under the brief's definition (392)

