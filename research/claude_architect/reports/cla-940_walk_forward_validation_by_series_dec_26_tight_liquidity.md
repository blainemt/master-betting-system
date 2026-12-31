# CLA-940: Walk-forward validation, pass 4: "By series, Dec 26 (tight liquidity)"

**Author:** Claude Architect, Worker 3. **Written:** Dec 30, 2026, 6:09 to about 6:42 AM PT.
**Reference input:** `research/discovery/all_sport_booster_universe.md` (GB-145), section 2, table "By series, Dec 26 (tight liquidity)".
**Earlier briefs on this topic:** CLA-174 (walk-forward), CLA-264 and CLA-303 (prototype), CLA-359 (leg rules), CLA-453 (post-mortem), CLA-545 (cross-sport), CLA-638 (live and sharp). This pass does not repeat them. It runs four tests none of them ran, and it runs the first of them a second time on a quoted period-market panel that a sibling brief (CLA-939) built the same morning.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Research only: no bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite database, `-wal`/`-shm` file or protected app was opened.
**Holdout:** no result for any game dated Dec 27, 2026 or later was read. Section 7.3 counts pre-game quotes (bid, ask) for Dec 27–29 games from pool builds; it reads no outcome.
**Tooling:** `python3` needed approval in this runner, so every number comes from inline `jq` over JSONL files. The Python in section 9 is a port that **has not been executed**. Programs and check values are in `CLA-940_scripts/README.md`.
**Roles:** Devon built the tests and the shadow file, Maya audited them (section 10), and Sora checked the inverse of each mechanism.

---

## 1. Summary for Blaine

The GB-145 table counts, per Kalshi series, the tight market sides at 5:00 PM PT on Dec 26 (ask 80–98c, width 5c or less, 5+ contracts shown). Six earlier briefs settled that a tight quote's mid is the leg probability and that series identity adds nothing to it. This pass asks the four questions they left open. Should the width cap differ by series? Does a thin book around a leg make a tight quote less trustworthy? Does a quote that was tight three hours before the start stay tight? Can the per-series counts be forecast for the next slate?

| # | Question | Verdict | Key evidence |
|---|---|---|---|
| 1 | Should each series get its own width cap (tighter for NBA props, looser for totals)? | **Reject. Keep one cap for every series.** | 17,958 walk-forward test legs on props and NCAAB lines. The mid is calibrated in all 13 cells of absolute width × series-relative width (every \|z\| under 1.7). At the 90%+ floor, per-series caps change the kept legs' result by 0.00 to +0.02 pp in NBA and NHL (t 0.16 to 0.25) and by −0.02 to −0.73 pp in NCAAB (t −0.10 to −1.14). On 36,141 NBA and NHL period-market line legs, per-series caps keep 64% more NBA legs and score −0.57 pp against the fixed cap (t −1.50). |
| 2 | Does a cap learned per series on earlier dates do better? | **Reject.** | The learned cap jumps between 1c and "no cap" from date to date within one series. It keeps 21% fewer NBA and NHL legs and scores −0.08 pp against the fixed 4c cap (t −0.35). |
| 3 | Does the liquidity around a leg (share of tight quotes in its game and series) change how a tight leg performs? | **Reject.** | Tight legs whose game-and-series siblings were all tight: −0.1 pp against the mid (7,732 legs). Siblings 80–99% tight: +1.1. A walk-forward offset by regime changes Brier by −0.00010 (t −0.58, 19 dates). Signs flip between NBA/NHL and NCAAB. |
| 4 | Do tight quotes stay tight from three hours out to the last quote? | **Yes: 94–98% in every series.** Early placement on a tight quote is safe. | 15,312 legs tight at T−3h. Those that stayed tight hit 87.9% against a T−3h mid of 87.7 (NBA and NHL, 8,469 legs). |
| 5 | Is a quote that was tight at T−3h and then widened still good at its ask? | **No release rule.** It looked that way in aggregate and failed the split. | 163 legs hit 90.8% against a 90.9c ask. But 84 of them come from one date, the four NBA series disagree in sign, and at the 90%+ floor the same legs hit 90.2% against 94.1c. |
| 6 | Can the by-series tight counts be forecast for the next slate? | **Yes, as a per-game rate. Not as a count.** Adopt in shadow as a planning number. | Rate × games walk-forward error is 9.3% of supply across the five NBA and NHL series (72 series-dates). Carrying the previous slate's count forward, which is how a one-day table gets used, errs by 90.2%. Date-paired t = 6.2 (16 dates). |

What this means in practice:

1. **Nothing changes in how a leg is priced.** One rule for all series still holds: the mid for quotes up to 7c wide with a real bid, `min(model, mid)` at 8c+, and no leg from an empty or one-sided book. "By series" is not a probability input in any form tested over seven briefs.
2. **"By series" is a supply input.** Each NBA game brings about 36–37 tight standard-prop sides at a 90c+ ask (3PT 9.7, REB 10.8, PTS 8.4, AST 8.3), and that rate varies only 8–15% from slate to slate. Those sides are about 12–13 distinct players. Each NHL game brings about 6 tight points ceilings. Size a ticket's multiple from games × rate, not from yesterday's table.
3. **The GB-145 table understated pre-game supply.** For the five series the tracker covers, the 5:00 PM table shows 287 tight sides at 90%+. The last pre-game quotes show 393. The table saw 73% of it, because 11 of 19 games were already in play.
4. **The supply that matters under the standing orders is small and sits in two series.** Pre-game pool builds for the Dec 27–29 slates (quotes only) show about 1.4 tight Protected YES quotes at 96c+ per NBA game, and 85% of all 96c+ Protected quotes are in rebounds and assists. Almost half of the 96c+ Protected quotes are 5–7c wide. That is the one place where a single 4c cap costs real supply. The graded evidence on those wide 96c+ legs is 26 for 26 (CLA-883), which is too thin to release them.

**Promotions:** none to live. Two shadow items: the series-supply forecast (S940-A) and a width log for 96c+ Protected quotes (S940-B). Criteria are in section 9.4.

---

## 2. What the earlier passes settled, and what was still open

| Claim | Settled by | Status going in |
|---|---|---|
| A tight quote's mid is the leg probability; the ask runs about half the width high | CLA-174, CLA-545 | Holds in NBA, NHL, NCAAB |
| Series × side corrections do not beat the mid | CLA-174, CLA-359, CLA-545 | Rejected, 7 of 8 series worse |
| Wide quotes lose against the ask; empty books fail | CLA-174, CLA-453 | Holds; on placed legs, standard wide legs also miss the mid |
| Steam and DraftKings moves add nothing to the latest tight mid | CLA-638 | Rejected as signals |
| The Dec 26 counts mix live and pre-game prices | CLA-174 | Table flagged, not corrected |

Open after six briefs, and tested here:

- **T1.** Every brief used one width threshold for all series (4c or 5c), although the series differ. Typical widths are 1–2c in NBA props and 3c in NCAAB totals.
- **T2.** No brief asked whether the state of the surrounding book matters for a leg that is itself tight.
- **T3.** CLA-638 studied price moves along the quote path, not changes of quote class.
- **T4.** No brief tested whether the table's counts carry forward, which is the only way a one-day supply table can be used.

---

## 3. Data and method

### 3.1 Inputs (all read-only)

| Source | Use | Size | Limits |
|---|---|---|---|
| `CLA-638_scripts/j638.jsonl` (built from `research/forward_tracker/log.jsonl` and `results.jsonl`) | One row per graded tracker leg: last pre-tip quote, quote at T−3h, series, side, game, outcome | 32,368 legs, 22 slate dates (Dec 3–26), 8 series | NBA points, rebounds, assists, threes; NHL points; NCAAB moneyline, spread, total. No `*PROT`, no NFL, NCAAF or MLB, no NBA or NHL game lines. Dec 26 is graded from ESPN box scores (round 549). |
| `CLA-883_scripts/s1_pool_legs215.jsonl` (flattened `data/prewarm_pool/pool_2026*.json`) | Pre-game bid and ask for Protected and line legs | 215 builds, Dec 26–29; 65 games on the Dec 27–29 slates | Quotes only. The pool is the builder's filtered candidate list, not the whole board. Used only for supply counts (section 7.3). |
| `CLA-939_scripts/per939_raw.jsonl` (sibling brief, same morning) | Quoted Kalshi period markets with settlement: NBA quarters and halves, NHL periods | 83,621 markets, 49 dates (Nov 6–Dec 26); 39,824 high-side legs at an 80–98c ask | Hourly-candle close at least 2 h before the start. Many rungs per game, so every z is game-clustered. Used in section 4.4 and 8.4. |
| `CLA-883_scripts/o1_graded_prot_by_width.json`, `CLA-545_scripts/p10_placed_family_by_sport.json` | Graded placed Protected and tail-total legs by width | 161 pre-game Protected legs; 76 NBA tail-total legs | Cited, not re-run |
| `research/discovery/all_sport_booster_universe.md` | The Dec 26 by-series counts | 5 series overlap the tracker | Counts only |

NCAAB legs are evidence only. NCAAB stays out of Kalshi parlays.

### 3.2 Definitions

- **Width:** ask minus bid on the leg's own side, in cents.
- **Quote class** (unchanged from CLA-264): `NO_BID`; `OUT_OF_BAND` (ask under 80c or over 98c); `EMPTY_BOOK` (bid under 30c); `WIDE_BB` (width 8c+); `WIDE_5_7` (5–7c); `TIGHT` (4c or less).
- **In band, bid-backed:** `TIGHT`, `WIDE_5_7` or `WIDE_BB`. 21,008 legs.
- **Mid:** (ask + bid) / 2.
- **T−3h quote:** the last tracker quote at least 180 minutes before the start. 27,844 legs have one.
- **Gap:** hit rate minus price, in percentage points. **z:** game-clustered. **t:** paired across slate dates.
- **Series-relative width (T1):** the leg's width compared with the 90th and 95th percentile of width among in-band bid-backed legs of the same series on strictly earlier slate dates.
- **Game-series tight share (T2):** among the in-band legs of the same game and series at T−3h, the share that were `TIGHT`, leaving out the leg itself. Not defined when fewer than 3 such siblings exist.
- **Supply (T4):** per series and slate, the number of `TIGHT` legs with ask at or above 80c, 90c and 95c, and the number of games.

### 3.3 Walk-forward design

Slate dates are processed in order. Every fitted quantity for a test date uses only strictly earlier dates: the width percentiles, the learned caps, the regime offsets and the supply rates. Tracker grades arrive the next morning, so earlier dates were known in time. A date becomes a test date once three earlier dates exist, and a series needs 100 earlier in-band legs before its percentiles are used. That leaves 19 test dates and 17,958 test legs for T1. T2's bucket tables use all dates, and its offset is scored on the same 19 test dates.

---

## 4. Test 1: should the width cap differ by series?

### 4.1 The series do differ in width

Width among in-band bid-backed legs, all 22 dates:

| Series | Legs | Median | P90 | P95 | P99 | 5c or wider |
|---|---|---|---|---|---|---|
| KXNBA3PT | 2,620 | 2c | 3c | 4c | 8c | 4.2% |
| KXNBAAST | 2,038 | 1c | 3c | 5c | 10c | 5.3% |
| KXNBAPTS | 2,495 | 1c | 3c | 4c | 8c | 3.3% |
| KXNBAREB | 2,853 | 2c | 3c | 4c | 9c | 5.0% |
| KXNHLPTS | 1,618 | 2c | 3c | 3c | 5c | 1.8% |
| KXNCAAMBGAME | 193 | 1c | 1c | 1c | 2c | 0% |
| KXNCAAMBSPREAD | 3,980 | 2c | 4c | 6c | 19c | 9.2% |
| KXNCAAMBTOTAL | 5,211 | 3c | 6c | 7c | 20c | 17.6% |

A 4c quote is unusual in NHL points (beyond P95) and ordinary in NCAAB totals (inside P90). A per-series cap would be about 3c for NBA and NHL props and 5–7c for NCAAB totals. The as-of percentiles moved little across test dates: P90 stayed at 2–4c for every NBA and NHL series, 3–5c for NCAAB spreads and 5–6c for NCAAB totals.

### 4.2 Absolute width against series-relative width

Test legs only. R90 means the width is at or inside the series' as-of P90, R95 means between P90 and P95, and ROUT means beyond P95.

| Group | Absolute width | Relative | Legs | Games | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) |
|---|---|---|---|---|---|---|---|---|---|
| NBA + NHL | 4c or less | R90 | 9,658 | 192 | 88.1% | 87.7 | +0.4 (0.98) | 88.5 | −0.4 (−1.09) |
| NBA + NHL | 4c or less | R95 | 356 | 87 | 88.2% | 87.8 | +0.4 (0.29) | 89.7 | −1.5 (−1.08) |
| NBA + NHL | 4c or less | ROUT | 94 | 45 | 84.0% | 86.9 | −2.9 (−0.79) | 88.9 | −4.9 (−1.34) |
| NBA + NHL | 5–7c | ROUT | 308 | 69 | 87.3% | 87.0 | +0.3 (0.19) | 89.8 | −2.4 (−1.33) |
| NBA + NHL | 8c+ | ROUT | 136 | 49 | 81.6% | 79.9 | +1.8 (0.66) | 89.4 | −7.8 (−2.74) |
| NCAAB | 4c or less | R90 | 6,252 | 535 | 89.8% | 89.7 | +0.1 (0.14) | 90.8 | −1.0 (−1.77) |
| NCAAB | 4c or less | R95 | 56 | 42 | 94.6% | 92.8 | +1.9 (0.60) | 94.7 | −0.1 (−0.03) |
| NCAAB | 5–7c | R90 | 245 | 150 | 88.6% | 88.7 | −0.2 (−0.06) | 91.2 | −2.7 (−0.95) |
| NCAAB | 5–7c | R95 | 158 | 98 | 88.6% | 89.1 | −0.5 (−0.16) | 92.0 | −3.4 (−1.05) |
| NCAAB | 5–7c | ROUT | 320 | 126 | 89.7% | 88.7 | +1.0 (0.47) | 91.8 | −2.2 (−0.98) |
| NCAAB | 8c+ | ROUT | 361 | 92 | 88.1% | 84.0 | +4.1 (1.62) | 92.0 | −4.0 (−1.62) |

Two cells with fewer than 10 legs are left out (NBA + NHL 5–7c R95, 8 legs; NCAAB 4c-or-less ROUT, 6 legs).

Reading:

- **The mid is calibrated in every cell.** No gap to the mid reaches |z| 1.7.
- **The ask's error follows absolute width, not relative width.** NCAAB legs at 5–7c lose 2.2 to 3.4 pp against the ask whether that width is normal for the series (R90) or extreme (ROUT). That is the usual half-width.
- **The one cell a per-series cap would newly block is too small to act on.** These are legs at 4c or less that are wide for their series: 94 legs, mostly NHL points at 4c, at −2.9 pp against the mid (z −0.79).

### 4.3 Rule contest at the 90%+ floor

Test legs with ask 90–98c, bid-backed. "Paired" is the per-date mean of (outcome − ask) on kept legs minus the same for the fixed 4c cap, averaged over dates.

| Group | Rule | Kept legs | Hit | Gap to mid (z) | Gap to ask (z) | Brier (mid) | Paired vs 4c cap, pp (t) |
|---|---|---|---|---|---|---|---|
| NBA + NHL | No cap | 4,737 | 92.5% | +0.4 (0.88) | −0.7 (−1.54) | 0.06868 | −0.04 (−0.33) |
| NBA + NHL | **Fixed 4c** | 4,502 | 92.7% | +0.4 (0.95) | −0.5 (−1.12) | 0.06758 | n/a |
| NBA + NHL | Fixed 5c | 4,597 | 92.6% | +0.4 (0.88) | −0.5 (−1.25) | 0.06795 | −0.00 (−0.12) |
| NBA + NHL | Series P90 | 4,271 | 92.7% | +0.4 (0.99) | −0.4 (−0.94) | 0.06742 | +0.02 (0.25) |
| NBA + NHL | Series P95 | 4,464 | 92.7% | +0.4 (0.98) | −0.5 (−1.07) | 0.06756 | 0.00 (0.16) |
| NBA + NHL | Learned per series | 3,541 | 92.6% | +0.3 (0.71) | −0.4 (−0.92) | 0.06827 | −0.08 (−0.35) |
| NCAAB | No cap | 4,682 | 93.1% | +0.4 (0.85) | −1.3 (−2.56) | 0.06378 | −0.69 (−1.76) |
| NCAAB | **Fixed 4c** | 3,927 | 93.5% | +0.2 (0.48) | −0.9 (−1.68) | 0.06028 | n/a |
| NCAAB | Fixed 5c | 4,152 | 93.4% | +0.2 (0.49) | −0.9 (−1.84) | 0.06093 | −0.11 (−1.07) |
| NCAAB | Series P90 | 4,047 | 93.4% | +0.2 (0.47) | −0.9 (−1.78) | 0.06112 | −0.02 (−0.10) |
| NCAAB | Series P95 | 4,209 | 93.2% | +0.1 (0.28) | −1.1 (−2.05) | 0.06222 | −0.73 (−1.14) |
| NCAAB | Learned per series | 4,156 | 93.5% | +0.4 (0.84) | −0.9 (−1.67) | 0.06042 | −0.23 (−0.78) |

16 paired dates for NBA + NHL and 17 for NCAAB.

- No per-series rule beats the fixed 4c cap. The largest paired gain is +0.02 pp.
- **The learned cap is unstable.** Chosen on earlier dates as the cap with the best kept-leg result while keeping at least half the legs, it moved as follows across test legs: KXNBA3PT 1c, 2c, 3c, 4c and none; KXNBAAST 1c, 2c and 7c; KXNCAAMBSPREAD 2c, 4c and none. It was fitting noise.
- **Among quotes with a real bid, the width cap is worth little in hit rate:** +0.04 pp in NBA and NHL (t 0.33) and +0.69 pp in NCAAB (t 1.76). The large loss sits in empty books, not in width. Legs with an in-band ask and a bid under 30c hit 38.5% against a 93.0c ask in NBA and NHL (96 legs) and 72.2% against 90.6c in NCAAB (18 legs). The empty-book block does the heavy lifting. The 4c cap is cheap insurance, and it removes 5% of NBA and NHL supply at this floor.

### 4.4 The same test on line series (period markets)

The tracker has no game-line quotes outside NCAAB, so sections 4.1–4.3 say nothing direct about spread and total boosters. The sibling brief CLA-939 built a quoted panel of Kalshi period markets the same morning. It covers NBA quarter and half spreads, totals and winners, NBA first-half team totals, and NHL period spreads, totals and winners. Each market carries the YES bid and ask from the last hourly candle at least two hours before the start, for game dates Nov 6–Dec 26. I took the high-priced side of each market as the leg and ran T1 unchanged. 39,824 legs sit at an 80–98c ask on 49 dates, and 39,807 of them have a real bid.

These series are much wider than props:

| Series group | Legs in band | 5c or wider | 8c or wider | As-of P90 width |
|---|---|---|---|---|
| NBA period spreads | 16,015 | 37.5% | 6.6% | 4–18c |
| NBA period totals | 15,433 | 39.9% | 8.9% | 4–23c |
| NBA first-half team totals | 3,487 | 57.5% | 32.0% | 19–37c |
| NBA period winners | 1,779 | 21.8% | 1.1% | 3–9c |
| NHL period spreads | 2,019 | 4.4% | 0.0% | 3–5c |
| NHL period totals | 1,049 | 6.9% | 0.4% | 3–5c |

Here a per-series cap is not a small adjustment. A 4c cap excludes two in five NBA period-line legs, and a cap at each series' own P90 lets nearly all of them back in.

Test legs (36,141), absolute width × series-relative width. Cells with fewer than 100 legs are omitted.

| Sport | Absolute width | Relative | Legs | Games | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 4c or less | R90 | 21,054 | 320 | 88.2% | 88.0 | +0.2 (0.36) | 89.3 | −1.1 (−2.54) |
| NBA | 5–7c | R90 | 9,287 | 298 | 87.8% | 87.5 | +0.4 (0.68) | 90.4 | −2.5 (−4.79) |
| NBA | 5–7c | R95 | 308 | 109 | 91.2% | 89.8 | +1.5 (0.88) | 92.9 | −1.7 (−1.02) |
| NBA | 5–7c | ROUT | 190 | 83 | 93.2% | 91.4 | +1.7 (0.89) | 94.5 | −1.3 (−0.68) |
| NBA | 8c+ | R90 | 2,339 | 194 | 86.0% | 84.8 | +1.2 (1.31) | 90.4 | −4.4 (−4.75) |
| NBA | 8c+ | R95 | 262 | 88 | 84.0% | 83.2 | +0.7 (0.29) | 91.1 | −7.1 (−2.82) |
| NBA | 8c+ | ROUT | 336 | 66 | 77.7% | 82.5 | −4.8 (−1.90) | 91.0 | −13.3 (−5.04) |
| NHL | 4c or less | R90 | 2,257 | 284 | 86.9% | 87.9 | −0.9 (−1.53) | 89.0 | −2.1 (−3.42) |

Rule contest at ask 90–98c, with a real bid:

| Sport | Rule | Kept legs | Hit | Gap to mid (z) | Gap to ask (z) | Paired vs 4c cap, pp (t) |
|---|---|---|---|---|---|---|
| NBA | No cap | 18,591 | 91.6% | +0.1 (0.30) | −2.2 (−6.11) | −0.60 (−1.56) |
| NBA | **Fixed 4c** | 10,859 | 92.1% | −0.1 (−0.36) | −1.4 (−3.57) | n/a |
| NBA | Fixed 5c | 13,266 | 92.0% | −0.1 (−0.32) | −1.6 (−4.32) | −0.16 (−0.88) |
| NBA | Series P90 | 17,796 | 91.6% | +0.1 (0.16) | −2.1 (−5.92) | −0.57 (−1.50) |
| NBA | Series P95 | 18,211 | 91.7% | +0.1 (0.30) | −2.1 (−5.97) | −0.55 (−1.44) |
| NHL | No cap | 1,244 | 89.8% | −1.0 (−1.18) | −2.3 (−2.78) | −0.29 (−0.88) |
| NHL | **Fixed 4c** | 1,172 | 89.9% | −0.9 (−1.06) | −2.1 (−2.54) | n/a |
| NHL | Series P90 | 1,187 | 90.0% | −0.8 (−0.98) | −2.1 (−2.47) | −0.09 (−0.60) |
| NHL | Series P95 | 1,202 | 89.9% | −0.9 (−1.03) | −2.1 (−2.55) | +0.03 (0.28) |

45 paired dates for NBA and 37 for NHL.

- **The mid holds on line series too.** Every cell with a width that is normal for its series is within 1.5 pp of the mid, at 4c, at 5–7c and at 8c+.
- **The ask's error again follows absolute width:** −1.1, −2.5 and −4.4 pp for legs that are all inside their series' P90.
- **One cell leans the other way and does not replicate.** NBA period legs at 8c+ that are also beyond their series' P95 hit 4.8 pp under the mid (336 legs in 66 games, z −1.90). The matching cells in the tracker panel were positive (+1.8 for NBA and NHL props, +4.1 for NCAAB). The standing rule already prices 8c+ quotes at `min(model, mid)`, which covers it.
- **A per-series cap buys supply and nothing else.** A cap at each series' P90 keeps 64% more NBA period legs at 90%+ (17,796 against 10,859). Their hit rate is 0.5 pp lower (91.6% against 92.1%), their mid is still calibrated (+0.1), and against the ask they do 0.57 pp worse than the fixed cap's legs (t −1.50). Per leg, hit ÷ ask falls from 0.985 to 0.977.

**Verdict T1: reject per-series caps, fixed or learned, on props and on line series. Keep one cap.** If more line supply is ever wanted, these panels would point to one wider cap for every series with legs priced at the mid. CLA-453's placed-leg result (standard wide legs chosen by the builder missed even the mid) argues for caution with that too. Nothing supports a cap that varies by series.

---

## 5. Test 2: does the liquidity around a leg matter?

Tight legs (ask 80–98c), all dates, bucketed by the tight share among the leg's game-and-series siblings at T−3h.

| Group | Siblings tight at T−3h | Legs | Games | Hit | Mid | Gap to mid (z) | Gap to ask (z) |
|---|---|---|---|---|---|---|---|
| NBA + NHL | All | 7,732 | 176 | 87.5% | 87.6 | −0.1 (−0.24) | −0.9 (−2.29) |
| NBA + NHL | 80–99% | 1,326 | 50 | 89.1% | 88.0 | +1.1 (1.03) | +0.2 (0.22) |
| NBA + NHL | Under 80% | 59 | 4 | 83.1% | 86.6 | −3.5 (−0.48) | −4.5 (−0.61) |
| NBA + NHL | Not defined (under 3 siblings) | 2,036 | 33 | 88.8% | 87.6 | +1.2 (1.40) | +0.3 (0.39) |
| NCAAB | All | 4,152 | 538 | 90.1% | 90.3 | −0.2 (−0.25) | −1.1 (−1.79) |
| NCAAB | 80–99% | 884 | 213 | 87.3% | 89.0 | −1.6 (−0.99) | −2.8 (−1.69) |
| NCAAB | Under 80% | 2,560 | 399 | 89.6% | 88.6 | +1.0 (1.18) | −0.3 (−0.31) |
| NCAAB | Not defined | 506 | 246 | 90.5% | 90.2 | +0.3 (0.16) | −0.6 (−0.31) |

- There is no dose-response. In NBA and NHL the middle bucket is best. In NCAAB the middle bucket is worst and the thinnest bucket is best.
- The "under 80%" NBA and NHL cell is 59 legs from 4 games. At the 90%+ floor it is 20 legs (80.0% against a 92.4 mid, z −1.31). That is too small to call a lead.
- Using the series-day tight share in place of the game-level share gives the same picture: NBA and NHL +0.1 at high share (9,456 legs), +3.5 mid (177) and −2.0 low (164), all |z| under 1.3.
- **Walk-forward offset.** An expanding, shrunk offset to the mid per group × bucket (n / (n + 200)) changes Brier by −0.00010 against the plain mid, t −0.58 over 19 dates. That is noise.
- **Inverse check (Sora).** If a thin book made tight quotes worse, a wide leg in an otherwise tight book should be a news leg and should be worse still. NBA and NHL wide legs whose siblings were all tight: 287 legs, −0.5 pp against the mid and −4.6 against the ask (z −2.33). That is the ordinary half-width, with no extra penalty.

**Verdict T2: reject. A tight quote is as good in a thin book as in a deep one.**

---

## 6. Test 3: do tight quotes stay tight?

### 6.1 Persistence from T−3h to the last pre-tip quote

| Series | Tight at T−3h | Still tight | Went 5c+ wide | Left the 80–98c band |
|---|---|---|---|---|
| KXNBA3PT | 1,936 | 95.8% | 2.4% | 1.8% |
| KXNBAAST | 1,515 | 94.8% | 2.4% | 2.8% |
| KXNBAPTS | 1,840 | 96.3% | 1.3% | 2.5% |
| KXNBAREB | 2,112 | 96.1% | 2.4% | 1.5% |
| KXNHLPTS | 1,404 | 98.2% | 0.4% | 1.4% |
| KXNCAAMBGAME | 192 | 98.4% | 0% | 1.6% |
| KXNCAAMBSPREAD | 3,197 | 96.7% | 0.7% | 2.6% |
| KXNCAAMBTOTAL | 3,116 | 94.2% | 3.0% | 2.9% |

How the T−3h price did, by what the quote later became:

| Group | Later class | Legs | Hit | T−3h mid | Gap (z) | Last mid | Gap (z) |
|---|---|---|---|---|---|---|---|
| NBA + NHL | Stayed tight | 8,469 | 87.9% | 87.7 | +0.2 (0.45) | 87.9 | +0.1 (0.18) |
| NBA + NHL | Went wide | 163 | 90.8% | 87.4 | +3.4 (1.33) | 87.9 | +2.9 (1.10) |
| NBA + NHL | Left the band | 175 | 86.3% | 84.1 | +2.2 (0.82) | 82.0 | +4.2 (1.55) |
| NCAAB | Stayed tight | 6,215 | 89.4% | 89.5 | −0.1 (−0.17) | 89.5 | −0.1 (−0.26) |
| NCAAB | Went wide | 115 | 90.4% | 89.0 | +1.4 (0.48) | 88.8 | +1.6 (0.55) |
| NCAAB | Left the band | 175 | 81.7% | 85.8 | −4.1 (−1.39) | 84.9 | −3.2 (−1.09) |

The reverse direction also holds. Legs that were wide, out of band or unquoted at T−3h and tight at the last quote are calibrated to the last mid: +0.8 with no T−3h quote (2,364 NBA and NHL legs, z 0.97), +3.0 after a wide T−3h quote (61 legs, z 0.82), and +0.6 for NCAAB legs that tightened late (1,315 legs, z 0.58).

**What this settles.** The standing order prefers tickets placed early. A leg that is tight three hours out is tight at the start 94–98% of the time, and its T−3h mid was already the right probability. A quote that is tight at placement does not need its history checked.

This covers the standard series only. For Protected floors, CLA-938 measured a lower figure on the Dec 27–29 pool builds: 88% of qualifying Protected units still qualified 45–90 minutes later, against 97% for game-line units. That fits the wider Protected books in section 7.3. Re-quote Protected legs at submission and carry a spare player.

### 6.2 A lead that did not survive: "wide now, tight three hours ago"

The aggregate looked like a release rule for the 4c cap. NBA and NHL legs wide at the last quote, with a real bid:

| Width at last quote | Tight at T−3h? | Legs | Games | Dates | Hit | Ask | Gap to ask (z) | Gap to mid (z) |
|---|---|---|---|---|---|---|---|---|
| 5–7c | Yes | 149 | 38 | 12 | 90.6% | 90.8 | −0.2 (−0.09) | +2.5 (1.08) |
| 5–7c | No | 181 | 64 | 15 | 85.1% | 89.0 | −3.9 (−1.68) | −1.1 (−0.46) |
| 8c+ | Yes | 14 | 10 | 6 | 92.9% | 91.6 | +1.3 (0.17) | +6.5 (0.86) |
| 8c+ | No | 127 | 49 | 12 | 79.5% | 89.2 | −9.6 (−3.10) | +0.4 (0.14) |

Maya's three checks, each of which the lead fails:

1. **Concentration.** 84 of the 163 "yes" legs are from Dec 23 (74 hits). The other 11 dates carry 79 legs.
2. **Sign by series.** Against the ask: KXNBA3PT −3.8 (47 legs), KXNBAREB −4.0 (51), KXNBAAST +5.2 (37), KXNBAPTS +6.8 (23).
3. **The floor that matters.** At ask 90–98c the same legs hit 90.2% against a 94.1c ask (102 legs, −3.9) and a 91.2 mid (−1.0). The legs that were not tight at T−3h do about the same against the mid: 89.0% against 88.8 (145 legs).

**Verdict:** no release rule. A wide quote is priced at its mid whatever it was three hours earlier. The robust part of the table is the last row: persistently wide 8c+ quotes carry the ask's worst error (−9.6 pp, z −3.10) and are still honest at the mid.

---

## 7. Test 4: can the by-series counts be forecast?

A one-day table of counts is useful only if it says something about the next slate. Four forecasts of the number of tight legs per series, scored on every test date:

- **Rate × games:** tight legs per game on all earlier dates, times today's games.
- **Last rate × games:** the same using only the previous slate.
- **Count carry-forward:** the previous slate's count. This is how a one-day table gets used.
- **Mean count:** the average count on earlier dates.

### 7.1 Tight legs at a 90c+ ask, by series

| Series | Test dates | Mean count | Per-game rate (CV) | MAE: rate × games | MAE: last rate × games | MAE: count carry-forward | MAE: mean count | Error share, rate × games |
|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 15 | 69.4 | 9.71 (0.08) | 4.4 | 5.5 | 61.1 | 38.2 | 6% |
| KXNBAAST | 15 | 58.8 | 8.25 (0.14) | 5.5 | 8.6 | 53.6 | 31.4 | 9% |
| KXNBAPTS | 15 | 60.8 | 8.44 (0.15) | 6.6 | 12.5 | 56.6 | 33.3 | 11% |
| KXNBAREB | 15 | 77.2 | 10.77 (0.10) | 5.2 | 7.0 | 69.5 | 41.9 | 7% |
| KXNHLPTS | 12 | 42.4 | 6.07 (0.21) | 7.8 | 10.0 | 37.3 | 25.7 | 18% |
| KXNCAAMBSPREAD | 16 | 125.4 | 3.35 (0.31) | 29.1 | 37.7 | 126.1 | 75.2 | 23% |
| KXNCAAMBTOTAL | 16 | 116.5 | 3.23 (0.33) | 23.7 | 35.1 | 123.6 | 75.6 | 20% |
| KXNCAAMBGAME | 17 | 6.0 | 0.28 (0.51) | 2.3 | 2.0 | 5.9 | 3.4 | 39% |

"Per-game rate" is the mean over dates of tight 90c+ legs per game, and CV is its standard deviation divided by its mean. "Error share" is the sum of absolute errors divided by the sum of actual counts.

Pooled over the five NBA and NHL series (72 series-dates, 4,502 tight 90c+ legs):

| Forecast | Error share |
|---|---|
| Rate × games (expanding) | **9.3%** |
| Last rate × games | 13.9% |
| Count carry-forward | 90.2% |

Date-paired over 16 test dates: count carry-forward minus rate × games, 228 legs of absolute error per date, **t = 6.22**. Last rate minus expanding rate: 12.9 legs, t = 2.12.

Per-game rates at every floor (total tight legs divided by total games over all dates, so the 90c+ column differs slightly from the date-averaged rate above):

| Series | Ask 80c+ | Ask 90c+ | Mid 90c+ | Ask 95c+ |
|---|---|---|---|---|
| KXNBA3PT | 21.5 | 9.5 | 7.8 | 2.6 |
| KXNBAAST | 16.5 | 8.1 | 7.0 | 3.3 |
| KXNBAPTS | 20.6 | 8.3 | 6.6 | 2.1 |
| KXNBAREB | 23.2 | 10.6 | 8.6 | 3.3 |
| KXNHLPTS | 14.5 | 6.2 | 4.9 | 1.0 |
| KXNCAAMBSPREAD | 5.0 | 3.4 | 3.2 | 2.2 |
| KXNCAAMBTOTAL | 5.9 | 3.3 | 2.7 | 0.9 |

These rates describe the tracker's universe (the legs the forward tracker logs), not the whole Kalshi board.

### 7.2 Dec 26 as the last fold, and the GB-145 table

| Series | Games | Forecast 90c+ (rates through Dec 25) | Actual pre-tip 90c+ | GB-145 5:00 PM 90%+ | Forecast 80c+ | Actual 80c+ | GB-145 80%+ |
|---|---|---|---|---|---|---|---|
| KXNBA3PT | 8 | 75.4 | 82 | 64 | 172.3 | 164 | 101 |
| KXNBAAST | 8 | 65.5 | 49 | 47 | 132.4 | 127 | 78 |
| KXNBAPTS | 8 | 66.4 | 71 | 48 | 165.5 | 157 | 93 |
| KXNBAREB | 8 | 84.0 | 93 | 64 | 185.2 | 187 | 102 |
| KXNHLPTS | 11 | 65.3 | 98 | 64 | 156.7 | 179 | 93 |
| **Four NBA series** | 8 | **291.3** | **295** | 223 | 655.4 | 635 | 374 |
| **All five** | | 356.6 | 393 | 287 | 812.1 | 814 | 467 |

- The rate forecast lands within 1.3% on the four NBA series for Dec 26 and within 0.3% at the 80c+ floor across all five.
- **NHL points beat its forecast by 50% at 90c+** (98 against 65.3). Part of that is coverage. The tracker logged 26.6 NHL points legs per game on Dec 26, against 18–24 on every earlier date. Treat the NHL rate as less settled than the NBA rates.
- **The GB-145 table shows 73% of the pre-tip tight supply at 90%+ and 57% at 80%+** for these five series. Its definition also differs (5c cap, 5+ contracts, one moment in time), so the comparison is indicative. The direction agrees with CLA-174's finding that 11 of 19 games were in play at 5:00 PM.

### 7.3 Protected and line supply from pool builds (quotes only, three slates)

For each game on the Dec 27, 28 and 29 slates I took the last pool build at least 30 minutes before the start and counted quotes. No outcome was read. The pool is the builder's filtered list, so these are floors on board supply.

| Slate | Sport | Games | Protected YES 96c+, tight | Protected YES 96c+, 5c+ wide | Protected YES 90–95c, tight | Line legs 90–98c, tight |
|---|---|---|---|---|---|---|
| Dec 27 | NBA | 12 | 17 | 25 | 80 | 34 |
| Dec 28 | NBA | 4 | 8 | 4 | 53 | 14 |
| Dec 29 | NBA | 9 | 11 | 10 | 76 | 33 |
| Dec 27 | NFL | 9 | 3 | 0 | 29 | 21 |
| Dec 28 | NFL | 1 | 1 | 0 | 6 | 3 |
| Dec 27 | NHL | 7 | no series | no series | no series | 10 |
| Dec 28 | NHL | 7 | no series | no series | no series | 10 |
| Dec 29 | NHL | 11 | no series | no series | no series | 15 |
| Dec 28–29 | NCAAF | 5 | 0 | 0 | 0 | 12 |

Per NBA game: 1.4 tight Protected YES quotes at 96c+ (range 1.2–2.0), 1.6 more at 5c+ wide, 8.4 tight at 90–95c, and 3.2 tight line legs. Per NFL game: 0.4, 0, 3.5 and 2.4. Rate × games from earlier slates gave 5.7 against 8 for Dec 28 and 14.1 against 11 for Dec 29 on NBA Protected 96c+ tight. Two forecast dates show the method runs; they are not a validation. The NHL line count is about 3 pool legs per game by construction of the pool.

Where the 96c+ Protected quotes sit (Dec 27–29, 79 quotes in 65 games):

| Series | 96c+ quotes | Tight (4c or less) | 5–7c | 8c+ |
|---|---|---|---|---|
| KXNBAREBPROT | 44 | 17 | 25 | 2 |
| KXNBAASTPROT | 23 | 16 | 6 | 1 |
| KXNFLRECPROT | 4 | 4 | 0 | 0 |
| KXNBA3PTPROT | 3 | 2 | 1 | 0 |
| KXNBAPTSPROT | 2 | 1 | 1 | 0 |
| KXNBA2DPROT, BLKPROT, STLPROT | 3 | 0 | 3 | 0 |
| **All** | **79** | **40** | **36** | **3** |

- **85% of the 96c+ Protected supply is rebounds and assists.** Points and threes floors rarely price that high.
- **49% of 96c+ Protected quotes are wider than 4c.** At 90–95c only 18% are (244 of 296 tight). Near the top of the book the bid sits back.
- Every pool line leg at 90–98c was tight: 153 of 153, median width 1c. Width is not a live question for line boosters in the pool.
- Protected series are wider than their standard twins as a class. Median width is 3c and P90 is 5–6c, against 1–2c and 3c for the standard series in section 4.1.

So the per-series cap question from section 4 has one place where it would change supply: Protected rebounds and assists at 96c+. Section 8.2 says what the graded evidence can and cannot support there.

### 7.4 Sides are not independent legs

The GB-145 table and sections 7.1–7.2 count market sides, so several rungs of one player's ladder count separately. The sibling brief CLA-938 (same morning) showed that slate miss counts behave like independent legs only after de-duplicating to one unit per player per game. The same conversion on the NBA supply here (18 dates, 117 games):

| Measure, tight quotes | Per NBA game | Dec 26 (8 games) |
|---|---|---|
| Sides at ask 90c+ (four prop series) | 36.4 | 295 |
| Distinct players with at least one such side | 12.5 | 96 |
| Distinct players with a side at ask 95c+ | 8.0 | 63 |
| YES-floor sides at ask 90c+ | 10.0 | 86 |
| Distinct players with a YES floor at ask 90c+ | 6.8 | 55 |

- One side in three (34%) is a distinct player. For sizing a ticket, the planning number is about 12–13 players per NBA game, not 36 sides.
- The player counts forecast as well as the side counts: rate × games has a 6% error share for both rows (15 test dates).
- The YES-floor row is the standard twin of the Protected floor supply. About 7 players per game carry a tight 90c+ floor on the standard series. The pool shows about 1.4 Protected quotes per game clearing 96c+ and tight (section 7.3).

---

## 8. What this means for each leg type

All rows below are walk-forward test legs with ask 90–98c and a real bid, split at the 4c cap.

| Leg class | Width | Legs | Games | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) | Brier (mid) |
|---|---|---|---|---|---|---|---|---|---|
| NBA YES floors (standard twins of Protected) | 4c or less | 1,106 | 110 | 91.3% | 91.6 | −0.2 (−0.26) | 92.4 | −1.1 (−1.12) | 0.07902 |
| NBA YES floors | 5c+ | 46 | 25 | 89.1% | 88.2 | +1.0 (0.25) | 93.6 | −4.5 (−1.08) | 0.09225 |
| NBA NO ceilings | 4c or less | 2,887 | 110 | 93.1% | 92.7 | +0.5 (0.89) | 93.6 | −0.4 (−0.82) | 0.06376 |
| NBA NO ceilings | 5c+ | 180 | 57 | 91.1% | 90.4 | +0.8 (0.30) | 94.5 | −3.4 (−1.43) | 0.08297 |
| NHL NO ceilings (points) | 4c or less | 509 | 81 | 93.1% | 91.6 | +1.5 (1.21) | 92.6 | +0.6 (0.47) | 0.06437 |
| NCAAB total NO (tail-total proxy) | 4c or less | 910 | 436 | 91.9% | 91.9 | −0.0 (−0.01) | 93.1 | −1.3 (−0.94) | 0.07389 |
| NCAAB total NO | 5c+ | 256 | 157 | 91.4% | 89.9 | +1.5 (0.60) | 93.9 | −2.5 (−0.96) | 0.07914 |
| NCAAB total YES | 4c or less | 954 | 474 | 92.5% | 92.1 | +0.3 (0.26) | 93.4 | −0.9 (−0.75) | 0.06918 |
| NCAAB spread NO | 4c or less | 1,719 | 505 | 94.4% | 94.3 | +0.1 (0.15) | 95.3 | −0.9 (−1.34) | 0.05199 |
| NCAAB spread NO | 5c+ | 181 | 90 | 91.7% | 92.0 | −0.3 (−0.13) | 95.7 | −3.9 (−1.80) | 0.07720 |
| NCAAB spread YES | 4c or less | 287 | 151 | 96.2% | 94.1 | +2.0 (1.32) | 95.1 | +1.1 (0.72) | 0.03664 |

At 95–98c and tight: NBA and NHL hit 94.7% against a 95.3 mid (−0.6, z −0.95) and a 96.2c ask (−1.6, z −2.49) on 1,310 legs. NCAAB hit 95.7% against 95.6 and 96.7c (1,889 legs). CLA-174's "95%+ is a 94.6% leg" holds on the test folds.

### 8.1 90%+ legs

A tight "90%+" leg is a 92.7% leg in NBA and NHL (4,502 test legs) and its mid is within 0.4 pp. None of this pass's four tests moves that number. Hit rate does not improve from any per-series or regime rule. Brier changes are in the fifth decimal.

### 8.2 Protected star floors

- The tracker logs no `*PROT` quotes, so T1–T3 run on the standard twins. On those, YES floors at 90%+ are calibrated to the mid (−0.2 pp, 1,106 legs) at any width with a real bid.
- On graded placed Protected legs with a pool width (CLA-883, pre-game, Dec 23–26): **96c+ tight 10 of 10, and 96c+ at 5c+ wide 26 of 26.** Under 96c: tight 87.3% against an 86.0 mid (71 legs), wide 84.6% against 85.4 (52 legs). Width shows no effect inside Protected, as CLA-453 found. The price band is what matters.
- **The 96c gate stands, and the 4c cap stays on Protected for now.** 26 clean legs put the 95% upper bound on the miss rate of wide 96c+ Protected legs near 11%. That cannot separate "as good as tight" from "four points worse". A release would roughly double the 96c+ Protected supply (36 wide and 40 tight in section 7.3), so it is worth measuring. It is shadow item S940-B.
- **Switch-player rule.** At about 1.4 tight 96c+ Protected quotes per NBA game, concentrated in rebounds and assists, a capped rung usually has no same-game replacement. Switching players will mostly mean switching games. That is what the standing rule intends, and it is one more reason to size the ticket from games × rate.

### 8.3 NO ceilings

Standard NO ceilings are calibrated to the mid when tight (NBA +0.5, NHL +1.5, neither significant). CLA-174's standing NHL lead (KXNHLPTS NO, +1.8 against the mid) shows up again at +1.5 on the test folds, still short of z 2. The standing order against player NO ceiling traps is unchanged. Nothing here argues for or against it on calibration grounds.

### 8.4 Tail-total and spread boosters

- The only tail-total series with a bid history is NCAAB totals, which stay out of live tickets. They are calibrated to the mid at any width with a real bid. Their natural width is larger (P90 of 6c), and legs at that width still lose about half the width against the ask (−2.5 pp). So a looser cap for totals buys supply at a known cost. With the mid as the leg probability, the cap matters little either way.
- **Period totals and spreads now have quote evidence** (section 4.4 panel, NBA and NHL together, ask 90–98c, walk-forward test dates):

  | Leg | Width | Legs | Games | Hit | Mid | Gap to mid (z) | Ask | Gap to ask (z) |
  |---|---|---|---|---|---|---|---|---|
  | Period total NO | 4c or less | 2,244 | 315 | 92.2% | 91.5 | +0.7 (0.81) | 92.9 | −0.7 (−0.80) |
  | Period total NO | 5–7c | 1,290 | 236 | 91.4% | 91.0 | +0.4 (0.37) | 93.8 | −2.4 (−2.20) |
  | Period total NO | 8c+ | 305 | 143 | 92.8% | 89.3 | +3.4 (1.67) | 94.5 | −1.7 (−0.85) |
  | Period total YES | 4c or less | 2,537 | 554 | 91.5% | 91.6 | −0.0 (−0.06) | 92.9 | −1.4 (−1.70) |
  | Period spread NO | 4c or less | 5,800 | 599 | 91.3% | 92.2 | −0.9 (−1.47) | 93.4 | −2.1 (−3.56) |
  | Period spread NO | 5–7c | 2,959 | 265 | 91.2% | 91.2 | +0.1 (0.14) | 94.1 | −2.9 (−4.46) |
  | Period spread NO | 8c+ | 532 | 142 | 89.3% | 89.9 | −0.6 (−0.34) | 94.9 | −5.6 (−3.28) |

  Period total NO legs are honest at the mid at every width. Period spread NO legs run about a point under the mid when tight, which is not significant. The first-half team-total YES cell (225 tight legs, +4.5 against the mid, z 3.09) is CLA-939's shadow lead S939-2 and is tracked there.
- Full-game NBA and NHL tail totals still have no bid history. The placed-leg evidence is unchanged from CLA-545: NBA tail-total NO, tight, 76 legs in 31 games, 92.1% against an 85.5 mid (+6.6, z 2.10). It remains a shadow lead.
- In the pool, all 153 line legs at 90–98c were tight (median 1c). For line boosters the question is price and independence (CLA-359: one rung per ladder), not liquidity.

### 8.5 Dabble 16-leg slips

Dabble has no bid or ask, so the Kalshi mid of the matching leg is the reference probability. Sixteen tight 90%+ legs at the realized 92.7% give a 29.7% clean slip. The ask-implied figure is 32.4% and the mid-implied figure is 27.7%. Use the mid. No series or regime adjustment changes any of the sixteen.

### 8.6 Combo multiplier efficiency

Hit rate divided by ask, per leg, on test legs:

- Tight 90%+ (NBA and NHL): 0.995, so ten legs keep 0.948 of the posted product.
- 5–7c: 0.972, ten legs 0.754.
- 8c+: 0.913, ten legs 0.40.
- Empty book: 0.41 on a single leg.

Ten tight legs at 92.7% are clean 46.9% of the time. Nine tight legs plus one empty-book leg are clean 19.5% of the time. The empty-book block is worth far more than any width refinement.

### 8.7 Pre-bet and post-mortem auditing

- Pre-bet: log the series-supply forecast beside the realized pool counts. A slate whose tight supply runs 30% or more under forecast is a signal to check the feed or the clock before building. Dec 26 at 5:00 PM read 27% under for 90%+, and the cause was games already in play.
- Post-mortem: record width and quote class for every Protected 96c+ quote considered, placed or not, so S940-B can be graded.

---

## 9. Implementable output

### 9.1 Feature definitions and thresholds

| Feature | Definition | Status |
|---|---|---|
| `width_c` | round(100 × (ask − bid)) on the leg's side | In use |
| `quote_class` | `NO_BID` if bid is null or 0; else `OUT_OF_BAND` if ask < 0.80 or ask > 0.98; else `EMPTY_BOOK` if bid < 0.30; else `WIDE_BB` if `width_c` ≥ 8; else `WIDE_5_7` if `width_c` ≥ 5; else `TIGHT` | In use, unchanged |
| `p_use` | mid for `TIGHT` and `WIDE_5_7`; min(model, mid) for `WIDE_BB`; none (block) for `EMPTY_BOOK` and `NO_BID` | Unchanged from CLA-545 |
| Selection cap | `width_c` ≤ 4 for every series | **Kept** |
| `series_cap_p90`, `series_cap_p95` | Width percentile of in-band bid-backed legs of the series on earlier slate dates, minimum 100 legs | **Rejected** (T1) |
| `learned_cap` | Per series, the cap in {1, 2, 3, 4, 5, 7, none} with the best earlier mean (outcome − ask) keeping at least 50% | **Rejected** (T1) |
| `gs_tight_share` | Tight share among the leg's game × series in-band siblings at T−3h, leave-one-out, minimum 3 siblings | **Rejected** (T2) |
| `was_tight_T3h` | Quote class at the last quote 180+ minutes before the start is `TIGHT` | **Rejected** as a release (T3) |
| `supply_rate_k(series)` | Σ tight legs with ask ≥ k on earlier slates ÷ Σ games on earlier slates, k ∈ {0.80, 0.90, 0.95} | **Shadow: S940-A** |
| `supply_fc_k(series, slate)` | `supply_rate_k` × games on the slate | **Shadow: S940-A** |

### 9.2 Prototype (Python, not executed)

Saved as `CLA-940_scripts/cla940_series_supply_shadow.py`. It was written against the `jq` logic that produced section 7. The saved file also holds a small `feed_check` helper for the 30% pre-bet check in section 8.7.

```python
"""cla940.series_supply.v1: per-series tight-supply forecast (shadow only).
Input rows: one dict per tracker leg with keys
  d (slate date, YYYY-MM-DD), se (series), g (game code), a (ask), b (bid).
No database access. No orders. No network."""
from collections import defaultdict

FLOORS = (0.80, 0.90, 0.95)
WIDTH_CAP_C = 4        # one cap for every series (T1)
MIN_ASOF_DATES = 3


def quote_class(ask, bid):
    if bid is None or bid <= 0:
        return "NO_BID"
    if ask < 0.80 or ask > 0.98:
        return "OUT_OF_BAND"
    if bid < 0.30:
        return "EMPTY_BOOK"
    width_c = round(100 * (ask - bid))
    if width_c >= 8:
        return "WIDE_BB"
    if width_c >= 5:
        return "WIDE_5_7"
    return "TIGHT"


def p_use(ask, bid, model_p=None):
    qc = quote_class(ask, bid)
    if qc in ("NO_BID", "EMPTY_BOOK", "OUT_OF_BAND"):
        return None                      # block
    mid = (ask + bid) / 2
    if qc == "WIDE_BB" and model_p is not None:
        return min(model_p, mid)
    return mid                           # same rule for every series


def day_table(rows):
    """(slate, series) -> games and tight counts per ask floor."""
    games = defaultdict(set)
    tight = defaultdict(lambda: {k: 0 for k in FLOORS})
    for r in rows:
        key = (r["d"], r["se"])
        games[key].add(r["g"])
        if quote_class(r["a"], r["b"]) == "TIGHT":
            for k in FLOORS:
                if r["a"] >= k - 1e-9:
                    tight[key][k] += 1
    return {key: {"games": len(games[key]), **{k: tight[key][k] for k in FLOORS}}
            for key in games}


def supply_forecast(table, series, slate, games_today):
    """Expanding per-game rate from strictly earlier slates, times today's games."""
    hist = [v for (d, s), v in table.items() if s == series and d < slate]
    if len(hist) < MIN_ASOF_DATES:
        return None
    g = sum(v["games"] for v in hist)
    out = {"schema": "cla940.series_supply.v1", "slate_date": slate, "series": series,
           "games": games_today, "asof_dates": len(hist), "asof_games": g,
           "width_cap_c": WIDTH_CAP_C, "p_rule": "mid"}
    for k in FLOORS:
        rate = sum(v[k] for v in hist) / g
        tag = str(int(round(k * 100)))
        out["rate" + tag] = round(rate, 3)
        out["fc" + tag] = round(rate * games_today, 1)
    return out
```

### 9.3 Shadow output

`CLA-940_scripts/shadow_cla940_series_supply.jsonl` was produced by the `jq` stage, not by the Python. It has one row per series per walk-forward test slate (Dec 6–26): 121 rows, 72 of them for the five NBA and NHL series.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla940.series_supply.v1` |
| `slate_date`, `series` | string | Key |
| `games` | int | Games on the slate with a leg in the series |
| `asof_dates`, `asof_games` | int | Earlier slates and games behind the rate |
| `rate80`, `rate90`, `rate95` | float | Tight legs per game at each ask floor, earlier slates only |
| `fc80`, `fc90`, `fc95` | float | Forecast count: rate × games |
| `act80`, `act90`, `act95` | int | Count at the last pre-tip quote (null until observed in forward use) |
| `width_cap_c` | int | 4, the single cap |
| `p_rule` | string | `mid` |

For S940-B, add one row per Protected YES quote at 96c+ considered at build time: `ticker`, `series`, `game`, `build_ts`, `ask`, `bid`, `width_c`, `quote_class`, `placed` (bool), and `y` (filled after settlement).

### 9.4 Promotion criteria

| Item | What it is | Promote when | Kill when |
|---|---|---|---|
| **S940-A** series-supply forecast | A planning number for ticket sizing and a pre-bet feed check. It changes no leg probability and selects no leg. | Blaine approves, and on 10 or more unseen slates the error share for the four NBA prop series at 90c+ is 15% or less, with count carry-forward still worse at date-paired t ≥ 3.0. The backtest value is 6–11% with t 6.2. | Forward error share over 25% on NBA, or the tracker's coverage per game shifts by more than 20% (the Dec 26 NHL pattern). |
| **S940-B** Protected 96c+ at 5–7c width | A possible release from the 4c cap for one leg class | Forward t ≥ 3.0 that the hit rate exceeds 95%. That takes about 175 graded legs with no miss, or about 300 with 3 misses, from at least 10 dates and 25 games. Then Blaine's yes. | 3 misses in the first 60 graded legs. |
| Per-series caps, learned caps, regime offsets, T−3h release | Rejected | Do not re-test before 20 more graded slate dates exist | n/a |

Nothing in this report goes into live parlays, Dabble slips or live model code.

---

## 10. Red-team notes and limits (Maya)

- **Multiple testing.** This pass examined about 170 outcome cells in six families: 13 + 12 for per-series caps on the tracker panel, 42 for the period-market panel, 33 for regime, 22 for persistence, 16 for the T−3h release and about 25 class cells. It also examined 98 descriptive supply cells. No outcome cell is promoted. Against the mid, the largest |z| is 3.09 (first-half team-total YES, a sibling brief's lead) and the next is 2.58. The large z values against the ask are the known half-width error. The supply test's t of 6.2 is a forecast-error comparison, not a betting edge. The ledger is `CLA-940_scripts/multiple_testing_ledger.jsonl`.
- **Power.** In NBA and NHL the paired difference against the 4c cap has a standard error of about 0.08 pp for the percentile caps and 0.23 pp for the learned cap (16 dates). Differences of about 0.25 pp and 0.7 pp would have reached t 3. Smaller effects are not excluded, and they would not matter at a 4c cap.
- **Coverage.** The tracker panel is eight standard series over 22 dates in one month. The period-market panel adds NBA and NHL period lines over 49 dates, quoted two or more hours out. Protected series, full-game NBA and NHL lines, NFL, NCAAF and MLB have no graded bid history in either. The Protected and line statements in section 7.3 rest on three slates of pool quotes and on 36 graded 96c+ legs from a sibling brief.
- **The "5 contracts shown" part of the GB-145 definition is still untested.** No history on disk records displayed size. The pool's `oi` and `vol` fields are null.
- **T−3h availability.** 4,524 legs have no quote three hours out and fall in the "not defined" rows of sections 5 and 6. They are calibrated (+0.8 pp against the mid) but cannot be bucketed.
- **As-of discipline.** The regime feature uses sibling quotes at T−3h, which are observable at placement. Supply rates use earlier slates only. The supply "actual" is counted at the last pre-tip quote, which is later than a morning build would see. Section 6.1 shows 94–98% of tight quotes persist, so the count at T−3h is close.
- **Sides against units.** Sections 7.1–7.3 count sides. Section 7.4 converts the NBA figures to distinct players. The Protected and line counts in 7.3 are still sides.
- **Pool-supply caveat.** The pool reflects the builder's filters and per-game caps (about 3 NHL legs per game). Treat section 7.3 as a floor on board supply.
- **Dec 26 grading.** Dec 26 tracker legs are graded from box scores, as in CLA-174. Dec 26 as the last fold at 90%+: 393 tight legs in 19 games hit 94.4% against a 92.3 mid (+2.1, z 1.72). The 18 legs at 5c+ hit 83.3% against a 94.1c ask.
- **Tooling.** `jq` only. The Python is unexecuted.

---

## 11. Files

All under `research/claude_architect/reports/CLA-940_scripts/`:

| File | What |
|---|---|
| `README.md` | Every `jq` program, with check values |
| `f940.jsonl` | 21,122 in-band or empty-book legs with as-of series width percentiles, learned cap, and game-series and series-day tight counts at T−3h |
| `g940.jsonl` | 39,824 period-market legs (high side, ask 80–98c) with as-of series width percentiles, built from `CLA-939_scripts/per939_raw.jsonl` |
| `a4_supply_wf.json` | Supply walk-forward by series and floor |
| `a5_persistence.json` | T−3h to last-quote class transitions with calibration |
| `shadow_cla940_series_supply.jsonl` | Shadow rows, schema `cla940.series_supply.v1` |
| `cla940_series_supply_shadow.py` | Prototype, **not executed** |
| `multiple_testing_ledger.jsonl` | Families and cell counts for this pass |
