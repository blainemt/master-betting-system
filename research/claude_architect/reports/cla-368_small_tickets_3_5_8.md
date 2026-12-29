**Every date in this file has been used in earlier research, so these results can only KILL the idea or NOMINATE it for a forward paper test on new games. They cannot promote anything to live tickets.**

# CLA-368: Small 3/5/8-leg tickets from Kalshi 85-95c legs, with fill haircuts (lane 28b)

**VERDICT: KILL** (small cross-game tickets built from unselected 85-95c pregame legs bought at the ask, whether the legs are drawn at random or taken safest-first).

## Executive summary

1. **The legs lose at the ask, so the tickets lose more.** Across all 50,022 legs the hit rate is 1.60 points below the ask (t = -6.34) and 0.08 points above the mid (t = +0.36). The mid is the right probability; the ask is too high by about half the quote width (1.69c on average). After the taker fee a single leg loses 1.96c / 2.59c / 1.56c per $1 contract in train / test / holdout (t = -2.25 / -7.77 / -4.13).
2. **Random tickets, paid the full fair multiple, with the per-leg fee:** 3 legs -5.8% / -9.3% / -4.1% per $1 staked (t = -1.60 / -5.82 / -3.23); 5 legs -10.6% / -13.1% / -7.0% (t = -1.73 / -6.06 / -3.42); 8 legs -14.3% / -21.1% / -12.0% (t = -1.34 / -7.55 / -3.74). With no fee they still lose in every split (3 legs -3.8% / -7.4% / -2.2%).
3. **Payout multiples of 0.90 and 0.80 of fair make it far worse.** Among the 342 rule-by-split cells that have at least two dates, none is positive at 0.90 or at 0.80 once the fee is charged. Random 3-leg tickets on the full pool need to be paid 1.04x to 1.10x the fair multiple just to break even.
4. **Safest-first is not safer in money terms.** Highest-ask tickets on the full pool return -1.7% / -5.2% / -7.5% at 3 legs and -21.6% / -18.1% / -21.6% at 8 legs. The 0.94 and 0.95 legs miss their ask by as many points as the cheaper ones (-2.2 and -1.8 points, t = -5.1 each) while paying the least. None of 156 paired safest-minus-random contrasts reaches t = +2.
5. **The train-chosen rule fails out of sample.** The best rule on train (3-leg safest-first on quotes 2c wide or tighter) shows +1.2% (t = +0.30) on train, then -3.8% (t = -1.20) on test and -9.9% (t = -2.56) on holdout. The pre-registered nomination test fails.
6. **Nothing survives the ledger.** 126 rules, each priced 7 ways (882 priced variants), on three splits, plus 126 date-weighting checks. In the headline cell (fee, full multiple) no rule has t >= 2 in any split; 70 of 117 test cells and 72 of 126 holdout cells have t <= -2.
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
- **Variant count**. 14 pools x 3 sizes x 3 selections = 126 rules. Each is priced 7 ways (3 multiples x 2 fee modes, plus the combo-fee check) = 882 priced variants, each reported on three splits. Appendix A lists all of them (2520 priced cells with data). The date-weighting check adds 126 more headline variants. Total simulated: 26,256,000 tickets in 13,128 pool-size-selection-date cells.
- **Decision rule (pre-registered)**. Headline cell = full fair multiple with the per-leg fee. Train-chosen rule = highest train t among rules with at least 30 train dates. NOMINATE only if that rule has train mean > 0, test mean > 0 with t >= 2.0, and holdout mean > 0. Any other rule with test t >= 3.5 (Bonferroni for 126 rules) and a positive holdout is a lead, not a nomination.

Checks that ran: 17 unit tests pass (`python3 -m unittest test_cla368`); a second full run in a fresh process reproduced every ledger mean and count exactly (`check_rerun.py`); sampled `RANDOM` results match an independent closed form (section 7).

## 3. Leg-level calibration

Gap = hit rate minus ask, in points. Profit = hit - ask - fee, in cents per $1 contract. t-stats use the larger of the game-clustered and date-clustered standard error.

| Pool | Split | Legs | Games | Dates | Hit | Ask | Hit - ask (pts) | t | Hit - mid (pts) | t | Profit after fee (c) | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ALL | train | 2929 | 1484 | 149 | 0.887 | 0.901 | -1.34 | -1.55 | +0.93 | +1.17 | -1.96 | -2.25 |
| ALL | test | 30301 | 2657 | 61 | 0.884 | 0.904 | -1.99 | -5.97 | -0.07 | -0.23 | -2.59 | -7.77 |
| ALL | holdout | 16792 | 1054 | 24 | 0.893 | 0.903 | -0.96 | -2.52 | +0.21 | +0.53 | -1.56 | -4.13 |
| ALL | all | 50022 | 5195 | 234 | 0.887 | 0.903 | -1.60 | -6.34 | +0.08 | +0.36 | -2.21 | -8.72 |
| TIGHT5 | train | 2559 | 1250 | 148 | 0.901 | 0.902 | -0.17 | -0.20 | +0.49 | +0.57 | -0.78 | -0.92 |
| TIGHT5 | test | 26104 | 2457 | 61 | 0.890 | 0.903 | -1.31 | -3.93 | -0.32 | -0.96 | -1.91 | -5.76 |
| TIGHT5 | holdout | 16071 | 1026 | 24 | 0.894 | 0.903 | -0.91 | -2.34 | +0.06 | +0.15 | -1.52 | -3.90 |
| TIGHT5 | all | 44734 | 4733 | 233 | 0.892 | 0.903 | -1.10 | -4.54 | -0.14 | -0.56 | -1.71 | -7.04 |
| TIGHT2 | train | 2396 | 1190 | 146 | 0.900 | 0.902 | -0.24 | -0.27 | +0.35 | +0.41 | -0.85 | -0.98 |
| TIGHT2 | test | 19327 | 2097 | 61 | 0.892 | 0.901 | -0.85 | -2.27 | -0.16 | -0.42 | -1.47 | -3.93 |
| TIGHT2 | holdout | 12165 | 963 | 24 | 0.893 | 0.902 | -0.89 | -2.04 | -0.17 | -0.38 | -1.50 | -3.44 |
| TIGHT2 | all | 33888 | 4250 | 231 | 0.893 | 0.901 | -0.82 | -3.05 | -0.12 | -0.46 | -1.44 | -5.34 |
| GAME | train | 2527 | 1477 | 147 | 0.884 | 0.899 | -1.58 | -1.59 | +0.92 | +1.00 | -2.20 | -2.23 |
| GAME | test | 25296 | 2592 | 54 | 0.880 | 0.904 | -2.32 | -6.36 | -0.17 | -0.54 | -2.93 | -8.01 |
| GAME | holdout | 9628 | 1054 | 24 | 0.894 | 0.906 | -1.22 | -2.48 | -0.04 | -0.08 | -1.81 | -3.68 |
| GAME | all | 37451 | 5123 | 225 | 0.884 | 0.904 | -1.99 | -6.81 | -0.07 | -0.25 | -2.59 | -8.86 |
| GAME_T5 | train | 2163 | 1243 | 146 | 0.899 | 0.901 | -0.25 | -0.25 | +0.39 | +0.38 | -0.86 | -0.86 |
| GAME_T5 | test | 21107 | 2392 | 54 | 0.887 | 0.902 | -1.54 | -4.14 | -0.50 | -1.35 | -2.15 | -5.78 |
| GAME_T5 | holdout | 9146 | 1026 | 24 | 0.894 | 0.906 | -1.20 | -2.33 | -0.25 | -0.49 | -1.79 | -3.48 |
| GAME_T5 | all | 32416 | 4661 | 224 | 0.890 | 0.903 | -1.36 | -4.73 | -0.37 | -1.29 | -1.96 | -6.83 |
| ML | train | 1828 | 1023 | 142 | 0.897 | 0.902 | -0.44 | -0.40 | +0.16 | +0.15 | -1.05 | -0.96 |
| ML | test | 706 | 358 | 34 | 0.892 | 0.902 | -0.92 | -0.56 | -0.39 | -0.24 | -1.54 | -0.94 |
| ML | holdout | 104 | 99 | 16 | 0.885 | 0.898 | -1.32 | -0.41 | -0.80 | -0.25 | -1.95 | -0.61 |
| ML | all | 2638 | 1480 | 192 | 0.895 | 0.901 | -0.60 | -0.70 | -0.02 | -0.03 | -1.22 | -1.42 |
| ML_T5 | train | 1825 | 1022 | 142 | 0.897 | 0.901 | -0.44 | -0.41 | +0.14 | +0.13 | -1.06 | -0.97 |
| ML_T5 | test | 704 | 357 | 34 | 0.892 | 0.902 | -0.95 | -0.58 | -0.42 | -0.26 | -1.56 | -0.95 |
| ML_T5 | holdout | 104 | 99 | 16 | 0.885 | 0.898 | -1.32 | -0.41 | -0.80 | -0.25 | -1.95 | -0.61 |
| ML_T5 | all | 2633 | 1478 | 192 | 0.895 | 0.901 | -0.61 | -0.72 | -0.05 | -0.05 | -1.23 | -1.43 |
| PLAYER | train | 402 | 7 | 2 | 0.910 | 0.909 | +0.12 | +0.05 | +0.99 | +0.43 | -0.45 | -0.20 |
| PLAYER | test | 5005 | 65 | 27 | 0.903 | 0.906 | -0.29 | -0.39 | +0.47 | +0.62 | -0.88 | -1.18 |
| PLAYER | holdout | 7164 | 208 | 18 | 0.893 | 0.899 | -0.60 | -1.51 | +0.54 | +1.35 | -1.23 | -3.10 |
| PLAYER | all | 12571 | 280 | 47 | 0.897 | 0.902 | -0.45 | -1.20 | +0.52 | +1.38 | -1.06 | -2.82 |
| PL_YES | train | 33 | 6 | 2 | 0.879 | 0.878 | +0.12 | +0.02 | +1.26 | +0.18 | -0.63 | -0.09 |
| PL_YES | test | 538 | 63 | 27 | 0.905 | 0.881 | +2.42 | +1.65 | +3.08 | +2.10 | +1.69 | +1.15 |
| PL_YES | holdout | 2049 | 110 | 17 | 0.894 | 0.896 | -0.17 | -0.21 | +1.03 | +1.31 | -0.81 | -1.02 |
| PL_YES | all | 2620 | 179 | 46 | 0.896 | 0.892 | +0.37 | +0.53 | +1.45 | +2.11 | -0.30 | -0.43 |
| PL_NO | train | 369 | 7 | 2 | 0.913 | 0.912 | +0.12 | +0.06 | +0.97 | +0.50 | -0.43 | -0.23 |
| PL_NO | test | 4467 | 65 | 27 | 0.903 | 0.909 | -0.61 | -0.77 | +0.15 | +0.19 | -1.19 | -1.49 |
| PL_NO | holdout | 5115 | 208 | 18 | 0.892 | 0.900 | -0.77 | -1.66 | +0.34 | +0.73 | -1.39 | -3.01 |
| PL_NO | all | 9951 | 280 | 47 | 0.898 | 0.904 | -0.67 | -1.54 | +0.28 | +0.64 | -1.27 | -2.92 |
| ASK85_89 | train | 1296 | 778 | 137 | 0.843 | 0.870 | -2.71 | -1.92 | -0.36 | -0.26 | -3.50 | -2.48 |
| ASK85_89 | test | 12238 | 2611 | 61 | 0.852 | 0.871 | -1.91 | -4.39 | -0.31 | -0.74 | -2.70 | -6.19 |
| ASK85_89 | holdout | 6891 | 1041 | 24 | 0.867 | 0.871 | -0.40 | -0.81 | +0.71 | +1.41 | -1.18 | -2.43 |
| ASK85_89 | all | 20425 | 4430 | 222 | 0.856 | 0.871 | -1.45 | -4.34 | +0.03 | +0.10 | -2.24 | -6.70 |
| ASK90_95 | train | 1633 | 858 | 136 | 0.923 | 0.925 | -0.26 | -0.33 | +1.95 | +2.58 | -0.74 | -0.93 |
| ASK90_95 | test | 18063 | 2654 | 61 | 0.906 | 0.927 | -2.04 | -6.46 | +0.09 | +0.30 | -2.51 | -7.96 |
| ASK90_95 | holdout | 9901 | 1049 | 24 | 0.912 | 0.925 | -1.35 | -3.83 | -0.14 | -0.40 | -1.83 | -5.21 |
| ASK90_95 | all | 29597 | 4561 | 221 | 0.909 | 0.926 | -1.71 | -7.22 | +0.12 | +0.52 | -2.19 | -9.23 |
| NO_NCAAB | train | 925 | 369 | 17 | 0.904 | 0.906 | -0.22 | -0.17 | +1.91 | +1.62 | -0.81 | -0.61 |
| NO_NCAAB | test | 20657 | 1489 | 61 | 0.884 | 0.903 | -1.85 | -4.87 | -0.13 | -0.35 | -2.46 | -6.46 |
| NO_NCAAB | holdout | 10962 | 325 | 24 | 0.894 | 0.901 | -0.75 | -1.39 | +0.25 | +0.46 | -1.37 | -2.53 |
| NO_NCAAB | all | 32544 | 2183 | 102 | 0.888 | 0.903 | -1.44 | -4.50 | +0.05 | +0.19 | -2.05 | -6.40 |
| NO_NCAAB_T5 | train | 850 | 346 | 17 | 0.912 | 0.906 | +0.57 | +0.44 | +1.37 | +1.05 | -0.02 | -0.02 |
| NO_NCAAB_T5 | test | 18101 | 1324 | 61 | 0.891 | 0.902 | -1.14 | -2.78 | -0.33 | -0.81 | -1.75 | -4.26 |
| NO_NCAAB_T5 | holdout | 10723 | 325 | 24 | 0.894 | 0.901 | -0.72 | -1.33 | +0.20 | +0.37 | -1.33 | -2.48 |
| NO_NCAAB_T5 | all | 29674 | 1995 | 102 | 0.893 | 0.902 | -0.94 | -3.10 | -0.09 | -0.30 | -1.55 | -5.11 |

Reading it:

- Every pool except player YES (538 test legs) has a negative gap to the ask in both test and holdout. After the fee the only positive pool-by-split cell is that same player YES test cell.
- **Hit minus mid is about zero** in the large pools (ALL: +0.08 points over all splits, t = +0.36; TIGHT5: -0.14, t = -0.56). The market mid is calibrated in this band; the buyer at the ask pays the half-spread and then the fee. My notes from earlier briefs on other data (CLA-103, CLA-184, CLA-274) record the same pattern; I did not re-open those files here.
- Player YES legs in test (NFL, 538 legs) show +2.4 points (t = +1.65). That is the same NFL signal CLA-367 reported, and it is absent in holdout (NBA, -0.2 points). It is not a new lead.

By quote width:

| Ask minus bid | Split | Legs | Games | Dates | Hit | Ask | Hit - ask (pts) | t | Hit - mid (pts) | t | Profit after fee (c) | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0-2c | train | 2396 | 1190 | 146 | 0.900 | 0.902 | -0.24 | -0.27 | +0.35 | +0.41 | -0.85 | -0.98 |
| 3-5c | train | 163 | 99 | 27 | 0.914 | 0.907 | +0.74 | +0.29 | +2.50 | +0.98 | +0.15 | +0.06 |
| 6-10c | train | 109 | 103 | 31 | 0.835 | 0.888 | -5.33 | -1.54 | -1.57 | -0.45 | -6.02 | -1.73 |
| 11-30c | train | 185 | 177 | 42 | 0.843 | 0.882 | -3.89 | -1.23 | +5.94 | +1.91 | -4.61 | -1.46 |
| over 30c | train | 76 | 53 | 23 | 0.618 | 0.906 | -28.80 | -6.03 | +7.00 | +1.63 | -29.39 | -6.16 |
| 0-2c | test | 19327 | 2097 | 61 | 0.892 | 0.901 | -0.85 | -2.27 | -0.16 | -0.42 | -1.47 | -3.93 |
| 3-5c | test | 6777 | 1716 | 51 | 0.883 | 0.909 | -2.61 | -5.20 | -0.77 | -1.54 | -3.18 | -6.34 |
| 6-10c | test | 1807 | 772 | 35 | 0.867 | 0.908 | -4.10 | -4.41 | -0.45 | -0.49 | -4.68 | -5.03 |
| 11-30c | test | 2173 | 525 | 30 | 0.837 | 0.910 | -7.29 | -8.51 | +1.65 | +1.74 | -7.86 | -9.17 |
| over 30c | test | 217 | 100 | 21 | 0.802 | 0.934 | -13.18 | -2.78 | +15.71 | +2.46 | -13.61 | -2.86 |
| 0-2c | holdout | 12165 | 963 | 24 | 0.893 | 0.902 | -0.89 | -2.04 | -0.17 | -0.38 | -1.50 | -3.44 |
| 3-5c | holdout | 3906 | 780 | 23 | 0.896 | 0.905 | -0.99 | -1.61 | +0.77 | +1.25 | -1.58 | -2.58 |
| 6-10c | holdout | 538 | 170 | 19 | 0.903 | 0.907 | -0.33 | -0.24 | +3.16 | +2.37 | -0.91 | -0.68 |
| 11-30c | holdout | 163 | 71 | 16 | 0.859 | 0.905 | -4.58 | -1.30 | +3.93 | +1.11 | -5.17 | -1.47 |
| over 30c | holdout | 20 | 9 | 7 | 0.700 | 0.916 | -21.60 | -1.13 | +8.73 | +0.52 | -22.13 | -1.16 |
| 0-2c | all | 33888 | 4250 | 231 | 0.893 | 0.901 | -0.82 | -3.05 | -0.12 | -0.46 | -1.44 | -5.34 |
| 3-5c | all | 10846 | 2595 | 101 | 0.888 | 0.908 | -1.98 | -5.11 | -0.17 | -0.44 | -2.56 | -6.60 |
| 6-10c | all | 2454 | 1045 | 85 | 0.874 | 0.907 | -3.33 | -3.97 | +0.29 | +0.36 | -3.91 | -4.66 |
| 11-30c | all | 2521 | 773 | 88 | 0.839 | 0.908 | -6.87 | -8.62 | +2.12 | +2.43 | -7.45 | -9.34 |
| over 30c | all | 313 | 162 | 51 | 0.751 | 0.926 | -17.51 | -4.40 | +13.15 | +2.92 | -17.99 | -4.51 |

Wide quotes are traps: a 0.95 ask over a 0.05 bid is a stale offer, not a 95% event. Legs with a quote wider than 30c hit 62% / 80% / 70% against asks of 91% to 93%. Filtering to tight quotes removes the worst of the loss but does not make the remainder positive.

By ask, in whole cents. Cells are gap in points (t) [legs]:

| Ask | Train | Test | Holdout | All splits | Profit after fee, all (c) (t) | Quotes 5c or tighter, all |
|---|---|---|---|---|---|---|
| 0.85 | -4.42 (-1.55) [278] | -1.03 (-1.29) [2196] | -1.00 (-0.98) [1331] | -1.27 (-2.10) [3805] | -2.16 (-3.59) | -0.96 (-1.54) [3503] |
| 0.86 | -3.76 (-1.29) [259] | -1.55 (-1.99) [2328] | +0.08 (+0.07) [1279] | -1.16 (-1.82) [3866] | -2.00 (-3.14) | -0.86 (-1.26) [3505] |
| 0.87 | -3.47 (-1.33) [249] | -1.63 (-2.30) [2502] | -1.36 (-1.35) [1407] | -1.65 (-2.91) [4158] | -2.44 (-4.31) | -1.07 (-1.82) [3746] |
| 0.88 | +0.45 (+0.19) [251] | -2.96 (-3.30) [2721] | +0.61 (+0.71) [1396] | -1.62 (-2.43) [4368] | -2.36 (-3.53) | -1.20 (-1.77) [3918] |
| 0.89 | -2.13 (-0.80) [259] | -2.17 (-2.53) [2491] | -0.30 (-0.36) [1478] | -1.51 (-2.43) [4228] | -2.20 (-3.54) | -0.69 (-1.21) [3832] |
| 0.90 | -0.78 (-0.37) [269] | -2.49 (-3.74) [2538] | -1.77 (-1.96) [1555] | -2.13 (-4.23) [4362] | -2.76 (-5.48) | -1.64 (-3.17) [3959] |
| 0.91 | +2.52 (+1.34) [247] | -2.04 (-3.29) [2771] | -1.61 (-2.21) [1593] | -1.65 (-3.59) [4611] | -2.22 (-4.83) | -1.06 (-2.26) [4174] |
| 0.92 | -2.53 (-1.06) [285] | -1.66 (-2.98) [2991] | -0.10 (-0.14) [1642] | -1.19 (-2.70) [4918] | -1.71 (-3.87) | -0.66 (-1.54) [4459] |
| 0.93 | +2.22 (+1.44) [272] | -1.74 (-3.26) [3158] | -1.05 (-1.54) [1776] | -1.30 (-3.19) [5206] | -1.75 (-4.31) | -0.90 (-2.15) [4668] |
| 0.94 | -2.06 (-1.10) [273] | -2.57 (-4.47) [3289] | -1.45 (-2.29) [1650] | -2.19 (-5.08) [5212] | -2.59 (-6.00) | -1.61 (-3.89) [4522] |
| 0.95 | -0.57 (-0.42) [287] | -1.79 (-3.91) [3316] | -2.12 (-3.11) [1685] | -1.83 (-5.05) [5288] | -2.16 (-5.97) | -1.38 (-3.59) [4448] |

There is no cent in the band where the ask is cheap. The gap is negative at all 11 prices over the full window, and after the fee the t-stat is -2 or lower at every price.

By sport and leg type. Cells are gap in points (t) [legs]:

| Sport / leg type | Train | Test | Holdout | All splits | Profit after fee, all (c) (t) |
|---|---|---|---|---|---|
| NBA/game_team | none | -2.74 (-1.88) [2035] | -2.32 (-1.33) [1311] | -2.57 (-2.34) [3346] | -3.15 (-2.86) |
| NBA/game_total | none | -1.30 (-1.11) [2622] | -0.37 (-0.22) [1542] | -0.96 (-1.00) [4164] | -1.54 (-1.61) |
| NBA/player_no | none | none | -0.74 (-1.51) [4057] | -0.74 (-1.51) [4057] | -1.36 (-2.79) |
| NBA/player_yes | none | none | -0.17 (-0.22) [2048] | -0.17 (-0.22) [2048] | -0.82 (-1.03) |
| NCAAB/game_team | -1.36 (-1.22) [1910] | -2.34 (-3.13) [3594] | -1.42 (-1.73) [2156] | -1.84 (-3.73) [7660] | -2.43 (-4.93) |
| NCAAB/game_total | -12.11 (-2.71) [94] | -2.23 (-2.79) [6050] | -1.29 (-1.69) [3674] | -1.97 (-3.58) [9818] | -2.57 (-4.65) |
| NCAAF/game_team | -0.02 (-0.01) [326] | -1.95 (-2.51) [6137] | none | -1.85 (-2.50) [6463] | -2.47 (-3.33) |
| NCAAF/game_total | -1.26 (-0.35) [197] | -3.97 (-5.80) [4156] | none | -3.85 (-5.82) [4353] | -4.47 (-6.76) |
| NFL/game_team | none | none | +0.55 (+0.18) [300] | +0.55 (+0.18) [300] | -0.07 (-0.02) |
| NFL/game_total | none | none | -0.14 (-0.05) [203] | -0.14 (-0.05) [203] | -0.72 (-0.25) |
| NFL/player_no | +0.12 (+0.06) [369] | -0.61 (-0.77) [4467] | none | -0.56 (-0.74) [4836] | -1.13 (-1.51) |
| NFL/player_yes | +0.12 (+0.02) [33] | +2.42 (+1.65) [538] | none | +2.29 (+1.60) [571] | +1.56 (+1.09) |
| NHL/game_team | none | +2.21 (+0.96) [187] | +2.58 (+0.86) [133] | +2.36 (+1.30) [320] | +1.64 (+0.90) |
| NHL/game_total | none | +0.33 (+0.25) [515] | -2.66 (-1.38) [309] | -0.79 (-0.71) [824] | -1.43 (-1.28) |
| NHL/player_no | none | none | -0.90 (-0.70) [1058] | -0.90 (-0.70) [1058] | -1.53 (-1.18) |
| NHL/player_yes | none | none | +14.00 (n/a) [1] | +14.00 (n/a) [1] | +13.16 (n/a) |

## 4. Ticket results

Main pools. Each cell is mean return per $1 staked (t-stat, clustered by date). "Fee" is the per-leg fee stress; 1.00 / 0.90 / 0.80 is the payout multiple relative to 1 / (product of asks).

| Variant | Pool | Legs | Selection | Split | Dates | Win rate | Fair prob | Mean payout multiple | Fee, 1.00 | Fee, 0.90 | Fee, 0.80 | No fee, 1.00 | No fee, 0.90 | No fee, 0.80 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V001 | ALL | 3 | RANDOM | train | 122 | 0.700 | 0.725 | 1.38 | -5.8% (-1.60) | -15.2% (-4.66) | -24.6% (-8.50) | -3.8% (-1.02) | -13.4% (-4.02) | -23.0% (-7.78) |
| V001 | ALL | 3 | RANDOM | test | 52 | 0.682 | 0.736 | 1.36 | -9.3% (-5.82) | -18.3% (-12.79) | -27.4% (-21.51) | -7.4% (-4.56) | -16.7% (-11.41) | -25.9% (-19.96) |
| V001 | ALL | 3 | RANDOM | holdout | 23 | 0.721 | 0.737 | 1.36 | -4.1% (-3.23) | -13.7% (-11.92) | -23.3% (-22.79) | -2.2% (-1.66) | -12.0% (-10.15) | -21.7% (-20.77) |
| V003 | ALL | 3 | SAFEST | train | 122 | 0.803 | 0.806 | 1.25 | -1.7% (-0.43) | -11.5% (-3.22) | -21.4% (-6.71) | -0.3% (-0.06) | -10.2% (-2.81) | -20.2% (-6.24) |
| V003 | ALL | 3 | SAFEST | test | 52 | 0.820 | 0.855 | 1.17 | -5.2% (-1.82) | -14.6% (-5.73) | -24.1% (-10.62) | -4.1% (-1.44) | -13.7% (-5.31) | -23.3% (-10.14) |
| V003 | ALL | 3 | SAFEST | holdout | 23 | 0.801 | 0.857 | 1.17 | -7.5% (-3.23) | -16.8% (-8.01) | -26.0% (-13.97) | -6.5% (-2.78) | -15.9% (-7.51) | -25.2% (-13.41) |
| V004 | ALL | 5 | RANDOM | train | 93 | 0.541 | 0.584 | 1.72 | -10.6% (-1.73) | -19.5% (-3.54) | -28.5% (-5.81) | -7.4% (-1.16) | -16.6% (-2.91) | -25.9% (-5.09) |
| V004 | ALL | 5 | RANDOM | test | 47 | 0.542 | 0.602 | 1.67 | -13.1% (-6.06) | -21.8% (-11.22) | -30.5% (-17.66) | -10.1% (-4.54) | -19.1% (-9.52) | -28.1% (-15.76) |
| V004 | ALL | 5 | RANDOM | holdout | 23 | 0.578 | 0.602 | 1.67 | -7.0% (-3.42) | -16.3% (-8.82) | -25.6% (-15.57) | -3.9% (-1.81) | -13.5% (-7.01) | -23.1% (-13.52) |
| V006 | ALL | 5 | SAFEST | train | 93 | 0.594 | 0.685 | 1.47 | -14.8% (-2.09) | -23.3% (-3.66) | -31.8% (-5.63) | -12.5% (-1.72) | -21.2% (-3.25) | -30.0% (-5.16) |
| V006 | ALL | 5 | SAFEST | test | 47 | 0.715 | 0.772 | 1.30 | -9.0% (-2.57) | -18.1% (-5.76) | -27.2% (-9.75) | -7.3% (-2.07) | -16.6% (-5.20) | -25.9% (-9.12) |
| V006 | ALL | 5 | SAFEST | holdout | 23 | 0.685 | 0.774 | 1.29 | -13.0% (-3.31) | -21.7% (-6.15) | -30.4% (-9.69) | -11.5% (-2.87) | -20.3% (-5.66) | -29.2% (-9.14) |
| V007 | ALL | 8 | RANDOM | train | 62 | 0.381 | 0.423 | 2.39 | -14.3% (-1.34) | -22.9% (-2.38) | -31.4% (-3.67) | -9.3% (-0.82) | -18.3% (-1.79) | -27.4% (-3.02) |
| V007 | ALL | 8 | RANDOM | test | 39 | 0.370 | 0.444 | 2.27 | -21.1% (-7.55) | -29.0% (-11.54) | -36.9% (-16.52) | -16.7% (-5.67) | -25.0% (-9.45) | -33.4% (-14.16) |
| V007 | ALL | 8 | RANDOM | holdout | 23 | 0.411 | 0.444 | 2.28 | -12.0% (-3.74) | -20.8% (-7.21) | -29.6% (-11.55) | -7.1% (-2.10) | -16.4% (-5.38) | -25.7% (-9.47) |
| V009 | ALL | 8 | SAFEST | train | 62 | 0.424 | 0.530 | 1.92 | -21.6% (-1.86) | -29.4% (-2.82) | -37.2% (-4.02) | -18.0% (-1.48) | -26.2% (-2.39) | -34.4% (-3.54) |
| V009 | ALL | 8 | SAFEST | test | 39 | 0.559 | 0.663 | 1.51 | -18.1% (-3.35) | -26.3% (-5.41) | -34.5% (-7.99) | -15.8% (-2.84) | -24.2% (-4.85) | -32.6% (-7.35) |
| V009 | ALL | 8 | SAFEST | holdout | 23 | 0.535 | 0.663 | 1.51 | -21.6% (-3.49) | -29.5% (-5.28) | -37.3% (-7.52) | -19.4% (-3.04) | -27.5% (-4.78) | -35.5% (-6.96) |
| V010 | TIGHT5 | 3 | RANDOM | train | 116 | 0.739 | 0.734 | 1.37 | -1.5% (-0.38) | -11.3% (-3.27) | -21.2% (-6.88) | +0.6% (+0.15) | -9.5% (-2.68) | -19.5% (-6.21) |
| V010 | TIGHT5 | 3 | RANDOM | test | 52 | 0.689 | 0.733 | 1.37 | -8.0% (-4.86) | -17.2% (-11.62) | -26.4% (-20.07) | -6.1% (-3.63) | -15.5% (-10.26) | -24.9% (-18.55) |
| V010 | TIGHT5 | 3 | RANDOM | holdout | 23 | 0.723 | 0.735 | 1.37 | -3.6% (-3.05) | -13.2% (-12.56) | -22.8% (-24.46) | -1.6% (-1.31) | -11.4% (-10.59) | -21.3% (-22.19) |
| V012 | TIGHT5 | 3 | SAFEST | train | 116 | 0.825 | 0.804 | 1.25 | +1.1% (+0.28) | -9.0% (-2.46) | -19.1% (-5.89) | +2.6% (+0.64) | -7.6% (-2.06) | -17.9% (-5.43) |
| V012 | TIGHT5 | 3 | SAFEST | test | 52 | 0.829 | 0.855 | 1.17 | -4.1% (-1.42) | -13.7% (-5.26) | -23.3% (-10.06) | -3.1% (-1.05) | -12.8% (-4.85) | -22.5% (-9.59) |
| V012 | TIGHT5 | 3 | SAFEST | holdout | 23 | 0.802 | 0.857 | 1.17 | -7.5% (-2.97) | -16.7% (-7.37) | -26.0% (-12.87) | -6.5% (-2.55) | -15.9% (-6.91) | -25.2% (-12.36) |
| V013 | TIGHT5 | 5 | RANDOM | train | 82 | 0.601 | 0.595 | 1.69 | -1.8% (-0.26) | -11.7% (-1.84) | -21.5% (-3.81) | +1.6% (+0.22) | -8.5% (-1.30) | -18.7% (-3.20) |
| V013 | TIGHT5 | 5 | RANDOM | test | 47 | 0.549 | 0.597 | 1.68 | -11.3% (-4.92) | -20.1% (-9.78) | -29.0% (-15.86) | -8.2% (-3.46) | -17.4% (-8.16) | -26.5% (-14.04) |
| V013 | TIGHT5 | 5 | RANDOM | holdout | 23 | 0.587 | 0.599 | 1.68 | -5.1% (-2.60) | -14.6% (-8.31) | -24.1% (-15.44) | -1.8% (-0.88) | -11.6% (-6.37) | -21.4% (-13.24) |
| V015 | TIGHT5 | 5 | SAFEST | train | 82 | 0.681 | 0.683 | 1.48 | -2.2% (-0.30) | -12.0% (-1.81) | -21.8% (-3.70) | +0.4% (+0.05) | -9.7% (-1.42) | -19.7% (-3.26) |
| V015 | TIGHT5 | 5 | SAFEST | test | 47 | 0.729 | 0.772 | 1.30 | -7.2% (-2.01) | -16.4% (-5.14) | -25.7% (-9.04) | -5.5% (-1.52) | -15.0% (-4.59) | -24.4% (-8.42) |
| V015 | TIGHT5 | 5 | SAFEST | holdout | 23 | 0.692 | 0.774 | 1.29 | -12.2% (-2.98) | -21.0% (-5.71) | -29.7% (-9.11) | -10.6% (-2.56) | -19.6% (-5.24) | -28.5% (-8.58) |
| V016 | TIGHT5 | 8 | RANDOM | train | 50 | 0.462 | 0.436 | 2.32 | +0.5% (+0.04) | -9.6% (-0.84) | -19.6% (-1.94) | +6.2% (+0.46) | -4.5% (-0.37) | -15.1% (-1.41) |
| V016 | TIGHT5 | 8 | RANDOM | test | 39 | 0.381 | 0.438 | 2.31 | -17.5% (-5.35) | -25.7% (-8.76) | -34.0% (-13.02) | -12.8% (-3.72) | -21.5% (-6.94) | -30.3% (-10.97) |
| V016 | TIGHT5 | 8 | RANDOM | holdout | 23 | 0.419 | 0.440 | 2.29 | -9.7% (-3.10) | -18.7% (-6.66) | -27.8% (-11.10) | -4.6% (-1.40) | -14.2% (-4.75) | -23.7% (-8.95) |
| V018 | TIGHT5 | 8 | SAFEST | train | 50 | 0.492 | 0.530 | 1.92 | -9.7% (-0.74) | -18.7% (-1.60) | -27.7% (-2.67) | -5.6% (-0.41) | -15.0% (-1.23) | -24.5% (-2.25) |
| V018 | TIGHT5 | 8 | SAFEST | test | 39 | 0.570 | 0.663 | 1.51 | -16.4% (-3.00) | -24.8% (-5.03) | -33.1% (-7.56) | -14.1% (-2.49) | -22.7% (-4.47) | -31.2% (-6.93) |
| V018 | TIGHT5 | 8 | SAFEST | holdout | 23 | 0.548 | 0.663 | 1.51 | -19.7% (-3.06) | -27.8% (-4.79) | -35.8% (-6.95) | -17.5% (-2.64) | -25.7% (-4.31) | -34.0% (-6.41) |

How the whole ledger is distributed (cells with at least two dates):

| Fee mode | Payout multiple | Split | Rule cells with a t-stat | Mean > 0 | t >= 2 | t >= 3 | t <= -2 | Largest t | Smallest t |
|---|---|---|---|---|---|---|---|---|---|
| per-leg fee | 1.00 | train | 99 | 16 | 0 | 0 | 13 | +0.30 | -3.26 |
| per-leg fee | 1.00 | test | 117 | 6 | 0 | 0 | 70 | +1.54 | -7.92 |
| per-leg fee | 1.00 | holdout | 126 | 6 | 0 | 0 | 72 | +0.29 | -4.92 |
| per-leg fee | 0.90 | train | 99 | 0 | 0 | 0 | 59 | -0.66 | -4.66 |
| per-leg fee | 0.90 | test | 117 | 0 | 0 | 0 | 99 | -0.14 | -12.79 |
| per-leg fee | 0.90 | holdout | 126 | 0 | 0 | 0 | 105 | -0.17 | -14.76 |
| per-leg fee | 0.80 | train | 99 | 0 | 0 | 0 | 89 | -1.70 | -8.50 |
| per-leg fee | 0.80 | test | 117 | 0 | 0 | 0 | 107 | -1.00 | -21.56 |
| per-leg fee | 0.80 | holdout | 126 | 0 | 0 | 0 | 117 | -0.74 | -27.63 |
| no fee | 1.00 | train | 99 | 31 | 0 | 0 | 7 | +0.66 | -3.00 |
| no fee | 1.00 | test | 117 | 9 | 0 | 0 | 62 | +1.91 | -6.40 |
| no fee | 1.00 | holdout | 126 | 13 | 0 | 0 | 36 | +0.42 | -3.42 |
| no fee | 0.90 | train | 99 | 0 | 0 | 0 | 47 | -0.21 | -4.02 |
| no fee | 0.90 | test | 117 | 2 | 0 | 0 | 94 | +0.28 | -11.41 |
| no fee | 0.90 | holdout | 126 | 0 | 0 | 0 | 101 | -0.03 | -13.16 |
| no fee | 0.80 | train | 99 | 0 | 0 | 0 | 87 | -1.20 | -7.78 |
| no fee | 0.80 | test | 117 | 0 | 0 | 0 | 105 | -0.90 | -20.00 |
| no fee | 0.80 | holdout | 126 | 0 | 0 | 0 | 113 | -0.58 | -25.82 |
| one combo fee | 1.00 | train | 99 | 16 | 0 | 0 | 13 | +0.33 | -3.11 |
| one combo fee | 1.00 | test | 117 | 6 | 0 | 0 | 68 | +1.59 | -7.56 |
| one combo fee | 1.00 | holdout | 126 | 7 | 0 | 0 | 68 | +0.32 | -4.70 |

- In the headline cell no rule reaches t = +2 in any split. The largest positive t is +1.54 (test, player YES 3-leg, 9 dates).
- With the fee and a 0.90 or 0.80 multiple, not one of the 342 cells has a positive mean.
- Eighteen train cells and no test or holdout cells rest on a single date (the three player pools, 3 and 5 legs, on the one NFL train date with enough games). They have a mean and no standard error; Appendix A shows them with t = n/a. One of them (player legs, 5-leg safest-first, V069) is still positive at the 0.90 multiple with the fee (+1.3%). One date is not evidence.

Train ranking in the headline cell, rules with at least 30 train dates (78 of 126 rules), top 12 and bottom 3:

| Train rank | Variant | Pool | Legs | Selection | Train dates | Train | Test | Holdout |
|---|---|---|---|---|---|---|---|---|
| 1 | V021 | TIGHT2 | 3 | SAFEST | 115 | +1.2% (+0.30) | -3.8% (-1.20) | -9.9% (-2.56) |
| 2 | V012 | TIGHT5 | 3 | SAFEST | 116 | +1.1% (+0.28) | -4.1% (-1.42) | -7.5% (-2.97) |
| 3 | V039 | GAME_T5 | 3 | SAFEST | 115 | +1.1% (+0.28) | -5.3% (-1.63) | -8.9% (-3.33) |
| 4 | V048 | ML | 3 | SAFEST | 111 | +1.1% (+0.25) | +3.3% (+0.48) | +1.2% (+0.08) |
| 5 | V057 | ML_T5 | 3 | SAFEST | 111 | +1.0% (+0.24) | +3.4% (+0.50) | +1.4% (+0.09) |
| 6 | V062 | ML_T5 | 8 | RANDOM_LEGW | 46 | +2.4% (+0.18) | -8.7% (-0.47) | -46.1% (-1.44) |
| 7 | V053 | ML | 8 | RANDOM_LEGW | 46 | +1.9% (+0.14) | -8.0% (-0.43) | -47.0% (-1.47) |
| 8 | V026 | TIGHT2 | 8 | RANDOM_LEGW | 50 | +1.5% (+0.12) | -13.1% (-3.79) | -9.4% (-2.38) |
| 9 | V017 | TIGHT5 | 8 | RANDOM_LEGW | 50 | +1.3% (+0.11) | -16.2% (-5.33) | -9.4% (-2.87) |
| 10 | V061 | ML_T5 | 8 | RANDOM | 46 | +1.1% (+0.08) | -8.4% (-0.45) | -48.7% (-1.53) |
| 11 | V044 | GAME_T5 | 8 | RANDOM_LEGW | 50 | +0.8% (+0.06) | -18.7% (-5.81) | -11.8% (-3.09) |
| 12 | V052 | ML | 8 | RANDOM | 46 | +0.7% (+0.05) | -7.0% (-0.37) | -48.2% (-1.52) |
| 76 | V091 | ASK85_89 | 3 | RANDOM | 91 | -12.8% (-2.22) | -8.8% (-4.27) | -4.9% (-2.84) |
| 77 | V108 | ASK90_95 | 8 | SAFEST | 30 | -33.2% (-2.31) | -18.2% (-3.35) | -21.5% (-3.43) |
| 78 | V105 | ASK90_95 | 5 | SAFEST | 61 | -23.5% (-2.87) | -9.1% (-2.62) | -12.8% (-3.32) |

The train-chosen rule is V021. No rule on train has a t-stat above +0.30, so train does not pick a winner; it picks the least bad of a set of noisy zeros. Out of sample it loses.

## 5. Safest-first against random

Paired by date (same dates, same pool, same size), headline cell:

| Pool | Legs | Split | Paired dates | SAFEST minus RANDOM (return per $1) | t |
|---|---|---|---|---|---|
| ALL | 3 | train | 122 | +4.1% | +1.21 |
| ALL | 3 | test | 52 | +4.1% | +1.58 |
| ALL | 3 | holdout | 23 | -3.4% | -1.41 |
| ALL | 3 | all | 197 | +3.2% | +1.45 |
| ALL | 5 | train | 93 | -4.1% | -0.85 |
| ALL | 5 | test | 47 | +4.1% | +1.31 |
| ALL | 5 | holdout | 23 | -6.0% | -1.52 |
| ALL | 5 | all | 163 | -2.0% | -0.67 |
| ALL | 8 | train | 62 | -7.2% | -1.03 |
| ALL | 8 | test | 39 | +3.0% | +0.62 |
| ALL | 8 | holdout | 23 | -9.7% | -1.56 |
| ALL | 8 | all | 124 | -4.5% | -1.12 |
| TIGHT5 | 3 | train | 116 | +2.6% | +0.76 |
| TIGHT5 | 3 | test | 52 | +3.9% | +1.40 |
| TIGHT5 | 3 | holdout | 23 | -3.9% | -1.49 |
| TIGHT5 | 3 | all | 191 | +2.2% | +0.97 |
| TIGHT5 | 5 | train | 82 | -0.4% | -0.07 |
| TIGHT5 | 5 | test | 47 | +4.1% | +1.25 |
| TIGHT5 | 5 | holdout | 23 | -7.1% | -1.66 |
| TIGHT5 | 5 | all | 152 | -0.0% | -0.01 |
| TIGHT5 | 8 | train | 50 | -10.1% | -1.38 |
| TIGHT5 | 8 | test | 39 | +1.0% | +0.20 |
| TIGHT5 | 8 | holdout | 23 | -10.0% | -1.47 |
| TIGHT5 | 8 | all | 112 | -6.2% | -1.57 |
| TIGHT2 | 3 | train | 115 | +3.3% | +0.95 |
| TIGHT2 | 3 | test | 51 | +1.5% | +0.52 |
| TIGHT2 | 3 | holdout | 23 | -5.3% | -1.46 |
| TIGHT2 | 3 | all | 189 | +1.8% | +0.77 |
| TIGHT2 | 5 | train | 80 | +1.8% | +0.33 |
| TIGHT2 | 5 | test | 47 | -0.6% | -0.15 |
| TIGHT2 | 5 | holdout | 23 | -9.1% | -1.42 |
| TIGHT2 | 5 | all | 150 | -0.6% | -0.19 |
| TIGHT2 | 8 | train | 50 | -7.2% | -0.89 |
| TIGHT2 | 8 | test | 39 | -5.7% | -0.86 |
| TIGHT2 | 8 | holdout | 23 | -9.2% | -1.11 |
| TIGHT2 | 8 | all | 112 | -7.1% | -1.54 |
| GAME_T5 | 3 | train | 115 | +2.8% | +0.81 |
| GAME_T5 | 3 | test | 47 | +2.5% | +0.80 |
| GAME_T5 | 3 | holdout | 23 | -4.8% | -1.74 |
| GAME_T5 | 3 | all | 185 | +1.8% | +0.77 |
| GAME_T5 | 5 | train | 81 | -0.4% | -0.08 |
| GAME_T5 | 5 | test | 41 | +2.4% | +0.61 |
| GAME_T5 | 5 | holdout | 23 | -8.1% | -1.76 |
| GAME_T5 | 5 | all | 145 | -0.8% | -0.25 |
| GAME_T5 | 8 | train | 50 | -10.3% | -1.40 |
| GAME_T5 | 8 | test | 39 | +1.7% | +0.31 |
| GAME_T5 | 8 | holdout | 23 | -13.3% | -1.78 |
| GAME_T5 | 8 | all | 112 | -6.7% | -1.64 |
| ML_T5 | 3 | train | 111 | +3.3% | +0.88 |
| ML_T5 | 3 | test | 31 | +11.5% | +1.74 |
| ML_T5 | 3 | holdout | 12 | +1.7% | +0.11 |
| ML_T5 | 3 | all | 154 | +4.8% | +1.50 |
| ML_T5 | 5 | train | 76 | +0.0% | +0.01 |
| ML_T5 | 5 | test | 26 | -0.0% | -0.00 |
| ML_T5 | 5 | holdout | 10 | -16.7% | -1.06 |
| ML_T5 | 5 | all | 112 | -1.5% | -0.33 |
| ML_T5 | 8 | train | 46 | -5.7% | -0.63 |
| ML_T5 | 8 | test | 20 | -6.4% | -0.71 |
| ML_T5 | 8 | holdout | 6 | -22.3% | -2.65 |
| ML_T5 | 8 | all | 72 | -7.3% | -1.15 |
| PLAYER | 3 | train | 1 | +6.4% | n/a |
| PLAYER | 3 | test | 9 | -2.6% | -0.47 |
| PLAYER | 3 | holdout | 18 | +0.3% | +0.06 |
| PLAYER | 3 | all | 28 | -0.4% | -0.11 |
| PLAYER | 5 | train | 1 | +15.2% | n/a |
| PLAYER | 5 | test | 6 | +4.1% | +0.49 |
| PLAYER | 5 | holdout | 16 | +5.9% | +0.90 |
| PLAYER | 5 | all | 23 | +5.9% | +1.18 |
| PLAYER | 8 | holdout | 12 | -8.2% | -0.93 |
| PLAYER | 8 | all | 12 | -8.2% | -0.93 |
| NO_NCAAB_T5 | 3 | train | 13 | -6.2% | -0.58 |
| NO_NCAAB_T5 | 3 | test | 52 | +3.1% | +0.98 |
| NO_NCAAB_T5 | 3 | holdout | 23 | -0.6% | -0.15 |
| NO_NCAAB_T5 | 3 | all | 88 | +0.8% | +0.28 |
| NO_NCAAB_T5 | 5 | train | 9 | -9.2% | -0.39 |
| NO_NCAAB_T5 | 5 | test | 46 | +1.6% | +0.32 |
| NO_NCAAB_T5 | 5 | holdout | 21 | +5.0% | +0.98 |
| NO_NCAAB_T5 | 5 | all | 76 | +1.3% | +0.30 |
| NO_NCAAB_T5 | 8 | train | 7 | -35.0% | -1.63 |
| NO_NCAAB_T5 | 8 | test | 36 | -3.5% | -0.46 |
| NO_NCAAB_T5 | 8 | holdout | 19 | -2.9% | -0.35 |
| NO_NCAAB_T5 | 8 | all | 62 | -6.9% | -1.21 |

Across every pool and size there are 156 paired contrasts with a t-stat: 0 at t >= +2 and 2 at t <= -2. The sign flips between splits (better than random on test, worse on holdout).

Why highest-ask tickets do not help:

- Safest-first 3-leg tickets on the full pool are nearly all 0.95 legs and pay about 1.17x. Their fair win rate was 85.5% on test and 85.7% on holdout; they actually won 82.0% and 80.1%.
- The 0.95 legs hit 93.2% over the full window (1.8 points under the ask, t = -5.05), and 92.9% on holdout (2.1 points under, t = -3.11). The shortfall in points is at least as large as at 0.85 (1.3 points), and the price leaves the least room: a 2-point miss per leg is a large part of the 5c margin.
- The fee is smallest at 0.95 (0.33c against 0.89c at 0.85), which is why safest-first looks relatively better with the fee than without it. It still loses.

## 6. Why ticket construction cannot fix it

One leg per game makes legs on a ticket close to independent, so the expected gross return of a ticket is close to the product of each leg's hit / ask. The table compares (mean hit / ask per leg) to the power k with the realised no-fee return of the leg-weighted random tickets.

| Pool | Split | Mean hit / ask per leg | t (vs 1) | Ratio^3 - 1 | Realised 3-leg | Ratio^5 - 1 | Realised 5-leg | Ratio^8 - 1 | Realised 8-leg |
|---|---|---|---|---|---|---|---|---|---|
| ALL | train | 0.9846 | -1.57 | -4.6% | -3.4% | -7.5% | -6.5% | -11.7% | -8.0% |
| ALL | test | 0.9780 | -5.95 | -6.4% | -6.7% | -10.5% | -10.4% | -16.3% | -16.0% |
| ALL | holdout | 0.9896 | -2.47 | -3.1% | -2.1% | -5.1% | -4.3% | -8.1% | -5.6% |
| ALL | all | 0.9823 | -6.29 | -5.2% | -4.1% | -8.5% | -7.3% | -13.3% | -10.1% |
| TIGHT5 | train | 0.9975 | -0.26 | -0.7% | -0.1% | -1.2% | +1.4% | -2.0% | +7.1% |
| TIGHT5 | test | 0.9855 | -3.91 | -4.3% | -5.5% | -7.0% | -7.7% | -11.0% | -11.6% |
| TIGHT5 | holdout | 0.9900 | -2.30 | -3.0% | -2.3% | -4.9% | -3.1% | -7.7% | -4.4% |
| TIGHT5 | all | 0.9878 | -4.50 | -3.6% | -1.9% | -5.9% | -2.1% | -9.3% | -1.8% |
| TIGHT2 | train | 0.9968 | -0.33 | -1.0% | -0.4% | -1.6% | -0.5% | -2.5% | +7.2% |
| TIGHT2 | test | 0.9906 | -2.25 | -2.8% | -4.1% | -4.6% | -5.2% | -7.3% | -8.1% |
| TIGHT2 | holdout | 0.9903 | -2.00 | -2.9% | -1.7% | -4.7% | -2.8% | -7.5% | -4.3% |
| TIGHT2 | all | 0.9910 | -3.02 | -2.7% | -1.6% | -4.4% | -2.3% | -7.0% | -0.5% |
| GAME_T5 | train | 0.9966 | -0.30 | -1.0% | -0.0% | -1.7% | +1.5% | -2.7% | +6.5% |
| GAME_T5 | test | 0.9829 | -4.12 | -5.0% | -6.7% | -8.3% | -10.0% | -12.9% | -14.1% |
| GAME_T5 | holdout | 0.9869 | -2.30 | -3.9% | -3.0% | -6.4% | -5.5% | -10.0% | -7.0% |
| GAME_T5 | all | 0.9849 | -4.71 | -4.5% | -2.1% | -7.3% | -2.9% | -11.4% | -3.5% |
| ML_T5 | train | 0.9943 | -0.46 | -1.7% | -0.4% | -2.8% | +0.9% | -4.4% | +8.1% |
| ML_T5 | test | 0.9894 | -0.57 | -3.1% | -6.2% | -5.2% | -10.8% | -8.1% | -3.8% |
| ML_T5 | holdout | 0.9861 | -0.39 | -4.1% | +4.1% | -6.7% | -11.2% | -10.6% | -43.2% |
| ML_T5 | all | 0.9927 | -0.75 | -2.2% | -1.2% | -3.6% | -2.9% | -5.7% | +0.5% |
| PLAYER | train | 1.0014 | +0.06 | +0.4% | +0.3% | +0.7% | -0.4% | +1.2% | none |
| PLAYER | test | 0.9970 | -0.36 | -0.9% | -0.0% | -1.5% | -3.6% | -2.4% | none |
| PLAYER | holdout | 0.9935 | -1.46 | -1.9% | -1.2% | -3.2% | -5.9% | -5.1% | -5.3% |
| PLAYER | all | 0.9952 | -1.16 | -1.4% | -0.8% | -2.4% | -5.1% | -3.8% | -5.3% |
| NO_NCAAB_T5 | train | 1.0062 | +0.43 | +1.9% | +1.4% | +3.2% | -6.2% | +5.1% | -25.2% |
| NO_NCAAB_T5 | test | 0.9874 | -2.76 | -3.7% | -5.3% | -6.2% | -7.2% | -9.7% | -11.0% |
| NO_NCAAB_T5 | holdout | 0.9922 | -1.30 | -2.3% | -1.2% | -3.8% | -4.5% | -6.1% | -3.3% |
| NO_NCAAB_T5 | all | 0.9897 | -3.06 | -3.1% | -3.3% | -5.1% | -6.3% | -8.0% | -10.2% |

- The per-leg ratio is 0.978 to 0.991 in the three big pools (ALL, TIGHT5, TIGHT2) on test and holdout. Three legs compound that to about -3% to -6%; eight legs to about -7% to -16%. The realised ticket returns on test and holdout track those figures to within a few points.
- The two columns are weighted differently, which is why train and the all-splits rows match less well. The leg ratio weights every leg equally (test supplies most legs). Tickets weight every eligible date equally (train supplies most dates, many of them thin).
- The game-clustered and date-clustered leg standard errors are close (full pool, gap to ask: 0.30 and 0.33 points on test, 0.32 and 0.38 on holdout; `out/leg_calibration.json`). Same-day cross-game dependence is therefore small, and no hidden correlation rescues or sinks the tickets beyond the leg arithmetic.
- My notes from CLA-311 record the same size of effect on its ticket set (per-leg drag about 0.98; broad 3-leg tickets -5.5%, 12-leg -38%). I did not re-open that brief's files here.

So a ticket is a way to multiply a small per-leg loss. Size changes how fast the loss compounds, not its sign.

## 7. Sensitivities

**Sampler against a closed form.** For `RANDOM` the exact expected gross return on a date is the elementary symmetric mean of the per-game averages of hit / ask (`cla368_lib.py:273`), with no sampling at all.

| Pool | Legs | Split | Dates | Sampled, no fee | Closed form, no fee | Sampled, per-leg fee | Closed form, per-leg fee |
|---|---|---|---|---|---|---|---|
| ALL | 3 | train | 122 | -3.77% | -3.70% | -5.78% | -5.71% |
| ALL | 3 | test | 52 | -7.40% | -7.26% | -9.27% | -9.12% |
| ALL | 3 | holdout | 23 | -2.17% | -2.26% | -4.13% | -4.22% |
| ALL | 5 | train | 93 | -7.37% | -7.38% | -10.61% | -10.62% |
| ALL | 5 | test | 47 | -10.10% | -10.07% | -13.07% | -13.05% |
| ALL | 5 | holdout | 23 | -3.86% | -3.87% | -7.05% | -7.06% |
| ALL | 8 | train | 62 | -9.25% | -9.65% | -14.31% | -14.68% |
| ALL | 8 | test | 39 | -16.71% | -16.88% | -21.07% | -21.23% |
| ALL | 8 | holdout | 23 | -7.10% | -6.43% | -11.99% | -11.35% |
| TIGHT5 | 3 | train | 116 | +0.57% | +0.49% | -1.46% | -1.54% |
| TIGHT5 | 3 | test | 52 | -6.07% | -5.92% | -7.98% | -7.84% |
| TIGHT5 | 3 | holdout | 23 | -1.56% | -1.34% | -3.56% | -3.34% |
| TIGHT5 | 5 | train | 82 | +1.63% | +1.39% | -1.83% | -2.07% |
| TIGHT5 | 5 | test | 47 | -8.18% | -7.71% | -11.26% | -10.81% |
| TIGHT5 | 5 | holdout | 23 | -1.78% | -2.50% | -5.07% | -5.77% |
| TIGHT5 | 8 | train | 50 | +6.15% | +6.24% | +0.47% | +0.55% |
| TIGHT5 | 8 | test | 39 | -12.82% | -12.65% | -17.46% | -17.31% |
| TIGHT5 | 8 | holdout | 23 | -4.63% | -4.73% | -9.69% | -9.79% |

The sampled and exact figures agree to within sampling noise (largest gap in a cell with 20 or more dates: 0.9 points). On real dates the z-scores of sampled against exact behave like standard normal draws (unit test `test_sampler_z_scores_on_real_dates`).

**Date weighting ("2,000 tickets where possible").** Weighting each date by the number of distinct tickets it produced, instead of equally:

| Pool | Legs | Selection | Split | Dates | Distinct tickets (weights) | Median distinct per date | Return, per-leg fee, 1.00 | t |
|---|---|---|---|---|---|---|---|---|
| ALL | 3 | RANDOM | train | 122 | 76177 | 280 | -9.2% | -2.64 |
| ALL | 3 | RANDOM | test | 52 | 101347 | 2000 | -8.8% | -6.08 |
| ALL | 3 | RANDOM | holdout | 23 | 45940 | 2000 | -4.1% | -3.23 |
| ALL | 3 | SAFEST | train | 122 | 2777 | 4 | +1.2% | +0.34 |
| ALL | 3 | SAFEST | test | 52 | 73012 | 1796 | -5.6% | -3.22 |
| ALL | 3 | SAFEST | holdout | 23 | 35280 | 1772 | -8.9% | -4.10 |
| ALL | 5 | RANDOM | train | 93 | 112393 | 1605 | -12.8% | -2.17 |
| ALL | 5 | RANDOM | test | 47 | 93994 | 2000 | -13.1% | -6.06 |
| ALL | 5 | RANDOM | holdout | 23 | 46000 | 2000 | -7.0% | -3.42 |
| ALL | 5 | SAFEST | train | 93 | 4506 | 4 | -6.6% | -0.72 |
| ALL | 5 | SAFEST | test | 47 | 82226 | 1998 | -9.6% | -3.11 |
| ALL | 5 | SAFEST | holdout | 23 | 43263 | 1995 | -13.9% | -3.78 |
| ALL | 8 | RANDOM | train | 62 | 100733 | 1979 | -19.1% | -1.87 |
| ALL | 8 | RANDOM | test | 39 | 78000 | 2000 | -21.1% | -7.55 |
| ALL | 8 | RANDOM | holdout | 23 | 46000 | 2000 | -12.0% | -3.74 |
| ALL | 8 | SAFEST | train | 62 | 3276 | 15 | -39.5% | -3.38 |
| ALL | 8 | SAFEST | test | 39 | 73424 | 2000 | -17.6% | -3.56 |
| ALL | 8 | SAFEST | holdout | 23 | 43972 | 2000 | -23.4% | -4.16 |
| TIGHT5 | 3 | RANDOM | train | 116 | 62105 | 220 | -3.7% | -0.91 |
| TIGHT5 | 3 | RANDOM | test | 52 | 100250 | 1999 | -7.3% | -4.87 |
| TIGHT5 | 3 | RANDOM | holdout | 23 | 45817 | 2000 | -3.6% | -3.06 |
| TIGHT5 | 3 | SAFEST | train | 116 | 2525 | 4 | +2.1% | +0.70 |
| TIGHT5 | 3 | SAFEST | test | 52 | 70033 | 1722 | -4.5% | -2.53 |
| TIGHT5 | 3 | SAFEST | holdout | 23 | 33226 | 1589 | -9.2% | -3.70 |
| TIGHT5 | 5 | RANDOM | train | 82 | 91329 | 1246 | -1.9% | -0.28 |
| TIGHT5 | 5 | RANDOM | test | 47 | 93993 | 2000 | -11.3% | -4.92 |
| TIGHT5 | 5 | RANDOM | holdout | 23 | 45999 | 2000 | -5.1% | -2.60 |
| TIGHT5 | 5 | SAFEST | train | 82 | 3697 | 5 | -3.6% | -0.37 |
| TIGHT5 | 5 | SAFEST | test | 47 | 80235 | 1995 | -8.3% | -2.61 |
| TIGHT5 | 5 | SAFEST | holdout | 23 | 41355 | 1984 | -13.4% | -3.38 |
| TIGHT5 | 8 | RANDOM | train | 50 | 76931 | 1972 | -1.7% | -0.14 |
| TIGHT5 | 8 | RANDOM | test | 39 | 78000 | 2000 | -17.5% | -5.35 |
| TIGHT5 | 8 | RANDOM | holdout | 23 | 46000 | 2000 | -9.7% | -3.10 |
| TIGHT5 | 8 | SAFEST | train | 50 | 2836 | 16 | -40.8% | -3.15 |
| TIGHT5 | 8 | SAFEST | test | 39 | 71460 | 2000 | -15.8% | -3.05 |
| TIGHT5 | 8 | SAFEST | holdout | 23 | 41783 | 1998 | -22.2% | -3.64 |

Over all 126 rules and three splits this gives 342 cells with a t-stat: 26 have a positive mean, 0 reach t >= 2, and the largest t is +1.26. Thin dates use the equal-weight sample mean as their value, which is an approximation. The full table is in `out/extras.json` (`dedup_weight`).

**Break-even multiple and spread across dates** (headline pools):

| Pool | Legs | Selection | Split | Dates | Break-even multiple of fair, no fee | Break-even multiple of fair, per-leg fee | Dates with a losing ticket book | Worst date | Best date |
|---|---|---|---|---|---|---|---|---|---|
| ALL | 3 | RANDOM | train | 122 | 1.039 | 1.061 | 52% | -100% | +50% |
| ALL | 3 | RANDOM | test | 52 | 1.080 | 1.102 | 77% | -45% | +15% |
| ALL | 3 | RANDOM | holdout | 23 | 1.022 | 1.043 | 78% | -16% | +13% |
| ALL | 3 | SAFEST | train | 122 | 1.003 | 1.017 | 28% | -100% | +49% |
| ALL | 3 | SAFEST | test | 52 | 1.043 | 1.054 | 56% | -100% | +21% |
| ALL | 3 | SAFEST | holdout | 23 | 1.070 | 1.081 | 74% | -30% | +15% |
| ALL | 5 | RANDOM | train | 93 | 1.080 | 1.119 | 58% | -100% | +81% |
| ALL | 5 | RANDOM | test | 47 | 1.112 | 1.150 | 81% | -61% | +24% |
| ALL | 5 | RANDOM | holdout | 23 | 1.040 | 1.076 | 83% | -27% | +19% |
| ALL | 5 | SAFEST | train | 93 | 1.143 | 1.173 | 45% | -100% | +77% |
| ALL | 5 | SAFEST | test | 47 | 1.079 | 1.098 | 60% | -85% | +31% |
| ALL | 5 | SAFEST | holdout | 23 | 1.130 | 1.149 | 74% | -44% | +27% |
| ALL | 8 | RANDOM | train | 62 | 1.102 | 1.167 | 66% | -100% | +158% |
| ALL | 8 | RANDOM | test | 39 | 1.201 | 1.267 | 90% | -53% | +17% |
| ALL | 8 | RANDOM | holdout | 23 | 1.076 | 1.136 | 83% | -36% | +33% |
| ALL | 8 | SAFEST | train | 62 | 1.219 | 1.275 | 61% | -100% | +156% |
| ALL | 8 | SAFEST | test | 39 | 1.187 | 1.221 | 69% | -100% | +47% |
| ALL | 8 | SAFEST | holdout | 23 | 1.241 | 1.276 | 74% | -61% | +47% |
| TIGHT5 | 3 | RANDOM | train | 116 | 0.994 | 1.015 | 42% | -100% | +50% |
| TIGHT5 | 3 | RANDOM | test | 52 | 1.065 | 1.087 | 71% | -43% | +15% |
| TIGHT5 | 3 | RANDOM | holdout | 23 | 1.016 | 1.037 | 74% | -13% | +10% |
| TIGHT5 | 3 | SAFEST | train | 116 | 0.974 | 0.989 | 22% | -100% | +49% |
| TIGHT5 | 3 | SAFEST | test | 52 | 1.032 | 1.043 | 50% | -100% | +23% |
| TIGHT5 | 3 | SAFEST | holdout | 23 | 1.070 | 1.081 | 70% | -31% | +15% |
| TIGHT5 | 5 | RANDOM | train | 82 | 0.984 | 1.019 | 49% | -100% | +90% |
| TIGHT5 | 5 | RANDOM | test | 47 | 1.089 | 1.127 | 64% | -58% | +23% |
| TIGHT5 | 5 | RANDOM | holdout | 23 | 1.018 | 1.053 | 83% | -25% | +21% |
| TIGHT5 | 5 | SAFEST | train | 82 | 0.996 | 1.023 | 34% | -100% | +88% |
| TIGHT5 | 5 | SAFEST | test | 47 | 1.058 | 1.077 | 57% | -85% | +31% |
| TIGHT5 | 5 | SAFEST | holdout | 23 | 1.119 | 1.139 | 70% | -46% | +27% |
| TIGHT5 | 8 | RANDOM | train | 50 | 0.942 | 0.995 | 56% | -100% | +158% |
| TIGHT5 | 8 | RANDOM | test | 39 | 1.147 | 1.212 | 72% | -51% | +20% |
| TIGHT5 | 8 | RANDOM | holdout | 23 | 1.049 | 1.107 | 83% | -34% | +34% |
| TIGHT5 | 8 | SAFEST | train | 50 | 1.059 | 1.107 | 54% | -100% | +156% |
| TIGHT5 | 8 | SAFEST | test | 39 | 1.164 | 1.197 | 64% | -100% | +47% |
| TIGHT5 | 8 | SAFEST | holdout | 23 | 1.211 | 1.246 | 70% | -65% | +47% |

A break-even multiple above 1.00 means the ticket would have to be paid more than the fair product-of-asks multiple. Prior work on real fills found small tickets fill at about 1.00, and larger ones worse.

**Fee mode.** Charging one combo fee instead of a fee per leg changes little: in the headline multiple no rule reaches t = +2 in any split under either fee mode (see the distribution table in section 4 and the last two columns of Appendix A).

**Leg-weighted sampling** (`RANDOM_LEGW`) gives the same picture as `RANDOM` in every pool (Appendix A).

## 8. The small pools that look positive

Headline cell. Each cell is mean (t) [dates]:

| Variant | Pool | Legs | Selection | Train | Test | Holdout | All splits |
|---|---|---|---|---|---|---|---|
| V046 | ML | 3 | RANDOM | -2.0% (-0.51) [111] | -7.8% (-1.22) [31] | -0.8% (-0.07) [12] | -3.1% (-0.94) [154] |
| V048 | ML | 3 | SAFEST | +1.1% (+0.25) [111] | +3.3% (+0.48) [31] | +1.2% (+0.08) [12] | +1.5% (+0.43) [154] |
| V049 | ML | 5 | RANDOM | -3.3% (-0.44) [76] | -13.4% (-1.22) [26] | -16.6% (-0.76) [10] | -6.8% (-1.15) [112] |
| V051 | ML | 5 | SAFEST | -3.4% (-0.43) [76] | -13.1% (-1.06) [26] | -32.5% (-1.31) [10] | -8.2% (-1.29) [112] |
| V052 | ML | 8 | RANDOM | +0.7% (+0.05) [46] | -7.0% (-0.37) [20] | -48.2% (-1.52) [6] | -5.5% (-0.53) [72] |
| V054 | ML | 8 | SAFEST | -4.4% (-0.32) [46] | -14.7% (-0.73) [20] | -71.0% (-2.45) [6] | -12.8% (-1.19) [72] |
| V055 | ML_T5 | 3 | RANDOM | -2.2% (-0.55) [111] | -8.1% (-1.25) [31] | -0.4% (-0.03) [12] | -3.3% (-0.99) [154] |
| V057 | ML_T5 | 3 | SAFEST | +1.0% (+0.24) [111] | +3.4% (+0.50) [31] | +1.4% (+0.09) [12] | +1.5% (+0.44) [154] |
| V058 | ML_T5 | 5 | RANDOM | -3.4% (-0.46) [76] | -12.8% (-1.17) [26] | -15.9% (-0.72) [10] | -6.7% (-1.14) [112] |
| V060 | ML_T5 | 5 | SAFEST | -3.4% (-0.44) [76] | -12.9% (-1.04) [26] | -32.6% (-1.32) [10] | -8.2% (-1.28) [112] |
| V061 | ML_T5 | 8 | RANDOM | +1.1% (+0.08) [46] | -8.4% (-0.45) [20] | -48.7% (-1.53) [6] | -5.7% (-0.55) [72] |
| V063 | ML_T5 | 8 | SAFEST | -4.6% (-0.33) [46] | -14.8% (-0.74) [20] | -71.0% (-2.45) [6] | -13.0% (-1.20) [72] |
| V073 | PL_YES | 3 | RANDOM | -19.7% (n/a) [1] | +9.9% (+1.35) [9] | -1.5% (-0.31) [13] | +2.2% (+0.53) [23] |
| V075 | PL_YES | 3 | SAFEST | -100.0% (n/a) [1] | -4.3% (-0.24) [9] | -1.6% (-0.26) [13] | -6.9% (-0.79) [23] |
| V076 | PL_YES | 5 | RANDOM | -32.1% (n/a) [1] | +6.5% (+0.44) [6] | -1.6% (-0.24) [9] | -0.5% (-0.07) [16] |
| V078 | PL_YES | 5 | SAFEST | -100.0% (n/a) [1] | -5.1% (-0.17) [6] | -7.7% (-0.62) [9] | -12.5% (-0.90) [16] |
| V079 | PL_YES | 8 | RANDOM | none | none | -1.7% (-0.12) [7] | -1.7% (-0.12) [7] |
| V081 | PL_YES | 8 | SAFEST | none | none | +7.1% (+0.29) [7] | +7.1% (+0.29) [7] |

- **Moneyline, 3 legs, safest-first** is positive in all three splits, with t-stats between +0.1 and +0.5 and 12 holdout dates. Over all 154 dates it is +1.5% (t = +0.43). The 5-leg and 8-leg versions of the same rule lose in every split, train included. A real per-leg edge would compound upward with more legs; this one reverses. Moneyline legs themselves hit 0.4 / 0.9 / 1.3 points under their ask (train / test / holdout). I read this as noise.
- **Player YES, 3 and 5 legs, test** is the NFL player-YES cell again (9 and 6 dates). It turns negative or flat on holdout (NBA). Train cannot choose it: it has one eligible train date.
- Neither meets the lead threshold (test t >= 3.5 with a positive holdout). Neither is nominated.

## 9. Verdict against the pre-registered rule

| Condition | Required | Observed (train-chosen rule V021: TIGHT2, 3 legs, SAFEST) | Met |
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
| `out/ledger_long.csv`, `out/ledger_long.json` | Full ledger, one row per priced variant and split (3402 rows, including an all-splits row per variant) |
| `out/date_level.jsonl`, `out/exact_random.jsonl` | Per-date sums for every rule; closed-form values |
| `out/leg_calibration.json`, `out/extras.json`, `out/sampler_vs_exact.json` | Leg tables and sensitivity outputs |
| `out/ledger_long_prev.json`, `out/extras_print.txt` | The first run's ledger, kept by `check_rerun.py` (identical to `ledger_long.json`); printed extras |

To reproduce: `cd research/claude_architect/reports/CLA-368_scripts && python3 analyze.py && python3 extras.py && python3 -m unittest test_cla368 && python3 build_report.py` (about 40 seconds).

## Appendix A: full variant ledger

One row per rule and split. n is given two ways: dates (the clusters behind the t-stat) and tickets. Each priced cell is mean return per $1 staked with its date-clustered t-stat. "No fee" and "Fee" (per-leg fee stress) are shown at payout multiples 1.00 / 0.90 / 0.80 of fair; "Combo fee" is the one-fee check at 1.00. A t of n/a means a single date. Rows marked "no date with enough games" had nothing to test in that split.

| Variant | Pool | Legs | Selection | Split | Dates (n clusters) | Tickets (n) | Win rate | Fair prob | No fee 1.00 | t | No fee 0.90 | t | No fee 0.80 | t | Fee 1.00 | t | Fee 0.90 | t | Fee 0.80 | t | Combo fee 1.00 | t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| V001 | ALL | 3 | RANDOM | train | 122 | 244000 | 0.700 | 0.725 | -3.8% | -1.02 | -13.4% | -4.02 | -23.0% | -7.78 | -5.8% | -1.60 | -15.2% | -4.66 | -24.6% | -8.50 | -5.6% | -1.54 |
| V001 | ALL | 3 | RANDOM | test | 52 | 104000 | 0.682 | 0.736 | -7.4% | -4.56 | -16.7% | -11.41 | -25.9% | -19.96 | -9.3% | -5.82 | -18.3% | -12.79 | -27.4% | -21.51 | -9.1% | -5.69 |
| V001 | ALL | 3 | RANDOM | holdout | 23 | 46000 | 0.721 | 0.737 | -2.2% | -1.66 | -12.0% | -10.15 | -21.7% | -20.77 | -4.1% | -3.23 | -13.7% | -11.92 | -23.3% | -22.79 | -3.9% | -3.07 |
| V002 | ALL | 3 | RANDOM_LEGW | train | 122 | 244000 | 0.705 | 0.728 | -3.4% | -0.92 | -13.1% | -3.93 | -22.7% | -7.69 | -5.4% | -1.49 | -14.9% | -4.57 | -24.3% | -8.41 | -5.2% | -1.44 |
| V002 | ALL | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.688 | 0.737 | -6.7% | -4.24 | -16.0% | -11.24 | -25.4% | -20.00 | -8.6% | -5.51 | -17.7% | -12.64 | -26.9% | -21.56 | -8.4% | -5.38 |
| V002 | ALL | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.721 | 0.736 | -2.1% | -1.78 | -11.9% | -11.32 | -21.7% | -23.25 | -4.0% | -3.55 | -13.6% | -13.28 | -23.2% | -25.46 | -3.9% | -3.37 |
| V003 | ALL | 3 | SAFEST | train | 122 | 244000 | 0.803 | 0.806 | -0.3% | -0.06 | -10.2% | -2.81 | -20.2% | -6.24 | -1.7% | -0.43 | -11.5% | -3.22 | -21.4% | -6.71 | -1.6% | -0.40 |
| V003 | ALL | 3 | SAFEST | test | 52 | 104000 | 0.820 | 0.855 | -4.1% | -1.44 | -13.7% | -5.31 | -23.3% | -10.14 | -5.2% | -1.82 | -14.6% | -5.73 | -24.1% | -10.62 | -5.1% | -1.80 |
| V003 | ALL | 3 | SAFEST | holdout | 23 | 46000 | 0.801 | 0.857 | -6.5% | -2.78 | -15.9% | -7.51 | -25.2% | -13.41 | -7.5% | -3.23 | -16.8% | -8.01 | -26.0% | -13.97 | -7.5% | -3.21 |
| V004 | ALL | 5 | RANDOM | train | 93 | 186000 | 0.541 | 0.584 | -7.4% | -1.16 | -16.6% | -2.91 | -25.9% | -5.09 | -10.6% | -1.73 | -19.5% | -3.54 | -28.5% | -5.81 | -10.0% | -1.62 |
| V004 | ALL | 5 | RANDOM | test | 47 | 94000 | 0.542 | 0.602 | -10.1% | -4.54 | -19.1% | -9.52 | -28.1% | -15.76 | -13.1% | -6.06 | -21.8% | -11.22 | -30.5% | -17.66 | -12.5% | -5.78 |
| V004 | ALL | 5 | RANDOM | holdout | 23 | 46000 | 0.578 | 0.602 | -3.9% | -1.81 | -13.5% | -7.01 | -23.1% | -13.52 | -7.0% | -3.42 | -16.3% | -8.82 | -25.6% | -15.57 | -6.5% | -3.12 |
| V005 | ALL | 5 | RANDOM_LEGW | train | 93 | 186000 | 0.549 | 0.588 | -6.5% | -1.03 | -15.8% | -2.80 | -25.2% | -5.00 | -9.7% | -1.60 | -18.7% | -3.43 | -27.8% | -5.72 | -9.1% | -1.49 |
| V005 | ALL | 5 | RANDOM_LEGW | test | 47 | 94000 | 0.541 | 0.604 | -10.4% | -4.53 | -19.4% | -9.36 | -28.3% | -15.41 | -13.3% | -6.00 | -22.0% | -11.00 | -30.7% | -17.24 | -12.8% | -5.73 |
| V005 | ALL | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.575 | 0.601 | -4.3% | -2.18 | -13.9% | -7.83 | -23.4% | -14.89 | -7.5% | -3.93 | -16.7% | -9.77 | -26.0% | -17.08 | -6.9% | -3.60 |
| V006 | ALL | 5 | SAFEST | train | 93 | 186000 | 0.594 | 0.685 | -12.5% | -1.72 | -21.2% | -3.25 | -30.0% | -5.16 | -14.8% | -2.09 | -23.3% | -3.66 | -31.8% | -5.63 | -14.4% | -2.03 |
| V006 | ALL | 5 | SAFEST | test | 47 | 94000 | 0.715 | 0.772 | -7.3% | -2.07 | -16.6% | -5.20 | -25.9% | -9.12 | -9.0% | -2.57 | -18.1% | -5.76 | -27.2% | -9.75 | -8.8% | -2.52 |
| V006 | ALL | 5 | SAFEST | holdout | 23 | 46000 | 0.685 | 0.774 | -11.5% | -2.87 | -20.3% | -5.66 | -29.2% | -9.14 | -13.0% | -3.31 | -21.7% | -6.15 | -30.4% | -9.69 | -12.8% | -3.27 |
| V007 | ALL | 8 | RANDOM | train | 62 | 124000 | 0.381 | 0.423 | -9.3% | -0.82 | -18.3% | -1.79 | -27.4% | -3.02 | -14.3% | -1.34 | -22.9% | -2.38 | -31.4% | -3.67 | -12.8% | -1.17 |
| V007 | ALL | 8 | RANDOM | test | 39 | 78000 | 0.370 | 0.444 | -16.7% | -5.67 | -25.0% | -9.45 | -33.4% | -14.16 | -21.1% | -7.55 | -29.0% | -11.54 | -36.9% | -16.52 | -19.8% | -7.00 |
| V007 | ALL | 8 | RANDOM | holdout | 23 | 46000 | 0.411 | 0.444 | -7.1% | -2.10 | -16.4% | -5.38 | -25.7% | -9.47 | -12.0% | -3.74 | -20.8% | -7.21 | -29.6% | -11.55 | -10.6% | -3.25 |
| V008 | ALL | 8 | RANDOM_LEGW | train | 62 | 124000 | 0.388 | 0.426 | -8.0% | -0.71 | -17.2% | -1.69 | -26.4% | -2.92 | -13.1% | -1.23 | -21.8% | -2.27 | -30.5% | -3.58 | -11.6% | -1.07 |
| V008 | ALL | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.376 | 0.447 | -16.0% | -5.11 | -24.4% | -8.66 | -32.8% | -13.10 | -20.4% | -6.86 | -28.3% | -10.60 | -36.3% | -15.28 | -19.1% | -6.34 |
| V008 | ALL | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.418 | 0.443 | -5.6% | -1.69 | -15.0% | -5.06 | -24.5% | -9.27 | -10.6% | -3.38 | -19.5% | -6.94 | -28.4% | -11.39 | -9.1% | -2.88 |
| V009 | ALL | 8 | SAFEST | train | 62 | 124000 | 0.424 | 0.530 | -18.0% | -1.48 | -26.2% | -2.39 | -34.4% | -3.54 | -21.6% | -1.86 | -29.4% | -2.82 | -37.2% | -4.02 | -20.6% | -1.76 |
| V009 | ALL | 8 | SAFEST | test | 39 | 78000 | 0.559 | 0.663 | -15.8% | -2.84 | -24.2% | -4.85 | -32.6% | -7.35 | -18.1% | -3.35 | -26.3% | -5.41 | -34.5% | -7.99 | -17.7% | -3.27 |
| V009 | ALL | 8 | SAFEST | holdout | 23 | 46000 | 0.535 | 0.663 | -19.4% | -3.04 | -27.5% | -4.78 | -35.5% | -6.96 | -21.6% | -3.49 | -29.5% | -5.28 | -37.3% | -7.52 | -21.3% | -3.41 |
| V010 | TIGHT5 | 3 | RANDOM | train | 116 | 232000 | 0.739 | 0.734 | +0.6% | +0.15 | -9.5% | -2.68 | -19.5% | -6.21 | -1.5% | -0.38 | -11.3% | -3.27 | -21.2% | -6.88 | -1.3% | -0.33 |
| V010 | TIGHT5 | 3 | RANDOM | test | 52 | 104000 | 0.689 | 0.733 | -6.1% | -3.63 | -15.5% | -10.26 | -24.9% | -18.55 | -8.0% | -4.86 | -17.2% | -11.62 | -26.4% | -20.07 | -7.8% | -4.73 |
| V010 | TIGHT5 | 3 | RANDOM | holdout | 23 | 46000 | 0.723 | 0.735 | -1.6% | -1.31 | -11.4% | -10.59 | -21.3% | -22.19 | -3.6% | -3.05 | -13.2% | -12.56 | -22.8% | -24.46 | -3.4% | -2.87 |
| V011 | TIGHT5 | 3 | RANDOM_LEGW | train | 116 | 232000 | 0.735 | 0.734 | -0.1% | -0.03 | -10.1% | -2.81 | -20.1% | -6.27 | -2.2% | -0.55 | -11.9% | -3.38 | -21.7% | -6.92 | -2.0% | -0.50 |
| V011 | TIGHT5 | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.695 | 0.735 | -5.5% | -3.34 | -15.0% | -10.03 | -24.4% | -18.40 | -7.5% | -4.57 | -16.7% | -11.39 | -26.0% | -19.91 | -7.3% | -4.45 |
| V011 | TIGHT5 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.719 | 0.736 | -2.3% | -1.83 | -12.1% | -10.51 | -21.9% | -21.36 | -4.3% | -3.43 | -13.9% | -12.28 | -23.4% | -23.34 | -4.1% | -3.27 |
| V012 | TIGHT5 | 3 | SAFEST | train | 116 | 232000 | 0.825 | 0.804 | +2.6% | +0.64 | -7.6% | -2.06 | -17.9% | -5.43 | +1.1% | +0.28 | -9.0% | -2.46 | -19.1% | -5.89 | +1.3% | +0.31 |
| V012 | TIGHT5 | 3 | SAFEST | test | 52 | 104000 | 0.829 | 0.855 | -3.1% | -1.05 | -12.8% | -4.85 | -22.5% | -9.59 | -4.1% | -1.42 | -13.7% | -5.26 | -23.3% | -10.06 | -4.0% | -1.40 |
| V012 | TIGHT5 | 3 | SAFEST | holdout | 23 | 46000 | 0.802 | 0.857 | -6.5% | -2.55 | -15.9% | -6.91 | -25.2% | -12.36 | -7.5% | -2.97 | -16.7% | -7.37 | -26.0% | -12.87 | -7.4% | -2.94 |
| V013 | TIGHT5 | 5 | RANDOM | train | 82 | 164000 | 0.601 | 0.595 | +1.6% | +0.22 | -8.5% | -1.30 | -18.7% | -3.20 | -1.8% | -0.26 | -11.7% | -1.84 | -21.5% | -3.81 | -1.2% | -0.17 |
| V013 | TIGHT5 | 5 | RANDOM | test | 47 | 94000 | 0.549 | 0.597 | -8.2% | -3.46 | -17.4% | -8.16 | -26.5% | -14.04 | -11.3% | -4.92 | -20.1% | -9.78 | -29.0% | -15.86 | -10.7% | -4.65 |
| V013 | TIGHT5 | 5 | RANDOM | holdout | 23 | 46000 | 0.587 | 0.599 | -1.8% | -0.88 | -11.6% | -6.37 | -21.4% | -13.24 | -5.1% | -2.60 | -14.6% | -8.31 | -24.1% | -15.44 | -4.5% | -2.27 |
| V014 | TIGHT5 | 5 | RANDOM_LEGW | train | 82 | 164000 | 0.601 | 0.595 | +1.4% | +0.19 | -8.8% | -1.33 | -18.9% | -3.23 | -2.1% | -0.29 | -11.9% | -1.87 | -21.7% | -3.83 | -1.4% | -0.20 |
| V014 | TIGHT5 | 5 | RANDOM_LEGW | test | 47 | 94000 | 0.554 | 0.600 | -7.7% | -3.32 | -17.0% | -8.08 | -26.2% | -14.03 | -10.8% | -4.79 | -19.7% | -9.71 | -28.6% | -15.86 | -10.3% | -4.51 |
| V014 | TIGHT5 | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.581 | 0.601 | -3.1% | -1.50 | -12.8% | -6.82 | -22.5% | -13.47 | -6.4% | -3.15 | -15.7% | -8.65 | -25.1% | -15.53 | -5.8% | -2.84 |
| V015 | TIGHT5 | 5 | SAFEST | train | 82 | 164000 | 0.681 | 0.683 | +0.4% | +0.05 | -9.7% | -1.42 | -19.7% | -3.26 | -2.2% | -0.30 | -12.0% | -1.81 | -21.8% | -3.70 | -1.8% | -0.25 |
| V015 | TIGHT5 | 5 | SAFEST | test | 47 | 94000 | 0.729 | 0.772 | -5.5% | -1.52 | -15.0% | -4.59 | -24.4% | -8.42 | -7.2% | -2.01 | -16.4% | -5.14 | -25.7% | -9.04 | -7.0% | -1.96 |
| V015 | TIGHT5 | 5 | SAFEST | holdout | 23 | 46000 | 0.692 | 0.774 | -10.6% | -2.56 | -19.6% | -5.24 | -28.5% | -8.58 | -12.2% | -2.98 | -21.0% | -5.71 | -29.7% | -9.11 | -12.0% | -2.94 |
| V016 | TIGHT5 | 8 | RANDOM | train | 50 | 100000 | 0.462 | 0.436 | +6.2% | +0.46 | -4.5% | -0.37 | -15.1% | -1.41 | +0.5% | +0.04 | -9.6% | -0.84 | -19.6% | -1.94 | +2.1% | +0.16 |
| V016 | TIGHT5 | 8 | RANDOM | test | 39 | 78000 | 0.381 | 0.438 | -12.8% | -3.72 | -21.5% | -6.94 | -30.3% | -10.97 | -17.5% | -5.35 | -25.7% | -8.76 | -34.0% | -13.02 | -16.1% | -4.86 |
| V016 | TIGHT5 | 8 | RANDOM | holdout | 23 | 46000 | 0.419 | 0.440 | -4.6% | -1.40 | -14.2% | -4.75 | -23.7% | -8.95 | -9.7% | -3.10 | -18.7% | -6.66 | -27.8% | -11.10 | -8.2% | -2.59 |
| V017 | TIGHT5 | 8 | RANDOM_LEGW | train | 50 | 100000 | 0.467 | 0.437 | +7.1% | +0.53 | -3.6% | -0.30 | -14.3% | -1.34 | +1.3% | +0.11 | -8.8% | -0.77 | -18.9% | -1.86 | +3.0% | +0.23 |
| V017 | TIGHT5 | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.391 | 0.442 | -11.6% | -3.60 | -20.4% | -7.06 | -29.2% | -11.38 | -16.2% | -5.33 | -24.6% | -8.99 | -33.0% | -13.55 | -14.9% | -4.82 |
| V017 | TIGHT5 | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.422 | 0.442 | -4.4% | -1.26 | -14.0% | -4.46 | -23.5% | -8.45 | -9.4% | -2.87 | -18.5% | -6.24 | -27.5% | -10.46 | -8.0% | -2.39 |
| V018 | TIGHT5 | 8 | SAFEST | train | 50 | 100000 | 0.492 | 0.530 | -5.6% | -0.41 | -15.0% | -1.23 | -24.5% | -2.25 | -9.7% | -0.74 | -18.7% | -1.60 | -27.7% | -2.67 | -8.6% | -0.66 |
| V018 | TIGHT5 | 8 | SAFEST | test | 39 | 78000 | 0.570 | 0.663 | -14.1% | -2.49 | -22.7% | -4.47 | -31.2% | -6.93 | -16.4% | -3.00 | -24.8% | -5.03 | -33.1% | -7.56 | -16.0% | -2.91 |
| V018 | TIGHT5 | 8 | SAFEST | holdout | 23 | 46000 | 0.548 | 0.663 | -17.5% | -2.64 | -25.7% | -4.31 | -34.0% | -6.41 | -19.7% | -3.06 | -27.8% | -4.79 | -35.8% | -6.95 | -19.4% | -2.99 |
| V019 | TIGHT2 | 3 | RANDOM | train | 115 | 230000 | 0.735 | 0.734 | -0.0% | -0.01 | -10.0% | -2.81 | -20.0% | -6.30 | -2.1% | -0.53 | -11.9% | -3.38 | -21.6% | -6.95 | -1.9% | -0.48 |
| V019 | TIGHT2 | 3 | RANDOM | test | 51 | 102000 | 0.702 | 0.725 | -3.3% | -1.70 | -13.0% | -7.45 | -22.6% | -14.62 | -5.3% | -2.81 | -14.8% | -8.67 | -24.3% | -16.00 | -5.1% | -2.69 |
| V019 | TIGHT2 | 3 | RANDOM | holdout | 23 | 46000 | 0.712 | 0.733 | -2.7% | -1.57 | -12.4% | -8.17 | -22.1% | -16.41 | -4.6% | -2.81 | -14.2% | -9.54 | -23.7% | -17.95 | -4.4% | -2.69 |
| V020 | TIGHT2 | 3 | RANDOM_LEGW | train | 115 | 230000 | 0.733 | 0.734 | -0.4% | -0.10 | -10.4% | -2.84 | -20.3% | -6.26 | -2.4% | -0.61 | -12.2% | -3.40 | -21.9% | -6.90 | -2.2% | -0.56 |
| V020 | TIGHT2 | 3 | RANDOM_LEGW | test | 51 | 102000 | 0.701 | 0.730 | -4.1% | -2.37 | -13.7% | -8.83 | -23.3% | -16.91 | -6.0% | -3.59 | -15.4% | -10.17 | -24.8% | -18.41 | -5.8% | -3.46 |
| V020 | TIGHT2 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.720 | 0.733 | -1.7% | -1.26 | -11.6% | -9.39 | -21.4% | -19.55 | -3.7% | -2.78 | -13.4% | -11.06 | -23.0% | -21.40 | -3.5% | -2.63 |
| V021 | TIGHT2 | 3 | SAFEST | train | 115 | 230000 | 0.825 | 0.803 | +2.7% | +0.66 | -7.5% | -2.01 | -17.8% | -5.35 | +1.2% | +0.30 | -8.9% | -2.41 | -19.0% | -5.81 | +1.4% | +0.33 |
| V021 | TIGHT2 | 3 | SAFEST | test | 51 | 102000 | 0.832 | 0.856 | -2.8% | -0.87 | -12.5% | -4.35 | -22.2% | -8.69 | -3.8% | -1.20 | -13.4% | -4.72 | -23.0% | -9.11 | -3.7% | -1.19 |
| V021 | TIGHT2 | 3 | SAFEST | holdout | 23 | 46000 | 0.780 | 0.857 | -9.0% | -2.29 | -18.1% | -5.13 | -27.2% | -8.68 | -9.9% | -2.56 | -18.9% | -5.43 | -27.9% | -9.01 | -9.9% | -2.55 |
| V022 | TIGHT2 | 5 | RANDOM | train | 80 | 160000 | 0.587 | 0.596 | -1.1% | -0.15 | -11.0% | -1.65 | -20.9% | -3.52 | -4.5% | -0.62 | -14.0% | -2.18 | -23.6% | -4.12 | -3.8% | -0.53 |
| V022 | TIGHT2 | 5 | RANDOM | test | 47 | 94000 | 0.568 | 0.587 | -3.2% | -1.11 | -12.9% | -4.95 | -22.6% | -9.75 | -6.6% | -2.35 | -15.9% | -6.32 | -25.2% | -11.29 | -5.9% | -2.11 |
| V022 | TIGHT2 | 5 | RANDOM | holdout | 23 | 46000 | 0.565 | 0.596 | -4.9% | -1.70 | -14.4% | -5.55 | -23.9% | -10.38 | -8.1% | -2.91 | -17.3% | -6.89 | -26.5% | -11.88 | -7.5% | -2.68 |
| V023 | TIGHT2 | 5 | RANDOM_LEGW | train | 80 | 160000 | 0.592 | 0.597 | -0.5% | -0.06 | -10.4% | -1.56 | -20.4% | -3.43 | -3.8% | -0.53 | -13.4% | -2.08 | -23.1% | -4.02 | -3.2% | -0.44 |
| V023 | TIGHT2 | 5 | RANDOM_LEGW | test | 47 | 94000 | 0.562 | 0.593 | -5.2% | -2.09 | -14.7% | -6.51 | -24.2% | -12.05 | -8.5% | -3.49 | -17.6% | -8.07 | -26.8% | -13.79 | -7.9% | -3.22 |
| V023 | TIGHT2 | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.579 | 0.597 | -2.8% | -1.32 | -12.5% | -6.52 | -22.3% | -13.02 | -6.1% | -2.95 | -15.5% | -8.31 | -24.9% | -15.02 | -5.5% | -2.64 |
| V024 | TIGHT2 | 5 | SAFEST | train | 80 | 160000 | 0.681 | 0.685 | -0.1% | -0.02 | -10.1% | -1.48 | -20.1% | -3.30 | -2.7% | -0.36 | -12.4% | -1.86 | -22.1% | -3.74 | -2.3% | -0.31 |
| V024 | TIGHT2 | 5 | SAFEST | test | 47 | 94000 | 0.729 | 0.772 | -5.5% | -1.26 | -14.9% | -3.81 | -24.4% | -6.99 | -7.1% | -1.67 | -16.4% | -4.26 | -25.7% | -7.50 | -7.0% | -1.62 |
| V024 | TIGHT2 | 5 | SAFEST | holdout | 23 | 46000 | 0.652 | 0.773 | -15.7% | -2.17 | -24.2% | -3.71 | -32.6% | -5.63 | -17.2% | -2.42 | -25.5% | -3.98 | -33.8% | -5.93 | -17.0% | -2.39 |
| V025 | TIGHT2 | 8 | RANDOM | train | 50 | 100000 | 0.463 | 0.436 | +5.9% | +0.44 | -4.7% | -0.38 | -15.3% | -1.40 | +0.3% | +0.02 | -9.8% | -0.84 | -19.8% | -1.93 | +1.9% | +0.15 |
| V025 | TIGHT2 | 8 | RANDOM | test | 39 | 78000 | 0.400 | 0.424 | -5.8% | -1.17 | -15.2% | -3.42 | -24.6% | -6.24 | -11.0% | -2.36 | -19.9% | -4.74 | -28.8% | -7.72 | -9.4% | -1.99 |
| V025 | TIGHT2 | 8 | RANDOM | holdout | 23 | 46000 | 0.398 | 0.436 | -8.6% | -1.88 | -17.8% | -4.31 | -26.9% | -7.33 | -13.5% | -3.11 | -22.2% | -5.67 | -30.8% | -8.86 | -12.1% | -2.74 |
| V026 | TIGHT2 | 8 | RANDOM_LEGW | train | 50 | 100000 | 0.469 | 0.436 | +7.2% | +0.53 | -3.5% | -0.29 | -14.2% | -1.31 | +1.5% | +0.12 | -8.7% | -0.75 | -18.8% | -1.83 | +3.1% | +0.24 |
| V026 | TIGHT2 | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.397 | 0.431 | -8.1% | -2.22 | -17.3% | -5.27 | -26.5% | -9.08 | -13.1% | -3.79 | -21.8% | -7.01 | -30.5% | -11.04 | -11.6% | -3.31 |
| V026 | TIGHT2 | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.418 | 0.438 | -4.3% | -1.03 | -13.9% | -3.70 | -23.5% | -7.02 | -9.4% | -2.38 | -18.5% | -5.18 | -27.5% | -8.69 | -7.9% | -1.98 |
| V027 | TIGHT2 | 8 | SAFEST | train | 50 | 100000 | 0.502 | 0.527 | -2.7% | -0.20 | -12.5% | -1.00 | -22.2% | -2.01 | -7.0% | -0.53 | -16.3% | -1.37 | -25.6% | -2.43 | -5.9% | -0.44 |
| V027 | TIGHT2 | 8 | SAFEST | test | 39 | 78000 | 0.567 | 0.661 | -14.4% | -1.89 | -22.9% | -3.35 | -31.5% | -5.18 | -16.7% | -2.26 | -25.1% | -3.77 | -33.4% | -5.64 | -16.3% | -2.20 |
| V027 | TIGHT2 | 8 | SAFEST | holdout | 23 | 46000 | 0.527 | 0.658 | -20.5% | -2.15 | -28.5% | -3.32 | -36.4% | -4.78 | -22.7% | -2.45 | -30.4% | -3.65 | -38.2% | -5.15 | -22.3% | -2.40 |
| V028 | GAME | 3 | RANDOM | train | 121 | 242000 | 0.700 | 0.725 | -3.7% | -0.99 | -13.3% | -3.98 | -23.0% | -7.72 | -5.7% | -1.57 | -15.1% | -4.62 | -24.6% | -8.44 | -5.5% | -1.51 |
| V028 | GAME | 3 | RANDOM | test | 47 | 94000 | 0.680 | 0.735 | -7.6% | -4.42 | -16.8% | -10.92 | -26.0% | -19.05 | -9.4% | -5.62 | -18.5% | -12.25 | -27.5% | -20.54 | -9.2% | -5.50 |
| V028 | GAME | 3 | RANDOM | holdout | 23 | 46000 | 0.715 | 0.739 | -3.3% | -2.64 | -12.9% | -11.64 | -22.6% | -22.89 | -5.2% | -4.30 | -14.7% | -13.51 | -24.2% | -25.03 | -5.0% | -4.13 |
| V029 | GAME | 3 | RANDOM_LEGW | train | 121 | 242000 | 0.704 | 0.728 | -3.5% | -0.93 | -13.1% | -3.91 | -22.8% | -7.63 | -5.5% | -1.49 | -14.9% | -4.54 | -24.4% | -8.34 | -5.3% | -1.44 |
| V029 | GAME | 3 | RANDOM_LEGW | test | 47 | 94000 | 0.678 | 0.737 | -8.0% | -4.69 | -17.2% | -11.23 | -26.4% | -19.41 | -9.8% | -5.89 | -18.8% | -12.56 | -27.8% | -20.90 | -9.6% | -5.77 |
| V029 | GAME | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.715 | 0.743 | -3.8% | -2.28 | -13.4% | -8.96 | -23.0% | -17.31 | -5.7% | -3.48 | -15.1% | -10.31 | -24.5% | -18.84 | -5.5% | -3.36 |
| V030 | GAME | 3 | SAFEST | train | 121 | 242000 | 0.803 | 0.805 | -0.2% | -0.05 | -10.2% | -2.78 | -20.2% | -6.18 | -1.7% | -0.41 | -11.5% | -3.18 | -21.3% | -6.65 | -1.6% | -0.39 |
| V030 | GAME | 3 | SAFEST | test | 47 | 94000 | 0.808 | 0.856 | -5.6% | -1.70 | -15.0% | -5.10 | -24.4% | -9.35 | -6.6% | -2.03 | -15.9% | -5.47 | -25.2% | -9.76 | -6.5% | -2.01 |
| V030 | GAME | 3 | SAFEST | holdout | 23 | 46000 | 0.786 | 0.857 | -8.3% | -3.08 | -17.5% | -7.20 | -26.6% | -12.36 | -9.3% | -3.47 | -18.3% | -7.64 | -27.4% | -12.85 | -9.2% | -3.45 |
| V031 | GAME | 5 | RANDOM | train | 92 | 184000 | 0.540 | 0.584 | -7.4% | -1.16 | -16.7% | -2.89 | -26.0% | -5.04 | -10.7% | -1.72 | -19.6% | -3.51 | -28.5% | -5.75 | -10.1% | -1.61 |
| V031 | GAME | 5 | RANDOM | test | 41 | 82000 | 0.528 | 0.601 | -12.1% | -5.32 | -20.9% | -10.21 | -29.7% | -16.31 | -15.0% | -6.83 | -23.5% | -11.88 | -32.0% | -18.19 | -14.5% | -6.55 |
| V031 | GAME | 5 | RANDOM | holdout | 23 | 46000 | 0.575 | 0.604 | -4.7% | -2.09 | -14.2% | -7.04 | -23.7% | -13.24 | -7.8% | -3.62 | -17.0% | -8.75 | -26.3% | -15.17 | -7.3% | -3.33 |
| V032 | GAME | 5 | RANDOM_LEGW | train | 92 | 184000 | 0.547 | 0.587 | -6.7% | -1.05 | -16.0% | -2.80 | -25.4% | -4.98 | -9.9% | -1.62 | -19.0% | -3.43 | -28.0% | -5.69 | -9.3% | -1.51 |
| V032 | GAME | 5 | RANDOM_LEGW | test | 41 | 82000 | 0.528 | 0.604 | -12.6% | -5.45 | -21.4% | -10.26 | -30.1% | -16.26 | -15.5% | -6.92 | -23.9% | -11.89 | -32.4% | -18.09 | -15.0% | -6.65 |
| V032 | GAME | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.574 | 0.610 | -5.8% | -2.30 | -15.3% | -6.67 | -24.7% | -12.13 | -8.9% | -3.62 | -18.0% | -8.14 | -27.1% | -13.79 | -8.4% | -3.38 |
| V033 | GAME | 5 | SAFEST | train | 92 | 184000 | 0.591 | 0.684 | -12.8% | -1.75 | -21.5% | -3.26 | -30.2% | -5.16 | -15.1% | -2.11 | -23.6% | -3.67 | -32.1% | -5.62 | -14.7% | -2.06 |
| V033 | GAME | 5 | SAFEST | test | 41 | 82000 | 0.687 | 0.773 | -11.1% | -2.74 | -20.0% | -5.49 | -28.9% | -8.92 | -12.7% | -3.18 | -21.4% | -5.98 | -30.1% | -9.47 | -12.5% | -3.14 |
| V033 | GAME | 5 | SAFEST | holdout | 23 | 46000 | 0.667 | 0.774 | -13.8% | -3.08 | -22.4% | -5.56 | -31.0% | -8.66 | -15.3% | -3.47 | -23.7% | -6.00 | -32.2% | -9.16 | -15.1% | -3.43 |
| V034 | GAME | 8 | RANDOM | train | 62 | 124000 | 0.380 | 0.423 | -9.4% | -0.83 | -18.5% | -1.81 | -27.6% | -3.03 | -14.5% | -1.35 | -23.0% | -2.39 | -31.6% | -3.69 | -13.0% | -1.19 |
| V034 | GAME | 8 | RANDOM | test | 39 | 78000 | 0.370 | 0.444 | -16.6% | -5.23 | -24.9% | -8.75 | -33.3% | -13.13 | -20.9% | -6.99 | -28.9% | -10.70 | -36.8% | -15.33 | -19.7% | -6.47 |
| V034 | GAME | 8 | RANDOM | holdout | 23 | 46000 | 0.405 | 0.446 | -8.8% | -2.59 | -17.9% | -5.87 | -27.0% | -9.96 | -13.6% | -4.23 | -22.2% | -7.70 | -30.8% | -12.03 | -12.2% | -3.74 |
| V035 | GAME | 8 | RANDOM_LEGW | train | 62 | 124000 | 0.388 | 0.426 | -8.0% | -0.71 | -17.2% | -1.69 | -26.4% | -2.92 | -13.1% | -1.23 | -21.8% | -2.27 | -30.5% | -3.58 | -11.6% | -1.07 |
| V035 | GAME | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.369 | 0.447 | -17.4% | -5.30 | -25.7% | -8.69 | -33.9% | -12.92 | -21.7% | -6.98 | -29.5% | -10.55 | -37.4% | -15.02 | -20.5% | -6.48 |
| V035 | GAME | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.411 | 0.452 | -9.0% | -2.29 | -18.1% | -5.12 | -27.2% | -8.66 | -13.7% | -3.67 | -22.3% | -6.66 | -30.9% | -10.39 | -12.4% | -3.27 |
| V036 | GAME | 8 | SAFEST | train | 62 | 124000 | 0.425 | 0.530 | -17.8% | -1.46 | -26.0% | -2.38 | -34.2% | -3.52 | -21.4% | -1.85 | -29.3% | -2.81 | -37.1% | -4.01 | -20.5% | -1.75 |
| V036 | GAME | 8 | SAFEST | test | 39 | 78000 | 0.547 | 0.662 | -17.4% | -2.94 | -25.7% | -4.81 | -34.0% | -7.14 | -19.7% | -3.41 | -27.8% | -5.34 | -35.8% | -7.74 | -19.4% | -3.33 |
| V036 | GAME | 8 | SAFEST | holdout | 23 | 46000 | 0.505 | 0.663 | -23.8% | -3.30 | -31.4% | -4.84 | -39.0% | -6.76 | -25.9% | -3.69 | -33.3% | -5.27 | -40.7% | -7.25 | -25.6% | -3.62 |
| V037 | GAME_T5 | 3 | RANDOM | train | 115 | 230000 | 0.737 | 0.733 | +0.3% | +0.08 | -9.7% | -2.71 | -19.7% | -6.19 | -1.7% | -0.44 | -11.5% | -3.28 | -21.4% | -6.84 | -1.5% | -0.38 |
| V037 | GAME_T5 | 3 | RANDOM | test | 47 | 94000 | 0.689 | 0.731 | -5.9% | -3.31 | -15.3% | -9.55 | -24.7% | -17.36 | -7.8% | -4.48 | -17.0% | -10.85 | -26.2% | -18.81 | -7.6% | -4.36 |
| V037 | GAME_T5 | 3 | RANDOM | holdout | 23 | 46000 | 0.720 | 0.737 | -2.2% | -1.65 | -12.0% | -10.08 | -21.7% | -20.62 | -4.1% | -3.22 | -13.7% | -11.87 | -23.3% | -22.68 | -3.9% | -3.06 |
| V038 | GAME_T5 | 3 | RANDOM_LEGW | train | 115 | 230000 | 0.735 | 0.734 | -0.0% | -0.01 | -10.0% | -2.75 | -20.0% | -6.19 | -2.0% | -0.51 | -11.8% | -3.32 | -21.6% | -6.83 | -1.8% | -0.46 |
| V038 | GAME_T5 | 3 | RANDOM_LEGW | test | 47 | 94000 | 0.685 | 0.734 | -6.7% | -3.79 | -16.0% | -10.09 | -25.4% | -17.95 | -8.6% | -4.96 | -17.7% | -11.39 | -26.9% | -19.41 | -8.4% | -4.84 |
| V038 | GAME_T5 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.720 | 0.743 | -3.0% | -1.90 | -12.7% | -8.91 | -22.4% | -17.68 | -4.9% | -3.16 | -14.4% | -10.32 | -23.9% | -19.28 | -4.7% | -3.04 |
| V039 | GAME_T5 | 3 | SAFEST | train | 115 | 230000 | 0.824 | 0.804 | +2.6% | +0.63 | -7.6% | -2.05 | -17.9% | -5.40 | +1.1% | +0.28 | -9.0% | -2.45 | -19.1% | -5.85 | +1.2% | +0.30 |
| V039 | GAME_T5 | 3 | SAFEST | test | 47 | 94000 | 0.818 | 0.855 | -4.3% | -1.30 | -13.9% | -4.64 | -23.5% | -8.82 | -5.3% | -1.63 | -14.8% | -5.00 | -24.3% | -9.23 | -5.3% | -1.61 |
| V039 | GAME_T5 | 3 | SAFEST | holdout | 23 | 46000 | 0.789 | 0.857 | -7.9% | -2.94 | -17.1% | -7.05 | -26.3% | -12.19 | -8.9% | -3.33 | -18.0% | -7.48 | -27.1% | -12.68 | -8.8% | -3.31 |
| V040 | GAME_T5 | 5 | RANDOM | train | 81 | 162000 | 0.600 | 0.594 | +1.5% | +0.20 | -8.7% | -1.30 | -18.8% | -3.18 | -2.0% | -0.28 | -11.8% | -1.84 | -21.6% | -3.78 | -1.3% | -0.19 |
| V040 | GAME_T5 | 5 | RANDOM | test | 41 | 82000 | 0.538 | 0.596 | -9.7% | -4.06 | -18.7% | -8.72 | -27.7% | -14.55 | -12.7% | -5.53 | -21.5% | -10.35 | -30.2% | -16.38 | -12.2% | -5.25 |
| V040 | GAME_T5 | 5 | RANDOM | holdout | 23 | 46000 | 0.576 | 0.601 | -3.9% | -1.75 | -13.5% | -6.71 | -23.1% | -12.90 | -7.1% | -3.30 | -16.4% | -8.45 | -25.7% | -14.89 | -6.5% | -3.01 |
| V041 | GAME_T5 | 5 | RANDOM_LEGW | train | 81 | 162000 | 0.601 | 0.595 | +1.5% | +0.20 | -8.7% | -1.30 | -18.8% | -3.18 | -2.0% | -0.28 | -11.8% | -1.83 | -21.6% | -3.78 | -1.4% | -0.19 |
| V041 | GAME_T5 | 5 | RANDOM_LEGW | test | 41 | 82000 | 0.539 | 0.600 | -10.0% | -4.17 | -19.0% | -8.81 | -28.0% | -14.59 | -13.0% | -5.62 | -21.7% | -10.41 | -30.4% | -16.40 | -12.5% | -5.35 |
| V041 | GAME_T5 | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.574 | 0.608 | -5.5% | -2.03 | -14.9% | -6.17 | -24.4% | -11.34 | -8.5% | -3.29 | -17.7% | -7.58 | -26.8% | -12.93 | -8.0% | -3.06 |
| V042 | GAME_T5 | 5 | SAFEST | train | 81 | 162000 | 0.679 | 0.682 | +0.2% | +0.02 | -9.8% | -1.43 | -19.9% | -3.24 | -2.4% | -0.33 | -12.2% | -1.82 | -21.9% | -3.68 | -2.0% | -0.27 |
| V042 | GAME_T5 | 5 | SAFEST | test | 41 | 82000 | 0.705 | 0.773 | -8.7% | -2.02 | -17.8% | -4.61 | -27.0% | -7.83 | -10.3% | -2.43 | -19.3% | -5.06 | -28.2% | -8.35 | -10.1% | -2.39 |
| V042 | GAME_T5 | 5 | SAFEST | holdout | 23 | 46000 | 0.668 | 0.774 | -13.7% | -2.95 | -22.4% | -5.33 | -31.0% | -8.31 | -15.2% | -3.32 | -23.7% | -5.75 | -32.2% | -8.78 | -15.1% | -3.29 |
| V043 | GAME_T5 | 8 | RANDOM | train | 50 | 100000 | 0.463 | 0.436 | +6.2% | +0.46 | -4.5% | -0.37 | -15.1% | -1.41 | +0.5% | +0.04 | -9.6% | -0.84 | -19.6% | -1.94 | +2.1% | +0.17 |
| V043 | GAME_T5 | 8 | RANDOM | test | 39 | 78000 | 0.375 | 0.438 | -14.2% | -4.19 | -22.8% | -7.47 | -31.3% | -11.57 | -18.8% | -5.85 | -26.9% | -9.32 | -35.0% | -13.66 | -17.4% | -5.35 |
| V043 | GAME_T5 | 8 | RANDOM | holdout | 23 | 46000 | 0.414 | 0.443 | -6.2% | -1.99 | -15.6% | -5.57 | -25.0% | -10.05 | -11.1% | -3.81 | -20.0% | -7.60 | -28.9% | -12.34 | -9.7% | -3.26 |
| V044 | GAME_T5 | 8 | RANDOM_LEGW | train | 50 | 100000 | 0.465 | 0.436 | +6.5% | +0.48 | -4.2% | -0.35 | -14.8% | -1.38 | +0.8% | +0.06 | -9.3% | -0.81 | -19.4% | -1.90 | +2.4% | +0.19 |
| V044 | GAME_T5 | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.378 | 0.442 | -14.1% | -4.16 | -22.7% | -7.42 | -31.3% | -11.51 | -18.7% | -5.81 | -26.8% | -9.26 | -34.9% | -13.57 | -17.4% | -5.31 |
| V044 | GAME_T5 | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.419 | 0.452 | -7.0% | -1.74 | -16.3% | -4.49 | -25.6% | -7.93 | -11.8% | -3.09 | -20.6% | -5.99 | -29.4% | -9.62 | -10.5% | -2.69 |
| V045 | GAME_T5 | 8 | SAFEST | train | 50 | 100000 | 0.491 | 0.530 | -5.8% | -0.42 | -15.2% | -1.24 | -24.6% | -2.26 | -9.8% | -0.76 | -18.9% | -1.61 | -27.9% | -2.68 | -8.8% | -0.67 |
| V045 | GAME_T5 | 8 | SAFEST | test | 39 | 78000 | 0.565 | 0.661 | -14.6% | -2.34 | -23.2% | -4.11 | -31.7% | -6.33 | -17.0% | -2.79 | -25.3% | -4.62 | -33.6% | -6.90 | -16.6% | -2.72 |
| V045 | GAME_T5 | 8 | SAFEST | holdout | 23 | 46000 | 0.515 | 0.663 | -22.4% | -2.99 | -30.1% | -4.48 | -37.9% | -6.34 | -24.5% | -3.37 | -32.0% | -4.90 | -39.6% | -6.81 | -24.1% | -3.31 |
| V046 | ML | 3 | RANDOM | train | 111 | 222000 | 0.737 | 0.736 | -0.0% | -0.01 | -10.0% | -2.72 | -20.0% | -6.11 | -2.0% | -0.51 | -11.8% | -3.28 | -21.6% | -6.74 | -1.8% | -0.46 |
| V046 | ML | 3 | RANDOM | test | 31 | 62000 | 0.700 | 0.742 | -6.0% | -0.92 | -15.4% | -2.61 | -24.8% | -4.73 | -7.8% | -1.22 | -17.0% | -2.94 | -26.3% | -5.10 | -7.7% | -1.19 |
| V046 | ML | 3 | RANDOM | holdout | 12 | 24000 | 0.721 | 0.715 | +1.5% | +0.12 | -8.7% | -0.79 | -18.8% | -1.93 | -0.8% | -0.07 | -10.7% | -1.00 | -20.6% | -2.17 | -0.5% | -0.05 |
| V047 | ML | 3 | RANDOM_LEGW | train | 111 | 222000 | 0.735 | 0.736 | -0.3% | -0.07 | -10.3% | -2.73 | -20.2% | -6.05 | -2.3% | -0.56 | -12.1% | -3.28 | -21.8% | -6.67 | -2.1% | -0.51 |
| V047 | ML | 3 | RANDOM_LEGW | test | 31 | 62000 | 0.697 | 0.741 | -6.4% | -0.97 | -15.8% | -2.65 | -25.1% | -4.76 | -8.2% | -1.27 | -17.4% | -2.98 | -26.6% | -5.12 | -8.1% | -1.24 |
| V047 | ML | 3 | RANDOM_LEGW | holdout | 12 | 24000 | 0.732 | 0.714 | +3.1% | +0.26 | -7.2% | -0.68 | -17.5% | -1.87 | +0.8% | +0.07 | -9.3% | -0.90 | -19.4% | -2.12 | +1.0% | +0.09 |
| V048 | ML | 3 | SAFEST | train | 111 | 222000 | 0.824 | 0.805 | +2.6% | +0.59 | -7.7% | -1.96 | -17.9% | -5.16 | +1.1% | +0.25 | -9.1% | -2.35 | -19.2% | -5.59 | +1.2% | +0.27 |
| V048 | ML | 3 | SAFEST | test | 31 | 62000 | 0.860 | 0.821 | +4.7% | +0.67 | -5.8% | -0.92 | -16.2% | -2.91 | +3.3% | +0.48 | -7.0% | -1.13 | -17.3% | -3.15 | +3.4% | +0.50 |
| V048 | ML | 3 | SAFEST | holdout | 12 | 24000 | 0.791 | 0.782 | +3.0% | +0.20 | -7.3% | -0.53 | -17.6% | -1.44 | +1.2% | +0.08 | -8.9% | -0.66 | -19.0% | -1.59 | +1.4% | +0.09 |
| V049 | ML | 5 | RANDOM | train | 76 | 152000 | 0.596 | 0.597 | +0.1% | +0.02 | -9.9% | -1.43 | -19.9% | -3.25 | -3.3% | -0.44 | -12.9% | -1.94 | -22.6% | -3.83 | -2.6% | -0.35 |
| V049 | ML | 5 | RANDOM | test | 26 | 52000 | 0.546 | 0.605 | -10.5% | -0.92 | -19.5% | -1.90 | -28.4% | -3.12 | -13.4% | -1.22 | -22.1% | -2.23 | -30.7% | -3.49 | -12.9% | -1.16 |
| V049 | ML | 5 | RANDOM | holdout | 10 | 20000 | 0.493 | 0.579 | -13.5% | -0.59 | -22.1% | -1.07 | -30.8% | -1.68 | -16.6% | -0.76 | -25.0% | -1.26 | -33.3% | -1.89 | -16.0% | -0.72 |
| V050 | ML | 5 | RANDOM_LEGW | train | 76 | 152000 | 0.601 | 0.597 | +1.0% | +0.13 | -9.1% | -1.32 | -19.2% | -3.14 | -2.4% | -0.32 | -12.2% | -1.83 | -21.9% | -3.71 | -1.8% | -0.24 |
| V050 | ML | 5 | RANDOM_LEGW | test | 26 | 52000 | 0.543 | 0.605 | -11.1% | -0.98 | -20.0% | -1.97 | -28.9% | -3.20 | -14.0% | -1.28 | -22.6% | -2.29 | -31.2% | -3.57 | -13.5% | -1.22 |
| V050 | ML | 5 | RANDOM_LEGW | holdout | 10 | 20000 | 0.501 | 0.578 | -11.7% | -0.51 | -20.6% | -1.00 | -29.4% | -1.61 | -15.0% | -0.68 | -23.5% | -1.19 | -32.0% | -1.83 | -14.3% | -0.65 |
| V051 | ML | 5 | SAFEST | train | 76 | 152000 | 0.675 | 0.684 | -0.8% | -0.10 | -10.7% | -1.50 | -20.7% | -3.24 | -3.4% | -0.43 | -13.0% | -1.87 | -22.7% | -3.66 | -3.0% | -0.38 |
| V051 | ML | 5 | SAFEST | test | 26 | 52000 | 0.633 | 0.701 | -11.1% | -0.87 | -19.9% | -1.75 | -28.8% | -2.85 | -13.1% | -1.06 | -21.8% | -1.95 | -30.5% | -3.08 | -12.8% | -1.03 |
| V051 | ML | 5 | SAFEST | holdout | 10 | 20000 | 0.434 | 0.643 | -30.3% | -1.18 | -37.3% | -1.62 | -44.2% | -2.16 | -32.5% | -1.31 | -39.2% | -1.76 | -46.0% | -2.32 | -32.1% | -1.29 |
| V052 | ML | 8 | RANDOM | train | 46 | 92000 | 0.463 | 0.436 | +6.4% | +0.46 | -4.2% | -0.33 | -14.8% | -1.32 | +0.7% | +0.05 | -9.3% | -0.78 | -19.4% | -1.82 | +2.4% | +0.18 |
| V052 | ML | 8 | RANDOM | test | 20 | 40000 | 0.444 | 0.442 | -1.9% | -0.10 | -11.7% | -0.66 | -21.5% | -1.36 | -7.0% | -0.37 | -16.3% | -0.96 | -25.6% | -1.70 | -5.5% | -0.29 |
| V052 | ML | 8 | RANDOM | holdout | 6 | 12000 | 0.250 | 0.447 | -45.5% | -1.36 | -50.9% | -1.69 | -56.4% | -2.11 | -48.2% | -1.52 | -53.4% | -1.87 | -58.6% | -2.30 | -47.5% | -1.47 |
| V053 | ML | 8 | RANDOM_LEGW | train | 46 | 92000 | 0.468 | 0.436 | +7.6% | +0.54 | -3.1% | -0.25 | -13.9% | -1.23 | +1.9% | +0.14 | -8.3% | -0.69 | -18.5% | -1.74 | +3.5% | +0.26 |
| V053 | ML | 8 | RANDOM_LEGW | test | 20 | 40000 | 0.440 | 0.442 | -3.1% | -0.16 | -12.8% | -0.72 | -22.5% | -1.43 | -8.0% | -0.43 | -17.2% | -1.03 | -26.4% | -1.77 | -6.7% | -0.35 |
| V053 | ML | 8 | RANDOM_LEGW | holdout | 6 | 12000 | 0.256 | 0.445 | -44.1% | -1.32 | -49.7% | -1.65 | -55.3% | -2.06 | -47.0% | -1.47 | -52.3% | -1.82 | -57.6% | -2.26 | -46.2% | -1.43 |
| V054 | ML | 8 | SAFEST | train | 46 | 92000 | 0.519 | 0.528 | -0.1% | -0.01 | -10.1% | -0.78 | -20.1% | -1.74 | -4.4% | -0.32 | -14.0% | -1.13 | -23.5% | -2.14 | -3.3% | -0.24 |
| V054 | ML | 8 | SAFEST | test | 20 | 40000 | 0.484 | 0.528 | -11.1% | -0.53 | -20.0% | -1.06 | -28.9% | -1.72 | -14.7% | -0.73 | -23.2% | -1.29 | -31.8% | -1.98 | -13.9% | -0.68 |
| V054 | ML | 8 | SAFEST | holdout | 6 | 12000 | 0.167 | 0.488 | -69.9% | -2.32 | -72.9% | -2.69 | -75.9% | -3.15 | -71.0% | -2.45 | -73.9% | -2.83 | -76.8% | -3.31 | -70.8% | -2.42 |
| V055 | ML_T5 | 3 | RANDOM | train | 111 | 222000 | 0.736 | 0.736 | -0.2% | -0.05 | -10.2% | -2.76 | -20.2% | -6.13 | -2.2% | -0.55 | -12.0% | -3.31 | -21.8% | -6.76 | -2.0% | -0.50 |
| V055 | ML_T5 | 3 | RANDOM | test | 31 | 62000 | 0.698 | 0.742 | -6.3% | -0.95 | -15.6% | -2.64 | -25.0% | -4.75 | -8.1% | -1.25 | -17.3% | -2.97 | -26.5% | -5.12 | -7.9% | -1.22 |
| V055 | ML_T5 | 3 | RANDOM | holdout | 12 | 24000 | 0.725 | 0.715 | +1.9% | +0.16 | -8.3% | -0.77 | -18.5% | -1.92 | -0.4% | -0.03 | -10.4% | -0.98 | -20.3% | -2.16 | -0.1% | -0.01 |
| V056 | ML_T5 | 3 | RANDOM_LEGW | train | 111 | 222000 | 0.734 | 0.736 | -0.4% | -0.10 | -10.4% | -2.75 | -20.3% | -6.06 | -2.4% | -0.59 | -12.2% | -3.29 | -21.9% | -6.67 | -2.2% | -0.54 |
| V056 | ML_T5 | 3 | RANDOM_LEGW | test | 31 | 62000 | 0.698 | 0.741 | -6.2% | -0.94 | -15.6% | -2.62 | -25.0% | -4.73 | -8.0% | -1.24 | -17.2% | -2.95 | -26.4% | -5.10 | -7.8% | -1.21 |
| V056 | ML_T5 | 3 | RANDOM_LEGW | holdout | 12 | 24000 | 0.739 | 0.714 | +4.1% | +0.35 | -6.3% | -0.61 | -16.7% | -1.81 | +1.7% | +0.15 | -8.4% | -0.83 | -18.6% | -2.06 | +2.0% | +0.18 |
| V057 | ML_T5 | 3 | SAFEST | train | 111 | 222000 | 0.823 | 0.805 | +2.5% | +0.59 | -7.7% | -1.97 | -18.0% | -5.16 | +1.0% | +0.24 | -9.1% | -2.35 | -19.2% | -5.60 | +1.2% | +0.27 |
| V057 | ML_T5 | 3 | SAFEST | test | 31 | 62000 | 0.861 | 0.821 | +4.8% | +0.69 | -5.7% | -0.91 | -16.2% | -2.91 | +3.4% | +0.50 | -6.9% | -1.12 | -17.3% | -3.15 | +3.5% | +0.51 |
| V057 | ML_T5 | 3 | SAFEST | holdout | 12 | 24000 | 0.793 | 0.782 | +3.2% | +0.21 | -7.2% | -0.52 | -17.5% | -1.44 | +1.4% | +0.09 | -8.8% | -0.65 | -18.9% | -1.59 | +1.5% | +0.10 |
| V058 | ML_T5 | 5 | RANDOM | train | 76 | 152000 | 0.595 | 0.597 | -0.0% | -0.01 | -10.0% | -1.46 | -20.0% | -3.27 | -3.4% | -0.46 | -13.1% | -1.96 | -22.7% | -3.84 | -2.8% | -0.38 |
| V058 | ML_T5 | 5 | RANDOM | test | 26 | 52000 | 0.549 | 0.605 | -9.9% | -0.88 | -18.9% | -1.87 | -27.9% | -3.10 | -12.8% | -1.17 | -21.5% | -2.19 | -30.3% | -3.46 | -12.3% | -1.12 |
| V058 | ML_T5 | 5 | RANDOM | holdout | 10 | 20000 | 0.497 | 0.579 | -12.7% | -0.55 | -21.4% | -1.04 | -30.1% | -1.65 | -15.9% | -0.72 | -24.3% | -1.23 | -32.7% | -1.86 | -15.2% | -0.69 |
| V059 | ML_T5 | 5 | RANDOM_LEGW | train | 76 | 152000 | 0.600 | 0.597 | +0.9% | +0.12 | -9.2% | -1.34 | -19.3% | -3.15 | -2.5% | -0.34 | -12.3% | -1.85 | -22.0% | -3.73 | -1.9% | -0.25 |
| V059 | ML_T5 | 5 | RANDOM_LEGW | test | 26 | 52000 | 0.545 | 0.605 | -10.8% | -0.96 | -19.7% | -1.95 | -28.6% | -3.18 | -13.7% | -1.25 | -22.3% | -2.27 | -30.9% | -3.55 | -13.2% | -1.20 |
| V059 | ML_T5 | 5 | RANDOM_LEGW | holdout | 10 | 20000 | 0.505 | 0.577 | -11.2% | -0.49 | -20.1% | -0.98 | -29.0% | -1.59 | -14.4% | -0.66 | -23.0% | -1.17 | -31.6% | -1.81 | -13.8% | -0.63 |
| V060 | ML_T5 | 5 | SAFEST | train | 76 | 152000 | 0.675 | 0.684 | -0.9% | -0.11 | -10.8% | -1.50 | -20.7% | -3.24 | -3.4% | -0.44 | -13.0% | -1.87 | -22.7% | -3.66 | -3.0% | -0.39 |
| V060 | ML_T5 | 5 | SAFEST | test | 26 | 52000 | 0.635 | 0.701 | -10.8% | -0.86 | -19.7% | -1.73 | -28.7% | -2.83 | -12.9% | -1.04 | -21.6% | -1.94 | -30.3% | -3.06 | -12.6% | -1.02 |
| V060 | ML_T5 | 5 | SAFEST | holdout | 10 | 20000 | 0.434 | 0.643 | -30.4% | -1.19 | -37.4% | -1.62 | -44.3% | -2.16 | -32.6% | -1.32 | -39.3% | -1.76 | -46.1% | -2.33 | -32.2% | -1.29 |
| V061 | ML_T5 | 8 | RANDOM | train | 46 | 92000 | 0.464 | 0.436 | +6.8% | +0.48 | -3.9% | -0.31 | -14.6% | -1.29 | +1.1% | +0.08 | -9.0% | -0.75 | -19.1% | -1.80 | +2.7% | +0.20 |
| V061 | ML_T5 | 8 | RANDOM | test | 20 | 40000 | 0.438 | 0.442 | -3.4% | -0.17 | -13.1% | -0.73 | -22.7% | -1.44 | -8.4% | -0.45 | -17.5% | -1.04 | -26.7% | -1.78 | -7.0% | -0.37 |
| V061 | ML_T5 | 8 | RANDOM | holdout | 6 | 12000 | 0.248 | 0.447 | -46.0% | -1.37 | -51.4% | -1.70 | -56.8% | -2.12 | -48.7% | -1.53 | -53.8% | -1.88 | -59.0% | -2.31 | -48.0% | -1.49 |
| V062 | ML_T5 | 8 | RANDOM_LEGW | train | 46 | 92000 | 0.471 | 0.436 | +8.1% | +0.58 | -2.7% | -0.21 | -13.5% | -1.20 | +2.4% | +0.18 | -7.9% | -0.66 | -18.1% | -1.70 | +4.0% | +0.30 |
| V062 | ML_T5 | 8 | RANDOM_LEGW | test | 20 | 40000 | 0.436 | 0.442 | -3.8% | -0.19 | -13.4% | -0.76 | -23.0% | -1.46 | -8.7% | -0.47 | -17.9% | -1.06 | -27.0% | -1.80 | -7.3% | -0.39 |
| V062 | ML_T5 | 8 | RANDOM_LEGW | holdout | 6 | 12000 | 0.260 | 0.445 | -43.2% | -1.28 | -48.9% | -1.61 | -54.6% | -2.03 | -46.1% | -1.44 | -51.5% | -1.79 | -56.9% | -2.22 | -45.3% | -1.40 |
| V063 | ML_T5 | 8 | SAFEST | train | 46 | 92000 | 0.518 | 0.528 | -0.3% | -0.02 | -10.2% | -0.79 | -20.2% | -1.75 | -4.6% | -0.33 | -14.1% | -1.14 | -23.7% | -2.15 | -3.5% | -0.25 |
| V063 | ML_T5 | 8 | SAFEST | test | 20 | 40000 | 0.483 | 0.528 | -11.2% | -0.53 | -20.1% | -1.07 | -29.0% | -1.73 | -14.8% | -0.74 | -23.3% | -1.29 | -31.8% | -1.98 | -13.9% | -0.69 |
| V063 | ML_T5 | 8 | SAFEST | holdout | 6 | 12000 | 0.167 | 0.488 | -69.9% | -2.32 | -72.9% | -2.69 | -75.9% | -3.15 | -71.0% | -2.45 | -73.9% | -2.83 | -76.8% | -3.31 | -70.8% | -2.42 |
| V064 | PLAYER | 3 | RANDOM | train | 1 | 2000 | 0.767 | 0.758 | +1.2% | n/a | -8.9% | n/a | -19.0% | n/a | -0.7% | n/a | -10.6% | n/a | -20.5% | n/a | -0.5% | n/a |
| V064 | PLAYER | 3 | RANDOM | test | 9 | 18000 | 0.752 | 0.745 | +1.0% | +0.35 | -9.1% | -3.57 | -19.2% | -8.47 | -1.0% | -0.34 | -10.9% | -4.34 | -20.8% | -9.34 | -0.8% | -0.28 |
| V064 | PLAYER | 3 | RANDOM | holdout | 18 | 36000 | 0.715 | 0.725 | -1.3% | -0.45 | -11.1% | -4.39 | -21.0% | -9.31 | -3.3% | -1.22 | -13.0% | -5.25 | -22.7% | -10.30 | -3.1% | -1.13 |
| V065 | PLAYER | 3 | RANDOM_LEGW | train | 1 | 2000 | 0.751 | 0.750 | +0.3% | n/a | -9.7% | n/a | -19.8% | n/a | -1.6% | n/a | -11.5% | n/a | -21.3% | n/a | -1.4% | n/a |
| V065 | PLAYER | 3 | RANDOM_LEGW | test | 9 | 18000 | 0.742 | 0.744 | -0.0% | -0.01 | -10.0% | -3.89 | -20.0% | -8.74 | -2.0% | -0.71 | -11.8% | -4.67 | -21.6% | -9.61 | -1.8% | -0.64 |
| V065 | PLAYER | 3 | RANDOM_LEGW | holdout | 18 | 36000 | 0.714 | 0.724 | -1.2% | -0.50 | -11.1% | -4.95 | -21.0% | -10.51 | -3.3% | -1.37 | -13.0% | -5.93 | -22.7% | -11.64 | -3.1% | -1.28 |
| V066 | PLAYER | 3 | SAFEST | train | 1 | 2000 | 0.916 | 0.857 | +6.8% | n/a | -3.8% | n/a | -14.5% | n/a | +5.7% | n/a | -4.8% | n/a | -15.4% | n/a | +5.8% | n/a |
| V066 | PLAYER | 3 | SAFEST | test | 9 | 18000 | 0.836 | 0.857 | -2.5% | -0.52 | -12.2% | -2.85 | -22.0% | -5.75 | -3.5% | -0.74 | -13.2% | -3.09 | -22.8% | -6.03 | -3.5% | -0.73 |
| V066 | PLAYER | 3 | SAFEST | holdout | 18 | 36000 | 0.837 | 0.853 | -2.0% | -0.66 | -11.8% | -4.36 | -21.6% | -8.99 | -3.0% | -1.02 | -12.7% | -4.74 | -22.4% | -9.40 | -3.0% | -1.00 |
| V067 | PLAYER | 5 | RANDOM | train | 1 | 2000 | 0.630 | 0.629 | +0.4% | n/a | -9.6% | n/a | -19.7% | n/a | -2.7% | n/a | -12.4% | n/a | -22.1% | n/a | -2.1% | n/a |
| V067 | PLAYER | 5 | RANDOM | test | 6 | 12000 | 0.602 | 0.613 | -1.8% | -0.33 | -11.6% | -2.42 | -21.4% | -5.02 | -4.9% | -0.95 | -14.4% | -3.09 | -23.9% | -5.78 | -4.4% | -0.84 |
| V067 | PLAYER | 5 | RANDOM | holdout | 16 | 32000 | 0.551 | 0.586 | -5.9% | -1.42 | -15.3% | -4.09 | -24.7% | -7.43 | -9.2% | -2.29 | -18.3% | -5.06 | -27.3% | -8.53 | -8.6% | -2.12 |
| V068 | PLAYER | 5 | RANDOM_LEGW | train | 1 | 2000 | 0.619 | 0.622 | -0.4% | n/a | -10.4% | n/a | -20.3% | n/a | -3.5% | n/a | -13.2% | n/a | -22.8% | n/a | -3.0% | n/a |
| V068 | PLAYER | 5 | RANDOM_LEGW | test | 6 | 12000 | 0.588 | 0.610 | -3.6% | -0.80 | -13.3% | -3.24 | -22.9% | -6.30 | -6.8% | -1.53 | -16.1% | -4.05 | -25.4% | -7.19 | -6.2% | -1.40 |
| V068 | PLAYER | 5 | RANDOM_LEGW | holdout | 16 | 32000 | 0.551 | 0.586 | -5.9% | -1.74 | -15.3% | -5.01 | -24.7% | -9.10 | -9.2% | -2.81 | -18.3% | -6.20 | -27.4% | -10.44 | -8.6% | -2.60 |
| V069 | PLAYER | 5 | SAFEST | train | 1 | 2000 | 0.886 | 0.774 | +14.6% | n/a | +3.1% | n/a | -8.3% | n/a | +12.6% | n/a | +1.3% | n/a | -9.9% | n/a | +12.8% | n/a |
| V069 | PLAYER | 5 | SAFEST | test | 6 | 12000 | 0.781 | 0.774 | +0.9% | +0.13 | -9.2% | -1.46 | -19.3% | -3.44 | -0.8% | -0.12 | -10.7% | -1.74 | -20.7% | -3.76 | -0.6% | -0.09 |
| V069 | PLAYER | 5 | SAFEST | holdout | 16 | 32000 | 0.759 | 0.772 | -1.5% | -0.34 | -11.4% | -2.79 | -21.2% | -5.85 | -3.3% | -0.73 | -12.9% | -3.23 | -22.6% | -6.35 | -3.1% | -0.69 |
| V070 | PLAYER | 8 | RANDOM | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V070 | PLAYER | 8 | RANDOM | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V070 | PLAYER | 8 | RANDOM | holdout | 12 | 24000 | 0.402 | 0.425 | -5.2% | -0.72 | -14.7% | -2.26 | -24.2% | -4.19 | -10.4% | -1.53 | -19.4% | -3.17 | -28.3% | -5.21 | -8.9% | -1.28 |
| V071 | PLAYER | 8 | RANDOM_LEGW | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V071 | PLAYER | 8 | RANDOM_LEGW | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V071 | PLAYER | 8 | RANDOM_LEGW | holdout | 12 | 24000 | 0.401 | 0.425 | -5.3% | -0.95 | -14.8% | -2.91 | -24.3% | -5.36 | -10.6% | -1.98 | -19.5% | -4.06 | -28.5% | -6.67 | -9.0% | -1.66 |
| V072 | PLAYER | 8 | SAFEST | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V072 | PLAYER | 8 | SAFEST | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V072 | PLAYER | 8 | SAFEST | holdout | 12 | 24000 | 0.550 | 0.658 | -16.2% | -2.39 | -24.6% | -4.02 | -33.0% | -6.07 | -18.6% | -2.82 | -26.7% | -4.51 | -34.9% | -6.61 | -18.2% | -2.74 |
| V073 | PL_YES | 3 | RANDOM | train | 1 | 2000 | 0.555 | 0.675 | -17.6% | n/a | -25.9% | n/a | -34.1% | n/a | -19.7% | n/a | -27.7% | n/a | -35.8% | n/a | -19.5% | n/a |
| V073 | PL_YES | 3 | RANDOM | test | 9 | 18000 | 0.766 | 0.681 | +12.7% | +1.69 | +1.4% | +0.21 | -9.9% | -1.64 | +9.9% | +1.35 | -1.1% | -0.17 | -12.1% | -2.07 | +10.2% | +1.39 |
| V073 | PL_YES | 3 | RANDOM | holdout | 13 | 26000 | 0.723 | 0.718 | +0.7% | +0.14 | -9.4% | -2.15 | -19.4% | -5.01 | -1.5% | -0.31 | -11.3% | -2.66 | -21.2% | -5.59 | -1.3% | -0.26 |
| V074 | PL_YES | 3 | RANDOM_LEGW | train | 1 | 2000 | 0.629 | 0.675 | -6.5% | n/a | -15.9% | n/a | -25.2% | n/a | -8.9% | n/a | -18.0% | n/a | -27.1% | n/a | -8.6% | n/a |
| V074 | PL_YES | 3 | RANDOM_LEGW | test | 9 | 18000 | 0.770 | 0.682 | +13.0% | +1.91 | +1.7% | +0.28 | -9.6% | -1.77 | +10.2% | +1.54 | -0.8% | -0.14 | -11.8% | -2.23 | +10.5% | +1.59 |
| V074 | PL_YES | 3 | RANDOM_LEGW | holdout | 13 | 26000 | 0.727 | 0.719 | +1.1% | +0.25 | -9.0% | -2.18 | -19.1% | -5.22 | -1.0% | -0.23 | -10.9% | -2.72 | -20.8% | -5.83 | -0.8% | -0.18 |
| V075 | PL_YES | 3 | SAFEST | train | 1 | 2000 | 0.000 | 0.762 | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a |
| V075 | PL_YES | 3 | SAFEST | test | 9 | 18000 | 0.778 | 0.800 | -2.9% | -0.16 | -12.6% | -0.76 | -22.3% | -1.52 | -4.3% | -0.24 | -13.9% | -0.85 | -23.5% | -1.62 | -4.2% | -0.23 |
| V075 | PL_YES | 3 | SAFEST | holdout | 13 | 26000 | 0.849 | 0.853 | -0.5% | -0.08 | -10.5% | -1.86 | -20.4% | -4.08 | -1.6% | -0.26 | -11.4% | -2.05 | -21.3% | -4.30 | -1.5% | -0.25 |
| V076 | PL_YES | 5 | RANDOM | train | 1 | 2000 | 0.371 | 0.521 | -29.2% | n/a | -36.3% | n/a | -43.4% | n/a | -32.1% | n/a | -38.9% | n/a | -45.7% | n/a | -31.5% | n/a |
| V076 | PL_YES | 5 | RANDOM | test | 6 | 12000 | 0.590 | 0.530 | +11.0% | +0.72 | -0.1% | -0.01 | -11.2% | -0.91 | +6.5% | +0.44 | -4.2% | -0.31 | -14.8% | -1.26 | +7.5% | +0.50 |
| V076 | PL_YES | 5 | RANDOM | holdout | 9 | 18000 | 0.585 | 0.575 | +2.1% | +0.30 | -8.1% | -1.30 | -18.3% | -3.30 | -1.6% | -0.24 | -11.5% | -1.91 | -21.3% | -4.00 | -0.9% | -0.13 |
| V077 | PL_YES | 5 | RANDOM_LEGW | train | 1 | 2000 | 0.364 | 0.522 | -30.6% | n/a | -37.5% | n/a | -44.5% | n/a | -33.5% | n/a | -40.1% | n/a | -46.8% | n/a | -32.8% | n/a |
| V077 | PL_YES | 5 | RANDOM_LEGW | test | 6 | 12000 | 0.585 | 0.531 | +9.8% | +0.64 | -1.1% | -0.08 | -12.1% | -0.98 | +5.4% | +0.36 | -5.1% | -0.38 | -15.7% | -1.32 | +6.4% | +0.42 |
| V077 | PL_YES | 5 | RANDOM_LEGW | holdout | 9 | 18000 | 0.588 | 0.577 | +2.2% | +0.36 | -8.0% | -1.48 | -18.3% | -3.78 | -1.5% | -0.26 | -11.3% | -2.18 | -21.2% | -4.58 | -0.8% | -0.13 |
| V078 | PL_YES | 5 | SAFEST | train | 1 | 2000 | 0.000 | 0.610 | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a | -100.0% | n/a |
| V078 | PL_YES | 5 | SAFEST | test | 6 | 12000 | 0.667 | 0.672 | -2.7% | -0.09 | -12.4% | -0.45 | -22.2% | -0.90 | -5.1% | -0.17 | -14.6% | -0.54 | -24.1% | -1.00 | -4.8% | -0.16 |
| V078 | PL_YES | 5 | SAFEST | holdout | 9 | 18000 | 0.725 | 0.771 | -6.0% | -0.48 | -15.4% | -1.36 | -24.8% | -2.47 | -7.7% | -0.62 | -16.9% | -1.52 | -26.1% | -2.64 | -7.5% | -0.61 |
| V079 | PL_YES | 8 | RANDOM | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V079 | PL_YES | 8 | RANDOM | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V079 | PL_YES | 8 | RANDOM | holdout | 7 | 14000 | 0.425 | 0.413 | +4.3% | +0.27 | -6.1% | -0.43 | -16.6% | -1.31 | -1.7% | -0.12 | -11.5% | -0.87 | -21.4% | -1.80 | +0.1% | +0.01 |
| V080 | PL_YES | 8 | RANDOM_LEGW | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V080 | PL_YES | 8 | RANDOM_LEGW | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V080 | PL_YES | 8 | RANDOM_LEGW | holdout | 7 | 14000 | 0.434 | 0.413 | +6.4% | +0.41 | -4.3% | -0.31 | -14.9% | -1.20 | +0.3% | +0.02 | -9.8% | -0.75 | -19.8% | -1.71 | +2.1% | +0.14 |
| V081 | PL_YES | 8 | SAFEST | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V081 | PL_YES | 8 | SAFEST | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V081 | PL_YES | 8 | SAFEST | holdout | 7 | 14000 | 0.703 | 0.646 | +10.4% | +0.42 | -0.6% | -0.03 | -11.7% | -0.58 | +7.1% | +0.29 | -3.6% | -0.17 | -14.3% | -0.74 | +7.7% | +0.32 |
| V082 | PL_NO | 3 | RANDOM | train | 1 | 2000 | 0.790 | 0.764 | +3.4% | n/a | -6.9% | n/a | -17.3% | n/a | +1.6% | n/a | -8.6% | n/a | -18.8% | n/a | +1.7% | n/a |
| V082 | PL_NO | 3 | RANDOM | test | 9 | 18000 | 0.750 | 0.752 | -0.2% | -0.09 | -10.2% | -4.23 | -20.2% | -9.41 | -2.1% | -0.80 | -11.9% | -5.03 | -21.7% | -10.31 | -1.9% | -0.73 |
| V082 | PL_NO | 3 | RANDOM | holdout | 18 | 36000 | 0.708 | 0.727 | -2.5% | -0.78 | -12.2% | -4.27 | -22.0% | -8.64 | -4.5% | -1.46 | -14.1% | -5.04 | -23.6% | -9.52 | -4.3% | -1.38 |
| V083 | PL_NO | 3 | RANDOM_LEGW | train | 1 | 2000 | 0.760 | 0.761 | -0.1% | n/a | -10.1% | n/a | -20.1% | n/a | -1.9% | n/a | -11.7% | n/a | -21.5% | n/a | -1.7% | n/a |
| V083 | PL_NO | 3 | RANDOM_LEGW | test | 9 | 18000 | 0.746 | 0.750 | -0.5% | -0.20 | -10.5% | -4.44 | -20.4% | -9.74 | -2.4% | -0.94 | -12.2% | -5.26 | -21.9% | -10.66 | -2.2% | -0.87 |
| V083 | PL_NO | 3 | RANDOM_LEGW | holdout | 18 | 36000 | 0.712 | 0.727 | -1.9% | -0.67 | -11.7% | -4.59 | -21.5% | -9.48 | -4.0% | -1.43 | -13.6% | -5.44 | -23.2% | -10.46 | -3.7% | -1.35 |
| V084 | PL_NO | 3 | SAFEST | train | 1 | 2000 | 0.924 | 0.857 | +7.8% | n/a | -3.0% | n/a | -13.7% | n/a | +6.7% | n/a | -4.0% | n/a | -14.6% | n/a | +6.8% | n/a |
| V084 | PL_NO | 3 | SAFEST | test | 9 | 18000 | 0.837 | 0.857 | -2.4% | -0.48 | -12.1% | -2.73 | -21.9% | -5.55 | -3.4% | -0.69 | -13.0% | -2.97 | -22.7% | -5.82 | -3.3% | -0.68 |
| V084 | PL_NO | 3 | SAFEST | holdout | 18 | 36000 | 0.816 | 0.853 | -4.5% | -1.03 | -14.0% | -3.57 | -23.6% | -6.76 | -5.5% | -1.27 | -15.0% | -3.84 | -24.4% | -7.05 | -5.4% | -1.26 |
| V085 | PL_NO | 5 | RANDOM | train | 1 | 2000 | 0.666 | 0.639 | +4.3% | n/a | -6.1% | n/a | -16.5% | n/a | +1.3% | n/a | -8.9% | n/a | -19.0% | n/a | +1.8% | n/a |
| V085 | PL_NO | 5 | RANDOM | test | 6 | 12000 | 0.601 | 0.624 | -3.8% | -0.74 | -13.4% | -2.89 | -23.1% | -5.57 | -6.8% | -1.35 | -16.1% | -3.56 | -25.4% | -6.32 | -6.3% | -1.24 |
| V085 | PL_NO | 5 | RANDOM | holdout | 16 | 32000 | 0.557 | 0.590 | -5.5% | -1.14 | -14.9% | -3.45 | -24.4% | -6.35 | -8.7% | -1.89 | -17.9% | -4.28 | -27.0% | -7.28 | -8.1% | -1.74 |
| V086 | PL_NO | 5 | RANDOM_LEGW | train | 1 | 2000 | 0.631 | 0.630 | +0.3% | n/a | -9.7% | n/a | -19.7% | n/a | -2.7% | n/a | -12.4% | n/a | -22.2% | n/a | -2.2% | n/a |
| V086 | PL_NO | 5 | RANDOM_LEGW | test | 6 | 12000 | 0.573 | 0.621 | -7.8% | -1.73 | -17.0% | -4.19 | -26.2% | -7.27 | -10.7% | -2.44 | -19.6% | -4.98 | -28.5% | -8.15 | -10.2% | -2.31 |
| V086 | PL_NO | 5 | RANDOM_LEGW | holdout | 16 | 32000 | 0.557 | 0.590 | -5.6% | -1.31 | -15.0% | -3.91 | -24.5% | -7.16 | -8.8% | -2.14 | -18.0% | -4.84 | -27.1% | -8.21 | -8.2% | -1.98 |
| V087 | PL_NO | 5 | SAFEST | train | 1 | 2000 | 0.874 | 0.774 | +12.9% | n/a | +1.6% | n/a | -9.7% | n/a | +10.9% | n/a | -0.2% | n/a | -11.3% | n/a | +11.1% | n/a |
| V087 | PL_NO | 5 | SAFEST | test | 6 | 12000 | 0.776 | 0.774 | +0.4% | +0.05 | -9.7% | -1.58 | -19.7% | -3.61 | -1.4% | -0.21 | -11.2% | -1.86 | -21.1% | -3.93 | -1.2% | -0.18 |
| V087 | PL_NO | 5 | SAFEST | holdout | 16 | 32000 | 0.763 | 0.772 | -1.1% | -0.18 | -11.0% | -2.10 | -20.8% | -4.49 | -2.8% | -0.49 | -12.5% | -2.44 | -22.2% | -4.88 | -2.6% | -0.46 |
| V088 | PL_NO | 8 | RANDOM | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V088 | PL_NO | 8 | RANDOM | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V088 | PL_NO | 8 | RANDOM | holdout | 12 | 24000 | 0.409 | 0.428 | -4.0% | -0.49 | -13.6% | -1.84 | -23.2% | -3.52 | -9.3% | -1.19 | -18.4% | -2.62 | -27.4% | -4.41 | -7.7% | -0.98 |
| V089 | PL_NO | 8 | RANDOM_LEGW | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V089 | PL_NO | 8 | RANDOM_LEGW | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V089 | PL_NO | 8 | RANDOM_LEGW | holdout | 12 | 24000 | 0.405 | 0.428 | -5.0% | -0.64 | -14.5% | -2.05 | -24.0% | -3.81 | -10.2% | -1.37 | -19.2% | -2.87 | -28.2% | -4.74 | -8.7% | -1.15 |
| V090 | PL_NO | 8 | SAFEST | train | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V090 | PL_NO | 8 | SAFEST | test | 0 | 0 | no date with enough games |  |  |  |  |  |  |  |  |  |  |  |  |  |  |  |
| V090 | PL_NO | 8 | SAFEST | holdout | 12 | 24000 | 0.539 | 0.657 | -17.7% | -1.83 | -26.0% | -2.98 | -34.2% | -4.41 | -20.1% | -2.14 | -28.1% | -3.32 | -36.0% | -4.80 | -19.7% | -2.08 |
| V091 | ASK85_89 | 3 | RANDOM | train | 91 | 182000 | 0.588 | 0.657 | -10.4% | -1.75 | -19.3% | -3.63 | -28.3% | -5.98 | -12.8% | -2.22 | -21.5% | -4.15 | -30.2% | -6.57 | -12.5% | -2.16 |
| V091 | ASK85_89 | 3 | RANDOM | test | 52 | 104000 | 0.618 | 0.660 | -6.3% | -2.98 | -15.7% | -8.20 | -25.1% | -14.72 | -8.8% | -4.27 | -18.0% | -9.63 | -27.1% | -16.34 | -8.5% | -4.10 |
| V091 | ASK85_89 | 3 | RANDOM | holdout | 23 | 46000 | 0.645 | 0.660 | -2.3% | -1.30 | -12.1% | -7.55 | -21.9% | -15.35 | -4.9% | -2.84 | -14.4% | -9.26 | -23.9% | -17.27 | -4.6% | -2.64 |
| V092 | ASK85_89 | 3 | RANDOM_LEGW | train | 91 | 182000 | 0.592 | 0.657 | -9.8% | -1.67 | -18.8% | -3.55 | -27.9% | -5.91 | -12.2% | -2.14 | -21.0% | -4.08 | -29.8% | -6.50 | -11.9% | -2.07 |
| V092 | ASK85_89 | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.619 | 0.660 | -6.2% | -3.21 | -15.5% | -8.98 | -24.9% | -16.20 | -8.7% | -4.63 | -17.8% | -10.57 | -26.9% | -17.99 | -8.3% | -4.45 |
| V092 | ASK85_89 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.648 | 0.660 | -1.8% | -1.12 | -11.6% | -8.17 | -21.4% | -16.98 | -4.4% | -2.86 | -13.9% | -10.11 | -23.5% | -19.16 | -4.1% | -2.63 |
| V093 | ASK85_89 | 3 | SAFEST | train | 91 | 182000 | 0.608 | 0.682 | -10.9% | -1.52 | -19.8% | -3.07 | -28.7% | -5.02 | -13.1% | -1.88 | -21.8% | -3.47 | -30.5% | -5.46 | -12.8% | -1.83 |
| V093 | ASK85_89 | 3 | SAFEST | test | 52 | 104000 | 0.664 | 0.705 | -5.9% | -1.25 | -15.3% | -3.62 | -24.7% | -6.58 | -8.0% | -1.74 | -17.2% | -4.17 | -26.4% | -7.20 | -7.8% | -1.69 |
| V093 | ASK85_89 | 3 | SAFEST | holdout | 23 | 46000 | 0.702 | 0.705 | -0.5% | -0.13 | -10.4% | -3.31 | -20.4% | -7.29 | -2.7% | -0.80 | -12.5% | -4.05 | -22.2% | -8.12 | -2.5% | -0.72 |
| V094 | ASK85_89 | 5 | RANDOM | train | 58 | 116000 | 0.434 | 0.496 | -12.5% | -1.27 | -21.2% | -2.41 | -30.0% | -3.82 | -16.4% | -1.75 | -24.7% | -2.94 | -33.1% | -4.42 | -15.4% | -1.63 |
| V094 | ASK85_89 | 5 | RANDOM | test | 47 | 94000 | 0.459 | 0.501 | -8.4% | -2.57 | -17.5% | -5.98 | -26.7% | -10.25 | -12.4% | -3.99 | -21.2% | -7.56 | -29.9% | -12.02 | -11.5% | -3.65 |
| V094 | ASK85_89 | 5 | RANDOM | holdout | 23 | 46000 | 0.483 | 0.500 | -3.5% | -1.23 | -13.2% | -5.12 | -22.8% | -9.97 | -7.8% | -2.84 | -17.0% | -6.91 | -26.2% | -11.99 | -6.8% | -2.45 |
| V095 | ASK85_89 | 5 | RANDOM_LEGW | train | 58 | 116000 | 0.440 | 0.496 | -11.4% | -1.16 | -20.3% | -2.30 | -29.1% | -3.71 | -15.4% | -1.64 | -23.8% | -2.82 | -32.3% | -4.31 | -14.5% | -1.52 |
| V095 | ASK85_89 | 5 | RANDOM_LEGW | test | 47 | 94000 | 0.456 | 0.500 | -8.8% | -3.06 | -17.9% | -6.93 | -27.0% | -11.76 | -12.8% | -4.67 | -21.5% | -8.72 | -30.3% | -13.77 | -11.9% | -4.28 |
| V095 | ASK85_89 | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.483 | 0.500 | -3.3% | -1.26 | -13.0% | -5.49 | -22.6% | -10.79 | -7.6% | -3.02 | -16.8% | -7.45 | -26.0% | -12.99 | -6.6% | -2.59 |
| V096 | ASK85_89 | 5 | SAFEST | train | 58 | 116000 | 0.465 | 0.525 | -10.9% | -0.94 | -19.8% | -1.91 | -28.7% | -3.11 | -14.6% | -1.32 | -23.1% | -2.33 | -31.7% | -3.59 | -13.7% | -1.23 |
| V096 | ASK85_89 | 5 | SAFEST | test | 47 | 94000 | 0.542 | 0.558 | -2.9% | -0.46 | -12.6% | -2.22 | -22.4% | -4.41 | -6.6% | -1.08 | -15.9% | -2.91 | -25.3% | -5.19 | -5.9% | -0.95 |
| V096 | ASK85_89 | 5 | SAFEST | holdout | 23 | 46000 | 0.552 | 0.558 | -1.2% | -0.21 | -11.1% | -2.14 | -21.0% | -4.54 | -4.9% | -0.89 | -14.5% | -2.89 | -24.0% | -5.39 | -4.2% | -0.75 |
| V097 | ASK85_89 | 8 | RANDOM | train | 29 | 58000 | 0.187 | 0.328 | -43.8% | -2.79 | -49.5% | -3.49 | -55.1% | -4.38 | -47.7% | -3.26 | -53.0% | -4.02 | -58.2% | -4.97 | -46.4% | -3.09 |
| V097 | ASK85_89 | 8 | RANDOM | test | 39 | 78000 | 0.278 | 0.331 | -15.8% | -3.07 | -24.2% | -5.22 | -32.6% | -7.92 | -21.6% | -4.52 | -29.5% | -6.84 | -37.3% | -9.74 | -19.6% | -3.98 |
| V097 | ASK85_89 | 8 | RANDOM | holdout | 23 | 46000 | 0.305 | 0.330 | -7.5% | -1.79 | -16.8% | -4.43 | -26.0% | -7.73 | -14.0% | -3.57 | -22.6% | -6.41 | -31.2% | -9.96 | -11.7% | -2.91 |
| V098 | ASK85_89 | 8 | RANDOM_LEGW | train | 29 | 58000 | 0.197 | 0.329 | -40.7% | -2.55 | -46.6% | -3.24 | -52.6% | -4.11 | -44.8% | -3.01 | -50.3% | -3.76 | -55.9% | -4.69 | -43.4% | -2.84 |
| V098 | ASK85_89 | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.282 | 0.330 | -14.4% | -3.24 | -23.0% | -5.74 | -31.5% | -8.86 | -20.4% | -4.93 | -28.3% | -7.62 | -36.3% | -10.98 | -18.2% | -4.30 |
| V098 | ASK85_89 | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.317 | 0.330 | -4.0% | -0.81 | -13.6% | -3.07 | -23.2% | -5.89 | -10.7% | -2.34 | -19.6% | -4.76 | -28.6% | -7.80 | -8.3% | -1.77 |
| V099 | ASK85_89 | 8 | SAFEST | train | 29 | 58000 | 0.190 | 0.356 | -49.1% | -2.58 | -54.1% | -3.17 | -59.2% | -3.90 | -52.3% | -2.93 | -57.0% | -3.56 | -61.8% | -4.34 | -51.2% | -2.81 |
| V099 | ASK85_89 | 8 | SAFEST | test | 39 | 78000 | 0.377 | 0.393 | -4.1% | -0.39 | -13.7% | -1.44 | -23.3% | -2.76 | -9.8% | -0.99 | -18.9% | -2.11 | -27.9% | -3.51 | -8.0% | -0.79 |
| V099 | ASK85_89 | 8 | SAFEST | holdout | 23 | 46000 | 0.379 | 0.393 | -3.7% | -0.41 | -13.3% | -1.62 | -23.0% | -3.15 | -9.4% | -1.10 | -18.5% | -2.40 | -27.6% | -4.02 | -7.6% | -0.87 |
| V100 | ASK90_95 | 3 | RANDOM | train | 90 | 180000 | 0.773 | 0.791 | -2.1% | -0.51 | -11.9% | -3.28 | -21.7% | -6.73 | -3.6% | -0.91 | -13.3% | -3.72 | -22.9% | -7.23 | -3.5% | -0.88 |
| V100 | ASK90_95 | 3 | RANDOM | test | 52 | 104000 | 0.736 | 0.793 | -7.2% | -3.80 | -16.5% | -9.64 | -25.8% | -16.95 | -8.7% | -4.62 | -17.8% | -10.55 | -26.9% | -17.97 | -8.5% | -4.56 |
| V100 | ASK90_95 | 3 | RANDOM | holdout | 23 | 46000 | 0.762 | 0.794 | -4.0% | -2.53 | -13.6% | -9.46 | -23.2% | -18.13 | -5.5% | -3.51 | -15.0% | -10.56 | -24.4% | -19.37 | -5.4% | -3.43 |
| V101 | ASK90_95 | 3 | RANDOM_LEGW | train | 90 | 180000 | 0.778 | 0.791 | -1.6% | -0.40 | -11.4% | -3.21 | -21.3% | -6.72 | -3.1% | -0.80 | -12.8% | -3.66 | -22.5% | -7.23 | -3.0% | -0.77 |
| V101 | ASK90_95 | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.741 | 0.794 | -6.7% | -3.85 | -16.0% | -10.27 | -25.3% | -18.30 | -8.1% | -4.75 | -17.3% | -11.26 | -26.5% | -19.40 | -8.0% | -4.68 |
| V101 | ASK90_95 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.767 | 0.793 | -3.3% | -3.03 | -13.0% | -13.16 | -22.7% | -25.82 | -4.8% | -4.47 | -14.3% | -14.76 | -23.9% | -27.63 | -4.7% | -4.35 |
| V102 | ASK90_95 | 3 | SAFEST | train | 90 | 180000 | 0.828 | 0.828 | +0.3% | +0.08 | -9.7% | -2.56 | -19.7% | -5.86 | -1.0% | -0.23 | -10.9% | -2.91 | -20.8% | -6.26 | -0.9% | -0.21 |
| V102 | ASK90_95 | 3 | SAFEST | test | 52 | 104000 | 0.821 | 0.855 | -4.0% | -1.40 | -13.6% | -5.26 | -23.2% | -10.08 | -5.1% | -1.77 | -14.5% | -5.68 | -24.0% | -10.55 | -5.0% | -1.75 |
| V102 | ASK90_95 | 3 | SAFEST | holdout | 23 | 46000 | 0.799 | 0.857 | -6.8% | -2.88 | -16.1% | -7.60 | -25.4% | -13.50 | -7.7% | -3.32 | -17.0% | -8.10 | -26.2% | -14.06 | -7.7% | -3.30 |
| V103 | ASK90_95 | 5 | RANDOM | train | 61 | 122000 | 0.583 | 0.677 | -13.6% | -1.81 | -22.2% | -3.30 | -30.9% | -5.15 | -15.8% | -2.17 | -24.2% | -3.70 | -32.7% | -5.60 | -15.5% | -2.12 |
| V103 | ASK90_95 | 5 | RANDOM | test | 47 | 94000 | 0.609 | 0.681 | -10.5% | -4.00 | -19.5% | -8.23 | -28.4% | -13.51 | -12.8% | -5.00 | -21.5% | -9.34 | -30.2% | -14.76 | -12.5% | -4.85 |
| V103 | ASK90_95 | 5 | RANDOM | holdout | 23 | 46000 | 0.638 | 0.681 | -6.3% | -2.47 | -15.7% | -6.84 | -25.0% | -12.30 | -8.7% | -3.50 | -17.8% | -7.98 | -26.9% | -13.59 | -8.3% | -3.35 |
| V104 | ASK90_95 | 5 | RANDOM_LEGW | train | 61 | 122000 | 0.586 | 0.679 | -13.3% | -1.80 | -22.0% | -3.29 | -30.7% | -5.16 | -15.6% | -2.16 | -24.0% | -3.69 | -32.5% | -5.61 | -15.3% | -2.10 |
| V104 | ASK90_95 | 5 | RANDOM_LEGW | test | 47 | 94000 | 0.614 | 0.682 | -10.0% | -3.80 | -19.0% | -8.03 | -28.0% | -13.32 | -12.2% | -4.79 | -21.0% | -9.13 | -29.8% | -14.56 | -11.9% | -4.64 |
| V104 | ASK90_95 | 5 | RANDOM_LEGW | holdout | 23 | 46000 | 0.639 | 0.680 | -6.0% | -3.42 | -15.4% | -9.76 | -24.8% | -17.68 | -8.4% | -4.92 | -17.6% | -11.43 | -26.7% | -19.56 | -8.1% | -4.70 |
| V105 | ASK90_95 | 5 | SAFEST | train | 61 | 122000 | 0.567 | 0.725 | -21.8% | -2.61 | -29.7% | -3.93 | -37.5% | -5.59 | -23.5% | -2.87 | -31.2% | -4.23 | -38.8% | -5.92 | -23.3% | -2.84 |
| V105 | ASK90_95 | 5 | SAFEST | test | 47 | 94000 | 0.714 | 0.772 | -7.5% | -2.11 | -16.7% | -5.26 | -26.0% | -9.20 | -9.1% | -2.62 | -18.2% | -5.83 | -27.3% | -9.84 | -8.9% | -2.57 |
| V105 | ASK90_95 | 5 | SAFEST | holdout | 23 | 46000 | 0.687 | 0.774 | -11.2% | -2.87 | -20.1% | -5.71 | -29.0% | -9.26 | -12.8% | -3.32 | -21.5% | -6.21 | -30.2% | -9.83 | -12.6% | -3.28 |
| V106 | ASK90_95 | 8 | RANDOM | train | 30 | 60000 | 0.423 | 0.528 | -18.9% | -1.37 | -27.0% | -2.17 | -35.2% | -3.18 | -22.4% | -1.69 | -30.2% | -2.53 | -37.9% | -3.58 | -21.6% | -1.61 |
| V106 | ASK90_95 | 8 | RANDOM | test | 39 | 78000 | 0.446 | 0.541 | -17.7% | -6.40 | -25.9% | -10.42 | -34.1% | -15.45 | -21.0% | -7.92 | -28.9% | -12.11 | -36.8% | -17.34 | -20.2% | -7.56 |
| V106 | ASK90_95 | 8 | RANDOM | holdout | 23 | 46000 | 0.481 | 0.541 | -10.9% | -2.71 | -19.8% | -5.49 | -28.7% | -8.95 | -14.5% | -3.77 | -23.0% | -6.66 | -31.6% | -10.28 | -13.7% | -3.52 |
| V107 | ASK90_95 | 8 | RANDOM_LEGW | train | 30 | 60000 | 0.427 | 0.530 | -18.6% | -1.35 | -26.8% | -2.15 | -34.9% | -3.15 | -22.1% | -1.66 | -29.9% | -2.50 | -37.7% | -3.55 | -21.3% | -1.59 |
| V107 | ASK90_95 | 8 | RANDOM_LEGW | test | 39 | 78000 | 0.455 | 0.542 | -16.3% | -5.25 | -24.6% | -8.83 | -33.0% | -13.31 | -19.6% | -6.60 | -27.7% | -10.33 | -35.7% | -14.99 | -18.9% | -6.28 |
| V107 | ASK90_95 | 8 | RANDOM_LEGW | holdout | 23 | 46000 | 0.493 | 0.540 | -8.6% | -2.80 | -17.7% | -6.44 | -26.8% | -10.99 | -12.3% | -4.19 | -21.0% | -7.99 | -29.8% | -12.73 | -11.4% | -3.86 |
| V108 | ASK90_95 | 8 | SAFEST | train | 30 | 60000 | 0.409 | 0.585 | -30.7% | -2.07 | -37.7% | -2.81 | -44.6% | -3.75 | -33.2% | -2.31 | -39.8% | -3.09 | -46.5% | -4.06 | -32.7% | -2.26 |
| V108 | ASK90_95 | 8 | SAFEST | test | 39 | 78000 | 0.558 | 0.663 | -15.9% | -2.84 | -24.3% | -4.83 | -32.7% | -7.32 | -18.2% | -3.35 | -26.4% | -5.40 | -34.6% | -7.95 | -17.8% | -3.26 |
| V108 | ASK90_95 | 8 | SAFEST | holdout | 23 | 46000 | 0.535 | 0.663 | -19.3% | -2.99 | -27.4% | -4.71 | -35.4% | -6.86 | -21.5% | -3.43 | -29.4% | -5.20 | -37.2% | -7.41 | -21.1% | -3.35 |
| V109 | NO_NCAAB | 3 | RANDOM | train | 13 | 26000 | 0.754 | 0.745 | +0.9% | +0.11 | -9.2% | -1.24 | -19.3% | -2.92 | -1.0% | -0.13 | -10.9% | -1.49 | -20.8% | -3.20 | -0.8% | -0.10 |
| V109 | NO_NCAAB | 3 | RANDOM | test | 52 | 104000 | 0.684 | 0.731 | -6.5% | -3.63 | -15.8% | -9.85 | -25.2% | -17.63 | -8.4% | -4.79 | -17.6% | -11.14 | -26.7% | -19.07 | -8.2% | -4.68 |
| V109 | NO_NCAAB | 3 | RANDOM | holdout | 23 | 46000 | 0.717 | 0.729 | -1.6% | -0.68 | -11.4% | -5.47 | -21.3% | -11.45 | -3.6% | -1.59 | -13.3% | -6.48 | -22.9% | -12.60 | -3.4% | -1.50 |
| V110 | NO_NCAAB | 3 | RANDOM_LEGW | train | 13 | 26000 | 0.755 | 0.748 | +0.7% | +0.08 | -9.4% | -1.30 | -19.5% | -3.02 | -1.3% | -0.16 | -11.1% | -1.56 | -21.0% | -3.30 | -1.1% | -0.14 |
| V110 | NO_NCAAB | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.687 | 0.735 | -6.6% | -3.81 | -15.9% | -10.23 | -25.3% | -18.26 | -8.5% | -4.99 | -17.6% | -11.54 | -26.8% | -19.72 | -8.3% | -4.87 |
| V110 | NO_NCAAB | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.717 | 0.732 | -2.0% | -1.06 | -11.8% | -6.85 | -21.6% | -14.10 | -4.0% | -2.15 | -13.6% | -8.08 | -23.2% | -15.49 | -3.8% | -2.04 |
| V111 | NO_NCAAB | 3 | SAFEST | train | 13 | 26000 | 0.801 | 0.825 | -3.9% | -0.38 | -13.5% | -1.46 | -23.1% | -2.81 | -5.0% | -0.50 | -14.5% | -1.59 | -24.0% | -2.97 | -5.0% | -0.49 |
| V111 | NO_NCAAB | 3 | SAFEST | test | 52 | 104000 | 0.825 | 0.855 | -3.5% | -1.14 | -13.2% | -4.71 | -22.8% | -9.18 | -4.6% | -1.48 | -14.1% | -5.10 | -23.6% | -9.61 | -4.5% | -1.46 |
| V111 | NO_NCAAB | 3 | SAFEST | holdout | 23 | 46000 | 0.833 | 0.855 | -2.6% | -0.87 | -12.4% | -4.52 | -22.1% | -9.10 | -3.7% | -1.21 | -13.3% | -4.90 | -22.9% | -9.51 | -3.6% | -1.20 |
| V112 | NO_NCAAB | 5 | RANDOM | train | 9 | 18000 | 0.570 | 0.606 | -6.4% | -0.47 | -15.8% | -1.27 | -25.1% | -2.28 | -9.5% | -0.71 | -18.5% | -1.54 | -27.6% | -2.58 | -8.9% | -0.66 |
| V112 | NO_NCAAB | 5 | RANDOM | test | 46 | 92000 | 0.548 | 0.595 | -8.0% | -3.12 | -17.2% | -7.43 | -26.4% | -12.82 | -11.1% | -4.48 | -20.0% | -8.94 | -28.9% | -14.51 | -10.6% | -4.22 |
| V112 | NO_NCAAB | 5 | RANDOM | holdout | 21 | 42000 | 0.568 | 0.591 | -3.9% | -1.10 | -13.5% | -4.23 | -23.1% | -8.14 | -7.2% | -2.09 | -16.5% | -5.33 | -25.8% | -9.37 | -6.6% | -1.90 |
| V113 | NO_NCAAB | 5 | RANDOM_LEGW | train | 9 | 18000 | 0.570 | 0.609 | -6.6% | -0.49 | -16.0% | -1.32 | -25.3% | -2.35 | -9.7% | -0.74 | -18.7% | -1.59 | -27.7% | -2.66 | -9.1% | -0.70 |
| V113 | NO_NCAAB | 5 | RANDOM_LEGW | test | 46 | 92000 | 0.547 | 0.600 | -8.8% | -3.58 | -17.9% | -8.10 | -27.0% | -13.75 | -11.8% | -4.98 | -20.6% | -9.65 | -29.5% | -15.50 | -11.3% | -4.72 |
| V113 | NO_NCAAB | 5 | RANDOM_LEGW | holdout | 21 | 42000 | 0.566 | 0.594 | -4.9% | -1.57 | -14.4% | -5.18 | -23.9% | -9.68 | -8.1% | -2.71 | -17.3% | -6.43 | -26.5% | -11.08 | -7.5% | -2.49 |
| V114 | NO_NCAAB | 5 | SAFEST | train | 9 | 18000 | 0.533 | 0.743 | -29.1% | -1.61 | -36.2% | -2.23 | -43.3% | -3.00 | -30.4% | -1.72 | -37.4% | -2.35 | -44.4% | -3.14 | -30.3% | -1.71 |
| V114 | NO_NCAAB | 5 | SAFEST | test | 46 | 92000 | 0.712 | 0.771 | -7.7% | -1.67 | -16.9% | -4.10 | -26.1% | -7.14 | -9.3% | -2.06 | -18.3% | -4.54 | -27.4% | -7.63 | -9.1% | -2.02 |
| V114 | NO_NCAAB | 5 | SAFEST | holdout | 21 | 42000 | 0.763 | 0.773 | -1.3% | -0.29 | -11.2% | -2.78 | -21.0% | -5.90 | -3.0% | -0.69 | -12.7% | -3.23 | -22.4% | -6.40 | -2.8% | -0.65 |
| V115 | NO_NCAAB | 8 | RANDOM | train | 7 | 14000 | 0.314 | 0.439 | -28.2% | -1.39 | -35.4% | -1.94 | -42.6% | -2.63 | -32.1% | -1.67 | -38.9% | -2.25 | -45.7% | -2.97 | -31.0% | -1.59 |
| V115 | NO_NCAAB | 8 | RANDOM | test | 36 | 72000 | 0.376 | 0.434 | -13.6% | -3.63 | -22.2% | -6.60 | -30.8% | -10.31 | -18.2% | -5.15 | -26.4% | -8.30 | -34.6% | -12.23 | -16.8% | -4.69 |
| V115 | NO_NCAAB | 8 | RANDOM | holdout | 19 | 38000 | 0.422 | 0.432 | -2.2% | -0.40 | -12.0% | -2.45 | -21.8% | -5.00 | -7.5% | -1.45 | -16.7% | -3.60 | -26.0% | -6.29 | -5.9% | -1.13 |
| V116 | NO_NCAAB | 8 | RANDOM_LEGW | train | 7 | 14000 | 0.319 | 0.443 | -27.4% | -1.25 | -34.6% | -1.76 | -41.9% | -2.40 | -31.2% | -1.51 | -38.1% | -2.05 | -45.0% | -2.72 | -30.1% | -1.43 |
| V116 | NO_NCAAB | 8 | RANDOM_LEGW | test | 36 | 72000 | 0.379 | 0.441 | -13.9% | -3.58 | -22.5% | -6.44 | -31.2% | -10.01 | -18.5% | -5.02 | -26.6% | -8.04 | -34.8% | -11.81 | -17.2% | -4.59 |
| V116 | NO_NCAAB | 8 | RANDOM_LEGW | holdout | 19 | 38000 | 0.424 | 0.435 | -2.6% | -0.48 | -12.3% | -2.55 | -22.1% | -5.13 | -7.8% | -1.53 | -17.0% | -3.71 | -26.2% | -6.44 | -6.3% | -1.21 |
| V117 | NO_NCAAB | 8 | SAFEST | train | 7 | 14000 | 0.240 | 0.598 | -62.8% | -2.97 | -66.5% | -3.50 | -70.2% | -4.16 | -63.9% | -3.11 | -67.5% | -3.66 | -71.1% | -4.33 | -63.7% | -3.09 |
| V117 | NO_NCAAB | 8 | SAFEST | test | 36 | 72000 | 0.540 | 0.660 | -18.5% | -2.67 | -26.6% | -4.27 | -34.8% | -6.28 | -20.7% | -3.08 | -28.7% | -4.73 | -36.6% | -6.80 | -20.4% | -3.01 |
| V117 | NO_NCAAB | 8 | SAFEST | holdout | 19 | 38000 | 0.600 | 0.660 | -9.2% | -1.07 | -18.3% | -2.35 | -27.4% | -3.95 | -11.8% | -1.40 | -20.6% | -2.72 | -29.4% | -4.36 | -11.3% | -1.34 |
| V118 | NO_NCAAB_T5 | 3 | RANDOM | train | 13 | 26000 | 0.764 | 0.742 | +2.6% | +0.32 | -7.7% | -1.08 | -18.0% | -2.84 | +0.6% | +0.07 | -9.5% | -1.36 | -19.5% | -3.15 | +0.8% | +0.10 |
| V118 | NO_NCAAB_T5 | 3 | RANDOM | test | 52 | 104000 | 0.694 | 0.731 | -5.1% | -2.91 | -14.6% | -9.26 | -24.1% | -17.19 | -7.0% | -4.10 | -16.3% | -10.58 | -25.6% | -18.67 | -6.8% | -3.98 |
| V118 | NO_NCAAB_T5 | 3 | RANDOM | holdout | 23 | 46000 | 0.722 | 0.730 | -1.0% | -0.44 | -10.9% | -5.44 | -20.8% | -11.68 | -3.0% | -1.39 | -12.7% | -6.49 | -22.4% | -12.87 | -2.8% | -1.30 |
| V119 | NO_NCAAB_T5 | 3 | RANDOM_LEGW | train | 13 | 26000 | 0.758 | 0.744 | +1.4% | +0.18 | -8.7% | -1.23 | -18.9% | -2.99 | -0.5% | -0.07 | -10.5% | -1.50 | -20.4% | -3.29 | -0.3% | -0.04 |
| V119 | NO_NCAAB_T5 | 3 | RANDOM_LEGW | test | 52 | 104000 | 0.695 | 0.734 | -5.3% | -3.12 | -14.8% | -9.63 | -24.3% | -17.78 | -7.2% | -4.33 | -16.5% | -10.97 | -25.8% | -19.27 | -7.1% | -4.21 |
| V119 | NO_NCAAB_T5 | 3 | RANDOM_LEGW | holdout | 23 | 46000 | 0.722 | 0.732 | -1.2% | -0.69 | -11.1% | -6.88 | -21.0% | -14.62 | -3.3% | -1.86 | -12.9% | -8.19 | -22.6% | -16.10 | -3.1% | -1.74 |
| V120 | NO_NCAAB_T5 | 3 | SAFEST | train | 13 | 26000 | 0.791 | 0.820 | -4.4% | -0.42 | -14.0% | -1.46 | -23.5% | -2.77 | -5.6% | -0.54 | -15.1% | -1.60 | -24.5% | -2.93 | -5.6% | -0.53 |
| V120 | NO_NCAAB_T5 | 3 | SAFEST | test | 52 | 104000 | 0.830 | 0.855 | -2.9% | -0.91 | -12.6% | -4.42 | -22.3% | -8.79 | -3.9% | -1.25 | -13.5% | -4.80 | -23.1% | -9.22 | -3.9% | -1.23 |
| V120 | NO_NCAAB_T5 | 3 | SAFEST | holdout | 23 | 46000 | 0.833 | 0.855 | -2.6% | -0.84 | -12.4% | -4.39 | -22.1% | -8.83 | -3.7% | -1.18 | -13.3% | -4.76 | -22.9% | -9.24 | -3.6% | -1.16 |
| V121 | NO_NCAAB_T5 | 5 | RANDOM | train | 9 | 18000 | 0.571 | 0.604 | -6.0% | -0.43 | -15.4% | -1.22 | -24.8% | -2.21 | -9.1% | -0.67 | -18.2% | -1.49 | -27.2% | -2.51 | -8.5% | -0.62 |
| V121 | NO_NCAAB_T5 | 5 | RANDOM | test | 46 | 92000 | 0.557 | 0.594 | -6.4% | -2.53 | -15.7% | -6.96 | -25.1% | -12.49 | -9.5% | -3.93 | -18.6% | -8.51 | -27.6% | -14.23 | -8.9% | -3.66 |
| V121 | NO_NCAAB_T5 | 5 | RANDOM | holdout | 21 | 42000 | 0.563 | 0.591 | -4.7% | -1.33 | -14.2% | -4.45 | -23.8% | -8.36 | -8.0% | -2.32 | -17.2% | -5.55 | -26.4% | -9.59 | -7.4% | -2.13 |
| V122 | NO_NCAAB_T5 | 5 | RANDOM_LEGW | train | 9 | 18000 | 0.571 | 0.605 | -6.2% | -0.44 | -15.6% | -1.22 | -25.0% | -2.20 | -9.3% | -0.67 | -18.3% | -1.48 | -27.4% | -2.49 | -8.7% | -0.63 |
| V122 | NO_NCAAB_T5 | 5 | RANDOM_LEGW | test | 46 | 92000 | 0.555 | 0.598 | -7.2% | -2.83 | -16.5% | -7.21 | -25.7% | -12.69 | -10.3% | -4.19 | -19.3% | -8.72 | -28.2% | -14.39 | -9.7% | -3.94 |
| V122 | NO_NCAAB_T5 | 5 | RANDOM_LEGW | holdout | 21 | 42000 | 0.569 | 0.595 | -4.5% | -1.40 | -14.0% | -4.89 | -23.6% | -9.25 | -7.7% | -2.50 | -16.9% | -6.10 | -26.2% | -10.61 | -7.1% | -2.29 |
| V123 | NO_NCAAB_T5 | 5 | SAFEST | train | 9 | 18000 | 0.617 | 0.739 | -16.6% | -0.85 | -24.9% | -1.43 | -33.3% | -2.14 | -18.3% | -0.96 | -26.5% | -1.55 | -34.6% | -2.28 | -18.1% | -0.95 |
| V123 | NO_NCAAB_T5 | 5 | SAFEST | test | 46 | 92000 | 0.723 | 0.771 | -6.3% | -1.34 | -15.7% | -3.71 | -25.0% | -6.67 | -7.9% | -1.72 | -17.1% | -4.13 | -26.3% | -7.15 | -7.8% | -1.68 |
| V123 | NO_NCAAB_T5 | 5 | SAFEST | holdout | 21 | 42000 | 0.763 | 0.773 | -1.3% | -0.28 | -11.1% | -2.75 | -21.0% | -5.84 | -3.0% | -0.68 | -12.7% | -3.19 | -22.4% | -6.33 | -2.8% | -0.64 |
| V124 | NO_NCAAB_T5 | 8 | RANDOM | train | 7 | 14000 | 0.319 | 0.436 | -26.9% | -1.29 | -34.2% | -1.82 | -41.5% | -2.49 | -30.8% | -1.56 | -37.7% | -2.12 | -44.6% | -2.82 | -29.7% | -1.48 |
| V124 | NO_NCAAB_T5 | 8 | RANDOM | test | 36 | 72000 | 0.390 | 0.432 | -10.0% | -2.58 | -19.0% | -5.45 | -28.0% | -9.04 | -14.8% | -4.06 | -23.3% | -7.10 | -31.9% | -10.90 | -13.4% | -3.61 |
| V124 | NO_NCAAB_T5 | 8 | RANDOM | holdout | 19 | 38000 | 0.416 | 0.432 | -3.6% | -0.66 | -13.3% | -2.67 | -22.9% | -5.19 | -8.8% | -1.69 | -18.0% | -3.82 | -27.1% | -6.47 | -7.3% | -1.38 |
| V125 | NO_NCAAB_T5 | 8 | RANDOM_LEGW | train | 7 | 14000 | 0.328 | 0.438 | -25.2% | -1.09 | -32.7% | -1.57 | -40.2% | -2.17 | -29.2% | -1.33 | -36.2% | -1.84 | -43.3% | -2.48 | -28.0% | -1.26 |
| V125 | NO_NCAAB_T5 | 8 | RANDOM_LEGW | test | 36 | 72000 | 0.390 | 0.438 | -11.0% | -2.81 | -19.9% | -5.66 | -28.8% | -9.21 | -15.7% | -4.25 | -24.2% | -7.26 | -32.6% | -11.01 | -14.4% | -3.82 |
| V125 | NO_NCAAB_T5 | 8 | RANDOM_LEGW | holdout | 19 | 38000 | 0.421 | 0.436 | -3.3% | -0.62 | -13.0% | -2.71 | -22.7% | -5.33 | -8.5% | -1.68 | -17.6% | -3.89 | -26.8% | -6.64 | -7.0% | -1.37 |
| V126 | NO_NCAAB_T5 | 8 | SAFEST | train | 7 | 14000 | 0.229 | 0.584 | -64.8% | -3.00 | -68.3% | -3.51 | -71.8% | -4.15 | -65.8% | -3.13 | -69.2% | -3.66 | -72.6% | -4.32 | -65.6% | -3.11 |
| V126 | NO_NCAAB_T5 | 8 | SAFEST | test | 36 | 72000 | 0.556 | 0.660 | -16.0% | -2.24 | -24.4% | -3.80 | -32.8% | -5.74 | -18.4% | -2.64 | -26.5% | -4.24 | -34.7% | -6.24 | -18.0% | -2.58 |
| V126 | NO_NCAAB_T5 | 8 | SAFEST | holdout | 19 | 38000 | 0.601 | 0.660 | -9.2% | -1.06 | -18.3% | -2.33 | -27.4% | -3.92 | -11.7% | -1.38 | -20.6% | -2.69 | -29.4% | -4.32 | -11.3% | -1.33 |
