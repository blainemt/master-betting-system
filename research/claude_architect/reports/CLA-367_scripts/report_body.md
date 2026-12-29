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
7. Ledger: {{N_VARIANTS}} variants, {{N_ROWS}} variant-by-split rows, all in Appendix A. No rule variant has a positive profit t-stat of 2 or more for the selected group; the largest contrast t-stat is 2.88 among 477 contrast tests, fewer large values than chance alone would give.
8. "Role-locked" here means "listed in the 85-95c band on earlier dates". The file has no minutes, snaps, usage or injury data, so true role stability was not tested. That is the main limit on what this KILL covers.

## 1. Data and what was verified

Verified facts (commands in `CLA-367_scripts/`, all reproducible offline):

- File: `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`. SHA-256 computed with `sha256sum` = `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`, equal to the brief. 50,022 rows. The loader re-checks both on every run ({{LN:cla367_lib.py:load}}).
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

**Role-lock (primary, D1).** A player leg on date d is role-locked when, over the player's team's previous 5 slate dates strictly before d (dates on which the team has a game in this file and the sport has player-leg coverage), the same player has at least one leg (YES or NO) in the same `stat_family` on at least 3 of them. With fewer than 5 earlier team dates the available ones are used, so the flag is impossible until the team has 3 earlier dates. Code: {{LN:cla367_lib.py:add_flags}}, {{LN:cla367_lib.py:prev_k}}, {{LN:cla367_lib.py:build_calendars}}.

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

**No look-ahead.** Flags use strictly earlier dates only; outcomes never enter a flag. `test_cla367.py` checks both: cutting the file at four different dates leaves every earlier flag unchanged, and flipping every outcome leaves every flag unchanged ({{LN:test_cla367.py:test_real_file_hash_and_no_lookahead}}, {{LN:test_cla367.py:test_outcome_does_not_enter_flags}}).

**Money.** Entry at the ask. Fee = 0.07 x ask x (1 - ask) per contract, unrounded ({{LN:cla367_lib.py:fee}}), which is 0.63c at a 90c ask. Profit per $1 contract = hit - ask - fee ({{LN:cla367_lib.py:profit}}). Calibration gap = hit - ask.

**Standard errors.** Cluster-robust (CR1) by game and separately by date; the larger is reported and used for every t-stat ({{LN:cla367_lib.py:mean_t}}, {{LN:cla367_lib.py:diff_t}}, {{LN:cla367_lib.py:ols_cluster}}). For the primary cell the game-clustered SE (1.16c) is the larger; date-clustered is 0.78c and a player-clustered side check gives 0.93c.

**Splits.** Train = dates up to 2026-09-30, test = 2026-10-01 to 2026-11-30, holdout = 2026-12-01 to 2026-12-26 ({{LN:cla367_lib.py:split_of}}). All three are reported, plus a pooled "test+holdout" row.

**Why nothing was chosen on train.** Train holds two NFL dates of player legs and the flag needs three earlier team dates, so train has **zero** role-locked legs. There is nothing to tune. The brief's definition was therefore taken as the single primary and every other definition was declared a sensitivity variant, in writing, before any outcome statistic by group was computed (`CLA-367_scripts/PREREG.md`). Because sports map onto splits (NFL is test, NBA and NHL are holdout), "test" and "holdout" are in effect one out-of-train look per sport, not two.

**Pre-registered decision rule.** NOMINATE only if all three hold for `player_yes` under D1: (1) role-locked profit after fee is positive with t >= 2.0 pooled over test + holdout; (2) the locked-minus-not contrast is positive with t >= 2.0 in the full-window control D9; (3) role-locked profit is positive in both NFL and NBA. Otherwise KILL. Sub-cells do not rescue a failed primary; they are listed as leads only at t >= 3.0.

Column key for every table: "locked" columns describe the selected group (for D0 rows, all legs); "not" columns describe the rest; "diff" = locked minus not. Profit and gap are in dollars per $1 contract (0.0100 = 1c). Empty cells mean the group is empty or has fewer than two clusters.

## 3. Baseline: all player legs at 85-95c (no rule)

{{TABLE:baseline}}

- `player_yes`, test + holdout: 2,587 legs hit 89.6% against a mean ask of 89.3%. Gap +0.37 points (t = +0.53), profit after fee -0.29c (t = -0.42). The ask is close to fair and the fee takes the rest.
- `player_no`, test + holdout: 9,582 legs hit 89.7% against 90.4%. Gap -0.70 points (t = -1.57), profit after fee **-1.30c (t = -2.92)**.
- So the starting point for any player-leg rule in this band is a small loss for YES and a clearer loss for NO.

## 4. Primary result: role-locked YES legs (D1)

{{TABLE:primary}}

- **Pooled test + holdout: role-locked n = 1,159, profit -0.10c (t = -0.08).** 95% interval -2.37c to +2.18c. Gap +0.56 points (t = +0.48). 16 of 24 dates had a positive mean, which the pooled mean does not confirm because the losing dates are larger.
- Not role-locked: n = 1,428, profit -0.45c (t = -0.46). Contrast +0.36c (t = +0.24).
- NFL (test): role-locked n = 165 over 32 games and 15 dates, profit +3.44c (t = +1.50), gap +4.18 points (t = +1.83). Not locked: +0.92c (t = +0.48). Contrast +2.52c (t = +0.83).
- NBA (holdout): role-locked n = 994 over 69 games and 9 dates, profit -0.68c (t = -0.53), gap -0.04 points. Not locked: -0.95c (t = -0.82). Contrast +0.27c (t = +0.16).
- Decision rule: condition 1 fails (profit is not positive, t = -0.08); condition 2 fails (D9 contrast t = +1.24, Section 6); condition 3 fails (NBA is negative). **KILL.**

## 5. By stat family and ask band (D1, YES legs)

By sport and stat family, test + holdout:

{{TABLE:family}}

- No family has a role-locked profit t-stat above 1.5. The highest t-stat is NFL Receiving (+3.73c, t = +1.41, n = 119); NFL Passing has a similar mean on 28 legs (+3.82c, t = +0.84). The lowest is NBA points (-2.77c, t = -1.11, n = 219).
- NBA threes run the wrong way: the *not* role-locked legs made +4.27c (t = +2.57, n = 194) and the role-locked ones +0.36c (t = +0.16). That is one of 531 not-locked cells and does not survive a multiple-testing count; it is recorded, not proposed.
- NBA points floors under-hit in both groups (86.8% against an 88.8% ask for the role-locked group; neither is significant). An earlier brief (CLA-332, per my session notes, not re-checked here) reported the same direction for points floors.

By ask band, test + holdout:

{{TABLE:bands}}

- Two-band split: role-locked 0.85-0.89 gives +0.42c (t = +0.29); 0.90-0.95 gives -0.61c (t = -0.43). Neither band shows an edge and neither contrast exceeds t = 0.5.
- The NFL 0.92-0.95 row (16 of 16 hit, t = +27.7) and a 9-leg D9 row in the appendix are degenerate: when every leg hits, the only variance left is the spread of asks, so the t-stat is meaningless. Read them as "n = 16, all hit" and nothing more.
- The sport x family x band cells (15 cells for YES, 16 for NO) are in Appendix A (`D1.yes.<sport>/<family>/band=...`); none of the role-locked groups reaches |t| = 2.

## 6. Controls: is the contrast real or a warm-up artefact?

The not-locked group mixes two different things: legs from a team's first two or three dates in the file, where the flag is impossible, and legs where the flag was possible but the player was not listed often enough. D9 and D13 separate them.

{{TABLE:controls}}

- **Full window (D9):** only teams with at least 5 earlier dates. Role-locked n = 637, profit +0.22c (t = +0.13). Not locked n = 101, -4.89c (t = -1.29). Contrast +5.10c (t = +1.24).
- **Warm-up split (D13):** warm-up legs (n = 1,153) made +0.28c (t = +0.26), about the same as role-locked legs (-0.10c). The whole contrast comes from 275 eligible-but-not-locked legs at -3.52c (t = -1.46).
  - In NBA those legs (n = 232) lost 5.46c (t = -1.98, 9 date clusters); in NFL (n = 43) they made +6.92c (t = +1.74). The sign flips between sports.
- **Controlled regression (D1c):** flag coefficient +3.25c (t = +1.47) pooled; +3.38c (t = +1.28) NBA; +2.84c (t = +0.67) NFL. D9c: +5.26c (t = +1.29).
- Reading: the positive contrasts say "a newly listed NBA player floor did badly in December 2026" more than "a persistently listed floor does well". The side one would actually buy, the role-locked leg, sits at zero before the fee in every control.

Dose response (D12), test + holdout:

{{TABLE:dose}}

- Pooled YES profit by count of earlier listed dates: 0 -> +2.61c, 1 -> -1.96c, 2 -> -1.81c, 3 -> -0.28c, 4 -> -2.05c, 5 -> +1.81c. Trend -0.07c per date (t = -0.16). A real "role-lock" effect should rise with the count; this does not.

## 7. Sensitivity definitions (YES legs, test + holdout)

{{TABLE:sens}}

- Role-locked profit across D2 to D11 pooled ranges from -0.58c (D3) to +1.81c (D5); every t-stat is below 1.
- The strictest rule, 5 of 5 (D5), is the best: n = 390, +1.81c (t = +0.94), contrast +2.48c (t = +1.26); NFL n = 40, +6.36c (t = +1.52). It is the natural candidate if anyone wants to revisit this with a real role measure, but it is far from the bar and was not chosen on train.
- Tight quotes (D10) lift the role-locked group to +0.90c (t = +0.71); one rung per player (D11) gives -0.44c (t = -0.37).

## 8. Contrast: player NO legs

{{TABLE:no_main}}

{{TABLE:no_cells}}

{{TABLE:no_controls}}

- Role-locked NO legs: n = 3,152, profit -0.81c (t = -1.14), gap -0.20 points. Not locked: n = 6,430, -1.54c (t = -2.78). Contrast +0.73c (t = +0.83).
- The contrast shrinks to +0.23c (t = +0.13) in the full-window control and to -0.02c (t = -0.01) with controls (D9c). Inside eligible legs (D13) it is +0.49c (t = +0.39).
- Dose: NO legs with no earlier same-family listing lost 2.53c (t = -2.97, n = 2,340); those with 5 of 5 made +0.78c (t = +0.66, n = 823). Trend +0.53c per date (t = +2.12). 84% of the zero-count NO legs (1,973 of 2,340) are warm-up legs from a team's first dates in the file, so this cannot be separated from a calendar effect here.
- Largest NO contrast cells: NBA threes +3.90c (t = +2.19) and NBA threes at 0.90-0.95 +5.34c (t = +2.58). The role-locked NBA threes NO group itself is +1.50c (t = +1.39), not significant. With 477 contrast tests these are expected by chance.
- Nothing here supports buying NO legs. At most it is a weak "avoid" hint for first-time-listed NO legs, and it does not survive the controls.

## 9. Multiple-testing count

- Ledger: {{N_VARIANTS}} variants, {{N_ROWS}} variant-by-split rows (Appendix A, and `CLA-367_scripts/out/ledger.csv` with the rule text on every row).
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

## Appendix A. Full variant ledger ({{N_ROWS}} rows, {{N_VARIANTS}} variants)

Variant id = `<definition>.<yes|no>.<cell>`; definitions are in Section 2. In cell names a slash separates sport, family and band. For D0, D12 count rows and D13 warm-up rows the "locked" columns hold the whole group and there is no "not" group. For trend and controlled rows (`.trend`, `D1c`, `D2c`, `D7c`, `D9c`) "diff profit" is the regression coefficient and "n locked" / "n not" are the group sizes (for trend rows, the total n).

{{LEDGER}}
