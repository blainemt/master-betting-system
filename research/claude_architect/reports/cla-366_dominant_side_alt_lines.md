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

| # | variant id | rule | train n | train mean | train t | test n | test mean | test t | holdout n | holdout mean | holdout t | oos n | oos mean | oos t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `B-SP-every\|all` | Spread legs, every game, quotes=all | 408 | -0.0507 | -1.72 | 11246 | -0.0282 | -5.71 | 3796 | -0.0202 | -2.69 | 15042 | -0.0262 | -6.31 |
| 2 | `B-SP-noML\|all` | Spread legs, games with no as-of ML row, quotes=all | 322 | -0.0463 | -1.72 | 9871 | -0.0265 | -5.06 | 3476 | -0.0222 | -2.77 | 13347 | -0.0254 | -5.76 |
| 3 | `B-TOT-NO-every\|all` | Total NO legs, every game, quotes=all | 160 | -0.0509 | -1.27 | 6910 | -0.0235 | -3.81 | 2872 | -0.0120 | -1.19 | 9782 | -0.0202 | -3.86 |
| 4 | `B-TOT-YES-every\|all` | Total YES legs, every game, quotes=all | 131 | -0.0585 | -1.52 | 6433 | -0.0388 | -4.65 | 2856 | -0.0214 | -1.77 | 9289 | -0.0334 | -4.78 |
| 5 | `B-SP-every\|tight` | Spread legs, every game, quotes=tight | 178 | -0.0126 | -0.26 | 9583 | -0.0232 | -3.95 | 3673 | -0.0187 | -2.46 | 13256 | -0.0220 | -4.74 |
| 6 | `B-SP-noML\|tight` | Spread legs, games with no as-of ML row, quotes=tight | 139 | -0.0122 | -0.27 | 8445 | -0.0219 | -3.74 | 3366 | -0.0208 | -2.56 | 11811 | -0.0216 | -4.54 |
| 7 | `B-TOT-NO-every\|tight` | Total NO legs, every game, quotes=tight | 89 | +0.0116 | +0.41 | 5598 | -0.0167 | -2.35 | 2685 | -0.0106 | -1.07 | 8283 | -0.0147 | -2.58 |
| 8 | `B-TOT-YES-every\|tight` | Total YES legs, every game, quotes=tight | 71 | +0.0267 | +0.86 | 5221 | -0.0245 | -3.39 | 2684 | -0.0239 | -1.90 | 7905 | -0.0243 | -3.82 |
| 9 | `S-DOM\|ALL\|all\|all` | Spread legs backing the dominant team; sport=ALL band=all quotes=all | 45 | -0.1041 | -1.48 | 863 | -0.0337 | -1.55 | 167 | -0.0111 | -0.37 | 1030 | -0.0301 | -1.60 |
| 10 | `S-NON\|ALL\|all\|all` | Spread legs backing the non-dominant team; sport=ALL band=all quotes=all | 41 | -0.0268 | -0.53 | 512 | -0.0524 | -2.56 | 153 | +0.0152 | +0.65 | 665 | -0.0369 | -2.20 |
| 11 | `S-DIFF\|ALL\|all\|all` | DOM minus NON; sport=ALL band=all quotes=all | 45/41 | -0.0773 | -0.99 | 863/512 | +0.0187 | +0.59 | 167/153 | -0.0263 | -0.67 | 1030/665 | +0.0068 | +0.26 |
| 12 | `S-DOM\|ALL\|all\|tight` | Spread legs backing the dominant team; sport=ALL band=all quotes=tight | 26 | +0.0114 | +0.17 | 738 | -0.0269 | -1.12 | 162 | -0.0084 | -0.28 | 900 | -0.0236 | -1.15 |
| 13 | `S-NON\|ALL\|all\|tight` | Spread legs backing the non-dominant team; sport=ALL band=all quotes=tight | 13 | -0.0652 | -0.58 | 400 | -0.0441 | -1.95 | 145 | +0.0182 | +0.77 | 545 | -0.0275 | -1.54 |
| 14 | `S-DIFF\|ALL\|all\|tight` | DOM minus NON; sport=ALL band=all quotes=tight | 26/13 | +0.0766 | +0.68 | 738/400 | +0.0171 | +0.45 | 162/145 | -0.0267 | -0.67 | 900/545 | +0.0039 | +0.13 |
| 15 | `S-DOM\|ALL\|lo\|all` | Spread legs backing the dominant team; sport=ALL band=lo quotes=all | 19 | -0.1917 | -1.70 | 337 | -0.0165 | -0.67 | 58 | +0.0180 | +0.44 | 395 | -0.0114 | -0.53 |
| 16 | `S-NON\|ALL\|lo\|all` | Spread legs backing the non-dominant team; sport=ALL band=lo quotes=all | 14 | -0.1535 | -1.24 | 248 | -0.0408 | -1.64 | 56 | +0.0891 | +2.72 | 304 | -0.0169 | -0.81 |
| 17 | `S-DIFF\|ALL\|lo\|all` | DOM minus NON; sport=ALL band=lo quotes=all | 19/14 | -0.0382 | -0.23 | 337/248 | +0.0243 | +0.63 | 58/56 | -0.0711 | -1.43 | 395/304 | +0.0054 | +0.16 |
| 18 | `S-DOM\|ALL\|lo\|tight` | Spread legs backing the dominant team; sport=ALL band=lo quotes=tight | 8 | -0.0065 | -0.05 | 293 | -0.0023 | -0.08 | 55 | +0.0121 | +0.29 | 348 | +0.0000 | +0.00 |
| 19 | `S-NON\|ALL\|lo\|tight` | Spread legs backing the non-dominant team; sport=ALL band=lo quotes=tight | 3 | -0.2049 | -0.63 | 202 | -0.0476 | -1.66 | 53 | +0.0874 | +2.54 | 255 | -0.0195 | -0.78 |
| 20 | `S-DIFF\|ALL\|lo\|tight` | DOM minus NON; sport=ALL band=lo quotes=tight | 8/3 | +0.1985 | +0.65 | 293/202 | +0.0453 | +0.94 | 55/53 | -0.0753 | -1.44 | 348/255 | +0.0195 | +0.48 |
| 21 | `S-DOM\|ALL\|hi\|all` | Spread legs backing the dominant team; sport=ALL band=hi quotes=all | 26 | -0.0402 | -0.63 | 526 | -0.0448 | -2.07 | 109 | -0.0265 | -0.80 | 635 | -0.0416 | -2.22 |
| 22 | `S-NON\|ALL\|hi\|all` | Spread legs backing the non-dominant team; sport=ALL band=hi quotes=all | 27 | +0.0389 | +0.96 | 264 | -0.0633 | -2.64 | 97 | -0.0274 | -0.84 | 361 | -0.0537 | -2.73 |
| 23 | `S-DIFF\|ALL\|hi\|all` | DOM minus NON; sport=ALL band=hi quotes=all | 26/27 | -0.0790 | -1.08 | 526/264 | +0.0186 | +0.56 | 109/97 | +0.0009 | +0.02 | 635/361 | +0.0120 | +0.43 |
| 24 | `S-DOM\|ALL\|hi\|tight` | Spread legs backing the dominant team; sport=ALL band=hi quotes=tight | 18 | +0.0193 | +0.35 | 445 | -0.0432 | -1.81 | 107 | -0.0190 | -0.57 | 552 | -0.0385 | -1.90 |
| 25 | `S-NON\|ALL\|hi\|tight` | Spread legs backing the non-dominant team; sport=ALL band=hi quotes=tight | 10 | -0.0233 | -0.21 | 198 | -0.0405 | -1.66 | 92 | -0.0216 | -0.66 | 290 | -0.0345 | -1.76 |
| 26 | `S-DIFF\|ALL\|hi\|tight` | DOM minus NON; sport=ALL band=hi quotes=tight | 18/10 | +0.0426 | +0.36 | 445/198 | -0.0027 | -0.08 | 107/92 | +0.0026 | +0.05 | 552/290 | -0.0040 | -0.14 |
| 27 | `S-DOM\|NCAAB\|all\|all` | Spread legs backing the dominant team; sport=NCAAB band=all quotes=all | 15 | -0.3597 | -2.72 | 242 | -0.0150 | -0.61 | 140 | -0.0301 | -0.88 | 382 | -0.0205 | -1.03 |
| 28 | `S-NON\|NCAAB\|all\|all` | Spread legs backing the non-dominant team; sport=NCAAB band=all quotes=all | 22 | +0.0127 | +0.21 | 244 | -0.0640 | -2.32 | 135 | +0.0134 | +0.53 | 379 | -0.0364 | -1.81 |
| 29 | `S-DIFF\|NCAAB\|all\|all` | DOM minus NON; sport=NCAAB band=all quotes=all | 15/22 | -0.3724 | -2.61 | 242/244 | +0.0490 | +1.26 | 140/135 | -0.0435 | -0.97 | 382/379 | +0.0159 | +0.53 |
| 30 | `S-DOM\|NCAAB\|all\|tight` | Spread legs backing the dominant team; sport=NCAAB band=all quotes=tight | 0 |  |  | 222 | -0.0144 | -0.59 | 135 | -0.0276 | -0.79 | 357 | -0.0194 | -0.97 |
| 31 | `S-NON\|NCAAB\|all\|tight` | Spread legs backing the non-dominant team; sport=NCAAB band=all quotes=tight | 2 | +0.0985 | +4.17 | 229 | -0.0596 | -2.12 | 127 | +0.0167 | +0.65 | 356 | -0.0323 | -1.58 |
| 32 | `S-DIFF\|NCAAB\|all\|tight` | DOM minus NON; sport=NCAAB band=all quotes=tight | 0/2 |  |  | 222/229 | +0.0451 | +1.15 | 135/127 | -0.0444 | -0.98 | 357/356 | +0.0129 | +0.43 |
| 33 | `S-DOM\|NCAAB\|lo\|all` | Spread legs backing the dominant team; sport=NCAAB band=lo quotes=all | 9 | -0.4292 | -2.47 | 92 | +0.0215 | +0.69 | 48 | -0.0033 | -0.07 | 140 | +0.0130 | +0.50 |
| 34 | `S-NON\|NCAAB\|lo\|all` | Spread legs backing the non-dominant team; sport=NCAAB band=lo quotes=all | 11 | -0.0494 | -0.41 | 113 | -0.0735 | -1.88 | 49 | +0.1052 | +5.16 | 162 | -0.0195 | -0.68 |
| 35 | `S-DIFF\|NCAAB\|lo\|all` | DOM minus NON; sport=NCAAB band=lo quotes=all | 9/11 | -0.3799 | -1.85 | 92/113 | +0.0950 | +1.85 | 48/49 | -0.1085 | -2.04 | 140/162 | +0.0325 | +0.81 |
| 36 | `S-DOM\|NCAAB\|lo\|tight` | Spread legs backing the dominant team; sport=NCAAB band=lo quotes=tight | 0 |  |  | 88 | +0.0171 | +0.53 | 45 | -0.0119 | -0.23 | 133 | +0.0073 | +0.27 |
| 37 | `S-NON\|NCAAB\|lo\|tight` | Spread legs backing the non-dominant team; sport=NCAAB band=lo quotes=tight | 1 | +0.1221 |  | 110 | -0.0789 | -1.97 | 46 | +0.1043 | +4.80 | 156 | -0.0249 | -0.84 |
| 38 | `S-DIFF\|NCAAB\|lo\|tight` | DOM minus NON; sport=NCAAB band=lo quotes=tight | 0/1 |  |  | 88/110 | +0.0961 | +1.81 | 45/46 | -0.1161 | -2.06 | 133/156 | +0.0322 | +0.77 |
| 39 | `S-DOM\|NCAAB\|hi\|all` | Spread legs backing the dominant team; sport=NCAAB band=hi quotes=all | 6 | -0.2553 | -1.19 | 150 | -0.0374 | -1.31 | 92 | -0.0440 | -1.15 | 242 | -0.0399 | -1.76 |
| 40 | `S-NON\|NCAAB\|hi\|all` | Spread legs backing the non-dominant team; sport=NCAAB band=hi quotes=all | 11 | +0.0749 | +16.36 | 131 | -0.0557 | -1.82 | 86 | -0.0389 | -1.08 | 217 | -0.0491 | -2.12 |
| 41 | `S-DIFF\|NCAAB\|hi\|all` | DOM minus NON; sport=NCAAB band=hi quotes=all | 6/11 | -0.3302 | -1.63 | 150/131 | +0.0184 | +0.42 | 92/86 | -0.0052 | -0.09 | 242/217 | +0.0091 | +0.27 |
| 42 | `S-DOM\|NCAAB\|hi\|tight` | Spread legs backing the dominant team; sport=NCAAB band=hi quotes=tight | 0 |  |  | 134 | -0.0352 | -1.22 | 90 | -0.0355 | -0.89 | 224 | -0.0353 | -1.52 |
| 43 | `S-NON\|NCAAB\|hi\|tight` | Spread legs backing the non-dominant team; sport=NCAAB band=hi quotes=tight | 1 | +0.0748 |  | 119 | -0.0416 | -1.44 | 81 | -0.0330 | -0.90 | 200 | -0.0381 | -1.68 |
| 44 | `S-DIFF\|NCAAB\|hi\|tight` | DOM minus NON; sport=NCAAB band=hi quotes=tight | 0/1 |  |  | 134/119 | +0.0065 | +0.15 | 90/81 | -0.0025 | -0.04 | 224/200 | +0.0028 | +0.09 |
| 45 | `S-DOM\|NCAAF\|all\|all` | Spread legs backing the dominant team; sport=NCAAF band=all quotes=all | 30 | +0.0236 | +0.40 | 621 | -0.0410 | -1.43 | 0 |  |  | 621 | -0.0410 | -1.43 |
| 46 | `S-NON\|NCAAF\|all\|all` | Spread legs backing the non-dominant team; sport=NCAAF band=all quotes=all | 19 | -0.0726 | -0.62 | 268 | -0.0419 | -1.40 | 0 |  |  | 268 | -0.0419 | -1.40 |
| 47 | `S-DIFF\|NCAAF\|all\|all` | DOM minus NON; sport=NCAAF band=all quotes=all | 30/19 | +0.0962 | +0.97 | 621/268 | +0.0009 | +0.02 | 0 |  |  | 621/268 | +0.0009 | +0.02 |
| 48 | `S-DOM\|NCAAF\|all\|tight` | Spread legs backing the dominant team; sport=NCAAF band=all quotes=tight | 26 | +0.0114 | +0.17 | 516 | -0.0323 | -0.96 | 0 |  |  | 516 | -0.0323 | -0.96 |
| 49 | `S-NON\|NCAAF\|all\|tight` | Spread legs backing the non-dominant team; sport=NCAAF band=all quotes=tight | 11 | -0.0949 | -0.68 | 171 | -0.0234 | -0.59 | 0 |  |  | 171 | -0.0234 | -0.59 |
| 50 | `S-DIFF\|NCAAF\|all\|tight` | DOM minus NON; sport=NCAAF band=all quotes=tight | 26/11 | +0.1063 | +0.84 | 516/171 | -0.0090 | -0.13 | 0 |  |  | 516/171 | -0.0090 | -0.13 |
| 51 | `S-DOM\|NCAAF\|lo\|all` | Spread legs backing the dominant team; sport=NCAAF band=lo quotes=all | 10 | +0.0221 | +0.23 | 245 | -0.0308 | -0.89 | 0 |  |  | 245 | -0.0308 | -0.89 |
| 52 | `S-NON\|NCAAF\|lo\|all` | Spread legs backing the non-dominant team; sport=NCAAF band=lo quotes=all | 3 | -0.5351 | -1.63 | 135 | -0.0134 | -0.43 | 0 |  |  | 135 | -0.0134 | -0.43 |
| 53 | `S-DIFF\|NCAAF\|lo\|all` | DOM minus NON; sport=NCAAF band=lo quotes=all | 10/3 | +0.5572 | +1.85 | 245/135 | -0.0174 | -0.30 | 0 |  |  | 245/135 | -0.0174 | -0.30 |
| 54 | `S-DOM\|NCAAF\|lo\|tight` | Spread legs backing the dominant team; sport=NCAAF band=lo quotes=tight | 8 | -0.0065 | -0.05 | 205 | -0.0106 | -0.24 | 0 |  |  | 205 | -0.0106 | -0.24 |
| 55 | `S-NON\|NCAAF\|lo\|tight` | Spread legs backing the non-dominant team; sport=NCAAF band=lo quotes=tight | 2 | -0.3684 | -0.75 | 92 | -0.0101 | -0.22 | 0 |  |  | 92 | -0.0101 | -0.22 |
| 56 | `S-DIFF\|NCAAF\|lo\|tight` | DOM minus NON; sport=NCAAF band=lo quotes=tight | 8/2 | +0.3620 | +0.94 | 205/92 | -0.0005 | -0.01 | 0 |  |  | 205/92 | -0.0005 | -0.01 |
| 57 | `S-DOM\|NCAAF\|hi\|all` | Spread legs backing the dominant team; sport=NCAAF band=hi quotes=all | 20 | +0.0244 | +0.50 | 376 | -0.0477 | -1.69 | 0 |  |  | 376 | -0.0477 | -1.69 |
| 58 | `S-NON\|NCAAF\|hi\|all` | Spread legs backing the non-dominant team; sport=NCAAF band=hi quotes=all | 16 | +0.0141 | +0.18 | 133 | -0.0708 | -1.89 | 0 |  |  | 133 | -0.0708 | -1.89 |
| 59 | `S-DIFF\|NCAAF\|hi\|all` | DOM minus NON; sport=NCAAF band=hi quotes=all | 20/16 | +0.0103 | +0.12 | 376/133 | +0.0231 | +0.48 | 0 |  |  | 376/133 | +0.0231 | +0.48 |
| 60 | `S-DOM\|NCAAF\|hi\|tight` | Spread legs backing the dominant team; sport=NCAAF band=hi quotes=tight | 18 | +0.0193 | +0.35 | 311 | -0.0467 | -1.44 | 0 |  |  | 311 | -0.0467 | -1.44 |
| 61 | `S-NON\|NCAAF\|hi\|tight` | Spread legs backing the non-dominant team; sport=NCAAF band=hi quotes=tight | 9 | -0.0342 | -0.26 | 79 | -0.0388 | -0.90 | 0 |  |  | 79 | -0.0388 | -0.90 |
| 62 | `S-DIFF\|NCAAF\|hi\|tight` | DOM minus NON; sport=NCAAF band=hi quotes=tight | 18/9 | +0.0535 | +0.41 | 311/79 | -0.0078 | -0.13 | 0 |  |  | 311/79 | -0.0078 | -0.13 |
| 63 | `S-DOM\|NBA\|all\|all` | Spread legs backing the dominant team; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 10 | +0.0909 | +11.19 | 10 | +0.0909 | +11.19 |
| 64 | `S-NON\|NBA\|all\|all` | Spread legs backing the non-dominant team; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 13 | +0.0814 | +56.38 | 13 | +0.0814 | +56.38 |
| 65 | `S-DIFF\|NBA\|all\|all` | DOM minus NON; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 10/13 | +0.0095 | +1.02 | 10/13 | +0.0095 | +1.02 |
| 66 | `S-DOM\|NBA\|all\|tight` | Spread legs backing the dominant team; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 10 | +0.0909 | +11.19 | 10 | +0.0909 | +11.19 |
| 67 | `S-NON\|NBA\|all\|tight` | Spread legs backing the non-dominant team; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 13 | +0.0814 | +56.38 | 13 | +0.0814 | +56.38 |
| 68 | `S-DIFF\|NBA\|all\|tight` | DOM minus NON; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 10/13 | +0.0095 | +1.02 | 10/13 | +0.0095 | +1.02 |
| 69 | `S-DOM\|NBA\|lo\|all` | Spread legs backing the dominant team; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 5 | +0.1145 | +18.89 | 5 | +0.1145 | +18.89 |
| 70 | `S-NON\|NBA\|lo\|all` | Spread legs backing the non-dominant team; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 4 | +0.1221 | +25.71 | 4 | +0.1221 | +25.71 |
| 71 | `S-DIFF\|NBA\|lo\|all` | DOM minus NON; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 5/4 | -0.0076 | -2.16 | 5/4 | -0.0076 | -2.16 |
| 72 | `S-DOM\|NBA\|lo\|tight` | Spread legs backing the dominant team; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 5 | +0.1145 | +18.89 | 5 | +0.1145 | +18.89 |
| 73 | `S-NON\|NBA\|lo\|tight` | Spread legs backing the non-dominant team; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 4 | +0.1221 | +25.71 | 4 | +0.1221 | +25.71 |
| 74 | `S-DIFF\|NBA\|lo\|tight` | DOM minus NON; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 5/4 | -0.0076 | -2.16 | 5/4 | -0.0076 | -2.16 |
| 75 | `S-DOM\|NBA\|hi\|all` | Spread legs backing the dominant team; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 5 | +0.0673 | +6.88 | 5 | +0.0673 | +6.88 |
| 76 | `S-NON\|NBA\|hi\|all` | Spread legs backing the non-dominant team; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 9 | +0.0634 | +10.99 | 9 | +0.0634 | +10.99 |
| 77 | `S-DIFF\|NBA\|hi\|all` | DOM minus NON; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 5/9 | +0.0040 | +0.28 | 5/9 | +0.0040 | +0.28 |
| 78 | `S-DOM\|NBA\|hi\|tight` | Spread legs backing the dominant team; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 5 | +0.0673 | +6.88 | 5 | +0.0673 | +6.88 |
| 79 | `S-NON\|NBA\|hi\|tight` | Spread legs backing the non-dominant team; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 9 | +0.0634 | +10.99 | 9 | +0.0634 | +10.99 |
| 80 | `S-DIFF\|NBA\|hi\|tight` | DOM minus NON; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 5/9 | +0.0040 | +0.28 | 5/9 | +0.0040 | +0.28 |
| 81 | `S-DOM\|NFL\|all\|all` | Spread legs backing the dominant team; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 17 | +0.0854 | +23.60 | 17 | +0.0854 | +23.60 |
| 82 | `S-NON\|NFL\|all\|all` | Spread legs backing the non-dominant team; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 5 | -0.1081 | -0.59 | 5 | -0.1081 | -0.59 |
| 83 | `S-DIFF\|NFL\|all\|all` | DOM minus NON; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 17/5 | +0.1936 | +1.03 | 17/5 | +0.1936 | +1.03 |
| 84 | `S-DOM\|NFL\|all\|tight` | Spread legs backing the dominant team; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 17 | +0.0854 | +23.60 | 17 | +0.0854 | +23.60 |
| 85 | `S-NON\|NFL\|all\|tight` | Spread legs backing the non-dominant team; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 5 | -0.1081 | -0.59 | 5 | -0.1081 | -0.59 |
| 86 | `S-DIFF\|NFL\|all\|tight` | DOM minus NON; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 17/5 | +0.1936 | +1.03 | 17/5 | +0.1936 | +1.03 |
| 87 | `S-DOM\|NFL\|lo\|all` | Spread legs backing the dominant team; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 5 | +0.1259 | +24.13 | 5 | +0.1259 | +24.13 |
| 88 | `S-NON\|NFL\|lo\|all` | Spread legs backing the non-dominant team; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3 | -0.2176 | -0.66 | 3 | -0.2176 | -0.66 |
| 89 | `S-DIFF\|NFL\|lo\|all` | DOM minus NON; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 5/3 | +0.3434 | +1.03 | 5/3 | +0.3434 | +1.03 |
| 90 | `S-DOM\|NFL\|lo\|tight` | Spread legs backing the dominant team; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 5 | +0.1259 | +24.13 | 5 | +0.1259 | +24.13 |
| 91 | `S-NON\|NFL\|lo\|tight` | Spread legs backing the non-dominant team; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3 | -0.2176 | -0.66 | 3 | -0.2176 | -0.66 |
| 92 | `S-DIFF\|NFL\|lo\|tight` | DOM minus NON; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 5/3 | +0.3434 | +1.03 | 5/3 | +0.3434 | +1.03 |
| 93 | `S-DOM\|NFL\|hi\|all` | Spread legs backing the dominant team; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 12 | +0.0686 | +24.24 | 12 | +0.0686 | +24.24 |
| 94 | `S-NON\|NFL\|hi\|all` | Spread legs backing the non-dominant team; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 2 | +0.0561 |  | 2 | +0.0561 |  |
| 95 | `S-DIFF\|NFL\|hi\|all` | DOM minus NON; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 12/2 | +0.0125 | +4.43 | 12/2 | +0.0125 | +4.43 |
| 96 | `S-DOM\|NFL\|hi\|tight` | Spread legs backing the dominant team; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 12 | +0.0686 | +24.24 | 12 | +0.0686 | +24.24 |
| 97 | `S-NON\|NFL\|hi\|tight` | Spread legs backing the non-dominant team; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 2 | +0.0561 |  | 2 | +0.0561 |  |
| 98 | `S-DIFF\|NFL\|hi\|tight` | DOM minus NON; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 12/2 | +0.0125 | +4.43 | 12/2 | +0.0125 | +4.43 |
| 99 | `S-DOMyes\|ALL\|all\|all` | YES on dominant team wins by N+; sport=ALL band=all quotes=all | 27 | -0.1522 | -1.66 | 426 | -0.0319 | -1.32 | 61 | -0.0078 | -0.18 | 487 | -0.0289 | -1.32 |
| 100 | `S-DOMno\|ALL\|all\|all` | NO on non-dominant team wins by N+; sport=ALL band=all quotes=all | 18 | -0.0321 | -0.42 | 437 | -0.0355 | -1.30 | 106 | -0.0129 | -0.37 | 543 | -0.0311 | -1.35 |
| 101 | `S-DIFFyes\|ALL\|all\|all` | DOM YES minus NON; sport=ALL band=all quotes=all | 27/41 | -0.1254 | -1.26 | 426/512 | +0.0205 | +0.61 | 61/153 | -0.0231 | -0.46 | 487/665 | +0.0080 | +0.27 |
| 102 | `S-DIFFno\|ALL\|all\|all` | DOM NO minus NON; sport=ALL band=all quotes=all | 18/41 | -0.0053 | -0.06 | 437/512 | +0.0169 | +0.48 | 106/153 | -0.0282 | -0.65 | 543/665 | +0.0057 | +0.20 |
| 103 | `S-DOMyes\|ALL\|all\|tight` | YES on dominant team wins by N+; sport=ALL band=all quotes=tight | 13 | +0.0212 | +0.29 | 330 | -0.0194 | -0.71 | 57 | +0.0009 | +0.02 | 387 | -0.0164 | -0.68 |
| 104 | `S-DOMno\|ALL\|all\|tight` | NO on non-dominant team wins by N+; sport=ALL band=all quotes=tight | 13 | +0.0016 | +0.02 | 408 | -0.0330 | -1.15 | 105 | -0.0135 | -0.38 | 513 | -0.0290 | -1.21 |
| 105 | `S-DIFFyes\|ALL\|all\|tight` | DOM YES minus NON; sport=ALL band=all quotes=tight | 13/13 | +0.0864 | +0.70 | 330/400 | +0.0247 | +0.66 | 57/145 | -0.0173 | -0.34 | 387/545 | +0.0111 | +0.35 |
| 106 | `S-DIFFno\|ALL\|all\|tight` | DOM NO minus NON; sport=ALL band=all quotes=tight | 13/13 | +0.0668 | +0.54 | 408/400 | +0.0110 | +0.27 | 105/145 | -0.0317 | -0.72 | 513/545 | -0.0015 | -0.05 |
| 107 | `S-DOMyes\|NCAAB\|all\|all` | YES on dominant team wins by N+; sport=NCAAB band=all quotes=all | 12 | -0.3881 | -2.59 | 137 | +0.0032 | +0.11 | 50 | -0.0336 | -0.67 | 187 | -0.0066 | -0.26 |
| 108 | `S-DOMno\|NCAAB\|all\|all` | NO on non-dominant team wins by N+; sport=NCAAB band=all quotes=all | 3 | -0.2459 | -0.73 | 105 | -0.0388 | -1.22 | 90 | -0.0281 | -0.69 | 195 | -0.0339 | -1.34 |
| 109 | `S-DIFFyes\|NCAAB\|all\|all` | DOM YES minus NON; sport=NCAAB band=all quotes=all | 12/22 | -0.4009 | -2.55 | 137/244 | +0.0672 | +1.56 | 50/135 | -0.0470 | -0.81 | 187/379 | +0.0298 | +0.87 |
| 110 | `S-DIFFno\|NCAAB\|all\|all` | DOM NO minus NON; sport=NCAAB band=all quotes=all | 3/22 | -0.2587 | -0.91 | 105/244 | +0.0252 | +0.58 | 90/135 | -0.0415 | -0.84 | 195/379 | +0.0025 | +0.08 |
| 111 | `S-DOMyes\|NCAAB\|all\|tight` | YES on dominant team wins by N+; sport=NCAAB band=all quotes=tight | 0 |  |  | 125 | +0.0031 | +0.11 | 46 | -0.0250 | -0.49 | 171 | -0.0044 | -0.18 |
| 112 | `S-DOMno\|NCAAB\|all\|tight` | NO on non-dominant team wins by N+; sport=NCAAB band=all quotes=tight | 0 |  |  | 97 | -0.0371 | -1.13 | 89 | -0.0290 | -0.70 | 186 | -0.0332 | -1.28 |
| 113 | `S-DIFFyes\|NCAAB\|all\|tight` | DOM YES minus NON; sport=NCAAB band=all quotes=tight | 0/2 |  |  | 125/229 | +0.0627 | +1.50 | 46/127 | -0.0417 | -0.71 | 171/356 | +0.0279 | +0.83 |
| 114 | `S-DIFFno\|NCAAB\|all\|tight` | DOM NO minus NON; sport=NCAAB band=all quotes=tight | 0/2 |  |  | 97/229 | +0.0225 | +0.51 | 89/127 | -0.0457 | -0.91 | 186/356 | -0.0008 | -0.02 |
| 115 | `S-DOMyes\|NCAAF\|all\|all` | YES on dominant team wins by N+; sport=NCAAF band=all quotes=all | 15 | +0.0365 | +0.57 | 289 | -0.0486 | -1.48 | 0 |  |  | 289 | -0.0486 | -1.48 |
| 116 | `S-DOMno\|NCAAF\|all\|all` | NO on non-dominant team wins by N+; sport=NCAAF band=all quotes=all | 15 | +0.0107 | +0.16 | 332 | -0.0345 | -0.99 | 0 |  |  | 332 | -0.0345 | -0.99 |
| 117 | `S-DIFFyes\|NCAAF\|all\|all` | DOM YES minus NON; sport=NCAAF band=all quotes=all | 15/19 | +0.1091 | +1.03 | 289/268 | -0.0067 | -0.14 | 0 |  |  | 289/268 | -0.0067 | -0.14 |
| 118 | `S-DIFFno\|NCAAF\|all\|all` | DOM NO minus NON; sport=NCAAF band=all quotes=all | 15/19 | +0.0833 | +0.80 | 332/268 | +0.0074 | +0.15 | 0 |  |  | 332/268 | +0.0074 | +0.15 |
| 119 | `S-DOMyes\|NCAAF\|all\|tight` | YES on dominant team wins by N+; sport=NCAAF band=all quotes=tight | 13 | +0.0212 | +0.29 | 205 | -0.0331 | -0.82 | 0 |  |  | 205 | -0.0331 | -0.82 |
| 120 | `S-DOMno\|NCAAF\|all\|tight` | NO on non-dominant team wins by N+; sport=NCAAF band=all quotes=tight | 13 | +0.0016 | +0.02 | 311 | -0.0318 | -0.85 | 0 |  |  | 311 | -0.0318 | -0.85 |
| 121 | `S-DIFFyes\|NCAAF\|all\|tight` | DOM YES minus NON; sport=NCAAF band=all quotes=tight | 13/11 | +0.1161 | +0.85 | 205/171 | -0.0098 | -0.15 | 0 |  |  | 205/171 | -0.0098 | -0.15 |
| 122 | `S-DIFFno\|NCAAF\|all\|tight` | DOM NO minus NON; sport=NCAAF band=all quotes=tight | 13/11 | +0.0965 | +0.70 | 311/171 | -0.0084 | -0.12 | 0 |  |  | 311/171 | -0.0084 | -0.12 |
| 123 | `S-DOM\|ALL\|all\|all\|ml=lo` | Spread DOM; all sports, band=all, quotes=all, dominant ML ask band=lo | 15 | -0.1157 | -1.07 | 428 | -0.0347 | -1.07 | 80 | -0.0130 | -0.29 | 508 | -0.0313 | -1.11 |
| 124 | `S-NON\|ALL\|all\|all\|ml=lo` | Spread NON; all sports, band=all, quotes=all, dominant ML ask band=lo | 20 | -0.0048 | -0.07 | 231 | -0.0181 | -0.69 | 74 | +0.0335 | +1.04 | 305 | -0.0056 | -0.27 |
| 125 | `S-DIFF\|ALL\|all\|all\|ml=lo` | DOM minus NON; all sports, band=all, quotes=all, dominant ML ask band=lo | 15/20 | -0.1109 | -0.89 | 428/231 | -0.0166 | -0.38 | 80/74 | -0.0464 | -0.81 | 508/305 | -0.0257 | -0.71 |
| 126 | `S-DOM\|ALL\|all\|all\|ml=hi` | Spread DOM; all sports, band=all, quotes=all, dominant ML ask band=hi | 30 | -0.0984 | -1.21 | 435 | -0.0328 | -1.13 | 87 | -0.0093 | -0.24 | 522 | -0.0289 | -1.15 |
| 127 | `S-NON\|ALL\|all\|all\|ml=hi` | Spread NON; all sports, band=all, quotes=all, dominant ML ask band=hi | 21 | -0.0477 | -0.60 | 281 | -0.0806 | -2.66 | 79 | -0.0019 | -0.05 | 360 | -0.0633 | -2.52 |
| 128 | `S-DIFF\|ALL\|all\|all\|ml=hi` | DOM minus NON; all sports, band=all, quotes=all, dominant ML ask band=hi | 30/21 | -0.0506 | -0.45 | 435/281 | +0.0478 | +1.06 | 87/79 | -0.0075 | -0.13 | 522/360 | +0.0345 | +0.91 |
| 129 | `S-DOM\|ALL\|all\|all\|yesdef` | Spread DOM, dominance from ML YES rows only; all sports, band=all, quotes=all | 26 | -0.1751 | -1.85 | 846 | -0.0361 | -1.63 | 162 | -0.0140 | -0.46 | 1008 | -0.0325 | -1.69 |
| 130 | `S-NON\|ALL\|all\|all\|yesdef` | Spread NON, dominance from ML YES rows only; all sports, band=all, quotes=all | 30 | +0.0016 | +0.03 | 505 | -0.0504 | -2.46 | 151 | +0.0142 | +0.60 | 656 | -0.0355 | -2.12 |
| 131 | `S-DIFF\|ALL\|all\|all\|yesdef` | DOM minus NON, dominance from ML YES rows only | 26/30 | -0.1767 | -1.75 | 846/505 | +0.0143 | +0.45 | 162/151 | -0.0282 | -0.70 | 1008/656 | +0.0030 | +0.11 |
| 132 | `S-DOM\|ALL\|all\|all\|gameEW` | Spread DOM, one equal-weight record per game; quotes=all | 45 | -0.1041 | -1.48 | 330 | -0.0275 | -1.63 | 93 | -0.0223 | -0.71 | 423 | -0.0264 | -1.77 |
| 133 | `S-NON\|ALL\|all\|all\|gameEW` | Spread NON, one equal-weight record per game; quotes=all | 41 | -0.0268 | -0.53 | 317 | -0.0601 | -3.01 | 95 | -0.0091 | -0.31 | 412 | -0.0483 | -2.87 |
| 134 | `S-DIFF\|ALL\|all\|all\|gameEW` | DOM minus NON, one equal-weight record per game and side; quotes=all | 45/41 | -0.0773 | -0.99 | 330/317 | +0.0326 | +1.16 | 93/95 | -0.0132 | -0.29 | 423/412 | +0.0220 | +0.92 |
| 135 | `S-DOM\|ALL\|all\|tight\|gameEW` | Spread DOM, one equal-weight record per game; quotes=tight | 26 | +0.0114 | +0.17 | 281 | -0.0207 | -1.14 | 91 | -0.0146 | -0.48 | 372 | -0.0192 | -1.23 |
| 136 | `S-NON\|ALL\|all\|tight\|gameEW` | Spread NON, one equal-weight record per game; quotes=tight | 13 | -0.0652 | -0.58 | 262 | -0.0472 | -2.21 | 91 | -0.0021 | -0.07 | 353 | -0.0356 | -2.03 |
| 137 | `S-DIFF\|ALL\|all\|tight\|gameEW` | DOM minus NON, one equal-weight record per game and side; quotes=tight | 26/13 | +0.0766 | +0.68 | 281/262 | +0.0265 | +0.89 | 91/91 | -0.0125 | -0.28 | 372/353 | +0.0164 | +0.66 |
| 138 | `T-NO-ML\|ALL\|all\|all` | Total NO legs in games with a dominant side; sport=ALL band=all quotes=all | 35 | -0.0213 | -0.38 | 839 | -0.0173 | -1.13 | 270 | -0.0106 | -0.32 | 1109 | -0.0157 | -1.11 |
| 139 | `T-YES-ML\|ALL\|all\|all` | Total YES legs in games with a dominant side; sport=ALL band=all quotes=all | 26 | -0.0807 | -1.03 | 779 | -0.0192 | -1.03 | 264 | -0.0319 | -1.08 | 1043 | -0.0224 | -1.48 |
| 140 | `T-NOvYES-ML\|ALL\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=ALL band=all quotes=all | 35/26 | +0.0594 | +0.62 | 839/779 | +0.0019 | +0.08 | 270/264 | +0.0213 | +0.44 | 1109/1043 | +0.0067 | +0.32 |
| 141 | `T-NO-ref\|ALL\|all\|all` | Total NO legs in games with no as-of ML row; sport=ALL band=all quotes=all | 125 | -0.0591 | -1.30 | 6071 | -0.0244 | -3.65 | 2602 | -0.0121 | -1.11 | 8673 | -0.0207 | -3.68 |
| 142 | `T-NOdiff\|ALL\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=ALL band=all quotes=all | 35/125 | +0.0378 | +0.57 | 839/6071 | +0.0071 | +0.43 | 270/2602 | +0.0015 | +0.04 | 1109/8673 | +0.0050 | +0.33 |
| 143 | `T-YES-ref\|ALL\|all\|all` | Total YES legs in games with no as-of ML row; sport=ALL band=all quotes=all | 105 | -0.0529 | -1.22 | 5654 | -0.0415 | -5.02 | 2592 | -0.0204 | -1.68 | 8246 | -0.0348 | -4.96 |
| 144 | `T-YESdiff\|ALL\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=ALL band=all quotes=all | 26/105 | -0.0278 | -0.33 | 779/5654 | +0.0223 | +1.28 | 264/2592 | -0.0115 | -0.37 | 1043/8246 | +0.0124 | +0.83 |
| 145 | `T-NO-ML\|ALL\|all\|tight` | Total NO legs in games with a dominant side; sport=ALL band=all quotes=tight | 24 | +0.0399 | +0.82 | 650 | -0.0172 | -0.95 | 256 | -0.0159 | -0.45 | 906 | -0.0169 | -1.04 |
| 146 | `T-YES-ML\|ALL\|all\|tight` | Total YES legs in games with a dominant side; sport=ALL band=all quotes=tight | 13 | +0.0306 | +0.34 | 595 | -0.0088 | -0.37 | 248 | -0.0274 | -0.91 | 843 | -0.0143 | -0.77 |
| 147 | `T-NOvYES-ML\|ALL\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=ALL band=all quotes=tight | 24/13 | +0.0093 | +0.11 | 650/595 | -0.0085 | -0.28 | 256/248 | +0.0115 | +0.23 | 906/843 | -0.0026 | -0.10 |
| 148 | `T-NO-ref\|ALL\|all\|tight` | Total NO legs in games with no as-of ML row; sport=ALL band=all quotes=tight | 65 | +0.0011 | +0.03 | 4948 | -0.0166 | -2.27 | 2429 | -0.0100 | -0.89 | 7377 | -0.0145 | -2.40 |
| 149 | `T-NOdiff\|ALL\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=ALL band=all quotes=tight | 24/65 | +0.0388 | +0.64 | 650/4948 | -0.0006 | -0.03 | 256/2429 | -0.0059 | -0.15 | 906/7377 | -0.0024 | -0.14 |
| 150 | `T-YES-ref\|ALL\|all\|tight` | Total YES legs in games with no as-of ML row; sport=ALL band=all quotes=tight | 58 | +0.0258 | +0.76 | 4626 | -0.0265 | -3.40 | 2436 | -0.0235 | -1.87 | 7062 | -0.0255 | -3.99 |
| 151 | `T-YESdiff\|ALL\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=ALL band=all quotes=tight | 13/58 | +0.0049 | +0.05 | 595/4626 | +0.0177 | +0.77 | 248/2436 | -0.0039 | -0.12 | 843/7062 | +0.0112 | +0.64 |
| 152 | `T-NO-ML\|ALL\|lo\|all` | Total NO legs in games with a dominant side; sport=ALL band=lo quotes=all | 13 | -0.0303 | -0.29 | 364 | -0.0258 | -1.21 | 94 | +0.0051 | +0.12 | 458 | -0.0195 | -1.01 |
| 153 | `T-YES-ML\|ALL\|lo\|all` | Total YES legs in games with a dominant side; sport=ALL band=lo quotes=all | 16 | -0.1202 | -1.08 | 292 | -0.0161 | -0.61 | 100 | -0.0474 | -1.18 | 392 | -0.0241 | -1.13 |
| 154 | `T-NOvYES-ML\|ALL\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=ALL band=lo quotes=all | 13/16 | +0.0899 | +0.59 | 364/292 | -0.0097 | -0.27 | 94/100 | +0.0525 | +0.81 | 458/392 | +0.0046 | +0.15 |
| 155 | `T-NO-ref\|ALL\|lo\|all` | Total NO legs in games with no as-of ML row; sport=ALL band=lo quotes=all | 64 | -0.0480 | -0.98 | 2470 | -0.0261 | -2.98 | 965 | -0.0080 | -0.52 | 3435 | -0.0210 | -2.86 |
| 156 | `T-NOdiff\|ALL\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=ALL band=lo quotes=all | 13/64 | +0.0177 | +0.16 | 364/2470 | +0.0002 | +0.01 | 94/965 | +0.0131 | +0.28 | 458/3435 | +0.0015 | +0.07 |
| 157 | `T-YES-ref\|ALL\|lo\|all` | Total YES legs in games with no as-of ML row; sport=ALL band=lo quotes=all | 53 | -0.0076 | -0.16 | 2130 | -0.0475 | -4.44 | 978 | -0.0225 | -1.49 | 3108 | -0.0396 | -4.40 |
| 158 | `T-YESdiff\|ALL\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=ALL band=lo quotes=all | 16/53 | -0.1126 | -0.95 | 292/2130 | +0.0314 | +1.27 | 100/978 | -0.0249 | -0.59 | 392/3108 | +0.0155 | +0.77 |
| 159 | `T-NO-ML\|ALL\|lo\|tight` | Total NO legs in games with a dominant side; sport=ALL band=lo quotes=tight | 5 | +0.1164 | +13.10 | 280 | -0.0336 | -1.35 | 90 | -0.0005 | -0.01 | 370 | -0.0255 | -1.17 |
| 160 | `T-YES-ML\|ALL\|lo\|tight` | Total YES legs in games with a dominant side; sport=ALL band=lo quotes=tight | 7 | -0.0153 | -0.09 | 228 | -0.0056 | -0.16 | 95 | -0.0456 | -1.10 | 323 | -0.0174 | -0.65 |
| 161 | `T-NOvYES-ML\|ALL\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=ALL band=lo quotes=tight | 5/7 | +0.1318 | +0.78 | 280/228 | -0.0279 | -0.62 | 90/95 | +0.0451 | +0.67 | 370/323 | -0.0081 | -0.22 |
| 162 | `T-NO-ref\|ALL\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=ALL band=lo quotes=tight | 25 | -0.0428 | -0.57 | 2016 | -0.0182 | -1.92 | 907 | -0.0029 | -0.18 | 2923 | -0.0134 | -1.72 |
| 163 | `T-NOdiff\|ALL\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=ALL band=lo quotes=tight | 5/25 | +0.1593 | +2.13 | 280/2016 | -0.0154 | -0.60 | 90/907 | +0.0023 | +0.05 | 370/2923 | -0.0121 | -0.54 |
| 164 | `T-YES-ref\|ALL\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=ALL band=lo quotes=tight | 26 | +0.0822 | +2.06 | 1821 | -0.0286 | -2.96 | 919 | -0.0276 | -1.78 | 2740 | -0.0282 | -3.52 |
| 165 | `T-YESdiff\|ALL\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=ALL band=lo quotes=tight | 7/26 | -0.0975 | -0.60 | 228/1821 | +0.0229 | +0.68 | 95/919 | -0.0180 | -0.42 | 323/2740 | +0.0108 | +0.42 |
| 166 | `T-NO-ML\|ALL\|hi\|all` | Total NO legs in games with a dominant side; sport=ALL band=hi quotes=all | 22 | -0.0160 | -0.23 | 475 | -0.0108 | -0.76 | 176 | -0.0190 | -0.62 | 651 | -0.0130 | -1.02 |
| 167 | `T-YES-ML\|ALL\|hi\|all` | Total YES legs in games with a dominant side; sport=ALL band=hi quotes=all | 10 | -0.0176 | -0.16 | 487 | -0.0211 | -1.28 | 164 | -0.0224 | -0.83 | 651 | -0.0214 | -1.59 |
| 168 | `T-NOvYES-ML\|ALL\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=ALL band=hi quotes=all | 22/10 | +0.0016 | +0.01 | 475/487 | +0.0103 | +0.47 | 176/164 | +0.0034 | +0.08 | 651/651 | +0.0084 | +0.43 |
| 169 | `T-NO-ref\|ALL\|hi\|all` | Total NO legs in games with no as-of ML row; sport=ALL band=hi quotes=all | 61 | -0.0708 | -0.96 | 3601 | -0.0233 | -3.42 | 1637 | -0.0146 | -1.46 | 5238 | -0.0206 | -3.72 |
| 170 | `T-NOdiff\|ALL\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=ALL band=hi quotes=all | 22/61 | +0.0548 | +0.57 | 475/3601 | +0.0124 | +0.80 | 176/1637 | -0.0045 | -0.14 | 651/5238 | +0.0075 | +0.53 |
| 171 | `T-YES-ref\|ALL\|hi\|all` | Total YES legs in games with no as-of ML row; sport=ALL band=hi quotes=all | 52 | -0.0991 | -1.66 | 3524 | -0.0378 | -4.80 | 1614 | -0.0191 | -1.63 | 5138 | -0.0319 | -4.78 |
| 172 | `T-YESdiff\|ALL\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=ALL band=hi quotes=all | 10/52 | +0.0815 | +0.73 | 487/3524 | +0.0168 | +0.99 | 164/1614 | -0.0034 | -0.12 | 651/5138 | +0.0105 | +0.72 |
| 173 | `T-NO-ML\|ALL\|hi\|tight` | Total NO legs in games with a dominant side; sport=ALL band=hi quotes=tight | 19 | +0.0198 | +0.34 | 370 | -0.0049 | -0.30 | 166 | -0.0242 | -0.75 | 536 | -0.0109 | -0.73 |
| 174 | `T-YES-ML\|ALL\|hi\|tight` | Total YES legs in games with a dominant side; sport=ALL band=hi quotes=tight | 6 | +0.0843 | +17.32 | 367 | -0.0107 | -0.54 | 153 | -0.0161 | -0.58 | 520 | -0.0123 | -0.79 |
| 175 | `T-NOvYES-ML\|ALL\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=ALL band=hi quotes=tight | 19/6 | -0.0645 | -1.11 | 370/367 | +0.0058 | +0.22 | 166/153 | -0.0082 | -0.18 | 536/520 | +0.0014 | +0.06 |
| 176 | `T-NO-ref\|ALL\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=ALL band=hi quotes=tight | 40 | +0.0286 | +0.83 | 2932 | -0.0155 | -2.14 | 1522 | -0.0143 | -1.36 | 4454 | -0.0151 | -2.57 |
| 177 | `T-NOdiff\|ALL\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=ALL band=hi quotes=tight | 19/40 | -0.0089 | -0.14 | 370/2932 | +0.0107 | +0.62 | 166/1522 | -0.0099 | -0.28 | 536/4454 | +0.0042 | +0.27 |
| 178 | `T-YES-ref\|ALL\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=ALL band=hi quotes=tight | 32 | -0.0201 | -0.39 | 2805 | -0.0252 | -3.09 | 1517 | -0.0211 | -1.70 | 4322 | -0.0237 | -3.58 |
| 179 | `T-YESdiff\|ALL\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=ALL band=hi quotes=tight | 6/32 | +0.1043 | +2.01 | 367/2805 | +0.0145 | +0.72 | 153/1517 | +0.0050 | +0.17 | 520/4322 | +0.0114 | +0.72 |
| 180 | `T-NO-ML\|CB+CF\|all\|all` | Total NO legs in games with a dominant side; sport=CB+CF band=all quotes=all | 35 | -0.0213 | -0.38 | 839 | -0.0173 | -1.13 | 247 | -0.0198 | -0.51 | 1086 | -0.0179 | -1.22 |
| 181 | `T-YES-ML\|CB+CF\|all\|all` | Total YES legs in games with a dominant side; sport=CB+CF band=all quotes=all | 26 | -0.0807 | -1.03 | 779 | -0.0192 | -1.03 | 242 | -0.0431 | -1.35 | 1021 | -0.0249 | -1.63 |
| 182 | `T-NOvYES-ML\|CB+CF\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=all quotes=all | 35/26 | +0.0594 | +0.62 | 839/779 | +0.0019 | +0.08 | 247/242 | +0.0233 | +0.45 | 1086/1021 | +0.0070 | +0.32 |
| 183 | `T-NO-ref\|CB+CF\|all\|all` | Total NO legs in games with no as-of ML row; sport=CB+CF band=all quotes=all | 125 | -0.0591 | -1.30 | 4465 | -0.0315 | -3.62 | 1584 | -0.0159 | -1.12 | 6049 | -0.0274 | -3.69 |
| 184 | `T-NOdiff\|CB+CF\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=all quotes=all | 35/125 | +0.0378 | +0.57 | 839/4465 | +0.0141 | +0.80 | 247/1584 | -0.0039 | -0.10 | 1086/6049 | +0.0095 | +0.59 |
| 185 | `T-YES-ref\|CB+CF\|all\|all` | Total YES legs in games with no as-of ML row; sport=CB+CF band=all quotes=all | 105 | -0.0529 | -1.22 | 4123 | -0.0463 | -4.70 | 1601 | -0.0181 | -1.52 | 5724 | -0.0384 | -4.82 |
| 186 | `T-YESdiff\|CB+CF\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=all quotes=all | 26/105 | -0.0278 | -0.33 | 779/4123 | +0.0271 | +1.39 | 242/1601 | -0.0250 | -0.74 | 1021/5724 | +0.0136 | +0.86 |
| 187 | `T-NO-ML\|CB+CF\|all\|tight` | Total NO legs in games with a dominant side; sport=CB+CF band=all quotes=tight | 24 | +0.0399 | +0.82 | 650 | -0.0172 | -0.95 | 233 | -0.0261 | -0.64 | 883 | -0.0196 | -1.15 |
| 188 | `T-YES-ML\|CB+CF\|all\|tight` | Total YES legs in games with a dominant side; sport=CB+CF band=all quotes=tight | 13 | +0.0306 | +0.34 | 595 | -0.0088 | -0.37 | 226 | -0.0389 | -1.19 | 821 | -0.0171 | -0.91 |
| 189 | `T-NOvYES-ML\|CB+CF\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=all quotes=tight | 24/13 | +0.0093 | +0.11 | 650/595 | -0.0085 | -0.28 | 233/226 | +0.0128 | +0.23 | 883/821 | -0.0025 | -0.10 |
| 190 | `T-NO-ref\|CB+CF\|all\|tight` | Total NO legs in games with no as-of ML row; sport=CB+CF band=all quotes=tight | 65 | +0.0011 | +0.03 | 3342 | -0.0223 | -2.22 | 1411 | -0.0127 | -0.88 | 4753 | -0.0195 | -2.38 |
| 191 | `T-NOdiff\|CB+CF\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=all quotes=tight | 24/65 | +0.0388 | +0.64 | 650/3342 | +0.0051 | +0.27 | 233/1411 | -0.0134 | -0.31 | 883/4753 | -0.0001 | -0.01 |
| 192 | `T-YES-ref\|CB+CF\|all\|tight` | Total YES legs in games with no as-of ML row; sport=CB+CF band=all quotes=tight | 58 | +0.0258 | +0.76 | 3095 | -0.0256 | -3.03 | 1445 | -0.0232 | -1.80 | 4540 | -0.0248 | -3.52 |
| 193 | `T-YESdiff\|CB+CF\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=all quotes=tight | 13/58 | +0.0049 | +0.05 | 595/3095 | +0.0168 | +0.68 | 226/1445 | -0.0157 | -0.45 | 821/4540 | +0.0078 | +0.41 |
| 194 | `T-NO-ML\|CB+CF\|lo\|all` | Total NO legs in games with a dominant side; sport=CB+CF band=lo quotes=all | 13 | -0.0303 | -0.29 | 364 | -0.0258 | -1.21 | 86 | -0.0060 | -0.12 | 450 | -0.0220 | -1.12 |
| 195 | `T-YES-ML\|CB+CF\|lo\|all` | Total YES legs in games with a dominant side; sport=CB+CF band=lo quotes=all | 16 | -0.1202 | -1.08 | 292 | -0.0161 | -0.61 | 90 | -0.0658 | -1.49 | 382 | -0.0278 | -1.29 |
| 196 | `T-NOvYES-ML\|CB+CF\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=lo quotes=all | 13/16 | +0.0899 | +0.59 | 364/292 | -0.0097 | -0.27 | 86/90 | +0.0598 | +0.87 | 450/382 | +0.0058 | +0.18 |
| 197 | `T-NO-ref\|CB+CF\|lo\|all` | Total NO legs in games with no as-of ML row; sport=CB+CF band=lo quotes=all | 64 | -0.0480 | -0.98 | 1925 | -0.0348 | -3.54 | 606 | -0.0050 | -0.27 | 2531 | -0.0276 | -3.19 |
| 198 | `T-NOdiff\|CB+CF\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=lo quotes=all | 13/64 | +0.0177 | +0.16 | 364/1925 | +0.0089 | +0.38 | 86/606 | -0.0011 | -0.02 | 450/2531 | +0.0056 | +0.26 |
| 199 | `T-YES-ref\|CB+CF\|lo\|all` | Total YES legs in games with no as-of ML row; sport=CB+CF band=lo quotes=all | 53 | -0.0076 | -0.16 | 1488 | -0.0563 | -4.08 | 577 | -0.0216 | -1.35 | 2065 | -0.0466 | -4.19 |
| 200 | `T-YESdiff\|CB+CF\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=lo quotes=all | 16/53 | -0.1126 | -0.95 | 292/1488 | +0.0402 | +1.49 | 90/577 | -0.0442 | -0.95 | 382/2065 | +0.0188 | +0.86 |
| 201 | `T-NO-ML\|CB+CF\|lo\|tight` | Total NO legs in games with a dominant side; sport=CB+CF band=lo quotes=tight | 5 | +0.1164 | +13.10 | 280 | -0.0336 | -1.35 | 82 | -0.0127 | -0.24 | 362 | -0.0289 | -1.28 |
| 202 | `T-YES-ML\|CB+CF\|lo\|tight` | Total YES legs in games with a dominant side; sport=CB+CF band=lo quotes=tight | 7 | -0.0153 | -0.09 | 228 | -0.0056 | -0.16 | 85 | -0.0649 | -1.43 | 313 | -0.0217 | -0.79 |
| 203 | `T-NOvYES-ML\|CB+CF\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=lo quotes=tight | 5/7 | +0.1318 | +0.78 | 280/228 | -0.0279 | -0.62 | 82/85 | +0.0522 | +0.72 | 362/313 | -0.0071 | -0.19 |
| 204 | `T-NO-ref\|CB+CF\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=CB+CF band=lo quotes=tight | 25 | -0.0428 | -0.57 | 1471 | -0.0266 | -2.35 | 548 | +0.0038 | +0.20 | 2019 | -0.0184 | -1.92 |
| 205 | `T-NOdiff\|CB+CF\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=lo quotes=tight | 5/25 | +0.1593 | +2.13 | 280/1471 | -0.0069 | -0.26 | 82/548 | -0.0165 | -0.29 | 362/2019 | -0.0105 | -0.43 |
| 206 | `T-YES-ref\|CB+CF\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=CB+CF band=lo quotes=tight | 26 | +0.0822 | +2.06 | 1179 | -0.0294 | -2.25 | 518 | -0.0305 | -1.77 | 1697 | -0.0298 | -2.89 |
| 207 | `T-YESdiff\|CB+CF\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=lo quotes=tight | 7/26 | -0.0975 | -0.60 | 228/1179 | +0.0238 | +0.64 | 85/518 | -0.0344 | -0.71 | 313/1697 | +0.0080 | +0.29 |
| 208 | `T-NO-ML\|CB+CF\|hi\|all` | Total NO legs in games with a dominant side; sport=CB+CF band=hi quotes=all | 22 | -0.0160 | -0.23 | 475 | -0.0108 | -0.76 | 161 | -0.0271 | -0.79 | 636 | -0.0150 | -1.13 |
| 209 | `T-YES-ML\|CB+CF\|hi\|all` | Total YES legs in games with a dominant side; sport=CB+CF band=hi quotes=all | 10 | -0.0176 | -0.16 | 487 | -0.0211 | -1.28 | 152 | -0.0296 | -1.02 | 639 | -0.0231 | -1.69 |
| 210 | `T-NOvYES-ML\|CB+CF\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=hi quotes=all | 22/10 | +0.0016 | +0.01 | 475/487 | +0.0103 | +0.47 | 161/152 | +0.0024 | +0.05 | 636/639 | +0.0082 | +0.41 |
| 211 | `T-NO-ref\|CB+CF\|hi\|all` | Total NO legs in games with no as-of ML row; sport=CB+CF band=hi quotes=all | 61 | -0.0708 | -0.96 | 2540 | -0.0290 | -3.16 | 978 | -0.0226 | -1.68 | 3518 | -0.0272 | -3.59 |
| 212 | `T-NOdiff\|CB+CF\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=hi quotes=all | 22/61 | +0.0548 | +0.57 | 475/2540 | +0.0182 | +1.12 | 161/978 | -0.0045 | -0.13 | 636/3518 | +0.0123 | +0.83 |
| 213 | `T-YES-ref\|CB+CF\|hi\|all` | Total YES legs in games with no as-of ML row; sport=CB+CF band=hi quotes=all | 52 | -0.0991 | -1.66 | 2635 | -0.0407 | -4.63 | 1024 | -0.0161 | -1.36 | 3659 | -0.0338 | -4.75 |
| 214 | `T-YESdiff\|CB+CF\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=hi quotes=all | 10/52 | +0.0815 | +0.73 | 487/2635 | +0.0196 | +1.07 | 152/1024 | -0.0135 | -0.43 | 639/3659 | +0.0107 | +0.71 |
| 215 | `T-NO-ML\|CB+CF\|hi\|tight` | Total NO legs in games with a dominant side; sport=CB+CF band=hi quotes=tight | 19 | +0.0198 | +0.34 | 370 | -0.0049 | -0.30 | 151 | -0.0334 | -0.91 | 521 | -0.0131 | -0.84 |
| 216 | `T-YES-ML\|CB+CF\|hi\|tight` | Total YES legs in games with a dominant side; sport=CB+CF band=hi quotes=tight | 6 | +0.0843 | +17.32 | 367 | -0.0107 | -0.54 | 141 | -0.0232 | -0.77 | 508 | -0.0142 | -0.89 |
| 217 | `T-NOvYES-ML\|CB+CF\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=CB+CF band=hi quotes=tight | 19/6 | -0.0645 | -1.11 | 370/367 | +0.0058 | +0.22 | 151/141 | -0.0102 | -0.20 | 521/508 | +0.0010 | +0.04 |
| 218 | `T-NO-ref\|CB+CF\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=CB+CF band=hi quotes=tight | 40 | +0.0286 | +0.83 | 1871 | -0.0189 | -1.84 | 863 | -0.0232 | -1.61 | 2734 | -0.0203 | -2.46 |
| 219 | `T-NOdiff\|CB+CF\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=CB+CF band=hi quotes=tight | 19/40 | -0.0089 | -0.14 | 370/1871 | +0.0140 | +0.80 | 151/863 | -0.0102 | -0.26 | 521/2734 | +0.0071 | +0.43 |
| 220 | `T-YES-ref\|CB+CF\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=CB+CF band=hi quotes=tight | 32 | -0.0201 | -0.39 | 1916 | -0.0233 | -2.63 | 927 | -0.0191 | -1.49 | 2843 | -0.0219 | -3.01 |
| 221 | `T-YESdiff\|CB+CF\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=CB+CF band=hi quotes=tight | 6/32 | +0.1043 | +2.01 | 367/1916 | +0.0125 | +0.59 | 141/927 | -0.0041 | -0.13 | 508/2843 | +0.0077 | +0.47 |
| 222 | `T-NO-ML\|NCAAB\|all\|all` | Total NO legs in games with a dominant side; sport=NCAAB band=all quotes=all | 9 | -0.1022 | -0.69 | 495 | +0.0032 | +0.14 | 247 | -0.0198 | -0.51 | 742 | -0.0044 | -0.23 |
| 223 | `T-YES-ML\|NCAAB\|all\|all` | Total YES legs in games with a dominant side; sport=NCAAB band=all quotes=all | 9 | -0.1054 | -0.70 | 478 | -0.0243 | -0.85 | 242 | -0.0431 | -1.35 | 720 | -0.0306 | -1.49 |
| 224 | `T-NOvYES-ML\|NCAAB\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=all quotes=all | 9/9 | +0.0031 | +0.02 | 495/478 | +0.0275 | +0.74 | 247/242 | +0.0233 | +0.45 | 742/720 | +0.0262 | +0.87 |
| 225 | `T-NO-ref\|NCAAB\|all\|all` | Total NO legs in games with no as-of ML row; sport=NCAAB band=all quotes=all | 45 | -0.0848 | -1.40 | 2558 | -0.0318 | -3.00 | 1584 | -0.0159 | -1.12 | 4142 | -0.0257 | -3.00 |
| 226 | `T-NOdiff\|NCAAB\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=all quotes=all | 9/45 | -0.0174 | -0.10 | 495/2558 | +0.0350 | +1.36 | 247/1584 | -0.0039 | -0.10 | 742/4142 | +0.0213 | +0.99 |
| 227 | `T-YES-ref\|NCAAB\|all\|all` | Total YES legs in games with no as-of ML row; sport=NCAAB band=all quotes=all | 31 | -0.2065 | -2.39 | 2519 | -0.0314 | -2.33 | 1601 | -0.0181 | -1.52 | 4120 | -0.0262 | -2.82 |
| 228 | `T-YESdiff\|NCAAB\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=all quotes=all | 9/31 | +0.1012 | +0.55 | 478/2519 | +0.0071 | +0.23 | 242/1601 | -0.0250 | -0.74 | 720/4120 | -0.0044 | -0.20 |
| 229 | `T-NO-ML\|NCAAB\|all\|tight` | Total NO legs in games with a dominant side; sport=NCAAB band=all quotes=tight | 0 |  |  | 422 | -0.0038 | -0.16 | 233 | -0.0261 | -0.64 | 655 | -0.0118 | -0.55 |
| 230 | `T-YES-ML\|NCAAB\|all\|tight` | Total YES legs in games with a dominant side; sport=NCAAB band=all quotes=tight | 0 |  |  | 389 | -0.0143 | -0.44 | 226 | -0.0389 | -1.19 | 615 | -0.0233 | -1.04 |
| 231 | `T-NOvYES-ML\|NCAAB\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=all quotes=tight | 0 |  |  | 422/389 | +0.0104 | +0.25 | 233/226 | +0.0128 | +0.23 | 655/615 | +0.0115 | +0.35 |
| 232 | `T-NO-ref\|NCAAB\|all\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAB band=all quotes=tight | 0 |  |  | 2026 | -0.0226 | -2.00 | 1411 | -0.0127 | -0.88 | 3437 | -0.0186 | -2.10 |
| 233 | `T-NOdiff\|NCAAB\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=all quotes=tight | 0 |  |  | 422/2026 | +0.0188 | +0.74 | 233/1411 | -0.0134 | -0.31 | 655/3437 | +0.0068 | +0.30 |
| 234 | `T-YES-ref\|NCAAB\|all\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAB band=all quotes=tight | 0 |  |  | 1988 | -0.0242 | -2.15 | 1445 | -0.0232 | -1.80 | 3433 | -0.0238 | -2.90 |
| 235 | `T-YESdiff\|NCAAB\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=all quotes=tight | 0 |  |  | 389/1988 | +0.0100 | +0.31 | 226/1445 | -0.0157 | -0.45 | 615/3433 | +0.0005 | +0.02 |
| 236 | `T-NO-ML\|NCAAB\|lo\|all` | Total NO legs in games with a dominant side; sport=NCAAB band=lo quotes=all | 6 | -0.0319 | -0.19 | 198 | +0.0095 | +0.34 | 86 | -0.0060 | -0.12 | 284 | +0.0048 | +0.19 |
| 237 | `T-YES-ML\|NCAAB\|lo\|all` | Total YES legs in games with a dominant side; sport=NCAAB band=lo quotes=all | 7 | -0.0140 | -0.10 | 160 | -0.0286 | -0.70 | 90 | -0.0658 | -1.49 | 250 | -0.0420 | -1.46 |
| 238 | `T-NOvYES-ML\|NCAAB\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=lo quotes=all | 6/7 | -0.0179 | -0.09 | 198/160 | +0.0380 | +0.68 | 86/90 | +0.0598 | +0.87 | 284/250 | +0.0467 | +1.10 |
| 239 | `T-NO-ref\|NCAAB\|lo\|all` | Total NO legs in games with no as-of ML row; sport=NCAAB band=lo quotes=all | 34 | -0.0768 | -1.00 | 971 | -0.0328 | -2.37 | 606 | -0.0050 | -0.27 | 1577 | -0.0221 | -2.05 |
| 240 | `T-NOdiff\|NCAAB\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=lo quotes=all | 6/34 | +0.0449 | +0.25 | 198/971 | +0.0423 | +1.31 | 86/606 | -0.0011 | -0.02 | 284/1577 | +0.0269 | +0.98 |
| 241 | `T-YES-ref\|NCAAB\|lo\|all` | Total YES legs in games with no as-of ML row; sport=NCAAB band=lo quotes=all | 25 | -0.1111 | -1.29 | 826 | -0.0320 | -1.76 | 577 | -0.0216 | -1.35 | 1403 | -0.0277 | -2.24 |
| 242 | `T-YESdiff\|NCAAB\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=lo quotes=all | 7/25 | +0.0971 | +0.57 | 160/826 | +0.0034 | +0.08 | 90/577 | -0.0442 | -0.95 | 250/1403 | -0.0143 | -0.50 |
| 243 | `T-NO-ML\|NCAAB\|lo\|tight` | Total NO legs in games with a dominant side; sport=NCAAB band=lo quotes=tight | 0 |  |  | 168 | -0.0040 | -0.13 | 82 | -0.0127 | -0.24 | 250 | -0.0069 | -0.25 |
| 244 | `T-YES-ML\|NCAAB\|lo\|tight` | Total YES legs in games with a dominant side; sport=NCAAB band=lo quotes=tight | 0 |  |  | 140 | -0.0140 | -0.31 | 85 | -0.0649 | -1.43 | 225 | -0.0332 | -1.04 |
| 245 | `T-NOvYES-ML\|NCAAB\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=lo quotes=tight | 0 |  |  | 168/140 | +0.0100 | +0.16 | 82/85 | +0.0522 | +0.72 | 250/225 | +0.0264 | +0.57 |
| 246 | `T-NO-ref\|NCAAB\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAB band=lo quotes=tight | 0 |  |  | 808 | -0.0275 | -1.85 | 548 | +0.0038 | +0.20 | 1356 | -0.0149 | -1.33 |
| 247 | `T-NOdiff\|NCAAB\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=lo quotes=tight | 0 |  |  | 168/808 | +0.0236 | +0.72 | 82/548 | -0.0165 | -0.29 | 250/1356 | +0.0080 | +0.28 |
| 248 | `T-YES-ref\|NCAAB\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAB band=lo quotes=tight | 0 |  |  | 670 | -0.0213 | -1.21 | 518 | -0.0305 | -1.77 | 1188 | -0.0253 | -2.07 |
| 249 | `T-YESdiff\|NCAAB\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=lo quotes=tight | 0 |  |  | 140/670 | +0.0074 | +0.16 | 85/518 | -0.0344 | -0.71 | 225/1188 | -0.0079 | -0.25 |
| 250 | `T-NO-ML\|NCAAB\|hi\|all` | Total NO legs in games with a dominant side; sport=NCAAB band=hi quotes=all | 3 | -0.2428 | -0.73 | 297 | -0.0009 | -0.04 | 161 | -0.0271 | -0.79 | 458 | -0.0102 | -0.55 |
| 251 | `T-YES-ML\|NCAAB\|hi\|all` | Total YES legs in games with a dominant side; sport=NCAAB band=hi quotes=all | 2 | -0.4251 | -0.82 | 318 | -0.0222 | -0.88 | 152 | -0.0296 | -1.02 | 470 | -0.0246 | -1.33 |
| 252 | `T-NOvYES-ML\|NCAAB\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=hi quotes=all | 3/2 | +0.1823 | +0.36 | 297/318 | +0.0212 | +0.66 | 161/152 | +0.0024 | +0.05 | 458/470 | +0.0144 | +0.54 |
| 253 | `T-NO-ref\|NCAAB\|hi\|all` | Total NO legs in games with no as-of ML row; sport=NCAAB band=hi quotes=all | 11 | -0.1095 | -0.90 | 1587 | -0.0312 | -2.84 | 978 | -0.0226 | -1.68 | 2565 | -0.0279 | -3.28 |
| 254 | `T-NOdiff\|NCAAB\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=hi quotes=all | 3/11 | -0.1333 | -0.39 | 297/1587 | +0.0303 | +1.24 | 161/978 | -0.0045 | -0.13 | 458/2565 | +0.0178 | +0.89 |
| 255 | `T-YES-ref\|NCAAB\|hi\|all` | Total YES legs in games with no as-of ML row; sport=NCAAB band=hi quotes=all | 6 | -0.6043 | -2.91 | 1693 | -0.0311 | -2.53 | 1024 | -0.0161 | -1.36 | 2717 | -0.0254 | -2.95 |
| 256 | `T-YESdiff\|NCAAB\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=hi quotes=all | 2/6 | +0.1792 | +0.35 | 318/1693 | +0.0089 | +0.31 | 152/1024 | -0.0135 | -0.43 | 470/2717 | +0.0009 | +0.04 |
| 257 | `T-NO-ML\|NCAAB\|hi\|tight` | Total NO legs in games with a dominant side; sport=NCAAB band=hi quotes=tight | 0 |  |  | 254 | -0.0038 | -0.16 | 151 | -0.0334 | -0.91 | 405 | -0.0148 | -0.74 |
| 258 | `T-YES-ML\|NCAAB\|hi\|tight` | Total YES legs in games with a dominant side; sport=NCAAB band=hi quotes=tight | 0 |  |  | 249 | -0.0144 | -0.51 | 141 | -0.0232 | -0.77 | 390 | -0.0176 | -0.88 |
| 259 | `T-NOvYES-ML\|NCAAB\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAB band=hi quotes=tight | 0 |  |  | 254/249 | +0.0107 | +0.29 | 151/141 | -0.0102 | -0.20 | 405/390 | +0.0028 | +0.09 |
| 260 | `T-NO-ref\|NCAAB\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAB band=hi quotes=tight | 0 |  |  | 1218 | -0.0194 | -1.66 | 863 | -0.0232 | -1.61 | 2081 | -0.0210 | -2.37 |
| 261 | `T-NOdiff\|NCAAB\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAB band=hi quotes=tight | 0 |  |  | 254/1218 | +0.0156 | +0.64 | 151/863 | -0.0102 | -0.26 | 405/2081 | +0.0061 | +0.29 |
| 262 | `T-YES-ref\|NCAAB\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAB band=hi quotes=tight | 0 |  |  | 1318 | -0.0257 | -2.31 | 927 | -0.0191 | -1.49 | 2245 | -0.0230 | -2.73 |
| 263 | `T-YESdiff\|NCAAB\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAB band=hi quotes=tight | 0 |  |  | 249/1318 | +0.0113 | +0.37 | 141/927 | -0.0041 | -0.13 | 390/2245 | +0.0054 | +0.26 |
| 264 | `T-NO-ML\|NCAAF\|all\|all` | Total NO legs in games with a dominant side; sport=NCAAF band=all quotes=all | 26 | +0.0067 | +0.12 | 344 | -0.0469 | -1.84 | 0 |  |  | 344 | -0.0469 | -1.84 |
| 265 | `T-YES-ML\|NCAAF\|all\|all` | Total YES legs in games with a dominant side; sport=NCAAF band=all quotes=all | 17 | -0.0677 | -0.73 | 301 | -0.0111 | -0.48 | 0 |  |  | 301 | -0.0111 | -0.48 |
| 266 | `T-NOvYES-ML\|NCAAF\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=all quotes=all | 26/17 | +0.0744 | +0.68 | 344/301 | -0.0358 | -0.94 | 0 |  |  | 344/301 | -0.0358 | -0.94 |
| 267 | `T-NO-ref\|NCAAF\|all\|all` | Total NO legs in games with no as-of ML row; sport=NCAAF band=all quotes=all | 80 | -0.0447 | -0.70 | 1907 | -0.0310 | -2.79 | 0 |  |  | 1907 | -0.0310 | -2.79 |
| 268 | `T-NOdiff\|NCAAF\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=all quotes=all | 26/80 | +0.0514 | +0.71 | 344/1907 | -0.0159 | -0.57 | 0 |  |  | 344/1907 | -0.0159 | -0.57 |
| 269 | `T-YES-ref\|NCAAF\|all\|all` | Total YES legs in games with no as-of ML row; sport=NCAAF band=all quotes=all | 74 | +0.0114 | +0.35 | 1604 | -0.0698 | -5.46 | 0 |  |  | 1604 | -0.0698 | -5.46 |
| 270 | `T-YESdiff\|NCAAF\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=all quotes=all | 17/74 | -0.0791 | -0.82 | 301/1604 | +0.0587 | +2.21 | 0 |  |  | 301/1604 | +0.0587 | +2.21 |
| 271 | `T-NO-ML\|NCAAF\|all\|tight` | Total NO legs in games with a dominant side; sport=NCAAF band=all quotes=tight | 24 | +0.0399 | +0.82 | 228 | -0.0420 | -1.39 | 0 |  |  | 228 | -0.0420 | -1.39 |
| 272 | `T-YES-ML\|NCAAF\|all\|tight` | Total YES legs in games with a dominant side; sport=NCAAF band=all quotes=tight | 13 | +0.0306 | +0.34 | 206 | +0.0016 | +0.06 | 0 |  |  | 206 | +0.0016 | +0.06 |
| 273 | `T-NOvYES-ML\|NCAAF\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=all quotes=tight | 24/13 | +0.0093 | +0.11 | 228/206 | -0.0436 | -0.99 | 0 |  |  | 228/206 | -0.0436 | -0.99 |
| 274 | `T-NO-ref\|NCAAF\|all\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAF band=all quotes=tight | 65 | +0.0011 | +0.03 | 1316 | -0.0219 | -1.34 | 0 |  |  | 1316 | -0.0219 | -1.34 |
| 275 | `T-NOdiff\|NCAAF\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=all quotes=tight | 24/65 | +0.0388 | +0.64 | 228/1316 | -0.0202 | -0.61 | 0 |  |  | 228/1316 | -0.0202 | -0.61 |
| 276 | `T-YES-ref\|NCAAF\|all\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAF band=all quotes=tight | 58 | +0.0258 | +0.76 | 1107 | -0.0281 | -1.97 | 0 |  |  | 1107 | -0.0281 | -1.97 |
| 277 | `T-YESdiff\|NCAAF\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=all quotes=tight | 13/58 | +0.0049 | +0.05 | 206/1107 | +0.0296 | +0.86 | 0 |  |  | 206/1107 | +0.0296 | +0.86 |
| 278 | `T-NO-ML\|NCAAF\|lo\|all` | Total NO legs in games with a dominant side; sport=NCAAF band=lo quotes=all | 7 | -0.0289 | -0.19 | 166 | -0.0679 | -1.95 | 0 |  |  | 166 | -0.0679 | -1.95 |
| 279 | `T-YES-ML\|NCAAF\|lo\|all` | Total YES legs in games with a dominant side; sport=NCAAF band=lo quotes=all | 9 | -0.2028 | -1.22 | 132 | -0.0010 | -0.03 | 0 |  |  | 132 | -0.0010 | -0.03 |
| 280 | `T-NOvYES-ML\|NCAAF\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=lo quotes=all | 7/9 | +0.1739 | +0.72 | 166/132 | -0.0669 | -1.32 | 0 |  |  | 166/132 | -0.0669 | -1.32 |
| 281 | `T-NO-ref\|NCAAF\|lo\|all` | Total NO legs in games with no as-of ML row; sport=NCAAF band=lo quotes=all | 30 | -0.0154 | -0.24 | 954 | -0.0367 | -2.64 | 0 |  |  | 954 | -0.0367 | -2.64 |
| 282 | `T-NOdiff\|NCAAF\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=lo quotes=all | 7/30 | -0.0135 | -0.09 | 166/954 | -0.0312 | -0.83 | 0 |  |  | 166/954 | -0.0312 | -0.83 |
| 283 | `T-YES-ref\|NCAAF\|lo\|all` | Total YES legs in games with no as-of ML row; sport=NCAAF band=lo quotes=all | 28 | +0.0847 | +2.28 | 662 | -0.0867 | -5.03 | 0 |  |  | 662 | -0.0867 | -5.03 |
| 284 | `T-YESdiff\|NCAAF\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=lo quotes=all | 9/28 | -0.2875 | -1.76 | 132/662 | +0.0857 | +2.30 | 0 |  |  | 132/662 | +0.0857 | +2.30 |
| 285 | `T-NO-ML\|NCAAF\|lo\|tight` | Total NO legs in games with a dominant side; sport=NCAAF band=lo quotes=tight | 5 | +0.1164 | +13.10 | 112 | -0.0780 | -1.86 | 0 |  |  | 112 | -0.0780 | -1.86 |
| 286 | `T-YES-ML\|NCAAF\|lo\|tight` | Total YES legs in games with a dominant side; sport=NCAAF band=lo quotes=tight | 7 | -0.0153 | -0.09 | 88 | +0.0076 | +0.19 | 0 |  |  | 88 | +0.0076 | +0.19 |
| 287 | `T-NOvYES-ML\|NCAAF\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=lo quotes=tight | 5/7 | +0.1318 | +0.78 | 112/88 | -0.0856 | -1.43 | 0 |  |  | 112/88 | -0.0856 | -1.43 |
| 288 | `T-NO-ref\|NCAAF\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAF band=lo quotes=tight | 25 | -0.0428 | -0.57 | 663 | -0.0256 | -1.46 | 0 |  |  | 663 | -0.0256 | -1.46 |
| 289 | `T-NOdiff\|NCAAF\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=lo quotes=tight | 5/25 | +0.1593 | +2.13 | 112/663 | -0.0524 | -1.14 | 0 |  |  | 112/663 | -0.0524 | -1.14 |
| 290 | `T-YES-ref\|NCAAF\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAF band=lo quotes=tight | 26 | +0.0822 | +2.06 | 509 | -0.0400 | -2.09 | 0 |  |  | 509 | -0.0400 | -2.09 |
| 291 | `T-YESdiff\|NCAAF\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=lo quotes=tight | 7/26 | -0.0975 | -0.60 | 88/509 | +0.0476 | +0.96 | 0 |  |  | 88/509 | +0.0476 | +0.96 |
| 292 | `T-NO-ML\|NCAAF\|hi\|all` | Total NO legs in games with a dominant side; sport=NCAAF band=hi quotes=all | 19 | +0.0198 | +0.34 | 178 | -0.0273 | -1.16 | 0 |  |  | 178 | -0.0273 | -1.16 |
| 293 | `T-YES-ML\|NCAAF\|hi\|all` | Total YES legs in games with a dominant side; sport=NCAAF band=hi quotes=all | 8 | +0.0843 | +23.67 | 169 | -0.0191 | -0.82 | 0 |  |  | 169 | -0.0191 | -0.82 |
| 294 | `T-NOvYES-ML\|NCAAF\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=hi quotes=all | 19/8 | -0.0645 | -1.11 | 178/169 | -0.0082 | -0.24 | 0 |  |  | 178/169 | -0.0082 | -0.24 |
| 295 | `T-NO-ref\|NCAAF\|hi\|all` | Total NO legs in games with no as-of ML row; sport=NCAAF band=hi quotes=all | 50 | -0.0623 | -0.69 | 953 | -0.0253 | -2.00 | 0 |  |  | 953 | -0.0253 | -2.00 |
| 296 | `T-NOdiff\|NCAAF\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=hi quotes=all | 19/50 | +0.0821 | +0.79 | 178/953 | -0.0020 | -0.08 | 0 |  |  | 178/953 | -0.0020 | -0.08 |
| 297 | `T-YES-ref\|NCAAF\|hi\|all` | Total YES legs in games with no as-of ML row; sport=NCAAF band=hi quotes=all | 46 | -0.0332 | -0.72 | 942 | -0.0580 | -4.53 | 0 |  |  | 942 | -0.0580 | -4.53 |
| 298 | `T-YESdiff\|NCAAF\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=hi quotes=all | 8/46 | +0.1175 | +2.54 | 169/942 | +0.0389 | +1.47 | 0 |  |  | 169/942 | +0.0389 | +1.47 |
| 299 | `T-NO-ML\|NCAAF\|hi\|tight` | Total NO legs in games with a dominant side; sport=NCAAF band=hi quotes=tight | 19 | +0.0198 | +0.34 | 116 | -0.0073 | -0.30 | 0 |  |  | 116 | -0.0073 | -0.30 |
| 300 | `T-YES-ML\|NCAAF\|hi\|tight` | Total YES legs in games with a dominant side; sport=NCAAF band=hi quotes=tight | 6 | +0.0843 | +17.32 | 118 | -0.0029 | -0.12 | 0 |  |  | 118 | -0.0029 | -0.12 |
| 301 | `T-NOvYES-ML\|NCAAF\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=NCAAF band=hi quotes=tight | 19/6 | -0.0645 | -1.11 | 116/118 | -0.0044 | -0.12 | 0 |  |  | 116/118 | -0.0044 | -0.12 |
| 302 | `T-NO-ref\|NCAAF\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=NCAAF band=hi quotes=tight | 40 | +0.0286 | +0.83 | 653 | -0.0181 | -1.07 | 0 |  |  | 653 | -0.0181 | -1.07 |
| 303 | `T-NOdiff\|NCAAF\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=NCAAF band=hi quotes=tight | 19/40 | -0.0089 | -0.14 | 116/653 | +0.0107 | +0.38 | 0 |  |  | 116/653 | +0.0107 | +0.38 |
| 304 | `T-YES-ref\|NCAAF\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=NCAAF band=hi quotes=tight | 32 | -0.0201 | -0.39 | 598 | -0.0179 | -1.26 | 0 |  |  | 598 | -0.0179 | -1.26 |
| 305 | `T-YESdiff\|NCAAF\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=NCAAF band=hi quotes=tight | 6/32 | +0.1043 | +2.01 | 118/598 | +0.0149 | +0.52 | 0 |  |  | 118/598 | +0.0149 | +0.52 |
| 306 | `T-NO-ML\|NBA\|all\|all` | Total NO legs in games with a dominant side; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 13 | +0.0952 | +53.61 | 13 | +0.0952 | +53.61 |
| 307 | `T-YES-ML\|NBA\|all\|all` | Total YES legs in games with a dominant side; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 16 | +0.0908 | +17.30 | 16 | +0.0908 | +17.30 |
| 308 | `T-NOvYES-ML\|NBA\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=NBA band=all quotes=all | 0 |  |  | 0 |  |  | 13/16 | +0.0044 | +0.63 | 13/16 | +0.0044 | +0.63 |
| 309 | `T-NO-ref\|NBA\|all\|all` | Total NO legs in games with no as-of ML row; sport=NBA band=all quotes=all | 0 |  |  | 1341 | -0.0048 | -0.28 | 760 | +0.0013 | +0.06 | 2101 | -0.0026 | -0.20 |
| 310 | `T-NOdiff\|NBA\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=NBA band=all quotes=all | 0 |  |  | 0/1341 |  |  | 13/760 | +0.0940 | +4.71 | 13/2101 | +0.0978 | +7.50 |
| 311 | `T-YES-ref\|NBA\|all\|all` | Total YES legs in games with no as-of ML row; sport=NBA band=all quotes=all | 0 |  |  | 1281 | -0.0336 | -1.56 | 753 | -0.0242 | -0.91 | 2034 | -0.0301 | -1.81 |
| 312 | `T-YESdiff\|NBA\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=NBA band=all quotes=all | 0 |  |  | 0/1281 |  |  | 16/753 | +0.1151 | +4.30 | 16/2034 | +0.1210 | +7.14 |
| 313 | `T-NO-ML\|NBA\|all\|tight` | Total NO legs in games with a dominant side; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 13 | +0.0952 | +53.61 | 13 | +0.0952 | +53.61 |
| 314 | `T-YES-ML\|NBA\|all\|tight` | Total YES legs in games with a dominant side; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 16 | +0.0908 | +17.30 | 16 | +0.0908 | +17.30 |
| 315 | `T-NOvYES-ML\|NBA\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=NBA band=all quotes=tight | 0 |  |  | 0 |  |  | 13/16 | +0.0044 | +0.63 | 13/16 | +0.0044 | +0.63 |
| 316 | `T-NO-ref\|NBA\|all\|tight` | Total NO legs in games with no as-of ML row; sport=NBA band=all quotes=tight | 0 |  |  | 1341 | -0.0048 | -0.28 | 760 | +0.0013 | +0.06 | 2101 | -0.0026 | -0.20 |
| 317 | `T-NOdiff\|NBA\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=NBA band=all quotes=tight | 0 |  |  | 0/1341 |  |  | 13/760 | +0.0940 | +4.71 | 13/2101 | +0.0978 | +7.50 |
| 318 | `T-YES-ref\|NBA\|all\|tight` | Total YES legs in games with no as-of ML row; sport=NBA band=all quotes=tight | 0 |  |  | 1281 | -0.0336 | -1.56 | 753 | -0.0242 | -0.91 | 2034 | -0.0301 | -1.81 |
| 319 | `T-YESdiff\|NBA\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=NBA band=all quotes=tight | 0 |  |  | 0/1281 |  |  | 16/753 | +0.1151 | +4.30 | 16/2034 | +0.1210 | +7.14 |
| 320 | `T-NO-ML\|NBA\|lo\|all` | Total NO legs in games with a dominant side; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 5 | +0.1297 | +37.96 | 5 | +0.1297 | +37.96 |
| 321 | `T-YES-ML\|NBA\|lo\|all` | Total YES legs in games with a dominant side; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 7 | +0.1194 | +18.15 | 7 | +0.1194 | +18.15 |
| 322 | `T-NOvYES-ML\|NBA\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=NBA band=lo quotes=all | 0 |  |  | 0 |  |  | 5/7 | +0.0103 | +2.39 | 5/7 | +0.0103 | +2.39 |
| 323 | `T-NO-ref\|NBA\|lo\|all` | Total NO legs in games with no as-of ML row; sport=NBA band=lo quotes=all | 0 |  |  | 485 | +0.0020 | +0.10 | 287 | -0.0118 | -0.44 | 772 | -0.0031 | -0.19 |
| 324 | `T-NOdiff\|NBA\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=NBA band=lo quotes=all | 0 |  |  | 0/485 |  |  | 5/287 | +0.1415 | +5.28 | 5/772 | +0.1328 | +7.97 |
| 325 | `T-YES-ref\|NBA\|lo\|all` | Total YES legs in games with no as-of ML row; sport=NBA band=lo quotes=all | 0 |  |  | 453 | -0.0351 | -1.28 | 254 | -0.0206 | -0.69 | 707 | -0.0299 | -1.46 |
| 326 | `T-YESdiff\|NBA\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=NBA band=lo quotes=all | 0 |  |  | 0/453 |  |  | 7/254 | +0.1400 | +4.64 | 7/707 | +0.1492 | +7.11 |
| 327 | `T-NO-ML\|NBA\|lo\|tight` | Total NO legs in games with a dominant side; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 5 | +0.1297 | +37.96 | 5 | +0.1297 | +37.96 |
| 328 | `T-YES-ML\|NBA\|lo\|tight` | Total YES legs in games with a dominant side; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 7 | +0.1194 | +18.15 | 7 | +0.1194 | +18.15 |
| 329 | `T-NOvYES-ML\|NBA\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=NBA band=lo quotes=tight | 0 |  |  | 0 |  |  | 5/7 | +0.0103 | +2.39 | 5/7 | +0.0103 | +2.39 |
| 330 | `T-NO-ref\|NBA\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=NBA band=lo quotes=tight | 0 |  |  | 485 | +0.0020 | +0.10 | 287 | -0.0118 | -0.44 | 772 | -0.0031 | -0.19 |
| 331 | `T-NOdiff\|NBA\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=NBA band=lo quotes=tight | 0 |  |  | 0/485 |  |  | 5/287 | +0.1415 | +5.28 | 5/772 | +0.1328 | +7.97 |
| 332 | `T-YES-ref\|NBA\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=NBA band=lo quotes=tight | 0 |  |  | 453 | -0.0351 | -1.28 | 254 | -0.0206 | -0.69 | 707 | -0.0299 | -1.46 |
| 333 | `T-YESdiff\|NBA\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=NBA band=lo quotes=tight | 0 |  |  | 0/453 |  |  | 7/254 | +0.1400 | +4.64 | 7/707 | +0.1492 | +7.11 |
| 334 | `T-NO-ML\|NBA\|hi\|all` | Total NO legs in games with a dominant side; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 8 | +0.0737 | +22.66 | 8 | +0.0737 | +22.66 |
| 335 | `T-YES-ML\|NBA\|hi\|all` | Total YES legs in games with a dominant side; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 9 | +0.0686 | +21.86 | 9 | +0.0686 | +21.86 |
| 336 | `T-NOvYES-ML\|NBA\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=NBA band=hi quotes=all | 0 |  |  | 0 |  |  | 8/9 | +0.0051 | +0.81 | 8/9 | +0.0051 | +0.81 |
| 337 | `T-NO-ref\|NBA\|hi\|all` | Total NO legs in games with no as-of ML row; sport=NBA band=hi quotes=all | 0 |  |  | 856 | -0.0086 | -0.54 | 473 | +0.0092 | +0.49 | 1329 | -0.0023 | -0.19 |
| 338 | `T-NOdiff\|NBA\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=NBA band=hi quotes=all | 0 |  |  | 0/856 |  |  | 8/473 | +0.0645 | +3.40 | 8/1329 | +0.0760 | +6.05 |
| 339 | `T-YES-ref\|NBA\|hi\|all` | Total YES legs in games with no as-of ML row; sport=NBA band=hi quotes=all | 0 |  |  | 828 | -0.0328 | -1.71 | 499 | -0.0261 | -0.98 | 1327 | -0.0303 | -1.95 |
| 340 | `T-YESdiff\|NBA\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=NBA band=hi quotes=all | 0 |  |  | 0/828 |  |  | 9/499 | +0.0947 | +3.56 | 9/1327 | +0.0989 | +6.38 |
| 341 | `T-NO-ML\|NBA\|hi\|tight` | Total NO legs in games with a dominant side; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 8 | +0.0737 | +22.66 | 8 | +0.0737 | +22.66 |
| 342 | `T-YES-ML\|NBA\|hi\|tight` | Total YES legs in games with a dominant side; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 9 | +0.0686 | +21.86 | 9 | +0.0686 | +21.86 |
| 343 | `T-NOvYES-ML\|NBA\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=NBA band=hi quotes=tight | 0 |  |  | 0 |  |  | 8/9 | +0.0051 | +0.81 | 8/9 | +0.0051 | +0.81 |
| 344 | `T-NO-ref\|NBA\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=NBA band=hi quotes=tight | 0 |  |  | 856 | -0.0086 | -0.54 | 473 | +0.0092 | +0.49 | 1329 | -0.0023 | -0.19 |
| 345 | `T-NOdiff\|NBA\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=NBA band=hi quotes=tight | 0 |  |  | 0/856 |  |  | 8/473 | +0.0645 | +3.40 | 8/1329 | +0.0760 | +6.05 |
| 346 | `T-YES-ref\|NBA\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=NBA band=hi quotes=tight | 0 |  |  | 828 | -0.0328 | -1.71 | 499 | -0.0261 | -0.98 | 1327 | -0.0303 | -1.95 |
| 347 | `T-YESdiff\|NBA\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=NBA band=hi quotes=tight | 0 |  |  | 0/828 |  |  | 9/499 | +0.0947 | +3.56 | 9/1327 | +0.0989 | +6.38 |
| 348 | `T-NO-ML\|NFL\|all\|all` | Total NO legs in games with a dominant side; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 10 | +0.0777 | +12.75 | 10 | +0.0777 | +12.75 |
| 349 | `T-YES-ML\|NFL\|all\|all` | Total YES legs in games with a dominant side; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 6 | +0.0906 | +10.35 | 6 | +0.0906 | +10.35 |
| 350 | `T-NOvYES-ML\|NFL\|all\|all` | Total NO minus Total YES, games with a dominant side; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 10/6 | -0.0129 | -0.90 | 10/6 | -0.0129 | -0.90 |
| 351 | `T-NO-ref\|NFL\|all\|all` | Total NO legs in games with no as-of ML row; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 101 | -0.0123 | -0.25 | 101 | -0.0123 | -0.25 |
| 352 | `T-NOdiff\|NFL\|all\|all` | Total NO: dominant-side games minus no-ML games; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 10/101 | +0.0901 | +1.84 | 10/101 | +0.0901 | +1.84 |
| 353 | `T-YES-ref\|NFL\|all\|all` | Total YES legs in games with no as-of ML row; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 86 | -0.0179 | -0.38 | 86 | -0.0179 | -0.38 |
| 354 | `T-YESdiff\|NFL\|all\|all` | Total YES: dominant-side games minus no-ML games; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 6/86 | +0.1085 | +2.35 | 6/86 | +0.1085 | +2.35 |
| 355 | `T-NO-ML\|NFL\|all\|tight` | Total NO legs in games with a dominant side; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 10 | +0.0777 | +12.75 | 10 | +0.0777 | +12.75 |
| 356 | `T-YES-ML\|NFL\|all\|tight` | Total YES legs in games with a dominant side; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 6 | +0.0906 | +10.35 | 6 | +0.0906 | +10.35 |
| 357 | `T-NOvYES-ML\|NFL\|all\|tight` | Total NO minus Total YES, games with a dominant side; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 10/6 | -0.0129 | -0.90 | 10/6 | -0.0129 | -0.90 |
| 358 | `T-NO-ref\|NFL\|all\|tight` | Total NO legs in games with no as-of ML row; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 101 | -0.0123 | -0.25 | 101 | -0.0123 | -0.25 |
| 359 | `T-NOdiff\|NFL\|all\|tight` | Total NO: dominant-side games minus no-ML games; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 10/101 | +0.0901 | +1.84 | 10/101 | +0.0901 | +1.84 |
| 360 | `T-YES-ref\|NFL\|all\|tight` | Total YES legs in games with no as-of ML row; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 86 | -0.0179 | -0.38 | 86 | -0.0179 | -0.38 |
| 361 | `T-YESdiff\|NFL\|all\|tight` | Total YES: dominant-side games minus no-ML games; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 6/86 | +0.1085 | +2.35 | 6/86 | +0.1085 | +2.35 |
| 362 | `T-NO-ML\|NFL\|lo\|all` | Total NO legs in games with a dominant side; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3 | +0.1158 | +13.85 | 3 | +0.1158 | +13.85 |
| 363 | `T-YES-ML\|NFL\|lo\|all` | Total YES legs in games with a dominant side; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3 | +0.1158 | +13.85 | 3 | +0.1158 | +13.85 |
| 364 | `T-NOvYES-ML\|NFL\|lo\|all` | Total NO minus Total YES, games with a dominant side; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3/3 | +0.0000 | +0.00 | 3/3 | +0.0000 | +0.00 |
| 365 | `T-NO-ref\|NFL\|lo\|all` | Total NO legs in games with no as-of ML row; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 38 | +0.0138 | +0.25 | 38 | +0.0138 | +0.25 |
| 366 | `T-NOdiff\|NFL\|lo\|all` | Total NO: dominant-side games minus no-ML games; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3/38 | +0.1019 | +1.84 | 3/38 | +0.1019 | +1.84 |
| 367 | `T-YES-ref\|NFL\|lo\|all` | Total YES legs in games with no as-of ML row; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 34 | -0.0586 | -0.88 | 34 | -0.0586 | -0.88 |
| 368 | `T-YESdiff\|NFL\|lo\|all` | Total YES: dominant-side games minus no-ML games; sport=NFL band=lo quotes=all | 0 |  |  | 0 |  |  | 3/34 | +0.1743 | +2.61 | 3/34 | +0.1743 | +2.61 |
| 369 | `T-NO-ML\|NFL\|lo\|tight` | Total NO legs in games with a dominant side; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3 | +0.1158 | +13.85 | 3 | +0.1158 | +13.85 |
| 370 | `T-YES-ML\|NFL\|lo\|tight` | Total YES legs in games with a dominant side; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3 | +0.1158 | +13.85 | 3 | +0.1158 | +13.85 |
| 371 | `T-NOvYES-ML\|NFL\|lo\|tight` | Total NO minus Total YES, games with a dominant side; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3/3 | +0.0000 | +0.00 | 3/3 | +0.0000 | +0.00 |
| 372 | `T-NO-ref\|NFL\|lo\|tight` | Total NO legs in games with no as-of ML row; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 38 | +0.0138 | +0.25 | 38 | +0.0138 | +0.25 |
| 373 | `T-NOdiff\|NFL\|lo\|tight` | Total NO: dominant-side games minus no-ML games; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3/38 | +0.1019 | +1.84 | 3/38 | +0.1019 | +1.84 |
| 374 | `T-YES-ref\|NFL\|lo\|tight` | Total YES legs in games with no as-of ML row; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 34 | -0.0586 | -0.88 | 34 | -0.0586 | -0.88 |
| 375 | `T-YESdiff\|NFL\|lo\|tight` | Total YES: dominant-side games minus no-ML games; sport=NFL band=lo quotes=tight | 0 |  |  | 0 |  |  | 3/34 | +0.1743 | +2.61 | 3/34 | +0.1743 | +2.61 |
| 376 | `T-NO-ML\|NFL\|hi\|all` | Total NO legs in games with a dominant side; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 7 | +0.0614 | +14.76 | 7 | +0.0614 | +14.76 |
| 377 | `T-YES-ML\|NFL\|hi\|all` | Total YES legs in games with a dominant side; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 3 | +0.0655 | +6.96 | 3 | +0.0655 | +6.96 |
| 378 | `T-NOvYES-ML\|NFL\|hi\|all` | Total NO minus Total YES, games with a dominant side; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 7/3 | -0.0040 | -0.31 | 7/3 | -0.0040 | -0.31 |
| 379 | `T-NO-ref\|NFL\|hi\|all` | Total NO legs in games with no as-of ML row; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 63 | -0.0281 | -0.58 | 63 | -0.0281 | -0.58 |
| 380 | `T-NOdiff\|NFL\|hi\|all` | Total NO: dominant-side games minus no-ML games; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 7/63 | +0.0896 | +1.84 | 7/63 | +0.0896 | +1.84 |
| 381 | `T-YES-ref\|NFL\|hi\|all` | Total YES legs in games with no as-of ML row; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 52 | +0.0087 | +0.19 | 52 | +0.0087 | +0.19 |
| 382 | `T-YESdiff\|NFL\|hi\|all` | Total YES: dominant-side games minus no-ML games; sport=NFL band=hi quotes=all | 0 |  |  | 0 |  |  | 3/52 | +0.0568 | +1.32 | 3/52 | +0.0568 | +1.32 |
| 383 | `T-NO-ML\|NFL\|hi\|tight` | Total NO legs in games with a dominant side; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 7 | +0.0614 | +14.76 | 7 | +0.0614 | +14.76 |
| 384 | `T-YES-ML\|NFL\|hi\|tight` | Total YES legs in games with a dominant side; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 3 | +0.0655 | +6.96 | 3 | +0.0655 | +6.96 |
| 385 | `T-NOvYES-ML\|NFL\|hi\|tight` | Total NO minus Total YES, games with a dominant side; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 7/3 | -0.0040 | -0.31 | 7/3 | -0.0040 | -0.31 |
| 386 | `T-NO-ref\|NFL\|hi\|tight` | Total NO legs in games with no as-of ML row; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 63 | -0.0281 | -0.58 | 63 | -0.0281 | -0.58 |
| 387 | `T-NOdiff\|NFL\|hi\|tight` | Total NO: dominant-side games minus no-ML games; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 7/63 | +0.0896 | +1.84 | 7/63 | +0.0896 | +1.84 |
| 388 | `T-YES-ref\|NFL\|hi\|tight` | Total YES legs in games with no as-of ML row; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 52 | +0.0087 | +0.19 | 52 | +0.0087 | +0.19 |
| 389 | `T-YESdiff\|NFL\|hi\|tight` | Total YES: dominant-side games minus no-ML games; sport=NFL band=hi quotes=tight | 0 |  |  | 0 |  |  | 3/52 | +0.0568 | +1.32 | 3/52 | +0.0568 | +1.32 |
| 390 | `T-NO-ML\|ALL\|all\|all\|ml=lo` | Total NO, dominant ML ask 0.85-0.89; all sports, band=all, quotes=all | 13 | +0.0212 | +0.26 | 369 | -0.0098 | -0.47 | 123 | -0.0033 | -0.08 | 492 | -0.0082 | -0.44 |
| 391 | `T-NO-ML\|ALL\|all\|all\|ml=hi` | Total NO, dominant ML ask 0.90-0.95; all sports, band=all, quotes=all | 22 | -0.0465 | -0.60 | 470 | -0.0233 | -1.01 | 147 | -0.0168 | -0.41 | 617 | -0.0217 | -1.11 |
| 392 | `T-NO-MLhi-lo\|ALL\|all\|all` | Total NO: ML ask 0.90-0.95 games minus ML ask 0.85-0.89 games | 22/13 | -0.0677 | -0.62 | 470/369 | -0.0135 | -0.45 | 147/123 | -0.0136 | -0.24 | 617/492 | -0.0136 | -0.51 |

### 15.2 Extension E variants (114)

| # | variant id | rule | train n | train mean | train t | test n | test mean | test t | holdout n | holdout mean | holdout t | oos n | oos mean | oos t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `E-DOM\|ALL\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=ALL band=all quotes=all | 49 | -0.0427 | -0.66 | 5301 | -0.0296 | -2.81 | 1707 | -0.0210 | -1.74 | 7008 | -0.0275 | -3.28 |
| 2 | `E-NON\|ALL\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=ALL band=all quotes=all | 0 |  |  | 3584 | -0.0205 | -2.51 | 1649 | -0.0246 | -1.97 | 5233 | -0.0218 | -3.19 |
| 3 | `E-DIFF\|ALL\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=ALL band=all quotes=all | 49/0 |  |  | 5301/3584 | -0.0091 | -0.61 | 1707/1649 | +0.0036 | +0.19 | 7008/5233 | -0.0057 | -0.49 |
| 4 | `E-DOM\|ALL\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=ALL band=all quotes=tight | 49 | -0.0427 | -0.66 | 5197 | -0.0292 | -2.70 | 1687 | -0.0211 | -1.74 | 6884 | -0.0272 | -3.16 |
| 5 | `E-NON\|ALL\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=ALL band=all quotes=tight | 0 |  |  | 3419 | -0.0207 | -2.46 | 1636 | -0.0249 | -1.98 | 5055 | -0.0221 | -3.16 |
| 6 | `E-DIFF\|ALL\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=ALL band=all quotes=tight | 49/0 |  |  | 5197/3419 | -0.0085 | -0.57 | 1687/1636 | +0.0038 | +0.21 | 6884/5055 | -0.0052 | -0.45 |
| 7 | `E-DOM\|ALL\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=ALL band=all quotes=all | 49 | -0.0427 | -0.66 | 3504 | -0.0290 | -2.61 | 1079 | -0.0141 | -1.00 | 4583 | -0.0255 | -2.85 |
| 8 | `E-NON\|ALL\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=ALL band=all quotes=all | 0 |  |  | 2244 | -0.0248 | -2.47 | 1022 | -0.0287 | -1.84 | 3266 | -0.0260 | -3.08 |
| 9 | `E-DIFF\|ALL\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=ALL band=all quotes=all | 49/0 |  |  | 3504/2244 | -0.0042 | -0.25 | 1079/1022 | +0.0146 | +0.66 | 4583/3266 | +0.0005 | +0.04 |
| 10 | `E-DOM\|ALL\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=ALL band=all quotes=tight | 49 | -0.0427 | -0.66 | 3428 | -0.0279 | -2.47 | 1061 | -0.0138 | -0.98 | 4489 | -0.0246 | -2.72 |
| 11 | `E-NON\|ALL\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=ALL band=all quotes=tight | 0 |  |  | 2115 | -0.0245 | -2.35 | 1010 | -0.0291 | -1.86 | 3125 | -0.0260 | -2.99 |
| 12 | `E-DIFF\|ALL\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=ALL band=all quotes=tight | 49/0 |  |  | 3428/2115 | -0.0034 | -0.20 | 1061/1010 | +0.0153 | +0.68 | 4489/3125 | +0.0014 | +0.10 |
| 13 | `E-DOM\|NBA\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=NBA band=all quotes=all | 0 |  |  | 978 | -0.0328 | -1.43 | 580 | -0.0466 | -1.80 | 1558 | -0.0379 | -2.24 |
| 14 | `E-NON\|NBA\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=NBA band=all quotes=all | 0 |  |  | 1041 | -0.0338 | -1.65 | 625 | -0.0212 | -0.82 | 1666 | -0.0291 | -1.90 |
| 15 | `E-DIFF\|NBA\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=NBA band=all quotes=all | 0 |  |  | 978/1041 | +0.0011 | +0.03 | 580/625 | -0.0254 | -0.64 | 1558/1666 | -0.0088 | -0.37 |
| 16 | `E-DOM\|NBA\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=NBA band=all quotes=tight | 0 |  |  | 978 | -0.0328 | -1.43 | 580 | -0.0466 | -1.80 | 1558 | -0.0379 | -2.24 |
| 17 | `E-NON\|NBA\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=NBA band=all quotes=tight | 0 |  |  | 1041 | -0.0338 | -1.65 | 625 | -0.0212 | -0.82 | 1666 | -0.0291 | -1.90 |
| 18 | `E-DIFF\|NBA\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=NBA band=all quotes=tight | 0 |  |  | 978/1041 | +0.0011 | +0.03 | 580/625 | -0.0254 | -0.64 | 1558/1666 | -0.0088 | -0.37 |
| 19 | `E-DOM\|NBA\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NBA band=all quotes=all | 0 |  |  | 594 | -0.0380 | -1.38 | 302 | -0.0351 | -1.09 | 896 | -0.0371 | -1.78 |
| 20 | `E-NON\|NBA\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NBA band=all quotes=all | 0 |  |  | 646 | -0.0365 | -1.49 | 330 | -0.0139 | -0.39 | 976 | -0.0288 | -1.44 |
| 21 | `E-DIFF\|NBA\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NBA band=all quotes=all | 0 |  |  | 594/646 | -0.0015 | -0.04 | 302/330 | -0.0213 | -0.42 | 896/976 | -0.0082 | -0.26 |
| 22 | `E-DOM\|NBA\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NBA band=all quotes=tight | 0 |  |  | 594 | -0.0380 | -1.38 | 302 | -0.0351 | -1.09 | 896 | -0.0371 | -1.78 |
| 23 | `E-NON\|NBA\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NBA band=all quotes=tight | 0 |  |  | 646 | -0.0365 | -1.49 | 330 | -0.0139 | -0.39 | 976 | -0.0288 | -1.44 |
| 24 | `E-DIFF\|NBA\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NBA band=all quotes=tight | 0 |  |  | 594/646 | -0.0015 | -0.04 | 302/330 | -0.0213 | -0.42 | 896/976 | -0.0082 | -0.26 |
| 25 | `E-DOM\|NFL\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 190 | -0.0212 | -0.44 | 190 | -0.0212 | -0.44 |
| 26 | `E-NON\|NFL\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 89 | +0.0220 | +0.56 | 89 | +0.0220 | +0.56 |
| 27 | `E-DIFF\|NFL\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 190/89 | -0.0432 | -0.65 | 190/89 | -0.0432 | -0.65 |
| 28 | `E-DOM\|NFL\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 190 | -0.0212 | -0.44 | 190 | -0.0212 | -0.44 |
| 29 | `E-NON\|NFL\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 89 | +0.0220 | +0.56 | 89 | +0.0220 | +0.56 |
| 30 | `E-DIFF\|NFL\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 190/89 | -0.0432 | -0.65 | 190/89 | -0.0432 | -0.65 |
| 31 | `E-DOM\|NFL\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 116 | -0.0171 | -0.27 | 116 | -0.0171 | -0.27 |
| 32 | `E-NON\|NFL\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 41 | -0.0289 | -0.42 | 41 | -0.0289 | -0.42 |
| 33 | `E-DIFF\|NFL\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 116/41 | +0.0118 | +0.12 | 116/41 | +0.0118 | +0.12 |
| 34 | `E-DOM\|NFL\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 116 | -0.0171 | -0.27 | 116 | -0.0171 | -0.27 |
| 35 | `E-NON\|NFL\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 41 | -0.0289 | -0.42 | 41 | -0.0289 | -0.42 |
| 36 | `E-DIFF\|NFL\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 116/41 | +0.0118 | +0.12 | 116/41 | +0.0118 | +0.12 |
| 37 | `E-DOM\|NHL\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 38 | `E-NON\|NHL\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 39 | `E-DIFF\|NHL\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 40 | `E-DOM\|NHL\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 41 | `E-NON\|NHL\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 42 | `E-DIFF\|NHL\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 43 | `E-DOM\|NHL\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 44 | `E-NON\|NHL\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 45 | `E-DIFF\|NHL\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 46 | `E-DOM\|NHL\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 47 | `E-NON\|NHL\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 48 | `E-DIFF\|NHL\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 49 | `E-DOM\|NCAAB\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=NCAAB band=all quotes=all | 0 |  |  | 1455 | -0.0458 | -3.37 | 937 | -0.0051 | -0.44 | 2392 | -0.0299 | -2.93 |
| 50 | `E-NON\|NCAAB\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=NCAAB band=all quotes=all | 0 |  |  | 1300 | -0.0148 | -1.51 | 935 | -0.0313 | -2.36 | 2235 | -0.0217 | -2.73 |
| 51 | `E-DIFF\|NCAAB\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=NCAAB band=all quotes=all | 0 |  |  | 1455/1300 | -0.0309 | -1.85 | 937/935 | +0.0262 | +1.42 | 2392/2235 | -0.0081 | -0.62 |
| 52 | `E-DOM\|NCAAB\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=NCAAB band=all quotes=tight | 0 |  |  | 1390 | -0.0428 | -3.21 | 917 | -0.0049 | -0.43 | 2307 | -0.0277 | -2.79 |
| 53 | `E-NON\|NCAAB\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=NCAAB band=all quotes=tight | 0 |  |  | 1216 | -0.0141 | -1.39 | 922 | -0.0319 | -2.38 | 2138 | -0.0218 | -2.67 |
| 54 | `E-DIFF\|NCAAB\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=NCAAB band=all quotes=tight | 0 |  |  | 1390/1216 | -0.0287 | -1.71 | 917/922 | +0.0270 | +1.46 | 2307/2138 | -0.0060 | -0.46 |
| 55 | `E-DOM\|NCAAB\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NCAAB band=all quotes=all | 0 |  |  | 1012 | -0.0479 | -3.50 | 661 | -0.0039 | -0.27 | 1673 | -0.0306 | -2.87 |
| 56 | `E-NON\|NCAAB\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NCAAB band=all quotes=all | 0 |  |  | 869 | -0.0341 | -2.59 | 651 | -0.0361 | -2.23 | 1520 | -0.0350 | -3.42 |
| 57 | `E-DIFF\|NCAAB\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NCAAB band=all quotes=all | 0 |  |  | 1012/869 | -0.0138 | -0.68 | 661/651 | +0.0322 | +1.44 | 1673/1520 | +0.0044 | +0.29 |
| 58 | `E-DOM\|NCAAB\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NCAAB band=all quotes=tight | 0 |  |  | 958 | -0.0435 | -3.28 | 643 | -0.0033 | -0.23 | 1601 | -0.0273 | -2.70 |
| 59 | `E-NON\|NCAAB\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NCAAB band=all quotes=tight | 0 |  |  | 797 | -0.0333 | -2.43 | 639 | -0.0370 | -2.25 | 1436 | -0.0349 | -3.31 |
| 60 | `E-DIFF\|NCAAB\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NCAAB band=all quotes=tight | 0 |  |  | 958/797 | -0.0102 | -0.51 | 643/639 | +0.0337 | +1.50 | 1601/1436 | +0.0076 | +0.50 |
| 61 | `E-DOM\|NCAAF\|all\|all\|fav=any` | Spread legs backing the ladder favourite (any); sport=NCAAF band=all quotes=all | 49 | -0.0427 | -0.66 | 2868 | -0.0203 | -1.51 | 0 |  |  | 2868 | -0.0203 | -1.51 |
| 62 | `E-NON\|NCAAF\|all\|all\|fav=any` | Spread legs against the ladder favourite (any); sport=NCAAF band=all quotes=all | 0 |  |  | 1243 | -0.0152 | -1.09 | 0 |  |  | 1243 | -0.0152 | -1.09 |
| 63 | `E-DIFF\|NCAAF\|all\|all\|fav=any` | DOM minus NON, ladder favourite (any); sport=NCAAF band=all quotes=all | 49/0 |  |  | 2868/1243 | -0.0051 | -0.25 | 0 |  |  | 2868/1243 | -0.0051 | -0.25 |
| 64 | `E-DOM\|NCAAF\|all\|tight\|fav=any` | Spread legs backing the ladder favourite (any); sport=NCAAF band=all quotes=tight | 49 | -0.0427 | -0.66 | 2829 | -0.0214 | -1.55 | 0 |  |  | 2829 | -0.0214 | -1.55 |
| 65 | `E-NON\|NCAAF\|all\|tight\|fav=any` | Spread legs against the ladder favourite (any); sport=NCAAF band=all quotes=tight | 0 |  |  | 1162 | -0.0159 | -1.10 | 0 |  |  | 1162 | -0.0159 | -1.10 |
| 66 | `E-DIFF\|NCAAF\|all\|tight\|fav=any` | DOM minus NON, ladder favourite (any); sport=NCAAF band=all quotes=tight | 49/0 |  |  | 2829/1162 | -0.0055 | -0.26 | 0 |  |  | 2829/1162 | -0.0055 | -0.26 |
| 67 | `E-DOM\|NCAAF\|all\|all\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NCAAF band=all quotes=all | 49 | -0.0427 | -0.66 | 1898 | -0.0161 | -1.01 | 0 |  |  | 1898 | -0.0161 | -1.01 |
| 68 | `E-NON\|NCAAF\|all\|all\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NCAAF band=all quotes=all | 0 |  |  | 729 | -0.0033 | -0.21 | 0 |  |  | 729 | -0.0033 | -0.21 |
| 69 | `E-DIFF\|NCAAF\|all\|all\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NCAAF band=all quotes=all | 49/0 |  |  | 1898/729 | -0.0128 | -0.54 | 0 |  |  | 1898/729 | -0.0128 | -0.54 |
| 70 | `E-DOM\|NCAAF\|all\|tight\|fav=strong` | Spread legs backing the ladder favourite (strong); sport=NCAAF band=all quotes=tight | 49 | -0.0427 | -0.66 | 1876 | -0.0168 | -1.04 | 0 |  |  | 1876 | -0.0168 | -1.04 |
| 71 | `E-NON\|NCAAF\|all\|tight\|fav=strong` | Spread legs against the ladder favourite (strong); sport=NCAAF band=all quotes=tight | 0 |  |  | 672 | -0.0027 | -0.17 | 0 |  |  | 672 | -0.0027 | -0.17 |
| 72 | `E-DIFF\|NCAAF\|all\|tight\|fav=strong` | DOM minus NON, ladder favourite (strong); sport=NCAAF band=all quotes=tight | 49/0 |  |  | 1876/672 | -0.0141 | -0.58 | 0 |  |  | 1876/672 | -0.0141 | -0.58 |
| 73 | `E-DOM\|ALL\|lo\|all\|fav=any` | Spread legs backing the ladder favourite (any); all sports, band=lo, quotes=all | 22 | -0.1017 | -0.58 | 2219 | -0.0323 | -2.41 | 623 | -0.0252 | -1.50 | 2842 | -0.0307 | -2.80 |
| 74 | `E-NON\|ALL\|lo\|all\|fav=any` | Spread legs against the ladder favourite (any); all sports, band=lo, quotes=all | 0 |  |  | 1679 | -0.0227 | -2.25 | 635 | -0.0160 | -1.04 | 2314 | -0.0208 | -2.47 |
| 75 | `E-DIFF\|ALL\|lo\|all\|fav=any` | DOM minus NON, ladder favourite (any); all sports, band=lo, quotes=all | 22/0 |  |  | 2219/1679 | -0.0096 | -0.52 | 623/635 | -0.0092 | -0.38 | 2842/2314 | -0.0099 | -0.66 |
| 76 | `E-DOM\|ALL\|hi\|all\|fav=any` | Spread legs backing the ladder favourite (any); all sports, band=hi, quotes=all | 27 | +0.0053 | +0.10 | 3082 | -0.0276 | -2.89 | 1084 | -0.0186 | -1.53 | 4166 | -0.0253 | -3.27 |
| 77 | `E-NON\|ALL\|hi\|all\|fav=any` | Spread legs against the ladder favourite (any); all sports, band=hi, quotes=all | 0 |  |  | 1905 | -0.0185 | -2.17 | 1014 | -0.0300 | -2.35 | 2919 | -0.0225 | -3.16 |
| 78 | `E-DIFF\|ALL\|hi\|all\|fav=any` | DOM minus NON, ladder favourite (any); all sports, band=hi, quotes=all | 27/0 |  |  | 3082/1905 | -0.0091 | -0.64 | 1084/1014 | +0.0114 | +0.63 | 4166/2919 | -0.0028 | -0.25 |
| 79 | `E-TNO-strong\|ALL\|all\|all` | Total NO legs, strong ladder favourite; sport=ALL band=all quotes=all | 6 | -0.0635 | -0.31 | 3326 | -0.0237 | -2.31 | 1521 | -0.0085 | -0.65 | 4847 | -0.0189 | -2.38 |
| 80 | `E-TNO-weak\|ALL\|all\|all` | Total NO legs, weak ladder favourite; sport=ALL band=all quotes=all | 0 |  |  | 1833 | -0.0160 | -1.34 | 899 | -0.0196 | -1.04 | 2732 | -0.0171 | -1.69 |
| 81 | `E-TNOdiff\|ALL\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=ALL band=all quotes=all | 6/0 |  |  | 3326/1833 | -0.0077 | -0.50 | 1521/899 | +0.0111 | +0.48 | 4847/2732 | -0.0018 | -0.14 |
| 82 | `E-TNO-strong\|ALL\|all\|tight` | Total NO legs, strong ladder favourite; sport=ALL band=all quotes=tight | 6 | -0.0635 | -0.31 | 3003 | -0.0206 | -1.92 | 1462 | -0.0081 | -0.61 | 4465 | -0.0165 | -2.05 |
| 83 | `E-TNO-weak\|ALL\|all\|tight` | Total NO legs, weak ladder favourite; sport=ALL band=all quotes=tight | 0 |  |  | 1716 | -0.0090 | -0.73 | 861 | -0.0175 | -0.90 | 2577 | -0.0119 | -1.14 |
| 84 | `E-TNOdiff\|ALL\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=ALL band=all quotes=tight | 6/0 |  |  | 3003/1716 | -0.0115 | -0.71 | 1462/861 | +0.0094 | +0.40 | 4465/2577 | -0.0046 | -0.36 |
| 85 | `E-TNO-strong\|NBA\|all\|all` | Total NO legs, strong ladder favourite; sport=NBA band=all quotes=all | 0 |  |  | 827 | -0.0226 | -0.95 | 370 | +0.0165 | +0.73 | 1197 | -0.0105 | -0.59 |
| 86 | `E-TNO-weak\|NBA\|all\|all` | Total NO legs, weak ladder favourite; sport=NBA band=all quotes=all | 0 |  |  | 498 | +0.0258 | +1.20 | 339 | -0.0166 | -0.46 | 837 | +0.0086 | +0.44 |
| 87 | `E-TNOdiff\|NBA\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=NBA band=all quotes=all | 0 |  |  | 827/498 | -0.0484 | -1.51 | 370/339 | +0.0331 | +0.78 | 1197/837 | -0.0192 | -0.73 |
| 88 | `E-TNO-strong\|NBA\|all\|tight` | Total NO legs, strong ladder favourite; sport=NBA band=all quotes=tight | 0 |  |  | 827 | -0.0226 | -0.95 | 370 | +0.0165 | +0.73 | 1197 | -0.0105 | -0.59 |
| 89 | `E-TNO-weak\|NBA\|all\|tight` | Total NO legs, weak ladder favourite; sport=NBA band=all quotes=tight | 0 |  |  | 498 | +0.0258 | +1.20 | 339 | -0.0166 | -0.46 | 837 | +0.0086 | +0.44 |
| 90 | `E-TNOdiff\|NBA\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=NBA band=all quotes=tight | 0 |  |  | 827/498 | -0.0484 | -1.51 | 370/339 | +0.0331 | +0.78 | 1197/837 | -0.0192 | -0.73 |
| 91 | `E-TNO-strong\|NFL\|all\|all` | Total NO legs, strong ladder favourite; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 61 | +0.0373 | +0.76 | 61 | +0.0373 | +0.76 |
| 92 | `E-TNO-weak\|NFL\|all\|all` | Total NO legs, weak ladder favourite; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 44 | -0.0754 | -0.86 | 44 | -0.0754 | -0.86 |
| 93 | `E-TNOdiff\|NFL\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=NFL band=all quotes=all | 0 |  |  | 0 |  |  | 61/44 | +0.1127 | +1.14 | 61/44 | +0.1127 | +1.14 |
| 94 | `E-TNO-strong\|NFL\|all\|tight` | Total NO legs, strong ladder favourite; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 61 | +0.0373 | +0.76 | 61 | +0.0373 | +0.76 |
| 95 | `E-TNO-weak\|NFL\|all\|tight` | Total NO legs, weak ladder favourite; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 44 | -0.0754 | -0.86 | 44 | -0.0754 | -0.86 |
| 96 | `E-TNOdiff\|NFL\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=NFL band=all quotes=tight | 0 |  |  | 0 |  |  | 61/44 | +0.1127 | +1.14 | 61/44 | +0.1127 | +1.14 |
| 97 | `E-TNO-strong\|NHL\|all\|all` | Total NO legs, strong ladder favourite; sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 98 | `E-TNO-weak\|NHL\|all\|all` | Total NO legs, weak ladder favourite; sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 99 | `E-TNOdiff\|NHL\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=NHL band=all quotes=all | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 100 | `E-TNO-strong\|NHL\|all\|tight` | Total NO legs, strong ladder favourite; sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 101 | `E-TNO-weak\|NHL\|all\|tight` | Total NO legs, weak ladder favourite; sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 102 | `E-TNOdiff\|NHL\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=NHL band=all quotes=tight | 0 |  |  | 0 |  |  | 0 |  |  | 0 |  |  |
| 103 | `E-TNO-strong\|NCAAB\|all\|all` | Total NO legs, strong ladder favourite; sport=NCAAB band=all quotes=all | 0 |  |  | 1655 | -0.0130 | -1.11 | 1090 | -0.0195 | -1.21 | 2745 | -0.0156 | -1.65 |
| 104 | `E-TNO-weak\|NCAAB\|all\|all` | Total NO legs, weak ladder favourite; sport=NCAAB band=all quotes=all | 0 |  |  | 821 | -0.0437 | -2.14 | 516 | -0.0167 | -0.69 | 1337 | -0.0333 | -2.12 |
| 105 | `E-TNOdiff\|NCAAB\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=NCAAB band=all quotes=all | 0 |  |  | 1655/821 | +0.0307 | +1.36 | 1090/516 | -0.0027 | -0.10 | 2745/1337 | +0.0177 | +1.03 |
| 106 | `E-TNO-strong\|NCAAB\|all\|tight` | Total NO legs, strong ladder favourite; sport=NCAAB band=all quotes=tight | 0 |  |  | 1409 | -0.0080 | -0.61 | 1031 | -0.0195 | -1.18 | 2440 | -0.0129 | -1.30 |
| 107 | `E-TNO-weak\|NCAAB\|all\|tight` | Total NO legs, weak ladder favourite; sport=NCAAB band=all quotes=tight | 0 |  |  | 739 | -0.0359 | -1.69 | 478 | -0.0128 | -0.50 | 1217 | -0.0268 | -1.63 |
| 108 | `E-TNOdiff\|NCAAB\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=NCAAB band=all quotes=tight | 0 |  |  | 1409/739 | +0.0280 | +1.17 | 1031/478 | -0.0067 | -0.24 | 2440/1217 | +0.0140 | +0.79 |
| 109 | `E-TNO-strong\|NCAAF\|all\|all` | Total NO legs, strong ladder favourite; sport=NCAAF band=all quotes=all | 6 | -0.0635 | -0.31 | 844 | -0.0457 | -2.28 | 0 |  |  | 844 | -0.0457 | -2.28 |
| 110 | `E-TNO-weak\|NCAAF\|all\|all` | Total NO legs, weak ladder favourite; sport=NCAAF band=all quotes=all | 0 |  |  | 514 | -0.0121 | -0.60 | 0 |  |  | 514 | -0.0121 | -0.60 |
| 111 | `E-TNOdiff\|NCAAF\|all\|all` | Total NO: strong-favourite games minus weak-favourite games; sport=NCAAF band=all quotes=all | 6/0 |  |  | 844/514 | -0.0336 | -1.25 | 0 |  |  | 844/514 | -0.0336 | -1.25 |
| 112 | `E-TNO-strong\|NCAAF\|all\|tight` | Total NO legs, strong ladder favourite; sport=NCAAF band=all quotes=tight | 6 | -0.0635 | -0.31 | 767 | -0.0414 | -2.15 | 0 |  |  | 767 | -0.0414 | -2.15 |
| 113 | `E-TNO-weak\|NCAAF\|all\|tight` | Total NO legs, weak ladder favourite; sport=NCAAF band=all quotes=tight | 0 |  |  | 479 | -0.0038 | -0.19 | 0 |  |  | 479 | -0.0038 | -0.19 |
| 114 | `E-TNOdiff\|NCAAF\|all\|tight` | Total NO: strong-favourite games minus weak-favourite games; sport=NCAAF band=all quotes=tight | 6/0 |  |  | 767/479 | -0.0377 | -1.39 | 0 |  |  | 767/479 | -0.0377 | -1.39 |
