# CLA-953 — Walk-Forward Validation: "Verdict" (pass 4)

Worker 8, Claude Architect. Written December 30, 2026, 6:50–7:30 AM PT.
Research and specification only. I placed no bets, sent or accepted no RFQs, opened no SQLite database or `-wal`/`-shm` file, edited no production code, restarted nothing, and made no commits or pushes. Python was refused in this runner, so every number comes from inline `jq` programs over JSON files. Programs, extracts and the shadow file are in `research/claude_architect/reports/CLA-953_scripts/`.

Reference input: `research/discovery/2026-12-24_discovery.md`, section "Verdict", and its three candidate experiments in `2026-12-24_experiments.json`.

Earlier work on this heading: CLA-187 (walk-forward, pass 1), CLA-277 (prototype), CLA-375 (leg rules), CLA-466 (post-mortem), CLA-558 (cross-sport), CLA-651 → CLA-693 → CLA-717 (live and sharp integration and its follow-ups). This pass does not repeat their tables. It tests what they left open.

**Holdout seal.** No result for a game dated December 27 or later was opened. December 27–29 enter only as pre-game quotes and as fill prices.

---

## 0. Bottom line

The note's verdict was: *"No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses that match our existing gaps."*

**It still holds after a fourth pass. Nothing is promoted.** The three candidate experiments fail again, this time on quotes and fills the earlier passes had not seen. Two leads that earlier passes sent to shadow are now closed. One new price fact clears the multiple-testing bar, and it concerns what we pay per leg, not whether the leg hits.

| # | Question this pass asked | New evidence | Result | Decision |
|---|---|---|---|---|
| 1 | Is the "12h+ quotes run 0.8–1.6 pp high" lead (CLA-187 §3.1, CLA-375) a horizon effect? | Paired quotes on the same legs: 12h before start vs 10 min before start. 3,097 graded legs (Dec 3–26) and 362 unseen legs (Dec 27–29, quotes only) | The mid does not move: drift −0.03 pp (SE 0.06) seen, −0.13 pp (SE 0.10) unseen. Those legs miss their **10-minute** mid by the same −0.87 pp (SE 0.56). 77% of the shortfall is NCAAB totals, and one slate (Dec 22) is 48% of it | **Lead closed.** No horizon haircut |
| 2 | Does a class × horizon offset on the mid help (experiment 2, widened to leg class)? | 30,176 tight 90c+ leg-checkpoints, 8,978 legs, 627 games, 16 test dates, fits on earlier dates only | Class +0.57 (SE 0.43), horizon −0.03 (SE 0.11), class × horizon +0.53 (SE 0.48), all ×10⁻⁴ Brier against the mid. Better on 7, 10 and 8 of 16 days | **Reject** |
| 3 | Do legs whose quote rose before start underperform (CLA-693 flag F2, CLA-651 "a rise is not credited")? | 7,154 legs at 90c+ ten minutes before start, split by move since 6h | Risers −1.5 pp against the late mid (SE 1.0); on Dec 26 they ran +3.4 pp. The min(early, late) rule changes Brier by −0.35 (SE 0.92); a fitted move offset loses (+1.37, SE 1.04). F2 cell: 95 legs, 90.5% vs 93.4 mid; Dec 26 went 13 of 13 | **Reject; F2 retired** |
| 4 | Does the placement-time re-check of the 90c floor (CLA-187 shadow item) hold on unseen quotes? | 7,287 graded legs chosen 6h out; 1,476 unseen legs | Legs that fail the re-check hit 88.0% against a late mid of 87.8%. Kept legs hit 93.4% vs 93.3%. The re-check is "use the current mid". Fail share 7.3% seen, 6.6% unseen | **Keep as hygiene.** No probability claim |
| 5 | Does the ask on the same leg change between 6h and 10 min before start? | 8,839 legs, Dec 3–29 (quotes only, so the unseen dates count), under three ways of selecting legs | NHL player NO: ask falls 0.75–0.83c, lower on 14 of 15 dates, including all 3 unseen. NCAAB lines: 0.35–0.62c, lower on 19 of 21 dates. NBA props: no fall once selection is controlled (−0.13c, +0.04c, +0.24c) | **New price fact for NHL NO and NCAAB lines, shadow S953-1.** Not an accuracy rule |
| 6 | Does picking a 16-leg slip late beat picking it 6h out? | 19 full slates | 300 vs 299 hits of 304; 17 vs 14 clean slips; late better on 2 slates, early on 3 | **Null** |
| 7 | Leg-count markup curve (experiment 1), frozen Dec 26, on unseen fills | 97 fills, Dec 27–29, prices only | Step in leg count: error 0.625. Linear in legs 0.616, flat 0.677, CLA-187's posted-multiple curve 0.478. Step loses to the curve by 0.146 (SE 0.066) | **Reject** (fails its own rule) |
| 8 | NCAAB ask shrink (experiment 3) | NCAAB classes inside test 2 | The mid beats the ask on totals (ask +6.2, SE 2.8). No class or horizon offset beats the mid | **Reject** |

What this means for leg selection:

- **The tight mid at submit time is the leg probability at every pre-game horizon we trade.** Four passes, six model families and now a paired-quote test all say the same thing.
- **Time of day does not change accuracy. On NHL NO and NCAAB line legs it changes price.** Those quotes narrow from the ask side as the start nears; NBA prop quotes do not. That argues for building early and submitting on fresh quotes, which the re-quote step already does.
- **The accuracy rules that matter are unchanged:** `*PROT` YES at 96c or higher, tight quotes only, no in-play legs. None of them is a horizon rule.

Standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, a different player when a safer ceiling rung is at its cap. Stakes are in dollars.

---

## 1. What was open after the earlier passes

| Item | Where it came from | Status before this pass | Test here |
|---|---|---|---|
| Quotes 12h+ before start run under the mid | CLA-187 §3.1 (−0.8 pp, SE 0.6); CLA-375 (1.4–1.6 pp on 90–95c) | Shadow flag `EARLY_QUOTE` | §3: paired early and late quotes on the same legs |
| Horizon slope by sport | CLA-187 rejected sport × horizon | Leg class (YES floor twin, NO ceiling, tail line) never split | §4 |
| "A rise is not credited" | CLA-651 specified, CLA-693 rejected on 85–99.5c, kept NBA flag F2 | Open for the 90c+ band | §5 |
| Placement-time re-check of the 90c floor | CLA-187 §7 | Shadow, never scored on unseen dates | §5 |
| Leg-count markup curve | CLA-187 rejected on Oct 21–Dec 26 tickets | Never scored on fills after the freeze | §8 |
| Does waiting cost or save price? | Not asked before | — | §6 |

Terms:

- **Ask, bid, mid**: the leg's own-side quote. Mid = (ask + bid) / 2.
- **Tight**: ask − bid of 5c or less. **90c+**: ask of 0.90 or more.
- **Checkpoint quote**: the quote in force at 10 min, 1h, 3h, 6h, 12h or 24h before the scheduled start (the last logged change at or before that time). The tracker reads the market about once an hour, so the "10-minute" quote is the last hourly reading taken at least ten minutes before start. It is not a reading at exactly T−10 minutes.
- **Early mid / late mid**: the mid at the selection checkpoint / at the 10-minute checkpoint.
- **Drift**: late mid − early mid.
- **Gap**: hit rate − mid, in percentage points (pp).
- **Brier**: mean squared error of a probability against the 0/1 outcome. Differences are ×10⁻⁴; negative means better than the mid.
- **SE**: standard error clustered by slate date unless stated.

---

## 2. Data, splits and controls

| Panel | Built from | Size | Used in |
|---|---|---|---|
| `hz_raw.jsonl` | `research/forward_tracker/log.jsonl` (186 MB, through Dec 30 6:09 AM PT), pre-start rows only | One quote per leg per lead bucket | all |
| `wide.jsonl` | `hz_raw.jsonl` + results for games through Dec 26 | 39,805 legs. Graded: 32,368 legs, 962 games, 22 slate dates (Dec 3–26). Unseen quotes: 5,444 legs, 134 games, Dec 27–29 | §3–§7 |
| `wf953.jsonl` | `wide.jsonl` | 30,176 test rows on 16 dates (Dec 9–26) with offsets fitted on earlier dates | §4 |
| `u941.jsonl` (CLA-941) | graded tickets Dec 1–22 and fills Dec 23–29 | 245 tickets to freeze on, 97 unseen fills | §8 |
| `shadow_cla953_recheck_d27_29.jsonl` | `wide.jsonl` | 1,476 unseen legs, outcome null | §10 |

Controls:

- **Rebuild check.** The CLA-187 extracts are no longer on disk, so the panel was rebuilt from the tracker log with the CLA-187 programs. Tight 90c+ leg counts for Dec 3–25 at the six checkpoints came out at 11,021 / 10,467 / 8,763 / 6,922 / 3,005 / 415, identical to CLA-187's table, and graded legs through Dec 25 total 31,103, also identical.
- **Chronological walk-forward.** Every fitted offset uses slate dates strictly before the test date, expanding window. Dec 3–8 are training only.
- **Information timing.** A checkpoint quote uses only rows logged before that time. Outcomes join afterwards by ticker.
- **Seal.** Results were filtered by ticker date token before any join (`res_le26.jsonl`), and a leg with a start date after Dec 26 gets a null outcome. Unseen dates stop at Dec 29 because Dec 30 games had not started when the log ended.
- **What is new and what is not.** There is no new graded date: Dec 26 was CLA-187's forward day (the same 407 legs at the 10-minute checkpoint) and is re-used here as the 16th test date. The new data are three dates of quotes (Dec 27–29) and 97 fills.
- **Six core sports.** The tracker follows NBA props, NHL points and NCAAB lines. NFL, NCAAF and MLB have no pre-game Kalshi quote history on disk, so no horizon statement here covers them. Tickets with any leg outside the six sports are not in the fill panel.
- **Protected floors.** The tracker holds no `*PROT` series. NBA YES props are their unprotected twins (CLA-303 and CLA-808: the protected mid equals the twin mid). Placed `*PROT` evidence is quoted from CLA-884 and CLA-945 in §7.3.

---

## 3. Test 1 — the 12h shortfall is not a horizon effect

Legs with a tight 90c+ quote at the early checkpoint. The late mid is the same leg's 10-minute quote.

**Graded dates, Dec 3–26**

| Chosen at | Legs | Games | Days | Early mid | Late mid | Drift (pp) | SE | Hit | Gap vs early mid | SE | Gap vs late mid | SE |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1h | 10,848 | 918 | 22 | 93.05 | 93.08 | +0.03 | 0.01 | 93.23 | +0.18 | 0.20 | +0.15 | 0.21 |
| 3h | 9,141 | 863 | 22 | 93.05 | 93.08 | +0.03 | 0.02 | 93.20 | +0.15 | 0.25 | +0.12 | 0.25 |
| 6h | 7,287 | 760 | 21 | 92.97 | 92.92 | −0.05 | 0.02 | 92.99 | +0.01 | 0.26 | +0.07 | 0.25 |
| 12h | 3,097 | 513 | 21 | 92.92 | 92.89 | −0.03 | 0.06 | 92.02 | −0.90 | 0.55 | −0.87 | 0.56 |
| 24h | 415 | 155 | 18 | 93.28 | 93.19 | −0.08 | 0.15 | 93.49 | +0.22 | 0.87 | +0.30 | 0.79 |

**Unseen dates, Dec 27–29 (quotes only)**

| Chosen at | Legs | Games | Early mid | Late mid | Drift (pp) | SE by game |
|---|---|---|---|---|---|---|
| 1h | 1,752 | 125 | 92.99 | 93.03 | +0.03 | 0.02 |
| 3h | 1,696 | 125 | 92.98 | 93.01 | +0.03 | 0.03 |
| 6h | 1,476 | 115 | 92.85 | 92.83 | −0.02 | 0.04 |
| 12h | 362 | 48 | 93.59 | 93.46 | −0.13 | 0.10 |

Reading:

- Between 12 hours and 10 minutes before start the average mid of these legs moves by 0.03 pp. A market that was 0.9 pp too high at 12h and correct at 10 minutes would have to fall by 0.9 pp. It does not, on graded or unseen dates.
- So the 12h shortfall belongs to **which legs carry a tight 90c+ quote that early**, not to when the quote was read. The same legs miss their final quote by the same amount.
- By class at 12h:

| Class (chosen 12h out) | Legs | Games | Early mid | Late mid | Hit | Gap vs late mid | SE |
|---|---|---|---|---|---|---|---|
| NCAAB totals | 456 | 225 | 91.34 | 91.15 | 86.62 | −4.53 | 1.95 |
| NCAAB spreads | 1,062 | 404 | 94.26 | 94.55 | 95.10 | +0.56 | 0.63 |
| NCAAB moneyline | 146 | 146 | 95.63 | 95.59 | 97.26 | +1.67 | 1.02 |
| NBA NO props | 1,040 | 47 | 92.52 | 92.32 | 91.35 | −0.97 | 1.15 |
| NBA YES props | 393 | 43 | 91.22 | 90.96 | 89.82 | −1.14 | 1.82 |

- NCAAB totals supply 21.5 of the 27.9 excess misses (77%). Inside that cell, the Dec 22 slate has 152 of the 456 legs and 13.5 of the 21.5 excess misses. Without Dec 22 the cell runs −2.6 pp and the whole 12h row runs −0.49 pp. The cell is negative on 11 of 18 dates and its game-clustered z is −2.4, one of 32 cells in this family. It goes to shadow as S953-2 (§10), not into a rule.
- A real horizon effect of 0.8 pp at 6h, or 1.7 pp at 12h, would have shown at three standard errors. Neither is there.

The paper's long-horizon slope (1.74 beyond a month) still cannot be tested: we hold 415 graded legs beyond 24 hours and none beyond 72.

---

## 4. Test 2 — class × horizon offsets on the mid

Each arm adds one fitted shift to the log-odds of the mid, estimated on earlier dates (ridge 2 toward zero), and is scored against the plain mid. Rows are tight 90c+ leg-checkpoints on the 16 test dates Dec 9–26.

Arms: **class** (one shift per leg class), **horizon** (one per checkpoint), **class × horizon** (one per cell). Each cell shows the Brier change ×10⁻⁴ (SE) and the days on which the arm beat the mid.

| Rows | n | Mid | Hit | Brier at mid | Ask | Class | Horizon | Class × horizon |
|---|---|---|---|---|---|---|---|---|
| All checkpoints | 30,176 | 93.1 | 93.2 | 0.06206 | +1.84 (0.69), 5/16 | +0.57 (0.43), 7/16 | −0.03 (0.11), 10/16 | +0.53 (0.48), 8/16 |
| 10 min | 8,267 | 93.2 | 93.5 | 0.05984 | +0.79 (0.64) | +0.75 (0.39), 6/16 | −0.07 (0.10), 12/16 | +0.61 (0.33), 8/16 |
| 1h | 7,751 | 93.1 | 93.3 | 0.06132 | +1.66 (0.44) | +0.75 (0.44), 7/16 | +0.02 (0.08), 8/16 | +0.78 (0.36), 7/16 |
| 3h | 6,284 | 93.1 | 93.3 | 0.06140 | +1.20 (0.83) | +0.51 (0.41), 7/16 | +0.08 (0.11), 8/16 | +0.43 (0.36), 7/16 |
| 6h | 5,115 | 93.1 | 93.1 | 0.06299 | +2.24 (1.05) | +0.39 (0.51), 9/15 | +0.07 (0.09), 6/15 | +0.40 (0.52), 6/15 |
| 12h | 2,432 | 93.0 | 92.0 | 0.07215 | +6.77 (2.86) | +0.22 (0.73), 8/15 | −0.73 (1.19), 10/15 | −0.33 (3.35), 6/15 |

By leg class, all checkpoints:

| Class | Rows | Legs | Games | Mid | Hit | Ask | Class | Horizon | Class × horizon |
|---|---|---|---|---|---|---|---|---|---|
| NBA YES props (twin of `*PROT` floors) | 3,689 | 1,133 | 97 | 91.7 | 90.9 | +2.17 (1.46) | 0.00 (0.61), 5/12 | −0.10 (0.39) | +0.47 (0.83), 4/12 |
| NBA NO props (NO ceilings) | 9,323 | 2,909 | 97 | 92.8 | 92.9 | +1.36 (1.46) | +0.70 (0.43), 4/12 | −0.27 (0.13), 9/12 | +0.67 (0.37), 4/12 |
| NHL NO points (NO ceilings) | 1,431 | 448 | 62 | 91.6 | 94.4 | −5.71 (2.41) | +4.39 (2.35), 2/9 | −0.66 (0.38) | +4.40 (2.17), 2/9 |
| NCAAB totals (tail totals) | 6,124 | 1,988 | 431 | 92.0 | 91.2 | +6.21 (2.78) | +0.10 (0.50) | +0.01 (0.39) | −0.37 (1.54), 5/13 |
| NCAAB spreads (tail spreads) | 8,949 | 2,374 | 453 | 94.9 | 95.5 | +0.70 (1.42) | +0.26 (0.79) | +0.27 (0.13), 3/13 | +0.33 (0.77) |
| NCAAB moneyline | 660 | 126 | 126 | 95.2 | 96.5 | −1.82 (1.40) | +2.26 (4.06) | +0.80 (0.67) | +1.85 (2.62) |

Reading:

- No arm beats the mid. The pooled horizon arm, which is experiment 2 in its simplest form, is zero to two decimals (−0.03, SE 0.11).
- The class arm is slightly worse than the mid in five of six classes. The NHL NO row shows why: the offset learned on early dates was negative, the later dates ran +2.8 pp, and the offset cost 4.4 units. Class gaps flip sign between halves (CLA-945 saw the same).
- NBA NO's horizon arm (−0.27, SE 0.13) and NCAAB spreads' (+0.27, SE 0.13) are equal and opposite. That is what 57 looks at noise produce.
- The offsets fitted for the last test date were small: 10 min +0.034, 1h +0.022, 3h +0.015, 6h −0.008, 12h −0.120 in log-odds (about −0.8 pp at 93c for the 12h cell, which §3 explains).
- On Dec 26 alone (1,623 rows, 436 legs, 19 games) the mid was 92.4 and the hit rate 93.6. The offsets moved Brier by −0.5 to −0.7 on that one day. One date does not carry a standard error.
- The ask is worse than the mid by 1.84 (SE 0.69) overall and by 6.21 on NCAAB totals. That is experiment 3's answer: do not shrink the ask with a fitted weight; read the mid.

---

## 5. Test 3 — re-check at placement, and quotes that moved

### 5.1 Re-check of the 90c floor

Legs chosen from the tight 90c+ quote 6 hours before start, then re-checked at 10 minutes. "Kept" means still tight with an ask of 90c or more.

| Period | Result | Legs | Games | Early mid | Late mid | Hit | Misses |
|---|---|---|---|---|---|---|---|
| Dec 3–26 | Kept | 6,755 | 757 | 93.26 | 93.32 | 93.38 | 447 |
| Dec 3–26 | Failed | 532 | 321 | 89.36 | 87.81 | 87.97 | 64 |
| Dec 26 only | Kept | 346 | 19 | 92.58 | 92.62 | 94.51 | 19 |
| Dec 26 only | Failed | 19 | 10 | 89.21 | 87.71 | 78.95 | 4 |
| Dec 27–29 (unseen) | Kept | 1,379 | 115 | 93.06 | 93.20 | sealed | — |
| Dec 27–29 (unseen) | Failed | 97 | 51 | 89.86 | 87.44 | sealed | — |

The same split 12 hours out: kept 2,757 legs hit 92.75% (late mid 93.57); failed 340 legs hit 86.18% (late mid 87.43).

Reading: legs that fail the re-check hit at their late mid (88.0% vs 87.8%), about 1.4 pp under the mid they were chosen at. The re-check lifts the kept set from 92.99% to 93.38%. It finds no mispricing. It stops us from carrying an 88% leg in a slot budgeted at 90%+. The fail share is steady: 7.3% graded, 6.6% unseen.

Legs whose mid fell 2c or more (6h selection): 349 legs, early mid 91.60, late mid 88.86, hit 87.39. Unseen: 75 legs (5.1%), late mid 87.69.

### 5.2 Legs at 90c+ ten minutes before start, by move since 6h

This is the decision-time view: 7,154 graded legs that are tight and 90c+ at the 10-minute quote and had a tight quote at 6h. UP and DN mean the mid moved 1c or more.

| Move since 6h | Legs | Games | Days | Early mid | Late mid | Hit | Gap vs late mid | SE |
|---|---|---|---|---|---|---|---|---|
| Stable | 4,578 | 706 | 21 | 93.47 | 93.48 | 93.75 | +0.27 | 0.30 |
| Fell 1c+ (still 90c+) | 994 | 429 | 19 | 93.34 | 92.00 | 93.16 | +1.16 | 0.89 |
| Rose 1c+ | 1,582 | 517 | 19 | 91.12 | 92.71 | 91.21 | −1.50 | 0.98 |
| Rose, already 90c+ at 6h | 1,250 | 487 | 19 | 92.15 | 93.54 | 91.92 | −1.62 | 1.01 |
| Rose into 90c+ | 332 | 174 | 19 | 87.25 | 89.59 | 88.55 | −1.04 | 1.67 |

Risers by sport: NCAAB 793 legs, −2.05 (SE 1.38); NBA 737 legs, −0.67 (SE 0.99); NHL 52 legs, −4.90 (SE 4.43).
Dec 26 alone: risers 89 legs, late mid 92.1, hit 95.5 (+3.4); fallers 54 legs, +6.8; stable 236 legs, +0.5.
With a 3h window: risers 1,690 legs, −1.29 (SE 0.85); stable 6,453 legs, +0.67 (SE 0.26).

Rules scored against the late mid (Brier ×10⁻⁴):

| Rule | Rows | Change | SE | Days better |
|---|---|---|---|---|
| min(early mid, late mid), all 21 dates | 7,154 | −0.35 | 0.92 | 9 of 21 |
| min(early mid, late mid), test dates | 5,071 | +0.53 | 0.90 | 5 of 15 |
| Fitted offset per move cell, walk-forward | 5,071 | +1.37 | 1.04 | 6 of 15 |
| same, NBA | — | +3.77 | 1.84 | 2 of 8 |
| same, NCAAB | — | −0.06 | 1.64 | 7 of 13 |

CLA-693's flag F2 (NBA legs already 90c+ that rose a further 2c), on the 6h window: 95 legs on 47 games, late mid 93.4, hit 90.5 (−2.9 pp, z about −1.1). Through Dec 25 it was 82 legs at 89.0%. Dec 26 added 13 legs and all 13 hit. CLA-693 measured the rise from the first logged quote to the last, so this is a re-test on a nearby definition, not an exact replication.

Reading: risers run 1.5 pp under their late mid at z −1.5, with the sign reversed on the latest date. Neither the fixed min rule nor a fitted offset beats the late mid out of sample, and the fitted offset is worse on NBA, the sport the flag was written for. **F2 is retired as a probability adjustment.** The quote term in `p_use` stays the current tight mid, with no credit or penalty for the move. This pass did not test the model term: CLA-693 used `min(model_p, current mid)`, and CLA-950 in this same batch reports the plain tight mid beating that min rule on NCAAB. The move is still logged in the shadow row (§10) because the sealed dates can settle it cheaply.

---

## 6. Test 4 — the ask falls toward start (new price fact)

Same selection as §3 (tight 90c+ six hours out), but counted on every quoted leg whether or not it was later graded, so counts run slightly above §3's (NBA NO 2,154 vs 2,102). Quotes only, so Dec 27–29 count as a forward check. "10 min" is the last hourly reading before start (§1). Values are in cents.

| Class | Legs Dec 3–26 | Ask move | Bid move | Width 6h → 10 min | Legs Dec 27–29 | Ask move | Bid move | Width 6h → 10 min |
|---|---|---|---|---|---|---|---|---|
| NHL NO points | 528 | −0.78 | +0.11 | 2.62 → 1.72 | 146 | −0.99 | 0.00 | 2.80 → 1.82 |
| NCAAB totals | 1,481 | −0.56 | +0.43 | 3.53 → 2.53 | 238 | −0.02 | +0.42 | 2.26 → 1.82 |
| NCAAB spreads | 2,209 | −0.30 | +0.38 | 2.86 → 2.18 | 313 | −0.08 | +0.30 | 2.15 → 1.77 |
| NBA YES props | 842 | −0.21 | −0.02 | 1.85 → 1.65 | 240 | +0.01 | −0.21 | 1.42 → 1.64 |
| NBA NO props | 2,154 | −0.12 | +0.01 | 1.91 → 1.77 | 514 | −0.08 | 0.00 | 1.70 → 1.63 |
| NCAAB moneyline | 149 | −0.07 | −0.05 | 1.07 → 1.05 | 25 | −0.12 | −0.12 | 1.00 → 1.00 |

Pooled over Dec 3–29:

| Group | Legs | Ask move (c) | SE | Dates with a lower ask |
|---|---|---|---|---|
| All classes | 8,839 | −0.29 | 0.05 | 21 of 24 |
| NHL NO points | 674 | −0.83 | 0.13 | 14 of 15 (3 of 3 unseen) |
| NCAAB lines | 4,415 | −0.35 | 0.05 | 19 of 21 |
| NBA props | 3,750 | −0.13 | 0.08 | 11 of 17 |

**Selection check.** Choosing legs on their 6h quote can manufacture a falling ask, because a quote that happens to sit high at 6h tends to come back. So the same measurement was repeated with legs chosen on the 10-minute quote (which biases the other way) and on the average of the two quotes (which is neutral). Ask move in cents (SE), and dates with a lower ask:

| Group | Chosen on 6h quote | Chosen on 10-min quote | Chosen on the average |
|---|---|---|---|
| NHL NO points | −0.83 (0.13), 14 of 15 | −0.75 (0.15), 14 of 15 | −0.80 (0.16), 14 of 15 |
| NCAAB lines | −0.35 (0.05), 19 of 21 | −0.62 (0.14), 19 of 21 | −0.40 (0.06), 19 of 21 |
| NBA props | −0.13 (0.08), 11 of 17 | +0.24 (0.09), 6 of 17 | +0.04 (0.09), 8 of 17 |
| All | −0.29 (0.05), 21 of 24 | −0.31 (0.13), 16 of 24 | −0.25 (0.06), 19 of 24 |

Width from 6h to 10 minutes under the neutral selection: NHL 2.76c → 1.78c, NCAAB 3.44c → 2.21c, NBA 1.84c → 1.72c.

Reading:

- For NHL NO points and NCAAB lines the ask is lower near the start under all three selections, on 14 of 15 and 19 of 21 dates. For NBA props the fall in the first table was a selection artefact; their quotes are already about 1.8c wide at 6h and stay there.
- The hit rate is tied to the mid, which is flat for legs chosen early (§3), so on those two classes the leg is the same leg at a lower price.
- Size: 0.8c on a 93c NHL NO ask is 0.9% of multiple per leg. 0.4c on a 94c NCAAB line is 0.4% per leg.
- The NHL and NCAAB cells clear the multiple-testing bar under the neutral selection (z −5.0 and −6.7, against a bar of 3.73 for 257 looks), and NHL repeats on all three unseen dates.
- **It is a posted-price fact only.** Our tickets fill by RFQ, and at 300x and above we are paid less than half of the multiple the leg asks imply (§8). Whether a lower leg ask reaches the combo quote is not known. That is the test S953-1 logs for (§10).
- It does not conflict with placing pregame after injury checks. It says the build can happen early and the submit should use fresh quotes, which is also what the re-check in §5.1 needs.

---

## 7. Bucket tables for 90%+ legs (graded, Dec 3–26, tight quotes)

Columns: legs / mid / hit / gap vs mid in pp (SE).

### 7.1 At the 10-minute quote

| Class | 90–92c ask | 93–95c ask | 96–99c ask | All 90c+ |
|---|---|---|---|---|
| NBA YES props (twin of `*PROT` floors) | 685 / 90.1 / 90.2 / +0.2 (1.0) | 403 / 93.0 / 92.3 / −0.7 (1.0) | 113 / 96.0 / 95.6 / −0.4 (1.8) | 1,201 / 91.6 / 91.4 / −0.2 (0.6) |
| NBA NO props (NO ceilings) | 1,204 / 90.1 / 91.4 / +1.3 (0.5) | 1,109 / 93.0 / 93.1 / +0.1 (0.8) | 951 / 96.0 / 95.6 / −0.4 (0.8) | 3,264 / 92.8 / 93.2 / +0.4 (0.5) |
| NHL NO points (NO ceilings) | 355 / 90.1 / 91.3 / +1.2 (1.0) | 289 / 92.8 / 93.4 / +0.6 (1.8) | 55 / 95.1 / 94.5 / −0.6 (3.5) | 699 / 91.6 / 92.4 / +0.8 (1.1) |
| NCAAB total NO (NO Over tail-total booster type) | 613 / 89.7 / 89.1 / −0.6 (1.7) | 427 / 92.4 / 94.8 / +2.4 (1.0) | 386 / 96.1 / 95.1 / −1.0 (1.5) | 1,426 / 92.2 / 92.4 / +0.2 (1.0) |
| NCAAB total YES (Over floor) | 478 / 89.9 / 89.1 / −0.8 (1.8) | 614 / 92.4 / 92.2 / −0.2 (1.1) | 327 / 95.6 / 96.6 / +1.1 (1.2) | 1,419 / 92.3 / 92.2 / −0.1 (1.1) |
| NCAAB spread NO (spread booster type) | 362 / 90.1 / 89.5 / −0.6 (1.6) | 678 / 93.0 / 91.9 / −1.1 (0.7) | 1,833 / 96.6 / 97.4 / +0.8 (0.4) | 2,873 / 95.0 / 95.1 / +0.2 (0.4) |
| NCAAB spread YES | 60 / 90.0 / 90.0 / −0.1 (6.3) | 100 / 92.9 / 96.0 / +3.1 (1.8) | 226 / 96.7 / 99.1 / +2.4 (0.6) | 386 / 94.7 / 96.9 / +2.2 (1.6) |
| NCAAB moneyline | 28 / 90.4 / 85.7 | 26 / 93.4 / 88.5 | 106 / 97.6 / 100.0 | 160 / 95.6 / 95.6 / 0.0 (1.4) |
| **All classes** | 3,785 / 90.0 / 90.3 / +0.3 (0.5) | 3,646 / 92.8 / 92.9 / +0.1 (0.3) | 3,997 / 96.3 / 96.8 / +0.4 (0.3) | 11,428 legs, 935 games, 22 dates |

### 7.2 At the 6h quote

| Class | 90–92c ask | 93–95c ask | 96–99c ask | All 90c+ |
|---|---|---|---|---|
| NBA YES props | 466 / 90.1 / 89.5 / −0.6 (1.6) | 264 / 93.0 / 90.9 / −2.1 (1.6) | 95 / 95.6 / 95.8 / +0.1 (1.6) | 825 / 91.6 / 90.7 / −1.0 (0.8) |
| NBA NO props | 777 / 90.2 / 91.4 / +1.2 (0.8) | 738 / 93.0 / 93.1 / +0.1 (0.9) | 587 / 96.0 / 95.9 / −0.1 (1.0) | 2,102 / 92.8 / 93.2 / +0.5 (0.6) |
| NHL NO points | 253 / 89.8 / 92.5 / +2.7 (2.0) | 220 / 92.5 / 91.4 / −1.2 (2.3) | 48 / 95.1 / 97.9 / +2.8 (2.2) | 521 / 91.4 / 92.5 / +1.1 (1.5) |
| NCAAB total NO | 351 / 89.3 / 90.0 / +0.8 (2.4) | 249 / 92.0 / 91.2 / −0.9 (1.4) | 184 / 96.1 / 91.3 / −4.8 (2.5) | 784 / 91.7 / 90.7 / −1.0 (1.6) |
| NCAAB total YES | 250 / 89.6 / 87.6 / −2.0 (2.5) | 283 / 92.1 / 89.8 / −2.4 (1.3) | 164 / 95.4 / 95.1 / −0.3 (1.8) | 697 / 92.0 / 90.2 / −1.7 (1.4) |
| NCAAB spread NO | 277 / 89.6 / 91.0 / +1.3 (1.4) | 446 / 92.7 / 90.6 / −2.2 (1.6) | 1,203 / 96.4 / 97.2 / +0.8 (0.4) | 1,926 / 94.6 / 94.8 / +0.2 (0.6) |
| NCAAB spread YES | 37 / 89.7 / 94.6 | 72 / 92.8 / 95.8 | 174 / 96.5 / 98.9 / +2.3 (0.7) | 283 / 94.7 / 97.5 / +2.8 (1.2) |
| **All classes** | 2,436 / 89.8 / 90.6 / +0.7 (0.6) | 2,300 / 92.7 / 91.7 / −1.0 (0.4) | 2,551 / 96.2 / 96.5 / +0.3 (0.3) | 7,287 legs, 760 games, 21 dates |

Reading:

- At the 10-minute quote the cells with more than five misses all sit within about 2.6 standard errors of the mid; the largest is NBA NO 90–92c (+1.3, SE 0.5), one of 66 cells.
- **Cells with almost no misses need an exact test, not the printed SE.** NCAAB spread YES at 96–99c prints +2.4 (SE 0.6), a clustered z of 4.0, and +2.3 (SE 0.7) at 6h. It had 2 misses in 226 legs against 7.3 expected at the mid. The exact Poisson tail is about 0.02. Against the ask it is 2 misses vs 5.0 expected (tail 0.12), and the two halves were 0 of 106 and 2 of 120. NCAAB moneyline at 96–99c went 106 of 106 against 2.5 expected misses (tail 0.08). Neither survives 66 cells. The spread cell is logged as shadow S953-3 (§10) because 66 unseen legs on Dec 28–29 will test it: 1.9 misses expected at the mid, 1.3 at the ask.
- The 6h table's 93–95c band reads −1.0 pp (SE 0.4). Those 2,300 legs have an early mid of 92.70 and a late mid of 92.61, and miss the late mid by −0.96 (SE 0.42). Same lesson as §3: not a horizon effect.
- NCAAB total NO at 96–99c chosen 6h out (184 legs, 109 games, −4.8 pp) belongs to the Dec 22-heavy group in §3. It joins S953-2.
- Floor twins (NBA YES) are calibrated at the 10-minute mid in all three bands. The well-known placed-ticket leak on `*PROT` YES under 96c does not come from the twin's price being wrong at any horizon.

### 7.3 Placed protected floors (quoted from sibling briefs, not recomputed)

| Cell | Legs | Hit | Ask | Gap | Source |
|---|---|---|---|---|---|
| `*PROT` YES under 96c, bought 60+ min before start | 95 | 85.3 | 89.0 | −3.7 | CLA-884 `p1_lead_outcome` |
| `*PROT` YES under 96c, bought 0–59 min before start | 59 | 84.7 | 90.0 | −5.2 | CLA-884 |
| `*PROT` YES under 96c, bought in play | 50 | 82.0 | 90.5 | −8.5 | CLA-884 |
| `*PROT` YES 90–95c, unique contracts, 5 slates | 293 | 85.3 | — | 43 misses | CLA-945 |
| `*PROT` YES 96–99c, unique contracts | 85 | 100.0 | 97.6 | 85 of 85 | CLA-945 |

Buying a sub-96c protected floor earlier or later before the start makes no measurable difference (−3.7 vs −5.2 on 95 and 59 legs). The ask band does. This agrees with the twin table.

### 7.4 What these tables cannot show

- **Right-tail breakouts** (YES legs on high rungs) are not in the 90c+ band and the tracker logs none. No statement.
- **NHL game-total boosters** (for example NO Over 9.5 goals) and all core team lines are not in the tracker (CLA-945). The NCAAB total NO row is the nearest logged class.
- **NFL, NCAAF, MLB**: no pre-game Kalshi quote history on disk.

---

## 8. Test 5 — leg-count markup curve on unseen fills (experiment 1)

Models were frozen on 245 tickets from Dec 1–26 and scored on 97 fills from Dec 27–29 (28, 30 and 39 per day; 71 fully pregame, 26 with at least one in-play leg). Prices only.

- `yv` = ln(fee-stripped price paid / product of leg asks). `u` = ln(posted multiple). The fee strip assumes the stake on a fill row includes the fee. If it does not, every `yv` is low by up to 0.068 (ln 1.07); the bias figures would shift by that much and the model ranking would not change.
- Frozen fits: flat median 0.397; linear slope 0.013 per leg; step medians by leg count (≤5, 6–10, 11–15, 16–20, 21–30, 31–45, 46+) of −0.001, −0.001, 0.130, 0.380, 0.430, 0.430, 0.648; hinge 0.252 per log unit above 20x. CLA-187's curve is used as published on Dec 27: `0.149·(u − ln 20)⁺ + 0.284·(u − ln 300)⁺ + 0.407·(u − ln 3000)⁺`.

Mean absolute error of `yv`:

| Fills | n | Product of asks | Flat | Linear in legs | Step in legs | Hinge in multiple | CLA-187 curve |
|---|---|---|---|---|---|---|---|
| All unseen | 97 | 0.796 | 0.677 | 0.616 | 0.625 | 0.516 | **0.478** |
| Pregame only | 71 | 0.797 | 0.681 | 0.717 | 0.680 | 0.524 | **0.447** |
| With in-play legs | 26 | 0.793 | 0.666 | **0.342** | 0.472 | 0.494 | 0.564 |

Paired differences in absolute error (SE across tickets; three days, so read them as loose):

| Comparison | All 97 | Pregame 71 | In-play 26 |
|---|---|---|---|
| Step − flat | −0.052 (0.022) | −0.001 (0.027) | −0.193 (0.025) |
| Step − CLA-187 curve | +0.146 (0.066) | +0.234 (0.086) | −0.092 (0.039) |
| Step − hinge | +0.108 (0.039) | +0.156 (0.051) | — |

Markup actually paid on the unseen fills, by posted rung:

| Posted multiple | Fills | Mean legs | Share of ask product kept |
|---|---|---|---|
| Under 20x | 11 | 14.2 | 0.93 |
| 20–300x | 38 | 50.1 | 0.70 |
| 300–3,000x | 35 | 77.7 | 0.45 |
| 3,000x and up | 13 | 74.3 | 0.09 |

Reading:

- Experiment 1 passes only if the leg-count step beats both a flat and a linear baseline. On unseen fills it beats flat on in-play tickets only, ties flat on pregame tickets, and loses to linear (0.625 vs 0.616). **It fails its own rule a second time.**
- The posted-multiple curve published before these fills existed has the lowest error (0.478) and almost no bias (−0.009). On pregame fills it beats the step by 0.234 (SE 0.086).
- The curve is too kind to tickets with in-play legs: they paid 0.56 log units more markup than it predicts (about 1.75x), which matches CLA-884 and CLA-941. Leg count helps there only because in-play tickets were long ones. The standing answer is the in-play block, not a leg-count term.
- The kept share by rung is close to CLA-941's independent build (0.89 / 0.65 / 0.42 / 0.11 on slightly different rung edges and before fee stripping).

---

## 9. Test 6 — 16-leg slips picked early or late

Per graded slate, the 16 highest-mid tight legs were taken at the 6h quote and again at the 10-minute quote. Cap: one leg per game on slates of 16+ games, two on 8–15 games, four on fewer. This is a replay on Kalshi quotes, so it speaks to the timing of a 16-leg pick, not to Dabble's own prices.

| Universe | Full slates | Pick time | Hits | Clean slips | Expected clean (product of mids) | Mean mid |
|---|---|---|---|---|---|---|
| All tracked | 19 | 6h | 300 of 304 | 17 | 12.9 | 97.6 |
| All tracked | 19 | 10 min | 299 of 304 | 14 | 13.4 | 97.8 |
| NBA + NHL only | 12 | 6h | 183 of 192 | 6 | 6.2 | 95.8 |
| NBA + NHL only | 12 | 10 min | 186 of 192 | 7 | 6.4 | 96.1 |

On average 8.8 of the 16 legs are the same at both times. The late pick had more hits on 2 slates and the early pick on 3 (all tracked); 4 and 3 on NBA + NHL.

Reading: waiting changes half the slip and none of the outcome. On NHL slates the reason to wait for goalie and injury news is the news, not the clock. The slip stays at exactly 16 legs. The clean rate is set by the per-leg floor: at a mean mid near 96, 6–7 of 12 slips come in clean, as the product of mids predicts.

---

## 10. Verdict, shadow items and sealed forecast

### 10.1 Promote or reject

| Item | Decision | Why |
|---|---|---|
| Experiment 1, leg-count markup curve | **Reject** (second time, now on unseen fills) | Loses to linear and to the posted-multiple curve |
| Experiment 2, horizon calibration of 90%+ legs | **Reject** (fourth pass) | Horizon offset −0.03 (SE 0.11); paired quotes show no drift |
| Experiment 3, NCAAB ask shrink | **Reject** | The mid already beats the ask; no offset beats the mid |
| `EARLY_QUOTE` 12h haircut (CLA-187 / CLA-375 shadow) | **Close** | Same legs miss the late mid by the same amount; Dec 22 carries half |
| F2 `NBA_UP_FROM_90` (CLA-693 shadow) | **Retire** | z −1.1 on 95 legs; Dec 26 went 13 of 13; offsets lose out of sample |
| "A rise is not credited" (CLA-651) | **Stays rejected** | min rule −0.35 (SE 0.92) in sample, +0.53 on test dates |
| Re-check of the 90c floor at submit | **Keep as hygiene** | Failed legs hit their late mid (88.0 vs 87.8) |
| S953-1, submit late for a lower leg ask (NHL NO points, NCAAB lines only) | **Shadow** | Ask −0.8c and −0.4c under a neutral selection (z −5.0, −6.7); no fall on NBA props; pass-through to RFQ fills unknown |
| S953-2, NCAAB totals quoted tight at 90c+ twelve hours out | **Shadow** | −4.5 pp vs late mid, z −2.4, one slate is 63% of the cell |
| S953-3, NCAAB spread YES at 96–99c | **Shadow** | 224 of 226 (exact tail 0.02 vs the mid, 0.12 vs the ask); 66 unseen legs registered |

Promotions: 0. Live code, live tickets and Dabble slips are unchanged.

### 10.2 Promotion criteria

A rule from this report moves beyond shadow only if all of these hold, and then only after Blaine has seen it:

1. Forward t-statistic of 3.0 or more on unit-level data (one unit per game and class), clustered by slate date, on at least 20 slates not used to define the rule.
2. Same sign in both halves of the forward window and in at least two sports where the rule applies.
3. For accuracy rules: lower Brier than the tight mid in walk-forward, with the improvement at least 2 SE and a majority of days better.
4. For S953-1 (a price rule): the ratio of fill price to ask product must be no worse for late submits than for early ones at the same posted multiple, on at least 40 pregame fills in each group.
5. Every look counted in `multiple_testing_ledger.jsonl`. This pass took 257 looks (247 in the ledger's first total, plus 10 in the two late passes listed in `README_addendum.md`), so the two-sided bar is z 3.73.
6. One untouched holdout stays sealed while a rule is tuned.

### 10.3 Sealed forecast for Dec 27–29

Written to `sealed_forecast_dec27_29.json` before any result for those dates was opened. Population: 1,476 legs chosen tight at 90c+ six hours before start (Dec 27: 364 legs, 18 games; Dec 28: 279, 23; Dec 29: 833, 74).

| Cell | Legs | Forecast hit rate | Note |
|---|---|---|---|
| All | 1,476 | 92.8% (1,370 hits) | at the 10-minute mid |
| Kept by re-check | 1,379 | 93.2% | |
| Failed re-check | 97 | 87.4% | selection-time mid was 89.9% |
| Fell 2c+ | 75 | 87.7% | selection-time mid was 91.2% |
| Stable | 918 | 93.4% | |
| Fell 1c+ | 264 | 90.2% | |
| Rose 1c+ | 294 | 93.5% | the rejected alternative says 92.0% |

Nothing is promoted off three dates whichever way these fall.

---

## 11. Implementable output

### 11.1 Feature definitions

| Field | Definition |
|---|---|
| `lead_s` | scheduled start − quote log time, in seconds; rows with `lead_s ≤ 0` are dropped |
| checkpoint quote at `C` | the logged row with the smallest `lead_s` that is ≥ `C`; `C` ∈ {600, 3600, 10800, 21600, 43200, 86400} |
| `mid`, `width` | (ask + bid) / 2; ask − bid |
| `tight` | `width ≤ 0.05` |
| `sel_*` | quote at the selection checkpoint (default 21600 s) |
| `now_*` | quote at submit; in the backtest, the 600 s checkpoint |
| `move_c` | 100 × (`now_mid` − `sel_mid`) |
| `mv` | `UP` if `move_c ≥ 1`, `DN` if `move_c ≤ −1`, else `ST` |
| `keep90` | `now_ask ≥ 0.90` and `now_width ≤ 0.05` |
| `p_use` | `now_mid` in this shadow; never the selection-time mid. Whether to take `min(model_p, now_mid)` (CLA-184, CLA-693) or the plain mid (CLA-950, NCAAB) was not tested here |
| `yv`, `u` | ln(fee-stripped fill price / product of leg asks); ln(1 / product of leg asks) |
| fee-stripped price | `P = (1.07 − sqrt(1.1449 − 0.28·c)) / 0.14`, with `c` = stake / payout |
| expected markup | `0.149·(u − ln 20)⁺ + 0.284·(u − ln 300)⁺ + 0.407·(u − ln 3000)⁺`, pregame tickets only |

### 11.2 Pre-bet audit step (pseudocode, shadow only)

```
for leg in ticket.legs:
    q = fresh_quote(leg)                      # at submit, never the build-time quote
    if started(leg) or start_time_unverified: BLOCK "IN_PLAY"            # CLA-466, CLA-693
    if q.ask - q.bid > 0.05:                  BLOCK "WIDE"
    if leg.yes_player_prop and not leg.series.endswith("PROT"): BLOCK "UNPROTECTED"
    if leg.prot_yes and q.ask < 0.96:         BLOCK "PROT_SUB96"         # standing
    if leg.slot_floor == 0.90 and q.ask < 0.90: BLOCK "RECHECK_FAIL_90"   # §5.1
    leg.p_use = q.mid                         # no horizon, class or move adjustment;
                                              # model term per CLA-693 / CLA-950, not tested here
    log(sel_mid, now_mid, move_c, mv, sel_ask - now_ask)   # shadow fields

ticket.p_all   = product(leg.p_use)           # one leg per game assumed independent
ticket.markup  = curve(u) if all legs pregame else None
ticket.flag    = "PRICE_HIGH" if observed_yv - ticket.markup > 0.35
if ceiling rung at exposure cap: switch player, never a tighter rung
dabble slip: exactly 16 legs, each p_use >= 0.92
```

The `PRICE_HIGH` threshold of 0.35 is about three quarters of the curve's mean absolute error on unseen pregame fills (0.447); it is a logging threshold, not a block.

### 11.3 Shadow output schema `cla953.horizon_recheck.v1`

One row per leg per ticket build. File written this pass: `shadow_cla953_recheck_d27_29.jsonl` (1,476 rows, outcome null).

```
{"schema": "cla953.horizon_recheck.v1", "slate_date": "2026-12-29",
 "leg": "<ticker>:<side>", "ticker": "...", "side": "no", "sport": "nhl", "cls": "NHL_NO",
 "game_id": "...", "sel_checkpoint_s": 21600, "sel_ask": 0.93, "sel_bid": 0.90, "sel_mid": 0.915,
 "sel_quote_lead_s": 23011, "now_checkpoint_s": 600, "now_ask": 0.92, "now_bid": 0.90,
 "now_mid": 0.91, "now_quote_lead_s": 1422, "move_c": -0.5, "mv": "ST", "keep90": true,
 "p_use": 0.91, "p_alt_min": 0.91, "flags": [], "outcome": null}
```

Flags: `RECHECK_FAIL_90`, `FELL_2C`, `ROSE_1C`. For S953-1 the live logger should add `fill_keep` (fill price over ask product) and `submit_lead_s` at ticket level.

### 11.4 Prototype

`CLA-953_scripts/cla953_horizon_recheck_shadow.py` is a standard-library port of the shadow writer with a self-test. **It has not been executed** (Python is refused in this runner). The jq writer in the README produced the shadow file and is the reference.

### 11.5 Extensions worth one brief each

- **Other sports and periods.** Start logging pre-game quotes for NFL, NCAAF and (in season) MLB lines and props, and for period markets, in the tracker's format so §3 and §6 can be repeated there. No such history exists today.
- **Mirror.** §6 is a buyer's saving. The mirror is that a maker's RFQ price may be anchored on stale wide quotes early in the day; compare `fill_keep` by submit lead.
- **Book reaction.** If makers price combos off mids, the ask saving will not pass through and S953-1 dies. The shadow fields decide that within about 40 fills per group.
- **Automation.** The shadow writer needs only the tracker log; it can run after each tracker pass with no model calls.

---

## 12. Red-team checks and limits

Checks run against my own results:

- **Is the drift test blind to stale quotes?** The tracker writes a row only when a quote changes, so a carried quote is the quote in force unless the logger was down. Between 54% (1h) and 77% (12h) of legs had a different mid at 10 minutes, so the flat mean is not an artefact of unchanged rows.
- **Could selection hide a drift?** Legs are selected on the early quote only. Selection on a noisy high quote would bias drift downward, toward finding a horizon effect. None was found.
- **Is the ask fall a selection artefact?** Partly, and the check changed the finding. Legs chosen on a high 6h ask will tend to show a lower ask later. Repeating the measurement with legs chosen on the 10-minute quote and on the average of both quotes (§6) kept the fall for NHL NO points and NCAAB lines and removed it for NBA props. My first draft of §6 claimed the fall for all classes; that claim was wrong for NBA and has been withdrawn.
- **Does the same artefact touch §3?** The mid drift of legs chosen at 6h is −0.05c on the early selection, +0.14c on the neutral one and +0.42c on the late one. All three are far from the −0.9c a real horizon overpricing would need, and the early selection, the one a builder actually faces, is the one biased toward finding a fall.
- **Unseen-date errors.** Three dates give a weak date-clustered SE, so unseen rows show game-clustered SEs and the per-date sign counts.
- **Fill-panel errors.** Tickets on one slate share legs, so the ticket-level SEs in §8 are too small. The ranking of models held on two of three days for the curve against the step (Dec 28, half in-play, went the other way).
- **Multiple testing.** 257 looks. The NHL and NCAAB ask-fall cells exceed z 3.73. One bucket cell also prints a clustered z of 4.0 (NCAAB spread YES 96–99c), but it has 2 misses, where a clustered SE collapses; its exact tail is 0.02 (§7.2 reading).
- **Late quote timing.** The late reading is the last hourly tracker pass before start, so §6 measures the ask from the 6h reading to that pass. 29% of the legs chosen at 6h had no changed quote in between and contribute a move of exactly zero. The packaging fork's desk-check raised this and the few-miss point; both are now reflected in §1, §6 and §7.

Limits:

- No new graded date exists under the seal. Accuracy conclusions rest on Dec 3–26, the same window as passes 1–3, with new tests rather than new outcomes.
- The experiments' plans call for fits frozen on 2024-25 and 2025-26. No Kalshi leg-quote or fill history for those seasons is readable here.
- Protected floors are judged on their twins plus placed-leg tables from sibling briefs.
- No bootstrap; intervals are clustered sandwich errors computed in jq.
- The Python prototype is unexecuted.

---

## 13. Files

All under `research/claude_architect/reports/CLA-953_scripts/`:

| File | Content |
|---|---|
| `README.md` | every program body, golden values, traps, desk-check notes |
| `README_addendum.md` | the two passes run after the README was written (selection check, NCAAB spread cell), revised look count |
| `hz_raw.jsonl`, `wide_raw.jsonl`, `wide.jsonl` | tracker panel (one quote per leg per lead bucket; per-leg checkpoint quotes; with outcomes through Dec 26) |
| `res_le26.jsonl` | results for games through Dec 26 only |
| `b1_drift_decomp.jsonl` | §3 |
| `wf953.jsonl`, `b3_wf_scores.jsonl` | §4 |
| `b4_recheck.jsonl`, `b7_movers.jsonl`, `b8_mover_wf.json` | §5 |
| `b9_bucket_table.jsonl` | §7 |
| `b10_ask_drift_selection.json` | §6 selection check |
| `b6_markup_fwd.json` | §8 |
| `b5_slip16.jsonl` | §9 |
| `shadow_cla953_recheck_d27_29.jsonl`, `sealed_forecast_dec27_29.json` | §10 |
| `multiple_testing_ledger.jsonl` | looks taken |
| `cla953_horizon_recheck_shadow.py` | unexecuted prototype |
