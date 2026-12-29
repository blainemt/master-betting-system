**Every date in this file has been used in earlier research, so these results can only KILL the idea or NOMINATE it for a forward paper test on new games. They cannot promote anything to live tickets.**

# CLA-368: Small 3/5/8-leg tickets from Kalshi 85-95c legs, with fill haircuts (lane 28b)

**VERDICT: KILL** (small cross-game tickets built from unselected 85-95c pregame legs bought at the ask, whether the legs are drawn at random or taken safest-first).

## Executive summary

1. **The legs lose at the ask, so the tickets lose more.** Across all 50,022 legs the hit rate is 1.60 points below the ask (t = -6.34) and 0.08 points above the mid (t = +0.36). The mid is the right probability; the ask is too high by about half the quote width (1.69c on average). After the taker fee a single leg loses 1.96c / 2.59c / 1.56c per $1 contract in train / test / holdout (t = -2.25 / -7.77 / -4.13).
2. **Random tickets, paid the full fair multiple, with the per-leg fee:** 3 legs -5.8% / -9.3% / -4.1% per $1 staked (t = -1.60 / -5.82 / -3.23); 5 legs -10.6% / -13.1% / -7.0% (t = -1.73 / -6.06 / -3.42); 8 legs -14.3% / -21.1% / -12.0% (t = -1.34 / -7.55 / -3.74). With no fee they still lose in every split (3 legs -3.8% / -7.4% / -2.2%).
3. **Payout multiples of 0.90 and 0.80 of fair make it far worse.** Among the 342 rule-by-split cells that have at least two dates, none is positive at 0.90 or at 0.80 once the fee is charged. Random 3-leg tickets on the full pool need to be paid 1.04x to 1.10x the fair multiple just to break even.
4. **Safest-first is not safer in money terms.** Highest-ask tickets on the full pool return -1.7% / -5.2% / -7.5% at 3 legs and -21.6% / -18.1% / -21.6% at 8 legs. The 0.94 and 0.95 legs miss their ask by as many points as the cheaper ones (-2.2 and -1.8 points, t = -5.1 each) while paying the least. None of @@CONTRAST_N@@ paired safest-minus-random contrasts reaches t = +2.
5. **The train-chosen rule fails out of sample.** The best rule on train (3-leg safest-first on quotes 2c wide or tighter) shows +1.2% (t = +0.30) on train, then -3.8% (t = -1.20) on test and -9.9% (t = -2.56) on holdout. The pre-registered nomination test fails.
6. **Nothing survives the ledger.** @@LEDGER_RULES@@ rules, each priced 7 ways (@@LEDGER_PRICED@@ priced variants), on three splits, plus @@LEDGER_RULES@@ date-weighting checks. In the headline cell (fee, full multiple) no rule has t >= 2 in any split; 70 of 117 test cells and 72 of 126 holdout cells have t <= -2.
7. **The only rule positive in all three splits is noise:** 3-leg safest-first moneyline tickets (V048, and V057 on the nearly identical tight-quote pool), +1.1% / +3.3% / +1.2% with t of 0.5 or less, and its 5- and 8-leg versions lose in every split.
8. **Scope of the KILL.** The file has no Protected (`*PROT`) series, no depth, no real fills and no model. This kills blind small tickets at the ask. It says nothing about tickets whose legs are chosen by a model that beats the mid, and nothing about resting orders at better prices.

## 1. Data and what was verified

Verified facts (all reproducible offline from `research/claude_architect/reports/CLA-368_scripts/`):

- File: `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`. `sha256sum` gives `0aaaa2255c3690f79c6c16532ac9a31a708ecd2f4f4fcf311c0bf557d96398c0`, equal to the brief. 50,022 rows. The loader re-checks both and stops on a mismatch (`CLA-368_scripts/cla368_lib.py:33-41`).
- Asks are whole cents from 0.85 to 0.95. Every `quote_minutes_before_start` is positive (0.42 to 1,440; 60 minutes on 15,124 rows, 30 minutes on 5,631). `outcome_hit` is 1 on 44,392 rows and 0 on 5,630.
- 5,195 games; every game sits on exactly one date, so "one leg per game" also means one leg per game per date. Legs per game run from 1 to 105.
- No date / ticker / side appears twice. 16 tickers appear with both sides (10 totals and 6 spreads, wide or empty books). 1,155 moneyline games carry a mirror pair (`struct_check.py`) (YES on one team and NO on the other). A ticket can hold only one leg per game, so a mirror pair can never be on the same ticket; it only double-weights that event inside its game.
- Quote width: 5,288 rows (10.6%) are wider than 5c; 313 are wider than 30c.

| Split | Dates | Games | Rows | What is in it |
|---|---|---|---|---|
| train (to 2026-09-30) | 149 (2025-11-03 to 2026-09-28) | 1,484 | 2,929 | NCAAB game legs 2,004; NCAAF game legs 523; NFL player legs 402 (2 dates) |
| test (2026-10-01 to 2026-11-30) | 61 | 2,657 | 30,301 | NCAAF game 10,293; NCAAB game 9,644; NFL player 5,005; NBA game 4,657; NHL game 702 |
| holdout (2026-12-01 to 2026-12-26) | 24 | 1,054 | 16,792 | NBA 8,958 (game 2,853, player 6,105); NCAAB game 5,830; NHL 1,501 (game 442, player 1,059); NFL game 503 |

Dates with at least 3 / 5 / 8 games in the full pool: train 122 / 93 / 62 of 149; test 52 / 47 / 39 of 61; holdout 23 / 23 / 23 of 24.

**Train is thin and unlike the rest.** It holds 6% of the rows, is mostly NCAAB moneylines, has no NBA or NHL, and has player legs on two dates only. A rule "chosen on train" is chosen on little evidence. This is a property of the file, not something the analysis can repair.

## 2. Method

Everything was fixed in `CLA-368_scripts/PREREG.md` before the first ticket was built. That file also records what had been seen by then: leg-level hit rate against ask by quote width, for all three splits, from `profile.py`. No ticket-level number had been computed.

- **Splits**: `cla368_lib.py:53`. **Fee**: 0.07 x ask x (1 - ask), unrounded (`cla368_lib.py:61`). **Leg profit** = hit - ask - fee (`cla368_lib.py:66`).
- **Ticket**: k legs (k = 3, 5, 8) from one date, exactly one leg from each of k different games. It wins only if every leg hits. Fair probability A = product of the k asks.
- **Return per $1 staked** (`cla368_lib.py:206-212`):
  - no fee: win x m / A - 1, with payout multiple m in {1.00, 0.90, 0.80} of fair;
  - per-leg fee stress: win x m / product of (ask + fee) - 1. Each leg is charged its own taker fee, which is harsher than Kalshi's single combo fee;
  - sensitivity at m = 1.00 only: one taker fee on the combo price, win / (A + 0.07 x A x (1 - A)) - 1 (`cla368_lib.py:215`).
- **2,000 tickets per size per date** on every date with at least k games in the pool. The generator is seeded from seed 368, the date, the size and the variant name only (`cla368_lib.py:130`, `analyze.py:90`), so a date's tickets cannot depend on any other date. Selection never reads an outcome (tested: flipping every outcome leaves every ticket unchanged).
- **Selection rules** (`cla368_lib.py:173-198`):
  - `RANDOM` (primary): k games uniformly, then one leg uniformly inside each game.
  - `RANDOM_LEGW`: games drawn in proportion to their number of legs. This equals shuffling the date's legs and keeping the first k from different games (tested against that definition).
  - `SAFEST`: each game's highest-ask leg, then the k games with the highest such ask. Every tie is broken at random, so the 2,000 draws average over the arbitrary tie-breaks.
- **Pools** (`cla368_lib.py:100-115`), all using quote-time fields only: `ALL` (the brief's literal pool), `TIGHT5` and `TIGHT2` (ask minus bid of 5c / 2c or less), `GAME`, `GAME_T5`, `ML`, `ML_T5`, `PLAYER`, `PL_YES`, `PL_NO`, `ASK85_89`, `ASK90_95`, `NO_NCAAB`, `NO_NCAAB_T5`.
- **Standard errors**. Tickets: clustered by date, because tickets on a date share legs and games (`cla368_lib.py:251`, tested equal to the row-level cluster formula). Legs: clustered by game and by date, the larger one reported (`cla368_lib.py:241-246`). All use the G/(G-1) small-sample factor.
- **Weighting**. Every eligible date carries 2,000 tickets, so every eligible date has equal weight. On thin dates fewer than 2,000 different tickets exist and draws repeat; section 7 re-weights dates by their number of distinct tickets.
- **Variant count**. 14 pools x 3 sizes x 3 selections = @@LEDGER_RULES@@ rules. Each is priced 7 ways (3 multiples x 2 fee modes, plus the combo-fee check) = @@LEDGER_PRICED@@ priced variants, each reported on three splits. Appendix A lists all of them (@@LEDGER_CELLS@@ priced cells with data). The date-weighting check adds @@LEDGER_RULES@@ more headline variants. Total simulated: @@TOTAL_TICKETS@@ tickets in @@DATE_CELLS@@ pool-size-selection-date cells.
- **Decision rule (pre-registered)**. Headline cell = full fair multiple with the per-leg fee. Train-chosen rule = highest train t among rules with at least 30 train dates. NOMINATE only if that rule has train mean > 0, test mean > 0 with t >= 2.0, and holdout mean > 0. Any other rule with test t >= 3.5 (Bonferroni for 126 rules) and a positive holdout is a lead, not a nomination.

Checks that ran: 17 unit tests pass (`python3 -m unittest test_cla368`); a second full run in a fresh process reproduced every ledger mean and count exactly (`check_rerun.py`); sampled `RANDOM` results match an independent closed form (section 7).

## 3. Leg-level calibration

Gap = hit rate minus ask, in points. Profit = hit - ask - fee, in cents per $1 contract. t-stats use the larger of the game-clustered and date-clustered standard error.

@@LEG_POOL@@

Reading it:

- Every pool except player YES (538 test legs) has a negative gap to the ask in both test and holdout. After the fee the only positive pool-by-split cell is that same player YES test cell.
- **Hit minus mid is about zero** in the large pools (ALL: +0.08 points over all splits, t = +0.36; TIGHT5: -0.14, t = -0.56). The market mid is calibrated in this band; the buyer at the ask pays the half-spread and then the fee. My notes from earlier briefs on other data (CLA-103, CLA-184, CLA-274) record the same pattern; I did not re-open those files here.
- Player YES legs in test (NFL, 538 legs) show +2.4 points (t = +1.65). That is the same NFL signal CLA-367 reported, and it is absent in holdout (NBA, -0.2 points). It is not a new lead.

By quote width:

@@LEG_WIDTH@@

Wide quotes are traps: a 0.95 ask over a 0.05 bid is a stale offer, not a 95% event. Legs with a quote wider than 30c hit 62% / 80% / 70% against asks of 91% to 93%. Filtering to tight quotes removes the worst of the loss but does not make the remainder positive.

By ask, in whole cents. Cells are gap in points (t) [legs]:

@@LEG_ASK@@

There is no cent in the band where the ask is cheap. The gap is negative at all 11 prices over the full window, and after the fee the t-stat is -2 or lower at every price.

By sport and leg type. Cells are gap in points (t) [legs]:

@@LEG_SPORT@@

## 4. Ticket results

Main pools. Each cell is mean return per $1 staked (t-stat, clustered by date). "Fee" is the per-leg fee stress; 1.00 / 0.90 / 0.80 is the payout multiple relative to 1 / (product of asks).

@@TICKET_MAIN@@

How the whole ledger is distributed (cells with at least two dates):

@@TDIST@@

- In the headline cell no rule reaches t = +2 in any split. The largest positive t is +1.54 (test, player YES 3-leg, 9 dates).
- With the fee and a 0.90 or 0.80 multiple, not one of the 342 cells has a positive mean.
- Eighteen train cells and no test or holdout cells rest on a single date (the three player pools, 3 and 5 legs, on the one NFL train date with enough games). They have a mean and no standard error; Appendix A shows them with t = n/a. One of them (player legs, 5-leg safest-first, V069) is still positive at the 0.90 multiple with the fee (+1.3%). One date is not evidence.

Train ranking in the headline cell, rules with at least 30 train dates (@@N_TRAIN_ELIGIBLE@@ of @@LEDGER_RULES@@ rules), top 12 and bottom 3:

@@TRAIN_RANK@@

The train-chosen rule is @@TRAIN_CHOSEN@@. No rule on train has a t-stat above +0.30, so train does not pick a winner; it picks the least bad of a set of noisy zeros. Out of sample it loses.

## 5. Safest-first against random

Paired by date (same dates, same pool, same size), headline cell:

@@CONTRAST@@

Across every pool and size there are @@CONTRAST_N@@ paired contrasts with a t-stat: @@CONTRAST_POS2@@ at t >= +2 and @@CONTRAST_NEG2@@ at t <= -2. The sign flips between splits (better than random on test, worse on holdout).

Why highest-ask tickets do not help:

- Safest-first 3-leg tickets on the full pool are nearly all 0.95 legs and pay about 1.17x. Their fair win rate was 85.5% on test and 85.7% on holdout; they actually won 82.0% and 80.1%.
- The 0.95 legs hit 93.2% over the full window (1.8 points under the ask, t = -5.05), and 92.9% on holdout (2.1 points under, t = -3.11). The shortfall in points is at least as large as at 0.85 (1.3 points), and the price leaves the least room: a 2-point miss per leg is a large part of the 5c margin.
- The fee is smallest at 0.95 (0.33c against 0.89c at 0.85), which is why safest-first looks relatively better with the fee than without it. It still loses.

## 6. Why ticket construction cannot fix it

One leg per game makes legs on a ticket close to independent, so the expected gross return of a ticket is close to the product of each leg's hit / ask. The table compares (mean hit / ask per leg) to the power k with the realised no-fee return of the leg-weighted random tickets.

@@RATIO@@

- The per-leg ratio is 0.978 to 0.991 in the three big pools (ALL, TIGHT5, TIGHT2) on test and holdout. Three legs compound that to about -3% to -6%; eight legs to about -7% to -16%. The realised ticket returns on test and holdout track those figures to within a few points.
- The two columns are weighted differently, which is why train and the all-splits rows match less well. The leg ratio weights every leg equally (test supplies most legs). Tickets weight every eligible date equally (train supplies most dates, many of them thin).
- The game-clustered and date-clustered leg standard errors are close (full pool, gap to ask: 0.30 and 0.33 points on test, 0.32 and 0.38 on holdout; `out/leg_calibration.json`). Same-day cross-game dependence is therefore small, and no hidden correlation rescues or sinks the tickets beyond the leg arithmetic.
- My notes from CLA-311 record the same size of effect on its ticket set (per-leg drag about 0.98; broad 3-leg tickets -5.5%, 12-leg -38%). I did not re-open that brief's files here.

So a ticket is a way to multiply a small per-leg loss. Size changes how fast the loss compounds, not its sign.

## 7. Sensitivities

**Sampler against a closed form.** For `RANDOM` the exact expected gross return on a date is the elementary symmetric mean of the per-game averages of hit / ask (`cla368_lib.py:273`), with no sampling at all.

@@EXACT@@

The sampled and exact figures agree to within sampling noise (largest gap in a cell with 20 or more dates: 0.9 points). On real dates the z-scores of sampled against exact behave like standard normal draws (unit test `test_sampler_z_scores_on_real_dates`).

**Date weighting ("2,000 tickets where possible").** Weighting each date by the number of distinct tickets it produced, instead of equally:

@@DEDUP@@

Over all @@LEDGER_RULES@@ rules and three splits this gives @@DEDUP_N@@ cells with a t-stat: @@DEDUP_POS@@ have a positive mean, @@DEDUP_T2@@ reach t >= 2, and the largest t is @@DEDUP_MAXT@@. Thin dates use the equal-weight sample mean as their value, which is an approximation. The full table is in `out/extras.json` (`dedup_weight`).

**Break-even multiple and spread across dates** (headline pools):

@@BREAKEVEN@@

A break-even multiple above 1.00 means the ticket would have to be paid more than the fair product-of-asks multiple. Prior work on real fills found small tickets fill at about 1.00, and larger ones worse.

**Fee mode.** Charging one combo fee instead of a fee per leg changes little: in the headline multiple no rule reaches t = +2 in any split under either fee mode (see the distribution table in section 4 and the last two columns of Appendix A).

**Leg-weighted sampling** (`RANDOM_LEGW`) gives the same picture as `RANDOM` in every pool (Appendix A).

## 8. The small pools that look positive

Headline cell. Each cell is mean (t) [dates]:

@@SMALL_POOLS@@

- **Moneyline, 3 legs, safest-first** is positive in all three splits, with t-stats between +0.1 and +0.5 and 12 holdout dates. Over all 154 dates it is +1.5% (t = +0.43). The 5-leg and 8-leg versions of the same rule lose in every split, train included. A real per-leg edge would compound upward with more legs; this one reverses. Moneyline legs themselves hit 0.4 / 0.9 / 1.3 points under their ask (train / test / holdout). I read this as noise.
- **Player YES, 3 and 5 legs, test** is the NFL player-YES cell again (9 and 6 dates). It turns negative or flat on holdout (NBA). Train cannot choose it: it has one eligible train date.
- Neither meets the lead threshold (test t >= 3.5 with a positive holdout). Neither is nominated.

## 9. Verdict against the pre-registered rule

| Condition | Required | Observed (train-chosen rule @@TRAIN_CHOSEN@@: TIGHT2, 3 legs, SAFEST) | Met |
|---|---|---|---|
| Train mean, headline cell | > 0 | +1.2% (t = +0.30, 115 dates) | yes |
| Test mean and t | > 0 and t >= 2.0 | -3.8% (t = -1.20, 51 dates) | no |
| Holdout mean | > 0 | -9.9% (t = -2.56, 23 dates) | no |
| Any other rule with test t >= 3.5 and holdout > 0 | lead only | none (largest test t is +1.54) | none |

**KILL.** Do not open a forward paper test for blind 3/5/8-leg tickets from 85-95c legs at the ask, random or safest-first, at any of the three payout multiples.

## 10. Verified, hypotheses, and what could not be verified

Verified in this brief (code and outputs in the scripts folder):

- The file hash and row count; the structure facts in section 1.
- Every number in sections 3 to 9, from `out/leg_calibration.json`, `out/ledger_long.json` and `out/extras.json`. The tables in this report are generated from those files by `build_report.py`, not typed by hand. The figures quoted in prose were copied from the same outputs.
- Selection uses no outcomes and no other date (unit tests).

Hypotheses, not tested here:

- Because hit is about equal to mid, an order filled at the mid would break even before fees. Whether resting orders fill without adverse selection cannot be seen in this file (no fills, no depth). That question belongs to the resting-limit lane (C2), not to this brief.
- The 0.94-0.95 shortfall may partly reflect the file's band edge: a leg quoted 0.95 that drifted up from a lower fair value is kept, while one above 0.95 is dropped. I did not test this.

Could not be verified:

- Whether `outcome_hit` is graded correctly, and whether each ask was takeable in size at the quote time.
- Real combo prices. The 1.00 / 0.90 / 0.80 multiples are the brief's stress levels. Prior fills work (CLA-311, CLA-080) put small tickets near 1.00; this file has no fill data to confirm it.
- Protected (`*PROT`) legs: there are none in the file, so the standing live construction (Protected player floors, vetted tail boosters) is not represented.
- I did not open any database, account, ticket, stake or order data, and made no network call.

Limits of the design:

- All dates were used in earlier research; the three-way split is a re-use, not a fresh holdout.
- Train is 6% of rows and has a different sport mix, so "chosen on train" is weak. The KILL does not depend on that choice: no rule in any pool passes on test or holdout either.
- 126 rules share legs and are strongly correlated; the count of negative t-stats is not 126 independent confirmations.
- Quotes are one snapshot per leg, mostly 60 or 30 minutes before the start. Legs on one ticket were not necessarily quoted at the same minute.

## 11. Practical reading

- Buying 85-95c legs at the ask costs about 1 to 2 points per leg before the fee. A ticket multiplies that. Fewer legs lose less; no leg count wins.
- "Take the 95c legs" is not a safety rule. In this file they lose as many points per leg as the 85c legs.
- A wide quote is a warning, not a price. Legs with quotes wider than 5c lose two to seven times as much per leg as tight ones.
- A small ticket can only be worth placing when its legs are chosen by something that beats the mid by more than the half-spread plus the fee. That is a leg-selection question. This file cannot answer it, and the two sibling briefs on the same file (CLA-366, CLA-367) found no such selector.

## 12. Files

All under `research/claude_architect/reports/CLA-368_scripts/`:

| File | Purpose |
|---|---|
| `PREREG.md` | Definitions, variant list and decision rule, written before the first ticket run |
| `cla368_lib.py` | Loader with hash check, pools, samplers, pricing, clustered statistics, closed form |
| `profile.py`, `struct_check.py` | Structure profile of the export; mirror-pair and two-sided ticker counts |
| `analyze.py` | Leg calibration, ticket simulation, ledger |
| `extras.py` | Safest-minus-random contrasts, date-weight check, break-even, ratio reconciliation |
| `check_rerun.py` | Fresh-process reproducibility check; mid-price columns |
| `test_cla368.py` | 17 unit tests (3 read the real file) |
| `view.py`, `build_report.py`, `report_body.md` | Table printer; report assembly |
| `out/ledger_long.csv`, `out/ledger_long.json` | Full ledger, one row per priced variant and split (@@LEDGER_LONG_ROWS@@ rows, including an all-splits row per variant) |
| `out/date_level.jsonl`, `out/exact_random.jsonl` | Per-date sums for every rule; closed-form values |
| `out/leg_calibration.json`, `out/extras.json`, `out/sampler_vs_exact.json` | Leg tables and sensitivity outputs |
| `out/ledger_long_prev.json`, `out/extras_print.txt` | The first run's ledger, kept by `check_rerun.py` (identical to `ledger_long.json`); printed extras |

To reproduce: `cd research/claude_architect/reports/CLA-368_scripts && python3 analyze.py && python3 extras.py && python3 -m unittest test_cla368 && python3 build_report.py` (about 40 seconds).

## Appendix A: full variant ledger

One row per rule and split. n is given two ways: dates (the clusters behind the t-stat) and tickets. Each priced cell is mean return per $1 staked with its date-clustered t-stat. "No fee" and "Fee" (per-leg fee stress) are shown at payout multiples 1.00 / 0.90 / 0.80 of fair; "Combo fee" is the one-fee check at 1.00. A t of n/a means a single date. Rows marked "no date with enough games" had nothing to test in that split.

@@LEDGER@@
