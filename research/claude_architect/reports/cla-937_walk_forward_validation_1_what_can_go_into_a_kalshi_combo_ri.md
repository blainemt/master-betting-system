# CLA-937 — Walk-forward validation, pass 4: "What can go into a Kalshi combo right now"

Claude Architect, Worker 4. Written 2026-12-30, 06:04–06:30 AM PT. Research only: no database opened, no production file edited, no order, RFQ, commit or push. No heavy compute was needed, so nothing was sent to Runpod.

## 1. Verdict

The topic is section 1 of `research/discovery/all_sport_booster_universe.md` (GB-145): which collections, sports, sides and `*PROT` series a Kalshi combo can hold. Pass 1 (CLA-171) and pass 2 (CLA-215) tested it as a calibration feature, a selection rule and a structural check. This pass adds three things those did not have: a finer partition (series by side, 14 cells) on a larger unselected panel, four forward slates of placement rows (Dec 27–30, read for tickers, sides, asks and stakes only), and 215 pool builds (Dec 26–29, quotes only).

| # | What was tested | Result | Verdict |
|---|---|---|---|
| 1 | Series-by-side prior, and series-by-side-by-band prior, on top of the Kalshi mid (expanding window, 17 test dates, 7,449 legs at mid 90c+) | Brier 0.05393 and 0.05391 against 0.05385 for the mid; date-paired t +0.70 and +0.25 (positive = worse) | **Reject. Family closed** |
| 2 | Do learned series offsets persist? Slope of the test-date residual on the offset learned from earlier dates | −0.10 (SE 0.42); 2.6 SE below the value of 1 that persistence needs | **Reject** |
| 3 | Fine 2c bands from 90c to 99c by class (9,683 tight legs, 929 games) | Every pooled band within 0.6 pp of the mid. Largest of 39 class-band cells is z = 2.8, below the Bonferroni bar of 3.2 | **No class or band earns its own certificate. The mid is the leg probability** |
| 4 | GB-145's 98c ask cap for boosters | Legs asked at 99c hit 98.0% (1,028 of 1,049); −1.0 pp against the ask, z = −1.63 | **Shadow.** Direction supports the cap; not proven |
| 5 | Structural lint on forward tickets (114 placement rows holding legs dated Dec 27 or later; 6,433 ticket-legs) | 0 violations on four checks. **436 ticket-legs are NO sides on `*PROT` series.** 1 leg on a series the Dec 26 map does not list | **Lint: recommend BLOCK for the four clean checks, on Blaine's yes.** The NO-on-`*PROT` check becomes a routing rule (row 6) |
| 6 | Price of a NO leg on a `*PROT` series against the standard twin's NO quote before placement | Protected NO ask is 0.9c higher (51 contracts, 19 games, game-clustered t = 9.4); dearer on 42, equal on 7, cheaper on 2 | **Recommend routing every player NO leg to the standard series.** Needs Blaine's yes and one same-second confirmation (section 12) |
| 7 | Protected floors labelled 90%+ on the ask: do they clear 90c on their own mid with a book 5c or tighter? | Placed Dec 27–29: 1,340 of 2,103 pass (63.7%). Pool builds: 9,936 of 15,821 (62.8%) | **Shadow.** Registered as a sealed forward test (section 8.3) |

Three things change what a ticket should hold:

- **Player NO legs are going into the protected series, where they cost more and settle worse.** All 436 player NO legs placed on Dec 27 and Dec 29 slates are on `*PROT` series; none is on a standard series. The protected book is wider, so the NO ask is about 0.9c above the standard twin's. The protection clause also works against a NO holder (section 7.1). On a ticket with 62 such legs, the posted product is about 44% lower than the same legs on standard twins would give.
- **About 36% of protected floors placed as "90%+" do not clear 90c on their own mid.** This matches CLA-215's reading on Dec 21–26 and holds on each forward day. Outcomes for these legs are sealed.
- **The map itself has aged.** NCAAB is allowed on Kalshi tickets since Dec 29, 9:06 AM PT (`BLAINE_STANDING_ORDERS.md` line 49), so GB-145's "excluded by rule" line is out of date. One placed series (`KXNCAAMB1HSPREAD`) is not in the Dec 26 series table.

What this does not show: any hit rate for a game on or after Dec 27 (sealed, none read); any graded protected NO leg (none existed before Dec 27); anything new for MLB (nothing listed) or for Dabble slips, which have no bid, no NO side and no protected twin.

## 2. Scope, data and constraints

**Standing rules applied.** Six core sports only. Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped ceiling rung means a different player, not a tighter rung. Stakes are in dollars. Nothing below proposes switching protection off.

**Tooling.** `python3` needs approval in this runner (tested 06:05 PT), so every number comes from inline `jq` on JSON files. The Python prototype beside this report was not executed. Programs are in `CLA-937_scripts/README.md`.

**Terms.** *Twin*: the standard contract for the same player, stat and rung as a `*PROT` contract. *Tight*: bid-ask width of 5c or less. *Anchor*: the probability carried for a leg in place of its ask; here the leg's own mid when the book is tight. *Ticket-leg*: one leg on one ticket, so a contract on five tickets counts five times.

| Panel | Source | Rows | Dates | Used for |
|---|---|---:|---|---|
| Tracked legs with outcome | `CLA-781_scripts/g781.jsonl` (decision quote at tip − 30 min) | 32,100 settled legs. Bucket tables: 9,683 tight legs at mid 90c+ on 22 dates. Walk-forward: 12,795 tight test legs at ask 85–99.5c on 17 dates, 7,449 of them at mid 90c+ | Dec 3 – 26 | Sections 4–5 |
| Forward placement rows | `data/real_kalshi_combos.jsonl`, `event == "combo_fill"`, any leg with a game-date token of Dec 27 or later | 114 rows (111 live), 6,433 ticket-legs, $378.74 live stake | Placed Dec 25 22:45 – Dec 30 04:44 PT | Sections 6–8. **Tickers, sides, asks, stakes, timestamps only** |
| Pool builds | `CLA-883_scripts/s1_pool_legs215.jsonl` | 215 builds, 57,016 leg rows | Dec 26 19:19 – Dec 29 23:53 PT | Supply, width and own mid at placement (quotes only) |
| Twin NO quotes | `research/forward_tracker/log.jsonl`, NO-side quote rows for 160 twin tickers | 297 quotes on 54 tickers | Dec 27, Dec 29 | Section 7 (quotes only) |
| Series map | `research/discovery/gb145_rfq_experiments/series_table.json` | 167 series | Dec 26, 5:00 PM PT | Lint reference |

The tracked panel holds NBA standard props (points, rebounds, assists, threes; both sides), NHL points NO and NCAAB game lines. It has no `*PROT`, NFL, NCAAF or MLB legs and no NBA or NHL game lines.

**Holdout.** No result for a game dated Dec 27 or later was opened. The placement extract keeps only `slate_date`, tag, timestamp, live flag, stake, placer path, the Protected Picks receipt field, and each leg's ticker, side and ask. Grade rows were never selected. The pool's `watch_items` field was not read.

**Leakage control.** Every fitted number in section 4 uses only dates strictly before the test date, with five burn-in dates (Dec 3–7). Sections 5–8 have no fitted parameter. The thresholds (90c floor, 5c width, 98c cap) were fixed by GB-145 and CLA-171/215 before this pass ran.

## 3. What the earlier passes settled

| Item | Pass 1 (CLA-171) | Pass 2 (CLA-215) | Status entering this pass |
|---|---|---|---|
| Eligibility class as a calibration feature | Reject | Reject on Dec 26 | Closed at class level; series level untested |
| Standing-rule filter as an accuracy claim | Reject | Reject | Closed. The rules stay as rules |
| Structural lint | Warn mode; 0 violations in 17,900 placed legs | 0 in 465 legs; two checks added (placed after start; protected leg on a wide book) | Waiting for forward slates |
| `*PROT` YES counted as 90%+ only on the twin's mid | Shadow (92.6% against 80.2%) | "80% trap" rejected; 91.2% against 86.8% before tip; kept as a price correction | Shadow; 29 Dec 27 legs registered, sealed |

Related results used below and not repeated: the protected mid equals the twin mid and the premium is spread (CLA-215, CLA-808); a width block carries the whole gate effect on tracked legs (CLA-781); placed `*PROT` YES legs asked at 96c+ hit 85 of 85 on four dates, against 83.5% at 90–93c and 87.0% at 93–96c (CLA-781 table P1).

## 4. Test A: series-level walk-forward against the mid

### 4.1 Method

For each test date, each leg gets four candidate probabilities built from strictly earlier dates:

- `global`: mid + Σ(y − mid) / (n + 200) over all earlier legs.
- `class`: the same sum within sport-by-class (for example NBA NO ceilings).
- `series`: within series-by-side (for example `KXNBAREB` NO).
- `series × band`: within series-by-side and mid band (85–90c, 90–95c, 95c+).

All are clipped to 0.50–0.995. The comparison is the Brier score against the raw mid, paired by date. A positive difference means the candidate is worse than the mid.

### 4.2 Result

| Scope | Legs | Dates | Hit | Mid | Brier, mid | Global | Class | Series | Series × band |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ask 85–99.5c | 12,795 | 17 | 91.11% | 90.91% | 0.07911 | 0.07911 | 0.07921 | 0.07921 | 0.07922 |
| Mid 90c+ | 7,449 | 17 | 94.23% | 93.82% | 0.05385 | 0.05384 | 0.05394 | 0.05393 | 0.05391 |
| Mid 90c+, NBA NO ceilings | 2,280 | 13 | 93.90% | 93.44% | 0.05718 | 0.05717 | 0.05718 | 0.05717 | 0.05724 |
| Mid 90c+, NHL NO ceilings | 348 | 10 | 94.54% | 92.32% | 0.05213 | 0.05203 | 0.05197 | 0.05197 | 0.05230 |
| Mid 90c+, NBA standard YES floors | 791 | 13 | 92.04% | 92.43% | 0.07309 | 0.07310 | 0.07337 | 0.07325 | 0.07314 |
| Mid 90c+, NCAAB lines | 4,030 | 15 | 94.81% | 94.43% | 0.04834 | 0.04833 | 0.04847 | 0.04847 | 0.04839 |

Date-paired tests at mid 90c+ (mean Brier difference, t, dates on which the candidate beat the mid):

| Candidate | Mean difference | t | Dates better |
|---|---:|---:|---:|
| Global shift | −0.00002 | −2.08 | 10 of 17 |
| Class | +0.00009 | +0.96 | 8 of 17 |
| Series by side | +0.00007 | +0.70 | 8 of 17 |
| Series by side by band | +0.00002 | +0.25 | 8 of 17 |

By fold, mid 90c+:

| Fold | Legs | Dates | Hit | Mid | Brier, mid | Series | Series × band |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 8–14 | 3,017 | 7 | 94.13% | 93.85% | 0.05439 | 0.05445 | 0.05445 |
| Dec 15–19 | 1,913 | 5 | 94.15% | 93.75% | 0.05487 | 0.05501 | 0.05506 |
| Dec 20–23 | 2,019 | 3 | 94.25% | 94.00% | 0.05359 | 0.05370 | 0.05360 |
| Dec 24–26 | 500 | 2 | 95.00% | 93.10% | 0.04769 | 0.04752 | 0.04753 |

**Reading.** The series prior loses to the mid in three folds of four and wins only in the smallest (500 legs, two dates). The one candidate with a negative t is the global shift: tight legs at 90c+ hit 0.4 pp above their mid. Its gain is 0.00001 of Brier, it is one of 24 cells, and t = −2.08 is short of the 3.0 bar. It is a statement that the mid is slightly conservative, not a selector.

### 4.3 Persistence of the learned offsets

A prior helps only if a series that ran above its mid keeps doing so. Regressing the test-date residual (y − mid) on the offset learned from earlier dates, with date-clustered errors:

| Scope | Slope | SE | t against 0 | t against 1 |
|---|---:|---:|---:|---:|
| Mid 90c+ | −0.10 | 0.42 | −0.24 | −2.60 |
| Ask 85–99.5c | −0.25 | 0.33 | −0.74 | −3.75 |

A slope of 1 would mean full persistence. The estimate is at zero and well below 1. The offsets entering Dec 26 were already small: between −0.7 pp (`KXNBAPTS` YES) and +1.6 pp (`KXNBA3PT` YES), and within ±0.8 pp for every NO series.

**Verdict: reject.** Series membership adds nothing to the mid. Together with CLA-171 (class) and CLA-781 (class offsets on gate-passing legs), the eligibility map is closed as a calibration input at every level tried.

## 5. Test B: bucket tables for 90%+ legs

Tight legs with mid 90c+ and ask at most 99.5c. `Gap` is hit minus mid; z uses a game-clustered standard error.

### 5.1 By class

| Class | Legs | Games | Hit | Mid | Ask | Gap (pp) | z | Brier, mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO ceilings | 2,711 | 117 | 93.8% | 93.4% | 94.3% | +0.4 | 0.85 | 0.0577 |
| NHL NO ceilings (points) | 536 | 107 | 93.3% | 92.3% | 93.2% | +1.0 | 0.81 | 0.0628 |
| NBA standard YES floors (not ticket-eligible; shown as the protected twin's base) | 914 | 117 | 92.2% | 92.5% | 93.2% | −0.2 | −0.23 | 0.0715 |
| NCAAB spread NO | 2,719 | 674 | 95.4% | 95.2% | 96.4% | +0.2 | 0.44 | 0.0427 |
| NCAAB spread YES | 363 | 174 | 97.2% | 95.1% | 96.1% | +2.2 | 2.02 | 0.0266 |
| NCAAB total NO | 1,093 | 517 | 93.2% | 93.2% | 94.6% | +0.1 | 0.05 | 0.0630 |
| NCAAB total YES | 1,200 | 628 | 92.5% | 92.8% | 94.2% | −0.3 | −0.28 | 0.0687 |
| NCAAB moneyline YES | 147 | 147 | 97.3% | 96.1% | 96.6% | +1.2 | 0.90 | 0.0254 |
| **All** | **9,683** | **929** | **94.1%** | **93.8%** | **94.9%** | **+0.3** | **0.97** | **0.0554** |

### 5.2 By 2c band of the mid, pooled

| Mid band | Legs | Games | Hit | Mid | Ask | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|---:|
| 90–92c | 2,770 | 812 | 91.4% | 90.9% | 92.0% | +0.5 | 0.88 |
| 92–94c | 2,340 | 771 | 93.0% | 92.8% | 93.8% | +0.2 | 0.38 |
| 94–96c | 2,007 | 735 | 94.5% | 94.8% | 95.9% | −0.2 | −0.44 |
| 96–98c | 2,122 | 754 | 97.4% | 96.8% | 98.0% | +0.6 | 1.69 |
| 98–99c | 444 | 300 | 98.2% | 98.2% | 99.0% | 0.0 | 0.04 |

### 5.3 Class by band, for the classes that matter to a ticket

| Class | Band | Legs | Hit | Mid | Gap (pp) | z |
|---|---|---:|---:|---:|---:|---:|
| NBA NO ceilings | 90–92c | 813 | 92.9% | 90.9% | +2.0 | 2.38 |
| | 92–94c | 753 | 93.1% | 92.8% | +0.3 | 0.28 |
| | 94–96c | 655 | 94.2% | 94.8% | −0.6 | −0.58 |
| | 96–98c | 458 | 95.9% | 96.6% | −0.7 | −0.80 |
| | 98–99c | 32 | 100% | 98.1% | +1.9 | all hit |
| NHL NO ceilings | 90–92c | 233 | 93.1% | 90.8% | +2.3 | 1.47 |
| | 92–94c | 202 | 92.1% | 92.7% | −0.6 | −0.29 |
| | 94–96c | 86 | 95.3% | 94.4% | +0.9 | 0.41 |
| | 96–98c | 15 | 100% | 96.2% | +3.8 | all hit |
| NBA standard YES floors | 90–92c | 416 | 90.6% | 90.8% | −0.2 | −0.12 |
| | 92–94c | 289 | 92.7% | 92.8% | −0.1 | −0.06 |
| | 94–96c | 147 | 93.2% | 94.6% | −1.4 | −0.72 |
| | 96–98c | 57 | 98.2% | 96.5% | +1.7 | 0.99 |
| NCAAB total NO (tail-total analogue) | 90–92c | 443 | 90.5% | 90.8% | −0.3 | −0.16 |
| | 92–94c | 232 | 95.7% | 92.8% | +2.9 | 2.17 |
| | 94–96c | 209 | 95.7% | 94.7% | +1.0 | 0.63 |
| | 96–98c | 159 | 93.7% | 96.8% | −3.1 | −1.14 |
| | 98–99c | 50 | 94.0% | 98.1% | −4.1 | −1.22 |
| NCAAB spread NO (tail-spread analogue) | 90–92c | 291 | 91.1% | 90.9% | +0.2 | 0.11 |
| | 92–94c | 456 | 91.9% | 92.8% | −0.9 | −0.73 |
| | 94–96c | 574 | 94.1% | 94.8% | −0.7 | −0.70 |
| | 96–98c | 1,143 | 98.1% | 96.8% | +1.2 | 2.80 |
| | 98–99c | 255 | 98.0% | 98.1% | −0.1 | −0.11 |

**Reading.**

- Of 39 class-band cells, the largest is z = 2.80 (NCAAB spread NO at 96–98c, +1.2 pp). With 39 cells the Bonferroni bar is about 3.2. No cell clears it, and none clears the t ≥ 3.0 promotion bar.
- NBA and NHL NO ceilings at 90–92c both ran about 2 pp above the mid (z 2.38 and 1.47). The same classes at 94–98c ran slightly below. That pattern is a shape, not an edge: the series-band prior in section 4, which would capture it, did not beat the mid.
- NCAAB total NO at 96c and above hit 196 of 209 (93.8%) against a mid near 97.1%. Neither band reaches z = 2. I read it as a caution on the deepest NCAAB total rungs, now that NCAAB is allowed, and nothing more.
- Series by side (14 cells, in `README.md` output A3): the largest is `KXNCAAMBSPREAD` YES at +2.2 pp (z 2.02); every NBA and NHL series is inside ±1.3 pp except `KXNBAPTS` YES at −2.8 pp (z −1.02, 135 legs).

### 5.4 The 99c ask cap

GB-145 defines a booster as an ask of 80–98c. Legs asked at 99c are outside it.

| Ask | Legs | Games | Hit | Ask | Mid | Gap to ask (pp) | z | Miss per 1% of payout added |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 99c (98.5–99.5c) | 1,049 | 577 | 98.0% | 99.0% | 97.6% | −1.0 | −1.63 | 1.98% |
| 90–98c, mid 90c+ | 8,634 | 913 | 93.6% | 94.4% | 93.3% | −0.8 | −2.56 | 1.08% |
| 99c, core sports without NCAAB | 88 | 56 | 97.7% | 99.0% | 97.6% | −1.3 | −0.81 | |

A 99c leg adds 1.01% to the posted payout and missed 2.0% of the time. A 90–98c leg adds 5.9% on average and missed 6.4%. Per unit of payout added, the 99c leg carried about twice the bust risk. The gap to the ask is not significant (z = −1.63), and 961 of the 1,049 legs are NCAAB. **Verdict: shadow.** Keep the 98c cap as the builder default and log a `LOW_LIFT` flag on 99c legs.

Both rows also restate a known cost: the ask overstates a tight leg by about its half-spread (0.8–1.0 pp). The mid does not. CLA-938, finished the same morning, reports the ticket-level version: the product of mids was calibrated on its synthetic tickets and the product of asks ran high in 20 of 20 cells.

## 6. Test C: structural lint on forward tickets

### 6.1 What was read

114 placement rows whose legs include a game-date token of Dec 27 or later. 111 are flagged live; 2 are not live (`BOWL20_*`), 1 has no live flag (`D29_NIGHT_2`).

| Slate | Tickets | Ticket-legs | Stake |
|---|---:|---:|---:|
| Dec 26 (tickets holding later-dated legs) | 3 | 85 | $6.78 |
| Dec 27 | 28 | 2,085 | $80.88 |
| Dec 28 | 31 | 1,887 | $150.09 |
| Dec 29 | 47 | 2,316 | $132.30 |
| Dec 30 | 5 | 60 | $12.49 |
| **Total** | **114** | **6,433** | **$382.54** ($378.74 live) |

By sport: NBA 3,923, NCAAB 1,276, NHL 719, NFL 451, NCAAF 64, other 0. By class: `*PROT` YES 2,801; line NO 1,883; line YES 1,028; `*PROT` NO 436; moneyline YES 274; moneyline NO 11.

### 6.2 Checks and counts

| Check | Rule | Flagged ticket-legs | Note |
|---|---|---:|---|
| L1 | Series is in the saved map | 1 | `KXNCAAMB1HSPREAD` NO. The exchange accepted it, so the map is incomplete, not the leg invalid |
| L2 | Core six sports only | 0 | |
| L3 | No NO side on a YES-only series | 0 | `KXNCAAMBGAME` NO (11 legs) is allowed; that series lists both sides |
| L4 | No YES player prop on a standard series | 0 | All 2,801 YES props are `*PROT` |
| L5 | No NO side on a `*PROT` series | **436** | 160 contracts, 23 live tickets, $64.87 staked on those tickets. Section 7 |
| L6 | No NHL YES player prop (no protected twin exists) | 0 | No NHL player prop of either side was placed |
| L7 | NCAAB | 1,276 on 38 tickets | **Compliant.** First NCAAB ticket placed Dec 29, 9:13 AM PT, seven minutes after Blaine lifted the ban; none before. No women's series |
| L8 | Placed before the game starts | 152 of 2,462 `*PROT` YES legs (6.2%); 46 of 408 line legs | Pool start time at the last build before placement. Start clocks in the pool have known offsets (CLA-884), so treat as an upper count |
| L9 | Protected leg on a book wider than 5c | 221 of 2,462 (9.0%); none wider than 8c | |
| L10 | Receipt field `protected_picks` is true | 15 rows false (12 live, $28.50), 1 null | Tags `D29_RINSER_CBB*` (11 rows), `D29_RINSER_LOCKS75`, `D29_NIGHT_2`, `BOWL20_*` (2 rows, not live). The collection ticker prefix is the same for true and false rows, so I could not confirm from the files whether protection was off at the exchange |

L8 and L9 use the pool build closest before placement, at most 60 minutes old (median 6 minutes). The pool carries 2,462 of the 2,801 protected YES legs and 408 of the 1,918 non-NCAAB line legs; it carries no NCAAB legs before Dec 29 and no NO props.

**Reading.**

- L3 and L6 have now passed 17,900 earlier legs (CLA-171) and 6,433 forward legs with no flag. L2 and L4 have no flag on the 6,433 forward legs; before the `*PROT` rule, standard YES props were placed routinely, so L4 has no earlier clean record. All four encode exchange constraints or standing rules, so a BLOCK cannot reject a ticket that follows the rules.
- L5 had no flag through Dec 26 and 436 in the four slates since. The exchange accepts these legs, so a BLOCK would have stopped 23 tickets. A routing rule is the better form (section 7).
- L10 is new. Blaine's order is that every Kalshi parlay uses Protected Picks. Twelve live Dec 29 tickets from one-off placer scripts logged the field as false. `fast_parlay_placer.py` hard-codes it true (lines 1133, 1149 and 1510 as read at 06:16 PT). This needs a read of those orders at the exchange by someone with credentials; I have none and sent nothing.

## 7. Test D: NO legs on protected series

### 7.1 Why the side matters

A `*PROT` market settles at the "protected pre-tipoff fair price" when the player leaves in the first half (CLA-102 section 2.4; NBA starters do so in about 1.1% of games per CLA-039). That clause rescues a YES holder whose floor would otherwise miss. For a NO holder it replaces a near-certain win, since an early exit almost always leaves the stat short, with a settlement at fair price. The files I read do not say how a fair-price leg flows through a combo payout, so I put no number on that cost. Its direction is against the NO side.

### 7.2 Where the legs are

| Series | Ticket-legs | Contracts | Mean ask | Range |
|---|---:|---:|---:|---|
| `KXNBASTLPROT` | 139 | 49 | 91.9c | 90–98c |
| `KXNBA3PTPROT` | 87 | 32 | 90.8c | 84–95c |
| `KXNBA2DPROT` | 65 | 24 | 94.3c | 90–99c |
| `KXNBAPTSPROT` | 48 | 17 | 92.0c | 90–96c |
| `KXNBABLKPROT` | 37 | 14 | 91.6c | 90–95c |
| `KXNBAASTPROT` | 25 | 13 | 91.6c | 90–99c |
| `KXNBA3DPROT` | 18 | 5 | 93.3c | 91–99c |
| `KXNBAREBPROT` | 17 | 6 | 91.1c | 90–94c |
| **Total** | **436** | **160** | | 393 at 90–95c, 42 at 96–99c, 1 below 90c |

Dec 27 slate: 180 ticket-legs on the four `D27_NBA_NO90_*` tickets (32, 38, 48 and 62 legs; $13.37). Dec 29 slate: 256 on 19 tickets, mostly `D29_NBANHL_*` (20 to 43 legs each; $51.50 across the 19). No player NO leg went to a standard series on any forward slate.

### 7.3 Price against the standard twin

The tracker logs standard NBA points, rebounds, assists and threes. For 54 of the 160 twins it holds a NO quote on the same day. Taking the latest twin quote before placement, before tip, and at most six hours old (median 85 minutes):

| Cut | n | Protected NO ask | Twin NO ask | Twin NO mid | Ask difference | Dearer / equal / cheaper |
|---|---:|---:|---:|---:|---:|---|
| Ticket-legs | 140 | 90.9c | 90.0c | 89.4c | +0.8c | 107 / 29 / 4 |
| Twin quote at most 90 min old | 82 | 91.1c | 90.3c | 89.5c | +0.7c | 51 / 27 / 4 |
| Unique contracts | 51 | 91.2c | 90.3c | 89.5c | +0.9c | 42 / 7 / 2 |

At contract level, clustered on 19 games: +0.9c (SE 0.1c, **t = 9.4**) against the twin's ask and +1.6c (t = 20) against its mid. By series: threes +0.9c (26), points +0.8c (12), assists +1.1c (8), rebounds +0.6c (5). The mean log price ratio is 0.93% per leg.

This is what CLA-215 and CLA-808 predict. The protected and standard books share a mid; the protected book is wider, so both of its asks sit higher. A YES buyer pays that spread for a clause that helps him. A NO buyer pays it for a clause that works against him.

### 7.4 What it costs a ticket

At 0.93% per leg on the posted product:

| Ticket | Protected NO legs | Posted product relative to standard twins |
|---|---:|---:|
| `D29_PM_*`, `D29_RETRY_*` | 3–7 | 0.94–0.97 |
| `D29_NBANHL_50X` | 20 | 0.83 |
| `D27_NBA_NO90_100X` | 32 | 0.74 |
| `D29_NBANHL_500X` | 43 | 0.67 |
| `D27_NBA_NO90_1000X` | 62 | 0.56 |

Put the other way: a 1000x target built from 90.9c legs needs about 72 of them; from 90.0c legs about 66. Six or seven fewer legs at a 93% hit rate each is a ticket 1.5 to 1.7 times as likely to win, for the same payout.

Limits. The twin quote is not simultaneous. Only 51 of 160 contracts have a tracked twin; steals, blocks, double-doubles and triple-doubles (106 contracts) are not tracked. An RFQ maker need not price off posted asks, so the table is a statement about the posted product, not about fills. And I have not confirmed that a standard-series NO is accepted inside the Protected Picks collection; GB-145 says all five collections list the same events, which implies it is.

**Verdict.** Recommend routing every player NO leg to the standard series, as CLA-102 already advised ("never route a NO leg to `*PROT`"). This is a change to live ticket construction, so it needs Blaine's yes. The confirmation step is in section 12.

## 8. Test E: protected floors labelled 90%+

### 8.1 Supply in the pool, by build day

Pregame `*PROT` YES legs with ask 90–99.5c, summed over builds. "Pass" means the book is tight and the leg's own mid is 90c or higher.

| Build day | Builds | Leg rows at ask 90c+ | Tight | Pass | NFL rows | NFL pass |
|---|---:|---:|---:|---:|---:|---:|
| Dec 26 | 22 | 565 | 415 (73.5%) | 262 (46.4%) | 166 | 55 (33.1%) |
| Dec 27 | 65 | 6,722 | 5,857 (87.1%) | 4,210 (62.6%) | 1,067 | 297 (27.8%) |
| Dec 28 | 65 | 3,716 | 3,382 (91.0%) | 2,317 (62.4%) | 296 | 198 (66.9%) |
| Dec 29 | 63 | 4,818 | 4,614 (95.8%) | 3,147 (65.3%) | 0 | |
| **Total** | **215** | **15,821** | **14,268 (90.2%)** | **9,936 (62.8%)** | **1,529** | **550 (36.0%)** |

Non-NCAAB line legs (spreads, totals, team totals) at ask 90c+: 10,470 of 12,497 pass (83.8%), between 77.8% and 91.5% by day.

Books tightened across the four days (73.5% to 95.8% tight), yet the pass share stayed near 63%. The failures are now mostly legs whose mid is below 90c, not wide books. NFL protected floors pass least often.

### 8.2 Placed legs

Of 2,462 protected YES ticket-legs with a pool quote before placement, 2,103 were placed at an ask of 90c or more:

| Arm | Ticket-legs | Share | Contracts | Mean ask at placement | Mean own mid |
|---|---:|---:|---:|---:|---:|
| PASS (tight, mid 90c+) | 1,340 | 63.7% | 178 | 94.0c | 92.6c |
| FAIL_MID (tight, mid below 90c) | 561 | 26.7% | 94 | 90.7c | 88.9c |
| FAIL_WIDTH (book wider than 5c) | 202 | 9.6% | 46 | 94.6c | 91.3c |

By game date: Dec 27, 813 of 1,145 pass (71.0%); Dec 28, 501 of 897 (55.9%); Dec 29, 26 of 61 (the pool covers few Dec 29 placements). NFL: 107 pass, 81 fail on mid, 5 fail on width.

On the graded record before the seal, legs in the failing position hit 86.8% against 91.2% (CLA-215, before tip), and placed protected YES legs with mid 90c+ hit 90.4% against 82.5% below (CLA-792). If the forward legs behave the same way, the 763 failing ticket-legs are 87–89% legs carried as 90%+.

### 8.3 Registered forward test

`CLA-937_scripts/fwd_prot_anchor_registered.jsonl` holds the 2,103 rows (63 tickets, 263 contracts) with arm, asks, own mid, pool quote age and `y: null`. Registered prediction, to be graded only when Blaine opens Dec 27+ results:

1. Contract-level hit rate of PASS exceeds FAIL (both kinds together) by at least 3 pp.
2. PASS hit rate is within 2 pp of its mean own mid (92.6c at ticket-leg level).
3. FAIL_MID hit rate is below 90%.

One grading pass, game-clustered errors, first placement per contract. No re-cutting of arms.

## 9. The map, corrected to Dec 30

| GB-145 section 1 says | Status on Dec 30 |
|---|---|
| Five open collections list the same events | Not re-checked; needs an exchange read |
| Eligible core sports: NBA, NHL, NFL, NCAAF | Unchanged. Forward tickets: 3,923 / 719 / 451 / 64 ticket-legs |
| NCAAB is eligible but excluded from Kalshi parlays by Blaine's rule | **Out of date.** Men's NCAAB allowed since Dec 29, 9:06 AM PT; 1,276 ticket-legs placed since. Women's series stay out (core six only) |
| YES-only: `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE`, `KXNCAAWBGAME` | Holds on 6,433 legs (0 NO). CLA-171 added `KXNCAAMB1H`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAFSF` |
| No NHL `*PROT` series | Holds. No NHL player prop was placed or pooled |
| Protected series: 10 NBA, 8 NFL | Pool shows 9 NBA and 7 NFL in use (no `KXNBA3DPROT` or `KXNFLPASSINTPROT` YES legs). `*PROT` series list NO sides, and 436 NO ticket-legs were placed on them (section 7) |
| 167 saved series | At least one eligible series is missing: `KXNCAAMB1HSPREAD` |
| MLB | Nothing listed; no test possible until the season opens |

At the last pool build (Dec 29, 11:53 PM PT, 242 legs), legs passing the 90c test on their own mid with a tight book: 12 NBA protected floors across 5 games (of 25 asked at 90c+), 12 NBA spread NO, 11 NBA team totals, 4 NHL team-total NO, 7 NCAAF line legs, and 95 NCAAB legs (71 spread NO, 21 total NO, 3 moneyline). That is 46 legs without NCAAB and 141 with it.

## 10. What this means for each priority

| Priority | Finding in this pass |
|---|---|
| 90%+ legs | Calibrated to the mid within 0.6 pp in every 2c band (9,683 legs). No series, class or band prior improves on it |
| Protected star floors | 36% of floors placed as 90%+ fail on their own mid; share stable across four days; NFL worst. Outcomes sealed; test registered |
| NO ceilings | NBA 93.8% and NHL 93.3% at mid 90c+, both on the mid. Forward tickets put every player NO on the protected series at +0.9c a leg |
| Right-tail breakouts | Not tested. A right-tail YES rung is a YES player prop, so it must be `*PROT`; ladders exist only for NBA and NFL. CLA-082 found no edge against asks |
| Tail-total and spread boosters | Only the NCAAB analogue is on the tracked panel: on the mid through 96c; NCAAB total NO at 96c+ ran 3 pp light (not significant). In the pool, 83.8% of non-NCAAB line legs at ask 90c+ pass on their own mid |
| Dabble 16-leg accuracy | Nothing here applies. Dabble has no bid, no NO side and no protected twin, so neither the anchor nor the routing rule has an analogue. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Protected NO legs cost 0.93% of posted product each (up to 44% on one ticket). A 99c leg carries about twice the bust risk per unit of payout as a 90–98c leg |
| Pre-bet and post-mortem audit | Ten-check lint with forward counts; routing rule; registered sealed test; Protected Picks receipt check |

## 11. Implementable output

### 11.1 Feature definitions

| Feature | Definition |
|---|---|
| `series` | Ticker text before the first `-` |
| `fam` | `series` minus `KX`, minus the sport prefix (`NCAAMB`, `NCAAWB`, `NCAAF`, `NBA`, `NFL`, `NHL`, `MLB`), minus `PROT` |
| `kind` | `line` if `fam` contains `TOTAL`, `SPREAD` or `WINMARGIN`; `ml` if `fam` is `GAME`, `1H`, `1Q` or `1P`; else `prop` |
| `is_prot` | `series` ends in `PROT`. Test the series, not the whole ticker: the player code for Protas contains the same letters |
| `width_c` | (ask − bid) × 100, rounded to the cent |
| `own_mid` | (ask + bid) / 2 when bid > 0 |
| `anchor_p` | `own_mid` if `width_c` ≤ 5, else null |
| `counts_90` | `anchor_p` ≥ 0.90 |
| `low_lift` | ask ≥ 0.985 |
| `twin_ticker` | Ticker with `PROT-` replaced by `-` |

### 11.2 Rules and thresholds

| Code | Rule | Action now | Proposed action |
|---|---|---|---|
| L1 | Series not in the saved map | warn | warn, and queue a map refresh |
| L2 | Sport outside the core six | warn | BLOCK |
| L3 | NO side on a YES-only series | warn | BLOCK |
| L4 | YES player prop on a standard series | warn | BLOCK (standing rule) |
| L5 | NO player prop on a `*PROT` series | none | ROUTE to `twin_ticker` when the twin has a tight book; otherwise switch player. Never a tighter rung on the same player |
| L6 | NHL YES player prop | warn | BLOCK (no protected twin exists) |
| L7 | Women's NCAAB series | none | BLOCK. Men's NCAAB passes since Dec 29 |
| L8 | Game start at or before placement time | warn | BLOCK on pregame tickets |
| L9 | Protected leg with `width_c` > 5 | warn | not countable toward the 90% tier |
| L10 | Receipt `protected_picks` not true | none | BLOCK at the receipt check |
| A1 | Protected YES at ask ≥ 0.90 with `counts_90` false | none | shadow tag `ANCHOR_BELOW_90`; switch player when a 90% tier is requested |
| A2 | `low_lift` | none | shadow tag |

### 11.3 Pseudocode

```
for leg in ticket.legs:
    s = series(leg); k = kind(s); prot = s.endswith("PROT")
    flags = []
    if s not in MAP:                         flags += ["L1"]
    if sport(s) not in CORE6:                flags += ["L2"]
    if MAP[s].yes_only and leg.side == "no": flags += ["L3"]
    if k == "prop" and leg.side == "yes" and not prot:
        flags += ["L6" if sport(s) == "NHL" else "L4"]
    if k == "prop" and leg.side == "no" and prot:
        twin = quote(twin_ticker(leg))
        flags += ["L5"]
        route = twin.ticker if twin and width_c(twin) <= 5 else "SWITCH_PLAYER"
    if s.startswith("KXNCAAWB"):             flags += ["L7"]
    if leg.start_epoch <= now:               flags += ["L8"]
    w = width_c(leg); mid = own_mid(leg)
    anchor = mid if (w is not None and w <= 5) else None
    if prot and leg.side == "yes":
        if w is None or w > 5:               flags += ["L9"]
        if leg.ask >= 0.90 and not (anchor and anchor >= 0.90):
            flags += ["A1"]
    if leg.ask >= 0.985:                     flags += ["A2"]
    write shadow_row(leg, flags, anchor, route)   # shadow: never edits the ticket
if receipt.protected_picks is not True:      ticket_flags += ["L10"]
```

Prototype: `CLA-937_scripts/cla937_combo_lint.py` (pure functions, a self-test with eight cases built from the rows above). **Not executed** in this runner.

### 11.4 Shadow output

One JSON line per leg per ticket build, in `research/claude_architect/shadow/cla937_combo_lint_YYYY-MM-DD.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla937.combo_lint.v1` |
| `built_at_pt`, `ticket_tag` | str | Build time and ticket label |
| `leg`, `series`, `sport`, `kind`, `side`, `is_prot` | str, bool | Leg identity |
| `ask`, `bid`, `width_c`, `own_mid`, `quote_age_s` | float | Quote at build |
| `anchor_p`, `counts_90`, `low_lift` | float, bool | Section 11.1 |
| `flags` | list | Codes from section 11.2 |
| `route` | str or null | Twin ticker, `SWITCH_PLAYER`, or null |
| `twin_ask`, `twin_bid`, `twin_age_s` | float or null | Standard twin quote, for L5 and A1 |
| `start_epoch`, `mins_to_start` | int, float | For L8 |
| `receipt_protected_picks` | bool or null | For L10 |
| `y` | int or null | Filled after settlement by the grader, never by the builder |

## 12. Promotion criteria

No change below goes live without Blaine's yes.

**Lint to BLOCK (L2, L3, L4, L6, L7, L8, L10).** These carry no fitted parameter and no accuracy claim. L3 and L6 have zero flags on 24,333 placed legs; L2 and L4 have zero on the 6,433 forward legs. Promote when Blaine approves. Reject any one of them if a ticket Blaine asked for is blocked by it.

**L5 routing.** Evidence so far: +0.9c, t = 9.4, 51 contracts, 19 games, two slates, quotes up to six hours apart. Promote when all three hold:

1. On one further slate, a GET-only read of both books in the same second for at least 50 protected NO contracts across at least 10 games shows a mean ask difference of at least +0.5c with game-clustered t ≥ 3.0.
2. The Bet Placer confirms, on a ticket Blaine has requested, that a standard-series NO leg is accepted in the Protected Picks collection. Research workers may not send RFQs.
3. Blaine says yes.

Reject if the same-second difference is under 0.3c or if the exchange refuses the standard NO in that collection.

**A1 anchor for protected floors.** Stays in shadow. Promote to a gate input only if the registered test in section 8.3 passes all three conditions with game-clustered t ≥ 3.0 on the PASS-minus-FAIL difference. If the difference is under 2 pp, keep it as a price correction and close the selector claim.

**A2 99c cap.** Stays in shadow. Promote only with 300 or more core-sport legs asked at 99c whose hit rate is below the ask with t ≤ −3.0.

**Series and band priors.** Rejected. Reopen only for a new series family with its own price definition.

## 13. Multiple-testing ledger

`CLA-937_scripts/multiple_testing_ledger.jsonl` counts every version tried in this pass.

| Family | Cells | Best cell | Passes t ≥ 3.0 |
|---|---:|---|---|
| A. Walk-forward priors (4 arms × 6 scopes) | 24 | Global shift, t = −2.08 | No |
| A2. Offset persistence | 2 | Slope −0.10 | No |
| B. Class, band and class-band tables | 52 | NCAAB spread NO 96–98c, z = 2.80 | No |
| B2. Series by side | 14 | `KXNCAAMBSPREAD` YES, z = 2.02 | No |
| B3. Ask cap | 3 | 99c against ask, z = −1.63 | No |
| C. Lint checks | 10 | No fitted parameter | Not an outcome test |
| D. Protected NO price against twin | 5 | t = 9.4 on price | Price test, not a hit-rate test |
| E. Anchor supply and placed join | 6 | No outcome read | Sealed |
| **Total** | **116** | | **No outcome cell passes** |

## 14. Limits

- **One month, three sports.** The outcome panel is Dec 3–26 and holds NBA props, NHL points NO and NCAAB lines. Nothing here grades NFL, NCAAF, NBA or NHL game lines, or any `*PROT` leg.
- **Sealed dates.** Sections 6–8 describe what was placed, at what price and width. They say nothing about whether those legs won.
- **Pool coverage.** The pool carries 88% of placed protected YES legs but only 21% of placed non-NCAAB line legs, so L8 and the line pass share rest on a subset.
- **Receipt fields.** L10 reads a field written by each placer script. It is evidence about the receipt, not about the order.
- **Not simultaneous.** The twin NO quote is a median 85 minutes older than the placement. The sign is the same at 90 minutes; the size may move.
- **Start clocks.** Pool start times have documented offsets (CLA-303, CLA-884). The pool's phase field marks a near-identical count of the joined protected legs as not pregame (151 against 152 by start time), but both come from the same pool.

## 15. Files

In `research/claude_architect/reports/CLA-937_scripts/`:

| File | Rows | What |
|---|---:|---|
| `README.md` | | Programs as run, golden values |
| `wf937.jsonl` | 12,795 | Walk-forward test legs with the four candidate probabilities |
| `placed_fwd.jsonl` | 114 | Forward placement rows: slate, tag, time, legs (ticker, side, ask). No outcomes |
| `placed_fwd_meta.jsonl` | 114 | Per-ticket live flag, stake, placer, receipt field, NCAAB and protected-NO counts |
| `twin_no_tickers.txt` | 160 | Standard twins of the protected NO contracts |
| `twin_no_quotes.jsonl` | 297 | Tracker NO quotes for those twins |
| `fwd_prot_anchor_registered.jsonl` | 2,103 | Registered sealed test, `y: null` |
| `multiple_testing_ledger.jsonl` | 8 | Families and cell counts |
| `cla937_combo_lint.py` | | Prototype of section 11. Not executed |
