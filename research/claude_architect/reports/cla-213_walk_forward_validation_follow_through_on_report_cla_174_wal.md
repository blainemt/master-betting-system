# CLA-213 — Follow-through on CLA-174: walk-forward validation of "By series, Dec 26 (tight liquidity)"

**Author:** Claude Architect, Worker 6. **Written:** 2026-12-27, about 3:00–3:30 AM PT.
**Reference input:** `research/claude_architect/reports/cla-174_walk_forward_validation_by_series_dec_26_tight_liquidity.md`.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research only: no bets, no RFQs, no production edits, no database opened, nothing committed.

---

## 1. Verdict

CLA-174 tested the GB-145 "tight liquidity" table and left six items open or on shadow. No new slate has been graded since (Dec 27 has not been played, and the tracker's Kalshi settlements stop at Dec 25). So this follow-through re-ran CLA-174's check values and then tested each open item on data CLA-174 did not use: quotes as they stood 10 minutes, 1 hour, 3 hours and 6 hours before the start; each leg's full quote history and raw model probability; placed ticket legs joined to the tracker quote at placement; a second Dec 26 slice; and a pre-game football ladder snapshot.

The main result changes the reason for the width rule, not the rule.

| # | Item from CLA-174 | CLA-174 status | Verdict here | Key evidence |
|---|---|---|---|---|
| 1 | Width cap of 4¢ for placement | Promote (confirm) | **Keep.** It is a price rule plus an empty-book veto, not a general safety rule. | The wide-quote shortfall is present at every checkpoint from 6 hours to 10 minutes before the start: NBA and NHL legs asked 80–98¢ with width 8¢ or more hit 58–63% against a 90–91¢ ask at all four checkpoints. |
| 2 | "Cliff at 8¢", hard veto at 8¢ | Promote | **Replace with an empty-book veto: own-side bid under 30¢.** | Of the 237 wide legs, 96 had a bid under 30¢ and hit 38.5% against a 93.0¢ ask. The 115 wide legs with a bid of 60¢ or more hit 84.3% against an 83.0¢ mid. There is no cliff at 8¢: 8–11¢ legs hit 88.3% against an 85.5¢ mid. |
| 3 | Raise the cap to 5¢ | Not enough data | **Still not promotable.** | 384 unique legs seen at exactly 5¢ hit 87.8% against an 87.5¢ mid. The criterion needs 1,000. Placed legs that were 5–7¢ wide hit 18 of 24. |
| 4 | Price legs at the mid, not the ask | Recommended | **Promote for ranking and ticket estimates.** | One hour before the start, on all 4,441 legs asked 90–98¢, the mid beats the ask on Brier by 0.00412 (SE 0.00180) and the production probability by 0.00240 (SE 0.00116). A daily top-ten replay gains 7 hits in 141 legs over ask ranking. |
| 5 | Series-and-side corrections | Reject | **Reject stands.** | The monitor run through Dec 26 raises no alert in 14 cells. |
| 6 | KXNHLPTS NO out-performing | Shadow watch | **Narrow to the 80–85¢ band. Drop it for 90%+ legs.** | At 80–85¢: +6.0 pp against the mid (SE 1.7, 386 legs). At 90¢ and above: +0.8 pp (SE 1.1, 686 legs). |
| 7 | 95–98¢ legs overpriced by the ask | Shadow flag | **Handled by pricing at the mid. The 98¢ rung alone stays on watch.** | 98¢ asks hit 94.5% (218 legs, −2.3 pp against the mid, SE 1.1). 97¢ asks hit 97.0% (369 legs). |
| 8 | Twin mid as the probability for a `*PROT` leg | Shadow field | **Keep as shadow. It fixes part of the level and none of the ranking.** | 238 pre-game protected legs with a twin quote at placement hit 86.1% against a 90.2¢ protected ask and an 88.0¢ twin mid. Brier 0.1174 against 0.1164. Inside protected asks of 90–95¢ the twin mid separates nothing: 87.9% with a twin mid of 90¢+ (66 legs), 87.5% below (56 legs). Four dates. |
| 9 | Tail-total and spread series | Not testable | **Still not testable for accuracy. Supply is now measured.** | Pre-game NFL total, spread and team-total ladders: 91–94% of sides asked 80–98¢ pass the 4¢ cap. NCAAF bowl totals and spreads: 29–37%. |
| 10 | Prototype never executed | Open | **Classifier ported to `jq` and executed.** | 18 of 18 test vectors classify as intended; a Dec 26 shadow file is written. Python is still refused in this runner. |

Five practical points follow.

1. **Rank by the mid.** Most of the gain attributed to the width gate comes from ranking by the mid in place of the ask. With mid ranking, widening the gate from 4¢ to 7¢, or to "any quote with a bid of 60¢ or more", did not change one pick in the one-hour top-ten replay.
2. **A wide quote with a real bid is an overpriced leg, not a dangerous one.** It hits at its mid. Buying it at the ask costs half the width. The 4¢ cap is right because of that cost, and because placed legs at 5–7¢ did worse than tracked ones.
3. **An empty book is the real trap.** An 80–98¢ ask over a bid under 30¢ hit 34–40% in every view. The production calibrated probability reads those legs as 83%. The raw model reads them as 36%, which is close to the truth. Under 1% of in-band legs are in this class.
4. **The gate is not what decides tickets.** Across 273 placed tickets (Dec 3–26, $645.27 staked, 4 won), one ticket lost only on a wide-quoted leg ($1.05 staked). Ten of the 15 single-miss tickets missed on a tight leg. The median ticket had 35 legs.
5. **A protected YES leg asked 90–95¢ has been an 86% leg.** 233 of 271 placed hit, and the standard twin's mid did not pick out the better ones. The 60 asked 96¢ or more all hit. CLA-210 reached the same reading.

---

## 2. What was tested

### 2.1 Open items carried over from CLA-174

- **F1.** Does the wide-quote shortfall exist at decision time, or only in the last quote before the start?
- **F2.** Where is the break: at 8¢, or somewhere else? What causes it?
- **F3.** Can the 4¢ cap move to the table's 5¢?
- **F4.** Does pricing at the mid help choose legs, or only relabel them?
- **F5.** Series monitor: any alert through Dec 26? Is the KXNHLPTS NO cell real?
- **F6.** Is the 95–98¢ shortfall a band effect or one rung?
- **F7.** Does the standard twin's mid, taken at placement time, predict protected legs better than the protected ask?
- **F8.** Do wide or late quotes explain lost tickets?
- **F9.** Is there any bid-and-ask evidence for tail-total and spread series?

### 2.2 Definitions

- **Width:** ask minus bid on the leg's own side, in cents.
- **Mid:** (ask + bid) / 2.
- **Gap:** hit rate minus a price, in percentage points (pp). Negative means the legs hit less often than the price implied.
- **SE:** standard error clustered by slate date unless stated. Where a cell has four or fewer dates I give the binomial error and say so.
- **Brier score:** mean squared error of a probability; lower is better. Differences are paired and date-clustered.
- **Checkpoint:** the quote in force at a fixed time before the scheduled start (10 minutes, 1 hour, 3 hours, 6 hours). The tracker writes a row only when a quote changes, so the checkpoint quote is the last logged row carried forward.
- **Production probability:** the tracker's `cal_p`. **Raw model:** the tracker's `model_p`.
- **Quote classes used in this report** (first match wins; section 7 has the full list):

| Class | Rule |
|---|---|
| Empty book | bid under 30¢ (ask in 80–98¢) |
| Tight | width 4¢ or less |
| 5–7¢ | width 5, 6 or 7¢ |
| Wide with a bid | width 8¢ or more and bid 30¢ or more |

### 2.3 Data

| Source | What it gives | Size | Limits |
|---|---|---|---|
| CLA-174 panels (`CLA-174_scripts/panel_ft.jsonl`, `panel_dec26.jsonl`) | Last quote before the start, bid and ask, outcome | 32,368 graded legs, 22 dates, Dec 3–26 | NBA props, NHL points, NCAAB lines only. Dec 26 graded from box scores. |
| As-of checkpoint panel (`CLA-187_scripts/asof.jsonl`) | Quote in force at 10 min, 1 h, 3 h, 6 h, 12 h, 24 h before the start | 134,472 rows, 31,103 legs, Dec 3–25 | Quotes can be hours old. No Dec 26. |
| Leg feature table (`CLA-185_scripts/featx.jsonl`) | First and last quote, number of logged quotes, hours since last change, raw model, production probability | 32,368 legs, Dec 3–26 | Same series as above. |
| All tracker quotes (`CLA-182_scripts/q.jsonl`) | Every logged quote with its time | 220,855 quotes | Pre-game only. |
| Placed ticket legs (`CLA-206_scripts/tl2.jsonl`) | Ticket, leg, side, ask, outcome, placement time | 10,772 rows with a time on 273 tickets, Dec 3–26 | No bid. Chosen by the engine. |
| Dec 26 residual slice (`CLA-205_scripts/dec26_resid_legs.jsonl`) | Contracts the tracker did not log, both sides priced | 221 sides asked 80–98¢, 21 games | One date. Two NFL games. |
| Football ladder snapshot (`data/raw/weekend_football/20261226T1820/`) | Pre-game bid and ask per rung, six NFL and NCAAF series | 2,116 markets, one snapshot at 10:20 AM PT Dec 26 | No outcomes for most games yet. |

New extract written by this brief: `CLA-213_scripts/plc_q.jsonl`, the placed ticket legs joined to the latest tracker quote at or before placement. A protected leg is joined to its standard twin (ticker with `PROT-` replaced by `-`).

MLB has no priced legs in this window. NCAAB is reported as evidence and stays excluded from Kalshi parlays.

### 2.4 Design, and what is out of sample

- Every probability compared here (ask, mid, production probability, raw model) is taken from a quote logged before the leg started. Nothing is fitted, so the comparisons are out of sample by construction. They are reported in date order by time block.
- The class thresholds of 4¢, 5¢ and 8¢ come from CLA-174. **The 30¢ bid threshold was chosen in this report after looking at the full sample.** I show it by time block (section 3.3), but it is an in-sample choice and should be read that way.
- The daily replay (section 3.6) uses only the checkpoint quote, picks at most one leg per game, and breaks ties by production probability and then ticker.
- Python and DuckDB are refused in this runner. Every number comes from single-line `jq` programs (section 10).

---

## 3. Results on tracked legs

### 3.1 CLA-174 check values reproduce

NBA and NHL legs asked 80–98¢: width 5¢ or less, 11,347 legs, hit 87.92% against an 88.54¢ ask (gap −0.62, SE 0.43). Width over 5¢: 373 legs, 72.65% against 90.66¢. Width 8¢ or more: 237 legs, 63.71% against 90.87¢. All match the CLA-174 README.

### 3.2 F1: the shortfall exists at decision time

NBA and NHL legs asked 80–98¢, classed by the width of the quote in force at each checkpoint. Dec 3–25.

| Checkpoint | Width | Legs | Dates | Hit | Ask | Gap to ask (SE) | Gap to mid (SE) |
|---|---|---|---|---|---|---|---|
| 10 min | 4¢ or less | 10,339 | 18 | 87.9% | 88.5¢ | −0.6 (0.5) | +0.2 (0.5) |
| 10 min | 5¢ | 179 | 15 | 87.2% | 89.5¢ | −2.3 (2.0) | +0.2 (2.0) |
| 10 min | 6–7¢ | 131 | 12 | 89.3% | 90.2¢ | −0.9 (4.0) | +2.3 (4.0) |
| 10 min | 8¢ or more | 232 | 14 | 62.9% | 90.8¢ | −27.8 (4.0) | −4.7 (1.9) |
| 1 hour | 4¢ or less | 9,820 | 18 | 88.0% | 88.4¢ | −0.5 (0.5) | +0.3 (0.5) |
| 1 hour | 5¢ | 93 | 15 | 90.3% | 91.6¢ | −1.3 (2.1) | +1.3 (2.1) |
| 1 hour | 6–7¢ | 45 | 9 | 88.9% | 89.0¢ | −0.1 (4.0) | +3.1 (4.0) |
| 1 hour | 8¢ or more | 146 | 13 | 59.6% | 91.1¢ | −31.5 (6.1) | −5.2 (3.4) |
| 3 hours | 4¢ or less | 7,937 | 17 | 88.0% | 88.4¢ | −0.4 (0.5) | +0.4 (0.5) |
| 3 hours | 5¢ | 33 | 10 | 78.8% | 88.6¢ | −9.9 (4.3) | −7.4 (4.3) |
| 3 hours | 6–7¢ | 23 | 11 | 91.3% | 90.4¢ | +1.0 (5.0) | +4.2 (5.1) |
| 3 hours | 8¢ or more | 118 | 11 | 58.5% | 90.5¢ | −32.0 (8.0) | −8.4 (3.7) |
| 6 hours | 4¢ or less | 6,938 | 14 | 87.9% | 88.4¢ | −0.5 (0.6) | +0.4 (0.6) |
| 6 hours | 5¢ | 100 | 10 | 88.0% | 89.8¢ | −1.8 (2.6) | +0.7 (2.6) |
| 6 hours | 6–7¢ | 53 | 10 | 84.9% | 90.3¢ | −5.4 (5.5) | −2.3 (5.5) |
| 6 hours | 8¢ or more | 124 | 10 | 62.1% | 90.6¢ | −28.5 (6.6) | −7.1 (3.7) |

- Tight legs are calibrated to the mid at every checkpoint (+0.2 to +0.4 pp).
- Legs 8¢ or wider hit 58–63% at every checkpoint. The shortfall is not created by the last quote.
- The 5¢ and 6–7¢ rows show no steady shortfall against the mid. The one bad cell (5¢ at 3 hours, 33 legs) is not repeated at the other three checkpoints.

**NCAAB lines** behave differently when wide. At the one-hour checkpoint, 501 legs 8¢ or wider hit 87.8% against a 92.2¢ ask (−4.4, SE 1.7) and 4.1 pp **above** their mid (SE 1.6). The same sign holds at all four checkpoints (+3.6 to +4.3). There the truth sits between the mid and the ask.

### 3.3 F2: the break is an empty book, not 8¢

The 237 NBA and NHL legs whose last quote was 8¢ or wider (ask 80–98¢, Dec 3–26), split by exact width.

| Width | Legs | Dates | Hit | Ask | Mid | Bid | Gap to ask (SE) | Gap to mid (SE) |
|---|---|---|---|---|---|---|---|---|
| 8–11¢ | 60 | 12 | 88.3% | 89.9¢ | 85.5¢ | 81.0¢ | −1.6 (3.4) | +2.9 (3.4) |
| 12–19¢ | 40 | 9 | 80.0% | 89.3¢ | 81.7¢ | 74.1¢ | −9.3 (5.6) | −1.7 (5.6) |
| 20–34¢ | 19 | 9 | 78.9% | 87.9¢ | 75.1¢ | 62.4¢ | −9.0 (8.8) | +3.8 (8.5) |
| 35¢ or more | 118 | 11 | 43.2% | 92.4¢ | 53.2¢ | 14.1¢ | −49.2 (4.0) | −10.0 (2.9) |

The same legs split by own-side bid, with the two model probabilities.

| Bid | Legs | Dates | Hit | Ask | Mid | Production probability | Raw model |
|---|---|---|---|---|---|---|---|
| Under 30¢ | 96 | 10 | 38.5% | 93.0¢ | 50.5¢ | 83.6% | 35.5% |
| 30–60¢ | 26 | 7 | 65.4% | 88.5¢ | 65.7¢ | 84.0% | 60.9% |
| 60–80¢ | 69 | 13 | 79.7% | 86.3¢ | 78.7¢ | 84.2% | 74.0% |
| 80¢ or more | 46 | 11 | 91.3% | 94.6¢ | 89.6¢ | 93.7% | 88.0% |

Brier score by predictor.

| Group | Legs | Ask | Production probability | Mid | Raw model | Lower of mid and raw model |
|---|---|---|---|---|---|---|
| Tight (4¢ or less) | 11,153 | 0.1037 | 0.1036 | 0.1037 | 0.1055 | 0.1054 |
| 5–7¢ | 330 | 0.1079 | 0.1079 | 0.1075 | 0.1122 | |
| 8¢+, bid 60¢ or more | 115 | 0.1327 | 0.1285 | 0.1273 | 0.1323 | |
| 8¢+, bid 30–60¢ | 26 | 0.2783 | 0.2518 | 0.2275 | 0.2015 | 0.2180 |
| 8¢+, bid under 30¢ | 96 | 0.5229 | 0.4275 | 0.2371 | 0.2168 | 0.2078 |
| All 8¢+ | 237 | 0.3067 | 0.2631 | 0.1828 | 0.1741 | 0.1724 |

Reading:

- **With a real bid, a wide leg hits at its mid.** The 115 legs with width 8¢ or more and a bid of 60¢ or more hit 84.3% against an 83.0¢ mid (+1.3, SE 2.8) and an 89.6¢ ask (−5.3, SE 2.7). The ask overstates by about half the width, as it does inside 4¢.
- **With a bid under 30¢, nothing in the quote is reliable.** Those legs hit 38.5%. The ask says 93%, the mid says 50%, the production probability says 84%. The raw model says 36% and is the best single predictor there.
- **The production probability follows the ask.** On empty books it is 45 points too high. This is the mechanism behind CLA-125's and CLA-174's wide-quote trap.
- On tight legs the raw model is the worst of the four predictors. It is only useful where the book is empty.

Why empty books hit about 40%:

- **Both sides of one empty market can be in the band.** A YES book of 7¢ bid and 86¢ ask gives a YES ask of 86¢ and a NO ask of 93¢. Of the 118 legs at 35¢ or wider, 48 are the two sides of 24 such markets, and exactly 24 of them hit. The other 70 hit 27 (38.6%) against a 91.9¢ ask.
- **They are books that never traded, not books that reacted to news.** 187 of the 237 wide legs had one logged quote and never changed; those hit 59.9% against a 91.2¢ ask. Only 29 started tight and widened later; those hit 82.8% against an 84.0¢ mid, and their ask rose 4.2¢ while their bid fell 4.0¢, leaving the mid unchanged.
- **Stale is worse.** Wide legs whose quote last changed under 2 hours before the start hit 76.2% (151 legs, mid 74.3¢). Those unchanged for 6 hours or more hit 41.2% (68 legs, mid 57.2¢).
- **It is not injury news.** Ten wide legs carried a Day-To-Day label and all ten hit. The 198 with "Not listed" hit 63.1%.

By time block (the 30¢ threshold was chosen on the whole sample, so this is a stability check, not a clean test):

| Block | Bid under 30¢: legs | Hit | Mid | Raw model | 8¢+ with bid 30¢ or more: legs | Hit | Mid | Ask |
|---|---|---|---|---|---|---|---|---|
| Dec 3–10 | 42 | 31.0% | 51.3¢ | 24.3% | 50 | 80.0% | 75.4¢ | 88.7¢ |
| Dec 11–18 | 32 | 43.8% | 50.0¢ | 46.6% | 35 | 77.1% | 81.7¢ | 89.2¢ |
| Dec 19–26 | 22 | 45.5% | 49.6¢ | 41.0% | 56 | 83.9% | 82.7¢ | 90.1¢ |

Empty books hit below 50% in all three blocks. Wide legs with a bid hit near their mid in all three.

How common: at the one-hour checkpoint, of 10,104 NBA and NHL legs asked 80–98¢, 9,820 were tight (97.2%), 138 were 5–7¢ (1.4%), 79 were wide with a bid (0.8%) and 67 were empty books (0.7%). The 67 sit on 9 dates and 19 games.

### 3.4 F3: the 5¢ question

Unique NBA and NHL legs, counted once at the latest checkpoint (10 minutes to 6 hours) at which they showed the width. Errors are binomial.

| Seen at | Legs | Dates | Hit | Ask | Mid | Gap to ask | Gap to mid (SE) |
|---|---|---|---|---|---|---|---|
| Exactly 5¢ | 384 | 16 | 87.8% | 90.0¢ | 87.5¢ | −2.2 | +0.3 (1.7) |
| 6–7¢ | 234 | 15 | 88.5% | 89.9¢ | 86.7¢ | −1.4 | +1.8 (2.2) |
| 5–7¢, ask 90¢+ | 326 | 16 | 90.8% | 94.1¢ | 91.4¢ | −3.3 | −0.6 (1.6) |
| 8¢+, bid 60¢ or more | 224 | 16 | 86.6% | 90.2¢ | 84.0¢ | −3.6 | +2.6 (2.4) |
| Bid under 30¢ | 99 | 10 | 40.4% | 93.1¢ | 50.5¢ | −52.7 | −10.1 (5.0) |

- Legs at 5¢ and at 6–7¢ hit at their mid. Nothing here says a 5¢ quote is unsafe.
- Transitions carry no warning either. Legs wide at 3 hours and tight at 10 minutes: 25 legs, 92.0% against an 86.1¢ mid. Tight at 3 hours and wide at 10 minutes: 13 legs, 92.3% against an 86.2¢ mid. Legs first quoted tight and last quoted at 5–7¢: 175 legs, 85.1% against an 87.0¢ mid (−1.8, SE 1.2).
- **The CLA-174 promotion bar for a 5¢ cap is still not met.** It asked for 1,000 legs at exactly 5¢, a gap to the mid inside ±1.5 pp, and a 95% interval that excludes −3 pp. Now: 384 legs, gap +0.3, interval about −3.0 to +3.6.
- **Placed legs point the other way.** Of placed NBA and NHL legs whose tracker quote at placement was 5–7¢ wide, 18 of 24 hit (75.0%) against mids of 87–89¢ (section 4.1). CLA-174 found placed legs at 3–5¢ ran −5.3 pp against the ask. The engine's picks in wider books do worse than the average leg in those books. That is the reason to keep 4¢.

What a 5¢ leg costs when it is bought: it hits at its mid, so paying the ask gives up about 2.5¢ of price per leg against 0.5–1.0¢ for a 1–2¢ quote.

### 3.5 F4: 90¢+ legs by quote class, one hour before the start

Legs asked 90–98¢ at the one-hour checkpoint, Dec 3–25.

| Group | Class | Legs | Dates | Hit | Ask | Mid | Gap to ask (SE) | Gap to mid (SE) | Brier: ask | Brier: mid |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA + NHL | Tight | 4,267 | 18 | 92.4% | 93.1¢ | 92.3¢ | −0.8 (0.4) | +0.1 (0.4) | 0.0702 | 0.0701 |
| NBA + NHL | 5–7¢ | 88 | 12 | 89.8% | 94.0¢ | 91.3¢ | −4.2 (1.9) | −1.5 (1.9) | 0.0909 | 0.0892 |
| NBA + NHL | Wide with a bid | 32 | 12 | 84.4% | 95.3¢ | 83.3¢ | −10.9 (7.9) | +1.1 (6.3) | 0.1456 | 0.1151 |
| NBA + NHL | Empty book | 54 | 8 | 38.9% | 96.0¢ | 51.7¢ | −57.1 (6.2) | −12.8 (6.5) | 0.5592 | 0.2481 |
| NCAAB | Tight | 4,599 | 20 | 93.2% | 94.3¢ | 93.0¢ | −1.0 (0.6) | +0.2 (0.6) | 0.0624 | 0.0622 |
| NCAAB | 5–7¢ | 929 | 18 | 91.5% | 94.2¢ | 91.4¢ | −2.7 (1.0) | +0.1 (1.0) | 0.0781 | 0.0774 |
| NCAAB | Wide with a bid | 343 | 17 | 91.3% | 95.3¢ | 87.2¢ | −4.0 (1.5) | +4.1 (1.6) | 0.0821 | 0.0827 |
| NCAAB | Empty book | 10 | 4 | 60.0% | 96.2¢ | 53.9¢ | | | | |

YES floors and NO ceilings (NBA and NHL, 90–98¢, one hour before the start):

| Class | Side | Legs | Hit | Ask | Mid | Gap to mid (SE) |
|---|---|---|---|---|---|---|
| Tight | NO (ceilings) | 3,247 | 92.6% | 93.3¢ | 92.5¢ | +0.1 (0.5) |
| Tight | YES (floors) | 1,020 | 91.6% | 92.5¢ | 91.7¢ | −0.1 (0.6) |
| 5–7¢ | NO | 73 | 91.8% | 94.3¢ | 91.6¢ | +0.2 (1.8) |
| 5–7¢ | YES | 15 | 80.0% | 92.6¢ | 89.8¢ | −9.8 (6.9) |
| Wide with a bid | NO | 26 | 84.6% | 95.3¢ | 84.1¢ | +0.5 (5.5) |
| Empty book | NO | 31 | 38.7% | 95.9¢ | 51.9¢ | −13.2 (9.3) |
| Empty book | YES | 23 | 39.1% | 96.1¢ | 51.4¢ | −12.2 (4.8) |

Tight 90¢+ legs by block: 92.0% (1,560 legs, mid 92.2¢), 92.7% (1,567 legs, mid 92.3¢), 92.4% (1,140 legs, mid 92.5¢).

**All legs asked 90–98¢, any width** (4,441 legs, 18 dates): hit 91.6%; ask 93.2¢; production probability 92.7%; mid 91.7¢.

| Predictor | Brier, all 4,441 | Brier, tight only (4,267) |
|---|---|---|
| Ask | 0.07714 | 0.07024 |
| Production probability | 0.07541 | 0.07020 |
| Mid | 0.07301 | 0.07015 |
| Mid minus ask (SE) | −0.00412 (0.00180) | −0.00009 (0.00009) |
| Mid minus production probability (SE) | −0.00240 (0.00116) | −0.00005 (0.00009) |

The whole gain of the mid comes from the 174 legs that are not tight (3.9% of legs). Inside tight quotes the three predictors are the same.

**Reliability of the mid, any width** (NBA and NHL, ask 80–98¢, one hour before the start, 10,104 legs):

| Mid | Legs | Of which tight | Mean mid | Mean ask | Production probability | Hit |
|---|---|---|---|---|---|---|
| Under 60¢ | 68 | 0 | 50.5¢ | 93.0¢ | 82.4% | 35.3% |
| 60–80¢ | 566 | 511 | 78.5¢ | 80.6¢ | 80.2% | 79.0% |
| 80–85¢ | 2,654 | 2,612 | 82.5¢ | 83.3¢ | 83.1% | 82.1% |
| 85–90¢ | 3,235 | 3,186 | 87.4¢ | 88.2¢ | 88.0% | 88.5% |
| 90–92.5¢ | 1,502 | 1,473 | 91.0¢ | 91.9¢ | 91.6% | 91.9% |
| 92.5–95¢ | 1,320 | 1,289 | 93.4¢ | 94.2¢ | 93.8% | 93.0% |
| 95¢ or more | 759 | 749 | 96.0¢ | 96.9¢ | 96.3% | 95.9% |

From 60¢ up, the mid is within 1.1 pp of the hit rate in every bucket, wide legs included. Under 60¢ (empty books) it is 15 points too high.

### 3.6 F4: daily replay, does the rule pick better legs?

Each day, from NBA and NHL legs asked 90–98¢ at the checkpoint, take the top legs under each rule, at most one per game. Days with fewer than 30 candidates are skipped. A "perfect day" means every pick hit; some days have fewer picks than the target because few games were on.

| Checkpoint, target | Rule | Days | Picks | Hits | Hit rate | Perfect days | Wide picks |
|---|---|---|---|---|---|---|---|
| 1 hour, top 10 | No gate, rank by ask | 17 | 141 | 128 | 90.8% | 9 | 13 |
| | 4¢ gate, rank by ask | 17 | 141 | 130 | 92.2% | 9 | 0 |
| | **4¢ gate, rank by mid** | 17 | 141 | **135** | **95.7%** | 11 | 0 |
| | 7¢ gate, rank by mid | 17 | 141 | 135 | 95.7% | 11 | 0 |
| | Bid 60¢+, rank by mid | 17 | 141 | 135 | 95.7% | 11 | 0 |
| 3 hours, top 10 | No gate, rank by ask | 15 | 118 | 108 | 91.5% | 7 | 10 |
| | 4¢ gate, rank by ask | 15 | 118 | 111 | 94.1% | 9 | 0 |
| | **4¢ gate, rank by mid** | 15 | 118 | **112** | **94.9%** | 10 | 0 |
| | 7¢ gate, rank by mid | 15 | 118 | 112 | 94.9% | 10 | 2 |
| | Bid 60¢+, rank by mid | 15 | 118 | 112 | 94.9% | 10 | 3 |
| 1 hour, top 16 | No gate, rank by ask | 17 | 184 | 168 | 91.3% | 8 | 18 |
| | 4¢ gate, rank by ask | 17 | 184 | 168 | 91.3% | 7 | 0 |
| | **4¢ gate, rank by mid** | 17 | 184 | **171** | **92.9%** | 7 | 0 |
| | 7¢ gate, rank by mid | 17 | 184 | 172 | 93.5% | 8 | 1 |
| | Bid 60¢+, rank by mid | 17 | 184 | 172 | 93.5% | 8 | 2 |
| 3 hours, top 16 | No gate, rank by ask | 15 | 156 | 141 | 90.4% | 6 | 13 |
| | 4¢ gate, rank by ask | 15 | 154 | 141 | 91.6% | 7 | 0 |
| | **4¢ gate, rank by mid** | 15 | 154 | **143** | **92.9%** | 8 | 0 |
| | Bid 60¢+, rank by mid | 15 | 156 | 145 | 92.9% | 8 | 5 |

Paired by day, hits per day:

| Comparison | 1 hour, top 10 | 3 hours, top 10 | 1 hour, top 16 |
|---|---|---|---|
| 4¢ gate + mid rank, minus no gate + ask rank | +0.41 (SE 0.21); better on 5 days, worse on 1 | +0.27 (SE 0.18) | +0.18 (SE 0.18) |
| Mid rank minus ask rank, both inside the 4¢ gate | +0.29 (SE 0.14); better on 4 days, worse on 0 | +0.07 (SE 0.12) | +0.18 (SE 0.10) |
| 4¢ gate minus no gate, both ranked by ask | +0.12 (SE 0.15) | +0.20 (SE 0.15) | 0.00 (SE 0.15) |

- Gate plus mid ranking picked better legs in all four runs: +7, +4, +3 and +2 hits.
- **More of the gain comes from ranking by the mid than from the gate.** Ranking by ask prefers a 98¢ ask with a 4¢ width (mid 96¢) to a 97¢ ask with a 1¢ width (mid 96.5¢).
- **With mid ranking, the width gate barely matters.** Widening it to 7¢, or to any quote with a bid of 60¢ or more, changed zero picks at one hour for the top ten and added a few picks that hit at the same rate elsewhere. Wide legs have low mids, so mid ranking leaves them out by itself.
- An earlier pass that also ranked by production probability with no gate (18 days, 144 picks) scored 133 hits with 8 wide picks, against 130 for ask ranking and 137 for gate plus mid on the same days.
- The runs share days and legs, so they are four views of one sample, not four tests. Single-run differences are about two standard errors at most.

### 3.7 Dec 26 as a holdout

**Tracker slice** (last quote before the start, box-score graded):

| Class | Legs | Hit | Ask | Mid | At 90¢+: legs | Hit | Mid |
|---|---|---|---|---|---|---|---|
| Tight | 814 | 88.8% | 88.8¢ | 87.9¢ | 393 | 94.4% | 92.3¢ |
| 5–7¢ | 20 | 80.0% | 90.2¢ | 87.5¢ | 13 | 76.9% | 90.7¢ |
| Wide with a bid | 5 | 5 of 5 | 95.8¢ | 85.2¢ | 5 | 5 of 5 | 85.2¢ |
| Empty book | 0 | | | | | | |

Tight 90¢+ legs on Dec 26: Brier 0.0530 at the ask and 0.0534 at the mid. On this one date the legs ran above both.

**Residual slice** (contracts the tracker did not log, 21 games, both sides priced; from CLA-205): 221 sides asked 80–98¢. Tight: 211 sides, 91.9% against a 93.9¢ mid. 5–7¢: 5 of 5. Wide with a bid: 5 of 5. No empty books. By sport, tight only: NBA 79 sides, 96.2% (mid 95.5¢); NHL 88 sides, 90.9% (mid 94.7¢); NFL 44 sides from two games, 86.4% (mid 89.3¢).

Dec 26 had no empty books in the band, so it does not test the new veto. It is consistent with the rest: tight legs near the mid, and the ten wide-with-a-bid legs all hit.

### 3.8 F5 and F6: series monitor, NHL NO, and the 95–98¢ band

**Monitor run** (tight legs, ask 80–98¢, Dec 3–26; alert rule from CLA-174: 1,000 legs, 10 dates, |z| of 3 or more against the mid, same sign in both halves).

| Series and side | Legs | Dates | Hit | Gap to mid (SE) | z | First half | Second half | Alert |
|---|---|---|---|---|---|---|---|---|
| KXNBA3PT NO | 1,824 | 18 | 88.5% | +0.3 (0.9) | 0.3 | −1.2 | +1.2 | no |
| KXNBA3PT YES | 687 | 18 | 87.5% | +1.8 (0.8) | 2.3 | +2.2 | +1.7 | no (687 legs) |
| KXNBAAST NO | 1,294 | 18 | 87.6% | −1.0 (0.8) | −1.3 | −2.7 | +0.1 | no |
| KXNBAAST YES | 637 | 18 | 88.1% | −0.1 (1.0) | −0.1 | −0.2 | 0.0 | no |
| KXNBAPTS NO | 1,676 | 18 | 87.8% | −0.3 (0.7) | −0.4 | 0.0 | −0.4 | no |
| KXNBAPTS YES | 736 | 18 | 85.1% | −0.4 (1.5) | −0.2 | +1.8 | −1.6 | no |
| KXNBAREB NO | 1,588 | 18 | 88.2% | 0.0 (0.7) | −0.1 | −1.7 | +1.0 | no |
| KXNBAREB YES | 1,122 | 18 | 87.5% | +0.3 (0.8) | 0.3 | −0.3 | +0.6 | no |
| KXNHLPTS NO | 1,584 | 15 | 89.1% | +1.8 (0.9) | 2.0 | +0.2 | +3.0 | no |
| KXNCAAMBGAME YES | 193 | 19 | 89.6% | −0.4 (2.3) | −0.2 | −0.1 | −0.8 | no |
| KXNCAAMBSPREAD NO | 3,132 | 19 | 90.9% | −0.2 (0.5) | −0.3 | 0.0 | −0.3 | no |
| KXNCAAMBSPREAD YES | 483 | 19 | 92.3% | +1.8 (2.0) | 0.9 | +3.0 | +1.2 | no |
| KXNCAAMBTOTAL NO | 2,064 | 19 | 89.7% | +1.3 (1.4) | 0.9 | +3.4 | −0.3 | no |
| KXNCAAMBTOTAL YES | 2,230 | 19 | 87.3% | −1.0 (1.3) | −0.8 | −2.8 | +0.4 | no |

No cell alerts. A fifteenth cell, KXNHLPTS YES, has 5 legs and a meaningless z of 28; the 1,000-leg minimum is what keeps it out, so the monitor must not print z for small cells.

**KXNHLPTS NO, by ask band** (tight legs):

| Ask band | Legs | Hit | Mid | Gap to mid (SE) |
|---|---|---|---|---|
| 80–85¢ | 386 | 87.3% | 81.4¢ | **+6.0 (1.7)** |
| 85–90¢ | 512 | 86.1% | 86.3¢ | −0.1 (2.2) |
| 90–95¢ | 573 | 92.0% | 91.0¢ | +1.0 (1.1) |
| 95–98¢ | 113 | 94.7% | 94.5¢ | +0.2 (2.4) |
| 90–98¢ | 686 | 92.4% | 91.6¢ | +0.8 (1.1) |

- The cell's +1.8 pp is carried by the 80–85¢ band. By rung: "NO 2+ points" +2.5 (SE 1.0, 1,301 legs); "NO 3+ points" −1.5 (SE 1.5, 274 legs).
- Walk-forward, using CLA-174's band-cell correction fitted on earlier dates: on 306 test legs at 80–85¢ the correction beats the mid by 0.00219 Brier (SE 0.00102), and the gap is positive on 10 of 12 test dates. On 512 test legs at 90¢ and above it does nothing (+0.00012, SE 0.00013).
- CLA-205 found the same games' deeper NHL rungs ran −3.8 pp on Dec 26.
- So for 90%+ legs there is nothing to use. The 80–85¢ result is one band of four in one cell of fifteen, with 386 legs. It stays on shadow and is outside the 90%+ leg set.

**95–98¢, by ask cent** (NBA and NHL, tight):

| Ask | Legs | Hit | Mid | Gap to ask (SE) | Gap to mid (SE) |
|---|---|---|---|---|---|
| 95¢ | 472 | 93.2% | 94.1¢ | −1.8 (1.0) | −0.9 (1.0) |
| 96¢ | 380 | 94.2% | 95.0¢ | −1.8 (1.0) | −0.8 (1.0) |
| 97¢ | 369 | 97.0% | 96.0¢ | 0.0 (0.8) | +1.0 (0.8) |
| 98¢ | 218 | 94.5% | 96.8¢ | −3.5 (1.1) | −2.3 (1.1) |
| 97–98¢ | 587 | 96.1% | 96.3¢ | −1.3 (0.7) | −0.2 (0.7) |
| 99¢ (above the cap) | 100 | 98.0% | 97.6¢ | | +0.4 (1.4) |

- Against the mid, the band is short by under 1 pp except at 98¢. Pricing at the mid already removes most of what CLA-174 flagged.
- The 98¢ rung: 218 legs, of which 195 are NBA NO ceilings hitting 93.8%. First half of the month −4.3 pp against the mid (82 legs, SE 1.9); second half −1.1 (136 legs, SE 1.4). By series: rebounds 90.6% (64 legs), assists 94.7% (76), threes 96.1% (51), points 25 of 25.
- One rung of four at z −2.1, weaker in the second half, with the neighbouring 97¢ rung above its mid. That does not justify moving the cap from 98¢ to 97¢. It stays on watch with a stated bar (section 7.5). CLA-210 flagged the same rung from the same tracker data (NBA NO ceilings asked 98–99¢: 291 of 305), so that is a second reading of one sample, not a second sample.

---

## 4. Placed legs and tickets

### 4.1 Placed legs by the tracker quote at placement

Unique placed NBA and NHL legs asked 80–98¢, Dec 3–26, each classed by the latest tracker quote at or before its placement time. Protected legs use the standard twin's quote. "No tracker quote" means the tracker never logged that contract before placement; it logs modelled rungs only.

**Standard series (2,877 legs)**

| Class at placement | Legs | Dates | Hit | Ask | Tracker mid | Gap to ask (SE) | Gap to mid (SE) |
|---|---|---|---|---|---|---|---|
| Tight | 1,750 | 13 | 89.7% | 88.7¢ | 87.8¢ | +1.0 (0.6) | +1.9 (0.6) |
| 5–7¢ | 19 | 5 | 73.7% | 89.7¢ | 87.5¢ | −16.0 (6.4) | −13.8 (6.2) |
| Wide with a bid | 3 | 1 | 3 of 3 | 87.3¢ | 84.8¢ | | |
| Empty book | 0 | | | | | | |
| No tracker quote | 986 | 13 | 89.2% | 89.2¢ | | −0.1 (0.8) | |
| Placed after the start | 119 | 6 | 82.4% | 90.5¢ | 84.5¢ | −8.2 (3.1) | −2.1 (3.3) |

At 90¢ and above: tight 807 legs, 92.6% against a 92.0¢ ask and a 91.0¢ mid (+1.6 against the mid, SE 0.6). Placed after the start: 76 legs, 85.5% against 93.2¢ (−7.7, SE 4.1).

**Protected YES (626 legs)**

| Twin class at placement | Legs | Dates | Hit | Protected ask | Twin mid | Gap to ask | Gap to twin mid |
|---|---|---|---|---|---|---|---|
| Tight | 229 | 4 | 86.0% | 90.2¢ | 88.0¢ | −4.2 | −2.0 |
| 5–7¢ | 5 | 3 | 4 of 5 | 92.0¢ | 88.6¢ | | |
| Wide with a bid | 3 | 3 | 3 of 3 | 85.3¢ | 80.7¢ | | |
| Empty book | 0 | | | | | | |
| No twin quote | 338 | 5 | 85.2% | 88.7¢ | | −3.5 | |
| Placed after the start | 51 | 3 | 86.3% | 90.0¢ | 87.4¢ | −3.7 | −1.1 |

Reading:

- **The engine has not been placing on empty books.** Zero placed legs sat on a bid under 30¢, and only 30 of 3,503 sat on a quote wider than 4¢ by the tracker's reading.
- The 24 placed legs at 5–7¢ hit 18 (75.0%). That is small, but it is the same direction as CLA-174's placed legs at 3–5¢.
- Placed tight standard legs out-hit their mid by 1.9 pp (SE 0.6, 13 dates). Protected legs ran 2.0 pp under their twin's mid on four dates. I did not look for the cause; CLA-205 treats the protected shortfall as a class effect.
- Legs placed after the scheduled start ran −8.2 pp against their ask. My join only knows the start time for legs with a tracker history, so it undercounts this class. CLA-185 used a wider join and found 211 such legs at 90¢+ running −6.2 pp; use that report for the after-start item.

### 4.2 F7: protected floors and the twin mid at placement

238 pre-game protected YES legs (ask 80–98¢) whose standard twin had a tracker quote with a bid at or before placement. Dec 21, 23, 25 and 26. Median placement was 2.2 hours before the start; the twin quote was a median 64 minutes old (90th percentile 5.1 hours). Nearly all twins were tight: 229 tight and 8 wider in the section 4.1 count, which holds 237 of these legs (the two counts differ by one leg because of de-duplication order).

| Measure | Value |
|---|---|
| Hit rate | 205 of 238 (86.1%) |
| Mean protected ask | 90.2¢ (gap −4.1 pp; binomial SE 2.1) |
| Mean twin mid at placement | 88.0¢ (gap −1.9 pp) |
| Mean premium (protected ask minus twin mid) | 2.26¢ (188 legs at 1–3¢, 43 legs at 3–5¢) |
| Brier: protected ask | 0.1174 |
| Brier: twin mid | 0.1164 |
| Brier: protected ask minus a flat 2.26¢ | 0.1161 |

| Protected ask | Twin mid at placement | Legs | Hit | Mean ask | Mean twin mid |
|---|---|---|---|---|---|
| 96–98¢ | 90¢+ | 23 | 23 (100%) | 97.3¢ | 94.7¢ |
| 90–95¢ | 90¢+ | 66 | 58 (87.9%) | 93.5¢ | 91.5¢ |
| 90–95¢ | under 90¢ | 56 | 49 (87.5%) | 90.9¢ | 88.3¢ |
| under 90¢ | under 90¢ | 93 | 75 (80.6%) | 85.8¢ | 83.6¢ |

| Date | Legs | Hit | Protected ask | Twin mid |
|---|---|---|---|---|
| Dec 21 | 17 | 70.6% | 88.1¢ | 85.4¢ |
| Dec 23 | 80 | 90.0% | 90.8¢ | 88.4¢ |
| Dec 25 | 45 | 84.4% | 88.4¢ | 86.0¢ |
| Dec 26 | 96 | 86.5% | 91.0¢ | 88.9¢ |

- The twin mid is the better-centred number: it halves the gap (−1.9 against −4.1). It does not rank legs better than the protected ask; subtracting a flat 2.26¢ from the ask scores the same. CLA-210 found the same with the twin's first and last pre-game mids (Brier 0.1140 for the ask, 0.1116 for the twin mid, 0.1113 for the ask minus 3¢).
- **Inside protected asks of 90–95¢ the twin mid separates nothing:** 87.9% with a twin mid of 90¢+ (66 legs) against 87.5% below (56 legs). The twin mid there is still 3.6 pp too high (binomial SE 3.4).
- CLA-171's split used the twin's last pre-game quote, which can post-date placement, and found 92.6% against 80.2% either side of a 90¢ twin mid. At placement time the same split gives 91.0% (89 legs) against 83.2% (149 legs), and most of that is the ask band: all 23 legs asked 96¢+ sit on the high side.
- **Every unique placed protected YES leg in this join, with or without a twin quote:** asked 96–98¢, 60 of 60 hit; asked 90–95¢, 233 of 271 (86.0%); asked 80–89¢, 247 of 299 (82.6%). That is 630 legs with the band filter applied before de-duplication; section 4.1 counts 626 the other way round. CLA-210 counted 88 of 88 and 244 of 286 from a different ledger cut. A protected YES leg asked 90–95¢ has not been a 90% leg.
- The protected book being wide tells you little about the leg. CLA-125 found 72 of 134 placed protected legs had a protected width over 4¢, yet here 229 of 238 twins were tight. The twin is where the price information is.
- Four dates and 238 legs. This remains a shadow field.

### 4.3 F8: ticket-level replay

273 placed tickets with a recorded time, Dec 3–26: 10,772 ticket legs, $645.27 staked, 4 tickets won. Median ticket length 35 legs.

| Leg class at placement | Ticket legs | Hit | Misses |
|---|---|---|---|
| Tight | 5,614 | 85.0% | 844 |
| No tracker quote | 4,475 | 85.1% | 669 |
| Placed after the start | 573 | 86.4% | 78 |
| 5–7¢ | 89 | 75.3% | 22 |
| Wide with a bid | 21 | 85.7% | 3 |
| Empty book | 0 | | 0 |

These rows count every ask, not only 80–98¢, and repeat a leg once per ticket.

| Ticket group | Tickets | Won | Staked | Lost only on legs of that class |
|---|---|---|---|---|
| At least one leg wider than 4¢ | 66 | 0 | $112.03 | 1 ticket, $1.05 |
| At least one leg placed after the start | 55 | 1 | $162.66 | 0 tickets |
| Neither | 169 | 3 | $407.87 | |
| Exactly one miss on the ticket | 15 | | $48.72 | miss was on a tight leg 10 times, a no-quote leg 4 times, a wide leg once |

- A perfect quote gate would have changed the result of at most one ticket in 273.
- Of 1,616 misses, 844 were on tight legs and 669 on legs the tracker did not quote. Wide legs account for 25.
- **Leg count is what decides these tickets.** At the tight 90¢+ hit rate of 92.4%, ten legs all hit 45.2% of the time, sixteen 28.0%, thirty-five 6.2%. At the 85.0% hit rate of all placed tight legs, thirty-five all hit 0.34% of the time.

---

## 5. F9: tail-total and spread series

**Accuracy: still not testable.** No graded bid-and-ask history exists for KXNHLTOTAL, KXNBATOTAL, KXNBATEAMTOTAL, KXNBASPREAD, KXNHLSPREAD or the football series. The only graded two-sided legs are 44 tight sides from two NFL games on Dec 26 (KXNFLSPREAD 25 sides, 84.0% against a 90.4¢ mid; KXNFLTOTAL 17 sides, 88.2% against an 88.6¢ mid; 2 moneyline sides). Sides on one ladder rise and fall together, so this is two observations, not 44.

**Supply: measured.** One pre-game snapshot of the football ladders, 10:20 AM PT Dec 26, both sides of every rung.

| Series | Markets | Events | Sides asked 80–98¢ | Tight (4¢ or less) | 5¢ | 6–7¢ | Wide with a bid | Empty | Asked 90–98¢: tight of all |
|---|---|---|---|---|---|---|---|---|---|
| KXNFLTOTAL | 247 | 13 | 103 | 94 (91%) | 2 | 2 | 5 | 0 | 55 of 61 |
| KXNFLSPREAD | 332 | 13 | 150 | 137 (91%) | 1 | 6 | 6 | 0 | 58 of 66 |
| KXNFLTEAMTOTAL | 329 | 12 | 143 | 134 (94%) | 4 | 4 | 1 | 0 | 85 of 92 |
| KXNCAAFTOTAL | 400 | 21 | 171 | 50 (29%) | 3 | 9 | 109 | 0 | 27 of 90 |
| KXNCAAFSPREAD | 609 | 21 | 290 | 106 (37%) | 12 | 25 | 147 | 0 | 55 of 123 |
| KXNCAAFTEAMTOTAL | 199 | 9 | 102 | 72 (71%) | 6 | 13 | 11 | 0 | 35 of 57 |

- **NFL ladders are tight.** 365 sides pass the 4¢ cap across 13 events, about 28 per game. A 5¢ cap would add 7.
- **NCAAF bowl ladders are mostly wide.** 228 sides pass. A 5¢ cap adds 21; a 7¢ cap adds 47 more; "any width with a bid" adds 267.
- No side in the band had a bid under 30¢. Ladder rungs do not form empty books the way single prop markets do.
- NCAAB lines (section 3.2) are the nearest evidence on wide game-line quotes: they hit above their mid and below their ask. If NCAAF ladders behave the same way, the 267 wide sides are usable legs at a probability between mid and ask. That is a hypothesis; nothing on disk tests it.

---

## 6. What this means for each leg type

**90%+ legs.** A tight NBA or NHL leg asked 90–98¢ one hour before the start hits 92.4%, against a 93.1¢ ask and a 92.3¢ mid. Estimate tickets at the mid. Choose legs by the mid.

**Protected star floors.** `*PROT` stays mandatory on every YES player prop and Protected Picks stays enabled. Three working rules, all shadow until logged at placement:

1. Estimate a protected leg's hit probability from the standard twin's mid. With no twin quote, use the protected ask minus 2.3¢. At protected asks of 90–95¢ that estimate has still been about 3 pp too high.
2. Count a protected YES leg as "90%+" only at a protected ask of 96¢ or more. Those hit 60 of 60. Protected asks of 90–95¢ hit 86.0% (233 of 271), and the twin mid did not pick out the better ones.
3. When the protected quote is wider than the cap, switch to a different player. Do not drop protection and do not move to a tighter rung. The reason is price: a wide protected quote over a tight twin is the same leg at a worse price.

**NO ceilings.** Tight NO ceilings at 90¢+ hit 92.6% against a 92.5¢ mid. An NO ceiling asked 90¢+ over a bid under 30¢ hit 38.7% (31 legs): never place it, whatever the production probability says. When the safer ceiling rung is at its exposure cap, switch to a different player.

**Right-tail breakouts.** The empty-book class is where a "ceiling" is no ceiling at all: the raw model gives those legs 36%. This is a quote-quality signal, not a breakout forecast. No series, side or width class identifies breakout risk inside tight quotes.

**Tail-total and spread boosters.** NFL ladders pass the cap on 91–94% of in-band sides, so the cap costs nothing there. NCAAF ladders pass on 29–37% for totals and spreads; that is where a cap decision matters and where there is no outcome evidence. Keep the cap, keep the BP-88 veto filters, and log bid and ask so the question can be answered.

**Combo multiplier efficiency.** Hit rate per unit of price paid, 90¢+ legs one hour before the start: tight 0.992, 5–7¢ 0.955, wide with a bid 0.886, empty book 0.405. On a $5 ticket of ten 90¢+ legs, assuming independent legs paid at the product of asks:

| Ticket | Price-implied chance | Payout on $5 | True chance all hit | Expected return on $5 |
|---|---|---|---|---|
| Ten tight legs | 49.0% | $10.20 | 45.2% | $4.61 |
| Nine tight, one 5–7¢ leg | 49.5% | $10.10 | 43.9% | $4.44 |
| Nine tight, one wide leg with a bid | 50.2% | $9.97 | 41.3% | $4.11 |
| Nine tight, one empty-book leg | 50.5% | $9.89 | 19.0% | $1.88 |

One 5–7¢ leg costs $0.17 of expected return on $5. One empty-book leg costs $2.73.

**Dabble 16-leg slips.** Dabble has no order book, so no quote class exists there and slips stay at exactly 16 legs. The top-16 replay above is on Kalshi quotes and says nothing about Dabble prices. The one idea that carries over is to rank by the best-calibrated probability available and not by the displayed price or a model edge. CLA-204 ran a top-16 replay on Kalshi legs and found the same: ranked by model edge 156 of 208 hit, ranked by mid 204 of 208.

**Pre-bet and post-mortem auditing.** Add the quote class to the pre-bet snapshot and tag every missed leg with it. Expect it to explain few losses: 25 of 1,616 misses were on wide legs. Its value is as a guard against the rare empty book and as the place where the mid is recorded for every leg.

---

## 7. Specification (version `cla213-v2`)

### 7.1 Feature definitions

All from one quote of the leg's own side, taken before placement.

| Feature | Definition |
|---|---|
| `series` | Ticker text before the first hyphen |
| `width_c` | `round((ask − bid) × 100)`; null when the bid is missing or zero |
| `mid` | `(ask + bid) / 2` |
| `lead_min` | Minutes from the quote time to the scheduled start |
| `quote_class` | First matching rule in the table below |
| `p_use` | `mid`; for `EMPTY_BOOK`, the lower of `mid` and `model_p` when the raw model is available; null for `NO_BID` |
| `twin_ticker`, `twin_mid`, `twin_class` | For a `*PROT` YES leg: the standard twin (ticker with `PROT-` replaced by `-`), its mid and its quote class at the same moment. Shadow fields. |
| `p_prot` | For a `*PROT` YES leg: `twin_mid` when `twin_class` is `TIGHT`; otherwise protected ask minus 0.023. Shadow field; still about 3 pp high at protected asks of 90–95¢. |

| Order | `quote_class` | Rule | Action |
|---|---|---|---|
| 1 | `NO_BID` | bid missing or zero | Block (fail closed) |
| 2 | `IN_PLAY_OR_AT_START` | game live or final, or `lead_min` under 5 | Not a pre-game leg; route to the live-cushion rules |
| 3 | `OUT_OF_BAND` | ask under 80¢ or over 98¢ | Not a booster leg |
| 4 | `THIN` | displayed size known and under 5 contracts | Block (untested, kept from GB-145) |
| 5 | `EMPTY_BOOK` | bid under 30¢ | **Hard veto.** Never trust ask or production probability. |
| 6 | `WIDE_BID_BACKED` | width 8¢ or more | Block on price; audit at `mid` |
| 7 | `WIDE_5_7C` | width 5–7¢ | Block on price; audit at `mid`; log for the 5¢ study |
| 8 | `TIGHT` | width 4¢ or less | Eligible; price at `mid` |

Changes from CLA-174's version 1: `WIDE_8C_PLUS` is split into `EMPTY_BOOK` and `WIDE_BID_BACKED`; `TABLE_ONLY_5C` and `WIDE_6_7C` are merged; `p_use` on an empty book uses the raw model; a ranking rule is added.

### 7.2 Thresholds

| Threshold | Value | Basis |
|---|---|---|
| Ask band | 80–98¢ | CLA-174; 98¢ rung on watch (section 3.8) |
| Width cap for placement | 4¢ | Production today. Tracked 5–7¢ legs hit at their mid, but placed ones hit 18 of 24, and the ask at 5¢ costs 2.5¢ per leg. |
| Empty-book veto | bid under 30¢ | 96 legs hit 38.5%; chosen in sample; stable in three blocks |
| Minimum lead | 5 minutes | CLA-174; too few quotes inside 10 minutes to test |
| Minimum size | 5 contracts | GB-145; untested (no size history) |
| Ranking key | `p_use` descending | Section 3.6 |
| Series or side correction | none | CLA-174; monitor has no alert |
| "90%+" label for a `*PROT` YES leg | protected ask of 96¢ or more | Section 4.2 and CLA-210; shadow |

**Production state, read about 3:10 AM PT Dec 27 (no uncommitted changes to either file):**

- `research/live_snipe/preplacement_gate.py:107` sets `OOS_MAX_SPREAD = 0.04`. The check at lines 1147–1160 fails a leg whose bid is zero or above its ask, and fails a width over 4¢. **When `bid`, `mid` and `spread` are all absent it runs no check and the leg passes.**
- `research/live_snipe/tail_total_boosters.py:59` sets `MAX_SPREAD = 0.04`. The check at lines 736–741 likewise does nothing when the spread cannot be computed.
- Both files rank and gate on other fields I did not trace. CLA-125 reported the same missing-bid gap on Dec 26.

So the cap already blocks every `EMPTY_BOOK`, `WIDE_BID_BACKED` and `WIDE_5_7C` leg **when a bid is supplied**. The one production gap this report can point to is the missing-bid path.

### 7.3 Pseudocode

```
for each candidate leg:
    q = classify(leg)                         # section 7.1, first match wins
    write shadow row q
    if q.quote_class != "TIGHT":
        drop the leg
        if it is a YES player prop: look for a different player whose
            *PROT quote is TIGHT (never drop *PROT, never move to a tighter rung)
    else:
        leg.p = q.p_use                       # the mid; no series term
        if leg is *PROT YES: also log twin_mid, twin_class, p_prot (shadow)

rank eligible legs by leg.p descending        # not by ask, not by cal_p
ticket probability = product of leg.p over independent legs
    (same-game legs: existing correlation rules)

nightly, after grades arrive:
    for each (series, side) with n >= 1000 tight legs and >= 10 dates:
        gap = mean(outcome − mid); se date-clustered; z = gap / se
        alert_for_review = |z| >= 3 and both halves share the sign
    do not print z for smaller cells
    alerts go to a human; they never change p
    also tabulate hit rate and Brier (ask, cal_p, mid) by quote_class
```

### 7.4 Prototype and shadow schema

- **Executed:** the classifier as a single-line `jq` program (`CLA-213_scripts/README.md`, program P9). It returned the intended class on 18 of 18 test vectors, including the 29¢ and 30¢ bid boundary, the 5-minute lead boundary, a zero bid and a live game.
- **Executed:** the same program over the Dec 26 tracker slice wrote `CLA-213_scripts/shadow_dec26.jsonl` (1,265 rows: 814 `TIGHT`, 20 `WIDE_5_7C`, 5 `WIDE_BID_BACKED`, 426 `OUT_OF_BAND`).
- **Not executed:** `CLA-213_scripts/cla213_quote_class_v2.py`, a Python port with a `--selftest` holding the same 18 vectors. Python is refused in this runner. First step for whoever picks it up: run `--selftest` and expect `selftest ok`.

One shadow row per candidate leg, appended to a JSONL file beside the pre-bet snapshot:

```json
{
  "ticker": "KXNBAPTS-26DEC26PHXDAL-DALZRISACHER10-20",
  "side": "no",
  "series": "KXNBAPTS",
  "slate_date": "2026-12-26",
  "quote_ts": "2026-12-26T16:13:15",
  "start_ts": "2026-12-26T17:00:00",
  "ask": 0.92, "bid": 0.89, "width_c": 3, "mid": 0.905, "p_use": 0.905,
  "model_p": null, "cal_p": 0.912,
  "ask_size": null,
  "lead_min": 46.8,
  "quote_class": "TIGHT",
  "eligible": true,
  "twin_ticker": null, "twin_mid": null,
  "reasons": ["size_unknown"],
  "rule_version": "cla213-v2"
}
```

The nightly monitor row keeps CLA-174's layout, with `rule_version` set to `cla213-v2` and `z` null when the cell has under 1,000 legs.

### 7.5 Promotion criteria

Each bar below can fail; the current reading is given so that is visible.

| Change | Requirement before it may affect a live ticket | Reading today |
|---|---|---|
| Fail closed on a missing bid | None beyond owner review; it removes an unchecked path | Recommended now |
| Empty-book hard veto (bid under 30¢) | Already enforced by the 4¢ cap whenever a bid is present | Met; name it in the audit output |
| Rank and estimate at the mid | Mid beats the production probability on Brier over all widths with a paired z of −2 or lower on 15 or more dates, and the mid-ranked daily top ten is worse than the current ranking on at most 20% of days. Then 5 new dates in shadow with total hits no lower than the current ranking. | First two parts met (z −2.1 on 18 dates; worse on 1 of 17 days against ask ranking). The 5 forward dates are still to run, and the comparison with the live ranking key has not been made. |
| Raise the cap to 5¢ | 1,000 pre-game NBA, NHL or NFL legs at exactly 5¢, gap to the mid inside ±1.5 pp, 95% interval excluding −3 pp; and placed 5–7¢ legs no worse than −3 pp against their mid on 100 or more legs | 384 legs, +0.3 pp, interval −3.0 to +3.6; placed 18 of 24. **Not met.** |
| Twin mid as the probability of a `*PROT` leg | Twin quote logged at placement on 10 or more dates and 500 or more legs; twin mid beats the protected ask on Brier with a paired z of −2 or lower | 4 dates, 238 legs, difference −0.0010. **Not met.** |
| Lower the top of the band from 98¢ to 97¢ | 500 tight legs asked 98¢, gap to the mid of −2 pp or worse with z of −3 or lower, same sign in both halves | 218 legs, −2.3 pp, z −2.1. **Not met.** |
| KXNHLPTS NO at 80–85¢ | 1,000 tight legs in the band, z of 3 or more, then 5 forward dates with the same sign | 386 legs, z 3.5. **Not met; outside the 90%+ set anyway.** |
| Any statement about a tail-total or spread series | Bid and ask logged pre-game for 10 or more dates and 500 or more legs per sport | Not started; one football snapshot exists |

---

## 8. Verdict by item

| Item | Verdict | Action |
|---|---|---|
| 4¢ width cap | **Keep** | None. Describe it as a price rule. |
| 8¢ hard veto | **Replace** with an empty-book veto at a bid under 30¢ | Rename in the audit classes; no change in what is blocked |
| Missing-bid path in the gate | **Fix recommended** | Owner to add a fail-closed branch at `preplacement_gate.py:1147` and `tail_total_boosters.py:736` |
| 5¢ cap | **Reject for now** | Keep logging 5–7¢ legs |
| Rank and estimate at the mid | **Promote to shadow ranking; production change after 5 forward dates** | Log `p_use` beside the current ranking key |
| Production probability on wide quotes | **Do not trust** | Show `mid` in every audit line |
| Series-and-side corrections | **Reject** (unchanged) | Monitor only |
| KXNHLPTS NO | **Drop for 90%+ legs; shadow at 80–85¢** | None |
| 95–98¢ band | **Price at the mid; watch 98¢** | None |
| `*PROT` twin mid | **Shadow.** It does not rescue protected asks of 90–95¢. | Log the twin quote at placement; treat only protected asks of 96¢+ as 90%+ legs |
| Tail-total and spread series | **Not testable yet** | Log bid and ask; NFL supply is ample inside the cap |
| Width as an explanation for lost tickets | **Reject** | Post-mortems should look at leg count first |

---

## 9. Limits

1. **No new graded slate.** Every result is a re-cut of Dec 3–26. Dec 26 was on disk before this test was designed and is graded from box scores.
2. **The 30¢ threshold is an in-sample choice.** The bins tried were under 30¢, 30–60¢, 60–80¢ and 80¢+. The 30–60¢ bin has 26 legs and cannot place the break more exactly.
3. **Empty books are rare and clustered:** 96 legs on 10 dates in the last-quote view, 67 on 9 dates and 19 games at one hour. Date-clustered errors on 8–10 dates are rough.
4. **Coverage is unchanged from CLA-174:** NBA points, rebounds, assists and threes, NHL points, and three NCAAB series. Nothing here validates a protected, total or spread series directly.
5. **Checkpoint quotes are carried forward** and can be hours old (median 60 minutes at the one-hour checkpoint). The tracker logs modelled rungs only, about hourly.
6. **The placed-leg join uses the tracker quote at or before placement** (median 64 minutes old for protected twins), not the book at the moment of placement. 5,048 of 10,772 ticket legs had no tracker quote or were placed after the start.
7. **Displayed size** is still not recorded anywhere.
8. **The replay runs overlap.** Four runs on the same days are one sample. The largest paired difference is about two standard errors.
9. **Looks taken:** 4 checkpoints, 4 width classes, 4 bid bins, 4 ask cents, 4 NHL bands, 15 monitor cells, 5 replay rules. Single cells near z = 2 should be read with that in mind.
10. **The Python port was not run.** The `jq` classifier was.
11. **What would change the verdicts:** forward dates on which mid ranking loses to the live ranking; a 5¢ sample of 1,000 legs with placed legs no worse than tracked ones; logged protected and tail-total quotes.

---

## 10. Reproduction

All files are in `research/claude_architect/reports/CLA-213_scripts/`.

| File | Contents |
|---|---|
| `plc_q.jsonl` | 10,772 placed ticket legs (Dec 3–26) joined to the latest tracker quote at or before placement: `tk` ticket, `m` contract, `s` side, `a` ask, `y` hit, `pt` placement time (epoch), `tip`, `prot`, `qa`/`qb` quote ask and bid (twin for protected legs), `qt` quote time, `qmp` raw model, `la`/`lb` last pre-start quote, `nq` quotes on file |
| `shadow_dec26.jsonl` | 1,265 Dec 26 tracker legs as shadow rows in the section 7.4 layout, plus `y` |
| `cla213_quote_class_v2.py` | Python port of the classifier and monitor guard. **Not executed.** |
| `README.md` | The `jq` programs behind every table, with check values |

Inputs, read only: `CLA-174_scripts/panel_ft.jsonl`, `panel_dec26.jsonl`, `wf_rows.jsonl`; `CLA-187_scripts/asof.jsonl`; `CLA-185_scripts/featx.jsonl`; `CLA-182_scripts/q.jsonl`; `CLA-206_scripts/tl2.jsonl`; `CLA-205_scripts/dec26_resid_legs.jsonl`; `data/raw/weekend_football/20261226T1820/*.json`; `research/live_snipe/preplacement_gate.py` and `tail_total_boosters.py` (read, not edited).
