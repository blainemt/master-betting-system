# CLA-303 — Implementation Prototype: Follow-through on CLA-264 (by series, tight liquidity)

Claude Architect, Worker 8. Written Dec 27 2026, 2:25–2:55 PM PT. Research and prototype only: nothing was placed, quoted or changed in production. No result for a game dated Dec 27 or later was opened.

A second pass at 2:55–3:25 PM PT re-ran every saved program against its stored output and closed the items the first pass left open. Its findings are summarised in section 1 and marked "second pass" where they appear.

## 1. Summary

CLA-264 built a leg-level quote classifier and a by-series tight-liquidity table, and left five things open: no quotes for Protected or line series, a replay that used a different quote time for every game, a Protected price offset resting on five dates, three overlapping shadow files, and a Python port nobody had run. This follow-through closes or re-measures each one. It ran end to end as `jq` on data on disk and wrote a v2 shadow file for today's slate (1,883 legs across 28 series, up from 1,295 legs across 5).

**What changed in the evidence.**

| Finding | Evidence |
|---|---|
| A tight quote's mid is still a calibrated leg probability when every leg is quoted at one build time | 30 minutes before the first start: 10,772 tight legs over 19 dates hit 87.9% against an 87.6¢ mid (gap +0.2, SE 0.4). Three hours before: 7,529 legs, 87.8% against 87.5¢ |
| An empty book is still worthless at the ask | Bid under 30¢: 95 legs hit 37.9% against a 92.9¢ ask at 30 minutes; 46 legs hit 26.1% at three hours |
| CLA-264's picker advantage does not survive the change of quote time | One-per-game 8-leg NO lists, gate and mid ranking against ask ranking: 124 against 120 of 132 at 30 minutes (better on 4 days, worse on 2); 87 of 96 against 94 of 103 at three hours |
| The top of the board hits its mid | 16-leg lists hit 264 of 272 (97.1%) and 184 of 192 (95.8%) against a 96.2¢ mean mid. CLA-264's "about 94.5%" was one draw from the same distribution |
| A Protected book is the standard book with about 1.1¢ added to each side | 258 NBA Protected YES legs this morning: own mid minus standard-twin mid 0.00¢ on average, 253 within 1¢. Width 3.65¢ against 1.44¢ |
| So a Protected ask overstates fair value by about 1.8¢ before any other effect | Protected ask minus standard mid: mean 1.8¢. Paying the ask costs about 1.9% over the mid per Protected leg, against 0.9% for a tracked standard prop and 0.6% for a spread |
| Most of the "Protected shortfall" is that half-spread | 290 graded Protected YES legs with a standard-twin quote: hit 86.2%; 4.0 points under the ask (z −2.1) but 1.7 under the twin mid (z −0.9) |
| The Protected band offset is not established | CLA-264 reported it beating the ask with an SE of 0.0008 over 5 dates. Clustered on the 33 games the SE is 0.0018 and z is −1.6 |
| The pool labelled in-play games "pregame" on Dec 26 | At 7:19 PM PT, 34 of 67 Dec 26 legs in the candidate pool were marked pregame in games that had started up to 2 hours 49 minutes earlier. A fix landed at 7:27 PM; a fallback path remains |
| The three Dec 27 shadow files agree | All three mark the same 563 legs eligible. The only difference is that CLA-261 applies no price band |

**What the v2 prototype adds.**

1. A pool adapter, so Protected, spread, total, team-total and moneyline contracts are classified on their own bid and ask.
2. A start-time rule that fails closed: a leg whose start time is unverified, or disagrees with the tracker by more than 30 minutes, cannot pass the audit.
3. A twin resolver: every standard YES prop carries its Protected contract's own quote and class, and every Protected leg carries its standard twin's mid.
4. Ladder ranks (`is_safest_rung`) and an evidence tier on every row, so one file replaces the three.

**Second pass: what was re-checked and what changed.**

- **Every saved result reproduces.** Re-run on the stored inputs, the saved programs rebuilt nine files byte for byte: the pool rows, today's shadow file, its summary, the by-series table, the pick lists, the build-time panel, the picker replay and both Protected scoring passes. The class tables, the placed-leg classes, the three-file agreement counts and the Dec 26 pool audit gave the same values. The 17-row fixture passes all 241 field checks again. No number in sections 6 to 8 changed.
- **Two latent defects found and fixed in the build stage.** Neither touches today's file: rebuilt with the corrected stage, it is byte-identical.
  - Rung ranks were sorted on `p_use`. The Protected band offset has a step at 90¢, so on a ladder that straddles 90¢ the riskier rung could be flagged `is_safest_rung`. Ranks now sort on the mid (3.3).
  - A slate with no tight row stopped the build with an error. It now writes the rows with null ranks.
- **Picker.** The saved picker also orders by `p_use`, so on such a ladder it took the riskier rung. The v2.1 picker takes only the safest tight rung of a ladder. On today's file its five lists hold the same legs as before.
- **`is_safest_rung` carries no information on Protected rows today.** The pool lists one rung per Protected ladder (465 ladders, 465 rows), so the flag is true on all 334 tight Protected rows whether or not Kalshi offers a safer rung.
- **No saved Dec 26 ticket took a leg from a mislabelled game** (6.6).
- **What `phase` gates in the placer.** Only the count of live games, which switches the late-slate leg caps on. The placer file has no start-time test of its own (6.6).
- **The v2 Python port was read in full against the `jq`.** No logic difference found. It is updated for the two fixes and is still unexecuted.

**Decisions for you.**

- **Keep it in shadow.** Nothing here is ready for live tickets. The v2 file for today is written and ungraded; it waits on your release of the Dec 27 holdout.
- **Pool start-time fallback.** I recommend the gate owner treat an unverified start as "not pre-game". That is a production change, so it needs your yes; I did not touch the code.
- **Protected YES at 90–95¢.** Still a flag, not a block. The new evidence weakens the case for a 6.8¢ offset and supports a simpler statement: value a Protected YES leg at its mid, never its ask.
- **One leg feed.** I recommend the v2 schema as the single feed for the builders and the audit, with the CLA-261 and CLA-262 leg files retired.

## 2. Scope, data and limits of the data

Scope is the six core sports. Every Kalshi parlay rule from the brief is carried as a flag exactly as in CLA-264: Protected required on YES player props, NCAAB out of Kalshi parlays, Dabble slips exactly 16 legs, switch player when the safest rung is at its cap.

| Source | What it gave | Size |
|---|---|---|
| `CLA-264_scripts/` | v1 classifier, graded panel, Dec 27 v1 shadow rows | 32,368 graded legs; 1,295 shadow rows |
| `CLA-298_scripts/asof_quotes.jsonl` | Each tracker leg's last quote at one slate build time (first start minus 30 or 180 minutes) | 32,496 rows, Dec 3–26 |
| `data/prewarm_pool/pool_*.json` | Candidate pool snapshots with bid and ask for Protected and line series | 22 snapshots Dec 26 evening; 26 on Dec 27 |
| `CLA-213_scripts/plc_q.jsonl` | Placed legs with outcome and the standard twin's quote at placement | 700 unique Protected YES legs, 290 with a twin quote |
| `CLA-297_scripts/graded_bidask_legs.jsonl` | Placed legs with their own bid, ask and grade | 405 legs, Dec 25–26 |
| `CLA-261_scripts/`, `CLA-262_scripts/` | The other two Dec 27 shadow leg files | 1,295 and 563 rows |
| ESPN finals in `data/raw/grading/`, `data/raw/cfb/summary/` | Dec 26 kickoff times | 6 football games |

Limits that shape the results:

- **Holdout lock.** Results for Dec 27 onward are sealed. Every graded number stops at Dec 26. The Dec 27 files hold pre-game quotes only.
- **`python3` was refused in this runner**, as it was for CLA-264. The `jq` stages are the executed reference. Both Python files are unexecuted.
- **The pool is a filtered list**, not the whole board: 588 candidate legs at 8:05 AM, chosen by the pool builder at asks of 80¢ and up.
- **Graded Protected evidence is placed legs only**, chosen by the production builder.
- **The build-time replays reuse CLA-264's 19 dates.** They test whether its results depend on the quote time. They are not new slates.

## 3. Definitions added in v2

Everything in CLA-264 sections 3.1 to 3.5 is unchanged: the ten quote classes, `p_use`, families, keys, blocks, the series monitor and the picker. "Tight" means bid 30¢ or more, width 4¢ or less, ask 80–98¢, pre-game.

### 3.1 Start-time rule

For a pool row, with the as-of time fixed for the whole build:

| Field | Definition |
|---|---|
| `tracker_start` | The tracker's start time for the same game key, if the tracker quotes that game |
| `start_used` | The earlier of the pool start and `tracker_start`; the pool start alone when there is no tracker start |
| `start_src` | `tracker` if a tracker start exists; `odds_api` if the pool row's `start_source` is `odds_api_commence`; otherwise `unverified` |
| `start_conflict_min` | Pool start minus `tracker_start`, in minutes; null without a tracker start |
| `lead_min` | Minutes from the as-of time to `start_used`. Under 5 gives class `IN_PLAY_OR_AT_START`, as in v1 |

Two new entries in `blocks`. Either one sets `audit` to `FAIL` and both parlay flags to false:

- `start_time_unverified` when `start_src` is `unverified`.
- `start_time_conflict` when the two start times differ by more than 30 minutes.

The 30-minute threshold is a judgment, not a fitted value. Every observed difference today was exactly 10 minutes (the scheduled time against the tip-off time), and the Dec 26 defect was 180 minutes.

### 3.2 Twin resolver

- A standard YES prop row gets `twin`: its Protected contract's own pool row, as `{found, ticker, ask, bid, width_c, mid, quote_class}`.
- A Protected row gets `twin`: the standard contract's tracker row for the same side, in the same shape.
- `prot_premium_c` (Protected rows): Protected ask minus the standard twin's mid, in cents to one decimal.
- `p_twin` (Protected rows): the standard twin's mid when the twin's class is `TIGHT`; otherwise null.

`p_use` is unchanged from v1, including the band offset on Protected YES legs under 96¢. Section 6.5 shows that offset is unproven, but v1's Dec 27 file was registered with it, so v2 keeps it and carries the two parameter-free alternatives beside it (`mid`, the Protected book's own mid, and `p_twin`). All three can then be scored on the same legs.

### 3.3 Ladder ranks

Among `TIGHT` rows that share a `ladder_key`, sorted by `mid` descending and ticker ascending: `rung_rank` (1 is safest), `ladder_rungs`, `is_safest_rung`. Null on rows that are not tight.

**Second pass: why the mid and not `p_use`.** The first version sorted on `p_use`. The band offset on a Protected YES leg steps from 4.6¢ to 6.8¢ at a 90¢ ask, so `p_use` is not monotone along a ladder:

| Rung | Ask | Bid | Mid | `p_use` | Rank on `p_use` | Rank on mid |
|---|---|---|---|---|---|---|
| 8+ rebounds (riskier) | 89¢ | 86¢ | 0.875 | 0.844 | 1 | 2 |
| 6+ rebounds (safer) | 91¢ | 88¢ | 0.895 | 0.842 | 2 | 1 |

Sorted on `p_use`, the riskier rung was flagged as the safest. The mid has no step. On every tight row that is not a Protected YES leg under 96¢, `p_use` equals the mid (the only tight rows where they differ today are the 312 Protected rows), so tracker and line ranks are unchanged and the parity with CLA-262 holds.

Two limits on what the flag means:

- It ranks the rungs present in the file. The pool lists one rung per Protected ladder today, so the flag is true on all 334 tight Protected rows and does not say whether Kalshi offers a safer rung.
- For line families the `ladder_key` is the series and the game, so one "ladder" can hold both teams' spreads. Rank 1 there means the highest mid of that series in that game, not the bottom of one nested ladder. Today 24 line ladders hold two tight rows.

### 3.4 Evidence tier

| `evidence_tier` | Rows | What backs the mid as a probability |
|---|---|---|
| `A_TRACKED_PROP` | Standard props in the five tracked series (NBA points, rebounds, assists, threes; NHL points) | 10,772 to 11,153 graded tight legs, calibrated within 0.3 points |
| `B_PROTECTED` | Every `*PROT` series | Placed legs only: 290 with a twin quote, 72 with their own bid |
| `C_LINE` | Totals, spreads, team totals, moneylines, period lines | 5 football games and 25 placed legs. Effectively none |
| `D_UNTESTED` | Anything else | None |

### 3.5 Stage logic

```
for each pool leg q:
    ts  = tracker_start[q.game_key]            # may be missing
    ps  = q.start_utc
    st  = min(ts, ps) if ts else ps
    src = "tracker" if ts else ("odds_api" if q.start_source == "odds_api_commence" else "unverified")
    row = classify(ticker, side, ask, bid, model_p, lead_min = (st - asof) / 60)     # v1 classifier
    if src == "unverified":            fail(row, "start_time_unverified")
    if ts and abs(ps - ts) > 30 min:   fail(row, "start_time_conflict")

for each tracker row r with prot_twin_ticker:   r.twin = quote_of(pool[r.prot_twin_ticker, "yes"])
for each pool row p with std_twin_ticker:       p.twin = quote_of(tracker[p.std_twin_ticker, p.side])
    p.prot_premium_c = 100 * (p.ask - p.twin.mid)
    p.p_twin         = p.twin.mid if p.twin.quote_class == "TIGHT" else null

rank TIGHT rows inside each ladder_key by mid; attach rung_rank, ladder_rungs, is_safest_rung
attach evidence_tier from family and series

picker v2.1: candidates = eligible rows whose is_safest_rung is not false, ordered by p_use
    a candidate with at_cap blocks its player; no other rung of that player can take the slot
```

## 4. Pipeline

| Stage | Input | Output | Ran on |
|---|---|---|---|
| A2. Pool adapter | One pool snapshot | One row per leg with side ask, side bid, start, start source | 8:05 AM PT Dec 27 (588 legs) |
| C2. v2 build | v1 shadow rows and A2 rows | Classified pool rows, start rule, twins, ladder ranks | Dec 27 as of 8:15 AM PT (1,883 rows) |
| C3. Evidence tier | C2 rows | `evidence_tier` | Same |
| D2. Picker | C3 rows | Five shadow lists | Same |
| Table | C3 rows | By-series table v2 | Same (28 series) |
| Build-time replay | CLA-298 as-of quotes joined to CLA-264 outcomes | Class, bucket and picker tables at one build time | Dec 3–26 |
| Protected scoring | Placed legs with twin quotes | Ask, twin mid and offset compared, clustered on the game | Dec 21–26 |
| Start audit | Pool snapshots against tracker and ESPN start times | Legs marked pregame after their start | Dec 26 and Dec 27 |

Each program is saved as its own `.jq` file in `CLA-303_scripts/`. The runner refuses `jq -f`, so a saved file is pasted inline to run; `README.md` gives the command lines and check values.

Second pass: `stage_c2_build_v2.jq` now holds the corrected rank rule and the empty-slate guard, and still reproduces today's file byte for byte. `stage_d2_picks_v2_1.jq` is the picker with the safest-rung filter and is the one a builder should use. `stage_d2_picks_v2.jq` is kept because it reproduces the saved pick lists byte for byte; the v2.1 lists hold the same legs and differ only in the count of skipped rows.

## 5. Unit tests

| Suite | What it covers | Result |
|---|---|---|
| v1 classifier vectors (40) against the classifier embedded in stage C2 | Every class and boundary from CLA-264 | 40 of 40 pass |
| v2 fixture (16 cases, 17 rows, 241 field checks) | Start rule: tracker start 10 minutes earlier, a 180-minute conflict, Odds API start, unreliable start, missing start source, under 5 minutes to start. Twins: tight twin, 6¢ twin, missing twin, premium and `p_twin`, twin not tight. Protected pricing at 94¢ and 97¢. Ladder ranks. A spread row's family, key and tier | 17 of 17 rows pass |
| Null-start cases (2) | A pool row with no start time, with and without a tracker start for its game | 2 of 2 pass |
| v1 parity | The 1,295 tracker rows in the v2 file against the v1 file on 15 fields | 1,295 of 1,295 identical |
| Safest-rung parity | `rung_rank` and `is_safest_rung` against CLA-262's independent leg file | 563 of 563 on both |
| Picker parity | The 16-leg reference list against v1's | Same 16 legs, product of `p_use` 0.589 |
| Rank and picker cases (4, second pass) | A two-rung Protected ladder at 89¢ and 91¢: the 91¢ rung is the safest; the v2.1 picker takes it; with that rung at its cap the picker takes no leg from the player; a slate with no tight row still builds | 4 of 4 pass |
| Regression after the second-pass fixes | Corrected stage on today's inputs, on the 17-row fixture and on the null-start cases; v2.1 picker on today's file and on the fixture | Byte-identical files; 241 of 241 field checks; 2 of 2; same legs in all five lists, twice |

The fixture expectations were derived by hand from the rules in section 3 before the stage was run on them; none had to be changed. Results are in `tests/v2_results.json` and `tests/v2_nullstart_results.json`.

**One defect found and fixed.** The fixture work showed that a pool row with a null start time aborted the whole build instead of failing that one row. The pool builder can write a null start when Kalshi gives no `occurrence_datetime`. I changed stage C2 so a missing pool start falls back to the tracker start, and to `start_time_unverified` when there is none. After the fix the stage reproduces today's file byte for byte (no row this morning has a null start), the 17-row fixture output is byte-identical to the run before the fix, and the two new cases pass.

**Two more defects found and fixed in the second pass.** Both were latent: today's inputs do not trigger either, and the corrected stage reproduces today's file and the 17-row fixture output byte for byte.

- *Riskier rung flagged as safest.* Ranks sorted on `p_use` put the 89¢ rung of the ladder in section 3.3 first. I confirmed it on the saved stage text, changed the sort to the mid, and confirmed the 91¢ rung is now rank 1. The saved picker had the same fault (it took the 89¢ rung); the v2.1 picker takes the 91¢ rung, and with that rung at its cap it takes nothing from the player.
- *Empty slate.* With no tight row the rank table was built from nothing and the stage stopped with "Cannot iterate over null". A late or thin slate could do that. The stage now writes every row with null ranks.

Cases and outputs are in `tests/v2_rank_fixture_in.jsonl`, `tests/v2_rank_fixture_out.jsonl` and `tests/v2_rank_results.json`. The stage text as it stood before the fix is kept in `verify/`.

Three points a consumer should know, none of them defects:

- A blocked row can still be `TIGHT` and carry `is_safest_rung`. Today 278 rows do: 275 standard YES props that have to be placed through a Protected contract or have none, and 3 NHL spreads blocked for their start time. Filter on `kalshi_parlay_ok` first.
- `twin` carries the other book's quote, not its blocks. Read the twin's own row for eligibility.
- The `jq` stage hard-codes December and the Pacific standard-time offset. Both are right for this slate only; the Python port generalises them.

The Python test files repeat the fixture cases and add a row-by-row parity test against the `jq` shadow file. They have not been run.

## 6. Validation

"Gap" is hit rate minus the named price, in points. Standard errors are clustered on the slate date for tracker legs and on the game for placed Protected legs.

### 6.1 The quote classes at one build time

CLA-264 scored each leg at its last quote before its own start, so a 7:30 PM game was quoted hours after a 4:00 PM game on the same ticket. Here every leg is quoted once, at the slate's build time. NBA and NHL, ask 80–98¢.

**30 minutes before the first start** (19 dates, 16,945 legs, 5,735 of them out of band)

| Class | Legs | Dates | Hit | Ask | Mid | Gap to mid (SE) | Brier ask | Brier `cal_p` | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| `TIGHT` | 10,772 | 19 | 87.9% | 88.5¢ | 87.6¢ | +0.2 (0.4) | 0.1043 | 0.1041 | 0.1042 |
| `WIDE_5_7C` | 241 | 15 | 91.7% | 90.3¢ | 87.6¢ | +4.1 (1.4) | 0.0772 | 0.0786 | 0.0786 |
| `WIDE_BID_BACKED` | 102 | 14 | 83.3% | 89.5¢ | 78.7¢ | +4.6 (2.1) | 0.1409 | 0.1332 | 0.1290 |
| `EMPTY_BOOK` | 95 | 9 | 37.9% | 92.9¢ | 50.4¢ | −12.5 (4.1) | 0.5299 | 0.4324 | 0.2393 |

**Three hours before the first start** (15 dates, 12,194 legs, 4,163 out of band)

| Class | Legs | Dates | Hit | Ask | Mid | Gap to mid (SE) | Brier ask | Brier `cal_p` | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| `TIGHT` | 7,529 | 15 | 87.8% | 88.4¢ | 87.5¢ | +0.3 (0.6) | 0.1046 | 0.1044 | 0.1046 |
| `WIDE_5_7C` | 281 | 12 | 88.3% | 90.3¢ | 87.4¢ | +0.9 (0.9) | 0.0992 | 0.0998 | 0.0989 |
| `WIDE_BID_BACKED` | 175 | 10 | 80.6% | 90.1¢ | 82.9¢ | −2.3 (2.0) | 0.1633 | 0.1568 | 0.1543 |
| `EMPTY_BOOK` | 46 | 6 | 26.1% | 93.0¢ | 50.6¢ | −24.5 (3.1) | 0.6340 | 0.5068 | 0.2436 |

Reading:

- The tight class is calibrated at both build times, and mid, ask and `cal_p` score the same. CLA-264's class table holds.
- The empty-book failure is as large as before. Production `cal_p` still prices those legs far too high (Brier 0.43 and 0.51).
- The 5–7¢ class at 30 minutes shows +4.1 points (z 3.0). It does not repeat at three hours (+0.9) or in CLA-264's cut (+0.6), and it is the largest of about 70 cells read in this brief. I treat it as chance. The class stays `WARN`.

**Reliability of the mid, tight legs**

| Mid | 30 min: legs | Hit | Mid | Gap (SE) | 3 h: legs | Hit | Mid | Gap (SE) |
|---|---|---|---|---|---|---|---|---|
| Under 85¢ | 3,422 | 81.1% | 81.9¢ | −0.8 (0.9) | 2,438 | 81.4% | 81.9¢ | −0.5 (1.2) |
| 85–90¢ | 3,462 | 88.5% | 87.4¢ | +1.1 (0.6) | 2,445 | 88.9% | 87.4¢ | +1.6 (0.6) |
| 90–95¢ | 3,077 | 92.6% | 92.1¢ | +0.5 (0.5) | 2,088 | 92.2% | 92.1¢ | +0.1 (0.5) |
| 95¢ and up | 811 | 95.9% | 96.0¢ | −0.0 (0.7) | 558 | 95.0% | 96.0¢ | −1.0 (0.9) |

The 85–90¢ bucket runs 1.0 to 1.6 points over its mid in all three cuts (CLA-264's and these two). The same legs sit under all three, so that is one observation, and it is inside the ±2.5-point band of the promotion test.

**Quote age at the build time** (tight legs): at 30 minutes, quotes 16–60 minutes old ran +0.1 (6,436 legs) and quotes over an hour old ran +0.5 (3,647 legs). At three hours, −0.3 and +1.1. An older quote is not a worse one, which matches CLA-185.

### 6.2 The picker at one build time

Same picker, same rules as CLA-264 section 6.6, one quote time per slate.

**16 legs, one per player, at most four per game, exactly 16**

| Eligible set and ranking | 30 min: hits | Rate | 16-for-16 | 3 h: hits | Rate | 16-for-16 |
|---|---|---|---|---|---|---|
| Any class, rank by ask | 258 of 272 | 94.9% | 7 of 17 | 198 of 208 | 95.2% | 5 of 13 |
| Tight, rank by ask | 262 of 272 | 96.3% | 9 of 17 | 185 of 192 | 96.4% | 6 of 12 |
| Tight, rank by mid (prototype) | 264 of 272 | 97.1% | 9 of 17 | 184 of 192 | 95.8% | 5 of 12 |
| Tight, rank by `cal_p` | 260 of 272 | 95.6% | 7 of 17 | 184 of 192 | 95.8% | 5 of 12 |

The prototype's lists averaged a 96.2¢ mid at 30 minutes and 96.3¢ at three hours. At 96.2% a leg, 16 legs all hit 54% of the time; 9 of 17 slips did.

**Up to 8 NO legs, one per game**

| Eligible set and ranking | 30 min: hits | Rate | Perfect days | 3 h: hits | Rate | Perfect days |
|---|---|---|---|---|---|---|
| Any class, rank by ask | 120 of 132 | 90.9% | 10 of 19 | 94 of 103 | 91.3% | 8 of 15 |
| Tight, rank by ask | 121 of 132 | 91.7% | 10 of 19 | 86 of 96 | 89.6% | 8 of 15 |
| Tight, rank by mid (prototype) | 124 of 132 | 93.9% | 11 of 19 | 87 of 96 | 90.6% | 8 of 15 |

Prototype against the ungated ask ranking, day by day:

- 30 minutes: fewer misses on 4 days, more on 2, the same on 13. Mean 0.21 fewer misses a day (SE 0.20).
- Three hours: fewer on 2 days, more on 3, the same on 10. Nine misses each.

CLA-264 reported 125 against 119 with a sign test at p = 0.07 and called the gate useful for one-per-game lists. With one quote time per slate the difference is inside the noise, and three hours out it is gone. Two things follow:

- The case for the gate rests on the class table (an empty book hits 26–38%), not on list hit rates.
- The 16-leg result reverses CLA-264's reading of the top rungs. Its lists hit 94.5%; these hit 97.1% and 95.8%. Three draws around a 96.2¢ mid are what a calibrated mid produces. The working figure for a list drawn from the 95–98¢ rungs is the mid itself.

### 6.3 What a Protected book looks like (Dec 27, ungraded quotes)

The 8:05 AM pool snapshot holds 465 Protected YES legs (314 NBA, 151 NFL); 461 are asked 80–98¢. This is the first slate where the classifier ran on Protected books themselves.

**Width**

| Width | 1¢ | 2¢ | 3¢ | 4¢ | 5¢ | 6¢ | 7¢ | 8¢+ |
|---|---|---|---|---|---|---|---|---|
| Protected YES legs | 5 | 34 | 144 | 151 | 61 | 33 | 24 | 9 |

- 334 are `TIGHT` (72%), 118 are 5–7¢ (26%), 9 are 8¢ or more.
- NBA Protected books are tighter than NFL ones: 250 of 314 tight against 84 of 151. NFL receiving yards is the widest series (22 of 56 tight).
- For comparison, the tight standard books in CLA-264's panel were 1¢ wide on 52% of legs and 4¢ on 4%.

**Protected book against the standard twin** (258 NBA legs where the tracker quotes the standard contract)

| Measure | Value |
|---|---|
| Protected mid minus standard mid, mean | 0.00¢ |
| Mean absolute difference | 0.33¢ |
| Legs within 1¢ | 253 of 258 |
| Mean width, Protected and standard | 3.65¢ and 1.44¢ |
| Protected ask minus standard ask | +1.11¢ |
| Protected bid minus standard bid | −1.10¢ |
| Protected ask minus standard mid (`prot_premium_c`), mean and median | 1.8¢ and 1.5¢ |

The Protected book is centred on the standard book and is 2.5 times as wide. The market is charging nothing at the mid for the protection clause and about 1.1¢ a side for the wider book. The same relation shows on graded dates: 54 placed Protected legs from Dec 25–26 with both quotes had an own mid of 84.9¢ against a twin mid of 85.0¢, at widths of 4.1¢ and 1.5¢.

Two consequences:

- **The standard twin's mid is a usable probability for an NBA Protected floor**, and the tracker already logs it. A Protected ask of 92¢ is a fair price of about 90¢ before any other effect.
- **Protected legs are expensive to buy at the ask.** The cost of paying the ask, ln(ask ÷ mid) per leg, from today's tight rows:

| Leg type | Ask over mid, per leg | Eight such legs |
|---|---|---|
| NBA Protected YES floors | 1.8–1.9% | about 16% |
| NFL Protected YES floors | 1.8–2.1% | about 16–18% |
| NBA standard props (tracked series, both sides) | 0.8–1.0% | about 7% |
| NHL points NO | 1.6% | about 14% |
| NBA and NFL spreads | 0.6–0.7% | about 5% |
| NBA team totals, NFL totals | 0.8–0.9% | about 7% |

In dollars, on today's eight-leg Protected anchor list (section 8): a $5.00 ticket at the product of the asks (0.784) returns $6.38 if all eight hit, and its expected return at the mids (0.677) is $4.32. So the asks sit 16% above the mids and about 14% of the stake goes to the spread. Posted prices, not an RFQ quote.

**Twin coverage.** Of the 281 tight standard YES props in the v1 file, 249 have a Protected row in the pool: 206 tight, 42 at 5–7¢, 1 out of band. 32 have none (26 of those are asked under 85¢). The twin tickers that v1 constructed by rule matched real Protected tickers in all 249 cases.

### 6.4 Graded Protected YES legs: ask, twin mid and offset

Unique placed NBA and NFL Protected YES legs asked 80–98¢, by game date Dec 21–26: 700 legs. 290 of them (30 games) have a standard-twin quote at placement. Standard errors are clustered on the game.

**All 290 legs with a twin quote**

| Probability used | Mean | Hit 86.2%: gap (SE) | z | Brier |
|---|---|---|---|---|
| Protected ask | 90.2¢ | −4.0 (1.9) | −2.1 | 0.1184 |
| Standard twin mid | 87.9¢ | −1.7 (1.9) | −0.9 | 0.1177 |
| Lower of ask and twin mid | 87.7¢ | −1.5 (2.0) | −0.7 | 0.1182 |
| v1 band offset (fit on these legs) | 84.8¢ | +1.4 (1.9) | +0.7 | 0.1163 |

**By ask band**

| Ask band | Legs | Games | Hit | Ask | Gap to ask (SE) | Twin mid | Gap to twin mid (SE) |
|---|---|---|---|---|---|---|---|
| 80–89¢ | 114 | 26 | 84.2% | 85.8¢ | −1.6 (4.1) | 84.0¢ | +0.2 (4.0) |
| 90–95¢ | 151 | 25 | 85.4% | 92.3¢ | −6.9 (2.9) | 89.7¢ | −4.2 (2.9) |
| 96–98¢ | 25 | 15 | 100% | 97.3¢ | +2.7 | 94.7¢ | +5.3 |

**Walk-forward.** Offsets fit only on earlier game dates, test dates Dec 22–26.

| Test set | Legs | Games | Brier ask | Brier twin mid | Brier offset | Offset minus ask (SE) |
|---|---|---|---|---|---|---|
| All test legs | 444 | 33 | 0.1242 | — | 0.1213 | −0.0029 (0.0018) |
| Test legs with a twin quote | 273 | 24 | 0.1120 | 0.1117 | 0.1102 | −0.0017 (0.0023) |
| Of those, asked 90–95¢ | 144 | 20 | 0.1286 | 0.1271 | 0.1240 | — |

On the 273 legs: twin mid minus ask −0.0003 (SE 0.0010); offset minus twin mid −0.0014 (SE 0.0016).

Reading:

- Against the ask, Protected YES legs are 4 points short (z −2.1). Against the twin mid they are 1.7 short (z −0.9). The half-spread accounts for a little over half of the shortfall that several briefs have measured against the ask.
- The 90–95¢ band is still 4.2 points under the twin mid, on 151 legs in 25 games (z −1.5). That is a lead, not a result.
- **Correction to CLA-264.** It reported the offset beating the ask by 0.0029 with an SE of 0.0008 (z −3.6), clustered on 5 dates. The difference reproduces exactly; clustered on the 33 games the SE is 0.0018 and z is −1.6. Five clusters gave a standard error less than half the size it should have been.
- No candidate separates from another. The offset has the lowest Brier in every row and is not distinguishable from the twin mid.

What this means for `p_use`: v2 leaves it alone and carries `mid` and `p_twin` beside it. My own reading is that the defensible statement today is the parameter-free one (value the leg at its mid), with the extra 90–95¢ shortfall as the thing the forward test should settle.

### 6.5 Placed legs with their own bid, by class

The only graded legs with a saved bid for Protected and line contracts: 405 placed legs from Dec 25–26 (CLA-297's extract). Quotes are at placement; the extract does not record whether the game had started.

| Group | Class | Legs | Games | Hit | Ask | Mid |
|---|---|---|---|---|---|---|
| Protected YES | `TIGHT` | 37 | 5 | 86.5% | 88.8¢ | 87.3¢ |
| Protected YES | `WIDE_5_7C` | 24 | 5 | 87.5% | 88.0¢ | 85.3¢ |
| Protected YES | `WIDE_BID_BACKED` | 3 | 2 | 2 of 3 | 90.0¢ | 85.8¢ |
| Lines (total, spread, moneyline) | `TIGHT` | 25 | 8 | 100% | 87.5¢ | 86.9¢ |
| Lines | 5¢ or wider | 5 | 4 or fewer | 5 of 5 | — | — |
| Standard NO | `TIGHT` | 168 | 22 | 91.7% | 88.4¢ | 87.6¢ |
| Standard YES | `TIGHT` | 61 | 13 | 85.2% | 87.3¢ | 86.6¢ |

Five games of Protected legs cannot say whether a 5–7¢ Protected book is worse than a 4¢ one. The question matters, because the 4¢ cap removes 26% of today's Protected supply. It stays `WARN`, and section 10 sets the sample that would decide it.

### 6.6 Pool start-time audit

The v2 adapter reads the pool, so I checked the pool's start times against the tracker's (and ESPN's for football).

**Dec 27, 8:05 AM snapshot.** All 19 games the tracker also quotes differ by exactly +10 minutes (384 legs). 193 legs have an Odds API start and no tracker start. 11 legs, all in seven Dec 28 NHL games, carry the pool's own label `kalshi_occurrence_datetime(unreliable)`.

**Dec 26 evening.** The first snapshots show starts three hours late for every game that had already begun.

| Snapshot (PT) | Dec 26 legs | Marked pregame in a game already started | Marked live |
|---|---|---|---|
| 7:19 PM | 67 | 34 (8 games) | 0 |
| 7:20 PM | 66 | 29 | 0 |
| 7:22 PM | 67 | 30 | 0 |
| 7:27 PM | 69 | 6 | 26 |
| 7:28 PM | 65 | 0 | 28 |
| 7:45 PM | 39 | 5 | 34 |
| 8:38 PM and later | 4–21 | 0 | all |

The eight games at 7:19 PM: three NBA and NHL games that started at 5:00 PM, Washington–Minnesota (5:00 PM kickoff), Minnesota–UCF (4:30 PM kickoff) and three games that started at 7:00 PM. The five legs still marked pregame at 7:45 PM were in Detroit–Chicago and Phoenix–Dallas, 2 hours 45 minutes after tip-off.

**Mechanism** (`research/live_snipe/prewarm_pool.py`, 1,290 lines when read at 2:38 PM PT today):

- Line 253 sets the start from Kalshi's `occurrence_datetime`, which for these contracts is about three hours after the real start. Line 266 sets `phase` from it.
- Lines 1160–1167 (still there when re-read at 3:07 PM PT) overwrite the start with the Odds API commence time when the game is matched, and otherwise label the source unreliable. The first three Dec 26 snapshots have no `start_source` field at all, so that override arrived at 7:27 PM.
- When the override misses, `phase` is left as computed from the unreliable time. A game missing from the Odds API response can therefore still be marked pregame for up to three hours after it starts.

Today the fallback touched only next-day games, so no in-play leg was mislabelled in any of the 28 snapshots from 8:05 AM to 2:51 PM PT. The exposure is a slate where the odds fetch is skipped or stale.

**What `phase` gates in the placer (second pass).** Read in `research/live_snipe/fast_parlay_placer.py`, 1,116 lines at 3:05 PM PT:

- `count_live_games` (lines 514–525) counts the games that have a leg marked `live`.
- Line 925 turns late-slate mode on when that count is between 1 and `--late-slate-max-games` (or when the flag forces it).
- Late-slate mode applies a leg cap to each rung (lines 927 and 528–536).

That is the only use of `phase` in the file, and a keyword search found no start-time or game-state test of its own. So when the pool calls an in-play game "pregame", the live count comes out too low and the late-slate caps can stay off, and the placer file itself has nothing that would stop the leg as in-play. The placer does run the pre-bet audit before any order (line 713); I did not read whether that audit tests start times.

**Did any Dec 26 ticket take a leg from a mislabelled game? (second pass)** I compared the placement times in the 36 Dec 26 wave records in `data/real_bets/`, and those in the combo ledger, with the snapshot times.

- No ticket was placed between 6:51 PM and 8:07 PM PT. That covers the whole span in which the three worst snapshots and the 7:27 PM one were the newest pool.
- The nearest earlier placements are an in-play wave of five tickets at 6:36–6:50 PM, before the first pool snapshot on disk. What they were built from cannot be read from disk.
- The late wave at 8:08–8:15 PM (four tickets of 15 to 25 legs) was placed while the 7:45 PM snapshot was the newest, and that snapshot still called five legs in Detroit–Chicago and Phoenix–Dallas pregame. None of the four tickets holds a leg in either game. All of their legs are in the four games that started at 7:00 and 7:30 PM, so that wave was in play by design.

So the mislabel put no leg on a saved ticket. Its remaining effect is on the live-game count described above.

Placements after a game's start are common on their own account (95 of 1,162 tracker-matched placed legs on Dec 26, and similar counts on eight other dates), so a late placement does not by itself point to this defect.

### 6.7 The three Dec 27 shadow files

CLA-261 (combo eligibility), CLA-262 (booster counts) and CLA-264 each wrote a leg file for the same 1,295 tracker legs.

| CLA-261 eligible | CLA-262 row present | CLA-264 eligible | Legs |
|---|---|---|---|
| Yes | Yes | Yes | 563 |
| Yes | No | No | 287 |
| No | No | No | 445 |

- The 287 are legs CLA-261 passes and CLA-264 holds back on price or width: 279 asked outside 80–98¢ and 8 at 5–7¢. CLA-261 has no price band in its eligibility flag.
- CLA-262 writes only eligible rows; all 563 match.
- Leg probabilities: CLA-262's equals `p_use` on all 563. CLA-261's differs by more than half a cent on 2 of 1,295.
- CLA-262's `rung_rank` and `is_safest_rung` match the v2 values on 563 of 563.

The files do not conflict. v2 now carries CLA-262's ladder fields and CLA-261's twin routing, so it can stand as the one leg feed.

### 6.8 Desk-check of the CLA-264 Python port

`python3` is refused here, so a helper process read the unexecuted v1 port against the executed `jq`, line by line, and hand-traced all 40 classifier vectors and the nine picker cases. Details and a corrected copy are in `port_deskcheck.md`, `cla264_series_tight_v1_1.py` and `test_cla264_series_tight_v1_1.py`. The corrected files are also unexecuted.

- **Classifier and picker: no defect.** All 40 vectors and nine picker cases trace to the expected output.
- **13 defects at the edges.** One conditional crash (a bare import in the test file that fails when the tests are run from the repository root). Four wrong values: local-time epoch arithmetic that shifts `lead_min` by 60 minutes across a clock change, a by-series table missing five fields, compensated summation that can flip a fourth-decimal rounding, and key fields on malformed tickers. Two missing pieces (no `cdiff`, no file writers). Six cosmetic.

None of these changes a number in CLA-264, which came from `jq`.

## 7. Shadow-output schema v2

One JSON object per market side, schema `cla303.series_tight.v2`, in `shadow_series_tight_v2_<slate>.jsonl`. Every v1 field keeps its name and meaning (CLA-264 section 7). New fields:

| Field | Type | Meaning |
|---|---|---|
| `src` | string | `tracker` or `pool`: where the quote came from |
| `start_src` | string | `tracker`, `odds_api` or `unverified` (3.1) |
| `start_conflict_min` | number or null | Pool start minus tracker start, minutes |
| `twin` | object or null | The other book's quote: `found`, `ticker`, `ask`, `bid`, `width_c`, `mid`, `quote_class` (3.2) |
| `prot_premium_c` | number or null | Protected ask minus standard mid, cents |
| `p_twin` | number or null | Standard twin's mid when that quote is tight |
| `rung_rank`, `ladder_rungs`, `is_safest_rung` | number, number, boolean, or null | Position among the tight rungs of one ladder (3.3) |
| `evidence_tier` | string | `A_TRACKED_PROP`, `B_PROTECTED`, `C_LINE`, `D_UNTESTED` (3.4) |
| `sharp_p` | number or null | The pool's sharp-book probability, carried for comparison |

New values in `blocks`: `start_time_unverified`, `start_time_conflict`.

Companion files: `series_table_v2_<slate>.json` (`cla303.series_table.v2`, one row per series, adding `evidence_tier`, `start_unverified`, `mean_tight_width_c` and `half_spread_cost`) and `picks_shadow_v2_<slate>.json` (`cla303.picks_shadow.v2`).

**How each consumer reads it**

- **Parlay builder.** Take rows with `kalshi_parlay_ok`. A YES player prop is taken from its Protected row, which is now in the file with its own class; a standard YES row still carries `yes_prop_use_prot_twin` and is never placed. Rank by `p_use`. Draw anchors from tier A and from tier B at 96¢ and up. Keep tier C in a separate list until it has a record. Use the v2.1 picker: only the safest tight rung of a ladder is a candidate, so `at_cap` on it moves the picker to another player and never to a tighter rung. `is_safest_rung` marks that rung among the rungs in the file. The pool lists one rung per Protected ladder, so check the board before treating a Protected row as the safest rung Kalshi offers.
- **Dabble 16-leg builder.** Unchanged: `dabble_ref_ok` rows only (all tier A), `pick(16, 4, exact)`, and `NO_SLIP` means no slip.
- **Pre-bet audit.** Look up each ticket leg by ticker and side. `FAIL` or a missing row stops a pre-game ticket; the two new start-time blocks are `FAIL`. Report the ticket's summed `ln(ask ÷ mid)` as the share of its value paid to the spread.
- **Post-mortem.** Join on ticker and side. Report hit rate, gap and Brier by `evidence_tier`, `quote_class` and family, against `p_use`, `mid` and `p_twin` side by side. Cluster on the game for tiers B and C.

## 8. Today's v2 shadow file

Slate Dec 27 as of 8:15 AM PT; pool snapshot 8:05 AM. 1,883 rows: the 1,295 tracker rows of v1 and 588 pool rows (555 for Dec 27 games, 33 for Dec 28). Ungraded.

| Group | Tier | Legs | Tight | 5–7¢ | 8¢+ | `kalshi_parlay_ok` | Also clear of shadow flags |
|---|---|---|---|---|---|---|---|
| Tracked NBA and NHL props (5 series) | A | 1,295 | 845 | 8 | 0 | 563 | 563 |
| NBA Protected YES (7 series) | B | 314 | 250 | 59 | 1 | 250 | 21 |
| NFL Protected YES (5 series) | B | 151 | 84 | 59 | 8 | 84 | 1 |
| NBA lines (spread, team total, total, moneyline) | C | 49 | 49 | 0 | 0 | 49 | 49 |
| NFL lines | C | 37 | 29 | 0 | 0 | 29 | 29 |
| NHL lines | C | 32 | 24 | 7 | 1 | 21 | 21 |
| NCAAF lines | C | 5 | 4 | 0 | 0 | 4 | 4 |
| All | | 1,883 | 1,285 | 133 | 10 | 1,000 | 688 |

- Eligible supply goes from 563 legs (all NO props) to 1,000. Of the 334 eligible Protected YES legs, 22 are asked 96¢ or more; the other 312 carry `prot_yes_below_96c`.
- Three tight NHL spread legs are held back by `start_time_unverified`.
- The by-series rows, with width and spread cost per series, are in `series_table_v2_2026-12-27.json`.

**Picker output (shadow only).**

| List | Legs | Product of asks | Product of mids | Contents |
|---|---|---|---|---|
| 16-leg Dabble reference (tier A) | 16 | — | 0.589 (`p_use`) | The same 16 legs as v1 |
| 8 Protected anchors at 96¢+, one per game | 8 | 0.784 | 0.677 | NBA rebound and assist floors asked 96–98¢, bid 93–95¢ |
| 8 line boosters, one per game | 8 | 0.851 | 0.817 | NBA spread NO legs asked 98¢, bid 97¢ |
| 8 from everything eligible, one per game | 8 | 0.851 | 0.817 | One NO prop and seven of those spread legs |

The last row shows why the tier matters. Ranked by `p_use` alone, untested spread legs at a 97.5¢ mid crowd out tracked props at 96.5–97.5¢. Until tier C has a record, a builder should draw from tiers A and B and treat the line list as a separate shadow test.

## 9. Corrections to CLA-264, and ideas not adopted

| CLA-264 statement | Status now |
|---|---|
| "The top of the board hits about 94.5%, not 96–97%" | Withdrawn. 97.1% and 95.8% at one build time against a 96.2¢ mid (6.2) |
| "The gate and mid ranking help one-per-game lists" (125 against 119, p = 0.07) | Unproven. 124 against 120 at 30 minutes; no difference at three hours (6.2) |
| Protected band offset "beat the ask" (SE 0.0008) | Overstated. Game-clustered SE 0.0018, z −1.6 (6.4) |
| "No Protected book is logged" | Out of date. Pool snapshots since 7:19 PM PT Dec 26 carry Protected and line bids and asks |
| A tight mid is calibrated; an empty book is not; series offsets are noise | Confirmed at one build time (6.1) |

| Idea | Status |
|---|---|
| Use the Dec 26 evening pool as a graded Protected and line holdout | Dropped. Eight of its nine games were in play; the ninth is one game |
| Make the twin mid or the own mid the Protected `p_use` | Carried as fields, not switched. Neither separates from the offset on 273 legs |
| Apply a looser width cap to Protected books | Not adopted. 24 graded legs at 5–7¢ cannot support it |
| Promote the 5–7¢ class on the z 3.0 cell | Not adopted. It did not repeat in two other cuts |
| Merge line legs into the main ranked list | Not adopted. Kept as a separate tier C list |

## 10. Promotion criteria

The standing bar applies: a forward t-statistic of 3.0 or more, on slates no threshold has seen, counted in the multiple-testing ledger, paper-tested on single contracts first, and nothing live until you say yes. All measures come from shadow files written before the games.

| Rule | Promote when | Drop or revisit when |
|---|---|---|
| Tier A tight gate, `p_use` = mid | As CLA-264: 10 new slates and 5,000 new tight legs, quoted at one build time; overall gap within ±1.5 points; each mid bucket within ±2.5; Brier no worse than `cal_p` + 0.0005 | Any 7-day window at −3 points or worse with t ≤ −3 |
| `EMPTY_BOOK` and `NO_BID` fail | As CLA-264 | As CLA-264 |
| Start-time fail-closed | No data bar: it closes a gap shown on Dec 26. Needs the gate owner's review and your yes | — |
| A probability rule for Protected YES legs | 300 new legs asked 90–95¢ in 40 or more new games, each with its own bid saved; one candidate (offset, own mid, twin mid) beats the others on paired Brier with a game-clustered t of 3.0 or more | If none does, use the own mid, which needs no fitting |
| Protected 5–7¢ books to eligible | 300 new Protected legs at 5–7¢ in 40 or more games with a gap to their own mid within ±3 points | Gap of −5 or worse |
| Protected 96¢ floor as a block | The Protected rule above settled, plus 150 new legs at 96–98¢ hitting 95% or better | 96–98¢ band under 93% |
| Tier C lines | 30 pre-game games per family with bid and ask saved; one side per game and family within ±5 points of `p_use` | — |
| Picker with gate and mid | A new 15-date window, quoted at one build time, with fewer misses than the ask-ranked list at t ≥ 3. CLA-264's evidence no longer counts toward this | More misses than the ask-ranked list |
| One leg feed | An operating choice, not a statistical one | — |

Ledger: `ledger_entry_cla303.json` lists the versions tested here (about 70 cells) as a proposed entry. I did not write to the shared ledger. No edge is claimed.

## 11. Verdict by use

| Use | Verdict |
|---|---|
| Protected star floors | Now classified on their own quotes. Value them at the mid (the ask is about 1.8¢ high). 96–98¢ floors remain the only band with a clean record. When the safest rung is capped the v2.1 picker switches player. Rung ranks now sort on the mid, because the band offset could rank a riskier Protected rung first |
| Right-tail breakouts | No contribution. This layer prices what the book shows |
| Independent tail-total and spread boosters | 123 line legs in four sports are now classified, 106 tight, one side per game and family. Probability still unverified, so tier C stays a separate list |
| Dabble 16-leg accuracy | Reference list and exact-16 guard unchanged. The top rungs hit their mid at one build time, so a 16-leg slip from them goes 16 for 16 a little over half the time |
| Combo multiplier efficiency | New per-leg cost of paying the ask: about 1.9% over the mid for Protected floors, 0.9% for tracked standard props, 0.6% for spreads. On eight Protected anchors about 14% of the stake goes to the spread |
| Pre-bet audit | Two new fail-closed checks on start time, with a real case behind them (34 mislabelled legs on Dec 26) |
| Post-mortem | Cluster Protected and line legs on the game. Five date clusters understated CLA-264's standard error by more than half |

## 12. Limits

- **Neither Python file has been run.** The `jq` stages are the reference. The v1 port was desk-checked by reading (6.8); the v2 port was written against the `jq` and its fixture. In the second pass I read the v2 port and its test file in full against the `jq` and found no logic difference. Reading is not running.
- **The rank and picker fixes are tested on a constructed ladder only.** Today's pool has no Protected ladder with two rungs, so there is no real case to run them on.
- **The Dec 27 file is ungraded** and stays so until the holdout is released. Several briefs have now registered Dec 27 checks on overlapping legs; they are one test, not several.
- **The Protected-book structure rests on one morning** (258 NBA legs) plus 54 graded legs from two dates. NFL Protected books have no standard twin quote on disk.
- **Graded Protected legs are builder-selected**, and only 290 of 700 have a twin quote at placement.
- **The build-time replays reuse CLA-264's dates.** They show its picker results depended on quote time; they add no new slates.
- **The start audit infers "in play"** from tracker and ESPN start times, not from Kalshi market status.
- **In-play legs.** Placements after the start occur on most dates. This layer has no calibration evidence for in-play quotes and fails them on a pre-game ticket; it says nothing about deliberate live tickets.
- **Thresholds of 4¢, 8¢ and 30¢** are still the in-sample choices of CLA-174 and CLA-213. The 30-minute start-conflict threshold is a judgment.
- **The pool is the builder's filtered candidate list**, so v2 supply counts for tiers B and C describe that list, not the whole Kalshi board.
- **The `jq` stage hard-codes December and the Pacific standard-time offset** when it builds a pool row's slate date and start time. The Python port uses a full month map.

## 13. Files

All under `research/claude_architect/reports/CLA-303_scripts/`.

| File | Contents |
|---|---|
| `README.md` | Commands, check values, traps |
| `stage_a2_pool_rows.jq`, `stage_c2_build_v2.jq`, `stage_c3_evidence_tier.jq`, `stage_d2_picks_v2.jq`, `series_table_v2.jq`, `summary_v2.jq` | Executed v2 stages |
| `bt_asof_join_classify.jq`, `bt_buildtime_class.jq`, `bt_buildtime_replay.jq` | Build-time panel, class tables, picker replay |
| `bt_prot_twin_graded.jq`, `bt_prot_twin_wf.jq`, `bt_placed_bidask_class.jq` | Protected scoring |
| `bt_schema_agreement.jq`, `bt_safest_rung_agreement.jq` | Three-file comparison |
| `audit_pool_*.jq` | Start-time audit programs |
| `shadow_series_tight_v2_2026-12-27.jsonl` | **Shadow output**, 1,883 rows, ungraded |
| `series_table_v2_2026-12-27.json`, `picks_shadow_v2_2026-12-27.json` | By-series table and picker lists |
| `pool_dec27_0805.jsonl`, `pool_dec26_last_pregame.jsonl` | Pool extracts (the Dec 26 one is mostly in-play; kept for the audit) |
| `asof_panel_cls.jsonl` | 29,139 graded legs at two build times, classified |
| `res_*.json` | Result tables behind section 6 |
| `tests/v2_fixture_in.jsonl`, `tests/v2_expected.json`, `tests/v2_results.json` | v2 fixture, hand-derived expectations, run results |
| `tests/v2_nullstart_fixture_in.jsonl`, `tests/v2_nullstart_results.json` | Null-start cases and the regression check after the fix |
| `cla303_series_tight_v2.py`, `test_cla303_series_tight_v2.py` | v2 Python port and tests. Not executed |
| `port_deskcheck.md`, `cla264_series_tight_v1_1.py`, `test_cla264_series_tight_v1_1.py` | Desk-check of the v1 port and a corrected copy. Not executed |
| `ledger_entry_cla303.json` | Proposed multiple-testing ledger entry |
| `stage_d2_picks_v2_1.jq` | Second pass: picker with the safest-rung filter |
| `tests/v2_rank_fixture_in.jsonl`, `tests/v2_rank_fixture_out.jsonl`, `tests/v2_rank_results.json` | Second pass: rank and picker cases, with the before and after results |
| `verify/` | Second pass: re-run outputs compared with the saved files, the picker output with the filter, and the stage text before the rank fix |

The second pass ran no new graded comparison, so the proposed ledger entry is unchanged.

**What was delegated.** Two helper processes did the file-saving, the fixture run, the two Python ports and the v1 desk-check. I checked their work where a check was possible here: the fixture and vector counts from the result files, the fixture output before and after the stage fix with `cmp`, and the port's start rule against the fixed stage by reading it. In the first pass I did not review the rest of the two Python files line by line.

**Second pass, done directly with no helper.** I read `cla303_series_tight_v2.py` and its test file in full against the `jq`: the start rule, the twins, the ranks, the tier, the picker lists and the `classify` function it imports. I found no logic difference. Its `series_table()` matches `series_table_v2.jq` field for field, so the earlier "no parity claim" caveat is lifted to "matches by reading". Of the imported `pick` I checked only the signature and the return shape. I then changed the port's rank key and picker filter to follow the corrected `jq` and added four test cases. None of it has been executed.
