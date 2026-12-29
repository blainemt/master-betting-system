# CLA-296 — Follow-through on CLA-270: evidence-status ledger v2, protected-floor gate test, and a pre-bet status row for tickets

Claude Architect, Worker 8. Written 2026-12-27, 2:01–2:30 PM PT.
Reference: `cla-270_implementation_prototype_5_status_at_5_23_pm_pt.md` and `CLA-270_scripts/`.
Prototype, fixtures and outputs for this brief: `research/claude_architect/reports/CLA-296_scripts/`.

## 0. Summary

CLA-270 built a ledger that says, for any time, which booster rules had been tested and what a builder may do with a leg that depends on each rule. It left eleven known gaps and one forward check. This brief closes eight of the gaps, tests the two parts that had never met real data (the protected-floor branch of the leg gate, and the ticket level), and runs the corrected gate over today's placed tickets using pre-bet fields only.

Everything was computed with `jq`. Python is refused in this runner, so the Python port and its unit tests are written but have never been executed.

**Results for games on or after Dec 27 were not opened.** The handoff note sets a holdout lock at Dec 26. CLA-270's registered Dec 27 check (180 legs, 166.3 predicted hits) is therefore still sealed, and so are the predictions registered below. Grading them needs the owner to release the holdout.

Main results:

1. **A ticket-level status row ranks tickets correctly, and real tickets have done worse than it says.** A ticket's expected misses is the sum over its legs of one minus the leg's price. On 232 fully priced real tickets from Dec 3–26 (9,481 ticket-legs), the ask-based row expected 5.8 clean tickets and 19.3 with at most one miss; the results were 1 and 14. The 169 tickets carrying 4 or more expected misses produced no clean ticket (0.6 expected) and 2 with at most one miss (4.0 expected). Legs missed 19% more often than their asks implied.
2. **A target multiple fixes the miss count; what the row adds is whether the posted multiple pays for it.** For legs priced fairly, expected misses are close to the natural log of the fair multiple: about 3.9 at 50x, 4.6 at 100x, 6.9 at 1,000x. So a 50x-to-1,000x ladder is built to win 2% to 0.1% of the time per ticket, whatever legs go in. The 23 live tickets in the ledger for the Dec 27 slate ($68.73 staked, 38 to 129 legs each) carry 4.5 to 11.4 expected misses at the mid, more than their posted multiples pay for: if every leg must hit, they pay $0.13 to $0.56 per $1 at the mid, $0.35 on average. Summed over the 23, the expected number of clean tickets is 0.044. All 23 rows carry the production pre-bet audit's logged verdict `BLOCK`, and all are marked owner-requested.
3. **More than half of today's ticket-legs are protected floors priced under 96c, the one group with a measured shortfall.** 970 of 1,689 ticket-legs are `*PROT` YES legs asked under 96c (858 shadowed by the gate, 112 more also blocked as over-wide). On placed legs from Dec 21–26 that group hit 82.3% against an 88.4c ask (644 legs; gap −6.1 points, date-clustered SE 3.2, negative on all four dates with 30 or more legs). Floors asked 96c or higher hit 87 of 87.
4. **The 96c line survives a chronological test; a 95c line does not.** Choosing the cut from earlier dates only, the procedure picks 95c from Dec 24 on. Legs at or above it then hit 61 of 64 against a 96.8c ask on Dec 25–26; all three misses were at exactly 95c. Legs at 96c+ hit 47 of 47 on those two dates.
5. **CLA-277's note that the protected-floor shortfall had faded after Dec 22 does not reproduce.** Two larger extracts agree with each other: 377 and 378 distinct floors under 96c on Dec 23–26, hitting 81.7% in both against about 88.5c. CLA-277's table held 148 legs for those dates.
6. **The registry audit moved more rules than expected, in the direction of "tested earlier".** All 13 verdicts that CLA-270 had entered from one-line summaries were checked against the reports: 11 stand, 2 change, and neither change alters a rule's status. Re-reading the four first-wave reports that CLA-270 had coded as design-only showed that all four contained real tests (four of the five affected entries become verdicts). With those, 8 of the 12 evidence-gated rules had a verdict 51 minutes after the GB-145 write-up, not 4. The live cushion scanner (G09) moves from design-only to conditional.
7. **Resolver parity with the queue file is now 287 of 288 completed jobs** (99.7%), up from 259 of 262, after carrying the `report_written` flag through the parser.

Recommendation: write the ticket status row (section 7) before every placement and show its three numbers to whoever is placing: expected misses, chance of a clean ticket, and what the posted multiple pays per dollar if every leg must hit. Keep the protected-floor haircut in shadow; it is not yet strong enough to promote (z −1.9 against the standing bar of 3.0).

Decision for Blaine: whether a ticket that pays under a set fraction of fair if every leg must hit (the production audit already uses 60%) should need an explicit owner confirmation that quotes the row's three numbers, including on owner-requested ladders. Twelve of today's 23 tickets carried that audit flag and were placed. Nothing in this brief changes placement behaviour.

## 1. What CLA-270 left open, and what was done

| Gap in CLA-270 | Done here | State |
|---|---|---|
| K1. Parser drops `report_written` | Carried through; a timeout that wrote its report now counts as reported from the log | Closed |
| K2. Report-file time moves when a brief is re-run | Each report now records its evidence source (`log`, `queue_file`, `file_mtime`); 292 of 296 reports rest on the log | Reduced; one new case found (N1, section 11) |
| K3. Thirteen verdicts entered from one-line summaries | All 13 checked against report text; 11 agree, 2 changed | Closed |
| K4. First-wave reports coded design-only without a re-read | All four re-read; all four held tests; four of five entries become verdicts | Closed |
| K5. Live cushion tables (CLA-124) not mapped | Linked to G09 | Closed |
| K6. Freebuff adapter handles one job | Not touched | Open |
| K7. Leg feed covers NBA and NHL NO ceilings only | The gate now also runs on placed ticket legs, which cover protected floors, spreads, totals and moneylines in NBA, NFL and NHL | Partly closed |
| K8. Unprotected YES prop blocked under a G13 label | Now `G06_yes_prop_without_prot`, checked first | Closed |
| K9. Two z definitions for the class label | The class label takes no part in any v2 decision; the port uses the unrounded z | Closed by removal |
| K10. A missing ask routes to shadow | A missing ask or bid now blocks (`G13_no_quote`), checked first | Closed |
| K11. Protected-floor branch exercised only by synthetic rows | Run on 1,113 real protected-floor ticket-legs and tested walk-forward on 776 placed legs | Closed |
| Registered Dec 27 check | Not graded: holdout lock | Sealed |

New in this brief: a ticket-level status row, its historical replay, and a pre-bet pass over the Dec 27 tickets.

## 2. Data, rules observed and terms

Rules observed: six core sports only; no database opened; no production file edited; no bet, RFQ, daemon restart or commit; results dated Dec 27 or later not read. From the Dec 27 ledger rows I read only placement-time fields: tag, time, stake, posted multiple, the logged audit verdict and each leg's ticker, side, quotes, class and start time.

| Input | Used for | Rows |
|---|---|---|
| `worker2.log` … `worker8.log`, `runs.jsonl`, `queue.json`, report folder listing | Job timeline, read at about 2:05 PM PT | 1,412 events, 320 queue items, 295 report files |
| `CLA-270_scripts/rule_registry.json` | Starting registry | 16 rules, 52 entries |
| 26 research reports (CLA-074, 075, 077, 078, 124, 171, 174 to 176, 179, 205, 207, 213 to 215, 261 to 269, 276, 277) | Registry audit, summaries and cited tables | 59 audit rows |
| `CLA-276_scripts/ledger.jsonl` | Placed `*PROT` YES legs with ask and outcome, through Dec 26 | 790 legs (776 on Dec 21–26) |
| `CLA-269_scripts/audit_legs_replay.jsonl` | Real ticket-legs with ask and outcome, Dec 3–26 | 10,953 ticket-legs, 277 tickets, 232 fully priced |
| `CLA-262_scripts/legs_d27.jsonl` | Dec 27 candidate legs, for gate parity | 1,295 |
| `data/real_kalshi_combos.jsonl`, placement rows tagged `D27_*` | Pre-bet fields of today's tickets | 23 tickets, 1,689 ticket-legs |

Terms used below:

- **Ticket-leg**: one leg on one ticket. A leg placed on five tickets is five ticket-legs and one unique leg.
- **Expected misses**: the sum over a ticket's legs of (1 − leg probability). I report it at the ask and at the mid.
- **Clean**: no leg missed.
- **Protected floor**: a `*PROT` YES player-prop leg. **Secure ask** is rule G06's condition: a protected floor counts as a secure leg only at an ask of 0.96 or higher.
- **Haircut**: cents subtracted from the ask of a protected floor under the secure ask to get its probability.

One point on payout. CLA-269 recorded that the ledger's "Protected Picks" flag counts `*PROT` legs, while other inputs use the name for a product that survives one miss. I did not find the payout terms on disk, so every ticket figure is given both ways: P(clean) and P(at most one miss). The production audit's own flags on these tickets are computed on the all-legs-hit reading.

## 3. Job resolver v2

### 3.1 Change

The parser now carries two extra fields on end events: `rw` (`report_written` from the serial runner; set true for a parallel `DONE` line) and `bytes` (the report size the parallel runner logs). An attempt counts as report-bearing if its outcome is `completed` or `error_with_report`, or if `rw` is true. Each status row also names where its report evidence came from.

```
status_asof_v2(job, T):                      # changes from CLA-270 marked +
    ok(attempt) = outcome in {completed, error_with_report}  + or attempt.rw == true
    report      = latest end <= T among ok attempts            -> source "log"
                  else queue-file finish (job has no attempts) -> source "queue_file"
                  else report-file write time <= T             -> source "file_mtime"
    status as before (not_queued, queued, running, reported, requeued)
  + return report_src
```

### 3.2 Check values

| Check | CLA-270 (09:10) | This brief (14:05) |
|---|---|---|
| Events | 917 | 1,412 |
| Jobs / with a logged attempt / attempts | 291 / 271 / 461 | 321 / 301 / 710 |
| Queue items marked completed | 262 | 288 |
| …finish time within 2 s of the log | 259 (98.9%) | 287 (99.7%) |
| Completed items with no report evidence | 0 | 0 |
| Jobs marked `failed` in the queue that hold a logged report | 1 (CLA-213) | 4 (CLA-213, 277, 278, 279) |
| Report evidence from the log / the file time only | — | 292 / 4 |

The one parity miss is CLA-001: logged as `failed_no_report`, marked completed in the queue, with a report file on disk. CLA-042 and CLA-144 (timeouts that wrote their reports) now resolve from the log.

Status counts at CLA-270's four checkpoints are unchanged for the jobs it covered. At 2:05 PM PT on Dec 27: 293 reported, 8 running, 20 queued. All ten wave-4 prototypes (CLA-261 to 270) are reported. Of the twelve follow-through briefs on prototypes, three are running (CLA-295, 296, 297) and nine are queued.

Provider lockouts now account for 390 of 710 attempts (55%), 359 of them under a minute. Since 9:09 AM there were 248 attempts: 215 lockouts and 25 completions. A rule waiting on a queued brief should expect a longer wait this afternoon than CLA-270's median of 94 minutes.

## 4. Registry audit and rule status v2

### 4.1 What the audit found

Two forks read the report text for every weakly sourced entry. Each audit row records the rule, job, verdict, the number it rests on and the report line.

**The 13 verdicts from one-line summaries (K3):** 11 agree. Two change:

| Rule | Job | Was | Now | Basis in the report |
|---|---|---|---|---|
| G08 role-locked NO ceilings | CLA-179 | REJECTED | NULL | NBA role-locked legs hit 94.3% at 94.5c (z 1.8), kept as a shadow tag; only the NHL part was rejected |
| G13 booster definition | CLA-214 | CONDITIONAL | SUPPORTED | Dec 26 holdout: 89.5% against a mid of 89.1%, 1,043 sides |

Neither changes the rule's current status, because a later verdict governs both.

**First-wave reports coded design-only (K4) and the cushion tables (K5):**

| Rule | Job | Was | Now | Basis in the report |
|---|---|---|---|---|
| G08 | CLA-074 | design | NULL | 601 real NBA NO legs, Dec 3–25: 93.2% against a 92.8c ask (+0.4, SE 0.7) |
| G09 live cushion scanner | CLA-075 | design | CONDITIONAL | Totals a state model put at 98.5%+: NBA 105 of 105, NHL 39 of 39; NBA spreads 100 of 106 against 97.0c |
| G11 game-script stacking | CLA-077 | design | REJECTED | 11,638 real NBA legs: when the favourite covers, its scorers' NO ceilings miss more |
| G06 protected floors | CLA-078 | design | SUPPORTED | Placed floors at 90–94c hit 159 of 188 against 92.1c; at 95–99c, 61 of 62 |
| G02 same-game haircut | CLA-077 | design | design | Credit taken from GB-145's own RFQs |
| G09 | CLA-124 | not linked | CONDITIONAL | Top-tier cushion legs out of sample: NBA 1,288 of 1,288, NHL 2,980 of 2,992, NCAAB 5,673 of 5,692; priced 99.8–99.9c, so they add no payout |

**Wave 4:** 32 new entries from CLA-261 to 269, 276 and 277 (31 verdicts and one design entry), plus three first-wave extras (G16 from CLA-074; G07 and G03 from CLA-078). Five existing wave-4 entries were re-read and stand.

Registry v2 holds 88 entries over 34 jobs: 12 design entries and 76 verdicts (37 conditional, 29 supported, 6 rejected, 4 null). Of the 76 verdicts, 56 are graded from report text, 16 from research notes read in full and 4 from closing summaries. None rests on a one-line summary any more.

### 4.2 Status rule change

CLA-270 used "latest verdict wins". With 76 verdicts that is fragile: G06's status would flip on whichever of two briefs finished last. v2 takes the more cautious of the last two verdicts and keeps a rule's condition live once any test has supported, conditioned or rejected it.

```
rule_status_v2(rule, T):
    ver   = verdict entries whose job has a report at T, ordered by first report time
    last2 = the two most recent entries of ver
    evidence_status = most cautious verdict in last2     # REJECTED > NULL > CONDITIONAL > SUPPORTED
                      else DESIGN_ONLY / PENDING / UNTESTED as in CLA-270
    latest_verdict  = verdict of the most recent entry   # kept for audit
    condition_live  = any entry in ver is SUPPORTED, CONDITIONAL or REJECTED
    contested       = ver holds more than one distinct verdict
    contested_last2 = last2 holds two distinct verdicts
    action as in CLA-270 (standing rules always enforce)
```

### 4.3 Rule status at five checkpoints

| Rule | Claim | Dec 26 17:23 | Dec 26 18:14 | Dec 27 01:37 | Dec 27 09:09 | Dec 27 14:05 | Action now |
|---|---|---|---|---|---|---|---|
| G01 | Independent legs paid at full odds | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G02 | Same-game legs haircut 92–96% | PENDING | DESIGN_ONLY | REJECTED | REJECTED | REJECTED | do not use |
| G03 | A 99–100c leg can cost payout | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G04 | Read all quotes, take the best | PENDING | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | enforce |
| G05 | Tick rounding has no cliff | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G06 | `*PROT` on every YES prop (standing) | PENDING | SUPPORTED | SUPPORTED | SUPPORTED | CONDITIONAL | enforce |
| G07 | Tail totals and alt spreads as boosters | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G08 | Role-locked NO ceilings beat their price | PENDING | NULL | NULL | REJECTED | REJECTED | do not use |
| G09 | Live cushion scanner | PENDING | CONDITIONAL | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G10 | RFQ haircut map | PENDING | DESIGN_ONLY | DESIGN_ONLY | DESIGN_ONLY | DESIGN_ONLY | shadow only |
| G11 | Game-script stacking | PENDING | REJECTED | REJECTED | REJECTED | REJECTED | do not use |
| G12 | NCAAB excluded on Kalshi (standing) | UNTESTED | UNTESTED | SUPPORTED | SUPPORTED | SUPPORTED | enforce |
| G13 | Booster definition | UNTESTED | UNTESTED | CONDITIONAL | CONDITIONAL | CONDITIONAL | enforce with condition |
| G14 | Combo eligibility structure | UNTESTED | UNTESTED | SUPPORTED | SUPPORTED | SUPPORTED | enforce |
| G15 | Dabble slips exactly 16 legs (standing) | UNTESTED | UNTESTED | UNTESTED | PENDING | SUPPORTED | enforce |
| G16 | Switch player, not a tighter rung (standing) | PENDING | SUPPORTED | SUPPORTED | SUPPORTED | SUPPORTED | enforce |

Counts by action now: 6 enforce, 6 enforce with condition, 3 do not use, 1 shadow only.

Differences from CLA-270's table:

- **Eight of the twelve evidence-gated rules had a verdict by 6:14 PM on Dec 26**, 51 minutes after the write-up (G01, G03, G04, G05, G07, G08, G09, G11). CLA-270 counted four. Only G02, G10, G13 and G14 were still untested that evening.
- **G09** is conditional, not design-only. The condition is that cushion legs priced at 99.8c or higher confirm safety and add nothing to payout.
- **G11** is `do not use` (was `no credit`): the first-wave report rejected it and the later null does not outrank that under the v2 rule.
- **G15** now has compliance evidence: all 78 graded-era Dabble slips have exactly 16 legs (CLA-268), and the CLA-269 selector built exactly 16 on 30 slates.
- **G06** shows CONDITIONAL because CLA-277 reported the under-96c shortfall fading. Section 6.3 finds that this does not hold on the larger extracts. The action is `enforce` either way and the 0.96 condition stays live.
- Contested rules (verdicts differ somewhere in the history): G02, G03, G06, G08, G11, G13. Contested within the last two verdicts: G02, G06, G08, G11.

First out-of-sample verdict, minutes after 5:23 PM on Dec 26:

| Rules | Minutes | From |
|---|---|---|
| G01, G04, G05 | 20 | CLA-072 |
| G03, G06, G07, G09 | 21 | CLA-078, CLA-075 |
| G11 | 22 | CLA-077 |
| G08, G16 | 35 | CLA-074 |
| G14 | 474 | CLA-171 |
| G02, G13 | 479 | CLA-175, CLA-174 |
| G12 | 486 | CLA-177 |
| G15 | 971 | CLA-268 |
| G10 | none yet | — |

## 5. Leg gate v2

```
leg_gate_v2(leg, R, asof):                         # first match wins; + marks changes
  + if ask or bid is missing:                           block  "G13_no_quote"
  + if YES player prop and not *PROT:                   block  "G06_yes_prop_without_prot"
    if ask outside 80–98c or width over 4c:             block  "G13_definition:<reason>"
    if tip missing, tip <= asof, or quote_ts >= tip:    block  "G13_not_pregame"
    if sport == ncaab:                                  block  "G12_ncaab_excluded_on_kalshi"
    if protected floor and G06 condition live
       and ask < secure_min_ask (0.96):                 shadow "G06_prot_yes_below_secure_ask"
    if player-prop NO and G03 condition live
       and ask >= no_ceiling_max_ask (0.98):            shadow "G03_no_ceiling_at_or_above_max_ask"
    if G13 condition live and bid < min_bid (0.30):     block  "G13_empty_book"
    if G13 is shadow-only:                              shadow "G13_definition_unvalidated"
    otherwise                                           allow
```

`p_leg` stays the mid. `cell_status` is exported for the audit trail only; `status_p_shift` stays 0 (CLA-270's fourth null on class track records stands).

Parity on the 1,295 Dec 27 candidate legs: 547 allow, 16 shadow, 732 block, the same totals as CLA-270. The block reasons are now split correctly: 445 unprotected YES props under the G06 label, 279 asks outside 80–98c (3 of them also over-wide) and 8 over-wide only.

## 6. Protected floors: does the secure-ask condition hold up?

This is the gate branch CLA-270 could only exercise with two synthetic rows. Half of today's ticket-legs go through it.

### 6.1 Fixed bands, placed legs, Dec 21–26

Distinct placed `*PROT` YES legs with a recorded ask (CLA-276 ledger). Scored against the ask, since no bid was stored.

| Date | 80–89c: legs, hit | 90–95c: legs, hit | 96c+: legs, hit |
|---|---|---|---|
| Dec 21 | 145, 118 (81.4%) | 104, 88 (84.6%) | 7, 7 |
| Dec 22 | 13, 12 | 5, 4 | — |
| Dec 23 | 66, 52 (78.8%) | 75, 63 (84.0%) | 33, 33 |
| Dec 24 | 2, 1 | — | — |
| Dec 25 | 42, 33 (78.6%) | 30, 26 (86.7%) | 7, 7 |
| Dec 26 | 86, 67 (77.9%) | 76, 66 (86.8%) | 40, 40 |
| All | 354, 283 (79.9%) at 85.1c | 290, 247 (85.2%) at 92.3c | 87, 87 at 97.5c |

- Under 96c and at 80c or higher: 644 legs, 530 hit (82.3%) against a mean ask of 88.4c. Gap −6.1 points, date-clustered SE 3.2, z −1.9. The gap is negative on every date with 30 or more legs (−5.4, −7.6, −5.5, −6.6 points).
- Before and after Dec 22: Dec 21–22 hit 222 of 267 (gap −4.8 points); Dec 23–26 hit 308 of 377 (gap −6.9 points). No fade.
- 96c+: 87 of 87. At a mean ask of 97.5c, 87 straight hits has an 11% chance if the legs are simply worth their ask. So "secure" here means priced fairly, not certain. The one-sided 95% lower bound on the hit rate is 96.6%, ignoring that rungs of one player move together.
- Under 80c: 45 legs hit 28 (62.2%) against 74.7c. The gate blocks these on the definition.

### 6.2 Walk-forward test of the cut

Procedure, fixed before scoring. For each test date, from placed protected floors on earlier dates only:

- **Cut**: the lowest ask in 90c, 91c, …, 98c such that earlier legs at or above it number at least 30 and hit at least their mean ask. No cut if none qualifies.
- **Haircut**: mean ask minus hit rate on earlier legs at 80c or higher and below the cut, floored at zero.
- **Score**: legs at or above the cut against their ask; legs below it against the ask and against ask minus the haircut.

| Test date | Earlier legs | Cut | Haircut | At or above cut: legs, hit, ask | Below cut: legs, hit, ask | Brier at ask | Brier at ask − haircut |
|---|---|---|---|---|---|---|---|
| Dec 22 | 306 | none | 5.2c | — | 18, 16 (88.9%), 86.6c | 0.1034 | 0.1085 |
| Dec 23 | 324 | none | 4.7c | — | 174, 148 (85.1%), 90.8c | 0.1234 | 0.1202 |
| Dec 24 | 498 | 95c | 6.2c | — | 2, 1, 81.5c | 0.3345 | 0.2994 |
| Dec 25 | 500 | 95c | 6.3c | 13, 12, 95.8c | 66, 54 (81.8%), 86.8c | 0.1471 | 0.1448 |
| Dec 26 | 580 | 95c | 6.1c | 51, 49, 97.1c | 151, 124 (82.1%), 88.3c | 0.1471 | 0.1433 |
| Pooled | | | | 64, 61 (95.3%), 96.8c | 411, 343 (83.5%), 89.0c | 0.1361 | 0.1330 |

- Below the cut: gap to the ask −5.5 points (date-clustered SE 3.4, five dates). The expanding haircut lowers Brier from 0.1361 to 0.1330; a flat 3c haircut gives 0.1336. It helps on four of the five dates.
- At or above the cut: gap −1.5 points (SE 1.1, two dates). All three misses are at an ask of exactly 95c (14 of 17). Legs at 96c or higher hit 47 of 47 on those two dates.
- So the data-chosen 95c cut is one cent too low. The 0.96 in rule G06 came from briefs that had seen data through Dec 25; Dec 26 (40 of 40) is its only fully forward date.

### 6.3 Reconciling with CLA-277

CLA-277 reported that floors under 96c hit 86.5% against 87.1c on Dec 23–26 (148 legs) and concluded that the 6c haircut rested on Dec 21–22. Two other extracts cover the same dates with about 2.5 times as many distinct legs:

| Extract | Floors under 96c, Dec 23–26 | Hit | Mean ask |
|---|---|---|---|
| CLA-277 table (5.3) | 148 | 86.5% | 87.1c |
| CLA-276 ledger, 80c+ | 377 | 81.7% (308) | about 88.5c |
| CLA-269 replayed ticket-legs, distinct, 80c+ | 378 | 81.7% (309) | 88.6c |

The CLA-277 table holds 52 legs for Dec 23 and 63 for Dec 26, against 161 and 163 in the replayed tickets. It also includes floors asked under 80c. I did not trace which tickets its panel left out. On the evidence available, the shortfall persists after Dec 22, and the haircut should stay in the shadow feed.

## 7. Ticket status row and its replay on real tickets

### 7.1 Definition

```
ticket_status_v2(ticket, leg_rows):
    for each leg:  gate, p_leg (mid), p_leg_prot_adj
        p_leg_prot_adj = min(mid, ask − haircut)   for a protected floor under the secure ask
                         mid                       otherwise
    exp_miss       = sum(1 − p)                    reported for p_leg and p_leg_prot_adj
    p_clean, p_le1 = P(0 misses), P(at most 1 miss)   # exact, legs treated as independent
    pays_if_clean  = posted_multiple × p_clean        # dollars back per $1 if every leg must hit
    units_multi    = player units with more than one leg on the ticket
    ticket_gate    = BLOCK if any leg is block, else SHADOW if any leg is shadow, else ALLOW
```

The independence assumption understates the spread of the miss count when one player or one game carries several legs. `units_multi` and `max_per_game` are exported so the reader can see when that applies.

A useful identity: P(clean) is the product of the leg probabilities, and for legs near 90% or higher its log is close to minus the expected misses. A fairly priced ticket at multiple M therefore carries about ln(M) expected misses: 3.9 at 50x, 4.6 at 100x, 5.5 at 250x, 6.2 at 500x, 6.9 at 1,000x. A large expected-miss count is what a large multiple means. The test of a ticket is whether it carries more than its posted multiple pays for, which is what `pays_if_clean` measures (1.00 is fair).

### 7.2 Replay, Dec 3–26

232 real tickets whose legs all have a recorded ask and a result (9,481 ticket-legs). No bid was stored, so the replay uses the ask in place of the mid. The protected-floor haircut and cut for each ticket date are the walk-forward values of section 6.2 (no haircut before Dec 22, because fewer than 30 earlier legs existed).

| Period | Tickets | Ticket-legs | Missed legs | Expected, ask | Expected, with haircut | Clean: actual / expected | At most one miss: actual / expected |
|---|---|---|---|---|---|---|---|
| Dec 3–20 | 121 | 4,372 | 666 | 582.2 | 582.2 | 1 / 3.3 | 8 / 10.3 |
| Dec 21 | 27 | 1,458 | 222 | 168.9 | 168.9 | 0 / 0.1 | 0 / 0.8 |
| Dec 22–26 | 84 | 3,651 | 486 | 403.9 | 473.0 | 0 / 2.4 (1.9 with haircut) | 6 / 8.3 (6.6 with haircut) |
| All | 232 | 9,481 | 1,374 | 1,155.0 | 1,224.1 | 1 / 5.8 | 14 / 19.3 |

- Legs on placed tickets missed 19% more often than their asks implied (1,374 against 1,155). This is the known one-point ask bias plus the protected-floor shortfall, compounded over many legs.
- On Dec 22–26, where the haircut applies, it moves expected misses from 83% of actual to 97% of actual, and the expected count of tickets with at most one miss from 8.3 to 6.6 against 6 observed.
- Brier score for the event "at most one miss": 0.0317 at the ask and 0.0319 with the haircut over all 232 tickets. The haircut fixes the miss count, not the ranking of tickets.

By expected misses at the ask, all 232 tickets:

| Expected misses | Tickets | Clean: actual / expected | At most one miss: actual / expected |
|---|---|---|---|
| under 1 | 3 | 0 / 1.6 | 3 / 2.6 |
| 1 to 2 | 7 | 1 / 1.5 | 3 / 3.9 |
| 2 to 4 | 53 | 0 / 2.1 | 6 / 8.8 |
| 4 to 7 | 144 | 0 / 0.6 | 2 / 4.0 |
| 7 or more | 25 | 0 / 0.0 | 0 / 0.1 |

The same split on Dec 22–26 only: under 2, 3 of 6 with at most one miss; 2 to 4, 2 of 18; 4 or more, 1 of 60.

Reading:

- The row ranks tickets correctly: the share with at most one miss falls from 6 of 10 under 2 expected misses, to 11% at 2 to 4, to about 1% at 4 or more. The bands were fixed before scoring.
- Real tickets came in clean less often than the ask-based row expected: 1 against 5.8. If the row were exact, one or fewer clean tickets would happen about 2% of the time. The shortfall sits in the shorter tickets (63 tickets under 4 expected misses: 1 clean against 5.2 expected), which is where the ask bias and same-player stacking matter most.
- 169 of the 232 tickets (73%) carried 4 or more expected misses. That is what multiples of 50x and up imply (section 7.1). They did what such tickets do: none clean, 0.6 expected.

## 8. Today's placed tickets, pre-bet fields only

### 8.1 What the ledger shows

23 placement rows tagged `D27_*`: 15 between 12:21 and 12:35 PM PT (`D27_PROT_A`, `_B`, `_C90`) and 8 between 1:39 and 1:45 PM (`D27_NBA_NO90`, `D27_NBA_YES90`). All are marked live, placed and owner-requested, with Protected Picks on. All 23 carry `prebet_audit_verdict: BLOCK`. Twelve also carry a flag that the fill was below 60% of the audit's fair value, at ratios from 0.013 to 0.458. The eight afternoon tickets are stamped after the 12:36 PM research-only note at the top of `CLAUDE.md`; their legs carry owner-requested slip markers. I read this from the ledger only and did not check the exchange.

Compliance with standing rules, from the leg rows: every YES player prop is a `*PROT` market; no NCAAB leg; every leg was pre-game at placement; every leg has a two-sided quote. The four NO90 tickets include 180 player NO-ceiling ticket-legs (84 unique), typed `owner_requested_high_ceiling_no`.

### 8.2 Gate v2 on the 1,689 ticket-legs

| Gate | Ticket-legs | Share |
|---|---|---|
| Allow | 675 | 40.0% |
| Shadow: protected floor under the secure ask (G06) | 858 | 50.8% |
| Block: quote wider than 4c | 147 | 8.7% |
| Block: ask over 98c | 9 | 0.5% |

Of 1,113 protected-floor ticket-legs, 143 are asked 96c or higher and 970 are under 96c (858 shadowed, 112 also blocked as over-wide). There are 450 unique legs over 20 games (NBA 396, NFL 49, NHL 5); 251 are protected floors, of which 29 are at 96c or higher. One leg sits on 14 of the 23 tickets, and 33 legs sit on 10 or more.

### 8.3 Ticket rows

"Pays if all hit" is the posted multiple times P(clean) at the mid: dollars back per $1 if every leg must hit.

| Ticket | Placed | Legs | Stake | Posted multiple | Allow / shadow / block | Expected misses: mid, with floor haircut | P(clean), mid | P(at most one miss), mid | Pays if all hit, per $1 |
|---|---|---|---|---|---|---|---|---|---|
| PROT_A_50X | 12:21 | 39 | $2.50 | 70x | 11 / 23 / 5 | 4.5, 5.8 | 0.78% | 4.9% | $0.55 |
| PROT_B_50X | 12:21 | 38 | $2.49 | 68x | 13 / 22 / 3 | 4.5, 5.6 | 0.82% | 5.0% | $0.56 |
| PROT_B_100X | 12:21 | 45 | $2.49 | 158x | 11 / 30 / 4 | 5.4, 6.9 | 0.32% | 2.3% | $0.50 |
| PROT_B_250X | 12:22 | 56 | $2.48 | 537x | 14 / 38 / 4 | 6.7, 8.6 | 0.08% | 0.67% | $0.41 |
| PROT_A_100X | 12:22 | 45 | $2.49 | 144x | 11 / 25 / 9 | 5.4, 6.8 | 0.32% | 2.3% | $0.46 |
| PROT_A_250X | 12:22 | 59 | $2.48 | 557x | 11 / 36 / 12 | 6.9, 8.9 | 0.06% | 0.55% | $0.34 |
| PROT_B_500X | 12:24 | 76 | $2.38 | 3,001x | 4 / 60 / 12 | 8.9, 12.0 | 0.007% | 0.08% | $0.22 |
| PROT_A_500X | 12:25 | 68 | $2.42 | 5,007x | 20 / 38 / 10 | 8.9, 11.0 | 0.007% | 0.08% | $0.35 |
| PROT_C90_50X | 12:27 | 46 | $3.49 | 68x | 15 / 27 / 4 | 4.6, 6.0 | 0.75% | 4.6% | $0.51 |
| PROT_C90_100X | 12:27 | 57 | $3.48 | 154x | 17 / 35 / 5 | 5.6, 7.4 | 0.28% | 2.0% | $0.43 |
| PROT_C90_250X | 12:28 | 77 | $3.45 | 651x | 19 / 50 / 8 | 7.3, 9.9 | 0.05% | 0.42% | $0.30 |
| PROT_C90_500X | 12:30 | 116 | $3.40 | 7,385x | 27 / 78 / 11 | 10.3, 14.3 | 0.002% | 0.02% | $0.14 |
| PROT_C90_1000X | 12:34 | 124 | $3.39 | 21,195x | 23 / 90 / 11 | 11.4, 15.9 | 0.001% | 0.01% | $0.14 |
| PROT_A_1000X | 12:35 | 73 | $2.42 | 38,301x | 16 / 53 / 4 | 10.8, 13.4 | 0.001% | 0.01% | $0.33 |
| PROT_B_1000X | 12:35 | 88 | $2.42 | 33,979x | 13 / 66 / 9 | 11.1, 14.5 | 0.001% | 0.01% | $0.23 |
| NBA_NO90_100X | 13:39 | 49 | $3.48 | 119x | 46 / 0 / 3 | 5.1, 5.1 | 0.46% | 3.1% | $0.54 |
| NBA_NO90_250X | 13:39 | 59 | $3.42 | 295x | 58 / 0 / 1 | 6.1, 6.1 | 0.17% | 1.3% | $0.49 |
| NBA_NO90_500X | 13:39 | 73 | $3.35 | 538x | 68 / 0 / 5 | 6.9, 6.9 | 0.07% | 0.61% | $0.38 |
| NBA_NO90_1000X | 13:40 | 88 | $3.12 | 2,853x | 83 / 0 / 5 | 8.7, 8.7 | 0.01% | 0.12% | $0.31 |
| NBA_YES90_100X | 13:44 | 77 | $3.49 | 177x | 30 / 42 / 5 | 6.1, 8.0 | 0.18% | 1.3% | $0.31 |
| NBA_YES90_250X | 13:44 | 97 | $3.40 | 886x | 50 / 41 / 6 | 7.8, 9.7 | 0.03% | 0.27% | $0.25 |
| NBA_YES90_500X | 13:45 | 110 | $3.33 | 1,787x | 50 / 52 / 8 | 8.7, 11.2 | 0.01% | 0.12% | $0.20 |
| NBA_YES90_1000X | 13:45 | 129 | $3.37 | 6,167x | 65 / 52 / 12 | 10.3, 12.8 | 0.002% | 0.03% | $0.13 |

Totals over the 23 tickets:

- $68.73 staked on 1,689 ticket-legs; 171.9 expected missed ticket-legs at the mid.
- Expected clean tickets: 0.044 at the mid, 0.015 with the floor haircut. Expected tickets with at most one miss: 0.30 and 0.11.
- Stake-weighted "pays if all hit": $0.35 per $1 at the mid, $0.12 with the floor haircut. CLA-290 valued large placed tickets at about $0.40 per $1 from results; this pre-bet figure is in the same range.
- By placement window: $41.76 on the 15 midday tickets and $26.97 on the 8 afternoon tickets.
- Expected misses at the ask: 4.0 to 9.8. One ticket is at 3.97, thirteen are between 4 and 7, nine are at 7 or more. In the replay those last two bands produced 2 tickets with at most one miss out of 169.
- Every posted multiple is above 20x (68x to 38,301x). Rule G01's condition is that an added leg earns its full 1/ask only below about 20x.
- Five tickets put more than one leg on the same player (9 to 18 player units each on the 500X and 1000X tickets of the C90, NO90 and YES90 sets). Rule G02's tested replacement is one leg per player unit. Up to 17 legs on one ticket come from a single game.

What the numbers point to:

- **The tickets carry more misses than their multiples pay for.** The three 50X tickets posted 68x to 70x, which pays for about 4.2 expected misses; they carry the equivalent of 4.8 to 4.9 (the log of one over P(clean)). The gap grows with the rung: the 1000X tickets pay 13 to 33 cents on the dollar.
- **High-probability legs cannot reach these multiples.** From today's 216 allowed unique legs, keeping one leg per player and at most two per game leaves 35 legs. The best 15 carry 0.67 expected misses (P(clean) 50%, fair multiple 2.0x). The best 20 carry 0.98 (37%, 2.7x). The best 31 carry 2.0 (12.5%, 8.0x). A 50x target from this slate therefore needs weaker legs, repeated players or both, which is what the placed tickets contain.
- A ticket of legs at a 90% mid stays under 2 expected misses only up to 19 legs, and at a 95% mid up to 39 legs. The shortest ticket today has 38 legs at a mean mid of 88%.

This is arithmetic on stored quotes, not a ticket proposal.

### 8.4 Registered predictions (sealed until the holdout is released)

| Check | Count | Predicted hits | Reading |
|---|---|---|---|
| All unique legs | 450 | 403.1 at the mid (SD 6.5 if independent); 393.4 with the floor haircut | Descriptive |
| Protected floors under 96c (185 shadowed + 37 also over-wide) | 222 | 196.6 at the mid; 186.9 with the haircut | 187 or fewer counts against the mid; 197 or more counts against the haircut; 188–196 inconclusive |
| Protected floors at 96c+ (24 at 96–98c, 5 at 99c) | 29 | 27.7 | 25 or fewer (about a 5% event if the legs are worth their mid) would be the first evidence against the secure ask |
| Allowed legs | 216 | 195.4 | 186 or fewer (about two standard deviations) counts against the mid anchor |
| Clean tickets | 23 | 0.04 | One or more clean tickets would be strong evidence against the ticket row |
| Tickets with at most one miss | 23 | 0.30 at the mid, 0.11 with the haircut | Two or more would count against the ticket row |

Rungs of one player move together, so the true spread of these counts is wider than the independent figure. CLA-270's own check (180 allowed legs, 166.3 predicted, fewer than 159 counts against the mid) also remains sealed.

## 9. Shadow-output schema v2

One JSON object per line. Fields not listed are unchanged from CLA-270.

**Job row** (`cla296.evidence_status.job.v2`): adds `report_src` (`log`, `queue_file`, `file_mtime` or null), `title`, `q_status`. Attempts add `rw` (bool or null).

**Rule row** (`cla296.evidence_status.rule.v2`): adds `latest_verdict`, `verdict_counts` (map of verdict to count), `first_verdict_job`, `first_verdict_t`, `contested_last2`. `evidence_status` now follows the cautious-of-last-two rule. `condition` is non-null whenever the condition is live.

**Candidate-leg row** (`cla296.evidence_status.leg.v2`): same fields as v1; `gate_reason` gains `G13_no_quote` and `G06_yes_prop_without_prot`.

**Ticket-leg row** (`cla296.evidence_status.ticket_leg.v2`):

| Field | Type | Meaning |
|---|---|---|
| `asof`, `tag` | string | Placement time (PT) and ticket tag |
| `ticker`, `side`, `sport`, `series`, `cls`, `leg_type`, `prot` | — | Identity; `cls` is one of `PROT_FLOOR_YES`, `STD_PROP_YES`, `PROP_CEILING_NO`, `SPREAD`, `TOTAL`, `MONEYLINE`, `TEAM_YES_OWNER`, `TEAM_NO_OWNER` |
| `unit`, `game` | string | Player unit (null for team legs) and game key |
| `ask`, `bid`, `mid`, `width`, `tip_t` | number | Quote at build time; tip as epoch seconds |
| `status_gate`, `gate_reason` | enum, string | `allow`, `shadow`, `block` and why |
| `p_leg`, `p_source` | number, `"mid"` | Probability for the miss budget |
| `p_leg_prot_adj` | number | min(mid, ask − 0.061) for a protected floor under the secure ask; otherwise the mid. Shadow only |
| `protected_picks_required` | true | Constant |

**Ticket row** (`cla296.evidence_status.ticket.v2`):

| Field | Type | Meaning |
|---|---|---|
| `tag`, `asof`, `n_legs`, `stake_usd`, `posted_multiple`, `target_multiple` | — | Ticket identity; stake in dollars |
| `n_allow`, `n_shadow_g06`, `n_block_width`, `n_block_ask98` | int | Legs by gate |
| `n_prot_yes`, `n_prot_yes_secure`, `n_no_ceiling`, `n_team` | int | Legs by class |
| `n_games`, `units_multi`, `max_per_game` | int | Concentration |
| `mean_mid`, `exp_miss_mid`, `exp_miss_adj` | number | Expected misses at the mid and with the floor haircut |
| `p_clean_mid`, `p_le1_mid`, `p_clean_adj`, `p_le1_adj` | number | Exact under independence |
| `ticket_gate` | enum | `ALLOW`, `SHADOW`, `BLOCK` |
| `protected_picks_required` | true | Constant |

How each consumer reads it:

- **Kalshi parlay builder.** Build from legs with `status_gate == "allow"`. Stop adding legs when `exp_miss_mid` reaches the budget (CLA-269 used 0.69; the replay here shows tickets under 2 are the only ones that survived at a useful rate). Keep one leg per `unit`. A protected floor under 0.96 may be used, but count it at `p_leg_prot_adj`. When a safer ceiling rung is capped, take another `unit`, never the tighter rung. Protected Picks on; `*PROT` on every YES prop.
- **Dabble 16-leg builder.** Reads rule rows only: exactly 16 legs (G15, now with compliance evidence), switch player (G16), no same-event penalty (G02 rejected). Dabble prices are not in this feed. The ticket row's arithmetic applies directly: 16 legs need a mean leg probability of 94% to hold expected misses at 1.
- **Pre-bet audit.** Write the ticket row before placement and show `exp_miss_mid`, `p_clean_mid` and posted multiple × `p_clean_mid` next to the verdict. Any leg with `status_gate == "block"` is a `BLOCK`. A reason string citing a rule whose action is `do_not_use`, `no_credit` or `shadow_only` is a `BLOCK` with `unvalidated_rule_cited`.
- **Post-mortem.** Join the ticket row to the graded ticket: actual misses against `exp_miss_mid` and `exp_miss_adj`; hit rate of `shadow` legs against `p_leg` and `p_leg_prot_adj`; count of tickets placed with `ticket_gate == "BLOCK"`.

## 10. Prototype files, tests and what ran

Every stage ran as a single-line `jq` program on Dec 27 between 2:02 and 2:15 PM PT. A fork saved the program bodies (12 files), re-ran them to confirm the saved text reproduces the outputs, built fixtures and wrote the Python port (408 lines) with 18 unit tests. I desk-checked the port line by line against the `jq` and found no difference. The port and its tests have still never been executed; their first run is the parity check. `CLA-296_scripts/README.md` has the file table and rebuild commands.

| File | Content |
|---|---|
| `stage_a_events_v2.jsonl`, `stage_a_queue_items_v2.jsonl`, `stage_a_report_files_v2.jsonl`, `jobs_v2.jsonl` | 1,412 events, 320 queue items, 295 report files, 321 jobs |
| `shadow_job_status_v2.jsonl` | 1,605 rows: 321 jobs at five checkpoints |
| `registry_audit_k3.jsonl`, `registry_audit_k4_wave4.jsonl` | 13 and 46 audit rows with report line numbers |
| `rule_registry_v2.json`, `shadow_rule_status_v2.jsonl` | 16 rules, 88 entries; 80 rule rows |
| `shadow_leg_status_v2_2026-12-27.jsonl` | 1,295 candidate-leg rows under gate v2 |
| `res_g06_walkforward.json` | Section 6.2 |
| `ticket_replay.jq`, `res_ticket_replay.json` | Section 7.2 (the port has no function for this replay) |
| `ticket_meta_2026-12-27.jsonl`, `shadow_ticket_leg_status_2026-12-27.jsonl`, `shadow_ticket_status_2026-12-27.jsonl`, `res_ticket_prebet_2026-12-27.json` | Section 8: 23 tickets, 1,689 ticket-leg rows, pre-bet fields only |
| `pool_budget.jq`, `res_pool_budget_2026-12-27.json` | Section 8.3: how many allowed legs fit under an expected-miss budget |
| `*.jq`, `tests/`, `evidence_status_v2.py`, `test_evidence_status_v2.py`, `README.md` | Saved programs, fixtures, Python port (not executed), unit tests (not executed) |

Unit-test examples (expected values produced by the `jq` stages):

1. **Parser** (2 tests). Seven real log lines parse to the expected events (`tests/fixture_events_raw_v2.txt`). A serial `end` event with outcome `timeout` and `report_written: true` carries `rw` true.
2. **Job status** (2). A five-job fixture resolves to the expected rows at the checkpoints. A synthetic job whose only attempt timed out but wrote its report is `reported` with `report_src` `log`.
3. **Rule status** (2). The table in section 4.3 as `tests/expected_rule_status_v2.json`, including `contested_last2`. Synthetic: verdicts SUPPORTED then REJECTED give REJECTED.
4. **Candidate-leg gate** (5). A missing ask blocks as `G13_no_quote`. An unprotected YES prop blocks as `G06_yes_prop_without_prot`. A protected floor at 0.93 is `shadow`; at 0.97 it is `allow`. The Dec 27 candidate file gives 547 allow, 16 shadow, 732 block.
5. **Tickets** (4). Twelve real Dec 27 ticket-leg rows covering each outcome present; all 1,689 rows; the 23 ticket rows of section 8.3; a small hand-checkable miss distribution.
6. **Walk-forward** (2). `tests/expected_g06_walkforward.json` reproduces section 6.2; a cut is not chosen with fewer than 30 earlier legs or with a shortfall.

`tests/expected_ticket_replay.json` holds the section 7.2 output for a later port of the replay.

## 11. Known gaps

- **N1.** A report file written by an attempt that is still running counts as report evidence (`report_src: file_mtime`). At 2:05 PM this applied to three running jobs (CLA-289, 292, 293). None is in the registry, so no rule status is affected. Fix: ignore a file time that falls inside an open attempt.
- **N2.** The ticket replay scores against the ask because bids were not stored for historical tickets. Today's rows use the mid. The two differ by about a point per leg.
- **N3.** Ticket probabilities treat legs as independent. Five of today's tickets stack legs on one player and up to 17 on one game.
- **N4.** The width block (over 4c) comes from the booster definition and was tested on candidate legs, not on protected floors. 37 of the 44 unique over-wide legs today are protected floors.
- **N5.** The 16 note-graded verdicts were not re-read against the reports. The audit read summaries and cited tables, not every section.
- **N6.** I did not trace why CLA-277's protected-floor table holds fewer legs than the other two extracts.
- **N7.** K6 (Freebuff adapter) is untouched. NCAAF and MLB legs appear in none of the panels used here.
- **N8.** The Python port has never run, and it does not cover the ticket replay of section 7.2 (`ticket_replay.jq` only).
- **N9.** The ticket row stores `p_clean_mid` rounded to five decimals, which is too coarse for the longest tickets. `pays_if_clean` in section 8.3 comes from the unrounded product in `res_ticket_prebet_2026-12-27.json`. The row should store the log of P(clean) and the log of the posted multiple.

## 12. Promotion criteria

Standing rule: nothing enters live tickets, Dabble slips or model code until Blaine has seen it and said yes, and promotion needs a forward t-stat of 3.0 or more.

| Step | Criterion | Now |
|---|---|---|
| Resolver accepted | Finish-time parity with the queue file on 99% or more of completed jobs, every exception explained | Met: 287 of 288; the exception is CLA-001 |
| Registry accepted | No verdict graded from a one-line summary | Met: 56 report-read, 16 note-read, 4 closing-summary |
| Ticket row runs in shadow | Written before each placement for 5 slates with zero schema failures | Day 1, written after placement |
| Ticket row shown to the placer with a confirmation step | Forward, after the holdout is released, over 50 or more tickets: observed clean tickets and tickets with at most one miss each within two standard deviations of the row's expected counts at the mid, and the share with at most one miss falling across the bands under 2, 2 to 4, and 4 or more expected misses | History at the ask, not forward: 1 clean against 5.8 expected (too few); 14 against 19.3; shares 6 of 10, 6 of 53, 2 of 169 |
| Protected-floor haircut used for sizing or selection | Date-clustered z of 3.0 or more on forward dates, and the registered 222-leg check lands at 187 or fewer | Not met: z −1.9 on six dates, in-sample for the threshold |
| Secure ask at 0.96 | Floors at 96c+ keep hitting at or above their ask over 5 forward dates with 100 or more legs | One forward date: 40 of 40 |
| Cautious-of-last-two status rule | No rule changes action more than once in 5 days of rebuilds | Not started |
| Class status, probability shift from status | As in CLA-270 | Rejected |

Versions scored in this brief, for the multiple-testing ledger: one cut-selection procedure; three probabilities for floors below the cut (ask, ask minus expanding haircut, ask minus 3c); one expected-miss banding at ticket level; one before-and-after split at Dec 22. Six in all. None is proposed for promotion.

## 13. Limitations

- The protected-floor evidence is six dates, and the last four carry most of the weight. Date-clustered errors on six clusters are rough.
- The 0.96 threshold was chosen by earlier briefs on overlapping data. Only Dec 26 is forward for it.
- The ticket replay covers tickets that were actually placed, which were long tickets. Short tickets are thin: 10 under 2 expected misses.
- Today's ticket figures come from the ledger's stored quotes at placement. I did not query the exchange, and I did not read any result.
- The registry verdicts for wave 4 come from report summaries read by a fork, with line numbers recorded for checking.
