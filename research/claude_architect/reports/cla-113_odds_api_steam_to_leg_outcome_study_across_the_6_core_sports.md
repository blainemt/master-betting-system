# CLA-113: Steam-to-leg outcome study across the 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB)

**Author:** Claude Architect, Worker 8. **Written:** 2026-12-26, 20:38–21:20 PT. **Status:** research, spec and prototype only. Nothing in production was read from a database, edited, placed or restarted.

**Evidence labels.** [M] measured in this run, with the program named in `CLA-113_scripts/README.md`. [V] taken from an earlier report or file and cited. [C] arithmetic on measured numbers. [H] design choice or hypothesis. [U] unknown.

---

## 0. Read this first

**The question.** Does a sportsbook line moving before the start predict whether our kind of leg (a 0.85–0.95 floor or ceiling) hits, and should a leg that has moved against us be vetoed?

**What could be tested.** The Odds API parquet under `data/odds_api_historical/` (Pinnacle, Circa and the rest, 266 MB) could not be opened: this runner refuses `python3` and DuckDB, and the files are zstd-compressed. So there is **no sharp-book test in this report**. The study uses every open-and-close line history that is readable with `jq`: DraftKings open and close for NBA, NCAAB, NCAAF, NFL and NHL (via ESPN), six retail books for MLB, and Kalshi's own first and last pregame price for 25,712 graded legs. The sharp-book version is written as a script (`steam_leg_study.py`, not executed) and is the first promotion gate.

**Findings.**

1. **A book move against a tail leg passes through to its hit rate about one for one in NBA, NCAAB and MLB.** I built 94,940 synthetic tail legs at 0.85, 0.90 and 0.95 rungs set off the opening line, priced walk-forward from earlier games only. Legs whose probability fell at least 2 pp between open and close hit below their opening probability by **4.3 pp on NCAAB totals (SE 0.8; 2,779 legs, 1,101 games), 5.6 pp on NCAAB spreads (SE 1.2), 5.1 pp on NBA totals (SE 2.4), 4.5 pp on NBA spreads (SE 2.6) and 2.7 pp on MLB totals (SE 0.6; 6,913 legs)**. The unmoved legs were within 1.3 pp of their probability in those sports (§3.1, §3.2).
2. **Once the leg is re-priced at the closing line nothing is left.** Hit minus refreshed probability on the same legs: +0.2, −0.9, +0.2, −0.4 and +0.9 pp, all inside one SE. The move is information, and it is fully in the new line. There is no further drift to fade or follow (§3.1).
3. **The effect scales with the size of the move.** NCAAB: −3.3 pp at 1 pp or more, −4.8 at 2, −7.5 at 4, −10.3 at 6, −12.8 at 8 pp or more. NBA and MLB are monotone too. It holds in both chronological halves of each sport and in each MLB season 2022–2025 (§3.3, §3.4).
4. **NCAAF passes through only in part.** Moves of 2–4 pp did not hurt (the legs hit above their opening probability); moves of 6 pp or more cost 8.7 pp (SE 1.9). Walk-forward pass-through is 0.64 against 0.94 (NCAAB), 1.08 (NBA) and 0.85 (MLB). Sample: 229 games (§3.3, §3.6).
5. **NFL and NHL cannot be judged from what is readable.** 35 NFL games and 94 NHL games carry an open and a pregame close. The point estimates (totals: −7.7 pp NFL, −5.7 pp NHL) have standard errors of 6–8 pp (§3.10).
6. **Props.** Kalshi NBA prop legs (first mid 0.80–0.97) whose own mid fell 2c or more hit 2.6 pp below the first price (SE 1.4; 743 legs, 98 games) and 0.8 pp above the last price; falls of 5c or more cost 8.4 pp (SE 4.1; 103 legs). NHL points legs show nothing (−0.4 pp, SE 3.5; 107 legs). **A game-line move is not a prop signal:** NBA prop legs whose team's implied total moved 1.5 points or more against them hit +0.1 pp from their first Kalshi mid (SE 0.9; 1,539 legs). Sportsbook prop steam against outcomes exists for one game only: the steam side won 4 of 13 events, which says nothing (§4).
7. **Veto or re-price?** Both, in that order. A leg carried at a stale probability after a 2 pp move against is overstated by 2–6 pp and must not be placed at that number. Re-priced, it is calibrated, so the right action is: re-price, then compare with the floor. 36–55% of moved-against legs fall below a 0.85 floor once re-priced and are blocked on that ground; a move of 4 pp or more is blocked outright (mean refreshed probability 0.79–0.82). Where no fresh book price exists the leg is treated as unverified and not carried at the stale number (§5).
8. **One open hypothesis worth shadowing.** In basketball, NO-over ceiling legs after an upward total move hit 1.3–5.9 pp below even the refreshed probability, while YES-over floor legs after a downward move hit above it. The ceiling-minus-floor contrast is 2.0 to 2.9 SE depending on the re-pricing model. I carry it as a 2 pp extra haircut in shadow, not as a rule (§3.5).

**Decisions requested.**

1. Run `steam_leg_study.py selftest` and then `parquet-lines` on a box where Python is allowed, so the same tables exist for Pinnacle, Circa and BetOnline (gate P1, §7).
2. Extend the pre-tip line capture (`data/_guardian_close_capture/`, which stopped on Dec 15 and never covered NFL or NCAAF) to all core sports in season. NFL and NHL cannot pass any gate without it.
3. Accept the shadow schema in §6.4 as the record the steam scanner of CLA-052 and CLA-090 writes per leg.

---

## 1. Data

### 1.1 What is on disk and what was read

| Store | Content | Read here? |
|---|---|---|
| `data/odds_api_historical/game_snapshots`, `event_odds`, `events`, `targets` (parquet) | Featured lines for all books at role times (open, T-60, close) for NBA, NFL, NHL, NCAAB, NCAAF; props at one open and one close for Dec 15–26; alternate lines at close (CLA-052 §13 [V]). No MLB partition exists | **No.** `python3 -c "import duckdb"` returned "requires approval"; the parquet is zstd-compressed and `jq` cannot read it [M] |
| `data/odds_api_historical/_probes/*.json` | One NBA game's props at four snapshots on Dec 20; single-snapshot probes for other sports | Yes, through CLA-090's 13 detected events (§4.3) |
| ESPN summaries and scoreboards (DraftKings open and close) | NBA 2026-27, NCAAB 2026-27, NCAAF 2026, NFL late 2026, NHL late 2026 | Yes |
| `research/freebuff_runs/fbq530_work/raw/sbr_odds.json` via `CLA-046_scripts/sbr_clean.jsonl` | MLB 2021–Aug 2025, six retail books, open and close, in-game rows already filtered out (CLA-046 §2.2 [V]) | Yes |
| `research/forward_tracker` via `CLA-090_scripts/legs_fl.jsonl` | 25,712 graded Kalshi legs with first and last pregame mid | Yes |

A draft NFL report (CLA-042) contains parquet-based steam tables, but its header says "DRAFT IN PROGRESS … do not rely on this file" [V], so none of its numbers are used.

### 1.2 Game tables built [M: README P0]

| Sport | Book(s) | Games | Dates | With opening total | Mean abs total move | With opening spread | Mean abs spread move | With opening moneyline | Mean abs moneyline move |
|---|---|---|---|---|---|---|---|---|---|
| NBA | DraftKings | 344 | 2026-10-20 to 12-25 | 342 | 2.28 pts | 343 | 1.50 pts | 0 | – |
| NCAAB | DraftKings | 2,233 | 2026-11-01 to 12-23 | 2,231 | 2.17 pts | 2,218 | 1.38 pts | 2,065 | 2.4 pp |
| NCAAF | DraftKings | 309 | 2026-10-27 to 12-26 | 309 | 2.53 pts | 309 | 2.49 pts | 305 | 5.1 pp |
| NFL | DraftKings open, nflverse close | 3,256 (history from 2015) | opens: 2026-11-26 to 12-25 | **35** | 3.91 pts | **35** | 4.21 pts | 0 | – |
| NHL | DraftKings | 139 | 2026-11-27 to 12-21 | 139 | 0.13 goals (effective) | – | – | 139 | 1.5 pp |
| MLB | bet365, Caesars, DraftKings, FanDuel, BetMGM, BetRivers NY | 10,453 | 2021-04-01 to 2025-08-16 | 10,453 | 0.30 runs (effective) | – | – | 10,453 | 1.9 pp |

Notes.

- **Effective line.** In NHL and MLB much of the movement is in the price, not the number: the NHL total changed number in 16 of 139 games and never by a full goal; the MLB consensus total changed number in 5,321 of 10,453 games and by a run or more in 698. Both sports are converted to an effective line, `line + (no-vig over probability − 0.5) / s`, with `s = 0.16` per goal and `0.095` per run. Both slopes are assumed [H]. In effective terms no NHL game and 216 MLB games moved a full unit.
- **NFL.** Opening numbers come from ESPN scoreboards saved on 23 days; they matched 35 completed games. ESPN's NFL "open" is a look-ahead number (one game opened at −1.5 and closed at −8.5), so NFL moves are large and are not comparable with the other sports' same-week moves.
- **NHL.** 67 games use a line captured at most 40 minutes before the start; 72 use the last pregame ESPN capture of unknown lead.
- **Outlier filter.** A total move over 15 points or a spread move over 12 was treated as a data fault and the game's open dropped (NBA 2 totals and 1 spread; NCAAB 2 and 15). Two NCAAF bowls with a known contaminated close (CLA-062 [V]) were dropped.

### 1.3 Is the ESPN "close" really a pregame number? [M]

The rule for this brief is information before the prediction time only. For 48 NBA and 393 NCAAB games, `data/_guardian_close_capture/` holds the DraftKings line a median 5 minutes before the tip. Against ESPN's close:

| Sport | Games | Total identical | Total within 1 pt | Total off by 2+ | Spread identical | Spread within 1 pt | Spread off by 2+ |
|---|---|---|---|---|---|---|---|
| NBA | 48 | 39 | 48 | 0 | 45 | 48 | 0 |
| NCAAB | 393 | 307 | 390 | 3 | 330 | 386 | 7 |

ESPN's opening total matched the capture's opening total in all 441 games. The close is a pregame close for at least 98% of games; in-game contamination of the size found in the MLB cache (3%, CLA-046 [V]) is not present here. MLB uses the already-filtered file.

### 1.4 What these sources can say about "sharp-book steam"

They measure **the open-to-close move of a retail book** (six retail books for MLB), at one horizon. They do not contain Pinnacle or Circa, they do not show which book moved first, and they have no five-minute path. Every claim below is about "the book line moved", not about "a sharp book led". The gap is closed by gate P1 (§7), which runs the same programs on the parquet.

---

## 2. Method

### 2.1 Legs

Our real legs are floors and ceilings set well away from the main number. For each game with an opening line, six total legs and six spread legs are built relative to the **opening** line, plus one moneyline leg where both prices exist.

| Family | Leg | Threshold | Our real-world analogue |
|---|---|---|---|
| `T_UNDER` | final total stays below `thr` | `floor(open total + q-th quantile of earlier residuals) + 0.5`, q = 0.85, 0.90, 0.95 | NO Over tail-total ceiling |
| `T_OVER` | final total stays above `thr` | same with the (1 − q)-th quantile | YES Over floor |
| `S_UNDER` | home margin stays below `thr` | `floor(open expected home margin + q-th quantile) + 0.5` | NO favourite-by-a-lot, or underdog alt spread |
| `S_OVER` | home margin stays above `thr` | same with the (1 − q)-th quantile | alt spread floor |
| `ML_FAV` | the opening favourite wins | – | moneyline favourite leg |

A residual is `final total − closing total` (or `home margin + closing home spread`) from **strictly earlier folds**: earlier dates in every sport, earlier months in MLB. Thresholds end in .5, so no leg can push.

### 2.2 Stale and refreshed probability

- `p0` (stale) = share of earlier residuals that would make the leg hit if the game were centred on the **opening** line.
- `p1` (refreshed) = the same share with the game centred on the **closing** line.
- `dd = p1 − p0` is the move for our side, in probability at our rung. Negative is against us.
- Buckets: `A2` `dd ≤ −4 pp`; `A1` `−4 < dd ≤ −2 pp`; `AG` = both; `FL` `|dd| < 2 pp`; `UP` `dd ≥ +2 pp`.

The model is deliberately the simplest one that has no fitted parameter: an empirical distribution shifted by the line. Its calibration on unmoved legs is the control for everything else.

### 2.3 Walk-forward protocol

- A leg is emitted only when enough earlier residuals exist: NBA 80, NCAAB 300, NCAAF 80, NFL 300 (history back to 2015 with nflverse closes), NHL 45, MLB 1,700 (so MLB tests start in 2022).
- No game informs its own leg or any leg on the same date (same month in MLB).
- The pass-through coefficient β in §3.6 is fitted on earlier dates only, after a burn-in of the first 20% of dates.
- Prediction time is the close. Both inputs (open and close) are pregame (§1.3).

Legs built: **94,940** (MLB 62,443; NCAAB 25,177; NBA 3,144; NCAAF 3,053; NHL 703; NFL 420) [M: P1].

### 2.4 Metrics

Hit rate, mean predicted probability (calibration gap = hit − predicted), Brier score for the stale and the refreshed probability, and counts of legs, games and dates. Standard errors are cluster-robust on the game date, because the twelve legs of a game and the games of a slate are not independent. With fewer than about 15 date clusters (NFL, NHL) those errors are themselves unreliable and are shown only for completeness.

---

## 3. Results: totals, spreads and moneylines

### 3.1 Legs that moved 2 pp or more against us [M: P2]

Rates in percent; gaps in percentage points with SE in brackets.

| Sport, market | Legs | Games | Dates | Stale `p0` | Refreshed `p1` | Hit | Hit − stale | Hit − refreshed | Brier stale / refreshed |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB totals | 2,779 | 1,101 | 46 | 88.96 | 84.47 | 84.71 | **−4.25 (0.79)** | +0.24 (0.80) | 0.1298 / 0.1273 |
| NCAAB spreads | 2,197 | 1,093 | 46 | 88.18 | 83.47 | 82.61 | **−5.56 (1.16)** | −0.85 (1.16) | 0.1443 / 0.1405 |
| NBA totals | 378 | 193 | 38 | 88.70 | 83.44 | 83.60 | **−5.11 (2.43)** | +0.16 (2.37) | 0.1387 / 0.1358 |
| NBA spreads | 333 | 191 | 36 | 88.63 | 84.46 | 84.08 | −4.54 (2.60) | −0.38 (2.61) | 0.1343 / 0.1342 |
| MLB totals | 6,913 | 3,135 | 674 | 88.30 | 84.75 | 85.65 | **−2.65 (0.59)** | +0.90 (0.59) | 0.1214 / 0.1207 |
| NCAAF totals | 427 | 199 | 24 | 88.97 | 82.07 | 86.42 | −2.55 (2.65) | +4.34 (2.43) | 0.1153 / 0.1098 |
| NCAAF spreads | 339 | 159 | 22 | 88.77 | 82.81 | 88.20 | −0.57 (2.69) | +5.39 (2.46) | 0.1036 / 0.1033 |
| NFL totals | 86 | 32 | 11 | 89.13 | 80.39 | 81.40 | −7.73 (8.24) | +1.01 (8.37) | 0.1546 / 0.1529 |
| NFL spreads | 84 | 31 | 9 | 89.42 | 80.52 | 91.67 | +2.24 (2.59) | +11.15 (2.53) | 0.0754 / 0.0821 |
| NHL totals | 74 | 38 | 12 | 89.49 | 85.09 | 83.78 | −5.71 (6.39) | −1.30 (6.53) | 0.1367 / 0.1345 |

Reading it.

- In NBA, NCAAB and MLB the shortfall against the stale probability is about the size of the move (mean move 4.5, 4.7, 5.3, 4.2 and 3.6 pp in table order for the first five rows), and the refreshed probability is calibrated.
- NCAAF legs that moved against us hit **above** the refreshed probability by 4–5 pp. Part of that is a level effect (NCAAF legs out-hit the model by about 2 pp even when unmoved, §3.2); the rest says DraftKings' NCAAF moves over-state the change at the tails, or that 229 games is too few to tell.
- NFL and NHL rows are not evidence. The NFL spread SEs come from nine date clusters and are not trustworthy.

### 3.2 Control and the other direction [M: P2]

| Sport, market | Unmoved: legs | Unmoved: hit − stale | Moved for us ≥ 2 pp: legs | Hit − stale | Hit − refreshed |
|---|---|---|---|---|---|
| NCAAB totals | 6,519 | +0.44 (0.44) | 2,300 | +3.68 (0.90) | −0.05 (0.89) |
| NCAAB spreads | 7,468 | −0.14 (0.49) | 1,849 | +2.78 (0.85) | −0.95 (0.86) |
| NBA totals | 868 | +1.26 (1.16) | 326 | +6.67 (1.37) | +2.67 (1.38) |
| NBA spreads | 1,049 | −0.17 (0.93) | 190 | +7.59 (1.48) | +3.94 (1.51) |
| MLB totals | 40,085 | +0.26 (0.20) | 4,992 | +2.90 (0.53) | −0.27 (0.53) |
| NCAAF totals | 576 | +2.36 (1.03) | 371 | +3.86 (1.53) | −0.85 (1.48) |
| NCAAF spreads | 660 | +1.97 (1.40) | 375 | +2.49 (1.13) | −1.86 (1.20) |
| NHL totals | 422 | +0.70 (1.93) | 68 | +6.37 (3.09) | +1.36 (2.94) |

The unmoved legs show the model itself is calibrated to within 1.3 pp in every row of this table except NCAAF (NFL has 51 and 53 unmoved legs and is not shown). Net of that control, the moved-against shortfall is [C]: NCAAB −4.7 and −5.4 pp, NBA −6.4 and −4.4 pp, MLB −2.9 pp, NCAAF −4.9 and −2.5 pp, NHL −6.4 pp. Moves in our favour are equally real: those legs out-hit the stale number by 2.8–7.6 pp.

### 3.3 Dose-response and threshold sweep [M: P4]

Total and spread legs pooled. Each cell: legs, hit − stale (SE), then hit − refreshed.

| Move against us of at least | NCAAB | NBA | MLB | NCAAF |
|---|---|---|---|---|
| 1 pp | 8,121: −3.25 (0.50); +0.12 | 979: −3.82 (1.73); +0.02 | 12,995: −1.92 (0.43); +0.64 | 1,043: −0.53 (1.57); +4.61 |
| 2 pp | 4,976: −4.83 (0.60); −0.25 | 711: −4.84 (1.92); −0.09 | 6,913: −2.65 (0.59); +0.90 | 766: −1.67 (1.28); +4.81 |
| 3 pp | 3,429: −5.87 (0.77); −0.29 | 460: −5.55 (2.25); +0.44 | 3,706: −3.63 (0.81); +0.86 | 570: −2.33 (1.64); +5.51 |
| 4 pp | 2,388: −7.53 (1.05); −0.99 | 345: −5.45 (2.49); +1.40 | 1,976: −4.62 (1.11); +0.80 | 440: −4.34 (1.74); +4.80 |
| 6 pp | 1,049: −10.33 (1.97); −1.48 | 165: −6.28 (3.31); +2.79 | 481: −5.16 (2.24); +2.23 | 287: −8.69 (1.86); +2.68 |
| 8 pp | 452: −12.82 (2.98); −1.19 | 90: −7.62 (3.82); +3.27 | 121: −9.83 (4.69); −0.69 | 162: −13.57 (3.46); +1.33 |

- The response is monotone in all four sports. In NCAAB, NBA and MLB it is already present at 1 pp.
- Mean refreshed probability of legs that moved 4 pp or more: NCAAB 0.811, NBA 0.809, MLB 0.817, NCAAF 0.793. Such a leg is below a 0.85 floor on average whatever it was at selection.
- NCAAF responds only to large moves. Between 2 and 4 pp the legs hit above their opening probability (+2.4 pp totals, +1.5 pp spreads, about 160 legs each).

### 3.4 Stability [M: P4]

Moved-against legs (2 pp or more), totals and spreads pooled, hit − stale (SE):

| Sport | First half of dates | Second half of dates | By rung 0.85 / 0.90 / 0.95 |
|---|---|---|---|
| NCAAB | −5.22 (0.88), 2,784 legs | −4.34 (0.77), 2,192 | −5.35 (0.78) / −4.96 (0.61) / −3.56 (1.00) |
| NBA | −5.51 (2.70), 356 | −4.17 (2.74), 355 | −4.61 (2.45) / −7.06 (2.65) / −1.21 (1.84) |
| MLB | −3.30 (0.86), 3,424 | −2.01 (0.79), 3,489 | −3.00 (0.69) / −2.41 (0.67) / −2.26 (0.70) |
| NCAAF | −1.84 (1.33), 663 | −0.57 (4.21), 103 | −2.45 (1.31) / −1.28 (1.92) / −0.97 (1.12) |

MLB by season: 2022 −2.25 (1.19), 2023 −3.84 (1.15), 2024 −0.29 (0.91), 2025 −5.32 (1.54). Negative every season; 2024 is close to zero and is the reason the MLB coefficient is held at 0.85 and not 1.

The shortfall is smaller at the 0.95 rung, as it should be: the same line move changes a far-tail probability less (NCAAB mean move 5.1, 4.6 and 3.7 pp at the three rungs).

### 3.5 Ceiling legs against floor legs [M: P4, P8]

Hit − refreshed on moved-against total legs, under the shift model of §2.2 and under a ratio model (residual = final ÷ closing total, thresholds and probabilities read on the ratio):

| Sport | Ceiling (`T_UNDER`, total moved up), shift model | Ceiling, ratio model | Floor (`T_OVER`, total moved down), shift model | Floor, ratio model |
|---|---|---|---|---|
| NCAAB | −1.72 (1.28), 1,225 legs | −1.30 (1.31), 1,268 | +1.78 (1.24), 1,554 | +1.40 (1.37), 1,409 |
| NBA | −5.80 (3.76), 189 | −5.87 (3.75), 195 | +6.13 (2.59), 189 | +3.19 (2.93), 196 |
| MLB | −0.93 (1.30), 1,422 | +0.44 (0.85), 3,287 | +1.37 (0.67), 5,491 | +0.03 (1.09), 1,704 |

Against the **stale** probability the ceiling legs lost 5.8 pp (NCAAB), 10.9 pp (NBA) and 3.9 pp (MLB); the floor legs lost 3.1 pp, gained 0.7 pp and lost 2.3 pp.

- In basketball, a NO-over ceiling whose total has been bet up under-hits even the refreshed number, and a YES-over floor whose total has been bet down over-hits it. Pooled NBA + NCAAB, inverse-variance weighted [C]: ceiling −2.1 pp (SE 1.2) under the shift model and −1.8 pp (SE 1.2) under the ratio model; floor +2.6 pp (SE 1.1) and +1.7 pp (SE 1.2); contrast −4.7 pp (2.9 SE) and −3.5 pp (2.0 SE).
- In MLB the asymmetry disappears under the ratio model, so there it was a property of the shift model.
- This is one season of basketball and one of several splits examined. It is carried into the shadow file as a hypothesis (`CEILING_UP_STEAM`, 2 pp extra haircut), with its own test in §7.

### 3.6 Walk-forward pass-through and Brier score [M: P3]

`p_wf = p0 + β × (p1 − p0)`, β fitted on earlier dates only. All legs of the sport, including `ML_FAV`.

| Sport | Test legs | Test dates | β at last date | Brier stale | Brier walk-forward | Brier refreshed | Daily paired gain, stale − walk-forward (SE) |
|---|---|---|---|---|---|---|---|
| NCAAB | 23,376 | 43 | 0.94 | 0.09829 | 0.09745 | 0.09742 | 0.00071 (0.00023) |
| MLB | 59,136 | 668 | 0.85 | 0.11010 | 0.10982 | 0.10981 | 0.00028 (0.00009) |
| NBA | 2,454 | 31 | 1.08 | 0.08667 | 0.08541 | 0.08505 | 0.00031 (0.00110) |
| NCAAF | 3,037 | 29 | 0.64 | 0.08931 | 0.08959 | 0.08842 | −0.00132 (0.00152) |
| NHL | 673 | 16 | 1.50 | 0.11100 | 0.11057 | 0.10946 | −0.00093 (0.00163) |
| NFL | 252 | 8 | 0.46 | 0.09054 | 0.09014 | 0.09068 | 0.00429 (0.00338) |

Moved-against legs in the test window (hit; stale; walk-forward; refreshed): NCAAB 5,016 legs: 82.2; 87.0; 83.0; 82.3. MLB 8,262: 79.4; 82.3; 79.0; 78.8. NBA 579: 82.7; 88.8; 84.3; 84.0. NCAAF 857: 85.5; 86.7; 79.9; 80.0.

- The Brier gain over all legs is small (most legs do not move) and is significant in NCAAB (3.1 SE) and MLB (3.3 SE). The value of the signal is concentrated in the moved legs, where the stale number is 3–6 pp too high.
- In NCAAF the adjustment over-corrects: moved-against legs hit 85.5% against a walk-forward 79.9%.
- β for NHL and NFL is noise at these sample sizes.

### 3.7 Calibration by probability bin [M: P3]

Test legs, refreshed probability. Predicted / hit, in percent.

| Bin | NCAAB | MLB | NBA | NCAAF |
|---|---|---|---|---|
| 0.80–0.85 | 82.95 / 83.35 (3,507) | 83.26 / 83.69 (7,964) | 82.84 / 79.55 (308) | 82.67 / 87.37 (499) |
| 0.85–0.90 | 87.63 / 87.51 (6,341) | 87.55 / 87.91 (16,010) | 87.55 / 88.34 (729) | 87.39 / 90.33 (631) |
| 0.90–0.95 | 92.58 / 92.40 (7,556) | 92.53 / 92.69 (16,543) | 92.55 / 93.95 (843) | 92.59 / 92.77 (968) |
| 0.95 and over | 96.01 / 95.70 (3,980) | 95.90 / 96.15 (8,816) | 96.13 / 97.20 (428) | 96.49 / 96.62 (533) |

A warning for anyone auditing calibration by bin alone: the **stale** probability also looks calibrated in these bins (NCAAB 0.85–0.90: 87.40 predicted, 86.91 hit; 0.90–0.95: 92.53 and 91.96), because legs that moved for us and against us cancel inside a bin. The stale error only appears when the legs are split by the move. A registry that checks bins will not catch it.

### 3.8 Moneyline favourites [M: P2]

Opening favourite, price moved 2 pp or more against it.

| Sport | Games | Stale | Refreshed | Won | Won − stale | Won − refreshed |
|---|---|---|---|---|---|---|
| MLB | 1,941 | 57.08 | 53.60 | 53.37 | −3.70 (1.12) | −0.23 (1.12) |
| NCAAB | 430 | 66.66 | 61.65 | 62.33 | −4.33 (2.30) | +0.68 (2.28) |
| NCAAB, favourite 0.75 and over | 106 | 83.60 | 79.61 | 81.13 | −2.47 (3.95) | +1.52 (3.97) |
| NCAAF | 97 | 67.47 | 59.61 | 70.10 | +2.63 (4.54) | +10.49 (5.10) |
| NHL | 15 | 61.76 | 58.21 | 60.00 | −1.76 (14.28) | +1.79 (14.10) |

MLB reproduces CLA-090's moneyline result on this file (−3.5 pp there with a quorum rule [V]). NCAAF favourites won 73.1% against an opening 68.8% overall in this sample, so its row is dominated by a level effect.

### 3.9 Does multi-book confirmation matter? MLB totals [M: P4]

| Set of legs | Legs | Hit − stale | Hit − refreshed |
|---|---|---|---|
| Moved ≥ 2 pp against, with a quorum (≥ 3 of the books closing ≥ 1 pp from the opening consensus that way, ≤ 1 the other way) | 6,743 | −2.77 (0.60) | +0.77 (0.60) |
| Moved ≥ 2 pp against, no quorum | 170 | +2.42 (2.78) | +5.77 (2.79) |
| Quorum against, any size of move (mean 2.3 pp) | 14,367 | −1.93 (0.41) | +0.37 (0.41) |
| Consensus moved 1–2 pp against, no quorum | 1,178 | −0.10 (1.24) | +1.19 (1.24) |

A small consensus move that most books share carries through (−1.9 pp); the same size without agreement does not (−0.1 pp). That supports requiring a quorum for small moves and is the only multi-book evidence available here. Each book is measured against the common opening consensus, not its own opener, because per-book openers are not in the file.

### 3.10 NFL and NHL

- **NFL:** 35 games, 420 legs. Totals moved against: −7.7 pp (SE 8.2). Spreads: +2.2 pp. The opening number is a look-ahead line, so the "move" mixes a week of news with the same-week steam the scanner would see. Verdict: untested.
- **NHL:** 94 test games, 564 total legs, 74 moved against: −5.7 pp (SE 6.4). The point estimate agrees with the other sports; the interval includes zero and +7. Verdict: untested.

Both sports sit in the parquet with Pinnacle at role times for two seasons (CLA-052 §13 [V]). That is where they have to be tested.

---

## 4. Props

No readable file holds a sportsbook's prop line at two times together with outcomes, except one game. Three partial tests follow.

### 4.1 Kalshi's own price move, by market and side [M: P5, P6]

Legs with first pregame mid in [0.80, 0.97). "Fell" means the mid dropped 2c or more by the last pregame quote. SE clustered on the game.

| Set | Legs | Games | First mid | Last mid | Hit | Hit − first | Hit − last |
|---|---|---|---|---|---|---|---|
| NBA props, fell ≥ 2c | 743 | 98 | 87.28 | 83.82 | 84.66 | **−2.62 (1.37)** | +0.83 (1.39) |
| NBA props, fell ≥ 5c | 103 | 47 | 87.07 | 79.49 | 78.64 | **−8.43 (4.10)** | −0.85 (4.23) |
| NBA props, unmoved | 5,863 | 104 | 88.34 | 88.42 | 88.57 | +0.23 (0.46) | +0.15 (0.45) |
| NBA props, rose ≥ 2c | 832 | 101 | 85.89 | 88.83 | 88.22 | +2.33 (1.19) | −0.61 (1.18) |
| NHL points, fell ≥ 2c | 107 | 56 | 89.21 | 86.62 | 88.79 | −0.42 (3.46) | +2.17 (3.47) |
| NHL points, unmoved | 1,086 | 96 | 87.68 | 87.47 | 89.23 | +1.54 (1.21) | +1.76 (1.22) |
| NCAAB lines, fell ≥ 2c | 833 | 380 | 87.51 | 84.38 | 82.95 | −4.56 (1.89) | −1.43 (1.90) |

NBA props that fell, by market and side (hit − first; legs): assists NO −5.9 (3.4; 108), rebounds NO −4.4 (3.8; 97), threes NO −2.6 (2.5; 139), points NO −1.8 (2.2; 173); assists YES −2.7 (5.4; 48), threes YES −3.3 (9.6; 22), rebounds YES −0.3 (4.2; 99), points YES +0.4 (3.9; 57). No single cell is two SE from zero; the NO side carries most of the pooled effect.

Walk-forward by day (seven days train only): NBA β 0.71, 7,726 test legs on 10 days, fallers in the band 415: hit 84.8, first 87.2, walk-forward 84.4, last 83.7. NHL 45 fallers: hit 91.1 against first 88.5. NCAAB β 1.16; its fallers hit 79.3 against a last mid of 84.1, so Kalshi's NCAAB mid under-reacts; the "spread NO" cell is the source (188 legs: hit 77.1, last mid 85.1). NCAAB is banned on Kalshi tickets in any case (`prebet_audit.py`, check `zero_ncaab_on_kalshi` [V]).

Conclusion: a venue-price fall of 2c or more on an NBA prop is a real, modest warning (2.6 pp, 1.9 SE) and a 5c fall a strong one; NHL points legs show no effect in 107 legs.

### 4.2 Does a game-line move predict prop legs? NBA [M: P7]

For 9,607 NBA prop legs (84 games) I computed the open-to-close change in the implied team total of the player's team from DraftKings, `(total move + change in the team's expected margin) / 2`, signed for our side.

| First mid 0.80–0.97 | Legs | Games | Mean move (pts) | First mid | Last mid | Hit | Hit − first | Hit − last |
|---|---|---|---|---|---|---|---|---|
| Against us by ≥ 1.5 pts | 1,539 | 58 | −2.35 | 88.00 | 88.13 | 88.11 | +0.11 (0.85) | −0.02 (0.85) |
| Against us by ≥ 3 pts | 418 | 18 | −3.76 | 87.63 | 87.78 | 88.76 | +1.12 (1.37) | +0.97 (1.37) |
| Within 1.5 pts | 2,926 | 59 | −0.03 | 87.94 | 87.98 | 88.52 | +0.57 (0.69) | +0.53 (0.67) |
| For us by ≥ 1.5 pts | 1,556 | 58 | +2.46 | 88.00 | 87.84 | 87.34 | −0.66 (1.03) | −0.50 (1.02) |

Slope of (hit − first mid) on the move: 0.0000 per point. Kalshi's mid did not move with it either (−0.0007 per point). By stat, against-moved legs: assists −2.1 (2.2), points +1.1 (1.4), rebounds +0.6 (1.5), threes +0.3 (1.3).

A 2–4 point change in a team total is worth about 1 pp at a 0.88 player rung by CLA-052's transfer arithmetic [V], and the data cannot see an effect that small. **Game-line steam should not veto or flag prop legs.** The clocks are not aligned (ESPN's open is not time-stamped against the first Kalshi quote), so this is an information test, not a tradable backtest.

### 4.3 Sportsbook prop steam with outcomes: one game [M: P9]

CLA-090's detector found 13 steam events on the Atlanta–Oklahoma City game of Dec 20 (ESPN game 401910154; three or more book families moving the same way, consensus move 2 pp or more [V]). Scored against the box score:

| Detected | Events | Steam side won |
|---|---|---|
| about 6 hours before the start | 5 | 2 (Kispert under 3.5 rebounds, Daniels under 8.5 rebounds) |
| about 2 hours before | 2 | 1 (Mara under 8.5 rebounds) |
| about 10 minutes before | 6 | 1 (Gilgeous-Alexander over 31.5 points) |
| **All** | **13** | **4** |

The largest event, 8 of 8 families and a 13 pp consensus move (Mara over 7.5 rebounds), lost: he finished with 7. Thirteen events on eight players in one game are a single observation; a 95% interval for the rate runs from roughly 9% to 61%. This is listed so nobody re-derives it, not as evidence.

### 4.4 What remains untested for props

Whether a multi-book move on a player's main line predicts the outcome of his alternate rung before Kalshi re-prices. The parquet has one opening and one closing prop pull per event for Dec 15–26 only (CLA-052 §13 [V]), roughly 100 NBA and 80 NHL games: enough for a first open-to-close table through `steam_leg_study.py`, not for a threshold.

---

## 5. Should legs that move against us be vetoed?

### 5.1 Policies compared [M: P4]

Total and spread legs with a stale probability of 0.85 or more.

| Sport | All legs: hit | Moved against ≥ 2 pp: share | their hit / stale / refreshed | Kept if every moved leg is replaced: hit | Kept if re-priced and floor 0.85 applied: hit / refreshed |
|---|---|---|---|---|---|
| NCAAB | 90.58 (19,260) | 19.2% (3,697) | 85.29 / 90.19 / 85.76 | 91.84 (15,563) | 91.36 / 91.55 (18,539) |
| NBA | 91.22 (2,620) | 20.0% (525) | 84.95 / 90.52 / 86.10 | 92.79 (2,095) | 92.32 / 91.49 (2,553) |
| MLB | 91.32 (43,134) | 11.8% (5,087) | 87.87 / 90.18 / 86.75 | 91.78 (38,047) | 91.57 / 91.32 (42,421) |
| NCAAF | 92.27 (2,252) | 26.9% (605) | 88.10 / 90.17 / 83.94 | 93.81 (1,647) | 93.10 / 92.08 (2,088) |

Inside the moved-against set:

| Sport | Refreshed still ≥ 0.85: legs, hit / refreshed | Refreshed below 0.85: legs, hit / refreshed / stale |
|---|---|---|
| NCAAB | 2,146: 88.96 / 88.96 | 1,551 (42%): 80.21 / 81.33 / 87.40 |
| NBA | 335: 87.46 / 88.81 | 190 (36%): 80.53 / 81.33 / 87.57 |
| MLB | 3,227: 89.87 / 89.03 | 1,860 (37%): 84.41 / 82.80 / 86.94 |
| NCAAF | 275: 93.82 / 88.79 | 330 (55%): 83.33 / 79.90 / 88.28 |

### 5.2 Answer

1. **A stale probability on a moved-against leg is wrong by 2–6 pp and must never be used.** This is the defect. It is invisible in bin calibration (§3.7).
2. **Re-pricing removes the error** in NBA, NCAAB and MLB. After re-pricing there is no evidence that the leg is worse than its new number, so a blanket veto of every moved leg is not required by the data.
3. **The floor then does the vetoing.** 36–55% of moved-against legs are below 0.85 once re-priced and hit 80–84%. Those are blocked.
4. **Replacement beats retention when candidates are plentiful.** Replacing every moved leg with an unmoved leg of the kept set's quality gives 91.8–93.8% per leg; re-pricing and keeping those above the floor gives 91.4–93.1%. The difference (0.2–0.7 pp per leg) is the lower average probability of the retained moved legs, not a residual signal. Under the standing priority on hit probability, a moved-against leg that survives the floor is therefore ranked below unmoved candidates of the same class and used only when no unmoved one is available.
5. **Moves of 4 pp or more are blocked outright.** Mean refreshed probability is 0.79–0.82 and the shortfall against stale is 4.3–7.5 pp.
6. **Without a fresh book price there is no re-pricing,** and the leg is `UNVERIFIED`. It may not be scored at the stale number.
7. **A falling Kalshi ask is not a reason to add a leg.** CLA-090 found the builder's edge-at-ask ranking pulls in exactly the legs that fell [V]; here those legs hit 2.6 pp (NBA props) to 4.6 pp (NCAAB lines) below the first price.
8. **Game-line moves do not veto props** (§4.2).

### 5.3 What it does to a ticket, in dollars [C]

Let `r` be hit ÷ stale probability on moved-against legs: NBA lines 0.9385, NCAAB lines 0.9457, MLB totals 0.9744, Kalshi NBA props 0.9700. A ticket holding `k` such legs at stale numbers has a true win probability of `r^k` times the modelled one.

| Case | Modelled | True | Difference |
|---|---|---|---|
| Kalshi ticket, $25 stake, $6,250 payout (250x), modelled win probability 0.50%, two stale NBA-line legs | expected return $31.25 | 0.50% × 0.8807 = 0.44%, $27.52 | $3.73 of the $6.25 modelled edge does not exist |
| Same ticket, two stale Kalshi NBA prop legs (fell ≥ 2c) | $31.25 | 0.50% × 0.9409, $29.40 | $1.85 |
| Dabble 16-leg slip, $10 stake, legs moving against at the NBA-line rate (20%, so 3.2 legs expected) | all-16 probability P | P × exp(−0.0635 × 3.2) = 0.82 P | 18% of the modelled survival |
| Dabble 16-leg slip at the Kalshi NBA prop rate (10%, 1.6 legs) | P | 0.95 P | 5% |

Expected moved-against legs per 10 legs: 1.9 (NCAAB lines), 2.0 (NBA lines), 1.2 (MLB totals), 1.0 (Kalshi NBA props).

---

## 6. Specification

Research and shadow only. The component is the leg-signal stage of the steam scanner specified in CLA-052 and CLA-090; this section fixes its features, thresholds and output on the evidence above. It writes files under `research/steam_scanner/out/` and nothing else.

### 6.1 Feature definitions

All probabilities are for **our side** of the leg (a NO leg is the complement).

| Feature | Definition |
|---|---|
| `t_ref` | Time the leg's probability was last set: selection time for a candidate, fill time for a held ticket |
| `p_ref` | Leg probability at `t_ref` from the production model or the sharp-derived fair value, as recorded then |
| `family` | Book family: `pinnacle`; `circa`; `betonline` (BetOnline + LowVig); `draftkings`; `fanduel`; `betmgm`; `caesars`; `betrivers`; `fanatics`. A family counts once |
| `eff_line(f, t)` | For family `f` at time `t`: `line + (no-vig over probability − 0.5) / s_m`, where `s_m` is probability per unit of line at the main number (NHL total 0.16, MLB total 0.095, NBA points 0.053, rebounds 0.125, assists 0.16, threes 0.30 [H]; point-spread and point-total markets in NBA, NFL, NCAAB, NCAAF use the quoted line and add the price term only when the line is unchanged) |
| `cons_line(t)` | Median of `eff_line` over families with a quote no older than 10 minutes (featured) or 15 minutes (props); needs at least 4 such families |
| `P_rung(L)` | Probability of the leg when its underlying market is centred on `L`. Game totals and spreads: empirical distribution of `final − close` from strictly earlier games (§2.2), ratio form for MLB totals. Player rungs: the production pmf re-centred, or the transfer factor of CLA-052 §7.3 where no pmf exists |
| `p_now_book` | `P_rung(cons_line(now))`, computed with the **same** model as `P_rung(cons_line(t_ref))` |
| `dp_book` | `p_now_book − P_rung(cons_line(t_ref))`. Book against book, never book against venue price |
| `families_with`, `families_against` | Families whose own `eff_line` moved, since `t_ref`, by 1.0 pp (lines) or 1.5 pp (props) of probability in the direction of `dp_book`, or the other way |
| `quorum` | `families_with ≥ 3` and `families_against ≤ 1` and (a sharp family among the movers, or `families_with ≥ 4`) |
| `dp_venue` | Kalshi mid now − Kalshi mid at `t_ref`, on our side; valid only when the spread is 5c or less at both times |
| `p_adj` | `clip(p_ref + β × dp_book, 0.01, 0.995)`, minus 0.02 when `CEILING_UP_STEAM` applies |
| `is_ceiling_on_total` | NO-over leg on a game or team total |

### 6.2 Thresholds

| Quantity | Value | Evidence |
|---|---|---|
| WATCH (record only) | `dp_book ≤ −1.0 pp` | −1.9 to −3.8 pp at 1 pp or more in NCAAB, NBA, MLB (§3.3 [M]) |
| FLAG | `dp_book ≤ −2.0 pp` on at least 4 fresh families | −2.7 to −5.6 pp (§3.1 [M]); MLB small moves need the quorum (§3.9 [M]) |
| BLOCK | `dp_book ≤ −4.0 pp`, or FLAG with `p_adj` below the leg's floor | −4.3 to −7.5 pp; mean refreshed 0.79–0.82 (§3.3 [M]) |
| Venue FLAG / BLOCK | `dp_venue ≤ −2c` / `≤ −5c`, confirmed on two consecutive quotes | NBA props −2.6 (1.4) and −8.4 (4.1) (§4.1 [M]); confirmation rule from CLA-090 §1.5 [V] |
| β against us | NBA 1.0, NCAAB 1.0, MLB 0.85, NCAAF 1.0, NFL 1.0, NHL 1.0 | Walk-forward 1.08, 0.94, 0.85 (§3.6 [M]). NCAAF measured 0.64 but held at 1.0: under-correcting a move against us is the costlier error. NFL and NHL unmeasured [H] |
| β for us | NBA 1.0, NCAAB 0.95, MLB 0.85, NCAAF 0.65, NFL 0.5, NHL 0.5 | Measured where available; halved where unmeasured so an unproven favourable move is not fully credited [H] |
| `CEILING_UP_STEAM` haircut | 2 pp, NBA and NCAAB total ceilings with FLAG | §3.5: −1.8 to −2.1 pp vs refreshed, 1.5–1.8 SE [M, weak] |
| Game-line move on a prop leg | no action | §4.2 [M] |
| Default leg floor | 0.85, or the builder's own floor for the leg class if higher | lowest rung studied here [H] |

### 6.3 Pseudocode

```
def leg_steam_signal(leg, book_quotes_ref, book_quotes_now, venue_ref, venue_now, now):
    if leg.sport not in {"nba","nfl","nhl","ncaab","ncaaf","mlb"}:
        return UNVERIFIED(flags=["NON_CORE_SPORT"])

    fams_now = fresh_families(book_quotes_now, max_age=600 if leg.featured else 900)
    if len(fams_now) < 4:
        status_book = UNVERIFIED(flags=["NO_FRESH_QUOTE"])          # never fall back to p_ref silently
    else:
        L_ref = median(eff_line(f, book_quotes_ref) for f in fams_now if f in book_quotes_ref)
        L_now = median(eff_line(f, book_quotes_now) for f in fams_now)
        dp    = P_rung(leg, L_now) - P_rung(leg, L_ref)             # our side
        beta  = BETA_AGAINST[leg.sport] if dp < 0 else BETA_FOR[leg.sport]
        p_adj = clip(leg.p_ref + beta * dp)
        flags = []
        if dp <= -0.02: flags.append("SHARP_MOVED_AGAINST")
        if quorum(fams_now, book_quotes_ref, book_quotes_now, direction=sign(dp)): flags.append("STEAM_QUORUM")
        if leg.is_ceiling_on_total and leg.sport in {"nba","ncaab"} and dp <= -0.02:
            p_adj -= 0.02; flags.append("CEILING_UP_STEAM")
        if dp <= -0.04 or (dp <= -0.02 and p_adj < leg.floor): status_book = BLOCK
        elif dp <= -0.02:                                           status_book = FLAG
        else:                                                       status_book = PASS

    dv = venue_move(venue_ref, venue_now)                           # None if spread > 5c at either time
    if dv is not None and confirmed(dv):
        if dv <= -0.05:   status_venue, vflag = BLOCK, "VENUE_MOVED_AGAINST"
        elif dv <= -0.02: status_venue, vflag = FLAG,  "VENUE_MOVED_AGAINST"
        else:             status_venue, vflag = PASS,  None
    else:                 status_venue, vflag = None,  None

    status = worst(status_book, status_venue)                       # BLOCK > UNVERIFIED > FLAG > PASS
    if status == BLOCK:
        replace_hint = {"rule": "different_player_same_rung_class", "keep_prot": True, "dabble_keep_16": True}
    return row(leg, status, flags + [vflag], dp, beta, p_adj, dv, replace_hint)
```

The Python form of the book arm is `leg_steam_signal()` in `CLA-113_scripts/steam_leg_study.py` (written, not executed).

Ranking rule for the builder [H]: among candidates of one class, PASS before FLAG; a FLAG leg is scored at `p_adj`, never at `p_ref`; BLOCK and UNVERIFIED legs are not candidates. A lower ask on a FLAG or BLOCK leg changes nothing: the ranking key is `p_adj`, not edge at the ask.

### 6.4 Shadow-output schema

One JSON object per leg per evaluation, appended to `research/steam_scanner/out/shadow/leg_steam_<YYYY-MM-DD>.jsonl` (own tree; temp file, fsync, rename).

```json
{
  "schema": "cla113.leg_steam.v1",
  "paper_only": true,
  "eval_ts_utc": "2027-01-06T23:41:07Z",
  "sport": "nba",
  "venue": "kalshi",
  "ticket_id": "D06_PROT_250X_03",
  "leg_key": "KXNBAREBPROT-27JAN06DENLAL-LALAREAVES7:no",
  "side": "no",
  "leg_class": "player_ceiling",
  "is_yes_player_prop": false,
  "prot": true,
  "is_ceiling_on_total": false,
  "underlying_market": "player_rebounds",
  "threshold": 7,
  "event_start_utc": "2027-01-07T03:10:00Z",
  "minutes_to_start": 209,
  "t_ref_utc": "2027-01-06T18:02:11Z",
  "p_ref": 0.912,
  "p_ref_source": "cal_p",
  "floor": 0.85,
  "cons_line_ref": 4.31,
  "cons_line_now": 4.74,
  "n_fresh_families": 6,
  "families_with": 4,
  "families_against": 0,
  "sharp_among_movers": true,
  "quorum": true,
  "max_quote_age_s": 212,
  "p_now_book": 0.884,
  "dp_book": -0.028,
  "beta": 1.0,
  "p_adj": 0.884,
  "venue_mid_ref": 0.905,
  "venue_mid_now": 0.895,
  "dp_venue": -0.010,
  "venue_confirmed": false,
  "flags": ["SHARP_MOVED_AGAINST", "STEAM_QUORUM"],
  "status": "FLAG",
  "replace_hint": null,
  "close": {"cons_line_close": null, "p_close_book": null, "venue_mid_last": null},
  "outcome": null
}
```

Values are illustrative, not observed. Field rules:

- `status` is one of `PASS`, `FLAG`, `BLOCK`, `UNVERIFIED` (the audit's four words). `flags` is a closed list: `SHARP_MOVED_AGAINST`, `STEAM_QUORUM`, `CEILING_UP_STEAM`, `VENUE_MOVED_AGAINST`, `NO_FRESH_QUOTE`, `NON_CORE_SPORT`.
- `close` and `outcome` are the only fields written later (by the grader). `close.p_close_book` is what makes the pass-through measurable on real legs: it is this report's `p1`.
- No field names a price to trade, a size or an order verb. Stakes do not appear; where a consumer adds them they are in dollars.
- `leg_key` uses the tracker's form; `*PROT` tickers match tracker rows after `sub("PROT-"; "-")` (memory note from CLA-090 [V]).

### 6.5 Hand-off to the pre-bet audit

Unchanged from CLA-090 §3 [V]: the scanner writes `featured_<sport>.json` cache files and a `sharp_lookup` map keyed by ticker, `ticker|side` and `player|stat|line`; `research/preflight/prebet_audit.py` already accepts both (`sharp_lookup` at line 460, `sharp_cache_dir` at line 1039 [M, grep on 2026-12-26]). The value put in `sharp_lookup` is `p_adj`. No production file is edited by this brief.

### 6.6 Standing rules in the replacement path

| Rule | How the signal honours it |
|---|---|
| Six core sports only | Any other sport returns `NON_CORE_SPORT`, `UNVERIFIED`; the loader and the leg builder raise on a non-core key |
| Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop | `replace_hint.keep_prot = true`; a replacement for a blocked YES player prop must itself be a `*PROT` market. The signal never proposes a non-PROT substitute to gain probability |
| Dabble slips are exactly 16 legs | `replace_hint.dabble_keep_16 = true`; a blocked leg is replaced, never dropped. If no replacement clears the floor the slip is not built |
| Ceiling rung at its exposure cap | Replacement is a **different player** in the same rung class (`different_player_same_rung_class`), never a tighter rung on the same player |
| Hit probability and calibration over quote EV | Ranking key is `p_adj`; a cheaper ask on a moved-against leg is ignored (§5.2 item 7) |
| Stakes in dollars | §5.3; the shadow file carries no stake |

---

## 7. Promotion criteria

| Gate | Data | Pass condition | Fail action |
|---|---|---|---|
| **P0 Port check** | `steam_leg_study.py selftest` on a box with Python | Prints 94,940 legs and NCAAB totals moved-against n = 2,779, hit 0.8471 | Fix the port; the jq output is the reference |
| **P1 Sharp-book replication** | `parquet-lines` on the Odds API parquet (NBA, NFL, NHL, NCAAB, NCAAF), consensus of Pinnacle, Circa, BetOnline; same leg builder | In at least three sports with ≥ 150 games each: moved-against (≥ 2 pp) hit − stale ≤ −2.0 pp with the one-sided 95% upper bound below 0 (date-clustered); absolute hit − refreshed ≤ 1.5 pp; walk-forward β between 0.6 and 1.2; unmoved legs within 1.0 pp | If the sharp consensus shows less pass-through than DraftKings, keep the thresholds and set β to the measured value; if none, stop: the signal is a retail artefact |
| **P2 Shadow, book arm** | `leg_steam_*.jsonl` joined to outcomes, legs with `p_ref` 0.80–0.97 | ≥ 1,600 flagged legs, ≥ 20 dates, ≥ 150 games (CLA-090's power figure [V]); flagged hit − `p_ref` ≤ −2.0 pp with upper bound below 0; absolute hit − `p_adj` ≤ 1.5 pp; Brier(`p_adj`) below Brier(`p_ref`) on flagged legs with the date-clustered paired difference positive at 90%; unflagged legs within 1.0 pp of `p_ref` | Re-fit β; if flagged legs are not below `p_ref`, retire the flag for that sport |
| **P2b Per sport** | Same, by sport | A sport's FLAG and BLOCK become advisory only when that sport alone has ≥ 400 flagged legs on ≥ 20 dates and meets the P2 signs. NFL, NHL and MLB start at zero | The sport stays shadow-only |
| **P2c Ceiling hypothesis** | Flagged NBA and NCAAB total ceilings | ≥ 600 legs; hit − `p_now_book` ≤ −1.5 pp with upper bound below 0 | Drop the 2 pp haircut and the flag |
| **P3 Advisory** | Receipts carry `status` and `p_adj`; builder unchanged | 14 slates; no `UNVERIFIED` scored as PASS; every BLOCK listed with outcome | Back to P2 |
| **P4 Enforce BLOCK** | Builder excludes BLOCK and scores FLAG at `p_adj` | BLOCK-tier legs: ≥ 300, hit − `p_ref` ≤ −4.0 pp with upper bound below −1.0; ticket-level modelled-vs-realised survival within its 90% band over 30 slates | Revert to advisory |
| **Kill** | Any stage | Flagged legs hit at or above `p_ref` over 1,000 legs, or unflagged legs drift more than 2 pp from `p_ref` | Retire the flag; the second case is a model fault to send to the calibration registry |

Time to P2 [C]: date-clustered SE on pooled moved-against legs was 0.60 pp for NCAAB (46 dates, about 4,976 legs) and 1.92 pp for NBA (38 dates, 711 legs). An SE of 1.0 pp for NBA game lines needs about 3.7 times the dates, roughly 140 game days, which is most of a season. Pooled basketball passes in weeks; NBA alone does not. For Kalshi NBA props (SE 1.37 pp on 98 games) the same target needs about 185 games, four to five weeks of tracker volume.

Capture needed before NFL, NHL and NCAAF can enter P2b: the pre-tip line capture for all core sports, every game day (decision 2 in §0).

---

## 8. Limits

- **No sharp book.** DraftKings alone in five sports; six retail books in MLB. "Steam" here is an open-to-close move, not a coordinated multi-book move inside minutes. P1 exists to close this.
- **One horizon.** The opening time is unknown (ESPN does not stamp it; the NFL open is a look-ahead line). A live gate sees part of the move at placement time. The dose-response in §3.3 is close to linear in NCAAB, NBA and MLB, which supports scaling a partial move by β, but that is an inference.
- **Synthetic legs.** The game-line legs are constructed, not placed. Their thresholds follow the opening line, so every game contributes; real tickets select legs, and selection can interact with the move (CLA-090 §1.4 [V]).
- **Model simplicity.** A shifted empirical distribution ignores that variance changes with the line and with spread size. The unmoved-leg control is within 1.3 pp except in NCAAF (about +2 pp), so NCAAF gaps should be read net of that.
- **Small samples.** NFL 35 games, NHL 94, NCAAF 229, NBA 262 test games on 38 dates. One season each for NBA, NCAAB, NCAAF, NHL.
- **Assumed constants.** The NHL and MLB price-to-line slopes (0.16, 0.095), the prop slopes in §6.1, and every β marked [H].
- **MLB quorum is a proxy.** Per-book opening prices are not in the file; each book is compared with the opening consensus.
- **Multiple comparisons.** About forty cells were examined. The headline claims rest on the pre-specified 2 pp bucket in three sports with consistent halves; the ceiling-versus-floor split and the per-stat prop cells are exploratory.
- **Props.** No sportsbook prop history with outcomes beyond one game. §4.1 is the venue's own price; §4.2 has unaligned clocks.
- **Not executed.** `steam_leg_study.py` was written without being run. Its `parquet_lines()` assumes the role names `open` and `close` in the targets table and the market keys `totals`, `spreads`, `h2h`; check both before trusting its output.

---

## Appendix A. Reproduction

Every [M] number comes from the single-line `jq` programs P0–P9 in `research/claude_architect/reports/CLA-113_scripts/README.md`, run from the repo root on 2026-12-26 between 20:45 and 21:06 PT. Files written by this brief, all under `research/claude_architect/reports/`:

| Path | Content |
|---|---|
| `cla-113_odds_api_steam_to_leg_outcome_study_across_the_6_core_sports.md` | this report |
| `CLA-113_scripts/README.md` | programs, conventions, column guides |
| `CLA-113_scripts/games_{nba,ncaab,ncaaf,nfl,nhl,mlb}.jsonl` | normalised game tables |
| `CLA-113_scripts/steam_legs.jsonl` | 94,940 walk-forward legs with stale and refreshed probability |
| `CLA-113_scripts/steam_leg_study.py` | Python port, gate function and parquet loader (not executed) |

## Appendix B. Verdict by sport

| Sport | Totals and spreads | Props | Verdict on a veto |
|---|---|---|---|
| NBA | −5.1 (2.4) and −4.5 (2.6) pp against stale; calibrated after re-pricing | Kalshi mid fell ≥ 2c: −2.6 (1.4); ≥ 5c: −8.4 (4.1). Game-line moves: none | Re-price, FLAG at 2 pp, BLOCK at 4 pp or below floor. Shadow until P2b |
| NCAAB | −4.3 (0.8) and −5.6 (1.2); calibrated after re-pricing; stable in both halves | Kalshi lines fell ≥ 2c: −4.6 (1.9) | Same. Strongest evidence. Dabble only (NCAAB is banned on Kalshi tickets) |
| MLB | −2.7 (0.6) totals, −3.7 (1.1) moneylines; β 0.85; every season negative | untested | Same thresholds with β 0.85; require the quorum for moves under 2 pp. Ready for opening day 2027 in shadow |
| NCAAF | −2.6 (2.7) and −0.6 (2.7); only moves ≥ 6 pp bite (−8.7, SE 1.9) | untested | BLOCK at 4 pp stands on the floor argument; the 2 pp FLAG is unproven. Shadow |
| NFL | 35 games; no conclusion | untested | Untested. Needs P1 and line capture |
| NHL | 94 games; −5.7 (6.4) | Kalshi points legs fell ≥ 2c: −0.4 (3.5) | Untested. Needs P1 and line capture |
