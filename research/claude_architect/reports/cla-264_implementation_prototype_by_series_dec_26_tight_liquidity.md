# CLA-264 — Implementation Prototype: By series, Dec 26 (tight liquidity)

Claude Architect, Worker 3. Written Dec 27 2026, 8:32–9:25 AM PT. Research and prototype only: nothing was placed, quoted or changed in production.

## 1. Summary

The prototype turns Kalshi quotes into a leg-level shadow file and a by-series tight-liquidity table. It ran end to end on data on disk and wrote today's file (Dec 27 slate, 1,295 legs, 845 of them tight). It stays in shadow: the quote rules it encodes hold up on history, but two of its rules have only five or six dates behind them and one family (totals and spreads) has no usable history at all.

**What ran.** The pipeline ran as `jq` programs, because the research runner refused `python3`. The Python port and its test file are saved beside the report and were **not executed**. The 40 classifier tests and 9 picker tests passed under `jq`.

**What the history says** (NBA props and NHL points, Dec 3–26, last quote before the start, ask 80–98¢):

| Finding | Evidence |
|---|---|
| A tight quote's mid is a calibrated leg probability | 11,153 tight legs over 19 dates hit 87.9% against an 87.7¢ mid and an 88.5¢ ask. Brier: mid 0.1037, ask 0.1037, production `cal_p` 0.1036 |
| An empty book makes the ask meaningless | 96 legs with a bid under 30¢ hit 38.5% against a 93.0¢ ask. Their `cal_p` averaged 83.6% |
| The by-series table is supply, not signal | Walk-forward series alerts did not predict the next date: the one cell that alerted high ran +1.5 points (SE 2.4), the one that alerted low ran +1.4 the wrong way. No NBA or NHL series ever alerted |
| The gate and mid ranking help one-per-game lists | Daily 8-leg NO lists, one leg per game: 125 of 132 hit with the tight gate and mid ranking, 119 of 132 ranking by ask with no gate. Better on 7 days, worse on 1 |
| They make no difference to 16-leg lists | Four ranking rules gave 255 to 259 hits of 272. All four pick from the same 95–98¢ rungs |
| The top of the board hits about 94.5%, not 96–97% | 16-leg lists ranked by mid averaged a 96.2¢ mid and hit 94.5%. At that rate a 16-leg slip goes 16 for 16 about 40% of the time; 7 of 17 did |
| Protected YES legs asked 90–95¢ hit 85.5% | 247 of 289 placed legs (Dec 21–26). At 96–98¢: 66 of 66. A band offset fit on earlier dates beat the ask on the next date (Brier 0.1213 against 0.1242, 444 legs, 5 dates) |
| Football ladder sides are unproven | 145 tight sides from the Dec 26 morning snapshot hit 75.2% against an 88.5¢ mid, but they are 5 games, and one upset took out ten rungs together |

**What the prototype does with that.**

1. It classifies every market side into one quote class, and only `TIGHT` (bid 30¢ or more, width 4¢ or less, ask 80–98¢, pre-game) is eligible.
2. It sets the working probability `p_use` to the mid, never the ask.
3. It fails closed when a bid is missing. The production gate skips its width check in that case.
4. It applies the standing rules as flags: Protected required on YES player props, NCAAB out of Kalshi parlays, core sports only, YES-only events.
5. Its picker takes one leg per player (or per game and family for lines), switches to a different player when the safest rung is at its exposure cap, and returns a Dabble slip only when it has exactly 16 legs.

**Decisions for you.**

- **Run it in shadow.** I recommend writing the shadow file at each build and grading it nightly against the criteria in section 10. That costs nothing and settles the open rules in about two weeks of slates.
- **Protected YES legs at 90–95¢.** The shadow file marks these `prot_yes_below_96c` and prices them at ask minus 6.8¢. It does not block them. Blocking them is your call; the evidence is 289 legs over six dates, all selected by the production builder.

## 2. Scope, data and limits of the data

Scope is the six core sports. Soccer, tennis, darts, cricket and other series in the GB-145 table are classed `NOT_CORE_SPORT` and never eligible.

| Source | What it gave | Size |
|---|---|---|
| `research/forward_tracker/log.jsonl` | Bid, ask, raw model and `cal_p` per leg per logging slot | 6,154 rows for Dec 26; 2,858 for Dec 27 |
| `CLA-174_scripts/panel_ft.jsonl`, `panel_dec26.jsonl` | Graded last pre-start quote per leg | 32,368 legs, Dec 3–26 |
| `CLA-213_scripts/plc_q.jsonl` | Placed ticket legs with outcome | 700 unique Protected YES legs, Dec 21–26 |
| `data/raw/weekend_football/20261226T1820/` | Raw Kalshi football ladder markets with bid, ask and size | 2,116 markets; 842 sides on the six Dec 26 games |
| ESPN finals in `data/raw/grading/`, `data/raw/cfb/summary/` | Dec 26 football scores | 6 games |

Three limits shape everything below:

- **The tracker logs five series.** Bid history exists only for NBA points, rebounds, assists and threes, and NHL points. Totals, spreads, team totals and every `*PROT` series have no logged bids. The classifier handles them (unit tests, football run), but their calibration is untested apart from the one football snapshot.
- **The tracker has no displayed size**, so the `THIN` class never fires on tracker data. It fired 4 times on the football snapshot, which carries sizes.
- **Dec 26 is the latest graded date**, and earlier briefs (CLA-174, CLA-213) chose the 4¢, 8¢ and 30¢ thresholds with it in sample. The Dec 27 file written here is the first slate none of the thresholds has seen.

## 3. Definitions

All prices are for the selected side, in dollars. `width_c = round(100 × (ask − bid))`. `mid = (ask + bid) / 2`.

### 3.1 Quote class

The first matching row wins.

| Order | Class | Condition | Audit |
|---|---|---|---|
| 1 | `NOT_CORE_SPORT` | Series prefix is not NBA, NHL, NFL, NCAAF, NCAAB (`KXNCAAMB`) or MLB | FAIL |
| 2 | `NO_ASK` | Ask missing | FAIL |
| 3 | `NO_BID` | Bid missing or zero | FAIL |
| 4 | `IN_PLAY_OR_AT_START` | Game live or final, or under 5 minutes to the start | FAIL |
| 5 | `OUT_OF_BAND` | Ask under 80¢ or over 98¢ | WARN |
| 6 | `THIN` | Displayed size at the ask under 5 contracts | WARN |
| 7 | `EMPTY_BOOK` | Bid under 30¢ | FAIL |
| 8 | `WIDE_BID_BACKED` | Width 8¢ or more | WARN |
| 9 | `WIDE_5_7C` | Width 5–7¢ | WARN |
| 10 | `TIGHT` | Everything else: width 4¢ or less | PASS |

The band, the size floor and the pre-game requirement are the GB-145 table's own definition, with two changes: the width cap is 4¢ (the production gate's `OOS_MAX_SPREAD`), and in-play sides are excluded. The GB-145 pull at 5:00 PM PT counted sides from 11 games already in play.

### 3.2 Working probability `p_use`

| Case | `p_use` | `p_source` |
|---|---|---|
| `NOT_CORE_SPORT`, `NO_ASK`, `NO_BID` | null | null |
| `EMPTY_BOOK` with a raw model probability | min(mid, `model_p`) | `min_mid_model` |
| Protected YES, ask 90–95¢ | min(mid, ask − 0.068) | `prot_band_offset` |
| Protected YES, ask 80–89¢ | min(mid, ask − 0.046) | `prot_band_offset` |
| Everything else | mid | `mid` |

The two offsets are the mean of outcome minus ask on the 700 placed Protected YES legs (section 6.8). Protected YES legs at 96¢ or more keep the mid.

### 3.3 Family, keys and rule flags

- **Family** from the series name: `PROT_PROP` (ends in `PROT`), `TEAM_TOTAL`, `PERIOD_LINE` (1H, 1Q, 1P spreads and totals), `TOTAL`, `SPREAD` (including `WINMARGIN`), `MONEYLINE`, `FIRST_SCORER`, else `PLAYER_PROP`.
- **`entity_key`**: game plus player for props (so a player's standard and Protected ladders share one key); game plus family for lines.
- **`ladder_key`**: series, game, player and side; every rung of one ladder shares it.
- **`blocks`** (any entry makes `kalshi_parlay_ok` false):
  - `quote_<class>` for any class other than `TIGHT`.
  - `ncaab_excluded_from_kalshi_parlays`.
  - `yes_only_event` for a NO side on `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`.
  - `yes_prop_use_prot_twin` for a YES side on a standard prop that has a Protected series. `prot_twin_ticker` names the contract to quote instead.
  - `yes_prop_no_prot_series` for a YES prop with no Protected series. Every NHL YES prop lands here, because no NHL `*PROT` series exists.
- **`shadow_flags`** (do not block; they make `kalshi_parlay_ok_shadow` false): `prot_yes_below_96c`.
- **`dabble_ref_ok`**: a `TIGHT` quote on a standard player prop. It marks a Kalshi rung whose mid can serve as the reference probability for the matching Dabble leg. Protected contracts are not used as a Dabble reference.

### 3.4 Series monitor

For each series and side, on tight legs from strictly earlier dates: legs, dates, hit rate, mean mid, gap (hit minus mid), date-clustered standard error and z.

| Status | Condition |
|---|---|
| `INSUFFICIENT` | Under 300 legs or under 5 dates |
| `WATCH_LOW` | Gap of −3 points or worse and z of −2 or lower |
| `WATCH_HIGH` | Gap of +3 points or more and z of +2 or higher |
| `OK` | Everything else |

The status is attached to every shadow row and changes nothing else. Section 6.4 shows why.

### 3.5 Picker

`pick(k, max_per_game, exact)` over rows marked eligible, sorted by `p_use` descending, ticker ascending on ties:

1. Skip a row whose entity is blocked (`cap_switch_entity`) or already used (`entity_already_used`).
2. If the row is at its exposure cap, block its whole entity (`exposure_cap`). The next rung of that player is tighter by construction, so it is never taken; the picker moves to a different player or game.
3. Skip a row whose game already has `max_per_game` legs (`game_cap`).
4. Otherwise take it, until `k` legs are held.
5. With `exact` set, return `NO_SLIP` unless exactly `k` legs were found. Dabble calls use `k = 16`, so a slip is 16 legs or nothing.

Kalshi booster lists use `max_per_game = 1`: GB-145 measured same-game additions at 92–96% of their standalone multiplier and independent legs at 99–101%.

Step 2 is the standing rule, and a sibling prototype measured what it is worth. CLA-262 replayed 1,291 capped-rung cases: the next tighter rung of the same player hit 81.3%, while other players' safest rungs at the same mid hit 94.5% (+13.2 points, SE 1.0). I did not re-run that replay here.

## 4. Pipeline

| Stage | Input | Output | Ran on |
|---|---|---|---|
| A. As-of quotes | Tracker log, slate date, as-of time | Last quote per leg at or before the as-of time and before the start | Dec 26 (1,281 legs), Dec 27 at 8:15 AM PT (1,295 legs) |
| A′. Raw Kalshi adapter | Market JSON (`yes_bid_dollars`, `yes_ask_dollars`, sizes) | A YES row and a NO row per market | 2,116 football markets |
| B. Classifier | Stage A rows | Section 3.1–3.3 fields | Both slates, the football snapshot, 40 test vectors |
| C. Monitor and table | Graded tight legs from earlier dates; stage B rows | Monitor cells; shadow rows; by-series table | Dec 27 |
| D. Picker | Shadow rows | 16-leg reference list, one-per-game NO list | Dec 27; replayed on 19 dates |
| E. Post-mortem | Shadow rows joined to outcomes | Hit rate, gap, Brier by class, series, bucket | Dec 3–26 panel; Dec 26 football |

Programs, command lines and check values are in `CLA-264_scripts/README.md`. The definitions are in `cla264_stages.jq`.

## 5. Unit tests

**Classifier: 40 vectors, 40 pass** (`tests/vectors.json`). Each gives an input row and the expected output fields. They cover:

- Each class and each boundary: width exactly 4¢, 5¢, 7¢ and 8¢; bid exactly 30¢ and 29¢; ask exactly 80¢ and 98¢; zero bid; missing ask; 3 minutes to the start; a live game.
- Empty-book pricing with a model below the mid, above the mid, and absent.
- Protected YES at 97¢ (mid kept), 94¢ (0.872) and 88¢ (0.834); Protected NO (never offset); a Protected YES leg on an empty book.
- Rule flags: NBA and NFL YES props pointing to their Protected twin, an NHL YES prop with no twin, NCAAB, soccer and women's college basketball out of scope, a NO side on a YES-only event, a team-total YES that needs no Protected.
- Keys for props, Protected props and lines.

**Picker: 9 cases, 9 pass.**

| Case | Result |
|---|---|
| One per player, two per game | Takes A1, B1, D1; skips the second rung of A and the third leg of the game |
| Safest rung at its exposure cap | Skips A1 (`exposure_cap`) and the tighter rung A2 (`cap_switch_entity`); takes players B and C |
| 15 eligible legs, 16 required | `NO_SLIP`, no legs |
| 20 eligible legs, 16 required | Exactly 16 |
| One per game | Skips the second leg of a game |
| Ineligible row with the highest probability | Ignored |
| Tie on probability | Lower ticker first |
| 30 legs in 3 games, 4 per game | `NO_SLIP` at 12: the game cap makes 16 impossible |
| 30 legs in 6 games | Exactly 16 |

The Python test file repeats all 49 and adds a parity test that classifies the Dec 27 stage A rows and compares every field with the `jq` shadow file. It has not been run.

## 6. Validation

Standard errors are clustered on the slate date unless stated. "Gap" is hit rate minus the named price, in points.

### 6.1 Parity

- Stage A returned all 1,265 legs of the graded Dec 26 panel with the same ask, bid and quote time.
- The classes reproduce CLA-174's split for NBA + NHL in band: 11,153 tight + 330 at 5–7¢ + 237 at 8¢ or more = 11,720 legs, the same total as its 11,347 + 373.

### 6.2 Hit rate, calibration and Brier by class

Dec 3–26, last quote before the start, ask 80–98¢. Of 32,368 graded legs, 11,243 were out of band and 3 had no bid.

**NBA + NHL**

| Class | Legs | Dates | Hit | Ask | Mid | Gap to mid (SE) | Brier ask | Brier `cal_p` | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| `TIGHT` | 11,153 | 19 | 87.9% | 88.5¢ | 87.7¢ | +0.3 (0.4) | 0.1037 | 0.1036 | 0.1037 |
| `WIDE_5_7C` | 330 | 16 | 87.6% | 89.8¢ | 87.0¢ | +0.6 (1.7) | 0.1079 | 0.1079 | 0.1075 |
| `WIDE_BID_BACKED` | 141 | 13 | 80.9% | 89.4¢ | 79.9¢ | +1.0 (2.9) | 0.1596 | 0.1512 | 0.1458 |
| `EMPTY_BOOK` | 96 | 10 | 38.5% | 93.0¢ | 50.5¢ | −11.9 (3.8) | 0.5229 | 0.4275 | 0.2371 |

**NCAAB** (reference only; never eligible for Kalshi parlays)

| Class | Legs | Dates | Hit | Ask | Mid | Gap to mid (SE) | Brier ask | Brier `cal_p` | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| `TIGHT` | 8,102 | 20 | 89.7% | 90.7¢ | 89.6¢ | +0.1 (0.4) | 0.0900 | 0.0952 | 0.0899 |
| `WIDE_5_7C` | 911 | 18 | 89.8% | 91.8¢ | 89.0¢ | +0.8 (1.1) | 0.0909 | 0.0963 | 0.0906 |
| `WIDE_BID_BACKED` | 371 | 15 | 87.9% | 92.0¢ | 83.9¢ | +3.9 (2.5) | 0.1068 | 0.1104 | 0.1076 |
| `EMPTY_BOOK` | 18 | 7 | 72.2% | 90.6¢ | 53.4¢ | +18.9 (13.7) | 0.2427 | 0.1864 | 0.2424 |

Reading:

- Inside the tight class the mid, the ask and `cal_p` score the same in NBA + NHL. The ask runs 0.6 points high; the mid is unbiased.
- The mid stays honest in the wide classes that still have a real bid. Those legs are held back as `WARN` for lack of sample, not because they failed: 330 legs at 5–7¢ is under the 1,000-leg bar CLA-213 set.
- On an empty book the mid is still 12 points too high in NBA + NHL. CLA-213 found the raw model averaged 35.5% on these same 96 legs, against the 38.5% hit rate, which is why `p_use` takes the lower of mid and model there. The panel used here carries no raw model, so that rule is unit-tested but not re-scored.

### 6.3 Tight legs over time, by probability bucket and by width

**Chronological blocks, NBA + NHL tight legs**

| Block | Legs | Dates | Hit | Mid | Gap (SE) | Brier mid | Brier ask | Brier `cal_p` |
|---|---|---|---|---|---|---|---|---|
| Dec 3–10 | 3,722 | 8 | 88.0% | 87.6¢ | +0.4 (0.7) | 0.1040 | 0.1040 | 0.1037 |
| Dec 11–18 | 4,008 | 6 | 88.0% | 87.6¢ | +0.4 (1.0) | 0.1032 | 0.1032 | 0.1030 |
| Dec 19–25 | 2,609 | 4 | 87.5% | 87.8¢ | −0.3 (0.6) | 0.1061 | 0.1063 | 0.1063 |
| Dec 26 | 814 | 1 | 88.8% | 87.9¢ | +0.9 | 0.0970 | 0.0968 | 0.0967 |

Dec 26 is the only date after the 4¢ cap went into the production gate (Dec 25).

**Reliability of the mid, NBA + NHL tight legs**

| Mid | Legs | Hit | Mean mid | Gap (SE) |
|---|---|---|---|---|
| Under 85¢ | 3,545 | 81.5% | 81.9¢ | −0.4 (0.7) |
| 85–90¢ | 3,560 | 88.4% | 87.4¢ | +1.0 (0.6) |
| 90–95¢ | 3,181 | 92.5% | 92.1¢ | +0.3 (0.5) |
| 95¢ and up | 867 | 95.9% | 96.0¢ | −0.1 (0.6) |

By side: NO 7,966 legs, 88.3% against 88.1¢; YES 3,187 legs, 87.1% against 86.6¢.

**By width inside the tight class**: 1¢ 5,832 legs, 87.4% against 87.5¢; 2¢ 3,438, 88.8% against 88.0¢; 3¢ 1,396, 88.0% against 87.6¢; 4¢ 487, 87.5% against 87.6¢. Nothing separates a 3¢ cap from a 4¢ cap.

### 6.4 The series monitor, walk-forward

For each date with at least five earlier dates (17 test dates, Dec 8–26), the monitor was computed on earlier tight legs and attached to that date's legs.

| Status going in | Legs | Cell-dates | Hit | Mid | Gap (SE) | Brier mid |
|---|---|---|---|---|---|---|
| `OK` | 12,623 | 130 | 88.7% | 88.6¢ | +0.1 (0.3) | 0.0976 |
| `INSUFFICIENT` | 1,668 | 50 | 88.4% | 87.9¢ | +0.5 (0.4) | 0.0992 |
| `WATCH_HIGH` | 540 | 5 | 90.2% | 88.7¢ | +1.5 (2.4) | 0.0879 |
| `WATCH_LOW` | 85 | 2 | 89.4% | 88.1¢ | +1.4 (2.4) | 0.0918 |

- Both alerting cells were NCAAB totals (NO alerted high, YES alerted low). A trailing gap of 3 points or more shrank to 1.5 on the next dates, and the low alert came out positive.
- No NBA or NHL series reached an alert in 17 dates.

This matches CLA-174, where per-series corrections lost to the plain mid. The monitor is therefore an alarm for a broken feed or a settlement change, not a probability input.

**By series and side, tight legs, Dec 3–26**

| Series | Side | Legs | Dates | Hit | Mid | Gap (SE) | Brier mid |
|---|---|---|---|---|---|---|---|
| KXNBA3PT | NO | 1,824 | 18 | 88.5% | 88.3¢ | +0.3 (0.9) | 0.0976 |
| KXNBA3PT | YES | 687 | 18 | 87.5% | 85.6¢ | +1.8 (0.8) | 0.1078 |
| KXNBAAST | NO | 1,294 | 18 | 87.6% | 88.6¢ | −1.0 (0.8) | 0.1050 |
| KXNBAAST | YES | 637 | 18 | 88.1% | 88.1¢ | −0.1 (1.0) | 0.1028 |
| KXNBAPTS | NO | 1,676 | 18 | 87.8% | 88.0¢ | −0.3 (0.7) | 0.1052 |
| KXNBAPTS | YES | 736 | 18 | 85.1% | 85.4¢ | −0.4 (1.5) | 0.1262 |
| KXNBAREB | NO | 1,588 | 18 | 88.2% | 88.3¢ | −0.0 (0.7) | 0.1013 |
| KXNBAREB | YES | 1,122 | 18 | 87.5% | 87.3¢ | +0.3 (0.8) | 0.1063 |
| KXNHLPTS | NO | 1,584 | 15 | 89.1% | 87.4¢ | +1.8 (0.9) | 0.0967 |
| KXNCAAMBSPREAD | NO | 3,132 | 19 | 90.9% | 91.1¢ | −0.2 (0.5) | 0.0796 |
| KXNCAAMBSPREAD | YES | 483 | 19 | 92.3% | 90.5¢ | +1.8 (2.0) | 0.0673 |
| KXNCAAMBTOTAL | NO | 2,064 | 19 | 89.7% | 88.4¢ | +1.3 (1.4) | 0.0912 |
| KXNCAAMBTOTAL | YES | 2,230 | 19 | 87.3% | 88.3¢ | −1.0 (1.3) | 0.1081 |
| KXNCAAMBGAME | YES | 193 | 19 | 89.6% | 90.0¢ | −0.4 (2.3) | 0.0877 |

Two cells sit near z = 2 (NBA threes YES, NHL points NO). With 14 cells, about one is expected by chance, and neither reaches the 3-point bar.

### 6.5 Dec 26, the slate in the title

The GB-145 table counted sides at 5:00 PM PT with a 5¢ cap and games in play. The prototype's version uses the last quote before each start with a 4¢ cap, so every game counts once and pre-game.

| Series | Legs quoted | In band | Tight 80%+ | Tight 85%+ | Tight 90%+ | YES / NO | 5–7¢ | 8¢+ | Tight hit | Tight mid | Tight 90%+ hits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 251 | 175 | 164 | 119 | 82 | 44 / 120 | 10 | 1 | 90.9% | 88.0¢ | 80 of 82 |
| KXNBAAST | 184 | 133 | 127 | 91 | 49 | 46 / 81 | 4 | 2 | 87.4% | 87.5¢ | 47 of 49 |
| KXNBAPTS | 261 | 162 | 157 | 119 | 71 | 52 / 105 | 4 | 1 | 86.0% | 87.5¢ | 64 of 71 |
| KXNBAREB | 276 | 189 | 187 | 142 | 93 | 77 / 110 | 2 | 0 | 88.2% | 88.0¢ | 85 of 93 |
| KXNHLPTS | 293 | 180 | 179 | 142 | 98 | 0 / 179 | 0 | 1 | 91.1% | 88.4¢ | 95 of 98 |

All five together: 814 tight legs, 88.8% against an 87.9¢ mid; 371 of 393 (94.4%) at 90¢ and up. No empty book appeared on this date. The other 72 series of the GB-145 table cannot be rebuilt: no leg-level bids were saved for them.

### 6.6 Selection replay

The picker was replayed on each of the 19 NBA + NHL dates.

**16 legs, one per player, at most four per game, exactly 16** (17 dates produced a slip; two returned `NO_SLIP`)

| Eligible set and ranking | Hits of 272 | Hit rate | 16-for-16 slips |
|---|---|---|---|
| Any class, rank by ask | 255 | 93.8% | 7 of 17 |
| Tight, rank by ask | 258 | 94.9% | 7 of 17 |
| Tight, rank by mid (prototype) | 257 | 94.5% | 7 of 17 |
| Tight, rank by `cal_p` | 259 | 95.2% | 6 of 17 |

The four rules are indistinguishable. The prototype's lists averaged a 96.2¢ mid and hit 94.5%.

**Up to 8 NO legs, one per game** (the Kalshi booster shape)

| Eligible set and ranking | Hits of 132 | Hit rate | Perfect days of 19 |
|---|---|---|---|
| Any class, rank by ask | 119 | 90.2% | 8 |
| Tight, rank by mid (prototype) | 125 | 94.7% | 12 |

The prototype had fewer misses on 7 days, more on 1 and the same on 11: a mean of 0.32 fewer misses per day (SE 0.13; two-sided sign test p = 0.07). One leg per game forces the ungated ranking down into the legs that only look safe at the ask, which is where the gate earns its keep.

### 6.7 The top rungs, and a correction that did not work

Tight NBA + NHL legs by ask cent:

| Ask | Legs | Hit | Mid |
|---|---|---|---|
| 95¢ | 472 | 93.2% | 94.1¢ |
| 96¢ | 380 | 94.2% | 95.0¢ |
| 97¢ | 369 | 97.0% | 96.0¢ |
| 98¢ | 218 | 94.5% | 96.8¢ |

The 98¢ rung is 2.3 points short of its mid, and ranking by mid fills lists with it. I tested a walk-forward fix: for each date, shift each top cent by its mean gap on earlier dates, shrunk by n / (n + 200).

- Brier on 1,188 legs at 95¢ and up over 14 dates: 0.05094 before and after (difference −0.000009, SE 0.000054).
- 16-leg replay: 185 against 181 hits of 192. 8-leg replay: 88 against 89 of 94.

That is a null, so the correction is not in the prototype. CLA-262 reached the same place from another cut: its 98¢ NO ceilings were 5.1 points short in Dec 3–14 and 1.3 short in Dec 15–26, so the shortfall is fading rather than stable. The working assumption for any list drawn from the 95–98¢ rungs stays at about 94.5% a leg.

### 6.8 Protected YES legs

Protected is mandatory on YES player props, and no Protected book is logged, so the only evidence is placed legs: 700 unique NBA and NFL Protected YES legs asked 80–98¢, Dec 21–26.

| Ask band | Legs | Hits | Hit rate | Mean ask | Outcome minus ask |
|---|---|---|---|---|---|
| 96–98¢ | 66 | 66 | 100% | 97.0¢ | +3.0 |
| 90–95¢ | 289 | 247 | 85.5% | 92.3¢ | −6.8 |
| 80–89¢ | 345 | 278 | 80.6% | 85.2¢ | −4.6 |

**Walk-forward.** For each date with at least 100 earlier legs (Dec 22–26; 444 test legs), the band figures came only from earlier dates.

| Probability used | Brier, all 444 | 90–95¢ band (186 legs) | 80–89¢ band (199 legs) |
|---|---|---|---|
| Ask | 0.12419 | 0.1284 | 0.1568 |
| Cap: min(ask, earlier band hit rate) | 0.12279 | 0.1242 | 0.1576 |
| Offset: ask + earlier band mean of outcome − ask | 0.12132 | 0.1238 | 0.1547 |

- Offset against ask: −0.00287 (SE 0.00080, 5 dates). The offset beat the cap in both bands, so the prototype uses the offset.
- The 90–95¢ band repeated on every test date: 4 of 5, 62 of 74, 26 of 30 and 67 of 77, against a prediction of 84.6–85.4% each time.
- The 96–98¢ band went 59 of 59 on the test dates.

Cautions:

- Five test dates make the standard error itself rough.
- These legs were chosen by the production builder, not sampled.
- The Protected book's own bid was never saved, so the offset is on the ask.
- CLA-262 fitted a similar shift (−5.8¢) and found it improved Brier per unique leg but over-corrected when legs were weighted by the tickets they sat on: 171 misses against 202.6 predicted with the shift and 153.4 without. A leg-level offset is therefore not yet safe as a ticket-level miss budget.

### 6.9 Football ladder sides (totals, spreads, team totals)

This is the only on-disk snapshot with bid, ask and size for line series: 10:20 AM PT on Dec 26, six games. Five were 40 minutes to 6.7 hours from kickoff; Virginia–Northwestern was in play.

| Series | Sides in band | Tight | Thin | In play |
|---|---|---|---|---|
| KXNCAAFSPREAD | 67 | 50 | 0 | 17 |
| KXNCAAFTEAMTOTAL | 49 | 36 | 3 | 10 |
| KXNCAAFTOTAL | 39 | 28 | 1 | 10 |
| KXNFLSPREAD | 12 | 12 | 0 | 0 |
| KXNFLTEAMTOTAL | 11 | 11 | 0 | 0 |
| KXNFLTOTAL | 8 | 8 | 0 | 0 |

The books are deep: no empty book and no wide quote in band.

**Outcomes of the 145 tight sides**

| Cut | Sides | Games | Hit | Mid | Gap (game-clustered SE) |
|---|---|---|---|---|---|
| All tight | 145 | 5 | 75.2% | 88.5¢ | −13.3 (8.2) |
| Spread | 62 | 5 | 72.6% | 88.6¢ | −16.0 (13.7) |
| Team total | 47 | 5 | 74.5% | 88.3¢ | −13.9 (8.6) |
| Total | 36 | 5 | 80.6% | 88.4¢ | −7.8 (8.6) |
| Ask 90¢ and up | 72 | 5 | 84.7% | 92.8¢ | −8.1 (7.5) |

By game: Illinois–North Carolina 16 of 31, James Madison–Pitt 32 of 32, Minnesota–UCF 20 of 27, Marshall–Central Michigan 19 of 24, Washington–Minnesota 22 of 31.

The 145 sides are five results, not 145. Illinois, the underdog, won by 21, and all ten "NO Illinois wins by more than X" rungs from 3.5 to 14.5 missed together. Taken the way the picker takes them:

- one side per game (highest `p_use`): 4 of 5;
- one side per game and family: 13 of 15 against a mean `p_use` of 95.2%;
- sides with a mid of 95¢ or more: 15 of 15, in 4 games.

This neither confirms nor rejects the mid for line series. It does show why `entity_key` is game plus family for lines, and why a count of tight sides by series overstates the number of independent boosters.

## 7. Shadow-output schema

One JSON object per market side, schema `cla264.series_tight.v1`, written to `shadow_series_tight_<slate>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `rule_version` | string | `cla264.series_tight.v1`, `cla264-v1` |
| `ticker`, `side` | string | Kalshi market ticker; `yes` or `no` |
| `series`, `sport`, `family` | string | Series prefix; `nba`, `nhl`, `nfl`, `ncaaf`, `ncaab`, `mlb` or `other`; family from 3.3 |
| `game_key`, `entity_key`, `ladder_key` | string | Keys from 3.3 |
| `slate_date`, `asof_ts`, `quote_ts`, `start_ts` | string | Slate date and Pacific timestamps |
| `lead_min`, `quote_age_min` | number | Minutes from the as-of time to the start; minutes since the quote was logged |
| `ask`, `bid`, `ask_size` | number or null | Selected side, dollars; displayed contracts at the ask |
| `width_c`, `mid` | number or null | Cents; dollars |
| `model_p`, `cal_p` | number or null | Raw model and production calibrated probability, carried for comparison |
| `quote_class` | string | One of the ten classes in 3.1 |
| `p_use`, `p_source` | number or null; string or null | Working probability and how it was set (3.2) |
| `audit` | string | `PASS`, `WARN` or `FAIL` |
| `kalshi_parlay_ok` | boolean | No entry in `blocks` |
| `kalshi_parlay_ok_shadow` | boolean | Also no entry in `shadow_flags` |
| `dabble_ref_ok` | boolean | Tight quote on a standard player prop |
| `blocks`, `shadow_flags` | string array | Reasons from 3.3 |
| `prot_twin_ticker`, `std_twin_ticker` | string or null | The Protected contract for a standard YES prop; the standard contract for a Protected row |
| `series_monitor` | object | `status`, `n`, `dates`, `hit`, `mid`, `gap`, `se`, `z` for the row's series and side |
| `player`, `team`, `market`, `threshold`, `event`, `game_id`, `injury` | mixed | Carried from the tracker row when present |

Companion files: `series_monitor_asof_<slate>.json` (`cla264.series_monitor.v1`), `series_table_<slate>.json` (one row per series with the counts of section 8), and `picks_shadow_<slate>.json` (`cla264.picks_shadow.v1`).

**How each consumer reads it**

- **Parlay builder.** Take rows with `kalshi_parlay_ok`; rank by `p_use`; call the picker with one leg per game for boosters. For a YES prop, follow `prot_twin_ticker`, pull that contract's own quote, classify it, and use that row. Pass `at_cap` on any rung at its exposure cap; the picker then switches player.
- **Dabble 16-leg builder.** Match each Dabble line to the Kalshi rung with the same player, stat and threshold; use `p_use` only where `dabble_ref_ok` is true; call `pick(16, 4, exact)`. `NO_SLIP` means no slip that day, never a 15-leg one.
- **Pre-bet audit.** Look up every ticket leg by ticker and side. `FAIL` or a missing row stops the ticket; `WARN` is listed for the operator; `blocks` gives the reason text. The fail on a missing bid is new relative to production: `preplacement_gate.py` lines 1147–1160 (file at 4,060 lines when read at about 8:50 AM PT today) run the width check only when a bid, a mid or a spread is supplied.
- **Post-mortem.** Join on ticker and side to settlements; report hit, gap to `p_use` and Brier by `quote_class`, series, `p_use` bucket and `p_source`, clustered on the date for props and on the game for lines.

## 8. Today's shadow file

Slate Dec 27, as of 8:15 AM PT, 3.75 hours before the first start. 1,295 legs across 19 games (12 NBA, 7 NHL); median quote age 1.8 minutes.

| Series | Legs | Games | In band | Tight 80%+ | 85%+ | 90%+ | 95%+ | Tight YES / NO | 5–7¢ | `kalshi_parlay_ok` | `dabble_ref_ok` | Mean tight `p_use` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 303 | 12 | 203 | 203 | 139 | 85 | 17 | 65 / 138 | 0 | 138 | 203 | 87.1% |
| KXNBAAST | 243 | 12 | 163 | 163 | 125 | 77 | 24 | 62 / 101 | 0 | 101 | 163 | 88.1% |
| KXNBAPTS | 303 | 12 | 185 | 185 | 132 | 70 | 11 | 60 / 125 | 0 | 125 | 185 | 87.0% |
| KXNBAREB | 337 | 12 | 216 | 216 | 163 | 101 | 24 | 94 / 122 | 0 | 122 | 216 | 87.8% |
| KXNHLPTS | 109 | 7 | 86 | 78 | 56 | 30 | 9 | 1 / 77 | 8 | 77 | 78 | 86.5% |

- 845 tight legs, 8 at 5–7¢, 442 out of band. No empty book and no missing bid this morning.
- 563 legs are eligible for a Kalshi parlay as they stand; all are NO sides. The 281 tight NBA YES props each point to a Protected twin that must be quoted and classified on its own. The one tight NHL YES prop has no Protected series.
- Every NBA and NHL monitor cell is `OK`, except NHL points YES (`INSUFFICIENT`, 5 legs).

**Picker output (shadow only, in `picks_shadow_2026-12-27.json`).**

- The 16-leg reference list filled: 16 legs from 9 games, all asked 98¢, mids 96.5–97.5¢. The product of `p_use` is 0.589; at the 94.5% the top rungs have actually delivered it is about 0.40.
- The 8-leg one-per-game NO list: 8 legs asked 98¢. In dollars, a $5.00 ticket at the product of the asks (0.851) would return $5.88 if all eight hit. At the product of the mids (0.780) its expected return is $4.58; at 94.5% a leg (0.636) it is $3.74. That is the posted price, not an RFQ quote, and it is the reason section 10 grades hit rate against `p_use` before anything is promoted.

The file is the forward test: none of the thresholds has seen this slate.

## 9. What was left out, and why

| Idea | Status |
|---|---|
| Per-series probability offsets | Not built. CLA-174 and section 6.4 both show them losing to the mid |
| Top-rung correction by ask cent | Tested walk-forward in 6.7; null; not built |
| Staleness class from quote age | Not built. CLA-185 found no calibration effect by horizon; `quote_age_min` is carried as a field |
| The lower of model and mid on every leg | Not built. CLA-261 found it loses to the mid at asks of 90¢ and up (Brier 0.0651 against 0.0629, 9,567 legs). It is kept only on empty books, where the mid is known to be 12 points high |
| Blocking Protected YES under 96¢ | Flag only (`prot_yes_below_96c`). The evidence is six dates of builder-selected legs |
| Totals, spreads, team totals | Classified and unit-tested; calibration unknown (6.9) |
| Right-tail breakout legs | Out of reach for a quote-quality layer: it prices what the book shows and has no view on a player's ceiling |

## 10. Promotion criteria

All measured on shadow files written before the games, graded from settlements.

| Rule | Promote when | Drop or revisit when |
|---|---|---|
| `TIGHT` gate and `p_use` = mid as the ranking and audit probability | 10 new slates and 5,000 new graded tight NBA + NHL legs; overall gap within ±1.5 points; each of the four mid buckets within ±2.5; Brier of `p_use` no worse than `cal_p` + 0.0005 | Any 7-day window with a gap of −3 points or worse at z ≤ −2 |
| `EMPTY_BOOK` fail | 100 new empty-book legs asked 80–98¢ hitting under 60% | They hit within 5 points of the ask |
| `NO_BID` fail in the audit | No data bar: it closes a gap in the gate. Promote with the gate owner's review | — |
| `WIDE_5_7C` to eligible | 1,000 unique legs at 5–7¢ with a gap to the mid within ±2 points | Gap of −3 or worse |
| Protected band offset | 300 new Protected YES legs at 90–95¢ over 8 new dates, with the Protected book's own bid saved; offset Brier below ask Brier at z ≤ −2; band hit rate under 90% | Band hit rate within 2 points of the ask |
| Protected 96¢ floor as a block | The above, plus 150 new legs at 96–98¢ hitting 95% or better | 96–98¢ band under 93% |
| Line families (total, spread, team total) | 30 pre-game games per family with leg-level bid and ask saved; one side per game and family within ±5 points of `p_use` | — |
| Picker with gate and mid | On a new 15-date window, misses on one-per-game lists no higher than the ask-ranked list; exact-16 test green | More misses than the ask-ranked list at p < 0.10 |
| Series monitor | Stays an alarm. Revisit only if one cell holds `WATCH` for 5 straight dates and the next 300 legs keep the sign at 3 points or more | — |

Two prerequisites sit outside this prototype: the tracker (or the builder's live pull) must save bid, ask and size for `*PROT`, total, spread and team-total series, and the Python port must be run once (`--selftest`, then the test file) by someone with an interpreter.

## 11. Verdict by use

| Use | Verdict |
|---|---|
| Protected star floors | Useful now as a flag. Protected YES at 96–98¢ went 66 of 66; at 90–95¢, 85.5%. When the 96¢+ rung of a player is at its cap, the picker moves to another player |
| Right-tail breakouts | No contribution |
| Independent tail-total and spread boosters | Mechanics ready (classes, one side per game and family, one game per leg). Probability unverified: 5 football games, and no bids saved for NHL or NBA line series |
| Dabble 16-leg accuracy | Gives a clean reference probability and an exact-16 guard. Does not raise the hit rate of the top rungs: about 94.5% a leg under any ranking tested |
| Combo multiplier efficiency | One leg per game by default, consistent with GB-145's same-game haircut. No new multiplier data here |
| Pre-bet audit | Ready to shadow. Adds the missing-bid and empty-book failures and plain reason strings |
| Post-mortem | Ready. Class, series and bucket tables reproduce from the shadow file plus settlements |

## 12. Limits

- **The Python port has not been run.** The `jq` definitions are the tested reference. Rounding is the likeliest place for a mismatch (`jq` rounds half away from zero); the port has a helper for it and a parity test.
- **Thresholds were chosen in sample.** 4¢, 8¢ and 30¢ come from CLA-174 and CLA-213, which used the same Dec 3–26 legs. The block table shows stability, not an out-of-sample test.
- **Panel quotes are the last before the start**, not a fixed lead. CLA-213 found the class pattern unchanged at 10 minutes, 1, 3 and 6 hours.
- **Dec 26 outcomes come from ESPN box scores** (round 549), not Kalshi settlement.
- **Protected and line-series evidence is thin**: six dates of placed legs, and one football morning.
- **Selection replays are small**: 19 dates, 132 to 272 legs per rule. Differences of a few legs are noise except where a paired test is given.
- **The saved `.jq` file cannot be executed in this runner** (`jq -f` is refused). The definitions were pasted inline; the README gives each command.
- **Three shadow files now describe the same 1,295 Dec 27 tracker legs.** CLA-261 (combo eligibility lint) and CLA-262 (booster counts) each wrote one this morning under its own schema. They overlap with this one on the structural rules and the Protected 96¢ split. Before any of them is wired to a builder, one schema should be chosen as the leg feed and the others reduced to the fields only they carry. I have not attempted that merge.

## 13. Files

All under `research/claude_architect/reports/CLA-264_scripts/`.

| File | Contents |
|---|---|
| `README.md` | Commands, check values, traps |
| `cla264_stages.jq` | Executed definitions: `classify`, `monitor_cells`, `pick`, `st`, `cdiff` |
| `cla264_series_tight.py`, `test_cla264_series_tight.py` | Python port and tests. Not executed |
| `tests/vectors.json` | 40 classifier vectors |
| `stage_a_quotes_2026-12-26.jsonl`, `stage_a_quotes_2026-12-27.jsonl` | As-of quotes |
| `panel_cls.jsonl` | 32,368 classified graded legs |
| `series_monitor_asof_2026-12-27.json` | Monitor cells |
| `shadow_series_tight_2026-12-27.jsonl` | Today's shadow rows |
| `series_table_2026-12-27.json`, `picks_shadow_2026-12-27.json` | By-series table and picker output |
| `fb_markets_20261226T1820.jsonl`, `shadow_fb_dec26_graded.jsonl` | Football ladder markets and graded sides |
