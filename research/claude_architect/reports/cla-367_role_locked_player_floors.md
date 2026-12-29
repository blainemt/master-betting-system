**Every date in this file has been used in earlier research, so this result can only KILL the idea or NOMINATE it for a forward paper test on new games. It cannot promote anything to live tickets.**

# CLA-367: Role-locked player floors on Kalshi 85-95c pregame props (lane 27b)

**VERDICT: KILL** (as a taker rule on plain-series player props at 85-95c, under the brief's definition and every sensitivity definition tried).

## Executive summary

1. Role-locked player YES legs do not make money. On the 1,159 role-locked `player_yes` legs outside train (101 games, 24 dates), mean profit after the taker fee is **-0.10c per $1 contract (t = -0.08)**; hit rate 90.0% against a mean ask of 89.4% (calibration gap +0.56 points, t = +0.48), which is smaller than the 0.66c average fee.
2. Role-locked is not better than not role-locked. The locked-minus-not profit contrast is **+0.36c (t = +0.24)**. With family, ask and date controls it is +3.3c (t = +1.47); in the full-window control it is +5.1c (t = +1.24). None reaches t = 2.
3. The two sports disagree. NFL role-locked YES legs (test split, n = 165) show +3.4c (t = +1.50); NBA role-locked YES legs (holdout, n = 994) show -0.7c (t = -0.53). All three pre-registered nomination conditions fail.
4. There is no dose response: profit by number of earlier listed dates (0 to 5) is not monotone and the slope is -0.07c per date (t = -0.16).
5. `player_no` contrast: role-locked NO legs lose less (-0.8c, t = -1.14) than the rest (-1.5c, t = -2.78), a difference of +0.7c (t = +0.83) that falls to +0.2c (t = +0.13) in the full-window control. No NO cell is positive after the fee at t >= 2.
6. The train split cannot choose anything: player legs start on 2026-09-27, train holds two NFL dates and zero role-locked legs. Every definition was fixed in writing before any outcome statistic was computed (`CLA-367_scripts/PREREG.md`).
7. Ledger: 394 variants, 935 variant-by-split rows, all in Appendix A. No rule variant has a positive profit t-stat of 2 or more for the selected group; the largest contrast t-stat is 2.88 among 477 contrast tests, fewer large values than chance alone would give.
8. "Role-locked" here means "listed in the 85-95c band on earlier dates". The file has no minutes, snaps, usage or injury data, so true role stability was not tested. That is the main limit on what this KILL covers.

## 1. Data and what was verified

Verified facts (commands in `CLA-367_scripts/`, all reproducible offline):

- File: `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`. SHA-256 computed with `sha256sum` = `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`, equal to the brief. 50,022 rows. The loader re-checks both on every run (`CLA-367_scripts/cla367_lib.py:27`).
- All 13 columns are present on every row. Asks run 0.85 to 0.95 in whole cents. Every `quote_minutes_before_start` is positive. No ticker appears twice, so each market contributes one side only.
- Player legs: 12,571 rows (`player_yes` 2,620; `player_no` 9,951), 928 distinct players.
- **Player legs start on 2026-09-27.** The file's rows before that date are game legs only.
  - NFL: 2026-09-27 to 2026-11-30, 29 dates, 72 games. Train holds 2 dates (33 YES, 369 NO); the rest is test.
  - NBA: 2026-12-03 to 2026-12-25, 17 dates, 109 games. All holdout.
  - NHL: 2026-12-03 to 2026-12-21, 14 dates. All holdout. One `player_yes` leg only, so NHL appears only in the NO contrast.
- Tickers are plain series only (`KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`, `KXNFLREC`, `KXNFLRECYDS`, `KXNFLRSHYDS`, `KXNFLPASSYDS`, `KXNHLPTS`). There is no Protected (`*PROT`) series in the file.
- `stat_family` "Receiving" merges two series: receptions (`KXNFLREC`) and receiving yards (`KXNFLRECYDS`). The NBA families map one to one.
- Coverage is partial. NFL teams have a median of 4 slate dates in the file over about ten weeks (range 2 to 8); NBA teams a median of 7 (range 5 to 9). Inside the NBA player-leg range the file has no NBA player legs on Dec 9, 14, 15, 19, 20 and 24; for NHL none on Dec 13, 14, 15, 19 and 20.
- Team-code mismatch, checked and harmless: Jacksonville is `JAC` in game codes but `JAX` in the team column, and Tennessee has no player leg, so 5 NFL game codes inside player coverage do not split into two known teams. `check_alias.py` patches both and re-runs the flags: all 72 NFL games then parse and **zero of 12,571 flags change** (those teams already get their slate dates from their own player legs).
- 1,635 of 8,958 player / date / family / leg-type groups hold more than one rung (up to 8). Game clustering covers that dependence; variant D11 keeps one rung per group.

Not verified (cannot be checked from this file):

- Whether `outcome_hit` is graded correctly, and whether the ask was takeable in size at the quote time.
- Why specific dates or games are missing from the file.
- Anything about minutes, snaps, usage, injuries or lineups. None of those are in the file.

## 2. Method

**Role-lock (primary, D1).** A player leg on date d is role-locked when, over the player's team's previous 5 slate dates strictly before d (dates on which the team has a game in this file and the sport has player-leg coverage), the same player has at least one leg (YES or NO) in the same `stat_family` on at least 3 of them. With fewer than 5 earlier team dates the available ones are used, so the flag is impossible until the team has 3 earlier dates. Code: `CLA-367_scripts/cla367_lib.py:148`, `CLA-367_scripts/cla367_lib.py:133`, `CLA-367_scripts/cla367_lib.py:90`.

The phrase "their previous 5 slate dates" has a second reading (the player's own previous 5 dates in the file). That reading is variant D7; it flags almost the same legs (1,166 against 1,159 YES legs) and gives the same answer.

**Rule definitions in the ledger** (the variant id is `<definition>.<yes|no>.<cell>`):

| id | rule |
|---|---|
| D0 | no rule: all legs (baseline) |
| D1 | PRIMARY: same-family leg (YES or NO) on at least 3 of the team's previous 5 slate dates |
| D2 | as D1, earlier legs must be the same leg type |
| D3 | at least 2 of 5 |
| D4 | at least 4 of 5 |
| D5 | 5 of 5 |
| D6 | 3 of the team's previous 3 |
| D7 | at least 3 of the player's own previous 5 dates with any leg |
| D8 | at least 3 of the sport's previous 5 player-coverage dates |
| D9 | D1, both groups limited to teams with at least 5 earlier slate dates (full window) |
| D10 | D1, tight quotes only (ask minus bid at most 2c) |
| D11 | D1, one rung per player / date / family / leg type (the highest ask) |
| D12 | dose: exactly k of the previous 5 team dates (k = 0..5), plus a linear trend |
| D13 | not-locked legs split into warm-up (team has fewer than 3 earlier dates) and eligible-but-not-locked |
| D1c, D2c, D7c, D9c | OLS: profit on the flag + ask + family fixed effects + date fixed effects |

**No look-ahead.** Flags use strictly earlier dates only; outcomes never enter a flag. `test_cla367.py` checks both: cutting the file at four different dates leaves every earlier flag unchanged, and flipping every outcome leaves every flag unchanged (`CLA-367_scripts/test_cla367.py:121`, `CLA-367_scripts/test_cla367.py:83`).

**Money.** Entry at the ask. Fee = 0.07 x ask x (1 - ask) per contract, unrounded (`CLA-367_scripts/cla367_lib.py:38`), which is 0.63c at a 90c ask. Profit per $1 contract = hit - ask - fee (`CLA-367_scripts/cla367_lib.py:43`). Calibration gap = hit - ask.

**Standard errors.** Cluster-robust (CR1) by game and separately by date; the larger is reported and used for every t-stat (`CLA-367_scripts/cla367_lib.py:212`, `CLA-367_scripts/cla367_lib.py:226`, `CLA-367_scripts/cla367_lib.py:189`). For the primary cell the game-clustered SE (1.16c) is the larger; date-clustered is 0.78c and a player-clustered side check gives 0.93c.

**Splits.** Train = dates up to 2026-09-30, test = 2026-10-01 to 2026-11-30, holdout = 2026-12-01 to 2026-12-26 (`CLA-367_scripts/cla367_lib.py:47`). All three are reported, plus a pooled "test+holdout" row.

**Why nothing was chosen on train.** Train holds two NFL dates of player legs and the flag needs three earlier team dates, so train has **zero** role-locked legs. There is nothing to tune. The brief's definition was therefore taken as the single primary and every other definition was declared a sensitivity variant, in writing, before any outcome statistic by group was computed (`CLA-367_scripts/PREREG.md`). Because sports map onto splits (NFL is test, NBA and NHL are holdout), "test" and "holdout" are in effect one out-of-train look per sport, not two.

**Pre-registered decision rule.** NOMINATE only if all three hold for `player_yes` under D1: (1) role-locked profit after fee is positive with t >= 2.0 pooled over test + holdout; (2) the locked-minus-not contrast is positive with t >= 2.0 in the full-window control D9; (3) role-locked profit is positive in both NFL and NBA. Otherwise KILL. Sub-cells do not rescue a failed primary; they are listed as leads only at t >= 3.0.

Column key for every table: "locked" columns describe the selected group (for D0 rows, all legs); "not" columns describe the rest; "diff" = locked minus not. Profit and gap are in dollars per $1 contract (0.0100 = 1c). Empty cells mean the group is empty or has fewer than two clusters.

## 3. Baseline: all player legs at 85-95c (no rule)

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D0.yes.pooled | train | 33 | 0.879 | 0.878 | -0.0063 | -0.09 | +0.0012 | +0.02 | 0 |  |  |  |  |  |
| D0.yes.pooled | test | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.pooled | holdout | 2049 | 0.894 | 0.896 | -0.0081 | -1.02 | -0.0017 | -0.21 | 0 |  |  |  |  |  |
| D0.yes.pooled | test+holdout | 2587 | 0.896 | 0.893 | -0.0029 | -0.42 | +0.0037 | +0.53 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | train | 33 | 0.879 | 0.878 | -0.0063 | -0.09 | +0.0012 | +0.02 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | test | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | test+holdout | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.sport=NBA | holdout | 2048 | 0.894 | 0.896 | -0.0082 | -1.03 | -0.0017 | -0.22 | 0 |  |  |  |  |  |
| D0.yes.sport=NBA | test+holdout | 2048 | 0.894 | 0.896 | -0.0082 | -1.03 | -0.0017 | -0.22 | 0 |  |  |  |  |  |
| D0.yes.sport=NHL | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.sport=NHL | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.no.pooled | train | 369 | 0.913 | 0.912 | -0.0043 | -0.23 | +0.0012 | +0.06 | 0 |  |  |  |  |  |
| D0.no.pooled | test | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.pooled | holdout | 5115 | 0.892 | 0.900 | -0.0139 | -3.01 | -0.0077 | -1.66 | 0 |  |  |  |  |  |
| D0.no.pooled | test+holdout | 9582 | 0.897 | 0.904 | -0.0130 | -2.92 | -0.0070 | -1.57 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | train | 369 | 0.913 | 0.912 | -0.0043 | -0.23 | +0.0012 | +0.06 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | test | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | test+holdout | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.sport=NBA | holdout | 4057 | 0.893 | 0.900 | -0.0136 | -2.79 | -0.0074 | -1.51 | 0 |  |  |  |  |  |
| D0.no.sport=NBA | test+holdout | 4057 | 0.893 | 0.900 | -0.0136 | -2.79 | -0.0074 | -1.51 | 0 |  |  |  |  |  |
| D0.no.sport=NHL | holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |
| D0.no.sport=NHL | test+holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |

- `player_yes`, test + holdout: 2,587 legs hit 89.6% against a mean ask of 89.3%. Gap +0.37 points (t = +0.53), profit after fee -0.29c (t = -0.42). The ask is close to fair and the fee takes the rest.
- `player_no`, test + holdout: 9,582 legs hit 89.7% against 90.4%. Gap -0.70 points (t = -1.57), profit after fee **-1.30c (t = -2.92)**.
- So the starting point for any player-leg rule in this band is a small loss for YES and a clearer loss for NO.

## 4. Primary result: role-locked YES legs (D1)

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D1.yes.pooled | test | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.pooled | holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1055 | -0.0094 | -0.80 | -0.0029 | +0.0026 | +0.15 |
| D1.yes.pooled | test+holdout | 1159 | 0.900 | 0.894 | -0.0010 | -0.08 | +0.0056 | +0.48 | 1428 | -0.0045 | -0.46 | +0.0022 | +0.0036 | +0.24 |
| D1.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D1.yes.sport=NFL | test | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.sport=NFL | test+holdout | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.sport=NBA | holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1054 | -0.0095 | -0.82 | -0.0030 | +0.0027 | +0.16 |
| D1.yes.sport=NBA | test+holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1054 | -0.0095 | -0.82 | -0.0030 | +0.0027 | +0.16 |
| D1.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |

- **Pooled test + holdout: role-locked n = 1,159, profit -0.10c (t = -0.08).** 95% interval -2.37c to +2.18c. Gap +0.56 points (t = +0.48). 16 of 24 dates had a positive mean, which the pooled mean does not confirm because the losing dates are larger.
- Not role-locked: n = 1,428, profit -0.45c (t = -0.46). Contrast +0.36c (t = +0.24).
- NFL (test): role-locked n = 165 over 32 games and 15 dates, profit +3.44c (t = +1.50), gap +4.18 points (t = +1.83). Not locked: +0.92c (t = +0.48). Contrast +2.52c (t = +0.83).
- NBA (holdout): role-locked n = 994 over 69 games and 9 dates, profit -0.68c (t = -0.53), gap -0.04 points. Not locked: -0.95c (t = -0.82). Contrast +0.27c (t = +0.16).
- Decision rule: condition 1 fails (profit is not positive, t = -0.08); condition 2 fails (D9 contrast t = +1.24, Section 6); condition 3 fails (NBA is negative). **KILL.**

## 5. By stat family and ask band (D1, YES legs)

By sport and stat family, test + holdout:

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1.yes.NBA/3PM | test+holdout | 221 | 0.905 | 0.895 | +0.0036 | +0.16 | +0.0101 | +0.46 | 194 | +0.0427 | +2.57 | +0.0496 | -0.0391 | -1.47 |
| D1.yes.NBA/3PM/band=0.85-0.89 | test+holdout | 106 | 0.906 | 0.871 | +0.0272 | +0.85 | +0.0351 | +1.09 | 113 | +0.0596 | +2.60 | +0.0675 | -0.0324 | -0.81 |
| D1.yes.NBA/3PM/band=0.90-0.95 | test+holdout | 115 | 0.904 | 0.917 | -0.0183 | -0.56 | -0.0130 | -0.40 | 81 | +0.0191 | +0.72 | +0.0246 | -0.0373 | -0.91 |
| D1.yes.NBA/AST | test+holdout | 206 | 0.913 | 0.903 | +0.0033 | +0.16 | +0.0093 | +0.44 | 216 | -0.0241 | -1.09 | -0.0180 | +0.0274 | +0.87 |
| D1.yes.NBA/AST/band=0.85-0.89 | test+holdout | 87 | 0.920 | 0.874 | +0.0374 | +1.33 | +0.0451 | +1.61 | 98 | +0.0075 | +0.25 | +0.0153 | +0.0299 | +0.71 |
| D1.yes.NBA/AST/band=0.90-0.95 | test+holdout | 119 | 0.908 | 0.924 | -0.0217 | -0.79 | -0.0168 | -0.61 | 118 | -0.0504 | -1.69 | -0.0457 | +0.0287 | +0.71 |
| D1.yes.NBA/PTS | test+holdout | 219 | 0.868 | 0.888 | -0.0277 | -1.11 | -0.0209 | -0.83 | 209 | -0.0181 | -0.83 | -0.0111 | -0.0097 | -0.29 |
| D1.yes.NBA/PTS/band=0.85-0.89 | test+holdout | 127 | 0.850 | 0.868 | -0.0252 | -0.78 | -0.0172 | -0.53 | 128 | -0.0013 | -0.04 | +0.0067 | -0.0239 | -0.58 |
| D1.yes.NBA/PTS/band=0.90-0.95 | test+holdout | 92 | 0.891 | 0.917 | -0.0313 | -0.95 | -0.0260 | -0.79 | 81 | -0.0446 | -1.13 | -0.0393 | +0.0134 | +0.27 |
| D1.yes.NBA/REB | test+holdout | 348 | 0.899 | 0.899 | -0.0062 | -0.39 | +0.0000 | +0.00 | 435 | -0.0214 | -1.46 | -0.0151 | +0.0152 | +0.67 |
| D1.yes.NBA/REB/band=0.85-0.89 | test+holdout | 140 | 0.836 | 0.869 | -0.0413 | -1.37 | -0.0334 | -1.10 | 202 | -0.0336 | -1.11 | -0.0258 | -0.0077 | -0.19 |
| D1.yes.NBA/REB/band=0.90-0.95 | test+holdout | 208 | 0.942 | 0.920 | +0.0174 | +1.08 | +0.0225 | +1.40 | 233 | -0.0109 | -0.57 | -0.0058 | +0.0282 | +1.08 |
| D1.yes.NFL/Passing | test+holdout | 28 | 0.929 | 0.883 | +0.0382 | +0.84 | +0.0454 | +1.00 | 77 | +0.0468 | +1.41 | +0.0542 | -0.0087 | -0.16 |
| D1.yes.NFL/Passing/band=0.85-0.89 | test+holdout | 19 | 0.947 | 0.869 | +0.0700 | +1.37 | +0.0779 | +1.53 | 60 | +0.0532 | +1.35 | +0.0610 | +0.0167 | +0.26 |
| D1.yes.NFL/Passing/band=0.90-0.95 | test+holdout | 9 | 0.889 | 0.912 | -0.0289 | -0.29 | -0.0233 | -0.24 | 17 | +0.0243 | +0.39 | +0.0300 | -0.0533 | -0.47 |
| D1.yes.NFL/Receiving | test+holdout | 119 | 0.924 | 0.880 | +0.0373 | +1.41 | +0.0446 | +1.69 | 248 | +0.0121 | +0.55 | +0.0192 | +0.0252 | +0.73 |
| D1.yes.NFL/Receiving/band=0.85-0.89 | test+holdout | 88 | 0.909 | 0.868 | +0.0332 | +0.98 | +0.0413 | +1.22 | 165 | +0.0153 | +0.59 | +0.0233 | +0.0179 | +0.41 |
| D1.yes.NFL/Receiving/band=0.90-0.95 | test+holdout | 31 | 0.968 | 0.914 | +0.0487 | +1.49 | +0.0542 | +1.66 | 83 | +0.0056 | +0.19 | +0.0110 | +0.0430 | +0.99 |
| D1.yes.NFL/Rushing | test+holdout | 18 | 0.889 | 0.871 | +0.0099 | +0.13 | +0.0178 | +0.23 | 48 | -0.0660 | -1.07 | -0.0581 | +0.0759 | +0.70 |
| D1.yes.NFL/Rushing/band=0.85-0.89 | test+holdout | 16 | 0.938 | 0.866 | +0.0637 | +1.05 | +0.0719 | +1.18 | 44 | -0.0799 | -1.15 | -0.0718 | +0.1436 | +1.42 |
| D1.yes.NFL/Rushing/band=0.90-0.95 | test+holdout | 2 | 0.500 | 0.915 | -0.4204 | -0.85 | -0.4150 | -0.84 | 4 | +0.0866 | +19.20 | +0.0925 | -0.5071 | -1.18 |

- No family has a role-locked profit t-stat above 1.5. The highest t-stat is NFL Receiving (+3.73c, t = +1.41, n = 119); NFL Passing has a similar mean on 28 legs (+3.82c, t = +0.84). The lowest is NBA points (-2.77c, t = -1.11, n = 219).
- NBA threes run the wrong way: the *not* role-locked legs made +4.27c (t = +2.57, n = 194) and the role-locked ones +0.36c (t = +0.16). That is one of 531 not-locked cells and does not survive a multiple-testing count; it is recorded, not proposed.
- NBA points floors under-hit in both groups (86.8% against an 88.8% ask for the role-locked group; neither is significant). An earlier brief (CLA-332, per my session notes, not re-checked here) reported the same direction for points floors.

By ask band, test + holdout:

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1.yes.band=0.85-0.89 | test+holdout | 583 | 0.882 | 0.870 | +0.0042 | +0.29 | +0.0121 | +0.84 | 811 | +0.0035 | +0.27 | +0.0114 | +0.0006 | +0.03 |
| D1.yes.band=0.90-0.95 | test+holdout | 576 | 0.918 | 0.919 | -0.0061 | -0.43 | -0.0010 | -0.07 | 617 | -0.0151 | -1.27 | -0.0099 | +0.0090 | +0.48 |
| D1.yes.NBA/band=0.85-0.89 | test+holdout | 460 | 0.872 | 0.870 | -0.0062 | -0.37 | +0.0017 | +0.10 | 541 | +0.0010 | +0.06 | +0.0088 | -0.0071 | -0.30 |
| D1.yes.NBA/band=0.90-0.95 | test+holdout | 534 | 0.918 | 0.920 | -0.0074 | -0.48 | -0.0022 | -0.15 | 513 | -0.0206 | -1.54 | -0.0154 | +0.0132 | +0.65 |
| D1.yes.NFL/band=0.85-0.89 | test+holdout | 123 | 0.919 | 0.868 | +0.0429 | +1.53 | +0.0509 | +1.81 | 269 | +0.0082 | +0.37 | +0.0162 | +0.0347 | +0.94 |
| D1.yes.NFL/band=0.90-0.95 | test+holdout | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D1.yes.band3=0.85-0.87 | test+holdout | 348 | 0.868 | 0.859 | +0.0002 | +0.01 | +0.0087 | +0.47 | 496 | -0.0004 | -0.03 | +0.0079 | +0.0006 | +0.03 |
| D1.yes.band3=0.88-0.91 | test+holdout | 494 | 0.899 | 0.895 | -0.0029 | -0.16 | +0.0036 | +0.20 | 620 | +0.0053 | +0.45 | +0.0119 | -0.0082 | -0.40 |
| D1.yes.band3=0.92-0.95 | test+holdout | 317 | 0.937 | 0.932 | +0.0008 | +0.06 | +0.0053 | +0.36 | 312 | -0.0306 | -1.86 | -0.0262 | +0.0314 | +1.43 |
| D1.yes.NBA/band3=0.85-0.87 | test+holdout | 265 | 0.849 | 0.859 | -0.0183 | -0.85 | -0.0098 | -0.45 | 311 | -0.0011 | -0.05 | +0.0073 | -0.0172 | -0.57 |
| D1.yes.NBA/band3=0.88-0.91 | test+holdout | 428 | 0.900 | 0.896 | -0.0025 | -0.13 | +0.0040 | +0.20 | 473 | +0.0013 | +0.09 | +0.0079 | -0.0038 | -0.17 |
| D1.yes.NBA/band3=0.92-0.95 | test+holdout | 301 | 0.934 | 0.932 | -0.0028 | -0.18 | +0.0016 | +0.10 | 270 | -0.0381 | -2.08 | -0.0338 | +0.0353 | +1.47 |
| D1.yes.NFL/band3=0.85-0.87 | test+holdout | 83 | 0.928 | 0.860 | +0.0594 | +1.58 | +0.0678 | +1.80 | 184 | +0.0000 | +0.00 | +0.0084 | +0.0594 | +1.20 |
| D1.yes.NFL/band3=0.88-0.91 | test+holdout | 66 | 0.894 | 0.893 | -0.0056 | -0.12 | +0.0011 | +0.02 | 147 | +0.0182 | +0.76 | +0.0248 | -0.0238 | -0.51 |
| D1.yes.NFL/band3=0.92-0.95 | test+holdout | 16 | 1.000 | 0.925 | +0.0701 | +27.73 | +0.0750 | +27.85 | 42 | +0.0181 | +0.52 | +0.0226 | +0.0521 | +1.44 |

- Two-band split: role-locked 0.85-0.89 gives +0.42c (t = +0.29); 0.90-0.95 gives -0.61c (t = -0.43). Neither band shows an edge and neither contrast exceeds t = 0.5.
- The NFL 0.92-0.95 row (16 of 16 hit, t = +27.7) and a 9-leg D9 row in the appendix are degenerate: when every leg hits, the only variance left is the spread of asks, so the t-stat is meaningless. Read them as "n = 16, all hit" and nothing more.
- The sport x family x band cells (15 cells for YES, 16 for NO) are in Appendix A (`D1.yes.<sport>/<family>/band=...`); none of the role-locked groups reaches |t| = 2.

## 6. Controls: is the contrast real or a warm-up artefact?

The not-locked group mixes two different things: legs from a team's first two or three dates in the file, where the flag is impossible, and legs where the flag was possible but the player was not listed often enough. D9 and D13 separate them.

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D9.yes.pooled | test+holdout | 637 | 0.904 | 0.896 | +0.0022 | +0.13 | +0.0087 | +0.51 | 101 | -0.0489 | -1.29 | -0.0423 | +0.0510 | +1.24 |
| D9.yes.sport=NBA | test+holdout | 584 | 0.902 | 0.897 | -0.0013 | -0.07 | +0.0051 | +0.28 | 91 | -0.0565 | -1.40 | -0.0501 | +0.0552 | +1.21 |
| D9.yes.sport=NFL | test+holdout | 53 | 0.925 | 0.876 | +0.0409 | +0.95 | +0.0485 | +1.13 | 10 | +0.0211 | +0.19 | +0.0290 | +0.0198 | +0.16 |
| D13.yes.pooled.warmup | test+holdout | 1153 | 0.900 | 0.891 | +0.0028 | +0.26 | +0.0095 | +0.89 | 0 |  |  |  |  |  |
| D13.yes.pooled.eligible | test+holdout | 1159 | 0.900 | 0.894 | -0.0010 | -0.08 | +0.0056 | +0.48 | 275 | -0.0352 | -1.46 | -0.0287 | +0.0343 | +1.26 |
| D13.yes.NBA.warmup | test+holdout | 822 | 0.904 | 0.894 | +0.0032 | +0.25 | +0.0098 | +0.77 | 0 |  |  |  |  |  |
| D13.yes.NBA.eligible | test+holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 232 | -0.0546 | -1.98 | -0.0482 | +0.0477 | +1.54 |
| D13.yes.NFL.warmup | test+holdout | 330 | 0.891 | 0.882 | +0.0014 | +0.06 | +0.0086 | +0.40 | 0 |  |  |  |  |  |
| D13.yes.NFL.eligible | test+holdout | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 43 | +0.0692 | +1.74 | +0.0767 | -0.0348 | -0.73 |
| D1c.yes.pooled | test+holdout | 1159 |  |  |  |  |  |  | 1428 |  |  |  | +0.0325 | +1.47 |
| D1c.yes.NBA | test+holdout | 994 |  |  |  |  |  |  | 1054 |  |  |  | +0.0338 | +1.28 |
| D1c.yes.NFL | test+holdout | 165 |  |  |  |  |  |  | 373 |  |  |  | +0.0284 | +0.67 |
| D9c.yes.pooled | test+holdout | 637 |  |  |  |  |  |  | 101 |  |  |  | +0.0526 | +1.29 |
| D9c.yes.NBA | test+holdout | 584 |  |  |  |  |  |  | 91 |  |  |  | +0.0585 | +1.26 |
| D9c.yes.NFL | test+holdout | 53 |  |  |  |  |  |  | 10 |  |  |  | -0.0160 | -0.17 |
| D2c.yes.pooled | test+holdout | 826 |  |  |  |  |  |  | 1761 |  |  |  | +0.0262 | +1.38 |
| D2c.yes.NBA | test+holdout | 721 |  |  |  |  |  |  | 1327 |  |  |  | +0.0322 | +1.49 |
| D2c.yes.NFL | test+holdout | 105 |  |  |  |  |  |  | 433 |  |  |  | -0.0035 | -0.10 |
| D7c.yes.pooled | test+holdout | 1166 |  |  |  |  |  |  | 1421 |  |  |  | +0.0318 | +1.42 |
| D7c.yes.NBA | test+holdout | 1000 |  |  |  |  |  |  | 1048 |  |  |  | +0.0326 | +1.21 |
| D7c.yes.NFL | test+holdout | 166 |  |  |  |  |  |  | 372 |  |  |  | +0.0294 | +0.70 |

- **Full window (D9):** only teams with at least 5 earlier dates. Role-locked n = 637, profit +0.22c (t = +0.13). Not locked n = 101, -4.89c (t = -1.29). Contrast +5.10c (t = +1.24).
- **Warm-up split (D13):** warm-up legs (n = 1,153) made +0.28c (t = +0.26), about the same as role-locked legs (-0.10c). The whole contrast comes from 275 eligible-but-not-locked legs at -3.52c (t = -1.46).
  - In NBA those legs (n = 232) lost 5.46c (t = -1.98, 9 date clusters); in NFL (n = 43) they made +6.92c (t = +1.74). The sign flips between sports.
- **Controlled regression (D1c):** flag coefficient +3.25c (t = +1.47) pooled; +3.38c (t = +1.28) NBA; +2.84c (t = +0.67) NFL. D9c: +5.26c (t = +1.29).
- Reading: the positive contrasts say "a newly listed NBA player floor did badly in December 2026" more than "a persistently listed floor does well". The side one would actually buy, the role-locked leg, sits at zero before the fee in every control.

Dose response (D12), test + holdout:

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D12.yes.pooled.count=0 | test+holdout | 456 | 0.923 | 0.890 | +0.0261 | +1.56 | +0.0329 | +1.97 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=1 | test+holdout | 510 | 0.878 | 0.891 | -0.0196 | -1.27 | -0.0129 | -0.83 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=2 | test+holdout | 462 | 0.881 | 0.892 | -0.0181 | -1.11 | -0.0114 | -0.70 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=3 | test+holdout | 427 | 0.897 | 0.893 | -0.0028 | -0.17 | +0.0038 | +0.24 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=4 | test+holdout | 342 | 0.880 | 0.894 | -0.0205 | -0.85 | -0.0139 | -0.58 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=5 | test+holdout | 390 | 0.921 | 0.896 | +0.0181 | +0.94 | +0.0246 | +1.27 | 0 |  |  |  |  |  |
| D12.yes.pooled.trend | test+holdout | 2587 |  |  |  |  |  |  | 0 |  |  |  | -0.0007 | -0.16 |
| D12.yes.NBA.count=0 | test+holdout | 349 | 0.931 | 0.894 | +0.0311 | +1.75 | +0.0377 | +2.12 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=1 | test+holdout | 368 | 0.859 | 0.895 | -0.0431 | -2.41 | -0.0366 | -2.05 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=2 | test+holdout | 337 | 0.887 | 0.896 | -0.0149 | -0.91 | -0.0084 | -0.51 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=3 | test+holdout | 347 | 0.890 | 0.896 | -0.0121 | -0.62 | -0.0057 | -0.29 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=4 | test+holdout | 297 | 0.879 | 0.896 | -0.0240 | -0.88 | -0.0175 | -0.65 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=5 | test+holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 0 |  |  |  |  |  |
| D12.yes.NBA.trend | test+holdout | 2048 |  |  |  |  |  |  | 0 |  |  |  | -0.0005 | -0.10 |
| D12.yes.NFL.count=0 | test+holdout | 106 | 0.896 | 0.880 | +0.0086 | +0.25 | +0.0159 | +0.47 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=1 | test+holdout | 142 | 0.930 | 0.881 | +0.0412 | +1.53 | +0.0485 | +1.80 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=2 | test+holdout | 125 | 0.864 | 0.884 | -0.0267 | -0.65 | -0.0195 | -0.47 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=3 | test+holdout | 80 | 0.925 | 0.880 | +0.0378 | +1.33 | +0.0451 | +1.59 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=4 | test+holdout | 45 | 0.889 | 0.879 | +0.0026 | +0.04 | +0.0100 | +0.17 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=5 | test+holdout | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 0 |  |  |  |  |  |
| D12.yes.NFL.trend | test+holdout | 538 |  |  |  |  |  |  | 0 |  |  |  | +0.0036 | +0.42 |

- Pooled YES profit by count of earlier listed dates: 0 -> +2.61c, 1 -> -1.96c, 2 -> -1.81c, 3 -> -0.28c, 4 -> -2.05c, 5 -> +1.81c. Trend -0.07c per date (t = -0.16). A real "role-lock" effect should rise with the count; this does not.

## 7. Sensitivity definitions (YES legs, test + holdout)

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D2.yes.pooled | test+holdout | 826 | 0.910 | 0.901 | +0.0036 | +0.28 | +0.0098 | +0.76 | 1761 | -0.0060 | -0.68 | +0.0009 | +0.0096 | +0.64 |
| D2.yes.sport=NBA | test+holdout | 721 | 0.908 | 0.903 | -0.0007 | -0.05 | +0.0054 | +0.38 | 1327 | -0.0123 | -1.15 | -0.0056 | +0.0116 | +0.69 |
| D2.yes.sport=NFL | test+holdout | 105 | 0.924 | 0.883 | +0.0333 | +1.07 | +0.0405 | +1.29 | 433 | +0.0130 | +0.76 | +0.0203 | +0.0203 | +0.61 |
| D3.yes.pooled | test+holdout | 1621 | 0.895 | 0.894 | -0.0058 | -0.63 | +0.0008 | +0.08 | 966 | +0.0019 | +0.15 | +0.0087 | -0.0078 | -0.53 |
| D3.yes.sport=NBA | test+holdout | 1331 | 0.894 | 0.896 | -0.0089 | -0.87 | -0.0024 | -0.24 | 717 | -0.0070 | -0.43 | -0.0004 | -0.0019 | -0.11 |
| D3.yes.sport=NFL | test+holdout | 290 | 0.897 | 0.881 | +0.0081 | +0.37 | +0.0154 | +0.71 | 248 | +0.0273 | +1.34 | +0.0346 | -0.0192 | -0.62 |
| D4.yes.pooled | test+holdout | 732 | 0.902 | 0.895 | +0.0001 | +0.01 | +0.0066 | +0.41 | 1855 | -0.0041 | -0.46 | +0.0026 | +0.0042 | +0.23 |
| D4.yes.sport=NBA | test+holdout | 647 | 0.900 | 0.897 | -0.0040 | -0.22 | +0.0024 | +0.13 | 1401 | -0.0102 | -0.95 | -0.0037 | +0.0062 | +0.31 |
| D4.yes.sport=NFL | test+holdout | 85 | 0.918 | 0.879 | +0.0313 | +0.93 | +0.0387 | +1.15 | 453 | +0.0142 | +0.86 | +0.0215 | +0.0170 | +0.45 |
| D5.yes.pooled | test+holdout | 390 | 0.921 | 0.896 | +0.0181 | +0.94 | +0.0246 | +1.27 | 2197 | -0.0067 | -0.87 | +0.0000 | +0.0248 | +1.26 |
| D5.yes.sport=NBA | test+holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 1698 | -0.0126 | -1.43 | -0.0061 | +0.0255 | +1.19 |
| D5.yes.sport=NFL | test+holdout | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 498 | +0.0132 | +0.84 | +0.0205 | +0.0504 | +1.11 |
| D6.yes.pooled | test+holdout | 975 | 0.896 | 0.894 | -0.0041 | -0.33 | +0.0025 | +0.19 | 1612 | -0.0022 | -0.25 | +0.0045 | -0.0019 | -0.13 |
| D6.yes.sport=NBA | test+holdout | 818 | 0.892 | 0.897 | -0.0106 | -0.74 | -0.0042 | -0.29 | 1230 | -0.0066 | -0.65 | -0.0001 | -0.0040 | -0.24 |
| D6.yes.sport=NFL | test+holdout | 157 | 0.917 | 0.880 | +0.0297 | +1.24 | +0.0371 | +1.55 | 381 | +0.0117 | +0.62 | +0.0190 | +0.0181 | +0.58 |
| D7.yes.pooled | test+holdout | 1166 | 0.900 | 0.894 | -0.0012 | -0.10 | +0.0054 | +0.47 | 1421 | -0.0044 | -0.45 | +0.0024 | +0.0032 | +0.21 |
| D7.yes.sport=NBA | test+holdout | 1000 | 0.896 | 0.897 | -0.0072 | -0.56 | -0.0008 | -0.06 | 1048 | -0.0092 | -0.80 | -0.0027 | +0.0020 | +0.12 |
| D7.yes.sport=NFL | test+holdout | 166 | 0.922 | 0.879 | +0.0349 | +1.53 | +0.0423 | +1.86 | 372 | +0.0089 | +0.46 | +0.0162 | +0.0260 | +0.85 |
| D8.yes.pooled | test+holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 2241 | -0.0036 | -0.47 | +0.0031 | +0.0047 | +0.23 |
| D8.yes.sport=NBA | test+holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 1702 | -0.0101 | -1.16 | -0.0036 | +0.0113 | +0.54 |
| D10.yes.pooled | test+holdout | 842 | 0.910 | 0.894 | +0.0090 | +0.71 | +0.0156 | +1.23 | 1101 | -0.0040 | -0.39 | +0.0028 | +0.0130 | +0.78 |
| D10.yes.sport=NBA | test+holdout | 682 | 0.908 | 0.898 | +0.0034 | +0.23 | +0.0097 | +0.66 | 739 | -0.0104 | -0.80 | -0.0038 | +0.0137 | +0.70 |
| D10.yes.sport=NFL | test+holdout | 160 | 0.919 | 0.878 | +0.0332 | +1.41 | +0.0406 | +1.72 | 361 | +0.0086 | +0.46 | +0.0159 | +0.0245 | +0.80 |
| D11.yes.pooled | test+holdout | 1114 | 0.898 | 0.896 | -0.0044 | -0.37 | +0.0021 | +0.17 | 1340 | -0.0049 | -0.50 | +0.0017 | +0.0005 | +0.03 |
| D11.yes.sport=NBA | test+holdout | 990 | 0.897 | 0.897 | -0.0064 | -0.49 | -0.0000 | -0.00 | 1053 | -0.0097 | -0.82 | -0.0031 | +0.0032 | +0.19 |
| D11.yes.sport=NFL | test+holdout | 124 | 0.903 | 0.885 | +0.0115 | +0.41 | +0.0186 | +0.67 | 286 | +0.0122 | +0.63 | +0.0192 | -0.0006 | -0.02 |

- Role-locked profit across D2 to D11 pooled ranges from -0.58c (D3) to +1.81c (D5); every t-stat is below 1.
- The strictest rule, 5 of 5 (D5), is the best: n = 390, +1.81c (t = +0.94), contrast +2.48c (t = +1.26); NFL n = 40, +6.36c (t = +1.52). It is the natural candidate if anyone wants to revisit this with a real role measure, but it is far from the bar and was not chosen on train.
- Tight quotes (D10) lift the role-locked group to +0.90c (t = +0.71); one rung per player (D11) gives -0.44c (t = -0.37).

## 8. Contrast: player NO legs

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D1.no.pooled | test | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.pooled | holdout | 1935 | 0.898 | 0.900 | -0.0086 | -1.16 | -0.0024 | -0.32 | 3180 | -0.0172 | -2.74 | -0.0109 | +0.0085 | +0.89 |
| D1.no.pooled | test+holdout | 3152 | 0.902 | 0.904 | -0.0081 | -1.14 | -0.0020 | -0.29 | 6430 | -0.0154 | -2.78 | -0.0094 | +0.0073 | +0.83 |
| D1.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D1.no.sport=NFL | test | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.sport=NFL | test+holdout | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.sport=NBA | holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 2443 | -0.0169 | -2.53 | -0.0106 | +0.0083 | +0.79 |
| D1.no.sport=NBA | test+holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 2443 | -0.0169 | -2.53 | -0.0106 | +0.0083 | +0.79 |
| D1.no.sport=NHL | holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.sport=NHL | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D1.no.NBA/3PM | test+holdout | 501 | 0.922 | 0.901 | +0.0150 | +1.39 | +0.0211 | +1.97 | 677 | -0.0240 | -1.42 | -0.0179 | +0.0390 | +2.19 |
| D1.no.NBA/3PM/band=0.85-0.89 | test+holdout | 215 | 0.907 | 0.872 | +0.0276 | +1.50 | +0.0354 | +1.92 | 294 | +0.0070 | +0.29 | +0.0150 | +0.0205 | +0.78 |
| D1.no.NBA/3PM/band=0.90-0.95 | test+holdout | 286 | 0.934 | 0.923 | +0.0055 | +0.36 | +0.0104 | +0.67 | 383 | -0.0479 | -3.12 | -0.0431 | +0.0534 | +2.58 |
| D1.no.NBA/AST | test+holdout | 286 | 0.878 | 0.900 | -0.0288 | -1.70 | -0.0226 | -1.33 | 505 | -0.0078 | -0.58 | -0.0016 | -0.0210 | -1.03 |
| D1.no.NBA/AST/band=0.85-0.89 | test+holdout | 128 | 0.828 | 0.871 | -0.0508 | -1.58 | -0.0430 | -1.33 | 226 | -0.0053 | -0.26 | +0.0027 | -0.0456 | -1.20 |
| D1.no.NBA/AST/band=0.90-0.95 | test+holdout | 158 | 0.918 | 0.924 | -0.0109 | -0.54 | -0.0060 | -0.30 | 279 | -0.0098 | -0.53 | -0.0050 | -0.0011 | -0.04 |
| D1.no.NBA/PTS | test+holdout | 427 | 0.888 | 0.901 | -0.0201 | -1.39 | -0.0139 | -0.97 | 675 | -0.0203 | -1.76 | -0.0140 | +0.0002 | +0.01 |
| D1.no.NBA/PTS/band=0.85-0.89 | test+holdout | 182 | 0.874 | 0.871 | -0.0054 | -0.21 | +0.0024 | +0.09 | 318 | -0.0356 | -1.88 | -0.0277 | +0.0301 | +0.91 |
| D1.no.NBA/PTS/band=0.90-0.95 | test+holdout | 245 | 0.898 | 0.924 | -0.0309 | -1.64 | -0.0260 | -1.38 | 357 | -0.0067 | -0.48 | -0.0018 | -0.0242 | -1.05 |
| D1.no.NBA/REB | test+holdout | 400 | 0.895 | 0.900 | -0.0115 | -0.68 | -0.0053 | -0.31 | 586 | -0.0126 | -1.21 | -0.0063 | +0.0011 | +0.05 |
| D1.no.NBA/REB/band=0.85-0.89 | test+holdout | 174 | 0.856 | 0.870 | -0.0213 | -0.82 | -0.0134 | -0.52 | 275 | -0.0167 | -0.91 | -0.0088 | -0.0046 | -0.14 |
| D1.no.NBA/REB/band=0.90-0.95 | test+holdout | 226 | 0.925 | 0.924 | -0.0039 | -0.21 | +0.0010 | +0.05 | 311 | -0.0090 | -0.60 | -0.0041 | +0.0051 | +0.21 |
| D1.no.NFL/Passing | test+holdout | 62 | 0.935 | 0.905 | +0.0248 | +0.68 | +0.0308 | +0.84 | 194 | -0.0276 | -0.86 | -0.0218 | +0.0524 | +1.05 |
| D1.no.NFL/Passing/band=0.85-0.89 | test+holdout | 28 | 0.893 | 0.873 | +0.0122 | +0.21 | +0.0200 | +0.34 | 64 | -0.0486 | -1.06 | -0.0406 | +0.0608 | +0.80 |
| D1.no.NFL/Passing/band=0.90-0.95 | test+holdout | 34 | 0.971 | 0.931 | +0.0352 | +1.20 | +0.0397 | +1.35 | 130 | -0.0172 | -0.60 | -0.0125 | +0.0524 | +1.29 |
| D1.no.NFL/Receiving | test+holdout | 894 | 0.911 | 0.909 | -0.0045 | -0.28 | +0.0012 | +0.07 | 2352 | -0.0200 | -1.99 | -0.0142 | +0.0154 | +0.83 |
| D1.no.NFL/Receiving/band=0.85-0.89 | test+holdout | 301 | 0.887 | 0.871 | +0.0080 | +0.38 | +0.0158 | +0.76 | 783 | -0.0250 | -1.65 | -0.0172 | +0.0330 | +1.30 |
| D1.no.NFL/Receiving/band=0.90-0.95 | test+holdout | 593 | 0.922 | 0.929 | -0.0109 | -0.67 | -0.0062 | -0.38 | 1569 | -0.0174 | -1.91 | -0.0127 | +0.0066 | +0.37 |
| D1.no.NFL/Rushing | test+holdout | 261 | 0.893 | 0.911 | -0.0236 | -0.95 | -0.0180 | -0.72 | 704 | +0.0114 | +0.93 | +0.0171 | -0.0350 | -1.18 |
| D1.no.NFL/Rushing/band=0.85-0.89 | test+holdout | 80 | 0.850 | 0.872 | -0.0297 | -0.84 | -0.0219 | -0.62 | 244 | +0.0214 | +1.03 | +0.0291 | -0.0510 | -1.22 |
| D1.no.NFL/Rushing/band=0.90-0.95 | test+holdout | 181 | 0.912 | 0.928 | -0.0210 | -0.79 | -0.0163 | -0.61 | 460 | +0.0061 | +0.45 | +0.0107 | -0.0270 | -0.91 |
| D1.no.NHL/NHL Points | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.NHL/NHL Points/band=0.85-0.89 | test+holdout | 154 | 0.857 | 0.872 | -0.0225 | -0.55 | -0.0147 | -0.36 | 309 | -0.0084 | -0.35 | -0.0004 | -0.0140 | -0.37 |
| D1.no.NHL/NHL Points/band=0.90-0.95 | test+holdout | 167 | 0.928 | 0.919 | +0.0038 | +0.16 | +0.0090 | +0.38 | 428 | -0.0251 | -1.57 | -0.0202 | +0.0289 | +1.04 |
| D1.no.band=0.85-0.89 | test+holdout | 1262 | 0.872 | 0.871 | -0.0066 | -0.66 | +0.0012 | +0.12 | 2513 | -0.0140 | -1.86 | -0.0061 | +0.0074 | +0.59 |
| D1.no.band=0.90-0.95 | test+holdout | 1890 | 0.921 | 0.925 | -0.0090 | -1.20 | -0.0042 | -0.56 | 3917 | -0.0163 | -2.79 | -0.0115 | +0.0073 | +0.78 |
| D1.no.band3=0.85-0.87 | test+holdout | 715 | 0.856 | 0.860 | -0.0128 | -0.94 | -0.0044 | -0.32 | 1453 | -0.0135 | -1.35 | -0.0051 | +0.0007 | +0.04 |
| D1.no.band3=0.88-0.91 | test+holdout | 1161 | 0.894 | 0.896 | -0.0085 | -0.93 | -0.0020 | -0.21 | 2242 | -0.0145 | -1.86 | -0.0079 | +0.0060 | +0.48 |
| D1.no.band3=0.92-0.95 | test+holdout | 1276 | 0.934 | 0.935 | -0.0050 | -0.55 | -0.0008 | -0.09 | 2735 | -0.0171 | -2.71 | -0.0129 | +0.0121 | +1.15 |

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D9.no.pooled | test+holdout | 1548 | 0.902 | 0.903 | -0.0067 | -0.80 | -0.0006 | -0.08 | 537 | -0.0090 | -0.52 | -0.0029 | +0.0023 | +0.13 |
| D9.no.sport=NBA | test+holdout | 926 | 0.897 | 0.902 | -0.0103 | -0.98 | -0.0041 | -0.39 | 280 | -0.0022 | -0.10 | +0.0041 | -0.0081 | -0.34 |
| D9.no.sport=NFL | test+holdout | 483 | 0.915 | 0.908 | +0.0012 | +0.07 | +0.0069 | +0.44 | 197 | -0.0239 | -0.61 | -0.0181 | +0.0251 | +0.50 |
| D9.no.sport=NHL | test+holdout | 139 | 0.892 | 0.896 | -0.0104 | -0.26 | -0.0039 | -0.10 | 60 | +0.0081 | +0.17 | +0.0142 | -0.0184 | -0.54 |
| D13.no.pooled.warmup | test+holdout | 4926 | 0.895 | 0.905 | -0.0161 | -2.46 | -0.0102 | -1.55 | 0 |  |  |  |  |  |
| D13.no.pooled.eligible | test+holdout | 3152 | 0.902 | 0.904 | -0.0081 | -1.14 | -0.0020 | -0.29 | 1504 | -0.0130 | -1.23 | -0.0069 | +0.0049 | +0.39 |
| D13.no.NBA.warmup | test+holdout | 1756 | 0.889 | 0.900 | -0.0174 | -2.18 | -0.0111 | -1.40 | 0 |  |  |  |  |  |
| D13.no.NBA.eligible | test+holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 687 | -0.0157 | -1.21 | -0.0094 | +0.0071 | +0.43 |
| D13.no.NFL.warmup | test+holdout | 2642 | 0.902 | 0.909 | -0.0128 | -1.21 | -0.0070 | -0.67 | 0 |  |  |  |  |  |
| D13.no.NFL.eligible | test+holdout | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 608 | -0.0174 | -0.82 | -0.0116 | +0.0103 | +0.42 |
| D13.no.NHL.warmup | test+holdout | 528 | 0.877 | 0.899 | -0.0287 | -1.51 | -0.0225 | -1.18 | 0 |  |  |  |  |  |
| D13.no.NHL.eligible | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 209 | +0.0087 | +0.48 | +0.0147 | -0.0176 | -0.76 |
| D1c.no.pooled | test+holdout | 3152 |  |  |  |  |  |  | 6430 |  |  |  | +0.0074 | +0.65 |
| D1c.no.NBA | test+holdout | 1614 |  |  |  |  |  |  | 2443 |  |  |  | +0.0086 | +0.55 |
| D1c.no.NFL | test+holdout | 1217 |  |  |  |  |  |  | 3250 |  |  |  | +0.0090 | +0.46 |
| D1c.no.NHL | test+holdout | 321 |  |  |  |  |  |  | 737 |  |  |  | -0.0275 | -0.99 |
| D9c.no.pooled | test+holdout | 1548 |  |  |  |  |  |  | 537 |  |  |  | -0.0002 | -0.01 |
| D9c.no.NBA | test+holdout | 926 |  |  |  |  |  |  | 280 |  |  |  | -0.0105 | -0.43 |
| D9c.no.NFL | test+holdout | 483 |  |  |  |  |  |  | 197 |  |  |  | +0.0237 | +0.45 |
| D9c.no.NHL | test+holdout | 139 |  |  |  |  |  |  | 60 |  |  |  | -0.0238 | -0.83 |
| D2.no.pooled | test+holdout | 2951 | 0.903 | 0.904 | -0.0072 | -0.99 | -0.0012 | -0.16 | 6631 | -0.0155 | -2.87 | -0.0096 | +0.0084 | +0.95 |
| D3.no.pooled | test+holdout | 4997 | 0.905 | 0.904 | -0.0053 | -0.96 | +0.0007 | +0.13 | 4585 | -0.0213 | -3.18 | -0.0154 | +0.0160 | +1.89 |
| D4.no.pooled | test+holdout | 1769 | 0.912 | 0.903 | +0.0029 | +0.33 | +0.0090 | +1.03 | 7813 | -0.0166 | -3.33 | -0.0106 | +0.0195 | +2.00 |
| D5.no.pooled | test+holdout | 823 | 0.917 | 0.904 | +0.0078 | +0.66 | +0.0138 | +1.17 | 8759 | -0.0149 | -3.18 | -0.0089 | +0.0227 | +1.83 |
| D6.no.pooled | test+holdout | 2549 | 0.907 | 0.904 | -0.0034 | -0.42 | +0.0026 | +0.32 | 7033 | -0.0164 | -3.21 | -0.0105 | +0.0130 | +1.39 |
| D7.no.pooled | test+holdout | 3192 | 0.901 | 0.904 | -0.0087 | -1.18 | -0.0027 | -0.36 | 6390 | -0.0151 | -2.73 | -0.0091 | +0.0064 | +0.71 |
| D8.no.pooled | test+holdout | 552 | 0.900 | 0.900 | -0.0054 | -0.34 | +0.0008 | +0.05 | 9030 | -0.0134 | -2.89 | -0.0075 | +0.0080 | +0.48 |
| D10.no.pooled | test+holdout | 2417 | 0.905 | 0.902 | -0.0030 | -0.39 | +0.0031 | +0.40 | 5154 | -0.0178 | -2.80 | -0.0117 | +0.0147 | +1.52 |
| D11.no.pooled | test+holdout | 2242 | 0.903 | 0.907 | -0.0099 | -1.47 | -0.0040 | -0.60 | 4117 | -0.0151 | -2.92 | -0.0094 | +0.0053 | +0.63 |
| D12.no.pooled.count=0 | test+holdout | 2340 | 0.885 | 0.905 | -0.0253 | -2.97 | -0.0194 | -2.27 | 0 |  |  |  |  |  |
| D12.no.pooled.count=1 | test+holdout | 2245 | 0.893 | 0.904 | -0.0171 | -1.88 | -0.0112 | -1.22 | 0 |  |  |  |  |  |
| D12.no.pooled.count=2 | test+holdout | 1845 | 0.909 | 0.904 | -0.0006 | -0.07 | +0.0054 | +0.65 | 0 |  |  |  |  |  |
| D12.no.pooled.count=3 | test+holdout | 1383 | 0.889 | 0.905 | -0.0221 | -1.89 | -0.0161 | -1.38 | 0 |  |  |  |  |  |
| D12.no.pooled.count=4 | test+holdout | 946 | 0.907 | 0.902 | -0.0013 | -0.11 | +0.0048 | +0.41 | 0 |  |  |  |  |  |
| D12.no.pooled.count=5 | test+holdout | 823 | 0.917 | 0.904 | +0.0078 | +0.66 | +0.0138 | +1.17 | 0 |  |  |  |  |  |
| D12.no.pooled.trend | test+holdout | 9582 |  |  |  |  |  |  | 0 |  |  |  | +0.0053 | +2.12 |

- Role-locked NO legs: n = 3,152, profit -0.81c (t = -1.14), gap -0.20 points. Not locked: n = 6,430, -1.54c (t = -2.78). Contrast +0.73c (t = +0.83).
- The contrast shrinks to +0.23c (t = +0.13) in the full-window control and to -0.02c (t = -0.01) with controls (D9c). Inside eligible legs (D13) it is +0.49c (t = +0.39).
- Dose: NO legs with no earlier same-family listing lost 2.53c (t = -2.97, n = 2,340); those with 5 of 5 made +0.78c (t = +0.66, n = 823). Trend +0.53c per date (t = +2.12). 84% of the zero-count NO legs (1,973 of 2,340) are warm-up legs from a team's first dates in the file, so this cannot be separated from a calendar effect here.
- Largest NO contrast cells: NBA threes +3.90c (t = +2.19) and NBA threes at 0.90-0.95 +5.34c (t = +2.58). The role-locked NBA threes NO group itself is +1.50c (t = +1.39), not significant. With 477 contrast tests these are expected by chance.
- Nothing here supports buying NO legs. At most it is a weak "avoid" hint for first-time-listed NO legs, and it does not survive the controls.

## 9. Multiple-testing count

- Ledger: 394 variants, 935 variant-by-split rows (Appendix A, and `CLA-367_scripts/out/ledger.csv` with the rule text on every row).
- Selected-group profit, rule rows with n >= 30: 491 tests; 7 with |t| >= 2, **all negative**; none with |t| >= 3.
- Locked-minus-not contrast: 477 tests; 13 with |t| >= 2 (all positive, all in `player_no`); none with |t| >= 3. Largest is 2.88. At a 5% two-sided level about 24 would be expected by chance if the tests were independent (they are not: split rows overlap).
- Baseline (D0) rows: 201 tests; the only |t| >= 3 is all `player_no` legs in holdout at -1.39c (t = -3.01).
- Few-cluster caution: the NBA role-locked group has 9 date clusters and the full-window NBA group 5. With that few clusters a t-stat near 2 is weaker than it looks.

## 10. Facts, hypotheses, and what this KILL does not cover

Verified in this run:

- Role-locked YES legs at 85-95c did not beat the ask after the fee in this file (n = 1,159, t = -0.08), and did not beat non-locked legs (t = +0.24).
- No definition variant, family or band produced a selected-group profit t-stat of +2 or more.
- All player legs in this band were priced close to fair: YES gap +0.37 points, NO gap -0.70 points; the taker fee turns both negative.

Hypotheses, not established:

- NFL role-locked YES floors may carry a small edge (+3.4c, t = +1.50, n = 165). At that effect size a forward test needs about 670 NFL role-locked legs for t = 3, roughly four times this sample.
- Newly listed NBA player floors on established teams may be overpriced (-5.5c, t = -1.98, n = 232), and first-time-listed NO legs may be the worst NO legs. Both would be veto rules, both are uncorrected single cells.

Not covered:

- True role stability (minutes, snaps, usage, starter status, injury context). The flag here is listing persistence in the 85-95c band, which also depends on where Kalshi sets its rungs. A real role measure would need box-score or lineup data joined by player and date.
- Protected (`*PROT`) series, which is what live YES player legs must use under the standing orders. An earlier brief (CLA-303, per my session notes, not re-checked here) found the Protected ask about 1.8c above the standard ask at the same mid; if that holds, Protected entry would make this result worse, not better.
- Resting (maker) entry at zero fee. Before the fee the role-locked YES gap is +0.56 points (t = +0.48), so removing the fee does not create a significant edge either.
- Combos. This is a single-contract test.

Forward-test sizing, for reference only: the role-locked YES group has an effective per-leg SD of about 0.40 after clustering, so t = 3 needs about 14,000 legs for a true +1c edge and about 3,500 for +2c.

## 11. Recommendation

- **KILL** "role-locked by listing persistence" as a selection rule for player YES floors at 85-95c. Do not add it to any pool filter, placer or Dabble rule.
- No live or production change is proposed. Nothing here should be promoted or paper-traded.
- If the idea is revisited, it should use a real role measure (minutes or snap share stability) fixed in advance, with the 5-of-5 persistence rule as the only carry-over, on games after 2026-12-26.

## 12. Reproduction

All files are in `research/claude_architect/reports/CLA-367_scripts/`:

- `PREREG.md`: definitions and the decision rule, written before outcome statistics.
- `cla367_lib.py`: loader with hash check, fee, splits, calendars, role-lock flags, cluster-robust OLS.
- `struct_check.py`: structural profile (prints no outcome statistics).
- `analyze.py`: builds `out/ledger.csv`, `out/ledger.md`, `out/key.json`.
- `scan.py`: counts large t-stats against the number of tests.
- `view.py`: prints chosen ledger rows.
- `check_claims.py`: spot checks behind narrative statements (unparsed game codes, warm-up share of zero-count legs, cell counts, absent dates).
- `check_alias.py`: the Jacksonville / Tennessee team-code robustness run (zero flags change).
- `test_cla367.py`: 10 tests, all passing (`python3 test_cla367.py`): fee and profit values (including a guard against the 100x fee error), split and band edges, game-code parsing, a hand-built role-lock example, strict no-look-ahead on the real file at four cut dates, outcome independence of the flags, and cluster SE against hand values.
- `build_report.py` + `report_body.md`: assemble this report; every table is generated from `out/ledger.csv`.

Run order: `python3 analyze.py`, `python3 test_cla367.py`, `python3 scan.py`, `python3 build_report.py`. No network, no database, no git change. Python 3.13 with numpy.

## Appendix A. Full variant ledger (935 rows, 394 variants)

Variant id = `<definition>.<yes|no>.<cell>`; definitions are in Section 2. In cell names a slash separates sport, family and band. For D0, D12 count rows and D13 warm-up rows the "locked" columns hold the whole group and there is no "not" group. For trend and controlled rows (`.trend`, `D1c`, `D2c`, `D7c`, `D9c`) "diff profit" is the regression coefficient and "n locked" / "n not" are the group sizes (for trend rows, the total n).

| variant id | split | n locked | hit | ask | profit | t | gap | t gap | n not | profit not | t not | gap not | diff profit | t diff |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| D0.yes.pooled | train | 33 | 0.879 | 0.878 | -0.0063 | -0.09 | +0.0012 | +0.02 | 0 |  |  |  |  |  |
| D0.yes.pooled | test | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.pooled | holdout | 2049 | 0.894 | 0.896 | -0.0081 | -1.02 | -0.0017 | -0.21 | 0 |  |  |  |  |  |
| D0.yes.pooled | test+holdout | 2587 | 0.896 | 0.893 | -0.0029 | -0.42 | +0.0037 | +0.53 | 0 |  |  |  |  |  |
| D0.yes.sport=NBA | holdout | 2048 | 0.894 | 0.896 | -0.0082 | -1.03 | -0.0017 | -0.22 | 0 |  |  |  |  |  |
| D0.yes.sport=NBA | test+holdout | 2048 | 0.894 | 0.896 | -0.0082 | -1.03 | -0.0017 | -0.22 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | train | 33 | 0.879 | 0.878 | -0.0063 | -0.09 | +0.0012 | +0.02 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | test | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.sport=NFL | test+holdout | 538 | 0.905 | 0.881 | +0.0169 | +1.15 | +0.0242 | +1.65 | 0 |  |  |  |  |  |
| D0.yes.sport=NHL | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.sport=NHL | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM | holdout | 415 | 0.920 | 0.892 | +0.0219 | +1.54 | +0.0286 | +2.02 | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM | test+holdout | 415 | 0.920 | 0.892 | +0.0219 | +1.54 | +0.0286 | +2.02 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST | holdout | 422 | 0.898 | 0.903 | -0.0107 | -0.74 | -0.0047 | -0.32 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST | test+holdout | 422 | 0.898 | 0.903 | -0.0107 | -0.74 | -0.0047 | -0.32 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS | holdout | 428 | 0.871 | 0.888 | -0.0230 | -1.37 | -0.0161 | -0.96 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS | test+holdout | 428 | 0.871 | 0.888 | -0.0230 | -1.37 | -0.0161 | -0.96 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB | holdout | 783 | 0.890 | 0.899 | -0.0147 | -1.44 | -0.0084 | -0.82 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB | test+holdout | 783 | 0.890 | 0.899 | -0.0147 | -1.44 | -0.0084 | -0.82 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing | train | 7 | 1.000 | 0.876 | +0.1167 | +15.96 | +0.1243 | +16.12 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing | test | 105 | 0.933 | 0.882 | +0.0445 | +1.60 | +0.0518 | +1.86 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing | test+holdout | 105 | 0.933 | 0.882 | +0.0445 | +1.60 | +0.0518 | +1.86 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving | train | 24 | 0.833 | 0.879 | -0.0532 | -0.57 | -0.0458 | -0.49 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving | test | 367 | 0.910 | 0.883 | +0.0202 | +1.31 | +0.0274 | +1.78 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving | test+holdout | 367 | 0.910 | 0.883 | +0.0202 | +1.31 | +0.0274 | +1.78 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing | train | 2 | 1.000 | 0.865 | +0.1268 | +26.73 | +0.1350 | +27.00 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing | test | 66 | 0.833 | 0.871 | -0.0453 | -1.00 | -0.0374 | -0.83 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing | test+holdout | 66 | 0.833 | 0.871 | -0.0453 | -1.00 | -0.0374 | -0.83 | 0 |  |  |  |  |  |
| D0.yes.NHL/NHL Points | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NHL/NHL Points | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.band=0.85-0.89 | train | 26 | 0.885 | 0.869 | +0.0074 | +0.08 | +0.0154 | +0.17 | 0 |  |  |  |  |  |
| D0.yes.band=0.85-0.89 | test | 392 | 0.895 | 0.868 | +0.0191 | +1.13 | +0.0271 | +1.60 | 0 |  |  |  |  |  |
| D0.yes.band=0.85-0.89 | holdout | 1002 | 0.876 | 0.871 | -0.0022 | -0.20 | +0.0057 | +0.52 | 0 |  |  |  |  |  |
| D0.yes.band=0.85-0.89 | test+holdout | 1394 | 0.882 | 0.870 | +0.0038 | +0.41 | +0.0117 | +1.27 | 0 |  |  |  |  |  |
| D0.yes.band=0.90-0.95 | train | 7 | 0.857 | 0.909 | -0.0572 | -0.34 | -0.0514 | -0.31 | 0 |  |  |  |  |  |
| D0.yes.band=0.90-0.95 | test | 146 | 0.932 | 0.915 | +0.0112 | +0.46 | +0.0166 | +0.69 | 0 |  |  |  |  |  |
| D0.yes.band=0.90-0.95 | holdout | 1047 | 0.911 | 0.920 | -0.0138 | -1.37 | -0.0087 | -0.86 | 0 |  |  |  |  |  |
| D0.yes.band=0.90-0.95 | test+holdout | 1193 | 0.914 | 0.919 | -0.0108 | -1.16 | -0.0056 | -0.61 | 0 |  |  |  |  |  |
| D0.yes.NBA/band=0.85-0.89 | holdout | 1001 | 0.876 | 0.871 | -0.0023 | -0.21 | +0.0056 | +0.50 | 0 |  |  |  |  |  |
| D0.yes.NBA/band=0.85-0.89 | test+holdout | 1001 | 0.876 | 0.871 | -0.0023 | -0.21 | +0.0056 | +0.50 | 0 |  |  |  |  |  |
| D0.yes.NBA/band=0.90-0.95 | holdout | 1047 | 0.911 | 0.920 | -0.0138 | -1.37 | -0.0087 | -0.86 | 0 |  |  |  |  |  |
| D0.yes.NBA/band=0.90-0.95 | test+holdout | 1047 | 0.911 | 0.920 | -0.0138 | -1.37 | -0.0087 | -0.86 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.85-0.89 | train | 26 | 0.885 | 0.869 | +0.0074 | +0.08 | +0.0154 | +0.17 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.85-0.89 | test | 392 | 0.895 | 0.868 | +0.0191 | +1.13 | +0.0271 | +1.60 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.85-0.89 | test+holdout | 392 | 0.895 | 0.868 | +0.0191 | +1.13 | +0.0271 | +1.60 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.90-0.95 | train | 7 | 0.857 | 0.909 | -0.0572 | -0.34 | -0.0514 | -0.31 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.90-0.95 | test | 146 | 0.932 | 0.915 | +0.0112 | +0.46 | +0.0166 | +0.69 | 0 |  |  |  |  |  |
| D0.yes.NFL/band=0.90-0.95 | test+holdout | 146 | 0.932 | 0.915 | +0.0112 | +0.46 | +0.0166 | +0.69 | 0 |  |  |  |  |  |
| D0.yes.NHL/band=0.85-0.89 | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NHL/band=0.85-0.89 | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM/band=0.85-0.89 | holdout | 219 | 0.922 | 0.871 | +0.0440 | +2.27 | +0.0518 | +2.68 | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM/band=0.85-0.89 | test+holdout | 219 | 0.922 | 0.871 | +0.0440 | +2.27 | +0.0518 | +2.68 | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM/band=0.90-0.95 | holdout | 196 | 0.918 | 0.916 | -0.0028 | -0.13 | +0.0026 | +0.12 | 0 |  |  |  |  |  |
| D0.yes.NBA/3PM/band=0.90-0.95 | test+holdout | 196 | 0.918 | 0.916 | -0.0028 | -0.13 | +0.0026 | +0.12 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST/band=0.85-0.89 | holdout | 185 | 0.903 | 0.873 | +0.0216 | +1.09 | +0.0293 | +1.47 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST/band=0.85-0.89 | test+holdout | 185 | 0.903 | 0.873 | +0.0216 | +1.09 | +0.0293 | +1.47 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST/band=0.90-0.95 | holdout | 237 | 0.895 | 0.926 | -0.0360 | -1.74 | -0.0312 | -1.51 | 0 |  |  |  |  |  |
| D0.yes.NBA/AST/band=0.90-0.95 | test+holdout | 237 | 0.895 | 0.926 | -0.0360 | -1.74 | -0.0312 | -1.51 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS/band=0.85-0.89 | holdout | 255 | 0.863 | 0.868 | -0.0132 | -0.58 | -0.0052 | -0.23 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS/band=0.85-0.89 | test+holdout | 255 | 0.863 | 0.868 | -0.0132 | -0.58 | -0.0052 | -0.23 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS/band=0.90-0.95 | holdout | 173 | 0.884 | 0.917 | -0.0375 | -1.56 | -0.0322 | -1.34 | 0 |  |  |  |  |  |
| D0.yes.NBA/PTS/band=0.90-0.95 | test+holdout | 173 | 0.884 | 0.917 | -0.0375 | -1.56 | -0.0322 | -1.34 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB/band=0.85-0.89 | holdout | 342 | 0.842 | 0.871 | -0.0368 | -1.82 | -0.0289 | -1.43 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB/band=0.85-0.89 | test+holdout | 342 | 0.842 | 0.871 | -0.0368 | -1.82 | -0.0289 | -1.43 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB/band=0.90-0.95 | holdout | 441 | 0.927 | 0.920 | +0.0024 | +0.20 | +0.0076 | +0.62 | 0 |  |  |  |  |  |
| D0.yes.NBA/REB/band=0.90-0.95 | test+holdout | 441 | 0.927 | 0.920 | +0.0024 | +0.20 | +0.0076 | +0.62 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.85-0.89 | train | 6 | 1.000 | 0.872 | +0.1205 | +15.04 | +0.1283 | +15.19 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.85-0.89 | test | 79 | 0.937 | 0.872 | +0.0572 | +1.74 | +0.0651 | +1.98 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.85-0.89 | test+holdout | 79 | 0.937 | 0.872 | +0.0572 | +1.74 | +0.0651 | +1.98 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.90-0.95 | train | 1 | 1.000 | 0.900 | +0.0937 |  | +0.1000 |  | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.90-0.95 | test | 26 | 0.923 | 0.912 | +0.0059 | +0.08 | +0.0115 | +0.16 | 0 |  |  |  |  |  |
| D0.yes.NFL/Passing/band=0.90-0.95 | test+holdout | 26 | 0.923 | 0.912 | +0.0059 | +0.08 | +0.0115 | +0.16 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.85-0.89 | train | 18 | 0.833 | 0.869 | -0.0435 | -0.34 | -0.0356 | -0.28 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.85-0.89 | test | 253 | 0.897 | 0.868 | +0.0215 | +1.15 | +0.0296 | +1.57 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.85-0.89 | test+holdout | 253 | 0.897 | 0.868 | +0.0215 | +1.15 | +0.0296 | +1.57 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.90-0.95 | train | 6 | 0.833 | 0.910 | -0.0824 | -0.43 | -0.0767 | -0.40 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.90-0.95 | test | 114 | 0.939 | 0.916 | +0.0173 | +0.83 | +0.0227 | +1.09 | 0 |  |  |  |  |  |
| D0.yes.NFL/Receiving/band=0.90-0.95 | test+holdout | 114 | 0.939 | 0.916 | +0.0173 | +0.83 | +0.0227 | +1.09 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing/band=0.85-0.89 | train | 2 | 1.000 | 0.865 | +0.1268 | +26.73 | +0.1350 | +27.00 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing/band=0.85-0.89 | test | 60 | 0.833 | 0.867 | -0.0416 | -0.87 | -0.0335 | -0.70 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing/band=0.85-0.89 | test+holdout | 60 | 0.833 | 0.867 | -0.0416 | -0.87 | -0.0335 | -0.70 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing/band=0.90-0.95 | test | 6 | 0.833 | 0.910 | -0.0824 | -0.49 | -0.0767 | -0.46 | 0 |  |  |  |  |  |
| D0.yes.NFL/Rushing/band=0.90-0.95 | test+holdout | 6 | 0.833 | 0.910 | -0.0824 | -0.49 | -0.0767 | -0.46 | 0 |  |  |  |  |  |
| D0.yes.NHL/NHL Points/band=0.85-0.89 | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NHL/NHL Points/band=0.85-0.89 | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.band3=0.85-0.87 | train | 17 | 0.882 | 0.861 | +0.0128 | +0.17 | +0.0212 | +0.27 | 0 |  |  |  |  |  |
| D0.yes.band3=0.85-0.87 | test | 267 | 0.888 | 0.861 | +0.0185 | +0.90 | +0.0269 | +1.31 | 0 |  |  |  |  |  |
| D0.yes.band3=0.85-0.87 | holdout | 577 | 0.860 | 0.860 | -0.0088 | -0.58 | -0.0004 | -0.02 | 0 |  |  |  |  |  |
| D0.yes.band3=0.85-0.87 | test+holdout | 844 | 0.868 | 0.860 | -0.0002 | -0.01 | +0.0082 | +0.68 | 0 |  |  |  |  |  |
| D0.yes.band3=0.88-0.91 | train | 14 | 0.857 | 0.891 | -0.0404 | -0.41 | -0.0336 | -0.34 | 0 |  |  |  |  |  |
| D0.yes.band3=0.88-0.91 | test | 213 | 0.911 | 0.893 | +0.0108 | +0.41 | +0.0175 | +0.67 | 0 |  |  |  |  |  |
| D0.yes.band3=0.88-0.91 | holdout | 901 | 0.901 | 0.895 | -0.0005 | -0.04 | +0.0060 | +0.51 | 0 |  |  |  |  |  |
| D0.yes.band3=0.88-0.91 | test+holdout | 1114 | 0.903 | 0.895 | +0.0016 | +0.16 | +0.0082 | +0.79 | 0 |  |  |  |  |  |
| D0.yes.band3=0.92-0.95 | train | 2 | 1.000 | 0.925 | +0.0701 |  | +0.0750 |  | 0 |  |  |  |  |  |
| D0.yes.band3=0.92-0.95 | test | 58 | 0.966 | 0.928 | +0.0324 | +1.35 | +0.0371 | +1.55 | 0 |  |  |  |  |  |
| D0.yes.band3=0.92-0.95 | holdout | 571 | 0.918 | 0.933 | -0.0195 | -1.64 | -0.0151 | -1.27 | 0 |  |  |  |  |  |
| D0.yes.band3=0.92-0.95 | test+holdout | 629 | 0.922 | 0.932 | -0.0147 | -1.34 | -0.0103 | -0.94 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.85-0.87 | holdout | 576 | 0.859 | 0.860 | -0.0090 | -0.59 | -0.0006 | -0.04 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.85-0.87 | test+holdout | 576 | 0.859 | 0.860 | -0.0090 | -0.59 | -0.0006 | -0.04 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.88-0.91 | holdout | 901 | 0.901 | 0.895 | -0.0005 | -0.04 | +0.0060 | +0.51 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.88-0.91 | test+holdout | 901 | 0.901 | 0.895 | -0.0005 | -0.04 | +0.0060 | +0.51 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.92-0.95 | holdout | 571 | 0.918 | 0.933 | -0.0195 | -1.64 | -0.0151 | -1.27 | 0 |  |  |  |  |  |
| D0.yes.NBA/band3=0.92-0.95 | test+holdout | 571 | 0.918 | 0.933 | -0.0195 | -1.64 | -0.0151 | -1.27 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.85-0.87 | train | 17 | 0.882 | 0.861 | +0.0128 | +0.17 | +0.0212 | +0.27 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.85-0.87 | test | 267 | 0.888 | 0.861 | +0.0185 | +0.90 | +0.0269 | +1.31 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.85-0.87 | test+holdout | 267 | 0.888 | 0.861 | +0.0185 | +0.90 | +0.0269 | +1.31 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.88-0.91 | train | 14 | 0.857 | 0.891 | -0.0404 | -0.41 | -0.0336 | -0.34 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.88-0.91 | test | 213 | 0.911 | 0.893 | +0.0108 | +0.41 | +0.0175 | +0.67 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.88-0.91 | test+holdout | 213 | 0.911 | 0.893 | +0.0108 | +0.41 | +0.0175 | +0.67 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.92-0.95 | train | 2 | 1.000 | 0.925 | +0.0701 |  | +0.0750 |  | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.92-0.95 | test | 58 | 0.966 | 0.928 | +0.0324 | +1.35 | +0.0371 | +1.55 | 0 |  |  |  |  |  |
| D0.yes.NFL/band3=0.92-0.95 | test+holdout | 58 | 0.966 | 0.928 | +0.0324 | +1.35 | +0.0371 | +1.55 | 0 |  |  |  |  |  |
| D0.yes.NHL/band3=0.85-0.87 | holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D0.yes.NHL/band3=0.85-0.87 | test+holdout | 1 | 1.000 | 0.860 | +0.1316 |  | +0.1400 |  | 0 |  |  |  |  |  |
| D1.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D1.yes.pooled | test | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.pooled | holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1055 | -0.0094 | -0.80 | -0.0029 | +0.0026 | +0.15 |
| D1.yes.pooled | test+holdout | 1159 | 0.900 | 0.894 | -0.0010 | -0.08 | +0.0056 | +0.48 | 1428 | -0.0045 | -0.46 | +0.0022 | +0.0036 | +0.24 |
| D1.yes.sport=NBA | holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1054 | -0.0095 | -0.82 | -0.0030 | +0.0027 | +0.16 |
| D1.yes.sport=NBA | test+holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 1054 | -0.0095 | -0.82 | -0.0030 | +0.0027 | +0.16 |
| D1.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D1.yes.sport=NFL | test | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.sport=NFL | test+holdout | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 373 | +0.0092 | +0.48 | +0.0165 | +0.0252 | +0.83 |
| D1.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NBA/3PM | holdout | 221 | 0.905 | 0.895 | +0.0036 | +0.16 | +0.0101 | +0.46 | 194 | +0.0427 | +2.57 | +0.0496 | -0.0391 | -1.47 |
| D1.yes.NBA/3PM | test+holdout | 221 | 0.905 | 0.895 | +0.0036 | +0.16 | +0.0101 | +0.46 | 194 | +0.0427 | +2.57 | +0.0496 | -0.0391 | -1.47 |
| D1.yes.NBA/AST | holdout | 206 | 0.913 | 0.903 | +0.0033 | +0.16 | +0.0093 | +0.44 | 216 | -0.0241 | -1.09 | -0.0180 | +0.0274 | +0.87 |
| D1.yes.NBA/AST | test+holdout | 206 | 0.913 | 0.903 | +0.0033 | +0.16 | +0.0093 | +0.44 | 216 | -0.0241 | -1.09 | -0.0180 | +0.0274 | +0.87 |
| D1.yes.NBA/PTS | holdout | 219 | 0.868 | 0.888 | -0.0277 | -1.11 | -0.0209 | -0.83 | 209 | -0.0181 | -0.83 | -0.0111 | -0.0097 | -0.29 |
| D1.yes.NBA/PTS | test+holdout | 219 | 0.868 | 0.888 | -0.0277 | -1.11 | -0.0209 | -0.83 | 209 | -0.0181 | -0.83 | -0.0111 | -0.0097 | -0.29 |
| D1.yes.NBA/REB | holdout | 348 | 0.899 | 0.899 | -0.0062 | -0.39 | +0.0000 | +0.00 | 435 | -0.0214 | -1.46 | -0.0151 | +0.0152 | +0.67 |
| D1.yes.NBA/REB | test+holdout | 348 | 0.899 | 0.899 | -0.0062 | -0.39 | +0.0000 | +0.00 | 435 | -0.0214 | -1.46 | -0.0151 | +0.0152 | +0.67 |
| D1.yes.NFL/Passing | train | 0 |  |  |  |  |  |  | 7 | +0.1167 | +15.96 | +0.1243 |  |  |
| D1.yes.NFL/Passing | test | 28 | 0.929 | 0.883 | +0.0382 | +0.84 | +0.0454 | +1.00 | 77 | +0.0468 | +1.41 | +0.0542 | -0.0087 | -0.16 |
| D1.yes.NFL/Passing | test+holdout | 28 | 0.929 | 0.883 | +0.0382 | +0.84 | +0.0454 | +1.00 | 77 | +0.0468 | +1.41 | +0.0542 | -0.0087 | -0.16 |
| D1.yes.NFL/Receiving | train | 0 |  |  |  |  |  |  | 24 | -0.0532 | -0.57 | -0.0458 |  |  |
| D1.yes.NFL/Receiving | test | 119 | 0.924 | 0.880 | +0.0373 | +1.41 | +0.0446 | +1.69 | 248 | +0.0121 | +0.55 | +0.0192 | +0.0252 | +0.73 |
| D1.yes.NFL/Receiving | test+holdout | 119 | 0.924 | 0.880 | +0.0373 | +1.41 | +0.0446 | +1.69 | 248 | +0.0121 | +0.55 | +0.0192 | +0.0252 | +0.73 |
| D1.yes.NFL/Rushing | train | 0 |  |  |  |  |  |  | 2 | +0.1268 | +26.73 | +0.1350 |  |  |
| D1.yes.NFL/Rushing | test | 18 | 0.889 | 0.871 | +0.0099 | +0.13 | +0.0178 | +0.23 | 48 | -0.0660 | -1.07 | -0.0581 | +0.0759 | +0.70 |
| D1.yes.NFL/Rushing | test+holdout | 18 | 0.889 | 0.871 | +0.0099 | +0.13 | +0.0178 | +0.23 | 48 | -0.0660 | -1.07 | -0.0581 | +0.0759 | +0.70 |
| D1.yes.NHL/NHL Points | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NHL/NHL Points | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D1.yes.band=0.85-0.89 | test | 123 | 0.919 | 0.868 | +0.0429 | +1.53 | +0.0509 | +1.81 | 269 | +0.0082 | +0.37 | +0.0162 | +0.0347 | +0.94 |
| D1.yes.band=0.85-0.89 | holdout | 460 | 0.872 | 0.870 | -0.0062 | -0.37 | +0.0017 | +0.10 | 542 | +0.0012 | +0.07 | +0.0091 | -0.0074 | -0.32 |
| D1.yes.band=0.85-0.89 | test+holdout | 583 | 0.882 | 0.870 | +0.0042 | +0.29 | +0.0121 | +0.84 | 811 | +0.0035 | +0.27 | +0.0114 | +0.0006 | +0.03 |
| D1.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D1.yes.band=0.90-0.95 | test | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D1.yes.band=0.90-0.95 | holdout | 534 | 0.918 | 0.920 | -0.0074 | -0.48 | -0.0022 | -0.15 | 513 | -0.0206 | -1.54 | -0.0154 | +0.0132 | +0.65 |
| D1.yes.band=0.90-0.95 | test+holdout | 576 | 0.918 | 0.919 | -0.0061 | -0.43 | -0.0010 | -0.07 | 617 | -0.0151 | -1.27 | -0.0099 | +0.0090 | +0.48 |
| D1.yes.NBA/band=0.85-0.89 | holdout | 460 | 0.872 | 0.870 | -0.0062 | -0.37 | +0.0017 | +0.10 | 541 | +0.0010 | +0.06 | +0.0088 | -0.0071 | -0.30 |
| D1.yes.NBA/band=0.85-0.89 | test+holdout | 460 | 0.872 | 0.870 | -0.0062 | -0.37 | +0.0017 | +0.10 | 541 | +0.0010 | +0.06 | +0.0088 | -0.0071 | -0.30 |
| D1.yes.NBA/band=0.90-0.95 | holdout | 534 | 0.918 | 0.920 | -0.0074 | -0.48 | -0.0022 | -0.15 | 513 | -0.0206 | -1.54 | -0.0154 | +0.0132 | +0.65 |
| D1.yes.NBA/band=0.90-0.95 | test+holdout | 534 | 0.918 | 0.920 | -0.0074 | -0.48 | -0.0022 | -0.15 | 513 | -0.0206 | -1.54 | -0.0154 | +0.0132 | +0.65 |
| D1.yes.NFL/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D1.yes.NFL/band=0.85-0.89 | test | 123 | 0.919 | 0.868 | +0.0429 | +1.53 | +0.0509 | +1.81 | 269 | +0.0082 | +0.37 | +0.0162 | +0.0347 | +0.94 |
| D1.yes.NFL/band=0.85-0.89 | test+holdout | 123 | 0.919 | 0.868 | +0.0429 | +1.53 | +0.0509 | +1.81 | 269 | +0.0082 | +0.37 | +0.0162 | +0.0347 | +0.94 |
| D1.yes.NFL/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D1.yes.NFL/band=0.90-0.95 | test | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D1.yes.NFL/band=0.90-0.95 | test+holdout | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D1.yes.NHL/band=0.85-0.89 | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NHL/band=0.85-0.89 | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NBA/3PM/band=0.85-0.89 | holdout | 106 | 0.906 | 0.871 | +0.0272 | +0.85 | +0.0351 | +1.09 | 113 | +0.0596 | +2.60 | +0.0675 | -0.0324 | -0.81 |
| D1.yes.NBA/3PM/band=0.85-0.89 | test+holdout | 106 | 0.906 | 0.871 | +0.0272 | +0.85 | +0.0351 | +1.09 | 113 | +0.0596 | +2.60 | +0.0675 | -0.0324 | -0.81 |
| D1.yes.NBA/3PM/band=0.90-0.95 | holdout | 115 | 0.904 | 0.917 | -0.0183 | -0.56 | -0.0130 | -0.40 | 81 | +0.0191 | +0.72 | +0.0246 | -0.0373 | -0.91 |
| D1.yes.NBA/3PM/band=0.90-0.95 | test+holdout | 115 | 0.904 | 0.917 | -0.0183 | -0.56 | -0.0130 | -0.40 | 81 | +0.0191 | +0.72 | +0.0246 | -0.0373 | -0.91 |
| D1.yes.NBA/AST/band=0.85-0.89 | holdout | 87 | 0.920 | 0.874 | +0.0374 | +1.33 | +0.0451 | +1.61 | 98 | +0.0075 | +0.25 | +0.0153 | +0.0299 | +0.71 |
| D1.yes.NBA/AST/band=0.85-0.89 | test+holdout | 87 | 0.920 | 0.874 | +0.0374 | +1.33 | +0.0451 | +1.61 | 98 | +0.0075 | +0.25 | +0.0153 | +0.0299 | +0.71 |
| D1.yes.NBA/AST/band=0.90-0.95 | holdout | 119 | 0.908 | 0.924 | -0.0217 | -0.79 | -0.0168 | -0.61 | 118 | -0.0504 | -1.69 | -0.0457 | +0.0287 | +0.71 |
| D1.yes.NBA/AST/band=0.90-0.95 | test+holdout | 119 | 0.908 | 0.924 | -0.0217 | -0.79 | -0.0168 | -0.61 | 118 | -0.0504 | -1.69 | -0.0457 | +0.0287 | +0.71 |
| D1.yes.NBA/PTS/band=0.85-0.89 | holdout | 127 | 0.850 | 0.868 | -0.0252 | -0.78 | -0.0172 | -0.53 | 128 | -0.0013 | -0.04 | +0.0067 | -0.0239 | -0.58 |
| D1.yes.NBA/PTS/band=0.85-0.89 | test+holdout | 127 | 0.850 | 0.868 | -0.0252 | -0.78 | -0.0172 | -0.53 | 128 | -0.0013 | -0.04 | +0.0067 | -0.0239 | -0.58 |
| D1.yes.NBA/PTS/band=0.90-0.95 | holdout | 92 | 0.891 | 0.917 | -0.0313 | -0.95 | -0.0260 | -0.79 | 81 | -0.0446 | -1.13 | -0.0393 | +0.0134 | +0.27 |
| D1.yes.NBA/PTS/band=0.90-0.95 | test+holdout | 92 | 0.891 | 0.917 | -0.0313 | -0.95 | -0.0260 | -0.79 | 81 | -0.0446 | -1.13 | -0.0393 | +0.0134 | +0.27 |
| D1.yes.NBA/REB/band=0.85-0.89 | holdout | 140 | 0.836 | 0.869 | -0.0413 | -1.37 | -0.0334 | -1.10 | 202 | -0.0336 | -1.11 | -0.0258 | -0.0077 | -0.19 |
| D1.yes.NBA/REB/band=0.85-0.89 | test+holdout | 140 | 0.836 | 0.869 | -0.0413 | -1.37 | -0.0334 | -1.10 | 202 | -0.0336 | -1.11 | -0.0258 | -0.0077 | -0.19 |
| D1.yes.NBA/REB/band=0.90-0.95 | holdout | 208 | 0.942 | 0.920 | +0.0174 | +1.08 | +0.0225 | +1.40 | 233 | -0.0109 | -0.57 | -0.0058 | +0.0282 | +1.08 |
| D1.yes.NBA/REB/band=0.90-0.95 | test+holdout | 208 | 0.942 | 0.920 | +0.0174 | +1.08 | +0.0225 | +1.40 | 233 | -0.0109 | -0.57 | -0.0058 | +0.0282 | +1.08 |
| D1.yes.NFL/Passing/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 6 | +0.1205 | +15.04 | +0.1283 |  |  |
| D1.yes.NFL/Passing/band=0.85-0.89 | test | 19 | 0.947 | 0.869 | +0.0700 | +1.37 | +0.0779 | +1.53 | 60 | +0.0532 | +1.35 | +0.0610 | +0.0167 | +0.26 |
| D1.yes.NFL/Passing/band=0.85-0.89 | test+holdout | 19 | 0.947 | 0.869 | +0.0700 | +1.37 | +0.0779 | +1.53 | 60 | +0.0532 | +1.35 | +0.0610 | +0.0167 | +0.26 |
| D1.yes.NFL/Passing/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 1 | +0.0937 |  | +0.1000 |  |  |
| D1.yes.NFL/Passing/band=0.90-0.95 | test | 9 | 0.889 | 0.912 | -0.0289 | -0.29 | -0.0233 | -0.24 | 17 | +0.0243 | +0.39 | +0.0300 | -0.0533 | -0.47 |
| D1.yes.NFL/Passing/band=0.90-0.95 | test+holdout | 9 | 0.889 | 0.912 | -0.0289 | -0.29 | -0.0233 | -0.24 | 17 | +0.0243 | +0.39 | +0.0300 | -0.0533 | -0.47 |
| D1.yes.NFL/Receiving/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 18 | -0.0435 | -0.34 | -0.0356 |  |  |
| D1.yes.NFL/Receiving/band=0.85-0.89 | test | 88 | 0.909 | 0.868 | +0.0332 | +0.98 | +0.0413 | +1.22 | 165 | +0.0153 | +0.59 | +0.0233 | +0.0179 | +0.41 |
| D1.yes.NFL/Receiving/band=0.85-0.89 | test+holdout | 88 | 0.909 | 0.868 | +0.0332 | +0.98 | +0.0413 | +1.22 | 165 | +0.0153 | +0.59 | +0.0233 | +0.0179 | +0.41 |
| D1.yes.NFL/Receiving/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 6 | -0.0824 | -0.43 | -0.0767 |  |  |
| D1.yes.NFL/Receiving/band=0.90-0.95 | test | 31 | 0.968 | 0.914 | +0.0487 | +1.49 | +0.0542 | +1.66 | 83 | +0.0056 | +0.19 | +0.0110 | +0.0430 | +0.99 |
| D1.yes.NFL/Receiving/band=0.90-0.95 | test+holdout | 31 | 0.968 | 0.914 | +0.0487 | +1.49 | +0.0542 | +1.66 | 83 | +0.0056 | +0.19 | +0.0110 | +0.0430 | +0.99 |
| D1.yes.NFL/Rushing/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 2 | +0.1268 | +26.73 | +0.1350 |  |  |
| D1.yes.NFL/Rushing/band=0.85-0.89 | test | 16 | 0.938 | 0.866 | +0.0637 | +1.05 | +0.0719 | +1.18 | 44 | -0.0799 | -1.15 | -0.0718 | +0.1436 | +1.42 |
| D1.yes.NFL/Rushing/band=0.85-0.89 | test+holdout | 16 | 0.938 | 0.866 | +0.0637 | +1.05 | +0.0719 | +1.18 | 44 | -0.0799 | -1.15 | -0.0718 | +0.1436 | +1.42 |
| D1.yes.NFL/Rushing/band=0.90-0.95 | test | 2 | 0.500 | 0.915 | -0.4204 | -0.85 | -0.4150 | -0.84 | 4 | +0.0866 | +19.20 | +0.0925 | -0.5071 | -1.18 |
| D1.yes.NFL/Rushing/band=0.90-0.95 | test+holdout | 2 | 0.500 | 0.915 | -0.4204 | -0.85 | -0.4150 | -0.84 | 4 | +0.0866 | +19.20 | +0.0925 | -0.5071 | -1.18 |
| D1.yes.NHL/NHL Points/band=0.85-0.89 | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NHL/NHL Points/band=0.85-0.89 | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.band3=0.85-0.87 | train | 0 |  |  |  |  |  |  | 17 | +0.0128 | +0.17 | +0.0212 |  |  |
| D1.yes.band3=0.85-0.87 | test | 83 | 0.928 | 0.860 | +0.0594 | +1.58 | +0.0678 | +1.80 | 184 | +0.0000 | +0.00 | +0.0084 | +0.0594 | +1.20 |
| D1.yes.band3=0.85-0.87 | holdout | 265 | 0.849 | 0.859 | -0.0183 | -0.85 | -0.0098 | -0.45 | 312 | -0.0007 | -0.03 | +0.0077 | -0.0176 | -0.59 |
| D1.yes.band3=0.85-0.87 | test+holdout | 348 | 0.868 | 0.859 | +0.0002 | +0.01 | +0.0087 | +0.47 | 496 | -0.0004 | -0.03 | +0.0079 | +0.0006 | +0.03 |
| D1.yes.band3=0.88-0.91 | train | 0 |  |  |  |  |  |  | 14 | -0.0404 | -0.41 | -0.0336 |  |  |
| D1.yes.band3=0.88-0.91 | test | 66 | 0.894 | 0.893 | -0.0056 | -0.12 | +0.0011 | +0.02 | 147 | +0.0182 | +0.76 | +0.0248 | -0.0238 | -0.51 |
| D1.yes.band3=0.88-0.91 | holdout | 428 | 0.900 | 0.896 | -0.0025 | -0.13 | +0.0040 | +0.20 | 473 | +0.0013 | +0.09 | +0.0079 | -0.0038 | -0.17 |
| D1.yes.band3=0.88-0.91 | test+holdout | 494 | 0.899 | 0.895 | -0.0029 | -0.16 | +0.0036 | +0.20 | 620 | +0.0053 | +0.45 | +0.0119 | -0.0082 | -0.40 |
| D1.yes.band3=0.92-0.95 | train | 0 |  |  |  |  |  |  | 2 | +0.0701 |  | +0.0750 |  |  |
| D1.yes.band3=0.92-0.95 | test | 16 | 1.000 | 0.925 | +0.0701 | +27.73 | +0.0750 | +27.85 | 42 | +0.0181 | +0.52 | +0.0226 | +0.0521 | +1.44 |
| D1.yes.band3=0.92-0.95 | holdout | 301 | 0.934 | 0.932 | -0.0028 | -0.18 | +0.0016 | +0.10 | 270 | -0.0381 | -2.08 | -0.0338 | +0.0353 | +1.47 |
| D1.yes.band3=0.92-0.95 | test+holdout | 317 | 0.937 | 0.932 | +0.0008 | +0.06 | +0.0053 | +0.36 | 312 | -0.0306 | -1.86 | -0.0262 | +0.0314 | +1.43 |
| D1.yes.NBA/band3=0.85-0.87 | holdout | 265 | 0.849 | 0.859 | -0.0183 | -0.85 | -0.0098 | -0.45 | 311 | -0.0011 | -0.05 | +0.0073 | -0.0172 | -0.57 |
| D1.yes.NBA/band3=0.85-0.87 | test+holdout | 265 | 0.849 | 0.859 | -0.0183 | -0.85 | -0.0098 | -0.45 | 311 | -0.0011 | -0.05 | +0.0073 | -0.0172 | -0.57 |
| D1.yes.NBA/band3=0.88-0.91 | holdout | 428 | 0.900 | 0.896 | -0.0025 | -0.13 | +0.0040 | +0.20 | 473 | +0.0013 | +0.09 | +0.0079 | -0.0038 | -0.17 |
| D1.yes.NBA/band3=0.88-0.91 | test+holdout | 428 | 0.900 | 0.896 | -0.0025 | -0.13 | +0.0040 | +0.20 | 473 | +0.0013 | +0.09 | +0.0079 | -0.0038 | -0.17 |
| D1.yes.NBA/band3=0.92-0.95 | holdout | 301 | 0.934 | 0.932 | -0.0028 | -0.18 | +0.0016 | +0.10 | 270 | -0.0381 | -2.08 | -0.0338 | +0.0353 | +1.47 |
| D1.yes.NBA/band3=0.92-0.95 | test+holdout | 301 | 0.934 | 0.932 | -0.0028 | -0.18 | +0.0016 | +0.10 | 270 | -0.0381 | -2.08 | -0.0338 | +0.0353 | +1.47 |
| D1.yes.NFL/band3=0.85-0.87 | train | 0 |  |  |  |  |  |  | 17 | +0.0128 | +0.17 | +0.0212 |  |  |
| D1.yes.NFL/band3=0.85-0.87 | test | 83 | 0.928 | 0.860 | +0.0594 | +1.58 | +0.0678 | +1.80 | 184 | +0.0000 | +0.00 | +0.0084 | +0.0594 | +1.20 |
| D1.yes.NFL/band3=0.85-0.87 | test+holdout | 83 | 0.928 | 0.860 | +0.0594 | +1.58 | +0.0678 | +1.80 | 184 | +0.0000 | +0.00 | +0.0084 | +0.0594 | +1.20 |
| D1.yes.NFL/band3=0.88-0.91 | train | 0 |  |  |  |  |  |  | 14 | -0.0404 | -0.41 | -0.0336 |  |  |
| D1.yes.NFL/band3=0.88-0.91 | test | 66 | 0.894 | 0.893 | -0.0056 | -0.12 | +0.0011 | +0.02 | 147 | +0.0182 | +0.76 | +0.0248 | -0.0238 | -0.51 |
| D1.yes.NFL/band3=0.88-0.91 | test+holdout | 66 | 0.894 | 0.893 | -0.0056 | -0.12 | +0.0011 | +0.02 | 147 | +0.0182 | +0.76 | +0.0248 | -0.0238 | -0.51 |
| D1.yes.NFL/band3=0.92-0.95 | train | 0 |  |  |  |  |  |  | 2 | +0.0701 |  | +0.0750 |  |  |
| D1.yes.NFL/band3=0.92-0.95 | test | 16 | 1.000 | 0.925 | +0.0701 | +27.73 | +0.0750 | +27.85 | 42 | +0.0181 | +0.52 | +0.0226 | +0.0521 | +1.44 |
| D1.yes.NFL/band3=0.92-0.95 | test+holdout | 16 | 1.000 | 0.925 | +0.0701 | +27.73 | +0.0750 | +27.85 | 42 | +0.0181 | +0.52 | +0.0226 | +0.0521 | +1.44 |
| D1.yes.NHL/band3=0.85-0.87 | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D1.yes.NHL/band3=0.85-0.87 | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D2.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D2.yes.pooled | test | 105 | 0.924 | 0.883 | +0.0333 | +1.07 | +0.0405 | +1.29 | 433 | +0.0130 | +0.76 | +0.0203 | +0.0203 | +0.61 |
| D2.yes.pooled | holdout | 721 | 0.908 | 0.903 | -0.0007 | -0.05 | +0.0054 | +0.38 | 1328 | -0.0122 | -1.13 | -0.0055 | +0.0115 | +0.69 |
| D2.yes.pooled | test+holdout | 826 | 0.910 | 0.901 | +0.0036 | +0.28 | +0.0098 | +0.76 | 1761 | -0.0060 | -0.68 | +0.0009 | +0.0096 | +0.64 |
| D2.yes.sport=NBA | holdout | 721 | 0.908 | 0.903 | -0.0007 | -0.05 | +0.0054 | +0.38 | 1327 | -0.0123 | -1.15 | -0.0056 | +0.0116 | +0.69 |
| D2.yes.sport=NBA | test+holdout | 721 | 0.908 | 0.903 | -0.0007 | -0.05 | +0.0054 | +0.38 | 1327 | -0.0123 | -1.15 | -0.0056 | +0.0116 | +0.69 |
| D2.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D2.yes.sport=NFL | test | 105 | 0.924 | 0.883 | +0.0333 | +1.07 | +0.0405 | +1.29 | 433 | +0.0130 | +0.76 | +0.0203 | +0.0203 | +0.61 |
| D2.yes.sport=NFL | test+holdout | 105 | 0.924 | 0.883 | +0.0333 | +1.07 | +0.0405 | +1.29 | 433 | +0.0130 | +0.76 | +0.0203 | +0.0203 | +0.61 |
| D2.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D2.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D2.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D2.yes.band=0.85-0.89 | test | 72 | 0.917 | 0.870 | +0.0392 | +1.05 | +0.0471 | +1.26 | 320 | +0.0146 | +0.74 | +0.0226 | +0.0246 | +0.59 |
| D2.yes.band=0.85-0.89 | holdout | 257 | 0.895 | 0.874 | +0.0134 | +0.68 | +0.0211 | +1.07 | 745 | -0.0076 | -0.50 | +0.0004 | +0.0210 | +0.86 |
| D2.yes.band=0.85-0.89 | test+holdout | 329 | 0.900 | 0.873 | +0.0191 | +1.11 | +0.0268 | +1.56 | 1065 | -0.0009 | -0.08 | +0.0070 | +0.0200 | +0.96 |
| D2.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D2.yes.band=0.90-0.95 | test | 33 | 0.939 | 0.913 | +0.0205 | +0.49 | +0.0261 | +0.62 | 113 | +0.0085 | +0.30 | +0.0139 | +0.0120 | +0.25 |
| D2.yes.band=0.90-0.95 | holdout | 464 | 0.916 | 0.919 | -0.0086 | -0.54 | -0.0034 | -0.21 | 583 | -0.0181 | -1.47 | -0.0130 | +0.0095 | +0.49 |
| D2.yes.band=0.90-0.95 | test+holdout | 497 | 0.918 | 0.919 | -0.0066 | -0.44 | -0.0014 | -0.10 | 696 | -0.0138 | -1.25 | -0.0086 | +0.0071 | +0.40 |
| D3.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D3.yes.pooled | test | 290 | 0.897 | 0.881 | +0.0081 | +0.37 | +0.0154 | +0.71 | 248 | +0.0273 | +1.34 | +0.0346 | -0.0192 | -0.62 |
| D3.yes.pooled | holdout | 1331 | 0.894 | 0.896 | -0.0089 | -0.87 | -0.0024 | -0.24 | 718 | -0.0068 | -0.42 | -0.0003 | -0.0021 | -0.12 |
| D3.yes.pooled | test+holdout | 1621 | 0.895 | 0.894 | -0.0058 | -0.63 | +0.0008 | +0.08 | 966 | +0.0019 | +0.15 | +0.0087 | -0.0078 | -0.53 |
| D3.yes.sport=NBA | holdout | 1331 | 0.894 | 0.896 | -0.0089 | -0.87 | -0.0024 | -0.24 | 717 | -0.0070 | -0.43 | -0.0004 | -0.0019 | -0.11 |
| D3.yes.sport=NBA | test+holdout | 1331 | 0.894 | 0.896 | -0.0089 | -0.87 | -0.0024 | -0.24 | 717 | -0.0070 | -0.43 | -0.0004 | -0.0019 | -0.11 |
| D3.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D3.yes.sport=NFL | test | 290 | 0.897 | 0.881 | +0.0081 | +0.37 | +0.0154 | +0.71 | 248 | +0.0273 | +1.34 | +0.0346 | -0.0192 | -0.62 |
| D3.yes.sport=NFL | test+holdout | 290 | 0.897 | 0.881 | +0.0081 | +0.37 | +0.0154 | +0.71 | 248 | +0.0273 | +1.34 | +0.0346 | -0.0192 | -0.62 |
| D3.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D3.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D3.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D3.yes.band=0.85-0.89 | test | 210 | 0.890 | 0.868 | +0.0142 | +0.63 | +0.0222 | +0.99 | 182 | +0.0247 | +0.92 | +0.0327 | -0.0105 | -0.29 |
| D3.yes.band=0.85-0.89 | holdout | 631 | 0.870 | 0.870 | -0.0083 | -0.58 | -0.0004 | -0.03 | 371 | +0.0082 | +0.34 | +0.0161 | -0.0165 | -0.63 |
| D3.yes.band=0.85-0.89 | test+holdout | 841 | 0.875 | 0.870 | -0.0027 | -0.22 | +0.0052 | +0.44 | 553 | +0.0136 | +0.74 | +0.0215 | -0.0163 | -0.79 |
| D3.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D3.yes.band=0.90-0.95 | test | 80 | 0.912 | 0.915 | -0.0079 | -0.23 | -0.0025 | -0.07 | 66 | +0.0344 | +1.25 | +0.0398 | -0.0423 | -0.98 |
| D3.yes.band=0.90-0.95 | holdout | 700 | 0.916 | 0.920 | -0.0094 | -0.76 | -0.0043 | -0.34 | 347 | -0.0228 | -1.35 | -0.0177 | +0.0135 | +0.65 |
| D3.yes.band=0.90-0.95 | test+holdout | 780 | 0.915 | 0.919 | -0.0092 | -0.80 | -0.0041 | -0.35 | 413 | -0.0137 | -0.93 | -0.0085 | +0.0045 | +0.24 |
| D4.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D4.yes.pooled | test | 85 | 0.918 | 0.879 | +0.0313 | +0.93 | +0.0387 | +1.15 | 453 | +0.0142 | +0.86 | +0.0215 | +0.0170 | +0.45 |
| D4.yes.pooled | holdout | 647 | 0.900 | 0.897 | -0.0040 | -0.22 | +0.0024 | +0.13 | 1402 | -0.0101 | -0.94 | -0.0036 | +0.0061 | +0.30 |
| D4.yes.pooled | test+holdout | 732 | 0.902 | 0.895 | +0.0001 | +0.01 | +0.0066 | +0.41 | 1855 | -0.0041 | -0.46 | +0.0026 | +0.0042 | +0.23 |
| D4.yes.sport=NBA | holdout | 647 | 0.900 | 0.897 | -0.0040 | -0.22 | +0.0024 | +0.13 | 1401 | -0.0102 | -0.95 | -0.0037 | +0.0062 | +0.31 |
| D4.yes.sport=NBA | test+holdout | 647 | 0.900 | 0.897 | -0.0040 | -0.22 | +0.0024 | +0.13 | 1401 | -0.0102 | -0.95 | -0.0037 | +0.0062 | +0.31 |
| D4.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D4.yes.sport=NFL | test | 85 | 0.918 | 0.879 | +0.0313 | +0.93 | +0.0387 | +1.15 | 453 | +0.0142 | +0.86 | +0.0215 | +0.0170 | +0.45 |
| D4.yes.sport=NFL | test+holdout | 85 | 0.918 | 0.879 | +0.0313 | +0.93 | +0.0387 | +1.15 | 453 | +0.0142 | +0.86 | +0.0215 | +0.0170 | +0.45 |
| D4.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D4.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D4.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D4.yes.band=0.85-0.89 | test | 65 | 0.892 | 0.869 | +0.0156 | +0.36 | +0.0235 | +0.55 | 327 | +0.0198 | +1.06 | +0.0278 | -0.0042 | -0.09 |
| D4.yes.band=0.85-0.89 | holdout | 294 | 0.884 | 0.870 | +0.0061 | +0.29 | +0.0140 | +0.66 | 708 | -0.0056 | -0.35 | +0.0022 | +0.0118 | +0.46 |
| D4.yes.band=0.85-0.89 | test+holdout | 359 | 0.886 | 0.870 | +0.0078 | +0.42 | +0.0157 | +0.84 | 1035 | +0.0024 | +0.20 | +0.0103 | +0.0054 | +0.25 |
| D4.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D4.yes.band=0.90-0.95 | test | 20 | 1.000 | 0.912 | +0.0824 | +29.98 | +0.0880 | +30.16 | 126 | -0.0001 | -0.00 | +0.0053 | +0.0825 | +2.82 |
| D4.yes.band=0.90-0.95 | holdout | 353 | 0.912 | 0.919 | -0.0124 | -0.56 | -0.0073 | -0.33 | 694 | -0.0146 | -1.37 | -0.0095 | +0.0022 | +0.09 |
| D4.yes.band=0.90-0.95 | test+holdout | 373 | 0.917 | 0.919 | -0.0073 | -0.35 | -0.0021 | -0.10 | 820 | -0.0124 | -1.27 | -0.0072 | +0.0050 | +0.21 |
| D5.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D5.yes.pooled | test | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 498 | +0.0132 | +0.84 | +0.0205 | +0.0504 | +1.11 |
| D5.yes.pooled | holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 1699 | -0.0125 | -1.41 | -0.0060 | +0.0254 | +1.18 |
| D5.yes.pooled | test+holdout | 390 | 0.921 | 0.896 | +0.0181 | +0.94 | +0.0246 | +1.27 | 2197 | -0.0067 | -0.87 | +0.0000 | +0.0248 | +1.26 |
| D5.yes.sport=NBA | holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 1698 | -0.0126 | -1.43 | -0.0061 | +0.0255 | +1.19 |
| D5.yes.sport=NBA | test+holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 1698 | -0.0126 | -1.43 | -0.0061 | +0.0255 | +1.19 |
| D5.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D5.yes.sport=NFL | test | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 498 | +0.0132 | +0.84 | +0.0205 | +0.0504 | +1.11 |
| D5.yes.sport=NFL | test+holdout | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 498 | +0.0132 | +0.84 | +0.0205 | +0.0504 | +1.11 |
| D5.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D5.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D5.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D5.yes.band=0.85-0.89 | test | 31 | 0.935 | 0.871 | +0.0567 | +1.09 | +0.0645 | +1.24 | 361 | +0.0158 | +0.87 | +0.0239 | +0.0408 | +0.75 |
| D5.yes.band=0.85-0.89 | holdout | 152 | 0.901 | 0.870 | +0.0230 | +0.80 | +0.0309 | +1.08 | 850 | -0.0067 | -0.51 | +0.0012 | +0.0297 | +0.97 |
| D5.yes.band=0.85-0.89 | test+holdout | 183 | 0.907 | 0.870 | +0.0287 | +1.17 | +0.0366 | +1.49 | 1211 | +0.0000 | +0.00 | +0.0079 | +0.0287 | +1.09 |
| D5.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D5.yes.band=0.90-0.95 | test | 9 | 1.000 | 0.907 | +0.0874 | +34.17 | +0.0933 | +34.40 | 137 | +0.0062 | +0.24 | +0.0116 | +0.0812 | +3.13 |
| D5.yes.band=0.90-0.95 | holdout | 198 | 0.929 | 0.919 | +0.0052 | +0.23 | +0.0104 | +0.46 | 849 | -0.0183 | -1.76 | -0.0132 | +0.0235 | +1.04 |
| D5.yes.band=0.90-0.95 | test+holdout | 207 | 0.932 | 0.918 | +0.0088 | +0.41 | +0.0140 | +0.66 | 986 | -0.0149 | -1.58 | -0.0097 | +0.0237 | +1.10 |
| D6.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D6.yes.pooled | test | 157 | 0.917 | 0.880 | +0.0297 | +1.24 | +0.0371 | +1.55 | 381 | +0.0117 | +0.62 | +0.0190 | +0.0181 | +0.58 |
| D6.yes.pooled | holdout | 818 | 0.892 | 0.897 | -0.0106 | -0.74 | -0.0042 | -0.29 | 1231 | -0.0065 | -0.63 | +0.0000 | -0.0041 | -0.24 |
| D6.yes.pooled | test+holdout | 975 | 0.896 | 0.894 | -0.0041 | -0.33 | +0.0025 | +0.19 | 1612 | -0.0022 | -0.25 | +0.0045 | -0.0019 | -0.13 |
| D6.yes.sport=NBA | holdout | 818 | 0.892 | 0.897 | -0.0106 | -0.74 | -0.0042 | -0.29 | 1230 | -0.0066 | -0.65 | -0.0001 | -0.0040 | -0.24 |
| D6.yes.sport=NBA | test+holdout | 818 | 0.892 | 0.897 | -0.0106 | -0.74 | -0.0042 | -0.29 | 1230 | -0.0066 | -0.65 | -0.0001 | -0.0040 | -0.24 |
| D6.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D6.yes.sport=NFL | test | 157 | 0.917 | 0.880 | +0.0297 | +1.24 | +0.0371 | +1.55 | 381 | +0.0117 | +0.62 | +0.0190 | +0.0181 | +0.58 |
| D6.yes.sport=NFL | test+holdout | 157 | 0.917 | 0.880 | +0.0297 | +1.24 | +0.0371 | +1.55 | 381 | +0.0117 | +0.62 | +0.0190 | +0.0181 | +0.58 |
| D6.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D6.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D6.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D6.yes.band=0.85-0.89 | test | 115 | 0.913 | 0.868 | +0.0370 | +1.25 | +0.0450 | +1.52 | 277 | +0.0116 | +0.54 | +0.0196 | +0.0254 | +0.66 |
| D6.yes.band=0.85-0.89 | holdout | 371 | 0.860 | 0.870 | -0.0182 | -0.90 | -0.0103 | -0.51 | 631 | +0.0072 | +0.50 | +0.0151 | -0.0254 | -1.02 |
| D6.yes.band=0.85-0.89 | test+holdout | 486 | 0.872 | 0.870 | -0.0051 | -0.30 | +0.0028 | +0.17 | 908 | +0.0086 | +0.74 | +0.0165 | -0.0137 | -0.66 |
| D6.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D6.yes.band=0.90-0.95 | test | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D6.yes.band=0.90-0.95 | holdout | 447 | 0.919 | 0.919 | -0.0044 | -0.31 | +0.0009 | +0.06 | 600 | -0.0209 | -1.57 | -0.0158 | +0.0165 | +0.89 |
| D6.yes.band=0.90-0.95 | test+holdout | 489 | 0.920 | 0.918 | -0.0032 | -0.24 | +0.0021 | +0.16 | 704 | -0.0161 | -1.34 | -0.0110 | +0.0129 | +0.75 |
| D7.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D7.yes.pooled | test | 166 | 0.922 | 0.879 | +0.0349 | +1.53 | +0.0423 | +1.86 | 372 | +0.0089 | +0.46 | +0.0162 | +0.0260 | +0.85 |
| D7.yes.pooled | holdout | 1000 | 0.896 | 0.897 | -0.0072 | -0.56 | -0.0008 | -0.06 | 1049 | -0.0091 | -0.78 | -0.0025 | +0.0019 | +0.11 |
| D7.yes.pooled | test+holdout | 1166 | 0.900 | 0.894 | -0.0012 | -0.10 | +0.0054 | +0.47 | 1421 | -0.0044 | -0.45 | +0.0024 | +0.0032 | +0.21 |
| D7.yes.sport=NBA | holdout | 1000 | 0.896 | 0.897 | -0.0072 | -0.56 | -0.0008 | -0.06 | 1048 | -0.0092 | -0.80 | -0.0027 | +0.0020 | +0.12 |
| D7.yes.sport=NBA | test+holdout | 1000 | 0.896 | 0.897 | -0.0072 | -0.56 | -0.0008 | -0.06 | 1048 | -0.0092 | -0.80 | -0.0027 | +0.0020 | +0.12 |
| D7.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D7.yes.sport=NFL | test | 166 | 0.922 | 0.879 | +0.0349 | +1.53 | +0.0423 | +1.86 | 372 | +0.0089 | +0.46 | +0.0162 | +0.0260 | +0.85 |
| D7.yes.sport=NFL | test+holdout | 166 | 0.922 | 0.879 | +0.0349 | +1.53 | +0.0423 | +1.86 | 372 | +0.0089 | +0.46 | +0.0162 | +0.0260 | +0.85 |
| D7.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D7.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D7.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D7.yes.band=0.85-0.89 | test | 124 | 0.919 | 0.868 | +0.0434 | +1.56 | +0.0515 | +1.84 | 268 | +0.0078 | +0.35 | +0.0158 | +0.0356 | +0.97 |
| D7.yes.band=0.85-0.89 | holdout | 463 | 0.870 | 0.870 | -0.0075 | -0.45 | +0.0004 | +0.03 | 539 | +0.0024 | +0.14 | +0.0102 | -0.0098 | -0.42 |
| D7.yes.band=0.85-0.89 | test+holdout | 587 | 0.881 | 0.870 | +0.0033 | +0.23 | +0.0112 | +0.78 | 807 | +0.0042 | +0.33 | +0.0121 | -0.0009 | -0.04 |
| D7.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D7.yes.band=0.90-0.95 | test | 42 | 0.929 | 0.913 | +0.0097 | +0.26 | +0.0152 | +0.40 | 104 | +0.0118 | +0.40 | +0.0172 | -0.0021 | -0.05 |
| D7.yes.band=0.90-0.95 | holdout | 537 | 0.918 | 0.920 | -0.0069 | -0.46 | -0.0018 | -0.12 | 510 | -0.0211 | -1.57 | -0.0160 | +0.0142 | +0.71 |
| D7.yes.band=0.90-0.95 | test+holdout | 579 | 0.919 | 0.919 | -0.0057 | -0.40 | -0.0006 | -0.04 | 614 | -0.0156 | -1.30 | -0.0104 | +0.0098 | +0.53 |
| D8.yes.pooled | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D8.yes.pooled | test | 0 |  |  |  |  |  |  | 538 | +0.0169 | +1.15 | +0.0242 |  |  |
| D8.yes.pooled | holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 1703 | -0.0100 | -1.15 | -0.0035 | +0.0112 | +0.53 |
| D8.yes.pooled | test+holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 2241 | -0.0036 | -0.47 | +0.0031 | +0.0047 | +0.23 |
| D8.yes.sport=NBA | holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 1702 | -0.0101 | -1.16 | -0.0036 | +0.0113 | +0.54 |
| D8.yes.sport=NBA | test+holdout | 346 | 0.905 | 0.897 | +0.0012 | +0.06 | +0.0076 | +0.37 | 1702 | -0.0101 | -1.16 | -0.0036 | +0.0113 | +0.54 |
| D8.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 33 | -0.0063 | -0.09 | +0.0012 |  |  |
| D8.yes.sport=NFL | test | 0 |  |  |  |  |  |  | 538 | +0.0169 | +1.15 | +0.0242 |  |  |
| D8.yes.sport=NFL | test+holdout | 0 |  |  |  |  |  |  | 538 | +0.0169 | +1.15 | +0.0242 |  |  |
| D8.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D8.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D8.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 26 | +0.0074 | +0.08 | +0.0154 |  |  |
| D8.yes.band=0.85-0.89 | test | 0 |  |  |  |  |  |  | 392 | +0.0191 | +1.13 | +0.0271 |  |  |
| D8.yes.band=0.85-0.89 | holdout | 155 | 0.865 | 0.871 | -0.0141 | -0.49 | -0.0063 | -0.22 | 847 | -0.0000 | -0.00 | +0.0079 | -0.0141 | -0.40 |
| D8.yes.band=0.85-0.89 | test+holdout | 155 | 0.865 | 0.871 | -0.0141 | -0.49 | -0.0063 | -0.22 | 1239 | +0.0060 | +0.59 | +0.0139 | -0.0202 | -0.63 |
| D8.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D8.yes.band=0.90-0.95 | test | 0 |  |  |  |  |  |  | 146 | +0.0112 | +0.46 | +0.0166 |  |  |
| D8.yes.band=0.90-0.95 | holdout | 191 | 0.937 | 0.918 | +0.0136 | +0.65 | +0.0188 | +0.90 | 856 | -0.0200 | -1.86 | -0.0148 | +0.0335 | +1.55 |
| D8.yes.band=0.90-0.95 | test+holdout | 191 | 0.937 | 0.918 | +0.0136 | +0.65 | +0.0188 | +0.90 | 1002 | -0.0154 | -1.60 | -0.0103 | +0.0290 | +1.36 |
| D9.yes.pooled | test | 53 | 0.925 | 0.876 | +0.0409 | +0.95 | +0.0485 | +1.13 | 10 | +0.0211 | +0.19 | +0.0290 | +0.0198 | +0.16 |
| D9.yes.pooled | holdout | 584 | 0.902 | 0.897 | -0.0013 | -0.07 | +0.0051 | +0.28 | 91 | -0.0565 | -1.40 | -0.0501 | +0.0552 | +1.21 |
| D9.yes.pooled | test+holdout | 637 | 0.904 | 0.896 | +0.0022 | +0.13 | +0.0087 | +0.51 | 101 | -0.0489 | -1.29 | -0.0423 | +0.0510 | +1.24 |
| D9.yes.sport=NBA | holdout | 584 | 0.902 | 0.897 | -0.0013 | -0.07 | +0.0051 | +0.28 | 91 | -0.0565 | -1.40 | -0.0501 | +0.0552 | +1.21 |
| D9.yes.sport=NBA | test+holdout | 584 | 0.902 | 0.897 | -0.0013 | -0.07 | +0.0051 | +0.28 | 91 | -0.0565 | -1.40 | -0.0501 | +0.0552 | +1.21 |
| D9.yes.sport=NFL | test | 53 | 0.925 | 0.876 | +0.0409 | +0.95 | +0.0485 | +1.13 | 10 | +0.0211 | +0.19 | +0.0290 | +0.0198 | +0.16 |
| D9.yes.sport=NFL | test+holdout | 53 | 0.925 | 0.876 | +0.0409 | +0.95 | +0.0485 | +1.13 | 10 | +0.0211 | +0.19 | +0.0290 | +0.0198 | +0.16 |
| D9.yes.band=0.85-0.89 | test | 44 | 0.909 | 0.870 | +0.0314 | +0.61 | +0.0393 | +0.76 | 10 | +0.0211 | +0.19 | +0.0290 | +0.0103 | +0.08 |
| D9.yes.band=0.85-0.89 | holdout | 270 | 0.881 | 0.870 | +0.0035 | +0.16 | +0.0114 | +0.54 | 45 | -0.0548 | -0.89 | -0.0469 | +0.0583 | +0.89 |
| D9.yes.band=0.85-0.89 | test+holdout | 314 | 0.885 | 0.870 | +0.0074 | +0.38 | +0.0153 | +0.78 | 55 | -0.0410 | -0.78 | -0.0331 | +0.0484 | +0.85 |
| D9.yes.band=0.90-0.95 | test | 9 | 1.000 | 0.907 | +0.0874 | +34.17 | +0.0933 | +34.40 | 0 |  |  |  |  |  |
| D9.yes.band=0.90-0.95 | holdout | 314 | 0.920 | 0.921 | -0.0055 | -0.24 | -0.0004 | -0.02 | 46 | -0.0582 | -1.09 | -0.0533 | +0.0528 | +0.93 |
| D9.yes.band=0.90-0.95 | test+holdout | 323 | 0.923 | 0.920 | -0.0029 | -0.13 | +0.0022 | +0.10 | 46 | -0.0582 | -1.09 | -0.0533 | +0.0553 | +0.98 |
| D10.yes.pooled | train | 0 |  |  |  |  |  |  | 20 | -0.0845 | -0.99 | -0.0770 |  |  |
| D10.yes.pooled | test | 160 | 0.919 | 0.878 | +0.0332 | +1.41 | +0.0406 | +1.72 | 361 | +0.0086 | +0.46 | +0.0159 | +0.0245 | +0.80 |
| D10.yes.pooled | holdout | 682 | 0.908 | 0.898 | +0.0034 | +0.23 | +0.0097 | +0.66 | 740 | -0.0102 | -0.78 | -0.0036 | +0.0136 | +0.69 |
| D10.yes.pooled | test+holdout | 842 | 0.910 | 0.894 | +0.0090 | +0.71 | +0.0156 | +1.23 | 1101 | -0.0040 | -0.39 | +0.0028 | +0.0130 | +0.78 |
| D10.yes.sport=NBA | holdout | 682 | 0.908 | 0.898 | +0.0034 | +0.23 | +0.0097 | +0.66 | 739 | -0.0104 | -0.80 | -0.0038 | +0.0137 | +0.70 |
| D10.yes.sport=NBA | test+holdout | 682 | 0.908 | 0.898 | +0.0034 | +0.23 | +0.0097 | +0.66 | 739 | -0.0104 | -0.80 | -0.0038 | +0.0137 | +0.70 |
| D10.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 20 | -0.0845 | -0.99 | -0.0770 |  |  |
| D10.yes.sport=NFL | test | 160 | 0.919 | 0.878 | +0.0332 | +1.41 | +0.0406 | +1.72 | 361 | +0.0086 | +0.46 | +0.0159 | +0.0245 | +0.80 |
| D10.yes.sport=NFL | test+holdout | 160 | 0.919 | 0.878 | +0.0332 | +1.41 | +0.0406 | +1.72 | 361 | +0.0086 | +0.46 | +0.0159 | +0.0245 | +0.80 |
| D10.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D10.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D10.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 16 | -0.0660 | -0.50 | -0.0581 |  |  |
| D10.yes.band=0.85-0.89 | test | 123 | 0.919 | 0.868 | +0.0429 | +1.53 | +0.0509 | +1.81 | 261 | +0.0084 | +0.38 | +0.0164 | +0.0345 | +0.93 |
| D10.yes.band=0.85-0.89 | holdout | 308 | 0.893 | 0.870 | +0.0146 | +0.78 | +0.0225 | +1.19 | 387 | +0.0097 | +0.54 | +0.0175 | +0.0050 | +0.18 |
| D10.yes.band=0.85-0.89 | test+holdout | 431 | 0.900 | 0.870 | +0.0227 | +1.46 | +0.0306 | +1.97 | 648 | +0.0091 | +0.66 | +0.0170 | +0.0136 | +0.62 |
| D10.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 4 | -0.1587 | -0.55 | -0.1525 |  |  |
| D10.yes.band=0.90-0.95 | test | 37 | 0.919 | 0.912 | +0.0009 | +0.02 | +0.0065 | +0.16 | 100 | +0.0093 | +0.30 | +0.0147 | -0.0084 | -0.17 |
| D10.yes.band=0.90-0.95 | holdout | 374 | 0.920 | 0.921 | -0.0059 | -0.32 | -0.0008 | -0.04 | 353 | -0.0319 | -1.90 | -0.0267 | +0.0260 | +1.04 |
| D10.yes.band=0.90-0.95 | test+holdout | 411 | 0.920 | 0.920 | -0.0053 | -0.30 | -0.0001 | -0.01 | 453 | -0.0228 | -1.60 | -0.0176 | +0.0175 | +0.78 |
| D11.yes.pooled | train | 0 |  |  |  |  |  |  | 27 | -0.0366 | -0.48 | -0.0293 |  |  |
| D11.yes.pooled | test | 124 | 0.903 | 0.885 | +0.0115 | +0.41 | +0.0186 | +0.67 | 286 | +0.0122 | +0.63 | +0.0192 | -0.0006 | -0.02 |
| D11.yes.pooled | holdout | 990 | 0.897 | 0.897 | -0.0064 | -0.49 | -0.0000 | -0.00 | 1054 | -0.0095 | -0.81 | -0.0030 | +0.0031 | +0.18 |
| D11.yes.pooled | test+holdout | 1114 | 0.898 | 0.896 | -0.0044 | -0.37 | +0.0021 | +0.17 | 1340 | -0.0049 | -0.50 | +0.0017 | +0.0005 | +0.03 |
| D11.yes.sport=NBA | holdout | 990 | 0.897 | 0.897 | -0.0064 | -0.49 | -0.0000 | -0.00 | 1053 | -0.0097 | -0.82 | -0.0031 | +0.0032 | +0.19 |
| D11.yes.sport=NBA | test+holdout | 990 | 0.897 | 0.897 | -0.0064 | -0.49 | -0.0000 | -0.00 | 1053 | -0.0097 | -0.82 | -0.0031 | +0.0032 | +0.19 |
| D11.yes.sport=NFL | train | 0 |  |  |  |  |  |  | 27 | -0.0366 | -0.48 | -0.0293 |  |  |
| D11.yes.sport=NFL | test | 124 | 0.903 | 0.885 | +0.0115 | +0.41 | +0.0186 | +0.67 | 286 | +0.0122 | +0.63 | +0.0192 | -0.0006 | -0.02 |
| D11.yes.sport=NFL | test+holdout | 124 | 0.903 | 0.885 | +0.0115 | +0.41 | +0.0186 | +0.67 | 286 | +0.0122 | +0.63 | +0.0192 | -0.0006 | -0.02 |
| D11.yes.sport=NHL | holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D11.yes.sport=NHL | test+holdout | 0 |  |  |  |  |  |  | 1 | +0.1316 |  | +0.1400 |  |  |
| D11.yes.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 20 | -0.0293 | -0.25 | -0.0215 |  |  |
| D11.yes.band=0.85-0.89 | test | 83 | 0.892 | 0.870 | +0.0133 | +0.37 | +0.0212 | +0.59 | 186 | +0.0086 | +0.33 | +0.0165 | +0.0047 | +0.10 |
| D11.yes.band=0.85-0.89 | holdout | 456 | 0.873 | 0.870 | -0.0053 | -0.31 | +0.0026 | +0.16 | 541 | +0.0009 | +0.06 | +0.0088 | -0.0062 | -0.27 |
| D11.yes.band=0.85-0.89 | test+holdout | 539 | 0.876 | 0.870 | -0.0024 | -0.16 | +0.0055 | +0.36 | 727 | +0.0029 | +0.21 | +0.0108 | -0.0053 | -0.26 |
| D11.yes.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 7 | -0.0572 | -0.34 | -0.0514 |  |  |
| D11.yes.band=0.90-0.95 | test | 41 | 0.927 | 0.913 | +0.0079 | +0.20 | +0.0134 | +0.34 | 100 | +0.0187 | +0.66 | +0.0241 | -0.0108 | -0.23 |
| D11.yes.band=0.90-0.95 | holdout | 534 | 0.918 | 0.920 | -0.0074 | -0.48 | -0.0022 | -0.15 | 513 | -0.0206 | -1.54 | -0.0154 | +0.0132 | +0.65 |
| D11.yes.band=0.90-0.95 | test+holdout | 575 | 0.918 | 0.919 | -0.0063 | -0.44 | -0.0011 | -0.08 | 613 | -0.0142 | -1.19 | -0.0090 | +0.0079 | +0.42 |
| D0.no.pooled | train | 369 | 0.913 | 0.912 | -0.0043 | -0.23 | +0.0012 | +0.06 | 0 |  |  |  |  |  |
| D0.no.pooled | test | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.pooled | holdout | 5115 | 0.892 | 0.900 | -0.0139 | -3.01 | -0.0077 | -1.66 | 0 |  |  |  |  |  |
| D0.no.pooled | test+holdout | 9582 | 0.897 | 0.904 | -0.0130 | -2.92 | -0.0070 | -1.57 | 0 |  |  |  |  |  |
| D0.no.sport=NBA | holdout | 4057 | 0.893 | 0.900 | -0.0136 | -2.79 | -0.0074 | -1.51 | 0 |  |  |  |  |  |
| D0.no.sport=NBA | test+holdout | 4057 | 0.893 | 0.900 | -0.0136 | -2.79 | -0.0074 | -1.51 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | train | 369 | 0.913 | 0.912 | -0.0043 | -0.23 | +0.0012 | +0.06 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | test | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.sport=NFL | test+holdout | 4467 | 0.903 | 0.909 | -0.0119 | -1.49 | -0.0061 | -0.77 | 0 |  |  |  |  |  |
| D0.no.sport=NHL | holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |
| D0.no.sport=NHL | test+holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM | holdout | 1178 | 0.900 | 0.901 | -0.0075 | -0.65 | -0.0013 | -0.11 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM | test+holdout | 1178 | 0.900 | 0.901 | -0.0075 | -0.65 | -0.0013 | -0.11 | 0 |  |  |  |  |  |
| D0.no.NBA/AST | holdout | 791 | 0.891 | 0.900 | -0.0154 | -1.52 | -0.0092 | -0.91 | 0 |  |  |  |  |  |
| D0.no.NBA/AST | test+holdout | 791 | 0.891 | 0.900 | -0.0154 | -1.52 | -0.0092 | -0.91 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS | holdout | 1102 | 0.886 | 0.900 | -0.0202 | -2.34 | -0.0139 | -1.61 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS | test+holdout | 1102 | 0.886 | 0.900 | -0.0202 | -2.34 | -0.0139 | -1.61 | 0 |  |  |  |  |  |
| D0.no.NBA/REB | holdout | 986 | 0.894 | 0.899 | -0.0121 | -1.35 | -0.0059 | -0.65 | 0 |  |  |  |  |  |
| D0.no.NBA/REB | test+holdout | 986 | 0.894 | 0.899 | -0.0121 | -1.35 | -0.0059 | -0.65 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing | train | 23 | 0.957 | 0.924 | +0.0273 | +0.59 | +0.0322 | +0.69 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing | test | 256 | 0.898 | 0.907 | -0.0149 | -0.60 | -0.0091 | -0.36 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing | test+holdout | 256 | 0.898 | 0.907 | -0.0149 | -0.60 | -0.0091 | -0.36 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving | train | 265 | 0.902 | 0.910 | -0.0141 | -0.66 | -0.0085 | -0.40 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving | test | 3246 | 0.899 | 0.909 | -0.0157 | -1.82 | -0.0100 | -1.16 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving | test+holdout | 3246 | 0.899 | 0.909 | -0.0157 | -1.82 | -0.0100 | -1.16 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing | train | 81 | 0.938 | 0.914 | +0.0187 | +0.62 | +0.0241 | +0.80 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing | test | 965 | 0.917 | 0.910 | +0.0019 | +0.18 | +0.0076 | +0.72 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing | test+holdout | 965 | 0.917 | 0.910 | +0.0019 | +0.18 | +0.0076 | +0.72 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points | holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points | test+holdout | 1058 | 0.890 | 0.899 | -0.0153 | -1.18 | -0.0090 | -0.70 | 0 |  |  |  |  |  |
| D0.no.band=0.85-0.89 | train | 112 | 0.884 | 0.871 | +0.0055 | +0.16 | +0.0134 | +0.40 | 0 |  |  |  |  |  |
| D0.no.band=0.85-0.89 | test | 1500 | 0.868 | 0.872 | -0.0114 | -1.09 | -0.0036 | -0.34 | 0 |  |  |  |  |  |
| D0.no.band=0.85-0.89 | holdout | 2275 | 0.866 | 0.870 | -0.0116 | -1.50 | -0.0037 | -0.48 | 0 |  |  |  |  |  |
| D0.no.band=0.85-0.89 | test+holdout | 3775 | 0.867 | 0.871 | -0.0115 | -1.90 | -0.0037 | -0.60 | 0 |  |  |  |  |  |
| D0.no.band=0.90-0.95 | train | 257 | 0.926 | 0.930 | -0.0086 | -0.53 | -0.0041 | -0.25 | 0 |  |  |  |  |  |
| D0.no.band=0.90-0.95 | test | 2967 | 0.920 | 0.928 | -0.0121 | -1.56 | -0.0074 | -0.95 | 0 |  |  |  |  |  |
| D0.no.band=0.90-0.95 | holdout | 2840 | 0.913 | 0.924 | -0.0158 | -2.94 | -0.0109 | -2.03 | 0 |  |  |  |  |  |
| D0.no.band=0.90-0.95 | test+holdout | 5807 | 0.917 | 0.926 | -0.0139 | -2.94 | -0.0091 | -1.93 | 0 |  |  |  |  |  |
| D0.no.NBA/band=0.85-0.89 | holdout | 1812 | 0.867 | 0.870 | -0.0112 | -1.38 | -0.0033 | -0.41 | 0 |  |  |  |  |  |
| D0.no.NBA/band=0.85-0.89 | test+holdout | 1812 | 0.867 | 0.870 | -0.0112 | -1.38 | -0.0033 | -0.41 | 0 |  |  |  |  |  |
| D0.no.NBA/band=0.90-0.95 | holdout | 2245 | 0.914 | 0.924 | -0.0155 | -2.70 | -0.0107 | -1.85 | 0 |  |  |  |  |  |
| D0.no.NBA/band=0.90-0.95 | test+holdout | 2245 | 0.914 | 0.924 | -0.0155 | -2.70 | -0.0107 | -1.85 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.85-0.89 | train | 112 | 0.884 | 0.871 | +0.0055 | +0.16 | +0.0134 | +0.40 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.85-0.89 | test | 1500 | 0.868 | 0.872 | -0.0114 | -1.09 | -0.0036 | -0.34 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.85-0.89 | test+holdout | 1500 | 0.868 | 0.872 | -0.0114 | -1.09 | -0.0036 | -0.34 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.90-0.95 | train | 257 | 0.926 | 0.930 | -0.0086 | -0.53 | -0.0041 | -0.25 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.90-0.95 | test | 2967 | 0.920 | 0.928 | -0.0121 | -1.56 | -0.0074 | -0.95 | 0 |  |  |  |  |  |
| D0.no.NFL/band=0.90-0.95 | test+holdout | 2967 | 0.920 | 0.928 | -0.0121 | -1.56 | -0.0074 | -0.95 | 0 |  |  |  |  |  |
| D0.no.NHL/band=0.85-0.89 | holdout | 463 | 0.864 | 0.869 | -0.0131 | -0.54 | -0.0052 | -0.21 | 0 |  |  |  |  |  |
| D0.no.NHL/band=0.85-0.89 | test+holdout | 463 | 0.864 | 0.869 | -0.0131 | -0.54 | -0.0052 | -0.21 | 0 |  |  |  |  |  |
| D0.no.NHL/band=0.90-0.95 | holdout | 595 | 0.911 | 0.923 | -0.0170 | -1.23 | -0.0120 | -0.87 | 0 |  |  |  |  |  |
| D0.no.NHL/band=0.90-0.95 | test+holdout | 595 | 0.911 | 0.923 | -0.0170 | -1.23 | -0.0120 | -0.87 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM/band=0.85-0.89 | holdout | 509 | 0.894 | 0.870 | +0.0157 | +0.85 | +0.0236 | +1.28 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM/band=0.85-0.89 | test+holdout | 509 | 0.894 | 0.870 | +0.0157 | +0.85 | +0.0236 | +1.28 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM/band=0.90-0.95 | holdout | 669 | 0.904 | 0.925 | -0.0251 | -2.15 | -0.0202 | -1.73 | 0 |  |  |  |  |  |
| D0.no.NBA/3PM/band=0.90-0.95 | test+holdout | 669 | 0.904 | 0.925 | -0.0251 | -2.15 | -0.0202 | -1.73 | 0 |  |  |  |  |  |
| D0.no.NBA/AST/band=0.85-0.89 | holdout | 354 | 0.856 | 0.870 | -0.0217 | -1.25 | -0.0138 | -0.80 | 0 |  |  |  |  |  |
| D0.no.NBA/AST/band=0.85-0.89 | test+holdout | 354 | 0.856 | 0.870 | -0.0217 | -1.25 | -0.0138 | -0.80 | 0 |  |  |  |  |  |
| D0.no.NBA/AST/band=0.90-0.95 | holdout | 437 | 0.920 | 0.925 | -0.0102 | -0.92 | -0.0054 | -0.49 | 0 |  |  |  |  |  |
| D0.no.NBA/AST/band=0.90-0.95 | test+holdout | 437 | 0.920 | 0.925 | -0.0102 | -0.92 | -0.0054 | -0.49 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS/band=0.85-0.89 | holdout | 500 | 0.854 | 0.871 | -0.0246 | -1.69 | -0.0167 | -1.15 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS/band=0.85-0.89 | test+holdout | 500 | 0.854 | 0.871 | -0.0246 | -1.69 | -0.0167 | -1.15 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS/band=0.90-0.95 | holdout | 602 | 0.912 | 0.924 | -0.0166 | -1.46 | -0.0116 | -1.02 | 0 |  |  |  |  |  |
| D0.no.NBA/PTS/band=0.90-0.95 | test+holdout | 602 | 0.912 | 0.924 | -0.0166 | -1.46 | -0.0116 | -1.02 | 0 |  |  |  |  |  |
| D0.no.NBA/REB/band=0.85-0.89 | holdout | 449 | 0.860 | 0.870 | -0.0185 | -1.33 | -0.0106 | -0.76 | 0 |  |  |  |  |  |
| D0.no.NBA/REB/band=0.85-0.89 | test+holdout | 449 | 0.860 | 0.870 | -0.0185 | -1.33 | -0.0106 | -0.76 | 0 |  |  |  |  |  |
| D0.no.NBA/REB/band=0.90-0.95 | holdout | 537 | 0.922 | 0.924 | -0.0069 | -0.59 | -0.0020 | -0.17 | 0 |  |  |  |  |  |
| D0.no.NBA/REB/band=0.90-0.95 | test+holdout | 537 | 0.922 | 0.924 | -0.0069 | -0.59 | -0.0020 | -0.17 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.85-0.89 | train | 2 | 1.000 | 0.855 | +0.1363 | +28.69 | +0.1450 | +29.00 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.85-0.89 | test | 92 | 0.848 | 0.870 | -0.0301 | -0.85 | -0.0222 | -0.62 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.85-0.89 | test+holdout | 92 | 0.848 | 0.870 | -0.0301 | -0.85 | -0.0222 | -0.62 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.90-0.95 | train | 21 | 0.952 | 0.931 | +0.0170 | +0.35 | +0.0214 | +0.44 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.90-0.95 | test | 164 | 0.927 | 0.929 | -0.0063 | -0.26 | -0.0017 | -0.07 | 0 |  |  |  |  |  |
| D0.no.NFL/Passing/band=0.90-0.95 | test+holdout | 164 | 0.927 | 0.929 | -0.0063 | -0.26 | -0.0017 | -0.07 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.85-0.89 | train | 86 | 0.872 | 0.871 | -0.0066 | -0.21 | +0.0013 | +0.04 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.85-0.89 | test | 1084 | 0.863 | 0.872 | -0.0159 | -1.28 | -0.0081 | -0.65 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.85-0.89 | test+holdout | 1084 | 0.863 | 0.872 | -0.0159 | -1.28 | -0.0081 | -0.65 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.90-0.95 | train | 179 | 0.916 | 0.929 | -0.0177 | -0.92 | -0.0131 | -0.68 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.90-0.95 | test | 2162 | 0.917 | 0.928 | -0.0156 | -1.87 | -0.0109 | -1.31 | 0 |  |  |  |  |  |
| D0.no.NFL/Receiving/band=0.90-0.95 | test+holdout | 2162 | 0.917 | 0.928 | -0.0156 | -1.87 | -0.0109 | -1.31 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.85-0.89 | train | 24 | 0.917 | 0.871 | +0.0380 | +0.72 | +0.0458 | +0.87 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.85-0.89 | test | 324 | 0.889 | 0.872 | +0.0088 | +0.56 | +0.0165 | +1.05 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.85-0.89 | test+holdout | 324 | 0.889 | 0.872 | +0.0088 | +0.56 | +0.0165 | +1.05 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.90-0.95 | train | 57 | 0.947 | 0.932 | +0.0105 | +0.31 | +0.0149 | +0.44 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.90-0.95 | test | 641 | 0.931 | 0.928 | -0.0016 | -0.13 | +0.0031 | +0.26 | 0 |  |  |  |  |  |
| D0.no.NFL/Rushing/band=0.90-0.95 | test+holdout | 641 | 0.931 | 0.928 | -0.0016 | -0.13 | +0.0031 | +0.26 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points/band=0.85-0.89 | holdout | 463 | 0.864 | 0.869 | -0.0131 | -0.54 | -0.0052 | -0.21 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points/band=0.85-0.89 | test+holdout | 463 | 0.864 | 0.869 | -0.0131 | -0.54 | -0.0052 | -0.21 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points/band=0.90-0.95 | holdout | 595 | 0.911 | 0.923 | -0.0170 | -1.23 | -0.0120 | -0.87 | 0 |  |  |  |  |  |
| D0.no.NHL/NHL Points/band=0.90-0.95 | test+holdout | 595 | 0.911 | 0.923 | -0.0170 | -1.23 | -0.0120 | -0.87 | 0 |  |  |  |  |  |
| D0.no.band3=0.85-0.87 | train | 65 | 0.862 | 0.860 | -0.0070 | -0.27 | +0.0014 | +0.05 | 0 |  |  |  |  |  |
| D0.no.band3=0.85-0.87 | test | 816 | 0.855 | 0.860 | -0.0133 | -1.03 | -0.0049 | -0.38 | 0 |  |  |  |  |  |
| D0.no.band3=0.85-0.87 | holdout | 1352 | 0.855 | 0.860 | -0.0133 | -1.34 | -0.0048 | -0.49 | 0 |  |  |  |  |  |
| D0.no.band3=0.85-0.87 | test+holdout | 2168 | 0.855 | 0.860 | -0.0133 | -1.70 | -0.0049 | -0.62 | 0 |  |  |  |  |  |
| D0.no.band3=0.88-0.91 | train | 110 | 0.918 | 0.896 | +0.0152 | +0.37 | +0.0217 | +0.52 | 0 |  |  |  |  |  |
| D0.no.band3=0.88-0.91 | test | 1479 | 0.892 | 0.896 | -0.0108 | -1.11 | -0.0042 | -0.44 | 0 |  |  |  |  |  |
| D0.no.band3=0.88-0.91 | holdout | 1924 | 0.888 | 0.895 | -0.0137 | -1.94 | -0.0071 | -1.01 | 0 |  |  |  |  |  |
| D0.no.band3=0.88-0.91 | test+holdout | 3403 | 0.890 | 0.896 | -0.0124 | -2.15 | -0.0059 | -1.02 | 0 |  |  |  |  |  |
| D0.no.band3=0.92-0.95 | train | 194 | 0.928 | 0.938 | -0.0145 | -0.93 | -0.0105 | -0.67 | 0 |  |  |  |  |  |
| D0.no.band3=0.92-0.95 | test | 2172 | 0.928 | 0.936 | -0.0121 | -1.50 | -0.0079 | -0.98 | 0 |  |  |  |  |  |
| D0.no.band3=0.92-0.95 | holdout | 1839 | 0.924 | 0.934 | -0.0147 | -2.04 | -0.0104 | -1.45 | 0 |  |  |  |  |  |
| D0.no.band3=0.92-0.95 | test+holdout | 4011 | 0.926 | 0.935 | -0.0133 | -2.45 | -0.0090 | -1.67 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.85-0.87 | holdout | 1071 | 0.848 | 0.860 | -0.0207 | -1.87 | -0.0123 | -1.11 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.85-0.87 | test+holdout | 1071 | 0.848 | 0.860 | -0.0207 | -1.87 | -0.0123 | -1.11 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.88-0.91 | holdout | 1519 | 0.891 | 0.895 | -0.0111 | -1.50 | -0.0045 | -0.61 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.88-0.91 | test+holdout | 1519 | 0.891 | 0.895 | -0.0111 | -1.50 | -0.0045 | -0.61 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.92-0.95 | holdout | 1467 | 0.928 | 0.934 | -0.0110 | -1.31 | -0.0067 | -0.80 | 0 |  |  |  |  |  |
| D0.no.NBA/band3=0.92-0.95 | test+holdout | 1467 | 0.928 | 0.934 | -0.0110 | -1.31 | -0.0067 | -0.80 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.85-0.87 | train | 65 | 0.862 | 0.860 | -0.0070 | -0.27 | +0.0014 | +0.05 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.85-0.87 | test | 816 | 0.855 | 0.860 | -0.0133 | -1.03 | -0.0049 | -0.38 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.85-0.87 | test+holdout | 816 | 0.855 | 0.860 | -0.0133 | -1.03 | -0.0049 | -0.38 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.88-0.91 | train | 110 | 0.918 | 0.896 | +0.0152 | +0.37 | +0.0217 | +0.52 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.88-0.91 | test | 1479 | 0.892 | 0.896 | -0.0108 | -1.11 | -0.0042 | -0.44 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.88-0.91 | test+holdout | 1479 | 0.892 | 0.896 | -0.0108 | -1.11 | -0.0042 | -0.44 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.92-0.95 | train | 194 | 0.928 | 0.938 | -0.0145 | -0.93 | -0.0105 | -0.67 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.92-0.95 | test | 2172 | 0.928 | 0.936 | -0.0121 | -1.50 | -0.0079 | -0.98 | 0 |  |  |  |  |  |
| D0.no.NFL/band3=0.92-0.95 | test+holdout | 2172 | 0.928 | 0.936 | -0.0121 | -1.50 | -0.0079 | -0.98 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.85-0.87 | holdout | 281 | 0.883 | 0.859 | +0.0151 | +0.59 | +0.0235 | +0.92 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.85-0.87 | test+holdout | 281 | 0.883 | 0.859 | +0.0151 | +0.59 | +0.0235 | +0.92 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.88-0.91 | holdout | 405 | 0.879 | 0.896 | -0.0234 | -1.20 | -0.0169 | -0.86 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.88-0.91 | test+holdout | 405 | 0.879 | 0.896 | -0.0234 | -1.20 | -0.0169 | -0.86 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.92-0.95 | holdout | 372 | 0.909 | 0.934 | -0.0293 | -1.78 | -0.0250 | -1.52 | 0 |  |  |  |  |  |
| D0.no.NHL/band3=0.92-0.95 | test+holdout | 372 | 0.909 | 0.934 | -0.0293 | -1.78 | -0.0250 | -1.52 | 0 |  |  |  |  |  |
| D1.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D1.no.pooled | test | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.pooled | holdout | 1935 | 0.898 | 0.900 | -0.0086 | -1.16 | -0.0024 | -0.32 | 3180 | -0.0172 | -2.74 | -0.0109 | +0.0085 | +0.89 |
| D1.no.pooled | test+holdout | 3152 | 0.902 | 0.904 | -0.0081 | -1.14 | -0.0020 | -0.29 | 6430 | -0.0154 | -2.78 | -0.0094 | +0.0073 | +0.83 |
| D1.no.sport=NBA | holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 2443 | -0.0169 | -2.53 | -0.0106 | +0.0083 | +0.79 |
| D1.no.sport=NBA | test+holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 2443 | -0.0169 | -2.53 | -0.0106 | +0.0083 | +0.79 |
| D1.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D1.no.sport=NFL | test | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.sport=NFL | test+holdout | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 3250 | -0.0136 | -1.46 | -0.0079 | +0.0065 | +0.40 |
| D1.no.sport=NHL | holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.sport=NHL | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.NBA/3PM | holdout | 501 | 0.922 | 0.901 | +0.0150 | +1.39 | +0.0211 | +1.97 | 677 | -0.0240 | -1.42 | -0.0179 | +0.0390 | +2.19 |
| D1.no.NBA/3PM | test+holdout | 501 | 0.922 | 0.901 | +0.0150 | +1.39 | +0.0211 | +1.97 | 677 | -0.0240 | -1.42 | -0.0179 | +0.0390 | +2.19 |
| D1.no.NBA/AST | holdout | 286 | 0.878 | 0.900 | -0.0288 | -1.70 | -0.0226 | -1.33 | 505 | -0.0078 | -0.58 | -0.0016 | -0.0210 | -1.03 |
| D1.no.NBA/AST | test+holdout | 286 | 0.878 | 0.900 | -0.0288 | -1.70 | -0.0226 | -1.33 | 505 | -0.0078 | -0.58 | -0.0016 | -0.0210 | -1.03 |
| D1.no.NBA/PTS | holdout | 427 | 0.888 | 0.901 | -0.0201 | -1.39 | -0.0139 | -0.97 | 675 | -0.0203 | -1.76 | -0.0140 | +0.0002 | +0.01 |
| D1.no.NBA/PTS | test+holdout | 427 | 0.888 | 0.901 | -0.0201 | -1.39 | -0.0139 | -0.97 | 675 | -0.0203 | -1.76 | -0.0140 | +0.0002 | +0.01 |
| D1.no.NBA/REB | holdout | 400 | 0.895 | 0.900 | -0.0115 | -0.68 | -0.0053 | -0.31 | 586 | -0.0126 | -1.21 | -0.0063 | +0.0011 | +0.05 |
| D1.no.NBA/REB | test+holdout | 400 | 0.895 | 0.900 | -0.0115 | -0.68 | -0.0053 | -0.31 | 586 | -0.0126 | -1.21 | -0.0063 | +0.0011 | +0.05 |
| D1.no.NFL/Passing | train | 0 |  |  |  |  |  |  | 23 | +0.0273 | +0.59 | +0.0322 |  |  |
| D1.no.NFL/Passing | test | 62 | 0.935 | 0.905 | +0.0248 | +0.68 | +0.0308 | +0.84 | 194 | -0.0276 | -0.86 | -0.0218 | +0.0524 | +1.05 |
| D1.no.NFL/Passing | test+holdout | 62 | 0.935 | 0.905 | +0.0248 | +0.68 | +0.0308 | +0.84 | 194 | -0.0276 | -0.86 | -0.0218 | +0.0524 | +1.05 |
| D1.no.NFL/Receiving | train | 0 |  |  |  |  |  |  | 265 | -0.0141 | -0.66 | -0.0085 |  |  |
| D1.no.NFL/Receiving | test | 894 | 0.911 | 0.909 | -0.0045 | -0.28 | +0.0012 | +0.07 | 2352 | -0.0200 | -1.99 | -0.0142 | +0.0154 | +0.83 |
| D1.no.NFL/Receiving | test+holdout | 894 | 0.911 | 0.909 | -0.0045 | -0.28 | +0.0012 | +0.07 | 2352 | -0.0200 | -1.99 | -0.0142 | +0.0154 | +0.83 |
| D1.no.NFL/Rushing | train | 0 |  |  |  |  |  |  | 81 | +0.0187 | +0.62 | +0.0241 |  |  |
| D1.no.NFL/Rushing | test | 261 | 0.893 | 0.911 | -0.0236 | -0.95 | -0.0180 | -0.72 | 704 | +0.0114 | +0.93 | +0.0171 | -0.0350 | -1.18 |
| D1.no.NFL/Rushing | test+holdout | 261 | 0.893 | 0.911 | -0.0236 | -0.95 | -0.0180 | -0.72 | 704 | +0.0114 | +0.93 | +0.0171 | -0.0350 | -1.18 |
| D1.no.NHL/NHL Points | holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.NHL/NHL Points | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D1.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D1.no.band=0.85-0.89 | test | 409 | 0.880 | 0.871 | +0.0009 | +0.05 | +0.0087 | +0.49 | 1091 | -0.0160 | -1.26 | -0.0082 | +0.0170 | +0.79 |
| D1.no.band=0.85-0.89 | holdout | 853 | 0.869 | 0.871 | -0.0102 | -0.83 | -0.0024 | -0.19 | 1422 | -0.0124 | -1.33 | -0.0045 | +0.0022 | +0.14 |
| D1.no.band=0.85-0.89 | test+holdout | 1262 | 0.872 | 0.871 | -0.0066 | -0.66 | +0.0012 | +0.12 | 2513 | -0.0140 | -1.86 | -0.0061 | +0.0074 | +0.59 |
| D1.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D1.no.band=0.90-0.95 | test | 808 | 0.922 | 0.929 | -0.0112 | -0.80 | -0.0066 | -0.47 | 2159 | -0.0124 | -1.39 | -0.0077 | +0.0012 | +0.08 |
| D1.no.band=0.90-0.95 | holdout | 1082 | 0.921 | 0.923 | -0.0074 | -0.83 | -0.0024 | -0.27 | 1758 | -0.0210 | -2.94 | -0.0162 | +0.0137 | +1.25 |
| D1.no.band=0.90-0.95 | test+holdout | 1890 | 0.921 | 0.925 | -0.0090 | -1.20 | -0.0042 | -0.56 | 3917 | -0.0163 | -2.79 | -0.0115 | +0.0073 | +0.78 |
| D1.no.NBA/band=0.85-0.89 | holdout | 699 | 0.871 | 0.871 | -0.0075 | -0.55 | +0.0003 | +0.02 | 1113 | -0.0135 | -1.39 | -0.0056 | +0.0059 | +0.35 |
| D1.no.NBA/band=0.85-0.89 | test+holdout | 699 | 0.871 | 0.871 | -0.0075 | -0.55 | +0.0003 | +0.02 | 1113 | -0.0135 | -1.39 | -0.0056 | +0.0059 | +0.35 |
| D1.no.NBA/band=0.90-0.95 | holdout | 915 | 0.919 | 0.924 | -0.0094 | -1.09 | -0.0045 | -0.52 | 1330 | -0.0197 | -2.48 | -0.0149 | +0.0103 | +0.86 |
| D1.no.NBA/band=0.90-0.95 | test+holdout | 915 | 0.919 | 0.924 | -0.0094 | -1.09 | -0.0045 | -0.52 | 1330 | -0.0197 | -2.48 | -0.0149 | +0.0103 | +0.86 |
| D1.no.NFL/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D1.no.NFL/band=0.85-0.89 | test | 409 | 0.880 | 0.871 | +0.0009 | +0.05 | +0.0087 | +0.49 | 1091 | -0.0160 | -1.26 | -0.0082 | +0.0170 | +0.79 |
| D1.no.NFL/band=0.85-0.89 | test+holdout | 409 | 0.880 | 0.871 | +0.0009 | +0.05 | +0.0087 | +0.49 | 1091 | -0.0160 | -1.26 | -0.0082 | +0.0170 | +0.79 |
| D1.no.NFL/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D1.no.NFL/band=0.90-0.95 | test | 808 | 0.922 | 0.929 | -0.0112 | -0.80 | -0.0066 | -0.47 | 2159 | -0.0124 | -1.39 | -0.0077 | +0.0012 | +0.08 |
| D1.no.NFL/band=0.90-0.95 | test+holdout | 808 | 0.922 | 0.929 | -0.0112 | -0.80 | -0.0066 | -0.47 | 2159 | -0.0124 | -1.39 | -0.0077 | +0.0012 | +0.08 |
| D1.no.NHL/band=0.85-0.89 | holdout | 154 | 0.857 | 0.872 | -0.0225 | -0.55 | -0.0147 | -0.36 | 309 | -0.0084 | -0.35 | -0.0004 | -0.0140 | -0.37 |
| D1.no.NHL/band=0.85-0.89 | test+holdout | 154 | 0.857 | 0.872 | -0.0225 | -0.55 | -0.0147 | -0.36 | 309 | -0.0084 | -0.35 | -0.0004 | -0.0140 | -0.37 |
| D1.no.NHL/band=0.90-0.95 | holdout | 167 | 0.928 | 0.919 | +0.0038 | +0.16 | +0.0090 | +0.38 | 428 | -0.0251 | -1.57 | -0.0202 | +0.0289 | +1.04 |
| D1.no.NHL/band=0.90-0.95 | test+holdout | 167 | 0.928 | 0.919 | +0.0038 | +0.16 | +0.0090 | +0.38 | 428 | -0.0251 | -1.57 | -0.0202 | +0.0289 | +1.04 |
| D1.no.NBA/3PM/band=0.85-0.89 | holdout | 215 | 0.907 | 0.872 | +0.0276 | +1.50 | +0.0354 | +1.92 | 294 | +0.0070 | +0.29 | +0.0150 | +0.0205 | +0.78 |
| D1.no.NBA/3PM/band=0.85-0.89 | test+holdout | 215 | 0.907 | 0.872 | +0.0276 | +1.50 | +0.0354 | +1.92 | 294 | +0.0070 | +0.29 | +0.0150 | +0.0205 | +0.78 |
| D1.no.NBA/3PM/band=0.90-0.95 | holdout | 286 | 0.934 | 0.923 | +0.0055 | +0.36 | +0.0104 | +0.67 | 383 | -0.0479 | -3.12 | -0.0431 | +0.0534 | +2.58 |
| D1.no.NBA/3PM/band=0.90-0.95 | test+holdout | 286 | 0.934 | 0.923 | +0.0055 | +0.36 | +0.0104 | +0.67 | 383 | -0.0479 | -3.12 | -0.0431 | +0.0534 | +2.58 |
| D1.no.NBA/AST/band=0.85-0.89 | holdout | 128 | 0.828 | 0.871 | -0.0508 | -1.58 | -0.0430 | -1.33 | 226 | -0.0053 | -0.26 | +0.0027 | -0.0456 | -1.20 |
| D1.no.NBA/AST/band=0.85-0.89 | test+holdout | 128 | 0.828 | 0.871 | -0.0508 | -1.58 | -0.0430 | -1.33 | 226 | -0.0053 | -0.26 | +0.0027 | -0.0456 | -1.20 |
| D1.no.NBA/AST/band=0.90-0.95 | holdout | 158 | 0.918 | 0.924 | -0.0109 | -0.54 | -0.0060 | -0.30 | 279 | -0.0098 | -0.53 | -0.0050 | -0.0011 | -0.04 |
| D1.no.NBA/AST/band=0.90-0.95 | test+holdout | 158 | 0.918 | 0.924 | -0.0109 | -0.54 | -0.0060 | -0.30 | 279 | -0.0098 | -0.53 | -0.0050 | -0.0011 | -0.04 |
| D1.no.NBA/PTS/band=0.85-0.89 | holdout | 182 | 0.874 | 0.871 | -0.0054 | -0.21 | +0.0024 | +0.09 | 318 | -0.0356 | -1.88 | -0.0277 | +0.0301 | +0.91 |
| D1.no.NBA/PTS/band=0.85-0.89 | test+holdout | 182 | 0.874 | 0.871 | -0.0054 | -0.21 | +0.0024 | +0.09 | 318 | -0.0356 | -1.88 | -0.0277 | +0.0301 | +0.91 |
| D1.no.NBA/PTS/band=0.90-0.95 | holdout | 245 | 0.898 | 0.924 | -0.0309 | -1.64 | -0.0260 | -1.38 | 357 | -0.0067 | -0.48 | -0.0018 | -0.0242 | -1.05 |
| D1.no.NBA/PTS/band=0.90-0.95 | test+holdout | 245 | 0.898 | 0.924 | -0.0309 | -1.64 | -0.0260 | -1.38 | 357 | -0.0067 | -0.48 | -0.0018 | -0.0242 | -1.05 |
| D1.no.NBA/REB/band=0.85-0.89 | holdout | 174 | 0.856 | 0.870 | -0.0213 | -0.82 | -0.0134 | -0.52 | 275 | -0.0167 | -0.91 | -0.0088 | -0.0046 | -0.14 |
| D1.no.NBA/REB/band=0.85-0.89 | test+holdout | 174 | 0.856 | 0.870 | -0.0213 | -0.82 | -0.0134 | -0.52 | 275 | -0.0167 | -0.91 | -0.0088 | -0.0046 | -0.14 |
| D1.no.NBA/REB/band=0.90-0.95 | holdout | 226 | 0.925 | 0.924 | -0.0039 | -0.21 | +0.0010 | +0.05 | 311 | -0.0090 | -0.60 | -0.0041 | +0.0051 | +0.21 |
| D1.no.NBA/REB/band=0.90-0.95 | test+holdout | 226 | 0.925 | 0.924 | -0.0039 | -0.21 | +0.0010 | +0.05 | 311 | -0.0090 | -0.60 | -0.0041 | +0.0051 | +0.21 |
| D1.no.NFL/Passing/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 2 | +0.1363 | +28.69 | +0.1450 |  |  |
| D1.no.NFL/Passing/band=0.85-0.89 | test | 28 | 0.893 | 0.873 | +0.0122 | +0.21 | +0.0200 | +0.34 | 64 | -0.0486 | -1.06 | -0.0406 | +0.0608 | +0.80 |
| D1.no.NFL/Passing/band=0.85-0.89 | test+holdout | 28 | 0.893 | 0.873 | +0.0122 | +0.21 | +0.0200 | +0.34 | 64 | -0.0486 | -1.06 | -0.0406 | +0.0608 | +0.80 |
| D1.no.NFL/Passing/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 21 | +0.0170 | +0.35 | +0.0214 |  |  |
| D1.no.NFL/Passing/band=0.90-0.95 | test | 34 | 0.971 | 0.931 | +0.0352 | +1.20 | +0.0397 | +1.35 | 130 | -0.0172 | -0.60 | -0.0125 | +0.0524 | +1.29 |
| D1.no.NFL/Passing/band=0.90-0.95 | test+holdout | 34 | 0.971 | 0.931 | +0.0352 | +1.20 | +0.0397 | +1.35 | 130 | -0.0172 | -0.60 | -0.0125 | +0.0524 | +1.29 |
| D1.no.NFL/Receiving/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 86 | -0.0066 | -0.21 | +0.0013 |  |  |
| D1.no.NFL/Receiving/band=0.85-0.89 | test | 301 | 0.887 | 0.871 | +0.0080 | +0.38 | +0.0158 | +0.76 | 783 | -0.0250 | -1.65 | -0.0172 | +0.0330 | +1.30 |
| D1.no.NFL/Receiving/band=0.85-0.89 | test+holdout | 301 | 0.887 | 0.871 | +0.0080 | +0.38 | +0.0158 | +0.76 | 783 | -0.0250 | -1.65 | -0.0172 | +0.0330 | +1.30 |
| D1.no.NFL/Receiving/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 179 | -0.0177 | -0.92 | -0.0131 |  |  |
| D1.no.NFL/Receiving/band=0.90-0.95 | test | 593 | 0.922 | 0.929 | -0.0109 | -0.67 | -0.0062 | -0.38 | 1569 | -0.0174 | -1.91 | -0.0127 | +0.0066 | +0.37 |
| D1.no.NFL/Receiving/band=0.90-0.95 | test+holdout | 593 | 0.922 | 0.929 | -0.0109 | -0.67 | -0.0062 | -0.38 | 1569 | -0.0174 | -1.91 | -0.0127 | +0.0066 | +0.37 |
| D1.no.NFL/Rushing/band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 24 | +0.0380 | +0.72 | +0.0458 |  |  |
| D1.no.NFL/Rushing/band=0.85-0.89 | test | 80 | 0.850 | 0.872 | -0.0297 | -0.84 | -0.0219 | -0.62 | 244 | +0.0214 | +1.03 | +0.0291 | -0.0510 | -1.22 |
| D1.no.NFL/Rushing/band=0.85-0.89 | test+holdout | 80 | 0.850 | 0.872 | -0.0297 | -0.84 | -0.0219 | -0.62 | 244 | +0.0214 | +1.03 | +0.0291 | -0.0510 | -1.22 |
| D1.no.NFL/Rushing/band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 57 | +0.0105 | +0.31 | +0.0149 |  |  |
| D1.no.NFL/Rushing/band=0.90-0.95 | test | 181 | 0.912 | 0.928 | -0.0210 | -0.79 | -0.0163 | -0.61 | 460 | +0.0061 | +0.45 | +0.0107 | -0.0270 | -0.91 |
| D1.no.NFL/Rushing/band=0.90-0.95 | test+holdout | 181 | 0.912 | 0.928 | -0.0210 | -0.79 | -0.0163 | -0.61 | 460 | +0.0061 | +0.45 | +0.0107 | -0.0270 | -0.91 |
| D1.no.NHL/NHL Points/band=0.85-0.89 | holdout | 154 | 0.857 | 0.872 | -0.0225 | -0.55 | -0.0147 | -0.36 | 309 | -0.0084 | -0.35 | -0.0004 | -0.0140 | -0.37 |
| D1.no.NHL/NHL Points/band=0.85-0.89 | test+holdout | 154 | 0.857 | 0.872 | -0.0225 | -0.55 | -0.0147 | -0.36 | 309 | -0.0084 | -0.35 | -0.0004 | -0.0140 | -0.37 |
| D1.no.NHL/NHL Points/band=0.90-0.95 | holdout | 167 | 0.928 | 0.919 | +0.0038 | +0.16 | +0.0090 | +0.38 | 428 | -0.0251 | -1.57 | -0.0202 | +0.0289 | +1.04 |
| D1.no.NHL/NHL Points/band=0.90-0.95 | test+holdout | 167 | 0.928 | 0.919 | +0.0038 | +0.16 | +0.0090 | +0.38 | 428 | -0.0251 | -1.57 | -0.0202 | +0.0289 | +1.04 |
| D1.no.band3=0.85-0.87 | train | 0 |  |  |  |  |  |  | 65 | -0.0070 | -0.27 | +0.0014 |  |  |
| D1.no.band3=0.85-0.87 | test | 227 | 0.868 | 0.860 | -0.0007 | -0.03 | +0.0077 | +0.36 | 589 | -0.0182 | -1.08 | -0.0098 | +0.0175 | +0.60 |
| D1.no.band3=0.85-0.87 | holdout | 488 | 0.850 | 0.860 | -0.0184 | -1.06 | -0.0100 | -0.58 | 864 | -0.0103 | -0.83 | -0.0019 | -0.0081 | -0.37 |
| D1.no.band3=0.85-0.87 | test+holdout | 715 | 0.856 | 0.860 | -0.0128 | -0.94 | -0.0044 | -0.32 | 1453 | -0.0135 | -1.35 | -0.0051 | +0.0007 | +0.04 |
| D1.no.band3=0.88-0.91 | train | 0 |  |  |  |  |  |  | 110 | +0.0152 | +0.37 | +0.0217 |  |  |
| D1.no.band3=0.88-0.91 | test | 391 | 0.900 | 0.897 | -0.0028 | -0.17 | +0.0037 | +0.21 | 1088 | -0.0136 | -1.14 | -0.0071 | +0.0108 | +0.53 |
| D1.no.band3=0.88-0.91 | holdout | 770 | 0.891 | 0.896 | -0.0113 | -1.03 | -0.0048 | -0.44 | 1154 | -0.0153 | -1.49 | -0.0087 | +0.0039 | +0.25 |
| D1.no.band3=0.88-0.91 | test+holdout | 1161 | 0.894 | 0.896 | -0.0085 | -0.93 | -0.0020 | -0.21 | 2242 | -0.0145 | -1.86 | -0.0079 | +0.0060 | +0.48 |
| D1.no.band3=0.92-0.95 | train | 0 |  |  |  |  |  |  | 194 | -0.0145 | -0.93 | -0.0105 |  |  |
| D1.no.band3=0.92-0.95 | test | 599 | 0.928 | 0.936 | -0.0124 | -0.82 | -0.0082 | -0.54 | 1573 | -0.0119 | -1.34 | -0.0078 | -0.0004 | -0.02 |
| D1.no.band3=0.92-0.95 | holdout | 677 | 0.939 | 0.934 | +0.0015 | +0.13 | +0.0058 | +0.50 | 1162 | -0.0241 | -2.75 | -0.0199 | +0.0256 | +1.94 |
| D1.no.band3=0.92-0.95 | test+holdout | 1276 | 0.934 | 0.935 | -0.0050 | -0.55 | -0.0008 | -0.09 | 2735 | -0.0171 | -2.71 | -0.0129 | +0.0121 | +1.15 |
| D1.no.NBA/band3=0.85-0.87 | holdout | 402 | 0.846 | 0.860 | -0.0229 | -1.15 | -0.0145 | -0.73 | 669 | -0.0194 | -1.37 | -0.0110 | -0.0035 | -0.14 |
| D1.no.NBA/band3=0.85-0.87 | test+holdout | 402 | 0.846 | 0.860 | -0.0229 | -1.15 | -0.0145 | -0.73 | 669 | -0.0194 | -1.37 | -0.0110 | -0.0035 | -0.14 |
| D1.no.NBA/band3=0.88-0.91 | holdout | 624 | 0.896 | 0.896 | -0.0065 | -0.57 | +0.0000 | +0.00 | 895 | -0.0143 | -1.25 | -0.0077 | +0.0078 | +0.44 |
| D1.no.NBA/band3=0.88-0.91 | test+holdout | 624 | 0.896 | 0.896 | -0.0065 | -0.57 | +0.0000 | +0.00 | 895 | -0.0143 | -1.25 | -0.0077 | +0.0078 | +0.44 |
| D1.no.NBA/band3=0.92-0.95 | holdout | 588 | 0.937 | 0.934 | -0.0011 | -0.09 | +0.0032 | +0.25 | 879 | -0.0176 | -1.82 | -0.0134 | +0.0165 | +1.12 |
| D1.no.NBA/band3=0.92-0.95 | test+holdout | 588 | 0.937 | 0.934 | -0.0011 | -0.09 | +0.0032 | +0.25 | 879 | -0.0176 | -1.82 | -0.0134 | +0.0165 | +1.12 |
| D1.no.NFL/band3=0.85-0.87 | train | 0 |  |  |  |  |  |  | 65 | -0.0070 | -0.27 | +0.0014 |  |  |
| D1.no.NFL/band3=0.85-0.87 | test | 227 | 0.868 | 0.860 | -0.0007 | -0.03 | +0.0077 | +0.36 | 589 | -0.0182 | -1.08 | -0.0098 | +0.0175 | +0.60 |
| D1.no.NFL/band3=0.85-0.87 | test+holdout | 227 | 0.868 | 0.860 | -0.0007 | -0.03 | +0.0077 | +0.36 | 589 | -0.0182 | -1.08 | -0.0098 | +0.0175 | +0.60 |
| D1.no.NFL/band3=0.88-0.91 | train | 0 |  |  |  |  |  |  | 110 | +0.0152 | +0.37 | +0.0217 |  |  |
| D1.no.NFL/band3=0.88-0.91 | test | 391 | 0.900 | 0.897 | -0.0028 | -0.17 | +0.0037 | +0.21 | 1088 | -0.0136 | -1.14 | -0.0071 | +0.0108 | +0.53 |
| D1.no.NFL/band3=0.88-0.91 | test+holdout | 391 | 0.900 | 0.897 | -0.0028 | -0.17 | +0.0037 | +0.21 | 1088 | -0.0136 | -1.14 | -0.0071 | +0.0108 | +0.53 |
| D1.no.NFL/band3=0.92-0.95 | train | 0 |  |  |  |  |  |  | 194 | -0.0145 | -0.93 | -0.0105 |  |  |
| D1.no.NFL/band3=0.92-0.95 | test | 599 | 0.928 | 0.936 | -0.0124 | -0.82 | -0.0082 | -0.54 | 1573 | -0.0119 | -1.34 | -0.0078 | -0.0004 | -0.02 |
| D1.no.NFL/band3=0.92-0.95 | test+holdout | 599 | 0.928 | 0.936 | -0.0124 | -0.82 | -0.0082 | -0.54 | 1573 | -0.0119 | -1.34 | -0.0078 | -0.0004 | -0.02 |
| D1.no.NHL/band3=0.85-0.87 | holdout | 86 | 0.872 | 0.861 | +0.0023 | +0.05 | +0.0107 | +0.23 | 195 | +0.0207 | +0.83 | +0.0292 | -0.0183 | -0.42 |
| D1.no.NHL/band3=0.85-0.87 | test+holdout | 86 | 0.872 | 0.861 | +0.0023 | +0.05 | +0.0107 | +0.23 | 195 | +0.0207 | +0.83 | +0.0292 | -0.0183 | -0.42 |
| D1.no.NHL/band3=0.88-0.91 | holdout | 146 | 0.870 | 0.895 | -0.0320 | -1.01 | -0.0254 | -0.80 | 259 | -0.0186 | -0.80 | -0.0121 | -0.0133 | -0.35 |
| D1.no.NHL/band3=0.88-0.91 | test+holdout | 146 | 0.870 | 0.895 | -0.0320 | -1.01 | -0.0254 | -0.80 | 259 | -0.0186 | -0.80 | -0.0121 | -0.0133 | -0.35 |
| D1.no.NHL/band3=0.92-0.95 | holdout | 89 | 0.955 | 0.932 | +0.0184 | +0.90 | +0.0228 | +1.11 | 283 | -0.0443 | -2.30 | -0.0400 | +0.0627 | +2.42 |
| D1.no.NHL/band3=0.92-0.95 | test+holdout | 89 | 0.955 | 0.932 | +0.0184 | +0.90 | +0.0228 | +1.11 | 283 | -0.0443 | -2.30 | -0.0400 | +0.0627 | +2.42 |
| D2.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D2.no.pooled | test | 1213 | 0.908 | 0.909 | -0.0074 | -0.52 | -0.0017 | -0.12 | 3254 | -0.0135 | -1.45 | -0.0078 | +0.0061 | +0.37 |
| D2.no.pooled | holdout | 1738 | 0.900 | 0.901 | -0.0070 | -0.94 | -0.0008 | -0.11 | 3377 | -0.0175 | -2.98 | -0.0112 | +0.0105 | +1.12 |
| D2.no.pooled | test+holdout | 2951 | 0.903 | 0.904 | -0.0072 | -0.99 | -0.0012 | -0.16 | 6631 | -0.0155 | -2.87 | -0.0096 | +0.0084 | +0.95 |
| D2.no.sport=NBA | holdout | 1417 | 0.901 | 0.902 | -0.0066 | -0.84 | -0.0005 | -0.06 | 2640 | -0.0173 | -2.80 | -0.0111 | +0.0107 | +1.06 |
| D2.no.sport=NBA | test+holdout | 1417 | 0.901 | 0.902 | -0.0066 | -0.84 | -0.0005 | -0.06 | 2640 | -0.0173 | -2.80 | -0.0111 | +0.0107 | +1.06 |
| D2.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D2.no.sport=NFL | test | 1213 | 0.908 | 0.909 | -0.0074 | -0.52 | -0.0017 | -0.12 | 3254 | -0.0135 | -1.45 | -0.0078 | +0.0061 | +0.37 |
| D2.no.sport=NFL | test+holdout | 1213 | 0.908 | 0.909 | -0.0074 | -0.52 | -0.0017 | -0.12 | 3254 | -0.0135 | -1.45 | -0.0078 | +0.0061 | +0.37 |
| D2.no.sport=NHL | holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D2.no.sport=NHL | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D2.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D2.no.band=0.85-0.89 | test | 408 | 0.880 | 0.871 | +0.0006 | +0.03 | +0.0084 | +0.47 | 1092 | -0.0159 | -1.25 | -0.0081 | +0.0165 | +0.77 |
| D2.no.band=0.85-0.89 | holdout | 747 | 0.870 | 0.872 | -0.0092 | -0.74 | -0.0014 | -0.11 | 1528 | -0.0127 | -1.38 | -0.0048 | +0.0035 | +0.24 |
| D2.no.band=0.85-0.89 | test+holdout | 1155 | 0.874 | 0.872 | -0.0057 | -0.56 | +0.0021 | +0.21 | 2620 | -0.0141 | -1.91 | -0.0062 | +0.0083 | +0.67 |
| D2.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D2.no.band=0.90-0.95 | test | 805 | 0.922 | 0.929 | -0.0114 | -0.82 | -0.0068 | -0.49 | 2162 | -0.0123 | -1.38 | -0.0076 | +0.0009 | +0.05 |
| D2.no.band=0.90-0.95 | holdout | 991 | 0.922 | 0.923 | -0.0054 | -0.60 | -0.0004 | -0.05 | 1849 | -0.0214 | -3.08 | -0.0166 | +0.0160 | +1.44 |
| D2.no.band=0.90-0.95 | test+holdout | 1796 | 0.922 | 0.925 | -0.0081 | -1.04 | -0.0033 | -0.42 | 4011 | -0.0165 | -2.88 | -0.0118 | +0.0084 | +0.89 |
| D3.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D3.no.pooled | test | 2151 | 0.915 | 0.909 | +0.0004 | +0.04 | +0.0061 | +0.59 | 2316 | -0.0232 | -2.09 | -0.0175 | +0.0236 | +1.60 |
| D3.no.pooled | holdout | 2846 | 0.896 | 0.900 | -0.0096 | -1.66 | -0.0034 | -0.58 | 2269 | -0.0194 | -2.62 | -0.0132 | +0.0098 | +1.05 |
| D3.no.pooled | test+holdout | 4997 | 0.905 | 0.904 | -0.0053 | -0.96 | +0.0007 | +0.13 | 4585 | -0.0213 | -3.18 | -0.0154 | +0.0160 | +1.89 |
| D3.no.sport=NBA | holdout | 2326 | 0.894 | 0.900 | -0.0121 | -1.93 | -0.0058 | -0.93 | 1731 | -0.0157 | -2.01 | -0.0094 | +0.0036 | +0.36 |
| D3.no.sport=NBA | test+holdout | 2326 | 0.894 | 0.900 | -0.0121 | -1.93 | -0.0058 | -0.93 | 1731 | -0.0157 | -2.01 | -0.0094 | +0.0036 | +0.36 |
| D3.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D3.no.sport=NFL | test | 2151 | 0.915 | 0.909 | +0.0004 | +0.04 | +0.0061 | +0.59 | 2316 | -0.0232 | -2.09 | -0.0175 | +0.0236 | +1.60 |
| D3.no.sport=NFL | test+holdout | 2151 | 0.915 | 0.909 | +0.0004 | +0.04 | +0.0061 | +0.59 | 2316 | -0.0232 | -2.09 | -0.0175 | +0.0236 | +1.60 |
| D3.no.sport=NHL | holdout | 520 | 0.906 | 0.898 | +0.0014 | +0.07 | +0.0078 | +0.39 | 538 | -0.0314 | -1.69 | -0.0252 | +0.0328 | +1.41 |
| D3.no.sport=NHL | test+holdout | 520 | 0.906 | 0.898 | +0.0014 | +0.07 | +0.0078 | +0.39 | 538 | -0.0314 | -1.69 | -0.0252 | +0.0328 | +1.41 |
| D3.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D3.no.band=0.85-0.89 | test | 715 | 0.887 | 0.871 | +0.0074 | +0.55 | +0.0152 | +1.13 | 785 | -0.0286 | -1.93 | -0.0208 | +0.0360 | +1.85 |
| D3.no.band=0.85-0.89 | holdout | 1278 | 0.868 | 0.871 | -0.0108 | -1.11 | -0.0029 | -0.30 | 997 | -0.0126 | -1.07 | -0.0046 | +0.0018 | +0.11 |
| D3.no.band=0.85-0.89 | test+holdout | 1993 | 0.875 | 0.871 | -0.0043 | -0.54 | +0.0036 | +0.45 | 1782 | -0.0196 | -2.12 | -0.0117 | +0.0154 | +1.27 |
| D3.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D3.no.band=0.90-0.95 | test | 1436 | 0.930 | 0.928 | -0.0031 | -0.31 | +0.0015 | +0.15 | 1531 | -0.0205 | -1.85 | -0.0158 | +0.0174 | +1.18 |
| D3.no.band=0.90-0.95 | holdout | 1568 | 0.920 | 0.923 | -0.0086 | -1.25 | -0.0037 | -0.54 | 1272 | -0.0247 | -2.89 | -0.0199 | +0.0161 | +1.50 |
| D3.no.band=0.90-0.95 | test+holdout | 3004 | 0.924 | 0.926 | -0.0060 | -1.01 | -0.0012 | -0.20 | 2803 | -0.0224 | -3.14 | -0.0177 | +0.0164 | +1.81 |
| D4.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D4.no.pooled | test | 605 | 0.924 | 0.908 | +0.0098 | +0.52 | +0.0155 | +0.82 | 3862 | -0.0152 | -1.82 | -0.0095 | +0.0250 | +1.30 |
| D4.no.pooled | holdout | 1164 | 0.905 | 0.900 | -0.0007 | -0.07 | +0.0056 | +0.60 | 3951 | -0.0179 | -3.24 | -0.0116 | +0.0172 | +1.58 |
| D4.no.pooled | test+holdout | 1769 | 0.912 | 0.903 | +0.0029 | +0.33 | +0.0090 | +1.03 | 7813 | -0.0166 | -3.33 | -0.0106 | +0.0195 | +2.00 |
| D4.no.sport=NBA | holdout | 1000 | 0.905 | 0.901 | -0.0020 | -0.20 | +0.0042 | +0.42 | 3057 | -0.0174 | -2.93 | -0.0112 | +0.0155 | +1.27 |
| D4.no.sport=NBA | test+holdout | 1000 | 0.905 | 0.901 | -0.0020 | -0.20 | +0.0042 | +0.42 | 3057 | -0.0174 | -2.93 | -0.0112 | +0.0155 | +1.27 |
| D4.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D4.no.sport=NFL | test | 605 | 0.924 | 0.908 | +0.0098 | +0.52 | +0.0155 | +0.82 | 3862 | -0.0152 | -1.82 | -0.0095 | +0.0250 | +1.30 |
| D4.no.sport=NFL | test+holdout | 605 | 0.924 | 0.908 | +0.0098 | +0.52 | +0.0155 | +0.82 | 3862 | -0.0152 | -1.82 | -0.0095 | +0.0250 | +1.30 |
| D4.no.sport=NHL | holdout | 164 | 0.909 | 0.895 | +0.0072 | +0.23 | +0.0137 | +0.45 | 894 | -0.0194 | -1.43 | -0.0132 | +0.0266 | +0.98 |
| D4.no.sport=NHL | test+holdout | 164 | 0.909 | 0.895 | +0.0072 | +0.23 | +0.0137 | +0.45 | 894 | -0.0194 | -1.43 | -0.0132 | +0.0266 | +0.98 |
| D4.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D4.no.band=0.85-0.89 | test | 211 | 0.905 | 0.871 | +0.0261 | +1.14 | +0.0339 | +1.48 | 1289 | -0.0176 | -1.55 | -0.0098 | +0.0437 | +1.86 |
| D4.no.band=0.85-0.89 | holdout | 512 | 0.883 | 0.871 | +0.0037 | +0.27 | +0.0116 | +0.84 | 1763 | -0.0160 | -1.73 | -0.0081 | +0.0198 | +1.22 |
| D4.no.band=0.85-0.89 | test+holdout | 723 | 0.889 | 0.871 | +0.0103 | +0.85 | +0.0181 | +1.50 | 3052 | -0.0167 | -2.42 | -0.0088 | +0.0269 | +2.02 |
| D4.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D4.no.band=0.90-0.95 | test | 394 | 0.934 | 0.928 | +0.0010 | +0.06 | +0.0057 | +0.31 | 2573 | -0.0141 | -1.73 | -0.0094 | +0.0151 | +0.81 |
| D4.no.band=0.90-0.95 | holdout | 652 | 0.923 | 0.922 | -0.0041 | -0.36 | +0.0009 | +0.08 | 2188 | -0.0193 | -3.09 | -0.0145 | +0.0152 | +1.18 |
| D4.no.band=0.90-0.95 | test+holdout | 1046 | 0.927 | 0.925 | -0.0022 | -0.22 | +0.0027 | +0.28 | 4761 | -0.0165 | -3.15 | -0.0117 | +0.0143 | +1.35 |
| D5.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D5.no.pooled | test | 295 | 0.919 | 0.907 | +0.0054 | +0.22 | +0.0113 | +0.45 | 4172 | -0.0131 | -1.59 | -0.0074 | +0.0185 | +0.74 |
| D5.no.pooled | holdout | 528 | 0.917 | 0.901 | +0.0091 | +0.57 | +0.0152 | +0.96 | 4587 | -0.0166 | -3.24 | -0.0104 | +0.0257 | +1.54 |
| D5.no.pooled | test+holdout | 823 | 0.917 | 0.904 | +0.0078 | +0.66 | +0.0138 | +1.17 | 8759 | -0.0149 | -3.18 | -0.0089 | +0.0227 | +1.83 |
| D5.no.sport=NBA | holdout | 479 | 0.914 | 0.902 | +0.0061 | +0.36 | +0.0122 | +0.72 | 3578 | -0.0162 | -3.08 | -0.0100 | +0.0224 | +1.39 |
| D5.no.sport=NBA | test+holdout | 479 | 0.914 | 0.902 | +0.0061 | +0.36 | +0.0122 | +0.72 | 3578 | -0.0162 | -3.08 | -0.0100 | +0.0224 | +1.39 |
| D5.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D5.no.sport=NFL | test | 295 | 0.919 | 0.907 | +0.0054 | +0.22 | +0.0113 | +0.45 | 4172 | -0.0131 | -1.59 | -0.0074 | +0.0185 | +0.74 |
| D5.no.sport=NFL | test+holdout | 295 | 0.919 | 0.907 | +0.0054 | +0.22 | +0.0113 | +0.45 | 4172 | -0.0131 | -1.59 | -0.0074 | +0.0185 | +0.74 |
| D5.no.sport=NHL | holdout | 49 | 0.939 | 0.894 | +0.0381 | +0.90 | +0.0447 | +1.06 | 1009 | -0.0179 | -1.35 | -0.0116 | +0.0560 | +1.30 |
| D5.no.sport=NHL | test+holdout | 49 | 0.939 | 0.894 | +0.0381 | +0.90 | +0.0447 | +1.06 | 1009 | -0.0179 | -1.35 | -0.0116 | +0.0560 | +1.30 |
| D5.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D5.no.band=0.85-0.89 | test | 107 | 0.897 | 0.871 | +0.0184 | +0.62 | +0.0263 | +0.89 | 1393 | -0.0137 | -1.24 | -0.0059 | +0.0321 | +1.06 |
| D5.no.band=0.85-0.89 | holdout | 221 | 0.910 | 0.871 | +0.0304 | +1.45 | +0.0382 | +1.83 | 2054 | -0.0161 | -1.66 | -0.0082 | +0.0465 | +1.85 |
| D5.no.band=0.85-0.89 | test+holdout | 328 | 0.905 | 0.871 | +0.0265 | +1.67 | +0.0343 | +2.17 | 3447 | -0.0151 | -2.23 | -0.0073 | +0.0416 | +2.31 |
| D5.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D5.no.band=0.90-0.95 | test | 188 | 0.931 | 0.928 | -0.0019 | -0.07 | +0.0027 | +0.10 | 2779 | -0.0128 | -1.61 | -0.0081 | +0.0108 | +0.41 |
| D5.no.band=0.90-0.95 | holdout | 307 | 0.922 | 0.923 | -0.0063 | -0.36 | -0.0013 | -0.07 | 2533 | -0.0170 | -2.98 | -0.0121 | +0.0108 | +0.58 |
| D5.no.band=0.90-0.95 | test+holdout | 495 | 0.925 | 0.925 | -0.0046 | -0.32 | +0.0002 | +0.02 | 5312 | -0.0148 | -2.99 | -0.0100 | +0.0102 | +0.67 |
| D6.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D6.no.pooled | test | 1102 | 0.911 | 0.910 | -0.0042 | -0.27 | +0.0015 | +0.10 | 3365 | -0.0144 | -1.61 | -0.0086 | +0.0102 | +0.59 |
| D6.no.pooled | holdout | 1447 | 0.903 | 0.900 | -0.0028 | -0.34 | +0.0034 | +0.42 | 3668 | -0.0183 | -3.22 | -0.0121 | +0.0155 | +1.60 |
| D6.no.pooled | test+holdout | 2549 | 0.907 | 0.904 | -0.0034 | -0.42 | +0.0026 | +0.32 | 7033 | -0.0164 | -3.21 | -0.0105 | +0.0130 | +1.39 |
| D6.no.sport=NBA | holdout | 1233 | 0.905 | 0.900 | -0.0013 | -0.15 | +0.0050 | +0.58 | 2824 | -0.0190 | -3.05 | -0.0128 | +0.0177 | +1.74 |
| D6.no.sport=NBA | test+holdout | 1233 | 0.905 | 0.900 | -0.0013 | -0.15 | +0.0050 | +0.58 | 2824 | -0.0190 | -3.05 | -0.0128 | +0.0177 | +1.74 |
| D6.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D6.no.sport=NFL | test | 1102 | 0.911 | 0.910 | -0.0042 | -0.27 | +0.0015 | +0.10 | 3365 | -0.0144 | -1.61 | -0.0086 | +0.0102 | +0.59 |
| D6.no.sport=NFL | test+holdout | 1102 | 0.911 | 0.910 | -0.0042 | -0.27 | +0.0015 | +0.10 | 3365 | -0.0144 | -1.61 | -0.0086 | +0.0102 | +0.59 |
| D6.no.sport=NHL | holdout | 214 | 0.893 | 0.898 | -0.0117 | -0.40 | -0.0054 | -0.18 | 844 | -0.0162 | -1.20 | -0.0099 | +0.0044 | +0.15 |
| D6.no.sport=NHL | test+holdout | 214 | 0.893 | 0.898 | -0.0117 | -0.40 | -0.0054 | -0.18 | 844 | -0.0162 | -1.20 | -0.0099 | +0.0044 | +0.15 |
| D6.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D6.no.band=0.85-0.89 | test | 365 | 0.882 | 0.871 | +0.0029 | +0.15 | +0.0107 | +0.56 | 1135 | -0.0160 | -1.32 | -0.0082 | +0.0189 | +0.86 |
| D6.no.band=0.85-0.89 | holdout | 650 | 0.885 | 0.872 | +0.0050 | +0.42 | +0.0128 | +1.07 | 1625 | -0.0182 | -1.94 | -0.0103 | +0.0232 | +1.62 |
| D6.no.band=0.85-0.89 | test+holdout | 1015 | 0.884 | 0.872 | +0.0042 | +0.41 | +0.0120 | +1.18 | 2760 | -0.0173 | -2.41 | -0.0094 | +0.0215 | +1.78 |
| D6.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D6.no.band=0.90-0.95 | test | 737 | 0.925 | 0.928 | -0.0077 | -0.50 | -0.0031 | -0.20 | 2230 | -0.0135 | -1.57 | -0.0088 | +0.0058 | +0.34 |
| D6.no.band=0.90-0.95 | holdout | 797 | 0.918 | 0.923 | -0.0092 | -0.79 | -0.0042 | -0.36 | 2043 | -0.0184 | -2.87 | -0.0136 | +0.0093 | +0.68 |
| D6.no.band=0.90-0.95 | test+holdout | 1534 | 0.922 | 0.925 | -0.0084 | -0.91 | -0.0036 | -0.39 | 4273 | -0.0159 | -2.93 | -0.0111 | +0.0074 | +0.70 |
| D7.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D7.no.pooled | test | 1231 | 0.905 | 0.909 | -0.0101 | -0.67 | -0.0044 | -0.29 | 3236 | -0.0125 | -1.35 | -0.0068 | +0.0024 | +0.14 |
| D7.no.pooled | holdout | 1961 | 0.899 | 0.900 | -0.0078 | -1.07 | -0.0015 | -0.21 | 3154 | -0.0178 | -2.79 | -0.0116 | +0.0100 | +1.06 |
| D7.no.pooled | test+holdout | 3192 | 0.901 | 0.904 | -0.0087 | -1.18 | -0.0027 | -0.36 | 6390 | -0.0151 | -2.73 | -0.0091 | +0.0064 | +0.71 |
| D7.no.sport=NBA | holdout | 1636 | 0.899 | 0.901 | -0.0078 | -1.00 | -0.0016 | -0.20 | 2421 | -0.0175 | -2.58 | -0.0113 | +0.0097 | +0.94 |
| D7.no.sport=NBA | test+holdout | 1636 | 0.899 | 0.901 | -0.0078 | -1.00 | -0.0016 | -0.20 | 2421 | -0.0175 | -2.58 | -0.0113 | +0.0097 | +0.94 |
| D7.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D7.no.sport=NFL | test | 1231 | 0.905 | 0.909 | -0.0101 | -0.67 | -0.0044 | -0.29 | 3236 | -0.0125 | -1.35 | -0.0068 | +0.0024 | +0.14 |
| D7.no.sport=NFL | test+holdout | 1231 | 0.905 | 0.909 | -0.0101 | -0.67 | -0.0044 | -0.29 | 3236 | -0.0125 | -1.35 | -0.0068 | +0.0024 | +0.14 |
| D7.no.sport=NHL | holdout | 325 | 0.895 | 0.897 | -0.0077 | -0.30 | -0.0013 | -0.05 | 733 | -0.0187 | -1.28 | -0.0125 | +0.0110 | +0.45 |
| D7.no.sport=NHL | test+holdout | 325 | 0.895 | 0.897 | -0.0077 | -0.30 | -0.0013 | -0.05 | 733 | -0.0187 | -1.28 | -0.0125 | +0.0110 | +0.45 |
| D7.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D7.no.band=0.85-0.89 | test | 413 | 0.879 | 0.871 | -0.0003 | -0.02 | +0.0075 | +0.42 | 1087 | -0.0157 | -1.23 | -0.0078 | +0.0154 | +0.71 |
| D7.no.band=0.85-0.89 | holdout | 865 | 0.869 | 0.871 | -0.0095 | -0.79 | -0.0016 | -0.14 | 1410 | -0.0129 | -1.37 | -0.0049 | +0.0034 | +0.23 |
| D7.no.band=0.85-0.89 | test+holdout | 1278 | 0.872 | 0.871 | -0.0065 | -0.66 | +0.0013 | +0.13 | 2497 | -0.0141 | -1.86 | -0.0062 | +0.0076 | +0.61 |
| D7.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D7.no.band=0.90-0.95 | test | 818 | 0.918 | 0.929 | -0.0151 | -0.97 | -0.0105 | -0.67 | 2149 | -0.0109 | -1.19 | -0.0062 | -0.0042 | -0.24 |
| D7.no.band=0.90-0.95 | holdout | 1096 | 0.922 | 0.923 | -0.0064 | -0.71 | -0.0015 | -0.16 | 1744 | -0.0218 | -3.02 | -0.0169 | +0.0154 | +1.38 |
| D7.no.band=0.90-0.95 | test+holdout | 1914 | 0.920 | 0.925 | -0.0101 | -1.25 | -0.0053 | -0.66 | 3893 | -0.0158 | -2.71 | -0.0110 | +0.0057 | +0.57 |
| D8.no.pooled | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D8.no.pooled | test | 0 |  |  |  |  |  |  | 4467 | -0.0119 | -1.49 | -0.0061 |  |  |
| D8.no.pooled | holdout | 552 | 0.900 | 0.900 | -0.0054 | -0.34 | +0.0008 | +0.05 | 4563 | -0.0150 | -3.01 | -0.0087 | +0.0095 | +0.57 |
| D8.no.pooled | test+holdout | 552 | 0.900 | 0.900 | -0.0054 | -0.34 | +0.0008 | +0.05 | 9030 | -0.0134 | -2.89 | -0.0075 | +0.0080 | +0.48 |
| D8.no.sport=NBA | holdout | 500 | 0.908 | 0.900 | +0.0016 | +0.10 | +0.0078 | +0.51 | 3557 | -0.0157 | -2.93 | -0.0095 | +0.0173 | +1.07 |
| D8.no.sport=NBA | test+holdout | 500 | 0.908 | 0.900 | +0.0016 | +0.10 | +0.0078 | +0.51 | 3557 | -0.0157 | -2.93 | -0.0095 | +0.0173 | +1.07 |
| D8.no.sport=NFL | train | 0 |  |  |  |  |  |  | 369 | -0.0043 | -0.23 | +0.0012 |  |  |
| D8.no.sport=NFL | test | 0 |  |  |  |  |  |  | 4467 | -0.0119 | -1.49 | -0.0061 |  |  |
| D8.no.sport=NFL | test+holdout | 0 |  |  |  |  |  |  | 4467 | -0.0119 | -1.49 | -0.0061 |  |  |
| D8.no.sport=NHL | holdout | 52 | 0.827 | 0.893 | -0.0731 | -0.94 | -0.0665 | -0.85 | 1006 | -0.0123 | -0.90 | -0.0060 | -0.0609 | -0.78 |
| D8.no.sport=NHL | test+holdout | 52 | 0.827 | 0.893 | -0.0731 | -0.94 | -0.0665 | -0.85 | 1006 | -0.0123 | -0.90 | -0.0060 | -0.0609 | -0.78 |
| D8.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 112 | +0.0055 | +0.16 | +0.0134 |  |  |
| D8.no.band=0.85-0.89 | test | 0 |  |  |  |  |  |  | 1500 | -0.0114 | -1.09 | -0.0036 |  |  |
| D8.no.band=0.85-0.89 | holdout | 251 | 0.884 | 0.871 | +0.0058 | +0.32 | +0.0136 | +0.76 | 2024 | -0.0137 | -1.47 | -0.0058 | +0.0195 | +1.01 |
| D8.no.band=0.85-0.89 | test+holdout | 251 | 0.884 | 0.871 | +0.0058 | +0.32 | +0.0136 | +0.76 | 3524 | -0.0128 | -1.95 | -0.0049 | +0.0185 | +0.99 |
| D8.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 257 | -0.0086 | -0.53 | -0.0041 |  |  |
| D8.no.band=0.90-0.95 | test | 0 |  |  |  |  |  |  | 2967 | -0.0121 | -1.56 | -0.0074 |  |  |
| D8.no.band=0.90-0.95 | holdout | 301 | 0.914 | 0.923 | -0.0148 | -0.66 | -0.0099 | -0.44 | 2539 | -0.0160 | -2.80 | -0.0111 | +0.0012 | +0.05 |
| D8.no.band=0.90-0.95 | test+holdout | 301 | 0.914 | 0.923 | -0.0148 | -0.66 | -0.0099 | -0.44 | 5506 | -0.0139 | -2.82 | -0.0091 | -0.0009 | -0.04 |
| D9.no.pooled | test | 483 | 0.915 | 0.908 | +0.0012 | +0.07 | +0.0069 | +0.44 | 197 | -0.0239 | -0.61 | -0.0181 | +0.0251 | +0.50 |
| D9.no.pooled | holdout | 1065 | 0.897 | 0.901 | -0.0103 | -1.04 | -0.0041 | -0.41 | 340 | -0.0004 | -0.02 | +0.0059 | -0.0099 | -0.49 |
| D9.no.pooled | test+holdout | 1548 | 0.902 | 0.903 | -0.0067 | -0.80 | -0.0006 | -0.08 | 537 | -0.0090 | -0.52 | -0.0029 | +0.0023 | +0.13 |
| D9.no.sport=NBA | holdout | 926 | 0.897 | 0.902 | -0.0103 | -0.98 | -0.0041 | -0.39 | 280 | -0.0022 | -0.10 | +0.0041 | -0.0081 | -0.34 |
| D9.no.sport=NBA | test+holdout | 926 | 0.897 | 0.902 | -0.0103 | -0.98 | -0.0041 | -0.39 | 280 | -0.0022 | -0.10 | +0.0041 | -0.0081 | -0.34 |
| D9.no.sport=NFL | test | 483 | 0.915 | 0.908 | +0.0012 | +0.07 | +0.0069 | +0.44 | 197 | -0.0239 | -0.61 | -0.0181 | +0.0251 | +0.50 |
| D9.no.sport=NFL | test+holdout | 483 | 0.915 | 0.908 | +0.0012 | +0.07 | +0.0069 | +0.44 | 197 | -0.0239 | -0.61 | -0.0181 | +0.0251 | +0.50 |
| D9.no.sport=NHL | holdout | 139 | 0.892 | 0.896 | -0.0104 | -0.26 | -0.0039 | -0.10 | 60 | +0.0081 | +0.17 | +0.0142 | -0.0184 | -0.54 |
| D9.no.sport=NHL | test+holdout | 139 | 0.892 | 0.896 | -0.0104 | -0.26 | -0.0039 | -0.10 | 60 | +0.0081 | +0.17 | +0.0142 | -0.0184 | -0.54 |
| D9.no.band=0.85-0.89 | test | 176 | 0.898 | 0.871 | +0.0184 | +0.95 | +0.0263 | +1.35 | 69 | -0.0675 | -1.18 | -0.0597 | +0.0860 | +1.22 |
| D9.no.band=0.85-0.89 | holdout | 455 | 0.859 | 0.871 | -0.0191 | -1.10 | -0.0112 | -0.65 | 152 | -0.0070 | -0.18 | +0.0010 | -0.0120 | -0.32 |
| D9.no.band=0.85-0.89 | test+holdout | 631 | 0.870 | 0.871 | -0.0086 | -0.64 | -0.0007 | -0.06 | 221 | -0.0259 | -0.84 | -0.0180 | +0.0173 | +0.50 |
| D9.no.band=0.90-0.95 | test | 307 | 0.925 | 0.929 | -0.0087 | -0.50 | -0.0041 | -0.24 | 128 | -0.0004 | -0.01 | +0.0044 | -0.0083 | -0.19 |
| D9.no.band=0.90-0.95 | holdout | 610 | 0.925 | 0.923 | -0.0037 | -0.34 | +0.0012 | +0.11 | 188 | +0.0050 | +0.21 | +0.0098 | -0.0087 | -0.42 |
| D9.no.band=0.90-0.95 | test+holdout | 917 | 0.925 | 0.925 | -0.0054 | -0.60 | -0.0006 | -0.06 | 316 | +0.0028 | +0.15 | +0.0076 | -0.0082 | -0.45 |
| D10.no.pooled | train | 0 |  |  |  |  |  |  | 316 | -0.0010 | -0.04 | +0.0047 |  |  |
| D10.no.pooled | test | 1043 | 0.903 | 0.907 | -0.0100 | -0.67 | -0.0042 | -0.28 | 2979 | -0.0127 | -1.31 | -0.0070 | +0.0027 | +0.16 |
| D10.no.pooled | holdout | 1374 | 0.907 | 0.898 | +0.0023 | +0.29 | +0.0086 | +1.10 | 2175 | -0.0246 | -3.50 | -0.0183 | +0.0269 | +2.56 |
| D10.no.pooled | test+holdout | 2417 | 0.905 | 0.902 | -0.0030 | -0.39 | +0.0031 | +0.40 | 5154 | -0.0178 | -2.80 | -0.0117 | +0.0147 | +1.52 |
| D10.no.sport=NBA | holdout | 1138 | 0.908 | 0.899 | +0.0023 | +0.27 | +0.0086 | +1.01 | 1605 | -0.0258 | -3.30 | -0.0194 | +0.0280 | +2.37 |
| D10.no.sport=NBA | test+holdout | 1138 | 0.908 | 0.899 | +0.0023 | +0.27 | +0.0086 | +1.01 | 1605 | -0.0258 | -3.30 | -0.0194 | +0.0280 | +2.37 |
| D10.no.sport=NFL | train | 0 |  |  |  |  |  |  | 316 | -0.0010 | -0.04 | +0.0047 |  |  |
| D10.no.sport=NFL | test | 1043 | 0.903 | 0.907 | -0.0100 | -0.67 | -0.0042 | -0.28 | 2979 | -0.0127 | -1.31 | -0.0070 | +0.0027 | +0.16 |
| D10.no.sport=NFL | test+holdout | 1043 | 0.903 | 0.907 | -0.0100 | -0.67 | -0.0042 | -0.28 | 2979 | -0.0127 | -1.31 | -0.0070 | +0.0027 | +0.16 |
| D10.no.sport=NHL | holdout | 236 | 0.903 | 0.894 | +0.0024 | +0.12 | +0.0090 | +0.44 | 570 | -0.0214 | -1.38 | -0.0152 | +0.0238 | +1.00 |
| D10.no.sport=NHL | test+holdout | 236 | 0.903 | 0.894 | +0.0024 | +0.12 | +0.0090 | +0.44 | 570 | -0.0214 | -1.38 | -0.0152 | +0.0238 | +1.00 |
| D10.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 100 | +0.0123 | +0.35 | +0.0202 |  |  |
| D10.no.band=0.85-0.89 | test | 379 | 0.876 | 0.872 | -0.0034 | -0.19 | +0.0044 | +0.24 | 1030 | -0.0144 | -1.09 | -0.0066 | +0.0110 | +0.51 |
| D10.no.band=0.85-0.89 | holdout | 639 | 0.878 | 0.871 | -0.0009 | -0.07 | +0.0069 | +0.55 | 1022 | -0.0195 | -1.83 | -0.0116 | +0.0186 | +1.12 |
| D10.no.band=0.85-0.89 | test+holdout | 1018 | 0.877 | 0.871 | -0.0018 | -0.18 | +0.0060 | +0.58 | 2052 | -0.0170 | -2.01 | -0.0091 | +0.0151 | +1.14 |
| D10.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 216 | -0.0071 | -0.41 | -0.0025 |  |  |
| D10.no.band=0.90-0.95 | test | 664 | 0.919 | 0.928 | -0.0138 | -0.95 | -0.0091 | -0.63 | 1949 | -0.0119 | -1.25 | -0.0071 | -0.0019 | -0.12 |
| D10.no.band=0.90-0.95 | holdout | 735 | 0.932 | 0.922 | +0.0051 | +0.49 | +0.0101 | +0.98 | 1153 | -0.0292 | -3.59 | -0.0242 | +0.0342 | +2.88 |
| D10.no.band=0.90-0.95 | test+holdout | 1399 | 0.926 | 0.925 | -0.0039 | -0.46 | +0.0010 | +0.12 | 3102 | -0.0183 | -2.74 | -0.0135 | +0.0144 | +1.40 |
| D11.no.pooled | train | 0 |  |  |  |  |  |  | 118 | -0.0042 | -0.27 | -0.0003 |  |  |
| D11.no.pooled | test | 360 | 0.939 | 0.939 | -0.0043 | -0.35 | -0.0003 | -0.03 | 987 | -0.0122 | -1.30 | -0.0081 | +0.0079 | +0.51 |
| D11.no.pooled | holdout | 1882 | 0.896 | 0.901 | -0.0109 | -1.43 | -0.0048 | -0.62 | 3130 | -0.0160 | -2.55 | -0.0098 | +0.0051 | +0.53 |
| D11.no.pooled | test+holdout | 2242 | 0.903 | 0.907 | -0.0099 | -1.47 | -0.0040 | -0.60 | 4117 | -0.0151 | -2.92 | -0.0094 | +0.0053 | +0.63 |
| D11.no.sport=NBA | holdout | 1561 | 0.897 | 0.902 | -0.0114 | -1.38 | -0.0053 | -0.64 | 2393 | -0.0154 | -2.36 | -0.0092 | +0.0040 | +0.39 |
| D11.no.sport=NBA | test+holdout | 1561 | 0.897 | 0.902 | -0.0114 | -1.38 | -0.0053 | -0.64 | 2393 | -0.0154 | -2.36 | -0.0092 | +0.0040 | +0.39 |
| D11.no.sport=NFL | train | 0 |  |  |  |  |  |  | 118 | -0.0042 | -0.27 | -0.0003 |  |  |
| D11.no.sport=NFL | test | 360 | 0.939 | 0.939 | -0.0043 | -0.35 | -0.0003 | -0.03 | 987 | -0.0122 | -1.30 | -0.0081 | +0.0079 | +0.51 |
| D11.no.sport=NFL | test+holdout | 360 | 0.939 | 0.939 | -0.0043 | -0.35 | -0.0003 | -0.03 | 987 | -0.0122 | -1.30 | -0.0081 | +0.0079 | +0.51 |
| D11.no.sport=NHL | holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D11.no.sport=NHL | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 737 | -0.0181 | -1.25 | -0.0119 | +0.0093 | +0.37 |
| D11.no.band=0.85-0.89 | train | 0 |  |  |  |  |  |  | 2 | +0.1079 | +22.80 | +0.1150 |  |  |
| D11.no.band=0.85-0.89 | test | 5 | 1.000 | 0.888 | +0.1050 | +55.51 | +0.1120 | +56.00 | 13 | +0.0335 | +0.43 | +0.0408 | +0.0715 | +0.89 |
| D11.no.band=0.85-0.89 | holdout | 803 | 0.863 | 0.872 | -0.0166 | -1.26 | -0.0088 | -0.67 | 1375 | -0.0101 | -1.10 | -0.0022 | -0.0065 | -0.40 |
| D11.no.band=0.85-0.89 | test+holdout | 808 | 0.864 | 0.872 | -0.0158 | -1.21 | -0.0080 | -0.61 | 1388 | -0.0097 | -1.07 | -0.0018 | -0.0061 | -0.39 |
| D11.no.band=0.90-0.95 | train | 0 |  |  |  |  |  |  | 116 | -0.0061 | -0.36 | -0.0023 |  |  |
| D11.no.band=0.90-0.95 | test | 355 | 0.938 | 0.940 | -0.0059 | -0.47 | -0.0019 | -0.15 | 974 | -0.0128 | -1.32 | -0.0088 | +0.0069 | +0.44 |
| D11.no.band=0.90-0.95 | holdout | 1079 | 0.921 | 0.923 | -0.0067 | -0.78 | -0.0018 | -0.20 | 1755 | -0.0207 | -2.89 | -0.0158 | +0.0140 | +1.28 |
| D11.no.band=0.90-0.95 | test+holdout | 1434 | 0.925 | 0.927 | -0.0065 | -0.94 | -0.0018 | -0.26 | 2729 | -0.0179 | -3.13 | -0.0133 | +0.0114 | +1.26 |
| D12.yes.pooled.count=0 | test+holdout | 456 | 0.923 | 0.890 | +0.0261 | +1.56 | +0.0329 | +1.97 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=1 | test+holdout | 510 | 0.878 | 0.891 | -0.0196 | -1.27 | -0.0129 | -0.83 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=2 | test+holdout | 462 | 0.881 | 0.892 | -0.0181 | -1.11 | -0.0114 | -0.70 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=3 | test+holdout | 427 | 0.897 | 0.893 | -0.0028 | -0.17 | +0.0038 | +0.24 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=4 | test+holdout | 342 | 0.880 | 0.894 | -0.0205 | -0.85 | -0.0139 | -0.58 | 0 |  |  |  |  |  |
| D12.yes.pooled.count=5 | test+holdout | 390 | 0.921 | 0.896 | +0.0181 | +0.94 | +0.0246 | +1.27 | 0 |  |  |  |  |  |
| D12.yes.pooled.trend | test+holdout | 2587 |  |  |  |  |  |  | 0 |  |  |  | -0.0007 | -0.16 |
| D12.yes.NBA.count=0 | test+holdout | 349 | 0.931 | 0.894 | +0.0311 | +1.75 | +0.0377 | +2.12 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=1 | test+holdout | 368 | 0.859 | 0.895 | -0.0431 | -2.41 | -0.0366 | -2.05 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=2 | test+holdout | 337 | 0.887 | 0.896 | -0.0149 | -0.91 | -0.0084 | -0.51 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=3 | test+holdout | 347 | 0.890 | 0.896 | -0.0121 | -0.62 | -0.0057 | -0.29 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=4 | test+holdout | 297 | 0.879 | 0.896 | -0.0240 | -0.88 | -0.0175 | -0.65 | 0 |  |  |  |  |  |
| D12.yes.NBA.count=5 | test+holdout | 350 | 0.917 | 0.898 | +0.0129 | +0.61 | +0.0193 | +0.91 | 0 |  |  |  |  |  |
| D12.yes.NBA.trend | test+holdout | 2048 |  |  |  |  |  |  | 0 |  |  |  | -0.0005 | -0.10 |
| D12.yes.NFL.count=0 | test+holdout | 106 | 0.896 | 0.880 | +0.0086 | +0.25 | +0.0159 | +0.47 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=1 | test+holdout | 142 | 0.930 | 0.881 | +0.0412 | +1.53 | +0.0485 | +1.80 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=2 | test+holdout | 125 | 0.864 | 0.884 | -0.0267 | -0.65 | -0.0195 | -0.47 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=3 | test+holdout | 80 | 0.925 | 0.880 | +0.0378 | +1.33 | +0.0451 | +1.59 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=4 | test+holdout | 45 | 0.889 | 0.879 | +0.0026 | +0.04 | +0.0100 | +0.17 | 0 |  |  |  |  |  |
| D12.yes.NFL.count=5 | test+holdout | 40 | 0.950 | 0.879 | +0.0636 | +1.52 | +0.0710 | +1.71 | 0 |  |  |  |  |  |
| D12.yes.NFL.trend | test+holdout | 538 |  |  |  |  |  |  | 0 |  |  |  | +0.0036 | +0.42 |
| D12.no.pooled.count=0 | test+holdout | 2340 | 0.885 | 0.905 | -0.0253 | -2.97 | -0.0194 | -2.27 | 0 |  |  |  |  |  |
| D12.no.pooled.count=1 | test+holdout | 2245 | 0.893 | 0.904 | -0.0171 | -1.88 | -0.0112 | -1.22 | 0 |  |  |  |  |  |
| D12.no.pooled.count=2 | test+holdout | 1845 | 0.909 | 0.904 | -0.0006 | -0.07 | +0.0054 | +0.65 | 0 |  |  |  |  |  |
| D12.no.pooled.count=3 | test+holdout | 1383 | 0.889 | 0.905 | -0.0221 | -1.89 | -0.0161 | -1.38 | 0 |  |  |  |  |  |
| D12.no.pooled.count=4 | test+holdout | 946 | 0.907 | 0.902 | -0.0013 | -0.11 | +0.0048 | +0.41 | 0 |  |  |  |  |  |
| D12.no.pooled.count=5 | test+holdout | 823 | 0.917 | 0.904 | +0.0078 | +0.66 | +0.0138 | +1.17 | 0 |  |  |  |  |  |
| D12.no.pooled.trend | test+holdout | 9582 |  |  |  |  |  |  | 0 |  |  |  | +0.0053 | +2.12 |
| D12.no.NBA.count=0 | test+holdout | 918 | 0.886 | 0.901 | -0.0214 | -2.02 | -0.0152 | -1.44 | 0 |  |  |  |  |  |
| D12.no.NBA.count=1 | test+holdout | 813 | 0.897 | 0.900 | -0.0091 | -0.80 | -0.0029 | -0.25 | 0 |  |  |  |  |  |
| D12.no.NBA.count=2 | test+holdout | 712 | 0.885 | 0.898 | -0.0199 | -1.64 | -0.0136 | -1.12 | 0 |  |  |  |  |  |
| D12.no.NBA.count=3 | test+holdout | 614 | 0.888 | 0.901 | -0.0195 | -1.33 | -0.0133 | -0.91 | 0 |  |  |  |  |  |
| D12.no.NBA.count=4 | test+holdout | 521 | 0.896 | 0.899 | -0.0094 | -0.62 | -0.0031 | -0.20 | 0 |  |  |  |  |  |
| D12.no.NBA.count=5 | test+holdout | 479 | 0.914 | 0.902 | +0.0061 | +0.36 | +0.0122 | +0.72 | 0 |  |  |  |  |  |
| D12.no.NBA.trend | test+holdout | 4057 |  |  |  |  |  |  | 0 |  |  |  | +0.0035 | +1.20 |
| D12.no.NFL.count=0 | test+holdout | 1124 | 0.884 | 0.909 | -0.0303 | -2.16 | -0.0245 | -1.75 | 0 |  |  |  |  |  |
| D12.no.NFL.count=1 | test+holdout | 1192 | 0.898 | 0.908 | -0.0166 | -1.09 | -0.0108 | -0.71 | 0 |  |  |  |  |  |
| D12.no.NFL.count=2 | test+holdout | 934 | 0.925 | 0.909 | +0.0102 | +0.76 | +0.0159 | +1.18 | 0 |  |  |  |  |  |
| D12.no.NFL.count=3 | test+holdout | 612 | 0.892 | 0.910 | -0.0238 | -1.16 | -0.0182 | -0.89 | 0 |  |  |  |  |  |
| D12.no.NFL.count=4 | test+holdout | 310 | 0.929 | 0.909 | +0.0139 | +0.59 | +0.0196 | +0.83 | 0 |  |  |  |  |  |
| D12.no.NFL.count=5 | test+holdout | 295 | 0.919 | 0.907 | +0.0054 | +0.22 | +0.0113 | +0.45 | 0 |  |  |  |  |  |
| D12.no.NFL.trend | test+holdout | 4467 |  |  |  |  |  |  | 0 |  |  |  | +0.0072 | +1.52 |
| D12.no.NHL.count=0 | test+holdout | 298 | 0.889 | 0.902 | -0.0189 | -0.77 | -0.0128 | -0.52 | 0 |  |  |  |  |  |
| D12.no.NHL.count=1 | test+holdout | 240 | 0.858 | 0.899 | -0.0470 | -2.06 | -0.0408 | -1.79 | 0 |  |  |  |  |  |
| D12.no.NHL.count=2 | test+holdout | 199 | 0.925 | 0.901 | +0.0179 | +1.04 | +0.0241 | +1.40 | 0 |  |  |  |  |  |
| D12.no.NHL.count=3 | test+holdout | 157 | 0.879 | 0.898 | -0.0255 | -0.77 | -0.0192 | -0.58 | 0 |  |  |  |  |  |
| D12.no.NHL.count=4 | test+holdout | 115 | 0.896 | 0.895 | -0.0060 | -0.15 | +0.0005 | +0.01 | 0 |  |  |  |  |  |
| D12.no.NHL.count=5 | test+holdout | 49 | 0.939 | 0.894 | +0.0381 | +0.90 | +0.0447 | +1.06 | 0 |  |  |  |  |  |
| D12.no.NHL.trend | test+holdout | 1058 |  |  |  |  |  |  | 0 |  |  |  | +0.0075 | +1.00 |
| D1c.yes.pooled | test+holdout | 1159 |  |  |  |  |  |  | 1428 |  |  |  | +0.0325 | +1.47 |
| D1c.yes.NBA | test+holdout | 994 |  |  |  |  |  |  | 1054 |  |  |  | +0.0338 | +1.28 |
| D1c.yes.NFL | test+holdout | 165 |  |  |  |  |  |  | 373 |  |  |  | +0.0284 | +0.67 |
| D9c.yes.pooled | test+holdout | 637 |  |  |  |  |  |  | 101 |  |  |  | +0.0526 | +1.29 |
| D9c.yes.NBA | test+holdout | 584 |  |  |  |  |  |  | 91 |  |  |  | +0.0585 | +1.26 |
| D9c.yes.NFL | test+holdout | 53 |  |  |  |  |  |  | 10 |  |  |  | -0.0160 | -0.17 |
| D2c.yes.pooled | test+holdout | 826 |  |  |  |  |  |  | 1761 |  |  |  | +0.0262 | +1.38 |
| D2c.yes.NBA | test+holdout | 721 |  |  |  |  |  |  | 1327 |  |  |  | +0.0322 | +1.49 |
| D2c.yes.NFL | test+holdout | 105 |  |  |  |  |  |  | 433 |  |  |  | -0.0035 | -0.10 |
| D7c.yes.pooled | test+holdout | 1166 |  |  |  |  |  |  | 1421 |  |  |  | +0.0318 | +1.42 |
| D7c.yes.NBA | test+holdout | 1000 |  |  |  |  |  |  | 1048 |  |  |  | +0.0326 | +1.21 |
| D7c.yes.NFL | test+holdout | 166 |  |  |  |  |  |  | 372 |  |  |  | +0.0294 | +0.70 |
| D1c.no.pooled | test+holdout | 3152 |  |  |  |  |  |  | 6430 |  |  |  | +0.0074 | +0.65 |
| D1c.no.NBA | test+holdout | 1614 |  |  |  |  |  |  | 2443 |  |  |  | +0.0086 | +0.55 |
| D1c.no.NFL | test+holdout | 1217 |  |  |  |  |  |  | 3250 |  |  |  | +0.0090 | +0.46 |
| D1c.no.NHL | test+holdout | 321 |  |  |  |  |  |  | 737 |  |  |  | -0.0275 | -0.99 |
| D9c.no.pooled | test+holdout | 1548 |  |  |  |  |  |  | 537 |  |  |  | -0.0002 | -0.01 |
| D9c.no.NBA | test+holdout | 926 |  |  |  |  |  |  | 280 |  |  |  | -0.0105 | -0.43 |
| D9c.no.NFL | test+holdout | 483 |  |  |  |  |  |  | 197 |  |  |  | +0.0237 | +0.45 |
| D9c.no.NHL | test+holdout | 139 |  |  |  |  |  |  | 60 |  |  |  | -0.0238 | -0.83 |
| D2c.no.pooled | test+holdout | 2951 |  |  |  |  |  |  | 6631 |  |  |  | +0.0089 | +0.81 |
| D2c.no.NBA | test+holdout | 1417 |  |  |  |  |  |  | 2640 |  |  |  | +0.0119 | +0.88 |
| D2c.no.NFL | test+holdout | 1213 |  |  |  |  |  |  | 3254 |  |  |  | +0.0084 | +0.43 |
| D2c.no.NHL | test+holdout | 321 |  |  |  |  |  |  | 737 |  |  |  | -0.0275 | -0.99 |
| D7c.no.pooled | test+holdout | 3192 |  |  |  |  |  |  | 6390 |  |  |  | +0.0059 | +0.49 |
| D7c.no.NBA | test+holdout | 1636 |  |  |  |  |  |  | 2421 |  |  |  | +0.0114 | +0.72 |
| D7c.no.NFL | test+holdout | 1231 |  |  |  |  |  |  | 3236 |  |  |  | +0.0028 | +0.14 |
| D7c.no.NHL | test+holdout | 325 |  |  |  |  |  |  | 733 |  |  |  | -0.0241 | -0.86 |
| D13.yes.pooled.warmup | test+holdout | 1153 | 0.900 | 0.891 | +0.0028 | +0.26 | +0.0095 | +0.89 | 0 |  |  |  |  |  |
| D13.yes.pooled.eligible | test+holdout | 1159 | 0.900 | 0.894 | -0.0010 | -0.08 | +0.0056 | +0.48 | 275 | -0.0352 | -1.46 | -0.0287 | +0.0343 | +1.26 |
| D13.yes.NBA.warmup | test+holdout | 822 | 0.904 | 0.894 | +0.0032 | +0.25 | +0.0098 | +0.77 | 0 |  |  |  |  |  |
| D13.yes.NBA.eligible | test+holdout | 994 | 0.896 | 0.897 | -0.0068 | -0.53 | -0.0004 | -0.03 | 232 | -0.0546 | -1.98 | -0.0482 | +0.0477 | +1.54 |
| D13.yes.NFL.warmup | test+holdout | 330 | 0.891 | 0.882 | +0.0014 | +0.06 | +0.0086 | +0.40 | 0 |  |  |  |  |  |
| D13.yes.NFL.eligible | test+holdout | 165 | 0.921 | 0.879 | +0.0344 | +1.50 | +0.0418 | +1.83 | 43 | +0.0692 | +1.74 | +0.0767 | -0.0348 | -0.73 |
| D13.no.pooled.warmup | test+holdout | 4926 | 0.895 | 0.905 | -0.0161 | -2.46 | -0.0102 | -1.55 | 0 |  |  |  |  |  |
| D13.no.pooled.eligible | test+holdout | 3152 | 0.902 | 0.904 | -0.0081 | -1.14 | -0.0020 | -0.29 | 1504 | -0.0130 | -1.23 | -0.0069 | +0.0049 | +0.39 |
| D13.no.NBA.warmup | test+holdout | 1756 | 0.889 | 0.900 | -0.0174 | -2.18 | -0.0111 | -1.40 | 0 |  |  |  |  |  |
| D13.no.NBA.eligible | test+holdout | 1614 | 0.898 | 0.901 | -0.0086 | -1.09 | -0.0024 | -0.31 | 687 | -0.0157 | -1.21 | -0.0094 | +0.0071 | +0.43 |
| D13.no.NFL.warmup | test+holdout | 2642 | 0.902 | 0.909 | -0.0128 | -1.21 | -0.0070 | -0.67 | 0 |  |  |  |  |  |
| D13.no.NFL.eligible | test+holdout | 1217 | 0.908 | 0.909 | -0.0071 | -0.50 | -0.0014 | -0.10 | 608 | -0.0174 | -0.82 | -0.0116 | +0.0103 | +0.42 |
| D13.no.NHL.warmup | test+holdout | 528 | 0.877 | 0.899 | -0.0287 | -1.51 | -0.0225 | -1.18 | 0 |  |  |  |  |  |
| D13.no.NHL.eligible | test+holdout | 321 | 0.894 | 0.896 | -0.0088 | -0.34 | -0.0024 | -0.09 | 209 | +0.0087 | +0.48 | +0.0147 | -0.0176 | -0.76 |
